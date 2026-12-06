"""Database migration runner for the Townlight Windows local runtime."""

from __future__ import annotations

import importlib
import os
from pathlib import Path

from alembic import command
from alembic.config import Config

from townlight_runtime.authority_scope import authority_scope_id
from townlight_runtime.services import _product_profile, _profile_root, _set_local_defaults


def _sync_database_url(url: str) -> str:
    sync_url = (
        url.replace("postgresql+asyncpg", "postgresql+psycopg2")
        .replace("postgres+asyncpg", "postgresql+psycopg2")
        .replace("postgresql://", "postgresql+psycopg2://", 1)
        .replace("postgres://", "postgresql+psycopg2://", 1)
    )
    return sync_url


def _package_root(package_name: str) -> Path:
    package = importlib.import_module(package_name)
    package_file = getattr(package, "__file__", None)
    if not package_file:
        raise RuntimeError(f"Could not resolve package path for {package_name}")
    return Path(package_file).resolve().parent


def _run_alembic(label: str, config_path: Path, script_location: Path, database_url: str) -> None:
    if not config_path.is_file():
        raise RuntimeError(f"{label} migration config is missing: {config_path}")
    if not script_location.is_dir():
        raise RuntimeError(f"{label} migration scripts are missing: {script_location}")
    cfg = Config(str(config_path))
    cfg.set_main_option("script_location", str(script_location))
    cfg.set_main_option("sqlalchemy.url", database_url)
    previous_database_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    try:
        print(f"{label}: migration starting", flush=True)
        command.upgrade(cfg, "head")
        print(f"{label}: migration complete", flush=True)
    finally:
        if previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_database_url


def upgrade_all() -> None:
    _set_local_defaults()
    scope_id = authority_scope_id(_profile_root())
    os.environ.setdefault("AUTHORITY_SCOPE_ID", scope_id)
    profile = _product_profile()
    database_url = os.environ["DATABASE_URL"]

    async def _backfill_department_grants() -> int:
        """Bring the Core grant ledger equal to current Records department access."""

        from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

        from townlight_records.auth.department_grant_sync import (
            sync_all_department_grants,
        )

        async_url = (
            database_url.replace("postgresql+psycopg2", "postgresql+asyncpg")
            .replace("postgres+psycopg2", "postgresql+asyncpg")
        )
        if async_url.startswith("postgresql://"):
            async_url = "postgresql+asyncpg://" + async_url[len("postgresql://") :]
        elif async_url.startswith("postgres://"):
            async_url = "postgresql+asyncpg://" + async_url[len("postgres://") :]
        engine = create_async_engine(async_url)
        try:
            async with AsyncSession(engine) as session:
                count = await sync_all_department_grants(
                    session,
                    scope_id=scope_id,
                    recorded_by="townlight-upgrade",
                )
                await session.commit()
                return count
        finally:
            await engine.dispose()

    runtime_root = Path(__file__).resolve().parent
    core_root = _package_root("townlight_core") / "migrations"
    records_root = runtime_root / "townlight_records_alembic"

    sync_url = _sync_database_url(database_url)
    from sqlalchemy import create_engine

    from townlight_runtime.database_identity import establish
    identity_engine = create_engine(sync_url)
    try:
        establish(identity_engine)
    finally:
        identity_engine.dispose()
    _run_alembic("Townlight Core", core_root / "alembic.ini", core_root, sync_url)
    _run_alembic(
        "Townlight Records",
        records_root / "alembic.ini",
        records_root / "alembic",
        database_url,
    )
    import asyncio

    synced_users = asyncio.run(_backfill_department_grants())
    print(
        f"Townlight Records: department grant ledger synced for {synced_users} users",
        flush=True,
    )
    if profile in {"city-core", "meetings-beta", "zoning-beta", "planning-preview", "permitting-preview", "inspections-preview"}:
        clerk_root = _package_root("townlight_meetings") / "migrations"
        _run_alembic("Townlight Meetings", clerk_root / "alembic.ini", clerk_root, sync_url)
    if profile in {"city-core", "zoning-beta", "planning-preview", "permitting-preview", "inspections-preview"}:
        code_root = _package_root("townlight_code") / "migrations"
        _run_alembic("Townlight Code", code_root / "alembic.ini", code_root, sync_url)

    # Townlight Access is part of Records beta. Its constructor performs an idempotent
    # CREATE SCHEMA/create_all bootstrap; failure must fail the release runtime migration.
    from townlight_access.access_review import AccessibilityReviewRepository

    repository = AccessibilityReviewRepository(db_url=sync_url)
    from townlight_runtime.access_bridge import ensure_native_schema
    try:
        ensure_native_schema(repository.engine)
        from townlight_notice.workflow import NoticeWorkflow
        NoticeWorkflow(repository.engine)
        from townlight_runtime.records_import_store import ensure_schema
        ensure_schema(repository.engine)
        from townlight_runtime.native_accounts import metadata as account_metadata
        account_metadata.create_all(repository.engine)
        if profile in {"city-core", "zoning-beta", "planning-preview", "permitting-preview", "inspections-preview"}:
            from townlight_runtime.code_meetings import (
                ensure_schema as ensure_connections,
            )
            ensure_connections(repository.engine)
    finally:
        repository.engine.dispose()
    print("Townlight Access: schema ensured (townlight_access-windows-local-state-v1)")
    if profile in {"zoning-beta", "planning-preview", "permitting-preview", "inspections-preview"}:
        zoning_root = _package_root("townlight_zoning") / "migrations"
        _run_alembic("Townlight Zoning", zoning_root / "alembic.ini", zoning_root, sync_url)
    if profile in {"planning-preview", "permitting-preview", "inspections-preview"}:
        from townlight_planning.migrations import source_engine, upgrade
        engine = source_engine(sync_url)
        try:
            upgrade(engine)
        finally:
            engine.dispose()
        print("Townlight Planning: schema migrated (townlight_planning_0004)")

    if profile in {"permitting-preview", "inspections-preview"}:
        from townlight_permitting.migrations import source_engine, upgrade
        engine = source_engine(sync_url)
        try:
            upgrade(engine)
        finally:
            engine.dispose()
        print("Townlight Permitting: schema migrated (townlight_permitting_0001)")

    if profile == "inspections-preview":
        from townlight_311.migrations import upgrade as upgrade_311
        from townlight_budget.adoption import ensure_budget_schema
        from townlight_grants.grant_cases import ensure_grants_schema

        from townlight_runtime import (
            parks_data_model,  # noqa: F401
            service_request_data_model,  # noqa: F401
        )
        from townlight_runtime.data_staff import ensure_data_schema
        from townlight_runtime.municipal_staff import ensure_schema
        staff_engine = create_engine(sync_url)
        try:
            ensure_schema(staff_engine)
            ensure_data_schema(staff_engine)
            ensure_budget_schema(staff_engine)
            ensure_grants_schema(staff_engine)
            upgrade_311(staff_engine)
            from townlight_comms.migrations import upgrade as upgrade_comms
            upgrade_comms(staff_engine)
            from townlight_parks.migrations import upgrade as upgrade_parks
            upgrade_parks(staff_engine)
        finally:
            staff_engine.dispose()
        from townlight_inspections.migrations import source_engine, upgrade
        engine = source_engine(sync_url)
        try:
            upgrade(engine)
        finally:
            engine.dispose()
        print("Townlight Inspections: schema migrated (townlight_inspections_0001)")


def main() -> int:
    upgrade_all()
    print("Townlight product database migrations verified", flush=True)
    return 0


if __name__ == "__main__":
    os._exit(main())
