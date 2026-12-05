# SPDX-License-Identifier: Apache-2.0
"""Unit tests for signed publication manifest trust settings and verification."""

import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from django.test import SimpleTestCase

from . import publication_trust
from .publication_trust import (
    CITY_ENV,
    KEYS_ENV,
    STRICT_ENV,
    PublicationTrustConfigurationError,
    PublicationTrustError,
    load_trust_settings,
    parse_manifest,
    stream_name,
    verify_publication,
)

SIGNED_MANIFEST_MODULE = "townlight_core.connectors.signed_manifest"


def _core_available():
    """Whether Townlight Core's signed-manifest module is installed."""

    try:
        return importlib.util.find_spec(SIGNED_MANIFEST_MODULE) is not None
    except (ImportError, ValueError):
        return False


CORE_AVAILABLE = _core_available()
CORE_ONLY = unittest.skipUnless(
    CORE_AVAILABLE,
    "townlight_core is not installed; signed-manifest tests run where Core is present",
)


def _core():
    from townlight_core.connectors import signed_manifest

    return signed_manifest


@contextmanager
def signed_manifest_hidden():
    """Make ``townlight_core.connectors.signed_manifest`` unimportable."""

    saved_module = sys.modules.pop(SIGNED_MANIFEST_MODULE, None)
    parent = sys.modules.get("townlight_core.connectors")
    saved_attr = getattr(parent, "signed_manifest", None) if parent is not None else None
    if parent is not None and hasattr(parent, "signed_manifest"):
        delattr(parent, "signed_manifest")

    class Blocker:
        def find_spec(self, name, path=None, target=None):
            if name == SIGNED_MANIFEST_MODULE:
                raise ImportError(f"{SIGNED_MANIFEST_MODULE} is hidden")
            return None

    blocker = Blocker()
    sys.meta_path.insert(0, blocker)
    sys.modules[SIGNED_MANIFEST_MODULE] = None
    try:
        yield
    finally:
        sys.meta_path.remove(blocker)
        sys.modules.pop(SIGNED_MANIFEST_MODULE, None)
        if saved_module is not None:
            sys.modules[SIGNED_MANIFEST_MODULE] = saved_module
        if parent is not None and saved_attr is not None:
            parent.signed_manifest = saved_attr

CITY = "fictional-city"


def public_pem(private_key):
    return private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")


def settings_for(private_key, revoked=()):
    ring = _core().KeyRing()
    key_id = ring.add_key(private_key.public_key())
    pem = public_pem(private_key)
    revoked_entries = [
        {"key_id": item, "reason": "rotated", "at": datetime.now(UTC).isoformat()}
        for item in revoked
    ]
    raw = {"keys": {key_id: pem}, "revoked": revoked_entries}
    temporary = tempfile.TemporaryDirectory()
    path = Path(temporary.name) / "trusted-keys.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with patch.dict("os.environ", {
        CITY_ENV: CITY,
        KEYS_ENV: str(path),
    }):
        loaded = load_trust_settings()
    temporary.cleanup()
    return loaded


def signed(private_key, *, sequence=1, stream=None, city=CITY, files, base_path=None):
    return _core().sign_manifest(
        city_id=city,
        stream=stream if stream is not None else stream_name("m-1", "packet"),
        revision="r1",
        sequence=sequence,
        files=files,
        private_key=private_key,
        base_path=base_path,
    )


