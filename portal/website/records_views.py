# SPDX-License-Identifier: Apache-2.0
"""Public records requests: send one, and come back to it with a private link.

No page here says anything about a request without its link. A link that is
wrong, unknown, replaced or too old gets one page, ``_not_open``, and the only
way to it is the answer of the city's computer or a damaged link.
"""
import json
import re
import secrets
import uuid
from functools import wraps

from django.http import FileResponse, HttpResponseRedirect
from django.middleware.csrf import get_token, rotate_token
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.csrf import csrf_failure as django_csrf_failure
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import local_time, records_session, records_store, records_words
from .records_forms import (
    NOT_OPEN,
    RecordsAnswerForm,
    RecordsOpenForm,
    RecordsRequestForm,
)
from .resident_forms import _RESERVED_WINDOWS
from .resident_inbox import ResidentInboxTooLarge, ResidentInboxUnavailable, _fernet
from .resident_views import _secured

NO_REQUEST = "We did NOT get your request."
NO_ANSWER = "We did NOT get your answer."
TEXT_KEPT = "Your text is still in the box below."
BUSY = "Too many requests came in at the same time."
TOO_MANY_HERE = "Too many requests came from this browser in one hour."
CLOSED = "The town does not take new records requests on this website now."
BROKEN = "This website cannot save anything at the moment."
UNSURE = "We do not know if we got your request."
AWAY_FILE = "The town's computer is not connected now, so it cannot send files. Try again later."
TITLES = {
    "waiting": "We have your request",
    "refused": "Your request did not get through",
    "asking": "Your records request",
}
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._ ()\-]")


def _see_other(url):
    response = HttpResponseRedirect(url)
    response.status_code = 303
    return _secured(response)


def _page(request, template, context, status=200):
    response = _secured(render(request, template, context, status=status))
    # Every page here has a form. A browser sends "Origin: null" from a
    # no-referrer page, and Django then refuses the form. "origin" sends scheme
    # and host only. The address with the token in it shows no page at all.
    response["Referrer-Policy"] = "origin"
    return response


def _contact():
    state = records_store.intake()
    return state.contact.strip() if state is not None else ""


def _start(request, status=200, **context):
    state = records_store.intake()
    return _page(request, "website/records_requests.html", {
        "mode": "start",
        "title": "Public records requests",
        "contact": state.contact.strip() if state else "",
        "is_open": records_store.is_open(state),
        "closed_words": CLOSED,
        "open_form": RecordsOpenForm(),
        **context,
    }, status)


def _not_open(request):
    """The one answer to every link that opens nothing."""
    form = RecordsOpenForm({"code": ""})
    form.errors.clear()
    form.add_error("code", NOT_OPEN)
    return _page(request, "website/records_requests.html", {
        "mode": "not_open", "title": "Open your records request",
        "contact": _contact(), "open_form": form,
    }, 404)


def _unavailable(request):
    return _page(request, "website/records_requests.html", {
        "mode": "unavailable", "title": "Public records requests",
        "contact": _contact(), "problem_why": BROKEN,
    }, 503)


def csrf_failure(request, reason=""):
    """An old or forged form on the records pages gets a readable 403 page.

    A form loaded before **Close this request on this computer** carries the
    old CSRF secret, and Django refuses it. Every other address keeps Django's
    own answer.
    """
    if request.path.startswith("/records-requests/"):
        return _page(request, "website/records_stale.html", {
            "title": "This form is out of date",
        }, 403)
    return django_csrf_failure(request, reason=reason)


def _with_key(view):
    """Without the key file nothing can be read or saved, so say that."""
    @wraps(view)
    def run(request, *args, **kwargs):
        try:
            _fernet()
        except ResidentInboxUnavailable:
            if request.method != "POST" or view.__name__ not in ("home", "answer"):
                return _unavailable(request)
        records_store.tidy()
        return view(request, *args, **kwargs)
    return run


