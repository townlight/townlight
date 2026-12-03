# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Exact staff-route policy for the desktop Parks proxy.

The approved Parks and Parks data routes live in the one workstation route
registry.  This module asks that registry; every allow and deny result is the
one the old per-module lists gave.
"""

from __future__ import annotations

from townlight_runtime.workstation_routes import (
    PARKS,
    PARKS_DATA,
    WORKSTATION_ROUTES,
    query_allowed,
    strict_query_pairs,
)


def _matches(module: str, method: str, path: str, query: str) -> bool:
    route = WORKSTATION_ROUTES.match(method, path)
    if route is None or route.module != module:
        return False
    pairs = strict_query_pairs(query)
    if pairs is None:
        return False
    return query_allowed(route, query, pairs)


def parks_route(method: str, path: str, query: str) -> bool:
    """Return true only for an exact supplied Parks staff route."""
    return _matches(PARKS, method, path, query)


def parks_data_route(method: str, path: str, query: str) -> bool:
    """Return true only for an exact fixed Parks data route."""
    return _matches(PARKS_DATA, method, path, query)
