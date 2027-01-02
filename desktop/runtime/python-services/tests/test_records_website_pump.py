# SPDX-License-Identifier: Apache-2.0
"""Records requests from the website: the pump, the hand-over and the status. Made-up data only."""
from __future__ import annotations

import asyncio
import importlib
import json
import logging
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError

_SERVICES = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_SERVICES))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_resident_command_pump import (
    CATALOG_PATH,
    Portal,
    _command,
    _create_payload,
    _sha256,
    _token,
    repo,  # noqa: F401 - fixture
)
from townlight_runtime import records_website
from townlight_runtime import resident_commands as pump_module
from townlight_runtime.records_website import (
    PART_BROKEN,
    STATE_PATH,
    ClosedWebsite,
    RecordsLater,
    RecordsWebsite,
    WebsiteStatus,
    saved_contact,
    website_problem,
)
from townlight_runtime.resident_commands import (
    ACK_PATH,
    CLAIM_PATH,
    ResidentCommandPump,
    ResidentCommandUnavailable,
)

SECRET = "MARKER-words-of-Eve-Marsh"
KEY = "K" * 43


class WebsiteError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class FakeRecords:
    """Stands for townlight_records.requests.website. It notes the calls and the open sessions."""

    WebsiteError = WebsiteError

    def __init__(self):
        self.calls = []
        self.open = 0
        self.most_open = 0
        self.bound = 0
        self.behaviour = {}
        self.state = {"open": True, "contact": "Records office", "closed_links": []}
        self.cancelled = threading.Event()

    def session(self):
        fake = self

        class Session:
            async def __aenter__(self):
                fake.open += 1
                fake.most_open = max(fake.most_open, fake.open)
                return self

            async def __aexit__(self, *_):
                fake.open -= 1

        return Session()

    def bind(self, _session, _state):
        self.bound += 1

    async def _answer(self, name, payload):
        self.calls.append((name, payload))
        what = self.behaviour.get(payload.get("token") if isinstance(payload, dict) else name)
        if isinstance(what, Exception):
            raise what
        if what == "stuck":
            until = time.monotonic() + 1
            while time.monotonic() < until:
                try:
                    await asyncio.sleep(0.05)
                except asyncio.CancelledError:
                    pass
        if what == "hang":
            try:
                await asyncio.sleep(3600)
            except asyncio.CancelledError:
                # The real call rolls back first. That takes a moment.
                await asyncio.sleep(0.3)
                self.cancelled.set()
                raise
        return {"done": name}

    async def create(self, _session, _id, payload):
        return await self._answer("create", payload)

    async def read(self, _session, payload):
        return await self._answer("read", payload)

    async def reply(self, _session, _id, payload):
        return await self._answer("reply", payload)

    async def file_part(self, _session, payload, *, profile_root):
        assert profile_root == "PROFILE"
        return await self._answer("file_part", payload)

    async def intake_state(self, _session):
        await self._answer("state", None)
        if isinstance(self.behaviour.get("state"), Exception):
            raise self.behaviour["state"]
        return dict(self.state)

    async def sort_new_requests(self, _session):
        self.calls.append(("sort", None))
        if isinstance(self.behaviour.get("sort"), Exception):
            raise self.behaviour["sort"]
        return 0

    def names(self):
        return [name for name, _ in self.calls]


class RecordsPortal(Portal):
    def __init__(self, commands=None, *, state_status=200, facts=None, fail_ack=()):
        super().__init__(commands)
        self.state_status = state_status
        self.facts = facts or {}
        self.fail_ack = set(fail_ack)
        self.states = []

    def handler(self, request):
        if request.url.path == STATE_PATH:
            self.paths.append(STATE_PATH)
            body = json.loads(request.content)
            self.states.append(body)
            return httpx.Response(self.state_status, json={"accepted": True})
        if request.url.path == ACK_PATH:
            body = json.loads(request.content)
            assert request.headers["content-length"] == str(len(request.content))
            if body["id"] in self.fail_ack:
                self.paths.append(ACK_PATH)
                return httpx.Response(503, json={})
        if request.url.path == CLAIM_PATH:
            self.paths.append(CLAIM_PATH)
            return httpx.Response(200, json={"commands": self.commands, **self.facts})
        return super().handler(request)


@pytest.fixture
def loop():
    running = asyncio.new_event_loop()
    thread = threading.Thread(target=running.run_forever, daemon=True)
    thread.start()
    yield running
    running.call_soon_threadsafe(running.stop)
    thread.join(5)
    running.close()


@pytest.fixture
def fake():
    return FakeRecords()


def _records(loop, fake, **options):
    app = SimpleNamespace(state=SimpleNamespace(desktop_profile_root="PROFILE"))
    status = WebsiteStatus(config=lambda: ("https://portal.example", KEY))
    return RecordsWebsite(
        app, loop, status, functions=(fake, fake.session, fake.bind), **options)


def _pump(repository, portal, records):
    return ResidentCommandPump(
        repository, config=lambda: ("https://portal.example", KEY),
        client_factory=portal.factory, records=records)


def _read(token="t"):
    return _command("records_read", {"token": token})


def test_each_operation_goes_to_its_function_and_the_result_goes_back_unchanged(repo, loop, fake):
    commands = [_command(f"records_{name}", {"token": name})
                for name in ("create", "read", "reply", "file_part")]
    portal = RecordsPortal(commands)
    summary = _pump(repo, portal, _records(loop, fake)).run_once()

    assert [call for call in fake.calls if call[1]] == [
        (name, {"token": name}) for name in ("create", "read", "reply", "file_part")]
    assert [ack["result"] for ack in portal.acks] == [
        {"done": name} for name in ("create", "read", "reply", "file_part")]
    assert all(set(ack) == {"id", "lease_id", "owner_session_digest64", "payload_sha256",
                            "result", "failed"} and ack["failed"] is False for ack in portal.acks)
    assert (summary["executed"], summary["acked"]) == (4, 4)
    assert fake.open == 0 and fake.bound == 6  # 4 commands, the state, the sorting


