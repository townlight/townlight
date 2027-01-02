# SPDX-License-Identifier: Apache-2.0
"""The city host signs every publication bundle it sends to the portal."""

import hashlib
import importlib.util
import os
import secrets
import sys
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest
import sqlalchemy as sa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

os.environ.setdefault("TESTING", "1")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "portal.settings")
# The portal settings refuse to load without a PostgreSQL URL.  This test only
# imports the portal's trust helpers (django.setup()), it never opens a
# database connection, so a placeholder URL is enough.
os.environ.setdefault(
    "TOWNLIGHT_DATABASE_URL", "postgresql://townlight@127.0.0.1:5432/townlight"
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from townlight_runtime import publication_signing, publisher_queue, spine_status

ARTIFACT = b"%PDF-1.7\nfictional packet\n"
PASSWORD = secrets.token_urlsafe(16)
CITY = "fictional-city"
MEETING = "m-1"
HANDOFF_TABLES = ("townlight_core_handoff_receipts", "townlight_core_handoffs")


def _signed_manifest_available() -> bool:
    try:
        return importlib.util.find_spec("townlight_core.connectors.signed_manifest") is not None
    except ModuleNotFoundError:
        return False


needs_signed_manifest_core = pytest.mark.skipif(
    not _signed_manifest_available(),
    reason="needs the new Townlight Core (townlight_core.connectors.signed_manifest); "
    "the pinned CI Core predates it",
)


def _is_disposable_test_database(database_url: str) -> bool:
    """Return whether the URL points at a disposable loopback test database."""

    parsed = urlsplit(database_url)
    if parsed.scheme.split("+")[0] not in ("postgres", "postgresql"):
        return False
    return (
        parsed.hostname in ("127.0.0.1", "::1", "localhost")
        and (parsed.path or "/").lstrip("/").endswith("_test")
    )


@pytest.fixture(autouse=True)
def isolated_handoff_store():
    """Give each test its own durable handoff records.

    Core's handoff store deduplicates on the job's idempotency key (meeting,
    kind, queue sequence and bundle digest).  Every test here builds the same
    bundle for the same meeting at sequence 1, so a receipt an earlier test
    left in a shared PostgreSQL handoff table would make this test's delivery
    look already done and nothing would be sent.  Clear that store first, as
    test_publisher_handoff does.  Only a disposable loopback test database is
    touched; any other ``DATABASE_URL`` is a real store and is left alone.
    """

    database_url = os.environ.get("DATABASE_URL", "").strip()
    if _is_disposable_test_database(database_url):
        engine = sa.create_engine(database_url)
        try:
            with engine.begin() as connection:
                present = [
                    table
                    for table in HANDOFF_TABLES
                    if connection.execute(
                        sa.text("SELECT to_regclass(:name)"), {"name": table}
                    ).scalar()
                    is not None
                ]
                if present:
                    connection.execute(
                        sa.text("TRUNCATE TABLE " + ", ".join(present) + " CASCADE")
                    )
        finally:
            engine.dispose()
    yield


@pytest.fixture()
def signing_key(tmp_path, monkeypatch):
    from townlight_core.audit.checkpoint import private_key_to_pem

    key = Ed25519PrivateKey.generate()
    key_file = tmp_path / "publication-key.pem"
    key_file.write_bytes(private_key_to_pem(key, PASSWORD))
    password_file = tmp_path / "publication-key.pass"
    password_file.write_text(PASSWORD + "\n", encoding="ascii")
    monkeypatch.setenv(publication_signing.KEY_FILE_ENV, str(key_file))
    monkeypatch.setenv(publication_signing.KEY_PASSWORD_FILE_ENV, str(password_file))
    monkeypatch.setenv(publication_signing.CITY_ENV, CITY)
    publication_signing.reset()
    yield key
    publication_signing.reset()


@pytest.fixture(autouse=True)
def portal_credentials(tmp_path, monkeypatch):
    token_file = tmp_path / "publisher-token"
    token_file.write_text("A" * 43, encoding="ascii")
    monkeypatch.setenv("TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN", "https://portal.example")
    monkeypatch.setenv("TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE", str(token_file))
    monkeypatch.delenv(spine_status.STRICT_ENV, raising=False)
    spine_status.reset()
    yield
    spine_status.reset()


@pytest.fixture(scope="session")
def portal():
    import django

    django.setup()
    from website import publication_trust

    return publication_trust


class FakeResponse:
    status_code = 200

    def json(self):
        return {"status": "applied"}


class FakeClient:
    """Stand-in for httpx.Client that records the delivery and answers 200."""

    def __init__(self, captured, **kwargs):
        self.captured = captured

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def post(self, endpoint, content=b"", headers=None):
        self.captured["endpoint"] = endpoint
        self.captured["headers"] = dict(headers or {})
        self.captured["body"] = b"".join(content)
        return FakeResponse()


@pytest.fixture()
def captured(monkeypatch):
    record = {}
    monkeypatch.setattr(publisher_queue.httpx, "Client", lambda **kw: FakeClient(record, **kw))
    return record


def make_bundle(directory, artifact=ARTIFACT, meeting=MEETING, kind="packet", action="publish"):
    data = {
        "version": 2, "kind": kind, "action": action, "meeting_id": meeting,
        "title": "Fictional packet", "scheduled_start": "2026-12-03T18:00:00+00:00",
        "artifact_sha256": hashlib.sha256(artifact).hexdigest(),
        "artifact_size": len(artifact), "agenda": "", "index": [],
    }
    artifact_path = directory / "artifact.bin"
    artifact_path.write_bytes(artifact)
    bundle = directory / "bundle.zip"
    with bundle.open("wb") as stream:
        publisher_queue.PublisherQueue.write_bundle(stream, data, artifact_path)
    return bundle, data, artifact_path


def enqueue(queue, directory, artifact=ARTIFACT, meeting=MEETING, kind="packet"):
    bundle, data, artifact_path = make_bundle(directory, artifact, meeting, kind)
    queue.enqueue(data, "fictional-clerk", artifact=artifact_path)
    return queue.next_job()


def stage_for_receiver(bundle_path, directory):
    """Extract the bundle into the directory the receiver checks against."""
    with zipfile.ZipFile(bundle_path) as bundle:
        bundle.extractall(directory)


def bundle_digest(bundle_path):
    return hashlib.sha256(bundle_path.read_bytes()).hexdigest()


@needs_signed_manifest_core
def test_queue_signed_bundle_passes_the_real_receiver_check(tmp_path, signing_key, captured, portal):
    from townlight_core.connectors.signed_manifest import KeyRing

    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)
    bundle_path = queue.root / job["blob"]
    staged = tmp_path / "staged"
    staged.mkdir()
    stage_for_receiver(bundle_path, staged)
    digest = bundle_digest(bundle_path)

    queue.deliver(job)

    assert captured["endpoint"].endswith(f"/{MEETING}/packet/1/")
    raw = captured["headers"][publication_signing.MANIFEST_HEADER]
    manifest = portal.parse_manifest(raw)
    assert manifest.city_id == CITY
    assert manifest.stream == f"{MEETING}:packet"
    assert manifest.sequence == 1
    assert {entry.path for entry in manifest.files} == {"manifest.json", "packet.pdf"}

    ring = KeyRing()
    settings = portal.TrustSettings(
        city_id=CITY, trusted_keys={ring.add_key(signing_key.public_key()): signing_key.public_key()},
        revoked_key_ids=())
    portal.verify_publication(
        manifest, settings, expected_stream=f"{MEETING}:packet", cursor=None,
        digest=digest, base_path=staged, required_paths={"manifest.json", "packet.pdf"})
    assert queue.status(MEETING)[0]["state"] == "delivered"
    assert spine_status.status()["publication_signing"]["backend"] == "signed"


