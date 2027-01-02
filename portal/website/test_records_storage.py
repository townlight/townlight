# SPDX-License-Identifier: Apache-2.0
"""Records requests on the website: files, limits, fair share, cleaning and repair."""
import json
import os
import re
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.db import connection
from django.db.models import QuerySet
from django.test import Client, SimpleTestCase
from django.utils import timezone

from website import parks_catalog, records_store
from website.models import (
    RecordsFileJob,
    RecordsLink,
    ResidentCommand,
)
from website.publisher_receiver import MAX_MANIFEST
from website.records_state import digest_of
from website.resident_forms import MAX_ATTACHMENT_BYTES
from website.resident_inbox import MAX_RECORDS_ACK_BYTES, ResidentInboxRejected, _claim_owner, enqueue
from website.test_records_requests import (
    CONTACT,
    START,
    Person,
    RecordsCase,
    later,
    sha,
)
from website.townlight import max_release

MIB = 1024**2


def town_day(days=0):
    """A day on the town's clock, which is not always the day in UTC."""
    moment = timezone.now() + timedelta(days=days)
    return moment.astimezone(ZoneInfo("America/Denver")).date().isoformat()


class FileTests(RecordsCase):
    def setUp(self):
        super().setUp()
        self.path, self.token = self.person.ask()
        self.city.work()

    def list_files(self):
        """Bring a new list of files to the page."""
        ResidentCommand.objects.filter(operation="records_read").delete()
        self.person.get(self.path)
        self.city.work()
        return self.person.get(self.path)

    def url(self, release):
        return self.path + "files/%s/" % release

    def get_ready(self, release):
        self.list_files()
        self.assertEqual(self.person.send(self.url(release)).status_code, 303)
        while self.city.work():
            pass
        return self.person.get(self.path)

    def test_a_file_in_parts(self):
        content = os.urandom(9 * MIB)
        release = self.city.release(self.token, "Résumé of <permits>\u202e.pdf", content)
        page = self.list_files()
        self.assertWords(page, "Your answer is ready.", "You can get this file until", "9.0", "Get this file")
        self.assertNotIn("\u202e", page.content.decode())
        self.person.send(self.url(release))
        self.assertWords(self.person.follow(), "Getting your file: 0 of 3 parts. Choose Look again.")
        self.assertEqual(self.person.get(self.url(release)).status_code, 303)
        with patch("website.resident_inbox.FILE_PARTS_IN_CLAIM", 2):
            self.city.work()
        self.assertWords(self.person.get(self.path), "Getting your file: 2 of 3 parts.")
        self.city.work()
        self.assertWords(self.person.get(self.path), "Save the file")
        sent = self.person.get(self.url(release))
        self.assertEqual(sent.status_code, 200)
        self.assertEqual(b"".join(sent.streaming_content), content)
        self.assertEqual(sent["Content-Type"], "application/octet-stream")
        self.assertEqual(
            sent["Content-Disposition"], 'attachment; filename="R_sum_ of _permits_.pdf"')
        self.assertEqual(sent["Content-Length"], str(len(content)))
        self.assertEqual(sent["X-Content-Type-Options"], "nosniff")
        self.assertEqual(sent["Cache-Control"], "no-store")
        # The payloads with the token are blank after the acknowledgement.
        self.assertEqual(set(ResidentCommand.objects.filter(operation="records_file_part")
                             .values_list("encrypted_payload", flat=True)), {""})

    def test_safe_names(self):
        for name, safe in (
            ("..\\..\\con.pdf", "_.._con.pdf"), ("CON", "file-CON"), ('a"\r\nSet-Cookie: x', "a_Set-Cookie_ x"),
            ("…", "_"), ("x" * 900 + ".pdf", "x" * 180 + ".pdf"),
        ):
            with self.subTest(name=name):
                self.city.requests[sha(self.token)]["files"].clear()
                release = self.city.release(self.token, name, b"x")
                self.get_ready(release)
                self.assertEqual(self.person.get(self.url(release))["Content-Disposition"],
                                 'attachment; filename="%s"' % safe)

    def test_an_empty_file(self):
        release = self.city.release(self.token, "empty.txt", b"")
        self.get_ready(release)
        self.assertEqual(b"".join(self.person.get(self.url(release)).streaming_content), b"")

    def test_100_mib_arrives_whole_and_more_is_not_listed(self):
        block = os.urandom(MIB)
        content = b"".join(bytes([n]) + block[1:] for n in range(100))
        release = self.city.release(self.token, "big.bin", content)
        self.get_ready(release)
        self.assertEqual(RecordsFileJob.objects.get().parts, 25)
        for item in (i for i in self.city.seen if i["operation"] == "records_file_part"):
            self.assertLessEqual(item["payload"]["part"], 25)
        sent = self.person.get(self.url(release))
        self.assertEqual(sha(b"".join(sent.streaming_content)), sha(content))
        self.city.requests[sha(self.token)]["files"][0]["size"] = 100 * MIB + 1
        self.assertNotWords(self.list_files(), "big.bin")

    def test_one_changed_byte_from_the_city_stops_the_file(self):
        release = self.city.release(self.token, "a.pdf", b"right")
        for change in ({"content": "d3Jvbmc="}, {"part": 2}, {"parts": 2}, {"size": 6},
                       {"sha256": "0" * 64}, {"part_sha256": "0" * 64}, {"content": "%%%"},
                       {"release_id": self.token}, {"name": None},
                       {"content": "d3Jvbmc=", "part_sha256": sha(b"wrong")}):
            with self.subTest(change=change):
                self.list_files()
                self.person.send(self.url(release))
                item, = self.city.claim()
                result, _ = self.city.do(item)
                self.assertEqual(self.city.ack(item, {**result, **change}).status_code, 200)
                if "part_sha256" in change and "content" in change:
                    # The part agrees with itself, so only the whole file shows it.
                    self.assertEqual(self.person.get(self.url(release)).status_code, 502)
                page = self.person.get(self.url(release))
                self.assertEqual(page.status_code, 502)
                self.assertWords(page, "You did not get the file.")
                self.assertNotIn(b"wrong", page.content)
                self.assertFalse(ResidentCommand.objects.filter(
                    operation="records_file_part", state="completed").exists())

    def test_changed_bytes_on_this_server_stop_the_file(self):
        release = self.city.release(self.token, "a.pdf", b"right")
        self.get_ready(release)
        row = ResidentCommand.objects.get(operation="records_file_part")
        cipher = Fernet(self.key_file.read_bytes())
        part = json.loads(cipher.decrypt(row.encrypted_result.encode()))
        part.update(content="d3Jvbmc=", part_sha256=sha(b"wrong"))
        ResidentCommand.objects.filter(pk=row.pk).update(
            encrypted_result=cipher.encrypt(json.dumps(part).encode()).decode())
        self.assertEqual(self.person.get(self.url(release)).status_code, 502)

    def test_take_back(self):
        content = os.urandom(5 * MIB)
        release = self.city.release(self.token, "wrong.pdf", content)
        facts = self.city.requests[sha(self.token)]
        # While the parts arrive: the next part is refused.
        self.list_files()
        self.person.send(self.url(release))
        first, second = self.city.claim()
        self.city.ack(first, *self.city.do(first))
        listed = facts["files"].pop()
        facts["taken_back"] = [{"kind": "file", "at": "2026-12-28T12:00:00-07:00"}]
        self.city.ack(second, *self.city.do(second))
        self.assertEqual(self.person.get(self.url(release)).status_code, 410)
        self.assertFalse(ResidentCommand.objects.filter(
            operation="records_file_part", state="completed").exists())
        page = self.list_files()
        self.assertWords(page, "The town took back a file on December 28, 2026. "
                               "Please contact the town if you have questions.")
        self.assertNotWords(page, "wrong.pdf")
        # After all parts arrived: the next answer of the city's computer stops it.
        facts["files"].append(listed)
        self.get_ready(release)
        self.assertEqual(self.person.get(self.url(release)).status_code, 200)
        facts["files"].clear()
        self.list_files()
        self.assertEqual(self.person.get(self.url(release)).status_code, 410)

    def test_after_15_minutes_nothing_is_served_also_without_cleaning(self):
        release = self.city.release(self.token, "a.pdf", b"content")
        self.get_ready(release)
        with patch("website.records_store.clean"):
            with later(minutes=14):
                self.assertEqual(self.person.get(self.url(release)).status_code, 200)
            with later(minutes=16):
                self.assertEqual(self.person.get(self.url(release)).status_code, 410)
        with later(minutes=16):
            self.person.get(START)
        self.assertFalse(RecordsFileJob.objects.exists())
        self.assertFalse(ResidentCommand.objects.filter(operation="records_file_part").exists())

    def test_after_the_end_date_the_file_cannot_be_fetched(self):
        release = self.city.release(self.token, "a.pdf", b"content", days=5 / 1440)
        self.get_ready(release)
        with later(minutes=6), patch("website.records_store.clean"):
            self.assertEqual(self.person.get(self.url(release)).status_code, 410)
            page = self.person.get(self.path)
            self.assertNotWords(page, "a.pdf")
            start = self.person.get(START)
            self.assertEqual(self.person.send(self.url(release), page=start).status_code, 404)

    def test_one_file_at_a_time_and_not_while_the_city_computer_is_off(self):
        first = self.city.release(self.token, "a.pdf", b"a")
        second = self.city.release(self.token, "b.pdf", b"b")
        self.list_files()
        self.person.send(self.url(first))
        self.person.follow()
        self.assertEqual(self.person.send(self.url(first)).status_code, 303)
        self.person.follow()
        page = self.person.send(self.url(second))
        self.assertEqual(page.status_code, 409)
        self.assertWords(page, "You can get one file at a time.")
        self.assertEqual(ResidentCommand.objects.filter(operation="records_file_part").count(), 1)
        self.city.work()
        self.person.get(self.path)
        self.assertEqual(self.person.send(self.url(second)).status_code, 303)
        self.assertEqual(self.person.get(self.url(first)).status_code, 410)
        self.city.work()
        with later(minutes=11):
            page = self.person.get(self.path)
            self.assertWords(page, "so it cannot send files", "has not answered since")
            self.assertNotWords(page, "Get this file")
            page = self.person.send(self.url(first), page=self.person.get(START))
            self.assertEqual(page.status_code, 409)

    def test_an_old_page_asks_for_a_new_list(self):
        release = self.city.release(self.token, "a.pdf", b"a")
        page = self.list_files()
        with later(minutes=20):
            self.city.state()
            answer = self.person.send(self.url(release), page=page)
            self.assertEqual(answer.status_code, 409)
            self.assertWords(answer, "This page was too old.")
            self.assertEqual(self.city.work(), ["records_read"])

    def test_a_part_that_the_city_refuses_is_not_called_damaged(self):
        release = self.city.release(self.token, "a.pdf", b"a")
        self.list_files()
        self.person.send(self.url(release))
        self.city.requests[sha(self.token)]["files"].clear()
        self.city.work()
        page = self.person.get(self.path)
        self.assertWords(page, "The town's computer did not send this file.")
        self.assertNotWords(page, "did not arrive as the town sent it")

    def test_not_too_many_files_at_once(self):
        now = timezone.now()
        for number in range(20):
            RecordsFileJob.objects.create(
                token_sha256=sha(str(number)), encrypted_file="", parts=1, started_at=now)
        release = self.city.release(self.token, "a.pdf", b"a")
        self.list_files()
        self.assertEqual(self.person.send(self.url(release)).status_code, 429)