@pytest.mark.parametrize("code", ["not-found", "closed", "gone", "invalid"])
def test_a_refusal_is_acknowledged_with_the_code_alone(repo, loop, fake, code):
    fake.behaviour["t"] = WebsiteError(code)
    portal = RecordsPortal([_read()])
    assert _pump(repo, portal, _records(loop, fake)).run_once()["failed"] == 1
    assert portal.acks[0]["result"] == {"code": code} and portal.acks[0]["failed"] is True


@pytest.mark.parametrize("payload", ["text", None, 5, [1]])
def test_a_payload_that_is_not_an_object_goes_to_records_as_it_came(repo, loop, fake, payload):
    portal = RecordsPortal([_command("records_read", payload)])
    _pump(repo, portal, _records(loop, fake)).run_once()
    assert ("read", payload) in fake.calls


@pytest.mark.parametrize("fault", [OSError(SECRET), ValueError(SECRET), TimeoutError(SECRET),
                                   RuntimeError(SECRET), WebsiteError("strange " + SECRET)])
def test_a_fault_is_not_acknowledged_and_the_next_command_runs(repo, loop, fake, fault, caplog):
    fake.behaviour["bad"] = fault
    good = _read("good")
    portal = RecordsPortal([_read("bad"), good, _command("records_reply", {"token": "x"})])
    with caplog.at_level(logging.DEBUG):
        summary = _pump(repo, portal, _records(loop, fake)).run_once()
    assert [ack["id"] for ack in portal.acks][0] == good["id"] and len(portal.acks) == 2
    assert summary["unavailable"] == 1
    assert SECRET not in caplog.text and KEY not in caplog.text
    assert type(fault).__name__ in caplog.text


def test_a_records_fault_and_a_311_fault_do_not_stop_each_other(repo, loop, fake, monkeypatch):
    fake.behaviour["bad"] = OSError("x")
    bin_command = _command("create_request", _create_payload(_token()))
    good = _read("good")
    portal = RecordsPortal([_read("bad"), bin_command, good])
    _pump(repo, portal, _records(loop, fake)).run_once()
    assert [ack["id"] for ack in portal.acks] == [bin_command["id"], good["id"]]

    for fault in (OSError("x"), KeyError("x")):
        def broken(*_, fault=fault):
            raise fault
        monkeypatch.setattr(repo, "execute_resident_command", broken)
        portal = RecordsPortal([bin_command, good])
        try:
            _pump(repo, portal, _records(loop, fake)).run_once()
        except KeyError:
            assert isinstance(fault, KeyError)
        assert [ack["id"] for ack in portal.acks] == [good["id"]]


def test_a_refused_acknowledgement_does_not_stop_the_next_command(repo, loop, fake):
    first, second = _read("1"), _read("2")
    portal = RecordsPortal([first, second], fail_ack=[first["id"]])
    summary = _pump(repo, portal, _records(loop, fake)).run_once()
    assert [ack["id"] for ack in portal.acks] == [second["id"]] and summary["unavailable"] == 1


def test_a_wrong_fingerprint_is_not_run(repo, loop, fake):
    portal = RecordsPortal([_command("records_read", {"token": "t"}, payload_sha256="0" * 64)])
    assert _pump(repo, portal, _records(loop, fake)).run_once()["skipped"] == 1
    assert "read" not in fake.names() and portal.acks == []


def test_without_the_records_part_nothing_is_sent_and_nothing_is_refused(repo):
    bin_command = _command("create_request", _create_payload(_token()))
    portal = Portal([_read(), bin_command])
    summary = _pump(repo, portal, None).run_once()
    assert portal.paths == [CATALOG_PATH, CLAIM_PATH, ACK_PATH]
    assert [ack["id"] for ack in portal.acks] == [bin_command["id"]]
    assert summary == {"claimed": 2, "executed": 1, "acked": 1, "failed": 0, "skipped": 1,
                       "unavailable": 0}


# ---- the state and the sorting

def test_the_state_goes_at_the_start_on_a_change_and_after_a_time(repo, loop, fake):
    now = [100.0]
    records = _records(loop, fake, clock=lambda: now[0])
    portal = RecordsPortal()
    pump = _pump(repo, portal, records)
    pump.run_once()
    pump.run_once()
    assert portal.states == [{**fake.state, "sha256": _sha256(fake.state)}]
    assert records.status.snapshot()["told_open"] is True
    fake.state["open"] = False
    pump.run_once()
    assert portal.states[-1]["open"] is False and len(portal.states) == 2
    now[0] += records_website.STATE_SECONDS
    pump.run_once()
    assert len(portal.states) == 3
    assert records_website.STATE_SECONDS < 3600


def test_a_state_that_was_not_accepted_goes_again_after_a_minute(repo, loop, fake):
    now = [100.0]
    records = _records(loop, fake, clock=lambda: now[0])
    portal = RecordsPortal(state_status=503)
    pump = _pump(repo, portal, records)
    pump.run_once()
    assert records.status.snapshot()["told_open"] is None
    portal.state_status = 200
    # A state address that does not answer costs 20 seconds, so it is not tried each round.
    now[0] += 59
    pump.run_once()
    assert len(portal.states) == 1
    now[0] += 2
    pump.run_once()
    assert len(portal.states) == 2 and records.status.snapshot()["told_open"] is True


def test_a_new_state_goes_at_once_also_after_a_failed_one(repo, loop, fake):
    records = _records(loop, fake)
    portal = RecordsPortal(state_status=503)
    pump = _pump(repo, portal, records)
    pump.run_once()
    fake.state["open"] = False
    portal.state_status = 200
    pump.run_once()
    assert [state["open"] for state in portal.states] == [True, False]


def test_a_state_that_records_cannot_give_waits_a_minute(repo, loop, fake):
    now = [100.0]
    fake.behaviour["state"] = OSError(SECRET)
    pump = _pump(repo, RecordsPortal(), _records(loop, fake, clock=lambda: now[0]))
    pump.run_once()
    pump.run_once()
    assert fake.names().count("state") == 1
    now[0] += 61
    pump.run_once()
    assert fake.names().count("state") == 2


