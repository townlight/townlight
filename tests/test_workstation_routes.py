"""Parity tests for the one workstation route registry.

The expected results below are the answers the old shared_staff.py regular
expressions gave for the same request lines.  They are kept as data so a
change to the registry that alters any allow or deny is caught here.
"""

import re

import pytest
from townlight_runtime.workstation_routes import (
    COMMUNICATIONS,
    MEETINGS,
    RECORDS,
    SERVICE_REQUESTS,
    WORKSTATION_ROUTES,
    Access,
    QueryPolicy,
    WorkstationRoute,
    WorkstationRouteRegistry,
    query_allowed,
    query_pairs,
)

U = "ea1a5515-a2bc-4bc5-aa7a-59b29d3a8ef4"
V = "aa775f31-a5cc-436c-8a28-6773f9ebaf6d"
COUNCIL_QUERY = f"manifest_sha256={'c' * 64}&offset=0&approved=false"

# (method, path, query, module, access)
ALLOWED = [
    # READ constant (GET).
    ("GET", "/desktop/v1/records-state", "", RECORDS, Access.READ),
    ("GET", "/desktop/v1/records-requests", "", RECORDS, Access.READ),
    ("GET", "/desktop/v1/records-requests", "limit=50&cursor=abc_DEF-123&q=trail+park",
     RECORDS, Access.READ),
    ("GET", f"/desktop/v1/records-requests/{U}/view", "", RECORDS, Access.READ),
    ("GET", "/desktop/v1/records-notifications", "", RECORDS, Access.READ),
    ("GET", "/desktop/v1/records-notifications", "limit=25", RECORDS, Access.READ),
    ("GET", "/desktop/v1/records-publications", "q=notice", RECORDS, Access.READ),
    ("GET", "/desktop/v1/records-audit", "limit=100&cursor=abc", RECORDS, Access.READ),
    ("GET", "/desktop/v1/records-search", "q=trail+%26+park&limit=10",
     RECORDS, Access.READ),
    ("GET", "/desktop/v1/records-search", "q=notice&cursor=abc_DEF-123",
     RECORDS, Access.READ),
    ("GET", f"/desktop/v1/requests/{U}", "", RECORDS, Access.READ),
    ("GET", f"/desktop/v1/requests/{U}/view", "", RECORDS, Access.READ),
    ("GET", f"/desktop/v1/meetings/meetings/{U}", "", MEETINGS, Access.READ),
    ("GET", f"/desktop/v1/meetings/meetings/{U}/proceedings", "", MEETINGS, Access.READ),
    ("GET", f"/desktop/v1/meetings/agenda-items/{U}", "", MEETINGS, Access.READ),
    ("GET", f"/desktop/v1/portal/publications/{U}", "", MEETINGS, Access.READ),
    ("GET", "/desktop/v1/portal/selections", "", MEETINGS, Access.READ),
    ("GET", "/desktop/v1/portal/selections", f"request_id={U}", MEETINGS, Access.READ),
    # WRITE constant (POST).
    ("POST", "/desktop/v1/meetings/clerk/catalog", "", MEETINGS, Access.WRITE),
    ("POST", "/desktop/v1/meetings/meetings", "", MEETINGS, Access.WRITE),
    ("POST", "/desktop/v1/meetings/agenda-items", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/meetings/agenda-items/{U}/reviews", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/meetings/agenda-items/{U}/meeting", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/meetings/meetings/{U}/packet-snapshots", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/meetings/meetings/{U}/council-source", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/meetings/packets/{U}/deliver", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/meetings/packets/{U}/council-preview", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/meetings/packets/{U}/council-approval", "", MEETINGS, Access.WRITE),
    ("POST", "/desktop/v1/requests", "", RECORDS, Access.WRITE),
    ("POST", f"/desktop/v1/requests/{U}/actions", "", RECORDS, Access.WRITE),
    ("POST", f"/desktop/v1/requests/{U}/station-recordings", "", RECORDS, Access.WRITE),
    ("POST", "/desktop/v1/portal/publications/packet", "", MEETINGS, Access.WRITE),
    ("POST", "/desktop/v1/portal/publications/recording", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/portal/publications/{U}/packet/withdraw", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/portal/publications/{U}/recording/withdraw", "", MEETINGS, Access.WRITE),
    ("POST", "/desktop/v1/portal/publications/captions", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/portal/publications/{U}/captions/withdraw", "", MEETINGS, Access.WRITE),
    ("POST", "/desktop/v1/portal/publications/described", "", MEETINGS, Access.WRITE),
    ("POST", f"/desktop/v1/portal/publications/{U}/described/withdraw", "", MEETINGS, Access.WRITE),
    # COUNCIL_FILE constant.
    ("GET", f"/desktop/v1/meetings/packets/{U}/council-file/{V}/packet.pdf",
     COUNCIL_QUERY, MEETINGS, Access.READ),
    # RECORDS_FILE constant.
    ("POST", f"/desktop/v1/requests/{U}/documents", "", RECORDS, Access.WRITE),
    ("POST", f"/desktop/v1/requests/{U}/documents/{V}/release-copy", "", RECORDS, Access.WRITE),
    # RECORDS_DOWNLOAD constant.
    ("GET", f"/desktop/v1/requests/{U}/documents/{V}/content", "", RECORDS, Access.READ),
    # SERVICE_REQUEST_READ and DATA_READ constants.
    ("GET", "/desktop/v1/service-requests/categories", "", SERVICE_REQUESTS, Access.READ),
    ("GET", "/desktop/v1/service-requests/categories", "include_inactive=true",
     SERVICE_REQUESTS, Access.READ),
    ("GET", "/desktop/v1/service-requests/assignees", "", SERVICE_REQUESTS, Access.READ),
    ("GET", "/desktop/v1/service-requests/email-settings", "", SERVICE_REQUESTS, Access.READ),
    ("GET", "/desktop/v1/service-requests/requests", "", SERVICE_REQUESTS, Access.READ),
    ("GET", "/desktop/v1/service-requests/requests", "department=water&state=open&offset=0&limit=50",
     SERVICE_REQUESTS, Access.READ),
    ("GET", f"/desktop/v1/service-requests/requests/{U}", "", SERVICE_REQUESTS, Access.READ),
    ("GET", "/desktop/v1/municipal-staff/data/service-requests", "", SERVICE_REQUESTS, Access.READ),
    ("GET", f"/desktop/v1/municipal-staff/data/service-requests/revisions/{U}",
     "", SERVICE_REQUESTS, Access.READ),
    # SERVICE_REQUEST_WRITE and DATA_WRITE constants.
    ("POST", "/desktop/v1/service-requests/categories", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", "/desktop/v1/service-requests/email-settings/import-preview", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", "/desktop/v1/service-requests/email-settings/import", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", "/desktop/v1/service-requests/email-settings/export", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", "/desktop/v1/service-requests/record-lookup", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", "/desktop/v1/service-requests/requests", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", f"/desktop/v1/service-requests/requests/{U}/transition", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", f"/desktop/v1/service-requests/requests/{U}/comments", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", f"/desktop/v1/service-requests/requests/{U}/attachments", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", f"/desktop/v1/service-requests/requests/{U}/links", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", f"/desktop/v1/service-requests/requests/{U}/records", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", "/desktop/v1/municipal-staff/data/service-requests/preview", "", SERVICE_REQUESTS, Access.WRITE),
    ("POST", "/desktop/v1/municipal-staff/data/service-requests/publish", "", SERVICE_REQUESTS, Access.WRITE),
    # COMMUNICATIONS_READ constant.
    ("GET", "/desktop/v1/communications/articles", "", COMMUNICATIONS, Access.READ),
    ("GET", "/desktop/v1/communications/articles", "state=draft&limit=10&offset=0",
     COMMUNICATIONS, Access.READ),
    ("GET", f"/desktop/v1/communications/articles/{U}", "", COMMUNICATIONS, Access.READ),
    ("GET", f"/desktop/v1/communications/articles/{U}/attachments/{V}", "",
     COMMUNICATIONS, Access.READ),
    ("GET", f"/desktop/v1/communications/articles/{U}/attachments/{V}", "revision=2",
     COMMUNICATIONS, Access.READ),
    # COMMUNICATIONS_WRITE constant.
    ("POST", "/desktop/v1/communications/sources/lookup", "", COMMUNICATIONS, Access.WRITE),
    ("POST", "/desktop/v1/communications/access-review", "", COMMUNICATIONS, Access.WRITE),
    ("POST", "/desktop/v1/communications/articles", "", COMMUNICATIONS, Access.WRITE),
    ("POST", f"/desktop/v1/communications/articles/{U}/revisions", "", COMMUNICATIONS, Access.WRITE),
    ("POST", f"/desktop/v1/communications/articles/{U}/records", "", COMMUNICATIONS, Access.WRITE),
    ("POST", f"/desktop/v1/communications/articles/{U}/review", "", COMMUNICATIONS, Access.WRITE),
    ("POST", f"/desktop/v1/communications/articles/{U}/approval", "", COMMUNICATIONS, Access.WRITE),
    ("POST", f"/desktop/v1/communications/articles/{U}/schedule", "", COMMUNICATIONS, Access.WRITE),
    ("POST", f"/desktop/v1/communications/articles/{U}/attachments", "", COMMUNICATIONS, Access.WRITE),
    ("POST", f"/desktop/v1/communications/articles/{U}/attachments/{V}/remove",
     "", COMMUNICATIONS, Access.WRITE),
]

# Request lines the old gate refused: unknown paths, wrong methods, path
# tricks and query strings the route does not accept.
DENIED = [
    ("GET", "/desktop/v1/unknown", ""),
    ("POST", "/desktop/v1/records-state", ""),
    ("PUT", "/desktop/v1/records-state", ""),
    ("DELETE", "/desktop/v1/requests", ""),
    ("GET", "/desktop/v1/../desktop/v1/records-state", ""),
    ("GET", "/desktop/v1/requests/../records-state", ""),
    ("GET", "/desktop/v1/requests//view", ""),
    ("GET", f"/desktop/v1/meetings/meetings/{U}/packet-snapshots", ""),
    ("GET", f"/desktop/v1/portal/publications/{U}/extra", ""),
    ("GET", "/desktop/v1/records-state/", ""),
    ("GET", "/desktop/v1/records-state", "x=1"),
    ("GET", "/desktop/v1/requests/%2e%2e/records-state", ""),
    ("POST", f"/desktop/v1/meetings/meetings/{U}", ""),
    ("GET", f"/desktop/v1/requests/{U}/documents", ""),
    ("GET", f"/desktop/v1/requests/{U}/documents/{V}", ""),
    ("GET", "/desktop/v1/portal/selections", "request_id=not-a-uuid"),
    ("GET", f"/desktop/v1/meetings/packets/{U}/council-file/{V}/packet.pdf", ""),
    ("GET", f"/desktop/v1/meetings/packets/{U}/council-file/{V}/packet.pdf",
     COUNCIL_QUERY + "&extra=1"),
    ("GET", "/desktop/v1/service-requests/requests", "limit=500"),
    ("GET", "/desktop/v1/service-requests/categories", "include_inactive=1"),
    ("GET", "/desktop/v1/communications/articles", "limit=999"),
    ("GET", f"/desktop/v1/communications/articles/{U}/attachments/{V}", "revision=0"),
    ("POST", f"/desktop/v1/requests/{U}/documents", "x=1"),
    ("GET", "/desktop/v1/records-state?x=1", ""),
    # Paged Records reads stay bounded to limit, cursor and q.
    ("GET", "/desktop/v1/records-requests", "limit=0"),
    ("GET", "/desktop/v1/records-requests", "limit=101"),
    ("GET", "/desktop/v1/records-requests", "limit=abc"),
    ("GET", "/desktop/v1/records-requests", "cursor=../admin"),
    ("GET", "/desktop/v1/records-requests", "cursor="),
    ("GET", "/desktop/v1/records-requests", "cursor=" + "a" * 1001),
    ("GET", "/desktop/v1/records-requests", "q=" + "a" * 201),
    ("GET", "/desktop/v1/records-requests", "q=one&q=two"),
    ("GET", "/desktop/v1/records-requests", "limit=10&extra=1"),
    ("GET", "/desktop/v1/records-search", ""),
    ("GET", "/desktop/v1/records-search", "q="),
    ("GET", "/desktop/v1/records-search", "q=++"),
    ("GET", "/desktop/v1/records-search", "q=" + "a" * 201),
    ("GET", f"/desktop/v1/records-requests/{U}/view", "limit=10"),
    ("POST", "/desktop/v1/records-requests", ""),
]


def test_duplicate_registration_raises():
    registry = WorkstationRouteRegistry()
    route = WorkstationRoute("GET", "/desktop/v1/thing", RECORDS, Access.READ)
    registry.register(route)
    with pytest.raises(ValueError):
        registry.register(WorkstationRoute("GET", "/desktop/v1/thing", MEETINGS, Access.READ))
    # The same pattern under a different method is a different route.
    registry.register(WorkstationRoute("POST", "/desktop/v1/thing", RECORDS, Access.WRITE))
    assert len(registry.routes()) == 2


def test_default_registry_has_no_duplicate_patterns():
    routes = WORKSTATION_ROUTES.routes()
    keys = [(route.method, route.pattern) for route in routes]
    assert len(keys) == len(set(keys))
    assert routes


@pytest.mark.parametrize("method,path,query,module,access", ALLOWED)
def test_allowed_routes_match_old_gate(method, path, query, module, access):
    route = WORKSTATION_ROUTES.match(method, path)
    assert route is not None
    assert (route.module, route.access) == (module, access)
    assert query_allowed(route, query, query_pairs(query)) is True


@pytest.mark.parametrize("method,path,query", DENIED)
def test_denied_lines_stay_denied(method, path, query):
    route = WORKSTATION_ROUTES.match(method, path)
    allowed = route is not None and query_allowed(route, query, query_pairs(query))
    assert allowed is False


def test_every_pattern_is_a_full_match_pattern():
    # Patterns are applied with fullmatch; no pattern should accept a prefix.
    for route in WORKSTATION_ROUTES.routes():
        assert re.compile(route.pattern).fullmatch("/desktop/v1/") is None
        assert isinstance(route.query, QueryPolicy)
