# SPDX-License-Identifier: Apache-2.0
"""Records requests from the public website: what this server keeps, and until when.

Every command, result and file part belongs to one private link, not to one
browser: the owner of a row is the SHA-256 of the link's token. So a result can
be read only with the token that it was asked with.

The age of each row is checked when it is read. ``clean`` only removes what
nobody can read any more.
"""
import base64
import binascii
import hashlib
import hmac
import math
import re
import tempfile
import uuid
from datetime import date, timedelta

from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import BigIntegerField, Exists, F, Func, OuterRef, Q, Sum, Window
from django.db.models.functions import RowNumber
from django.utils import timezone

from . import local_time
from .models import RecordsFileJob, RecordsIntakeState, RecordsLink, ResidentCommand
from .resident_inbox import (
    MAX_RESULT_BYTES,
    ResidentInboxRejected,
    ResidentInboxUnavailable,
    _canonical,
    _decrypt,
    _fernet,
)

CREATE = "records_create"
READ = "records_read"
REPLY = "records_reply"
PART = "records_file_part"
OPERATIONS = (CREATE, READ, REPLY, PART)

MAX_COMMAND_BYTES = 96 * 1024
MAX_WAITING = 2000  # for each of: new requests, reads, answers
MAX_UNKNOWN_READS = 50
MAX_REPLIES_FOR_ONE_LINK = 10  # waiting
MAX_REPLIES_IN_ONE_HOUR = 20
MAX_REPLIES = 200  # the city's computer takes no more for one request
# Copies of picked-up requests, for repair. The oldest go first above these. In
# two hours the city's computer can pick up at most 14,400 requests, so the copy
# of a request that somebody has just sent is never among them.
MAX_COPIES = 20_000
MAX_COPY_BYTES = 2 * 1024**3
MAX_JOBS = 20  # files on this server, on their way or ready: at most 2 GB
PART_BYTES = 4 * 1024**2
MAX_PARTS = 25
MAX_FILE_BYTES = PART_BYTES * MAX_PARTS
MAX_FILES = 50
MAX_MESSAGES = 1000

INTAKE_CONTACT = timedelta(days=14)
AWAY_AFTER = timedelta(minutes=10)
KEEP_REQUEST = timedelta(days=30)
KEEP_WAITING_TOKEN = timedelta(hours=24)
# 311, Parks and the news by email. The city's computer holds the records; these are copies.
KEEP_OTHER = timedelta(days=30)
KEEP_OTHER_LOOK = timedelta(hours=24)  # a page that shows personal data, and saves nothing
OTHER_LOOKS = ("read_request", "download_attachment", "parks_read_household",
               "parks_availability", "parks_read_checkout")
KEEP_RESULT = timedelta(minutes=15)
KEEP_ANSWER_TIME = timedelta(hours=1)  # only when it came, to count the answers
KEEP_STATUS = timedelta(days=14)
KEEP_STATUS_AFTER_CLOSE = timedelta(days=90)
KEEP_REFUSED_ANSWER = timedelta(days=14)
# Longer than the 30 days that a request can be offered again (requeue).
KEEP_CLOSED_LINK = timedelta(days=60)
ASK_AGAIN = timedelta(seconds=45)
CLEAN_ROWS = 100
SHRINK_ROWS = 1000
SHRINK_EVERY = 300  # seconds

STATUSES = ("received", "question", "searching", "checking", "finished", "ready")
FAILURES = ("not-found", "closed", "gone", "invalid")
UNAVAILABLE = "unavailable"

TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
SHA256 = re.compile(r"[0-9a-f]{64}")
_ASK_LOCK = 0x7265636F  # one number for all transactions that count reads or answers


class RecordsRefused(Exception):
    """This command was not saved."""


class FirstOneUnreadable(Exception):
    """Not saved now, but the same form was saved before: no sure refusal."""


class IntakeClosed(RecordsRefused):
    """The city takes no new requests on this website now."""


class TooBusy(RecordsRefused):
    """Too many commands wait for the city's computer."""


class TooManyHere(RecordsRefused):
    """This browser or this link sent too many."""


class TooManyThisHour(TooManyHere):
    """This link sent too many answers in one hour."""


class TakesNoMessages(RecordsRefused):
    """The request takes no more messages."""


class CityAway(RecordsRefused):
    """The city's computer has not been in contact lately."""


class OtherFileFirst(RecordsRefused):
    """Another file is being prepared for this link."""


class FileGone(Exception):
    """The file is past its time, taken back, or not on this server any more."""


class FileBroken(Exception):
    """The bytes are not the bytes that the city released."""


class FileNotReady(Exception):
    """Some parts have not arrived."""


# Small facts

def valid_token(value):
    return isinstance(value, str) and len(value) == 43 and TOKEN.fullmatch(value) is not None


