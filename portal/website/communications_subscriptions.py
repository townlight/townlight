# SPDX-License-Identifier: Apache-2.0
"""CSRF-protected public communications subscription views."""
import json
import re
import uuid

from django import forms
from django.shortcuts import render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_http_methods

from .plain_form import PlainForm
from .resident_inbox import _fernet, enqueue, read_owned

GENERIC = "We could not complete that request. Please try again."
PENDING = "Your request is being processed. Refresh to check again."
PREFERENCES_URL = "/communications/preferences/"
COMPLETE = "Your request was completed."
OUT_OF_DATE = (
    "You changed your email choices after this page was opened. "
    "Nothing was saved from this page, so your later choice stays."
)
# Encrypted in the session: the recent commands of each emailed link. A read is
# "current" until the same link saves or stops, and then its answer is old.
VAULT_KEY = "communications_preferences_vault"
VAULT_LIMIT = 5
TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{32,128}\Z")
TOPICS = (
    ("all", "All updates"),
    ("meetings", "Meetings"),
    ("code", "Code and ordinances"),
    ("notice", "Public notices"),
    ("311", "311 service updates"),
    ("parks", "Parks and recreation"),
)
LANGUAGES = (("en", "English"), ("es", "Spanish"))


class SubscribeForm(PlainForm):
    email = forms.EmailField(
        max_length=320, widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    topics = forms.MultipleChoiceField(
        choices=TOPICS,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Choose at least one topic."},
    )
    language = forms.ChoiceField(choices=LANGUAGES, initial="en")


class ConfirmForm(PlainForm):
    token = forms.CharField(max_length=128, widget=forms.HiddenInput)

    def clean_token(self):
        value = self.cleaned_data.get("token", "")
        if not TOKEN_RE.fullmatch(value):
            raise forms.ValidationError("This link is not valid.")
        return value


class PreferencesForm(ConfirmForm):
    # Which read this page shows, so that an old page cannot undo a later change.
    seen = forms.CharField(max_length=36, required=False, widget=forms.HiddenInput)
    topic = forms.MultipleChoiceField(
        choices=TOPICS, required=False, label="Topics", widget=forms.CheckboxSelectMultiple)
    language = forms.ChoiceField(
        choices=(("", "Keep my current language"), *LANGUAGES), required=False)
    active = forms.BooleanField(
        required=False, label="Send me emails",
        help_text="Clear this box to stop all emails (unsubscribe).")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("active") and not cleaned.get("topic") and not self.has_error("topic"):
            self.add_error("topic", "Choose at least one topic.")
        return cleaned

    def payload(self):
        """Send only what the resident chose; the city's computer keeps the rest."""
        data = self.cleaned_data
        payload = {"token": data["token"], "active": data["active"]}
        if data["topic"]:
            payload["topics"] = data["topic"]
        if data["language"]:
            payload["language"] = data["language"]
        return payload


def _session_key(request):
    key = getattr(request.session, "session_key", None)
    if not key:
        request.session.create()
        key = request.session.session_key
    if not key:
        raise ValueError("session unavailable")
    return key


def _secured(response):
    response["Cache-Control"] = "no-store"
    response["Pragma"] = "no-cache"
    response["Referrer-Policy"] = "no-referrer"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _render(request, context, status=200):
    response = _secured(render(
        request, "website/communications_subscriptions.html", context, status=status
    ))
    # Browsers send "Origin: null" from a no-referrer page and Django then rejects
    # the form. "origin" sends scheme/host/port only, never the emailed token in
    # the confirm/preferences query; non-form modes remain no-referrer.
    if context.get("mode") in {"subscribe", "confirm", "preferences_start", "preferences", "again"}:
        response["Referrer-Policy"] = "origin"
    return response


def _message(request, title, message, status=200):
    return _render(request, {"mode": "message", "title": title, "message": message}, status)


def _pending(request, command_id):
    return _render(request, {
        "mode": "pending",
        "title": "Request received",
        "message": PENDING,
        "status_url": "/communications/subscription-command/%s/" % command_id,
    })


def _submit(request, operation, payload, command_id=None):
    command_id = command_id or str(uuid.uuid4())
    enqueue(_session_key(request), operation, payload, command_id)
    return _pending(request, command_id)


def _vault(request):
    raw = request.session.get(VAULT_KEY)
    return json.loads(_fernet().decrypt(raw.encode("ascii"))) if raw else {}


def _entry(request, command_id):
    entry = _vault(request).get(str(command_id))
    return entry if isinstance(entry, dict) else {}


def _submit_preferences(request, payload):
    """Send a read or a change, and remember it for this link.

    A payload with only the token is a read and changes nothing. After a change
    the older reads of the link are no longer current.
    """
    command_id = str(uuid.uuid4())
    token, is_read = payload["token"], set(payload) == {"token"}
    vault = _vault(request)
    if not is_read:
        for entry in vault.values():
            if entry["token"] == token:
                entry["current"] = False
    vault[command_id] = {"token": token, "current": is_read}
    response = _submit(request, "comms_preferences", payload, command_id)
    request.session[VAULT_KEY] = _fernet().encrypt(
        json.dumps(dict([*vault.items()][-VAULT_LIMIT:])).encode("utf-8")).decode("ascii")
    return response


def _again(request, title, message, command_id, status=200):
    """Offer a new read. The page names an own command, never the link token."""
    return _render(request, {
        "mode": "again", "title": title, "message": message, "again": str(command_id),
        "action": PREFERENCES_URL,
    }, status)


def _choices_page(request, form, status=200):
    return _render(request, {
        "mode": "preferences", "title": "Subscription preferences", "form": form,
        "action": PREFERENCES_URL,
    }, status)


@csrf_protect
@require_http_methods(["GET", "POST"])
def subscribe(request):
    if request.method == "GET":
        return _render(request, {
            "mode": "subscribe", "title": "Subscribe to city updates",
            "form": SubscribeForm(),
        })
    form = SubscribeForm(request.POST)
    if not form.is_valid():
        return _render(request, {
            "mode": "subscribe", "title": "Subscribe to city updates", "form": form,
        }, 400)
    data = form.cleaned_data
    try:
        return _submit(request, "comms_subscribe", {
            "email": data["email"],
            "topics": data["topics"],
            "language": data["language"],
        })
    except Exception:
        return _message(request, "Request unavailable", GENERIC, 503)


@csrf_protect
@require_http_methods(["GET", "POST"])
def confirm(request):
    if request.method == "GET":
        token = request.GET.get("token", "")
        if not TOKEN_RE.fullmatch(token):
            return _message(request, "Request unavailable", GENERIC, 400)
        return _render(request, {
            "mode": "confirm", "title": "Confirm your subscription",
            "form": ConfirmForm(initial={"token": token}),
        })
    form = ConfirmForm(request.POST)
    if not form.is_valid():
        return _message(request, "Request unavailable", GENERIC, 400)
    try:
        return _submit(request, "comms_confirm", {
            "token": form.cleaned_data["token"],
        })
    except Exception:
        return _message(request, "Request unavailable", GENERIC, 503)


@csrf_protect
@require_http_methods(["GET", "POST"])
def preferences(request):
    if request.method == "GET":
        token = request.GET.get("token", "")
        if not TOKEN_RE.fullmatch(token):
            return _message(request, "Request unavailable", GENERIC, 400)
        # Opening the emailed link must not send anything, because mail programs
        # open links on their own. So the resident asks for the saved choices.
        return _render(request, {
            "mode": "preferences_start", "title": "Subscription preferences",
            "form": ConfirmForm(initial={"token": token}), "action": PREFERENCES_URL,
        })
    action = request.POST.get("action", "save")
    data = request.POST
    try:
        if action == "read" and data.get("again"):
            data = data.copy()
            data["token"] = _entry(request, data["again"]).get("token", "")
        seen = data.get("seen") if action == "save" else None
        old_page = bool(seen) and not (
            _entry(request, seen).get("current")
            and _entry(request, seen).get("token") == data.get("token"))
    except Exception:  # noqa: BLE001 - an unreadable session must not show details
        return _message(request, "Request unavailable", GENERIC, 503)
    if old_page:
        return _again(request, "Your choices were not saved", OUT_OF_DATE, seen, 409)
    form = (PreferencesForm if action == "save" else ConfirmForm)(data)
    valid = form.is_valid()
    if "token" in form.errors or action not in {"read", "stop", "save"}:
        return _message(request, "Request unavailable", GENERIC, 400)
    if not valid:
        return _choices_page(request, form, 400)
    try:
        if action == "read":
            return _submit_preferences(request, {"token": form.cleaned_data["token"]})
        if action == "stop":
            return _submit_preferences(request, {
                "token": form.cleaned_data["token"], "active": False})
        return _submit_preferences(request, form.payload())
    except Exception:
        return _message(request, "Request unavailable", GENERIC, 503)


@require_GET
def command_status(request, command_id):
    try:
        row = read_owned(_session_key(request), command_id)
    except Exception:
        return _message(request, "Request unavailable", GENERIC, 404)
    state = row.get("state")
    if state == "completed":
        try:
            entry = _entry(request, command_id)
        except Exception:  # noqa: BLE001 - show the plain message without the session
            entry = {}
        saved = row.get("result")
        if entry and not entry["current"]:
            return _again(request, "Request complete", COMPLETE, command_id)
        if entry and isinstance(saved, dict):
            language = saved.get("language")
            return _choices_page(request, PreferencesForm(initial={
                "token": entry["token"],
                "seen": str(command_id),
                "topic": saved.get("topics"),
                "language": language if language in dict(LANGUAGES) else "",
                "active": saved.get("active") is True,
            }))
        return _message(request, "Request complete", COMPLETE)
    if state == "failed":
        return _message(request, "Request not completed", GENERIC, 502)
    return _render(request, {
        "mode": "pending",
        "title": "Request in progress",
        "message": PENDING,
        "status_url": request.path,
    })