@needs_signed_manifest_core
def test_sequence_goes_up_across_a_reopened_queue(tmp_path, signing_key, captured, portal):
    profile = tmp_path / "profile"
    first = publisher_queue.PublisherQueue(profile)
    enqueue(first, tmp_path)
    first.deliver(first.next_job())
    assert captured["endpoint"].endswith("/1/")
    assert portal.parse_manifest(
        captured["headers"][publication_signing.MANIFEST_HEADER]).sequence == 1

    second = publisher_queue.PublisherQueue(profile)
    enqueue(second, tmp_path, artifact=b"%PDF-1.7\nfictional replacement packet\n")
    second.deliver(second.next_job())

    assert captured["endpoint"].endswith("/2/")
    assert portal.parse_manifest(
        captured["headers"][publication_signing.MANIFEST_HEADER]).sequence == 2


def test_no_key_sends_unsigned_and_records_it(tmp_path, captured, monkeypatch):
    monkeypatch.delenv(publication_signing.KEY_FILE_ENV, raising=False)
    publication_signing.reset()
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)

    queue.deliver(job)

    assert publication_signing.MANIFEST_HEADER not in captured["headers"]
    assert queue.status(MEETING)[0]["state"] == "delivered"
    entry = spine_status.status()["publication_signing"]
    assert entry["backend"] == "unsigned"
    assert "no publication signing key is configured" in entry["reason"]


def test_strict_mode_refuses_to_send_unsigned(tmp_path, captured, monkeypatch):
    monkeypatch.delenv(publication_signing.KEY_FILE_ENV, raising=False)
    monkeypatch.setenv(spine_status.STRICT_ENV, "1")
    publication_signing.reset()
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)

    queue.deliver(job)

    assert captured == {}
    status = queue.status(MEETING)[0]
    assert status["state"] != "delivered"
    assert "Refusing to send an unsigned publication" in status["last_error"]
    assert spine_status.STRICT_ENV in status["last_error"]


@needs_signed_manifest_core
def test_private_key_is_never_written_in_plain_text(tmp_path, signing_key, captured):
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)
    queue.deliver(job)

    seed = signing_key.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
        serialization.NoEncryption())
    secret = seed.hex().encode()
    for path in (tmp_path / "profile").rglob("*"):
        if path.is_file():
            assert secret not in path.read_bytes().lower()
    raw = captured["headers"][publication_signing.MANIFEST_HEADER].encode()
    assert seed not in raw and PASSWORD.encode() not in raw
    assert b"ENCRYPTED PRIVATE KEY" in (tmp_path / "publication-key.pem").read_bytes()


@needs_signed_manifest_core
def test_a_plaintext_key_pem_is_refused(tmp_path, captured, monkeypatch):
    plain = Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption())
    key_file = tmp_path / "plain.pem"
    key_file.write_bytes(plain)
    password_file = tmp_path / "plain.pass"
    password_file.write_text(PASSWORD, encoding="ascii")
    monkeypatch.setenv(publication_signing.KEY_FILE_ENV, str(key_file))
    monkeypatch.setenv(publication_signing.KEY_PASSWORD_FILE_ENV, str(password_file))
    monkeypatch.setenv(publication_signing.CITY_ENV, CITY)
    publication_signing.reset()
    queue = publisher_queue.PublisherQueue(tmp_path / "profile")
    job = enqueue(queue, tmp_path)

    with pytest.raises(publication_signing.PublicationSigningError):
        publication_signing.load_private_key()
    queue.deliver(job)

    assert captured == {}
    status = queue.status(MEETING)[0]
    assert status["state"] != "delivered"
    assert "Publication signing is not usable" in status["last_error"]
    publication_signing.reset()


# Captions for a meeting recording use the same queue, signature and withdrawal.

