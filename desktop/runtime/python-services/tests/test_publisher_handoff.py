# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The portal publisher queue records deliveries in Core's durable handoff store.

Needs a disposable PostgreSQL database in ``TOWNLIGHT_RUNTIME_TEST_PG_URL``;
every test skips otherwise.  The suite proves:

* the same job enqueued twice records exactly one handoff;
* a delivered job retried returns the first receipt and the sender is not
  called a second time;
* a failed job can be retried;
* without the handoff store the old SQLite queue path works and the spine
  status says ``sqlite``;
* strict spine mode refuses to publish when the handoff store is missing.
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
from pathlib import Path

import httpx
import pytest
import sqlalchemy as sa

os.environ.setdefault("TESTING", "1")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "portal.settings")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from townlight_runtime import (  # noqa: E402
    publication_signing,
    publisher_handoff,
    publisher_queue,
    spine_status,
)

PG_URL = os.environ.get("TOWNLIGHT_RUNTIME_TEST_PG_URL")

pytestmark = pytest.mark.skipif(
    not PG_URL,
    reason="TOWNLIGHT_RUNTIME_TEST_PG_URL is not set; these tests need a disposable "
    "PostgreSQL database for upgrade_to_head()",
)

ARTIFACT = b"%PDF-1.7\nfictional packet\n"
MEETING = "m-handoff"
TABLES = ("townlight_core_handoff_receipts", "townlight_core_handoffs")


@pytest.fixture(scope="session", autouse=True)
def _core_schema():
    engine = sa.create_engine(PG_URL)
    try:
        with engine.connect() as connection:
            present = connection.execute(
                sa.text("SELECT to_regclass('townlight_core_handoffs')")
            ).scalar()
        if present is not None:
            return
        from townlight_core.migrations.runner import upgrade_to_head

        previous = os.environ.get("DATABASE_URL")
        os.environ["DATABASE_URL"] = PG_URL
        try:
            upgrade_to_head()
        finally:
            if previous is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = previous
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def _handoff_tables(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", PG_URL)
    monkeypatch.delenv(spine_status.STRICT_ENV, raising=False)
    engine = sa.create_engine(PG_URL)
    try:
        with engine.begin() as connection:
            connection.execute(sa.text("TRUNCATE TABLE " + ", ".join(TABLES) + " CASCADE"))
    finally:
        engine.dispose()
    spine_status.reset()
    publisher_handoff.reset()
    yield
    publisher_handoff.reset()
    spine_status.reset()


@pytest.fixture(autouse=True)
def portal_credentials(tmp_path, monkeypatch):
    token_file = tmp_path / "publisher-token"
    token_file.write_text("A" * 43, encoding="ascii")
    monkeypatch.setenv("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN", "https://portal.example")
    monkeypatch.setenv("TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE", str(token_file))
    monkeypatch.delenv(publication_signing.KEY_FILE_ENV, raising=False)
    publication_signing.reset()
    yield
    publication_signing.reset()


class FakeResponse:
    status_code = 200

    def __init__(self, payload=None, error=None):
        self.payload = {"status": "applied"} if payload is None else payload
        self.error = error

    def json(self):
        if self.error is not None:
            raise self.error
        return self.payload


class Sender:
    """Stand-in for httpx.Client that records each delivery it is asked to make."""

    def __init__(self):
        self.calls = []
        self.error = None
        self.response = FakeResponse()

    def client(self, **kwargs):
        return _Client(self, **kwargs)


class _Client:
    def __init__(self, sender, **kwargs):
        self.sender = sender

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def post(self, endpoint, content=b"", headers=None):
        self.sender.calls.append({"endpoint": endpoint, "headers": dict(headers or {})})
        if self.sender.error is not None:
            raise self.sender.error
        return self.sender.response


@pytest.fixture()
def sender(monkeypatch):
    recorder = Sender()
    monkeypatch.setattr(publisher_queue.httpx, "Client", recorder.client)
    return recorder


def make_bundle(directory, artifact=ARTIFACT, meeting=MEETING, kind="packet", action="publish"):
    data = {
        "version": 2, "kind": kind, "action": action, "meeting_id": meeting,
        "title": "Fictional packet", "scheduled_start": "2026-12-03T18:00:00+00:00",
        "artifact_sha256": hashlib.sha256(artifact).hexdigest(),
        "artifact_size": len(artifact), "agenda": "", "index": [],
    }
    artifact_path = directory / "artifact.bin"
    artifact_path.write_bytes(artifact)
    return data, artifact_path


def enqueue(queue, directory, **kwargs):
    data, artifact_path = make_bundle(directory, **kwargs)
    queue.enqueue(data, "fictional-clerk", artifact=artifact_path)
    return queue.next_job()


def handoff_rows():
    engine = sa.create_engine(PG_URL)
    try:
        with engine.connect() as connection:
            return connection.execute(
                sa.text(
                    "SELECT source_id, source_revision, approval_ref, correlation_id, "
                    "idempotency_key, status FROM townlight_core_handoffs "
                    "WHERE scope_id = 'portal' ORDER BY created_at"
                )
            ).mappings().all()
    finally:
        engine.dispose()


def stored_receipt(job):
    engine = sa.create_engine(PG_URL)
    try:
        with engine.connect() as connection:
            return connection.execute(
                sa.text(
                    "SELECT r.receipt_json FROM townlight_core_handoff_receipts r "
                    "JOIN townlight_core_handoffs h USING (scope_id, handoff_id) "
                    "WHERE h.scope_id = 'portal' AND h.idempotency_key = :key"
                ),
                {"key": publisher_handoff.idempotency_key(job)},
            ).scalar()
    finally:
        engine.dispose()


def test_enqueue_twice_records_one_handoff(tmp_path, sender):
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)
    data, artifact_path = make_bundle(tmp_path)
    queue.enqueue(data, "fictional-clerk", artifact=artifact_path)

    rows = handoff_rows()
    assert len(rows) == 1
    row = rows[0]
    assert row["source_id"] == f"{MEETING}:packet"
    assert row["source_revision"] == job["sequence"] == 1
    assert row["approval_ref"] == "fictional-clerk"
    assert re.fullmatch("[0-9a-f]{32}", job["job_id"])
    assert row["correlation_id"] == f"portal:{MEETING}:packet:1:{job['job_id']}"
    assert row["idempotency_key"] == (
        f"{MEETING}:packet:1:{job['digest']}:{job['job_id']}"
    )
    assert row["status"] == "pending"
    assert sender.calls == []