def token_hash(token):
    if not valid_token(token):
        raise ResidentInboxRejected("Invalid private link")
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def intake():
    return RecordsIntakeState.objects.filter(pk=1).first()


def is_open(state, now=None):
    return bool(state and state.open
                and (now or timezone.now()) - state.updated_at < INTAKE_CONTACT)


def away_since(state, now=None):
    """The last contact with the city's computer, when that is not recent."""
    if state is None or (now or timezone.now()) - state.updated_at < AWAY_AFTER:
        return None
    return state.updated_at


def _rows(owner, *operations):
    return ResidentCommand.objects.filter(
        owner_session_digest64=owner, operation__in=operations)


# A claimed row without a lease id could not be decrypted; it is held, not waiting.
_WAITS = Q(state="queued") | Q(state="claimed", lease_id__isnull=False)
_DONE = Q(state__in=("completed", "failed"))


def _leased(now):
    """The city's computer has this row now, and will acknowledge it."""
    return Q(state="claimed", lease_id__isnull=False, lease_until__gt=now)


def _pending_create(owner):
    return _rows(owner, CREATE).filter(state__in=("queued", "claimed")).exists()


def _link(owner, now):
    """The saved status row of a link that this server knows, or None."""
    row = RecordsLink.objects.filter(token_sha256=owner, closed=False).first()
    if row is not None and (row.expires_at > now or _pending_create(owner)):
        return row
    return None


def _lock():
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_ASK_LOCK])


def _put(owner, operation, payload, command_id):
    body = _canonical(payload, MAX_COMMAND_BYTES)
    return ResidentCommand(
        id=command_id,
        owner_session_digest64=owner,
        operation=operation,
        encrypted_payload=_fernet().encrypt(body).decode("ascii"),
        payload_sha256=hashlib.sha256(body).hexdigest(),
        state="queued",
    )


def _seal(value):
    return _fernet().encrypt(_canonical(value, MAX_COMMAND_BYTES)).decode("ascii")


# Sending

def create_request(form, *, text, name, contact, new_token, remember):
    """Save one request and its link, or raise and save nothing.

    ``form`` is a hash of this form in this browser with this text, so the same
    form sent twice finds the first request and gets the same link. The command
    has its own random id: the city's computer remembers ids for longer than
    this server keeps the request. ``remember`` puts the token into the browser's
    session inside the same transaction.
    """
    cipher = _fernet()
    with transaction.atomic():
        # The lock makes the count below exact.
        state = RecordsIntakeState.objects.select_for_update().filter(pk=1).first()
        now = timezone.now()
        link = RecordsLink.objects.filter(form_sha256=form, closed=False).first()
        unreadable = False
        if link is not None:
            earlier = _rows(link.token_sha256, CREATE).first()
            try:
                if earlier is not None:
                    return remember(_decrypt(cipher, earlier.encrypted_payload)["token"], False)
            except ResidentInboxUnavailable:
                # The city has a new key file. Nobody can read the first one.
                unreadable = True
        if not is_open(state, now):
            raise FirstOneUnreadable if unreadable else IntakeClosed
        if ResidentCommand.objects.filter(_WAITS, operation=CREATE).count() >= MAX_WAITING:
            raise FirstOneUnreadable if unreadable else TooBusy
        token = new_token()
        owner = token_hash(token)
        RecordsLink.objects.filter(form_sha256=form).update(form_sha256=None)
        _put(owner, CREATE, {
            "text": text, "name": name, "contact": contact,
            "received_at": now.isoformat(), "token": token,
        }, uuid.uuid4()).save(force_insert=True)
        RecordsLink.objects.create(
            token_sha256=owner, form_sha256=form, as_of=now, received_at=now, expires_at=now + KEEP_STATUS)
        return remember(token, True)


def request_was_saved(form):
    return RecordsLink.objects.filter(form_sha256=form).exists()


def last_question(page):
    """What the person answers now: it changes with each message of the town."""
    if page["state"] != "fresh":
        return ["not shown", page["as_of"].isoformat() if page["as_of"] else ""]
    times = [item["at"] for item in page["messages"] if item["from"] == "town"]
    return [len(times), times[-1] if times else ""]


