# SPDX-License-Identifier: Apache-2.0
"""Receive only the dataset a city already approved for public delivery."""
import hashlib
import hmac
import json
import os
import re
import stat
import tempfile
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.db import OperationalError, transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import ArticlePublication, DatasetPublication, Meeting, PublicationCursor
from .publication_trust import (
    MANIFEST_HEADER,
    SEQUENCE_CONFLICT,
    PublicationSequenceError,
    PublicationTrustError,
    load_trust_settings,
    parse_manifest,
    stream_name,
    verify_publication,
    warn_if_unconfigured,
)
from .townlight import max_release, release_root
from .webvtt import MAX_BYTES as MAX_CAPTIONS
from .webvtt import CaptionsError, read_captions

SHA256 = re.compile(r"[0-9a-f]{64}")
CORRELATION_HEADER = "X-Townlight-Correlation-Id"
TOKEN = re.compile(r"[A-Za-z0-9_-]{43,128}")
MAX_PACKET = 64 * 1024**2
MAX_DATASET = 16 * 1024**2
MAX_ARTICLE = 32 * 1024**2
MAX_MANIFEST = 1024**2
CHUNK = 1024**2


class CaptionsMismatchError(Exception):
    """The captions or the described copy belong to a recording that this website does not show now."""


def service_allowed(request):
    """Read the configured digest on each request so revocation takes effect without a restart."""
    value = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if not request.headers.get("Authorization", "").startswith("Bearer ") or not TOKEN.fullmatch(value):
        return False
    path = Path(os.environ.get("TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE", ""))
    if not path.is_absolute():
        return False
    try:
        with path.open(encoding="ascii") as stream:
            digest = stream.read(100).strip()
    except (OSError, UnicodeError):
        return False
    return bool(SHA256.fullmatch(digest)) and hmac.compare_digest(digest, hashlib.sha256(value.encode()).hexdigest())


def revision_state(cursor, sequence, digest):
    if cursor and sequence <= cursor.sequence:
        return "unchanged" if sequence == cursor.sequence and digest == cursor.digest else "conflict"
    return None


def refused_sequence(meeting_id, kind, state="conflict", detail=SEQUENCE_CONFLICT):
    """Refuse a number, and say which number, item and job this stream has now.

    The host needs this to know if an item with a lost reply arrived.  Two items
    can have the same bytes, so the host also needs the id of the job that sent
    it.  Only a caller that passed the credential, and the signature when one is
    required, gets here.
    """
    cursor = publication_cursor(meeting_id, kind)
    job = PublicationCursor.objects.filter(
        meeting_id=meeting_id, kind=kind, sequence=cursor.sequence, digest=cursor.digest).first() if cursor else None
    return JsonResponse({
        "status": state, "detail": detail,
        "current_sequence": cursor.sequence if cursor else 0,
        "current_digest": cursor.digest if cursor else "",
        "current_correlation_id": job.correlation_id if job else "",
    }, status=409)


def refused_trust(exc, meeting_id, kind):
    if isinstance(exc, PublicationSequenceError):
        return refused_sequence(meeting_id, kind, exc.state, str(exc))
    return JsonResponse({"detail": str(exc)}, status=exc.status)


# These belong to one exact recording, and go when it goes.
ATTACHED = {"captions": "captions_path", "described": "described_path"}
LANGUAGE = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}")


def attached_is_gone(meeting_id, kind):
    """Say if this meeting shows no such item; it may have gone with its recording."""
    return not Meeting.objects.filter(
        vendor="townlight", tenant="publisher", external_id=str(meeting_id)).exclude(**{ATTACHED[kind]: ""}).exists()


def publication_receipt(cursor, correlation_id, state):
    """Store the correlation id and receipt id, then return the receipt.

    ``cursor`` already holds the answered revision.  A newly accepted revision
    gets its own receipt id and correlation id; an exact retry repeats the
    receipt already stored for that revision.
    """
    changed = []
    if correlation_id and not cursor.correlation_id:
        cursor.correlation_id = correlation_id
        changed.append("correlation_id")
    if cursor.receipt_id is None:
        cursor.receipt_id = uuid.uuid4()
        changed.append("receipt_id")
    if changed:
        cursor.save(update_fields=tuple(changed))
    return {
        "receipt_id": str(cursor.receipt_id),
        "correlation_id": cursor.correlation_id,
        "meeting_id": str(cursor.meeting_id),
        "kind": cursor.kind,
        "sequence": cursor.sequence,
        "digest": cursor.digest,
        "state": state,
        # Old hosts read "status"; keep it until none remain in service.
        "status": "applied" if state == "accepted" else state,
    }