class ShareTests(RecordsCase):
    def crowd(self, count, operation="records_create"):
        """Waiting rows of other people, each one readable."""
        from website.resident_inbox import _canonical, _fernet
        body = _canonical({"token": "x" * 43, "text": "Crowd"}, 1000)
        sealed = _fernet().encrypt(body).decode()
        earlier = timezone.now() - timedelta(minutes=5)
        rows = ResidentCommand.objects.bulk_create([ResidentCommand(
            owner_session_digest64=sha("%s-%d" % (operation, n)), operation=operation,
            encrypted_payload=sealed, payload_sha256=sha(body)) for n in range(count)])
        ResidentCommand.objects.filter(pk__in=[row.pk for row in rows]).update(created_at=earlier)

    def operations(self):
        return [item["operation"] for item in self.city.claim()]

    def test_2000_waiting_requests_do_not_delay_311(self):
        self.crowd(2000)
        for number in range(7):
            enqueue("browser", "comment", {"n": number}, "00000000-0000-4000-8000-00000000000%d" % number)
        first, second = self.operations(), self.operations()
        self.assertEqual(first, ["comment"] * 5 + ["records_create"] * 5)
        self.assertEqual(second[:2], ["comment"] * 2)
        self.assertEqual(second.count("records_create"), 5)
        self.assertEqual(self.operations(), ["records_create"] * 10)
        self.assertEqual(self.city.last_claim["records_waiting"], 2000)

    def test_311_alone_gets_the_whole_claim_in_order(self):
        for number in range(9):
            enqueue("browser", "comment", {"n": number}, "00000000-0000-4000-8000-00000000000%d" % number)
        self.crowd(1)
        self.assertEqual(self.operations(), ["comment"] * 9 + ["records_create"])
        self.assertEqual([item["payload"].get("n") for item in self.city.seen][:9], list(range(9)))

    def test_a_reader_does_not_wait_behind_2000_requests_or_made_up_links(self):
        path, token = self.person.ask()
        self.city.work()
        self.crowd(1990)
        self.crowd(300, "records_read")
        with later(minutes=1):
            self.person.get(path)
        claimed = self.city.claim()
        self.assertIn(sha(token), [item["owner_session_digest64"] for item in claimed])

    def test_5000_made_up_links_do_not_stop_a_real_one(self):
        path, token = self.person.ask()
        self.city.work()
        for number in range(5000):
            records_store.ask("m%042d" % number)
        reads = ResidentCommand.objects.filter(operation="records_read")
        self.assertEqual(reads.count(), 50)
        with later(minutes=1):
            self.person.get(path)
        self.assertEqual(reads.count(), 51)
        self.assertIn(sha(token), [i["owner_session_digest64"] for i in self.city.claim()])
        self.assertFalse(RecordsLink.objects.exclude(token_sha256=sha(token)).exists())

    def test_a_claim_can_leave_out_the_records_commands(self):
        self.crowd(12, "records_file_part")
        self.crowd(3, "create")
        self.assertEqual([row["operation"] for row in _claim_owner(skip_records=True)], ["create"] * 3)
        self.assertEqual(self.operations(), ["records_file_part"] * 3)

    def test_at_most_three_file_parts_in_a_claim(self):
        self.crowd(12, "records_file_part")
        self.assertEqual(self.operations(), ["records_file_part"] * 3)

    def test_an_older_city_computer_and_the_new_facts(self):
        self.assertEqual(self.city.claim(), [])
        self.assertEqual(self.city.last_claim, {
            "commands": [], "can_skip_records": True, "records_waiting": 0, "records_oldest_at": None, "unreadable": 0})
        self.person.ask()
        self.city.claim()
        oldest = ResidentCommand.objects.get().created_at
        self.assertEqual(self.city.last_claim["records_waiting"], 1)
        self.assertEqual(self.city.last_claim["records_oldest_at"], oldest.isoformat())

    def test_only_the_records_pages_queue_records_commands(self):
        for operation in records_store.OPERATIONS:
            with self.assertRaises(ResidentInboxRejected):
                enqueue("browser", operation, {}, "00000000-0000-4000-8000-000000000001")