VIDEO = b"\0\0\0\x18ftypisom" + b"fictional recording"
CAPTIONS = b"WEBVTT\n\n00:01.000 --> 00:02.000\nHello\n"
RUNTIME = Path(publisher_queue.__file__).parent


class Reply:
    def __init__(self, status_code=200, body=None):
        self.status_code, self.body = status_code, {"status": "applied"} if body is None else body

    def json(self):
        return self.body


@pytest.fixture()
def website(monkeypatch):
    """A made-up website: it keeps what it gets, and answers with ``replies`` first."""

    class Website:
        replies, sent = (), []

        def __init__(self, **options):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def post(self, endpoint, content, headers):
            Website.sent.append((endpoint, b"".join(content), headers))
            if Website.replies:
                reply, *Website.replies = Website.replies
                return reply
            return Reply()

    Website.sent = []
    monkeypatch.setattr(publisher_queue.httpx, "Client", Website)
    return Website


def send_all(queue):
    while (job := queue.next_job()) is not None:
        queue.deliver(job)


def queue_recording(queue, directory, content=VIDEO, copy="copy-1", title="Council"):
    path = directory / "recording.mp4"
    path.write_bytes(content)
    return queue.enqueue({
        "version": 2, "action": "publish", "kind": "recording", "meeting_id": MEETING, "title": title,
        "scheduled_start": "2025-11-21T12:00:00-07:00", "media_type": "video/mp4",
        "artifact_sha256": hashlib.sha256(content).hexdigest(), "artifact_size": len(content),
    }, "clerk", copy, path)


def queue_captions(queue, directory, content=CAPTIONS, video=VIDEO):
    path = directory / "captions.vtt"
    path.write_bytes(content)
    release = hashlib.sha256(video).hexdigest()
    return queue.enqueue({
        "version": 2, "action": "publish", "kind": "captions", "meeting_id": MEETING, "release_sha256": release,
        "artifact_sha256": hashlib.sha256(content).hexdigest(), "artifact_size": len(content),
    }, "clerk", release, path)


def confirmed_recording(directory):
    queue = publisher_queue.PublisherQueue(directory)
    queue_recording(queue, directory)
    send_all(queue)
    return queue


def states(queue):
    return {row["kind"]: (row["action"], row["state"], row["last_error"]) for row in queue.status(MEETING)}


def test_the_host_and_the_website_check_captions_with_the_same_code():
    website_copy = RUNTIME.parents[3] / "portal/website/webvtt.py"
    assert website_copy.read_bytes() == (RUNTIME / "webvtt.py").read_bytes()


@needs_signed_manifest_core
def test_captions_go_out_signed_on_their_own_stream(tmp_path, signing_key, website, portal):
    queue = confirmed_recording(tmp_path)
    queue_captions(queue, tmp_path)
    send_all(queue)
    _, (endpoint, bundle, headers) = website.sent
    assert endpoint == f"/townlight/v1/publications/{MEETING}/captions/1/"
    path = tmp_path / "sent.zip"
    path.write_bytes(bundle)
    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == ["manifest.json", "captions.vtt"]
        assert archive.read("captions.vtt") == CAPTIONS
    signed = portal.parse_manifest(headers[publication_signing.MANIFEST_HEADER])
    assert signed.stream == f"{MEETING}:captions"
    assert {entry.path for entry in signed.files} == {"manifest.json", "captions.vtt"}


def test_an_older_website_gives_a_clear_message_and_the_file_can_be_sent_again(tmp_path, website):
    queue = confirmed_recording(tmp_path)
    # The exact answer of the website before captions, from publisher_receiver.receive.
    website.replies = [Reply(400, {"detail": "Invalid publication identity"})]
    queue_captions(queue, tmp_path)
    send_all(queue)
    action, state, message = states(queue)["captions"]
    assert (action, state) == ("publish", "rejected")
    assert message == ("This city website cannot show captions yet. Ask city IT to update the website. "
                       "Then send the captions again.")
    queue_captions(queue, tmp_path)
    send_all(queue)
    assert states(queue)["captions"][:2] == ("publish", "delivered")
    assert [endpoint[-2] for endpoint, _, _ in website.sent[1:]] == ["1", "1"]


@pytest.mark.parametrize(("reply", "part"), [
    (Reply(409, {"status": "recording_mismatch", "detail": "<b>"}), "a different recording"),
    (Reply(409, {"status": "nothing_to_withdraw"}), "nothing to withdraw"),
    (Reply(409, {"status": "sequence_gap", "current_sequence": 4, "current_digest": "a" * 64}), "do not agree"),
    (Reply(409, {"detail": "publication sequence conflicts with the accepted revision"}), "too old to say why"),
    (Reply(409, {"status": "conflict", "current_sequence": 4, "current_digest": "a" * 64}),
     "number 4, file aaaaaaaaaaaa)"),
    (Reply(409, {"status": "conflict", "current_sequence": "4", "current_digest": "<b>"}), "too old to say why"),
    (Reply(409, {"status": "other"}), "HTTP 409"),
    (Reply(400, {"detail": "Captions refused. <b>Line 3</b>"}), "did not accept this captions file"),
    (Reply(400, ["odd"]), "HTTP 400"),
    (Reply(409, {"status": "conflict"}), "too old to say why"),
])
def test_a_refusal_is_in_our_own_words_and_never_the_website_text(tmp_path, website, reply, part):
    queue = confirmed_recording(tmp_path)
    website.replies = [reply]
    queue_captions(queue, tmp_path)
    send_all(queue)
    assert part in states(queue)["captions"][2]
    assert "<b>" not in states(queue)["captions"][2]


def test_other_kinds_keep_their_refusal_text(tmp_path, website):
    queue = publisher_queue.PublisherQueue(tmp_path)
    website.replies = [Reply(400, {"detail": "Invalid publication identity"})]
    queue_recording(queue, tmp_path)
    send_all(queue)
    assert states(queue)["recording"][2] == "Portal rejected the publication (HTTP 400)"


