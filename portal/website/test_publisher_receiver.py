# SPDX-License-Identifier: Apache-2.0
import hashlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.test import TestCase

from .models import Meeting, PublicationCursor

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


class PublisherReceiverTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.key_file = root / "publisher-sha256"
        self.token = "Z" * 43
        self.key_file.write_text(hashlib.sha256(self.token.encode()).hexdigest(), encoding="ascii")
        settings = patch.dict(os.environ, {
            "TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE": str(self.key_file),
            "TOWNLIGHT_RELEASE_ROOT": str(root / "releases"),
        })
        settings.start()
        self.addCleanup(settings.stop)
        self.meeting = str(uuid4())
        self.packet = b"%PDF-1.7\nReviewed meeting packet"
        self.recording = b"\0\0\0\x18ftypisom" + b"Reviewed recording"

    def bundle(self, kind, content=None, **changes):
        data = {"version": 2, "action": "withdraw" if content is None else "publish", "kind": kind,
                "meeting_id": self.meeting}
        if content is not None:
            data.update(title="Council", scheduled_start="2026-11-21T12:00:00-07:00",
                        artifact_sha256=hashlib.sha256(content).hexdigest(), artifact_size=len(content))
            if kind == "packet":
                data.update(agenda="Public agenda <script>alert(1)</script>", index=[["Agenda", 3]])
            else:
                data.update(media_type="video/mp4")
        data.update(**changes)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("manifest.json", json.dumps(data))
            if content is not None:
                archive.writestr("packet.pdf" if kind == "packet" else "release.bin", content)
        return buffer.getvalue()

    def post(self, data, kind, sequence, token=None, digest=None, correlation=None):
        headers = {}
        if correlation is not None:
            headers["HTTP_X_TOWNLIGHT_CORRELATION_ID"] = correlation
        return self.client.post(f"/townlight/v1/publications/{self.meeting}/{kind}/{sequence}/",
                                data, secure=True, content_type="application/zip",
                                HTTP_AUTHORIZATION="Bearer " + (token or self.token),
                                HTTP_X_TOWNLIGHT_SHA256=digest or hashlib.sha256(data).hexdigest(),
                                **headers)

    def test_independent_correction_and_withdrawal_are_ordered_and_retryable(self):
        packet = self.bundle("packet", self.packet)
        self.assertEqual(self.post(packet, "packet", 1).json()["status"], "applied")
        self.assertEqual(self.post(packet, "packet", 1).json()["status"], "unchanged")
        self.assertEqual(self.post(self.bundle("recording", self.recording), "recording", 1).status_code, 200)
        item = Meeting.objects.get()
        base = f"/meetings/{item.pk}"
        self.assertContains(self.client.get(base + "/"), "&lt;script&gt;")
        self.assertContains(self.client.get(base + "/documents/packet/"), "page 3")
        response = self.client.get(base + "/packet.pdf")
        self.assertEqual(b"".join(response.streaming_content), self.packet)
        correction = self.bundle("packet", b"%PDF-1.7\nCorrection")
        self.assertEqual(self.post(correction, "packet", 2).status_code, 200)
        self.assertEqual(self.post(packet, "packet", 1).status_code, 409)
        self.assertEqual(self.post(self.bundle("recording"), "recording", 2).status_code, 200)
        self.assertEqual(self.client.get(base + "/release/").status_code, 404)
        remaining_packet = self.client.get(base + "/packet.pdf")
        self.assertEqual(remaining_packet.status_code, 200)
        b"".join(remaining_packet.streaming_content)
        self.assertEqual(self.post(self.bundle("packet"), "packet", 3).status_code, 200)
        self.assertEqual(self.client.get(base + "/packet.pdf").status_code, 404)
        self.assertEqual(self.client.get(base + "/").status_code, 404)

    def test_confirmed_digest_authorization_and_schema_are_required(self):
        packet = self.bundle("packet", self.packet)
        self.assertEqual(self.post(packet, "packet", 1, token="Y" * 43).status_code, 401)
        self.assertEqual(self.post(packet, "packet", 1, digest="f" * 64).status_code, 400)
        private = self.bundle("packet", self.packet, staff_notes="Private data")
        self.assertEqual(self.post(private, "packet", 1).status_code, 400)
        self.assertEqual(Meeting.objects.count(), 0)
        self.assertEqual(PublicationCursor.objects.count(), 0)
        self.key_file.unlink()
        self.assertEqual(self.post(packet, "packet", 1).status_code, 401)

    def test_receipt_returns_the_correlation_id_and_repeats_on_retry(self):
        packet = self.bundle("packet", self.packet)
        applied = self.post(packet, "packet", 1, correlation="portal:job-1").json()
        self.assertEqual(applied["state"], "accepted")
        self.assertEqual(applied["correlation_id"], "portal:job-1")
        self.assertEqual(applied["meeting_id"], self.meeting)
        self.assertEqual(applied["kind"], "packet")
        self.assertEqual(applied["sequence"], 1)
        self.assertEqual(applied["digest"], hashlib.sha256(packet).hexdigest())
        repeat = self.post(packet, "packet", 1, correlation="portal:job-1").json()
        self.assertEqual(repeat["state"], "unchanged")
        self.assertEqual(repeat["receipt_id"], applied["receipt_id"])
        self.assertEqual(str(PublicationCursor.objects.get().receipt_id), applied["receipt_id"])

    def test_each_new_revision_gets_its_own_receipt(self):
        first = self.post(self.bundle("packet", self.packet), "packet", 1, correlation="portal:a").json()
        second_bundle = self.bundle("packet", b"%PDF-1.7\nCorrection two")
        second = self.post(second_bundle, "packet", 2, correlation="portal:b").json()
        self.assertEqual(first["state"], "accepted")
        self.assertEqual(second["state"], "accepted")
        self.assertEqual(second["correlation_id"], "portal:b")
        self.assertNotEqual(second["receipt_id"], first["receipt_id"])
        retry = self.post(second_bundle, "packet", 2, correlation="portal:b").json()
        self.assertEqual(retry["state"], "unchanged")
        self.assertEqual(retry["receipt_id"], second["receipt_id"])
        self.assertEqual(retry["correlation_id"], "portal:b")

    def test_an_old_host_without_a_correlation_id_still_gets_a_receipt(self):
        applied = self.post(self.bundle("packet", self.packet), "packet", 1).json()
        self.assertEqual(applied["state"], "accepted")
        self.assertEqual(applied["correlation_id"], "")
        self.assertTrue(applied["receipt_id"])

    def test_withdrawal_before_arrival_blocks_delayed_publish(self):
        self.assertEqual(self.post(self.bundle("packet"), "packet", 2).status_code, 200)
        self.assertEqual(self.post(self.bundle("packet", self.packet), "packet", 1).status_code, 409)
        self.assertFalse(Meeting.objects.get().published)


    def test_dataset_lifecycle(self):
        def bundle(csv_content=None):
            manifest = {
                "version": 2, "action": "withdraw" if csv_content is None else "publish",
                "kind": "dataset", "meeting_id": self.meeting,
            }
            if csv_content is not None:
                inner = io.BytesIO()
                with zipfile.ZipFile(inner, "w") as archive:
                    archive.writestr("dataset.csv", csv_content)
                    archive.writestr("dataset.json", "[]")
                    archive.writestr("data-dictionary.json", "[]")
                artifact = inner.getvalue()
                manifest.update(title="Contracts", artifact_size=len(artifact),
                                artifact_sha256=hashlib.sha256(artifact).hexdigest())
            outer = io.BytesIO()
            with zipfile.ZipFile(outer, "w") as archive:
                archive.writestr("manifest.json", json.dumps(manifest))
                if csv_content is not None:
                    archive.writestr("release.bin", artifact)
            return outer.getvalue()

        path = f"/datasets/{self.meeting}/dataset.csv"
        initial = bundle(b"id,value\n1,first\n")
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.post(initial, "dataset", 1).json()["status"], "applied")
        self.assertEqual(self.post(initial, "dataset", 1).json()["status"], "unchanged")
        self.assertEqual(self.client.get(path).content, b"id,value\n1,first\n")
        corrected = bundle(b"id,value\n1,corrected\n")
        self.assertEqual(self.post(corrected, "dataset", 2).json()["status"], "applied")
        self.assertEqual(self.client.get(path).content, b"id,value\n1,corrected\n")
        self.assertEqual(self.post(initial, "dataset", 1).status_code, 409)
        self.assertEqual(self.post(bundle(), "dataset", 3).json()["status"], "applied")
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertFalse(Meeting.objects.exists())


