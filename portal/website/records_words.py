# SPDX-License-Identifier: Apache-2.0
"""Dates, sizes and status lines of the records pages, on the town's clock."""
import os
import unicodedata
from datetime import UTC, date

from django.utils.dateformat import format as date_format

from . import local_time

STATUS = {
    "waiting": "Sent. Waiting for the town's computer to pick it up.",
    "received": "The town has your request.",
    "question": "The town has a question for you. See Messages.",
    "searching": "The town is looking for the records.",
    "checking": "The town is checking the records and the answer.",
    "finished": "The town has finished its answer. If you did not get it, contact the town.",
    "ready": "Your answer is ready.",
}


def _named_zone():
    return local_time.zone(os.environ.get("TOWNLIGHT_DISPLAY_TIMEZONE", ""))


def town_zone():
    return _named_zone() or UTC


def _format(moment, pattern):
    return date_format(moment.astimezone(town_zone()), pattern)


def _clock(moment, pattern):
    # Without the town's time zone the clock time is UTC, and the page says so.
    return _format(moment, pattern) + ("" if _named_zone() else " UTC")


def long_time(moment):
    """Friday, December 25, 2026, 10:02 AM"""
    return _clock(moment, "l, F j, Y, g:i A")


def short_time(moment):
    """Friday, December 25, 10:07 AM"""
    return _clock(moment, "l, F j, g:i A")


def day(moment):
    """January 24, 2027"""
    return _format(moment, "F j, Y")


def since(moment, now):
    """December 23, and with the time when that is today."""
    if moment.astimezone(town_zone()).date() == now.astimezone(town_zone()).date():
        return _clock(moment, "F j, g:i A")
    return _format(moment, "F j")


def due(status, now):
    """The date line: a list of sentences, and if the date has passed."""
    if not status or status["status"] in ("finished", "ready"):
        return [], False
    if status["due"] is None:
        return ["The town has not set a date yet."], False
    when = date.fromisoformat(status["due"])
    words = date_format(when, "l, F j, Y")
    passed = when < now.astimezone(town_zone()).date()
    lines = [("The date was %s. It has passed." if passed
              else "The town expects to answer by %s.") % words]
    if not status["due_checked"]:
        lines.append("The computer counted this date. A person has not checked it yet.")
    return lines, passed


def visible(name):
    """A file name without characters that hide or turn the text around it."""
    return "".join(
        char for char in name if unicodedata.category(char) not in ("Cc", "Cf", "Cs", "Zl", "Zp")
    ).strip() or "file"
