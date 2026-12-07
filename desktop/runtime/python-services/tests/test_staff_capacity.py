# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The city host sizes its shared Records pool for 50-100 staff.

These are configuration tests, not load tests: they prove the pool Records
would use by default (10 + 20 = 30 connections) is replaced with a larger,
bounded one, that the bound stays under PostgreSQL's ``max_connections``,
and that every session factory the staff request path resolves at call time
points at the new engine.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("TESTING", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from townlight_runtime.staff_capacity import (  # noqa: E402
    CONNECTION_HEADROOM,
    DEFAULT_MAX_OVERFLOW,
    DEFAULT_POOL_SIZE,
    MAX_OVERFLOW_ENV,
    POOL_SIZE_ENV,
    PoolSettings,
    apply_staff_db_pool,
    resolve_pool_settings,
)


def test_default_pool_is_larger_than_records_import_pool_and_fits():
    settings = resolve_pool_settings(max_connections=100, environ={})

    assert settings.pool_size == DEFAULT_POOL_SIZE
    assert settings.max_overflow == DEFAULT_MAX_OVERFLOW
    # Records' import-time pool is 10 + 20. The city host must offer more.
    assert settings.total > 30
    assert settings.total <= 100 - CONNECTION_HEADROOM


def test_environment_can_size_the_pool_but_cannot_exhaust_postgres():
    settings = resolve_pool_settings(
        max_connections=100,
        environ={POOL_SIZE_ENV: "500", MAX_OVERFLOW_ENV: "500"},
    )

    assert settings.total == 100 - CONNECTION_HEADROOM
    assert settings.pool_size + settings.max_overflow < 100


def test_small_postgres_budget_shrinks_the_pool_instead_of_exceeding_it():
    settings = resolve_pool_settings(max_connections=40, environ={})

    assert settings.total <= 40 - CONNECTION_HEADROOM


def test_invalid_environment_values_fall_back_to_defaults():
    settings = resolve_pool_settings(
        max_connections=100,
        environ={POOL_SIZE_ENV: "not-a-number", MAX_OVERFLOW_ENV: "-5"},
    )

    assert settings.pool_size == DEFAULT_POOL_SIZE
    assert settings.max_overflow == DEFAULT_MAX_OVERFLOW


@pytest.fixture()
def restore_records_engine():
    from townlight_records import database as records_database
    from townlight_records.audit import middleware as audit_middleware

    original = (
        records_database.engine,
        records_database.async_session_maker,
        audit_middleware.async_session_maker,
    )
    try:
        yield records_database, audit_middleware
    finally:
        (
            records_database.engine,
            records_database.async_session_maker,
            audit_middleware.async_session_maker,
        ) = original


def test_applied_engine_uses_the_configured_pool(restore_records_engine):
    records_database, audit_middleware = restore_records_engine

    applied = apply_staff_db_pool(
        PoolSettings(pool_size=40, max_overflow=20),
        database_url="postgresql+asyncpg://staff:staff@127.0.0.1:1/staff",
    )

    assert applied == PoolSettings(pool_size=40, max_overflow=20)
    engine = records_database.engine
    assert engine.pool.size() == 40
    assert engine.pool._max_overflow == 20
    # Both session factories resolve to the new engine.
    assert records_database.async_session_maker.kw["bind"] is engine
    assert audit_middleware.async_session_maker is records_database.async_session_maker