def _form_hash(request, purpose, *parts):
    """The same for the same form, sent from the same browser, with the same text.

    The CSRF secret is in the browser before the first form is sent, so a double
    click finds the first command also when there was no session yet. Another
    browser gets another hash, so nobody can ask for someone else's command.
    """
    get_token(request)
    secret = request.META["CSRF_COOKIE"]
    return salted_hmac(
        "records-requests", json.dumps([purpose, secret, *parts]), algorithm="sha256").hexdigest()


def _mine_url(link_id):
    return reverse("records-requests-mine", args=[str(link_id)])


# Send a request, and the box for a private link

@sensitive_post_parameters("text", "name", "contact")
@csrf_protect
@require_http_methods(["GET", "POST"])
@_with_key
def home(request):
    if request.method == "GET":
        return _start(
            request, form=RecordsRequestForm(), closed_here=request.GET.get("closed") == "1")
    form = RecordsRequestForm(request.POST)

    def refused(status, why):
        return _start(request, status, form=form, problem=NO_REQUEST, problem_why=why,
                      problem_kept=TEXT_KEPT, problem_help=True)

    if not form.is_valid():
        return _start(request, 413 if form.too_long() else 400, form=form,
                      problem=NO_REQUEST, problem_why="Correct the marked box and send it again.")
    data = form.cleaned_data
    sent_form = _form_hash(
        request, "request", data["command_id"], data["text"], data["name"], data["contact"])
    before = request.session.get(records_session.VAULT_KEY)
    try:
        records_session.ensure(request.session)
        link_id = records_store.create_request(
            sent_form, text=data["text"], name=data["name"], contact=data["contact"],
            new_token=lambda: secrets.token_urlsafe(32),
            remember=lambda token, new: records_session.remember(request.session, token, new))
    except Exception as error:  # noqa: BLE001 - every way out must say if the request is here
        records_session.put_back(request.session, before)
        # These say for sure that nothing was saved.
        if isinstance(error, records_store.IntakeClosed):
            return refused(503, CLOSED)
        if isinstance(error, records_store.TooBusy):
            return refused(503, BUSY)
        if isinstance(error, records_store.TooManyHere):
            return refused(429, TOO_MANY_HERE)
        if isinstance(error, ResidentInboxTooLarge):
            return refused(413, "The text is too long.")
        try:
            saved = records_store.request_was_saved(sent_form)
        except Exception:  # noqa: BLE001 - the database does not answer
            saved = True
        if saved:
            who = _contact()
            return _start(request, 503, form=form, problem=UNSURE, problem_why=(
                "Send it once more. The same text counts only once. If you see this again, "
                "contact the town%s" % (": " + who if who else ".")), problem_kept="")
        return refused(503, BROKEN)
    return _see_other(_mine_url(link_id))


@sensitive_post_parameters("code")
@csrf_protect
@require_POST
@_with_key
def open_request(request):
    form = RecordsOpenForm(request.POST)
    if not form.is_valid():
        if form.has_error("code", "required"):
            return _start(request, 400, form=RecordsRequestForm(), open_form=form)
        return _not_open(request)
    records_session.ensure(request.session)
    return _see_other(_mine_url(
        records_session.remember(request.session, form.cleaned_data["code"])))


@csrf_exempt
def private(request, rest=""):
    """Take the token out of the address. This only redirects, whatever happens.

    Django writes the address of a refused request to its log, so this view
    refuses nothing: it takes no CSRF check, every method and every text. A
    damaged link goes to a page id that this browser does not have, and that
    page says the same as for an unknown link.
    """
    link_id = str(uuid.uuid4())
    try:
        token = (rest or "").strip().rstrip("/")
        if request.method == "GET" and records_store.valid_token(token):
            records_session.ensure(request.session)
            link_id = records_session.remember(request.session, token)
    except Exception:  # noqa: BLE001 - an error page would log the address
        return _see_other(reverse("records-requests"))
    return _see_other(_mine_url(link_id))


# The private page

