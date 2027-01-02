# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""One declarative list of the routes a staff workstation may call.

The shared staff gateway asks this registry instead of keeping its own
regular expressions.  Each route names the method, the exact path pattern,
the module that owns it, whether it reads or writes, and which query string
policy it accepts.  The department (Utilities, Library, Elections, Safety) and
Parks proxies register their routes here too and ask this registry.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from functools import cache
from re import Match, Pattern
from urllib.parse import parse_qsl

UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"

RECORDS = "townlight_records"
MEETINGS = "townlight_meetings"
SERVICE_REQUESTS = "townlight_311"
COMMUNICATIONS = "townlight_comms"
UTILITIES = "townlight_utilities"
LIBRARY = "townlight_library"
ELECTIONS = "townlight_elections"
SAFETY = "townlight_safety"
PARKS = "townlight_parks"
PARKS_DATA = "townlight_parks_data"

DEPARTMENT_MODULES: frozenset[str] = frozenset({UTILITIES, LIBRARY, ELECTIONS, SAFETY})


class Access(str, Enum):
    READ = "read"
    WRITE = "write"


class QueryPolicy(str, Enum):
    """How a route's query string is checked before the request is forwarded."""

    # No query string is accepted.
    NONE = "none"
    # Any query string is accepted (used by proxy routes).
    ANY = "any"
    # Portal selections: nothing, or exactly request_id=<uuid>.
    PORTAL_SELECTION = "portal-selection"
    # Council packet file: exact manifest_sha256, offset and approved triple.
    COUNCIL_FILE = "council-file"
    # 311 request list filters.
    SERVICE_REQUEST_LIST = "service-request-list"
    # 311 category list filter.
    SERVICE_REQUEST_CATEGORIES = "service-request-categories"
    # Communications article list filters.
    COMMUNICATIONS_LIST = "communications-list"
    # Communications attachment revision.
    COMMUNICATIONS_ATTACHMENT = "communications-attachment"
    # Department item revision: nothing, or revision=<1..2147483647>.
    REVISION = "revision"
    # Parks catalog list filters.
    PARKS_CATALOG_LIST = "parks-catalog-list"
    # Parks catalog item: optional public_only.
    PARKS_CATALOG_GET = "parks-catalog-get"
    # Parks household search filters.
    PARKS_HOUSEHOLD_SEARCH = "parks-household-search"
    # Parks booking list filters.
    PARKS_BOOKING_LIST = "parks-booking-list"
    # Parks resource availability window.
    PARKS_AVAILABILITY = "parks-availability"
    # Parks session list filters.
    PARKS_SESSION_LIST = "parks-session-list"
    # Parks reconciliation list filters.
    PARKS_RECONCILIATION = "parks-reconciliation"
    # Paged Records reads and search: nothing, or limit/cursor/q bounds.
    RECORDS_PAGE = "records-page"


@dataclass(frozen=True)
class WorkstationRoute:
    method: str
    pattern: str
    module: str
    access: Access
    query: QueryPolicy = QueryPolicy.NONE


@cache
def _compile(source: str) -> Pattern[str]:
    return re.compile(source)


class WorkstationRouteRegistry:
    def __init__(self) -> None:
        self._routes: list[WorkstationRoute] = []
        self._keys: set[tuple[str, str]] = set()

    def register(self, route: WorkstationRoute) -> None:
        key = (route.method, route.pattern)
        if key in self._keys:
            raise ValueError(f"Duplicate workstation route: {route.method} {route.pattern}")
        self._keys.add(key)
        self._routes.append(route)

    def match_detail(self, method: str, path: str) -> tuple[WorkstationRoute, Match[str]] | None:
        """Return the route and the full path match, or None when no route applies."""
        for route in self._routes:
            if route.method != method:
                continue
            found = _compile(route.pattern).fullmatch(path)
            if found is not None:
                return route, found
        return None

    def match(self, method: str, path: str) -> WorkstationRoute | None:
        detail = self.match_detail(method, path)
        return detail[0] if detail is not None else None

    def routes(self) -> tuple[WorkstationRoute, ...]:
        return tuple(self._routes)