class UnreadableTests(RecordsCase):
    def test_rows_that_cannot_be_decrypted_step_aside(self):
        for number in range(12):
            person = Person()
            person.ask("Request %d" % number)
            enqueue("browser", "comment", {"n": number}, "00000000-0000-4000-8000-0000000000%02d" % number)
        broken = list(ResidentCommand.objects.order_by("created_at").values_list("pk", flat=True)[:20])
        ResidentCommand.objects.filter(pk__in=broken).update(encrypted_payload="gAAAAA-broken")
        claimed = self.city.claim()
        self.assertEqual(sorted(i["operation"] for i in claimed),
                         ["comment"] * 2 + ["records_create"] * 2)
        self.assertEqual(self.city.last_claim["unreadable"], 20)
        self.assertEqual(ResidentCommand.objects.count(), 24)
        self.assertEqual(self.city.last_claim["records_waiting"], 2)
        with later(minutes=59):
            self.city.claim()
            self.assertEqual(ResidentCommand.objects.filter(lease_until__gt=timezone.now()).count(), 24)
        with later(minutes=61):  # they are tried again after an hour
            self.city.claim()
            self.assertEqual(self.city.last_claim["unreadable"], 20)

    def test_a_new_key_file_does_not_close_the_website(self):
        path, _ = self.person.ask()
        self.key_file.write_bytes(Fernet.generate_key())
        self.city.claim()
        self.assertEqual(self.city.last_claim["unreadable"], 1)
        self.assertEqual(self.person.get(path).status_code, 404)
        self.person.ask("After the new key")
        self.assertEqual(self.city.work(), ["records_create"])

    def test_the_claim_goes_on_when_the_cleaning_fails(self):
        self.person.ask()
        with patch("website.records_store.clean", side_effect=RuntimeError):
            self.assertEqual(self.city.work(), ["records_create"])


