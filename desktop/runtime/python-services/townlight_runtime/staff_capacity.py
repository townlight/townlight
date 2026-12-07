# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Bound the shared city host's Records database pool without regressing it.

Records creates its async engine at import with ``pool_size=10`` and
``max_overflow=20``: at most 30 database connections for the whole process.

P2-S10I measured the P2-S10H 40 + 20 pool against those 10 + 20 defaults on
one build and one database, alternating A/B three times at 100 staff and
twice at 50 staff. The larger pool consistently improved list and detail
p95 but worsened the save p95 in all three 100-staff pairs (saves serialize
on the audit tail row lock), so overall p95 did not improve and one run hit
a 30 s save timeout. The default therefore stays at Records' 10 + 20: the
shared host gains nothing reliable from a bigger default. Operators who
want to tune it can still raise it through the environment.

The safety parts stay: the requested size is clamped below the server's
``max_connections`` (read at startup, with a safe fallback), and every
module that captured a session factory or engine at import is rebound.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass

# Match Records' import-time pool exactly: P2-S10I found a larger default does
# not cut the 100-staff tail and makes the save tail worse.
DEFAULT_POOL_SIZE = 10
DEFAULT_MAX_OVERFLOW = 20
POOL_SIZE_ENV = "TOWNLIGHT_STAFF_DB_POOL_SIZE"
MAX_OVERFLOW_ENV = "TOWNLIGHT_STAFF_DB_MAX_OVERFLOW"
# Connections kept free for migration, readiness and operator sessions. The
# city host must never take a whole PostgreSQL server's connection budget.
CONNECTION_HEADROOM = 25


@dataclass(frozen=True)
class PoolSettings:
    """A resolved, bounded connection-pool configuration."""

    pool_size: int
    max_overflow: int

    @property
    def total(self) -> int:
        return self.pool_size + self.max_overflow


def _env_int(value: str | None, default: int, *, minimum: int) -> int:
    if value is None or not value.strip():
        return default
    try:
        parsed = int(value.strip())
    except ValueError:
        return default
    return parsed if parsed >= minimum else default


def resolve_pool_settings(
    *,
    max_connections: int = 100,
    environ: Mapping[str, str] | None = None,
) -> PoolSettings:
    """Return pool settings that fit under ``max_connections``.

    The requested size comes from the environment (or the defaults) and is
    clamped so ``pool_size + max_overflow`` never exceeds
    ``max_connections - CONNECTION_HEADROOM``. Overflow is reduced before
    size, because the base pool is what keeps steady-state staff requests
    from waiting.
    """

    env = os.environ if environ is None else environ
    size = _env_int(env.get(POOL_SIZE_ENV), DEFAULT_POOL_SIZE, minimum=1)
    overflow = _env_int(env.get(MAX_OVERFLOW_ENV), DEFAULT_MAX_OVERFLOW, minimum=0)

    limit = max(1, max_connections - CONNECTION_HEADROOM)
    if size > limit:
        size = limit
        overflow = 0
    if size + overflow > limit:
        overflow = max(0, limit - size)
    return PoolSettings(pool_size=size, max_overflow=overflow)


def postgres_max_connections(database_url: str) -> int:
    """Read the server's ``max_connections``; fall back to PostgreSQL's default."""

    from sqlalchemy import create_engine, text

    engine = None
    try:
        # ``create_engine`` is lazy but still resolves the driver, so it must
        # sit inside the try: a non-PostgreSQL URL or a missing psycopg2 must
        # fall back rather than stop the city host at startup.
        engine = create_engine(database_url, pool_pre_ping=False)
        with engine.connect() as connection:
            return int(connection.execute(text("SHOW max_connections")).scalar() or 100)
    except Exception:  # noqa: BLE001 - startup must not die if the probe fails
        return 100
    finally:
        if engine is not None:
            engine.dispose()


# Modules that captured a session factory or engine by value at import. The
# default path imports them after ``apply_staff_db_pool`` runs, but a future
# import-order change (or a test) can import one first; rebinding any module
# already in ``sys.modules`` keeps every holder on the same pool. A stale
# holder would open up to 30 more connections against ``max_connections``.
def _rebind_imported_holders(engine, maker) -> None:
    holders = (
        ("townlight_records.main", "engine", engine),
        (
            "townlight_runtime.communications_department_sources",
            "async_session_maker",
            maker,
        ),
    )
    for module_name, attribute, value in holders:
        module = sys.modules.get(module_name)
        if module is not None:
            setattr(module, attribute, value)


def apply_staff_db_pool(
    settings: PoolSettings | None = None,
    *,
    database_url: str | None = None,
) -> PoolSettings:
    """Install one explicitly bounded Records pool for the shared city host.

    Records' routes resolve their session factory through
    ``townlight_records.database.async_session_maker`` at call time, so
    replacing that module attribute covers every mounted route. The audit
    middleware imported the factory by value, and a couple of modules import
    it at call time or (defensively) before startup, so those references are
    updated too.

    An explicit ``settings`` argument is used by tests; otherwise the size is
    resolved from the environment and clamped to the server.
    """

    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from townlight_records import database as records_database

    url = database_url or records_database.settings.database_url
    if settings is None:
        sync_url = (
            url.replace("postgresql+asyncpg", "postgresql+psycopg2")
            .replace("postgres+asyncpg", "postgresql+psycopg2")
        )
        settings = resolve_pool_settings(
            max_connections=postgres_max_connections(sync_url)
        )

    engine = create_async_engine(
        url,
        echo=False,
        pool_size=settings.pool_size,
        max_overflow=settings.max_overflow,
        pool_pre_ping=True,
        pool_recycle=3600,
    )
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    records_database.engine = engine
    records_database.async_session_maker = maker

    from townlight_records.audit import middleware as audit_middleware

    audit_middleware.async_session_maker = maker
    _rebind_imported_holders(engine, maker)
    return settings
