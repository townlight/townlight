# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""The city host refuses to start a second copy.

With a disposable PostgreSQL in ``TOWNLIGHT_RUNTIME_TEST_PG_URL`` the guard is
a session-level advisory lock; without PostgreSQL it is an OS file lock on
``<profile>/config/runtime.lock``.  The suite proves:

* the first acquire succeeds;
* a second acquire from another connection (or the same file lock path) fails
  with the clear "another city host is already running" error;
* after release, acquire works again;
* a second app instance's lifespan raises before starting any background loop.
"""

from __future__ import annotations

import asyncio
import os
import sys
import threading
from pathlib import Path

import pytest

os.environ.setdefault("TESTING", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from townlight_runtime import single_instance  # noqa: E402

PG_URL = os.environ.get("TOWNLIGHT_RUNTIME_TEST_PG_URL")
BUSY = "Another Townlight city host is already running for this database"

needs_pg = pytest.mark.skipif(
    not PG_URL,
    reason="TOWNLIGHT_RUNTIME_TEST_PG_URL is not set; these tests need a disposable "
    "PostgreSQL database",
)


@needs_pg
def test_postgres_second_connection_is_refused_and_release_frees_it():
    first = single_instance.acquire(database_url=PG_URL)
    try:
        with pytest.raises(single_instance.SingleInstanceError, match=BUSY):
            single_instance.acquire(database_url=PG_URL)
    finally:
        first.release()

    again = single_instance.acquire(database_url=PG_URL)
    again.release()


def test_unreachable_postgres_falls_back_to_the_file_lock(tmp_path, capsys):
    import socket

    # A bound but non-listening socket: connections to it are refused.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as closed:
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]
        profile = tmp_path / "profile"
        url = f"postgresql://townlight:townlight@127.0.0.1:{port}/townlight"

        first = single_instance.acquire(database_url=url, profile_root=profile)
        try:
            assert first.backend == "file"
            assert (profile / "config" / "runtime.lock").exists()
            assert "file lock" in capsys.readouterr().out
            with pytest.raises(single_instance.SingleInstanceError, match=BUSY):
                single_instance.acquire(database_url=url, profile_root=profile)
        finally:
            first.release()

    again = single_instance.acquire(database_url=url, profile_root=profile)
    again.release()


def test_file_lock_second_acquire_is_refused_and_release_frees_it(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    profile = tmp_path / "profile"

    first = single_instance.acquire(profile_root=profile)
    try:
        assert (profile / "config" / "runtime.lock").exists()
        with pytest.raises(single_instance.SingleInstanceError, match=BUSY):
            single_instance.acquire(profile_root=profile)
    finally:
        first.release()

    again = single_instance.acquire(profile_root=profile)
    again.release()


class _RecordingThread:
    """Stand-in for Thread: records construction and refuses to start."""

    started: list[str] = []

    def __init__(self, *args, **kwargs):
        type(self).started.append(kwargs.get("name", ""))
        self.started_flag = False

    def start(self) -> None:  # pragma: no cover - must never run
        self.started_flag = True
        raise AssertionError("a background loop started before the instance guard")

    def join(self, timeout=None) -> None:
        return None

    def is_alive(self) -> bool:
        return False


async def _enter_lifespan(app):
    async with app.router.lifespan_context(app):
        pass


def test_second_app_instance_lifespan_starts_no_loops(tmp_path, monkeypatch):
    profile = tmp_path / "profile"
    (profile / "config").mkdir(parents=True)
    monkeypatch.setenv("TOWNLIGHT_PROFILE_ROOT", str(profile))
    monkeypatch.setenv("TOWNLIGHT_PRODUCT_PROFILE", "records-beta")
    monkeypatch.setenv("TESTING", "1")
    if not os.environ.get("DATABASE_URL"):
        # The app reads the address when it is made. No test connects to it.
        monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://fixture@127.0.0.1:1/fixture")

    from starlette.routing import Mount

    from townlight_runtime import services

    app = services.create_runtime_app()
    # Set after app creation: the lifespan reads this env when it starts loops.
    monkeypatch.setenv("TOWNLIGHT_SHARED_STAFF_HOST", "1")
    domain_app = next(route.app for route in app.routes if isinstance(route, Mount))
    # A branch that would start a real loop once the guard passes.
    domain_app.state.desktop_service_requests = object()
    domain_app.state.desktop_notification_email = object()

    def _busy(**_kwargs):
        raise single_instance.SingleInstanceError(BUSY)

    monkeypatch.setattr(single_instance, "acquire", _busy)
    monkeypatch.setattr(threading, "Thread", _RecordingThread)
    _RecordingThread.started = []

    with pytest.raises(single_instance.SingleInstanceError, match=BUSY):
        asyncio.run(_enter_lifespan(app))

    assert _RecordingThread.started == []
