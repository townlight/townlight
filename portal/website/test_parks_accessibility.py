# SPDX-License-Identifier: Apache-2.0
"""Parks pages: field names, times, plain words, and a check before a cancellation."""
import hashlib
import os
import re
import tempfile
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.test import Client, TestCase, override_settings

from website import parks_session
from website.models import ParksCatalog, ResidentCommand
from website.parks_catalog import _canonical, read_catalog
from website.resident_inbox import acknowledge_command, claim_commands

PLACE = "11111111-1111-4111-8111-111111111111"
PROGRAM = "22222222-2222-4222-8222-222222222222"
SESSION = "33333333-3333-4333-8333-333333333333"
PEOPLE = ("44444444-4444-4444-8444-444444444441", "44444444-4444-4444-8444-444444444442")
BOOKINGS = ("55555555-5555-4555-8555-555555555551", "55555555-5555-4555-8555-555555555552")
REGISTRATION = "66666666-6666-4666-8666-666666666666"
OWED = "77777777-7777-4777-8777-777777777777"
RESOURCE_PATH = "/parks/resources/%s/" % PLACE
CATALOG = {
    "resources": [{
        "id": PLACE, "revision": 1, "name": "Riverside Pavilion", "address": "1 Test Way",
        "timezone": "America/Denver", "description": "", "amenities": ["Tables", "Drinking water"],
        "accessibility": "Step-free path.",
        "hours": {"mon": [["08:00", "12:00"], ["13:00", "24:00"]], "fri": [["00:00", "24:00"]]},
        "approval_required": False, "buffer_before_minutes": 0, "buffer_after_minutes": 0,
        "fee_cents": 2500, "deposit_cents": 123456, "currency": "USD",
    }],
    "programs": [{
        "id": PROGRAM, "revision": 1, "title": "Beginner swimming", "description": "",
        "timezone": "America/Denver", "min_age": 6, "max_age": 12,
        "eligibility_text": "Open to all residents.", "accessibility": "Pool lift available.",
    }],
    "sessions": [{
        "id": SESSION, "program_id": PROGRAM, "revision": 1,
        "starts_at": "2030-07-04T20:00:00+00:00", "ends_at": "2030-07-04T21:00:00+00:00",
        "capacity": 20, "available_seats": 5, "fee_cents": 0, "currency": "USD", "state": "open",
    }],
    "closures": [],
}


def household(**changes):
    result = {
        "household": {"snapshot": {"contact_name": "Test Household", "email": "a@example.org"}},
        "participants": [
            {"id": ident, "revision": 1,
             "snapshot": {"name": name, "birth_date": "2000-01-02", "accommodations": ""}}
            for ident, name in zip(PEOPLE, ("Alex Example", "Sam Example"), strict=True)],
        "bookings": [
            {"id": ident, "revision": 3, "state": "confirmed", "resource_id": PLACE,
             "purpose": purpose, "starts_at": "2030-01-05T17:00:00+00:00",
             "ends_at": "2030-01-05T18:00:00+00:00"}
            for ident, purpose in zip(BOOKINGS, ("Picnic", "Choir"), strict=True)],
        "registrations": [
            {"id": REGISTRATION, "revision": 2, "state": "confirmed", "session_id": SESSION,
             "participant_id": PEOPLE[1], "checked_in_at": None}],
        "obligations": [
            {"id": OWED, "entity_kind": "booking", "entity_id": BOOKINGS[0],
             "amount_cents": 2500, "currency": "USD", "financial": {
                 "paid": 500, "refunded": 0, "net": 500, "balance": 2000, "entries": [
                     {"operation": "payment", "amount_cents": 500, "reference": "Receipt 1001",
                      "created_at": "2030-01-04T17:00:00+00:00"}]}}],
        "payment_intents": [],
    }
    result.update(changes)
    return result


class Fields(HTMLParser):
    """Collect visible form fields, label targets and every id in a page."""
    def __init__(self, response):
        super().__init__()
        self.ids, self.labels, self.fields, self.tags = [], [], [], []
        self.feed(response.content.decode())

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append(tag)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "label":
            self.labels.append(attrs.get("for"))
        if tag in ("input", "select", "textarea") and attrs.get("type") != "hidden":
            self.fields.append(attrs)


