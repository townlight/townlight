"""Audit-chain coverage for Utilities, Library and Elections staff actions.

Every accepted state change in the three department staff runtimes must append
exactly one row to the Records hash-chained audit log, and a refused action
must append none.  The chain itself is verified with the existing Records
``verify_chain`` after all actions.

The Records audit table is defined with PostgreSQL JSONB/UUID types.  This test
runs on SQLite (no PostgreSQL server is required) and therefore adapts only
those column types and the PostgreSQL advisory-lock helper; the hash computation
in ``write_audit_log`` and the ``verify_chain`` implementation under test are
the real Records code.
"""

from __future__ import annotations

import asyncio
import os
import secrets
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

os.environ.setdefault("TESTING", "true")
os.environ.setdefault("JWT_SECRET", "fictional-department-audit-secret")
os.environ.setdefault("TOWNLIGHT_JWT_SECRET", "fictional-department-audit-secret")

# Local build trees keep the module packages under a sibling ``_src`` folder;
# installed runtimes import them from site-packages.  Add the sibling roots when
# they exist so the module source is found without installing it.
_SRC_ROOT = Path(__file__).resolve().parents[6] / "_src"
for _package in ("core", "utility", "library", "elections", "311", "comms"):
    _candidate = _SRC_ROOT / _package
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import JSON, String, TypeDecorator, create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from civicelections.publication import ElectionPublicationRepository
from civiclibrary.publication import LibraryPublicationRepository
from civicutility.workflow import UtilityWorkflowRepository
from comms_delivery_fixture import make_repo
from townlight_311.workflow import ServiceRequestRepository
from townlight_comms.models import revisions as comms_revisions
from townlight_records.audit import logger as records_audit_logger
from townlight_records.database import get_async_session
from townlight_records.models.audit import AuditLog
from townlight_runtime import elections_staff, library_staff, utilities_staff
from townlight_runtime.communications_sources import _digest
from townlight_runtime.utilities_bridge import UtilitiesRequestBridge

POLICY = {
    "policy_id": "fictional-audit-policy",
    "version": 2,
    "title": "Fictional payment options",
    "text": "Ask the cashier about approved payment options; no payment is processed here.",
    "citation": "Fictional City Utility Payment Policy 7.3",
    "approved": True,
}
BODY = "Ask the city cashier about the approved payment options in the cited policy."
NOTES = "PRIVATE-STAFF-NOTES"


class IsoText(TypeDecorator):
    """Store aware datetimes and UUIDs as ISO text and read them back as text."""

    impl = String(64)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return value.isoformat() if isinstance(value, datetime) else str(value)


class LostResponseBridge:
    """Lose one response after the real 311 transaction commits."""

    def __init__(self, delegate):
        self.delegate = delegate
        self.lost = False

    def read_request(self, principal, request_id):
        return self.delegate.read_request(principal, request_id)

    def post_reply(self, principal, request_id, body, citations, idempotency_key):
        receipt = self.delegate.post_reply(
            principal, request_id, body, citations, idempotency_key
        )
        if not self.lost:
            self.lost = True
            raise TimeoutError("Simulated response loss after the real 311 commit")
        return receipt


class AuditSession:
    """Async facade over a sync SQLAlchemy Session for the audit writer."""

    def __init__(self, session: Session) -> None:
        self._session = session

    async def execute(self, statement):
        return self._session.execute(statement)

    def add(self, entry) -> None:
        self._session.add(entry)

    async def flush(self) -> None:
        self._session.flush()

    async def commit(self) -> None:
        self._session.commit()

    async def rollback(self) -> None:
        self._session.rollback()

    async def refresh(self, entry) -> None:
        self._session.refresh(entry)


def _prepare_audit_table(engine) -> None:
    table = AuditLog.__table__
    table.c.details.type = JSON()
    table.c.user_id.type = IsoText()
    table.c.timestamp.type = IsoText()
    table.create(engine)

    async def sqlite_last_hash(session, *, lock: bool = False) -> str:
        result = await session.execute(
            select(AuditLog.entry_hash).order_by(AuditLog.id.desc()).limit(1)
        )
        return result.scalar_one_or_none() or "0" * 64

    records_audit_logger.get_last_hash = sqlite_last_hash


