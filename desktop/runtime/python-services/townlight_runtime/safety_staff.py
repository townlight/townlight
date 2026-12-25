"""Staff API for the Safety D20 public-information workflow.

Only approved public information, non-sensitive training records and reviewed
aggregate statistics are stored.  This router is host-authenticated: the
signed-in native role is mapped by ``staff_role_policy`` to the D20 role set
without editing Core's staff registry.
"""

from __future__ import annotations

import sqlite3
from typing import Annotated, Any
from uuid import UUID

from civicsafety.d20 import (
    Unauthorized,
    require_audit_reader,
)
from civicsafety.d20 import (
    SafetyPrincipal,
)
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool
from townlight_core.source_approval import (
    Conflict,
    InvalidInput,
    NotFound,
    SelfApprovalProhibited,
    SourceApprovalError,
)
from townlight_records.auth.desktop_session import validate_native_session
from townlight_records.database import get_async_session
from townlight_records.models.user import User, UserRole

from .department_audit import record_department_action
from .department_workpapers import (
    DepartmentStoreUnavailableRoute,
    raise_department_unavailable,
)
from .safety_schemas import (
    SafetyApproval,
    SafetyCreate,
    SafetyEdit,
    SafetyPublish,
    SafetyRetraction,
)
from .staff_role_policy import SAFETY_ROLES, staff_role

router = APIRouter(
    prefix="/desktop/v1/safety",
    tags=["safety"],
    route_class=DepartmentStoreUnavailableRoute,
)

ProofHeader = Annotated[str | None, Header(alias="X-Townlight-Session")]
Db = Annotated[AsyncSession, Depends(get_async_session)]

_MODULE = "safety"
_AUDIT_MODULE = "townlight_safety"
_SAFETY_MODULE = "townlight_safety"


def get_repository(request: Request) -> Any:
    repo = getattr(request.app.state, "desktop_safety", None)
    if repo is None:
        raise_department_unavailable(request, "safety", "safety unavailable")
    return repo


Repo = Annotated[Any, Depends(get_repository)]


async def current_actor(request: Request, session: Db, proof: ProofHeader = None) -> User:
    """Resolve the signed-in native account to a Safety D20 actor.

    Core's registry leaves ``police-records-clerk`` and ``read-only-auditor``
    without module grants, so the safety grant is applied here from the
    single host role policy instead of ``principal.allows_module``.
    """
    try:
        principal = validate_native_session(
            proof, profile_root=request.app.state.desktop_profile_root
        )
    except PermissionError as error:
        raise HTTPException(401, str(error)) from None
    if (
        _SAFETY_MODULE not in request.app.state.desktop_enabled_modules
        or principal.role not in SAFETY_ROLES
    ):
        raise HTTPException(403, "This account/profile cannot use this capability.")
    if not request.app.state.desktop_domain_enabled:
        raise HTTPException(503, "Domain migration is not activated; no work was accepted.")
    user = (
        await session.execute(select(User).where(func.lower(User.email) == principal.email))
    ).scalar_one_or_none()
    expected_role = UserRole.ADMIN if principal.role == "local-admin" else UserRole.STAFF
    sync = getattr(request.app.state, "desktop_identity_sync", None)
    if sync is not None and (user is None or user.role != expected_role or not user.is_active):
        try:
            await sync(session)
            await session.flush()
            user = await session.scalar(
                select(User).where(func.lower(User.email) == principal.email)
            )
            if (
                user is None
                or not user.is_active
                or user.must_change_password
                or user.role != expected_role
            ):
                raise ValueError
            await session.commit()
        except ValueError:
            await session.rollback()
            raise HTTPException(
                403, "Native identity reconciliation requires administrator attention."
            ) from None
        except Exception:
            await session.rollback()
            raise
    if (
        user is None
        or not user.is_active
        or user.must_change_password
        or user.role != expected_role
    ):
        raise HTTPException(403, "The native account has no valid mapped identity.")
    request.state.native_actor_id = user.id
    request.state.native_role = principal.role
    return user


Actor = Annotated[User, Depends(current_actor)]


async def _call(func: Any, *args: Any, **kwargs: Any) -> Any:
    try:
        return await run_in_threadpool(func, *args, **kwargs)
    except InvalidInput as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SelfApprovalProhibited as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc)
            or "self-approval is prohibited; a different named approver is required",
        ) from exc
    except Conflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Unauthorized as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except SourceApprovalError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (sqlite3.Error, SQLAlchemyError) as exc:
        raise HTTPException(status_code=503, detail="safety storage unavailable") from exc


def _actor_id(actor: User) -> str:
    identifier = getattr(actor, "id", None)
    if identifier is None:
        identifier = getattr(actor, "user_id", None)
    if identifier is None:
        identifier = getattr(actor, "subject", None)
    return "" if identifier is None else str(identifier)