class KeepingTests(RecordsCase):
    """The table of section 5.3, with the clock moved forward."""

    def setUp(self):
        super().setUp()
        self.path, self.token = self.person.ask()

    def rows(self, operation):
        return ResidentCommand.objects.filter(operation=operation)

    def tick(self, **difference):
        with later(**difference):
            self.city.state()
            self.city.claim()

    def test_a_new_request(self):
        self.tick(days=100)  # before pickup it stays
        self.assertTrue(self.rows("records_create").get().encrypted_payload)
        with later(days=100, minutes=5):
            self.assertEqual(self.city.work(), ["records_create"])
        self.assertTrue(self.rows("records_create").get().encrypted_payload)
        self.tick(days=129)
        self.assertEqual(self.rows("records_create").count(), 1)
        self.tick(days=131)
        self.assertEqual(self.rows("records_create").count(), 0)

    def test_a_waiting_request_keeps_its_page(self):
        with later(days=20):
            self.assertWords(self.open_again(),
                             "We have your request")

    def open_again(self):
        person = Person()
        person.get(START)
        person.open(self.token)
        return person.page

    def test_picked_up_copies_have_a_limit(self):
        self.city.work()
        paths = []
        for number in range(3):
            person = Person()
            paths.append((person, person.ask("Copy %d " % number + "x" * 9000)[0]))
            self.city.work()
        waiting = Person()
        waiting.ask("Still waiting " + "x" * 9000)
        texts = lambda: sorted(  # noqa: E731
            self.read(row)["text"][:7] for row in self.rows("records_create"))
        self.assertEqual(texts(), ["All per", "Copy 0 ", "Copy 1 ", "Copy 2 ", "Still w"])
        with patch("website.records_store.MAX_COPY_BYTES", 30_000):
            records_store.shrink()
        self.assertEqual(texts(), ["Copy 1 ", "Copy 2 ", "Still w"])
        with patch("website.records_store.MAX_COPIES", 1):
            records_store.shrink()
        self.assertEqual(texts(), ["Copy 2 ", "Still w"])
        with patch("website.records_store.MAX_COPIES", 0):
            records_store.shrink()
        self.assertEqual(texts(), ["Still w"])
        for _ in range(2):
            waiting.ask("Again " + "x" * 9000)
        self.city.work()
        cache.clear()
        with patch("website.records_store.MAX_COPIES", 1):
            records_store.tidy()  # what each page and each claim does
        self.assertEqual(self.rows("records_create").count(), 1)
        # The page of a person does not need the copy.
        person, path = paths[0]
        self.assertWords(person.get(path), "Request REQ-0413")

    def pretend_sizes(self, size):
        """Let the database say that each text that is not empty has this size."""
        with connection.cursor() as cursor:
            cursor.execute("CREATE SCHEMA pretend")
            cursor.execute(
                "CREATE FUNCTION pretend.octet_length(text) RETURNS integer LANGUAGE sql "
                "AS $$ SELECT CASE WHEN $1 = '' THEN 0 ELSE %d END $$" % size)
            cursor.execute("SET LOCAL search_path = pretend, public, pg_catalog")

    def rows_of_age(self, operation, minutes, **values):
        rows = ResidentCommand.objects.bulk_create([ResidentCommand(
            owner_session_digest64="%064x" % number, operation=operation, state="completed",
            payload_sha256="0" * 64, **{"encrypted_payload": "x", "encrypted_result": "", **values},
        ) for number in range(len(minutes))])
        now = timezone.now()
        for row, age in zip(rows, minutes, strict=True):
            row.updated_at = now - timedelta(minutes=age)
        ResidentCommand.objects.bulk_update(rows, ["updated_at"], batch_size=2000)
        return [row.pk for row in rows]

    def test_the_real_limit_in_bytes(self):
        ResidentCommand.objects.all().delete()
        copies = self.rows_of_age("records_create", [1, 2, 3])
        lists = self.rows_of_age("records_read", [1, 2, 3], encrypted_result="x")
        self.pretend_sizes(1_200_000_000)
        records_store.shrink()
        self.assertEqual([row.pk for row in self.rows("records_create")], copies[:1])
        self.assertEqual(
            [row.pk for row in self.rows("records_read").exclude(encrypted_result="")], lists[:1])

    def test_the_real_limit_in_number(self):
        ResidentCommand.objects.all().delete()
        names = self.rows_of_age(
            "records_create", [number / 100 for number in range(records_store.MAX_COPIES + 3)])
        records_store.shrink()
        kept = set(self.rows("records_create").values_list("pk", flat=True))
        self.assertEqual(kept, set(names[:-3]))

    def test_empty_results_do_not_hold_up_the_trimming(self):
        lists = self.rows_of_age("records_read", [1, 2, 3], encrypted_result="x")
        self.rows_of_age("records_reply", [10] * records_store.SHRINK_ROWS)
        self.pretend_sizes(1_200_000_000)
        records_store.shrink()
        self.assertEqual([row.pk for row in ResidentCommand.objects.filter(
            operation="records_read").exclude(encrypted_result="")], lists[:1])

    def read(self, row):
        return json.loads(Fernet(self.key_file.read_bytes()).decrypt(
            row.encrypted_payload.encode()))

    def test_message_lists_have_a_limit(self):
        self.city.work()
        with later(minutes=1):
            self.person.get(self.path)
            self.city.work()
            with patch("website.records_store.MAX_COPY_BYTES", 10):
                records_store.shrink()
        self.assertEqual(self.rows("records_read").get().encrypted_result, "")

    def test_payloads_with_a_token(self):
        self.city.work()
        with later(minutes=1):
            self.person.get(self.path)
        self.assertTrue(self.rows("records_read").get().encrypted_payload)
        with later(minutes=2):
            self.city.work()
        self.assertEqual(self.rows("records_read").get().encrypted_payload, "")
        self.tick(minutes=18)
        self.assertEqual(self.rows("records_read").count(), 0)
        with later(minutes=20):
            self.person.get(self.path)
        self.assertEqual(self.rows("records_read").count(), 1)
        with later(hours=25):
            self.assertEqual(records_store.clean(), None)
        self.assertEqual(self.rows("records_read").count(), 0)

    def test_a_refused_request_says_so_for_as_long_as_it_is_here(self):
        with later(days=16):
            self.city.state()
            item, = self.city.claim()
            self.city.ack(item, {"code": "invalid"}, failed=True)
            self.assertWords(self.open_again(), "Your request did not get through")
        with later(days=45):
            self.assertWords(self.open_again(), "Your request did not get through")

    def test_an_answer_of_the_requester(self):
        self.city.work()
        with later(minutes=1):
            page = self.person.get(self.path)
            self.person.send(self.path + "answer/", {"text": "Mine"}, page)
        with later(days=9):  # until the city's computer has it
            records_store.clean()
        self.assertTrue(self.rows("records_reply").get().encrypted_payload)
        with later(days=9, minutes=1):
            self.city.work()
        self.assertEqual(self.rows("records_reply").get().encrypted_payload, "")
        with later(days=9, minutes=17):
            records_store.clean()
        # Only the time stays for an hour, to count the answers. Its text is gone.
        self.assertEqual(self.rows("records_reply").get().encrypted_result, "")
        with later(days=9, minutes=62):
            records_store.clean()
        self.assertEqual(self.rows("records_reply").count(), 0)

    def test_the_last_status(self):
        self.city.work()
        link = RecordsLink.objects.get()
        with patch("website.records_store.clean"):
            with later(days=13):
                self.assertWords(self.open_again(), "Request REQ-0412")
            with later(days=15):
                self.assertNotWords(self.open_again(), "REQ-0412")
        self.city.requests[sha(self.token)]["closed_at"] = (
            timezone.now() - timedelta(days=80)).isoformat()
        with later(minutes=1):
            ResidentCommand.objects.filter(operation="records_read").delete()
            self.person.get(self.path)
            self.city.work()
        link.refresh_from_db()
        self.assertLess(link.expires_at, timezone.now() + timedelta(days=11))
        with later(days=11):
            records_store.clean()
        self.assertFalse(RecordsLink.objects.exists())

    def test_sessions_and_small_steps(self):
        now = timezone.now()
        Session.objects.bulk_create([
            Session(session_key="old%d" % n, session_data="x", expire_date=now) for n in range(150)])
        with later(seconds=1):
            records_store.clean()
            self.assertEqual(Session.objects.filter(session_key__startswith="old").count(), 50)
            records_store.clean()
        self.assertEqual(Session.objects.filter(session_key__startswith="old").count(), 0)
        self.assertTrue(Session.objects.exists())

    def test_the_stored_status_has_only_the_agreed_facts(self):
        self.city.work()
        value = json.loads(Fernet(self.key_file.read_bytes()).decrypt(
            RecordsLink.objects.get().encrypted_last_status.encode()))
        self.assertEqual(set(value), {"number", "status", "due", "due_checked"})

    def test_an_old_result_that_the_cleaning_missed_does_not_stop_the_lease(self):
        self.city.work()
        with later(minutes=1):
            self.person.get(self.path)
        with later(hours=25):  # the city's computer has it now
            item, = [i for i in self.city.claim() if i["operation"] == "records_read"]
            self.assertEqual(self.city.ack(item, *self.city.do(item)).status_code, 200)


