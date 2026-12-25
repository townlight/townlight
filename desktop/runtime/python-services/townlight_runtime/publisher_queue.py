# SPDX-License-Identifier: Apache-2.0
"""Durable Windows outbound queue for staff-approved public artifacts."""
import hashlib
import json
import logging
import os
import re
import sqlite3
import ssl
import tempfile
import threading
import time
import zipfile
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

from townlight_runtime import publication_signing, publisher_handoff, spine_status

LOG = logging.getLogger(__name__)
TOKEN = re.compile(r"[A-Za-z0-9_-]{43,128}")
CHUNK = 1024**2
BUNDLE_FILES = {"packet": "packet.pdf", "captions": "captions.vtt"}


class PublisherQueue:
    def __init__(self, profile):
        self.root = Path(profile) / "publisher"

    def connect(self):
        self.root.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.root / "queue.sqlite3", timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS jobs (
            meeting_id TEXT NOT NULL, kind TEXT NOT NULL, sequence INTEGER NOT NULL,
            digest TEXT NOT NULL, blob TEXT NOT NULL, actor TEXT NOT NULL, approval TEXT,
            created_at INTEGER NOT NULL, action TEXT NOT NULL, state TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0, retry_at INTEGER NOT NULL DEFAULT 0, last_error TEXT,
            PRIMARY KEY (meeting_id, kind, sequence)
        )""")
        # The signed sequence counts deliveries the portal accepted.  It never
        # skips a number the sender did not send, and it survives a restart.
        db.execute("""CREATE TABLE IF NOT EXISTS publication_sequence (
            meeting_id TEXT NOT NULL, kind TEXT NOT NULL, sequence INTEGER NOT NULL,
            PRIMARY KEY (meeting_id, kind)
        )""")
        return db

    def enqueue(self, manifest, actor, approval=None, artifact=None):
        result = self.add_job(manifest, actor, approval, artifact)
        if manifest["kind"] == "recording":
            self.withdraw_old_captions(manifest, actor)
        return result

    def withdraw_old_captions(self, recording, actor):
        """Captions belong to one exact recording, so they go when it is replaced or withdrawn.

        The website hides them by itself.  This keeps the queue in step, so that
        a person can send the same captions again if that recording comes back.
        A captions job keeps the SHA-256 of its recording in ``approval``.
        """
        captions = self.latest(recording["meeting_id"], "captions")
        if (captions and captions["action"] == "publish" and captions["state"] != "rejected"
                and captions["approval"] != recording.get("artifact_sha256")):
            self.add_job({**recording_identity(recording), "kind": "captions", "action": "withdraw"}, actor)

    def latest(self, meeting_id, kind):
        with closing(self.connect()) as db:
            return db.execute("""SELECT * FROM jobs WHERE meeting_id=? AND kind=?
                ORDER BY sequence DESC LIMIT 1""", (str(meeting_id), kind)).fetchone()

    def add_job(self, manifest, actor, approval=None, artifact=None):
        meeting_id, kind = manifest["meeting_id"], manifest["kind"]
        self.root.mkdir(parents=True, exist_ok=True)
        name = f"{uuid4().hex}.zip"
        final = self.root / name
        staged = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.root, prefix=".pending-", delete=False) as file:
                staged = Path(file.name)
                self.write_bundle(file, manifest, artifact)
                file.flush()
                os.fsync(file.fileno())
            with staged.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            with closing(self.connect()) as db, db:
                db.execute("BEGIN IMMEDIATE")
                prior = db.execute("""SELECT * FROM jobs WHERE meeting_id=? AND kind=?
                    ORDER BY sequence DESC LIMIT 1""", (meeting_id, kind)).fetchone()
                if prior and prior["digest"] == digest and prior["state"] != "rejected":
                    return job_status(prior)
                if manifest["action"] == "withdraw" and not prior:
                    raise ValueError("There is no queued publication for this meeting")
                sequence = prior["sequence"] + 1 if prior else 1
                os.replace(staged, final)
                staged = None
                db.execute("""INSERT INTO jobs
                    (meeting_id,kind,sequence,digest,blob,actor,approval,created_at,action,state)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (meeting_id, kind, sequence, digest, name, actor, approval, int(time.time()),
                     manifest["action"], "queued"))
                if prior and prior["state"] in ("queued", "retrying", "rejected"):
                    db.execute("""UPDATE jobs SET state='superseded' WHERE meeting_id=? AND kind=? AND sequence=?""",
                               (meeting_id, kind, prior["sequence"]))
                result = db.execute("SELECT * FROM jobs WHERE meeting_id=? AND kind=? AND sequence=?",
                                    (meeting_id, kind, sequence)).fetchone()
            # Record the exact job in Core's durable handoff store first, so a
            # lost response and an exact retry can return the first receipt.
            # Without that store the queue keeps its own SQLite state; strict
            # spine mode raises here and the job is never sent.
            publisher_handoff.record(result)
            self.remove_finished()
            return job_status(result)
        finally:
            if staged:
                staged.unlink(missing_ok=True)

    @staticmethod
    def write_bundle(file, data, artifact):
        # Set fixed ZipInfo metadata so an identical approval has an identical digest.
        name = BUNDLE_FILES.get(data["kind"], "release.bin")
        with zipfile.ZipFile(file, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as bundle:
            bundle.writestr(zipfile.ZipInfo("manifest.json"), json.dumps(data, sort_keys=True, ensure_ascii=False))
            if artifact is None:
                return
            sha = hashlib.sha256()
            size = 0
            with artifact.open("rb") as source, bundle.open(zipfile.ZipInfo(name), "w", force_zip64=True) as dest:
                while chunk := source.read(CHUNK):
                    size += len(chunk)
                    if size > data["artifact_size"]:
                        raise ValueError("Approved artifact changed")
                    sha.update(chunk)
                    dest.write(chunk)
            if size != data["artifact_size"] or sha.hexdigest() != data["artifact_sha256"]:
                raise ValueError("Approved artifact changed")

    def status(self, meeting_id):
        with closing(self.connect()) as db:
            rows = db.execute("""SELECT j.* FROM jobs j WHERE meeting_id=? AND NOT EXISTS (
                SELECT 1 FROM jobs newer WHERE newer.meeting_id=j.meeting_id AND newer.kind=j.kind
                AND newer.sequence>j.sequence) ORDER BY j.kind""", (str(meeting_id),)).fetchall()
        return [job_status(row) for row in rows]

    def next_job(self):
        with closing(self.connect()) as db:
            return db.execute("""SELECT * FROM jobs WHERE state IN ('queued','retrying') AND retry_at<=?
                ORDER BY CASE WHEN action='withdraw' THEN 0 ELSE 1 END,retry_at,created_at,sequence LIMIT 1""",
                              (int(time.time()),)).fetchone()

    def finish(self, job, state, message=None):
        attempts = job["attempts"] + 1
        retry = int(time.time()) + min(300, 2 ** min(9, attempts)) if state == "retrying" else 0
        with closing(self.connect()) as db, db:
            db.execute("""UPDATE jobs SET state=?, attempts=?, retry_at=?, last_error=?
                WHERE meeting_id=? AND kind=? AND sequence=? AND state IN ('queued','retrying')""",
                (state, attempts, retry, message, job["meeting_id"], job["kind"], job["sequence"]))
        self.remove_finished()

    def remove_finished(self):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT blob FROM jobs WHERE state IN ('delivered','superseded') AND blob<>''").fetchall()
            for row in rows:
                try:
                    (self.root / row["blob"]).unlink(missing_ok=True)
                except OSError:
                    # Windows won't remove an in-flight sender's open handle. Try next time.
                    continue
                with db:
                    db.execute("UPDATE jobs SET blob='' WHERE blob=?", (row["blob"],))

    def delivery_sequence(self, meeting_id, kind):
        """Return the signed sequence for the next delivery on this stream.

        It is the last accepted delivery plus one, so a queued job that was
        superseded and never sent does not leave a gap the portal's signed
        sequence check would refuse.  It is recomputed per attempt: a retry
        after a lost response reuses the same number, and the portal answers
        the exact replay as ``unchanged``.
        """
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT sequence FROM publication_sequence WHERE meeting_id=? AND kind=?",
                (str(meeting_id), kind)).fetchone()
        return (row["sequence"] if row else 0) + 1

    def record_delivery(self, meeting_id, kind, sequence):
        """Record a delivery the portal accepted for this stream."""
        with closing(self.connect()) as db, db:
            db.execute("""INSERT INTO publication_sequence (meeting_id, kind, sequence)
                VALUES (?,?,?) ON CONFLICT(meeting_id, kind) DO UPDATE SET
                sequence=MAX(publication_sequence.sequence, excluded.sequence)""",
                (str(meeting_id), kind, sequence))

    def deliver(self, job):
        try:
            receipt = publisher_handoff.already_delivered(job)
        except spine_status.SpineFallbackError as exc:
            self.finish(job, "retrying", f"Refusing to publish without the durable handoff store: {exc}")
            return
        if receipt is not None:
            # The first receipt wins.  Nothing is sent a second time.
            self.finish(job, "delivered")
            return
        try:
            origin, token = publisher_config()
        except (ValueError, OSError, UnicodeError):
            self.handoff_failed(job, "Portal destination or service credential is unavailable")
            self.finish(job, "retrying", "Portal destination or service credential is unavailable")
            return
        path = self.root / job["blob"]
        if not path.is_file():
            self.handoff_failed(job, "Approved outbound bundle is missing")
            self.finish(job, "rejected", "Approved outbound bundle is missing")
            return
        sequence = self.delivery_sequence(job["meeting_id"], job["kind"])
        endpoint = f"/townlight/v1/publications/{job['meeting_id']}/{job['kind']}/{sequence}/"
        try:
            manifest = publication_signing.manifest_header(
                path, stream=f"{job['meeting_id']}:{job['kind']}",
                sequence=sequence, revision=job["digest"])
        except spine_status.SpineFallbackError as exc:
            self.handoff_failed(job, f"Refusing to send an unsigned publication: {exc}")
            self.finish(job, "retrying", f"Refusing to send an unsigned publication: {exc}")
            return
        except publication_signing.PublicationSigningError as exc:
            self.handoff_failed(job, f"Publication signing is not usable: {exc}")
            self.finish(job, "retrying", f"Publication signing is not usable: {exc}")
            return
        headers = {
            "Content-Length": str(path.stat().st_size),
            "Content-Type": "application/zip",
            "X-Townlight-SHA256": job["digest"],
            "X-Townlight-Correlation-Id": publisher_handoff.correlation_id(job),
            "Authorization": "Bearer " + token,
        }
        if manifest is not None:
            headers[publication_signing.MANIFEST_HEADER] = manifest
        try:
            with path.open("rb") as source, httpx.Client(
                base_url=origin, verify=ssl.create_default_context(), follow_redirects=False,
                trust_env=False, timeout=httpx.Timeout(120, connect=10),
            ) as client:
                response = client.post(endpoint, content=iter(lambda: source.read(CHUNK), b""), headers=headers)
        except (httpx.HTTPError, OSError):
            self.handoff_failed(job, "Portal connection or transfer failed")
            self.finish(job, "retrying", "Portal connection or transfer failed")
            return
        if response.status_code == 200:
            try:
                result = response.json()
            except (AttributeError, ValueError):
                result = None
            if isinstance(result, dict) and result.get("receipt_id"):
                # The portal's receipt, exactly as it answered.
                receipt = result
            else:
                # An older portal answered only {"status": ...} or no JSON at
                # all; keep the receipt the host recorded before receipts.
                status = result.get("status") if isinstance(result, dict) else None
                receipt = {
                    "status": status if status in ("applied", "unchanged") else "applied",
                    "http_status": 200,
                    "sequence": sequence,
                    "stream": f"{job['meeting_id']}:{job['kind']}",
                }
            self.handoff_delivered(job, receipt)
            self.record_delivery(job["meeting_id"], job["kind"], sequence)
            self.finish(job, "delivered")
            return
        if response.status_code in (400, 409, 413):
            message = refusal(job["kind"], response)
            self.handoff_failed(job, message)
            self.finish(job, "rejected", message)
        else:
            message = f"Portal unavailable or credential rejected (HTTP {response.status_code})"
            self.handoff_failed(job, message)
            self.finish(job, "retrying", message)

    def handoff_failed(self, job, reason):
        """Mark the durable handoff failed so a later attempt can retry it."""
        try:
            publisher_handoff.failed(job, reason)
        except Exception:
            # The queue's own SQLite state still retries the job.
            LOG.warning("Could not record the failed portal handoff; will retry", exc_info=True)

    def handoff_delivered(self, job, receipt):
        """Record the portal receipt in the durable handoff store."""
        try:
            publisher_handoff.delivered(job, receipt)
        except Exception:
            LOG.warning("Could not record the delivered portal handoff", exc_info=True)

    def run(self, stop: threading.Event):
        while not stop.is_set():
            try:
                job = self.next_job()
                if job:
                    self.deliver(job)
                    continue
            except (OSError, sqlite3.Error):
                LOG.warning("Townlight publication queue is unavailable; will retry")
            stop.wait(2)


