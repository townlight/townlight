# SPDX-License-Identifier: Apache-2.0
"""Captions belong to one exact recording, and nothing in the file can run."""
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from .models import Meeting, PublicationCursor
from .test_site_accessibility import HOSTS
from .webvtt import MAX_BYTES, MAX_CUES, CaptionsError, is_captions_message, read_captions, transcript

VIDEO = b"\0\0\0\x18ftypisom" + b"First recording"
OTHER_VIDEO = b"\0\0\0\x18ftypisom" + b"Second recording"
CAPTIONS = (
    "\ufeffWEBVTT - made-up meeting\r\nLanguage: en\r\n\r\nNOTE checked by a person\r\n\r\n"
    "1\r\n00:00:01.000 --> 00:00:03.000 align:start position:10%\r\n"
    "<v Chair>The meeting <i>will</i> come to order.</v>\r\n\r\n"
    "00:04.000 --> 00:06.000\r\n<v Clerk>All are here &amp; ready.\r\n"
    ">> Caf\u00e9 Avenue comes first.\r\n"
).encode()


def sha(content):
    return hashlib.sha256(content).hexdigest()


def at(number, words="Hello"):
    return f"00:{number // 60:02}:{number % 60:02}.000 --> 00:{number // 60:02}:{number % 60:02}.500\n{words}\n\n"


class WebVTTTests(SimpleTestCase):
    def test_a_normal_file_gives_its_words_and_speakers(self):
        cues = read_captions(CAPTIONS)
        self.assertEqual([(cue.start_ms, cue.end_ms) for cue in cues], [(1000, 3000), (4000, 6000)])
        self.assertEqual(transcript(cues), [
            {"time": "0:00:01", "speaker": "Chair", "text": "The meeting will come to order."},
            {"time": "0:00:04", "speaker": "Clerk", "text": "All are here & ready. >> Caf\u00e9 Avenue comes first."},
        ])

    def test_the_transcript_starts_a_paragraph_about_each_minute(self):
        text = "WEBVTT\n\n" + "".join(at(second, f"w{second}") for second in range(0, 130, 10))
        self.assertEqual([part["time"] for part in transcript(read_captions(text.encode()))],
                         ["0:00:00", "0:01:00", "0:02:00"])

    def test_files_that_are_not_safe_captions_are_refused(self):
        good = "00:01.000 --> 00:02.000\n"
        for name, content, reason in (
            ("empty", b"", "is empty"),
            ("too large", b"WEBVTT\n\n" + b"a" * MAX_BYTES, "larger than 2 MB"),
            ("not UTF-8", b"WEBVTT\n\n" + good.encode() + b"caf\xe9", "not UTF-8"),
            ("UTF-16", ("WEBVTT\n\n" + good + "Hi").encode("utf-16"), "not UTF-8"),
            ("NUL", f"WEBVTT\n\n{good}a\0b", "control characters"),
            ("web page", "<html><script>alert(1)</script></html>", "not a WebVTT file"),
            ("only looks like it", f"WEBVTTX\n\n{good}Hi", "not a WebVTT file"),
            ("SRT", "1\n00:00:01,000 --> 00:00:02,000\nHi\n", "SRT file"),
            ("no captions", "WEBVTT\n\nNOTE nothing\n", "no captions"),
            ("no words", f"WEBVTT\n\n{good}<i> </i>\n", "no captions"),
            ("style", f"WEBVTT\n\nSTYLE\n::cue {{ color: red }}\n\n{good}Hi", "Line 3: this file has style"),
            ("region", f"WEBVTT\n\nREGION\nid:a\n\n{good}Hi", "style or region"),
            ("script tag", f"WEBVTT\n\n{good}<script>alert(1)</script>", "Line 3: these captions have a tag"),
            ("picture tag", f"WEBVTT\n\n{good}<img src=x onerror=alert(1)>", "have a tag"),
            ("open tag", f"WEBVTT\n\n{good}<i", "have a tag"),
            ("tag in a tag", f"WEBVTT\n\n{good}<scr<i>ipt>", "have a tag"),
            ("text without a time", f"WEBVTT\n\nHello\n\n{good}Hi", "no start and end time"),
            ("no line before the first", f"WEBVTT\n{good}Hi", "empty line"),
            ("runs together", f"WEBVTT\n\n{good}Hi\n00:03.000 --> 00:04.000\nHo", "run together"),
            ("bad time", "WEBVTT\n\n00:61.000 --> 00:62.000\nHi", "WebVTT way"),
            ("unknown setting", "WEBVTT\n\n00:01.000 --> 00:02.000 onload:x()\nHi", "WebVTT way"),
            ("ends first", "WEBVTT\n\n00:02.000 --> 00:01.000\nHi", "ends before"),
            ("out of order", "WEBVTT\n\n" + at(5) + at(4), "starts before"),
            ("long line", f"WEBVTT\n\n{good}{'a' * 1001}", "Line 4: this line is longer"),
            ("long caption", f"WEBVTT\n\n{good}" + ("a" * 900 + "\n") * 5, "4000 characters"),
            ("too many", "WEBVTT\n\n" + "00:01.000 --> 00:02.000\nHi\n\n" * (MAX_CUES + 1), "20000 captions"),
        ):
            with self.subTest(name), self.assertRaises(CaptionsError) as refused:
                read_captions(content if isinstance(content, bytes) else content.encode())
            message = str(refused.exception)
            self.assertIn(reason, message, name)
            # The staff screen shows only short, plain messages without these characters.
            self.assertTrue(is_captions_message(message), message)
            self.assertFalse(is_captions_message(message + " x"))
            self.assertLessEqual(len(message), 300)
            self.assertNotRegex(message, r"[<>{}`\\]|alert|https?://")


