# SPDX-License-Identifier: Apache-2.0
"""Show stored values to residents in plain words."""
from datetime import date, time

from django import template
from django.utils.dateformat import format as date_format
from django.utils.dateformat import time_format
from django.utils.translation import get_language_info

from website import local_time

register = template.Library()

DAYS = (
    ("mon", "Monday"), ("tue", "Tuesday"), ("wed", "Wednesday"), ("thu", "Thursday"),
    ("fri", "Friday"), ("sat", "Saturday"), ("sun", "Sunday"),
)
REASONS = {
    "closure_conflict": "The place is closed at that time.",
    "booking_conflict": "Another booking is too close to that time.",
}


@register.filter
def when(value, zone_name=None):
    return local_time.words(value, zone_name)


@register.filter
def day(value):
    try:
        return date_format(date.fromisoformat(value), "F j, Y")
    except (TypeError, ValueError):
        return value


@register.filter
def money(value, currency="USD"):
    if isinstance(value, bool) or not isinstance(value, int):
        return value
    amount = "%s%s.%02d" % ("-" if value < 0 else "", format(abs(value) // 100, ","), abs(value) % 100)
    if currency == "USD":
        return amount.replace("-", "-$") if value < 0 else "$" + amount
    return ("%s %s" % (amount, currency or "")).strip()


def _clock(value):
    return "midnight" if value == "24:00" else time_format(time.fromisoformat(value), "P")


@register.filter
def opening_hours(value):
    """Turn the catalogue's opening hours into one (day, text) pair a day."""
    if not isinstance(value, dict) or not value:
        return []
    rows = []
    for key, name in DAYS:
        windows = value.get(key) or []
        if windows == [["00:00", "24:00"]]:
            rows.append((name, "Open all day"))
        else:
            rows.append((name, " and ".join(
                "%s to %s" % (_clock(start), _clock(stop)) for start, stop in windows
            ) or "Closed"))
    return rows


@register.filter
def ages(program):
    """Say in words which ages a program accepts, or nothing if it has no limit."""
    low, high = program.get("min_age"), program.get("max_age")
    if low is not None and high is not None:
        return "Age %s only" % low if low == high else "Ages %s to %s" % (low, high)
    if low is not None:
        return "Ages %s and older" % low
    if high is not None:
        return "Ages %s and younger" % high
    return ""


@register.filter
def reason(value):
    return REASONS.get(value) or plain(value)


@register.filter
def plain(value):
    return value.replace("_", " ").capitalize() if isinstance(value, str) else value


@register.filter
def language_name(code):
    try:
        return get_language_info(code)["name"]
    except (KeyError, TypeError, AttributeError):
        return code