def send_answer(token, text, command_id):
    """Queue one answer from the requester. The same form twice is one answer."""
    owner = token_hash(token)
    if _rows(owner, REPLY).filter(pk=command_id).exists():
        return
    # Before the lock: this can read a long list of messages.
    page = look(token)
    sent = sum(item["from"] == "you" for item in page["messages"])
    with transaction.atomic():
        _lock()
        now = timezone.now()
        mine = _rows(owner, REPLY)
        if mine.filter(pk=command_id).exists():
            return
        waiting = mine.filter(_WAITS).count()
        if not page["can_reply"] or sent + waiting >= MAX_REPLIES:
            raise TakesNoMessages
        if waiting >= MAX_REPLIES_FOR_ONE_LINK:
            raise TooManyHere
        if mine.filter(created_at__gt=now - timedelta(hours=1)).count() >= MAX_REPLIES_IN_ONE_HOUR:
            raise TooManyThisHour
        if ResidentCommand.objects.filter(_WAITS, operation=REPLY).count() >= MAX_WAITING:
            raise TooBusy
        _put(owner, REPLY, {"token": token, "text": text}, command_id).save(force_insert=True)


# Reading

def _known_link(now):
    return Exists(RecordsLink.objects.filter(
        token_sha256=OuterRef("owner_session_digest64"), closed=False, expires_at__gt=now))


def ask(token):
    """Queue one read for this link, unless one waits or the last one is new.

    A link that this server does not know is asked too: after a restore of this
    server, or for a new link, only the city's computer knows it. Those reads
    have their own small limit, so made-up links cannot fill the line.

    Returns "asked" when a read waits, "full" when the line has no room, and ""
    when there is nothing to ask now.
    """
    owner = token_hash(token)
    with transaction.atomic():
        _lock()
        now = timezone.now()
        if intake() is None or _pending_create(owner) or _create_failure(owner):
            return ""
        reads = _rows(owner, READ)
        if reads.filter(_WAITS, created_at__gt=now - KEEP_WAITING_TOKEN).exists():
            return "asked"
        # Only the time of a full answer: it can be large, and others wait for this lock.
        newest = _results(owner, now).defer("encrypted_result").first()
        if newest is not None and (now - newest.updated_at < ASK_AGAIN or (
                newest.state == "failed" and _failure_code(newest) == "not-found")):
            return ""
        waiting = ResidentCommand.objects.filter(
            _WAITS, operation=READ, created_at__gt=now - KEEP_WAITING_TOKEN)
        if _link(owner, now) is None:
            if waiting.exclude(_known_link(now)).count() >= MAX_UNKNOWN_READS:
                return "full"
        elif waiting.filter(_known_link(now)).count() >= MAX_WAITING:
            return "full"
        _put(owner, READ, {"token": token}, uuid.uuid4()).save(force_insert=True)
        return "asked"


def _results(owner, now):
    return _rows(owner, READ, REPLY).filter(
        _DONE, updated_at__gt=now - KEEP_RESULT,
    ).exclude(encrypted_result="").order_by("-updated_at", "id")


def _answers(owner, now):
    """The newest answer, and the newest usable one, each with its time.

    One answer can be several megabytes, so only one row is loaded at a time,
    and nothing after the first usable one.
    """
    cipher = _fernet()
    newest = None
    rows = _results(owner, now)
    names = list(rows.values_list("pk", flat=True))
    listed_again = False
    while names:
        row = rows.filter(pk=names.pop(0)).first()
        if row is None:
            # A newer answer replaced it after the list was read.
            if not listed_again:
                listed_again, newest = True, None
                rows = _results(owner, now)
                names = list(rows.values_list("pk", flat=True))
            continue
        try:
            value = _decrypt(cipher, row.encrypted_result)
        except ResidentInboxUnavailable:
            continue
        found = row.updated_at, value
        newest = newest or found
        if "code" not in value:
            return newest, found
        if value["code"] == "not-found":
            break
    return newest or (None, {}), None


def _failure_code(row):
    try:
        return _decrypt(_fernet(), row.encrypted_result).get("code")
    except (ResidentInboxUnavailable, ResidentCommand.DoesNotExist):
        return None


def _drop_results(owner, keep=None):
    """Forget older answers: each one is a full copy of the messages."""
    _rows(owner, READ).filter(_DONE).exclude(pk=keep).delete()
    _rows(owner, REPLY).filter(_DONE).exclude(pk=keep).exclude(
        encrypted_result="").update(encrypted_result="")


def _create_failure(owner):
    return _rows(owner, CREATE).filter(state="failed").exists()


def _saved_status(link):
    if link is None or not link.encrypted_last_status:
        return None
    try:
        return _decrypt(_fernet(), link.encrypted_last_status)
    except ResidentInboxUnavailable:
        return None