# --- Route patterns -------------------------------------------------------

READ_PATTERNS: tuple[str, ...] = (
    r"/desktop/v1/records-state",
    r"/desktop/v1/records-requests",
    rf"/desktop/v1/records-requests/{UUID}/view",
    r"/desktop/v1/records-notifications",
    r"/desktop/v1/records-publications",
    r"/desktop/v1/records-audit",
    r"/desktop/v1/records-search",
    rf"/desktop/v1/requests/{UUID}",
    rf"/desktop/v1/requests/{UUID}/view",
    rf"/desktop/v1/meetings/meetings/{UUID}",
    rf"/desktop/v1/meetings/meetings/{UUID}/proceedings",
    rf"/desktop/v1/meetings/agenda-items/{UUID}",
    rf"/desktop/v1/portal/publications/{UUID}",
    r"/desktop/v1/portal/selections",
)

WRITE_PATTERNS: tuple[str, ...] = (
    r"/desktop/v1/meetings/clerk/catalog",
    r"/desktop/v1/meetings/meetings",
    r"/desktop/v1/meetings/agenda-items",
    rf"/desktop/v1/meetings/agenda-items/{UUID}/reviews",
    rf"/desktop/v1/meetings/agenda-items/{UUID}/meeting",
    rf"/desktop/v1/meetings/meetings/{UUID}/packet-snapshots",
    rf"/desktop/v1/meetings/meetings/{UUID}/council-source",
    rf"/desktop/v1/meetings/packets/{UUID}/deliver",
    rf"/desktop/v1/meetings/packets/{UUID}/council-preview",
    rf"/desktop/v1/meetings/packets/{UUID}/council-approval",
    r"/desktop/v1/requests",
    rf"/desktop/v1/requests/{UUID}/actions",
    rf"/desktop/v1/requests/{UUID}/station-recordings",
    r"/desktop/v1/portal/publications/packet",
    r"/desktop/v1/portal/publications/recording",
    r"/desktop/v1/portal/publications/captions",
    r"/desktop/v1/portal/publications/described",
    rf"/desktop/v1/portal/publications/{UUID}/packet/withdraw",
    rf"/desktop/v1/portal/publications/{UUID}/recording/withdraw",
    rf"/desktop/v1/portal/publications/{UUID}/captions/withdraw",
    rf"/desktop/v1/portal/publications/{UUID}/described/withdraw",
)

COUNCIL_FILE_PATTERN = (
    rf"/desktop/v1/meetings/packets/{UUID}/council-file/{UUID}/[A-Za-z0-9][A-Za-z0-9._-]*"
)
RECORDS_DOWNLOAD_PATTERN = (
    rf"/desktop/v1/requests/(?P<request_id>{UUID})/documents/(?P<attachment_id>{UUID})/content"
)
RECORDS_UPLOAD_PATTERNS: frozenset[str] = frozenset({
    rf"/desktop/v1/requests/{UUID}/documents",
    rf"/desktop/v1/requests/{UUID}/documents/{UUID}/release-copy",
})

SERVICE_REQUEST_READ_PATTERNS: tuple[tuple[str, QueryPolicy], ...] = (
    (r"/desktop/v1/service-requests/categories", QueryPolicy.SERVICE_REQUEST_CATEGORIES),
    (r"/desktop/v1/service-requests/assignees", QueryPolicy.NONE),
    (r"/desktop/v1/service-requests/email-settings", QueryPolicy.NONE),
    (r"/desktop/v1/service-requests/requests", QueryPolicy.SERVICE_REQUEST_LIST),
    (rf"/desktop/v1/service-requests/requests/{UUID}", QueryPolicy.NONE),
    (r"/desktop/v1/municipal-staff/data/service-requests", QueryPolicy.NONE),
    (rf"/desktop/v1/municipal-staff/data/service-requests/revisions/{UUID}", QueryPolicy.NONE),
)

