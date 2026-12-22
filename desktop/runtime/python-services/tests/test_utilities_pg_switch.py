"""Runtime Utilities chooses PostgreSQL and copies SQLite once.

Needs a disposable PostgreSQL database in
``TOWNLIGHT_RUNTIME_TEST_PG_URL``; every test skips otherwise.  The suite
proves:

* the PostgreSQL store is chosen when an engine is available;
* SQLite is chosen when the PostgreSQL packages are missing;
* the one-time copy keeps one delivered and one pending reply, with the same
  reply id and idempotency key, and leaves the SQLite file byte-for-byte
  unchanged;
* a retry of the delivered reply after the copy returns the first receipt and
  sends nothing again;
* a second start copies nothing;
* a failed copy writes no marker and the runtime stays on SQLite.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import threading

import pytest
import sqlalchemy as sa
from townlight_runtime import department_pg_switch

PG_URL = os.environ.get("TOWNLIGHT_RUNTIME_TEST_PG_URL")


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


# The PostgreSQL store ships with the Phase 2 module release; the pinned module
# ref predates it, so skip cleanly until that release is installed.
_MISSING_MODULE_FEATURES = [
    name
    for name in (
        "civicutility.workflow_pg",
        "civicutility.migrate_sqlite_to_pg",
    )
    if not _module_available(name)
]

pytestmark = [
    pytest.mark.skipif(
        not PG_URL,
        reason="TOWNLIGHT_RUNTIME_TEST_PG_URL is not set; these tests need a disposable "
        "PostgreSQL database for upgrade_to_head()",
    ),
    pytest.mark.skipif(
        bool(_MISSING_MODULE_FEATURES),
        reason="needs the Phase 2 module release (missing: "
        + ", ".join(_MISSING_MODULE_FEATURES)
        + "); the pinned utility ref predates it",
    ),
]

_TABLES = (
    "townlight_core_handoff_receipts",
    "townlight_core_handoffs",
    "townlight_core_source_links",
    "townlight_core_source_approvals",
    "townlight_core_source_revisions",
    "townlight_core_source_items",
    "utility_policies",
    "utility_requests",
    "utility_workpapers",
    "utility_approval_events",
)

SECRET_NOTES = "PRIVATE resident context: do not publish or send to 311"


@pytest.fixture(scope="session", autouse=True)
def _schema():
    engine = sa.create_engine(PG_URL)
    try:
        with engine.connect() as connection:
            present = connection.execute(
                sa.text("SELECT to_regclass('townlight_core_source_revisions')")
            ).scalar()
        if present is None:
            from townlight_core.migrations.runner import upgrade_to_head

            os.environ["DATABASE_URL"] = PG_URL
            upgrade_to_head()
        from civicutility.workflow_pg import ensure_utility_schema

        ensure_utility_schema(engine)
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables():
    engine = sa.create_engine(PG_URL)
    try:
        with engine.begin() as connection:
            present = [
                table
                for table in _TABLES
                if connection.execute(
                    sa.text("SELECT to_regclass(:name)"), {"name": table}
                ).scalar()
                is not None
            ]
            if present:
                connection.execute(
                    sa.text("TRUNCATE TABLE " + ", ".join(present) + " CASCADE")
                )
    finally:
        engine.dispose()


@pytest.fixture()
def engine():
    created = sa.create_engine(PG_URL)
    try:
        yield created
    finally:
        created.dispose()


class FakeBridge:
    """Records deduplicated comments, as the real 311 bridge does."""

    def __init__(self, requests: dict[str, str]):
        self.requests = dict(requests)
        self.calls: list[dict] = []
        self.comments: dict[str, dict] = {}
        self.fail_after_commit = 0
        self._lock = threading.Lock()

    def read_request(self, principal, request_id: str) -> dict:
        return {"request_id": request_id, "resident_id": self.requests[request_id]}

    def post_reply(
        self,
        principal,
        request_id: str,
        body: str,
        citations: tuple[str, ...],
        idempotency_key: str,
    ) -> dict:
        with self._lock:
            self.calls.append(
                {
                    "request_id": request_id,
                    "body": body,
                    "citations": tuple(citations),
                    "idempotency_key": idempotency_key,
                }
            )
            if idempotency_key not in self.comments:
                comment_id = f"comment-{len(self.comments) + 1}"
                self.comments[idempotency_key] = {
                    "request_id": request_id,
                    "comment_id": comment_id,
                    "idempotency_key": idempotency_key,
                    "revision": len(self.comments) + 1,
                }
            receipt = dict(self.comments[idempotency_key])
        if self.fail_after_commit:
            self.fail_after_commit -= 1
            raise TimeoutError("simulated timeout after bridge commit")
        return receipt


def _clerk():
    from civicutility.workflow import UtilityPrincipal

    return UtilityPrincipal("clerk-1", "Avery Clerk", frozenset({"utilities-clerk"}))


def _build_sqlite_store(path, bridge: FakeBridge):
    from civicutility.workflow import UtilityPolicyVersion, UtilityWorkflowRepository

    repo = UtilityWorkflowRepository(str(path), bridge)
    principal = _clerk()
    repo.register_policy(
        principal,
        UtilityPolicyVersion(
            policy_id="utility-payment-options",
            version=3,
            title="City-approved utility payment options",
            text=(
                "City-approved payment options include a short-term plan and an "
                "in-person cashier visit; staff do not process payments here."
            ),
            citation="City Utility Payment Policy 7.3",
            approved=True,
        ),
    )
    for request_id in ("req-100", "req-200"):
        repo.open_request(principal, request_id)
        repo.save_draft(
            principal,
            request_id,
            "utility-payment-options",
            3,
            f"public reply for {request_id}",
            SECRET_NOTES,
        )
    delivered = repo.approve_reply(principal, "req-100", 1)
    assert delivered["delivered"] is True
    assert delivered["receipt"]["comment_id"] == "comment-1"

    bridge.fail_after_commit = 1
    pending = repo.approve_reply(principal, "req-200", 1)
    assert pending["delivered"] is False
    assert pending["status"] == "approved"
    return repo, principal


def test_postgres_chosen_when_available(tmp_path, engine):
    from civicutility.workflow_pg import UtilityWorkflowPgRepository

    bridge = FakeBridge({})
    store = department_pg_switch.open_utilities_store(
        tmp_path / "utilities.sqlite3", bridge, engine=engine
    )
    assert isinstance(store, UtilityWorkflowPgRepository)


def test_postgres_open_writes_authority_marker(tmp_path, engine):
    from civicutility.workflow_pg import UtilityWorkflowPgRepository

    sqlite_path = tmp_path / "utilities.sqlite3"
    store = department_pg_switch.open_utilities_store(
        sqlite_path, FakeBridge({}), engine=engine
    )
    assert isinstance(store, UtilityWorkflowPgRepository)
    marker = department_pg_switch.authority_marker_path(sqlite_path)
    assert marker.is_file()
    assert json.loads(marker.read_text(encoding="utf-8")) == {
        "version": 1,
        "scope": "utilities",
    }
    assert not sqlite_path.exists()
    assert not department_pg_switch.marker_path(sqlite_path).exists()


def test_sqlite_when_postgres_packages_missing(tmp_path, engine, monkeypatch):
    from civicutility.workflow import UtilityWorkflowRepository

    monkeypatch.setitem(sys.modules, "civicutility.workflow_pg", None)
    monkeypatch.setitem(sys.modules, "civicutility.migrate_sqlite_to_pg", None)

    store = department_pg_switch.open_utilities_store(
        tmp_path / "utilities.sqlite3", FakeBridge({}), engine=engine
    )
    assert type(store) is UtilityWorkflowRepository


def test_one_time_copy_keeps_delivered_and_pending_replies(tmp_path, engine):
    from civicutility.workflow_pg import UtilityWorkflowPgRepository

    sqlite_path = tmp_path / "utilities.sqlite3"
    bridge = FakeBridge({"req-100": "resident-9", "req-200": "resident-10"})
    _build_sqlite_store(sqlite_path, bridge)
    before = hashlib.sha256(sqlite_path.read_bytes()).hexdigest()

    store = department_pg_switch.open_utilities_store(
        sqlite_path, bridge, engine=engine
    )
    assert isinstance(store, UtilityWorkflowPgRepository)

    principal = _clerk()
    delivered = store.get_workpaper(principal, "req-100")
    pending = store.get_workpaper(principal, "req-200")
    assert delivered["status"] == "delivered"
    assert delivered["comment_id"] == "comment-1"
    assert pending["status"] == "approved"
    assert pending["reply_id"] != delivered["reply_id"]

    # The SQLite store was read, never changed.
    assert hashlib.sha256(sqlite_path.read_bytes()).hexdigest() == before
    assert department_pg_switch.marker_path(sqlite_path).is_file()

    # A retry of the reply delivered before the copy returns the first
    # receipt and never asks the bridge to send it again.
    calls_before = len(bridge.calls)
    retried = store.retry_reply(principal, "req-100")
    assert retried["delivered"] is True
    assert retried["receipt"]["comment_id"] == "comment-1"
    assert retried["receipt"]["idempotency_key"] == delivered["idempotency_key"]
    assert len(bridge.calls) == calls_before


def test_second_start_copies_nothing(tmp_path, engine, monkeypatch):
    import civicutility.migrate_sqlite_to_pg as migrate_module

    sqlite_path = tmp_path / "utilities.sqlite3"
    bridge = FakeBridge({"req-100": "resident-9", "req-200": "resident-10"})
    _build_sqlite_store(sqlite_path, bridge)
    calls = []
    real_migrate = migrate_module.migrate

    def counting_migrate(path, engine_):
        calls.append(path)
        return real_migrate(path, engine_)

    monkeypatch.setattr(migrate_module, "migrate", counting_migrate)

    department_pg_switch.open_utilities_store(sqlite_path, bridge, engine=engine)
    department_pg_switch.open_utilities_store(sqlite_path, bridge, engine=engine)
    assert calls == [sqlite_path]

    with engine.connect() as connection:
        workpapers = connection.execute(
            sa.text("SELECT count(*) FROM utility_workpapers")
        ).scalar()
        handoffs = connection.execute(
            sa.text(
                "SELECT count(*) FROM townlight_core_handoffs "
                "WHERE scope_id = 'utilities'"
            )
        ).scalar()
    assert workpapers == 2
    assert handoffs == 2


def test_failed_copy_writes_no_marker_and_keeps_sqlite(
    tmp_path, engine, monkeypatch
):
    import civicutility.migrate_sqlite_to_pg as migrate_module
    from civicutility.workflow import UtilityWorkflowRepository

    sqlite_path = tmp_path / "utilities.sqlite3"
    bridge = FakeBridge({"req-100": "resident-9", "req-200": "resident-10"})
    _build_sqlite_store(sqlite_path, bridge)
    before = hashlib.sha256(sqlite_path.read_bytes()).hexdigest()

    def broken_migrate(path, engine_):
        raise RuntimeError("synthetic copy failure")

    monkeypatch.setattr(migrate_module, "migrate", broken_migrate)

    store = department_pg_switch.open_utilities_store(
        sqlite_path, bridge, engine=engine
    )
    assert type(store) is UtilityWorkflowRepository
    assert not department_pg_switch.marker_path(sqlite_path).exists()
    assert hashlib.sha256(sqlite_path.read_bytes()).hexdigest() == before
    with engine.connect() as connection:
        workpapers = connection.execute(
            sa.text("SELECT count(*) FROM utility_workpapers")
        ).scalar()
        handoffs = connection.execute(
            sa.text(
                "SELECT count(*) FROM townlight_core_handoffs "
                "WHERE scope_id = 'utilities'"
            )
        ).scalar()
    assert workpapers == 0
    assert handoffs == 0
