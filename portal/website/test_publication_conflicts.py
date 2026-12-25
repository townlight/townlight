# SPDX-License-Identifier: Apache-2.0
"""A refused number says which item holds it, in the same words for every kind."""
import io
import json
import zipfile
from unittest.mock import patch

from django.test import TestCase

from .models import Meeting, PublicationCursor
from .publisher_receiver import publication_cursor
from .test_meeting_captions import CAPTIONS, OTHER_VIDEO, VIDEO, CaptionsCase, sha

KINDS = ("packet", "recording", "captions", "dataset", "article")


def zip_of(**files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(zipfile.ZipInfo(name), content)
    return buffer.getvalue()


def item(kind, version, release=VIDEO):
    """A made-up item of this kind: its bytes and the fields that its manifest needs."""
    meeting = {"title": f"Council {version}", "scheduled_start": "2025-11-21T12:00:00-07:00"}
    return {
        "packet": (f"%PDF-1.7 {version}".encode(), {"agenda": "Agenda", "index": [], **meeting}),
        "recording": (VIDEO + version.encode() if version != "1" else VIDEO, {"media_type": "video/mp4", **meeting}),
        "captions": (CAPTIONS + f"\nNOTE {version}\n".encode(), {"release_sha256": sha(release)}),
        "dataset": (zip_of(**{"dataset.csv": version, "dataset.json": "[]", "data-dictionary.json": "{}"}),
                    {"title": f"Budget {version}"}),
        "article": (f"article {version}".encode(), {"title": f"News {version}"}),
    }[kind]


class ArticleStub:
    """The article file has its own tests, so here any bytes are an article."""

    def setUp(self):
        super().setUp()
        reader = patch("website.communications_projection.read_article_artifact",
                       return_value={"title": "News", "language": "en"})
        reader.start()
        self.addCleanup(reader.stop)


class ConflictAnswerTests(ArticleStub, CaptionsCase, TestCase):
    def item_bundle(self, kind, version=None):
        manifest = {"version": 2, "kind": kind, "meeting_id": self.meeting, "action": "withdraw"}
        if version is None:
            return zip_of(**{"manifest.json": json.dumps(manifest)})
        content, fields = item(kind, version)
        manifest.update(action="publish", artifact_sha256=sha(content), artifact_size=len(content), **fields)
        name = {"packet": "packet.pdf", "captions": "captions.vtt"}.get(kind, "release.bin")
        return zip_of(**{"manifest.json": json.dumps(manifest), name: content})

    def test_every_kind_names_the_item_that_holds_the_number(self):
        for kind in KINDS:
            first = self.item_bundle(kind, "1")
            self.assertEqual(self.post(first, kind, 1, HTTP_X_TOWNLIGHT_CORRELATION_ID=f"job-{kind}").status_code, 200)
            for other in (self.item_bundle(kind, "2"), self.item_bundle(kind)):
                with self.subTest(kind):
                    refused = self.post(other, kind, 1)
                    self.assertEqual(refused.status_code, 409)
                    self.assertEqual(refused.json(), {
                        "status": "conflict", "detail": "publication sequence conflicts with the accepted revision",
                        "current_sequence": 1, "current_digest": sha(first), "current_correlation_id": f"job-{kind}"})
                    self.token, real = "Y" * 43, self.token
                    stranger = self.post(other, kind, 1)
                    self.token = real
                    self.assertEqual(stranger.status_code, 401)
                    self.assertNotIn("current", stranger.content.decode())

    def test_the_job_is_named_only_with_its_own_number_and_item(self):
        """An older website could store the item and then stop before it stored the job."""
        for kind in ("dataset", "article"):
            with self.subTest(kind):
                self.post(self.item_bundle(kind, "1"), kind, 1, HTTP_X_TOWNLIGHT_CORRELATION_ID="first")
                self.post(self.item_bundle(kind, "2"), kind, 2, HTTP_X_TOWNLIGHT_CORRELATION_ID="second")
                PublicationCursor.objects.filter(kind=kind).update(sequence=1, correlation_id="first")
                refused = self.post(self.item_bundle(kind, "3"), kind, 2).json()
                self.assertEqual((refused["current_sequence"], refused["current_correlation_id"]), (2, ""))

    def test_an_item_and_its_job_are_stored_together(self):
        for kind in KINDS:
            with self.subTest(kind):
                with patch("website.publisher_receiver.publication_receipt", side_effect=OSError):
                    self.assertEqual(self.post(self.item_bundle(kind, "1"), kind, 1).status_code, 503)
                self.assertIsNone(publication_cursor(self.meeting, kind))
                # The next try works.  (The captions need the recording.)
                self.assertEqual(self.post(self.item_bundle(kind, "1"), kind, 1).status_code, 200)

    def test_other_refusals_have_their_own_names(self):
        withdrawal = self.post(self.item_bundle("article"), "article", 1)
        self.assertEqual((withdrawal.status_code, withdrawal.json()["status"]), (409, "nothing_to_withdraw"))
        captions = self.post(self.item_bundle("captions", "1"), "captions", 1)
        self.assertEqual((captions.status_code, captions.json()["status"]), (409, "recording_mismatch"))
        for answer in (withdrawal, captions):
            self.assertNotIn("current_sequence", answer.json())
        # The numbers are still free.
        self.assertEqual(self.post(self.item_bundle("article", "1"), "article", 1).status_code, 200)

    def test_a_repeat_of_captions_that_went_with_their_recording_is_not_unchanged(self):
        captions = self.item_bundle("captions", "1")
        self.post(self.bundle("recording", VIDEO), "recording", 1)
        self.assertEqual(self.post(captions, "captions", 1).status_code, 200)
        self.assertEqual(self.post(captions, "captions", 1).json()["status"], "unchanged")
        self.post(self.bundle("recording", OTHER_VIDEO), "recording", 2)
        self.post(self.bundle("recording", VIDEO), "recording", 3)
        repeat = self.post(captions, "captions", 1)
        self.assertEqual((repeat.status_code, repeat.json()["current_digest"]), (409, sha(captions)))
        self.assertEqual(self.post(captions, "captions", 2).status_code, 200)
        self.assertTrue(Meeting.objects.get().has_captions)
        withdrawal = self.item_bundle("captions")
        self.assertEqual(self.post(withdrawal, "captions", 3).status_code, 200)
        self.assertEqual(self.post(withdrawal, "captions", 3).json()["status"], "unchanged")