class NewLinkTests(RecordsCase):
    def setUp(self):
        super().setUp()
        self.path, self.token = self.person.ask()
        self.city.work()
        self.facts = self.city.requests.pop(sha(self.token))
        self.new = "N" * 43
        self.city.requests[sha(self.new)] = self.facts

    def open(self, token):
        person = Person()
        person.get(START)
        path = person.open(token)
        self.city.work()
        return person.get(path)

    def test_the_old_link_is_closed_and_the_new_one_opens(self):
        self.facts["messages"] = [
            {"from": "town", "at": "2026-12-25T10:05:00-07:00", "text": "For the owner"}]
        self.city.state(closed=[sha(self.token)])
        page = self.open(self.token)
        self.assertEqual(page.status_code, 404)
        self.assertNotIn("REQ-0412", page.content.decode())
        self.assertWords(self.open(self.new), "Request REQ-0412", "For the owner")

    def test_without_the_list_the_next_answer_closes_it(self):
        with later(minutes=1):
            self.person.get(self.path)
            self.city.work()
            self.assertEqual(self.person.get(self.path).status_code, 404)
        self.assertFalse(RecordsLink.objects.filter(token_sha256=sha(self.token)).exists())

    def test_stored_messages_and_files_go_with_the_link(self):
        self.city.requests[sha(self.token)] = self.facts
        release = self.city.release(self.token, "a.pdf", b"a")
        with later(minutes=1):
            self.person.get(self.path)
            self.city.work()
            self.person.get(self.path)
            self.person.send(self.path + "files/%s/" % release)
            self.city.work()
            self.assertEqual(self.person.get(self.path + "files/%s/" % release).status_code, 200)
            self.city.state(closed=[sha(self.token)])
            self.assertNotWords(self.person.get(self.path), "REQ-0412", "a.pdf")
            self.assertEqual(self.person.get(self.path + "files/%s/" % release).status_code, 404)
        self.assertFalse(RecordsFileJob.objects.exists())

    def test_an_old_link_stays_closed_after_the_city_computer_was_restored(self):
        self.city.state(closed=[sha(self.token)])
        # The restored computer knows only the old link, and nothing of the new one.
        self.city.requests = {sha(self.token): self.facts}
        self.city.state()
        self.assertEqual(self.open(self.token).status_code, 404)
        with later(days=29):
            self.city.state()
            self.assertEqual(self.open(self.token).status_code, 404)


