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
import zlib
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

from townlight_runtime import publication_signing, publisher_handoff, spine_status, website_pause

LOG = logging.getLogger(__name__)
TOKEN = re.compile(r"[A-Za-z0-9_-]{43,128}")
CHUNK = 1024**2
SHA256 = re.compile(r"[0-9a-f]{64}")
# The words of a signed website from before it named its item.
SEQUENCE_CONFLICT = "publication sequence conflicts with the accepted revision"
DAMAGED_BUNDLE = ("The saved copy of this item is damaged. An earlier try may have reached the website. "
                  "Check the website, then send or withdraw the item again.")
UNREADABLE_BUNDLE = (zipfile.BadZipFile, zlib.error, EOFError, KeyError, ValueError, AttributeError,
                     NotImplementedError, RuntimeError)
# These belong to one exact recording.  The website removes them when it goes.  The last
# 64 signs of ``approval`` are the SHA-256 of that recording.
ATTACHED = ("captions", "described")
BUNDLE_FILES = {"packet": "packet.pdf", "captions": "captions.vtt"}


class RecordingNotShownError(ValueError):
    """The website has not confirmed the recording that this item belongs to."""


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
            job_id TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (meeting_id, kind, sequence)
        )""")
        # ``job_id`` is random, so a queue that is restored from a backup never
        # gives it to another job.  It is empty for jobs from before it existed.
        if "job_id" not in {column["name"] for column in db.execute("PRAGMA table_info(jobs)")}:
            try:
                db.execute("ALTER TABLE jobs ADD COLUMN job_id TEXT NOT NULL DEFAULT ''")
            except sqlite3.OperationalError as exc:
                if "duplicate column" not in str(exc):  # Another thread was first.
                    raise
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

    def enqueue(self, manifest, actor, approval=None, artifact=None, *, after=None):
        """Queue one item. With ``after``, only if that number is still the newest; else None."""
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
                if kind in ATTACHED and manifest["action"] == "publish":
                    require_shown_recording(db, meeting_id, manifest["release_sha256"])
                prior = db.execute("""SELECT * FROM jobs WHERE meeting_id=? AND kind=?
                    ORDER BY sequence DESC LIMIT 1""", (meeting_id, kind)).fetchone()
                if after is not None and (prior is None or prior["sequence"] != after):
                    return None
                # Only a file that still waits is not queued twice.  Everything
                # else goes to the website again: after a restore of the host or
                # the website, this queue cannot know what residents see.
                if (prior and prior["digest"] == digest and manifest["action"] != "withdraw"
                        and prior["state"] in ("queued", "retrying")):
                    return job_status(prior)
                sequence = prior["sequence"] + 1 if prior else 1
                os.replace(staged, final)
                staged = None
                db.execute("""INSERT INTO jobs
                    (meeting_id,kind,sequence,digest,blob,actor,approval,created_at,action,state,job_id)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (meeting_id, kind, sequence, digest, name, actor, approval, int(time.time()),
                     manifest["action"], "queued", uuid4().hex))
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

    def recordings(self):
        """The newest job of each recording and described copy, and the file that the website has."""
        with closing(self.connect()) as db:
            rows = db.execute("""SELECT j.*, (SELECT sent.artifact FROM publication_sent sent
                JOIN publication_sequence last ON last.meeting_id=sent.meeting_id AND last.kind=sent.kind
                AND last.sequence=sent.sequence WHERE sent.meeting_id=j.meeting_id AND sent.kind=j.kind) AS shown
                FROM jobs j WHERE j.kind IN ('recording','described') AND NOT EXISTS (SELECT 1 FROM jobs newer
                WHERE newer.meeting_id=j.meeting_id AND newer.kind=j.kind AND newer.sequence>j.sequence)
                ORDER BY j.created_at""").fetchall()
        return [dict(row) for row in rows]

    def shown_recording(self, meeting_id):
        """The SHA-256 of the recording that residents see now."""
        with closing(self.connect()) as db:
            shown = db.execute(SHOWN, (str(meeting_id),)).fetchone()
            if not shown or not shown["artifact"]:
                raise RecordingNotShownError
            require_shown_recording(db, str(meeting_id), shown["artifact"])
        return shown["artifact"]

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

    def count_named_item(self, job, response):
        """Count a number as accepted if the website names an item that this queue sent.

        The website names the number, the digest and the job that it has.  All
        three must belong to one job of this stream that this queue noted before
        sending; then only its reply was lost.  The number and the digest are
        not enough: two withdrawals of one item have the same bytes.  Nothing is
        guessed: an unknown job, or an older website that names nothing, leaves
        the refusal as it is.
        """
        named = named_item(response)
        if named is None:
            return False
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            sent = db.execute("""SELECT jobs.*, sent.artifact FROM publication_sent sent JOIN jobs
                ON jobs.meeting_id=sent.meeting_id AND jobs.kind=sent.kind AND jobs.sequence=sent.job
                WHERE sent.meeting_id=? AND sent.kind=? AND sent.sequence=? AND jobs.digest=?
                AND jobs.job_id<>''""", (job["meeting_id"], job["kind"], *named[:2])).fetchall()
            sent = next((row for row in sent if publisher_handoff.correlation_id(row) == named[2]), None)
            if not sent:
                return False
            record_accepted(db, job["meeting_id"], job["kind"], named[0], sent["artifact"])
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
        except website_pause.WebsitePausedError as exc:
            self.finish(job, "retrying", str(exc))
            return
        except (ValueError, OSError, UnicodeError):
            self.handoff_failed(job, "Portal destination or service credential is unavailable")
            self.finish(job, "retrying", "Portal destination or service credential is unavailable")
            return
        if not path.is_file():
            self.fail(job, "rejected", "Approved outbound bundle is missing")
            return
        try:
            artifact = bundle_artifact(path)
        except OSError:
            self.fail(job, "retrying", "The saved copy of this item cannot be read now")
            return
        except UNREADABLE_BUNDLE:
            self.fail(job, "rejected", DAMAGED_BUNDLE)
            return
        # A second try happens only when the website names an item of ours.
        if not self.send(job, path, artifact, origin, token):
            self.send(job, path, artifact, origin, token, last=True)

    def fail(self, job, state, message):
        self.handoff_failed(job, message)
        self.finish(job, state, message)

    def send(self, job, path, artifact, origin, token, last=False):
        """Send once.  False means: the website has our earlier item, send again with the next number."""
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
            if not intact(path, job["digest"]):
                self.fail(job, "rejected", DAMAGED_BUNDLE)
                return True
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
        if not last and self.count_named_item(job, response):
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
            message = refusal(job["kind"], response) if intact(path, job["digest"]) else DAMAGED_BUNDLE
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
                    try:
                        self.deliver(job)
                    except (OSError, sqlite3.Error):
                        raise
                    except Exception:
                        # One item must never stop the others.  It waits for its next try.
                        LOG.exception("A website publication failed in a way that is not known")
                        self.finish(job, "retrying", "This item could not be sent. Ask city IT to read the host log")
                    continue
            except (OSError, sqlite3.Error):
                LOG.warning("Townlight publication queue is unavailable; will retry")
            stop.wait(2)