def look(token, now=None):
    """Everything that this server may show under one private link now.

    ``state`` is one of: ``none`` (the link opens nothing), ``asking`` (not
    known here, the city's computer has not answered), ``waiting`` (not picked
    up yet), ``refused`` (the city's computer did not take the request),
    ``saved`` (the last status) and ``fresh`` (an answer of the last minutes).
    """
    now = now or timezone.now()
    owner = token_hash(token)
    newest, good = _answers(owner, now)
    waits = _rows(owner, READ).filter(
        _WAITS, created_at__gt=now - KEEP_WAITING_TOKEN).exists()
    page = {"state": "asking", "asked": waits, "status": None, "as_of": None,
            "received_at": None, "messages": [], "answer": None, "files": [],
            "taken_back": [], "can_reply": False, "job": None}
    if newest[1].get("code") == "not-found":
        return {**page, "state": "none"}
    link = _link(owner, now)
    saved = _saved_status(link)
    if good is not None:
        as_of, result = good
        page.update(
            state="fresh", as_of=as_of, status=result,
            received_at=local_time.parse(result["received_at"]),
            messages=result["messages"], taken_back=result["taken_back"],
            can_reply=result["can_reply"],
            files=[item for item in result["files"] if _still(item["until"], now)],
        )
        if result["answer"] and _still(result["answer"]["until"], now):
            page["answer"] = result["answer"]
        page["job"] = _job_view(owner, now)
    elif link is None:
        # The status row ends before the row of the refused request.
        refused = _rows(owner, CREATE).filter(state="failed").first()
        if refused is None or RecordsLink.objects.filter(
                token_sha256=owner, closed=True).exists():
            return page
        page.update(state="refused", received_at=refused.created_at)
    elif saved is not None:
        page.update(state="saved", as_of=link.as_of, status=saved, received_at=link.received_at,
                    can_reply=saved["status"] not in ("finished", "ready"))
    elif _pending_create(owner):
        page.update(state="waiting", as_of=link.as_of, received_at=link.received_at)
    elif _create_failure(owner):
        page.update(state="refused", received_at=link.received_at)
    else:
        return page
    answers = _rows(owner, REPLY)
    page["answers_waiting"] = answers.filter(state__in=("queued", "claimed")).count()
    page["answers_refused"] = list(answers.filter(
        state="failed", updated_at__gt=now - KEEP_REFUSED_ANSWER,
    ).order_by("created_at").values_list("created_at", flat=True))
    return page


def _still(value, now):
    moment = local_time.parse(value)
    return moment is not None and moment > now


# What the city's computer sends back. A wrong or missing field makes the whole
# answer unusable; a field that this server does not know is dropped here, so it
# is never stored and never shown.

class _Wrong(Exception):
    pass


def _text(value, low, high):
    if not isinstance(value, str) or not low <= len(value) <= high:
        raise _Wrong
    return value


def _flag(value):
    if not isinstance(value, bool):
        raise _Wrong
    return value


def _time(value, optional=False):
    if value is None and optional:
        return None
    moment = local_time.parse(_text(value, 1, 40))
    if moment is None or not 1970 <= moment.year <= 2200:
        raise _Wrong
    return value


def _day(value):
    if value is None:
        return None
    try:
        day = date.fromisoformat(_text(value, 10, 10))
    except ValueError:
        raise _Wrong from None
    if not 1970 <= day.year <= 2200:
        raise _Wrong
    return value


def _hash(value):
    if SHA256.fullmatch(_text(value, 64, 64)) is None:
        raise _Wrong
    return value