def record_receipt(meeting_id, kind, sequence, digest, correlation_id, status):
    """Return the answer for an accepted or unchanged revision of any kind."""
    cursor, _ = PublicationCursor.objects.get_or_create(
        meeting_id=meeting_id, kind=kind, defaults={"sequence": 0, "digest": ""},
    )
    if status != "unchanged":
        cursor.receipt_id = uuid.uuid4()
        cursor.correlation_id = correlation_id
        cursor.sequence = sequence
        cursor.digest = digest
        cursor.save(update_fields=("sequence", "digest", "receipt_id", "correlation_id"))
    return publication_receipt(
        cursor, correlation_id, "accepted" if status == "applied" else "unchanged",
    )


def verify_repeat_header(signed, trust, meeting_id, kind, cursor, digest):
    """Verify a signed manifest for an exact replay before answering "unchanged".

    No bundle is read on this path, so file contents are not re-hashed; the
    bundle digest already matches the accepted cursor. Everything that does not
    need the bundle is still checked: the key is trusted and not revoked, the
    signature matches its payload, and the city, stream and sequence match.
    Passing the manifest's own file list keeps the normal path's exact-listing
    check out of this replay check, which has no staged bundle to compare.
    """
    verify_publication(
        signed, trust,
        expected_stream=stream_name(meeting_id, kind),
        cursor=cursor,
        digest=digest,
        base_path=None,
        required_paths={entry.path for entry in signed.files},
    )


def publication_cursor(meeting_id, kind):
    """Return the row that holds this stream's last accepted sequence, if any."""
    if kind == "dataset":
        return DatasetPublication.objects.filter(id=meeting_id).first()
    if kind == "article":
        return ArticlePublication.objects.filter(id=meeting_id).first()
    return PublicationCursor.objects.filter(meeting_id=meeting_id, kind=kind).first()


