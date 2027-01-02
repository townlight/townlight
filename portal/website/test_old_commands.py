# SPDX-License-Identifier: Apache-2.0
# Copyright (c) The CivicSuite Authors
"""Old messages of 311, Parks and the news leave this server. Made-up data only."""
import uuid
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from website import records_store
from website.models import ResidentCommand


class OldCommandsTests(TestCase):
    def row(self, operation, state, days, lease=False):
        now = timezone.now()
        row = ResidentCommand.objects.create(
            owner_session_digest64="a" * 64, operation=operation, state=state,
            encrypted_payload="made-up", payload_sha256="b" * 64,
            lease_id=uuid.uuid4() if lease else None,
            lease_until=now + timedelta(minutes=1) if lease else None)
        then = now - timedelta(days=days)
        ResidentCommand.objects.filter(pk=row.pk).update(created_at=then, updated_at=then)
        return row.pk

    def left(self, *rows):
        records_store.clean()
        return set(ResidentCommand.objects.filter(pk__in=rows).values_list("pk", flat=True))

    def test_a_finished_change_stays_30_days(self):
        old = [self.row(name, state, 31) for name in ("create_request", "parks_create_booking", "comms_subscribe")
               for state in ("completed", "failed")]
        young = self.row("create_request", "completed", 29)
        self.assertEqual(self.left(*old, young), {young})

    def test_a_look_at_personal_data_stays_one_day(self):
        old = [self.row(name, "completed", 2) for name in records_store.OTHER_LOOKS]
        young = self.row("parks_read_household", "completed", 0)
        self.assertEqual(self.left(*old, young), {young})

    def test_a_new_request_that_waits_is_never_lost(self):
        waits = [self.row("create_request", "queued", 400), self.row("upload_attachment", "claimed", 400)]
        self.assertEqual(self.left(*waits), set(waits))

    def test_a_look_that_nobody_waits_for_leaves_but_not_while_the_city_has_it(self):
        gone, kept = self.row("read_request", "queued", 2), self.row("read_request", "claimed", 2, lease=True)
        self.assertEqual(self.left(gone, kept), {kept})

    def test_each_operation_has_a_time(self):
        """A new kind of message must not stay for ever."""
        rows = [self.row(name, "completed", 400) for name, _ in ResidentCommand.OPERATIONS]
        self.assertEqual(self.left(*rows), set())
