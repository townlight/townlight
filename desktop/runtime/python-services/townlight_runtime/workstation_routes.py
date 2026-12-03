# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""One declarative list of the routes a staff workstation may call.

The shared staff gateway asks this registry instead of keeping its own
regular expressions.  Each route names the method, the exact path pattern,
the module that owns it, whether it reads or writes, and which query string
policy it accepts.  Department and Parks proxy routes are not listed here
yet; later changes move them into the same list.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from functools import cache
from re import Match, Pattern
from urllib.parse import parse_qsl

UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"

RECORDS = "townlight_records"
MEETINGS = "townlight_meetings"
SERVICE_REQUESTS = "townlight_311"
COMMUNICATIONS = "townlight_comms"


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
    rf"/desktop/v1/portal/publications/{UUID}/packet/withdraw",
    rf"/desktop/v1/portal/publications/{UUID}/recording/withdraw",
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


def build_default_registry() -> WorkstationRouteRegistry:
    # Records, meetings and portal reads share READ_PATTERNS, but each route
    # carries the module that owns it.
    registry = WorkstationRouteRegistry()
    for pattern in READ_PATTERNS:
        if pattern.startswith(("/desktop/v1/records-state", "/desktop/v1/requests")):
            module = RECORDS
        else:
            module = MEETINGS
        policy = (QueryPolicy.PORTAL_SELECTION if pattern.endswith("/selections")
                  else QueryPolicy.NONE)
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
    return registry


WORKSTATION_ROUTES = build_default_registry()


def _unique_pairs(pairs: list[tuple[str, str]]) -> bool:
    keys = [key for key, _ in pairs]
    return len(keys) == len(set(keys))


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
    raise ValueError(f"Unknown query policy: {policy}")


def query_pairs(query: str) -> list[tuple[str, str]]:
    """Parse a raw query string the same way Starlette's query_params does."""
    return parse_qsl(query, keep_blank_values=True)