@pytest.mark.parametrize("broken", ["database", "website"])
def test_a_state_fault_never_stops_311_or_records(repo, loop, fake, broken):
    if broken == "database":
        fake.behaviour["state"] = OSError(SECRET)
    bin_command, read = _command("create_request", _create_payload(_token())), _read()
    portal = RecordsPortal([bin_command, read], state_status=500)
    summary = _pump(repo, portal, _records(loop, fake)).run_once()
    assert [ack["id"] for ack in portal.acks] == [bin_command["id"], read["id"]]
    assert summary["acked"] == 2


def test_the_sorting_comes_once_after_the_batch_also_when_it_is_empty_or_the_site_is_away(
        repo, loop, fake):
    portal = RecordsPortal([_read("1"), _read("2")])
    pump = _pump(repo, portal, _records(loop, fake))
    pump.run_once()
    assert fake.names() == ["state", "read", "read", "sort"]
    portal.commands = []
    pump.run_once()
    assert fake.names()[-1] == "sort" and fake.names().count("sort") == 2
    pump._config = lambda: (_ for _ in ()).throw(OSError("no key file"))
    with pytest.raises(OSError):
        pump.run_once()
    assert fake.names().count("sort") == 3


def test_a_failed_sorting_waits_a_minute(loop, fake):
    now = [100.0]
    records = _records(loop, fake, clock=lambda: now[0])
    fake.behaviour["sort"] = OSError(SECRET)
    stop = threading.Event()
    records.sort(stop)
    now[0] += 59
    records.sort(stop)
    assert fake.names() == ["sort"]
    now[0] += 2
    records.sort(stop)
    assert fake.names() == ["sort", "sort"]


# ---- the hand-over

def test_a_call_that_hangs_is_cancelled_at_the_limit_and_has_ended_before_the_next(
        repo, loop, fake):
    fake.behaviour["slow"] = "hang"
    portal = RecordsPortal([_read("slow"), _read("good")])
    started = time.monotonic()
    _pump(repo, portal, _records(loop, fake, call_seconds=0.5)).run_once()
    assert 0.4 < time.monotonic() - started < 4
    assert fake.cancelled.is_set() and fake.open == 0 and fake.most_open == 1
    assert [ack["result"] for ack in portal.acks] == [{"done": "read"}]
    assert records_website.CALL_SECONDS == 25


def test_nothing_starts_beside_a_cancelled_call_that_does_not_end(repo, loop, fake):
    fake.behaviour["stuck"] = "stuck"
    portal = RecordsPortal([_read("stuck"), _read("good")])
    pump = _pump(repo, portal, _records(loop, fake, call_seconds=0.2, cancel_seconds=0.1))
    pump.run_once()
    assert fake.names().count("read") == 1 and fake.most_open == 1 and portal.acks == []
    # When it has ended, the next round works again.
    time.sleep(1.2)
    portal.commands = [_read("good")]
    pump.run_once()
    assert [ack["result"] for ack in portal.acks] == [{"done": "read"}]


def test_a_call_that_waited_for_a_blocked_loop_never_starts_late(repo, loop, fake):
    blocked = threading.Event()

    def block():
        blocked.set()
        time.sleep(1)

    portal = RecordsPortal([_read("late"), _read("next")])
    records = _records(loop, fake, call_seconds=0.2, cancel_seconds=0.1)
    pump = _pump(repo, portal, records)
    loop.call_soon_threadsafe(block)
    assert blocked.wait(5)
    pump.run_once()
    time.sleep(1.3)
    assert "read" not in fake.names() and fake.open == 0 and portal.acks == []
    portal.commands = [_read("again")]
    pump.run_once()
    assert fake.names().count("read") == 1 and len(portal.acks) == 1


def test_a_stop_ends_a_hanging_call_at_once_and_acknowledges_nothing(repo, loop, fake, caplog):
    fake.behaviour["slow"] = "hang"
    portal = RecordsPortal([_read("slow"), _read("good")])
    pump = _pump(repo, portal, _records(loop, fake))
    stop = threading.Event()
    with caplog.at_level(logging.DEBUG):
        thread = threading.Thread(target=pump.run, args=(stop,), daemon=True)
        thread.start()
        until = time.monotonic() + 5
        while "read" not in fake.names() and time.monotonic() < until:
            time.sleep(0.02)
        began = time.monotonic()
        stop.set()
        thread.join(35)
    assert not thread.is_alive() and time.monotonic() - began < 2
    assert fake.cancelled.is_set() and fake.open == 0
    assert portal.acks == [] and fake.names().count("read") == 1 and "sort" not in fake.names()
    assert "never retrieved" not in caplog.text and "was destroyed" not in caplog.text


def test_a_loop_that_does_not_run_gives_later_and_never_starts_the_work_afterwards(fake):
    idle = asyncio.new_event_loop()
    records = _records(idle, fake, call_seconds=0.1, cancel_seconds=0.1)
    with pytest.raises(RecordsLater):
        records.execute(threading.Event(), "id", "records_read", {"token": "t"})
    idle.run_until_complete(asyncio.sleep(0.05))
    assert fake.calls == []
    idle.close()
    with pytest.raises(RecordsLater):
        records.execute(threading.Event(), "id", "records_read", {"token": "t"})


def test_no_new_records_command_starts_near_the_end_of_the_lease(repo, loop, fake, monkeypatch):
    portal = RecordsPortal([_read("1"), _read("2")])
    monkeypatch.setattr(pump_module, "START_SECONDS", 0)
    _pump(repo, portal, _records(loop, fake)).run_once()
    assert "read" not in fake.names() and portal.acks == []
    assert records_website.START_SECONDS + records_website.CALL_SECONDS <= 120


def test_a_slow_upload_ends_with_a_stop_and_with_the_lease():
    body, stop = b"x" * (3 * pump_module.SEND_BYTES), threading.Event()
    assert b"".join(pump_module._pieces(body, stop, time.monotonic() + 60)) == body
    pieces = pump_module._pieces(body, stop, time.monotonic() + 60)
    next(pieces)
    stop.set()
    with pytest.raises(ResidentCommandUnavailable):
        next(pieces)
    with pytest.raises(ResidentCommandUnavailable):
        next(pump_module._pieces(body, threading.Event(), time.monotonic() - 1))


