# SPDX-License-Identifier: Apache-2.0
"""The private links that one browser has open, encrypted in its server session.

A page address holds a random id that means something only in this session. So
an address in a log or in a message opens nothing in another browser,
and it looks the same for a link that exists and for one that does not. In the same
browser it opens the request until the session ends, as for the 311 pages.
"""
import hmac
import json
import uuid
from datetime import timedelta

from django.contrib.sessions.models import Session
from django.db import transaction
from django.utils import timezone

from .records_store import TooManyHere
from .resident_inbox import ResidentInboxUnavailable, _decrypt, _fernet, _hour_limit
from .session_store import RECORDS_VAULT as VAULT_KEY

LINK_LIMIT = 50


def _read(raw):
    empty = {"links": {}, "sent": []}
    if not raw:
        return empty
    cipher = _fernet()
    try:
        vault = _decrypt(cipher, str(raw))
    except ResidentInboxUnavailable:
        # The city replaced the key file. The person can open the link again.
        return empty
    if not isinstance(vault, dict) or not isinstance(vault.get("links"), dict):
        return empty
    return {"links": vault["links"], "sent": list(vault.get("sent") or [])}


def ensure(session):
    """Give this browser a session before a transaction that may roll back."""
    session.get(VAULT_KEY)
    if not session.session_key:
        session.create()


def remember(session, token, sent=False):
    """Put one link into the session, save it now, and return its page id.

    The caller has called ``ensure``.
    """
    def add(vault):
        if sent:
            now = timezone.now()
            hour_ago = (now - timedelta(hours=1)).timestamp()
            vault["sent"] = [moment for moment in vault["sent"] if moment > hour_ago]
            if len(vault["sent"]) >= _hour_limit():
                raise TooManyHere
            vault["sent"].append(now.timestamp())
        link_id = next((name for name, known in vault["links"].items()
                        if hmac.compare_digest(known, token)), None)
        if link_id is None:
            link_id = str(uuid.uuid4())
            vault["links"][link_id] = token
            for stale in list(vault["links"])[:-LINK_LIMIT]:
                del vault["links"][stale]
        return link_id

    return _change(session, add)


def forget(session, link_id):
    """Take one link out of this browser. The link itself still works."""
    session.get(VAULT_KEY)  # loading takes the key from a session that has ended
    if session.session_key:
        _change(session, lambda vault: vault["links"].pop(str(link_id), None))


def _change(session, change):
    """Change the vault and save it now.

    Two tabs can do this at the same time, so the stored session is read again
    under a lock.
    """
    with transaction.atomic():
        row = Session.objects.select_for_update().filter(
            pk=session.session_key, expire_date__gt=timezone.now()).first()
        stored = row.get_decoded() if row else {}
        if row is not None and not session.modified:
            # Saving writes the whole session, so take what another tab has
            # saved since, for example a 311 token.
            session.update(stored)
            session.modified = False
        vault = _read(stored.get(VAULT_KEY))
        result = change(vault)
        body = json.dumps(vault, separators=(",", ":")).encode("ascii")
        before = session.get(VAULT_KEY), session.modified
        session[VAULT_KEY] = _fernet().encrypt(body).decode("ascii")
        session.changes_records = True
        try:
            session.save()
        except Exception:
            session[VAULT_KEY], session.modified = before
            raise
        finally:
            session.changes_records = False
        # Saved here. A second save at the end of the request could undo what
        # another tab saves in between. A new session still sends its cookie.
        session.modified = before[1]
    return result


def token_of(session, link_id):
    """The token behind a page address of this browser, or None."""
    value = _read(session.get(VAULT_KEY))["links"].get(str(link_id))
    return value if isinstance(value, str) else None


def put_back(session, raw):
    """Forget what a transaction that rolled back had put into the session."""
    changed = session.modified
    session[VAULT_KEY] = raw
    session.modified = changed
