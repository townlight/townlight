"""Choose the PostgreSQL stores for Utilities, Library, and Elections at runtime.

When the runtime has a PostgreSQL ``DATABASE_URL`` and the module's
PostgreSQL backend is installed, the Utilities, Library, and Elections
workpaper stores run on Core's shared PostgreSQL tables instead of their
SQLite files.  The first time a store is opened this way, an existing
``utilities.sqlite3``, ``library.sqlite3``, or ``elections.sqlite3`` is copied
into PostgreSQL once and a marker file is written next to the SQLite file
(``<name>.pg-copy-done.json``).  The SQLite file itself is only ever read: it
is never deleted or modified.

A copy that fails leaves no marker, logs the error, and the caller keeps
using SQLite.  Missing PostgreSQL packages fall back to SQLite with a logged
warning so the runtime still imports before the Phase 2 release installs the
new Core and module builds.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from townlight_runtime import spine_status

logger = logging.getLogger(__name__)

_DATABASE_ENV = "DATABASE_URL"
_MARKER_SUFFIX = ".pg-copy-done.json"
_MARKER_VERSION = 1
_SELF_APPROVAL_ENV = "TOWNLIGHT_SELF_APPROVAL"
_SELF_APPROVAL_VALUES = ("allow", "prohibit")


def _self_approval_kwargs() -> dict[str, str]:
    """Return the city's self-approval answer for the PostgreSQL stores.

    ``TOWNLIGHT_SELF_APPROVAL`` is one setting for all three departments.
    ``allow`` and ``prohibit`` pass through to the store.  An unset or empty
    value returns no keyword, so each store keeps its own default and older
    store builds, whose constructors reject the keyword, keep working.  Any
    other value is a typo or a stray value and fails closed to ``prohibit``
    with a logged warning.
    """
    configured = os.environ.get(_SELF_APPROVAL_ENV)
    value = (configured or "").strip().lower()
    if not value:
        return {}
    if value in _SELF_APPROVAL_VALUES:
        return {"self_approval_policy": value}
    logger.warning(
        "Unrecognized %s value %r; using %r so nobody can approve their own work",
        _SELF_APPROVAL_ENV,
        configured,
        "prohibit",
    )
    return {"self_approval_policy": "prohibit"}


def _sync_database_url(url: str) -> str:
    """Return a synchronous psycopg2 URL for a PostgreSQL connection string."""
    return (
        url.replace("postgresql+asyncpg", "postgresql+psycopg2")
        .replace("postgres+asyncpg", "postgresql+psycopg2")
        .replace("postgresql://", "postgresql+psycopg2://", 1)
        .replace("postgres://", "postgresql+psycopg2://", 1)
    )


def runtime_engine() -> Engine | None:
    """Return the runtime's PostgreSQL engine, or ``None`` when unavailable.

    The runtime's PostgreSQL URL is the supervisor-provided ``DATABASE_URL``
    (the same source every other runtime module reads).  A missing or
    non-PostgreSQL value means no PostgreSQL engine is available.
    """
    url = os.environ.get(_DATABASE_ENV, "").strip()
    if not url:
        return None
    if not url.startswith(("postgres://", "postgresql://", "postgresql+")):
        return None
    return create_engine(_sync_database_url(url), pool_pre_ping=True)


def marker_path(sqlite_path: str | os.PathLike[str]) -> Path:
    """Return the one-time-copy marker file path for a SQLite store."""
    path = Path(sqlite_path)
    return path.with_name(path.name + _MARKER_SUFFIX)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _copy_once(
    sqlite_path: Path,
    engine: Engine,
    migrate: Any,
    scope: str,
) -> str:
    """Copy a SQLite store into PostgreSQL once.

    Returns ``"already"`` when the marker exists, ``"none"`` when there is no
    SQLite file to copy, ``"copied"`` after a successful copy, and
    ``"failed"`` when the copy raised (no marker is written in that case).
    """
    marker = marker_path(sqlite_path)
    if marker.exists():
        return "already"
    if not sqlite_path.is_file():
        return "none"

    source_sha256 = _sha256_file(sqlite_path)
    try:
        report = migrate(sqlite_path, engine)
    except Exception:
        logger.exception(
            "Copying %s into PostgreSQL failed; no marker written and the "
            "runtime continues on SQLite at %s",
            scope,
            sqlite_path,
        )
        return "failed"

    inserted = report.get("inserted") if isinstance(report, dict) else None
    try:
        marker.write_text(
            json.dumps(
                {
                    "version": _MARKER_VERSION,
                    "scope": scope,
                    "source": sqlite_path.name,
                    "source_sha256": source_sha256,
                    "inserted": inserted,
                },
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError:
        # The copy itself succeeded; a marker write failure only means the
        # next start retries the idempotent copy.
        logger.warning(
            "Could not write the %s copy marker %s; the next start will retry",
            scope,
            marker,
        )
    logger.info(
        "Copied %s SQLite store %s into PostgreSQL once; SQLite file left in place",
        scope,
        sqlite_path,
        extra={"scope": scope, "inserted": inserted},
    )
    return "copied"


def _postgres_imports(scope: str) -> tuple[Any, Any] | None:
    """Import a module's PostgreSQL store and migrator, or return ``None``."""
    try:
        if scope == "utilities":
            from civicutility.migrate_sqlite_to_pg import migrate
            from civicutility.workflow_pg import UtilityWorkflowPgRepository

            return UtilityWorkflowPgRepository, migrate
        if scope == "library":
            from civiclibrary.migrate_sqlite_to_pg import migrate
            from civiclibrary.publication_pg import LibraryPublicationPgRepository

            return LibraryPublicationPgRepository, migrate
        from civicelections.migrate_sqlite_to_pg import migrate
        from civicelections.publication_pg import ElectionPublicationPgRepository

        return ElectionPublicationPgRepository, migrate
    except ImportError as exc:
        logger.warning(
            "PostgreSQL %s store is not installed (%s); using SQLite",
            scope,
            exc,
        )
        return None


