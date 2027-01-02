# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""After a restore nothing goes to the city website until a person says so. Made-up data only."""
import hashlib
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from townlight_records.database import get_async_session
from townlight_records.desktop_bridge.request_pile_router import pile_user
from townlight_runtime import publisher_queue, records_website_routes, website_pause
from townlight_runtime.publisher_queue import PublisherQueue, publisher_config
from townlight_runtime.records_website import WebsiteStatus
from townlight_runtime.resident_commands import ResidentCommandPump

CONNECTION = "/desktop/v1/request-pile/website/connection"
RESUME = "/desktop/v1/request-pile/website/resume"


@pytest.fixture
def profile(tmp_path, monkeypatch):
    key = tmp_path / "publisher-token"
    key.write_text("a" * 44, encoding="ascii")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("TOWNLIGHT_PROFILE_ROOT", str(tmp_path))
    monkeypatch.setenv("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN", "https://portal.example")
    monkeypatch.setenv("TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE", str(key))
    (tmp_path / "config").mkdir()
    return tmp_path


def pause(profile):
    # The name and the folder that the desktop app uses at the end of a restore.
    (profile / "config" / "website-paused.json").write_text('{"reason": "restore", "at": 1}\n', encoding="utf-8")


@pytest.fixture
def staff(profile, monkeypatch):
    notes = []

    async def write(**note):
        assert website_pause.pause_file().exists(), "the note comes before the connection"
        notes.append(note)

    monkeypatch.setattr(records_website_routes, "write_audit_log", write)
    app = FastAPI()
    app.include_router(records_website_routes.router)
    app.state.desktop_records_website = WebsiteStatus()
    person = SimpleNamespace(id=uuid4())

    def user(request: records_website_routes.Request):
        request.state.native_role = "clerk"
        return person

    app.dependency_overrides[pile_user] = user
    app.dependency_overrides[get_async_session] = lambda: None
    with TestClient(app) as client:
        yield client, notes, person


def test_no_worker_gets_the_address_or_the_key_after_a_restore(profile):
    assert publisher_config()[0] == "https://portal.example"
    pause(profile)
    with pytest.raises(website_pause.WebsitePausedError):
        publisher_config()
    opened = []
    pump = ResidentCommandPump(SimpleNamespace(), client_factory=lambda **kwargs: opened.append(kwargs))
    with pytest.raises(Exception):  # noqa: B017 - the kind is the pump's own affair
        pump.run_once()
    assert opened == []


def test_an_approved_item_waits_and_is_not_lost(profile, monkeypatch):
    file = profile / "packet.pdf"
    file.write_bytes(b"%PDF-1.7\nApproved")
    meeting, queue = str(uuid4()), PublisherQueue(profile)
    queue.enqueue({"version": 2, "action": "publish", "kind": "packet", "meeting_id": meeting, "title": "Council",
                   "scheduled_start": "2026-11-21T12:00:00-07:00", "agenda": "Public", "index": [],
                   "artifact_sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
                   "artifact_size": file.stat().st_size}, "clerk", "review", file)
    pause(profile)
    sent = []
    monkeypatch.setattr(publisher_queue.PublisherQueue, "send", lambda *args, **kwargs: sent.append(args) or True)
    queue.deliver(queue.next_job())
    newest = queue.status(meeting)[0]
    assert (newest["state"], sent) == ("retrying", [])
    assert "a backup was restored" in newest["last_error"]


def test_a_person_turns_the_connection_on_again(profile, staff):
    client, notes, person = staff
    pause(profile)
    seen = client.get(CONNECTION).json()
    assert (seen["paused"], seen["connected"], seen["origin"]) == (True, False, "")
    assert client.post(RESUME, json={"checked": False}).status_code == 422
    assert client.post(RESUME, json={}).status_code == 422
    assert client.get(CONNECTION).json()["paused"] is True and notes == []

    seen = client.post(RESUME, json={"checked": True}).json()
    assert (seen["paused"], seen["connected"], seen["origin"]) == (False, True, "https://portal.example")
    assert [note["action"] for note in notes] == ["records-website-connected-after-restore"]
    assert notes[0]["user_id"] == person.id
    assert publisher_config()[0] == "https://portal.example"
    # A second press changes nothing and writes no second note.
    assert client.post(RESUME, json={"checked": True}).status_code == 200 and len(notes) == 1


def test_a_missing_address_is_named_before_the_restore(profile, staff, monkeypatch):
    pause(profile)
    monkeypatch.delenv("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN")
    seen = staff[0].get(CONNECTION).json()
    assert seen["paused"] is False and "address" in seen["problem"]