SERVICE_REQUEST_WRITE_PATTERNS: tuple[str, ...] = (
    r"/desktop/v1/service-requests/categories",
    r"/desktop/v1/service-requests/email-settings/import-preview",
    r"/desktop/v1/service-requests/email-settings/import",
    r"/desktop/v1/service-requests/email-settings/export",
    r"/desktop/v1/service-requests/record-lookup",
    r"/desktop/v1/service-requests/requests",
    rf"/desktop/v1/service-requests/requests/{UUID}/transition",
    rf"/desktop/v1/service-requests/requests/{UUID}/comments",
    rf"/desktop/v1/service-requests/requests/{UUID}/attachments",
    rf"/desktop/v1/service-requests/requests/{UUID}/links",
    rf"/desktop/v1/service-requests/requests/{UUID}/records",
    r"/desktop/v1/municipal-staff/data/service-requests/preview",
    r"/desktop/v1/municipal-staff/data/service-requests/publish",
)

COMMUNICATIONS_READ_PATTERNS: tuple[tuple[str, QueryPolicy], ...] = (
    (r"/desktop/v1/communications/articles", QueryPolicy.COMMUNICATIONS_LIST),
    (rf"/desktop/v1/communications/articles/{UUID}", QueryPolicy.NONE),
    (
        rf"/desktop/v1/communications/articles/{UUID}/attachments/{UUID}",
        QueryPolicy.COMMUNICATIONS_ATTACHMENT,
    ),
)

COMMUNICATIONS_WRITE_PATTERNS: tuple[str, ...] = (
    r"/desktop/v1/communications/sources/lookup",
    r"/desktop/v1/communications/access-review",
    r"/desktop/v1/communications/articles",
    rf"/desktop/v1/communications/articles/{UUID}/revisions",
    rf"/desktop/v1/communications/articles/{UUID}/records",
    rf"/desktop/v1/communications/articles/{UUID}/review",
    rf"/desktop/v1/communications/articles/{UUID}/approval",
    rf"/desktop/v1/communications/articles/{UUID}/schedule",
    rf"/desktop/v1/communications/articles/{UUID}/attachments",
    rf"/desktop/v1/communications/articles/{UUID}/attachments/{UUID}/remove",
)

# Department proxy routes (Utilities, Library, Elections, Safety).
DEPARTMENT_ROUTES: tuple[tuple[str, str, str, Access, QueryPolicy], ...] = (
    ("GET", r"/desktop/v1/utilities/policies", UTILITIES, Access.READ, QueryPolicy.NONE),
    ("POST", r"/desktop/v1/utilities/policies", UTILITIES, Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"/desktop/v1/utilities/requests/{UUID}", UTILITIES, Access.READ,
     QueryPolicy.NONE),
    ("POST", rf"/desktop/v1/utilities/requests/{UUID}/(?:draft|approve|retry)",
     UTILITIES, Access.WRITE, QueryPolicy.NONE),
    ("GET", r"/desktop/v1/library/items", LIBRARY, Access.READ, QueryPolicy.NONE),
    ("POST", r"/desktop/v1/library/items", LIBRARY, Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"/desktop/v1/library/items/{UUID}", LIBRARY, Access.READ,
     QueryPolicy.REVISION),
    ("GET", rf"/desktop/v1/library/items/{UUID}/source", LIBRARY, Access.READ,
     QueryPolicy.REVISION),
    ("POST", rf"/desktop/v1/library/items/{UUID}/(?:revisions|approval|receipts)",
     LIBRARY, Access.WRITE, QueryPolicy.NONE),
    ("GET", r"/desktop/v1/elections/items", ELECTIONS, Access.READ, QueryPolicy.NONE),
    ("POST", r"/desktop/v1/elections/items", ELECTIONS, Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"/desktop/v1/elections/items/{UUID}", ELECTIONS, Access.READ,
     QueryPolicy.REVISION),
    ("GET", rf"/desktop/v1/elections/items/{UUID}/source", ELECTIONS, Access.READ,
     QueryPolicy.REVISION),
    ("POST", rf"/desktop/v1/elections/items/{UUID}/(?:revisions|approval|receipts)",
     ELECTIONS, Access.WRITE, QueryPolicy.NONE),
    ("GET", r"/desktop/v1/elections/settings", ELECTIONS, Access.READ, QueryPolicy.NONE),
    ("POST", r"/desktop/v1/elections/settings", ELECTIONS, Access.WRITE, QueryPolicy.NONE),
    ("GET", r"/desktop/v1/safety/items", SAFETY, Access.READ, QueryPolicy.NONE),
    ("POST", r"/desktop/v1/safety/items", SAFETY, Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"/desktop/v1/safety/items/{UUID}", SAFETY, Access.READ,
     QueryPolicy.REVISION),
    ("GET", rf"/desktop/v1/safety/items/{UUID}/source", SAFETY, Access.READ,
     QueryPolicy.REVISION),
    ("GET", rf"/desktop/v1/safety/items/{UUID}/audit", SAFETY, Access.READ,
     QueryPolicy.NONE),
    ("GET", r"/desktop/v1/safety/audit/verify", SAFETY, Access.READ, QueryPolicy.NONE),
    ("POST", rf"/desktop/v1/safety/items/{UUID}/(?:revisions|approval|publish|retraction)",
     SAFETY, Access.WRITE, QueryPolicy.NONE),
)