class StateTests(RecordsCase):
    def body(self, **changes):
        value = {"open": True, "contact": CONTACT, "closed_links": ["a" * 64], **changes}
        value.setdefault("sha256", digest_of(*[value[k] for k in ("open", "contact", "closed_links")]))
        return value

    def test_answers(self):
        good = self.city.post("records-state/", self.body())
        self.assertEqual((good.status_code, good.json()), (200, {"accepted": True}))
        for status, body in (
            (409, self.body(sha256="0" * 64)),
            (422, self.body(open=1)), (422, self.body(contact="x" * 501)),
            (422, self.body(closed_links=["a" * 63])), (422, self.body(closed_links=["A" * 64])),
            (422, self.body(closed_links=["a" * 64 + "\n"])),
            (422, self.body(closed_links=["a" * 64] * 1001)), (422, self.body(sha256="x")),
            (422, {**self.body(), "more": 1}), (422, []), (422, {"open": True}),
        ):
            with self.subTest(status=status):
                self.assertEqual(self.city.post("records-state/", body).status_code, status)
        self.assertEqual(self.city.post(
            "records-state/", self.body(contact="é" * 500, closed_links=["%064x" % n for n in range(1000)]),
        ).status_code, 200)

    def test_a_link_that_appears_while_its_closing_arrives_is_closed(self):
        create = QuerySet.bulk_create

        def slow(rows, objects, **options):
            # Another transaction saves the row just before this one does.
            if rows.model is RecordsLink:
                RecordsLink(
                    token_sha256="b" * 64, as_of=timezone.now(), expires_at=timezone.now(),
                    encrypted_last_status="x").save(force_insert=True)
            return create(rows, objects, **options)

        with patch.object(QuerySet, "bulk_create", slow):
            self.assertEqual(self.city.state(closed=["b" * 64]).status_code, 200)
        row = RecordsLink.objects.get(token_sha256="b" * 64)
        self.assertTrue(row.closed)
        self.assertEqual(row.encrypted_last_status, "")

    def test_only_the_city_computer(self):
        path = "/townlight/v1/resident/records-state/"
        send = Client().post
        self.assertEqual(send(path, "{}", content_type="application/json",
                              HTTP_HOST="localhost").status_code, 401)
        self.assertEqual(send(path, "{}", content_type="application/json",
                              REMOTE_ADDR="203.0.113.9").status_code, 403)
        self.assertEqual(Client().get(path).status_code, 405)
        with patch("website.records_store.save_state", side_effect=RuntimeError("secret")):
            answer = self.city.post("records-state/", self.body())
        self.assertEqual(answer.status_code, 503)
        self.assertNotIn("secret", answer.content.decode())


