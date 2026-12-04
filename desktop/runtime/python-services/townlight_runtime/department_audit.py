"""Hash-chained Records audit rows for department staff state changes.

Utilities, Library and Elections keep their workpapers in their own module
stores.  Every state change those stores accept is also appended to the
Records audit chain in the same request, so the audit trail stays complete.
Only identifiers, revision numbers, sha256 values and action names are stored
in the audit details; record content and personal data never are.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from townlight_records.audit.logger import write_audit_log

# Audit details carry no record content.  These are the only keys callers may
# supply, and each value is coerced to a short id/number/hash string.
_ALLOWED_DETAIL_KEYS = frozenset(
    {
        "action",
        "previous_revision",
        "revision",
        "sha256",
        "source_revision",
        "article_revision",
    }
)
_MAX_DETAIL_LENGTH = 128


class AuditWriteError(RuntimeError):
    """The audit row could not be written, so the request must fail."""


def _actor_id(actor: Any) -> UUID | None:
    identifier = getattr(actor, "id", None)
    if identifier is None:
        identifier = getattr(actor, "user_id", None)
    if identifier is None:
        return None
    if isinstance(identifier, UUID):
        return identifier
    try:
        return UUID(str(identifier))
    except (TypeError, ValueError, AttributeError):
        return None


def _safe_details(details: Mapping[str, Any] | None) -> dict[str, Any]:
    if not details:
        return {}
    cleaned: dict[str, Any] = {}
    for key, value in details.items():
        if key not in _ALLOWED_DETAIL_KEYS or value is None:
            continue
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            cleaned[key] = value
        else:
            text = str(value).strip()
            if not text:
                continue
            cleaned[key] = text[:_MAX_DETAIL_LENGTH]
    return cleaned


async def record_department_action(
    session: AsyncSession | None,
    actor: Any,
    module_id: str,
    action: str,
    resource_id: Any,
    details: Mapping[str, Any] | None = None,
) -> Any:
    """Append one audit row for a department state change and commit it.

    ``session`` is the Records async session injected into the request.  A
    ``None`` session means no Records session was injected (an isolated unit
    call); callers that own the request always pass a real session, and a
    write failure there raises ``AuditWriteError`` so the request fails.
    """
    if session is None:
        return None
    try:
        entry = await write_audit_log(
            session=session,
            action=action,
            resource_type=module_id,
            resource_id=None if resource_id is None else str(resource_id),
            user_id=_actor_id(actor),
            details=_safe_details(details),
            commit=False,
        )
        await session.commit()
        return entry
    except Exception as exc:
        await session.rollback()
        raise AuditWriteError(
            f"The audit record for {action} could not be written; "
            "the change is not reported as saved."
        ) from exc


__all__ = ["AuditWriteError", "record_department_action"]
