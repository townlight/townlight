# SPDX-License-Identifier: Apache-2.0
"""Unit tests for signed publication manifest trust settings and verification."""

import hashlib
import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from django.test import SimpleTestCase

from townlight_core.connectors.signed_manifest import (
    KeyRing,
    PublicationFile,
    sign_manifest,
)

from .publication_trust import (
    CITY_ENV,
    KEYS_ENV,
    PublicationTrustConfigurationError,
    PublicationTrustError,
    load_trust_settings,
    parse_manifest,
    stream_name,
    verify_publication,
)

CITY = "longmont"


def public_pem(private_key):
    return private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")


def settings_for(private_key, revoked=()):
    ring = KeyRing()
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
    return sign_manifest(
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
            files=[PublicationFile(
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