def _comms_reference(kind: str, item_id: str, snapshot: dict) -> dict:
    return {
        "kind": kind,
        "id": item_id,
        "revision": snapshot["sha256"],
        "sha256": snapshot["sha256"],
        "title": snapshot["content"]["title"],
        "url": f"/desktop/v1/{kind}/items/{item_id}/source",
        "eligible": True,
    }


def _insert_source_reference(engine, article_id: str, revision: int, reference: dict) -> None:
    with engine.begin() as connection:
        connection.execute(
            comms_revisions.update()
            .where(
                comms_revisions.c.article_id == article_id,
                comms_revisions.c.revision == revision,
            )
            .values(source_refs=[reference])
        )


@pytest.fixture
def departments(tmp_path, monkeypatch):
    actor_id = uuid4()
    actor = SimpleNamespace(id=actor_id, full_name="Avery Clerk")
    approver_id = uuid4()
    elections_actor_holder = {"actor": actor}
    native_role = {"value": "local-admin"}

    async def utilities_actor(request, _session, proof, module):
        assert module == "townlight_utilities"
        request.state.native_role = native_role["value"]
        return actor

    async def library_actor(request, _session, proof, module):
        assert module in {"townlight_library", "townlight_comms"}
        request.state.native_role = native_role["value"]
        return actor

    async def elections_actor(request, _session, proof, module):
        request.state.native_role = native_role["value"]
        return elections_actor_holder["actor"]

    monkeypatch.setattr(utilities_staff, "mapped_native_actor", utilities_actor)
    monkeypatch.setattr(library_staff, "mapped_native_actor", library_actor)
    monkeypatch.setattr(elections_staff, "mapped_native_actor", elections_actor)

    # Records audit store: a private SQLite database with the real chain code.
    audit_engine = create_engine(
        f"sqlite:///{tmp_path / 'records-audit.sqlite'}",
        connect_args={"check_same_thread": False},
    )
    _prepare_audit_table(audit_engine)

    def session_dependency():
        with Session(audit_engine) as session:
            yield AuditSession(session)

    # Utilities workpaper store and its 311 request bridge.
    request_engine = create_engine(
        f"sqlite+pysqlite:///{tmp_path / '311.sqlite'}", future=True
    )
    requests_repository = ServiceRequestRepository(request_engine)
    requests_repository.save_category("utilities", "Utilities", "City", True, "admin")
    token = secrets.token_urlsafe(32)
    created = requests_repository.execute_resident_command(
        str(uuid4()),
        "create_request",
        {
            "category": "utilities",
            "description": "What payment options are available?",
            "location": "1 Main Street",
            "contact": {
                "name": "Resident Example",
                "email": "resident@example.com",
                "phone": "",
            },
            "resident_token": token,
        },
    )
    bridge = UtilitiesRequestBridge(requests_repository)
    utilities_database = str(tmp_path / "utilities.sqlite")

    # Communications store for the Library and Elections link receipts.
    comms_repo = make_repo(tmp_path)

    app = FastAPI()
    app.include_router(utilities_staff.router)
    app.include_router(library_staff.router)
    app.include_router(elections_staff.router)
    app.state.desktop_enabled_modules = {"townlight_utilities"}
    app.state.desktop_utilities = UtilityWorkflowRepository(utilities_database, bridge)
    app.state.desktop_library = LibraryPublicationRepository(tmp_path / "library.sqlite")
    app.state.desktop_elections = ElectionPublicationRepository(
        tmp_path / "elections.sqlite", frozenset({str(actor_id), str(approver_id)})
    )
    app.state.desktop_elections_officials = frozenset({str(actor_id), str(approver_id)})
    app.state.desktop_communications = comms_repo
    app.dependency_overrides[get_async_session] = session_dependency

    client = TestClient(app)
    try:
        yield SimpleNamespace(
            client=client,
            app=app,
            actor_id=str(actor_id),
            approver_id=str(approver_id),
            elections_actor_holder=elections_actor_holder,
            role=native_role,
            bridge=bridge,
            utilities_database=utilities_database,
            requests=requests_repository,
            comms=comms_repo,
            audit_engine=audit_engine,
            request_path=f"/desktop/v1/utilities/requests/{created['id']}",
        )
    finally:
        client.close()
        audit_engine.dispose()
        request_engine.dispose()
        comms_repo.engine.dispose()