class GuideTests(SimpleTestCase):
    def test_the_nginx_samples_let_through_what_the_website_takes(self):
        guide = (Path(settings.BASE_DIR).parent / "docs/portal/guide.md").read_text("utf-8")
        samples = re.findall(r"```nginx\n(.*?)```", guide, re.DOTALL)
        changing = [sample for sample in samples if "server {" not in sample]
        samples = [sample for sample in samples if "server {" in sample]
        self.assertEqual((len(samples), len(changing)), (2, 1))
        self.assertIn("limit_conn_zone $binary_remote_addr", changing[0])
        with patch.dict(os.environ):
            os.environ.pop("TOWNLIGHT_PORTAL_MAX_BYTES", None)
            release = max_release() + 2 * MAX_MANIFEST
        for sample in samples:
            sizes = {"": re.sub(r"\n +location .*?\}", "", sample, flags=re.DOTALL)}
            for place, body in re.findall(r"location (?:\S+ )??(\S+) \{(.*?)\}", sample, re.DOTALL):
                sizes[place] = body
            allowed = {}
            for place, body in sizes.items():
                found = re.search(r"client_max_body_size (\d+)m;", body)
                allowed[place] = int(found.group(1)) * MIB if found else None
            other = allowed[""] or MIB
            self.assertGreater(other, MAX_ATTACHMENT_BYTES)
            self.assertGreater(other, parks_catalog.MAX_REQUEST_BYTES)
            self.assertGreaterEqual(allowed["/townlight/v1/resident/"], MAX_RECORDS_ACK_BYTES)
            self.assertGreaterEqual(allowed["/townlight/v1/publications/"], release)
            for place in ("", "resident/", "publications/"):
                self.assertRegex(
                    sizes["/townlight/v1/" + place], r"allow [0-9.]+;[^\n]*\n +deny all;")


