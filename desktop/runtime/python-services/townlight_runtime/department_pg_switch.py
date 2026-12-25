"""Choose the PostgreSQL stores for Utilities, Library, Elections, and Safety at runtime.

When the runtime has a PostgreSQL ``DATABASE_URL`` and the module's
PostgreSQL backend is installed, the Utilities, Library, Elections, and Safety
workpaper stores run on Core's shared PostgreSQL tables instead of their
SQLite files.  The first time a store is opened this way, an existing
``utilities.sqlite3``, ``library.sqlite3``, ``elections.sqlite3``, or
``safety.sqlite3`` is copied
into PostgreSQL once and a marker file is written next to the SQLite file
(``<name>.pg-copy-done.json``).  The SQLite file itself is only ever read: it
is never deleted or modified.

Once a PostgreSQL repository has been built, an authority marker
(``<name>.pg-authority.json``) is written next to the SQLite file.  That
marker or the copy marker means this department's records are kept in
PostgreSQL.  If PostgreSQL then cannot be opened (no ``DATABASE_URL``, a
missing package, or a failed copy), the open refuses to fall back to SQLite:
it records the department as ``unavailable``, logs an error, and raises
:class:`DepartmentStoreUnavailable`.  Only a host with neither marker (a
fresh SQLite-only install) falls back to SQLite.  Strict mode
(``TOWNLIGHT_SPINE_STRICT=1``) still raises
:class:`townlight_runtime.spine_status.SpineFallbackError` on any fallback.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from townlight_runtime import spine_status

logger = logging.getLogger(__name__)

_DATABASE_ENV = "DATABASE_URL"
_MARKER_SUFFIX = ".pg-copy-done.json"
_MARKER_VERSION = 1
_AUTHORITY_SUFFIX = ".pg-authority.json"
_AUTHORITY_VERSION = 1
_SELF_APPROVAL_ENV = "TOWNLIGHT_SELF_APPROVAL"
_SELF_APPROVAL_VALUES = ("allow", "prohibit")


class DepartmentStoreUnavailable(spine_status.SpineFallbackError):
    """PostgreSQL keeps this department's records but cannot be opened."""


