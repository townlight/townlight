# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Record portal deliveries in Core's durable handoff store.

The city host's portal publisher queue used to keep delivery state only in its
own SQLite file.  This adapter records each queued delivery in
``townlight_core.handoff`` under the ``portal`` scope: the stream
(``"{meeting_id}:{kind}"``) is the source, the queue sequence is the exact
source revision, and the approval, correlation id and idempotency key travel
with it.  Delivery writes the portal's receipt.  An exact retry with the same
job returns the first receipt and never records or sends the work twice.

Without an installed Townlight Core that has the handoff store, or without a
PostgreSQL ``DATABASE_URL``, every method returns ``None`` and the queue keeps
its own SQLite queue, exactly as before.  That choice is recorded in
:mod:`townlight_runtime.spine_status`; strict spine mode refuses instead.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from townlight_runtime import department_pg_switch, spine_status

LOG = logging.getLogger(__name__)

SCOPE_ID = "portal"

MISSING_CORE = (
    "the installed Townlight Core has no durable handoff store "
    "(townlight_core.handoff)"
)
MISSING_DATABASE = "DATABASE_URL is not set to a PostgreSQL connection string"


def source_id(job: Any) -> str:
    """Return the handoff source id for one queue job."""

    return f"{job['meeting_id']}:{job['kind']}"


def source_revision(job: Any) -> int:
    """Return the exact revision the queue recorded for one job."""

    return int(job["sequence"])


def approval_ref(job: Any) -> str:
    """Return the approval reference for one job."""

    approval = job["approval"] or job["actor"] or "unknown"
    return str(approval)[:200]


def _random_part(job: Any) -> str:
    return f":{job['job_id']}" if job["job_id"] else ""


def correlation_id(job: Any) -> str:
    """Return a stable correlation id for one job.

    The random part makes it one of a kind: a queue that is restored from a
    backup gives the same revision number to another job.  A job from before
    the random part keeps its old id.
    """

    return f"{SCOPE_ID}:{source_id(job)}:{source_revision(job)}{_random_part(job)}"[:200]


def idempotency_key(job: Any) -> str:
    """Return the idempotency key that identifies one exact job."""

    return (
        f"{job['meeting_id']}:{job['kind']}:{job['sequence']}:{job['digest']}{_random_part(job)}"
    )[:200]


def payload(job: Any) -> dict[str, Any]:
    """Return the JSON payload recorded with one handoff."""

    return {
        "meeting_id": job["meeting_id"],
        "kind": job["kind"],
        "sequence": job["sequence"],
        "digest": job["digest"],
        "action": job["action"],
        "actor": job["actor"],
        "approval": job["approval"],
    }


class PublisherHandoff:
    """Adapter over Core's ``HandoffStore`` for the portal publisher queue."""

    def __init__(self, engine: Any | None = None) -> None:
        self._engine = engine
        self._store: Any | None = None
        self._resolved = False

    def _select(self) -> Any | None:
        """Return the handoff store, or ``None`` when today's queue must be used."""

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
            spine_status.record_fallback(
                spine_status.PUBLISHER_HANDOFF_SCOPE, "sqlite", missing
            )
        else:
            spine_status.record_backend(
                spine_status.PUBLISHER_HANDOFF_SCOPE,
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
        """Record one queued job before its delivery is attempted."""

        store = self._select()
        if store is None:
            return None
        return self._enqueue(store, job)

    def already_delivered(self, job: Any) -> dict[str, Any] | None:
        """Return the first receipt for this exact job, or ``None``.

        Re-enqueueing the same job is idempotent; a job left ``failed`` by an
        earlier attempt moves back to ``pending`` here, which is the retry.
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
        """Record the portal receipt for one job; the first receipt wins."""

        store = self._select()
        if store is None:
            return None
        handoff = self._enqueue(store, job)
        return store.mark_delivered(handoff["handoff_id"], receipt)

    def failed(self, job: Any, reason: str) -> dict[str, Any] | None:
        """Mark one job ``failed`` so a later attempt can retry it."""

        store = self._select()
        if store is None:
            return None
        handoff = self._enqueue(store, job)
        LOG.info("Portal handoff %s failed: %s", handoff["handoff_id"], reason)
        return store.mark_failed(handoff["handoff_id"])


_lock = threading.Lock()
_adapter: PublisherHandoff | None = None


def adapter() -> PublisherHandoff:
    """Return the process-wide adapter the publisher queue uses."""

    global _adapter
    with _lock:
        if _adapter is None:
            _adapter = PublisherHandoff()
        return _adapter


def reset() -> None:
    """Forget the selected store (tests only)."""

    global _adapter
    with _lock:
        _adapter = None


__all__ = [
    "MISSING_CORE",
    "MISSING_DATABASE",
    "PublisherHandoff",
    "SCOPE_ID",
    "adapter",
    "already_delivered",
    "approval_ref",
    "correlation_id",
    "failed",
    "idempotency_key",
    "payload",
    "record",
    "delivered",
    "reset",
    "source_id",
    "source_revision",
]


def record(job: Any) -> dict[str, Any] | None:  # noqa: F811 - module-level convenience
    """Record one queued job through the process-wide adapter."""

    return adapter().record(job)


def delivered(job: Any, receipt: dict[str, Any]) -> dict[str, Any] | None:  # noqa: F811
    """Record one delivery through the process-wide adapter."""

    return adapter().delivered(job, receipt)


def failed(job: Any, reason: str) -> dict[str, Any] | None:  # noqa: F811
    """Mark one job failed through the process-wide adapter."""

    return adapter().failed(job, reason)


def already_delivered(job: Any) -> dict[str, Any] | None:  # noqa: F811
    """Return the first receipt for one job through the process-wide adapter."""

    return adapter().already_delivered(job)