class RepairTests(RecordsCase):
    def requeue(self, since):
        output = StringIO()
        call_command("requeue_records_requests", "--since", since, stdout=output)
        return output.getvalue()

    def test_a_restore_brings_back_what_is_missing_and_makes_no_double(self):
        path, token = self.person.ask()
        other_path, other_token = Person().ask()
        self.city.work()
        # The backup has the first request and its receipt, not the second one.
        del self.city.requests[sha(other_token)]
        second = ResidentCommand.objects.get(owner_session_digest64=sha(other_token))
        del self.city.receipts[str(second.pk)]
        self.city.requests[sha(token)].update(status="searching")
        with later(minutes=1):
            self.person.get(path)
            self.city.work()
            said = self.requeue(town_day(-2))
            self.assertEqual(said, "Requests offered again: 2\n")
            self.assertNotIn(token, said)
            self.assertEqual(sorted(self.city.work()), ["records_create", "records_create"])
            self.assertEqual(len(self.city.requests), 2)
            self.assertEqual(self.city.requests[sha(other_token)]["number"], "REQ-0414")
            # The repeated receipt is older than the last read, so the status stays.
            self.assertWords(self.person.get(path), "The town is looking for the records.")
            person = Person()
            person.get(START)
            person.open(other_token)
            self.assertWords(person.page, "Request REQ-0414")

    def test_while_a_request_is_offered_again_nothing_says_that_it_is_unknown(self):
        path, token = self.person.ask()
        self.city.work()
        self.city.requests.clear()
        self.city.receipts.clear()
        self.requeue("2020-01-01")
        with later(minutes=1):
            self.assertWords(self.person.get(path), "Request REQ-0412")
            self.city.work()
            self.assertWords(self.person.get(path), "Request REQ-0413")

    def test_a_request_that_an_older_city_computer_refused_can_be_offered_again(self):
        path, _ = self.person.ask()
        item, = self.city.claim()
        self.city.ack(item, {"status": 422, "detail": "Invalid resident command"}, True)
        self.requeue("2020-01-01")
        self.assertWords(self.person.get(path), "We have your request")
        self.city.work()
        self.assertWords(self.person.get(path), "Request REQ-0412")

    def test_only_from_that_day_and_only_the_last_30_days(self):
        self.person.ask()
        self.city.work()
        self.assertEqual(self.requeue(town_day())[:-2],
                         "Requests offered again: ")
        self.city.work()
        with later(days=5):
            self.assertIn(": 0", self.requeue(town_day(-2)))
        with later(days=31):
            self.assertIn(": 0", self.requeue("2020-01-01"))

    def test_a_request_that_waited_before_the_backup_and_was_picked_up_after_it(self):
        self.person.ask()
        with later(days=3):
            self.city.work()
            day = town_day(-1)
        with later(days=4):
            self.assertIn("again: 1", self.requeue(day))

    def test_a_link_that_was_unknown_just_before_opens_again_at_once(self):
        path, _ = self.person.ask()
        self.city.work()
        self.city.requests.clear()
        self.city.receipts.clear()
        with later(minutes=1):
            self.person.get(path)
            self.city.work()
            self.assertEqual(self.person.get(path).status_code, 404)
            self.requeue("2020-01-01")
            self.assertWords(self.person.get(path), "We have your request")
            self.city.work()
            self.assertWords(self.person.get(path), "Request REQ-0413")

    def test_an_answer_that_was_unknown_does_not_hide_the_request(self):
        path, token = self.person.ask()
        self.city.work()
        with later(minutes=1):
            page = self.person.get(path)
            self.person.send(path + "answer/", {"text": "Mine"}, page)
            self.city.requests.clear()
            self.city.receipts.clear()
            self.assertIn("records_reply", self.city.work())
            self.assertEqual(self.person.get(path).status_code, 404)
            self.requeue("2020-01-01")
            self.assertWords(self.person.get(path), "We have your request")
            self.city.work()
            self.assertWords(self.person.get(path), "Request REQ-0413",
                             "did not get the answer that you sent on")

    def test_a_request_that_is_refused_after_a_requeue_says_so(self):
        path, _ = self.person.ask()
        self.city.work()
        with later(minutes=1):
            self.person.get(path)
            self.city.work()
            self.requeue("2020-01-01")
            for item in self.city.claim():
                self.city.ack(item, {"code": "invalid"}, True)
            page = self.person.get(path)
            self.assertWords(page, "Your request did not get through")
            self.assertNotWords(page, "REQ-0412")

    def test_what_it_refuses(self):
        for since in ("yesterday", "2099-01-01"):
            with self.assertRaises(CommandError):
                self.requeue(since)
        self.person.ask()
        self.city.work()
        self.key_file.write_bytes(Fernet.generate_key())
        self.assertIn("cannot read: 1", self.requeue("2020-01-01"))
        self.key_file.unlink()
        with self.assertRaises(CommandError):
            self.requeue("2020-01-01")

    def test_a_lost_acknowledgement_and_a_long_absence(self):
        path, _ = self.person.ask()
        item, = self.city.claim()
        self.city.do(item)  # saved there, but the answer did not come back
        with later(days=3):
            second = Person()
            second.ask("Three days later")
            self.city.work()
            self.assertWords(self.person.get(path), "Request REQ-0412")
        self.assertEqual(len(self.city.requests), 2)
        times = [i["payload"]["received_at"] for i in self.city.seen]
        self.assertEqual(times[0], times[1])
        self.assertGreater(times[2][:10], times[0][:10])
