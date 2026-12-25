# SPDX-License-Identifier: Apache-2.0
"""The spine record, strict mode, and the /health spine field.

Every fallback site (the three department stores, the staff sessions, and the
portal publication trust) writes its choice into ``townlight_runtime.spine_status``.
These tests prove the recorded choice for each backend, that strict mode
(``TOWNLIGHT_SPINE_STRICT=1``) raises for each fallback, and that strict mode
off keeps today's behaviour.  No PostgreSQL and no module packages are needed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import types

import pytest
from townlight_runtime import department_pg_switch, services, spine_status
from townlight_runtime.spine_status import STRICT_ENV, SpineFallbackError
from townlight_runtime.staff_session_backend import (
    DurableSessionBackend,
    MemorySessionBackend,
    create_session_backend,
)

SCOPES = ("library", "elections", "safety", "utilities")

# Department: (package, SQLite module + repository, PostgreSQL module + repository)
_FAKES = {
    "library": ("civiclibrary", "publication", "LibraryPublicationRepository", "publication_pg", "LibraryPublicationPgRepository"),
    "elections": ("civicelections", "publication", "ElectionPublicationRepository", "publication_pg", "ElectionPublicationPgRepository"),
    "safety": ("civicsafety", "d20", "SafetyD20SqliteRepository", "d20_pg", "SafetyD20PgRepository"),
    "utilities": ("civicutility", "workflow", "UtilityWorkflowRepository", "workflow_pg", "UtilityWorkflowPgRepository"),
}


@pytest.fixture(autouse=True)
def _clean_spine(monkeypatch):
    monkeypatch.delenv(STRICT_ENV, raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("TOWNLIGHT_PORTAL_CITY_ID", raising=False)
    monkeypatch.delenv("TOWNLIGHT_PORTAL_TRUSTED_KEYS_FILE", raising=False)
    spine_status.reset()
    yield
    spine_status.reset()


def _install_department_fakes(monkeypatch, scope):
    """Install a fake SQLite store and a fake PostgreSQL store for ``scope``."""

    package, sqlite_module, sqlite_repo, pg_module, pg_repo = _FAKES[scope]

    def _repo_type(name):
        init_calls: list[tuple[object, ...]] = []

        def init(self, *args, **kwargs):
            self.args = args
            self.kwargs = kwargs
            init_calls.append(args)

        repo_type = type(name, (), {"__init__": init})
        repo_type.init_calls = init_calls
        return repo_type

    sqlite_type = _repo_type(sqlite_repo)
    pg_type = _repo_type(pg_repo)

    pkg = types.ModuleType(package)
    pkg.__path__ = []
    migrate_mod = types.ModuleType(f"{package}.migrate_sqlite_to_pg")
    migrate_mod.migrate = lambda path, engine: {"inserted": 0}
    sqlite_mod = types.ModuleType(f"{package}.{sqlite_module}")
    setattr(sqlite_mod, sqlite_repo, sqlite_type)
    pg_mod = types.ModuleType(f"{package}.{pg_module}")
    setattr(pg_mod, pg_repo, pg_type)

    for name, module in (
        (package, pkg),
        (f"{package}.migrate_sqlite_to_pg", migrate_mod),
        (f"{package}.{sqlite_module}", sqlite_mod),
        (f"{package}.{pg_module}", pg_mod),
    ):
        monkeypatch.setitem(sys.modules, name, module)
    return sqlite_type, pg_type


def _open_department(scope, tmp_path, engine):
    path = tmp_path / f"{scope}.sqlite3"
    if scope == "library":
        return department_pg_switch.open_library_store(path, engine=engine)
    if scope == "elections":
        return department_pg_switch.open_elections_store(
            path, frozenset({"official-1"}), engine=engine
        )
    if scope == "safety":
        return department_pg_switch.open_safety_store(path, engine=engine)
    return department_pg_switch.open_utilities_store(path, object(), engine=engine)


def _install_core_store(monkeypatch):
    class StaffSessionStore:
        def __init__(self, engine):
            self.engine = engine

    pkg = types.ModuleType("townlight_core")
    pkg.__path__ = []
    auth = types.ModuleType("townlight_core.auth")
    auth.__path__ = []
    store_mod = types.ModuleType("townlight_core.auth.session_store")
    store_mod.StaffSessionStore = StaffSessionStore
    for name, module in (
        ("townlight_core", pkg),
        ("townlight_core.auth", auth),
        ("townlight_core.auth.session_store", store_mod),
    ):
        monkeypatch.setitem(sys.modules, name, module)


# --------------------------------------------------------------------------
# The record
# --------------------------------------------------------------------------


def test_status_starts_pending_and_reports_strict_flag():
    payload = spine_status.status()
    assert payload["strict"] is False
    assert set(payload["departments"]) == set(SCOPES)
    assert all(item["backend"] == "pending" for item in payload["departments"].values())
    assert payload["sessions"]["backend"] == "pending"
    assert payload["portal_trust"]["backend"] == "pending"


@pytest.mark.parametrize("scope", SCOPES)
def test_department_records_sqlite_without_postgres(monkeypatch, tmp_path, scope):
    sqlite_type, _ = _install_department_fakes(monkeypatch, scope)
    store = _open_department(scope, tmp_path, None)
    assert isinstance(store, sqlite_type)
    entry = spine_status.status()["departments"][scope]
    assert entry["backend"] == "sqlite"
    assert "DATABASE_URL" in entry["reason"]


@pytest.mark.parametrize("scope", SCOPES)
def test_department_records_postgres_when_available(monkeypatch, tmp_path, scope):
    _, pg_type = _install_department_fakes(monkeypatch, scope)
    store = _open_department(scope, tmp_path, object())
    assert isinstance(store, pg_type)
    entry = spine_status.status()["departments"][scope]
    assert entry["backend"] == "postgres"
    assert "PostgreSQL is available" in entry["reason"]


def _marker_for(kind, path, scope):
    if kind == "authority":
        marker = department_pg_switch.authority_marker_path(path)
        marker.write_text(
            json.dumps({"version": 1, "scope": scope}, sort_keys=True),
            encoding="utf-8",
        )
    else:
        marker = department_pg_switch.marker_path(path)
        marker.write_text(
            json.dumps(
                {"version": 1, "scope": scope, "source": path.name}, sort_keys=True
            ),
            encoding="utf-8",
        )
    return marker


def _break_migrate(monkeypatch, scope):
    package = _FAKES[scope][0]
    migrate_mod = sys.modules[f"{package}.migrate_sqlite_to_pg"]

    def broken_migrate(path, engine):
        raise RuntimeError("synthetic copy failure")

    monkeypatch.setattr(migrate_mod, "migrate", broken_migrate)


def _break_pg_imports(monkeypatch, scope):
    package, _, _, pg_module, _ = _FAKES[scope]
    for name in (f"{package}.{pg_module}", f"{package}.migrate_sqlite_to_pg"):
        monkeypatch.setitem(sys.modules, name, None)


@pytest.mark.parametrize("cause", ["no_url", "import_failure", "copy_failure"])
@pytest.mark.parametrize("scope", SCOPES)
def test_authority_marker_present_refuses_sqlite_fallback(
    monkeypatch, tmp_path, scope, cause
):
    sqlite_type, _ = _install_department_fakes(monkeypatch, scope)
    path = tmp_path / f"{scope}.sqlite3"
    before = None
    if cause == "no_url":
        engine = None
    elif cause == "import_failure":
        path.write_bytes(b"sqlite-bytes-that-must-not-change")
        before = path.read_bytes()
        _break_pg_imports(monkeypatch, scope)
        engine = object()
    else:
        path.write_bytes(b"sqlite-bytes-that-must-not-change")
        before = path.read_bytes()
        _break_migrate(monkeypatch, scope)
        engine = object()
    _marker_for("authority", path, scope)

    with pytest.raises(spine_status.SpineFallbackError) as caught:
        _open_department(scope, tmp_path, engine)

    assert isinstance(caught.value, department_pg_switch.DepartmentStoreUnavailable)
    message = str(caught.value)
    assert "records on this computer are kept in PostgreSQL" in message
    assert "did not switch to the old file" in message
    if cause == "no_url":
        assert "DATABASE_URL is not set" in message
    elif cause == "import_failure":
        assert "PostgreSQL store package is not installed" in message
    else:
        assert "one-time copy" in message
    entry = spine_status.status()["departments"][scope]
    assert entry["backend"] == "unavailable"
    assert entry["reason"]
    assert sqlite_type.init_calls == []
    if before is None:
        assert not path.exists()
    else:
        assert path.read_bytes() == before
    if cause != "copy_failure":
        assert not department_pg_switch.marker_path(path).exists()


@pytest.mark.parametrize("cause", ["no_url", "import_failure"])
@pytest.mark.parametrize("scope", SCOPES)
def test_copy_marker_only_refuses_sqlite_fallback(monkeypatch, tmp_path, scope, cause):
    sqlite_type, _ = _install_department_fakes(monkeypatch, scope)
    path = tmp_path / f"{scope}.sqlite3"
    if cause == "no_url":
        engine = None
        before = None
    else:
        path.write_bytes(b"sqlite-bytes-that-must-not-change")
        before = path.read_bytes()
        _break_pg_imports(monkeypatch, scope)
        engine = object()
    _marker_for("copy", path, scope)

    with pytest.raises(spine_status.SpineFallbackError) as caught:
        _open_department(scope, tmp_path, engine)

    assert isinstance(caught.value, department_pg_switch.DepartmentStoreUnavailable)
    assert "did not switch to the old file" in str(caught.value)
    entry = spine_status.status()["departments"][scope]
    assert entry["backend"] == "unavailable"
    assert sqlite_type.init_calls == []
    if before is None:
        assert not path.exists()
    else:
        assert path.read_bytes() == before
    assert not department_pg_switch.authority_marker_path(path).exists()


@pytest.mark.parametrize("scope", SCOPES)
def test_no_markers_still_falls_back_to_sqlite(monkeypatch, tmp_path, scope):
    sqlite_type, _ = _install_department_fakes(monkeypatch, scope)
    path = tmp_path / f"{scope}.sqlite3"

    store = _open_department(scope, tmp_path, None)

    assert isinstance(store, sqlite_type)
    assert len(sqlite_type.init_calls) == 1
    entry = spine_status.status()["departments"][scope]
    assert entry["backend"] == "sqlite"
    assert not department_pg_switch.authority_marker_path(path).exists()
    assert not department_pg_switch.marker_path(path).exists()


@pytest.mark.parametrize("marker_kind", ["authority", "copy"])
@pytest.mark.parametrize("scope", SCOPES)
def test_strict_department_fallback_ignores_markers(
    monkeypatch, tmp_path, scope, marker_kind
):
    monkeypatch.setenv(STRICT_ENV, "1")
    _install_department_fakes(monkeypatch, scope)
    path = tmp_path / f"{scope}.sqlite3"
    _marker_for(marker_kind, path, scope)

    with pytest.raises(spine_status.SpineFallbackError) as caught:
        _open_department(scope, tmp_path, None)

    assert type(caught.value) is SpineFallbackError
    assert "DATABASE_URL" in str(caught.value)
    assert STRICT_ENV in str(caught.value)
    entry = spine_status.status()["departments"][scope]
    assert entry["backend"] == "sqlite"


def test_sessions_record_memory_without_postgres():
    backend = create_session_backend()
    assert isinstance(backend, MemorySessionBackend)
    entry = spine_status.status()["sessions"]
    assert entry["backend"] == "memory"
    assert "DATABASE_URL" in entry["reason"]


def test_sessions_record_durable_with_postgres(monkeypatch):
    _install_core_store(monkeypatch)
    backend = create_session_backend(engine=object())
    assert isinstance(backend, DurableSessionBackend)
    entry = spine_status.status()["sessions"]
    assert entry["backend"] == "durable"
    assert "StaffSessionStore" in entry["reason"]


# --------------------------------------------------------------------------
# Strict mode raises for every fallback
# --------------------------------------------------------------------------


@pytest.mark.parametrize("scope", SCOPES)
def test_strict_department_fallback_raises(monkeypatch, tmp_path, scope):
    monkeypatch.setenv(STRICT_ENV, "1")
    _install_department_fakes(monkeypatch, scope)
    with pytest.raises(SpineFallbackError) as caught:
        _open_department(scope, tmp_path, None)
    assert "DATABASE_URL" in str(caught.value)
    assert STRICT_ENV in str(caught.value)


def test_strict_sessions_fallback_raises(monkeypatch):
    monkeypatch.setenv(STRICT_ENV, "1")
    with pytest.raises(SpineFallbackError) as caught:
        create_session_backend()
    assert "DATABASE_URL" in str(caught.value)


def test_strict_portal_fallback_raises(monkeypatch):
    from website import publication_trust

    monkeypatch.setenv(STRICT_ENV, "1")
    with pytest.raises(publication_trust.PublicationTrustConfigurationError) as caught:
        publication_trust.load_trust_settings()
    assert "bearer token only" in str(caught.value)


# --------------------------------------------------------------------------
# Portal trust: token-only when off, signed when configured
# --------------------------------------------------------------------------


def test_portal_records_token_only_when_trust_is_off():
    from website import publication_trust

    assert publication_trust.load_trust_settings() is None
    entry = spine_status.status()["portal_trust"]
    assert entry["backend"] == "token-only"
    assert "TOWNLIGHT_PORTAL_CITY_ID" in entry["reason"]


def _signed_manifest_available() -> bool:
    try:
        return importlib.util.find_spec("townlight_core.connectors.signed_manifest") is not None
    except ModuleNotFoundError:
        return False


@pytest.mark.skipif(
    not _signed_manifest_available(),
    reason="needs the new Townlight Core (townlight_core.connectors.signed_manifest); "
    "the pinned CI Core predates it",
)
def test_portal_records_signed_when_configured(monkeypatch, tmp_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from website import publication_trust

    pem = (
        Ed25519PrivateKey.generate()
        .public_key()
        .public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
        .decode("ascii")
    )
    keys_file = tmp_path / "trusted-keys.json"
    keys_file.write_text(json.dumps({"test-key": pem}), encoding="utf-8")
    monkeypatch.setenv(publication_trust.CITY_ENV, "city-example")
    monkeypatch.setenv(publication_trust.KEYS_ENV, str(keys_file))

    settings = publication_trust.load_trust_settings()
    assert settings is not None
    entry = spine_status.status()["portal_trust"]
    assert entry["backend"] == "signed"
    assert "signed publication manifests are configured" in entry["reason"]


# --------------------------------------------------------------------------
# /health carries the spine record
# --------------------------------------------------------------------------


def test_health_payload_has_spine_field(monkeypatch):
    monkeypatch.setattr(services, "_set_local_defaults", lambda: None)
    monkeypatch.setattr(services, "_module_status", lambda *args: {"ok": True})
    monkeypatch.setattr(services, "_database_status", lambda: {"ok": True})
    payload = services.health_payload()
    assert payload["spine"] == spine_status.status()
    assert payload["spine"]["strict"] is False