def stage_bundle(bundle_path, directory, meeting_id, kind, *, keep_manifest=False):
    if kind == "packet":
        file_name, size_limit = "packet.pdf", MAX_PACKET
    elif kind == "dataset":
        file_name, size_limit = "release.bin", MAX_DATASET
    elif kind == "article":
        file_name, size_limit = "release.bin", MAX_ARTICLE
    elif kind == "captions":
        file_name, size_limit = "captions.vtt", MAX_CAPTIONS
    else:
        file_name, size_limit = "release.bin", max_release()
    with zipfile.ZipFile(bundle_path) as bundle:
        entries = bundle.infolist()
        names = {entry.filename for entry in entries}
        if len(entries) != len(names) or "manifest.json" not in names or any(
            entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16) for entry in entries
        ):
            raise ValueError("Invalid bundle members")
        if bundle.getinfo("manifest.json").file_size > MAX_MANIFEST:
            raise ValueError("Manifest too large")
        manifest_bytes = bundle.read("manifest.json")
        data = json.loads(manifest_bytes)
        if keep_manifest:
            (directory / "manifest.json").write_bytes(manifest_bytes)
        if (not isinstance(data, dict) or data.get("version") != 2 or data.get("kind") != kind
                or data.get("meeting_id") != str(meeting_id)):
            raise ValueError("Publication identity mismatch")
        base_keys = {"version", "kind", "action", "meeting_id"}
        if data.get("action") == "withdraw":
            if set(data) != base_keys or names != {"manifest.json"}:
                raise ValueError("Invalid withdrawal")
            return data, None
        if kind in ("dataset", "article"):
            fields = {"title", "artifact_sha256", "artifact_size"}
        elif kind == "captions":
            # Older hosts do not say the language.
            fields = {"release_sha256", "artifact_sha256", "artifact_size"} | ({"language"} & set(data))
        elif kind == "described":
            fields = {"release_sha256", "artifact_sha256", "artifact_size", "media_type"}
        else:
            fields = {"title", "scheduled_start", "artifact_sha256", "artifact_size"}
            fields |= {"agenda", "index"} if kind == "packet" else {"media_type"}
        if data.get("action") != "publish" or set(data) != base_keys | fields or names != {"manifest.json", file_name}:
            raise ValueError("Invalid publication fields")
        if kind in ATTACHED:
            if not isinstance(data["release_sha256"], str) or not SHA256.fullmatch(data["release_sha256"]):
                raise ValueError("Invalid recording identity")
            language = data.get("language", "en")
            if not isinstance(language, str) or len(language) > 16 or not LANGUAGE.fullmatch(language):
                raise ValueError("Invalid captions language")
        else:
            title_limit = 512 if kind == "article" else 400
            if not isinstance(data["title"], str) or not data["title"].strip() or len(data["title"]) > title_limit:
                raise ValueError("Invalid title")
        if kind in ("packet", "recording"):
            if not isinstance(data["scheduled_start"], str) or len(data["scheduled_start"]) > 50:
                raise ValueError("Invalid meeting time")
            data["scheduled_start"] = datetime.fromisoformat(data["scheduled_start"])
            if not timezone.is_aware(data["scheduled_start"]):
                raise ValueError("Meeting time requires a time zone")
        if kind == "packet":
            if not isinstance(data["agenda"], str) or len(data["agenda"]) > 250000:
                raise ValueError("Invalid agenda")
            index = data["index"]
            if not isinstance(index, list) or len(index) > 200 or any(
                not isinstance(row, list) or len(row) != 2 or not isinstance(row[0], str)
                or not 0 < len(row[0]) <= 400 or type(row[1]) is not int or not 0 < row[1] <= 10000
                for row in index
            ):
                raise ValueError("Invalid packet index")
        if kind == "recording" and data["media_type"] not in ("video/mp4", "application/octet-stream"):
            raise ValueError("Invalid recording type")
        if kind == "described" and data["media_type"] != "video/mp4":
            raise ValueError("Invalid recording type")
        sha = data["artifact_sha256"]
        size = data["artifact_size"]
        if (not isinstance(sha, str) or not SHA256.fullmatch(sha) or type(size) is not int
                or not 0 < size <= size_limit or bundle.getinfo(file_name).file_size != size):
            raise ValueError("Invalid artifact metadata")
        stage_path = directory / file_name
        digest = hashlib.sha256()
        received = 0
        with bundle.open(file_name) as src, stage_path.open("wb") as dst:
            while chunk := src.read(CHUNK):
                if received == 0:
                    if kind == "packet" and not chunk.startswith(b"%PDF-"):
                        raise ValueError("Invalid PDF")
                    if kind in ("recording", "described") and data["media_type"] == "video/mp4" and chunk[4:8] != b"ftyp":
                        raise ValueError("Invalid video")
                received += len(chunk)
                if received > size:
                    raise ValueError("Artifact size changed")
                digest.update(chunk)
                dst.write(chunk)
            dst.flush()
            os.fsync(dst.fileno())
        if received != size or digest.hexdigest() != sha:
            raise ValueError("Artifact digest mismatch")
        if kind == "captions":
            read_captions(stage_path.read_bytes())
        return data, stage_path


def store_artifact(staged, destination, sha):
    if destination.is_file():
        with destination.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == sha:
                return
    os.replace(staged, destination)


@transaction.atomic
def project_revision(meeting_id, kind, sequence, digest, data, staged_artifact):
    display_timezone = os.environ.get("TOWNLIGHT_DISPLAY_TIMEZONE", "UTC")
    ZoneInfo(display_timezone)
    item, _ = Meeting.objects.select_for_update().get_or_create(
        vendor="townlight", tenant="publisher", external_id=str(meeting_id),
        defaults={"scheduled_start": timezone.now(), "display_timezone": display_timezone,
                  "published": False, "source_body": "{}"},
    )
    cursor, _ = PublicationCursor.objects.select_for_update().get_or_create(
        meeting_id=meeting_id, kind=kind, defaults={"sequence": 0, "digest": ""},
    )
    known = revision_state(cursor, sequence, digest)
    if (known == "unchanged" and kind in ATTACHED and data["action"] == "publish"
            and Path(getattr(item, ATTACHED[kind])).stem != data["artifact_sha256"]):
        # This item went with its recording.  "Unchanged" would say that
        # residents can see it; it needs a new number to come back.
        return "conflict"
    if known:
        return known
    if kind == "captions":
        project_captions(item, data, staged_artifact)
    elif kind == "described":
        project_described(item, data, staged_artifact)
    else:
        project_document(item, kind, data, staged_artifact)
    item.save()
    cursor.sequence = sequence
    cursor.digest = digest
    cursor.save(update_fields=("sequence", "digest"))
    return "applied"