def _token(request, link_id):
    return records_session.token_of(request.session, link_id)


def _private_link(request, token):
    return request.build_absolute_uri(reverse("records-requests")) + "private/%s/" % token


def _show(request, link_id, token, status=200, answer_form=None, **context):
    now = timezone.now()
    page = records_store.look(token, now)
    if page["state"] == "none":
        return _not_open(request)
    state = records_store.intake()
    facts = page["status"]
    key = facts["status"] if facts else page["state"]
    due, passed = records_words.due(facts, now)
    away = records_store.away_since(state, now)
    job = page["job"]
    files = []
    for item in page["files"]:
        until = local_time.parse(item["until"])
        mine = job if job and job["id"] == item["id"] else None
        files.append({
            "id": item["id"], "name": records_words.visible(item["name"]),
            "size": item["size"], "until": records_words.day(until), "job": mine})
    known = page["state"] != "asking"
    title = "Request %s" % facts["number"] if facts else TITLES[page["state"]]
    return _page(request, "website/records_private.html", {
        "title": title,
        "state": page["state"],
        "number": facts["number"] if facts else "",
        "status_words": records_words.STATUS.get(key, ""),
        "due_lines": due or (["The town has not set a date yet."]
                             if page["state"] == "waiting" else []),
        "due_passed": passed,
        "received": records_words.long_time(page["received_at"]) if page["received_at"] else "",
        "as_of": records_words.short_time(page["as_of"]) if page["as_of"] else "",
        "asked": page["asked"],
        "away": records_words.since(away, now) if away else "",
        "messages": [{
            "who": "The town" if item["from"] == "town" else "You",
            "at": records_words.long_time(local_time.parse(item["at"])),
            "text": item["text"]} for item in page["messages"]],
        "answers_waiting": page.get("answers_waiting", 0),
        "answers_refused": [
            records_words.long_time(moment) for moment in page.get("answers_refused", [])],
        "answer": page["answer"] and {
            "text": page["answer"]["text"],
            "until": records_words.day(local_time.parse(page["answer"]["until"]))},
        "files": files,
        "taken_back": [{
            "what": "a file" if item["kind"] == "file" else "its answer",
            "on": records_words.day(local_time.parse(item["at"]))}
            for item in page["taken_back"]],
        # A refused answer keeps its box, also when the request takes no more.
        "answer_form": answer_form or (
            RecordsAnswerForm(auto_id="answer-%s") if page["can_reply"] else None),
        "private_link": _private_link(request, token) if known else "",
        "contact": state.contact.strip() if state else "",
        "link_id": str(link_id),
        "here": _mine_url(link_id),
        "open_form": RecordsOpenForm(),
        **context,
    }, status)


@require_GET
@_with_key
def mine(request, link_id):
    token = _token(request, link_id)
    if token is None:
        return _not_open(request)
    line = records_store.ask(token)
    return _show(request, link_id, token, line_full=line == "full")


@csrf_protect
@require_POST
@_with_key
def close(request, link_id):
    """For a shared computer: this browser forgets the link."""
    records_session.forget(request.session, link_id)
    # An old form in the browser's history finds its request by this secret. With
    # a new one it cannot open the request for the next person.
    rotate_token(request)
    return _see_other(reverse("records-requests") + "?closed=1")


