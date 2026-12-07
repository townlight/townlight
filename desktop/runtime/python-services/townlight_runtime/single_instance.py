# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Refuse to run a second Townlight city host against the same database.

The city host runs as exactly one copy.  A second copy would start its
background loops (publisher sender, email delivery, payments, park catalog and
others) before uvicorn fails to bind the port, so the guard has to take a
process-lifetime lock before the application lifespan starts any loop.

With PostgreSQL the guard holds one session-level advisory lock on a fixed
key.  When the database cannot be reached, the guard falls back to an OS file
lock on ``<profile>/config/runtime.lock`` so the city host still starts as one
copy on this machine.  Without a PostgreSQL URL it uses that file lock only.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

ADVISORY_KEY = 1_414_883_150  # "TOWN" as a 32-bit integer
LOCK_FILE_NAME = "runtime.lock"
BUSY_MESSAGE = "Another Townlight city host is already running for this database"
FALLBACK_MESSAGE = (
    "The PostgreSQL instance lock is not available; using the file lock "
    "for the one-copy guard"
)


class SingleInstanceError(RuntimeError):
    """Raised when another city host already holds the instance lock."""


def _sync_url(url: str) -> str:
    return (
        url.replace("postgresql+asyncpg", "postgresql+psycopg2")
        .replace("postgres+asyncpg", "postgresql+psycopg2")
        .replace("postgresql://", "postgresql+psycopg2://", 1)
        .replace("postgres://", "postgresql+psycopg2://", 1)
    )


def _profile_root(profile_root: Any = None) -> Path:
    if profile_root is not None:
        return Path(profile_root)
    explicit = os.environ.get("TOWNLIGHT_PROFILE_ROOT")
    if explicit:
        return Path(explicit)
    data_dir = os.environ.get("TOWNLIGHT_DATA_DIR")
    if data_dir:
        return Path(data_dir).parent
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "CivicSuite"
    return Path.home() / "AppData" / "Local" / "CivicSuite"


def _database_url(database_url: Any = None) -> str:
    if database_url is not None:
        return str(database_url).strip()
    return os.environ.get("DATABASE_URL", "").strip()


class InstanceLock:
    """A held instance lock.  ``release()`` frees it and is idempotent."""

    def __init__(self, backend: str, resource: Any) -> None:
        self.backend = backend
        self._resource = resource
        self._released = False

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        if self.backend == "postgresql":
            connection, engine = self._resource
            try:
                from sqlalchemy import text

                connection.execute(
                    text("SELECT pg_advisory_unlock(:key)"), {"key": ADVISORY_KEY}
                )
            finally:
                connection.close()
                engine.dispose()
            return
        file_descriptor = self._resource
        try:
            if os.name == "nt":
                import msvcrt

                os.lseek(file_descriptor, 0, os.SEEK_SET)
                msvcrt.locking(file_descriptor, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(file_descriptor, fcntl.LOCK_UN)
        finally:
            os.close(file_descriptor)

    def __enter__(self) -> "InstanceLock":
        return self

    def __exit__(self, *exc_info: object) -> bool:
        self.release()
        return False


def _acquire_postgres(database_url: str, profile_root: Path) -> InstanceLock:
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import InterfaceError, OperationalError

    engine = create_engine(_sync_url(database_url), pool_pre_ping=False)
    try:
        connection = engine.connect()
    except (OperationalError, InterfaceError):
        # No server to hold the advisory lock: still refuse a second copy on
        # this machine with the file lock, and start instead of crashing.
        engine.dispose()
        print(FALLBACK_MESSAGE, flush=True)
        return _acquire_file(profile_root)
    try:
        acquired = connection.execute(
            text("SELECT pg_try_advisory_lock(:key)"), {"key": ADVISORY_KEY}
        ).scalar()
    except BaseException:
        connection.close()
        engine.dispose()
        raise
    if not acquired:
        connection.close()
        engine.dispose()
        raise SingleInstanceError(BUSY_MESSAGE)
    return InstanceLock("postgresql", (connection, engine))


def _acquire_file(profile_root: Path) -> InstanceLock:
    path = profile_root / "config" / LOCK_FILE_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        if os.fstat(file_descriptor).st_size == 0:
            os.write(file_descriptor, b"\0")
        os.lseek(file_descriptor, 0, os.SEEK_SET)
        if os.name == "nt":
            import msvcrt

            try:
                msvcrt.locking(file_descriptor, msvcrt.LK_NBLCK, 1)
            except OSError:
                raise SingleInstanceError(BUSY_MESSAGE) from None
        else:
            import fcntl

            try:
                fcntl.flock(file_descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise SingleInstanceError(BUSY_MESSAGE) from None
    except BaseException:
        os.close(file_descriptor)
        raise
    return InstanceLock("file", file_descriptor)


def acquire(database_url: Any = None, profile_root: Any = None) -> InstanceLock:
    """Take the city-host instance lock or raise ``SingleInstanceError``."""
    url = _database_url(database_url)
    root = _profile_root(profile_root)
    if url.startswith("postgresql") or url.startswith("postgres"):
        return _acquire_postgres(url, root)
    return _acquire_file(root)


def release(lock: InstanceLock | None) -> None:
    """Release an instance lock; ``None`` is a no-op."""
    if lock is not None:
        lock.release()
