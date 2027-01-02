# SPDX-License-Identifier: Apache-2.0
"""The real queue of the city host talks to the real receiver of the website.

Each test runs for all five kinds, unsigned, and signed where Townlight Core is
installed.  Only the network between the two is made up.
"""
import json
import os
import re
import shutil
import sys
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from django.test import TestCase

from . import test_publisher_receiver as receiver
from .models import ArticlePublication, DatasetPublication, Meeting, PublicationCursor
from .test_meeting_captions import VIDEO, CaptionsCase, sha
from .test_publication_conflicts import KINDS, ArticleStub, item

HOST = Path(__file__).resolve().parents[2] / "desktop/runtime/python-services"


class Conversation(ArticleStub, CaptionsCase):
    signed = False
    CITY = "fictional-city"
    public_pem = receiver.SignedManifestReceiverTests.public_pem
    write_trust = receiver.SignedManifestReceiverTests.write_trust

    def setUp(self):
        if not HOST.is_dir():
            self.skipTest("the city host code is not in this copy")
        super().setUp()
        with patch.object(sys, "path", [str(HOST), *sys.path]):
            from townlight_runtime import (
                publication_signing,
                publisher_handoff,
                publisher_queue,
            )
        self.module = publisher_queue
        token = self.root / "token"
        token.write_text(self.token, encoding="ascii")
        values = {"TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN": "https://testserver",
                  "TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE": str(token)}
        if self.signed:
            from cryptography.hazmat.primitives.asymmetric.ed25519 import (
                Ed25519PrivateKey,
            )
            from townlight_core.audit.checkpoint import private_key_to_pem

            key = Ed25519PrivateKey.generate()
            self.trust_file = self.root / "trust.json"
            self.write_trust(key)
            (self.root / "key").write_bytes(private_key_to_pem(key, self.token))
            (self.root / "phrase").write_text(self.token, encoding="ascii")
            values.update({
                "TOWNLIGHT_PORTAL_CITY_ID": self.CITY, "TOWNLIGHT_PORTAL_TRUSTED_KEYS_FILE": str(self.trust_file),
                publication_signing.CITY_ENV: self.CITY,
                publication_signing.KEY_FILE_ENV: str(self.root / "key"),
                publication_signing.KEY_PASSWORD_FILE_ENV: str(self.root / "phrase")})
        environment = patch.dict(os.environ, values)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("DATABASE_URL", None)
        for reset in (publication_signing.reset, publisher_handoff.reset):
            reset()
            self.addCleanup(reset)
        self.lose, self.old, test = [], False, self

        class Network:
            def __init__(self, **options):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def post(self, endpoint, content, headers):
                body = b"".join(content)
                loss = test.lose.pop(0) if test.lose else None
                if loss == "before":
                    raise publisher_queue.httpx.ConnectError("made up")
                names = {"HTTP_" + name.upper().replace("-", "_"): value for name, value in headers.items()
                         if not name.startswith("Content-")}
                reply = test.client.post(endpoint, body, secure=True, content_type="application/zip", **names)
                if loss == "after":
                    raise publisher_queue.httpx.ReadError("made up")
                if test.old and reply.status_code == 409:
                    # The two answers of the website from before it named its item.
                    answer = json.loads(reply.content)
                    reply = publisher_queue.httpx.Response(409, json=(
                        {"detail": answer["detail"]} if test.signed and answer["status"] != "nothing_to_withdraw"
                        else {"status": "conflict"}))
                return reply

        network = patch.object(publisher_queue.httpx, "Client", Network)
        network.start()
        self.addCleanup(network.stop)
        self.queue = publisher_queue.PublisherQueue(self.root / "host")

    def new_meeting(self, kind):
        from uuid import uuid4

        self.meeting = str(uuid4())
        if kind == "captions":
            self.add("recording", "1")
            self.assertEqual(self.go("recording"), "delivered")

    def add(self, kind, version=None, release=VIDEO):
        manifest = {"version": 2, "kind": kind, "meeting_id": self.meeting, "action": "withdraw"}
        if version is None:
            return self.queue.enqueue(manifest, "clerk")
        content, fields = item(kind, version, release)
        path = self.root / "file"
        path.write_bytes(content)
        manifest.update(action="publish", artifact_sha256=sha(content), artifact_size=len(content), **fields)
        return self.queue.enqueue(manifest, "clerk", fields.get("release_sha256"), path)

    def deliver(self, *lose):
        self.lose = list(lose)
        self.queue.deliver(self.queue.next_job())

    def go(self, kind):
        while (job := self.queue.next_job()) is not None:
            self.queue.deliver(job)
        return self.row(kind)["state"]

    def row(self, kind):
        return next(row for row in self.queue.status(self.meeting) if row["kind"] == kind)

    def public(self, kind):
        """Whether residents can see an item of this kind."""
        if kind == "dataset":
            return DatasetPublication.objects.filter(id=self.meeting).exclude(artifact_sha256="").exists()
        if kind == "article":
            return ArticlePublication.objects.filter(id=self.meeting, withdrawn=False).exists()
        meeting = Meeting.objects.filter(external_id=self.meeting).first()
        return bool(meeting and {"packet": meeting.packet_path, "recording": meeting.release_path,
                                 "captions": meeting.has_captions}[kind])

    def number(self, kind):
        model = {"dataset": DatasetPublication, "article": ArticlePublication}.get(kind)
        row = (model.objects.filter(id=self.meeting) if model else
               PublicationCursor.objects.filter(meeting_id=self.meeting, kind=kind)).first()
        return row.sequence if row else 0

    def each_kind(self):
        for kind in KINDS:
            with self.subTest(kind):
                self.new_meeting(kind)
                yield kind