SHOWN = """SELECT sent.artifact FROM publication_sent sent JOIN publication_sequence last
    ON last.meeting_id=sent.meeting_id AND last.kind=sent.kind AND last.sequence=sent.sequence
    WHERE sent.meeting_id=? AND sent.kind='recording'"""


def require_shown_recording(db, meeting_id, release_sha256):
    """Captions and a described copy wait until the website has confirmed their exact recording."""
    recording = db.execute("""SELECT action, state FROM jobs WHERE meeting_id=? AND kind='recording'
        ORDER BY sequence DESC LIMIT 1""", (meeting_id,)).fetchone()
    shown = db.execute(SHOWN, (meeting_id,)).fetchone()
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
        db.execute("""UPDATE jobs SET state='stale' WHERE meeting_id=? AND kind IN ('captions','described')
            AND action='publish' AND state IN ('queued','retrying','delivered')
            AND substr(approval,-64)<>?""", (meeting_id, artifact))


def bundle_artifact(path):
    """The SHA-256 of the file in a bundle, or "" for a withdrawal."""
    with zipfile.ZipFile(path) as bundle:
        return json.loads(bundle.read("manifest.json")).get("artifact_sha256", "")


def reply_body(response):
    try:
        return response.json()
    except (AttributeError, ValueError):
        return None