def test_captions_go_only_when_the_website_has_the_new_recording(tmp_path, website):
    queue = publisher_queue.PublisherQueue(tmp_path)
    queue_recording(queue, tmp_path)
    send_all(queue)
    assert "captions" not in states(queue)
    queue_captions(queue, tmp_path)
    send_all(queue)
    # A new title for the same bytes keeps the captions.
    queue_recording(queue, tmp_path, title="Council, new title")
    assert states(queue)["captions"][0] == "publish"
    queue_recording(queue, tmp_path, content=VIDEO + b"2", copy="copy-2")
    website.replies = [Reply(400, {"detail": "Invalid publication bundle"})]
    send_all(queue)
    assert states(queue)["recording"][1] == "rejected"
    # The website still has the old recording and its captions, and got no captions message.
    assert states(queue)["captions"][:2] == ("publish", "delivered")
    assert website.sent[-1][0].endswith("/recording/2/")
    queue_recording(queue, tmp_path, content=VIDEO + b"2", copy="copy-2")
    assert states(queue)["captions"][:2] == ("publish", "delivered")
    send_all(queue)
    assert states(queue)["captions"][:2] == ("publish", "stale")
    # The first recording comes back without its captions, until a person sends them.
    queue_recording(queue, tmp_path)
    send_all(queue)
    assert states(queue)["captions"][:2] == ("publish", "stale")
    queue_captions(queue, tmp_path)
    send_all(queue)
    assert states(queue)["captions"][:2] == ("publish", "delivered")
    assert website.sent[-1][0].endswith("/captions/2/")
    queue.enqueue({"version": 2, "action": "withdraw", "kind": "recording", "meeting_id": MEETING}, "clerk")
    assert states(queue)["captions"][:2] == ("publish", "delivered")
    send_all(queue)
    assert states(queue)["captions"][:2] == ("publish", "stale")
    assert not [body for endpoint, body, _ in website.sent if "/captions/" in endpoint and b'"withdraw"' in body]


class LostReplyError(httpx.HTTPError):
    pass


@pytest.fixture()
def strict_website(monkeypatch, website, portal):
    """A made-up website with the real order check of the receiver, signed or not.

    ``lose`` holds, for the next requests, "before" (the request is lost) or
    "after" (the website takes it and the reply is lost).
    """
    from types import SimpleNamespace

    from website.publisher_receiver import revision_state

    state = SimpleNamespace(cursors={}, taken=[], lose=[], signed=False, old=False, codes=[])

    def post(self, endpoint, content, headers):
        _, _, _, _, meeting, kind, number, _ = endpoint.split("/")
        number, digest = int(number), headers["X-Townlight-SHA256"]
        loss = state.lose.pop(0) if state.lose else None
        if loss == "before":
            raise LostReplyError("lost")
        cursor = state.cursors.get((meeting, kind))
        known = revision_state(cursor, number, digest)
        if known is None and state.signed and number != (cursor.sequence if cursor else 0) + 1:
            reply = Reply(409, {"status": "sequence_gap", "current_sequence": cursor.sequence if cursor else 0})
        elif known == "conflict":
            reply = Reply(409, {"status": "conflict", "current_sequence": cursor.sequence,
                                "current_digest": cursor.digest, "current_correlation_id": cursor.job})
            if state.old:
                reply = Reply(409, {"detail": "publication sequence conflicts with the accepted revision"}
                              if state.signed else {"status": "conflict"})
        else:
            if known is None:
                state.cursors[(meeting, kind)] = SimpleNamespace(
                    sequence=number, digest=digest, job=headers["X-Townlight-Correlation-Id"])
                state.taken.append((kind, number, digest))
            reply = Reply(200, {"status": known or "applied"})
        state.codes.append(reply.status_code)
        if loss == "after":
            raise LostReplyError("lost")
        return reply

    monkeypatch.setattr(website, "post", post)
    return state


def queue_kind(queue, directory, kind, part):
    """Queue one of three made-up versions of a packet, a recording or its captions."""
    if kind == "captions":
        return queue_captions(queue, directory, CAPTIONS + part)
    if kind == "recording":
        return queue_recording(queue, directory, VIDEO + part)
    path = directory / "packet.pdf"
    path.write_bytes(ARTIFACT + part)
    return queue.enqueue({
        "version": 2, "action": "publish", "kind": "packet", "meeting_id": MEETING, "title": "Council",
        "scheduled_start": "2025-11-21T12:00:00-07:00", "agenda": "", "index": [],
        "artifact_sha256": hashlib.sha256(ARTIFACT + part).hexdigest(), "artifact_size": len(ARTIFACT + part),
    }, "clerk", "review", path)


def withdraw_kind(queue, kind):
    return queue.enqueue({"version": 2, "action": "withdraw", "kind": kind, "meeting_id": MEETING}, "clerk")


def deliver_next(queue):
    queue.deliver(queue.next_job())


@pytest.mark.parametrize("signed", [False, True])
@pytest.mark.parametrize("loss", ["before", "after"])
@pytest.mark.parametrize("following", ["withdrawal", "new item", "the same item"])
@pytest.mark.parametrize("kind", ["packet", "recording", "captions"])
def test_the_next_item_arrives_after_a_lost_reply(tmp_path, strict_website, kind, following, loss, signed):
    strict_website.signed = signed
    queue = confirmed_recording(tmp_path) if kind == "captions" else publisher_queue.PublisherQueue(tmp_path)
    queue_kind(queue, tmp_path, kind, b"")
    strict_website.lose = [loss]
    deliver_next(queue)
    assert states(queue)[kind][1] == "retrying"
    if following == "withdrawal":
        withdraw_kind(queue, kind)
    else:
        queue_kind(queue, tmp_path, kind, b"\nNOTE two\n")
    if following == "the same item":
        queue_kind(queue, tmp_path, kind, b"")
    last = queue.next_job()["digest"]
    send_all(queue)
    assert states(queue)[kind][1] == "delivered"
    # What the clerk did last is what the website has, and the numbers have no gap.
    taken = [item for item in strict_website.taken if item[0] == kind]
    assert taken[-1][2] == last
    assert [number for _, number, _ in taken] == list(range(1, len(taken) + 1))
    # The numbers still agree: the next item needs no second try.
    strict_website.codes.clear()
    queue_kind(queue, tmp_path, kind, b"\nNOTE three\n")
    if kind != "captions" or states(queue)["recording"][1] == "delivered":
        send_all(queue)
    assert strict_website.codes == [200]