class SignedManifestReceiverTests(TestCase):
    """The receiver refuses a publication unless its signed manifest verifies."""

    CITY = "longmont"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.key_file = self.root / "publisher-sha256"
        self.token = "Z" * 43
        self.key_file.write_text(hashlib.sha256(self.token.encode()).hexdigest(), encoding="ascii")
        self.trust_file = self.root / "trusted-keys.json"
        self.settings = patch.dict(os.environ, {
            "TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE": str(self.key_file),
            "TOWNLIGHT_RELEASE_ROOT": str(self.root / "releases"),
            "TOWNLIGHT_PORTAL_CITY_ID": self.CITY,
            "TOWNLIGHT_PORTAL_TRUSTED_KEYS_FILE": str(self.trust_file),
        })
        self.settings.start()
        self.addCleanup(self.settings.stop)
        self.meeting = str(uuid4())
        self.packet = b"%PDF-1.7\nSigned meeting packet"
        self.recording = b"\0\0\0\x18ftypisom" + b"Signed recording"
        self.private = None
        if CORE_AVAILABLE:
            self.private = Ed25519PrivateKey.generate()
            self.write_trust(self.private)

    def public_pem(self, private):
        return private.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("ascii")

    def write_trust(self, *keys, revoked=()):
        from townlight_core.connectors.signed_manifest import KeyRing

        ring = KeyRing()
        entries = {}
        for key in keys:
            entries[ring.add_key(key.public_key())] = self.public_pem(key)
        self.trust_file.write_text(json.dumps({
            "keys": entries,
            "revoked": [
                {"key_id": key_id, "reason": "rotated",
                 "at": "2026-12-03T00:00:00+00:00"}
                for key_id in revoked
            ],
        }), encoding="utf-8")

    def bundle(self, kind, content=None, **changes):
        data = {"version": 2, "action": "withdraw" if content is None else "publish",
                "kind": kind, "meeting_id": self.meeting}
        if content is not None:
            data.update(title="Council", scheduled_start="2026-11-21T12:00:00-07:00",
                        artifact_sha256=hashlib.sha256(content).hexdigest(),
                        artifact_size=len(content))
            if kind == "packet":
                data.update(agenda="Public agenda", index=[["Agenda", 3]])
            else:
                data.update(media_type="video/mp4")
        data.update(**changes)
        manifest_bytes = json.dumps(data).encode()
        file_name = "packet.pdf" if kind == "packet" else "release.bin"
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("manifest.json", manifest_bytes)
            if content is not None:
                archive.writestr(file_name, content)
        if not CORE_AVAILABLE:
            # Only the unsigned-path test runs without Core, and it ignores files.
            return buffer.getvalue(), []
        from townlight_core.connectors.signed_manifest import PublicationFile

        files = [PublicationFile(
            path="manifest.json", sha256=hashlib.sha256(manifest_bytes).hexdigest())]
        if content is not None:
            files.append(PublicationFile(
                path=file_name, sha256=hashlib.sha256(content).hexdigest()))
        return buffer.getvalue(), files

    def header(self, files, kind, sequence, *, private=None, city=None, stream=None):
        from townlight_core.connectors.signed_manifest import sign_manifest

        manifest = sign_manifest(
            city_id=city or self.CITY,
            stream=stream or f"{self.meeting}:{kind}",
            revision="r1",
            sequence=sequence,
            files=files,
            private_key=private or self.private,
        )
        return manifest.model_dump_json()

    def post(self, data, kind, sequence, *, header=None, digest=None):
        headers = {}
        if header is not None:
            headers["HTTP_X_TOWNLIGHT_PUBLICATION_MANIFEST"] = header
        return self.client.post(f"/townlight/v1/publications/{self.meeting}/{kind}/{sequence}/",
                                data, secure=True, content_type="application/zip",
                                HTTP_AUTHORIZATION="Bearer " + self.token,
                                HTTP_X_TOWNLIGHT_SHA256=digest or hashlib.sha256(data).hexdigest(),
                                **headers)

    @CORE_ONLY
    def test_signed_publication_is_applied(self):
        data, files = self.bundle("packet", self.packet)
        response = self.post(data, "packet", 1, header=self.header(files, "packet", 1))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "applied")
        self.assertTrue(Meeting.objects.get().published)

    @CORE_ONLY
    def test_unsigned_publication_is_refused(self):
        data, _ = self.bundle("packet", self.packet)
        response = self.post(data, "packet", 1)
        self.assertEqual(response.status_code, 400)
        self.assertIn("not signed", response.json()["detail"])
        self.assertEqual(Meeting.objects.count(), 0)
        self.assertEqual(PublicationCursor.objects.count(), 0)

    @CORE_ONLY
    def test_untrusted_key_is_refused(self):
        other = Ed25519PrivateKey.generate()
        data, files = self.bundle("packet", self.packet)
        response = self.post(data, "packet", 1, header=self.header(files, "packet", 1, private=other))
        self.assertEqual(response.status_code, 400)
        self.assertIn("not trusted", response.json()["detail"])
        self.assertFalse(Meeting.objects.exists())

    @CORE_ONLY
    def test_revoked_key_is_refused(self):
        from townlight_core.connectors.signed_manifest import KeyRing

        ring = KeyRing()
        self.write_trust(self.private, revoked=(ring.add_key(self.private.public_key()),))
        data, files = self.bundle("packet", self.packet)
        response = self.post(data, "packet", 1, header=self.header(files, "packet", 1))
        self.assertEqual(response.status_code, 400)
        self.assertIn("revoked", response.json()["detail"])

    @CORE_ONLY
    def test_wrong_city_is_refused(self):
        data, files = self.bundle("packet", self.packet)
        response = self.post(data, "packet", 1,
                             header=self.header(files, "packet", 1, city="other-city"))
        self.assertEqual(response.status_code, 400)
        self.assertIn("city", response.json()["detail"])

    @CORE_ONLY
    def test_wrong_stream_is_refused(self):
        data, files = self.bundle("packet", self.packet)
        response = self.post(data, "packet", 1,
                             header=self.header(files, "packet", 1, stream="some-other-stream"))
        self.assertEqual(response.status_code, 400)
        self.assertIn("stream", response.json()["detail"])

    @CORE_ONLY
    def test_out_of_sequence_is_refused(self):
        first, first_files = self.bundle("packet", self.packet)
        self.assertEqual(self.post(first, "packet", 1,
                                   header=self.header(first_files, "packet", 1)).status_code, 200)
        gap, gap_files = self.bundle("packet", b"%PDF-1.7\nSkipped revision")
        response = self.post(gap, "packet", 3,
                             header=self.header(gap_files, "packet", 3))
        self.assertEqual(response.status_code, 409)
        self.assertIn("sequence", response.json()["detail"])

    @CORE_ONLY
    def test_tampered_artifact_hash_is_refused(self):
        from townlight_core.connectors.signed_manifest import PublicationFile

        data, files = self.bundle("packet", self.packet)
        tampered = [files[0], PublicationFile(path="packet.pdf", sha256="0" * 64)]
        response = self.post(data, "packet", 1,
                             header=self.header(tampered, "packet", 1))
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Meeting.objects.exists())

    @CORE_ONLY
    def test_key_rotation_accepts_the_new_key(self):
        from townlight_core.connectors.signed_manifest import KeyRing

        old = Ed25519PrivateKey.generate()
        new = Ed25519PrivateKey.generate()
        ring = KeyRing()
        old_id = ring.add_key(old.public_key())
        self.write_trust(new, revoked=(old_id,))
        data, files = self.bundle("packet", self.packet)
        stale = self.post(data, "packet", 1,
                          header=self.header(files, "packet", 1, private=old))
        self.assertEqual(stale.status_code, 400)
        self.assertIn("revoked", stale.json()["detail"])
        fresh = self.post(data, "packet", 1,
                          header=self.header(files, "packet", 1, private=new))
        self.assertEqual(fresh.status_code, 200)
        self.assertEqual(fresh.json()["status"], "applied")

    @CORE_ONLY
    def test_unsigned_repeat_of_the_current_packet_is_refused(self):
        data, files = self.bundle("packet", self.packet)
        applied = self.post(data, "packet", 1, header=self.header(files, "packet", 1))
        self.assertEqual(applied.json()["status"], "applied")
        response = self.post(data, "packet", 1)
        self.assertEqual(response.status_code, 400)
        self.assertIn("not signed", response.json()["detail"])

    @CORE_ONLY
    def test_signed_repeat_of_the_current_packet_is_unchanged(self):
        data, files = self.bundle("packet", self.packet)
        self.assertEqual(
            self.post(data, "packet", 1, header=self.header(files, "packet", 1)).json()["status"],
            "applied",
        )
        repeat = self.post(data, "packet", 1, header=self.header(files, "packet", 1))
        self.assertEqual(repeat.status_code, 200)
        self.assertEqual(repeat.json()["status"], "unchanged")

    @CORE_ONLY
    def test_wrongly_signed_repeat_of_the_current_packet_is_refused(self):
        other = Ed25519PrivateKey.generate()
        data, files = self.bundle("packet", self.packet)
        self.assertEqual(
            self.post(data, "packet", 1, header=self.header(files, "packet", 1)).json()["status"],
            "applied",
        )
        response = self.post(
            data, "packet", 1,
            header=self.header(files, "packet", 1, private=other),
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("not trusted", response.json()["detail"])

    @CORE_ONLY
    def test_unsigned_repeat_of_the_current_recording_is_refused(self):
        data, files = self.bundle("recording", self.recording)
        applied = self.post(data, "recording", 1, header=self.header(files, "recording", 1))
        self.assertEqual(applied.json()["status"], "applied")
        response = self.post(data, "recording", 1)
        self.assertEqual(response.status_code, 400)
        self.assertIn("not signed", response.json()["detail"])

    @CORE_ONLY
    def test_signed_repeat_of_the_current_recording_is_unchanged(self):
        data, files = self.bundle("recording", self.recording)
        self.assertEqual(
            self.post(data, "recording", 1,
                      header=self.header(files, "recording", 1)).json()["status"],
            "applied",
        )
        repeat = self.post(data, "recording", 1,
                           header=self.header(files, "recording", 1))
        self.assertEqual(repeat.status_code, 200)
        self.assertEqual(repeat.json()["status"], "unchanged")

    @CORE_ONLY
    def test_wrongly_signed_repeat_of_the_current_recording_is_refused(self):
        other = Ed25519PrivateKey.generate()
        data, files = self.bundle("recording", self.recording)
        self.assertEqual(
            self.post(data, "recording", 1,
                      header=self.header(files, "recording", 1)).json()["status"],
            "applied",
        )
        response = self.post(
            data, "recording", 1,
            header=self.header(files, "recording", 1, private=other),
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("not trusted", response.json()["detail"])

    def test_unconfigured_trust_repeat_stays_unchanged(self):
        from .publication_trust import CITY_ENV, KEYS_ENV

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(CITY_ENV, None)
            os.environ.pop(KEYS_ENV, None)
            data, _ = self.bundle("packet", self.packet)
            self.assertEqual(self.post(data, "packet", 1).json()["status"], "applied")
            repeat = self.post(data, "packet", 1)
            self.assertEqual(repeat.status_code, 200)
            self.assertEqual(repeat.json()["status"], "unchanged")

    def test_unconfigured_trust_keeps_the_old_behavior(self):
        from .publication_trust import CITY_ENV, KEYS_ENV

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(CITY_ENV, None)
            os.environ.pop(KEYS_ENV, None)
            data, _ = self.bundle("packet", self.packet)
            self.assertEqual(self.post(data, "packet", 1).status_code, 200)

    @CORE_ONLY
    def test_only_a_correctly_signed_host_learns_what_holds_the_number(self):
        first, files = self.bundle("packet", self.packet)
        self.assertEqual(
            self.post(first, "packet", 1, header=self.header(files, "packet", 1)).status_code, 200)
        other, files = self.bundle("packet", self.packet + b"2")
        current = {"current_sequence": 1, "current_digest": hashlib.sha256(first).hexdigest(),
                   "current_correlation_id": ""}
        taken = self.post(other, "packet", 1, header=self.header(files, "packet", 1))
        self.assertEqual((taken.status_code, taken.json()), (409, {
            "status": "conflict", "detail": "publication sequence conflicts with the accepted revision", **current}))
        gap = self.post(other, "packet", 3, header=self.header(files, "packet", 3))
        self.assertEqual((gap.status_code, gap.json()["status"]), (409, "sequence_gap"))
        self.assertEqual({key: gap.json()[key] for key in current}, current)
        for name, header in (
            ("unsigned", None),
            ("another key", self.header(files, "packet", 1, private=Ed25519PrivateKey.generate())),
            ("another city", self.header(files, "packet", 1, city="elsewhere")),
            ("another stream", self.header(files, "packet", 1, stream="x:packet")),
        ):
            with self.subTest(name):
                refused = self.post(other, "packet", 1, header=header)
                self.assertEqual(refused.status_code, 400)
                self.assertNotIn("current", refused.content.decode())

    @CORE_ONLY
    def test_captions_need_their_own_signature_and_stream(self):
        from townlight_core.connectors.signed_manifest import PublicationFile

        recording = hashlib.sha256(self.recording).hexdigest()
        Meeting.objects.create(
            vendor="townlight", tenant="publisher", external_id=self.meeting, title="Council",
            scheduled_start="2025-11-21T12:00:00Z", display_timezone="UTC", source_body="{}",
            revision=recording, release_path=recording + ".bin", release_media_type="video/mp4")
        captions = b"WEBVTT\n\n00:01.000 --> 00:02.000\nHello\n"
        manifest = json.dumps({
            "version": 2, "action": "publish", "kind": "captions", "meeting_id": self.meeting,
            "release_sha256": recording, "artifact_sha256": hashlib.sha256(captions).hexdigest(),
            "artifact_size": len(captions)}).encode()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("manifest.json", manifest)
            archive.writestr("captions.vtt", captions)
        data = buffer.getvalue()
        files = [PublicationFile(path=name, sha256=hashlib.sha256(content).hexdigest())
                 for name, content in (("manifest.json", manifest), ("captions.vtt", captions))]
        for name, header in (
            ("unsigned", None),
            ("signed for the recording", self.header(files, "captions", 1, stream=f"{self.meeting}:recording")),
            ("captions not listed", self.header(files[:1], "captions", 1)),
            ("not the next number", self.header(files, "captions", 2)),
        ):
            with self.subTest(name):
                self.assertGreaterEqual(self.post(data, "captions", 1, header=header).status_code, 400)
                self.assertEqual(Meeting.objects.get().captions_path, "")
        good = self.header(files, "captions", 1)
        self.assertEqual(self.post(data, "captions", 1, header=good).json()["status"], "applied")
        self.assertEqual(self.post(data, "captions", 1, header=good).json()["status"], "unchanged")
        self.assertGreaterEqual(self.post(data, "captions", 1).status_code, 400)
        self.assertTrue(Meeting.objects.get().has_captions)