def _self_approval_kwargs() -> dict[str, str]:
    """Return the city's self-approval answer for the PostgreSQL stores.

    ``TOWNLIGHT_SELF_APPROVAL`` is one setting for Utilities, Library, and
    Elections.  ``allow`` and ``prohibit`` pass through to the store.  An unset
    or empty value returns no keyword, so each store keeps its own default and
    older store builds, whose constructors reject the keyword, keep working.
    Any other value is a typo or a stray value and fails closed to ``prohibit``
    with a logged warning.  Safety never uses this setting: self-approval is
    always prohibited for Safety D20.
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


def authority_marker_path(sqlite_path: str | os.PathLike[str]) -> Path:
    """Return the PostgreSQL authority marker path for a SQLite store."""
    path = Path(sqlite_path)
    return path.with_name(path.name + _AUTHORITY_SUFFIX)


def _write_authority_marker(sqlite_path: Path, scope: str) -> None:
    """Record that this department's records live in PostgreSQL."""
    marker = authority_marker_path(sqlite_path)
    if marker.exists():
        return
    try:
        marker.write_text(
            json.dumps(
                {"version": _AUTHORITY_VERSION, "scope": scope}, sort_keys=True
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError:
        # The PostgreSQL store is open and usable even if the marker cannot be
        # written; keep serving it.
        logger.warning(
            "Could not write the %s PostgreSQL authority marker %s",
            scope,
            marker,
        )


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
        if scope == "safety":
            from civicsafety.d20_pg import SafetyD20PgRepository
            from civicsafety.migrate_sqlite_to_pg import migrate

            return SafetyD20PgRepository, migrate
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


def _unavailable_message(label: str, reason: str) -> str:
    """Return the plain staff-facing message for an unavailable store."""
    text = reason.strip()
    if text and not text.endswith("."):
        text += "."
    return (
        f"{label} records on this computer are kept in PostgreSQL, and "
        f"Townlight cannot open them because {text} Townlight did not switch "
        "to the old file, so new records are not split between two places. "
        "Fix the problem, then restart the services."
    )


def _fallback_or_unavailable(
    sqlite_path: Path,
    scope: str,
    label: str,
    missing: str,
    open_sqlite: Callable[[], object],
) -> object:
    """Handle a PostgreSQL miss: refuse SQLite if records moved, else fall back.

    With strict mode on, ``record_fallback`` raises ``SpineFallbackError`` just
    as before.  Otherwise the authority or copy marker means this department's
    records are in PostgreSQL, so the open refuses to build SQLite and raises
    ``DepartmentStoreUnavailable`` instead.  Only a host with neither marker
    falls back to its SQLite store.
    """
    scope_key = spine_status.department_scope(scope)
    if spine_status.strict_enabled():
        spine_status.record_fallback(scope_key, "sqlite", missing)
    if authority_marker_path(sqlite_path).exists() or marker_path(sqlite_path).exists():
        message = _unavailable_message(label, missing)
        spine_status.record_backend(scope_key, "unavailable", missing)
        logger.error("%s", message)
        raise DepartmentStoreUnavailable(message)
    spine_status.record_fallback(scope_key, "sqlite", missing)
    return open_sqlite()


def open_utilities_store(
    sqlite_path: str | os.PathLike[str],
    bridge: Any,
    *,
    engine: Engine | None = None,
) -> object:
    """Return the Utilities workflow store for this runtime.

    Uses the PostgreSQL store when an engine is available and the packages
    import; otherwise returns the SQLite store at ``sqlite_path`` unless a
    PostgreSQL marker shows Utilities records are already kept in PostgreSQL,
    in which case it raises ``DepartmentStoreUnavailable``.  The bridge is
    shared by both stores, so a reply delivered before the copy keeps its first
    receipt and is never sent twice.
    """
    path = Path(sqlite_path)
    selected = engine if engine is not None else runtime_engine()
    imports = _postgres_imports("utilities") if selected is not None else None
    if selected is not None and imports is not None:
        repository_type, migrate = imports
        if _copy_once(path, selected, migrate, "utilities") != "failed":
            repository = repository_type(
                selected, bridge, **_self_approval_kwargs()
            )
            _write_authority_marker(path, "utilities")
            spine_status.record_backend(
                spine_status.department_scope("utilities"),
                "postgres",
                "PostgreSQL is available and the Utilities PostgreSQL store is installed",
            )
            return repository
        missing = "the one-time copy of the Utilities SQLite store into PostgreSQL failed"
    elif selected is None:
        missing = "DATABASE_URL is not set to a PostgreSQL connection string"
    else:
        missing = "the Utilities PostgreSQL store package is not installed"

    def _open_sqlite() -> object:
        from civicutility.workflow import UtilityWorkflowRepository

        return UtilityWorkflowRepository(path, bridge)

    return _fallback_or_unavailable(
        path, "utilities", "Utilities", missing, _open_sqlite
    )


def open_library_store(
    sqlite_path: str | os.PathLike[str],
    *,
    engine: Engine | None = None,
) -> object:
    """Return the Library publication store for this runtime.

    Uses the PostgreSQL store when an engine is available and the packages
    import; otherwise returns the SQLite store at ``sqlite_path`` unless a
    PostgreSQL marker shows Library records are already kept in PostgreSQL,
    in which case it raises ``DepartmentStoreUnavailable``.
    """
    path = Path(sqlite_path)
    selected = engine if engine is not None else runtime_engine()
    imports = _postgres_imports("library") if selected is not None else None
    if selected is not None and imports is not None:
        repository_type, migrate = imports
        if _copy_once(path, selected, migrate, "library") != "failed":
            repository = repository_type(selected, **_self_approval_kwargs())
            _write_authority_marker(path, "library")
            spine_status.record_backend(
                spine_status.department_scope("library"),
                "postgres",
                "PostgreSQL is available and the Library PostgreSQL store is installed",
            )
            return repository
        missing = "the one-time copy of the Library SQLite store into PostgreSQL failed"
    elif selected is None:
        missing = "DATABASE_URL is not set to a PostgreSQL connection string"
    else:
        missing = "the Library PostgreSQL store package is not installed"

    def _open_sqlite() -> object:
        from civiclibrary.publication import LibraryPublicationRepository

        return LibraryPublicationRepository(path)

    return _fallback_or_unavailable(path, "library", "Library", missing, _open_sqlite)


def open_elections_store(
    sqlite_path: str | os.PathLike[str],
    designated_officials: frozenset[str],
    *,
    engine: Engine | None = None,
) -> object:
    """Return the Elections publication store for this runtime.

    Uses the PostgreSQL store when an engine is available and the packages
    import; otherwise returns the SQLite store at ``sqlite_path`` unless a
    PostgreSQL marker shows Elections records are already kept in PostgreSQL,
    in which case it raises ``DepartmentStoreUnavailable``.
    """
    path = Path(sqlite_path)
    officials = frozenset(designated_officials)
    selected = engine if engine is not None else runtime_engine()
    imports = _postgres_imports("elections") if selected is not None else None
    if selected is not None and imports is not None:
        repository_type, migrate = imports
        if _copy_once(path, selected, migrate, "elections") != "failed":
            repository = repository_type(
                selected, officials, **_self_approval_kwargs()
            )
            _write_authority_marker(path, "elections")
            spine_status.record_backend(
                spine_status.department_scope("elections"),
                "postgres",
                "PostgreSQL is available and the Elections PostgreSQL store is installed",
            )
            return repository
        missing = "the one-time copy of the Elections SQLite store into PostgreSQL failed"
    elif selected is None:
        missing = "DATABASE_URL is not set to a PostgreSQL connection string"
    else:
        missing = "the Elections PostgreSQL store package is not installed"

    def _open_sqlite() -> object:
        from civicelections.publication import ElectionPublicationRepository

        return ElectionPublicationRepository(path, officials)

    return _fallback_or_unavailable(
        path, "elections", "Elections", missing, _open_sqlite
    )


def open_safety_store(
    sqlite_path: str | os.PathLike[str],
    *,
    engine: Engine | None = None,
) -> object:
    """Return the Safety D20 store for this runtime.

    Uses the PostgreSQL store when an engine is available and the packages
    import; otherwise returns the SQLite store at ``sqlite_path`` unless a
    PostgreSQL marker shows Safety records are already kept in PostgreSQL,
    in which case it raises ``DepartmentStoreUnavailable``.  Self-approval is
    always prohibited for Safety and never follows ``TOWNLIGHT_SELF_APPROVAL``.
    """
    path = Path(sqlite_path)
    selected = engine if engine is not None else runtime_engine()
    imports = _postgres_imports("safety") if selected is not None else None
    if selected is not None and imports is not None:
        repository_type, migrate = imports
        if _copy_once(path, selected, migrate, "safety") != "failed":
            repository = repository_type(selected, self_approval_policy="prohibit")
            _write_authority_marker(path, "safety")
            spine_status.record_backend(
                spine_status.department_scope("safety"),
                "postgres",
                "PostgreSQL is available and the Safety PostgreSQL store is installed",
            )
            return repository
        missing = "the one-time copy of the Safety SQLite store into PostgreSQL failed"
    elif selected is None:
        missing = "DATABASE_URL is not set to a PostgreSQL connection string"
    else:
        missing = "the Safety PostgreSQL store package is not installed"

    def _open_sqlite() -> object:
        from civicsafety.d20 import SafetyD20SqliteRepository

        return SafetyD20SqliteRepository(path)

    return _fallback_or_unavailable(path, "safety", "Safety", missing, _open_sqlite)


__all__ = [
    "DepartmentStoreUnavailable",
    "authority_marker_path",
    "marker_path",
    "open_elections_store",
    "open_library_store",
    "open_safety_store",
    "open_utilities_store",
    "runtime_engine",
]