class UnsignedConversationTests(Conversation, TestCase):
    def test_a_withdrawal_after_a_lost_reply_goes_through(self):
        for kind in self.each_kind():
            self.add(kind, "1")
            self.deliver("after")
            self.assertTrue(self.public(kind))
            self.add(kind)
            self.assertEqual(self.go(kind), "delivered")
            self.assertFalse(self.public(kind))
            self.assertEqual(self.number(kind), 2)

    def test_a_correction_after_an_item_that_never_arrived_needs_no_new_number(self):
        for kind in self.each_kind():
            self.add(kind, "1")
            self.deliver("before")
            self.add(kind, "2")
            self.assertEqual(self.go(kind), "delivered")
            self.assertEqual((self.public(kind), self.number(kind)), (True, 1))

    def test_a_host_from_a_backup_never_brings_a_withdrawn_item_back(self):
        for kind in self.each_kind():
            for arrived in ("before", "after"):
                with self.subTest(arrived):
                    self.new_meeting(kind)
                    self.add(kind, "1")
                    self.go(kind)
                    self.add(kind, "2")
                    self.deliver(arrived)
                    backup = self.root / f"backup-{self.meeting}"
                    shutil.copytree(self.queue.root, backup)
                    self.add(kind)
                    self.assertEqual(self.go(kind), "delivered")
                    self.assertFalse(self.public(kind))
                    number = self.number(kind)
                    shutil.rmtree(self.queue.root)
                    shutil.copytree(backup, self.queue.root)
                    for _ in range(3):
                        with patch("townlight_runtime.publisher_queue.time.time", return_value=10**10):
                            self.go(kind)
                    self.assertEqual(self.row(kind)["state"], "rejected")
                    self.assertIn("does not recognise", self.row(kind)["last_error"])
                    self.assertEqual((self.public(kind), self.number(kind)), (False, number))

    def restore(self, backup):
        shutil.rmtree(self.queue.root)
        shutil.copytree(backup, self.queue.root)

    def backup(self):
        folder = self.root / f"backup-{self.meeting}"
        self.queue.connect().close()
        shutil.copytree(self.queue.root, folder)
        return folder

    def go_later(self, kind):
        with patch("townlight_runtime.publisher_queue.time.time", return_value=10**10):
            return self.go(kind)

    def check_an_equal_item_of_a_lost_job_is_not_ours(self, equal, waiting):
        """The website has the same bytes with the same number, from a job that the backup does not know."""
        for kind in self.each_kind():
            self.add(kind, "1")
            self.go(kind)
            self.add(kind, equal)
            self.deliver("before")
            self.add(kind, waiting)
            backup = self.backup()
            self.add(kind, equal)
            self.assertEqual(self.go(kind), "delivered")
            before = (self.public(kind), self.number(kind))
            self.assertEqual(before, (equal is not None, 2))
            self.restore(backup)
            for _ in range(3):
                self.go_later(kind)
            self.assertEqual(self.row(kind)["state"], "rejected")
            self.assertIn("does not recognise", self.row(kind)["last_error"])
            self.assertEqual((self.public(kind), self.number(kind)), before)

    def test_an_equal_withdrawal_of_a_lost_job_is_not_ours(self):
        self.check_an_equal_item_of_a_lost_job_is_not_ours(None, "2")

    def test_an_equal_file_of_a_lost_job_is_not_ours(self):
        self.check_an_equal_item_of_a_lost_job_is_not_ours("2", "3")

    def test_an_equal_job_with_the_same_job_number_is_not_ours(self):
        """After the restore the queue gives the lost job's number again, to an item with the same bytes."""
        for kind in self.each_kind():
            self.add(kind, "1")
            self.go(kind)
            backup = self.backup()
            self.add(kind)
            self.assertEqual(self.go(kind), "delivered")
            self.restore(backup)
            self.add(kind)
            self.deliver("before")
            self.add(kind, "2")
            for _ in range(3):
                self.go_later(kind)
            self.assertEqual(self.row(kind)["state"], "rejected")
            self.assertIn("does not recognise", self.row(kind)["last_error"])
            self.assertEqual((self.public(kind), self.number(kind)), (False, 2))

    def test_a_withdrawal_of_an_item_that_nobody_had_shows_nothing(self):
        for kind in self.each_kind():
            self.add(kind)
            self.assertEqual(self.go(kind), "rejected" if kind == "article" else "delivered")
            self.assertFalse(self.public(kind))
            page = {"dataset": "/datasets/", "article": "/communications/"}.get(kind, "/meetings/")
            self.assertNotContains(self.client.get(page, secure=True), self.meeting)
            self.add(kind, "1")
            self.assertEqual(self.go(kind), "delivered")
            self.assertTrue(self.public(kind))

    def test_a_website_that_names_no_job_is_refused(self):
        for kind in self.each_kind():
            self.add(kind, "1")
            self.deliver("after")
            PublicationCursor.objects.filter(meeting_id=self.meeting, kind=kind).update(correlation_id="")
            self.add(kind)
            self.assertEqual(self.go(kind), "rejected")
            self.assertIn("does not recognise", self.row(kind)["last_error"])

    def test_a_press_after_a_restore_of_the_host_shows_the_answer_of_the_website(self):
        for kind in self.each_kind():
            self.add(kind, "1")
            self.go(kind)
            self.add(kind)
            self.go(kind)
            backup = self.backup()
            self.add(kind, "2")
            self.go(kind)
            self.restore(backup)
            self.assertTrue(self.public(kind))
            self.add(kind)
            self.assertEqual(self.go(kind), "rejected")
            self.assertIn("(number 3, file ", self.row(kind)["last_error"])

    def test_a_press_after_a_restore_of_the_website_reaches_it(self):
        """Without signing the website takes a later number; with signing it says that the numbers differ."""
        for kind in self.each_kind():
            self.add(kind, "1")
            self.go(kind)
            self.add(kind)
            self.assertEqual(self.go(kind), "delivered")
            self.website_restored(kind)
            self.assertTrue(self.public(kind))
            self.add(kind)
            if self.signed:
                self.assertEqual(self.go(kind), "rejected")
                number = re.search(r"do not agree on the next number of this item \(the website has number (\d+)\)",
                                   self.row(kind)["last_error"])
                # The step that the portal README gives to city IT.
                with closing(self.queue.connect()) as db, db:
                    db.execute("INSERT OR REPLACE INTO publication_sequence (meeting_id, kind, sequence) "
                               "VALUES (?, ?, ?)", (self.meeting, kind, int(number[1])))
                self.add(kind)
                self.assertEqual(self.go(kind), "delivered")
                self.assertFalse(self.public(kind))
            else:
                self.assertEqual(self.go(kind), "delivered")
                self.assertFalse(self.public(kind))

    def website_restored(self, kind):
        """Put the website back to the first item: the state after number 1."""
        other = self.module.PublisherQueue(self.root / f"first-{self.meeting}")
        for model in (PublicationCursor, DatasetPublication, ArticlePublication):
            key = "meeting_id" if model is PublicationCursor else "id"
            model.objects.filter(**{key: self.meeting}).delete()
        Meeting.objects.filter(external_id=self.meeting).delete()
        now, self.queue = self.queue, other
        if kind == "captions":
            self.add("recording", "1")
            self.go("recording")
        self.add(kind, "1")
        self.go(kind)
        self.queue = now

    def test_the_same_file_can_be_sent_again(self):
        for kind in self.each_kind():
            self.add(kind, "1")
            self.go(kind)
            self.website_restored(kind)
            self.add(kind, "1")
            self.assertEqual(self.go(kind), "delivered")
            self.assertEqual((self.public(kind), self.number(kind)), (True, 2))

    def test_a_withdrawal_without_an_earlier_job_reaches_the_website(self):
        for kind in self.each_kind():
            backup = self.backup()
            self.add(kind, "1")
            self.go(kind)
            self.restore(backup)
            self.add(kind)
            self.assertEqual(self.go(kind), "rejected")
            self.assertIn("(number 1, file ", self.row(kind)["last_error"])

    def test_a_withdrawal_of_an_article_that_never_arrived_keeps_the_counter(self):
        self.new_meeting("article")
        self.add("article", "1")
        self.deliver("before")
        self.add("article")
        self.assertEqual(self.go("article"), "rejected")
        self.assertIn("nothing to withdraw", self.row("article")["last_error"])
        self.assertEqual(self.queue.delivery_sequence(self.meeting, "article"), 1)
        self.add("article", "2")
        self.assertEqual(self.go("article"), "delivered")
        self.assertEqual((self.public("article"), self.number("article")), (True, 1))

    def test_captions_stay_when_another_recording_never_arrived(self):
        self.new_meeting("captions")
        self.add("captions", "1")
        self.go("captions")
        self.add("recording", "2")
        self.deliver("before")
        self.add("recording", "1")
        self.deliver("after")
        with patch("townlight_runtime.publisher_queue.time.time", return_value=10**10):
            self.assertEqual(self.go("recording"), "delivered")
        self.assertTrue(self.public("captions"))
        self.assertEqual(self.row("captions")["state"], "delivered")

    def test_captions_with_a_lost_reply_come_back_only_as_a_new_item(self):
        self.new_meeting("captions")
        self.add("captions", "1")
        self.deliver("after")
        self.add("recording", "2")
        self.deliver()
        self.assertEqual(self.row("captions")["state"], "stale")
        self.add("recording", "1")
        self.go("recording")
        self.assertFalse(self.public("captions"))
        self.add("captions", "1")
        self.assertEqual(self.go("captions"), "delivered")
        self.assertEqual((self.public("captions"), self.number("captions")), (True, 2))

    def test_an_older_website_refuses_as_before(self):
        self.old = True
        for kind in self.each_kind():
            self.add(kind, "1")
            self.deliver("after")
            self.add(kind)
            self.assertEqual(self.go(kind), "rejected")
            self.assertIn("update the website", self.row(kind)["last_error"])
            self.assertEqual((self.number(kind), self.queue.delivery_sequence(self.meeting, kind)), (1, 1))

    def test_an_older_website_and_an_article_that_it_never_had(self):
        """The old answer is the same as for a taken number, so the words must be true for both."""
        self.old = True
        self.new_meeting("article")
        self.add("article", "1")
        self.deliver("before")
        self.add("article")
        self.assertEqual(self.go("article"), "rejected")
        self.assertIn("may have another version of this item, or may never have had it", self.row("article")["last_error"])

    def test_the_repair_in_the_readme_frees_a_stream_that_was_already_stuck(self):
        """The steps for city IT, with the SQL as the README gives it."""
        import re
        import sqlite3
        from contextlib import closing

        text = (HOST.parents[2] / "portal/README.md").read_text(encoding="utf-8")
        sql = re.search(r"```sql\n(.*?)```", text, re.DOTALL)[1]
        for kind in self.each_kind():
            self.add(kind, "1")
            self.deliver("after")
            # The version before this one kept no note of what it sent.
            with closing(self.queue.connect()) as db, db:
                db.execute("DELETE FROM publication_sent WHERE meeting_id=? AND kind=?", (self.meeting, kind))
            self.add(kind)
            self.assertEqual(self.go(kind), "rejected")
            self.assertIn("(number 1, file ", self.row(kind)["last_error"])
            with closing(sqlite3.connect(self.queue.root / "queue.sqlite3")) as db, db:
                db.execute(sql.replace("ITEM-ID", self.meeting).replace("KIND", kind).replace("NUMBER", "1"))
            self.add(kind, "2")
            self.assertEqual(self.go(kind), "delivered")
            self.assertEqual((self.public(kind), self.number(kind)), (True, 2))
            self.add(kind)
            self.assertEqual(self.go(kind), "delivered")
            self.assertFalse(self.public(kind))

    def test_changed_bytes_are_refused_with_a_plain_message(self):
        for kind in self.each_kind():
            self.add(kind, "1")
            blob = self.queue.root / self.queue.next_job()["blob"]
            data, content = blob.read_bytes(), item(kind, "1")[0]
            self.assertIn(content, data)
            blob.write_bytes(data.replace(content, content[::-1]))
            self.assertEqual(self.go(kind), "rejected")
            self.assertIn("The saved copy of this item is damaged", self.row(kind)["last_error"])
            self.assertFalse(self.public(kind))


@unittest.skipUnless(receiver.CORE_AVAILABLE, "townlight_core is not installed; signed tests run where Core is present")
class SignedConversationTests(UnsignedConversationTests):
    signed = True
