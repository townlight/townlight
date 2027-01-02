# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""A copy that staff withdraw in Records also leaves the city website. Made-up data only."""
import hashlib
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from townlight_runtime.publisher_queue import PublisherQueue
from townlight_runtime.website_takeback import WebsiteTakeBack


class Town:
    def __init__(self, root):
        self.root = root
        self.queue = PublisherQueue(root / "profile")
        self.engine = create_engine(f"sqlite:///{root / 'records.sqlite3'}")
        with self.engine.begin() as db:
            db.execute(text("CREATE TABLE request_release_copies (id TEXT, sha256 TEXT)"))
            db.execute(text("CREATE TABLE release_copy_reuse"
                            " (copy_id TEXT, audience TEXT, decided_by TEXT, decided_at INTEGER)"))
        self.takeback = WebsiteTakeBack(self.queue, self.engine)

    def copy(self, contents):
        copy_id, sha256 = str(uuid4()), hashlib.sha256(contents).hexdigest()
        with self.engine.begin() as db:
            db.execute(text("INSERT INTO request_release_copies VALUES (:id, :sha)"), {"id": copy_id, "sha": sha256})
        return copy_id

    def answer(self, copy_id, audience):
        with self.engine.begin() as db:
            db.execute(text("DELETE FROM release_copy_reuse WHERE copy_id=:id"), {"id": copy_id})
            db.execute(text("INSERT INTO release_copy_reuse VALUES (:id, :who, 'clerk-2', 1)"),
                       {"id": copy_id, "who": audience})

    def publish(self, meeting, copy_id, contents):
        file = self.root / "release.bin"
        file.write_bytes(contents)
        sha256 = hashlib.sha256(contents).hexdigest()
        self.queue.enqueue({"version": 2, "meeting_id": meeting, "kind": "recording", "action": "publish",
                            "artifact_sha256": sha256, "artifact_size": len(contents)}, "clerk-1", copy_id, file)
        return sha256

    def arrive(self, meeting, sequence, sha256):
        """The website took the newest job."""
        job = self.queue.next_job()
        assert job["meeting_id"] == meeting
        self.queue.mark_sent(job, sequence, sha256)
        self.queue.confirm(job, sequence, sha256)

    def newest(self, meeting):
        return self.queue.status(meeting)[0]


@pytest.fixture
def town(tmp_path):
    made = Town(tmp_path)
    yield made
    made.engine.dispose()


def test_a_withdrawn_copy_leaves_the_website_one_time(town):
    meeting, other = str(uuid4()), str(uuid4())
    copy, kept = town.copy(b"first"), town.copy(b"second")
    town.arrive(meeting, 1, town.publish(meeting, copy, b"first"))
    town.arrive(other, 1, town.publish(other, kept, b"second"))
    town.answer(copy, "requester_only")
    assert town.takeback.run_once() == []

    town.answer(copy, "withdrawn")
    assert town.takeback.run_once() == [meeting]
    assert (town.newest(meeting)["action"], town.newest(meeting)["state"]) == ("withdraw", "queued")
    assert town.queue.next_job()["actor"] == "clerk-2"
    assert town.takeback.run_once() == []
    assert town.newest(other)["action"] == "publish"


def test_the_same_file_of_another_request_leaves_too(town):
    meeting = str(uuid4())
    shown, twin = town.copy(b"same"), town.copy(b"same")
    town.arrive(meeting, 1, town.publish(meeting, shown, b"same"))
    town.answer(twin, "withdrawn")
    assert town.takeback.run_once() == [meeting]


def test_a_withdrawn_described_copy_leaves_and_the_recording_stays(town):
    meeting, main, described = str(uuid4()), town.copy(b"main"), town.copy(b"told")
    shown = town.publish(meeting, main, b"main")
    town.arrive(meeting, 1, shown)
    file = town.root / "told.bin"
    file.write_bytes(b"told")
    town.queue.enqueue({"version": 2, "meeting_id": meeting, "kind": "described", "action": "publish",
                        "release_sha256": shown, "media_type": "video/mp4", "artifact_size": 4,
                        "artifact_sha256": hashlib.sha256(b"told").hexdigest()},
                       "clerk-1", f"{described} {shown}", file)
    town.answer(described, "withdrawn")
    assert town.takeback.run_once() == [meeting]
    newest = {row["kind"]: row["action"] for row in town.queue.status(meeting)}
    assert newest == {"described": "withdraw", "recording": "publish"}


def test_a_copy_that_still_waits_is_never_sent(town):
    meeting, copy = str(uuid4()), town.copy(b"waiting")
    town.publish(meeting, copy, b"waiting")
    town.answer(copy, "withdrawn")
    assert town.takeback.run_once() == [meeting]
    assert town.queue.next_job()["action"] == "withdraw"


def test_a_good_new_copy_replaces_the_withdrawn_one_without_a_gap(town):
    meeting, old, new = str(uuid4()), town.copy(b"old"), town.copy(b"new")
    town.arrive(meeting, 1, town.publish(meeting, old, b"old"))
    town.publish(meeting, new, b"new")
    town.answer(old, "withdrawn")
    assert town.takeback.run_once() == []
    # The website refuses the new copy, so it still shows the old one.
    town.queue.finish(town.queue.next_job(), "rejected", "No")
    assert town.takeback.run_once() == [meeting]


def test_a_newer_choice_of_a_clerk_wins(town):
    meeting, copy, new = str(uuid4()), town.copy(b"old"), town.copy(b"new")
    town.publish(meeting, copy, b"old")
    seen = town.queue.recordings()
    town.publish(meeting, new, b"new")
    town.answer(copy, "withdrawn")
    town.queue.recordings = lambda: seen
    assert town.takeback.run_once() == []
    assert town.newest(meeting)["action"] == "publish"
