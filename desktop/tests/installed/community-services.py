#!/usr/bin/env python3
"""Headless acceptance-fixture server for Townlight installed-app exercises.

This process is a fixture, not an acceptance result. Actual candidate workflows
must be run against it before acceptance can be claimed. It creates only files
under the caller-supplied owned --root, never relays mail, and never disables
TLS verification or patches the real email transport.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import secrets
import signal
import ssl
import sys
import tempfile
import threading
import time
import uuid
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server
from datetime import datetime, timedelta, timezone
from email import policy
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

sys.dont_write_bytecode = True

from aiosmtpd.controller import Controller
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

HOST = "127.0.0.1"
SYNTHETIC_TOKEN_BYTES = 32


class _QuietWSGIRequestHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        return None


class _TLSWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True
    block_on_close = False

    def setup_environ(self):
        super().setup_environ()
        self.base_environ["HTTPS"] = "on"

    def run(self):
        self.serve_forever()

    def close(self):
        self.server_close()


def _atomic_write(path: Path, data: bytes, mode: int = 0o600) -> None:
    """Write a file atomically without deleting any fixture-owned file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    with os.fdopen(fd, "wb") as handle:
        os.fchmod(handle.fileno(), mode)
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp_name, path)


def _write_json(path: Path, value: dict) -> None:
    body = json.dumps(value, indent=2, sort_keys=True, allow_nan=False)
    _atomic_write(path, (body + "\n").encode("utf-8"), 0o600)


def _make_certificate(tls_dir: Path) -> tuple[Path, Path]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=2))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    cert_path = tls_dir / "localhost.crt"
    key_path = tls_dir / "localhost.key"
    _atomic_write(
        key_path,
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ),
    )
    _atomic_write(cert_path, certificate.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path

def _make_https_certificate(tls_dir: Path) -> tuple[Path, Path, Path]:
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.now(timezone.utc)
    ca_name = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "Townlight Fixture Local CA")]
    )
    ca_certificate = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=0), critical=True
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=False,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(ca_name)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .add_extension(
            x509.BasicConstraints(ca=False, path_length=None), critical=True
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=True,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()),
            critical=False,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(leaf_key.public_key()),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    cert_path = tls_dir / "localhost.crt"
    key_path = tls_dir / "localhost.key"
    ca_path = tls_dir / "ca.crt"
    _atomic_write(ca_path, ca_certificate.public_bytes(serialization.Encoding.PEM))
    _atomic_write(
        key_path,
        leaf_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ),
    )
    _atomic_write(cert_path, certificate.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path, ca_path


class CaptureHandler:
    """Capture every local synthetic SMTP message without relaying it."""

    def __init__(self, mail_dir: Path) -> None:
        self.mail_dir = mail_dir
        self._lock = threading.Lock()

    async def handle_DATA(self, server, session, envelope) -> str:
        try:
            data = getattr(envelope, "content", None) or getattr(envelope, "original_content", None) or b""
            if isinstance(data, str):
                data = data.encode("utf-8", "surrogateescape")
            if not isinstance(data, bytes):
                data = bytes(data)
            message = BytesParser(policy=policy.default).parsebytes(data)
            with self._lock:
                ident = f"email-{time.time_ns()}-{uuid.uuid4().hex[:10]}"
            headers = {}
            for name in ("From", "To", "Cc", "Bcc", "Subject", "Date", "Message-ID"):
                headers[name.lower()] = [str(item) for item in message.get_all(name, [])]
            metadata = {
                "id": ident,
                "mail_from": envelope.mail_from,
                "recipients": list(envelope.rcpt_tos or []),
                "headers": headers,
                "size": len(data),
                "received_at": datetime.now(timezone.utc).isoformat(),
                "eml": f"{ident}.eml",
                "json": f"{ident}.json",
            }
            _atomic_write(self.mail_dir / f"{ident}.eml", data)
            _atomic_write(
                self.mail_dir / f"{ident}.json",
                json.dumps(metadata, indent=2, sort_keys=True, allow_nan=False).encode("utf-8"),
            )
            return "250 Message captured by Townlight fixture"
        except Exception:
            return "451 Fixture capture failed"


def _redact_url(url: str) -> str:
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    return urlunsplit((parts.scheme, host, parts.path, parts.query, ""))


def _write_publication_signing_material(root: Path) -> tuple[Path, Path, Path, str]:
    """Create an encrypted Ed25519 signing key and the matching trust file.

    Strict spine mode refuses an unsigned publication, so the installed app
    needs the same signing setup a real city host has: an encrypted PKCS#8 PEM,
    its password file, the city id, and (for the portal) the public key it
    trusts.  The key is fixture-owned and lives under the fixture root.
    """
    city_id = "fictional-city"
    password = secrets.token_urlsafe(24)
    key = Ed25519PrivateKey.generate()
    key_path = root / "publication-signing-key.pem"
    password_path = root / "publication-signing-key.pass"
    trust_path = root / "publication-trusted-keys.json"
    _atomic_write(
        key_path,
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(password.encode("ascii")),
        ),
    )
    _atomic_write(password_path, (password + "\n").encode("ascii"))
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    # The manifest key id is Core's rule: the first 16 hex characters of
    # SHA-256 over the raw public key (townlight_core.audit.checkpoint
    # _key_id_for_public_key).  A trust map keyed by anything else would
    # refuse the installed app's manifest as an untrusted key.
    raw_public = key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    key_id = hashlib.sha256(raw_public).hexdigest()[:16]
    _write_json(trust_path, {"keys": {key_id: public_pem}, "revoked": []})
    return key_path, password_path, trust_path, city_id


