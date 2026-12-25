"""Runtime Library and Elections choose PostgreSQL and copy SQLite once.

Needs a disposable PostgreSQL database in
``TOWNLIGHT_RUNTIME_TEST_PG_URL``; every test skips otherwise.  The suite
proves:

* the PostgreSQL stores are chosen when an engine is available;
* SQLite is chosen when the PostgreSQL packages are missing;
* the one-time copy keeps every revision and SHA-256 and leaves the SQLite
  file byte-for-byte unchanged;
* a second start copies nothing;
* a failed copy writes no marker and the runtime stays on SQLite.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from townlight_runtime import department_pg_switch

PG_URL = os.environ.get("TOWNLIGHT_RUNTIME_TEST_PG_URL")


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


# The PostgreSQL stores ship with the Phase 2 module release; the pinned module
# refs predate them, so skip cleanly until that release is installed.
_MISSING_MODULE_FEATURES = [
    name
    for name in (
        "civiclibrary.publication_pg",
        "civiclibrary.migrate_sqlite_to_pg",
        "civicelections.publication_pg",
        "civicelections.migrate_sqlite_to_pg",
    )
    if not _module_available(name)
]

# Only the tests that open a real PostgreSQL store need these marks; the
# self-approval tests below use a fake repository type and run anywhere.
_needs_postgres = pytest.mark.skipif(
    not PG_URL,
    reason="TOWNLIGHT_RUNTIME_TEST_PG_URL is not set; these tests need a disposable "
    "PostgreSQL database for upgrade_to_head()",
)
_needs_module_release = pytest.mark.skipif(
    bool(_MISSING_MODULE_FEATURES),
    reason="needs the Phase 2 module release (missing: "
    + ", ".join(_MISSING_MODULE_FEATURES)
    + "); the pinned library/elections refs predate it",
)

_TABLES = (
    "townlight_core_source_links",
    "library_source_link_receipts",
    "elections_source_link_receipts",
    "townlight_core_source_approvals",
    "townlight_core_source_revisions",
    "townlight_core_source_items",
)

LIBRARY_STAFF = None
LIBRARY_APPROVER = None
ELECTION_CLERK = None
ELECTION_OFFICIAL = None
DESIGNATED = frozenset({"official-1", "official-2"})


def _principals():
    global LIBRARY_STAFF, LIBRARY_APPROVER, ELECTION_CLERK, ELECTION_OFFICIAL
    if LIBRARY_STAFF is None:
        from civiclibrary.publication import LibraryPrincipal

        LIBRARY_STAFF = LibraryPrincipal(
            "staff-1", "Staff One", frozenset({"library-staff"})
        )
        LIBRARY_APPROVER = LibraryPrincipal(
            "approver-1",
            "Approver One",
            frozenset({"library-approver", "library-staff"}),
        )
        from civicelections.publication import ElectionPrincipal

        ELECTION_CLERK = ElectionPrincipal(
            "clerk-1", "Clerk One", frozenset({"elections-clerk"})
        )
        ELECTION_OFFICIAL = ElectionPrincipal(
            "official-1", "Official One", frozenset({"elections-official"})
        )


@pytest.fixture(scope="session", autouse=True)
def _core_schema():
    if not PG_URL:
        return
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
    finally:
        engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables():
    if not PG_URL:
        return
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


def _library_history(repo, identifier):
    from civiclibrary.publication import NotFound

    loaded = []
    revision = 1
    while True:
        try:
            loaded.append(repo.get(LIBRARY_STAFF, identifier, revision))
        except NotFound:
            return loaded
        revision += 1


def _elections_history(repo, identifier):
    from civicelections.publication import NotFound

    loaded = []
    revision = 1
    while True:
        try:
            loaded.append(repo.get(ELECTION_CLERK, identifier, revision))
        except NotFound:
            return loaded
        revision += 1


def _build_library_store(path):
    from civiclibrary.publication import LibraryPublicationRepository

    repo = LibraryPublicationRepository(path)
    first = repo.create(
        LIBRARY_STAFF,
        title="Fictional Story Hour",
        starts_at="2026-05-01T10:00:00-05:00",
        location="Fictional Main Hall",
        description="A fictional program for testing.",
        private_notes="PRIVATE-NOTE",
    )
    second = repo.create(
        LIBRARY_STAFF,
        title="Fictional Book Club",
        starts_at="2026-05-02T10:00:00-05:00",
        location="Fictional Annex",
        description="A second fictional program.",
    )
    edited = repo.edit(
        LIBRARY_STAFF, first["id"], 1, title="Fictional Story Hour, Revised"
    )
    repo.approve(
        LIBRARY_APPROVER, edited["id"], edited["revision"], edited["sha256"]
    )
    repo.link_receipts(
        LIBRARY_STAFF,
        first["id"],
        1,
        "article-1",
        7,
        {"receipt_id": "receipt-1", "archive_sha256": "a" * 64},
    )
    return repo, [first["id"], second["id"]]


def _build_elections_store(path):
    from civicelections.publication import ElectionPublicationRepository

    repo = ElectionPublicationRepository(path, designated_officials=DESIGNATED)
    first = repo.create(
        ELECTION_CLERK,
        title="Fictional Election Notice",
        jurisdiction="Fictional City",
        election="Fictional General Election 2026",
        official_source="https://example.gov/elections/fictional",
        source_version="2026-01",
        description="Fictional official-source election notice.",
        private_notes="ELECTION-PRIVATE-NOTE",
    )
    second = repo.create(
        ELECTION_CLERK,
        title="Fictional Candidate Filing Notice",
        jurisdiction="Fictional City",
        election="Fictional General Election 2026",
        official_source="https://example.gov/elections/filing",
        source_version="2026-02",
        description="A second fictional election notice.",
    )
    edited = repo.edit(
        ELECTION_CLERK, first["id"], 1, title="Fictional Election Notice, Revised"
    )
    repo.approve(
        ELECTION_OFFICIAL, edited["id"], edited["revision"], edited["sha256"]
    )
    repo.link_receipts(
        ELECTION_CLERK,
        first["id"],
        1,
        "article-1",
        7,
        {"receipt_id": "receipt-1", "archive_sha256": "b" * 64},
    )
    return repo, [first["id"], second["id"]]


def _assert_same_history(before, after):
    for identifier, rows in before.items():
        assert [row["revision"] for row in after[identifier]] == [
            row["revision"] for row in rows
        ]
        for old, new in zip(rows, after[identifier]):
            assert new["sha256"] == old["sha256"]
            assert new["content"] == old["content"]
            assert new["private_notes"] == old["private_notes"]
            assert new["author"] == old["author"]
            assert datetime.fromisoformat(new["created_at"]) == datetime.fromisoformat(
                old["created_at"]
            )


@_needs_module_release
@_needs_postgres
def test_postgres_chosen_when_available(tmp_path, engine):
    from civicelections.publication_pg import ElectionPublicationPgRepository
    from civiclibrary.publication_pg import LibraryPublicationPgRepository

    library = department_pg_switch.open_library_store(
        tmp_path / "library.sqlite3", engine=engine
    )
    elections = department_pg_switch.open_elections_store(
        tmp_path / "elections.sqlite3", DESIGNATED, engine=engine
    )
    assert isinstance(library, LibraryPublicationPgRepository)
    assert isinstance(elections, ElectionPublicationPgRepository)
    assert elections.designated_officials == DESIGNATED


@_needs_module_release
@_needs_postgres
def test_postgres_open_writes_authority_marker_real_stores(tmp_path, engine):
    from civicelections.publication_pg import ElectionPublicationPgRepository
    from civiclibrary.publication_pg import LibraryPublicationPgRepository

    library = department_pg_switch.open_library_store(
        tmp_path / "library.sqlite3", engine=engine
    )
    elections = department_pg_switch.open_elections_store(
        tmp_path / "elections.sqlite3", DESIGNATED, engine=engine
    )
    assert isinstance(library, LibraryPublicationPgRepository)
    assert isinstance(elections, ElectionPublicationPgRepository)
    for scope in ("library", "elections"):
        marker = department_pg_switch.authority_marker_path(
            tmp_path / f"{scope}.sqlite3"
        )
        assert marker.is_file()
        assert json.loads(marker.read_text(encoding="utf-8")) == {
            "version": 1,
            "scope": scope,
        }
        assert not department_pg_switch.marker_path(
            tmp_path / f"{scope}.sqlite3"
        ).exists()


@_needs_module_release
@_needs_postgres
def test_sqlite_when_postgres_packages_missing(tmp_path, engine, monkeypatch):
    from civicelections.publication import ElectionPublicationRepository
    from civiclibrary.publication import LibraryPublicationRepository

    monkeypatch.setitem(sys.modules, "civiclibrary.publication_pg", None)
    monkeypatch.setitem(sys.modules, "civiclibrary.migrate_sqlite_to_pg", None)
    monkeypatch.setitem(sys.modules, "civicelections.publication_pg", None)
    monkeypatch.setitem(sys.modules, "civicelections.migrate_sqlite_to_pg", None)

    library = department_pg_switch.open_library_store(
        tmp_path / "library.sqlite3", engine=engine
    )
    elections = department_pg_switch.open_elections_store(
        tmp_path / "elections.sqlite3", DESIGNATED, engine=engine
    )
    assert type(library) is LibraryPublicationRepository
    assert type(elections) is ElectionPublicationRepository


@_needs_module_release
@_needs_postgres
def test_library_one_time_copy_keeps_history_and_sha256(tmp_path, engine):
    _principals()
    from civiclibrary.publication_pg import LibraryPublicationPgRepository

    sqlite_path = tmp_path / "library.sqlite3"
    sqlite_repo, identifiers = _build_library_store(sqlite_path)
    before = sqlite_path.read_bytes()
    history_before = {
        identifier: _library_history(sqlite_repo, identifier)
        for identifier in identifiers
    }
    assert [len(history_before[identifier]) for identifier in identifiers] == [2, 1]

    store = department_pg_switch.open_library_store(sqlite_path, engine=engine)
    assert isinstance(store, LibraryPublicationPgRepository)
    history_after = {
        identifier: _library_history(store, identifier) for identifier in identifiers
    }
    _assert_same_history(history_before, history_after)

    # The SQLite store was read, never changed.
    assert sqlite_path.read_bytes() == before
    assert department_pg_switch.marker_path(sqlite_path).is_file()


@_needs_module_release
@_needs_postgres
def test_elections_one_time_copy_keeps_history_and_sha256(tmp_path, engine):
    _principals()
    from civicelections.publication_pg import ElectionPublicationPgRepository

    sqlite_path = tmp_path / "elections.sqlite3"
    sqlite_repo, identifiers = _build_elections_store(sqlite_path)
    before = sqlite_path.read_bytes()
    history_before = {
        identifier: _elections_history(sqlite_repo, identifier)
        for identifier in identifiers
    }

    store = department_pg_switch.open_elections_store(
        sqlite_path, DESIGNATED, engine=engine
    )
    assert isinstance(store, ElectionPublicationPgRepository)
    history_after = {
        identifier: _elections_history(store, identifier) for identifier in identifiers
    }
    _assert_same_history(history_before, history_after)
    assert sqlite_path.read_bytes() == before
    assert department_pg_switch.marker_path(sqlite_path).is_file()


@_needs_module_release
@_needs_postgres
def test_second_start_copies_nothing(tmp_path, engine, monkeypatch):
    _principals()
    import civiclibrary.migrate_sqlite_to_pg as migrate_module

    sqlite_path = tmp_path / "library.sqlite3"
    _build_library_store(sqlite_path)
    calls = []
    real_migrate = migrate_module.migrate

    def counting_migrate(path, engine_):
        calls.append(path)
        return real_migrate(path, engine_)

    monkeypatch.setattr(migrate_module, "migrate", counting_migrate)

    department_pg_switch.open_library_store(sqlite_path, engine=engine)
    department_pg_switch.open_library_store(sqlite_path, engine=engine)
    assert calls == [sqlite_path]

    with engine.connect() as connection:
        revisions = connection.execute(
            sa.text(
                "SELECT count(*) FROM townlight_core_source_revisions "
                "WHERE scope_id = 'library'"
            )
        ).scalar()
    assert revisions == 3


@_needs_module_release
@_needs_postgres
def test_failed_copy_writes_no_marker_and_keeps_sqlite(
    tmp_path, engine, monkeypatch
):
    _principals()
    import civiclibrary.migrate_sqlite_to_pg as migrate_module
    from civiclibrary.publication import LibraryPublicationRepository

    sqlite_path = tmp_path / "library.sqlite3"
    _build_library_store(sqlite_path)

    def broken_migrate(path, engine_):
        raise RuntimeError("synthetic copy failure")

    monkeypatch.setattr(migrate_module, "migrate", broken_migrate)

    store = department_pg_switch.open_library_store(sqlite_path, engine=engine)
    assert type(store) is LibraryPublicationRepository
    assert not department_pg_switch.marker_path(sqlite_path).exists()
    with engine.connect() as connection:
        revisions = connection.execute(
            sa.text(
                "SELECT count(*) FROM townlight_core_source_revisions "
                "WHERE scope_id = 'library'"
            )
        ).scalar()
    assert revisions == 0


# --- the city self-approval setting (no database needed) ------------------
#
# ``TOWNLIGHT_SELF_APPROVAL`` is one city setting for Library, Utilities and
# Elections.  These tests swap in a recording store type, so they run without
# a PostgreSQL database and without the Phase 2 module release.


class _RecordingRepository:
    """Stand-in PostgreSQL store that records the keywords it was built with."""

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


@pytest.fixture()
def recorded(monkeypatch):
    """Record the keywords each department store was constructed with."""
    calls = {}

    def fake_migrate(path, engine):
        return {"inserted": 0}

    def factory(scope):
        class Recording(_RecordingRepository):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                calls[scope] = kwargs

        return Recording, fake_migrate

    monkeypatch.setattr(department_pg_switch, "_postgres_imports", factory)
    return calls


@pytest.fixture()
def fake_engine():
    engine = sa.create_engine("sqlite://")
    try:
        yield engine
    finally:
        engine.dispose()


def _open_all_stores(tmp_path, engine):
    """Open all four PostgreSQL stores; the SQLite paths never exist."""
    department_pg_switch.open_library_store(tmp_path / "library.sqlite3", engine=engine)
    department_pg_switch.open_utilities_store(
        tmp_path / "utilities.sqlite3", object(), engine=engine
    )
    department_pg_switch.open_elections_store(
        tmp_path / "elections.sqlite3", DESIGNATED, engine=engine
    )
    department_pg_switch.open_safety_store(tmp_path / "safety.sqlite3", engine=engine)


def _open_scope(scope, path, engine):
    if scope == "library":
        return department_pg_switch.open_library_store(path, engine=engine)
    if scope == "elections":
        return department_pg_switch.open_elections_store(path, DESIGNATED, engine=engine)
    if scope == "safety":
        return department_pg_switch.open_safety_store(path, engine=engine)
    return department_pg_switch.open_utilities_store(path, object(), engine=engine)


@pytest.mark.parametrize("scope", ["library", "utilities", "elections", "safety"])
def test_postgres_open_writes_authority_marker(
    tmp_path, fake_engine, recorded, scope
):
    path = tmp_path / f"{scope}.sqlite3"

    store = _open_scope(scope, path, fake_engine)

    assert isinstance(store, _RecordingRepository)
    marker = department_pg_switch.authority_marker_path(path)
    assert marker.is_file()
    assert json.loads(marker.read_text(encoding="utf-8")) == {
        "version": 1,
        "scope": scope,
    }
    assert not path.exists()
    assert not department_pg_switch.marker_path(path).exists()


@pytest.mark.parametrize("scope", ["library", "utilities", "elections", "safety"])
def test_authority_marker_not_written_when_repository_build_fails(
    tmp_path, fake_engine, monkeypatch, scope
):
    def failing_imports(_scope):
        class FailingRepository:
            def __init__(self, *args, **kwargs):
                raise RuntimeError("synthetic store build failure")

        return FailingRepository, lambda path, engine: {"inserted": 0}

    monkeypatch.setattr(department_pg_switch, "_postgres_imports", failing_imports)
    path = tmp_path / f"{scope}.sqlite3"

    with pytest.raises(RuntimeError, match="synthetic store build failure"):
        _open_scope(scope, path, fake_engine)

    assert not department_pg_switch.authority_marker_path(path).exists()
    assert not department_pg_switch.marker_path(path).exists()
    assert not path.exists()


@pytest.mark.parametrize("scope", ["library", "utilities", "elections", "safety"])
def test_authority_marker_write_error_warns_and_returns_postgres(
    tmp_path, fake_engine, recorded, monkeypatch, caplog, scope
):
    missing_parent = tmp_path / "missing-dir"

    def unwritable_marker(sqlite_path):
        return missing_parent / (Path(sqlite_path).name + ".pg-authority.json")

    monkeypatch.setattr(
        department_pg_switch, "authority_marker_path", unwritable_marker
    )
    path = tmp_path / f"{scope}.sqlite3"

    with caplog.at_level(
        logging.WARNING, logger="townlight_runtime.department_pg_switch"
    ):
        store = _open_scope(scope, path, fake_engine)

    assert isinstance(store, _RecordingRepository)
    assert any(
        "authority marker" in record.getMessage() for record in caplog.records
    )
    assert not (missing_parent / (path.name + ".pg-authority.json")).exists()


def test_self_approval_unset_passes_no_keyword(tmp_path, fake_engine, recorded, monkeypatch):
    monkeypatch.delenv("TOWNLIGHT_SELF_APPROVAL", raising=False)

    _open_all_stores(tmp_path, fake_engine)

    # Safety never follows the city setting: self-approval is always prohibited.
    assert recorded == {
        "library": {},
        "utilities": {},
        "elections": {},
        "safety": {"self_approval_policy": "prohibit"},
    }


def test_self_approval_allow_passes_through(tmp_path, fake_engine, recorded, monkeypatch):
    monkeypatch.setenv("TOWNLIGHT_SELF_APPROVAL", "  Allow  ")

    _open_all_stores(tmp_path, fake_engine)

    expected = {"self_approval_policy": "allow"}
    assert recorded == {
        "library": expected,
        "utilities": expected,
        "elections": expected,
        "safety": {"self_approval_policy": "prohibit"},
    }


def test_self_approval_prohibit_passes_through(tmp_path, fake_engine, recorded, monkeypatch):
    monkeypatch.setenv("TOWNLIGHT_SELF_APPROVAL", "prohibit")

    _open_all_stores(tmp_path, fake_engine)

    expected = {"self_approval_policy": "prohibit"}
    assert recorded == {
        "library": expected,
        "utilities": expected,
        "elections": expected,
        "safety": expected,
    }


def test_self_approval_bad_value_fails_closed_with_warning(
    tmp_path, fake_engine, recorded, monkeypatch, caplog
):
    monkeypatch.setenv("TOWNLIGHT_SELF_APPROVAL", "sometimes")

    with caplog.at_level(
        logging.WARNING, logger="townlight_runtime.department_pg_switch"
    ):
        _open_all_stores(tmp_path, fake_engine)

    expected = {"self_approval_policy": "prohibit"}
    assert recorded == {
        "library": expected,
        "utilities": expected,
        "elections": expected,
        "safety": expected,
    }
    assert any(
        "TOWNLIGHT_SELF_APPROVAL" in record.getMessage()
        for record in caplog.records
    )


@pytest.mark.parametrize("setting", [None, "allow", "sometimes"])
def test_safety_self_approval_is_always_prohibited(
    tmp_path, fake_engine, recorded, monkeypatch, setting
):
    if setting is None:
        monkeypatch.delenv("TOWNLIGHT_SELF_APPROVAL", raising=False)
    else:
        monkeypatch.setenv("TOWNLIGHT_SELF_APPROVAL", setting)

    store = department_pg_switch.open_safety_store(
        tmp_path / "safety.sqlite3", engine=fake_engine
    )

    assert isinstance(store, _RecordingRepository)
    assert recorded == {"safety": {"self_approval_policy": "prohibit"}}
