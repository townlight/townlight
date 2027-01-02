# SPDX-License-Identifier: Apache-2.0
"""Records requests from the town's website: the city-PC side of the pump.

The resident-command pump runs on a thread. Records runs on the event loop of the
runtime. ``RecordsWebsite`` hands one call over, with a time limit, and turns each
end into one of three: a result, ``RecordsRefused`` (one of four codes) or
``RecordsLater`` (nothing is acknowledged, the website sends the command again).

Nothing here logs a payload, a token or the text of an error. A database error holds
the words, the name and the contact of the requester. Only its type is logged.
"""
from __future__ import annotations

import importlib.util
import logging
import os
import sys
import threading
import time
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from .publisher_queue import publisher_config
from .website_pause import PAUSED, WebsitePausedError

LOG = logging.getLogger(__name__)

STATE_PATH = "/townlight/v1/resident/records-state/"
RECORDS_OPERATIONS = frozenset(
    {"records_create", "records_read", "records_reply", "records_file_part"}
)
FAILURE_CODES = frozenset({"not-found", "closed", "gone", "invalid"})

CALL_SECONDS = 25
CANCEL_SECONDS = 5
# After this much Records work in one round no other Records command starts, so the next
# claim of 311, communications and parks does not wait for a long row of slow commands.
ROUND_SECONDS = 25
# The website leases a command for 120 seconds. Start nothing that cannot be done by then.
START_SECONDS = 90
LEASE_SECONDS = 110
STATE_SECONDS = 600
SORT_AGAIN_SECONDS = 60
STATE_AGAIN_SECONDS = 60
STUCK_SECONDS = 3600
FORGET_SECONDS = 2 * 3600
MAX_TROUBLED = 500

PART_BROKEN = ("The website part of Townlight Records did not start. Restart Townlight. "
               "If this stays, the log of this PC says why.")


class RecordsLater(Exception):
    """Not possible now. The command is not acknowledged and comes again."""


