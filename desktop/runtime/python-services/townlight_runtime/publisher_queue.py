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


class RecordingNotShownError(ValueError):
    """The website has not confirmed the recording that these captions belong to."""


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
        # Which job went out with which number, written before it is sent.  The
        # row of the last accepted number stays: it says what the website has.
        # ``artifact`` is the SHA-256 of the file, or "" for a withdrawal.
        db.execute("""CREATE TABLE IF NOT EXISTS publication_sent (
            meeting_id TEXT NOT NULL, kind TEXT NOT NULL, sequence INTEGER NOT NULL,
            job INTEGER NOT NULL, artifact TEXT NOT NULL,
            PRIMARY KEY (meeting_id, kind, sequence, job)
        )""")
        return db

    def enqueue(self, manifest, actor, approval=None, artifact=None):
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
                if kind == "captions" and manifest["action"] == "publish":
                    require_shown_recording(db, meeting_id, manifest["release_sha256"])
                prior = db.execute("""SELECT * FROM jobs WHERE meeting_id=? AND kind=?
                    ORDER BY sequence DESC LIMIT 1""", (meeting_id, kind)).fetchone()
                if prior and prior["digest"] == digest and prior["state"] not in ("rejected", "stale"):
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
            rows = db.execute("SELECT blob FROM jobs WHERE state IN ('delivered','superseded','stale') AND blob<>''").fetchall()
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

    def mark_sent(self, job, sequence, artifact):
        """Remember, before sending, that this job uses this number.  True the first time."""
        with closing(self.connect()) as db, db:
            return db.execute("INSERT OR IGNORE INTO publication_sent VALUES (?,?,?,?,?)",
                              (job["meeting_id"], job["kind"], sequence, job["sequence"], artifact)).rowcount == 1

    def forget_sent(self, job, sequence):
        """The website refused this job, so it did not use the number."""
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM publication_sent WHERE meeting_id=? AND kind=? AND sequence=? AND job=?",
                       (job["meeting_id"], job["kind"], sequence, job["sequence"]))

    def taken_by_earlier_job(self, job, sequence):
        """Count a number as accepted if an earlier job of ours went out with it.

        Ask this only after the website said that the number is taken.  The
        earlier job had no clear answer, so its reply was lost.  Without such a
        job the number is not ours, and the refusal stands.
        """
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            earlier = db.execute("""SELECT artifact FROM publication_sent
                WHERE meeting_id=? AND kind=? AND sequence=? AND job<>?""",
                (job["meeting_id"], job["kind"], sequence, job["sequence"])).fetchall()
            if not earlier:
                return False
            for row in earlier:
                record_accepted(db, job["meeting_id"], job["kind"], sequence, row["artifact"])
            return True

    def confirm(self, job, sequence, artifact):
        """The website has this job: keep the number and the state together."""
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""UPDATE jobs SET state='delivered', attempts=?, retry_at=0, last_error=NULL
                WHERE meeting_id=? AND kind=? AND sequence=? AND state IN ('queued','retrying')""",
                (job["attempts"] + 1, job["meeting_id"], job["kind"], job["sequence"]))
            db.execute("DELETE FROM publication_sent WHERE meeting_id=? AND kind=? AND sequence<=?",
                       (job["meeting_id"], job["kind"], sequence))
            db.execute("INSERT INTO publication_sent VALUES (?,?,?,?,?)",
                       (job["meeting_id"], job["kind"], sequence, job["sequence"], artifact))
            record_accepted(db, job["meeting_id"], job["kind"], sequence, artifact)
        self.remove_finished()

    def last_sent(self, job):
        """The number and file that this job last went out with, or None."""
        with closing(self.connect()) as db:
            return db.execute("""SELECT sequence, artifact FROM publication_sent
                WHERE meeting_id=? AND kind=? AND job=? ORDER BY sequence DESC LIMIT 1""",
                (job["meeting_id"], job["kind"], job["sequence"])).fetchone()

    def deliver(self, job):
        try:
            receipt = publisher_handoff.already_delivered(job)
        except spine_status.SpineFallbackError as exc:
            self.finish(job, "retrying", f"Refusing to publish without the durable handoff store: {exc}")
            return
        path = self.root / job["blob"]
        if receipt is not None:
            # The first receipt wins.  Nothing is sent a second time.
            sent = self.last_sent(job)
            if sent is None:
                self.finish(job, "delivered")
            else:
                self.confirm(job, sent["sequence"], sent["artifact"])
            return
        try:
            origin, token = publisher_config()
        except (ValueError, OSError, UnicodeError):
            self.handoff_failed(job, "Portal destination or service credential is unavailable")
            self.finish(job, "retrying", "Portal destination or service credential is unavailable")
            return
        if not path.is_file():
            self.handoff_failed(job, "Approved outbound bundle is missing")
            self.finish(job, "rejected", "Approved outbound bundle is missing")
            return
        artifact = bundle_artifact(path)
        # A second try happens only when the first finds that an earlier job of
        # ours already has the number.
        if not self.send(job, path, artifact, origin, token):
            self.send(job, path, artifact, origin, token)

    def send(self, job, path, artifact, origin, token):
        """Send once.  False means: that number was already ours, send again with the next."""
        sequence = self.delivery_sequence(job["meeting_id"], job["kind"])
        endpoint = f"/townlight/v1/publications/{job['meeting_id']}/{job['kind']}/{sequence}/"
        try:
            manifest = publication_signing.manifest_header(
                path, stream=f"{job['meeting_id']}:{job['kind']}",
                sequence=sequence, revision=job["digest"])
        except spine_status.SpineFallbackError as exc:
            self.handoff_failed(job, f"Refusing to send an unsigned publication: {exc}")
            self.finish(job, "retrying", f"Refusing to send an unsigned publication: {exc}")
            return True
        except publication_signing.PublicationSigningError as exc:
            self.handoff_failed(job, f"Publication signing is not usable: {exc}")
            self.finish(job, "retrying", f"Publication signing is not usable: {exc}")
            return True
        headers = {
            "Content-Length": str(path.stat().st_size),
            "Content-Type": "application/zip",
            "X-Townlight-SHA256": job["digest"],
            "X-Townlight-Correlation-Id": publisher_handoff.correlation_id(job),
            "Authorization": "Bearer " + token,
        }
        if manifest is not None:
            headers[publication_signing.MANIFEST_HEADER] = manifest
        first_time = self.mark_sent(job, sequence, artifact)
        try:
            with path.open("rb") as source, httpx.Client(
                base_url=origin, verify=ssl.create_default_context(), follow_redirects=False,
                trust_env=False, timeout=httpx.Timeout(120, connect=10),
            ) as client:
                response = client.post(endpoint, content=iter(lambda: source.read(CHUNK), b""), headers=headers)
        except (httpx.HTTPError, OSError):
            self.handoff_failed(job, "Portal connection or transfer failed")
            self.finish(job, "retrying", "Portal connection or transfer failed")
            return True
        if number_is_taken(response) and self.taken_by_earlier_job(job, sequence):
            return False
        if response.status_code == 200:
            result = reply_body(response)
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
            self.confirm(job, sequence, artifact)
            return True
        if response.status_code in (400, 409, 413):
            if first_time:
                self.forget_sent(job, sequence)
            message = refusal(job["kind"], response)
            self.handoff_failed(job, message)
            self.finish(job, "rejected", message)
        else:
            message = f"Portal unavailable or credential rejected (HTTP {response.status_code})"
            self.handoff_failed(job, message)
            self.finish(job, "retrying", message)
        return True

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


def require_shown_recording(db, meeting_id, release_sha256):
    """Captions wait until the website has confirmed their exact recording."""
    recording = db.execute("""SELECT action, state FROM jobs WHERE meeting_id=? AND kind='recording'
        ORDER BY sequence DESC LIMIT 1""", (meeting_id,)).fetchone()
    shown = db.execute("""SELECT sent.artifact FROM publication_sent sent JOIN publication_sequence last
        ON last.meeting_id=sent.meeting_id AND last.kind=sent.kind AND last.sequence=sent.sequence
        WHERE sent.meeting_id=? AND sent.kind='recording'""", (meeting_id,)).fetchone()
    # A recording from before this table has no row; the website then compares.
    if (not recording or tuple(recording) != ("publish", "delivered")
            or (shown and shown["artifact"] != release_sha256)):
        raise RecordingNotShownError


def record_accepted(db, meeting_id, kind, sequence, artifact):
    """Keep the accepted number, and stop calling captions delivered when their recording went."""
    db.execute("""INSERT INTO publication_sequence (meeting_id, kind, sequence)
        VALUES (?,?,?) ON CONFLICT(meeting_id, kind) DO UPDATE SET
        sequence=MAX(publication_sequence.sequence, excluded.sequence)""", (meeting_id, kind, sequence))
    db.execute("DELETE FROM publication_sent WHERE meeting_id=? AND kind=? AND sequence<?",
               (meeting_id, kind, sequence))
    if kind == "recording":
        # The website removes the captions of a replaced or withdrawn recording
        # by itself.  A captions job keeps its recording's SHA-256 in ``approval``.
        db.execute("""UPDATE jobs SET state='stale' WHERE meeting_id=? AND kind='captions' AND action='publish'
            AND state IN ('queued','retrying','delivered') AND approval<>?""", (meeting_id, artifact))


def bundle_artifact(path):
    """The SHA-256 of the file in a bundle, or "" for a withdrawal."""
    with zipfile.ZipFile(path) as bundle:
        return json.loads(bundle.read("manifest.json")).get("artifact_sha256", "")


def reply_body(response):
    try:
        return response.json()
    except (AttributeError, ValueError):
        return None


def number_is_taken(response):
    """Say if the website already has an item with this number.

    It answers "conflict" for other bytes and "unchanged" for the same bytes.
    Other refusals, such as a gap in the numbers, are not an answer to this.
    """
    body = reply_body(response)
    if not isinstance(body, dict):
        return False
    if response.status_code == 200:
        return body.get("status") == "unchanged"
    return response.status_code == 409 and (
        body.get("status") == "conflict"
        or body.get("detail") == "publication sequence conflicts with the accepted revision")


def refusal(kind, response):
    """Say in our own words why the website refused; its text is never repeated."""
    body = reply_body(response) if kind == "captions" else None
    detail = body.get("detail") if isinstance(body, dict) else None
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