def intact(path, digest):
    """Say if a saved bundle still has the bytes that were approved."""
    try:
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == digest
    except OSError:
        return True  # Not readable now is not the same as damaged.


def named_item(response):
    """The number, digest and job that the website says it has, only from a "conflict" answer."""
    body = reply_body(response)
    if response.status_code != 409 or not isinstance(body, dict) or body.get("status") != "conflict":
        return None
    sequence, digest = body.get("current_sequence"), body.get("current_digest")
    if (type(sequence) is not int or not 0 < sequence < 2**63
            or not isinstance(digest, str) or not SHA256.fullmatch(digest)):
        return None
    return sequence, digest, body.get("current_correlation_id")


def refusal(kind, response):
    """Say in our own words why the website refused; its text is never repeated."""
    body = reply_body(response)
    body = body if isinstance(body, dict) else {}
    status, detail = body.get("status"), body.get("detail")
    if kind == "captions" and response.status_code == 400 and detail == "Invalid publication identity":
        # A website from before captions answers any kind that it does not know this way.
        return ("This city website cannot show captions yet. Ask city IT to update the website. "
                "Then send the captions again.")
    if kind == "described" and response.status_code == 400 and detail == "Invalid publication identity":
        return ("This city website cannot show a copy with audio description yet. Ask city IT to update the "
                "website. Then send the copy again.")
    if kind == "captions" and response.status_code == 400 and detail == "Invalid publication bundle":
        return ("This city website did not accept the captions. It may be too old to take their language. "
                "Ask city IT to update the website. Then send the captions again.")
    if response.status_code == 400 and str(detail).startswith("Captions refused."):
        return "The city website did not accept this captions file. Make the file again, then send it again."
    if response.status_code == 409 and status == "recording_mismatch":
        item = "these captions" if kind == "captions" else "this described copy"
        return (f"The city website shows a different recording, or none. Send the recording for {item} "
                "first. Then send this item again.")
    if response.status_code == 409 and status == "nothing_to_withdraw":
        return "The city website never had this item, so there is nothing to withdraw."
    named = named_item(response)
    if named:
        return (f"The city website has a version of this item that this queue does not recognise "
                f"(number {named[0]}, file {named[1][:12]}). Look at the item on the website, and ask city IT "
                "before you send it again.")
    if response.status_code == 409 and (status == "conflict" or detail == SEQUENCE_CONFLICT):
        # Before it had names, the website gave one answer for two things: a taken
        # number, and a withdrawal of an article that it never had.
        return ("The city website refused this item, and is too old to say why. It may have another version of "
                "this item, or may never have had it. Look at the item on the website. Ask city IT to update "
                "the website, then send or withdraw the item again.")
    if response.status_code == 409 and status == "sequence_gap":
        last = body.get("current_sequence")
        number = f" (the website has number {last})" if type(last) is int and 0 <= last < 2**63 else ""
        return (f"The city website and this queue do not agree on the next number of this item{number}. "
                "Look at the item on the website, and ask city IT before you send it again.")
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
    website_pause.refuse_while_paused()
    return origin, token
