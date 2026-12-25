# SPDX-License-Identifier: Apache-2.0
"""The public parks home must open once the city publishes a program."""
import hashlib

from django.test import TestCase, override_settings

from website.models import ParksCatalog
from website.parks_catalog import _canonical, read_catalog

PROGRAM_ID = "22222222-2222-4222-8222-222222222222"
CATALOG = {
    "resources": [],
    "programs": [{
        "id": PROGRAM_ID, "revision": 1, "title": "Beginner swimming",
        "description": "", "timezone": "UTC", "min_age": None, "max_age": None,
        "eligibility_text": "", "accessibility": "",
    }],
    "sessions": [],
    "closures": [],
}


@override_settings(SECURE_SSL_REDIRECT=False)
class ParksHomeProgramTests(TestCase):
    def test_home_links_a_published_program_by_title(self):
        # Programs have a title and no name, as the catalogue validator requires.
        ParksCatalog.objects.create(
            pk=1, catalog=CATALOG, sha256=hashlib.sha256(_canonical(CATALOG)).hexdigest())
        self.assertTrue(read_catalog()["available"])
        response = self.client.get("/parks/")
        self.assertContains(
            response,
            f'<a href="/parks/programs/{PROGRAM_ID}/">Beginner swimming</a>', html=True)
