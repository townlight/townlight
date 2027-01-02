# SPDX-License-Identifier: Apache-2.0
"""Private Windows outbound resident-command pump for Townlight 311.

The pump talks only to the fixed private portal endpoints.  It never accepts a
URL from a claimed command, never logs payloads, and treats the service
credential as an existing publisher concern (``publisher_queue.publisher_config``).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import sqlite3
import ssl
import threading
import time
import uuid
from collections import Counter
from urllib.parse import urlsplit

import httpx
from sqlalchemy.exc import SQLAlchemyError
from townlight_311.commands import _RESIDENT_OPERATIONS as RESIDENT_OPERATIONS
from townlight_311.store import Conflict, InvalidInput, NotFound, Unauthorized

from .publisher_queue import publisher_config
from .records_website import (
    LEASE_SECONDS,
    RECORDS_OPERATIONS,
    ROUND_SECONDS,
    START_SECONDS,
    STATE_PATH,
    RecordsLater,
    RecordsRefused,
)

LOG = logging.getLogger(__name__)

CATALOG_PATH = "/townlight/v1/resident/catalog/"
CLAIM_PATH = "/townlight/v1/resident/claim/"
ACK_PATH = "/townlight/v1/resident/ack/"

RESIDENT_OPERATIONS = set(RESIDENT_OPERATIONS) | {
    "comms_subscribe",
    "comms_confirm",
    "comms_preferences",
    "parks_create_household",
    "parks_read_household",
    "parks_add_participant",
    "parks_update_participant",
    "parks_create_booking",
    "parks_cancel_booking",
    "parks_reschedule_booking",
    "parks_register",
    "parks_cancel_registration",
    "parks_availability",
    "parks_prepare_checkout",
    "parks_read_checkout",
}

MAX_RESPONSE_BYTES = 150 * 1024**2
MAX_COMMANDS = 10
REQUEST_TIMEOUT_SECONDS = 30
POLL_SECONDS = 5
# Records answers can hold a part of a file. Short waits keep a shutdown inside its limit.
RECORDS_TIMEOUT = httpx.Timeout(20, connect=10)
SEND_BYTES = 64 * 1024
# A file whose parts are too slow for the line this many times in a row is given up. Without an
# end each upload would take almost two minutes of a round, for ever.
SLOW_TRIES = 3
# An upload that began late in its lease says nothing about the line.
SLOW_SECONDS = 60
# A web server can end a slow upload before the lease ends.
CUT_SECONDS = 10
# The website can still lease other parts of a file that was given up. They end with the same code.
# Longer than a lease. When the person gets the file again, its parts have new ids.
KNOWN_PART_SECONDS = 150
MAX_SLOW = 100

_HASH64 = re.compile(r"[0-9a-f]{64}\Z")
_DOMAIN_ERRORS = (
    (InvalidInput, 422, "Invalid resident command"),
    (Unauthorized, 403, "Resident command not authorized"),
    (NotFound, 404, "Resident command not found"),
    (Conflict, 409, "Resident command conflict"),
)
_UNAVAILABLE_ERRORS = (OSError, sqlite3.Error, SQLAlchemyError, httpx.HTTPError)


class ResidentCommandUnavailable(Exception):
    """The private portal or its configuration is temporarily unavailable."""

    status = None


class UploadTooSlow(ResidentCommandUnavailable):
    """The line is too slow for this answer: the lease ended while it was sent."""


def _canonical_bytes(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _canonical_sha256(value):
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _trusted_origin(origin):
    if not isinstance(origin, str) or not origin:
        raise ResidentCommandUnavailable("trusted portal origin required")
    try:
        parsed = urlsplit(origin)
    except ValueError as exc:
        raise ResidentCommandUnavailable("trusted portal origin required") from exc
    loopback = parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "::1")
    if (
        not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
        or (parsed.scheme != "https" and not loopback)
    ):
        raise ResidentCommandUnavailable("trusted portal origin required")
    return origin.rstrip("/")


def _valid_uuid(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return None
    return str(parsed)


def _hash64(value):
    return isinstance(value, str) and _HASH64.fullmatch(value) is not None


def _bounded_response(response):
    total = 0
    chunks = []
    for chunk in response.iter_bytes():
        total += len(chunk)
        if total > MAX_RESPONSE_BYTES:
            raise ResidentCommandUnavailable("resident command response too large")
        chunks.append(chunk)
    return b"".join(chunks)


def _pieces(body, stop, until, sent=None):
    """The body in small pieces, so a stop or the end of the lease also ends a slow upload."""
    sent = {} if sent is None else sent
    sent["began"] = time.monotonic()
    for start in range(0, len(body), SEND_BYTES):
        if stop.is_set():
            raise ResidentCommandUnavailable("resident command portal is unavailable")
        if time.monotonic() >= until:
            raise UploadTooSlow("resident command portal is too slow")
        yield body[start:start + SEND_BYTES]
    sent["whole"] = time.monotonic()


def _file_key(operation, payload):
    """One file of one requester. The private link itself is not kept."""
    if operation != "records_file_part" or not isinstance(payload, dict):
        return None
    return _canonical_sha256([payload.get("token"), payload.get("release_id")])


def _post_json(client, path, token, body, *, parse=True, headers=None, **options):
    """POST one fixed path using only the existing publisher credential."""
    headers = {
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        **(headers or {}),
    }
    try:
        with client.stream("POST", path, content=body, headers=headers, **options) as response:
            if response.status_code != 200:
                refused = ResidentCommandUnavailable(
                    "resident command portal is unavailable"
                )
                refused.status = response.status_code
                raise refused
            content = _bounded_response(response)
    except (httpx.HTTPError, OSError) as exc:
        raise ResidentCommandUnavailable(
            "resident command portal is unavailable"
        ) from exc
    if not parse:
        return None
    try:
        return json.loads(content)
    except (TypeError, ValueError, UnicodeError) as exc:
        raise ResidentCommandUnavailable(
            "resident command portal returned an invalid response"
        ) from exc


def _validate_command(raw):
    """Return validated command fields, or ``None`` to leave the lease alone."""
    if not isinstance(raw, dict):
        return None
    command_id = _valid_uuid(raw.get("id"))
    lease_id = _valid_uuid(raw.get("lease_id"))
    owner = raw.get("owner_session_digest64")
    claimed_hash = raw.get("payload_sha256")
    operation = raw.get("operation")
    payload = raw.get("payload")
    if (
        command_id is None
        or lease_id is None
        or not _hash64(owner)
        or not _hash64(claimed_hash)
    ):
        return None
    try:
        actual_hash = _canonical_sha256(payload)
    except (TypeError, ValueError):
        return None
    if not hmac.compare_digest(actual_hash, claimed_hash):
        # A fingerprint mismatch means the portal and worker disagree about the
        # request that was enqueued.  Do not run it and do not acknowledge it.
        return None
    return command_id, lease_id, owner, claimed_hash, operation, payload


class ResidentCommandPump:
    def __init__(
        self,
        repository,
        *,
        config=publisher_config,
        client_factory=httpx.Client,
        records=None,
    ):
        self.repository = repository
        self._config = config
        self._client_factory = client_factory
        self._warning_active = False
        # The Records part. Without it the pump works as it did for 311 alone.
        self._records = records
        self._records_began = None
        self._sort_owed = False
        # An older website cannot leave out the Records commands of a claim.
        self._skips_records = False
        self._slow = {}
        self._cut = []
        self._parts = {}
        self._stop = threading.Event()

    def _configured(self):
        origin, token = self._config()
        origin = _trusted_origin(origin)
        if not isinstance(token, str) or not token:
            # There is deliberately no credential fallback.
            raise ResidentCommandUnavailable(
                "resident command portal is unavailable"
            )
        return origin, token

    def _catalog_body(self):
        categories = self.repository.categories()
        visible = [
            {
                "code": row["code"],
                "name": row["name"],
                "department": row["department"],
            }
            for row in categories
        ]
        return _canonical_bytes(
            {
                "categories": visible,
                "sha256": _canonical_sha256(visible),
            }
        )

    def _claimed(self, client, token, body=b"{}"):
        content = _post_json(client, CLAIM_PATH, token, body)
        if not isinstance(content, dict) or not isinstance(
            content.get("commands"), list
        ):
            raise ResidentCommandUnavailable(
                "resident command portal returned an invalid response"
            )
        commands = content["commands"]
        if len(commands) > MAX_COMMANDS:
            # Never silently discard leases when the portal exceeds the agreed
            # batch limit; leave the whole claim unacknowledged instead.
            raise ResidentCommandUnavailable(
                "resident command portal returned too many commands"
            )
        return content

    def _claim(self, client, token):
        content = self._claimed(client, token)
        commands = content["commands"]
        self._skips_records = content.get("can_skip_records") is True
        if self._records is not None:
            self._records.status.claimed(content)
        # The website is there. So an upload that was cut before was cut by the line.
        for file in self._cut:
            self._too_slow(file)
        self._cut.clear()
        return commands

    def _ack(self, client, token, body):
        try:
            _post_json(client, ACK_PATH, token, _canonical_bytes(body), parse=False)
        except (ResidentCommandUnavailable, ValueError, TypeError):
            return False
        return True

    def _ack_domain_error(
        self, client, token, command_id, lease_id, owner, payload_sha, status
    ):
        detail = next(message for error, code, message in _DOMAIN_ERRORS if code == status)
        return self._ack(
            client,
            token,
            {
                "id": command_id,
                "lease_id": lease_id,
                "owner_session_digest64": owner,
                "payload_sha256": payload_sha,
                "result": {"status": status, "detail": detail},
                "failed": True,
            },
        )

    def _run_commands(self, client, token, commands, summary):
        for raw in commands:
            validated = _validate_command(raw)
            if validated is None:
                summary["skipped"] += 1
                continue
            command_id, lease_id, owner, payload_sha, operation, payload = validated

            if (
                not isinstance(operation, str)
                or operation not in RESIDENT_OPERATIONS
                or not isinstance(payload, dict)
            ):
                if self._ack_domain_error(
                    client, token, command_id, lease_id, owner, payload_sha, 422
                ):
                    summary["failed"] += 1
                else:
                    summary["unavailable"] += 1
                    break
                continue

            try:
                result = self.repository.execute_resident_command(
                    command_id, operation, payload
                )
            except InvalidInput:
                status = 422
            except Unauthorized:
                status = 403
            except NotFound:
                status = 404
            except Conflict:
                status = 409
            except _UNAVAILABLE_ERRORS:
                # Unexpected database or OS failure: leave this lease for
                # the portal to expire and retry.  Never acknowledge it.
                summary["unavailable"] += 1
                break
            else:
                summary["executed"] += 1
                if self._ack(
                    client,
                    token,
                    {
                        "id": command_id,
                        "lease_id": lease_id,
                        "owner_session_digest64": owner,
                        "payload_sha256": payload_sha,
                        "result": result,
                        "failed": False,
                    },
                ):
                    summary["acked"] += 1
                else:
                    summary["unavailable"] += 1
                    break
                continue

            if self._ack_domain_error(
                client, token, command_id, lease_id, owner, payload_sha, status
            ):
                summary["failed"] += 1
            else:
                summary["unavailable"] += 1
                break

    def _keep_others_going(self, origin, token, done):
        """Do the 311, communications and parks commands while a Records upload is slow.

        The pump thread does none of them in that time, so they still run one by one.
        """
        while not done.wait(POLL_SECONDS):
            try:
                with self._client(origin) as client:
                    commands = self._claimed(client, token, b'{"skip_records":true}')["commands"]
                    self._run_commands(client, token, [
                        raw for raw in commands if not (isinstance(raw, dict) and isinstance(
                            raw.get("operation"), str) and raw["operation"] in RECORDS_OPERATIONS)], Counter())
            except Exception:  # noqa: BLE001 - the next round of the pump tells of the fault
                LOG.debug("The commands beside a Records upload wait for the next round")

    def _run_records_beside_others(self, origin, client, token, records, claimed_at, summary):
        if not records or not self._skips_records:
            self._run_records(client, token, records, claimed_at, summary)
            return
        done = threading.Event()
        others = threading.Thread(target=self._keep_others_going, args=(origin, token, done), daemon=True)
        others.start()
        try:
            self._run_records(client, token, records, claimed_at, summary)
        finally:
            done.set()
            others.join()

    # ---- Records

    def _records_post(self, client, token, path, body, until, sent=None):
        body = _canonical_bytes(body)
        _post_json(
            client, path, token, _pieces(body, self._stop, until, sent), parse=False,
            headers={"Content-Length": str(len(body))}, timeout=RECORDS_TIMEOUT,
        )

    def _tell_records_state(self, client, token):
        if self._records_began is None:
            self._records_began = time.monotonic()
        self._records.tell_state(
            self._stop,
            lambda body: self._records_post(
                client, token, STATE_PATH, body, time.monotonic() + RECORDS_TIMEOUT.read),
            _canonical_sha256,
        )

    def _records_took_long(self):
        return (self._records_began is not None
                and time.monotonic() - self._records_began >= ROUND_SECONDS)

    def _too_slow(self, file):
        self._slow[file] = self._slow.pop(file, 0) + 1
        if len(self._slow) > MAX_SLOW:
            self._slow.pop(next(iter(self._slow)))

    def _upload_failed(self, file, error, sent, until):
        """Was it the line? A stop, a fault of the website or a short try does not count."""
        if self._stop.is_set() or "began" not in sent:
            return
        if isinstance(error, UploadTooSlow):
            if until - sent["began"] >= SLOW_SECONDS:
                self._too_slow(file)
        # A website that is silent after a quick upload is no slow line.
        elif sent.get("whole", time.monotonic()) - sent["began"] >= CUT_SECONDS and (
                isinstance(error.__cause__, (httpx.HTTPError, OSError))
                or error.status in (408, 413) or "whole" not in sent):
            # The website can also be away. The next claim tells.
            self._cut.append(file)

    def _know_parts(self, commands, claimed_at):
        """Note which parts belong to which file. No private link is kept, only a hash."""
        for command_id, _, _, _, operation, payload in filter(None, map(_validate_command, commands)):
            if file := _file_key(operation, payload):
                known = self._parts.setdefault(command_id, {"given_up": False})
                known.update(file=file, at=claimed_at)
        self._parts = {name: part for name, part in self._parts.items()
                       if claimed_at - part["at"] < KNOWN_PART_SECONDS}

    def _give_up(self, file):
        self._slow.pop(file, None)
        for part in self._parts.values():
            part["given_up"] |= part["file"] == file

    def _run_records(self, client, token, commands, claimed_at, summary):
        """Each command stands alone: a fault leaves its lease and the next one runs.

        A command that is left behind here was not tried. It comes again after its lease.
        Parts of files go after everything else, and commands that failed before go after the
        others of their group. Or a slow one at the head would hold up the others in each round.
        """
        commands = sorted(commands, key=lambda raw: (
            raw["operation"] == "records_file_part",
            self._records.status.last_trouble(_valid_uuid(raw.get("id")))))
        self._know_parts(commands, claimed_at)
        for done, raw in enumerate(commands):
            if (self._stop.is_set() or self._records_took_long()
                    or time.monotonic() - claimed_at >= START_SECONDS):
                summary["skipped"] += len(commands) - done
                return
            validated = _validate_command(raw)
            if validated is None:
                summary["skipped"] += 1
                continue
            command_id, lease_id, owner, payload_sha, operation, payload = validated
            body = {
                "id": command_id,
                "lease_id": lease_id,
                "owner_session_digest64": owner,
                "payload_sha256": payload_sha,
            }
            file, sent = _file_key(operation, payload), {}
            until = claimed_at + LEASE_SECONDS
            try:
                given_up = file is not None and (
                    self._slow.get(file, 0) >= SLOW_TRIES
                    or self._parts.get(command_id, {}).get("given_up", False))
                if given_up:
                    # The page then says that the file did not arrive, and to ask the town.
                    raise RecordsRefused("invalid")
                result = self._records.execute(self._stop, command_id, operation, payload)
            except RecordsRefused as refused:
                body.update(result={"code": refused.code}, failed=True)
            except RecordsLater:
                summary["unavailable"] += 1
                continue
            else:
                summary["executed"] += 1
                body.update(result=result, failed=False)
            try:
                self._records_post(client, token, ACK_PATH, body, until, sent)
            except (ResidentCommandUnavailable, ValueError, TypeError) as error:
                if file is not None and isinstance(error, ResidentCommandUnavailable):
                    self._upload_failed(file, error, sent, until)
                self._records.status.trouble(command_id)
                summary["unavailable"] += 1
                continue
            if not body["failed"]:
                self._slow.pop(file, None)
            elif given_up:
                self._give_up(file)
            self._records.status.settled(command_id)
            summary["failed" if body["failed"] else "acked"] += 1

    def run_once(self):
        """Claim and process at most one batch, returning non-PII counts."""
        if self._records is None or not self._records.takes_commands:
            return self._run_round()
        self._records_began = None
        try:
            return self._run_round()
        finally:
            # Also after an empty round and without the website: requests can still wait here.
            # The sorting takes a few seconds, so a long round leaves it to the next one. It is
            # never left out twice.
            if self._records_took_long() and not self._sort_owed:
                self._sort_owed = True
            else:
                self._sort_owed = False
                self._records.sort(self._stop)

    def _website_lost(self):
        self._cut.clear()
        if self._records is not None:
            self._records.status.lost()

    def _client(self, origin):
        return self._client_factory(
            base_url=origin,
            trust_env=False,
            follow_redirects=False,
            timeout=REQUEST_TIMEOUT_SECONDS,
            verify=ssl.create_default_context(),
        )

    def _run_round(self):
        try:
            origin, token = self._configured()
        except Exception:
            self._website_lost()
            raise
        summary = {
            "claimed": 0,
            "executed": 0,
            "acked": 0,
            "failed": 0,
            "skipped": 0,
            "unavailable": 0,
        }
        with self._client(origin) as client:
            catalog_fault = None
            try:
                catalog = self._catalog_body()
                try:
                    _post_json(client, CATALOG_PATH, token, catalog)
                except ResidentCommandUnavailable as error:
                    # Another wait for a silent website would hold up the end of the program.
                    if self._stop.is_set():
                        raise
                    # The commands do not need the catalog. Fetch them, then raise the fault.
                    catalog_fault = error
                commands = self._claim(client, token)
            except Exception:
                self._website_lost()
                if self._records is not None:
                    self._tell_records_state(client, token)
                raise
            claimed_at = time.monotonic()
            summary["claimed"] = len(commands)
            records = [raw for raw in commands
                       if isinstance(raw, dict) and isinstance(raw.get("operation"), str)
                       and raw["operation"] in RECORDS_OPERATIONS]
            if records:
                commands = [raw for raw in commands if not any(raw is one for one in records)]

            try:
                self._run_commands(client, token, commands, summary)
            finally:
                # 311, communications and parks are done, also when one of them ended the round.
                # Nothing below can stop them. New ones go on beside a slow upload.
                if self._records is None or not self._records.takes_commands:
                    # Never refuse a request for good because this part does not run here.
                    summary["skipped"] += len(records)
                    if self._records is not None:
                        self._tell_records_state(client, token)
                else:
                    self._tell_records_state(client, token)
                    self._run_records_beside_others(
                        origin, client, token, records, claimed_at, summary)

        if catalog_fault is not None:
            raise catalog_fault
        return summary

    def run(self, stop: threading.Event):
        """Product worker loop: one bounded batch, then wait five seconds."""
        self._stop = stop
        while not stop.is_set():
            try:
                self.run_once()
            except Exception:  # noqa: BLE001 - generic warning hides internals
                if not self._warning_active:
                    LOG.warning(
                        "Townlight resident command pump is unavailable; will retry"
                    )
                    self._warning_active = True
            else:
                self._warning_active = False
            stop.wait(POLL_SECONDS)


__all__ = ["ResidentCommandPump", "ResidentCommandUnavailable"]
