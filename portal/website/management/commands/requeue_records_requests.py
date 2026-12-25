# SPDX-License-Identifier: Apache-2.0
"""Offer records requests again after the city's computer was restored from a backup."""
from datetime import date, datetime, time

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from website import records_store
from website.records_words import town_zone
from website.resident_inbox import ResidentInboxUnavailable


class Command(BaseCommand):
    help = (
        "Offer the records requests that this website got since a day to the city's "
        "computer again. Only requests of the last 30 days are still here. A request "
        "that the city's computer still has stays one request."
    )

    def add_arguments(self, parser):
        parser.add_argument("--since", required=True, help="First day, for example 2026-12-20")

    def handle(self, *args, **options):
        try:
            day = date.fromisoformat(options["since"])
        except ValueError:
            raise CommandError("Write the day as year-month-day, for example 2026-12-20.") from None
        since = datetime.combine(day, time.min, tzinfo=town_zone())
        if since > timezone.now():
            raise CommandError("This day is in the future.")
        try:
            offered, unreadable = records_store.requeue(since)
        except ResidentInboxUnavailable:
            raise CommandError(
                "The key file is missing. Set TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE.") from None
        # Counts only: no name, text or link.
        self.stdout.write("Requests offered again: %d" % offered)
        if unreadable:
            self.stdout.write(
                "Requests that the present key file cannot read: %d. "
                "They were not offered." % unreadable)
