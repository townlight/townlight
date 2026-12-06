# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The city host sets one grant scope and keeps the ledger equal to current access.

Needs a disposable PostgreSQL database in ``TOWNLIGHT_RUNTIME_TEST_PG_URL``;
every test skips otherwise.  The suite proves:

* the scope id file is created once, never rewritten, and stable across a race;
* the upgrade sync makes every user's active Core grants equal exactly today's
  Records department rule, and a second upgrade adds no events;
* native account provisioning syncs each provisioned user in the caller's
  transaction: an admin gets every department, a staff member with no
  department gets none.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import threading
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa

os.environ.setdefault("TESTING", "1")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "portal.settings")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from townlight_runtime.authority_scope import authority_scope_id  # noqa: E402

PG_URL = os.environ.get("TOWNLIGHT_RUNTIME_TEST_PG_URL")

pytestmark = pytest.mark.skipif(
    not PG_URL,
    reason="TOWNLIGHT_RUNTIME_TEST_PG_URL is not set; these tests need a disposable "
    "PostgreSQL database",
)

SCOPE_PATTERN = re.compile(r"^city-[0-9a-f]{16}$")
GRANT_TABLE = "townlight_core_department_grant_events"


def _database_url(name: str) -> str:
    parsed = sa.engine.make_url(PG_URL).set(database=name)
    return parsed.render_as_string(hide_password=False)


def _async_url(url: str) -> str:
    return sa.engine.make_url(url).set(drivername="postgresql+asyncpg").render_as_string(
        hide_password=False
    )


@pytest.fixture()
def database_url():
    """A fresh database per test so ledger counts cover only this test's users."""

    name = "tl_scope_" + uuid.uuid4().hex[:12]
    admin = sa.create_engine(PG_URL, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.execute(sa.text(f'CREATE DATABASE "{name}"'))
    finally:
        admin.dispose()
    try:
        yield _database_url(name)
    finally:
        admin = sa.create_engine(PG_URL, isolation_level="AUTOCOMMIT")
        try:
            with admin.connect() as connection:
                connection.execute(
                    sa.text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
                )
        finally:
            admin.dispose()


def _new_user(email, role, department_id=None, full_name="User"):
    from townlight_records.models.user import User

    return User(
        id=uuid.uuid4(),
        email=email,
        hashed_password="not-a-real-verifier",
        full_name=full_name,
        role=role,
        is_active=True,
        is_superuser=False,
        is_verified=True,
        must_change_password=False,
        department_id=department_id,
    )


async def _seed_departments_and_users(url):
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from townlight_records.models.departments import Department
    from townlight_records.models.user import UserRole

    engine = create_async_engine(_async_url(url))
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            dept_a = Department(name="Department A", code="DEP-A", contact_email=None)
            dept_b = Department(name="Department B", code="DEP-B", contact_email=None)
            session.add_all([dept_a, dept_b])
            await session.flush()
            admin = _new_user("upgrade-admin@example.gov", UserRole.ADMIN, full_name="Admin")
            staff_a = _new_user(
                "upgrade-staff-a@example.gov",
                UserRole.STAFF,
                department_id=dept_a.id,
                full_name="Staff A",
            )
            staff_none = _new_user(
                "upgrade-staff-none@example.gov", UserRole.STAFF, full_name="Staff None"
            )
            session.add_all([admin, staff_a, staff_none])
            await session.commit()
            return {
                "dept_a": dept_a.id,
                "dept_b": dept_b.id,
                "admin": admin.email,
                "staff_a": staff_a.email,
                "staff_none": staff_none.email,
            }
    finally:
        await engine.dispose()


async def _ledger(url, scope_id, subjects):
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from townlight_core.auth.department_scope import active_department_grants

    engine = create_async_engine(_async_url(url))
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            grants = {}
            for subject in subjects:
                active = await active_department_grants(
                    session, scope_id=scope_id, subject=subject
                )
                grants[subject] = {
                    grant.department_id for grant in active if grant.action == "grant"
                }
            rows = await session.execute(
                sa.text(
                    f"SELECT subject, count(*) FROM {GRANT_TABLE} "
                    "WHERE scope_id = :scope GROUP BY subject"
                ),
                {"scope": scope_id},
            )
            counts = {row[0]: row[1] for row in rows.all()}
            return grants, counts
    finally:
        await engine.dispose()


async def _create_departments(url):
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from townlight_records.models.departments import Department

    engine = create_async_engine(_async_url(url))
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            dept_a = Department(name="Department A", code="DEP-A", contact_email=None)
            dept_b = Department(name="Department B", code="DEP-B", contact_email=None)
            session.add_all([dept_a, dept_b])
            await session.commit()
            return {"dept_a": dept_a.id, "dept_b": dept_b.id}
    finally:
        await engine.dispose()


async def _provision(url, root):
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from townlight_runtime.native_accounts import provision_accounts

    engine = create_async_engine(_async_url(url))
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            identities = await provision_accounts(session, root)
            await session.commit()
            return identities
    finally:
        await engine.dispose()


def _write_native_config(root: Path) -> None:
    config = root / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "first-admin.json").write_text(
        json.dumps(
            {
                "email": "native-admin@example.gov",
                "role": "local-admin",
                "display_name": "Native Admin",
            }
        ),
        encoding="utf-8",
    )
    (config / "staff-users.json").write_text(
        json.dumps(
            [
                {
                    "email": "native-staff@example.gov",
                    "role": "city-staff",
                    "active": True,
                    "display_name": "Native Staff",
                }
            ]
        ),
        encoding="utf-8",
    )


