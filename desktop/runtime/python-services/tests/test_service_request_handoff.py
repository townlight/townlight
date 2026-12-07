# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The 311 archive handoff records each delivery in Core's handoff store.

Needs the disposable PostgreSQL the shared ``postgres_env`` fixture expects in
``TOWNLIGHT_311_TEST_DATABASE_URL``; ``DATABASE_URL`` points at the same
database so the runtime can open Core's store.  The suite proves:

* the first handoff writes one Records request and one delivered handoff;
* an exact retry returns the first receipt and adds no Records row;
* a new archive digest makes a new handoff;
* without the handoff store the old advisory-lock path still works;
* strict spine mode refuses to hand off without the store;
* a Records request made before the upgrade is found and not duplicated.
"""

from __future__ import annotations

import base64
import hashlib
import os
import sys
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

os.environ.setdefault("TESTING", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_service_request_postgres import (  # noqa: E402,F401
    _create_request,
    postgres_env,
)
from townlight_records.models.records_files import RequestFileEvidence  # noqa: E402
from townlight_records.models.request import RecordsRequest  # noqa: E402
from townlight_runtime import service_request_handoff, spine_status  # noqa: E402
from townlight_runtime.service_requests import SERVICE_REQUESTS_PREFIX  # noqa: E402

PG_URL = os.environ.get("TOWNLIGHT_311_TEST_DATABASE_URL")
TABLES = ("townlight_core_handoff_receipts", "townlight_core_handoffs")


@pytest.fixture(autouse=True)
def handoff_store(postgres_env, monkeypatch):  # noqa: F811
    """Point the runtime at the test database and clear the handoff tables."""

    monkeypatch.setenv("DATABASE_URL", PG_URL)
    monkeypatch.delenv(spine_status.STRICT_ENV, raising=False)
    engine = sa.create_engine(PG_URL)
    try:
        with engine.begin() as connection:
            connection.execute(sa.text("TRUNCATE TABLE " + ", ".join(TABLES) + " CASCADE"))
    finally:
        engine.dispose()
    service_request_handoff.reset()
    spine_status.reset()
    yield
    service_request_handoff.reset()
    spine_status.reset()


def _prepare(client: TestClient) -> tuple[str, int, str]:
    """Create a 311 request with one attachment and return its archive facts."""

    request = _create_request(
        client,
        marker=uuid4().hex[:10],
        description="Attachment-backed 311 record.",
        address="1 Public Way",
    )
    request_id = request["id"]
    photo = b"\x89PNG\r\n\x1a\n" + uuid4().bytes
    attached = client.post(
        f"{SERVICE_REQUESTS_PREFIX}/requests/{request_id}/attachments",
        json={
            "expected_revision": request["revision"],
            "name": "photo.png",
            "media_type": "image/png",
            "content_base64": base64.b64encode(photo).decode("ascii"),
            "public": False,
        },
    )
    assert attached.status_code == 201, attached.text

    current = client.get(f"{SERVICE_REQUESTS_PREFIX}/requests/{request_id}")
    assert current.status_code == 200, current.text
    revision = current.json()["revision"]
    archive = client.get(f"{SERVICE_REQUESTS_PREFIX}/requests/{request_id}/archive")
    assert archive.status_code == 200, archive.text
    return request_id, revision, hashlib.sha256(archive.content).hexdigest()


def _handoff(client: TestClient, request_id: str, revision: int, digest: str):
    return client.post(
        f"{SERVICE_REQUESTS_PREFIX}/requests/{request_id}/records",
        json={
            "expected_revision": revision,
            "expected_sha25664": digest,
            "confirm": True,
        },
    )


def _rows() -> list[dict]:
    engine = sa.create_engine(PG_URL)
    try:
        with engine.connect() as connection:
            return list(
                connection.execute(
                    sa.text(
                        "SELECT h.source_id, h.source_revision, h.approval_ref, "
                        "h.correlation_id, h.idempotency_key, h.status, r.receipt_json "
                        "FROM townlight_core_handoffs h "
                        "LEFT JOIN townlight_core_handoff_receipts r "
                        "USING (scope_id, handoff_id) "
                        "WHERE h.scope_id = '311' ORDER BY h.created_at, h.handoff_id"
                    )
                ).mappings()
            )
    finally:
        engine.dispose()


def _records(engine, identity: str) -> list[RecordsRequest]:
    with Session(engine) as session:
        return list(
            session.scalars(
                select(RecordsRequest).where(RecordsRequest.desktop_id == identity)
            )
        )


def test_first_handoff_records_one_request_and_one_receipt(postgres_env):  # noqa: F811
    client = TestClient(postgres_env["app"])
    request_id, revision, digest = _prepare(client)

    handoff = _handoff(client, request_id, revision, digest)

    assert handoff.status_code == 200, handoff.text
    first = handoff.json()
    assert first["sha256"] == digest
    assert first["tracking"]
    assert first["path"] == f"/records?request_id={first['records_request_id']}"

    identity = f"311-archive:{request_id}:{digest}"
    rows = _rows()
    assert len(rows) == 1
    row = rows[0]
    assert row["source_id"] == request_id
    assert row["source_revision"] == revision
    assert row["correlation_id"] == f"311-archive:{request_id}"
    assert row["idempotency_key"] == identity
    assert row["approval_ref"] == f"{postgres_env['admin'].id}:local-admin"
    assert row["status"] == "delivered"
    assert row["receipt_json"] == {
        "records_request_id": first["records_request_id"],
        "tracking": first["tracking"],
        "attachment_id": first["attachment_id"],
        "sha256": digest,
        "size": first["size"],
    }

    records = _records(postgres_env["engine"], identity)
    assert len(records) == 1
    assert str(records[0].id) == first["records_request_id"]
    assert records[0].desktop_id == identity


def test_exact_retry_returns_the_first_receipt_and_adds_no_row(postgres_env):  # noqa: F811
    client = TestClient(postgres_env["app"])
    request_id, revision, digest = _prepare(client)

    first = _handoff(client, request_id, revision, digest)
    assert first.status_code == 200, first.text

    retry = _handoff(client, request_id, revision, digest)

    assert retry.status_code == 200, retry.text
    assert retry.json() == first.json()
    assert len(_rows()) == 1
    identity = f"311-archive:{request_id}:{digest}"
    assert len(_records(postgres_env["engine"], identity)) == 1

    with Session(postgres_env["engine"]) as session:
        attachments = session.scalar(
            select(func.count())
            .select_from(RequestFileEvidence)
            .where(
                RequestFileEvidence.original_path
                == f"townlight311-archive:{request_id}:{digest}"
            )
        )
    assert attachments == 1


def test_a_new_digest_makes_a_new_handoff(postgres_env):  # noqa: F811
    client = TestClient(postgres_env["app"])
    request_id, revision, digest = _prepare(client)
    first = _handoff(client, request_id, revision, digest)
    assert first.status_code == 200, first.text

    extra = b"\x89PNG\r\n\x1a\n" + uuid4().bytes
    attached = client.post(
        f"{SERVICE_REQUESTS_PREFIX}/requests/{request_id}/attachments",
        json={
            "expected_revision": revision,
            "name": "extra.png",
            "media_type": "image/png",
            "content_base64": base64.b64encode(extra).decode("ascii"),
            "public": False,
        },
    )
    assert attached.status_code == 201, attached.text
    current = client.get(f"{SERVICE_REQUESTS_PREFIX}/requests/{request_id}")
    new_revision = current.json()["revision"]
    archive = client.get(f"{SERVICE_REQUESTS_PREFIX}/requests/{request_id}/archive")
    new_digest = hashlib.sha256(archive.content).hexdigest()
    assert new_digest != digest

    second = _handoff(client, request_id, new_revision, new_digest)

    assert second.status_code == 200, second.text
    assert second.json()["sha256"] == new_digest
    assert second.json()["records_request_id"] != first.json()["records_request_id"]
    rows = _rows()
    assert len(rows) == 2
    assert {row["idempotency_key"] for row in rows} == {
        f"311-archive:{request_id}:{digest}",
        f"311-archive:{request_id}:{new_digest}",
    }
    first_identity = f"311-archive:{request_id}:{digest}"
    second_identity = f"311-archive:{request_id}:{new_digest}"
    assert len(_records(postgres_env["engine"], first_identity)) == 1
    assert len(_records(postgres_env["engine"], second_identity)) == 1


def test_without_the_handoff_store_the_old_path_works(
    postgres_env, monkeypatch  # noqa: F811
):
    calls: list[tuple[str, str]] = []
    real_fallback = spine_status.record_fallback

    def capture(scope: str, backend: str, missing: str) -> None:
        calls.append((scope, backend))
        real_fallback(scope, backend, missing)

    monkeypatch.setattr(spine_status, "record_fallback", capture)
    monkeypatch.setitem(sys.modules, "townlight_core.handoff", None)
    service_request_handoff.reset()
    client = TestClient(postgres_env["app"])
    request_id, revision, digest = _prepare(client)

    handoff = _handoff(client, request_id, revision, digest)

    identity = f"311-archive:{request_id}:{digest}"
    assert handoff.status_code == 200, handoff.text
    assert len(_records(postgres_env["engine"], identity)) == 1
    assert _rows() == []
    assert ("service_request_handoff", "sqlite") in calls


def test_strict_mode_refuses_the_fallback(postgres_env, monkeypatch):  # noqa: F811
    monkeypatch.setitem(sys.modules, "townlight_core.handoff", None)
    service_request_handoff.reset()
    client = TestClient(postgres_env["app"])
    request_id, revision, digest = _prepare(client)

    monkeypatch.setenv(spine_status.STRICT_ENV, "1")
    handoff = _handoff(client, request_id, revision, digest)

    identity = f"311-archive:{request_id}:{digest}"
    assert handoff.status_code == 503, handoff.text
    assert _records(postgres_env["engine"], identity) == []
    assert _rows() == []


def test_a_request_made_before_the_upgrade_is_found_and_not_duplicated(
    postgres_env, monkeypatch  # noqa: F811
):
    client = TestClient(postgres_env["app"])
    request_id, revision, digest = _prepare(client)
    identity = f"311-archive:{request_id}:{digest}"

    # The pre-upgrade route attached the archive with no handoff row.
    monkeypatch.setitem(sys.modules, "townlight_core.handoff", None)
    service_request_handoff.reset()
    before = _handoff(client, request_id, revision, digest)
    assert before.status_code == 200, before.text
    assert _rows() == []

    # After the upgrade the first handoff record learns the row already exists.
    monkeypatch.delitem(sys.modules, "townlight_core.handoff", raising=False)
    service_request_handoff.reset()
    after = _handoff(client, request_id, revision, digest)

    assert after.status_code == 200, after.text
    assert after.json() == before.json()
    records = _records(postgres_env["engine"], identity)
    assert len(records) == 1
    assert records[0].desktop_id == identity
    rows = _rows()
    assert len(rows) == 1
    assert rows[0]["idempotency_key"] == identity
    assert rows[0]["status"] == "delivered"