def recording_identity(manifest):
    return {"version": manifest["version"], "meeting_id": manifest["meeting_id"]}


def refusal(kind, response):
    """Say in our own words why the website refused; its text is never repeated."""
    detail = None
    if kind == "captions":
        try:
            detail = response.json().get("detail")
        except (AttributeError, ValueError):
            detail = None
    if response.status_code == 400 and detail == "Invalid publication identity":
        # A website from before captions answers any kind that it does not know this way.
        return ("This city website cannot show captions yet. Ask city IT to update the website. "
                "Then send the captions again.")
    if response.status_code == 400 and str(detail).startswith("Captions refused."):
        return "The city website did not accept this captions file. Make the file again, then send it again."
    if response.status_code == 409 and str(detail).startswith("These captions do not belong"):
        return ("The city website shows a different recording, or none. Send the recording for these captions "
                "first. Then send the captions again.")
    return f"Portal rejected the publication (HTTP {response.status_code})"


def job_status(row):
    return {field: row[field] for field in (
        "meeting_id", "kind", "sequence", "action", "state", "created_at", "attempts", "last_error",
    )}


def publisher_config():
    origin = os.environ.get("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN", "").rstrip("/")
    parsed = urlsplit(origin)
    local = parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "::1")
    if (not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
            or (parsed.scheme != "https" and not local)):
        raise ValueError("Configure the trusted HTTPS portal origin")
    path = Path(os.environ.get("TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE", ""))
    if not path.is_absolute():
        raise ValueError("Configure the publisher credential file")
    with path.open(encoding="ascii") as source:
        token = source.read(200).strip()
    if not TOKEN.fullmatch(token):
        raise ValueError("Invalid publisher credential")
    return origin, token
