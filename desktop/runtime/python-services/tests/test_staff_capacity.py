# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The city host installs one bounded Records pool for every staff session.

These are configuration tests, not load tests. P2-S10I measured a larger
40 + 20 default against Records' 10 + 20 and found it did not cut the
100-staff p95 (it made the save tail worse), so the default stays at
Records' values. These tests prove the default does not regress, that the
environment can still size the pool without exceeding ``max_connections``,
that the size probe cannot stop startup, and that every module holding a
session factory or engine is rebound to the one new pool.
"""

from __future__ import annotations

import importlib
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
    postgres_max_connections,
    resolve_pool_settings,
)

ASYNC_TEST_URL = "postgresql+asyncpg://staff:staff@127.0.0.1:1/staff"


def test_default_pool_matches_records_import_pool_and_does_not_grow():
    settings = resolve_pool_settings(max_connections=100, environ={})

    # Records' import-time pool is 10 + 20. P2-S10I found a larger default did
    # not improve the 100-staff tail, so the default must not exceed it.
    assert DEFAULT_POOL_SIZE == 10
    assert DEFAULT_MAX_OVERFLOW == 20
    assert settings == PoolSettings(pool_size=10, max_overflow=20)
    assert settings.total == 30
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


def test_probe_falls_back_when_the_dialect_is_unknown():
    # ``create_engine`` resolves the driver before connecting. A missing
    # psycopg2 (or any unknown driver) must not stop the city host.
    assert postgres_max_connections("postgresql+not_a_driver://u:p@127.0.0.1:1/db") == 100


def test_probe_falls_back_for_a_non_postgres_url():
    # A non-PostgreSQL URL builds an engine but cannot run SHOW.
    assert postgres_max_connections("sqlite://") == 100


@pytest.fixture()
def restore_records_engine():
    from townlight_records import database as records_database
    from townlight_records.audit import middleware as audit_middleware

    # Import the by-value holders before apply, so the test proves rebinding
    # rather than relying on import order.
    records_main = importlib.import_module("townlight_records.main")
    department_sources = importlib.import_module(
        "townlight_runtime.communications_department_sources"
    )

    original = (
        records_database.engine,
        records_database.async_session_maker,
        audit_middleware.async_session_maker,
        records_main.engine,
        department_sources.async_session_maker,
    )
    try:
        yield records_database, audit_middleware, records_main, department_sources
    finally:
        (
            records_database.engine,
            records_database.async_session_maker,
            audit_middleware.async_session_maker,
            records_main.engine,
            department_sources.async_session_maker,
        ) = original


def test_applied_engine_uses_the_configured_pool(restore_records_engine):
    records_database, audit_middleware, _, _ = restore_records_engine

    applied = apply_staff_db_pool(
        PoolSettings(pool_size=12, max_overflow=8),
        database_url=ASYNC_TEST_URL,
    )

    assert applied == PoolSettings(pool_size=12, max_overflow=8)
    engine = records_database.engine
    assert engine.pool.size() == 12
    assert engine.pool._max_overflow == 8
    # Both session factories resolve to the new engine.
    assert records_database.async_session_maker.kw["bind"] is engine
    assert audit_middleware.async_session_maker is records_database.async_session_maker


def test_every_holder_of_the_old_pool_is_rebound(restore_records_engine):
    records_database, audit_middleware, records_main, department_sources = (
        restore_records_engine
    )
    old_engine = records_database.engine
    old_maker = department_sources.async_session_maker

    apply_staff_db_pool(PoolSettings(pool_size=12, max_overflow=8), database_url=ASYNC_TEST_URL)

    engine = records_database.engine
    maker = records_database.async_session_maker
    assert engine is not old_engine

    # Module-level by-value holders.
    assert records_main.engine is engine
    assert audit_middleware.async_session_maker is maker
    assert department_sources.async_session_maker is maker
    assert department_sources.async_session_maker is not old_maker

    # Call-time importers (audit.checkpoint_schedule, llm.context_manager,
    # records.main's lifespan) resolve ``townlight_records.database`` at call
    # time, so they see this attribute.
    from townlight_records.database import async_session_maker as current_maker

    assert current_maker is maker
