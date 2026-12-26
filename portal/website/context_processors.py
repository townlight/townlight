import os

from django.conf import settings
from wagtail.models import Site
from .models import (
    ArticlePublication,
    DatasetPublication,
    HomePage,
    ParksCatalog,
    RecordsIntakeState,
    ServicePage,
)


# Which parts this city has published. Templates call these only where they
# show the links, so other pages run no extra query.

def _parks_published():
    return ParksCatalog.objects.exists()


def _news_published():
    return ArticlePublication.objects.filter(withdrawn=False).exclude(artifact_sha256="").exists()


def _open_data_published():
    return DatasetPublication.objects.exclude(artifact_sha256="").exists()


def _records_requests_on():
    # Also when the city takes no new requests: people still open the old ones.
    return RecordsIntakeState.objects.exists()


def _resident_forms_on():
    return bool(os.environ.get("TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE"))


def brand(request):
    site = Site.find_for_request(request)
    home = site.root_page.specific if site else None
    if not isinstance(home, HomePage) or not HomePage.objects.live().public().filter(pk=home.pk).exists():
        home = None
    # Never build navigation from draft revisions or restricted pages.
    children = list(ServicePage.objects.child_of(home).live().public().order_by("path")) if home else []
    pages = {page.kind: page for page in children if page.kind}
    return {
        "site_brand": (home.brand_name or home.title) if home else settings.WAGTAIL_SITE_NAME,
        "portal_home": home,
        "public_services": [page for page in children if page.kind not in ("privacy", "accessibility", "government")],
        "contact_page": pages.get("contact"), "government_page": pages.get("government"),
        "privacy_page": pages.get("privacy"), "accessibility_page": pages.get("accessibility"),
        "records_page": pages.get("records"), "permits_page": pages.get("permits"),
        "code_page": pages.get("code"), "planning_page": pages.get("planning"),
        "parks_published": _parks_published, "news_published": _news_published,
        "open_data_published": _open_data_published, "resident_forms_on": _resident_forms_on,
        "records_requests_on": _records_requests_on,
        "synthetic_demo": bool(home and home.synthetic_demo),
    }
