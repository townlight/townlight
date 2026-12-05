"""Shared-host staff sessions: durable PostgreSQL store, memory fallback.

The PostgreSQL tests need a disposable database in
``TOWNLIGHT_RUNTIME_TEST_PG_URL``; only those tests skip when it is absent.
They prove a grant made by one worker is seen by a second worker and by a new
worker after a restart, that sign-out on one worker is seen by the other, that
300 grants work (no 256 limit), and that an expired grant is refused.  The
memory tests prove the fallback still behaves as before, including the cap.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import time

import pytest
import sqlalchemy as sa
from argon2 import PasswordHasher
from townlight_runtime.shared_staff import SharedStaff, SignIn
from townlight_runtime.staff_session_backend import (
    DurableSessionBackend,
    MemorySessionBackend,
    SessionCapacityError,
    SessionGrant,
    create_session_backend,
)

PG_URL = os.environ.get("TOWNLIGHT_RUNTIME_TEST_PG_URL")

needs_pg = pytest.mark.skipif(
    not PG_URL,
    reason="TOWNLIGHT_RUNTIME_TEST_PG_URL is not set; these tests need a "
    "disposable PostgreSQL database for upgrade_to_head()",
)


def _session_store_available() -> bool:
    try:
        return importlib.util.find_spec("townlight_core.auth.session_store") is not None
    except ModuleNotFoundError:
        return False


# The durable backend needs the new Core session store; the pinned CI Core
# predates it, so skip cleanly until that release is installed.
needs_durable_core = pytest.mark.skipif(
    not _session_store_available(),
    reason="needs the new Townlight Core (townlight_core.auth.session_store); "
    "the pinned CI Core predates it",
)

TABLE = "townlight_core_staff_sessions"
PASSCODE = "clerk-passphrase"


def _digest(proof: str) -> str:
    return hashlib.sha256(proof.encode("ascii")).hexdigest()


def _profile_root(tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    (config / "first-admin.json").write_text(
        json.dumps(
            {
                "display_name": "Admin",
                "email": "admin@city.example",
                "role": "local-admin",
                "passcode_hash": PasswordHasher().hash("admin-passphrase"),
                "passcode_algorithm": "argon2id-v1",
                "active": True,
            }
        )
    )
    (config / "staff-users.json").write_text(
        json.dumps(
            [
                {
                    "display_name": "Clerk",
                    "email": "clerk@city.example",
                    "role": "clerk",
                    "passcode_hash": PasswordHasher().hash(PASSCODE),
                    "passcode_algorithm": "argon2id-v1",
                    "active": True,
                }
            ]
        )
    )
    return tmp_path


def _sign_in(staff: SharedStaff):
    import asyncio

    return asyncio.run(
        staff.sign_in(SignIn(email="clerk@city.example", passcode=PASSCODE))
    )


# --------------------------------------------------------------------------
# Memory backend (no PostgreSQL required)
# --------------------------------------------------------------------------


def test_factory_uses_memory_when_no_postgres(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    backend = create_session_backend()
    assert isinstance(backend, MemorySessionBackend)


def test_factory_falls_back_when_core_store_is_missing(monkeypatch):
    monkeypatch.setitem(sys.modules, "townlight_core.auth.session_store", None)
    backend = create_session_backend(engine=object())
    assert isinstance(backend, MemorySessionBackend)


def test_memory_backend_caps_at_256():
    backend = MemorySessionBackend()
    expires = int(time.time()) + 3600
    for index in range(256):
        backend.put(_digest(f"proof-{index}"), SessionGrant("staff@city.example", "clerk", expires))
    with pytest.raises(SessionCapacityError):
        backend.put(_digest("proof-overflow"), SessionGrant("staff@city.example", "clerk", expires))


def test_memory_backend_refuses_expired_and_purges():
    backend = MemorySessionBackend()
    now = int(time.time())
    live = _digest("live")
    stale = _digest("stale")
    backend.put(live, SessionGrant("staff@city.example", "clerk", now + 60))
    backend.put(stale, SessionGrant("staff@city.example", "clerk", now - 1))
    assert backend.get(live, now) is not None
    assert backend.get(stale, now) is None
    assert backend.get(live, now + 60) is None


def test_memory_backend_revoke_and_revoke_all():
    backend = MemorySessionBackend()
    now = int(time.time())
    first = _digest("first")
    second = _digest("second")
    other = _digest("other")
    backend.put(first, SessionGrant("clerk@city.example", "clerk", now + 60))
    backend.put(second, SessionGrant("clerk@city.example", "clerk", now + 60))
    backend.put(other, SessionGrant("admin@city.example", "local-admin", now + 60))
    assert backend.revoke(first) is True
    assert backend.get(first, now) is None
    assert backend.revoke_all_for("clerk@city.example") == 1
    assert backend.get(second, now) is None
    assert backend.get(other, now) is not None


def test_shared_staff_on_memory_backend_signs_in_and_out(tmp_path):
    backend = MemorySessionBackend()
    staff = SharedStaff(_profile_root(tmp_path), session_backend=backend)
    proof, grant = _sign_in(staff)
    assert grant.account.email == "clerk@city.example"
    assert staff.resolve(proof).role == "clerk"
    assert backend.revoke(_digest(proof)) is True
    assert staff.resolve(proof) is None


# --------------------------------------------------------------------------
# Durable backend (needs TOWNLIGHT_RUNTIME_TEST_PG_URL)
# --------------------------------------------------------------------------


@pytest.fixture(scope="module", autouse=True)
def _schema():
    if not PG_URL:
        return
    engine = sa.create_engine(PG_URL)
    try:
        with engine.connect() as connection:
            present = connection.execute(
                sa.text("SELECT to_regclass(:name)"), {"name": TABLE}
            ).scalar()
        if present is None:
            from townlight_core.migrations.runner import upgrade_to_head

            os.environ["DATABASE_URL"] = PG_URL
            upgrade_to_head()
    finally:
        engine.dispose()


@pytest.fixture()
def engine():
    created = sa.create_engine(PG_URL)
    try:
        with created.begin() as connection:
            connection.execute(sa.text(f"TRUNCATE TABLE {TABLE}"))
        yield created
    finally:
        created.dispose()


def _worker(root, engine) -> SharedStaff:
    from townlight_core.auth.session_store import StaffSessionStore

    return SharedStaff(root, session_backend=DurableSessionBackend(StaffSessionStore(engine)))


@needs_durable_core
@needs_pg
def test_grant_is_seen_by_a_second_worker(tmp_path, engine):
    root = _profile_root(tmp_path)
    first, second = _worker(root, engine), _worker(root, engine)
    proof, _ = _sign_in(first)
    principal = second.resolve(proof)
    assert principal is not None
    assert principal.email == "clerk@city.example"


@needs_durable_core
@needs_pg
def test_grant_survives_a_restart(tmp_path, engine):
    root = _profile_root(tmp_path)
    proof, _ = _sign_in(_worker(root, engine))
    after_restart = _worker(root, engine)
    assert after_restart.resolve(proof) is not None


@needs_durable_core
@needs_pg
def test_sign_out_on_one_worker_is_seen_by_the_other(tmp_path, engine):
    root = _profile_root(tmp_path)
    first, second = _worker(root, engine), _worker(root, engine)
    proof, _ = _sign_in(first)
    assert second.resolve(proof) is not None
    first.sessions.revoke(_digest(proof))
    assert second.resolve(proof) is None


@needs_durable_core
@needs_pg
def test_three_hundred_grants_have_no_cap(tmp_path, engine):
    backend = _worker(_profile_root(tmp_path), engine).sessions
    for index in range(300):
        backend.put(
            _digest(f"proof-{index}"),
            SessionGrant("clerk@city.example", "clerk", 4_000_000_000),
        )
    assert all(backend.get(_digest(f"proof-{index}"), 1_000) is not None for index in range(300))


@needs_durable_core
@needs_pg
def test_expired_grant_is_refused(tmp_path, engine):
    backend = _worker(_profile_root(tmp_path), engine).sessions
    stale = _digest("stale")
    backend.put(stale, SessionGrant("clerk@city.example", "clerk", 1_000))
    assert backend.get(stale, 2_000) is None


@needs_durable_core
@needs_pg
def test_factory_uses_durable_backend_with_an_engine():
    engine = sa.create_engine(PG_URL)
    try:
        assert isinstance(create_session_backend(engine=engine), DurableSessionBackend)
    finally:
        engine.dispose()