def _stub_unavailable_access_modules(monkeypatch):
    """Let upgrade_all run where Access/Notice sources are not on the import path.

    This suite's subject is the department grant sync. Where the suite is run with
    only Records and Core importable, the Access schema bootstrap and Notice
    workflow that upgrade_all runs after Records are replaced by no-op stand-ins.
    When the real packages are installed (CI, the product payload) they are used.
    """

    try:
        import townlight_access  # noqa: F401
    except ModuleNotFoundError:
        pass
    else:
        return

    import types

    import sqlalchemy as sa

    access_review = types.ModuleType("townlight_access.access_review")

    class _AccessibilityReviewRepository:
        def __init__(self, db_url):
            self.engine = sa.create_engine(db_url)

    access_review.AccessibilityReviewRepository = _AccessibilityReviewRepository
    townlight_access = types.ModuleType("townlight_access")
    townlight_access.access_review = access_review

    notice_workflow = types.ModuleType("townlight_notice.workflow")

    class _NoticeWorkflow:
        def __init__(self, engine):
            pass

    notice_workflow.NoticeWorkflow = _NoticeWorkflow
    townlight_notice = types.ModuleType("townlight_notice")
    townlight_notice.workflow = notice_workflow

    access_bridge = types.ModuleType("townlight_runtime.access_bridge")

    def _ensure_native_schema(engine):
        pass

    access_bridge.ensure_native_schema = _ensure_native_schema

    monkeypatch.setitem(sys.modules, "townlight_access", townlight_access)
    monkeypatch.setitem(sys.modules, "townlight_access.access_review", access_review)
    monkeypatch.setitem(sys.modules, "townlight_notice", townlight_notice)
    monkeypatch.setitem(sys.modules, "townlight_notice.workflow", notice_workflow)
    monkeypatch.setitem(sys.modules, "townlight_runtime.access_bridge", access_bridge)


def _run_upgrade(database_url, root, monkeypatch):
    monkeypatch.setenv("TOWNLIGHT_PROFILE_ROOT", str(root))
    monkeypatch.setenv("DATABASE_URL", _async_url(database_url))
    monkeypatch.delenv("AUTHORITY_SCOPE_ID", raising=False)
    _stub_unavailable_access_modules(monkeypatch)
    from townlight_records import config as records_config
    from townlight_runtime.migrate import upgrade_all

    # Records' alembic env reads the module-level settings singleton, which keeps
    # the database URL from the first test in this process; point it at this test.
    monkeypatch.setattr(records_config.settings, "database_url", _async_url(database_url))
    upgrade_all()


def test_scope_file_is_created_once(tmp_path):
    scope = authority_scope_id(tmp_path)
    assert SCOPE_PATTERN.fullmatch(scope), scope
    path = tmp_path / "config" / "authority-scope-id.txt"
    assert path.read_text(encoding="utf-8").strip() == scope
    assert authority_scope_id(tmp_path) == scope


def test_existing_scope_file_is_never_changed(tmp_path):
    path = tmp_path / "config" / "authority-scope-id.txt"
    path.parent.mkdir()
    path.write_text("city-0123456789abcdef\n", encoding="utf-8")
    before = path.read_bytes()
    assert authority_scope_id(tmp_path) == "city-0123456789abcdef"
    assert path.read_bytes() == before


def test_scope_file_race_returns_one_id(tmp_path):
    results = []
    barrier = threading.Barrier(8)
    lock = threading.Lock()

    def call():
        barrier.wait()
        value = authority_scope_id(tmp_path)
        with lock:
            results.append(value)

    threads = [threading.Thread(target=call) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(results) == 8
    assert len(set(results)) == 1, results


def test_upgrade_syncs_ledger_to_current_access(database_url, tmp_path, monkeypatch):
    _run_upgrade(database_url, tmp_path, monkeypatch)
    seeded = asyncio.run(_seed_departments_and_users(database_url))
    scope = authority_scope_id(tmp_path)

    _run_upgrade(database_url, tmp_path, monkeypatch)
    subjects = [seeded["admin"], seeded["staff_a"], seeded["staff_none"]]
    grants, counts = asyncio.run(_ledger(database_url, scope, subjects))
    assert grants[seeded["admin"]] == {seeded["dept_a"], seeded["dept_b"]}
    assert grants[seeded["staff_a"]] == {seeded["dept_a"]}
    assert grants[seeded["staff_none"]] == set()
    assert counts[seeded["admin"]] == 2
    assert counts[seeded["staff_a"]] == 1
    assert counts.get(seeded["staff_none"], 0) == 0

    _run_upgrade(database_url, tmp_path, monkeypatch)
    grants_again, counts_again = asyncio.run(_ledger(database_url, scope, subjects))
    assert grants_again == grants
    assert counts_again == counts


def test_native_provisioning_syncs_each_user(database_url, tmp_path, monkeypatch):
    _run_upgrade(database_url, tmp_path, monkeypatch)
    departments = asyncio.run(_create_departments(database_url))
    _write_native_config(tmp_path)
    scope = authority_scope_id(tmp_path)

    identities = asyncio.run(_provision(database_url, tmp_path))
    assert set(identities) == {"native-admin@example.gov", "native-staff@example.gov"}

    grants, counts = asyncio.run(
        _ledger(database_url, scope, sorted(identities))
    )
    assert grants["native-admin@example.gov"] == {
        departments["dept_a"],
        departments["dept_b"],
    }
    assert grants["native-staff@example.gov"] == set()
    assert counts["native-admin@example.gov"] == 2
    assert counts.get("native-staff@example.gov", 0) == 0