def open_utilities_store(
    sqlite_path: str | os.PathLike[str],
    bridge: Any,
    *,
    engine: Engine | None = None,
) -> object:
    """Return the Utilities workflow store for this runtime.

    Uses the PostgreSQL store when an engine is available and the packages
    import; otherwise returns the SQLite store at ``sqlite_path``.  The bridge
    is shared by both stores, so a reply delivered before the copy keeps its
    first receipt and is never sent twice.
    """
    path = Path(sqlite_path)
    selected = engine if engine is not None else runtime_engine()
    imports = _postgres_imports("utilities") if selected is not None else None
    if selected is not None and imports is not None:
        repository_type, migrate = imports
        if _copy_once(path, selected, migrate, "utilities") != "failed":
            spine_status.record_backend(
                spine_status.department_scope("utilities"),
                "postgres",
                "PostgreSQL is available and the Utilities PostgreSQL store is installed",
            )
            return repository_type(selected, bridge, **_self_approval_kwargs())
        missing = "the one-time copy of the Utilities SQLite store into PostgreSQL failed"
    elif selected is None:
        missing = "DATABASE_URL is not set to a PostgreSQL connection string"
    else:
        missing = "the Utilities PostgreSQL store package is not installed"

    spine_status.record_fallback(
        spine_status.department_scope("utilities"), "sqlite", missing
    )

    from civicutility.workflow import UtilityWorkflowRepository

    return UtilityWorkflowRepository(path, bridge)


def open_library_store(
    sqlite_path: str | os.PathLike[str],
    *,
    engine: Engine | None = None,
) -> object:
    """Return the Library publication store for this runtime.

    Uses the PostgreSQL store when an engine is available and the packages
    import; otherwise returns the SQLite store at ``sqlite_path``.
    """
    path = Path(sqlite_path)
    selected = engine if engine is not None else runtime_engine()
    imports = _postgres_imports("library") if selected is not None else None
    if selected is not None and imports is not None:
        repository_type, migrate = imports
        if _copy_once(path, selected, migrate, "library") != "failed":
            spine_status.record_backend(
                spine_status.department_scope("library"),
                "postgres",
                "PostgreSQL is available and the Library PostgreSQL store is installed",
            )
            return repository_type(selected, **_self_approval_kwargs())
        missing = "the one-time copy of the Library SQLite store into PostgreSQL failed"
    elif selected is None:
        missing = "DATABASE_URL is not set to a PostgreSQL connection string"
    else:
        missing = "the Library PostgreSQL store package is not installed"

    spine_status.record_fallback(
        spine_status.department_scope("library"), "sqlite", missing
    )

    from civiclibrary.publication import LibraryPublicationRepository

    return LibraryPublicationRepository(path)


def open_elections_store(
    sqlite_path: str | os.PathLike[str],
    designated_officials: frozenset[str],
    *,
    engine: Engine | None = None,
) -> object:
    """Return the Elections publication store for this runtime.

    Uses the PostgreSQL store when an engine is available and the packages
    import; otherwise returns the SQLite store at ``sqlite_path``.
    """
    path = Path(sqlite_path)
    officials = frozenset(designated_officials)
    selected = engine if engine is not None else runtime_engine()
    imports = _postgres_imports("elections") if selected is not None else None
    if selected is not None and imports is not None:
        repository_type, migrate = imports
        if _copy_once(path, selected, migrate, "elections") != "failed":
            spine_status.record_backend(
                spine_status.department_scope("elections"),
                "postgres",
                "PostgreSQL is available and the Elections PostgreSQL store is installed",
            )
            return repository_type(selected, officials, **_self_approval_kwargs())
        missing = "the one-time copy of the Elections SQLite store into PostgreSQL failed"
    elif selected is None:
        missing = "DATABASE_URL is not set to a PostgreSQL connection string"
    else:
        missing = "the Elections PostgreSQL store package is not installed"

    spine_status.record_fallback(
        spine_status.department_scope("elections"), "sqlite", missing
    )

    from civicelections.publication import ElectionPublicationRepository

    return ElectionPublicationRepository(path, officials)


__all__ = [
    "marker_path",
    "open_elections_store",
    "open_library_store",
    "open_utilities_store",
    "runtime_engine",
]