def project_captions(item, data, staged_artifact):
    """Change only the captions; the recording, packet and title stay as they are."""
    if data["action"] == "withdraw":
        drop_captions(item)
        return
    if not item.published or not item.has_video or data["release_sha256"] != item.revision:
        raise CaptionsMismatchError
    name = data["artifact_sha256"] + ".vtt"
    store_artifact(staged_artifact, release_root() / name, data["artifact_sha256"])
    item.captions_path = name
    item.captions_release_sha256 = data["release_sha256"]
    item.captions_language = data.get("language", "")


def drop_captions(item):
    item.captions_path = item.captions_release_sha256 = item.captions_language = ""


def project_described(item, data, staged_artifact):
    """Change only the copy with audio description."""
    if data["action"] == "withdraw":
        item.described_path = item.described_release_sha256 = ""
        return
    if (not item.published or not item.has_video or data["release_sha256"] != item.revision
            or data["artifact_sha256"] == item.revision):
        raise CaptionsMismatchError
    name = data["artifact_sha256"] + ".bin"
    store_artifact(staged_artifact, release_root() / name, data["artifact_sha256"])
    item.described_path = name
    item.described_release_sha256 = data["release_sha256"]


def project_document(item, kind, data, staged_artifact):
    public = json.loads(item.source_body)
    if data["action"] == "publish":
        sha = data["artifact_sha256"]
        name = sha + (".pdf" if kind == "packet" else ".bin")
        store_artifact(staged_artifact, release_root() / name, sha)
        if kind == "packet":
            item.packet_path = name
            item.agenda = [{"title": data["agenda"]}]
            public["agenda"] = data["agenda"]
            public["packet_index"] = data["index"]
            public["packet_sha256"] = sha
        else:
            item.release_path = name
            item.release_media_type = data["media_type"]
            item.revision = sha
            public["release"] = {"sha256": sha}
        if kind == "packet" or not item.packet_path:
            item.title = data["title"]
            item.scheduled_start = data["scheduled_start"]
    elif kind == "packet":
        item.packet_path = ""
        item.agenda = []
        public.pop("agenda", None)
        public.pop("packet_index", None)
        public.pop("packet_sha256", None)
    else:
        item.release_path = item.release_media_type = item.revision = ""
        public.pop("release", None)
    if item.captions_release_sha256 != item.revision:
        # A new or withdrawn recording takes its captions away. They do not come
        # back with the recording; a person sends them again.
        drop_captions(item)
    if item.described_release_sha256 != item.revision:
        item.described_path = item.described_release_sha256 = ""
    item.published = bool(item.packet_path or item.release_path)
    item.source_body = json.dumps(public, sort_keys=True, ensure_ascii=False)
    item.source_digest = hashlib.sha256(item.source_body.encode()).hexdigest()