def _configure_portal_env(
    root: Path,
    portal_port: int,
    cert_path: Path,
    token_path: Path,
    token_sha_path: Path,
    resident_key_path: Path,
    database_url: str,
    ca_path: Path,
    portal_scheme: str = "http",
    require_signed_publications: bool = False,
) -> tuple[dict[str, str], dict[str, str] | None]:
    secret_key = secrets.token_urlsafe(64)
    signing_key_path, signing_password_path, trust_path, city_id = (
        _write_publication_signing_material(root)
    )
    origin = f"{portal_scheme}://127.0.0.1:{portal_port}"
    origins = f"{origin},{portal_scheme}://localhost:{portal_port}"
    debug = "0" if portal_scheme == "https" else "1"
    os.environ.update(
        {
            "DJANGO_SETTINGS_MODULE": "portal.settings",
            "TOWNLIGHT_SECRET_KEY": secret_key,
            "TOWNLIGHT_DEBUG": debug,
            "TOWNLIGHT_ALLOWED_HOSTS": "127.0.0.1,localhost",
            "TOWNLIGHT_CSRF_TRUSTED_ORIGINS": origins,
            "TOWNLIGHT_BASE_URL": origin,
            "TOWNLIGHT_DATABASE_URL": database_url,
            "TOWNLIGHT_MEDIA_ROOT": str(root / "media"),
            "TOWNLIGHT_STATIC_ROOT": str(root / "static"),
            "TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE": str(resident_key_path),
            "TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE": str(token_sha_path),
            "TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE": str(token_path),
            "TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN": origin,
            "TOWNLIGHT_SHARED_STAFF_HOST": "1",
            "SSL_CERT_FILE": str(ca_path),
            "NODE_EXTRA_CA_CERTS": str(ca_path),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    portal_trust_state: dict[str, str] | None = None
    if require_signed_publications:
        # Strict spine runs make the fixture portal trust exactly the key the
        # installed app signs with, so an unsigned publication is refused here
        # just as it is on a real city host.  These two variables are read only
        # by the portal process (this one); they are deliberately left out of
        # runtime_environment so the installed app keeps signing, not trusting.
        os.environ.update(
            {
                "TOWNLIGHT_PORTAL_CITY_ID": city_id,
                "TOWNLIGHT_PORTAL_TRUSTED_KEYS_FILE": str(trust_path),
            }
        )
        portal_trust_state = {
            "city_id": city_id,
            "trusted_keys": str(trust_path),
        }
    runtime_environment = {
        "TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN": origin,
        "TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE": str(token_path),
        "TOWNLIGHT_SHARED_STAFF_HOST": "1",
        "SSL_CERT_FILE": str(ca_path),
        "NODE_EXTRA_CA_CERTS": str(ca_path),
        "TOWNLIGHT_COMMUNITY_PORTAL_URL": origin,
        # Strict spine mode refuses an unsigned outbound publication, so the
        # installed app must be able to sign exactly as a real city host does.
        # Portal-side trust (TOWNLIGHT_PORTAL_CITY_ID and
        # TOWNLIGHT_PORTAL_TRUSTED_KEYS_FILE) is configured only on the portal
        # process, never through this environment: a non-strict run must keep
        # accepting the unsigned fallback of an older Core, while a strict run
        # enables it through --require-signed-publications.
        "TOWNLIGHT_PUBLICATION_SIGNING_KEY_FILE": str(signing_key_path),
        "TOWNLIGHT_PUBLICATION_SIGNING_KEY_PASSWORD_FILE": str(signing_password_path),
        "TOWNLIGHT_CITY_ID": city_id,
    }
    return runtime_environment, portal_trust_state


PUBLICATION_PATH_PREFIX = "/townlight/v1/publications/"


def _publication_response(body: bytes) -> dict[str, object]:
    """Return the small, secret-free part of a publisher receive response."""

    try:
        parsed = json.loads(body[:2048].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"body_bytes": len(body)}
    if not isinstance(parsed, dict):
        return {"body_bytes": len(body)}
    keep = ("status", "state", "sequence", "digest", "receipt_id", "detail")
    return {key: parsed[key] for key in keep if key in parsed}


class _PortalSpineRecorder:
    """Write the portal process's own publication-trust result to evidence.

    The portal process is the only place ``portal_trust`` is ever recorded
    (``portal/website/publication_trust.py``): it runs inside this fixture
    process, so ``townlight_runtime.spine_status`` here is the portal's own
    record.  The recorder snapshots that record after every publisher request
    and after any request once trust is no longer pending, and stores the
    response receipt so the harness can prove the accepted publication was
    signed and verified against the trusted key.
    """

    def __init__(self, application, evidence_path: Path) -> None:
        self.application = application
        self.evidence_path = evidence_path
        self.pid = os.getpid()
        self._lock = threading.Lock()
        self._publications: list[dict[str, object]] = []
        self._last_trust: dict[str, object] | None = None

    @staticmethod
    def _portal_trust() -> dict[str, object]:
        try:
            from townlight_runtime import spine_status
        except Exception as exc:  # noqa: BLE001 - report why, never assume
            return {
                "backend": "unavailable",
                "reason": (
                    "townlight_runtime.spine_status is not importable in the "
                    f"portal process ({type(exc).__name__})"
                ),
            }
        record = spine_status.status().get("portal_trust")
        return dict(record) if isinstance(record, dict) else {}

    def _write(self) -> None:
        _write_json(
            self.evidence_path,
            {
                "pid": self.pid,
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "portal_trust": self._last_trust,
                "publications": self._publications[-50:],
            },
        )

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "")
        path = environ.get("PATH_INFO", "")
        is_publication = method == "POST" and path.startswith(PUBLICATION_PATH_PREFIX)
        captured: dict[str, str] = {}

        def _capture(status, headers, exc_info=None):
            captured["status"] = status
            return start_response(status, headers, exc_info)

        iterable = self.application(environ, _capture)
        body = b""
        if is_publication:
            try:
                body = b"".join(iterable)
            finally:
                close = getattr(iterable, "close", None)
                if close is not None:
                    close()
            iterable = [body]
        trust = self._portal_trust()
        with self._lock:
            self._last_trust = trust
            if is_publication:
                self._publications.append(
                    {
                        "path": path,
                        "status": captured.get("status", ""),
                        "manifest_present": bool(
                            environ.get("HTTP_X_TOWNLIGHT_PUBLICATION_MANIFEST")
                        ),
                        "portal_trust": trust,
                        "response": _publication_response(body),
                    }
                )
            if is_publication or trust.get("backend") not in (None, "pending"):
                try:
                    self._write()
                except OSError:
                    pass
        return iterable


def main() -> int:
    parser = argparse.ArgumentParser(description="Townlight headless acceptance fixture")
    parser.add_argument("--root", required=True, help="absolute owned temporary root")
    parser.add_argument("--portal-root", required=True, help="actual repository portal directory")
    parser.add_argument("--portal-port", type=int, default=24680)
    parser.add_argument("--portal-scheme", choices=("http", "https"), default="http")
    parser.add_argument("--smtp-port", type=int, default=24681)
    parser.add_argument(
        "--require-signed-publications",
        action="store_true",
        help=(
            "configure the fixture portal to trust the installed app's "
            "publication signing key and refuse unsigned publications"
        ),
    )
    parser.add_argument(
        "--runtime-services",
        help=(
            "directory holding the townlight_runtime package; putting it on "
            "sys.path lets the portal process record its own portal_trust"
        ),
    )
    args = parser.parse_args()

    root = Path(args.root)
    if not root.is_absolute():
        parser.error("--root must be an absolute path")
    root = root.resolve()
    portal_root = Path(args.portal_root).resolve()
    if not portal_root.is_dir():
        parser.error("--portal-root must be an existing directory")
    database_url = os.environ.get("TOWNLIGHT_DATABASE_URL", "").strip()
    if not database_url:
        parser.error(
            "set TOWNLIGHT_DATABASE_URL to a PostgreSQL connection URL; "
            "the resident portal no longer supports SQLite"
        )
    root.mkdir(parents=True, exist_ok=True, mode=0o700)

    mail_dir = root / "mail"
    tls_dir = root / "tls"
    mail_dir.mkdir(parents=True, exist_ok=True)
    tls_dir.mkdir(parents=True, exist_ok=True)

    if args.portal_scheme == "https":
        cert_path, key_path, ca_path = _make_https_certificate(tls_dir)
    else:
        cert_path, key_path = _make_certificate(tls_dir)
        ca_path = cert_path
    token = secrets.token_urlsafe(SYNTHETIC_TOKEN_BYTES)
    token_path = root / "publisher.token"
    token_sha_path = root / "publisher-token.sha256"
    resident_key_path = root / "resident.key"
    _atomic_write(token_path, token.encode("ascii"))
    _atomic_write(
        token_sha_path,
        (hashlib.sha256(token.encode("ascii")).hexdigest() + "\n").encode("ascii"),
        0o644,
    )
    _atomic_write(resident_key_path, Fernet.generate_key())

    runtime_services: Path | None = None
    if args.runtime_services:
        candidate = Path(args.runtime_services).resolve()
        if not (candidate / "townlight_runtime" / "spine_status.py").is_file():
            parser.error(
                "--runtime-services must contain townlight_runtime/spine_status.py"
            )
        runtime_services = candidate
        sys.path.insert(0, str(runtime_services))

    runtime_environment, portal_trust_state = _configure_portal_env(
        root, args.portal_port, cert_path, token_path, token_sha_path,
        resident_key_path, database_url, ca_path, args.portal_scheme,
        require_signed_publications=args.require_signed_publications,
    )

    sys.path.insert(0, str(portal_root))
    from django.core.management import call_command
    import django

    django.setup()
    call_command("migrate", interactive=False, verbosity=0, run_syncdb=True)

    from portal.wsgi import application
    from waitress import create_server

    spine_evidence_path = root / "portal-spine.json"
    if args.require_signed_publications:
        application = _PortalSpineRecorder(application, spine_evidence_path)

    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.minimum_version = ssl.TLSVersion.TLSv1_2
    server_context.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))

    smtp_controller: Controller | None = None
    waitress_server = None
    stopping = threading.Event()

    def stop_owned() -> None:
        if stopping.is_set():
            return
        stopping.set()
        if smtp_controller is not None:
            try:
                smtp_controller.stop()
            except Exception:
                pass
        if waitress_server is not None:
            try:
                waitress_server.close()
            except Exception:
                pass

    def handle_term(signum, frame) -> None:
        stop_owned()
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, handle_term)

    try:
        smtp_controller = Controller(
            CaptureHandler(mail_dir),
            hostname=HOST,
            port=args.smtp_port,
            tls_context=server_context,
            require_starttls=True,
            auth_required=False,
        )
        smtp_controller.start()

        if args.portal_scheme == "https":
            waitress_server = make_server(
                HOST,
                args.portal_port,
                application,
                server_class=_TLSWSGIServer,
                handler_class=_QuietWSGIRequestHandler,
            )
            waitress_server.socket = server_context.wrap_socket(
                waitress_server.socket, server_side=True
            )
        else:
            waitress_server = create_server(
                application, host=HOST, port=args.portal_port, threads=8
            )
        state_path = root / "fixture-state.json"
        state: dict[str, object] = {
            "pid": os.getpid(),
            "root": str(root),
            "ports": {"portal": args.portal_port, "smtp": args.smtp_port},
            "portal_scheme": args.portal_scheme,
            "portal_url": f"{args.portal_scheme}://127.0.0.1:{args.portal_port}",
            "paths": {
                "fixture_state": str(state_path),
                "cert": str(cert_path),
                "tls_key": str(key_path),
                "ca_cert": str(ca_path),
                "mail": str(mail_dir),
                "portal_database_url": _redact_url(database_url),
                "publisher_token": str(token_path),
                "publisher_token_sha256": str(token_sha_path),
                "resident_key": str(resident_key_path),
                "publication_signing_key": str(root / "publication-signing-key.pem"),
                "publication_signing_password": str(root / "publication-signing-key.pass"),
                "publication_trusted_keys": str(root / "publication-trusted-keys.json"),
            },
            "runtime_environment": runtime_environment,
            "acceptance": False,
            "note": "Fixture only; actual candidate workflows are required for acceptance.",
        }
        if args.require_signed_publications and portal_trust_state is not None:
            # The portal process records its own trust decision here; the
            # harness reads it as the strict-spine portal_trust result.
            state["paths"]["portal_spine"] = str(spine_evidence_path)
            state["publication_trust"] = dict(portal_trust_state)
        _write_json(state_path, state)
        waitress_server.run()
    except KeyboardInterrupt:
        pass
    finally:
        stop_owned()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