# Parks proxy routes.  The root and the fixed data root are kept apart so the
# staff policy and the data policy stay separate.
PARKS_ROOT = "/desktop/v1/parks"
PARKS_DATA_ROOT = "/desktop/v1/municipal-staff/data/parks"

_CATALOG_KIND = r"(?:resource|program)"
_RECORD_KIND = r"(?:resource|program|booking|registration)"
_NOTIFICATION_KIND = r"(?:booking|registration)"

PARKS_ROUTES: tuple[tuple[str, str, Access, QueryPolicy], ...] = (
    # Catalog
    ("GET", rf"{PARKS_ROOT}/catalog/{_CATALOG_KIND}", Access.READ,
     QueryPolicy.PARKS_CATALOG_LIST),
    ("POST", rf"{PARKS_ROOT}/catalog/{_CATALOG_KIND}", Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/catalog/{_CATALOG_KIND}/{UUID}", Access.READ,
     QueryPolicy.PARKS_CATALOG_GET),
    ("PUT", rf"{PARKS_ROOT}/catalog/{_CATALOG_KIND}/{UUID}", Access.WRITE,
     QueryPolicy.NONE),
    # Resource closures
    ("GET", rf"{PARKS_ROOT}/resources/{UUID}/closures", Access.READ, QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/resources/{UUID}/closures", Access.WRITE, QueryPolicy.NONE),
    ("DELETE", rf"{PARKS_ROOT}/resources/{UUID}/closures/{UUID}", Access.WRITE,
     QueryPolicy.NONE),
    # Households and participants
    ("POST", rf"{PARKS_ROOT}/households", Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/households", Access.READ, QueryPolicy.PARKS_HOUSEHOLD_SEARCH),
    ("GET", rf"{PARKS_ROOT}/households/{UUID}", Access.READ, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/households/{UUID}/participants", Access.READ,
     QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/participants", Access.WRITE, QueryPolicy.NONE),
    ("PUT", rf"{PARKS_ROOT}/participants/{UUID}", Access.WRITE, QueryPolicy.NONE),
    # Bookings and availability
    ("GET", rf"{PARKS_ROOT}/bookings", Access.READ, QueryPolicy.PARKS_BOOKING_LIST),
    ("POST", rf"{PARKS_ROOT}/bookings", Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/bookings/{UUID}", Access.READ, QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/bookings/{UUID}/transition", Access.WRITE, QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/bookings/{UUID}/reschedule", Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/resources/{UUID}/availability", Access.READ,
     QueryPolicy.PARKS_AVAILABILITY),
    # Sessions and registrations
    ("GET", rf"{PARKS_ROOT}/sessions", Access.READ, QueryPolicy.PARKS_SESSION_LIST),
    ("POST", rf"{PARKS_ROOT}/sessions", Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/sessions/{UUID}", Access.READ, QueryPolicy.NONE),
    ("PUT", rf"{PARKS_ROOT}/sessions/{UUID}", Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/sessions/{UUID}/roster", Access.READ, QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/registrations", Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/registrations/{UUID}", Access.READ, QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/registrations/{UUID}/cancel", Access.WRITE, QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/registrations/{UUID}/check-in", Access.WRITE,
     QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/households/{UUID}/registrations", Access.READ,
     QueryPolicy.NONE),
    # Finance, payments, reconciliation, checkout, notifications
    ("GET", rf"{PARKS_ROOT}/obligations/{UUID}", Access.READ, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/obligations/{UUID}/receipt", Access.READ, QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/obligations/{UUID}/offline-payment", Access.WRITE,
     QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/obligations/{UUID}/offline-refund", Access.WRITE,
     QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/reconciliation", Access.READ, QueryPolicy.PARKS_RECONCILIATION),
    ("POST", rf"{PARKS_ROOT}/refunds", Access.WRITE, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/refunds/{UUID}", Access.READ, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/checkouts/{UUID}", Access.READ, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/notifications/{_NOTIFICATION_KIND}/{UUID}", Access.READ,
     QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/settings/payments", Access.READ, QueryPolicy.NONE),
    ("PUT", rf"{PARKS_ROOT}/settings/payments", Access.WRITE, QueryPolicy.NONE),
    # Private archives and attachment metadata.  Attachment content is served
    # by a separate binary forwarder and is intentionally not listed.
    ("POST", rf"{PARKS_ROOT}/archives/{_RECORD_KIND}/{UUID}/preview", Access.WRITE,
     QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/archives/{_RECORD_KIND}/{UUID}/records", Access.WRITE,
     QueryPolicy.NONE),
    ("POST", rf"{PARKS_ROOT}/attachments/{_RECORD_KIND}/{UUID}", Access.WRITE,
     QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/attachments/{_RECORD_KIND}/{UUID}", Access.READ,
     QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/reports/aggregate", Access.READ, QueryPolicy.NONE),
    # Maintenance links
    ("POST", rf"{PARKS_ROOT}/resources/{UUID}/maintenance", Access.WRITE,
     QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/resources/{UUID}/maintenance", Access.READ, QueryPolicy.NONE),
    ("GET", rf"{PARKS_ROOT}/maintenance/{UUID}", Access.READ, QueryPolicy.NONE),
)

PARKS_DATA_ROUTES: tuple[tuple[str, str, Access, QueryPolicy], ...] = (
    ("GET", PARKS_DATA_ROOT, Access.READ, QueryPolicy.NONE),
    ("GET", rf"{PARKS_DATA_ROOT}/revisions/{UUID}", Access.READ, QueryPolicy.NONE),
    ("POST", rf"{PARKS_DATA_ROOT}/preview", Access.WRITE, QueryPolicy.NONE),
    ("POST", rf"{PARKS_DATA_ROOT}/publish", Access.WRITE, QueryPolicy.NONE),
)


# --- Modules with no workstation route today ------------------------------
#
# Every staff-facing department module is accounted for here.  A module whose
# routes are registered above is reachable from a staff workstation through the
# shared staff gateway; the modules below are not: their routers are served by
# the city host only, and the gateway answers "only available on the city host"
# for their paths.  Listing them with a reason keeps the omission deliberate so
# the coverage test can catch a module that is silently left out.

HOST_ONLY_REASON = "no workstation route today"

HOST_ONLY_MODULES: tuple[tuple[str, str], ...] = (
    ("townlight_access", HOST_ONLY_REASON),
    ("townlight_boards", HOST_ONLY_REASON),
    ("townlight_budget", HOST_ONLY_REASON),
    ("townlight_code", HOST_ONLY_REASON),
    ("townlight_contracts", HOST_ONLY_REASON),
    ("townlight_data", HOST_ONLY_REASON),
    ("townlight_grants", HOST_ONLY_REASON),
    ("townlight_inspections", HOST_ONLY_REASON),
    ("townlight_notice", HOST_ONLY_REASON),
    ("townlight_permitting", HOST_ONLY_REASON),
    ("townlight_planning", HOST_ONLY_REASON),
    ("townlight_procurement", HOST_ONLY_REASON),
    ("townlight_zoning", HOST_ONLY_REASON),
)


def build_default_registry() -> WorkstationRouteRegistry:
    # Records, meetings and portal reads share READ_PATTERNS, but each route
    # carries the module that owns it.
    registry = WorkstationRouteRegistry()
    for pattern in READ_PATTERNS:
        if pattern.startswith(
            ("/desktop/v1/records-state", "/desktop/v1/requests", "/desktop/v1/records-")
        ):
            module = RECORDS
        else:
            module = MEETINGS
        if pattern.endswith("/selections"):
            policy = QueryPolicy.PORTAL_SELECTION
        elif pattern in (
            r"/desktop/v1/records-requests",
            r"/desktop/v1/records-notifications",
            r"/desktop/v1/records-publications",
            r"/desktop/v1/records-audit",
            r"/desktop/v1/records-search",
        ):
            policy = QueryPolicy.RECORDS_PAGE
        else:
            policy = QueryPolicy.NONE
        registry.register(WorkstationRoute("GET", pattern, module, Access.READ, policy))

    for pattern in WRITE_PATTERNS:
        if pattern.startswith("/desktop/v1/requests"):
            module = RECORDS
        else:
            module = MEETINGS
        registry.register(WorkstationRoute("POST", pattern, module, Access.WRITE))

    registry.register(WorkstationRoute(
        "GET", COUNCIL_FILE_PATTERN, MEETINGS, Access.READ, QueryPolicy.COUNCIL_FILE))
    registry.register(WorkstationRoute(
        "GET", RECORDS_DOWNLOAD_PATTERN, RECORDS, Access.READ))
    for pattern in RECORDS_UPLOAD_PATTERNS:
        registry.register(WorkstationRoute("POST", pattern, RECORDS, Access.WRITE))

    for pattern, policy in SERVICE_REQUEST_READ_PATTERNS:
        registry.register(WorkstationRoute(
            "GET", pattern, SERVICE_REQUESTS, Access.READ, policy))
    for pattern in SERVICE_REQUEST_WRITE_PATTERNS:
        registry.register(WorkstationRoute(
            "POST", pattern, SERVICE_REQUESTS, Access.WRITE))

    for pattern, policy in COMMUNICATIONS_READ_PATTERNS:
        registry.register(WorkstationRoute(
            "GET", pattern, COMMUNICATIONS, Access.READ, policy))
    for pattern in COMMUNICATIONS_WRITE_PATTERNS:
        registry.register(WorkstationRoute(
            "POST", pattern, COMMUNICATIONS, Access.WRITE))

    for method, pattern, module, access, policy in DEPARTMENT_ROUTES:
        registry.register(WorkstationRoute(method, pattern, module, access, policy))
    for method, pattern, access, policy in PARKS_ROUTES:
        registry.register(WorkstationRoute(method, pattern, PARKS, access, policy))
    for method, pattern, access, policy in PARKS_DATA_ROUTES:
        registry.register(WorkstationRoute(method, pattern, PARKS_DATA, access, policy))
    return registry


WORKSTATION_ROUTES = build_default_registry()


def _unique_pairs(pairs: list[tuple[str, str]]) -> bool:
    keys = [key for key, _ in pairs]
    return len(keys) == len(set(keys))


_BAD_PERCENT_RE = re.compile(r"%(?![0-9a-fA-F]{2})")
_INT_RE = re.compile(r"[0-9]+")


def strict_query_pairs(query: str) -> list[tuple[str, str]] | None:
    """Strictly parse a raw proxy query string, or None when it is malformed."""
    if query == "":
        return []
    if query.startswith("?") or "#" in query or _BAD_PERCENT_RE.search(query):
        return None
    try:
        return parse_qsl(
            query,
            keep_blank_values=True,
            strict_parsing=True,
            encoding="utf-8",
            errors="strict",
        )
    except (UnicodeError, ValueError):
        return None


def _proxy_values(
    pairs: list[tuple[str, str]], allowed: frozenset[str]
) -> dict[str, str] | None:
    parsed: dict[str, str] = {}
    for key, value in pairs:
        if key not in allowed or key in parsed:
            return None
        parsed[key] = value
    return parsed


def _bounded_int(value: str, minimum: int, maximum: int | None = None) -> bool:
    if _INT_RE.fullmatch(value) is None:
        return False
    number = int(value)
    if number < minimum:
        return False
    return maximum is None or number <= maximum


def _boolean(value: str) -> bool:
    return value in {"true", "false"}


def _canonical_uuid(value: str) -> bool:
    return re.fullmatch(UUID, value) is not None


def _aware_iso(value: str) -> bool:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def query_allowed(route: WorkstationRoute, query: str, pairs: list[tuple[str, str]]) -> bool:
    """Return True when the route accepts this query string exactly."""
    policy = route.query
    if policy is QueryPolicy.ANY:
        return True
    if policy is QueryPolicy.NONE:
        return not query
    if policy is QueryPolicy.PORTAL_SELECTION:
        return not query or re.fullmatch(rf"request_id={UUID}", query) is not None
    if policy is QueryPolicy.COUNCIL_FILE:
        parameters = dict(pairs)
        return (len(pairs) == 3
                and re.fullmatch(r"[0-9a-f]{64}", parameters.get("manifest_sha256", "")) is not None
                and re.fullmatch(r"[0-9]{1,16}", parameters.get("offset", "")) is not None
                and parameters.get("approved") in {"true", "false"})
    if policy is QueryPolicy.SERVICE_REQUEST_LIST:
        values = dict(pairs)
        return (_unique_pairs(pairs)
                and {key for key, _ in pairs} <= {"department", "state", "offset", "limit"}
                and all(re.fullmatch(r"[0-9]{1,9}", value)
                        for key, value in pairs if key in {"offset", "limit"})
                and all(1 <= len(value) <= (255 if key == "department" else 32)
                        for key, value in pairs if key in {"department", "state"})
                and 0 <= int(values.get("offset", "0")) <= 10**9
                and 1 <= int(values.get("limit", "100")) <= 200)
    if policy is QueryPolicy.SERVICE_REQUEST_CATEGORIES:
        return (_unique_pairs(pairs)
                and {key for key, _ in pairs} <= {"include_inactive"}
                and dict(pairs).get("include_inactive") in {None, "true", "false"})
    if policy is QueryPolicy.COMMUNICATIONS_LIST:
        values = dict(pairs)
        return (_unique_pairs(pairs)
                and {key for key, _ in pairs} <= {"state", "limit", "offset"}
                and all(re.fullmatch(r"[A-Za-z0-9_-]{1,32}", value)
                        for key, value in pairs if key == "state")
                and all(re.fullmatch(r"[0-9]{1,9}", value)
                        for key, value in pairs if key in {"offset", "limit"})
                and 0 <= int(values.get("offset", "0")) <= 10**7
                and 1 <= int(values.get("limit", "100")) <= 200)
    if policy is QueryPolicy.COMMUNICATIONS_ATTACHMENT:
        return (_unique_pairs(pairs)
                and {key for key, _ in pairs} <= {"revision"}
                and all(re.fullmatch(r"[1-9][0-9]*", value)
                        for key, value in pairs if key == "revision"))
    if policy is QueryPolicy.REVISION:
        if not pairs:
            return query == ""
        if len(pairs) != 1:
            return False
        key, value = pairs[0]
        if key != "revision" or _INT_RE.fullmatch(value) is None:
            return False
        return 1 <= int(value) <= 2147483647
    if policy is QueryPolicy.PARKS_CATALOG_LIST:
        values = _proxy_values(pairs, frozenset({"public_only", "limit", "offset"}))
        if values is None:
            return False
        if "public_only" in values and not _boolean(values["public_only"]):
            return False
        if "limit" in values and not _bounded_int(values["limit"], 1, 200):
            return False
        return not ("offset" in values and not _bounded_int(values["offset"], 0))
    if policy is QueryPolicy.PARKS_CATALOG_GET:
        values = _proxy_values(pairs, frozenset({"public_only"}))
        if values is None:
            return False
        return not ("public_only" in values and not _boolean(values["public_only"]))
    if policy is QueryPolicy.PARKS_HOUSEHOLD_SEARCH:
        values = _proxy_values(pairs, frozenset({"search", "limit", "offset"}))
        if values is None:
            return False
        if "search" not in values or not 1 <= len(values["search"]) <= 200:
            return False
        if "limit" in values and not _bounded_int(values["limit"], 1, 100):
            return False
        return not ("offset" in values and not _bounded_int(values["offset"], 0))
    if policy is QueryPolicy.PARKS_BOOKING_LIST:
        values = _proxy_values(
            pairs, frozenset({"resource_id", "household_id", "limit", "offset"}))
        if values is None:
            return False
        for key in ("resource_id", "household_id"):
            if key in values and not _canonical_uuid(values[key]):
                return False
        if "limit" in values and not _bounded_int(values["limit"], 1, 200):
            return False
        return not ("offset" in values and not _bounded_int(values["offset"], 0))
    if policy is QueryPolicy.PARKS_AVAILABILITY:
        values = _proxy_values(pairs, frozenset({"start", "end"}))
        if values is None:
            return False
        if "start" not in values or "end" not in values:
            return False
        return _aware_iso(values["start"]) and _aware_iso(values["end"])
    if policy is QueryPolicy.PARKS_SESSION_LIST:
        values = _proxy_values(
            pairs, frozenset({"program_id", "public_only", "limit", "offset"}))
        if values is None:
            return False
        if "program_id" in values and not _canonical_uuid(values["program_id"]):
            return False
        if "public_only" in values and not _boolean(values["public_only"]):
            return False
        if "limit" in values and not _bounded_int(values["limit"], 1, 200):
            return False
        return not ("offset" in values and not _bounded_int(values["offset"], 0))
    if policy is QueryPolicy.PARKS_RECONCILIATION:
        values = _proxy_values(pairs, frozenset({"limit", "offset"}))
        if values is None:
            return False
        if "limit" in values and not _bounded_int(values["limit"], 1, 100):
            return False
        return not ("offset" in values and not _bounded_int(values["offset"], 0))
    if policy is QueryPolicy.RECORDS_PAGE:
        values = _proxy_values(pairs, frozenset({"limit", "cursor", "q"}))
        if values is None:
            return False
        if "limit" in values and not _bounded_int(values["limit"], 1, 100):
            return False
        if "cursor" in values and re.fullmatch(r"[A-Za-z0-9_-]{1,1000}", values["cursor"]) is None:
            return False
        if "q" in values and len(values["q"]) > 200:
            return False
        if route.pattern == r"/desktop/v1/records-search" and not values.get("q", "").strip():
            return False
        return True
    raise ValueError(f"Unknown query policy: {policy}")


def query_pairs(query: str) -> list[tuple[str, str]]:
    """Parse a raw query string the same way Starlette's query_params does."""
    return parse_qsl(query, keep_blank_values=True)
