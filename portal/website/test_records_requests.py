# SPDX-License-Identifier: Apache-2.0
"""Records requests on the website: sending, the private page, and who may see what."""
import base64
import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from importlib import import_module
from pathlib import Path
from unittest.mock import MagicMock, patch

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from website import records_session, records_store
from website.models import (
    RecordsFileJob,
    RecordsIntakeState,
    RecordsLink,
    ResidentCommand,
)
from website.records_state import digest_of
from website.resident_inbox import ResidentInboxTooLarge, enqueue
from website.test_parks_accessibility import Fields

PUBLISHER = "Z" * 43
START = "/records-requests/"
CONTACT = "Clerk's office, 555-0100, clerk@juniper.example"
NOT_OPEN = "This link does not open a request."
TEXT = "All permits for 12 Alder Street from 2026"
HOSTS = override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"], SECURE_SSL_REDIRECT=False,
    SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


class FakeCity:
    """A made-up city computer that speaks the contract over the private routes."""

    def __init__(self):
        self.http = Client()
        self.requests = {}  # token hash: facts
        self.receipts = {}
        self.files = {}  # release id: bytes
        self.last_claim = None
        self.seen = []
        self.next_number = 412

    def post(self, path, body):
        return self.http.post(
            "/townlight/v1/resident/" + path, json.dumps(body), content_type="application/json",
            HTTP_AUTHORIZATION="Bearer " + PUBLISHER, HTTP_HOST="localhost",
            REMOTE_ADDR="127.0.0.1")

    def state(self, is_on=True, contact=CONTACT, closed=()):
        closed = list(closed)
        return self.post("records-state/", {
            "open": is_on, "contact": contact, "closed_links": closed,
            "sha256": digest_of(is_on, contact, closed)})

    def claim(self):
        response = self.post("claim/", {})
        assert response.status_code == 200, response.content
        self.last_claim = response.json()
        self.seen += self.last_claim["commands"]
        return self.last_claim["commands"]

    def ack(self, item, result, failed=False):
        return self.post("ack/", {
            "id": item["id"], "lease_id": item["lease_id"],
            "owner_session_digest64": item["owner_session_digest64"],
            "payload_sha256": item["payload_sha256"], "result": result, "failed": failed})

    def work(self):
        """One round: claim, do and acknowledge. Returns the operations."""
        done = []
        for item in self.claim():
            result, failed = self.do(item)
            response = self.ack(item, result, failed)
            assert response.status_code == 200, response.content
            done.append(item["operation"])
        return done

    def do(self, item):
        payload = item["payload"]
        owner = sha(payload["token"])
        if self.receipts.get(item["id"], {}).get("sha256", item["payload_sha256"]) != (
                item["payload_sha256"]):
            return {"code": "invalid"}, True
        if item["operation"] == "records_create":
            if item["id"] not in self.receipts:
                facts = {
                    "number": "REQ-%04d" % self.next_number, "status": "received",
                    "received_at": payload["received_at"], "due": "2099-01-05",
                    "due_checked": True, "closed_at": None, "messages": [], "can_reply": True,
                    "answer": None, "files": [], "taken_back": []}
                self.next_number += 1
                self.requests[owner] = facts
                self.receipts[item["id"]] = {"sha256": item["payload_sha256"], "result": {
                    name: facts[name]
                    for name in ("number", "status", "received_at", "due", "due_checked")}}
            return self.receipts[item["id"]]["result"], False
        facts = self.requests.get(owner)
        if facts is None:
            return {"code": "not-found"}, True
        if item["operation"] == "records_reply":
            if not facts["can_reply"]:
                return {"code": "closed"}, True
            facts["messages"].append(
                {"from": "you", "at": timezone.now().isoformat(), "text": payload["text"]})
        if item["operation"] == "records_file_part":
            return self.part(facts, payload)
        return facts, False

    def part(self, facts, payload):
        listed = next((f for f in facts["files"] if f["id"] == payload["release_id"]), None)
        if listed is None:
            return {"code": "gone"}, True
        content = self.files[listed["id"]]
        size = records_store.PART_BYTES
        piece = content[(payload["part"] - 1) * size:payload["part"] * size]
        return {
            "release_id": listed["id"], "part": payload["part"],
            "parts": max(1, -(-len(content) // size)), "part_sha256": sha(piece),
            "sha256": listed["sha256"], "size": listed["size"], "name": listed["name"],
            "content": base64.b64encode(piece).decode()}, False

    def release(self, token, name, content, days=30):
        release_id = str(uuid.uuid4())
        self.files[release_id] = content
        self.requests[sha(token)]["files"].append({
            "id": release_id, "name": name, "size": len(content), "sha256": sha(content),
            "until": (timezone.now() + timedelta(days=days)).isoformat()})
        self.requests[sha(token)].update(status="ready", can_reply=False)
        return release_id


class Person:
    """A browser that sends forms the way a browser does, without JavaScript."""

    def __init__(self):
        self.http = Client(enforce_csrf_checks=True)
        self.page = None

    def get(self, path):
        self.page = self.http.get(path)
        return self.page

    def send(self, path, data=None, page=None):
        page = page or self.page
        secret = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.content.decode())
        origin = "null" if page["Referrer-Policy"] == "no-referrer" else "http://testserver"
        self.page = self.http.post(
            path, {"csrfmiddlewaretoken": secret.group(1), **(data or {})}, HTTP_ORIGIN=origin)
        return self.page

    def follow(self):
        assert self.page.status_code == 303, (self.page.status_code, self.page.content[:300])
        return self.get(self.page["Location"].split("#")[0])

    def ask(self, text=TEXT, **extra):
        """Send one request; returns the address of the private page and the token."""
        form = self.get(START)
        self.send(START, {"command_id": hidden(form), "text": text, **extra})
        path = self.page["Location"]
        self.follow()
        return path, token_on(self.page)

    def open(self, token):
        self.get(START + "private/%s/" % token)
        path = self.page["Location"]
        self.follow()
        return path


def hidden(page, name="command_id"):
    return re.search(r'name="%s" value="([^"]+)"' % name, page.content.decode()).group(1)


def token_on(page):
    return re.search(r"/records-requests/private/([A-Za-z0-9_-]{43})/", page.content.decode()).group(1)


def words(page):
    """The visible text, on one line."""
    body = page.content.decode()
    body = re.sub(r"(?s)<(script|style).*?</\1>", " ", body[body.index("<main"):body.index("</main>")])
    body = re.sub(r"<[^>]+>", " ", body).replace("&#x27;", "'").replace("&quot;", '"')
    return re.sub(r"\s+", " ", body)


def prepare(case):
    directory = tempfile.TemporaryDirectory()
    case.addCleanup(directory.cleanup)
    case.key_file = Path(directory.name) / "resident.key"
    case.key_file.write_bytes(Fernet.generate_key())
    digest = Path(directory.name) / "publisher.sha256"
    digest.write_text(sha(PUBLISHER), encoding="ascii")
    environment = patch.dict(os.environ, {
        "TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE": str(case.key_file),
        "TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE": str(digest),
        "TOWNLIGHT_DISPLAY_TIMEZONE": "America/Denver"})
    environment.start()
    case.addCleanup(environment.stop)
    case.city = FakeCity()
    case.person = Person()


@contextmanager
def later(**difference):
    """Move the clock of this server forward."""
    moment = timezone.now() + timedelta(**difference)
    with patch("django.utils.timezone.now", lambda: moment):
        yield moment


@HOSTS
class RecordsCase(TestCase):
    def setUp(self):
        prepare(self)
        self.assertEqual(self.city.state().status_code, 200)

    def assertWords(self, page, *expected):
        said = words(page)
        for part in expected:
            self.assertIn(part, said)

    def assertNotWords(self, page, *unexpected):
        said = words(page)
        for part in unexpected:
            self.assertNotIn(part, said)


class SendingTests(RecordsCase):
    def test_the_form_has_the_words_and_labels(self):
        page = self.person.get(START)
        self.assertEqual(page.status_code, 200)
        self.assertWords(
            page, "Public records requests", "What records do you want?",
            "Say what, from when, and about whom or what. One request is enough.",
            "Your name", "Email or phone", "So that the town can reach you about this request.",
            "Send request",
            "Your request and your name are not shown on this website. The town may have to release "
            "them under the state's records law.",
            "Already asked?", "Open your private link, or paste the private code here.",
            "Open my request")
        for untrue in ("10 ", "confirmation email", "Recently released", "CAPTCHA", "human"):
            self.assertNotWords(page, untrue)
        self.assertEqual(page["Referrer-Policy"], "origin")
        self.assertEqual(page["Cache-Control"], "no-store")
        found = Fields(page)
        for field in found.fields:
            if field.get("type") != "hidden":
                self.assertIn(field["id"], found.ids)
                for target in field.get("aria-describedby", "").split():
                    self.assertIn(target, found.ids)

    def test_a_link_at_once_with_the_city_computer_off(self):
        path, token = self.person.ask(name="Ari Example", contact="ari@example.org")
        page = self.person.page
        self.assertEqual(page.status_code, 200)
        self.assertWords(
            page, "We have your request",
            "Save this private link.", "Anyone with this link can open your request and your files.",
            "Your request number will show here when the town's computer has picked up your request. "
            "The time above is the time that counts as received by this website.",
            "Request number: not given yet",
            "Sent. Waiting for the town's computer to pick it up.",
            "The town has not set a date yet.", "Look again",
            "http://testserver/records-requests/private/%s/" % token)
        self.assertRegex(words(page), r"Received \w+day, \w+ \d+, 20\d\d, \d+:\d\d [AP]M\.")
        self.assertNotIn(token, path)
        self.assertEqual(len(token), 43)
        # Nothing asks the city's computer about a request that it does not have yet.
        self.assertEqual(
            list(ResidentCommand.objects.values_list("operation", flat=True)), ["records_create"])

    def test_the_command_is_what_the_contract_says(self):
        self.person.ask(text="Line one\r\nLine two\x07", name="Ari", contact="555-0101",
                        received_at="1999-01-01T00:00:00Z")
        item, = self.city.claim()
        self.assertEqual(item["operation"], "records_create")
        self.assertEqual(set(item["payload"]), {"text", "name", "contact", "received_at", "token"})
        self.assertEqual(item["payload"]["text"], "Line one\nLine two")
        moment = datetime.fromisoformat(item["payload"]["received_at"])
        self.assertLess(abs(timezone.now() - moment), timedelta(minutes=1))
        self.assertEqual(item["owner_session_digest64"], sha(item["payload"]["token"]))
        self.assertEqual(len(base64.urlsafe_b64decode(item["payload"]["token"] + "=")), 32)

    def test_after_pickup_the_number_and_the_date_show(self):
        path, _ = self.person.ask()
        self.assertEqual(self.city.work(), ["records_create"])
        self.assertWords(
            self.person.get(path), "Request REQ-0412", "The town has your request.",
            "The town expects to answer by Monday, January 5, 2099.")
        self.assertNotWords(self.person.page, "We have your request", "not given yet",
                            "has not checked it yet")

    def test_the_same_form_twice_is_one_request_with_one_link(self):
        form = self.person.get(START)
        data = {"command_id": hidden(form), "text": TEXT}
        first = self.person.send(START, data, form)["Location"]
        second = self.person.send(START, data, form)["Location"]
        self.assertEqual(first, second)
        self.assertEqual(ResidentCommand.objects.count(), 1)
        # Another text from the same old form is another request, not a lost one.
        third = self.person.send(START, {**data, "text": "Something else"}, form)["Location"]
        self.assertNotEqual(first, third)
        self.assertEqual(ResidentCommand.objects.count(), 2)

    def test_another_browser_cannot_ask_for_a_link_with_the_form_id(self):
        form = self.person.get(START)
        data = {"command_id": hidden(form), "text": TEXT}
        self.person.send(START, data, form)
        self.person.follow()
        token = token_on(self.person.page)
        other = Person()
        other.get(START)
        other.send(START, data)
        other.follow()
        self.assertNotEqual(token_on(other.page), token)

    def test_an_agent_without_the_hidden_id_can_send(self):
        self.person.get(START)
        first = self.person.send(START, {"text": TEXT})
        self.assertEqual(first.status_code, 303)
        self.person.get(START)
        self.assertEqual(self.person.send(START, {"text": TEXT})["Location"], first["Location"])
        self.assertEqual(ResidentCommand.objects.count(), 1)

    def test_the_same_text_again_after_the_copy_is_gone_is_a_new_request(self):
        form = self.person.get(START)
        for data in ({"text": "No form id"}, {"text": "Old tab", "command_id": hidden(form)}):
            with self.subTest(data=data):
                self.person.get(START)
                first = self.person.send(START, data)["Location"]
                self.city.work()
                for days in (12, 24, 31):  # the city's computer remembers for 90 days
                    with later(days=days):
                        self.city.state()
                        self.person.http.cookies["sessionid"]["expires"] = ""
                        Session.objects.update(expire_date=timezone.now() + timedelta(days=14))
                        self.person.get(first)
                        self.city.work()
                with later(days=32):
                    self.city.state()
                    Session.objects.update(expire_date=timezone.now() + timedelta(days=14))
                    self.person.get(START)
                    self.person.send(START, data)
                    self.assertNotEqual(self.person.page["Location"], first)
                    self.person.follow()
                    self.assertWords(self.person.page, "We have your request")
                    self.assertEqual(self.city.work(), ["records_create"])
                    self.assertWords(
                        self.person.get(self.person.page.context["here"]), "Request REQ-")
        self.assertEqual(len(self.city.requests), 4)

    def test_after_a_key_change_the_same_form_is_saved(self):
        form = self.person.get(START)
        data = {"command_id": hidden(form), "text": TEXT}
        self.person.send(START, data, form)
        self.key_file.write_bytes(Fernet.generate_key())
        self.person.send(START, data, form)
        self.person.follow()
        self.assertWords(self.person.page, "We have your request")
        token = token_on(self.person.page)
        self.city.work()
        self.assertEqual(list(self.city.requests), [sha(token)])

    def test_a_sure_refusal_says_so(self):
        form = self.person.get(START)
        data = {"command_id": hidden(form), "text": TEXT}
        self.city.state(is_on=False)
        with patch("website.records_store.request_was_saved", side_effect=RuntimeError):
            page = self.person.send(START, data, form)
            self.assertWords(page, "We did NOT get your request.", TEXT)
            with patch("website.records_store.create_request", side_effect=ResidentInboxTooLarge):
                page = self.person.send(START, data, form)
            self.assertEqual(page.status_code, 413)
            self.assertWords(page, "We did NOT get your request.", "too long")
        self.city.state()
        self.person.send(START, data, form)
        self.city.work()
        ResidentCommand.objects.all().delete()  # the copy is past its time
        self.city.state(is_on=False)
        self.assertWords(self.person.send(START, data, form), "We did NOT get your request.")

    def test_a_refusal_is_not_sure_when_the_first_one_cannot_be_read(self):
        form = self.person.get(START)
        data = {"command_id": hidden(form), "text": TEXT}
        self.person.send(START, data, form)
        self.key_file.write_bytes(Fernet.generate_key())
        self.city.state(is_on=False)
        page = self.person.send(START, data, form)
        self.assertWords(page, "We do not know if we got your request.", TEXT)
        self.assertNotWords(page, "We did NOT")

    def test_when_it_is_not_known_the_contact_is_there(self):
        self.person.get(START)
        with patch("website.records_store.request_was_saved", side_effect=RuntimeError), \
                patch("website.records_store.create_request", side_effect=RuntimeError):
            page = self.person.send(START, {"text": TEXT})
        self.assertWords(page, "If you see this again, contact the town: " + CONTACT)

    def test_a_refused_form_keeps_the_text_and_ties_the_error_to_the_box(self):
        form = self.person.get(START)
        page = self.person.send(START, {"command_id": hidden(form), "text": "  ", "name": "Ari"})
        self.assertEqual(page.status_code, 400)
        field = next(f for f in Fields(page).fields if f["name"] == "text")
        self.assertEqual(field["aria-invalid"], "true")
        for target in field["aria-describedby"].split():
            self.assertIn(target, Fields(page).ids)
        self.assertWords(page, "We did NOT get your request.", "Write which records you want.")
        self.assertContains(page, 'value="Ari"', status_code=400)
        self.assertFalse(ResidentCommand.objects.exists())

    def test_the_length_is_counted_as_the_person_sees_it(self):
        form = self.person.get(START)
        self.assertNotContains(form, "maxlength=\"20000\"")
        exact = "é\r\n" * 9_999 + "ab"  # 20,000 characters, one for each line end
        long = exact + "c"
        page = self.person.send(START, {"command_id": hidden(form), "text": long})
        self.assertEqual(page.status_code, 413)
        self.assertWords(page, "We did NOT get your request.", "up to 20,000 characters",
                         "You used 20,001.")
        self.assertIn("é\r\n" * 9_999 + "abc", page.content.decode())
        self.assertEqual(self.person.send(
            START, {"command_id": hidden(form), "text": exact}).status_code, 303)
        for heavy in ("😀" * 20_000, '"' * 20_000, "\\\n" * 9_999 + "x"):
            self.person.get(START)
            self.assertEqual(self.person.send(START, {
                "text": heavy.strip(), "name": "😀" * 200, "contact": "😀" * 500}).status_code, 303)

    def test_turned_off_refuses_new_requests_and_opens_old_ones(self):
        path, _ = self.person.ask()
        self.city.work()
        form = self.person.get(START)
        self.city.state(is_on=False)
        page = self.person.send(START, {"command_id": hidden(form), "text": "Late one"})
        self.assertEqual(page.status_code, 503)
        self.assertWords(page, "We did NOT get your request.", "does not take new records requests",
                         "Your text is still in the box below.", CONTACT)
        self.assertContains(page, "Late one", status_code=503)
        self.assertEqual(ResidentCommand.objects.filter(operation="records_create").count(), 1)
        closed = self.person.get(START)
        self.assertWords(closed, "does not take new records requests", CONTACT, "Open my request")
        self.assertNotWords(closed, "Send request")
        self.assertWords(self.person.get(path), "Request REQ-0412")

    def test_closed_after_14_days_without_contact(self):
        with later(days=13, hours=23):
            self.assertWords(self.person.get(START), "Send request")
        with later(days=14, minutes=1):
            self.assertNotWords(self.person.get(START), "Send request")

    def test_a_claim_is_contact_too(self):
        self.person.ask()
        with later(days=15):
            # The city's computer may send its state only when it changes.
            self.assertEqual(self.city.work(), ["records_create"])
            self.assertWords(self.person.get(START), "Send request")
        RecordsIntakeState.objects.all().delete()
        self.city.claim()
        self.assertFalse(RecordsIntakeState.objects.exists())

    def test_before_the_first_contact_nothing_is_taken_or_asked(self):
        RecordsIntakeState.objects.all().delete()
        self.assertNotWords(self.person.get(START), "Send request")
        self.person.open("A" * 43)
        self.assertFalse(ResidentCommand.objects.exists())

    def test_request_2001_is_refused_and_keeps_its_text(self):
        now = timezone.now()
        ResidentCommand.objects.bulk_create([ResidentCommand(
            owner_session_digest64=sha(str(n)), operation="records_create", encrypted_payload="x",
            payload_sha256="0" * 64) for n in range(1999)])
        self.person.ask()
        self.assertEqual(self.person.page.status_code, 200)
        form = self.person.get(START)
        page = self.person.send(START, {"command_id": hidden(form), "text": "Number 2001"})
        self.assertEqual(page.status_code, 503)
        self.assertWords(
            page, "We did NOT get your request. Too many requests came in at the same time. "
            "Your text is still in the box below. Try again later, or send it to: " + CONTACT)
        self.assertContains(page, "Number 2001", status_code=503)
        self.assertEqual(ResidentCommand.objects.count(), 2000)
        # The refused one left nothing in the session either, and can be sent later.
        ResidentCommand.objects.filter(created_at__gte=now, encrypted_payload="x").delete()
        self.person.send(START, {"command_id": hidden(form), "text": "Number 2001"})
        self.person.follow()
        self.assertWords(self.person.page, "We have your request")

    def test_too_many_from_one_browser(self):
        with patch.dict(os.environ, {"TOWNLIGHT_PORTAL_RESIDENT_COMMANDS_PER_HOUR": "10"}):
            for number in range(10):
                self.person.ask("Request %d" % number)
            self.person.get(START)
            page = self.person.send(START, {"text": "Number 11"})
            self.assertEqual(page.status_code, 429)
            self.assertWords(page, "We did NOT get your request. Too many requests came from this browser")
            self.assertContains(page, "Number 11", status_code=429)
            Person().ask()
            with later(minutes=61):
                self.city.state()
                self.person.get(START)
                self.assertEqual(self.person.send(START, {"text": "Next"}).status_code, 303)
        self.assertEqual(ResidentCommand.objects.count(), 12)

    def test_did_not_get_is_said_only_when_it_is_true(self):
        form = self.person.get(START)
        data = {"command_id": hidden(form), "text": TEXT}
        with patch("website.records_store.RecordsLink.objects.create", side_effect=RuntimeError):
            page = self.person.send(START, data)
        self.assertEqual(page.status_code, 503)
        self.assertWords(page, "We did NOT get your request.")
        self.assertFalse(ResidentCommand.objects.exists())
        with patch("website.records_store.request_was_saved", side_effect=RuntimeError), \
                patch("website.records_store.create_request", side_effect=RuntimeError):
            page = self.person.send(START, data)
        self.assertNotWords(page, "did NOT get")
        self.assertWords(page, "We do not know if we got your request.", "counts only once")
        self.assertContains(page, TEXT, status_code=503)

    def test_without_the_key_file(self):
        path, _ = self.person.ask()
        form = self.person.get(START)
        self.key_file.unlink()
        page = self.person.send(START, {"command_id": hidden(form), "text": "Keep me"})
        self.assertEqual(page.status_code, 503)
        self.assertWords(page, "We did NOT get your request.")
        self.assertContains(page, "Keep me", status_code=503)
        for address in (START, path):
            page = self.person.get(address)
            self.assertEqual(page.status_code, 503)
            self.assertWords(page, CONTACT)
        self.assertEqual(self.person.get(START + "private/%s/" % ("A" * 43)).status_code, 303)

    def test_a_request_that_the_city_computer_refuses(self):
        path, _ = self.person.ask()
        item, = self.city.claim()
        self.city.ack(item, {"status": 422, "detail": "Invalid resident command"}, failed=True)
        page = self.person.get(path)
        self.assertWords(page, "Your request did not get through",
                         "The town's computer did not take your request.", CONTACT)
        self.assertNotWords(page, "We have your request", "Invalid resident command")


class PrivatePageTests(RecordsCase):
    def setUp(self):
        super().setUp()
        self.path, self.token = self.person.ask()
        self.city.work()
        self.facts = self.city.requests[sha(self.token)]

    def look(self, person=None, path=None):
        """Open the page, let the city's computer answer, and look again."""
        person, path = person or self.person, path or self.path
        with later(minutes=1):
            person.get(path)
            self.city.work()
            return person.get(path)

    def test_status_words(self):
        for status, said in (
            ("received", "The town has your request."),
            ("question", "The town has a question for you. See Messages."),
            ("searching", "The town is looking for the records."),
            ("checking", "The town is checking the records and the answer."),
            ("finished", "The town has finished its answer. If you did not get it, contact the town."),
            ("ready", "Your answer is ready."),
        ):
            with self.subTest(status=status):
                ResidentCommand.objects.filter(operation="records_read").delete()
                self.facts["status"] = status
                self.assertWords(self.look(), said)
                if status in ("finished", "ready"):
                    self.assertNotWords(self.person.page, "expects to answer")

    def test_date_lines(self):
        for due, checked, said in (
            ("2099-01-05", False, "The town expects to answer by Monday, January 5, 2099. The computer "
             "counted this date. A person has not checked it yet."),
            (None, True, "The town has not set a date yet."),
            ("2020-01-05", True, "The date was Sunday, January 5, 2020. It has passed. "
             "You can contact the town: " + CONTACT),
        ):
            with self.subTest(due=due):
                ResidentCommand.objects.filter(operation="records_read").delete()
                self.facts.update(due=due, due_checked=checked)
                self.assertWords(self.look(), said)

    def test_question_and_answer(self):
        self.facts.update(status="question", messages=[
            {"from": "town", "at": "2026-12-25T10:05:00-07:00", "text": "Which year? <b>&</b>"}])
        page = self.look()
        self.assertContains(page, "Which year? &lt;b&gt;&amp;&lt;/b&gt;")
        self.assertWords(page, "The town , Friday, December 25, 2026, 10:05 AM", "Your answer")
        data = {"command_id": hidden(page), "text": "The year 2026"}
        for _ in range(2):  # a double click
            self.assertEqual(self.person.send(self.path + "answer/", data, page).status_code, 303)
        self.assertEqual(ResidentCommand.objects.filter(operation="records_reply").count(), 1)
        self.assertWords(self.person.get(self.path), "1 answer from you is saved here.")
        with later(minutes=2):
            self.assertIn("records_reply", self.city.work())
            page = self.person.get(self.path)
        self.assertWords(page, "You ,", "The year 2026")
        self.assertNotWords(page, "saved here")
        self.assertEqual(len(self.facts["messages"]), 2)

    def question(self, text, minute):
        self.facts["messages"].append(
            {"from": "town", "at": "2026-12-25T10:%02d:00-07:00" % minute, "text": text})
        ResidentCommand.objects.filter(operation="records_read").delete()
        ResidentCommand.objects.filter(operation="records_reply").update(
            updated_at=timezone.now() - timedelta(minutes=5))
        return self.look()

    def test_the_same_answer_to_a_second_question_is_not_lost(self):
        url = self.path + "answer/"
        for minute, question in ((5, "From 2026?"), (6, "Also the plans?")):
            page = self.question(question, minute)
            with later(minutes=1):
                for _ in range(2):  # a double press, from a program that sends no form id
                    self.assertEqual(
                        self.person.send(url, {"text": "Yes"}, page).status_code, 303)
                self.city.work()
        self.assertEqual(
            [item["text"] for item in self.facts["messages"]],
            ["From 2026?", "Yes", "Also the plans?", "Yes"])

    def test_only_the_newest_message_list_is_kept(self):
        self.look()
        for number in range(5):
            with later(minutes=2, seconds=number):
                page = self.person.get(self.path)
                self.person.send(self.path + "answer/", {"text": "Answer %d" % number}, page)
                self.city.work()
        with later(minutes=3):
            self.assertWords(self.person.get(self.path), "Answer 0", "Answer 4")
        full = ResidentCommand.objects.filter(
            operation__in=("records_read", "records_reply")).exclude(encrypted_result="")
        self.assertEqual(full.count(), 1)

    def test_a_page_decrypts_one_message_list(self):
        self.look()
        row = ResidentCommand.objects.get(operation="records_read")
        ResidentCommand.objects.bulk_create([ResidentCommand(
            owner_session_digest64=row.owner_session_digest64, operation="records_reply",
            encrypted_payload="", encrypted_result=row.encrypted_result, payload_sha256="0" * 64,
            state="completed") for _ in range(30)])
        real = records_store._decrypt
        with patch("website.records_store._decrypt", side_effect=real) as decrypt, \
                CaptureQueriesContext(connection) as queries:
            records_store.look(self.token)
        self.assertLessEqual(decrypt.call_count, 3)
        read = self.reads_a_result(queries)
        self.assertEqual(len(read), 1)
        self.assertIn("LIMIT 1", read[0])
        with later(minutes=3), CaptureQueriesContext(connection) as queries:
            self.assertEqual(records_store.ask(self.token), "asked")
        self.assertEqual(self.reads_a_result(queries), [])

    def reads_a_result(self, queries):
        return [query["sql"] for query in queries.captured_queries
                if query["sql"].startswith("SELECT")
                and '"encrypted_result"' in query["sql"].split(" FROM ")[0]]

    def test_a_result_that_is_replaced_while_the_page_reads_it(self):
        self.look()
        first = ResidentCommand.objects.get(operation="records_read")
        real = records_store._results
        calls = []

        def results(owner, now):
            calls.append(1)
            rows = real(owner, now)
            if len(calls) > 1:
                return rows
            names = rows.values_list("pk", flat=True)
            listed = list(names)
            # Now the city's computer brings a newer one, and the listed one goes.
            ResidentCommand.objects.create(
                owner_session_digest64=first.owner_session_digest64, operation="records_read",
                encrypted_payload="", encrypted_result=first.encrypted_result,
                payload_sha256="0" * 64, state="completed")
            first.delete()
            stale = MagicMock()
            stale.values_list.return_value = listed
            stale.filter.side_effect = rows.filter
            return stale

        with patch("website.records_store._results", side_effect=results):
            self.assertEqual(records_store.look(self.token)["state"], "fresh")

    def test_a_failure_that_goes_while_it_is_read(self):
        self.look()
        ResidentCommand.objects.filter(operation="records_read").update(
            state="failed", updated_at=timezone.now() - timedelta(minutes=2))
        row = ResidentCommand.objects.defer("encrypted_result").get(operation="records_read")
        ResidentCommand.objects.filter(pk=row.pk).delete()
        self.assertIsNone(records_store._failure_code(row))

    def test_not_too_many_answers(self):
        page = self.look()
        url = self.path + "answer/"
        with later(minutes=2):
            for number in range(20):
                self.assertEqual(
                    self.person.send(url, {"text": "Number %d" % number}, page).status_code, 303)
                self.city.work()
            page = self.person.send(url, {"text": "One more"}, page)
            self.assertEqual(page.status_code, 429)
            self.assertWords(page, "We did NOT get your answer.", "in one hour")
            self.assertContains(page, "One more", status_code=429)
        with later(minutes=65):
            self.city.state()
            self.person.get(self.path)
            self.city.work()
            page = self.person.get(self.path)
            self.assertEqual(self.person.send(url, {"text": "Later"}, page).status_code, 303)
            self.city.work()
        self.facts["messages"] = [
            {"from": "you", "at": "2026-12-25T10:05:00-07:00", "text": "x"}] * 200
        with later(minutes=70):
            self.person.get(self.path)
            self.city.work()
            self.assertEqual(self.person.send(url, {"text": "201"}, page).status_code, 409)

    def test_a_result_that_is_too_large_or_broken_never_holds_up_the_line(self):
        page = self.look()
        huge = {**self.facts, "messages": [
            {"from": "town", "at": "2026-12-25T10:05:00-07:00", "text": "é" * 90_000}] * 90}
        for result in (huge, {"n": float("nan")}, {**self.facts, "number": "\ud800"}, None, [], 7):
            with later(minutes=2):
                ResidentCommand.objects.exclude(operation="records_create").delete()
                self.person.get(self.path)
                self.person.send(self.path + "answer/", {"text": "Mine"}, page)
                for item in self.city.claim():
                    self.assertEqual(self.city.ack(item, result).status_code, 200)
                self.assertEqual(set(ResidentCommand.objects.exclude(
                    operation="records_create").values_list("operation", "state")),
                    {("records_read", "failed"), ("records_reply", "completed")})
                self.assertWords(self.person.get(self.path), "Request REQ-0412")

    def test_a_311_result_that_is_too_large_is_still_refused(self):
        for size in (records_store.MAX_RESULT_BYTES + 1, 15 * 1024**2 + 1):
            command = enqueue("a session", "comment", {"body": "x"}, uuid.uuid4())
            item = next(item for item in self.city.claim() if item["operation"] == "comment")
            self.assertEqual(self.city.ack(item, {"body": "x" * size}).status_code, 413)
            row = ResidentCommand.objects.get(operation="comment")
            self.assertEqual((row.state, row.encrypted_result), ("claimed", ""), command)
            row.delete()

    def test_close_on_this_computer(self):
        other_path, _ = self.person.ask("Another one")
        other = Person()
        elsewhere = other.open(self.token)
        page = self.person.get(self.path)
        self.assertWords(page, "Close this request on this computer", "shared computer")
        self.assertEqual(self.person.http.post(self.path + "close/").status_code, 403)
        self.person.send(self.path + "close/", page=page)
        self.person.follow()
        self.assertWords(self.person.page, "is closed on this computer")
        self.assertEqual(self.person.get(self.path).status_code, 404)
        self.assertEqual(self.person.get(other_path).status_code, 200)
        self.assertEqual(other.get(elsewhere).status_code, 200)
        self.assertWords(self.person.get(self.person.open(self.token)), "Request REQ-0412")

    def test_an_old_form_does_not_open_a_closed_request_again(self):
        form = self.person.get(START)
        data = {"command_id": hidden(form), "text": "The same words"}
        page = self.person.send(START, data, form)
        path = page["Location"]
        self.person.follow()
        self.person.send(path + "close/")
        old = self.person.send(START, data, form)
        self.assertEqual(old.status_code, 403)
        self.assertWords(old, "This form is out of date", "We did NOT get it.")
        self.assertEqual(self.person.get(path).status_code, 404)
        # A form that is loaded now works, and it is a new request.
        self.person.ask("The same words")
        self.assertEqual(RecordsLink.objects.count(), 3)

    def test_an_old_close_form_gets_a_readable_page(self):
        page = self.person.get(self.path)
        self.person.send(self.path + "close/", page=page)
        self.person.follow()
        old = self.person.send(self.path + "close/", page=page)
        self.assertEqual(old.status_code, 403)
        self.assertWords(old, "This form is out of date", "Go to public records requests")
        self.assertEqual(self.person.get(self.path).status_code, 404)

    def test_closing_with_an_expired_session_copies_nothing(self):
        page = self.person.get(self.path)
        session = Session.objects.get()
        stored = session.get_decoded()
        Session.objects.update(expire_date=timezone.now() - timedelta(minutes=1))
        with patch("website.records_store.clean"):
            self.person.send(self.path + "close/", page=page)
        for row in Session.objects.exclude(pk=session.pk):
            self.assertNotIn("records_requests_vault", row.get_decoded())
        self.assertIn("records_requests_vault", stored)

    def test_an_answer_that_is_refused_keeps_its_text(self):
        page = self.look()
        url = self.path + "answer/"
        for text, status in (("", 400), ("x" * 8_001, 413)):
            refused = self.person.send(url, {"command_id": hidden(page), "text": text}, page)
            self.assertEqual(refused.status_code, status)
            self.assertWords(refused, "We did NOT get your answer.")
            field = next(f for f in Fields(refused).fields if f["name"] == "text")
            self.assertEqual(field["aria-invalid"], "true")
        self.assertContains(refused, "x" * 8_001, status_code=413)
        self.facts.update(status="finished", can_reply=False)
        ResidentCommand.objects.filter(operation="records_read").delete()
        self.look()
        late = self.person.send(url, {"text": "Too late"}, page)
        self.assertEqual(late.status_code, 409)
        self.assertContains(late, "Too late", status_code=409)
        self.assertFalse(ResidentCommand.objects.filter(operation="records_reply").exists())

    def test_an_answer_that_came_too_late_is_not_lost_in_silence(self):
        page = self.look()
        self.person.send(self.path + "answer/", {"text": "Here it is"}, page)
        self.facts.update(status="finished", can_reply=False)
        self.city.work()
        with later(days=3):
            self.assertWords(self.person.get(self.path),
                             "The town did not get the answer that you sent on")
        self.assertNotIn("Here it is", self.stored_text())

    def test_an_answer_that_arrived_is_not_called_lost(self):
        page = self.look()
        self.person.send(self.path + "answer/", {"text": "Here it is"}, page)
        self.facts["number"] = ""  # a result that this server cannot use
        self.assertIn("records_reply", self.city.work())
        self.assertNotWords(self.person.get(self.path), "did not get the answer")

    def stored_text(self):
        cipher = Fernet(self.key_file.read_bytes())
        found = []
        for row in ResidentCommand.objects.all():
            for value in (row.encrypted_payload, row.encrypted_result):
                if value:
                    found.append(cipher.decrypt(value.encode()).decode())
        return "\n".join(found)

    def test_the_answer_shows_until_its_time(self):
        self.facts.update(status="ready", can_reply=False, answer={
            "text": "Here are the permits.", "at": timezone.now().isoformat(),
            "until": (timezone.now() + timedelta(minutes=10)).isoformat()})
        self.assertWords(self.look(), "Your answer from the town", "Here are the permits.")
        with later(minutes=12):  # the stored answer is younger than 15 minutes
            self.assertNotWords(self.person.get(self.path), "Here are the permits.")

    def test_only_one_read_waits_for_a_link(self):
        other = Person()
        with later(minutes=1):
            for _ in range(5):
                self.person.get(self.path)
                other.open(self.token)
        self.assertEqual(ResidentCommand.objects.filter(operation="records_read").count(), 1)

    def test_with_the_city_computer_off(self):
        RecordsIntakeState.objects.update(updated_at=datetime(2026, 12, 23, 18, tzinfo=UTC))
        with patch("django.utils.timezone.now", lambda: datetime(2026, 12, 25, 18, tzinfo=UTC)):
            RecordsLink.objects.update(expires_at=datetime(2027, 1, 2, tzinfo=UTC))
            page = self.person.get(self.path)
        self.assertWords(
            page, "The town's computer has not answered since December 23. This is the last status "
            "we have. Your request is saved and keeps its received time.",
            "Request REQ-0412", "The town has your request.", "Your answer")

    def test_a_wrong_field_makes_the_answer_unusable_and_an_extra_one_is_dropped(self):
        good = dict(self.facts)
        for name, value in (
            ("status", "in_review"), ("due", "soon"), ("messages", [{"from": "Dana", "at": "x", "text": 1}]),
            ("can_reply", "yes"), ("files", [{"id": "1"}]), ("answer", {}), ("number", ""),
            ("received_at", "2026-12-25T10:00:00"), ("closed_at", "9999-12-31T00:00:00Z"),
            ("taken_back", None), ("status", ["received"]),
        ):
            with self.subTest(name=name):
                ResidentCommand.objects.filter(operation="records_read").delete()
                self.facts.clear()
                self.facts.update({**good, name: value})
                self.assertWords(self.look(), "The messages show here when", "Request REQ-0412")
        ResidentCommand.objects.filter(operation="records_read").delete()
        self.facts.clear()
        self.facts.update({
            **good, "notes": "MARKER-note", "assigned_to": "MARKER-staff",
            "messages": [{"from": "town", "at": "2026-12-25T10:05:00-07:00", "text": "Hello",
                          "staff": "MARKER-name", "path": "MARKER-path"}]})
        page = self.look()
        self.assertWords(page, "Hello")
        self.assertNotIn("MARKER", page.content.decode())
        self.assertNotIn("MARKER", self.stored_text())

    def test_the_page_never_shows_the_request_text_or_the_contact(self):
        self.assertNotWords(self.look(), TEXT)

    def test_messages_from_an_older_answer_are_not_shown_after_15_minutes(self):
        self.facts["messages"] = [
            {"from": "town", "at": "2026-12-25T10:05:00-07:00", "text": "Private words"}]
        self.assertWords(self.look(), "Private words")
        with patch("website.records_store.clean"), later(minutes=17):
            self.assertNotWords(self.person.get(self.path), "Private words")


class PrivacyTests(RecordsCase):
    def not_open(self, page):
        """The page without what changes in every answer."""
        self.assertEqual(page.status_code, 404)
        self.assertWords(page, NOT_OPEN + " Check that you copied all of it, or contact the town.")
        body = re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', "", page.content.decode())
        headers = {name: value for name, value in page.items()}
        return page.status_code, headers, body

    def test_every_link_that_opens_nothing_gets_the_same_page(self):
        _, replaced = self.person.ask()
        self.city.work()
        del self.city.requests[sha(replaced)]
        self.city.state(closed=[sha(replaced)])
        _, expired = Person().ask()
        self.city.work()
        del self.city.requests[sha(expired)]
        RecordsLink.objects.filter(token_sha256=sha(expired)).update(
            expires_at=timezone.now() - timedelta(days=1))
        pages, asking = [], []
        for token in (replaced, expired, "A" * 43, "b" * 43):
            person = Person()
            person.get(START)
            path = person.open(token)
            asking.append((person.page.status_code, words(person.page).replace(token, "")))
            self.city.work()
            pages.append(self.not_open(person.get(path)))
        for damaged in ("short", "A" * 44, "A" * 42 + "!", "", "a/b/c", "x" * 3000):
            person = Person()
            person.get(START)
            person.open(damaged)
            pages.append(self.not_open(person.page))
        person = Person()
        person.get(START)
        pages.append(self.not_open(person.send(START + "open/", {"code": "wrong code"})))
        person.get(START)
        pages.append(self.not_open(person.get(START + "mine/%s/" % uuid.uuid4())))
        self.assertEqual([page for page in pages if page != pages[0]], [])
        self.assertEqual([one for one in asking if one != asking[0]], [])

    def test_a_full_line_of_made_up_links_says_nothing_else(self):
        with patch("website.records_store.MAX_UNKNOWN_READS", 1):
            first, second = Person(), Person()
            first.open("A" * 43)
            second.open("B" * 43)
            self.assertWords(second.page, "The line to the town's computer is full")
            self.assertNotWords(second.page, "We are asking")
            third = Person()
            third.open("C" * 43)
        self.assertEqual(ResidentCommand.objects.count(), 1)
        self.assertEqual(second.page.status_code, 200)
        self.assertWords(first.page, "We are asking the town's computer")
        self.assertEqual(words(third.page), words(second.page))
        RecordsIntakeState.objects.all().delete()
        never = Person()
        never.open("D" * 43)
        self.assertNotWords(never.page, "We are asking")

    def test_another_browser_and_another_link_see_nothing(self):
        path, token = self.person.ask(text="Secret question")
        self.city.work()
        release = self.city.release(token, "secret.pdf", b"secret")
        self.city.requests[sha(token)]["messages"] = [
            {"from": "town", "at": "2026-12-25T10:05:00-07:00", "text": "Secret message"}]
        with later(minutes=1):
            self.person.get(path)
            self.city.work()
            self.person.get(path)
            self.person.send(path + "files/%s/" % release)
            self.city.work()
        self.assertTrue(RecordsFileJob.objects.exists())
        other = Person()
        other_path, _ = other.ask()
        self.city.work()
        with later(minutes=2):
            for address in (path, path + "files/%s/" % release):
                self.not_open(other.get(address))
            other.get(other_path)
            self.city.work()
            other.get(other_path)
            before = ResidentCommand.objects.count()
            self.not_open(other.send(path + "answer/", {"text": "x"}, other.get(other_path)))
            self.not_open(other.send(path + "files/%s/" % release, page=other.get(other_path)))
            # With the own link, someone else's file is not there.
            page = other.send(other_path + "files/%s/" % release, page=other.get(other_path))
            self.assertEqual(page.status_code, 404)
            page = other.get(other_path + "files/%s/" % release)
            self.assertEqual(page.status_code, 410)
            self.assertEqual(ResidentCommand.objects.count(), before)
        for page in (other.get(other_path), other.get(START), other.get("/search/?q=secret")):
            self.assertNotIn("ecret message", page.content.decode())
            self.assertNotIn("secret.pdf", page.content.decode())
        # The records commands are not readable through the 311 pages.
        for row in ResidentCommand.objects.all():
            self.assertEqual(
                self.person.get("/service-requests/commands/%s/" % row.pk).status_code, 404)

    def test_the_token_address_only_redirects(self):
        for method in ("get", "post", "put", "head", "options", "delete"):
            for token in ("A" * 43, "A" * 44, "A" * 43 + "%0Ax", "A" * 43 + "/more"):
                with self.subTest(method=method, token=token):
                    page = getattr(Client(enforce_csrf_checks=True), method)(
                        START + "private/" + token + "/")
                    self.assertEqual(page.status_code, 303)
                    self.assertEqual(page["Referrer-Policy"], "no-referrer")
                    self.assertEqual(page["Cache-Control"], "no-store")
                    self.assertNotIn("AAA", page["Location"])
                    self.assertEqual(page.content, b"")

    def test_a_link_without_its_last_slash_and_a_pasted_link_work(self):
        _, token = self.person.ask()
        for way in ("slash", "code", "link"):
            with self.subTest(way=way):
                other = Person()
                if way == "slash":
                    other.get(START + "private/" + token)
                else:
                    other.get(START)
                    pasted = token if way == "code" else "http://testserver/records-requests/private/%s/" % token
                    other.send(START + "open/", {"code": "  %s \n" % pasted})
                other.follow()
                self.assertWords(other.page, "We have your request")

    def test_a_refused_code_is_not_written_back(self):
        self.person.get(START)
        page = self.person.send(START + "open/", {"code": "Q" * 42})
        self.assertNotContains(page, "QQQ", status_code=404)

    def test_no_secret_in_any_log(self):
        lines = []

        class Keep(logging.Handler):
            def emit(self, record):
                lines.append(record.getMessage())

        handler = Keep(level=0)
        names = ["", "django", "django.request", "django.server", "django.security.csrf",
                 "django.security.DisallowedHost"]
        for name in names:
            logging.getLogger(name).addHandler(handler)
            self.addCleanup(logging.getLogger(name).removeHandler, handler)
        path, token = self.person.ask(text="Marker text", name="Marker name", contact="Marker contact")
        self.city.work()
        for address in ("private/%s", "private/%s/", "private/%s/x/", "%s/", "privat/%s", "Private/%s/"):
            self.http(START + address % token)
        self.http(START + "private/%s/" % token, HTTP_HOST="evil.example")
        self.http(START + "private/%s/" % token, method="post")
        with patch("website.records_session.remember", side_effect=RuntimeError(token)):
            self.http(START + "private/%s/" % token)
        with patch("website.records_store.look", side_effect=RuntimeError("broken")):
            self.person.http.raise_request_exception = False
            broken = self.person.get(path)
        self.assertEqual(broken.status_code, 500)
        self.assertNotIn("Marker", broken.content.decode())
        logging.getLogger("django.server").warning(
            '"%s" %s', "GET /records-requests/private/%s/ HTTP/1.1" % token, "303")
        said = "\n".join(lines)
        self.assertIn("Not Found: /records-requests/", said)
        self.assertIn("[hidden]", said)
        for secret in (token, "Marker"):
            self.assertNotIn(secret, said)
        for session in Session.objects.all():
            self.assertNotIn(token, json.dumps(session.get_decoded()))
        with connection.cursor() as cursor:
            for table in ("website_residentcommand", "website_recordslink", "website_recordsintakestate"):
                cursor.execute("SELECT string_agg(t::text, ' ') FROM %s t" % table)
                rows = cursor.fetchone()[0] or ""
                self.assertNotIn(token, rows)
                self.assertNotIn("Marker", rows)

    def http(self, path, method="get", **extra):
        client = Client(enforce_csrf_checks=True, raise_request_exception=False)
        return getattr(client, method)(path, **extra)

    def test_the_footer_and_the_records_page_link_here_only_when_the_city_uses_it(self):
        self.assertContains(self.person.get("/meetings/"), 'href="/records-requests/"')
        RecordsIntakeState.objects.all().delete()
        self.assertNotContains(self.person.get("/meetings/"), 'href="/records-requests/"')

    def test_no_admin_list(self):
        from django.contrib import admin
        for model in (ResidentCommand, RecordsLink, RecordsFileJob, RecordsIntakeState):
            self.assertFalse(admin.site.is_registered(model))


@HOSTS
class TwoAtOnceTests(TransactionTestCase):
    def setUp(self):
        prepare(self)
        self.city.state()

    def together(self, *jobs):
        problems = []
        gate = threading.Barrier(len(jobs))

        def run(job):
            try:
                gate.wait(10)
                job()
            except Exception as error:  # noqa: BLE001 - shown by the test
                problems.append(error)
            finally:
                connection.close()

        threads = [threading.Thread(target=run, args=(job,)) for job in jobs]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        self.assertEqual(problems, [])

    def test_a_double_click_of_a_new_visitor_is_one_request(self):
        form = self.person.get(START)
        data = {"command_id": hidden(form), "text": TEXT}
        people = []
        for _ in range(4):
            twin = Person()
            twin.http.cookies["csrftoken"] = self.person.http.cookies["csrftoken"].value
            people.append(twin)
        self.together(*[lambda p=p: p.send(START, data, form) for p in people])
        self.assertEqual(ResidentCommand.objects.count(), 1)
        self.assertEqual(len({token_on(p.follow()) for p in people}), 1)

    def test_two_tabs_keep_both_links(self):
        self.person.ask("First")
        session = self.person.http.cookies["sessionid"].value
        tabs = []
        for _ in range(4):
            tab = Person()
            tab.http.cookies["sessionid"] = session
            tab.get(START)
            tabs.append(tab)
        self.together(*[
            lambda t=t, n=n: t.send(START, {"command_id": hidden(t.page), "text": "Tab %d" % n})
            for n, t in enumerate(tabs)])
        for tab in tabs:
            self.assertIn("We have your request", words(tab.follow()))
        self.assertEqual(ResidentCommand.objects.count(), 5)

    def test_a_311_token_that_another_tab_saved_stays(self):
        self.person.ask("First")
        key = self.person.http.cookies["sessionid"].value
        stale = SessionStore(key)
        stale.get("x")  # loaded before the other tab saves
        other = SessionStore(key)
        other["resident_311_vault"] = "from the other tab"
        other.save()
        link_id = records_session.remember(stale, "A" * 43, True)
        now = SessionStore(key)
        self.assertEqual(now["resident_311_vault"], "from the other tab")
        self.assertEqual(records_session.token_of(now, link_id), "A" * 43)

    def test_a_records_link_that_another_tab_saved_stays(self):
        self.person.ask("First")
        key = self.person.http.cookies["sessionid"].value
        engine = import_module(settings.SESSION_ENGINE)
        stale = engine.SessionStore(key)
        stale["resident_311_vault"] = "from a 311 page"  # loaded before the link
        link_id = records_session.remember(engine.SessionStore(key), "A" * 43)
        stale.save()
        now = engine.SessionStore(key)
        self.assertEqual(now["resident_311_vault"], "from a 311 page")
        self.assertEqual(records_session.token_of(now, link_id), "A" * 43)
        # A tab that was open before must not bring a closed link back either.
        stale = engine.SessionStore(key)
        stale["resident_311_vault"] = "again"
        records_session.forget(engine.SessionStore(key), link_id)
        stale.save()
        self.assertIsNone(records_session.token_of(engine.SessionStore(key), link_id))
        # Nor a sign-in, which moves the session to a new key.
        link_id = records_session.remember(engine.SessionStore(key), "B" * 43)
        stale = engine.SessionStore(key)
        self.assertEqual(records_session.token_of(stale, link_id), "B" * 43)
        records_session.forget(engine.SessionStore(key), link_id)
        stale.cycle_key()
        stale.save()
        self.assertNotEqual(stale.session_key, key)
        moved = engine.SessionStore(stale.session_key)
        self.assertIsNone(records_session.token_of(moved, link_id))
        self.assertEqual(moved["resident_311_vault"], "again")

    def test_a_sign_in_of_staff_keeps_the_link(self):
        path, _ = self.person.ask("First")
        word = "made-up-word-7"
        user = get_user_model().objects.create_superuser("clerk", password=word)
        page = self.person.get("/admin/login/")
        self.assertEqual(self.person.http.post("/admin/login/", {
            "username": user.username, "password": word, "next": "/admin/",
            "csrfmiddlewaretoken": hidden(page, "csrfmiddlewaretoken")}).status_code, 302)
        self.assertEqual(self.person.get(path).status_code, 200)

    def test_two_browsers_cannot_prepare_two_files(self):
        path, token = self.person.ask()
        self.city.work()
        releases = [self.city.release(token, name, b"content") for name in ("a.pdf", "b.pdf")]
        other = Person()
        other_path = other.open(token)
        with later(minutes=1):
            self.person.get(path)
            self.city.work()
            self.person.get(path)
            other.get(other_path)
            self.together(
                lambda: self.person.send(path + "files/%s/" % releases[0]),
                lambda: other.send(other_path + "files/%s/" % releases[1]))
        self.assertEqual(
            sorted([self.person.page.status_code, other.page.status_code]), [303, 409])
        self.assertEqual(RecordsFileJob.objects.count(), 1)
        self.assertEqual(ResidentCommand.objects.filter(operation="records_file_part").count(), 1)
