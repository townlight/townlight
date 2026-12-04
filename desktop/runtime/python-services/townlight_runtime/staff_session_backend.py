# SPDX-License-Identifier: Apache-2.0
"""Staff-session backends for the shared Windows host.

The shared host keeps staff-session grants in Townlight Core's durable
``StaffSessionStore`` on the runtime's PostgreSQL database, so a grant
survives a restart and every worker process sees the same grant.

When that store is not available (an older Core without
``townlight_core.auth.session_store``, or no PostgreSQL engine) the runtime
keeps today's process-local memory dict, still capped at 256 grants, and logs
one clear warning.  The memory backend is the only place the cap remains.

Only a SHA-256 digest of the sign-in proof is ever used as the key; the proof
itself is never stored.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime

from townlight_runtime import spine_status

logger = logging.getLogger(__name__)

MAX_MEMORY_GRANTS = 256
_REVOKED_BY = "shared-host"


class SessionCapacityError(RuntimeError):
    """Raised when the memory backend cannot hold another active grant."""


@dataclass(frozen=True)
class SessionGrant:
    """One active staff-session grant, keyed by the digest of its proof."""

    email: str
    role: str
    expires: int


class MemorySessionBackend:
    """Today's process-local grant dict; the only place the 256 cap remains."""

    def __init__(self, max_grants: int = MAX_MEMORY_GRANTS) -> None:
        self._grants: dict[str, SessionGrant] = {}
        self._max_grants = max_grants

    def put(self, digest: str, grant: SessionGrant) -> None:
        self.purge(int(time.time()))
        if len(self._grants) >= self._max_grants:
            raise SessionCapacityError("Too many active staff sessions.")
        self._grants[digest] = grant

    def get(self, digest: str, now: int) -> SessionGrant | None:
        grant = self._grants.get(digest)
        if grant is None:
            return None
        if grant.expires <= now:
            self._grants.pop(digest, None)
            return None
        return grant

    def revoke(self, digest: str) -> bool:
        return self._grants.pop(digest, None) is not None

    def revoke_all_for(self, email: str) -> int:
        keys = [digest for digest, grant in self._grants.items() if grant.email == email]
        for digest in keys:
            del self._grants[digest]
        return len(keys)

    def purge(self, now: int) -> int:
        keys = [digest for digest, grant in self._grants.items() if grant.expires <= now]
        for digest in keys:
            del self._grants[digest]
        return len(keys)


class DurableSessionBackend:
    """Backend over Townlight Core's PostgreSQL ``StaffSessionStore``."""

    def __init__(self, store) -> None:
        self._store = store

    def put(self, digest: str, grant: SessionGrant) -> None:
        from townlight_core.auth.session_store import StaffSessionGrant

        self._store.put(
            StaffSessionGrant(
                digest=digest,
                account_id=grant.email,
                role=grant.role,
                expires_at=datetime.fromtimestamp(grant.expires, UTC),
            )
        )

    def get(self, digest: str, now: int) -> SessionGrant | None:
        row = self._store.get(digest, datetime.fromtimestamp(now, UTC))
        if row is None:
            return None
        return SessionGrant(row.account_id, row.role, int(row.expires_at.timestamp()))

    def revoke(self, digest: str) -> bool:
        return self._store.revoke(digest, _REVOKED_BY)

    def revoke_all_for(self, email: str) -> int:
        return self._store.revoke_account(email, _REVOKED_BY)

    def purge(self, now: int) -> int:
        return self._store.purge_expired(datetime.fromtimestamp(now, UTC))


def create_session_backend(engine=None):
    """Return the durable backend, or the memory backend with one warning."""
    selected = engine
    if engine is None:
        from townlight_runtime.department_pg_switch import runtime_engine

        selected = runtime_engine()
    if selected is None:
        spine_status.record_fallback(
            spine_status.SESSION_SCOPE,
            "memory",
            "DATABASE_URL is not set to a PostgreSQL connection string",
        )
        return MemorySessionBackend()
    try:
        from townlight_core.auth.session_store import StaffSessionStore
    except ImportError:
        spine_status.record_fallback(
            spine_status.SESSION_SCOPE,
            "memory",
            "Townlight Core has no townlight_core.auth.session_store",
        )
        return MemorySessionBackend()
    spine_status.record_backend(
        spine_status.SESSION_SCOPE,
        "durable",
        "Townlight Core's PostgreSQL StaffSessionStore is available",
    )
    return DurableSessionBackend(StaffSessionStore(selected))


__all__ = [
    "DurableSessionBackend",
    "MemorySessionBackend",
    "SessionCapacityError",
    "SessionGrant",
    "create_session_backend",
]