class TrustSettingsTests(SimpleTestCase):
    def test_unset_environment_disables_trust(self):
        with patch.dict("os.environ", {}, clear=False):
            import os
            os.environ.pop(CITY_ENV, None)
            os.environ.pop(KEYS_ENV, None)
            self.assertIsNone(load_trust_settings())

    def test_partial_environment_refuses_to_fall_open(self):
        with patch.dict("os.environ", {CITY_ENV: CITY, KEYS_ENV: ""}):
            with self.assertRaises(PublicationTrustConfigurationError):
                load_trust_settings()

    def test_file_without_a_key_is_refused(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "trusted-keys.json"
        path.write_text(json.dumps({"keys": {}, "revoked": []}), encoding="utf-8")
        with patch.dict("os.environ", {CITY_ENV: CITY, KEYS_ENV: str(path)}):
            with self.assertRaises(PublicationTrustConfigurationError):
                load_trust_settings()

    def test_revocation_needs_a_reason_and_a_zone(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "trusted-keys.json"
        path.write_text(json.dumps({
            "keys": {"a" * 16: "not even a pem"},
            "revoked": [{"key_id": "a" * 16, "reason": "", "at": "2026-12-03T00:00:00+00:00"}],
        }), encoding="utf-8")
        with patch.dict("os.environ", {CITY_ENV: CITY, KEYS_ENV: str(path)}):
            with self.assertRaises(PublicationTrustConfigurationError):
                load_trust_settings()

    def test_absolute_path_is_required(self):
        with patch.dict("os.environ", {CITY_ENV: CITY, KEYS_ENV: "relative.json"}):
            with self.assertRaises(PublicationTrustConfigurationError):
                load_trust_settings()


@CORE_ONLY
class VerifyPublicationTests(SimpleTestCase):
    def test_next_sequence_is_accepted(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        private_key = Ed25519PrivateKey.generate()
        settings = settings_for(private_key)
        manifest = signed(private_key, files=[{"path": "packet.pdf", "sha256": "0" * 64}])
        cursor = SimpleNamespace(sequence=0, digest="")
        verify_publication(
            manifest, settings,
            expected_stream=stream_name("m-1", "packet"),
            cursor=cursor,
            digest="d" * 64,
            base_path=None,
            required_paths={"packet.pdf"},
        )

    def test_wrong_stream_is_refused(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        private_key = Ed25519PrivateKey.generate()
        settings = settings_for(private_key)
        manifest = signed(
            private_key,
            stream=stream_name("other", "packet"),
            files=[{"path": "packet.pdf", "sha256": "0" * 64}],
        )
        with self.assertRaises(PublicationTrustError):
            verify_publication(
                manifest, settings,
                expected_stream=stream_name("m-1", "packet"),
                cursor=SimpleNamespace(sequence=0, digest=""),
                digest="d" * 64,
                base_path=None,
                required_paths={"packet.pdf"},
            )

    def test_sequence_gap_is_refused(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        private_key = Ed25519PrivateKey.generate()
        settings = settings_for(private_key)
        manifest = signed(
            private_key, sequence=3,
            files=[{"path": "packet.pdf", "sha256": "0" * 64}],
        )
        with self.assertRaises(PublicationTrustError) as caught:
            verify_publication(
                manifest, settings,
                expected_stream=stream_name("m-1", "packet"),
                cursor=SimpleNamespace(sequence=1, digest="e" * 64),
                digest="d" * 64,
                base_path=None,
                required_paths={"packet.pdf"},
            )
        self.assertEqual(caught.exception.status, 409)

    def test_unlisted_bundle_file_is_refused(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        private_key = Ed25519PrivateKey.generate()
        settings = settings_for(private_key)
        manifest = signed(
            private_key,
            files=[{"path": "packet.pdf", "sha256": "0" * 64}],
        )
        with self.assertRaises(PublicationTrustError):
            verify_publication(
                manifest, settings,
                expected_stream=stream_name("m-1", "packet"),
                cursor=SimpleNamespace(sequence=0, digest=""),
                digest="d" * 64,
                base_path=None,
                required_paths={"packet.pdf", "manifest.json"},
            )

    def test_tampered_file_is_refused(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        private_key = Ed25519PrivateKey.generate()
        settings = settings_for(private_key)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "packet.pdf"
        path.write_bytes(b"%PDF-1.7 signed")
        manifest = signed(
            private_key,
            files=[_core().PublicationFile(
                path="packet.pdf",
                sha256=hashlib.sha256(b"different bytes").hexdigest(),
            )],
        )
        with self.assertRaises(PublicationTrustError):
            verify_publication(
                manifest, settings,
                expected_stream=stream_name("m-1", "packet"),
                cursor=SimpleNamespace(sequence=0, digest=""),
                digest="d" * 64,
                base_path=temporary.name,
                required_paths={"packet.pdf"},
            )

    def test_missing_header_is_refused(self):
        with self.assertRaises(PublicationTrustError):
            parse_manifest(None)
        with self.assertRaises(PublicationTrustError):
            parse_manifest("   ")

    def test_malformed_header_is_refused(self):
        with self.assertRaises(PublicationTrustError):
            parse_manifest("{not json")


class MissingCoreTests(SimpleTestCase):
    """The portal starts on an old Core; signed manifests need the new one."""

    def setUp(self):
        try:
            from townlight_runtime import spine_status
        except ImportError:
            spine_status = None
        if spine_status is not None:
            spine_status.reset()
            self.addCleanup(spine_status.reset)

    def test_module_imports_without_the_signed_manifest_module(self):
        with signed_manifest_hidden():
            spec = importlib.util.spec_from_file_location(
                "publication_trust_old_core_probe", publication_trust.__file__
            )
            probe = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = probe
            self.addCleanup(sys.modules.pop, spec.name, None)
            spec.loader.exec_module(probe)
        self.assertTrue(callable(probe.load_trust_settings))

    def test_unconfigured_trust_stays_token_only(self):
        with signed_manifest_hidden(), patch.dict(os.environ, {}, clear=False):
            os.environ.pop(CITY_ENV, None)
            os.environ.pop(KEYS_ENV, None)
            os.environ.pop(STRICT_ENV, None)
            self.assertIsNone(publication_trust.load_trust_settings())

    def test_configured_trust_refuses_and_names_the_module(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "trusted-keys.json"
        path.write_text(
            json.dumps({"keys": {"a" * 16: "not even a pem"}}), encoding="utf-8"
        )
        with signed_manifest_hidden(), patch.dict(
            os.environ, {CITY_ENV: CITY, KEYS_ENV: str(path)}
        ):
            with self.assertRaises(PublicationTrustConfigurationError) as caught:
                publication_trust.load_trust_settings()
        self.assertIn(SIGNED_MANIFEST_MODULE, str(caught.exception))

    def test_strict_mode_refuses_without_trust_and_names_the_module(self):
        with signed_manifest_hidden(), patch.dict(
            os.environ, {STRICT_ENV: "1"}, clear=False
        ):
            os.environ.pop(CITY_ENV, None)
            os.environ.pop(KEYS_ENV, None)
            with self.assertRaises(PublicationTrustConfigurationError) as caught:
                publication_trust.load_trust_settings()
        self.assertIn(SIGNED_MANIFEST_MODULE, str(caught.exception))