def _whole(value, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise _Wrong
    return value


def _one_of(value, allowed):
    if not isinstance(value, str) or value not in allowed:
        raise _Wrong
    return value


def _id(value):
    try:
        return str(uuid.UUID(_text(value, 32, 45)))
    except ValueError:
        raise _Wrong from None


def _many(value, limit, check):
    if not isinstance(value, list) or len(value) > limit:
        raise _Wrong
    return [check(item) for item in value]


def _status_part(value):
    return {
        "number": _text(value["number"], 1, 64),
        "status": _one_of(value["status"], STATUSES),
        "received_at": _time(value["received_at"]),
        "due": _day(value["due"]),
        "due_checked": _flag(value["due_checked"]),
    }


def _read_result(value):
    answer = value["answer"]
    return {
        **_status_part(value),
        "closed_at": _time(value["closed_at"], optional=True),
        "messages": _many(value["messages"], MAX_MESSAGES, lambda item: {
            "from": _one_of(item["from"], ("town", "you")),
            "at": _time(item["at"]),
            "text": _text(item["text"], 0, 100_000)}),
        "can_reply": _flag(value["can_reply"]),
        "answer": None if answer is None else {
            "text": _text(answer["text"], 0, 1_000_000),
            "at": _time(answer["at"]), "until": _time(answer["until"])},
        "files": _many(value["files"], MAX_FILES, lambda item: {
            "id": _id(item["id"]), "name": _text(item["name"], 1, 1000),
            "size": _whole(item["size"], 0, MAX_FILE_BYTES),
            "sha256": _hash(item["sha256"]), "until": _time(item["until"])}),
        "taken_back": _many(value["taken_back"], MAX_MESSAGES, lambda item: {
            "kind": _one_of(item["kind"], ("file", "answer")), "at": _time(item["at"])}),
    }


def _checked(check, value):
    try:
        return check(value)
    except (_Wrong, KeyError, TypeError, IndexError, AttributeError):
        return None


def _usable(check, value):
    """The checked facts, or None when they are wrong or too large to keep."""
    clean = _checked(check, value)
    try:
        _canonical(clean, MAX_RESULT_BYTES)
    except ResidentInboxRejected:
        return None
    return clean


def _code(result):
    if isinstance(result, dict):
        result = result.get("code")
    return result if isinstance(result, str) and result in FAILURES else UNAVAILABLE


def accept(row, result, failed, now):
    """Store what one acknowledged command changes.

    Returns the state and the value to keep for the row. The caller has checked
    the lease and holds the lock on the row. Nothing here refuses the
    acknowledgement: the city's computer cannot repair it by sending it again.
    """
    owner = row.owner_session_digest64
    failure = {"code": _code(result)} if failed else None
    if row.operation == PART:
        return _accept_part(row, result, failure, now)
    link = RecordsLink.objects.select_for_update().filter(token_sha256=owner).first()
    if row.operation == CREATE:
        clean = None if failed else _usable(_status_part, result)
        if link is not None and not link.closed and not failed:
            saved = _saved_status(link)
            # After a requeue the receipt repeats the first answer. It is older
            # than what a read has brought since.
            if clean is not None and (saved is None or saved["number"] != clean["number"]):
                _save_status(link, clean, None, now)
        if failed and link is not None and not link.closed:
            # Also after a requeue: an older status is not true any more.
            link.encrypted_last_status = ""
            link.save(update_fields=("encrypted_last_status",))
            _drop_results(owner)
        return ("failed", failure) if failed else ("completed", clean or {"code": UNAVAILABLE})
    if link is not None and link.closed:
        failure = {"code": "not-found"}
    if failure is not None:
        if failure["code"] == "not-found":
            drop_files(owner, now)
            if link is not None and not link.closed and not _pending_create(owner):
                link.delete()
        return "failed", failure
    clean = _usable(_read_result, result)
    if clean is None:
        # The city's computer did its work, also when its answer is unusable here.
        # An answer from the requester has arrived, so it is not "failed".
        return "completed" if row.operation == REPLY else "failed", {"code": UNAVAILABLE}
    _drop_results(owner, row.pk)
    _save_status(link or RecordsLink(token_sha256=owner), clean, clean["closed_at"], now)
    job = RecordsFileJob.objects.filter(token_sha256=owner).first()
    if job is not None and not job.problem:
        wanted = _file_of(job)
        if wanted is None or not any(
                item["id"] == wanted["id"] and item["sha256"] == wanted["sha256"]
                and _still(item["until"], now) for item in clean["files"]):
            drop_files(owner, now, "gone")
    return "completed", clean


def _save_status(link, clean, closed_at, now):
    link.expires_at = now + KEEP_STATUS
    if closed_at is not None:
        link.expires_at = min(
            link.expires_at, local_time.parse(closed_at) + KEEP_STATUS_AFTER_CLOSE)
    link.encrypted_last_status = _seal(
        {name: clean[name] for name in ("number", "status", "due", "due_checked")})
    link.as_of = now
    link.received_at = local_time.parse(clean["received_at"])
    link.save()


# Files

def part_id(job_id, number):
    return uuid.uuid5(job_id, str(number))


def _file_of(job):
    try:
        return _decrypt(_fernet(), job.encrypted_file)
    except ResidentInboxUnavailable:
        return None


def _job_over(job, now):
    """The parts of this job may not be used any more."""
    if job.last_part_at is not None:
        return job.last_part_at <= now - KEEP_RESULT
    return job.started_at <= now - (KEEP_RESULT if job.problem else KEEP_WAITING_TOKEN)


def _job_view(owner, now):
    job = RecordsFileJob.objects.filter(token_sha256=owner).first()
    if job is None or _job_over(job, now):
        return None
    wanted = _file_of(job)
    if wanted is None:
        return None
    return {"id": wanted["id"], "arrived": job.arrived, "parts": job.parts,
            "problem": job.problem, "ready": not job.problem and job.arrived == job.parts}


def drop_files(owner, now, problem=""):
    """Remove every part of this link's file. A leased row stays for its answer."""
    with transaction.atomic():
        _delete(_rows(owner, PART).exclude(_leased(now)), None)
        jobs = RecordsFileJob.objects.filter(token_sha256=owner)
        if problem:
            jobs.update(problem=problem, arrived=0, last_part_at=now)
        else:
            jobs.delete()


def start_file(token, release_id):
    """Queue all parts of one released file that the last answer has listed."""
    owner = token_hash(token)
    release_id = str(release_id)
    good = _answers(owner, timezone.now())[1]
    with transaction.atomic():
        _lock()
        now = timezone.now()
        wanted = next((item for item in (good[1]["files"] if good else [])
                       if item["id"] == release_id and _still(item["until"], now)), None)
        if wanted is None:
            raise FileGone
        job = RecordsFileJob.objects.select_for_update().filter(token_sha256=owner).first()
        if job is not None and not job.problem and not _job_over(job, now):
            current = _file_of(job)
            if current == wanted:
                return
            if job.arrived < job.parts and current is not None:
                raise OtherFileFirst
        if away_since(intake(), now) is not None:
            raise CityAway
        running = RecordsFileJob.objects.filter(
            problem="", started_at__gt=now - KEEP_WAITING_TOKEN).exclude(token_sha256=owner)
        if running.count() >= MAX_JOBS:
            raise TooBusy
        drop_files(owner, now)
        parts = max(1, math.ceil(wanted["size"] / PART_BYTES))
        job = RecordsFileJob.objects.create(
            token_sha256=owner, encrypted_file=_seal(wanted), parts=parts, started_at=now)
        ResidentCommand.objects.bulk_create([
            _put(owner, PART, {"token": token, "release_id": release_id, "part": number},
                 part_id(job.pk, number))
            for number in range(1, parts + 1)])


def _part_result(value):
    try:
        content = base64.b64decode(_text(value["content"], 0, PART_BYTES * 2), validate=True)
    except (binascii.Error, ValueError):
        raise _Wrong from None
    return {
        "release_id": _id(value["release_id"]),
        "part": _whole(value["part"], 1, MAX_PARTS),
        "parts": _whole(value["parts"], 1, MAX_PARTS),
        "part_sha256": _hash(value["part_sha256"]),
        "sha256": _hash(value["sha256"]),
        "size": _whole(value["size"], 0, MAX_FILE_BYTES),
        "name": _text(value["name"], 1, 1000),
        "content": content,
    }


def _part_size(size, number):
    return min(PART_BYTES, size - (number - 1) * PART_BYTES)


def _accept_part(row, result, failure, now):
    owner = row.owner_session_digest64
    job = RecordsFileJob.objects.select_for_update().filter(token_sha256=owner).first()
    number = next((number for number in range(1, job.parts + 1)
                   if part_id(job.pk, number) == row.pk), None) if job is not None else None
    if number is None or job.problem:
        # This job was stopped while the city's computer worked on the part.
        return "failed", {"code": "gone"}
    wanted = _file_of(job)
    if failure is None:
        part = _checked(_part_result, result)
        if (part is None or wanted is None
                or part["release_id"] != wanted["id"]
                or part["part"] != number or part["parts"] != job.parts
                or part["sha256"] != wanted["sha256"] or part["size"] != wanted["size"]
                or len(part["content"]) != _part_size(wanted["size"], number)
                or not _same_hash(part["content"], part["part_sha256"])):
            failure = {"code": "invalid"}
    if failure is not None:
        drop_files(owner, now, failure["code"])
        return "failed", failure
    job.arrived += 1
    job.last_part_at = now
    job.save(update_fields=("arrived", "last_part_at"))
    return "completed", {
        "part_sha256": part["part_sha256"],
        "content": base64.b64encode(part["content"]).decode("ascii")}


def _same_hash(content, digest):
    return hmac.compare_digest(hashlib.sha256(content).hexdigest(), digest)


def open_file(token, release_id):
    """Return the file's facts and its checked bytes in an unnamed temporary file.

    Nothing is returned before every part and the whole file match what the
    city's computer listed.
    """
    now = timezone.now()
    owner = token_hash(token)
    job = RecordsFileJob.objects.filter(token_sha256=owner).first()
    wanted = _file_of(job) if job is not None and not _job_over(job, now) else None
    if wanted is None or wanted["id"] != str(release_id) or not _still(wanted["until"], now):
        raise FileGone
    if job.problem:
        raise FileBroken if job.problem == "invalid" else FileGone
    if job.arrived < job.parts:
        raise FileNotReady
    cipher = _fernet()
    whole = hashlib.sha256()
    size = 0
    output = tempfile.TemporaryFile()  # noqa: SIM115 - the response closes it
    try:
        for number in range(1, job.parts + 1):
            row = ResidentCommand.objects.filter(
                pk=part_id(job.pk, number), owner_session_digest64=owner,
                operation=PART, state="completed").first()
            if row is None:
                raise FileGone
            try:
                part = _decrypt(cipher, row.encrypted_result)
                content = base64.b64decode(part["content"], validate=True)
                good = _same_hash(content, part["part_sha256"])
            except (ResidentInboxUnavailable, KeyError, TypeError, ValueError):
                good = False
            if not good:
                raise FileBroken
            whole.update(content)
            size += len(content)
            output.write(content)
        if size != wanted["size"] or not hmac.compare_digest(whole.hexdigest(), wanted["sha256"]):
            raise FileBroken
    except BaseException as error:
        output.close()
        if isinstance(error, FileBroken):
            drop_files(owner, now, "invalid")
        raise
    output.seek(0)
    return wanted, output


# The city's computer: state, fair share, counts

def save_state(is_on, contact, closed_links, digest, now):
    with transaction.atomic():
        row, _ = RecordsIntakeState.objects.select_for_update().get_or_create(
            pk=1, defaults={"updated_at": now})
        if row.digest != digest:
            _close_links(closed_links, now)
        row.open, row.contact, row.digest, row.updated_at = is_on, contact, digest, now
        row.save()


def contact(now=None):
    """A claim shows that the city's computer is on, also when its state is the same."""
    now = now or timezone.now()
    RecordsIntakeState.objects.filter(
        pk=1, updated_at__lt=now - timedelta(minutes=1)).update(updated_at=now)


def _close_links(hashes, now):
    hashes = set(hashes)
    known = set(RecordsLink.objects.filter(token_sha256__in=hashes, closed=True)
                .values_list("token_sha256", flat=True))
    fresh = hashes - known
    # First add, then change: the insert waits for another transaction that adds
    # the same link now, and the update after it sees that row.
    RecordsLink.objects.bulk_create([
        RecordsLink(token_sha256=value, closed=True, as_of=now, expires_at=now + KEEP_CLOSED_LINK)
        for value in sorted(fresh)], ignore_conflicts=True)
    RecordsLink.objects.filter(token_sha256__in=fresh).update(
        closed=True, encrypted_last_status="", received_at=None, as_of=now,
        expires_at=now + KEEP_CLOSED_LINK)
    ResidentCommand.objects.filter(
        owner_session_digest64__in=fresh, operation__in=(READ, PART),
    ).exclude(_leased(now)).delete()
    ResidentCommand.objects.filter(
        _DONE, owner_session_digest64__in=fresh, operation=REPLY).delete()
    RecordsFileJob.objects.filter(token_sha256__in=fresh).delete()


def fair(ready, share, files, now):
    """Pick up to ``share`` waiting rows, one of each kind in turn.

    So 2,000 new requests cannot hold up a person who reads or answers, and
    reads with made-up links come after the others.
    """
    kinds = [
        list(rows.order_by("created_at", "id")[:limit]) for rows, limit in (
            (ready.filter(operation=REPLY), share),
            (ready.filter(_known_link(now), operation=READ), share),
            (ready.filter(operation=CREATE), share),
            (ready.filter(operation=PART), min(share, files)),
            (ready.filter(operation=READ).exclude(_known_link(now)), share),
        )]
    picked = []
    while len(picked) < share and any(kinds):
        for rows in kinds:
            if rows and len(picked) < share:
                picked.append(rows.pop(0))
    return picked


def claim_facts():
    """The three counts beside the commands. No text and no names."""
    waiting = ResidentCommand.objects.filter(_WAITS, operation=CREATE)
    oldest = waiting.order_by("created_at").values_list("created_at", flat=True).first()
    return {
        "records_waiting": waiting.count(),
        "records_oldest_at": oldest.isoformat() if oldest else None,
        "unreadable": ResidentCommand.objects.filter(
            state="claimed", lease_id__isnull=True).count(),
    }


# Cleaning and repair

def _delete(rows, limit=CLEAN_ROWS):
    """Delete rows, and leave a row that another transaction holds for the next time."""
    rows = rows.order_by().select_for_update(skip_locked=True)
    names = list(rows.values_list("pk", flat=True)[:limit])
    return rows.model.objects.filter(pk__in=names).delete()[0] if names else 0


def _above_limits(rows, column):
    """The oldest rows above MAX_COPIES or MAX_COPY_BYTES. It does not read the texts."""
    newest_first = F("updated_at").desc(), F("id").asc()
    # An IntegerField ends below 2 GB, and Django then drops the comparison.
    size = Func(F(column), function="OCTET_LENGTH", output_field=BigIntegerField())
    # A row without a text takes no room, and must not take a place in the list.
    return list(rows.exclude(**{column: ""}).annotate(
        place=Window(RowNumber(), order_by=newest_first),
        total=Window(Sum(size), order_by=newest_first),
    ).filter(Q(place__gt=MAX_COPIES) | Q(total__gt=MAX_COPY_BYTES)).order_by(
        "updated_at").values_list("pk", flat=True)[:SHRINK_ROWS])


def clean(now=None):
    """Remove what is past its time, up to 100 rows of each kind."""
    now = now or timezone.now()
    commands = ResidentCommand.objects
    with transaction.atomic():
        _delete(commands.filter(_DONE, operation=CREATE, updated_at__lte=now - KEEP_REQUEST))
        _delete(commands.filter(
            operation__in=(READ, PART), state__in=("queued", "claimed"),
            created_at__lte=now - KEEP_WAITING_TOKEN).exclude(_leased(now)))
        _delete(commands.filter(
            _DONE, operation=READ, updated_at__lte=now - KEEP_RESULT))
        _delete(commands.filter(
            operation=REPLY, state="completed", updated_at__lte=now - KEEP_ANSWER_TIME))
        commands.filter(
            operation=REPLY, state="completed", updated_at__lte=now - KEEP_RESULT,
        ).exclude(encrypted_result="").update(encrypted_result="")
        _delete(commands.filter(
            operation=REPLY, state="failed", updated_at__lte=now - KEEP_REFUSED_ANSWER))
        for job in RecordsFileJob.objects.filter(
                Q(last_part_at__lte=now - KEEP_RESULT)
                | Q(started_at__lte=now - KEEP_RESULT, last_part_at__isnull=True),
        ).order_by("started_at").select_for_update(skip_locked=True)[:CLEAN_ROWS]:
            if _job_over(job, now):
                drop_files(job.token_sha256, now)
        _delete(commands.filter(_DONE, operation=PART).exclude(Exists(
            RecordsFileJob.objects.filter(token_sha256=OuterRef("owner_session_digest64")))))
        others = commands.exclude(operation__in=(CREATE, READ, REPLY, PART))
        _delete(others.filter(_DONE, updated_at__lte=now - KEEP_OTHER))
        _delete(others.filter(
            _DONE, operation__in=OTHER_LOOKS, updated_at__lte=now - KEEP_OTHER_LOOK))
        # Nobody waits for such an answer any more. A new request or a change stays.
        _delete(others.filter(
            operation__in=OTHER_LOOKS, state__in=("queued", "claimed"),
            created_at__lte=now - KEEP_OTHER_LOOK).exclude(_leased(now)))
        _delete(RecordsLink.objects.filter(expires_at__lte=now).exclude(Exists(
            ResidentCommand.objects.filter(
                owner_session_digest64=OuterRef("token_sha256"), operation=CREATE,
                state__in=("queued", "claimed")))))
        _delete(Session.objects.filter(expire_date__lte=now))


def shrink():
    """Keep the picked-up copies and the message lists below their limits."""
    commands = ResidentCommand.objects
    with transaction.atomic():
        # Checked again here: a repair can have offered one of them again.
        _delete(commands.filter(_DONE, pk__in=_above_limits(
            commands.filter(_DONE, operation=CREATE), "encrypted_payload")), SHRINK_ROWS)
        commands.filter(_DONE, pk__in=_above_limits(
            commands.filter(_DONE, operation__in=(READ, REPLY)), "encrypted_result",
        )).update(encrypted_result="")


def tidy():
    """Clean, and never let a problem with it stop a page or the city's computer."""
    try:
        clean()
        # It counts all copies, so not at each page and each claim.
        if cache.add("records-shrink", 1, SHRINK_EVERY):
            shrink()
    except Exception:  # noqa: BLE001 - the next page or claim tries again
        return


def requeue(since, now=None):
    """Offer the requests since a moment to the city's computer again."""
    now = now or timezone.now()
    cipher = _fernet()
    offered = unreadable = 0
    names = list(ResidentCommand.objects.filter(
        # A request can wait here before a backup and be picked up after it.
        Q(created_at__gte=since) | Q(updated_at__gte=since),
        _DONE, operation=CREATE, updated_at__gt=now - KEEP_REQUEST,
    ).order_by("created_at", "id").values_list("pk", flat=True))
    for name in names:
        with transaction.atomic():
            row = ResidentCommand.objects.select_for_update().filter(_DONE, pk=name).first()
            if row is None:
                continue
            try:
                _decrypt(cipher, row.encrypted_payload)
            except ResidentInboxUnavailable:
                unreadable += 1
                continue
            row.state, row.encrypted_result = "queued", ""
            row.lease_id = row.lease_until = None
            row.save(update_fields=(
                "state", "encrypted_result", "lease_id", "lease_until", "updated_at"))
            RecordsLink.objects.get_or_create(
                token_sha256=row.owner_session_digest64, defaults={
                    "as_of": row.created_at, "received_at": row.created_at,
                    "expires_at": now + KEEP_STATUS})
            # "Not found" was true for the restored computer. It is not true now.
            # The same for an answer of the requester; it stays "failed".
            _rows(row.owner_session_digest64, READ).filter(state="failed").delete()
            _rows(row.owner_session_digest64, REPLY).filter(
                state="failed").update(encrypted_result="")
        offered += 1
    return offered, unreadable