class CaptionsCase:
    """Send bundles for one meeting to the receiver; for a TestCase or a live server."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        key = self.root / "publisher-sha256"
        self.token = "Z" * 43
        key.write_text(sha(self.token.encode()), encoding="ascii")
        settings = patch.dict(os.environ, {
            "TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE": str(key),
            "TOWNLIGHT_RELEASE_ROOT": str(self.root / "releases"),
        })
        settings.start()
        self.addCleanup(settings.stop)
        self.meeting = str(uuid4())

    def bundle(self, stream, content=None, release=VIDEO, **changes):
        data = {"version": 2, "action": "withdraw" if content is None else "publish", "kind": stream,
                "meeting_id": self.meeting}
        if content is not None:
            data.update(artifact_sha256=sha(content), artifact_size=len(content))
            data.update({"release_sha256": sha(release)} if stream == "captions" else {
                "release_sha256": sha(release), "media_type": "video/mp4"} if stream == "described" else {
                "title": "Council", "scheduled_start": "2025-11-21T12:00:00-07:00", "media_type": "video/mp4"})
        data.update(changes)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("manifest.json", json.dumps(data))
            if content is not None:
                archive.writestr("captions.vtt" if stream == "captions" else "release.bin", content)
        return buffer.getvalue()

    def post(self, data, kind, sequence, **headers):
        return self.client.post(
            f"/townlight/v1/publications/{self.meeting}/{kind}/{sequence}/", data, secure=True,
            content_type="application/zip", HTTP_AUTHORIZATION="Bearer " + self.token,
            HTTP_X_TOWNLIGHT_SHA256=sha(data), **headers)

    def publish(self, captions=CAPTIONS, video=VIDEO):
        self.assertEqual(self.post(self.bundle("recording", video), "recording", 1).status_code, 200)
        self.assertEqual(self.post(self.bundle("captions", captions, video), "captions", 1).status_code, 200)
        return Meeting.objects.get()

    def addresses(self):
        base = f"/meetings/{Meeting.objects.get().pk}/"
        return base, base + "captions.vtt", base + "transcript/"

    def assert_shown(self, shown):
        page, captions, words = self.addresses()
        status = 200 if shown else 404
        self.assertEqual(self.client.get(captions).status_code, status)
        self.assertEqual(self.client.get(words).status_code, status)
        response = self.client.get(page)
        if response.status_code == 200:
            (self.assertContains if shown else self.assertNotContains)(response, "<track")


class DescribedCopyTests(CaptionsCase, TestCase):
    """A second approved copy, with a voice that tells what is on the picture."""

    def described(self, sequence, content=OTHER_VIDEO, **changes):
        return self.post(self.bundle("described", content, **changes), "described", sequence)

    def watch(self):
        return self.client.get(f"/meetings/{Meeting.objects.get().pk}/described/")

    def test_a_resident_can_watch_it_beside_the_recording(self):
        self.publish()
        page = self.addresses()[0]
        self.assertNotContains(self.client.get(page), "audio description")
        self.assertEqual(self.described(1).json()["status"], "applied")
        self.assertContains(self.client.get(page), "The same recording with audio description", 1)
        self.assertEqual(b"".join(self.watch().streaming_content), OTHER_VIDEO)
        part = self.client.get(f"/meetings/{Meeting.objects.get().pk}/described/", headers={"Range": "bytes=4-7"})
        self.assertEqual((part.status_code, b"".join(part.streaming_content)), (206, b"ftyp"))
        self.assert_shown(True)
        self.assertEqual(b"".join(self.client.get(f"{page}release/").streaming_content), VIDEO)

    def test_it_goes_with_its_recording_and_does_not_come_back_by_itself(self):
        self.publish()
        sent = self.bundle("described", OTHER_VIDEO)
        self.assertEqual(self.post(sent, "described", 1).status_code, 200)
        self.assertEqual(self.post(sent, "described", 1).json()["status"], "unchanged")
        self.post(self.bundle("recording"), "recording", 2)
        self.assertEqual(self.watch().status_code, 404)
        self.post(self.bundle("recording", VIDEO), "recording", 3)
        self.assertEqual(self.watch().status_code, 404)
        self.assertEqual(self.post(sent, "described", 1).status_code, 409)
        self.assertEqual(self.post(sent, "described", 2).status_code, 200)
        self.assertEqual(self.watch().status_code, 200)
        self.assertEqual(self.post(self.bundle("described"), "described", 3).status_code, 200)
        self.assertEqual(self.watch().status_code, 404)

    def test_a_wrong_copy_is_refused(self):
        self.assertEqual(self.described(1).status_code, 409)  # No recording is shown.
        self.publish()
        self.assertEqual(self.described(1, release_sha256="0" * 64).status_code, 409)
        self.assertEqual(self.described(1, VIDEO).status_code, 409)  # The recording itself.
        self.assertEqual(self.described(1, b"not a video").status_code, 400)
        self.assertEqual(self.described(1, media_type="application/octet-stream").status_code, 400)
        self.assertEqual(self.described(1, title="x").status_code, 400)
        self.assertEqual(self.watch().status_code, 404)


class CaptionsReceiverTests(CaptionsCase, TestCase):
    def test_the_page_says_the_language_of_the_captions(self):
        self.post(self.bundle("recording", VIDEO), "recording", 1)
        for number, (language, label) in enumerate((("es", "espa\u00f1ol"), ("so", "Soomaali"), ("gaa", "Captions (gaa)")), 1):
            self.assertEqual(self.post(
                self.bundle("captions", CAPTIONS, language=language), "captions", number).status_code, 200)
            page, _, words = self.addresses()
            self.assertContains(self.client.get(page), f'label="{label}" srclang="{language}" src=')
            self.assertContains(self.client.get(words), f'<p dir="auto" lang="{language}">')
        for wrong in ("", "english", "e", 'en"', "EN", 5, None):
            with self.subTest(wrong):
                self.assertEqual(self.post(
                    self.bundle("captions", CAPTIONS, language=wrong), "captions", 4).status_code, 400)
        # An older host does not say it, and the old language does not stay.
        self.assertEqual(self.post(self.bundle("captions", CAPTIONS), "captions", 4).status_code, 200)
        self.assertContains(self.client.get(page), '<track kind="captions" label="Captions" src=')

    def test_captions_change_nothing_else_about_the_meeting(self):
        self.post(self.bundle("recording", VIDEO), "recording", 1)
        fields = ("title", "scheduled_start", "revision", "release_path", "release_media_type",
                  "packet_path", "published", "source_body", "source_digest")
        before = Meeting.objects.values(*fields).get()
        self.assertEqual(self.post(self.bundle("captions", CAPTIONS), "captions", 1).json()["status"], "applied")
        self.assertEqual(Meeting.objects.values(*fields).get(), before)
        self.assertEqual(self.post(self.bundle("captions"), "captions", 2).status_code, 200)
        self.assertEqual(Meeting.objects.values(*fields).get(), before)

    def test_captions_are_the_checked_bytes_from_the_same_site(self):
        self.publish()
        page, captions, words = self.addresses()
        self.assertContains(self.client.get(page), f'<track kind="captions" label="Captions" src="{captions}">')
        self.assertContains(self.client.get(page), f'href="{words}"')
        file = self.client.get(captions)
        self.assertEqual(file.content, CAPTIONS)
        self.assertEqual(file["Content-Type"], "text/vtt; charset=utf-8")
        self.assertEqual(file["X-Content-Type-Options"], "nosniff")
        self.assertEqual(file["Cache-Control"], "no-store")
        response = self.client.get(words)
        self.assertContains(response, "All are here &amp; ready.")
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_a_withdrawn_or_new_recording_never_shows_the_old_captions(self):
        self.publish()
        self.assert_shown(True)
        self.assertEqual(self.post(self.bundle("recording", OTHER_VIDEO), "recording", 2).status_code, 200)
        self.assert_shown(False)
        # The first recording comes back: its captions stay away until a person sends them again.
        self.assertEqual(self.post(self.bundle("recording", VIDEO), "recording", 3).status_code, 200)
        self.assert_shown(False)
        self.assertEqual(self.post(self.bundle("captions", CAPTIONS), "captions", 2).status_code, 200)
        self.assert_shown(True)
        self.assertEqual(self.post(self.bundle("recording"), "recording", 4).status_code, 200)
        self.assert_shown(False)
        self.assertEqual(self.post(self.bundle("recording", VIDEO), "recording", 5).status_code, 200)
        self.assert_shown(False)

    def test_the_same_recording_sent_again_keeps_its_captions(self):
        self.publish()
        self.assertEqual(
            self.post(self.bundle("recording", VIDEO, title="Council, new title"), "recording", 2).status_code, 200)
        self.assert_shown(True)

    def test_a_captions_row_for_another_recording_is_not_shown(self):
        item = self.publish()
        Meeting.objects.filter(pk=item.pk).update(captions_release_sha256="0" * 64)
        self.assert_shown(False)
        Meeting.objects.filter(pk=item.pk).update(captions_release_sha256=item.revision, cancelled=True)
        self.assert_shown(False)
        Meeting.objects.filter(pk=item.pk).update(cancelled=False, published=False)
        self.assert_shown(False)

    def test_captions_need_the_exact_recording_that_is_published(self):
        refused = self.post(self.bundle("captions", CAPTIONS), "captions", 1)
        self.assertEqual(refused.status_code, 409)
        self.assertIn("recording", refused.json()["detail"])
        self.assertFalse(Meeting.objects.exists() or PublicationCursor.objects.exists())
        self.post(self.bundle("recording", OTHER_VIDEO), "recording", 1)
        self.assertEqual(self.post(self.bundle("captions", CAPTIONS), "captions", 1).status_code, 409)
        self.assert_shown(False)
        self.assertEqual(
            self.post(self.bundle("captions", CAPTIONS, OTHER_VIDEO), "captions", 1).status_code, 200)
        self.assert_shown(True)

    def test_correction_replay_and_withdrawal_follow_the_recording_rules(self):
        self.publish()
        first = self.bundle("captions", CAPTIONS)
        self.assertEqual(self.post(first, "captions", 1).json()["status"], "unchanged")
        corrected = CAPTIONS.replace(b"come to order", b"now start")
        self.assertEqual(self.post(self.bundle("captions", corrected), "captions", 2).status_code, 200)
        self.assertEqual(self.post(first, "captions", 1).status_code, 409)
        self.assertContains(self.client.get(self.addresses()[2]), "now start")
        self.assertEqual(self.post(self.bundle("captions"), "captions", 3).status_code, 200)
        self.assert_shown(False)
        page = self.client.get(self.addresses()[0])
        self.assertContains(page, "<video")
        self.assertContains(page, "This recording has no captions or transcript on this website.")
        self.assertEqual(self.post(self.bundle("captions", corrected), "captions", 2).status_code, 409)

    def test_hostile_bundles_leave_the_published_captions_alone(self):
        self.publish()
        bad = b"WEBVTT\n\n00:01.000 --> 00:02.000\n<script>alert(1)</script>\n"
        refused = self.post(self.bundle("captions", bad), "captions", 2)
        self.assertEqual(refused.status_code, 400)
        self.assertIn("Line 3", refused.json()["detail"])
        self.assertNotIn("script", refused.json()["detail"])
        for changes in ({"title": "Council"}, {"release_sha256": "x"}, {"artifact_size": 1},
                        {"artifact_sha256": "0" * 64}, {"kind": "recording"}):
            with self.subTest(changes):
                self.assertEqual(
                    self.post(self.bundle("captions", CAPTIONS, **changes), "captions", 2).status_code, 400)
        self.assertEqual(self.post(self.bundle("captions", b"a" * (5 * 1024**2)), "captions", 2).status_code, 413)
        self.assert_shown(True)

    def test_the_transcript_shows_markup_as_text(self):
        hostile = (b"WEBVTT\n\n00:01.000 --> 00:02.000\n<v &lt;img src=x onerror=alert(1)&gt;>"
                   b"&lt;script&gt;alert(2)&lt;/script&gt; &amp;lt;b&amp;gt; {{ meeting.pk }}</v>\n")
        self.publish(hostile)
        page = self.client.get(self.addresses()[2]).content.decode()
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", page)
        self.assertIn("&lt;script&gt;alert(2)&lt;/script&gt; &amp;lt;b&amp;gt; {{ meeting.pk }}", page)
        self.assertNotIn("<script>alert", page)
        self.assertNotIn("<img src=x", page)

    def test_a_changed_or_missing_stored_file_is_not_served(self):
        item = self.publish()
        stored = self.root / "releases" / item.captions_path
        stored.write_bytes(CAPTIONS.replace(b"order", b"chaos"))
        for address in self.addresses()[1:]:
            self.assertEqual(self.client.get(address).status_code, 404)
        stored.unlink()
        for address in self.addresses()[1:]:
            self.assertEqual(self.client.get(address).status_code, 404)

    def test_the_public_export_includes_the_shown_captions(self):
        item = self.publish()
        with patch("website.management.commands.export_public.Site.objects.get") as site:
            site.return_value.root_page.get_descendants.return_value.live.return_value.public.return_value\
                .specific.return_value = []
            call_command("export_public", str(self.root / "export"), stdout=io.StringIO())
        self.assertEqual((self.root / "export/releases" / f"{item.pk}.vtt").read_bytes(), CAPTIONS)


@HOSTS
class CaptionsBrowserTests(CaptionsCase, StaticLiveServerTestCase):
    def test_the_browser_reads_the_same_captions_as_the_check(self):
        module = os.environ.get("TOWNLIGHT_PLAYWRIGHT_MODULE", "")
        if not (os.path.isabs(module) and os.path.exists(module)):
            raise unittest.SkipTest("Playwright module is unavailable")
        self.publish()
        page, _, words = self.addresses()
        run = subprocess.run(
            ["node", str(Path(__file__).parent / "tests/meeting-captions-browser.mjs")],
            input=json.dumps({"module": module, "meeting": self.live_server_url + page}),
            text=True, capture_output=True, timeout=120, check=False)
        self.assertEqual(run.returncode, 0, run.stderr[-800:])
        found = json.loads(run.stdout)
        self.assertEqual(found["track"], {"state": 2, "kind": "captions", "cues": [
            [cue.start_ms, cue.end_ms] for cue in read_captions(CAPTIONS)]})
        self.assertEqual(found["transcript"], {"path": words, "heading": "Transcript"})
        self.assertEqual(found["overflow"], 0)
