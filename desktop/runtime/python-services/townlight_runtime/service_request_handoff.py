# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Record 311 archive handoffs to Records in Core's durable handoff store.

A staff member hands one 311 request archive (ZIP) to Records.  This adapter
records that handoff in ``townlight_core.handoff`` under the ``311`` scope: the
request id is the source, the service-request revision is the exact source
revision, and the archive digest is part of the idempotency key.  The Records
attachment writes the receipt.  An exact retry with the same request and
digest returns the first receipt and never attaches the archive twice.

Without an installed Townlight Core that has the handoff store, or without a
PostgreSQL ``DATABASE_URL``, every method returns ``None`` and the handoff
route keeps its advisory-lock and ``records_requests.desktop_id`` checks,
exactly as before.  That choice is recorded in
:mod:`townlight_runtime.spine_status`; strict spine mode refuses instead.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from townlight_runtime import department_pg_switch, spine_status

LOG = logging.getLogger(__name__)

SCOPE_ID = "311"
SPINE_SCOPE = "service_request_handoff"

MISSING_CORE = (
    "the installed Townlight Core has no durable handoff store "
    "(townlight_core.handoff)"
)
MISSING_DATABASE = "DATABASE_URL is not set to a PostgreSQL connection string"


def source_id(job: Any) -> str:
    """Return the handoff source id for one archive handoff."""

    return str(job["request_id"])[:200]


def source_revision(job: Any) -> int:
    """Return the exact service-request revision for one handoff."""

    return int(job["revision"])


def approval_ref(job: Any) -> str:
    """Return the approval reference for one handoff."""

    return str(job["approval_ref"])[:200]


def correlation_id(job: Any) -> str:
    """Return a stable correlation id for one handoff."""

    return f"311-archive:{job['request_id']}"[:200]


def idempotency_key(job: Any) -> str:
    """Return the idempotency key that identifies one exact handoff."""

    return f"311-archive:{job['request_id']}:{job['digest']}"[:200]


def payload(job: Any) -> dict[str, Any]:
    """Return the JSON payload recorded with one handoff."""

    return {
        "request_id": str(job["request_id"]),
        "digest": str(job["digest"]),
        "size": int(job["size"]),
        "revision": int(job["revision"]),
    }


class ServiceRequestHandoff:
    """Adapter over Core's ``HandoffStore`` for 311 archive handoffs."""

    def __init__(self, engine: Any | None = None) -> None:
        self._engine = engine
        self._store: Any | None = None
        self._resolved = False

    def _select(self) -> Any | None:
        """Return the handoff store, or ``None`` when today's path must be used."""

        if self._resolved:
            return self._store
        store = None
        missing = MISSING_CORE
        try:
            from townlight_core.handoff import HandoffStore
        except ImportError:
            pass
        else:
            engine = (
                self._engine
                if self._engine is not None
                else department_pg_switch.runtime_engine()
            )
            if engine is None:
                missing = MISSING_DATABASE
            else:
                store = HandoffStore(engine)
        if store is None:
            spine_status.record_fallback(SPINE_SCOPE, "sqlite", missing)
        else:
            spine_status.record_backend(
                SPINE_SCOPE,
                "postgres",
                "PostgreSQL is available and Core's durable handoff store is installed",
            )
        self._store = store
        self._resolved = True
        return store

    def _enqueue(self, store: Any, job: Any) -> dict[str, Any]:
        return store.enqueue(
            SCOPE_ID,
            source_id=source_id(job),
            source_revision=source_revision(job),
            approval_ref=approval_ref(job),
            correlation_id=correlation_id(job),
            idempotency_key=idempotency_key(job),
            payload=payload(job),
        )

    def record(self, job: Any) -> dict[str, Any] | None:
        """Record one handoff before its archive is attached."""

        store = self._select()
        if store is None:
            return None
        return self._enqueue(store, job)

    def already_delivered(self, job: Any) -> dict[str, Any] | None:
        """Return the first receipt for this exact handoff, or ``None``.

        Re-enqueueing the same handoff is idempotent; a handoff left ``failed``
        by an earlier attempt moves back to ``pending`` here, which is the
        retry.  The caller still has to find or create the Records row, so an
        archive handed off before this store existed is not duplicated.
        """

        store = self._select()
        if store is None:
            return None
        handoff = self._enqueue(store, job)
        full = store.get(handoff["handoff_id"], scope_id=SCOPE_ID)
        receipt = full.get("receipt")
        if not receipt:
            return None
        stored = receipt["receipt"]
        return stored if isinstance(stored, dict) else {"receipt": stored}

    def delivered(self, job: Any, receipt: dict[str, Any]) -> dict[str, Any] | None:
        """Record the Records receipt for one handoff; the first receipt wins."""

        store = self._select()
        if store is None:
            return None
        handoff = self._enqueue(store, job)
        return store.mark_delivered(handoff["handoff_id"], receipt)

    def failed(self, job: Any, reason: str) -> dict[str, Any] | None:
        """Mark one handoff ``failed`` so a later attempt can retry it."""

        store = self._select()
        if store is None:
            return None
        handoff = self._enqueue(store, job)
        LOG.info("311 archive handoff %s failed: %s", handoff["handoff_id"], reason)
        return store.mark_failed(handoff["handoff_id"])


_lock = threading.Lock()
_adapter: ServiceRequestHandoff | None = None


def adapter() -> ServiceRequestHandoff:
    """Return the process-wide adapter the handoff route uses."""

    global _adapter
    with _lock:
        if _adapter is None:
            _adapter = ServiceRequestHandoff()
        return _adapter


def reset() -> None:
    """Forget the selected store (tests only)."""

    global _adapter
    with _lock:
        _adapter = None


def record(job: Any) -> dict[str, Any] | None:
    """Record one handoff through the process-wide adapter."""

    return adapter().record(job)


def already_delivered(job: Any) -> dict[str, Any] | None:
    """Return the first receipt for one handoff through the process-wide adapter."""

    return adapter().already_delivered(job)


def delivered(job: Any, receipt: dict[str, Any]) -> dict[str, Any] | None:
    """Record one delivery through the process-wide adapter."""

    return adapter().delivered(job, receipt)


def failed(job: Any, reason: str) -> dict[str, Any] | None:
    """Mark one handoff failed through the process-wide adapter."""

    return adapter().failed(job, reason)


__all__ = [
    "MISSING_CORE",
    "MISSING_DATABASE",
    "SCOPE_ID",
    "SPINE_SCOPE",
    "ServiceRequestHandoff",
    "adapter",
    "already_delivered",
    "approval_ref",
    "correlation_id",
    "delivered",
    "failed",
    "idempotency_key",
    "payload",
    "record",
    "reset",
    "source_id",
    "source_revision",
]