def test_two_lost_replies_in_a_row(tmp_path, strict_website):
    strict_website.signed = True
    queue = publisher_queue.PublisherQueue(tmp_path)
    for part in (b"", b"two"):
        queue_kind(queue, tmp_path, "packet", part)
        strict_website.lose = ["after"] if not part else [None, "after"]
        deliver_next(queue)
    withdraw_kind(queue, "packet")
    send_all(queue)
    assert states(queue)["packet"][:2] == ("withdraw", "delivered")
    assert [number for _, number, _ in strict_website.taken] == [1, 2, 3]


def test_a_host_with_an_old_queue_still_cannot_climb_over_the_website(tmp_path, strict_website):
    """A refusal counts as our own lost item only if the website names an item that this queue sent."""
    from types import SimpleNamespace

    strict_website.cursors[(MEETING, "packet")] = SimpleNamespace(sequence=7, digest="f" * 64, job="x")
    queue = publisher_queue.PublisherQueue(tmp_path)
    for part in (b"", b"two"):
        queue_kind(queue, tmp_path, "packet", part)
        send_all(queue)
        assert states(queue)["packet"][1] == "rejected"
        assert "does not recognise (number 7, file ffffffffffff)" in states(queue)["packet"][2]
    assert strict_website.taken == []
    assert len(strict_website.codes) == 2


def test_a_crash_after_the_receipt_keeps_the_numbers_right(tmp_path, strict_website, monkeypatch):
    queue = publisher_queue.PublisherQueue(tmp_path)
    queue_kind(queue, tmp_path, "packet", b"")
    job = queue.next_job()
    receipts = {}
    monkeypatch.setattr(publisher_queue.publisher_handoff, "already_delivered", lambda job: receipts.get(job["digest"]))
    monkeypatch.setattr(publisher_queue.publisher_handoff, "delivered", lambda job, receipt: receipts.update(
        {job["digest"]: receipt}))

    def crash(*_):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(queue, "confirm", crash)
        with pytest.raises(KeyboardInterrupt):
            queue.deliver(job)
    queue = publisher_queue.PublisherQueue(tmp_path)
    send_all(queue)
    assert states(queue)["packet"][1] == "delivered"
    assert queue.delivery_sequence(MEETING, "packet") == 2


@pytest.mark.parametrize("signed", [False, True])
@pytest.mark.parametrize("kind", ["packet", "recording"])
def test_an_older_website_still_refuses_and_the_counter_stays(tmp_path, strict_website, kind, signed):
    strict_website.old, strict_website.signed = True, signed
    queue = publisher_queue.PublisherQueue(tmp_path)
    queue_kind(queue, tmp_path, kind, b"")
    strict_website.lose = ["after"]
    deliver_next(queue)
    withdraw_kind(queue, kind)
    send_all(queue)
    assert states(queue)[kind][:2] == ("withdraw", "rejected")
    assert "Ask city IT to update the website, then send or withdraw the item again." in states(queue)[kind][2]
    assert len(strict_website.codes) == 2
    assert queue.delivery_sequence(MEETING, kind) == 1
    # After the website update the same withdrawal goes through.
    strict_website.old = False
    withdraw_kind(queue, kind)
    send_all(queue)
    assert states(queue)[kind][:2] == ("withdraw", "delivered")


@pytest.mark.parametrize("damage", ["not a zip", "no manifest", "changed bytes"])
@pytest.mark.parametrize("signed", [False, True])
def test_a_damaged_bundle_stops_only_itself(tmp_path, website, monkeypatch, request, damage, signed):
    import threading

    if signed:
        request.getfixturevalue("signing_key")
    queue = publisher_queue.PublisherQueue(tmp_path)
    queue_kind(queue, tmp_path, "packet", b"")
    blob = queue.root / queue.next_job()["blob"]
    if damage == "no manifest":
        with zipfile.ZipFile(blob, "w") as archive:
            archive.writestr("packet.pdf", ARTIFACT)
    else:
        blob.write_bytes(b"broken" if damage == "not a zip" else blob.read_bytes().replace(ARTIFACT, ARTIFACT[::-1]))
        if damage == "changed bytes" and not signed:
            # The website compares the bytes, so it refuses this one.
            website.replies = [Reply(400, {"detail": "Invalid publication bundle"})]
    queue_recording(queue, tmp_path)
    stop = threading.Event()
    worker = threading.Thread(target=queue.run, args=(stop,))
    worker.start()
    try:
        for _ in range(100):
            if states(queue)["recording"][1] == "delivered":
                break
            stop.wait(0.05)
        assert worker.is_alive()
    finally:
        stop.set()
        worker.join(10)
    assert states(queue)["recording"][1] == "delivered"
    assert states(queue)["packet"][1] == "rejected"
    assert "The saved copy of this item is damaged" in states(queue)["packet"][2]
    # A new copy of the same item can go out.
    queue_kind(queue, tmp_path, "packet", b"")
    send_all(queue)
    assert states(queue)["packet"][1] == "delivered"