def _audit_rows(environment):
    with Session(environment.audit_engine) as session:
        return session.execute(select(AuditLog).order_by(AuditLog.id)).scalars().all()


def _rows_for(environment, action):
    return [row for row in _audit_rows(environment) if row.action == action]


def _save_utilities_draft(environment):
    opened = environment.client.get(environment.request_path)
    assert opened.status_code == 200, opened.text
    response = environment.client.post(
        environment.request_path + "/draft",
        json={
            "policy_id": POLICY["policy_id"],
            "policy_version": POLICY["version"],
            "body": BODY,
            "private_notes": NOTES,
            "expected_revision": None,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _run_utilities_actions(environment):
    registered = environment.client.post("/desktop/v1/utilities/policies", json=POLICY)
    assert registered.status_code == 200, registered.text
    _save_utilities_draft(environment)

    delivery_repo = UtilityWorkflowRepository(
        environment.utilities_database, LostResponseBridge(environment.bridge)
    )
    environment.app.state.desktop_utilities = delivery_repo
    approved = environment.client.post(
        environment.request_path + "/approve",
        json={"expected_revision": 1, "confirm": True},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["delivered"] is False

    environment.app.state.desktop_utilities = UtilityWorkflowRepository(
        environment.utilities_database, environment.bridge
    )
    retried = environment.client.post(
        environment.request_path + "/retry", json={"expected_revision": 2}
    )
    assert retried.status_code == 200, retried.text
    assert retried.json()["delivered"] is True


def _run_library_actions(environment):
    created = environment.client.post(
        "/desktop/v1/library/items",
        json={
            "title": "Fictional Library Program",
            "starts_at": "2026-06-01T10:00:00Z",
            "location": "Community Room",
            "description": "A fictional library program.",
            "private_notes": NOTES,
        },
    )
    assert created.status_code == 200, created.text
    item = created.json()
    edited = environment.client.post(
        f"/desktop/v1/library/items/{item['id']}/revisions",
        json={"expected_revision": 1, "description": "An edited fictional program."},
    )
    assert edited.status_code == 200, edited.text
    current = edited.json()
    approved = environment.client.post(
        f"/desktop/v1/library/items/{item['id']}/approval",
        json={"expected_revision": current["revision"], "expected_sha256": current["sha256"], "confirm": True},
    )
    assert approved.status_code == 200, approved.text

    snapshot = environment.client.get(
        f"/desktop/v1/library/items/{item['id']}/source",
        params={"revision": current["revision"]},
    ).json()
    assert _digest(snapshot["content"]) == snapshot["sha256"]
    article = environment.comms.create(
        "clerk", "announcement", "Library program", "Fictional library program.", "en", []
    )
    reference = _comms_reference("library", item["id"], snapshot)
    _insert_source_reference(
        environment.comms.engine, article["id"], article["current_revision"], reference
    )
    linked = environment.client.post(
        f"/desktop/v1/library/items/{item['id']}/receipts",
        json={
            "source_revision": current["revision"],
            "article_id": article["id"],
            "article_revision": article["current_revision"],
        },
    )
    assert linked.status_code == 200, linked.text
    return item["id"]


def _run_elections_actions(environment):
    created = environment.client.post(
        "/desktop/v1/elections/items",
        json={
            "title": "Fictional Election Checklist",
            "jurisdiction": "Example County",
            "election": "Spring General",
            "official_source": "https://elections.example.gov/contests/42",
            "source_version": "2026-04-01",
            "description": "A fictional election checklist.",
            "private_notes": NOTES,
        },
    )
    assert created.status_code == 200, created.text
    item = created.json()
    corrected = environment.client.post(
        f"/desktop/v1/elections/items/{item['id']}/revisions",
        json={"expected_revision": 1, "description": "A corrected fictional checklist."},
    )
    assert corrected.status_code == 200, corrected.text
    current = corrected.json()
    environment.elections_actor_holder["actor"] = SimpleNamespace(
        id=UUID(environment.approver_id), full_name="Jordan Official"
    )
    approved = environment.client.post(
        f"/desktop/v1/elections/items/{item['id']}/approval",
        json={"expected_revision": current["revision"], "expected_sha256": current["sha256"], "confirm": True},
    )
    assert approved.status_code == 200, approved.text

    snapshot = environment.client.get(
        f"/desktop/v1/elections/items/{item['id']}/source",
        params={"revision": current["revision"]},
    ).json()
    assert _digest(snapshot["content"]) == snapshot["sha256"]
    article = environment.comms.create(
        "clerk", "announcement", "Election checklist", "Fictional election checklist.", "en", []
    )
    reference = _comms_reference("elections", item["id"], snapshot)
    _insert_source_reference(
        environment.comms.engine, article["id"], article["current_revision"], reference
    )
    linked = environment.client.post(
        f"/desktop/v1/elections/items/{item['id']}/receipts",
        json={
            "source_revision": current["revision"],
            "article_id": article["id"],
            "article_revision": article["current_revision"],
        },
    )
    assert linked.status_code == 200, linked.text
    return item["id"]


def _verify_chain(environment):
    async def run():
        with Session(environment.audit_engine) as session:
            return await records_audit_logger.verify_chain(AuditSession(session))

    return asyncio.run(run())


def test_each_department_state_change_writes_one_audit_row_and_the_chain_verifies(
    departments,
):
    _run_utilities_actions(departments)
    library_id = _run_library_actions(departments)
    elections_id = _run_elections_actions(departments)

    utilities_request_id = departments.request_path.rsplit("/", 1)[-1]
    expected = [
        ("register-utility-policy", POLICY["policy_id"], departments.actor_id),
        ("save-utility-draft", utilities_request_id, departments.actor_id),
        ("approve-utility-reply", utilities_request_id, departments.actor_id),
        ("deliver-utility-reply", utilities_request_id, departments.actor_id),
        ("approve-library-item", library_id, departments.actor_id),
        ("link-library-receipts", library_id, departments.actor_id),
        ("save-election-item", elections_id, departments.actor_id),
        ("correct-election-item", elections_id, departments.actor_id),
        ("approve-election-item", elections_id, departments.approver_id),
        ("link-election-receipts", elections_id, departments.approver_id),
    ]
    for action, resource_id, actor_id in expected:
        rows = _rows_for(departments, action)
        assert len(rows) == 1, (action, [row.resource_id for row in rows])
        assert rows[0].resource_id == resource_id
        assert rows[0].user_id == actor_id
        assert rows[0].details is not None
        assert NOTES not in repr(rows[0].details)

    # Library create and edit are both saves, so the action appears twice.
    save_rows = _rows_for(departments, "save-library-item")
    assert len(save_rows) == 2
    assert {row.resource_id for row in save_rows} == {library_id}

    valid, checked, error = _verify_chain(departments)
    assert valid is True, error
    assert checked == len(_audit_rows(departments))


def test_refused_department_action_writes_no_audit_row(departments):
    registered = departments.client.post("/desktop/v1/utilities/policies", json=POLICY)
    assert registered.status_code == 200, registered.text
    _save_utilities_draft(departments)
    before = len(_audit_rows(departments))

    stale = departments.client.post(
        departments.request_path + "/draft",
        json={
            "policy_id": POLICY["policy_id"],
            "policy_version": POLICY["version"],
            "body": BODY,
            "private_notes": NOTES,
            "expected_revision": 9,
        },
    )
    assert stale.status_code == 409
    missing = departments.client.post(
        f"/desktop/v1/library/items/{uuid4()}/approval",
        json={"expected_revision": 1, "expected_sha256": "0" * 64, "confirm": True},
    )
    assert missing.status_code == 404
    assert len(_audit_rows(departments)) == before
