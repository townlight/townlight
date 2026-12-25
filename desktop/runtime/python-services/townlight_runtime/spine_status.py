# SPDX-License-Identifier: Apache-2.0
"""One record of which spine backend each runtime choice really uses.

Every place that can silently fall back records its choice here:

* the department workpaper stores (``library``, ``elections``, ``safety``,
  ``utilities``) on ``postgres`` or ``sqlite``;
* the shared-host staff sessions on ``durable`` or ``memory``;
* the portal publication trust on ``signed`` or ``token-only``;
* the outbound publication manifests on ``signed`` or ``unsigned``.

The record is exposed read-only through the runtime's ``/health`` payload as
the ``spine`` field.

Strict mode is the environment variable ``TOWNLIGHT_SPINE_STRICT=1``.  It is
off by default, so today's installs keep their current fallbacks.  With it on,
a fallback raises :class:`SpineFallbackError` naming the missing piece instead
of continuing.  Sessions choose their backend when the runtime starts, and the
department stores are opened then too, so their errors fire at start; portal
trust is opened on first use, so its error fires at first use.
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

logger = logging.getLogger(__name__)

STRICT_ENV = "TOWNLIGHT_SPINE_STRICT"

# Fixed scopes so /health always has one entry per choice, reported or not.
DEPARTMENT_SCOPES = ("library", "elections", "safety", "utilities")
SESSION_SCOPE = "sessions"
PORTAL_TRUST_SCOPE = "portal_trust"
PUBLICATION_SIGNING_SCOPE = "publication_signing"
PUBLISHER_HANDOFF_SCOPE = "publisher_handoff"

_PENDING_REASON = "not selected yet"

_lock = threading.Lock()
_choices: dict[str, dict[str, str]] = {}


# Lives here, not in a department file, so a host without 311 can import it.
DEPARTMENT_STORE_UNAVAILABLE_CODE = "department-store-unavailable"


class SpineFallbackError(RuntimeError):
    """Strict mode is on and a spine backend fell back to its degraded path."""


def strict_enabled() -> bool:
    """Return whether ``TOWNLIGHT_SPINE_STRICT=1`` is set."""

    return os.environ.get(STRICT_ENV, "").strip() == "1"


def _record(scope: str, backend: str, reason: str) -> None:
    with _lock:
        _choices[scope] = {"backend": backend, "reason": reason}


def record_backend(scope: str, backend: str, reason: str) -> None:
    """Record the strong backend that was chosen for ``scope``."""

    _record(scope, backend, reason)


def record_fallback(scope: str, backend: str, missing: str) -> None:
    """Record a fallback; with strict mode on, refuse to continue.

    ``missing`` names the piece that was unavailable.  It is used verbatim in
    both the log line and the strict-mode error, so it must stay free of
    secrets and user-specific paths.
    """

    _record(scope, backend, missing)
    message = (
        f"Spine fallback for {scope}: {backend} in use because {missing}."
    )
    if strict_enabled():
        raise SpineFallbackError(
            f"{message} {STRICT_ENV}=1 forbids spine fallbacks; install or "
            "configure the missing piece, or unset the strict mode."
        )
    logger.warning("%s %s=1 would make this a start-up error.", message, STRICT_ENV)


def status() -> dict[str, Any]:
    """Return the spine record for the ``/health`` payload.

    Nothing here touches a database, a file, or the environment beyond the
    strict flag, and no reason text contains a secret or a user-specific path.
    """

    with _lock:
        recorded = dict(_choices)

    def entry(scope: str) -> dict[str, str]:
        return dict(recorded.get(scope, {"backend": "pending", "reason": _PENDING_REASON}))

    return {
        "strict": strict_enabled(),
        "departments": {name: entry(f"departments.{name}") for name in DEPARTMENT_SCOPES},
        "sessions": entry(SESSION_SCOPE),
        "portal_trust": entry(PORTAL_TRUST_SCOPE),
        "publication_signing": entry(PUBLICATION_SIGNING_SCOPE),
        "publisher_handoff": entry(PUBLISHER_HANDOFF_SCOPE),
    }


def reset() -> None:
    """Forget every recorded choice (tests only)."""

    with _lock:
        _choices.clear()


def department_scope(name: str) -> str:
    """Return the record scope for a department store."""

    return f"departments.{name}"


__all__ = [
    "DEPARTMENT_SCOPES",
    "PORTAL_TRUST_SCOPE",
    "PUBLICATION_SIGNING_SCOPE",
    "PUBLISHER_HANDOFF_SCOPE",
    "SESSION_SCOPE",
    "STRICT_ENV",
    "SpineFallbackError",
    "department_scope",
    "record_backend",
    "record_fallback",
    "reset",
    "status",
    "strict_enabled",
]
