"""Authoritative staff-host initialization for Townlight department workpapers.

This module is server-only.  Callers must first enable the relevant domain and
initialize the existing 311 repository at
``app.state.desktop_service_requests``.  The helper refuses to create any
department SQLite database when that repository is absent, which prevents a
remote workstation or incomplete startup from silently creating alternate
stores.  Backups and restores are handled by the existing stop-writer
recursive process around the authoritative data directory.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NoReturn

from fastapi import HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute

from .department_pg_switch import (
    DepartmentStoreUnavailable,
    open_elections_store,
    open_library_store,
    open_safety_store,
    open_utilities_store,
    runtime_engine,
)
from .spine_status import DEPARTMENT_STORE_UNAVAILABLE_CODE
from .utilities_bridge import UtilitiesRequestBridge

_UTILITIES_DB = "utilities.sqlite3"
_LIBRARY_DB = "library.sqlite3"
_ELECTIONS_DB = "elections.sqlite3"
_SAFETY_DB = "safety.sqlite3"
_DATA_ENV = "TOWNLIGHT_DATA_DIR"
_REQUESTS_STATE = "desktop_service_requests"


class DepartmentStoreUnavailableResponse(HTTPException):
    """A department's stored 503 message plus the machine code and name."""

    def __init__(self, department: str, detail: str) -> None:
        super().__init__(status_code=503, detail=detail)
        self.department = department


class DepartmentStoreUnavailableRoute(APIRoute):
    """Return the department 503 body with the top-level machine code."""

    def get_route_handler(self) -> Any:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except DepartmentStoreUnavailableResponse as exc:
                return JSONResponse(
                    {
                        "detail": exc.detail,
                        "code": DEPARTMENT_STORE_UNAVAILABLE_CODE,
                        "department": exc.department,
                    },
                    status_code=503,
                )

        return handle


def raise_department_unavailable(
    request: Request, department: str, default_detail: str
) -> NoReturn:
    """Raise the staff 503 for a department whose store is ``None``.

    Only when ``state.desktop_department_unavailable`` has an entry for the
    department does the response body carry ``code`` and ``department``.  A
    503 without an entry keeps the existing detail-only body.
    """
    unavailable = (
        getattr(request.app.state, "desktop_department_unavailable", None) or {}
    )
    if department in unavailable:
        raise DepartmentStoreUnavailableResponse(
            department, unavailable[department] or default_detail
        )
    raise HTTPException(status_code=503, detail=default_detail)


def _application_state(domain_app: object) -> object:
    state = getattr(domain_app, "state", None)
    if state is None:
        raise RuntimeError("Townlight application state is not available")
    return state


def _require_existing_311_repository(state: object) -> object:
    repository = getattr(state, _REQUESTS_STATE, None)
    if repository is None:
        raise RuntimeError(
            "311 service repository is not initialized; refusing to create "
            "department workpapers"
        )
    return repository


def _authoritative_data_root(
    profile_root: str | os.PathLike[str],
    data_root: str | os.PathLike[str] | None,
) -> Path:
    if data_root is not None:
        path = Path(data_root)
    else:
        configured = os.environ.get(_DATA_ENV)
        if configured:
            path = Path(configured)
        else:
            path = Path(profile_root) / "Data"

    if not path.is_absolute():
        raise ValueError("Townlight data directory must be an absolute path")

    path.mkdir(parents=True, exist_ok=True)
    return path


def _load_election_settings(profile_root: Path) -> object:
    # The settings owner supplies this module.  Import it at call time so the
    # rest of department startup remains importable while integration lands.
    from .election_official_settings import ElectionOfficialSettings

    return ElectionOfficialSettings(profile_root).load()


def _designated_official_ids(settings: object) -> frozenset[str]:
    if isinstance(settings, Mapping):
        try:
            ids = settings["elections_official_ids"]
        except KeyError as exc:
            raise RuntimeError("election official settings are invalid") from exc
    else:
        ids = getattr(settings, "elections_official_ids", None)

    if ids is None or isinstance(ids, (str, bytes)):
        raise RuntimeError("election official settings are invalid")

    try:
        official_ids = frozenset(ids)
    except TypeError as exc:
        raise RuntimeError("election official settings are invalid") from exc

    if not all(isinstance(actor_id, str) for actor_id in official_ids):
        raise RuntimeError("election official settings are invalid")
    return official_ids


def initialize_department_workpapers(
    domain_app: object,
    profile_root: str | os.PathLike[str],
    *,
    data_root: str | os.PathLike[str] | None = None,
) -> None:
    """Initialize Utilities, Library, Elections, and Safety workpaper repositories.

    ``data_root`` is the explicit authoritative server directory.  When it is
    omitted, ``TOWNLIGHT_DATA_DIR`` is honored if set, otherwise
    ``profile_root / "Data"`` is used.  The resolved directory must be
    absolute and is created if needed.

    A department whose PostgreSQL store cannot be opened after its records
    moved to PostgreSQL is left with a ``None`` repository and a plain message
    in ``state.desktop_department_unavailable``; the other departments and the
    runtime start normally.  Every other error still propagates.
    """
    state = _application_state(domain_app)
    requests_repository = _require_existing_311_repository(state)

    profile_path = Path(profile_root)
    data_path = _authoritative_data_root(profile_path, data_root)

    election_settings = _load_election_settings(profile_path)
    official_ids = _designated_official_ids(election_settings)

    # Utilities, Library, Elections, and Safety use PostgreSQL when the runtime
    # has its database and the module's PostgreSQL backend is installed.
    pg_engine = runtime_engine()
    unavailable: dict[str, str] = {}
    utilities_repository = None
    try:
        utilities_repository = open_utilities_store(
            data_path / _UTILITIES_DB,
            UtilitiesRequestBridge(requests_repository),
            engine=pg_engine,
        )
    except DepartmentStoreUnavailable as exc:
        unavailable["utilities"] = str(exc)
    library_repository = None
    try:
        library_repository = open_library_store(
            data_path / _LIBRARY_DB, engine=pg_engine
        )
    except DepartmentStoreUnavailable as exc:
        unavailable["library"] = str(exc)
    elections_repository = None
    try:
        elections_repository = open_elections_store(
            data_path / _ELECTIONS_DB, official_ids, engine=pg_engine
        )
    except DepartmentStoreUnavailable as exc:
        unavailable["elections"] = str(exc)
    safety_repository = None
    try:
        safety_repository = open_safety_store(
            data_path / _SAFETY_DB, engine=pg_engine
        )
    except DepartmentStoreUnavailable as exc:
        unavailable["safety"] = str(exc)

    state.desktop_utilities = utilities_repository
    state.desktop_library = library_repository
    state.desktop_elections = elections_repository
    state.desktop_safety = safety_repository
    state.desktop_elections_officials = official_ids
    state.desktop_elections_settings = election_settings
    state.desktop_department_unavailable = unavailable


__all__ = [
    "DEPARTMENT_STORE_UNAVAILABLE_CODE",
    "DepartmentStoreUnavailableResponse",
    "DepartmentStoreUnavailableRoute",
    "initialize_department_workpapers",
    "raise_department_unavailable",
]
