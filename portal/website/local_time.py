# SPDX-License-Identifier: Apache-2.0
"""Read and show times on the clock of the place they belong to."""
import os
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils.dateformat import format as date_format

ZONE_WORDS = {
    "America/New_York": "Eastern Time",
    "America/Detroit": "Eastern Time",
    "America/Indiana/Indianapolis": "Eastern Time",
    "America/Chicago": "Central Time",
    "America/Denver": "Mountain Time",
    "America/Boise": "Mountain Time",
    "America/Phoenix": "Mountain Standard Time all year",
    "America/Los_Angeles": "Pacific Time",
    "America/Anchorage": "Alaska Time",
    "America/Puerto_Rico": "Atlantic Standard Time all year",
    "Pacific/Honolulu": "Hawaii Time",
    "Pacific/Guam": "Guam Time",
    "UTC": "Coordinated Universal Time",
    "Etc/UTC": "Coordinated Universal Time",
}


def zone(name):
    """Return the named time zone, or None when it is missing or unknown."""
    if not isinstance(name, str) or not name:
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return None


def zone_words(name):
    words = ZONE_WORDS.get(name) or "%s time" % name.rsplit("/", 1)[-1].replace("_", " ")
    return "%s (%s)" % (words, name)


def readings(wall, tz):
    """Return each real moment that the clock time ``wall`` can mean in ``tz``.

    One moment is normal. None means the clocks skip that time. Two means the
    clocks go back and show it twice; the earlier moment comes first.
    """
    found = []
    for fold in (0, 1):
        moment = wall.replace(tzinfo=tz, fold=fold)
        if moment.astimezone(UTC).astimezone(tz).replace(tzinfo=None) != wall:
            continue
        if not found or found[0].utcoffset() != moment.utcoffset():
            found.append(moment)
    return found


def after_gap(wall, tz):
    """Return the first clock time after ``wall`` that the clocks do show."""
    for minutes in range(1, 24 * 60):
        later = wall.replace(second=0) + timedelta(minutes=minutes)
        if readings(later, tz):
            return later
    return None


def parse(value):
    """Return a datetime with a time zone from an ISO text, or None."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(value, datetime) or value.utcoffset() is None:
        return None
    return value


def words(value, zone_name=None):
    """Show a stored time as ``July 4, 2027, 2 p.m. MDT``.

    Without a zone, use the display zone the city set for the portal, and then
    the offset that the stored time carries. Other values come back unchanged.
    """
    moment = parse(value)
    if moment is None:
        return value
    tz = zone(zone_name) or zone(os.environ.get("TOWNLIGHT_DISPLAY_TIMEZONE", ""))
    if tz is not None:
        try:
            moment = moment.astimezone(tz)
        except OverflowError:
            return value
    name = moment.tzname() or ""
    if name[:1] in "+-":
        name = "UTC" + name
    return ("%s %s" % (date_format(moment, "F j, Y, P"), name)).strip()