def test_delivered_job_retry_returns_the_first_receipt(tmp_path, sender):
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)

    queue.deliver(job)

    assert len(sender.calls) == 1
    assert queue.status(MEETING)[0]["state"] == "delivered"
    first = stored_receipt(job)
    assert first is not None
    assert first["status"] == "applied"
    assert [row["status"] for row in handoff_rows()] == ["delivered"]

    queue.deliver(job)

    assert len(sender.calls) == 1
    assert publisher_handoff.adapter().already_delivered(job) == first
    assert [row["status"] for row in handoff_rows()] == ["delivered"]


def test_an_equal_job_after_a_restored_queue_is_sent(tmp_path, sender):
    """The receipt of the lost job must not answer for the new one, even with the same number and bytes."""
    first = enqueue(publisher_queue.PublisherQueue(tmp_path / "profile"), tmp_path)
    publisher_queue.PublisherQueue(tmp_path / "profile").deliver(first)
    restored = publisher_queue.PublisherQueue(tmp_path / "restored")
    again = enqueue(restored, tmp_path)
    assert (again["sequence"], again["digest"]) == (first["sequence"], first["digest"])

    restored.deliver(again)

    assert len(sender.calls) == 2
    assert restored.status(MEETING)[0]["state"] == "delivered"


def test_delivery_sends_the_correlation_id_and_stores_the_portal_receipt(tmp_path, sender):
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)
    receipt = {
        "receipt_id": "3f1c1d1e-0000-4000-8000-000000000001",
        "correlation_id": publisher_handoff.correlation_id(job),
        "meeting_id": MEETING,
        "kind": "packet",
        "sequence": job["sequence"],
        "digest": job["digest"],
        "state": "accepted",
    }
    sender.response = FakeResponse(receipt)

    queue.deliver(job)

    assert sender.calls[0]["headers"]["X-Townlight-Correlation-Id"] == (
        publisher_handoff.correlation_id(job)
    )
    assert stored_receipt(job) == receipt
    assert queue.status(MEETING)[0]["state"] == "delivered"


def test_an_old_portal_without_json_still_marks_the_job_delivered(tmp_path, sender):
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)
    sender.response = FakeResponse(error=ValueError("no JSON body"))

    queue.deliver(job)

    assert queue.status(MEETING)[0]["state"] == "delivered"
    first = stored_receipt(job)
    assert first is not None
    assert first["status"] == "applied"


def test_a_failed_job_can_be_retried(tmp_path, sender):
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)

    sender.error = httpx.ConnectError("portal unreachable")
    queue.deliver(job)

    assert [row["status"] for row in handoff_rows()] == ["failed"]
    assert queue.status(MEETING)[0]["state"] == "retrying"

    sender.error = None
    queue.deliver(job)

    assert len(sender.calls) == 2
    assert [row["status"] for row in handoff_rows()] == ["delivered"]
    assert queue.status(MEETING)[0]["state"] == "delivered"


def test_without_the_handoff_store_the_old_queue_path_works(tmp_path, sender, monkeypatch):
    monkeypatch.setitem(sys.modules, "townlight_core.handoff", None)
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)

    queue.deliver(job)

    assert len(sender.calls) == 1
    assert queue.status(MEETING)[0]["state"] == "delivered"
    entry = spine_status.status()["publisher_handoff"]
    assert entry["backend"] == "sqlite"
    assert "durable handoff store" in entry["reason"]
    assert handoff_rows() == []


def test_strict_mode_refuses_without_the_handoff_store(tmp_path, sender, monkeypatch):
    monkeypatch.setitem(sys.modules, "townlight_core.handoff", None)
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)

    monkeypatch.setenv(spine_status.STRICT_ENV, "1")
    publisher_handoff.reset()
    queue.deliver(job)

    assert sender.calls == []
    status = queue.status(MEETING)[0]
    assert status["state"] == "retrying"
    assert "Refusing to publish without the durable handoff store" in status["last_error"]
    assert spine_status.STRICT_ENV in status["last_error"]
