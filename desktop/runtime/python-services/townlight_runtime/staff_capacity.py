# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Size the shared city host's Records database pool for many staff at once.

Records creates its async engine at import with ``pool_size=10`` and
``max_overflow=20``: at most 30 database connections for the whole process.
One city host is expected to serve 50 to 100 signed-in staff at once (the
"one copy" rule), so 30 connections is the ceiling a load test hits first:
requests queue at the pool and the slowest requests wait behind it.

The runtime owns the capacity of the shared host, so it replaces the pool
with a larger, explicitly bounded one. The bound stays well below
PostgreSQL's ``max_connections`` (checked at startup) so the pool can never
exhaust the server, and the size and overflow can be tuned through the
environment without editing Records.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

DEFAULT_POOL_SIZE = 40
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

    engine = create_engine(database_url, pool_pre_ping=False)
    try:
        with engine.connect() as connection:
            return int(connection.execute(text("SHOW max_connections")).scalar() or 100)
    except Exception:  # noqa: BLE001 - startup must not die if the probe fails
        return 100
    finally:
        engine.dispose()


def apply_staff_db_pool(
    settings: PoolSettings | None = None,
    *,
    database_url: str | None = None,
) -> PoolSettings:
    """Replace Records' 30-connection engine with the shared-host pool.

    Records' routes resolve their session factory through
    ``townlight_records.database.async_session_maker`` at call time, so
    replacing that module attribute is enough for every mounted route. The
    audit middleware imported the factory by value, so that reference is
    updated too.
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
    return settings