def test_a_queue_from_the_version_before_keeps_its_jobs(tmp_path, website):
    """Its jobs have no random id: they are sent, but are never taken for the item that the website names."""
    from contextlib import closing

    from townlight_runtime import publisher_handoff

    queue = publisher_queue.PublisherQueue(tmp_path)
    queue_kind(queue, tmp_path, "packet", b"")
    with closing(queue.connect()) as db, db:
        db.execute("ALTER TABLE jobs DROP COLUMN job_id")
    job = queue.next_job()
    assert publisher_handoff.correlation_id(job) == f"portal:{MEETING}:packet:1"
    queue.mark_sent(job, 1, "")
    named = {"status": "conflict", "current_sequence": 1, "current_digest": job["digest"]}
    for correlation in (publisher_handoff.correlation_id(job), "", None):
        assert not queue.count_named_item(job, Reply(409, {**named, "current_correlation_id": correlation}))
    send_all(queue)
    assert states(queue)["packet"][1] == "delivered"


def test_an_unknown_fault_in_one_item_does_not_stop_the_thread(tmp_path, website, monkeypatch):
    import threading

    queue = publisher_queue.PublisherQueue(tmp_path)
    queue_kind(queue, tmp_path, "packet", b"")
    queue_recording(queue, tmp_path)
    real = queue.send
    monkeypatch.setattr(queue, "send", lambda job, *rest, **options: 1 / 0 if job["kind"] == "packet"
                        else real(job, *rest, **options))
    stop = threading.Event()
    worker = threading.Thread(target=queue.run, args=(stop,))
    worker.start()
    for _ in range(100):
        if states(queue)["recording"][1] == "delivered":
            break
        stop.wait(0.05)
    stop.set()
    worker.join(10)
    assert states(queue)["recording"][1] == "delivered"
    assert states(queue)["packet"][1] == "retrying"


def test_captions_belong_to_the_confirmed_recording_after_a_lost_one(tmp_path, strict_website):
    queue = publisher_queue.PublisherQueue(tmp_path)
    queue_recording(queue, tmp_path)
    strict_website.lose = ["before"]
    deliver_next(queue)
    queue_recording(queue, tmp_path, VIDEO + b"2")
    send_all(queue)
    with pytest.raises(publisher_queue.RecordingNotShownError):
        queue_captions(queue, tmp_path)
    assert queue_captions(queue, tmp_path, video=VIDEO + b"2")["state"] == "queued"


def test_captions_are_queued_only_for_the_recording_that_the_website_has(tmp_path, website):
    queue = confirmed_recording(tmp_path)
    with pytest.raises(publisher_queue.RecordingNotShownError):
        queue_captions(queue, tmp_path, video=VIDEO + b"2")
    # Another clerk replaces the recording between the first check and the queue.
    queue_recording(queue, tmp_path, VIDEO + b"2")
    with pytest.raises(publisher_queue.RecordingNotShownError):
        queue_captions(queue, tmp_path)
    send_all(queue)
    with pytest.raises(publisher_queue.RecordingNotShownError):
        queue_captions(queue, tmp_path)
    assert "captions" not in states(queue)


@pytest.fixture()
def publisher_api(monkeypatch):
    """The real route module. CI has no Meetings or Records package, so missing ones are empty."""
    import types
    from importlib.machinery import ModuleSpec

    class Empty(types.ModuleType):
        __path__ = ()

        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return lambda: None

    class Finder:
        @staticmethod
        def find_spec(name, path=None, target=None):
            if name.split(".")[0] in missing:
                return ModuleSpec(name, Finder, is_package=True)
            return None

        @staticmethod
        def create_module(spec):
            return Empty(spec.name)

        @staticmethod
        def exec_module(module):
            pass

    # Records opens its database with an async driver on import; these tests use no database.
    monkeypatch.delenv("DATABASE_URL", raising=False)
    # Read the test client before a test puts a made-up website in the place of httpx.Client.
    import fastapi.testclient  # noqa: F401

    missing = {name for name in ("townlight_meetings", "townlight_records") if importlib.util.find_spec(name) is None}
    before = set(sys.modules)
    monkeypatch.setattr(sys, "meta_path", [*sys.meta_path, Finder])
    from townlight_runtime import publisher_api as module

    monkeypatch.setenv("TOWNLIGHT_SHARED_STAFF_HOST", "1")
    yield module
    if missing:
        for name in set(sys.modules) - before:
            if name.split(".")[0] in missing or name.startswith("townlight_runtime."):
                del sys.modules[name]


MEETING_ID = "11111111-1111-4111-8111-111111111111"


def captions_body(content=CAPTIONS, **changes):
    import base64

    other = "22222222-2222-4222-8222-222222222222"
    return {
        "selection": {
            "action": "publish", "approve_publication": True, "archive_id": other, "meeting_id": MEETING_ID,
            "recording_id": other, "request_id": other, "release_copy_id": other,
            "expected_release_sha256": hashlib.sha256(VIDEO).hexdigest()},
        "captions_checked": True, "sha256": hashlib.sha256(content).hexdigest(),
        "content_base64": base64.b64encode(content).decode(), **changes}


