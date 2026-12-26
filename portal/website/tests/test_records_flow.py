# SPDX-License-Identifier: Apache-2.0
"""The records pages against the real 311 host code of the city's computer.

The host code does not know the four records commands yet. The first test shows
what such an older computer does. The second one gives the same pump a made-up
records office, so the claim and acknowledge envelope is the real one.
"""
import hashlib
import re
import uuid

import httpx
import pytest
from cryptography.fernet import Fernet
from django.core.wsgi import get_wsgi_application

from townlight_runtime import resident_commands
from website import records_store
from website.models import ResidentCommand
from website.test_records_requests import FakeCity

# A real WSGI request closes the database connection at its end, so these tests
# cannot run inside one open transaction.
pytestmark = pytest.mark.django_db(transaction=True)

TOKEN = "Z" * 43


class Office:
    """The part of the host's repository that the pump uses."""

    def __init__(self, city=None):
        self.city = city
        self.seen = []

    def categories(self):
        return [{"code": "roads", "name": "Roads", "department": "Works"}]

    def execute_resident_command(self, command_id, operation, payload):
        self.seen.append(operation)
        if operation not in records_store.OPERATIONS:
            return {"done": operation}
        result, failed = self.city.do(
            {"id": command_id, "operation": operation, "payload": payload,
             "payload_sha256": hashlib.sha256(repr(payload).encode()).hexdigest()})
        assert not failed
        return result


@pytest.fixture
def site(client, settings, tmp_path, monkeypatch):
    settings.SECURE_SSL_REDIRECT = False
    settings.ALLOWED_HOSTS = ["testserver"]
    key = tmp_path / "resident.key"
    key.write_bytes(Fernet.generate_key())
    digest = tmp_path / "publisher.sha256"
    digest.write_text(hashlib.sha256(TOKEN.encode()).hexdigest())
    monkeypatch.setenv("TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE", str(key))
    monkeypatch.setenv("TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE", str(digest))
    return client


def _http(**options):
    return httpx.Client(
        transport=httpx.WSGITransport(get_wsgi_application()), **options)


def _pump(office):
    return resident_commands.ResidentCommandPump(
        office, config=lambda: ("https://testserver", TOKEN), client_factory=_http)


def _send_state(**changes):
    """The digest and the bytes are made by the host's own functions."""
    state = {"open": True, "contact": "Bureau Élan, 555-0100", "closed_links": [], **changes}
    body = {**state, "sha256": resident_commands._canonical_sha256(state)}
    with _http(base_url="https://testserver") as http:
        return resident_commands._post_json(
            http, "/townlight/v1/resident/records-state/", TOKEN,
            resident_commands._canonical_bytes(body))


def _ask(client):
    response = client.post(
        "/records-requests/", {"command_id": str(uuid.uuid4()), "text": "Permits, é, 2026"},
        secure=True)
    assert response.status_code == 303
    return response["Location"]


def test_the_state_digest_is_the_digest_of_the_host_code(site):
    assert _send_state(closed_links=["a" * 64]) == {"accepted": True}
    page = site.get("/records-requests/", secure=True).content.decode()
    assert "Bureau Élan, 555-0100" not in page  # shown when it is needed
    assert "Send request" in page


def test_an_older_city_computer_does_its_311_work_and_refuses_records(site):
    assert _send_state() == {"accepted": True}
    path = _ask(site)
    owner = ResidentCommand.objects.get().owner_session_digest64
    from website.resident_inbox import enqueue
    enqueue("browser", "comment", {"text": "hello"}, uuid.uuid4())
    office = Office()
    summary = _pump(office).run_once()
    assert (summary["claimed"], summary["acked"], summary["failed"]) == (2, 1, 1)
    assert summary["unavailable"] == summary["skipped"] == 0
    assert office.seen == ["comment"]
    assert ResidentCommand.objects.get(
        owner_session_digest64=owner).state == "failed"
    page = site.get(path, secure=True).content.decode()
    assert "did not take your request" in page
    # After the update of that computer, the request is offered again.
    assert records_store.requeue(ResidentCommand.objects.earliest("created_at").created_at) == (1, 0)


def test_the_envelope_of_all_four_commands(site, monkeypatch):
    monkeypatch.setattr(
        resident_commands, "RESIDENT_OPERATIONS",
        resident_commands.RESIDENT_OPERATIONS | set(records_store.OPERATIONS))
    monkeypatch.setattr(records_store, "ASK_AGAIN", records_store.timedelta(0))
    assert _send_state() == {"accepted": True}
    city = FakeCity()
    pump = _pump(Office(city))

    def work(count):
        summary = pump.run_once()
        assert (summary["claimed"], summary["acked"]) == (count, count), summary

    path = _ask(site)
    token = re.search(r"/private/([\w-]{43})/", site.get(path, secure=True).content.decode())[1]
    work(1)
    release = city.release(token, "permits.pdf", b"x" * (records_store.PART_BYTES + 1))
    city.requests[hashlib.sha256(token.encode()).hexdigest()]["can_reply"] = True
    site.get(path, secure=True)
    work(1)
    assert "permits.pdf" in site.get(path, secure=True).content.decode()
    work(1)
    assert site.post(path + "answer/", {"text": "Thank you"}, secure=True).status_code == 303
    assert site.post(path + "files/%s/" % release, secure=True).status_code == 303
    work(3)  # the answer and two parts
    sent = site.get(path + "files/%s/" % release, secure=True)
    assert b"".join(sent.streaming_content) == b"x" * (records_store.PART_BYTES + 1)
    assert "Thank you" in site.get(path, secure=True).content.decode()