def _display_name(actor: User, actor_id: str) -> str:
    for attribute in ("full_name", "email"):
        value = getattr(actor, attribute, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return actor_id


def _native_roles(request: Request) -> frozenset[str]:
    role = staff_role(_SAFETY_MODULE, getattr(request.state, "native_role", None))
    return frozenset({role}) if role is not None else frozenset()


def _principal(actor: User, request: Request) -> SafetyPrincipal:
    actor_id = _actor_id(actor)
    return SafetyPrincipal(
        actor_id=actor_id,
        display_name=_display_name(actor, actor_id),
        roles=_native_roles(request),
    )


@router.get("/items")
async def list_items(actor: Actor, request: Request, repo: Repo) -> Any:
    return await _call(repo.list_items, _principal(actor, request))


@router.post("/items")
async def create_item(
    payload: SafetyCreate, actor: Actor, request: Request, repo: Repo, session: Db
) -> Any:
    data = payload.model_dump(exclude_none=True)
    kind = data.pop("kind")
    result = await _call(repo.create, _principal(actor, request), kind, **data)
    await record_department_action(
        session,
        actor,
        _AUDIT_MODULE,
        "save-safety-item",
        result.get("id"),
        {"revision": result.get("revision"), "sha256": result.get("sha256")},
    )
    return result


@router.get("/items/{identifier}")
async def get_item(
    identifier: UUID,
    actor: Actor,
    request: Request,
    repo: Repo,
    revision: int | None = Query(default=None, ge=1),
) -> Any:
    return await _call(repo.get, _principal(actor, request), str(identifier), revision)


@router.post("/items/{identifier}/revisions")
async def edit_item(
    identifier: UUID,
    payload: SafetyEdit,
    actor: Actor,
    request: Request,
    repo: Repo,
    session: Db,
) -> Any:
    data = payload.model_dump(exclude_unset=True, exclude_none=True)
    expected_revision = data.pop("expected_revision")
    result = await _call(
        repo.edit,
        _principal(actor, request),
        str(identifier),
        expected_revision,
        **data,
    )
    await record_department_action(
        session,
        actor,
        _AUDIT_MODULE,
        "save-safety-item",
        identifier,
        {
            "previous_revision": expected_revision,
            "revision": result.get("revision"),
            "sha256": result.get("sha256"),
        },
    )
    return result


@router.post("/items/{identifier}/approval")
async def approve_item(
    identifier: UUID,
    payload: SafetyApproval,
    actor: Actor,
    request: Request,
    repo: Repo,
    session: Db,
) -> Any:
    result = await _call(
        repo.approve,
        _principal(actor, request),
        str(identifier),
        payload.expected_revision,
        payload.expected_sha256,
    )
    await record_department_action(
        session,
        actor,
        _AUDIT_MODULE,
        "approve-safety-item",
        identifier,
        {"revision": result.get("revision"), "sha256": result.get("sha256")},
    )
    return result


@router.post("/items/{identifier}/publish")
async def publish_item(
    identifier: UUID,
    payload: SafetyPublish,
    actor: Actor,
    request: Request,
    repo: Repo,
    session: Db,
) -> Any:
    result = await _call(
        repo.publish,
        _principal(actor, request),
        str(identifier),
        payload.expected_revision,
        payload.expected_sha256,
        target_kind=payload.target_kind,
        target_id=payload.target_id,
    )
    await record_department_action(
        session,
        actor,
        _AUDIT_MODULE,
        "publish-safety-item",
        identifier,
        {"revision": result.get("revision"), "sha256": result.get("sha256")},
    )
    return result


@router.post("/items/{identifier}/retraction")
async def retract_item(
    identifier: UUID,
    payload: SafetyRetraction,
    actor: Actor,
    request: Request,
    repo: Repo,
    session: Db,
) -> Any:
    result = await _call(
        repo.retract,
        _principal(actor, request),
        str(identifier),
        payload.revision,
        payload.reason,
    )
    release = result.get("release") if isinstance(result, dict) else None
    digest = (
        release.get("sha256")
        if isinstance(release, dict)
        else None
    ) or (result.get("sha256") if isinstance(result, dict) else None)
    await record_department_action(
        session,
        actor,
        _AUDIT_MODULE,
        "retract-safety-item",
        identifier,
        {"revision": payload.revision, "sha256": digest},
    )
    return result


@router.get("/items/{identifier}/audit")
async def item_audit(
    identifier: UUID,
    actor: Actor,
    request: Request,
    repo: Repo,
) -> Any:
    return await _call(repo.audit_trail, _principal(actor, request), str(identifier))


@router.get("/audit/verify")
async def verify_audit(
    actor: Actor,
    request: Request,
    repo: Repo,
) -> Any:
    principal = _principal(actor, request)
    try:
        await run_in_threadpool(require_audit_reader, principal)
    except Unauthorized as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    valid, events = await _call(repo.verify_audit_chain)
    return {"valid": valid, "events": events}


@router.get("/items/{identifier}/source")
async def item_source(
    identifier: UUID,
    actor: Actor,
    request: Request,
    repo: Repo,
    revision: int | None = Query(default=None, ge=1),
) -> Any:
    return await _call(repo.public_release, str(identifier), revision)


__all__ = ["current_actor", "get_repository", "router"]
