# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Staff-route policy for department-scoped desktop proxy forwarding.

The approved Utilities, Library and Elections routes live in the one
workstation route registry.  This module asks that registry and keeps only
the forwarding code.
"""

from __future__ import annotations

from townlight_runtime.workstation_routes import (
    DEPARTMENT_MODULES,
    WORKSTATION_ROUTES,
    query_allowed,
    strict_query_pairs,
)


def department_route(method: str, path: str, query: str) -> str | None:
    """Return the required technical module id for an exact approved route."""
    if not isinstance(method, str) or not isinstance(path, str) or not isinstance(query, str):
        return None
    if "?" in path or "#" in path:
        return None
    route = WORKSTATION_ROUTES.match(method, path)
    if route is None or route.module not in DEPARTMENT_MODULES:
        return None
    pairs = strict_query_pairs(query)
    if pairs is None or not query_allowed(route, query, pairs):
        return None
    return route.module