class RecordsRefused(Exception):
    """Records refused the command for good, with one of the four agreed codes."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class WebsitePartBroken(Exception):
    """This Records version has the website part, but it could not be loaded."""


def _has_module(name):
    """Is this module part of the installed Records version? It is not loaded here."""
    if name in sys.modules:
        return sys.modules[name] is not None
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError as error:
        if name.startswith(str(error.name)):
            return False
        raise


def _load(name, load):
    """``load()``, or ``None`` for an older version. A fault in the part is not an older version."""
    try:
        return load() if _has_module(name) else None
    except Exception as error:  # noqa: BLE001 - the rest of Records must still start
        LOG.error("Records website: %s is there but does not load (%s, module %s)",
                  name, type(error).__name__, getattr(error, "name", None) or "not known")
        raise WebsitePartBroken from None


def website_functions():
    """The website part of Records, or ``None`` when this Records version has none."""
    def load():
        from townlight_records.requests import website
        from townlight_records.database import async_session_maker, bind_sources
        return website, async_session_maker, bind_sources

    return _load("townlight_records.requests.website", load)


def website_models():
    """The website tables for the schema check. Empty when this PC cannot use them."""
    def load():
        from townlight_records.models import request_website as models
        return (models.RequestWebAccess, models.RequestWebClosedLink,
                models.RequestWebReceipt, models.RequestWebRelease)

    try:
        return _load("townlight_records.models.request_website", load) or ()
    except WebsitePartBroken:
        return ()


def saved_contact(engine):
    """The help text that is saved here, without the website part of Records. "" when none is."""
    if engine is None:
        return ""
    try:
        with engine.connect() as connection:
            return connection.execute(
                text("SELECT website_contact FROM request_pile_settings")).scalar() or ""
    except ProgrammingError:
        return ""  # This Records version has no such text.


def website_problem(app):
    """Why this PC cannot take requests from the website, in plain words, or ``""``."""
    state = app.state
    if not getattr(state, "desktop_domain_enabled", False):
        return "Records is not started yet on this PC."
    try:
        if website_functions() is None:
            return "This version of Townlight Records has no website part."
    except WebsitePartBroken:
        return PART_BROKEN
    if (getattr(state, "desktop_service_requests", None) is None
            or getattr(state, "desktop_communications", None) is None):
        return "This edition of Townlight has no connection to a town website."
    if os.getenv("TOWNLIGHT_SHARED_STAFF_HOST") != "1":
        return "This PC is not set up as the town's main Townlight PC."
    if not os.getenv("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN"):
        return "The address of the town website is not set on this PC."
    return ""


def _config_problem(config):
    try:
        config()
    except WebsitePausedError:
        return PAUSED
    except (ValueError, OSError):
        return "The address of the town website or its key file is missing or not valid on this PC."
    return ""


def _reason(error):
    # The text of a RecordsLater is only the type of the first error.
    return str(error) if isinstance(error, RecordsLater) else type(error).__name__


def _now():
    return datetime.now(UTC).isoformat()


class WebsiteStatus:
    """What the settings screen may know. It never holds the key or the name of its file."""

    def __init__(self, problem="", *, config=publisher_config, clock=time.monotonic):
        self.problem = problem
        self._config = config
        self._clock = clock
        self._lock = threading.Lock()
        self._facts = {"last_connected_at": None, "answers_now": False, "waiting": 0,
                       "oldest_waiting_at": None, "unreadable": 0, "told_open": None,
                       "told_at": None}
        self._troubled = {}

    def claimed(self, content):
        def count(name):
            value = content.get(name)
            return value if type(value) is int and value > 0 else 0

        oldest = content.get("records_oldest_at")
        try:
            oldest = datetime.fromisoformat(oldest).isoformat() if oldest else None
        except (TypeError, ValueError):
            oldest = None
        with self._lock:
            self._facts.update(last_connected_at=_now(), answers_now=True,
                               waiting=count("records_waiting"), oldest_waiting_at=oldest,
                               unreadable=count("unreadable"))

    def lost(self):
        with self._lock:
            self._facts["answers_now"] = False

    def told(self, is_open):
        with self._lock:
            self._facts.update(told_open=is_open, told_at=_now())

    def trouble(self, command_id):
        now = self._clock()
        with self._lock:
            self._troubled = {key: value for key, value in self._troubled.items()
                              if now - value[1] < FORGET_SECONDS}
            first = self._troubled.get(command_id, (now, now))[0]
            if command_id in self._troubled or len(self._troubled) < MAX_TROUBLED:
                self._troubled[command_id] = (first, now)

    def last_trouble(self, command_id):
        """When this command failed last, or 0 when it did not."""
        with self._lock:
            return self._troubled.get(command_id, (0, 0))[1]

    def settled(self, command_id):
        with self._lock:
            self._troubled.pop(command_id, None)

    def snapshot(self):
        # The address and the key can be put right or lost while the program runs.
        problem = self.problem or _config_problem(self._config)
        now = self._clock()
        with self._lock:
            facts = dict(self._facts)
            stuck = sum(1 for first, last in self._troubled.values()
                        if last - first >= STUCK_SECONDS and now - last < FORGET_SECONDS)
        origin = "" if problem else self._config()[0]
        return {"connected": not problem, "problem": problem, "origin": origin,
                "paused": problem == PAUSED,
                **facts, "stuck": stuck}


class RecordsWebsite:
    takes_commands = True

    def __init__(self, app, loop, status, *, functions=None, clock=time.monotonic,
                 call_seconds=CALL_SECONDS, cancel_seconds=CANCEL_SECONDS):
        self._app = app
        self._loop = loop
        self.status = status
        self._website, self._sessions, self._bind = functions or website_functions()
        self._clock = clock
        self._call_seconds = call_seconds
        self._cancel_seconds = cancel_seconds
        self._running = None
        self._told = None
        self._state_after = None
        self._state_failed = None
        self._sort_after = None
        self._warned = set()

    # ---- the hand-over from the thread to the event loop

    def _call(self, stop, function, *args, **kwargs):
        """Run one Records function on the event loop and wait for its end."""
        if stop.is_set():
            raise RecordsLater("Stopping")
        if self._running is not None and not self._running.is_set():
            # A cancelled call did not end yet. Nothing starts beside it.
            raise RecordsLater("StillBusy")
        ended = self._running = threading.Event()
        box = {}

        async def run():
            async with self._sessions() as session:
                self._bind(session, self._app.state)
                return await function(session, *args, **kwargs)

        def finished(task):
            # Reading the error here also keeps asyncio from logging it with its values.
            if task.cancelled():
                box["later"] = "TimeoutError"
            elif (error := task.exception()) is None:
                box["result"] = task.result()
            elif (isinstance(error, self._website.WebsiteError)
                    and getattr(error, "code", None) in FAILURE_CODES):
                box["refused"] = error.code
            else:
                box["later"] = type(error).__name__
            ended.set()

        def start():
            if "off" not in box:
                box["task"] = self._loop.create_task(run())
                box["task"].add_done_callback(finished)

        def cancel():
            box["off"] = True
            if "task" in box:
                box["task"].cancel()
            else:
                ended.set()

        try:
            self._loop.call_soon_threadsafe(start)
            until = self._clock() + self._call_seconds
            while not ended.wait(0.1):
                if stop.is_set() or self._clock() >= until:
                    self._loop.call_soon_threadsafe(cancel)
                    # A cancelled call rolls back. Wait for that before the next one starts.
                    ended.wait(self._cancel_seconds)
                    break
        except RuntimeError:
            raise RecordsLater("The event loop does not run") from None
        if "refused" in box:
            raise RecordsRefused(box["refused"])
        if "result" not in box:
            raise RecordsLater(box.get("later", "TimeoutError"))
        return box["result"]

    def _warn(self, what, reason):
        if what not in self._warned:
            self._warned.add(what)
            LOG.warning("Records website: %s is not possible now (%s); will retry", what, reason)

    def execute(self, stop, command_id, operation, payload):
        """One command. The payload goes on as it came: Records checks it."""
        website = self._website
        try:
            if operation == "records_create":
                result = self._call(stop, website.create, command_id, payload)
            elif operation == "records_read":
                result = self._call(stop, website.read, payload)
            elif operation == "records_reply":
                result = self._call(stop, website.reply, command_id, payload)
            elif operation == "records_file_part":
                result = self._call(stop, website.file_part, payload,
                                    profile_root=self._app.state.desktop_profile_root)
            else:
                raise RecordsLater("Unknown operation")
        except RecordsLater as error:
            if not stop.is_set():
                self.status.trouble(command_id)
                self._warn("a command", error)
            raise
        self._warned.discard("a command")
        return result

    # ---- after the commands

    def tell_state(self, stop, send, digest):
        """Send open, contact and replaced links: at the start, on a change, and now and then.

        A fault waits a minute, because an address that does not answer costs 20 seconds.
        Another state than the one that failed goes at once.
        """
        waits = self._state_after is not None and self._clock() < self._state_after
        if waits and self._state_failed is None:
            return
        failed = None
        try:
            state = self._state(stop)
            body = {name: state[name] for name in ("open", "contact", "closed_links")}
            body["sha256"] = failed = digest(body)
            now = self._clock()
            if waits and failed == self._state_failed:
                return
            if (self._told is not None and self._told[0] == body["sha256"]
                    and 0 <= now - self._told[1] < STATE_SECONDS):
                return
            send(body)
        except Exception as error:  # noqa: BLE001 - it must never stop the other parts
            self._state_failed = failed
            self._state_after = self._clock() + STATE_AGAIN_SECONDS
            if not stop.is_set():
                self._warn("the message about open or closed", _reason(error))
            return
        self._state_after = self._state_failed = None
        self._told = (body["sha256"], now)
        self._warned.discard("the message about open or closed")
        self.status.told(body["open"])

    def _state(self, stop):
        return self._call(stop, self._website.intake_state)

    def sort(self, stop):
        """Marks and piles for the new requests, after a round. Records allows it once a minute."""
        now = self._clock()
        if self._sort_after is not None and now < self._sort_after:
            return
        try:
            self._call(stop, self._website.sort_new_requests)
        except Exception as error:  # noqa: BLE001 - it must never stop the other parts
            # A fault must not put the same work on the database every five seconds.
            self._sort_after = self._clock() + SORT_AGAIN_SECONDS
            if not stop.is_set():
                self._warn("the sorting of new requests", _reason(error))
            return
        self._sort_after = None
        self._warned.discard("the sorting of new requests")


class ClosedWebsite(RecordsWebsite):
    """Stands in when the Records part cannot run here.

    The claims of 311 alone keep the page for records requests open, and nobody would fetch
    the requests. So the website hears that it is closed. Links that a person replaced stay
    closed there: an empty list closes nothing and opens nothing again. The help text stays,
    because each page of the website shows it.
    """

    takes_commands = False

    def __init__(self, status, contact=lambda: "", *, clock=time.monotonic):
        super().__init__(None, None, status, functions=(None, None, None), clock=clock)
        self._contact = contact

    def _state(self, _stop):
        return {"open": False, "contact": self._contact(), "closed_links": []}


__all__ = [
    "PART_BROKEN", "RECORDS_OPERATIONS", "STATE_PATH", "ClosedWebsite", "RecordsLater",
    "RecordsRefused", "RecordsWebsite", "WebsiteStatus", "saved_contact", "website_functions", "website_models", "website_problem",
]
