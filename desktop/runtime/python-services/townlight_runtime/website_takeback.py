# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Take a recording, or its copy with audio description, off the city website when staff withdraw its released copy in Records.

"Withdrawn" in Records means that nobody may have the file. The website copy has to
go too, and not only when somebody remembers to press a second button. This reads
the saved answers again and again, so a restart or an outage loses nothing.
"""
import logging
import sqlite3
import threading

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

LOG = logging.getLogger(__name__)
EVERY_SECONDS = 15

# One file can be the released copy of more than one request. The file counts.
_STOPPED = text("""
    SELECT same.id AS copy_id, same.sha256 AS sha256, answer.decided_by AS decided_by
    FROM release_copy_reuse answer
    JOIN request_release_copies stopped ON stopped.id = answer.copy_id
    JOIN request_release_copies same ON same.sha256 = stopped.sha256
    WHERE answer.audience = 'withdrawn'
    ORDER BY answer.decided_at
""")


class WebsiteTakeBack:
    def __init__(self, queue, engine):
        self.queue, self.engine = queue, engine

    def run_once(self):
        """Queue a withdrawal for each withdrawn recording. Returns the meetings."""
        recordings = self.queue.recordings()
        if not recordings:
            return []
        with self.engine.connect() as connection:
            rows = connection.execute(_STOPPED).all()
        copies = {str(row.copy_id): str(row.decided_by) for row in rows}
        files = {row.sha256: str(row.decided_by) for row in rows}
        taken = []
        for job in recordings:
            # The website still shows the earlier file when it refused the newest one.
            person = files.get(job["shown"]) if job["state"] == "rejected" else copies.get(
                (job["approval"] or "").split(" ")[0])
            if job["action"] != "publish" or person is None:
                continue
            manifest = {"version": 2, "meeting_id": job["meeting_id"], "kind": job["kind"], "action": "withdraw"}
            if self.queue.enqueue(manifest, person, after=job["sequence"]):
                taken.append(job["meeting_id"])
        return taken

    def run(self, stop: threading.Event):
        while not stop.is_set():
            try:
                self.run_once()
            except (SQLAlchemyError, sqlite3.Error, OSError):
                LOG.warning("Townlight could not look for withdrawn recordings; will retry")
            except Exception:
                LOG.exception("Townlight could not take a withdrawn recording off the website; will retry")
            stop.wait(EVERY_SECONDS)
