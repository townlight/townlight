# SPDX-License-Identifier: Apache-2.0
"""Sign the publication manifest the city host sends with every bundle.

The portal refuses a publication that is not signed when it is configured for
signed manifests.  This module builds the manifest the receiver expects: the
same JSON that goes in the ``X-Townlight-Publication-Manifest`` request header,
covering the city, the stream (``"{meeting_id}:{kind}"``), the revision, the
sequence and the SHA-256 of every file in the bundle.

Settings are read from the environment, like the runtime's other settings:

* ``TOWNLIGHT_PUBLICATION_SIGNING_KEY_FILE`` - an encrypted PKCS#8 PEM holding
  the Ed25519 private key.  A plaintext PEM is refused.
* ``TOWNLIGHT_PUBLICATION_SIGNING_KEY_PASSWORD_FILE`` - the password for that
  PEM, read as text and trimmed.
* ``TOWNLIGHT_CITY_ID`` - the city the portal must expect in the manifest.

The key is loaded once per process.  With no signing key set up (or an
installed Townlight Core too old to have signed manifests), the caller sends
the bundle unsigned and the spine status records ``unsigned``; strict spine
mode raises :class:`~townlight_runtime.spine_status.SpineFallbackError`
instead.  A key that is configured but cannot be used raises
:class:`PublicationSigningError` so that a broken setup never quietly
degrades to unsigned delivery.
"""

from __future__ import annotations

import hashlib
import os
import threading
import zipfile
from pathlib import Path
from typing import Any

from townlight_runtime import spine_status

KEY_FILE_ENV = "TOWNLIGHT_PUBLICATION_SIGNING_KEY_FILE"
KEY_PASSWORD_FILE_ENV = "TOWNLIGHT_PUBLICATION_SIGNING_KEY_PASSWORD_FILE"
CITY_ENV = "TOWNLIGHT_CITY_ID"
MANIFEST_HEADER = "X-Townlight-Publication-Manifest"
CHUNK = 1024**2

MISSING_CORE = (
    "the installed Townlight Core has no signed publication manifests "
    "(townlight_core.connectors.signed_manifest)"
)

_lock = threading.Lock()
_key_cache: tuple[tuple[str, str], Any] | None = None
_unsigned_recorded = False


class PublicationSigningError(RuntimeError):
    """Signing is configured but cannot be used; the delivery is refused."""


def signing_configured() -> bool:
    """Return whether a publication signing key file is configured."""

    return bool(os.environ.get(KEY_FILE_ENV, "").strip())


def _core() -> Any:
    """Return the Core signed-manifest module, or ``None`` on an older Core.

    The import stays inside the function so the runtime keeps starting on the
    Core version the installer still ships.
    """

    try:
        from townlight_core.connectors import signed_manifest
    except ImportError:
        return None
    return signed_manifest


def _key_paths() -> tuple[Path, Path]:
    key_file = os.environ.get(KEY_FILE_ENV, "").strip()
    password_file = os.environ.get(KEY_PASSWORD_FILE_ENV, "").strip()
    if not key_file:
        raise PublicationSigningError(f"{KEY_FILE_ENV} is not set")
    if not password_file:
        raise PublicationSigningError(
            f"{KEY_PASSWORD_FILE_ENV} must be set with {KEY_FILE_ENV}"
        )
    key_path, password_path = Path(key_file), Path(password_file)
    if not key_path.is_absolute() or not password_path.is_absolute():
        raise PublicationSigningError(
            f"{KEY_FILE_ENV} and {KEY_PASSWORD_FILE_ENV} must be absolute paths"
        )
    return key_path, password_path


