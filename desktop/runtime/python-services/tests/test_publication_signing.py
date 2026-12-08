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
