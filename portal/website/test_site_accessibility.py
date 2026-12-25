# SPDX-License-Identifier: Apache-2.0
"""The shared page parts: menu, footer, error pages, open data and focus."""
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
import uuid
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.db import connection
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.test import (
    Client,
    RequestFactory,
    SimpleTestCase,
    TestCase,
    override_settings,
)
from django.test.utils import CaptureQueriesContext
from django.views.defaults import server_error
from wagtail.models import Page, Site

from website import resident_session
from website.models import (
    ArticlePublication,
    DatasetPublication,
    HomePage,
    Meeting,
    ParksCatalog,
    ServicePage,
)
from website.parks_catalog import _canonical
from website.resident_inbox import acknowledge_command, claim_commands
from website.test_parks_accessibility import CATALOG, PLACE
from website.test_resident_accessibility import DETAIL, RECORD, REQUEST

HOSTS = override_settings(
    ALLOWED_HOSTS=["localhost", "127.0.0.1", "testserver"], DEBUG=False,
    SECURE_SSL_REDIRECT=False, SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)



def make_meeting(**changes):
    return Meeting.objects.create(**{
        "vendor": "townlight", "tenant": "demo", "external_id": "1", "title": "Council meeting",
        "scheduled_start": datetime(2025, 1, 5, tzinfo=UTC), "display_timezone": "America/Denver",
        "source_url": "https://city.example/", "source_body": "{}", "source_digest": "0" * 64,
        "revision": "1", "release_path": "0" * 64 + ".mp4", "release_media_type": "video/mp4",
        **changes})


def make_catalog():
    ParksCatalog.objects.create(
        pk=1, catalog=CATALOG, sha256=hashlib.sha256(_canonical(CATALOG)).hexdigest())


@HOSTS
class SharedPageTests(TestCase):
    def make_home(self):
        root = Page.objects.get(depth=1)
        home = root.add_child(instance=HomePage(
            title="Juniper Falls", slug="juniper", brand_prefix="City of", brand_name="Juniper Falls"))
        Site.objects.update_or_create(
            is_default_site=True, defaults={"hostname": "testserver", "root_page": home})
        for kind in ("permits", "government"):
            home.add_child(instance=ServicePage(title=kind.title(), slug=kind, kind=kind))
        return home

    def current(self, path):
        page = self.client.get(path).content.decode()
        menu = page[page.index('id="main-nav"'):]
        menu = menu[:menu.index("</nav>")]
        return [(part.split('"')[0], part.split(">")[1].split("<")[0].strip())
                for part in menu.split('aria-current="')[1:]]

    def test_the_menu_marks_the_current_part(self):
        self.make_home()
        meeting = make_meeting()
        for path, expected in (
            ("/", []),
            ("/permits/", [("true", "City services")]),
            ("/government/", [("page", "Your government")]),
            ("/meetings/", [("page", "Meetings & recordings")]),
            ("/meetings/%d/" % meeting.pk, [("true", "Meetings & recordings")]),
            ("/service-requests/", [("page", "Request a city service")]),
            ("/service-requests/track/", [("true", "Request a city service")]),
        ):
            with self.subTest(path=path):
                self.assertEqual(self.current(path), expected)
        self.assertEqual(len(self.current("/search/")), 1)

    def test_spoken_names_start_with_the_visible_text(self):
        self.make_home()
        make_meeting()
        page = self.client.get("/")
        self.assertContains(page, 'aria-label="City of Juniper Falls home"', 2)
        self.assertContains(page, 'aria-label="Public meeting recording: Council meeting"')

    def test_the_footer_links_only_to_parts_that_are_published(self):
        links = ("/parks/", "/communications/", "/communications/subscribe/", "/datasets/")
        with patch.dict(os.environ):
            os.environ.pop("TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE", None)
            page = self.client.get("/meetings/")
            for link in links:
                self.assertNotContains(page, 'href="%s"' % link)
            ArticlePublication.objects.create(
                title="Old", language="en", sequence=1, digest="0" * 64,
                artifact_sha256="1" * 64, withdrawn=True)
            self.assertNotContains(self.client.get("/meetings/"), 'href="/communications/"')
        make_catalog()
        ArticlePublication.objects.create(
            title="New", language="en", sequence=1, digest="0" * 64, artifact_sha256="1" * 64)
        DatasetPublication.objects.create(title="Budget", digest="0" * 64, artifact_sha256="1" * 64)
        with patch.dict(os.environ, {"TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE": "set"}):
            page = self.client.get("/meetings/")
        for link in links:
            self.assertContains(page, 'href="%s"' % link)

    def test_the_parks_link_costs_one_light_query(self):
        make_catalog()
        ParksCatalog.objects.update(updated_at=datetime(2025, 1, 5, tzinfo=UTC))
        with CaptureQueriesContext(connection) as queries:
            page = self.client.get("/meetings/")
        self.assertContains(page, 'href="/parks/"')
        parks = [q["sql"] for q in queries if "website_parkscatalog" in q["sql"]]
        self.assertEqual(len(parks), 1, parks)
        self.assertNotIn('"catalog"', parks[0])

    def test_open_data_uses_the_site_layout(self):
        DatasetPublication.objects.create(title="Budget", digest="0" * 64, artifact_sha256="1" * 64)
        page = self.client.get("/datasets/")
        self.assertContains(page, 'name="viewport"')
        self.assertContains(page, 'id="main-nav"')
        self.assertContains(page, "<h1>", 1)
        self.assertContains(page, "Budget")

    def test_missing_and_refused_pages_have_a_title_and_a_way_back(self):
        missing = self.client.get("/no-such-page/")
        refused = Client(enforce_csrf_checks=True).post("/service-requests/track/", {})
        for page, status, title in (
            (missing, 404, "Page not found"), (refused, 403, "This form could not be sent"),
        ):
            with self.subTest(status=status):
                self.assertContains(page, "<h1>%s</h1>" % title, status_code=status)
                self.assertContains(page, '<html lang="en">', status_code=status)
                self.assertContains(page, 'name="viewport"', status_code=status)
                self.assertContains(page, 'id="main-nav"', status_code=status)
        self.assertIn("You cannot open this page", render_to_string("403.html"))

    def test_a_missing_address_is_not_written_into_the_page(self):
        self.assertNotContains(
            self.client.get("/no-such-page-Private/"), "Private", status_code=404)

    def test_meeting_materials_come_in_the_order_that_the_page_shows(self):
        page = self.client.get("/meetings/%d/" % make_meeting().pk).content.decode()
        order = [page.index(part) for part in
                 ("<video", 'class="documents"', 'id="agenda"', 'class="provenance"')]
        self.assertEqual(order, sorted(order))


