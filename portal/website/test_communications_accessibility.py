# SPDX-License-Identifier: Apache-2.0
"""Email preferences start from the saved choices; news pages declare their language."""
import os
import re
import tempfile
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.test import Client, TestCase, override_settings

from website.communications_views import ArtifactError
from website.models import ResidentCommand
from website.resident_inbox import acknowledge_command, claim_commands
from website.test_communications_publication import (
    CommunicationsPublicationTests as Published,
)
from website.test_parks_accessibility import Fields

PREFERENCES = "/communications/preferences/"
TOKEN = "Made-up_" * 5
SAVED = {"topics": ["code", "parks"], "language": "es", "active": True}


@override_settings(ALLOWED_HOSTS=["testserver"], SECURE_SSL_REDIRECT=False,
                   SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class EmailPreferencesTests(TestCase):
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

    def send(self, page, path, data):
        """Send a form the way a browser sends it from ``page``."""
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.content.decode())
        origin = "null" if page["Referrer-Policy"] == "no-referrer" else "http://testserver"
        return self.client.post(
            path, {"csrfmiddlewaretoken": token.group(1), **data}, HTTP_ORIGIN=origin)

    def claim(self):
        self.claimed, = claim_commands(self.client.session.session_key)
        return self.claimed["payload"]

    def show_choices(self, saved):
        start = self.client.get(PREFERENCES, {"token": TOKEN})
        waiting = self.send(start, PREFERENCES, {"token": TOKEN, "action": "read"})
        self.assertContains(waiting, "being processed")
        self.assertNotContains(waiting, TOKEN)
        self.assertEqual(self.claim(), {"token": TOKEN}, "reading must not change anything")
        acknowledge_command(
            self.client.session.session_key, self.claimed["id"], self.claimed["lease_id"],
            self.claimed["payload_sha256"], saved)
        return self.client.get("/communications/subscription-command/%s/" % self.claimed["id"])

    def test_opening_the_link_sends_nothing_and_shows_no_made_up_choices(self):
        page = self.client.get(PREFERENCES, {"token": TOKEN})
        self.assertEqual(page.status_code, 200)
        self.assertFalse(ResidentCommand.objects.exists())
        self.assertEqual(Fields(page).fields, [])

    def test_the_form_starts_with_the_saved_choices(self):
        page = self.show_choices(SAVED)
        fields = Fields(page).fields
        self.assertEqual(
            [f["value"] for f in fields if f["name"] == "topic" and "checked" in f],
            ["code", "parks"])
        self.assertIn("checked", next(f for f in fields if f["name"] == "active"))
        self.assertContains(page, '<option value="es" selected>')
        self.assertContains(page, "<legend>Topics", 1)

    def test_saving_without_a_change_keeps_every_choice(self):
        page = self.show_choices(SAVED)
        sent = self.send(page, PREFERENCES, {
            "token": TOKEN, "action": "save", "topic": ["code", "parks"],
            "language": "es", "active": "on"})
        self.assertNotContains(sent, TOKEN)
        self.assertEqual(self.claim(), {"token": TOKEN, **SAVED})

    def test_a_stopped_subscription_shows_as_stopped(self):
        page = self.show_choices({**SAVED, "active": False})
        active = next(f for f in Fields(page).fields if f["name"] == "active")
        self.assertNotIn("checked", active)

    def test_a_language_that_the_page_does_not_offer_is_kept(self):
        page = self.show_choices({**SAVED, "language": "fr"})
        self.assertContains(page, "Keep my current language")
        self.send(page, PREFERENCES, {
            "token": TOKEN, "action": "save", "topic": ["code"], "language": "", "active": "on"})
        self.assertNotIn("language", self.claim())

    def test_all_emails_can_be_stopped_in_one_step(self):
        start = self.client.get(PREFERENCES, {"token": TOKEN})
        self.assertContains(start, "unsubscribe")
        self.send(start, PREFERENCES, {"token": TOKEN, "action": "stop"})
        self.assertEqual(self.claim(), {"token": TOKEN, "active": False})

    def test_the_choices_open_only_in_the_browser_that_asked(self):
        self.assertContains(self.show_choices(SAVED), TOKEN)
        other = Client().get("/communications/subscription-command/%s/" % self.claimed["id"])
        self.assertNotContains(other, TOKEN, status_code=other.status_code)
        self.assertNotIn(TOKEN, str(dict(self.client.session)))

    def status(self, command):
        return self.client.get("/communications/subscription-command/%s/" % command)

    def seen(self, page):
        """The hidden value that says which saved choices a page showed."""
        found = re.search(r'name="seen" value="([^"]+)"', page.content.decode())
        return found.group(1) if found else ""

    def test_old_choices_are_not_shown_again_after_a_save_or_a_stop(self):
        for action, data in (("stop", {}), ("save", {
                "topic": ["notice"], "language": "es", "active": "on"})):
            with self.subTest(action=action):
                page = self.show_choices(SAVED)
                read = self.claimed["id"]
                self.send(page, PREFERENCES, {
                    "token": TOKEN, "action": action, "seen": self.seen(page), **data})
                self.claim()
                old = self.status(read)
                self.assertNotContains(old, "These are your saved choices")
                self.assertEqual([f for f in Fields(old).fields], [])
                self.assertContains(old, "Your request was completed.")
                self.assertNotContains(old, TOKEN)
                # The button reads the choices again without the emailed link.
                again = re.search(r'name="again" value="([^"]+)"', old.content.decode())
                self.assertIsNotNone(again)
                self.assertContains(old, "Show my choices again")
                self.send(old, PREFERENCES, {"action": "read", "again": again.group(1)})
                self.assertEqual(self.claim(), {"token": TOKEN})

    def test_a_save_from_an_old_page_changes_nothing_and_says_so(self):
        first = self.show_choices(SAVED)
        second = self.show_choices(SAVED)
        self.send(second, PREFERENCES, {
            "token": TOKEN, "action": "stop", "seen": self.seen(second)})
        self.claim()
        before = ResidentCommand.objects.count()
        for topics in (["code", "parks"], []):
            late = self.send(first, PREFERENCES, {
                "token": TOKEN, "action": "save", "topic": topics, "language": "es",
                "active": "on", "seen": self.seen(first)})
            self.assertEqual(late.status_code, 409)
            self.assertContains(late, "Nothing was saved from this page", status_code=409)
            self.assertContains(late, "Show my choices again", status_code=409)
        self.assertEqual(ResidentCommand.objects.count(), before)

    def test_a_save_from_a_page_that_is_no_longer_known_changes_nothing(self):
        page = self.show_choices(SAVED)
        for value in ("00000000-0000-4000-8000-000000000000", "other"):
            late = self.send(page, PREFERENCES, {
                "token": TOKEN, "action": "save", "topic": ["code"], "language": "es",
                "active": "on", "seen": value})
            self.assertEqual(late.status_code, 409)
        self.assertEqual(ResidentCommand.objects.count(), 1)

    def test_a_change_leaves_the_choices_of_another_link_alone(self):
        page = self.show_choices(SAVED)
        read = self.claimed["id"]
        self.send(page, PREFERENCES, {"token": "Other-up_" * 5, "action": "stop"})
        self.assertContains(self.status(read), "These are your saved choices")

    def test_a_new_read_after_a_change_shows_the_new_choices(self):
        page = self.show_choices(SAVED)
        self.send(page, PREFERENCES, {"token": TOKEN, "action": "stop", "seen": self.seen(page)})
        self.claim()
        page = self.show_choices({**SAVED, "active": False})
        self.assertContains(page, "These are your saved choices")

    def test_topics_are_required_with_the_error_on_the_group(self):
        page = self.show_choices(SAVED)
        refused = self.send(page, PREFERENCES, {
            "token": TOKEN, "action": "save", "language": "es", "active": "on"})
        self.assertContains(refused, "Choose at least one topic.", status_code=400)
        self.assertRegex(refused.content.decode(), r'<fieldset[^>]*aria-describedby="[^"]*error')

    def test_subscribe_form_groups_topics_and_declares_the_email(self):
        page = self.client.get("/communications/subscribe/")
        self.assertRegex(page.content.decode(), r"<fieldset[^>]*>\s*<legend[^>]*>Topics")
        email = next(f for f in Fields(page).fields if f["name"] == "email")
        self.assertEqual(email.get("autocomplete"), "email")
        self.assertContains(page, "Email (required)")
        refused = self.send(page, "/communications/subscribe/", {"email": "", "language": "en"})
        self.assertRegex(refused.content.decode(), r'<fieldset[^>]*aria-describedby="[^"]*error')


