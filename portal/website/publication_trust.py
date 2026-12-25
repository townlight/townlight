# SPDX-License-Identifier: Apache-2.0
"""Check the signed publication manifest that travels with a portal publication.

Trust is optional. When :data:`CITY_ENV` and :data:`KEYS_ENV` are both set the
receiver refuses any publication that does not carry a valid signed manifest.
When neither is set the receiver keeps its pre-signature behaviour (bearer token
only) and logs one warning.

The trusted keys file is JSON::

    {
      "keys": {"<key id>": "<PEM public key>"},
      "revoked": [{"key_id": "...", "reason": "...", "at": "2026-12-03T00:00:00+00:00"}]
    }

A bare ``{"<key id>": "<PEM>"}`` mapping is also accepted when no key is
revoked. The file is read on every request so a rotated or revoked key takes
effect without a restart, matching how the publisher token digest is read.

The signed manifest is sent in the ``X-Townlight-Publication-Manifest`` request
header as JSON. The header was chosen over a bundle member because the bundle
already has a strict, exactly-two-members ``manifest.json`` + artifact layout;
adding a third member would change the bundle format for every receiver, while
a header leaves the on-the-wire bundle untouched.

A stream is one ``(meeting_id, kind)`` publication channel, named
``"{meeting_id}:{kind}"``. The last accepted sequence is read from the same
cursor row that the projection code uses, so a signature cannot reorder a
stream.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from pydantic import ValidationError

if TYPE_CHECKING:  # pragma: no cover - typing only, never imported at runtime
    from townlight_core.connectors.signed_manifest import SignedPublicationManifest

CITY_ENV = "TOWNLIGHT_PORTAL_CITY_ID"
KEYS_ENV = "TOWNLIGHT_PORTAL_TRUSTED_KEYS_FILE"
STRICT_ENV = "TOWNLIGHT_SPINE_STRICT"
MANIFEST_HEADER = "X-Townlight-Publication-Manifest"
MAX_MANIFEST_HEADER = 64 * 1024

logger = logging.getLogger(__name__)
_warned_unconfigured = False


SEQUENCE_CONFLICT = "publication sequence conflicts with the accepted revision"


class PublicationTrustError(Exception):
    """A publication is refused; ``status`` is the HTTP status to return."""

    status = 400

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        if status is not None:
            self.status = status


class PublicationSequenceError(PublicationTrustError):
    """A correctly signed publication has a number that cannot be next."""

    status = 409

    def __init__(self, message: str, state: str) -> None:
        super().__init__(message)
        self.state = state


class PublicationTrustConfigurationError(PublicationTrustError):
    """Trust is configured inconsistently; refuse rather than fall open."""

    status = 503


def _spine():
    """Return the runtime spine record module, or ``None`` off the runtime host."""

    try:
        from townlight_runtime import spine_status
    except ImportError:  # pragma: no cover - portal deployed without the runtime
        return None
    return spine_status


def _record_signed() -> None:
    spine = _spine()
    if spine is not None:
        spine.record_backend(
            spine.PORTAL_TRUST_SCOPE,
            "signed",
            "signed publication manifests are configured",
        )


def _record_token_only(missing: str) -> None:
    spine = _spine()
    if spine is None:
        return
    try:
        spine.record_fallback(spine.PORTAL_TRUST_SCOPE, "token-only", missing)
    except spine.SpineFallbackError as exc:
        raise PublicationTrustConfigurationError(str(exc)) from exc


def _strict_enabled() -> bool:
    """Return whether strict spine mode is on, even without the runtime host."""

    spine = _spine()
    if spine is not None:
        return spine.strict_enabled()
    return os.environ.get(STRICT_ENV, "").strip() == "1"


MISSING_CORE = (
    "the Townlight Core module townlight_core.connectors.signed_manifest is "
    "not installed"
)


def _require_signed_manifest():
    """Import the signed-manifest helpers, or refuse with a clear error.

    The import is lazy so the portal starts on an older Core.  When trust is
    not configured the caller never reaches this helper; when it is, or
    strict mode is on, a missing Core module is a refusal, not a fallback.
    """

    try:
        from townlight_core.connectors import signed_manifest
    except ImportError as exc:
        _record_token_only(
            f"{MISSING_CORE}; publications are trusted by bearer token only"
        )
        raise PublicationTrustConfigurationError(
            f"signed publication manifests need {MISSING_CORE}; install the "
            "matching Townlight Core, or leave signed manifests unconfigured"
        ) from exc
    return signed_manifest


@dataclass(frozen=True)
class TrustSettings:
    city_id: str
    trusted_keys: dict[str, Ed25519PublicKey]
    revoked_key_ids: tuple[str, ...]


def stream_name(meeting_id: Any, kind: str) -> str:
    """Return the stream name a signed manifest must use for this publication."""

    return f"{meeting_id}:{kind}"


def _load_public_key(key_id: str, pem: Any) -> Ed25519PublicKey:
    if not isinstance(pem, str) or not pem.strip():
        raise PublicationTrustConfigurationError(
            f"trusted key {key_id!r} has no PEM value"
        )
    try:
        public_key = load_pem_public_key(pem.encode("ascii"))
    except (ValueError, UnicodeError) as exc:
        raise PublicationTrustConfigurationError(
            f"trusted key {key_id!r} is not a valid PEM public key"
        ) from exc
    if not isinstance(public_key, Ed25519PublicKey):
        raise PublicationTrustConfigurationError(
            f"trusted key {key_id!r} is not an Ed25519 public key"
        )
    return public_key


def _revocation_time(value: Any) -> datetime:
    if not isinstance(value, str):
        raise PublicationTrustConfigurationError("a revocation needs an 'at' time")
    try:
        stamp = datetime.fromisoformat(value)
    except ValueError as exc:
        raise PublicationTrustConfigurationError(
            "a revocation 'at' time is not ISO 8601"
        ) from exc
    if stamp.tzinfo is None:
        raise PublicationTrustConfigurationError(
            "a revocation 'at' time needs a time zone"
        )
    return stamp


def _parse_revocations(entries: Any) -> tuple[str, ...]:
    if not isinstance(entries, list):
        raise PublicationTrustConfigurationError("'revoked' must be a list")
    key_ids: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise PublicationTrustConfigurationError("each revocation must be an object")
        key_id = entry.get("key_id")
        reason = entry.get("reason")
        if not isinstance(key_id, str) or not key_id.strip():
            raise PublicationTrustConfigurationError("a revocation needs a key_id")
        if not isinstance(reason, str) or not reason.strip():
            raise PublicationTrustConfigurationError(
                f"revocation of {key_id!r} needs a reason"
            )
        _revocation_time(entry.get("at"))
        key_ids.append(key_id.strip())
    return tuple(key_ids)


def load_trust_settings() -> TrustSettings | None:
    """Return the configured trust settings, or ``None`` when trust is off."""

    city_id = os.environ.get(CITY_ENV, "").strip()
    keys_path = os.environ.get(KEYS_ENV, "").strip()
    if not city_id and not keys_path:
        if _strict_enabled():
            _require_signed_manifest()
        _record_token_only(
            f"neither {CITY_ENV} nor {KEYS_ENV} is set; publications are trusted "
            "by bearer token only"
        )
        return None
    if not city_id or not keys_path:
        raise PublicationTrustConfigurationError(
            "signed manifests are misconfigured: set both "
            f"{CITY_ENV} and {KEYS_ENV}, or neither"
        )
    _require_signed_manifest()
    path = Path(keys_path)
    if not path.is_absolute():
        raise PublicationTrustConfigurationError(
            f"{KEYS_ENV} must be an absolute path"
        )
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PublicationTrustConfigurationError(
            "trusted keys file cannot be read as JSON"
        ) from exc
    if not isinstance(raw, dict):
        raise PublicationTrustConfigurationError("trusted keys file must be a JSON object")

    if "keys" in raw:
        key_entries = raw["keys"]
        revoked_ids = _parse_revocations(raw.get("revoked", []))
    elif "revoked" in raw:
        raise PublicationTrustConfigurationError("trusted keys file is missing 'keys'")
    else:
        key_entries = raw
        revoked_ids = ()
    if not isinstance(key_entries, dict) or not key_entries:
        raise PublicationTrustConfigurationError(
            "trusted keys file needs at least one key"
        )

    trusted_keys = {
        str(key_id): _load_public_key(str(key_id), pem)
        for key_id, pem in key_entries.items()
    }
    _record_signed()
    return TrustSettings(
        city_id=city_id,
        trusted_keys=trusted_keys,
        revoked_key_ids=revoked_ids,
    )


def warn_if_unconfigured() -> None:
    """Log one clear warning per process when trust is not configured."""

    global _warned_unconfigured
    if not _warned_unconfigured:
        _warned_unconfigured = True
        logger.warning(
            "signed manifests not configured: accepting publications without a "
            "signed publication manifest"
        )


def parse_manifest(raw: str | None) -> SignedPublicationManifest:
    """Parse the header value, refusing a missing or malformed manifest."""

    if raw is None or not raw.strip():
        raise PublicationTrustError(
            "publication manifest is missing (publication is not signed)"
        )
    if len(raw) > MAX_MANIFEST_HEADER:
        raise PublicationTrustError("publication manifest is too large")
    manifest_module = _require_signed_manifest()
    try:
        return manifest_module.SignedPublicationManifest.model_validate_json(raw)
    except ValidationError as exc:
        raise PublicationTrustError("publication manifest is malformed") from exc


def verify_publication(
    manifest: SignedPublicationManifest,
    settings: TrustSettings,
    *,
    expected_stream: str,
    cursor: Any,
    digest: str,
    base_path: str | Path,
    required_paths: set[str],
) -> None:
    """Verify ``manifest`` against trust settings and the stream's cursor.

    ``cursor`` is any object with ``sequence`` and ``digest`` attributes (a
    :class:`~website.models.PublicationCursor`, a dataset or article
    publication, or ``None`` for a brand-new stream). ``digest`` is the same
    X-Townlight-SHA256 bundle digest the receiver already tracks, so an exact
    replay is accepted as unchanged and any other same-or-lower sequence is a
    conflict. The signature, city and stream are checked before the sequence, so
    only the city's own host learns which number and item the stream has.
    """

    from .publisher_receiver import revision_state

    state = revision_state(cursor, manifest.sequence, digest)
    manifest_module = _require_signed_manifest()
    try:
        manifest_module.verify_manifest(
            manifest,
            settings.trusted_keys,
            city_id=settings.city_id,
            stream=expected_stream,
            # The number itself is compared below, once the signature is good.
            last_sequence=manifest.sequence - 1,
            revoked_key_ids=settings.revoked_key_ids,
            base_path=base_path,
        )
    except manifest_module.PublicationManifestError as exc:
        raise PublicationTrustError(str(exc)) from exc

    listed = {entry.path for entry in manifest.files}
    if listed != required_paths:
        raise PublicationTrustError(
            "publication manifest does not list exactly the bundle files"
        )

    if state == "conflict":
        raise PublicationSequenceError(SEQUENCE_CONFLICT, "conflict")
    expected = (cursor.sequence if cursor is not None else 0) + 1
    if state is None and manifest.sequence != expected:
        raise PublicationSequenceError(
            f"publication manifest sequence {manifest.sequence} is not the expected {expected}",
            "sequence_gap",
        )