@override_settings(ALLOWED_HOSTS=["testserver"], SECURE_SSL_REDIRECT=False,
                   SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class ParksPagesTests(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        key = os.path.join(directory.name, "resident.key")
        with open(key, "wb") as handle:
            handle.write(Fernet.generate_key())
        environment = patch.dict(os.environ, {"TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE": key})
        environment.start()
        self.addCleanup(environment.stop)
        ParksCatalog.objects.create(
            pk=1, catalog=CATALOG, sha256=hashlib.sha256(_canonical(CATALOG)).hexdigest())
        self.assertTrue(read_catalog()["available"])

    def sign_in(self):
        session = self.client.session
        parks_session.save_credential(session, "A" * 43)
        session.save()

    def answer(self, result):
        """Answer the one waiting command as the city's computer does."""
        key = self.client.session.session_key
        claimed, = claim_commands(key)
        acknowledge_command(
            key, claimed["id"], claimed["lease_id"], claimed["payload_sha256"], result)
        return claimed

    def open_household(self, **changes):
        self.sign_in()
        self.client.get("/parks/household/")
        command = self.answer(household(**changes))["id"]
        return command, self.client.get("/parks/commands/%s/" % command)

    def payload(self):
        claimed, = claim_commands(self.client.session.session_key)
        return claimed["payload"]

    def check_names(self, response):
        page = Fields(response)
        self.assertEqual(sorted(set(page.ids)), sorted(page.ids), "an id is used twice")
        self.assertTrue(page.fields)
        for field in page.fields:
            self.assertEqual(page.labels.count(field.get("id")), 1, field)
        return page

    # Names, required fields, purpose, page structure

    def test_each_parks_page_has_the_frame_of_the_city_website(self):
        for path in ("/parks/", RESOURCE_PATH, "/parks/programs/%s/" % PROGRAM, "/parks/household/new/"):
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertContains(page, '<a class="skip" href="#main">', 1)
                self.assertContains(page, '<main id="main">', 1)
                self.assertContains(page, 'aria-label="Main navigation"', 1)
                self.assertContains(page, "<h1>", 1)
                self.assertContains(page, "</main>", 1)
        # The bar at the top belongs to the header, so a screen reader finds it.
        text = self.client.get("/parks/").content.decode()
        self.assertLess(text.index("<header>"), text.index('class="utility"'))
        self.assertLess(text.index('class="utility"'), text.index("</header>"))

    def test_a_person_sees_the_fee_before_the_registration(self):
        page = self.client.get("/parks/programs/%s/" % PROGRAM)
        self.assertContains(page, "<dt>Fee</dt>", 1)
        self.assertContains(page, "<dd>$0.00</dd>", 1)
        _, page = self.open_household()
        self.assertContains(page, "<dt>Fee</dt>", 1)

    def test_every_field_has_its_own_label(self):
        _, page = self.open_household()
        self.check_names(page)
        self.check_names(self.client.get(RESOURCE_PATH))

    def test_posted_field_names_stay_the_same(self):
        _, page = self.open_household()
        names = {field["name"] for field in Fields(page).fields}
        self.assertEqual(names, {
            "name", "birth_date", "accommodations", "reason", "starts_at", "ends_at",
            "participant_id"})

    def test_household_is_one_page_with_one_title(self):
        _, page = self.open_household()
        tags = Fields(page).tags
        for tag in ("html", "main", "h1", "title"):
            self.assertEqual(tags.count(tag), 1, tag)

    def test_required_fields_are_marked_in_words(self):
        page = self.client.get("/parks/household/new/")
        self.assertContains(page, "Fields marked (required) must be filled in.")
        self.assertContains(page, "Email (required):")
        self.assertContains(page, "Phone:")

    def test_contact_fields_declare_their_purpose(self):
        page = Fields(self.client.get("/parks/household/new/"))
        self.assertEqual(
            {f["name"]: f.get("autocomplete") for f in page.fields if f["name"] != "language"},
            {"contact_name": "name", "email": "email", "phone": "tel",
             "address": "street-address"})

    # Times

    def book(self, **data):
        self.sign_in()
        return self.client.post(RESOURCE_PATH, {
            "action": "booking", "resource_id": PLACE, "expected_resource_revision": "1",
            "purpose": "Picnic", "repeat_weeks": "1", **data})

    def times(self):
        return [(row["starts_at"], row["ends_at"]) for row in self.payload()["occurrences"]]

    def test_time_fields_are_pickers_that_name_the_time_zone(self):
        page = self.client.get(RESOURCE_PATH)
        pickers = [f for f in Fields(page).fields if f["name"] in ("starts_at", "ends_at")]
        self.assertEqual([f["type"] for f in pickers], ["datetime-local"] * 4)
        self.assertContains(page, "Mountain Time (America/Denver)")
        for field in pickers:
            self.assertContains(page, 'id="%s"' % field["aria-describedby"])

    def test_local_times_are_read_on_the_clock_of_the_place(self):
        self.assertContains(self.book(
            starts_at="2030-07-04T14:00", ends_at="2030-07-04T15:00"), "being processed")
        self.assertEqual(self.times(), [
            ("2030-07-04T20:00:00+00:00", "2030-07-04T21:00:00+00:00")])

    def test_iso_times_with_an_offset_still_work(self):
        self.book(starts_at="2030-07-04T14:00:00+00:00", ends_at="2030-07-04T15:00:00Z")
        self.assertEqual(self.times(), [
            ("2030-07-04T14:00:00+00:00", "2030-07-04T15:00:00+00:00")])

    def test_unreadable_time_is_kept_and_the_error_gives_an_example(self):
        page = self.book(starts_at="July 4 2030 2pm", ends_at="2030-07-04")
        self.assertEqual(page.status_code, 400)
        self.assertContains(page, "for example 2027-07-04T14:00", 2, status_code=400)
        self.assertContains(page, 'type="text" name="starts_at" value="July 4 2030 2pm"', status_code=400)

    def test_a_time_that_the_clocks_skip_is_explained(self):
        # The clocks in Denver go forward at 2 a.m. on March 10, 2030.
        page = self.book(starts_at="2030-03-10T02:30", ends_at="2030-03-10T04:00")
        self.assertContains(page, "2:30 a.m. does not exist. Choose 3 a.m. or later.", status_code=400)
        self.assertFalse(ResidentCommand.objects.exists())

    def test_a_time_that_happens_twice_must_be_chosen(self):
        # The clocks in Denver go back at 2 a.m. on November 3, 2030.
        times = {"starts_at": "2030-11-03T01:30", "ends_at": "2030-11-03T01:15"}
        page = self.book(**times)
        self.assertContains(page, "1:30 a.m. happens twice", status_code=400)
        self.assertContains(page, "The first 1:30 a.m. (MDT)", status_code=400)
        self.check_names(page)
        self.assertFalse(ResidentCommand.objects.exists())
        # The first 1:30 is really before the second 1:15.
        self.book(**times, starts_at_clock="first", ends_at_clock="second")
        self.assertEqual(self.times(), [
            ("2030-11-03T07:30:00+00:00", "2030-11-03T08:15:00+00:00")])

    def test_the_second_of_two_equal_times_is_kept(self):
        self.book(starts_at="2030-11-03T01:30", ends_at="2030-11-03T03:00", starts_at_clock="second")
        self.assertEqual(self.times(), [
            ("2030-11-03T08:30:00+00:00", "2030-11-03T10:00:00+00:00")])

    def test_weekly_bookings_keep_the_local_time_over_a_clock_change(self):
        self.book(starts_at="2030-10-30T14:00", ends_at="2030-10-30T15:00", repeat_weeks="2")
        self.assertEqual(self.times(), [
            ("2030-10-30T20:00:00+00:00", "2030-10-30T21:00:00+00:00"),
            ("2030-11-06T21:00:00+00:00", "2030-11-06T22:00:00+00:00")])

    def test_a_later_week_with_a_missing_time_is_refused(self):
        page = self.book(starts_at="2030-03-03T02:30", ends_at="2030-03-03T04:00", repeat_weeks="2")
        self.assertContains(page, "The clocks change on March 10, 2030", status_code=400)
        self.assertFalse(ResidentCommand.objects.exists())

    def move(self, command, **times):
        return self.client.post("/parks/household/", {
            "action": "reschedule_booking", "context_id": command, "booking_id": BOOKINGS[0],
            "expected_revision": "3", "reason": "Rain", **times})

    def test_reschedule_reads_the_time_on_the_clock_of_the_booked_place(self):
        command, page = self.open_household()
        self.assertContains(page, "Mountain Time (America/Denver)")
        self.move(command, starts_at="2030-07-04T14:00", ends_at="2030-07-04T15:00")
        self.assertEqual(self.payload()["starts_at"], "2030-07-04T20:00:00+00:00")

    def test_reschedule_without_a_known_zone_asks_for_the_offset(self):
        command, _ = self.open_household()
        ParksCatalog.objects.all().delete()
        page = self.move(command, starts_at="2030-07-04T14:00", ends_at="2030-07-04T15:00")
        self.assertContains(page, "the difference from UTC", status_code=400)
        self.move(command, starts_at="2030-07-04T14:00-06:00", ends_at="2030-07-04T15:00-06:00")
        self.assertEqual(self.payload()["starts_at"], "2030-07-04T20:00:00+00:00")

    def test_checked_times_carry_over_to_the_booking_form(self):
        self.client.post(RESOURCE_PATH, {
            "action": "availability", "resource_id": PLACE,
            "starts_at": "2030-07-04T14:00-06:00", "ends_at": "2030-07-04T15:00-06:00"})
        command = self.answer({
            "resource_id": PLACE, "available": True, "reason": "available",
            "starts_at": "2030-07-04T20:00:00+00:00", "ends_at": "2030-07-04T21:00:00+00:00"})["id"]
        page = self.client.get("/parks/commands/%s/" % command)
        self.assertContains(page, "July 4, 2030, 2 p.m. MDT")
        link = re.search(r'href="([^"]+)">Request a booking for this time', page.content.decode())
        self.assertIsNotNone(link)
        page = self.client.get(link.group(1).replace("&amp;", "&"))
        self.assertContains(page, 'value="2030-07-04T14:00"', 1)
        self.assertContains(page, 'value="2030-07-04T15:00"', 1)

    def test_a_changed_link_does_not_fill_the_booking_form(self):
        page = self.client.get(RESOURCE_PATH, {"starts_at": "<b>x", "ends_at": "2030-07-04T21:00:00Z"})
        self.assertNotContains(page, "&lt;b&gt;x")
        self.assertNotContains(page, "2030-07-04T15:00")

    # A check before a cancellation

    def test_a_cancellation_is_checked_on_its_own_page_first(self):
        command, page = self.open_household()
        for kind, item, words in (
            ("booking", BOOKINGS[1], ("Riverside Pavilion", "Choir", "January 5, 2030, 10 a.m. MST")),
            ("registration", REGISTRATION, ("Beginner swimming", "Sam Example")),
        ):
            with self.subTest(kind=kind):
                self.assertNotContains(page, 'value="cancel_%s"' % kind)
                link = "/parks/household/cancel-%s/%s/%s/" % (kind, command, item)
                self.assertContains(page, 'href="%s"' % link)
                check = self.client.get(link)
                self.assertEqual(check["Referrer-Policy"], "origin")
                self.assertContains(check, "Nothing is cancelled yet")
                for word in words:
                    self.assertContains(check, word)
                self.assertContains(check, 'value="cancel_%s"' % kind, 1)
        self.assertEqual(ResidentCommand.objects.count(), 1, "looking must not send anything")
        self.client.post("/parks/household/", {
            "action": "cancel_booking", "context_id": command, "booking_id": BOOKINGS[1],
            "expected_revision": "3", "reason": "Rain"})
        self.assertEqual(self.payload()["booking_id"], BOOKINGS[1])

    def test_a_refused_cancellation_shows_the_same_check_page(self):
        command, _ = self.open_household()
        for kind, item, words in (
            ("booking", BOOKINGS[1], ("Riverside Pavilion", "Choir")),
            ("registration", REGISTRATION, ("Beginner swimming", "Sam Example")),
        ):
            for reason in ("", "x" * 5000):
                with self.subTest(kind=kind, length=len(reason)):
                    page = self.client.post("/parks/household/", {
                        "action": "cancel_" + kind, "context_id": command, kind + "_id": item,
                        "expected_revision": "3", "reason": reason})
                    self.assertEqual(page.status_code, 400)
                    self.assertContains(page, "Nothing is cancelled yet", status_code=400)
                    for word in words:
                        self.assertContains(page, word, status_code=400)
                    field, = Fields(page).fields
                    self.assertEqual(field["aria-invalid"], "true")
                    self.assertIn(field["aria-describedby"].split()[-1], Fields(page).ids)
                    self.assertContains(
                        page, 'href="/parks/commands/%s/">No, go back' % command, status_code=400)
                    self.assertContains(page, 'value="cancel_%s"' % kind, 1, status_code=400)
        self.assertEqual(ResidentCommand.objects.count(), 1)

    def test_an_old_catalogue_is_called_out_of_date(self):
        ParksCatalog.objects.update(updated_at=datetime(2030, 1, 5, 17, tzinfo=UTC) - timedelta(days=9999))
        for path, status in (("/parks/", 200), (RESOURCE_PATH, 503),
                             ("/parks/programs/%s/" % PROGRAM, 503)):
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertContains(page, "Parks information is not up to date", status_code=status)
                self.assertContains(page, "The city last sent ", status_code=status)
                self.assertNotContains(page, "currently listed", status_code=status)

    def test_a_site_without_a_catalogue_does_not_call_it_old(self):
        ParksCatalog.objects.all().delete()
        self.assertNotContains(self.client.get("/parks/"), "not up to date")

    def test_the_check_page_is_only_for_the_resident_who_owns_the_booking(self):
        command, _ = self.open_household()
        link = "/parks/household/cancel-booking/%s/%s/"
        self.assertEqual(self.client.get(link % (command, BOOKINGS[0])).status_code, 200)
        self.assertContains(self.client.get(link % (command, PLACE)), "Request unavailable", status_code=503)
        self.assertNotContains(Client().get(link % (command, BOOKINGS[0])), "Picnic", status_code=503)

    # Plain words

    def test_place_page_uses_words(self):
        page = self.client.get(RESOURCE_PATH)
        for words in ("Tables, Drinking water", "$25.00", "$1,234.56", "Friday: Open all day",
                      "Monday: 8 a.m. to noon and 1 p.m. to midnight", "Sunday: Closed"):
            self.assertContains(page, words)
        self.assertNotContains(page, "cents")

    def test_program_page_says_who_may_join_and_how_it_is_accessible(self):
        page = self.client.get("/parks/programs/%s/" % PROGRAM)
        for words in ("Ages 6 to 12. Open to all residents.", "Pool lift available.",
                      "July 4, 2030, 2 p.m. MDT"):
            self.assertContains(page, words)

    def test_household_uses_words(self):
        _, page = self.open_household()
        for words in ("Booking: Riverside Pavilion, January 5, 2030, 10 a.m. MST",
                      "Registration: Beginner swimming, Sam Example",
                      "Amount for Riverside Pavilion", "$20.00", "January 2, 2000"):
            self.assertContains(page, words)
        self.assertNotContains(page, " cents")
        # The payments table scrolls by itself, and the keyboard can reach it.
        self.assertContains(page, 'class="table-scroll" role="region" aria-label="Payments and refunds')
        self.assertNotContains(page, "+00:00")

    def test_own_records_open_without_a_catalogue(self):
        ParksCatalog.objects.all().delete()
        command, page = self.open_household()
        self.assertContains(page, "Picnic")
        self.check_names(page)
        check = self.client.get("/parks/household/cancel-booking/%s/%s/" % (command, BOOKINGS[0]))
        self.assertContains(check, "Picnic")