# ---- the status

def test_the_status_shows_the_facts_of_the_claim_and_never_the_key(repo, loop, fake):
    facts = {"records_waiting": 3, "records_oldest_at": "2026-12-22T09:00:00-07:00",
             "unreadable": 2}
    records = _records(loop, fake)
    _pump(repo, RecordsPortal(facts=facts), records).run_once()
    seen = records.status.snapshot()
    assert (seen["waiting"], seen["unreadable"], seen["oldest_waiting_at"]) == (
        3, 2, "2026-12-22T09:00:00-07:00")
    assert seen["connected"] and seen["answers_now"] and seen["last_connected_at"]
    assert seen["origin"] == "https://portal.example"
    assert KEY not in json.dumps(seen)


def test_the_status_says_that_the_website_does_not_answer(repo, loop, fake):
    records = _records(loop, fake)
    portal = RecordsPortal()
    pump = _pump(repo, portal, records)
    pump.run_once()
    portal.handler = lambda request: httpx.Response(503)
    with pytest.raises(ResidentCommandUnavailable):
        pump.run_once()
    seen = records.status.snapshot()
    assert seen["answers_now"] is False and seen["last_connected_at"]


@pytest.mark.parametrize("facts", [{}, {"records_waiting": "3", "unreadable": True,
                                        "records_oldest_at": "<b>"}, {"records_waiting": -1}])
def test_an_older_or_wrong_claim_answer_changes_nothing_else(repo, loop, fake, facts):
    records = _records(loop, fake)
    _pump(repo, RecordsPortal([_read()], facts=facts), records).run_once()
    seen = records.status.snapshot()
    assert (seen["waiting"], seen["unreadable"], seen["oldest_waiting_at"]) == (0, 0, None)


def test_a_command_that_fails_for_an_hour_is_counted_until_it_works(loop, fake):
    now = [0.0]
    status = WebsiteStatus(config=lambda: ("https://portal.example", KEY), clock=lambda: now[0])
    name = str(uuid.uuid4())
    for _ in range(31):
        status.trouble(name)
        assert status.snapshot()["stuck"] == (1 if now[0] >= 3600 else 0)
        now[0] += 120
    assert status.snapshot()["stuck"] == 1
    status.settled(name)
    assert status.snapshot()["stuck"] == 0
    for number in range(2 * records_website.MAX_TROUBLED):
        status.trouble(str(number))
    assert len(status._troubled) == records_website.MAX_TROUBLED


def test_one_failure_is_not_a_failure_of_an_hour():
    now = [0.0]
    status = WebsiteStatus(config=lambda: ("https://portal.example", KEY), clock=lambda: now[0])
    status.trouble(str(uuid.uuid4()))
    for _ in range(8):
        assert status.snapshot()["stuck"] == 0
        now[0] += 900


def test_a_missing_key_file_is_a_reason_without_its_name():
    def config():
        raise OSError(2, "No such file", "C:/secret/place.key")
    seen = WebsiteStatus(config=config).snapshot()
    assert seen["connected"] is False and seen["origin"] == ""
    assert "key file" in seen["problem"] and "secret" not in json.dumps(seen)


# ---- the gate

@pytest.fixture
def ready(monkeypatch):
    monkeypatch.setattr(records_website, "website_functions", lambda: (1, 2, 3))
    monkeypatch.setenv("TOWNLIGHT_SHARED_STAFF_HOST", "1")
    monkeypatch.setenv("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN", "https://portal.example")
    return SimpleNamespace(state=SimpleNamespace(
        desktop_domain_enabled=True, desktop_service_requests=object(),
        desktop_communications=object()))


def test_records_may_start_only_with_all_the_portal_values(ready, monkeypatch):
    assert website_problem(ready) == ""
    reasons = []
    for change in (
        lambda m: m.setattr(ready.state, "desktop_domain_enabled", False),
        lambda m: m.setattr(records_website, "website_functions", lambda: None),
        lambda m: m.setattr(ready.state, "desktop_service_requests", None),
        lambda m: m.delenv("TOWNLIGHT_SHARED_STAFF_HOST"),
        lambda m: m.delenv("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN"),
    ):
        with monkeypatch.context() as one:
            change(one)
            reasons.append(website_problem(ready))
    assert all(reasons) and len(set(reasons)) == 5