def load_private_key() -> Any:
    """Load the encrypted Ed25519 private key, once per process.

    The PEM must be encrypted; Core's loader refuses a plaintext key.  The
    password is never logged, returned or written anywhere.
    """

    global _key_cache
    key_path, password_path = _key_paths()
    cache_key = (str(key_path), str(password_path))
    with _lock:
        if _key_cache is not None and _key_cache[0] == cache_key:
            return _key_cache[1]
    try:
        pem = key_path.read_text(encoding="ascii")
        password = password_path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError) as exc:
        raise PublicationSigningError(
            "the publication signing key or its password file cannot be read"
        ) from exc
    if not password:
        raise PublicationSigningError(
            "the publication signing key password file is empty"
        )
    try:
        from townlight_core.audit.checkpoint import private_key_from_pem
    except ImportError as exc:
        raise PublicationSigningError(MISSING_CORE) from exc
    try:
        private_key = private_key_from_pem(pem, password)
    except (TypeError, ValueError) as exc:
        raise PublicationSigningError(
            "the publication signing key is not a usable encrypted Ed25519 PEM"
        ) from exc
    with _lock:
        _key_cache = (cache_key, private_key)
    return private_key


def bundle_files(bundle_path: str | Path) -> list[dict[str, str]]:
    """Return ``{"path", "sha256"}`` for every file member of the bundle."""

    entries: list[dict[str, str]] = []
    with zipfile.ZipFile(bundle_path) as bundle:
        for info in bundle.infolist():
            if info.is_dir():
                continue
            digest = hashlib.sha256()
            with bundle.open(info, "r") as source:
                for chunk in iter(lambda: source.read(CHUNK), b""):
                    digest.update(chunk)
            entries.append({"path": info.filename, "sha256": digest.hexdigest()})
    return entries


def _record_unsigned(reason: str) -> None:
    global _unsigned_recorded
    if _unsigned_recorded:
        return
    spine_status.record_fallback(
        spine_status.PUBLICATION_SIGNING_SCOPE, "unsigned", reason
    )
    _unsigned_recorded = True


def manifest_header(
    bundle_path: str | Path, *, stream: str, sequence: int, revision: str
) -> str | None:
    """Return the signed manifest JSON for a bundle, or ``None`` when unsigned.

    ``None`` means signing is not set up: no key file, or an installed Core
    without signed manifests.  That choice is recorded in the spine status,
    and strict spine mode raises instead of returning.  A configured key that
    cannot be read or used raises :class:`PublicationSigningError`.
    """

    if not signing_configured():
        _record_unsigned("no publication signing key is configured")
        return None
    manifest_module = _core()
    if manifest_module is None:
        _record_unsigned(MISSING_CORE)
        return None
    city_id = os.environ.get(CITY_ENV, "").strip()
    if not city_id:
        raise PublicationSigningError(f"{CITY_ENV} must be set to sign publications")
    private_key = load_private_key()
    try:
        files = bundle_files(bundle_path)
        manifest = manifest_module.sign_manifest(
            city_id=city_id,
            stream=stream,
            revision=revision,
            sequence=sequence,
            files=files,
            private_key=private_key,
        )
    except (OSError, zipfile.BadZipFile) as exc:
        raise PublicationSigningError(
            "the outbound bundle cannot be read for signing"
        ) from exc
    except manifest_module.PublicationManifestError as exc:
        raise PublicationSigningError(
            f"the outbound bundle cannot be signed: {exc}"
        ) from exc
    spine_status.record_backend(
        spine_status.PUBLICATION_SIGNING_SCOPE,
        "signed",
        "publication manifests are signed with the configured key",
    )
    return manifest.model_dump_json()


def reset() -> None:
    """Forget the loaded key and the recorded choice (tests only)."""

    global _key_cache, _unsigned_recorded
    with _lock:
        _key_cache = None
    _unsigned_recorded = False


__all__ = [
    "CITY_ENV",
    "KEY_FILE_ENV",
    "KEY_PASSWORD_FILE_ENV",
    "MANIFEST_HEADER",
    "MISSING_CORE",
    "PublicationSigningError",
    "bundle_files",
    "load_private_key",
    "manifest_header",
    "reset",
    "signing_configured",
]