class NewsPagesTests(Published):
    """Reuse the publishing helpers only; the inherited tests run in their own class."""
    def setUp(self):
        super().setUp()
        self.language = "es"

    def publish(self):
        article = self.draft(title="Presupuesto aprobado", body="El consejo aprobo.")
        artifact = self.approved_artifact(article, "Checked public sources.")
        answer = self.post(
            self.bundle(article["id"], article["revision"]["title"], artifact), article["id"], 1)
        self.assertEqual(answer.status_code, 200)
        return "/communications/%s/" % article["id"]

    def test_title_and_text_declare_their_language(self):
        path = self.publish()
        page = self.client.get(path)
        self.assertContains(page, '<h1 lang="es">')
        self.assertContains(page, '<div class="article-body" lang="es">')
        self.assertContains(page, "Language: Spanish")
        listing = self.client.get("/communications/")
        self.assertContains(listing, 'href="%s" lang="es"' % path)
        self.assertContains(listing, "Spanish")

    def test_an_unreadable_publication_is_a_page_with_a_way_back(self):
        path = self.publish()
        with patch("website.communications_views._load", side_effect=ArtifactError):
            page = self.client.get(path)
        self.assertEqual(page.status_code, 503)
        self.assertContains(page, "temporarily unavailable", status_code=503)
        self.assertContains(page, 'href="/communications/"', status_code=503)
        self.assertContains(page, "<h1>", 1, status_code=503)


for _name in [n for n in dir(Published) if n.startswith("test_")]:
    setattr(NewsPagesTests, _name, None)
del Published