@sensitive_post_parameters("text")
@csrf_protect
@require_POST
@_with_key
def answer(request, link_id):
    form = RecordsAnswerForm(request.POST, auto_id="answer-%s")
    try:
        token = _token(request, link_id)
    except ResidentInboxUnavailable:
        # Without the key the page cannot be read, but the typed text must stay.
        return _page(request, "website/records_private.html", {
            "title": "Your records request", "state": "unavailable", "answer_form": form,
            "problem": NO_ANSWER, "problem_why": BROKEN, "problem_kept": TEXT_KEPT,
            "contact": _contact(), "link_id": str(link_id), "here": _mine_url(link_id),
        }, 503)
    page = records_store.look(token) if token else {"state": "none"}
    if page["state"] in ("none", "asking"):
        return _not_open(request)

    def refused(status, why):
        return _show(request, link_id, token, status, form, problem=NO_ANSWER,
                     problem_why=why, problem_kept=TEXT_KEPT)

    if not form.is_valid():
        return _show(request, link_id, token, 413 if form.too_long() else 400, form,
                     problem=NO_ANSWER,
                     problem_why="Correct the marked box and send it again.")
    text = form.cleaned_data["text"]
    # A program can leave out the form id. Then the same words are a new answer
    # after each new message of the town.
    name = form.cleaned_data["command_id"] or records_store.last_question(page)
    command_id = uuid.UUID(
        _form_hash(request, "answer", token, name, text)[:32], version=4)
    try:
        records_store.send_answer(token, text, command_id)
    except records_store.TakesNoMessages:
        return refused(409, "This request takes no messages now.")
    except records_store.TooManyThisHour:
        return refused(429, "You can send %d answers in one hour. Try again later."
                       % records_store.MAX_REPLIES_IN_ONE_HOUR)
    except records_store.TooManyHere:
        return refused(429, "Other answers from you are still waiting for the town's computer.")
    except records_store.TooBusy:
        return refused(503, "Too many answers came in at the same time.")
    return _see_other(_mine_url(link_id) + "#messages")


@csrf_protect
@require_http_methods(["GET", "POST"])
@_with_key
def file(request, link_id, release_id):
    token = _token(request, link_id)
    if token is None:
        return _not_open(request)
    if request.method == "GET":
        return _save_file(request, link_id, token, release_id)
    page = records_store.look(token)
    if page["state"] in ("none", "asking"):
        return _not_open(request)

    def refused(status, why):
        return _show(request, link_id, token, status, problem="You did not get the file.",
                     problem_why=why)

    if page["state"] != "fresh":
        if records_store.ask(token) == "full":
            return refused(409, "This page was too old, and the line to the town's computer is "
                                "full. Wait a few minutes, then choose Look again.")
        return refused(409, "This page was too old. We asked the town's computer for the files. "
                            "Choose Look again.")
    if not any(item["id"] == str(release_id) for item in page["files"]):
        return refused(404, "This file is not on your page.")
    try:
        records_store.start_file(token, release_id)
    except records_store.FileGone:
        return refused(404, "This file is not on your page.")
    except records_store.OtherFileFirst:
        return refused(409, "Another file is on its way. You can get one file at a time.")
    except records_store.CityAway:
        return refused(409, AWAY_FILE)
    except records_store.TooBusy:
        return refused(429, "Too many people get files now. Try again later.")
    return _see_other(_mine_url(link_id) + "#files")


def _save_file(request, link_id, token, release_id):
    def refused(status, why):
        return _show(request, link_id, token, status, problem="You did not get the file.",
                     problem_why=why)

    if records_store.look(token)["state"] in ("none", "asking"):
        return _not_open(request)
    try:
        facts, content = records_store.open_file(token, release_id)
    except records_store.FileNotReady:
        return _see_other(_mine_url(link_id) + "#files")
    except records_store.FileGone:
        return refused(410, "This file is not on this website any more. "
                            "If it is still on your page, get it again.")
    except records_store.FileBroken:
        return refused(502, "The file did not arrive as the town sent it. Get it again. "
                            "If this happens again, contact the town.")
    name = _SAFE_NAME.sub("_", records_words.visible(facts["name"])).strip(" .")
    if _RESERVED_WINDOWS.match(name) or not name:
        name = "file-" + name
    if len(name) > 200:
        stem, dot, ending = name.rpartition(".")
        name = stem[:180] + dot + ending[:15] if dot else name[:200]
    response = FileResponse(content, content_type="application/octet-stream")
    response["Content-Disposition"] = 'attachment; filename="%s"' % name
    response["Content-Length"] = str(facts["size"])
    return _secured(response)
