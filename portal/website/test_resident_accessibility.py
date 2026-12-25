# SPDX-License-Identifier: Apache-2.0
"""311 pages: refused forms come back, private values do not, and hidden ids stay hidden."""
import os
import re
import tempfile
import uuid
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from website import resident_session
from website.models import ResidentCommand, ServiceRequestCatalog
from website.resident_inbox import acknowledge_command, claim_commands
from website.test_parks_accessibility import Fields

REQUEST = "f3f77169-08fd-4d37-896e-777c5e6415c1"
DETAIL = "/service-requests/requests/%s/" % REQUEST
RECOVER = "/service-requests/recover/"
FILES = ("88888888-8888-4888-8888-888888888881", "88888888-8888-4888-8888-888888888882")
RECORD = {
    "id": REQUEST, "revision": 4, "tracking": "TL311-f3f7716908fd4d37896e777c5e6415c1",
    "state": "in_progress", "description": "Pothole", "location": "Main Street",
    "created_at": "2030-01-05T17:00:00.123456-07:00",
    "events": [{"message": "We are looking.", "created_at": "2030-01-06T09:30:00-07:00"}],
    "attachments": [{"id": FILES[0], "name": "one.pdf"}, {"id": FILES[1], "name": "two.pdf"}],
}


@override_settings(ALLOWED_HOSTS=["testserver"], SECURE_SSL_REDIRECT=False,
                   SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class ResidentPagesTests(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        key = os.path.join(directory.name, "resident.key")
        with open(key, "wb") as handle:
            handle.write(Fernet.generate_key())
        environment = patch.dict(os.environ, {"TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE": key})
        environment.start()
        self.addCleanup(environment.stop)
        self.client = Client(enforce_csrf_checks=True)

    def answer(self, result, failed=False):
        key = self.client.session.session_key
        claimed, = claim_commands(key)
        acknowledge_command(key, claimed["id"], claimed["lease_id"], claimed["payload_sha256"],
                            result, failed)
        return "/service-requests/commands/%s/" % claimed["id"]

    def send(self, page, path, data):
        """Send a form the way a browser sends it from ``page``."""
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.content.decode())
        origin = "null" if page["Referrer-Policy"] == "no-referrer" else "http://testserver"
        return self.client.post(
            path, {"csrfmiddlewaretoken": token.group(1), **data}, HTTP_ORIGIN=origin)

    def open_request(self):
        self.client.get("/service-requests/")
        session = self.client.session
        resident_session.save_credential(session, REQUEST, "A" * 43)
        session.save()
        self.client.cookies["sessionid"] = session.session_key
        self.client.get(DETAIL)
        return self.client.get(self.answer(RECORD))

    def open_code_page(self):
        page = self.client.get(RECOVER)
        self.send(page, RECOVER, {
            "action": "start", "command_id": str(uuid.uuid4()),
            "tracking": RECORD["tracking"], "email": "resident@example.org"})
        return self.client.get(self.answer({"challenge_id": str(uuid.uuid4())}))

    def check_error_on_field(self, page, name):
        field, = (f for f in Fields(page).fields if f["name"] == name)
        self.assertEqual(field.get("aria-invalid"), "true")
        ids = Fields(page).ids
        for target in field["aria-describedby"].split():
            self.assertIn(target, ids)
        return field

    # A refused form comes back

    def test_refused_comment_and_reopening_come_back_with_the_error_on_the_field(self):
        page = self.open_request()
        for action, field in (("comment", "message"), ("reopen", "reason")):
            with self.subTest(action=action):
                data = {"action": action, "command_id": str(uuid.uuid4()),
                        "expected_revision": "4", field: "   "}
                refused = self.send(page, DETAIL, data)
                self.assertEqual(refused.status_code, 400)
                self.check_error_on_field(refused, field)
                self.assertContains(refused, 'href="%s"' % DETAIL, status_code=400)
                # The page that came back can be sent, as a browser sends it.
                sent = self.send(refused, DETAIL, {**data, field: "Still broken"})
                self.assertContains(sent, "being processed")
                claim_commands(self.client.session.session_key)

    def test_a_long_comment_is_kept(self):
        page = self.open_request()
        text = "Water in the street. " * 600
        refused = self.send(page, DETAIL, {
            "action": "comment", "command_id": str(uuid.uuid4()), "expected_revision": "4",
            "message": text})
        self.assertContains(refused, text.strip(), status_code=400)

    def test_refused_file_says_which_files_are_accepted(self):
        page = self.open_request()
        refused = self.send(page, DETAIL, {
            "action": "upload", "command_id": str(uuid.uuid4()), "expected_revision": "4",
            "file": SimpleUploadedFile("notes.bin", b"\x00\x01\x02")})
        self.check_error_on_field(refused, "file")
        self.assertContains(refused, "Upload a PNG, JPEG, PDF, or plain-text file.", status_code=400)
        self.assertContains(refused, 'enctype="multipart/form-data"', status_code=400)

    def test_refused_recovery_start_keeps_the_typed_text(self):
        refused = self.send(self.client.get(RECOVER), RECOVER, {
            "action": "start", "command_id": str(uuid.uuid4()), "tracking": "TL311-1",
            "email": "resident@example.org"})
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(self.check_error_on_field(refused, "tracking")["value"], "TL311-1")
        self.assertContains(refused, 'value="resident@example.org"', status_code=400)

    # Private values do not come back

    def test_a_wrong_recovery_code_is_not_written_back(self):
        page = self.open_code_page()
        challenge = re.search(r'name="challenge_id" value="([^"]+)"', page.content.decode()).group(1)
        refused = self.send(page, RECOVER, {
            "action": "complete", "command_id": str(uuid.uuid4()),
            "challenge_id": challenge, "code": "98765x"})
        self.assertEqual(refused.status_code, 400)
        self.check_error_on_field(refused, "code")
        self.assertNotContains(refused, "98765x", status_code=400)
        self.assertContains(refused, challenge, status_code=400)
        sent = self.send(refused, RECOVER, {
            "action": "complete", "command_id": str(uuid.uuid4()),
            "challenge_id": challenge, "code": "987654"})
        self.assertContains(sent, "being processed")

    def test_a_typed_access_token_is_not_written_back(self):
        path = "/service-requests/track/"
        refused = self.send(self.client.get(path), path, {
            "command_id": str(uuid.uuid4()), "tracking": "TL311-1", "access_token": "Private" * 6})
        self.assertNotContains(refused, "PrivatePrivate", status_code=400)
        self.assertContains(refused, 'value="TL311-1"', status_code=400)

    # Hidden ids

    def test_download_and_recovery_do_not_ask_for_an_internal_id(self):
        page = self.open_request()
        self.assertNotIn("attachment_id", [f["name"] for f in Fields(page).fields])
        code = Fields(self.open_code_page())
        self.assertEqual([f["name"] for f in code.fields], ["code"])

    def test_each_file_has_its_own_download(self):
        page = self.open_request()
        ids = Fields(page).ids
        self.assertEqual(len(ids), len(set(ids)))
        sent = re.findall(r'name="command_id" value="([^"]+)"[^<]*<input type="hidden" '
                          r'name="attachment_id" value="([^"]+)"', page.content.decode())
        self.assertEqual([item for _, item in sent], list(FILES))
        for command, item in sent:
            answer = self.send(page, DETAIL, {
                "action": "download", "command_id": command, "attachment_id": item})
            self.assertContains(answer, "being processed")

    def test_changed_hidden_values_are_refused(self):
        page = self.open_request()
        before = ResidentCommand.objects.count()
        for path, data in (
            (DETAIL, {"action": "download", "attachment_id": "../other"}),
            (DETAIL, {"action": "comment", "expected_revision": "0", "message": "Hello"}),
            (RECOVER, {"action": "complete", "challenge_id": "other", "code": "123456"}),
        ):
            answer = self.send(page, path, {"command_id": str(uuid.uuid4()), **data})
            self.assertEqual(answer.status_code, 400, data)
        self.assertEqual(ResidentCommand.objects.count(), before)

    # Words

    def test_request_form_says_what_is_required_and_declares_contact_fields(self):
        ServiceRequestCatalog.objects.create(
            pk=311, digest="0" * 64, updated_at=timezone.now(),
            categories=[{"code": "roads", "name": "Roads", "department": "Works"}])
        page = self.client.get("/service-requests/")
        self.assertContains(page, "Fields marked (required) must be filled in.")
        self.assertContains(page, "Description (required):")
        self.assertContains(page, "Give an email address or a phone number.", 2)
        purposes = {f["name"]: f.get("autocomplete") for f in Fields(page).fields}
        self.assertEqual((purposes["contact_name"], purposes["email"], purposes["phone"]),
                         ("name", "email", "tel"))

    def test_code_page_says_when_the_code_runs_out(self):
        page = self.open_code_page()
        self.assertContains(page, "works for 10 minutes")
        self.assertContains(page, 'href="%s"' % RECOVER)

    # townlight/311 072af2a1, the version in installer/modules.json, gives this
    # one answer to a wrong, used or expired code, as a completed command.
    REFUSED = {"recovered": False, "detail": "Recovery code is invalid or expired."}

    def try_code(self, page, challenge):
        self.send(page, RECOVER, {
            "action": "complete", "command_id": str(uuid.uuid4()),
            "challenge_id": challenge, "code": "123456"})
        return self.client.get(self.answer(self.REFUSED))

    def test_a_refused_code_can_be_tried_again_until_the_tries_run_out(self):
        page = self.open_code_page()
        challenge = re.search(r'name="challenge_id" value="([^"]+)"', page.content.decode()).group(1)
        for left in ("4 tries", "3 tries", "2 tries", "1 try"):
            page = self.try_code(page, challenge)
            self.assertContains(page, "We could not restore access.", status_code=400)
            self.assertContains(page, "%s left" % left, status_code=400)
            self.assertContains(page, 'href="%s"' % RECOVER, status_code=400)
            self.assertNotContains(page, "123456", status_code=400)
            self.assertEqual([f["name"] for f in Fields(page).fields], ["code"])
        page = self.try_code(page, challenge)
        self.assertContains(page, "We could not restore access.", status_code=400)
        self.assertContains(page, 'href="%s"' % RECOVER, status_code=400)
        self.assertEqual(Fields(page).fields, [], "the host accepts no sixth try")

    def test_tries_for_an_old_code_do_not_count_for_a_new_one(self):
        page = self.open_code_page()
        for _ in range(2):
            challenge = re.search(
                r'name="challenge_id" value="([^"]+)"', page.content.decode()).group(1)
            self.assertContains(self.try_code(page, challenge), "4 tries left", status_code=400)
            page = self.open_code_page()

    def test_a_recovery_that_could_not_run_says_to_start_again(self):
        page = self.open_code_page()
        challenge = re.search(r'name="challenge_id" value="([^"]+)"', page.content.decode()).group(1)
        self.send(page, RECOVER, {
            "action": "complete", "command_id": str(uuid.uuid4()),
            "challenge_id": challenge, "code": "123456"})
        failed = self.client.get(self.answer({}, failed=True))
        self.assertContains(failed, "Request not completed", status_code=502)
        self.assertContains(failed, 'href="%s"' % RECOVER, status_code=502)

    def test_request_page_uses_words_for_times_and_states(self):
        page = self.open_request()
        for words in ("January 5, 2030, 5 p.m. UTC-07:00", "January 6, 2030, 9:30 a.m.", "In progress"):
            self.assertContains(page, words)
        with patch.dict(os.environ, {"TOWNLIGHT_DISPLAY_TIMEZONE": "America/Denver"}):
            self.assertContains(self.client.get(page.wsgi_request.path), "January 5, 2030, 5 p.m. MST")