def test_a_records_version_without_the_website_part_changes_nothing(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    # An older Records version: the packages are there, the two website modules are not.
    models = importlib.import_module("townlight_records.models")
    requests = importlib.import_module("townlight_records.requests")
    monkeypatch.delattr(requests, "website", raising=False)
    monkeypatch.delattr(models, "request_website", raising=False)
    monkeypatch.setitem(sys.modules, "townlight_records.requests.website", None)
    monkeypatch.setitem(sys.modules, "townlight_records.models.request_website", None)
    assert records_website.website_functions() is None
    assert records_website.website_models() == ()
    monkeypatch.setenv("TOWNLIGHT_SHARED_STAFF_HOST", "1")
    app = SimpleNamespace(state=SimpleNamespace(desktop_domain_enabled=True))
    assert website_problem(app) == "This version of Townlight Records has no website part."


def test_a_fault_inside_the_website_part_is_not_an_older_version(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("TESTING", "1")
    requests = importlib.import_module("townlight_records.requests")
    monkeypatch.delattr(requests, "website", raising=False)
    monkeypatch.delitem(sys.modules, "townlight_records.requests.website", raising=False)
    (tmp_path / "website.py").write_text("import a_package_that_is_not_installed\n", "utf-8")
    monkeypatch.setattr(requests, "__path__", [str(tmp_path)])
    app = SimpleNamespace(state=SimpleNamespace(desktop_domain_enabled=True))
    problem = website_problem(app)
    assert "did not start" in problem and "Restart Townlight" in problem
    line = next(record for record in caplog.records if record.levelno == logging.ERROR)
    assert "a_package_that_is_not_installed" in line.getMessage()


# ---- one round stays short, and nothing is lost

class Clock:
    """A clock that only a test moves. So a busy PC changes nothing."""

    def __init__(self, monkeypatch):
        self.now = 1000.0
        monkeypatch.setattr(pump_module, "time", self)

    def monotonic(self):
        return self.now

    def each_call_takes(self, records, seconds):
        real = records.execute

        def execute(*args):
            try:
                return real(*args)
            finally:
                self.now += seconds
        records.execute = execute


@pytest.fixture
def clock(monkeypatch):
    return Clock(monkeypatch)


def test_a_slow_round_starts_no_more_commands_and_leaves_the_others_as_they_are(
        repo, loop, fake, clock):
    commands = [_read(str(number)) for number in range(5)]
    records = _records(loop, fake)
    clock.each_call_takes(records, 15)
    portal = RecordsPortal(commands)
    pump = _pump(repo, portal, records)
    summary = pump.run_once()
    assert [ack["id"] for ack in portal.acks] == [one["id"] for one in commands[:2]]
    assert (summary["failed"], summary["unavailable"], summary["skipped"]) == (0, 0, 3)
    assert records.status._troubled == {}
    assert "sort" not in fake.names()
    # The sorting is not put off for ever.
    pump.run_once()
    assert fake.names().count("sort") == 1
    assert records_website.ROUND_SECONDS == 25


def test_commands_that_failed_go_last_so_they_cannot_hold_up_the_others(repo, loop, fake, clock):
    fake.behaviour["bad"] = OSError("x")
    bad, good, other = _read("bad"), _read("good"), _read("other")
    portal = RecordsPortal([bad, good, other])
    records = _records(loop, fake)
    clock.each_call_takes(records, 15)
    pump = _pump(repo, portal, records)
    pump.run_once()
    assert [ack["id"] for ack in portal.acks] == [good["id"]]
    pump.run_once()
    assert [ack["id"] for ack in portal.acks][1:] == [good["id"], other["id"]]


def test_parts_of_files_go_after_everything_else_also_after_a_failure(repo, loop, fake):
    part = _command("records_file_part", {"token": "file", "release_id": "r", "part": 1})
    others = [_command(f"records_{name}", {"token": name}) for name in ("read", "reply", "create")]
    fake.behaviour.update(dict.fromkeys(("read", "reply", "create"), OSError("x")))
    pump = _pump(repo, RecordsPortal([part, *others]), _records(loop, fake))
    for _ in range(2):
        fake.calls.clear()
        pump.run_once()
        assert [name for name, payload in fake.calls if payload][-1] == "file_part"


class LeasingPortal(RecordsPortal):
    """Gives out three parts at a time and leases them, as the website does."""

    def __init__(self, commands, clock):
        super().__init__()
        self.rows = {one["id"]: [one, 0.0] for one in commands}
        self.clock = clock

    def handler(self, request):
        if request.url.path == CLAIM_PATH:
            self.commands = [row[0] for row in self.rows.values() if row[1] <= self.clock()][:3]
            for one in self.commands:
                self.rows[one["id"]][1] = self.clock() + 120
        answer = super().handler(request)
        if request.url.path == ACK_PATH and answer.status_code == 200:
            self.rows.pop(self.acks[-1]["id"])
        return answer


def test_a_file_of_25_slow_parts_arrives_in_the_end_and_no_part_counts_as_failed(
        repo, loop, fake, clock):
    records = _records(loop, fake)
    portal = LeasingPortal(_parts(25), clock.monotonic)
    # Each part takes 30 seconds, so one fits in a round.
    clock.each_call_takes(records, 30)
    pump, rounds = _pump(repo, portal, records), 0
    while portal.rows and rounds < 60:
        pump.run_once()
        clock.now += 5
        rounds += 1
    assert portal.rows == {} and sorted(
        payload["part"] for name, payload in fake.calls if name == "file_part") == list(range(1, 26))
    assert all(ack["failed"] is False for ack in portal.acks) and records.status._troubled == {}


def _parts(count, release="r"):
    return [_command("records_file_part", {"token": "t", "release_id": release, "part": part})
            for part in range(1, count + 1)]


class SlowLine(LeasingPortal):
    """The line to the website. One piece of 64 KiB takes some seconds on the made-up clock."""

    def __init__(self, commands, clock, seconds):
        super().__init__(commands, clock.monotonic)
        self.time, self.seconds = clock, seconds
        self.cut_after = None  # a web server that ends the upload after so many seconds
        self.away = False
        self.uploads = 0

    def factory(self, **kwargs):
        line = self

        class Transport(httpx.BaseTransport):
            def handle_request(self, request):
                if line.away:
                    raise httpx.ConnectError("away")
                began, chunks = line.time.now, []
                large = int(request.headers.get("content-length", 0)) > 1024 * 1024
                line.uploads += large
                for chunk in request.stream:
                    chunks.append(chunk)
                    if large:
                        line.time.now += line.seconds
                        if line.cut_after and line.time.now - began >= line.cut_after:
                            raise httpx.WriteError("cut")
                return line.handler(httpx.Request(
                    request.method, request.url, headers=request.headers, content=b"".join(chunks)))

        return httpx.Client(transport=Transport(), **kwargs)

    def handler(self, request):
        answer = super().handler(request)
        if request.url.path == ACK_PATH and self.acks[-1]["failed"]:
            # The website drops the parts that nobody works on.
            self.rows = {key: row for key, row in self.rows.items() if row[1] > self.clock()}
        return answer


@pytest.fixture
def big(fake):
    async def part(_session, payload, *, profile_root):
        fake.calls.append(("file_part", payload))
        return {"content": "x" * (40 * 64 * 1024), "root": profile_root}

    fake.file_part = part
    return fake


def _rounds(pump, clock, count, until=lambda: False):
    for _ in range(count):
        if until():
            return
        try:
            pump.run_once()
        except ResidentCommandUnavailable:
            pass
        clock.now += 5


INVALID = {"code": "invalid"}


def test_a_slow_line_gives_up_the_whole_file_after_three_uploads_not_each_part(
        repo, loop, big, clock):
    line = SlowLine(_parts(25), clock, 3)  # 40 pieces take 120 seconds
    began = clock.now
    _rounds(_pump(repo, line, _records(loop, big)), clock, 60, lambda: not line.rows)
    assert line.rows == {} and line.uploads == pump_module.SLOW_TRIES
    assert line.acks and all(ack["failed"] and ack["result"] == INVALID for ack in line.acks)
    assert clock.now - began < 10 * 60


def test_the_person_can_get_the_file_again_later_and_another_file_is_not_given_up(
        repo, loop, big, clock):
    line = SlowLine(_parts(1), clock, 3)
    pump = _pump(repo, line, _records(loop, big))
    _rounds(pump, clock, 60, lambda: not line.rows)
    # At once: the website gives the new parts new ids.
    line.seconds = 1
    again, = _parts(1)
    line.rows[again["id"]] = [again, 0.0]
    _rounds(pump, clock, 1)
    assert line.acks[-1]["id"] == again["id"] and line.acks[-1]["failed"] is False
    other, = _parts(1, "another")
    line.rows[other["id"]] = [other, 0.0]
    _rounds(pump, clock, 1)
    assert line.acks[-1]["id"] == other["id"] and line.acks[-1]["failed"] is False


def test_a_part_that_arrives_starts_the_count_of_its_file_again(repo, loop, big, clock):
    line = SlowLine(_parts(2), clock, 3)
    pump = _pump(repo, line, _records(loop, big))
    _rounds(pump, clock, 30, lambda: line.uploads == 2)
    line.seconds = 1
    _rounds(pump, clock, 30, lambda: len(line.acks) == 1)
    line.seconds = 3
    _rounds(pump, clock, 30, lambda: line.uploads == 5)
    line.seconds = 1
    _rounds(pump, clock, 30, lambda: not line.rows)
    assert [ack["failed"] for ack in line.acks] == [False, False]


def test_an_upload_that_began_late_in_its_lease_does_not_count(repo, loop, big, clock):
    line = SlowLine(_parts(1), clock, 3)
    records = _records(loop, big)
    clock.each_call_takes(records, 60)  # 50 seconds are left
    _rounds(_pump(repo, line, records), clock, 30, lambda: line.uploads == 5)
    assert line.uploads == 5 and line.acks == []


def test_a_web_server_that_cuts_the_upload_counts_too(repo, loop, big, clock):
    line = SlowLine(_parts(25), clock, 3)
    line.cut_after = 30
    _rounds(_pump(repo, line, _records(loop, big)), clock, 120, lambda: not line.rows)
    assert line.uploads == pump_module.SLOW_TRIES
    assert line.acks and all(ack["result"] == INVALID for ack in line.acks)


def test_a_website_that_is_silent_after_a_quick_upload_is_no_slow_line(repo, loop, big, clock):
    line = SlowLine(_parts(1), clock, 0.01)
    known, silent = line.handler, [True] * (pump_module.SLOW_TRIES + 2)

    def handler(request):
        if request.url.path == ACK_PATH and silent:
            silent.pop()
            clock.now += 20
            raise httpx.ReadTimeout("silent")
        return known(request)

    line.handler = handler
    _rounds(_pump(repo, line, _records(loop, big)), clock, 300, lambda: not line.rows)
    assert silent == [] and [ack["failed"] for ack in line.acks] == [False]


@pytest.mark.parametrize("cut_after", [3, 30])
def test_a_website_that_is_away_is_no_slow_line(repo, loop, big, clock, cut_after):
    line = SlowLine(_parts(1), clock, 3)
    pump = _pump(repo, line, _records(loop, big))
    for _ in range(pump_module.SLOW_TRIES + 2):
        line.cut_after = cut_after
        _rounds(pump, clock, 40, lambda before=line.uploads: line.uploads > before)
        if cut_after == 30:
            # It is really away: the next round reaches nobody.
            line.away = True
            _rounds(pump, clock, 1)
            line.away = False
    line.cut_after, line.seconds = None, 1
    _rounds(pump, clock, 40, lambda: not line.rows)
    assert [ack["failed"] for ack in line.acks] == [False]


def test_a_website_that_refuses_a_part_is_no_slow_upload(repo, loop, fake):
    part, = _parts(1)
    portal = RecordsPortal([part], fail_ack=[part["id"]])
    pump = _pump(repo, portal, _records(loop, fake))
    for _ in range(pump_module.SLOW_TRIES + 2):
        pump.run_once()
    portal.fail_ack = set()
    pump.run_once()
    assert portal.acks[0]["failed"] is False


@pytest.mark.parametrize("new_website", [True, False])
def test_311_goes_on_beside_a_slow_upload(repo, loop, fake, monkeypatch, new_website):
    """A resident who reports a hole in the road does not wait for a big file."""
    monkeypatch.setattr(pump_module, "POLL_SECONDS", 0.05)
    created, claims, threads = threading.Event(), [], set()
    upload = _command("records_file_part", {"token": "t", "release": "r", "part": 1}, lease_id=str(uuid.uuid4()))
    report = _command("create_request", _create_payload(_token()), lease_id=str(uuid.uuid4()))

    def handler(request):
        if request.url.path == CLAIM_PATH:
            body = json.loads(request.content)
            claims.append(body)
            # Also a wrong answer with a Records command must not run beside the other one.
            commands = [upload] if len(claims) == 1 else [report, upload] if len(claims) == 2 else []
            return httpx.Response(200, json={"commands": commands, "can_skip_records": new_website})
        if request.url.path == ACK_PATH:
            name = json.loads(request.content)["id"]
            if name == report["id"]:
                threads.add(threading.current_thread())
                created.set()
            elif name == upload["id"]:
                # The upload ends only after the report is in, or after a short time.
                created.wait(5 if new_website else 0.5)
        return httpx.Response(200, json={})

    pump = ResidentCommandPump(
        repo, config=lambda: ("https://portal.example", KEY), records=_records(loop, fake),
        client_factory=lambda **kwargs: httpx.Client(transport=httpx.MockTransport(handler), base_url=kwargs["base_url"]))
    summary = pump.run_once()
    assert summary["acked"] == 1
    assert created.is_set() is new_website
    assert claims[0] == {}
    assert all(body == {"skip_records": True} for body in claims[1:])
    assert bool(claims[1:]) is new_website
    assert [name for name, _ in fake.calls].count("file_part") == 1
    assert threading.current_thread() not in threads
    assert not [one for one in threads if one.is_alive()]


def test_a_stop_during_the_catalog_starts_no_claim(repo, loop, fake):
    portal = RecordsPortal()
    pump = _pump(repo, portal, _records(loop, fake))
    known = portal.handler

    def silent(request):
        if request.url.path == CATALOG_PATH:
            pump._stop.set()
            raise httpx.ReadTimeout("silent")
        return known(request)

    portal.handler = silent
    with pytest.raises(ResidentCommandUnavailable):
        pump.run_once()
    assert CLAIM_PATH not in portal.paths


# ---- a PC without the Records part

def test_a_pc_without_the_records_part_closes_the_page_at_the_start_and_each_hour(repo):
    now = [100.0]
    status = WebsiteStatus("Made-up reason.", clock=lambda: now[0])
    bin_command, read = _command("create_request", _create_payload(_token())), _read()
    portal = RecordsPortal([bin_command, read])
    pump = _pump(repo, portal, ClosedWebsite(status, clock=lambda: now[0]))
    summary = pump.run_once()
    closed = {"open": False, "contact": "", "closed_links": []}
    assert portal.states == [{**closed, "sha256": _sha256(closed)}]
    # The request of a person is left where it is, for the time when Records runs again.
    assert [ack["id"] for ack in portal.acks] == [bin_command["id"]]
    assert summary["skipped"] == 1 and summary["failed"] == 0
    pump.run_once()
    assert len(portal.states) == 1
    now[0] += 3600
    pump.run_once()
    assert len(portal.states) == 2 and status.snapshot()["told_open"] is False


def test_closing_the_page_keeps_the_saved_help_text(repo, caplog):
    now, faults = [100.0], [OSError(SECRET)]

    def contact():
        if faults:
            raise faults.pop()
        return "Records office, 555-0100"

    portal = RecordsPortal()
    status = WebsiteStatus("Made-up reason.", clock=lambda: now[0])
    pump = _pump(repo, portal, ClosedWebsite(status, contact, clock=lambda: now[0]))
    pump.run_once()
    # Nobody knows the text now. It is not wiped, and Townlight tries again.
    assert portal.states == [] and SECRET not in caplog.text
    now[0] += 61
    pump.run_once()
    assert portal.states[0]["contact"] == "Records office, 555-0100"
    assert portal.states[0]["open"] is False


def test_the_saved_help_text_comes_from_the_database_or_is_empty(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'x.sqlite3'}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE request_pile_settings (website_contact TEXT)"))
    assert saved_contact(engine) == ""
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO request_pile_settings VALUES ('Records office')"))
    assert saved_contact(engine) == "Records office"

    class Old:
        def connect(self):
            raise ProgrammingError("x", {}, Exception("no such column"))

    assert saved_contact(Old()) == "" and saved_contact(None) == ""


# ---- faults of the website

def test_a_catalog_fault_still_tries_the_claim_and_is_raised_after_it(repo, loop, fake):
    bin_command, read = _command("create_request", _create_payload(_token())), _read()
    portal = RecordsPortal([bin_command, read])
    known = portal.handler
    portal.handler = lambda request: (
        httpx.Response(503) if request.url.path == CATALOG_PATH else known(request))
    with pytest.raises(ResidentCommandUnavailable):
        _pump(repo, portal, _records(loop, fake)).run_once()
    assert [ack["id"] for ack in portal.acks] == [bin_command["id"], read["id"]]


def test_a_catalog_that_this_pc_cannot_read_claims_nothing(repo, loop, fake, monkeypatch):
    def broken():
        raise OSError("x")
    monkeypatch.setattr(repo, "categories", broken)
    portal = RecordsPortal([_read()])
    with pytest.raises(OSError):
        _pump(repo, portal, _records(loop, fake)).run_once()
    assert CLAIM_PATH not in portal.paths


def test_a_fault_in_a_311_command_does_not_say_that_the_website_is_away(
        repo, loop, fake, monkeypatch):
    def broken(*_):
        raise KeyError("x")
    monkeypatch.setattr(repo, "execute_resident_command", broken)
    records = _records(loop, fake)
    portal = RecordsPortal([_command("create_request", _create_payload(_token()))])
    with pytest.raises(KeyError):
        _pump(repo, portal, records).run_once()
    assert records.status.snapshot()["answers_now"] is True
    pump = _pump(repo, portal, records)
    pump._config = lambda: (_ for _ in ()).throw(OSError("no key file"))
    with pytest.raises(OSError):
        pump.run_once()
    assert records.status.snapshot()["answers_now"] is False


# ---- the real start of the runtime

class SlowWebsite(ThreadingHTTPServer):
    """A website on this computer. It can read an answer very slowly."""

    daemon_threads = True

    def __init__(self, commands=()):
        super().__init__(("127.0.0.1", 0), _SlowHandler)
        self.commands, self.states, self.acks = list(commands), [], []
        self.reading = threading.Event()


class _SlowHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        server, size, answer = self.server, int(self.headers["Content-Length"]), {}
        if self.path == ACK_PATH and size > 1024 * 1024:
            server.reading.set()
            # 64 KiB each half second: 5 MB would take 40 seconds.
            while size > 0:
                size -= len(self.rfile.read(min(size, 64 * 1024)) or b"x" * size)
                time.sleep(0.5)
            return
        body = json.loads(self.rfile.read(size))
        if self.path == CLAIM_PATH:
            answer = {"commands": server.commands}
            server.commands = []
        if self.path == STATE_PATH:
            server.states.append(body)
        if self.path == ACK_PATH:
            server.acks.append(body)
        content = json.dumps(answer).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


@pytest.fixture
def start(monkeypatch, tmp_path, repo):
    """The real app and its real lifespan, with a made-up Records part and a small website."""
    from starlette.routing import Mount
    from townlight_runtime import services, single_instance

    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("TOWNLIGHT_PROFILE_ROOT", str(tmp_path))
    monkeypatch.setenv("TOWNLIGHT_PRODUCT_PROFILE", "records-beta")
    # Nothing here connects to it.
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://nobody@127.0.0.1:9/none")
    monkeypatch.setattr(single_instance, "acquire", lambda **_: None)
    monkeypatch.setattr(single_instance, "release", lambda _: None)
    app = services.create_runtime_app()
    inner = next(route.app for route in app.routes if isinstance(route, Mount))
    inner.state.desktop_service_requests = SimpleNamespace(
        categories=repo.categories, execute_resident_command=repo.execute_resident_command,
        recovery_key=b"k")
    inner.state.desktop_communications = object()
    inner.state.desktop_notification_email = None
    inner.state.desktop_parks = None
    inner.state.desktop_domain_enabled = False
    inner.state.desktop_profile_root = "PROFILE"
    servers = []

    def begin(commands, functions, problem=""):
        website = SlowWebsite(commands)
        servers.append(website)
        threading.Thread(target=website.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{website.server_port}"
        monkeypatch.setenv("TOWNLIGHT_SHARED_STAFF_HOST", "1")
        monkeypatch.setenv("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN", origin)
        monkeypatch.setitem(
            ResidentCommandPump.__init__.__kwdefaults__, "config", lambda: (origin, KEY))
        monkeypatch.setattr(records_website, "website_functions", lambda: functions)
        inner.state.desktop_records_website = WebsiteStatus(problem)
        return website

    yield app, begin
    for website in servers:
        website.shutdown()
        website.server_close()


def _run_app(app, wait_for):
    """Start the app, wait for one thing, stop it. Gives the seconds of the stop."""
    async def visit():
        async with app.router.lifespan_context(app):
            until = time.monotonic() + 15
            while not wait_for() and time.monotonic() < until:
                await asyncio.sleep(0.02)
            assert wait_for()
            began = time.monotonic()
        return time.monotonic() - began

    return asyncio.run(visit())


def test_the_real_start_gives_records_its_loop_and_stops_during_a_call(start, fake):
    app, begin = start
    fake.behaviour["slow"] = "hang"
    website = begin([_read("slow")], (fake, fake.session, fake.bind))
    seconds = _run_app(app, lambda: "read" in fake.names())
    assert seconds < 5 and fake.cancelled.is_set() and fake.open == 0
    assert website.states[0]["open"] is True and website.acks == []


def test_the_real_start_stops_during_a_slow_upload(start, fake):
    app, begin = start

    async def big(_session, _payload, *, profile_root):
        return {"content": "x" * (5 * 1024 * 1024), "root": profile_root}

    fake.file_part = big
    website = begin([_command("records_file_part", {"token": "t", "part": 1})],
                    (fake, fake.session, fake.bind))
    assert _run_app(app, website.reading.is_set) < 30
    assert website.acks == [] and fake.open == 0


def test_the_real_start_without_the_records_part_tells_the_website_that_it_is_closed(start):
    app, begin = start
    website = begin([_read()], None, "This version of Townlight Records has no website part.")
    _run_app(app, lambda: website.states)
    assert website.states[0]["open"] is False and website.states[0]["closed_links"] == []
    assert website.acks == []


def test_a_fault_at_the_first_load_is_tried_again_before_the_page_closes(start, fake, monkeypatch):
    app, begin = start
    website = begin([], (fake, fake.session, fake.bind), PART_BROKEN)
    monkeypatch.setattr(records_website, "website_problem", lambda _app: "")
    _run_app(app, lambda: website.states)
    assert website.states[0]["open"] is True


def test_a_second_fault_closes_the_page(start, monkeypatch):
    app, begin = start
    website = begin([], None, PART_BROKEN)
    monkeypatch.setattr(records_website, "website_problem", lambda _app: PART_BROKEN)
    _run_app(app, lambda: website.states)
    assert website.states[0]["open"] is False


def test_the_real_stop_ends_any_open_mail_sign_in(start, monkeypatch):
    """The runtime's end calls the Records sign-in stop, and it is safe when nothing is open."""
    stopped = []

    async def stop_mail_sign_in():
        stopped.append("stopped")

    monkeypatch.setitem(
        sys.modules,
        "townlight_records.request_pile.mail_sign_in",
        SimpleNamespace(stop_mail_sign_in=stop_mail_sign_in),
    )
    app, _ = start
    _run_app(app, lambda: True)
    assert stopped == ["stopped"]


def test_a_part_that_did_not_load_can_load_the_second_time(monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("TESTING", "1")
    requests = importlib.import_module("townlight_records.requests")
    # An older Records version has no such function.
    monkeypatch.setattr(importlib.import_module("townlight_records.database"), "bind_sources",
                        object(), raising=False)
    name = "townlight_records.requests.website"
    monkeypatch.delattr(requests, "website", raising=False)
    monkeypatch.delitem(sys.modules, name, raising=False)
    (tmp_path / "website.py").write_text("raise OSError('busy')\n", "utf-8")
    monkeypatch.setattr(requests, "__path__", [str(tmp_path)])
    app = SimpleNamespace(state=SimpleNamespace(desktop_domain_enabled=True))
    assert website_problem(app) == PART_BROKEN
    assert "OSError" in caplog.text and "busy" not in caplog.text
    (tmp_path / "website.py").write_text(
        "WebsiteError = create_from_website = read_for_website = reply_from_website = None\n"
        "file_part = intake_state = sort_new_requests = object()\n", "utf-8")
    importlib.invalidate_caches()
    try:
        assert website_problem(app) == "This edition of Townlight has no connection to a town website."
    finally:
        sys.modules.pop(name, None)
        vars(requests).pop("website", None)