@csrf_exempt
@require_POST
def receive(request, meeting_id, kind, sequence):
    if not request.is_secure() and request.META.get("REMOTE_ADDR") not in ("127.0.0.1", "::1"):
        return JsonResponse({"detail": "HTTPS required"}, status=403)
    if not service_allowed(request):
        return JsonResponse({"detail": "Publisher authorization required"}, status=401)
    try:
        trust = load_trust_settings()
    except PublicationTrustError as exc:
        return JsonResponse({"detail": str(exc)}, status=exc.status)
    if trust is None:
        warn_if_unconfigured()
    digest = request.headers.get("X-Townlight-SHA256", "")
    if (kind not in ("packet", "recording", "described", "captions", "dataset", "article")
            or not 0 < sequence < 2**63 or not SHA256.fullmatch(digest)):
        return JsonResponse({"detail": "Invalid publication identity"}, status=400)
    correlation_id = request.headers.get(CORRELATION_HEADER, "")[:200]
    signed = None
    if trust is not None:
        try:
            signed = parse_manifest(request.headers.get(MANIFEST_HEADER))
        except PublicationTrustError as exc:
            return JsonResponse({"detail": str(exc)}, status=exc.status)
    if kind not in ("dataset", "article"):
        cursor = PublicationCursor.objects.filter(meeting_id=meeting_id, kind=kind).first()
        known = revision_state(cursor, sequence, digest)
        if known == "unchanged" and kind in ATTACHED and attached_is_gone(meeting_id, kind):
            known = None  # Read the bundle: a repeated withdrawal is fine, a repeated file is not.
        if known:
            if trust is not None:
                try:
                    verify_repeat_header(signed, trust, meeting_id, kind, cursor, digest)
                except PublicationTrustError as exc:
                    return refused_trust(exc, meeting_id, kind)
            if known == "conflict":
                return refused_sequence(meeting_id, kind)
            return JsonResponse(publication_receipt(cursor, correlation_id, "unchanged"))
    limit = (
        MAX_PACKET if kind == "packet" else
        MAX_DATASET if kind == "dataset" else
        MAX_ARTICLE if kind == "article" else
        MAX_CAPTIONS if kind == "captions" else
        max_release()
    ) + 2 * MAX_MANIFEST
    length_text = request.headers.get("Content-Length", "")
    if not length_text.isascii() or not length_text.isdecimal() or len(length_text) > 12:
        return JsonResponse({"detail": "Content-Length required"}, status=411)
    length = int(length_text)
    if not 0 < length <= limit:
        return JsonResponse({"detail": "Bundle too large"}, status=413)
    try:
        with tempfile.TemporaryDirectory(prefix=".incoming-", dir=release_root()) as temporary:
            directory = Path(temporary)
            path = directory / "bundle.zip"
            checksum = hashlib.sha256()
            received = 0
            with path.open("wb") as dst:
                while chunk := request.read(min(CHUNK, length - received)):
                    received += len(chunk)
                    checksum.update(chunk)
                    dst.write(chunk)
            if received != length or not hmac.compare_digest(digest, checksum.hexdigest()):
                raise ValueError("Bundle digest mismatch")
            data, artifact = stage_bundle(path, directory, meeting_id, kind, keep_manifest=trust is not None)
            if trust is not None:
                required = {"manifest.json"} | (set() if artifact is None else {artifact.name})
                try:
                    verify_publication(
                        signed, trust,
                        expected_stream=stream_name(meeting_id, kind),
                        cursor=publication_cursor(meeting_id, kind),
                        digest=digest,
                        base_path=directory,
                        required_paths=required,
                    )
                except PublicationTrustError as exc:
                    return refused_trust(exc, meeting_id, kind)
            # The item and the id of its job are stored together or not at all.
            with transaction.atomic():
                if kind == "dataset":
                    from .datasets import project_dataset
                    status = project_dataset(meeting_id, sequence, digest, data, artifact)
                elif kind == "article":
                    from .communications_projection import project_article
                    status = project_article(meeting_id, sequence, digest, data, artifact)
                else:
                    status = project_revision(meeting_id, kind, sequence, digest, data, artifact)
                if status not in ("conflict", "nothing_to_withdraw"):
                    receipt = record_receipt(meeting_id, kind, sequence, digest, correlation_id, status)
    except CaptionsError as exc:
        return JsonResponse({"detail": f"Captions refused. {exc}"}, status=400)
    except CaptionsMismatchError:
        return JsonResponse(
            {"status": "recording_mismatch",
             "detail": "This item does not belong to the recording that is on the website"}, status=409)
    except (ValueError, UnicodeError, zipfile.BadZipFile, RuntimeError):
        return JsonResponse({"detail": "Invalid publication bundle"}, status=400)
    except (OSError, OperationalError):
        return JsonResponse({"detail": "Publication storage unavailable"}, status=503)
    if status == "conflict":
        return refused_sequence(meeting_id, kind)
    if status == "nothing_to_withdraw":
        return JsonResponse(
            {"status": status, "detail": "This website never had the item, so there is nothing to withdraw"},
            status=409)
    return JsonResponse(receipt)