@pytest.fixture()
def staff(tmp_path, publisher_api, monkeypatch, website):
    from types import SimpleNamespace

    import fastapi
    from fastapi.testclient import TestClient

    departments = []

    allowed = {"clerk"}

    async def actor(request, session, proof, department):
        if proof not in allowed:
            raise fastapi.HTTPException(403, "Not allowed")
        departments.append(department)
        return SimpleNamespace(id="clerk-1")

    release = {"sha256": hashlib.sha256(VIDEO).hexdigest(), "size": len(VIDEO), "media_type": "video/mp4"}

    async def build_manifest(data, request, session, proof):
        if data.expected_release_sha256 != release["sha256"]:
            raise ValueError("Release changed")
        return {"title": "Council", "scheduled_start": "2025-11-21T12:00:00-07:00", "release": release}, None

    monkeypatch.setattr(publisher_api, "mapped_native_actor", actor)
    monkeypatch.setattr(publisher_api, "build_manifest", build_manifest)
    app = fastapi.FastAPI()
    app.state.desktop_profile_root = tmp_path
    app.include_router(publisher_api.router)
    app.dependency_overrides[publisher_api.get_async_session] = lambda: None
    queue = publisher_queue.PublisherQueue(tmp_path)
    monkeypatch.setitem(globals(), "MEETING", MEETING_ID)
    client = TestClient(app, headers={"X-Townlight-Session": "clerk"})
    return SimpleNamespace(client=client, queue=queue, release=release, departments=departments, path=tmp_path, allow=allowed.add,
                           captions="/desktop/v1/portal/publications/captions")


def test_a_clerk_sends_and_withdraws_captions_for_the_shown_recording(staff):
    early = staff.client.post(staff.captions, json=captions_body())
    assert early.status_code == 409
    assert early.json()["detail"].startswith("Send this recording to the website first.")
    queue_recording(staff.queue, staff.path)
    assert staff.client.post(staff.captions, json=captions_body()).status_code == 409
    send_all(staff.queue)
    staff.departments.clear()
    sent = staff.client.post(staff.captions, json=captions_body())
    assert (sent.status_code, sent.json()["kind"], sent.json()["state"]) == (202, "captions", "queued")
    assert staff.departments == ["townlight_meetings", "townlight_records"]
    send_all(staff.queue)
    assert states(staff.queue)["captions"][:2] == ("publish", "delivered")
    withdraw = f"/desktop/v1/portal/publications/{MEETING_ID}/captions/withdraw"
    assert staff.client.post(withdraw, json={"confirm": False}).status_code == 422
    staff.departments.clear()
    assert staff.client.post(withdraw, json={"confirm": True}).json()["action"] == "withdraw"
    assert staff.departments == ["townlight_meetings", "townlight_records"]
    assert staff.client.post(staff.captions, json=captions_body(), headers={"X-Townlight-Session": "x"}).status_code == 403


def sent_manifest(website):
    import io
    import json
    import zipfile

    with zipfile.ZipFile(io.BytesIO(website.sent[-1][1])) as archive:
        return json.loads(archive.read("manifest.json"))


def test_the_language_goes_with_the_captions(staff, website):
    queue_recording(staff.queue, staff.path)
    send_all(staff.queue)
    for wrong in ("", "English", 'en"><script>', 5):
        assert staff.client.post(staff.captions, json=captions_body(language=wrong)).status_code == 422
    assert staff.client.post(staff.captions, json=captions_body(language="es")).status_code == 202
    send_all(staff.queue)
    assert sent_manifest(website)["language"] == "es"
    assert staff.client.post(staff.captions, json=captions_body()).status_code == 202
    send_all(staff.queue)
    assert "language" not in sent_manifest(website)


DESCRIBED = VIDEO + b" with a second voice"


def test_a_clerk_sends_a_described_copy_of_the_shown_recording(staff, website, publisher_api, monkeypatch):
    address = "/desktop/v1/portal/publications/described"
    main = hashlib.sha256(VIDEO).hexdigest()
    file = staff.path / "described.mp4"
    file.write_bytes(DESCRIBED)
    release = {"sha256": main, "size": len(VIDEO), "media_type": "video/mp4"}

    async def build_manifest(data, request, session, proof):
        return {"title": "Council", "scheduled_start": "2025-11-21T12:00:00-07:00", "release": release}, file

    monkeypatch.setattr(publisher_api, "build_manifest", build_manifest)
    body = captions_body()["selection"]
    assert "without the description" in staff.client.post(address, json=body).json()["detail"]
    queue_recording(staff.queue, staff.path)
    send_all(staff.queue)
    assert "Choose the copy with audio description" in staff.client.post(address, json=body).json()["detail"]
    release.update(sha256=hashlib.sha256(DESCRIBED).hexdigest(), size=len(DESCRIBED))
    assert staff.client.post(address, json=body | {"approve_publication": False}).status_code == 422
    assert staff.client.post(address, json=body).status_code == 202
    send_all(staff.queue)
    assert states(staff.queue)["described"][:2] == ("publish", "delivered")
    assert website.sent[-1][0].endswith("/described/1/")
    assert sent_manifest(website) == {
        "version": 2, "action": "publish", "kind": "described", "meeting_id": MEETING_ID, "release_sha256": main,
        "artifact_sha256": release["sha256"], "artifact_size": len(DESCRIBED), "media_type": "video/mp4"}
    # The same recording with a new title keeps it. A new recording takes it away.
    queue_recording(staff.queue, staff.path, title="Council, new title")
    send_all(staff.queue)
    assert states(staff.queue)["described"][:2] == ("publish", "delivered")
    queue_recording(staff.queue, staff.path, content=VIDEO + b"2", copy="copy-2")
    send_all(staff.queue)
    assert states(staff.queue)["described"][:2] == ("publish", "stale")
    withdraw = f"/desktop/v1/portal/publications/{MEETING_ID}/described/withdraw"
    assert staff.client.post(withdraw, json={"confirm": True}).json()["action"] == "withdraw"


def test_an_old_website_says_that_it_needs_an_update(tmp_path):
    for kind, detail, part in (("described", "Invalid publication identity", "audio description yet"),
                               ("captions", "Invalid publication bundle", "too old to take their language")):
        message = publisher_queue.refusal(kind, Reply(400, {"detail": detail}))
        assert part in message and "Ask city IT to update the website." in message