class ErrorPageWithoutDatabaseTests(SimpleTestCase):
    """SimpleTestCase refuses every database query."""

    def test_the_500_page_needs_no_database(self):
        page = server_error(RequestFactory().get("/"))
        self.assertIsInstance(page, HttpResponse)
        self.assertEqual(page.status_code, 500)
        body = page.content.decode()
        for part in ('<html lang="en">', 'name="viewport"', "<title>Something went wrong</title>",
                     "<h1>Something went wrong</h1>", 'href="/"'):
            self.assertIn(part, body)
        self.assertNotIn("{", body.split("</style>")[1])


@HOSTS
class SiteBrowserTests(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        module = os.environ.get("TOWNLIGHT_PLAYWRIGHT_MODULE", "")
        if not (os.path.isabs(module) and os.path.exists(module)):
            raise unittest.SkipTest("Playwright module is unavailable")
        cls.playwright_module = module
        super().setUpClass()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        key = os.path.join(directory.name, "resident.key")
        Path(key).write_bytes(Fernet.generate_key())
        environment = patch.dict(os.environ, {"TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE": key})
        environment.start()
        self.addCleanup(environment.stop)

    def open_request(self):
        session = self.client.session
        resident_session.save_credential(session, REQUEST, "A" * 43)
        session.save()
        self.client.get(DETAIL)
        claimed, = claim_commands(session.session_key)
        acknowledge_command(session.session_key, claimed["id"], claimed["lease_id"],
                            claimed["payload_sha256"], RECORD)
        return "/service-requests/commands/%s/" % claimed["id"]

    def test_focus_rings_tab_order_and_narrow_pages(self):
        meeting = "/meetings/%d/" % make_meeting(
            title="Council" + "meeting" * 9, documents=[]).pk
        DatasetPublication.objects.create(
            id=uuid.uuid4(), title="Budget", digest="0" * 64, artifact_sha256="1" * 64)
        make_catalog()
        narrow = [self.open_request(), meeting, "/datasets/", "/no-such-page/", "/meetings/",
                  "/parks/resources/%s/" % PLACE, "/communications/subscribe/"]
        run = subprocess.run(
            ["node", str(Path(__file__).parent / "tests/site-accessibility-browser.mjs")],
            input=json.dumps({"base_url": self.live_server_url, "module": self.playwright_module,
                              "meeting": meeting, "parks": "/parks/resources/%s/" % PLACE, "narrow": narrow,
                              "cookie": self.client.session.session_key}),
            text=True, capture_output=True, timeout=120, check=False)
        self.assertEqual(run.returncode, 0, run.stderr[-800:])
        found = json.loads(run.stdout)
        for check, wanted in (
            ("menuStaysOpenInside", True), ("menuClosesAfterLastLink", True),
            ("menuButtonSaysClosed", True), ("currentPageMark", "4px"),
            ("footerRing", "rgb(215, 170, 87) solid 3px"), ("fieldBorder", "rgb(88, 108, 114)"),
            ("dateRing", "rgb(168, 109, 16) solid 3px"),
            ("videoRing", "rgb(168, 109, 16) solid 3px"),
            ("videoControlRing", "rgb(168, 109, 16) solid 3px"),
        ):
            with self.subTest(check=check):
                self.assertEqual(found[check], wanted)
        for width, order in found["tabOrder"].items():
            with self.subTest(width=width):
                # Within one column the next stop is never higher on the page.
                for column in {left for _, left, _ in order}:
                    tops = [top for _, left, top in order if left == column]
                    self.assertEqual(tops, sorted(tops))
        for path, extra in found["overflow"].items():
            with self.subTest(path=path):
                self.assertEqual(extra, [])
