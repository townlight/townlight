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
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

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
    STATE_PATH,
    RecordsLater,
    RecordsRefused,
    RecordsWebsite,
    WebsiteStatus,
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


def test_a_state_that_was_not_accepted_goes_again(repo, loop, fake):
    records = _records(loop, fake)
    portal = RecordsPortal(state_status=503)
    pump = _pump(repo, portal, records)
    pump.run_once()
    assert records.status.snapshot()["told_open"] is None
    portal.state_status = 200
    pump.run_once()
    assert len(portal.states) == 2 and records.status.snapshot()["told_open"] is True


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
        now[0] += 120
    assert status.snapshot()["stuck"] == 1
    status.settled(name)
    assert status.snapshot()["stuck"] == 0
    for number in range(2 * records_website.MAX_TROUBLED):
        status.trouble(str(number))
    assert len(status._troubled) == records_website.MAX_TROUBLED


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
    with pytest.raises(RecordsRefused):
        raise RecordsRefused("gone")