@pytest.mark.parametrize(("changes", "status", "part"), [
    ({"captions_checked": False}, 422, "Check the captions"),
    ({"sha256": "0" * 64}, 422, "changed on the way"),
    ({"content_base64": "***"}, 422, "changed on the way"),
    ({"content": b""}, 422, "is empty"),
    ({"content": b"WEBVTT\n\n" + b"a" * 2 * 1024**2}, 422, "larger than 2 MB"),
    ({"content": b"WEBVTT\n\n00:01.000 --> 00:02.000\n<script>x</script>\n"}, 422, "Line 3"),
])
def test_captions_that_are_not_checked_or_not_valid_are_not_queued(staff, changes, status, part):
    queue_recording(staff.queue, staff.path)
    send_all(staff.queue)
    refused = staff.client.post(staff.captions, json=captions_body(**changes))
    assert refused.status_code == status
    # The staff program shows only short text without these characters.
    detail = refused.json()["detail"]
    assert part in detail
    assert len(detail) <= 300
    assert not set(detail) & set("<>{}`\\")
    assert "captions" not in states(staff.queue)


def test_captions_need_the_same_approval_as_the_recording(staff):
    queue_recording(staff.queue, staff.path)
    send_all(staff.queue)
    body = captions_body()
    body["selection"]["approve_publication"] = False
    assert staff.client.post(staff.captions, json=body).status_code == 422
    body = captions_body()
    body["selection"]["expected_release_sha256"] = "0" * 64
    assert staff.client.post(staff.captions, json=body).status_code == 409
    staff.release["media_type"] = "application/octet-stream"
    refused = staff.client.post(staff.captions, json=captions_body())
    assert (refused.status_code, "video" in refused.json()["detail"]) == (409, True)
    assert "captions" not in states(staff.queue)


GENERAL = "The city host did not accept this operation."


@pytest.fixture()
def gateway(staff):
    """The real captions route behind the real gateway that staff computers use."""
    if importlib.util.find_spec("townlight_records") is None:
        pytest.skip("needs Townlight Records for the staff sign-in")
    import json
    from types import SimpleNamespace

    import fastapi
    from argon2 import PasswordHasher
    from fastapi.testclient import TestClient
    from townlight_runtime.shared_staff import install_shared_staff

    config = staff.path / "config"
    config.mkdir()
    person = {"display_name": "Admin", "email": "admin@city.example", "role": "local-admin",
              "passcode_hash": PasswordHasher().hash(PASSWORD), "passcode_algorithm": "argon2id-v1", "active": True}
    (config / "first-admin.json").write_text(json.dumps(person), encoding="utf-8")
    (config / "staff-users.json").write_text("[]", encoding="utf-8")
    outer = fastapi.FastAPI()
    install_shared_staff(outer, staff.client.app, staff.path)
    client = TestClient(outer)
    signed_in = client.post("/staff/v1/session", json={"email": person["email"], "passcode": PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    proof = next(value for value in signed_in.json().values() if isinstance(value, str) and len(value) > 30)
    staff.allow(proof)
    client.headers["X-Townlight-Session"] = proof
    return SimpleNamespace(client=client, staff=staff, base="/staff/v1/api/desktop/v1/portal/publications")


def test_a_staff_computer_gets_every_captions_message(gateway):
    from townlight_runtime import webvtt

    def send(**changes):
        return gateway.client.post(f"{gateway.base}/captions", json=captions_body(**changes))

    early = send()
    assert early.status_code == 409
    assert early.json()["detail"].startswith("Send this recording to the website first.")
    queue_recording(gateway.staff.queue, gateway.staff.path)
    send_all(gateway.staff.queue)
    good = b"00:01.000 --> 00:02.000\n"
    for changes, message in (
        ({"captions_checked": False}, "Check the captions against the recording first."),
        ({"sha256": "0" * 64}, "The captions file changed on the way. Choose the file again."),
        ({"content": b""}, webvtt.FILE_PROBLEMS["empty"]),
        ({"content": b"1\n00:00:01,000 --> 00:00:02,000\nHi\n"}, webvtt.FILE_PROBLEMS["srt"]),
        ({"content": b"WEBVTT\n\n" + good + b"<script>x</script>\n"}, "Line 3: " + webvtt.LINE_PROBLEMS["tag"]),
        ({"content": b"WEBVTT\n\nNOTE a\n\nHello\n"}, "Line 5: " + webvtt.LINE_PROBLEMS["untimed"]),
    ):
        refused = send(**changes)
        assert (refused.status_code, refused.json()["detail"]) == (422, message)
    withdraw = gateway.client.post(f"{gateway.base}/{MEETING_ID}/captions/withdraw", json={"confirm": True})
    # The website decides if there is something to withdraw; the queue may be a restored one.
    assert (withdraw.status_code, withdraw.json()["action"]) == (202, "withdraw")
    assert send().status_code == 202


@pytest.mark.parametrize("detail", [
    "internal database path C:/secret/x.sqlite3", "Line 3: internal database path C:/secret/x.sqlite3",
    "The captions file is empty. C:/secret", ["The captions file is empty."], {"message": "The captions file is empty."},
])
def test_the_gateway_never_passes_on_other_text(gateway, publisher_api, monkeypatch, detail):
    import fastapi

    async def refuse(*args):
        raise fastapi.HTTPException(422, detail)

    monkeypatch.setattr(publisher_api, "mapped_native_actor", refuse)
    refused = gateway.client.post(f"{gateway.base}/captions", json=captions_body())
    assert (refused.status_code, refused.json()) == (422, {"detail": GENERAL})


def test_the_gateway_passes_captions_messages_only_for_captions(gateway, publisher_api, monkeypatch):
    import fastapi

    async def refuse(*args):
        raise fastapi.HTTPException(409, "The captions file is empty.")

    monkeypatch.setattr(publisher_api, "mapped_native_actor", refuse)
    refused = gateway.client.post(f"{gateway.base}/{MEETING_ID}/recording/withdraw", json={"confirm": True})
    assert refused.json()["detail"] == GENERAL
