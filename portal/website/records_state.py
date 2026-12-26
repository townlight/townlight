# SPDX-License-Identifier: Apache-2.0
"""The city's computer says: requests are open or closed, who helps, which links are replaced."""
import hashlib
import hmac
import json

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import records_store
from .resident_inbox import _private_denied

FIELDS = {"open", "contact", "closed_links", "sha256"}
MAX_REQUEST_BYTES = 128 * 1024
MAX_CLOSED_LINKS = 1000
MAX_CONTACT = 500


class StateRejected(Exception):
    """The city's computer sent a state that this server cannot use."""


class StateDigestConflict(StateRejected):
    """The digest does not match the state."""


def digest_of(is_on, contact, closed_links):
    """SHA-256 of the canonical JSON, as for the 311 catalogue."""
    body = json.dumps(
        {"open": is_on, "contact": contact, "closed_links": closed_links},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _is_hash(value):
    return (isinstance(value, str) and len(value) == 64
            and records_store.SHA256.fullmatch(value) is not None)


def _validate(raw):
    if len(raw) > MAX_REQUEST_BYTES:
        raise StateRejected("Records state too large")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise StateRejected("Invalid JSON request") from exc
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise StateRejected("Invalid records state fields")
    is_on, contact, closed = data["open"], data["contact"], data["closed_links"]
    if not isinstance(is_on, bool):
        raise StateRejected("Invalid open field")
    if not isinstance(contact, str) or len(contact) > MAX_CONTACT or "\x00" in contact:
        raise StateRejected("Invalid contact")
    if (not isinstance(closed, list) or len(closed) > MAX_CLOSED_LINKS
            or not all(_is_hash(value) for value in closed)):
        raise StateRejected("Invalid closed links")
    if not _is_hash(data["sha256"]):
        raise StateRejected("Invalid digest")
    try:
        actual = digest_of(is_on, contact, closed)
    except UnicodeError as exc:
        raise StateRejected("Invalid contact") from exc
    if not hmac.compare_digest(actual, data["sha256"]):
        raise StateDigestConflict("Records state digest mismatch")
    return is_on, contact, closed, actual


@csrf_exempt
@require_POST
def receive_state(request):
    denied = _private_denied(request)
    if denied is not None:
        return denied
    try:
        records_store.save_state(*_validate(request.body), timezone.now())
    except StateDigestConflict as exc:
        return JsonResponse({"detail": str(exc)}, status=409)
    except StateRejected as exc:
        return JsonResponse({"detail": str(exc)}, status=422)
    except Exception:  # noqa: BLE001 - generic 503 must hide storage internals
        return JsonResponse({"detail": "Records state unavailable"}, status=503)
    return JsonResponse({"accepted": True})
