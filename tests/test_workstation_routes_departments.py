"""Parity tests for the department and parks proxy routes in the one registry.

The expected results below are the answers the old per-module route lists gave
for the same request lines.  They are kept as data so a change to the registry
that alters any allow or deny is caught here.
"""

import pytest
from townlight_runtime.department_proxy import department_route
from townlight_runtime.parks_proxy import parks_data_route, parks_route
from townlight_runtime.workstation_routes import (
    ELECTIONS,
    LIBRARY,
    PARKS,
    PARKS_DATA,
    SAFETY,
    UTILITIES,
    WORKSTATION_ROUTES,
    Access,
    query_allowed,
    strict_query_pairs,
)

U = "ea1a5515-a2bc-4bc5-aa7a-59b29d3a8ef4"
V = "aa775f31-a5cc-436c-8a28-6773f9ebaf6d"
START = "2026-01-01T09:00:00Z"
END = "2026-01-01T17:00:00Z"

# (method, path, query, module, access)
ALLOWED = [
    # Utilities
    ("GET", "/desktop/v1/utilities/policies", "", UTILITIES, Access.READ),
    ("POST", "/desktop/v1/utilities/policies", "", UTILITIES, Access.WRITE),
    ("GET", f"/desktop/v1/utilities/requests/{U}", "", UTILITIES, Access.READ),
    ("POST", f"/desktop/v1/utilities/requests/{U}/draft", "", UTILITIES, Access.WRITE),
    ("POST", f"/desktop/v1/utilities/requests/{U}/approve", "", UTILITIES, Access.WRITE),
    ("POST", f"/desktop/v1/utilities/requests/{U}/retry", "", UTILITIES, Access.WRITE),
    # Library
    ("GET", "/desktop/v1/library/items", "", LIBRARY, Access.READ),
    ("POST", "/desktop/v1/library/items", "", LIBRARY, Access.WRITE),
    ("GET", f"/desktop/v1/library/items/{U}", "", LIBRARY, Access.READ),
    ("GET", f"/desktop/v1/library/items/{U}", "revision=2", LIBRARY, Access.READ),
    ("GET", f"/desktop/v1/library/items/{U}/source", "", LIBRARY, Access.READ),
    ("GET", f"/desktop/v1/library/items/{U}/source", "revision=2147483647",
     LIBRARY, Access.READ),
    ("POST", f"/desktop/v1/library/items/{U}/revisions", "", LIBRARY, Access.WRITE),
    ("POST", f"/desktop/v1/library/items/{U}/approval", "", LIBRARY, Access.WRITE),
    ("POST", f"/desktop/v1/library/items/{U}/receipts", "", LIBRARY, Access.WRITE),
    # Elections
    ("GET", "/desktop/v1/elections/items", "", ELECTIONS, Access.READ),
    ("POST", "/desktop/v1/elections/items", "", ELECTIONS, Access.WRITE),
    ("GET", f"/desktop/v1/elections/items/{U}", "", ELECTIONS, Access.READ),
    ("GET", f"/desktop/v1/elections/items/{U}/source", "revision=1",
     ELECTIONS, Access.READ),
    ("POST", f"/desktop/v1/elections/items/{U}/revisions", "", ELECTIONS, Access.WRITE),
    ("POST", f"/desktop/v1/elections/items/{U}/approval", "", ELECTIONS, Access.WRITE),
    ("POST", f"/desktop/v1/elections/items/{U}/receipts", "", ELECTIONS, Access.WRITE),
    ("GET", "/desktop/v1/elections/settings", "", ELECTIONS, Access.READ),
    ("POST", "/desktop/v1/elections/settings", "", ELECTIONS, Access.WRITE),
    # Safety
    ("GET", "/desktop/v1/safety/items", "", SAFETY, Access.READ),
    ("POST", "/desktop/v1/safety/items", "", SAFETY, Access.WRITE),
    ("GET", f"/desktop/v1/safety/items/{U}", "", SAFETY, Access.READ),
    ("GET", f"/desktop/v1/safety/items/{U}", "revision=2", SAFETY, Access.READ),
    ("GET", f"/desktop/v1/safety/items/{U}/source", "", SAFETY, Access.READ),
    ("GET", f"/desktop/v1/safety/items/{U}/source", "revision=2147483647",
     SAFETY, Access.READ),
    ("GET", f"/desktop/v1/safety/items/{U}/audit", "", SAFETY, Access.READ),
    ("GET", "/desktop/v1/safety/audit/verify", "", SAFETY, Access.READ),
    ("POST", f"/desktop/v1/safety/items/{U}/revisions", "", SAFETY, Access.WRITE),
    ("POST", f"/desktop/v1/safety/items/{U}/approval", "", SAFETY, Access.WRITE),
    ("POST", f"/desktop/v1/safety/items/{U}/publish", "", SAFETY, Access.WRITE),
    ("POST", f"/desktop/v1/safety/items/{U}/retraction", "", SAFETY, Access.WRITE),
    # Parks catalog
    ("GET", "/desktop/v1/parks/catalog/resource", "", PARKS, Access.READ),
    ("GET", "/desktop/v1/parks/catalog/program", "public_only=true&limit=10&offset=0",
     PARKS, Access.READ),
    ("POST", "/desktop/v1/parks/catalog/resource", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/catalog/resource/{U}", "public_only=false",
     PARKS, Access.READ),
    ("PUT", f"/desktop/v1/parks/catalog/program/{U}", "", PARKS, Access.WRITE),
    # Parks resource closures
    ("GET", f"/desktop/v1/parks/resources/{U}/closures", "", PARKS, Access.READ),
    ("POST", f"/desktop/v1/parks/resources/{U}/closures", "", PARKS, Access.WRITE),
    ("DELETE", f"/desktop/v1/parks/resources/{U}/closures/{V}", "", PARKS, Access.WRITE),
    # Parks households and participants
    ("POST", "/desktop/v1/parks/households", "", PARKS, Access.WRITE),
    ("GET", "/desktop/v1/parks/households", "search=smith&limit=10&offset=0",
     PARKS, Access.READ),
    ("GET", f"/desktop/v1/parks/households/{U}", "", PARKS, Access.READ),
    ("GET", f"/desktop/v1/parks/households/{U}/participants", "", PARKS, Access.READ),
    ("POST", "/desktop/v1/parks/participants", "", PARKS, Access.WRITE),
    ("PUT", f"/desktop/v1/parks/participants/{U}", "", PARKS, Access.WRITE),
    # Parks bookings and availability
    ("GET", "/desktop/v1/parks/bookings", f"resource_id={U}&limit=10",
     PARKS, Access.READ),
    ("POST", "/desktop/v1/parks/bookings", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/bookings/{U}", "", PARKS, Access.READ),
    ("POST", f"/desktop/v1/parks/bookings/{U}/transition", "", PARKS, Access.WRITE),
    ("POST", f"/desktop/v1/parks/bookings/{U}/reschedule", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/resources/{U}/availability",
     f"start={START}&end={END}", PARKS, Access.READ),
    # Parks sessions and registrations
    ("GET", "/desktop/v1/parks/sessions", f"program_id={U}&public_only=false",
     PARKS, Access.READ),
    ("POST", "/desktop/v1/parks/sessions", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/sessions/{U}", "", PARKS, Access.READ),
    ("PUT", f"/desktop/v1/parks/sessions/{U}", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/sessions/{U}/roster", "", PARKS, Access.READ),
    ("POST", "/desktop/v1/parks/registrations", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/registrations/{U}", "", PARKS, Access.READ),
    ("POST", f"/desktop/v1/parks/registrations/{U}/cancel", "", PARKS, Access.WRITE),
    ("POST", f"/desktop/v1/parks/registrations/{U}/check-in", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/households/{U}/registrations", "", PARKS, Access.READ),
    # Parks finance, reconciliation, checkout, notifications
    ("GET", f"/desktop/v1/parks/obligations/{U}", "", PARKS, Access.READ),
    ("GET", f"/desktop/v1/parks/obligations/{U}/receipt", "", PARKS, Access.READ),
    ("POST", f"/desktop/v1/parks/obligations/{U}/offline-payment", "", PARKS, Access.WRITE),
    ("POST", f"/desktop/v1/parks/obligations/{U}/offline-refund", "", PARKS, Access.WRITE),
    ("GET", "/desktop/v1/parks/reconciliation", "limit=10&offset=0", PARKS, Access.READ),
    ("POST", "/desktop/v1/parks/refunds", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/refunds/{U}", "", PARKS, Access.READ),
    ("GET", f"/desktop/v1/parks/checkouts/{U}", "", PARKS, Access.READ),
    ("GET", f"/desktop/v1/parks/notifications/booking/{U}", "", PARKS, Access.READ),
    ("GET", f"/desktop/v1/parks/notifications/registration/{U}", "", PARKS, Access.READ),
    ("GET", "/desktop/v1/parks/settings/payments", "", PARKS, Access.READ),
    ("PUT", "/desktop/v1/parks/settings/payments", "", PARKS, Access.WRITE),
    # Parks archives and attachment metadata
    ("POST", f"/desktop/v1/parks/archives/resource/{U}/preview", "", PARKS, Access.WRITE),
    ("POST", f"/desktop/v1/parks/archives/program/{U}/records", "", PARKS, Access.WRITE),
    ("POST", f"/desktop/v1/parks/attachments/registration/{U}", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/attachments/booking/{U}", "", PARKS, Access.READ),
    ("GET", "/desktop/v1/parks/reports/aggregate", "", PARKS, Access.READ),
    # Parks maintenance links
    ("POST", f"/desktop/v1/parks/resources/{U}/maintenance", "", PARKS, Access.WRITE),
    ("GET", f"/desktop/v1/parks/resources/{U}/maintenance", "", PARKS, Access.READ),
    ("GET", f"/desktop/v1/parks/maintenance/{U}", "", PARKS, Access.READ),
    # Parks data
    ("GET", "/desktop/v1/municipal-staff/data/parks", "", PARKS_DATA, Access.READ),
    ("GET", f"/desktop/v1/municipal-staff/data/parks/revisions/{U}", "",
     PARKS_DATA, Access.READ),
    ("POST", "/desktop/v1/municipal-staff/data/parks/preview", "", PARKS_DATA, Access.WRITE),
    ("POST", "/desktop/v1/municipal-staff/data/parks/publish", "", PARKS_DATA, Access.WRITE),
]

# Request lines the old gates refused: unknown paths, wrong methods, path
# tricks, bad query strings and another module's path.
DENIED = [
    ("GET", "/desktop/v1/unknown", ""),
    ("DELETE", "/desktop/v1/utilities/policies", ""),
    ("PUT", "/desktop/v1/utilities/policies", ""),
    ("GET", "/desktop/v1/utilities/policies/extra", ""),
    ("GET", "/desktop/v1/utilities/policies", "x=1"),
    ("GET", f"/desktop/v1/utilities/requests/{U}", "x=1"),
    ("GET", "/desktop/v1/utilities/../library/items", ""),
    ("GET", "/desktop/v1/parks/../library/items", ""),
    ("GET", "/desktop/v1/library/items/%2e%2e", ""),
    ("GET", "/desktop/v1/parks/households/%2e%2e", ""),
    ("GET", "/desktop/v1/records-state", ""),
    ("GET", "/desktop/v1/service-requests/requests", ""),
    ("GET", f"/desktop/v1/library/items/{U}/source", "revision=0"),
    ("GET", f"/desktop/v1/library/items/{U}/source", "revision=2147483648"),
    ("GET", f"/desktop/v1/library/items/{U}/source", "revision=2&revision=3"),
    ("GET", f"/desktop/v1/elections/items/{U}", "revision=2&extra=1"),
    ("GET", f"/desktop/v1/safety/items/{U}", "revision=0"),
    ("GET", f"/desktop/v1/safety/items/{U}", "revision=2147483648"),
    ("GET", f"/desktop/v1/safety/items/{U}/source", "revision=2&revision=3"),
    ("GET", f"/desktop/v1/safety/items/{U}/audit", "revision=1"),
    ("GET", "/desktop/v1/safety/audit/verify", "x=1"),
    ("POST", f"/desktop/v1/safety/items/{U}/publish", "x=1"),
    ("DELETE", f"/desktop/v1/safety/items/{U}", ""),
    ("GET", "/desktop/v1/safety/settings", ""),
    ("POST", "/desktop/v1/parks/catalog/resource", "public_only=true"),
    ("GET", "/desktop/v1/parks/households", ""),
    ("GET", "/desktop/v1/parks/households", "search=x&search=y"),
    ("GET", "/desktop/v1/parks/bookings", "limit=500"),
    ("GET", "/desktop/v1/parks/catalog/resource", "public_only=1"),
    ("GET", f"/desktop/v1/parks/catalog/resource/{U}", "public_only=true&public_only=false"),
    ("GET", f"/desktop/v1/parks/resources/{U}/availability", f"start={START}"),
    ("GET", "/desktop/v1/parks/reconciliation", "limit=101"),
    ("GET", "/desktop/v1/parks-other/status", ""),
    ("GET", "/desktop/v1/municipal-staff/data/parks-other", ""),
    ("POST", "/desktop/v1/municipal-staff/data/parks", ""),
    ("GET", "/desktop/v1/municipal-staff/data/parks/extra", ""),
]


@pytest.mark.parametrize("method,path,query,module,access", ALLOWED)
def test_allowed_routes_match_old_lists(method, path, query, module, access):
    route = WORKSTATION_ROUTES.match(method, path)
    assert route is not None
    assert (route.module, route.access) == (module, access)
    pairs = strict_query_pairs(query)
    assert pairs is not None
    assert query_allowed(route, query, pairs) is True

    if module == PARKS:
        assert parks_route(method, path, query) is True
        assert parks_data_route(method, path, query) is False
        assert department_route(method, path, query) is None
    elif module == PARKS_DATA:
        assert parks_data_route(method, path, query) is True
        assert parks_route(method, path, query) is False
        assert department_route(method, path, query) is None
    else:
        assert department_route(method, path, query) == module
        assert parks_route(method, path, query) is False
        assert parks_data_route(method, path, query) is False


@pytest.mark.parametrize("method,path,query", DENIED)
def test_denied_lines_stay_denied(method, path, query):
    assert department_route(method, path, query) is None
    assert parks_route(method, path, query) is False
    assert parks_data_route(method, path, query) is False


def test_every_proxy_pattern_is_a_full_match_pattern():
    for route in WORKSTATION_ROUTES.routes():
        if route.module not in {UTILITIES, LIBRARY, ELECTIONS, SAFETY, PARKS, PARKS_DATA}:
            continue
        assert route.pattern.startswith("/desktop/v1/")
        assert not route.pattern.endswith("/")
        assert not route.pattern.startswith("^")
