# SPDX-License-Identifier: Apache-2.0
"""Build the resident household context from an own-read result."""
from .parks_catalog import read_catalog
from .parks_forms import (
    CancelForm,
    CheckoutForm,
    CheckoutReadForm,
    ParticipantEditForm,
    ParticipantForm,
    RegistrationForm,
    RescheduleForm,
)


def _rows(result, key):
    rows = result.get(key) if isinstance(result, dict) else None
    return rows if isinstance(rows, list) else []


def published_catalog():
    """Return the published catalogue, or None when it is missing or too old."""
    try:
        cached = read_catalog()
    except Exception:  # noqa: BLE001 - unavailable cache must not block own records
        return None
    if not isinstance(cached, dict) or cached.get("available") is False:
        return None
    catalog = cached.get("catalog")
    return catalog if isinstance(catalog, dict) else None


def rows_by_id(catalog, key):
    rows = (catalog or {}).get(key)
    return {
        str(row.get("id")): row for row in (rows if isinstance(rows, list) else [])
        if isinstance(row, dict)
    }


def booking_zone(result, booking_id):
    """Return the time zone name of the place in one of the resident's bookings."""
    resources = rows_by_id(published_catalog(), "resources")
    for row in _rows(result, "bookings"):
        if str(row.get("id")) == str(booking_id):
            return resources.get(str(row.get("resource_id")), {}).get("timezone")
    return None


def find_item(result, kind, item_id):
    """Describe one own booking or registration in words, or return None."""
    context = household_context(result, "")
    rows = context["bookings" if kind == "booking" else "registrations"]
    for item in rows:
        if str(item["record"].get("id")) == str(item_id):
            return item
    return None


def cancel_page(result, kind, item_id, command_id, form=None):
    """Return the page that shows what will be cancelled, or None without the item."""
    item = find_item(result, kind, item_id)
    if item is None:
        return None
    return {
        "mode": "cancel",
        "title": "Check before you cancel",
        "kind": kind,
        "item": item,
        "context_id": str(command_id),
        "form": form or CancelForm(initial={
            "expected_revision": item["record"].get("revision")}),
        "household_page": "/parks/commands/%s/" % command_id,
    }


# A template stops with an error when a filter argument is missing, so every
# name that the templates pass to a filter has a value here.
_NOT_LISTED = {"name": "", "zone": None, "starts_at": None, "ends_at": None}


def _participant_edit_form(participant):
    snapshot = participant.get("snapshot")
    if not isinstance(snapshot, dict):
        snapshot = {}
    return ParticipantEditForm(initial={
        "participant_id": participant.get("id"),
        "expected_revision": participant.get("revision"),
        "name": snapshot.get("name", ""),
        "birth_date": snapshot.get("birth_date"),
        "accommodations": snapshot.get("accommodations", ""),
    }, auto_id="participant-%s-%%s" % participant.get("id"))


def _registration_forms(catalog, participants, selected_session):
    if (catalog is None or not isinstance(catalog.get("programs"), list)
            or not isinstance(catalog.get("sessions"), list)):
        return [], True

    programs = rows_by_id(catalog, "programs")
    forms = []
    for session in catalog["sessions"]:
        if not isinstance(session, dict) or session.get("state") != "open":
            continue
        session_id = session.get("id")
        program = programs.get(str(session.get("program_id")), {})
        if selected_session not in (None, "") and str(session_id) != str(selected_session):
            continue
        forms.append({
            "session": session,
            "program_title": program.get("title", ""),
            "zone": program.get("timezone"),
            "form": RegistrationForm(
                initial={
                    "session_id": session_id,
                    "expected_session_revision": session.get("revision"),
                },
                own_participants=participants,
                auto_id="session-%s-%%s" % session_id,
            ),
        })
    return forms, False


def household_context(result, command_id, selected_session=None):
    """Return the household view model, using only the public catalogue cache."""
    result = result if isinstance(result, dict) else {}
    participants = _rows(result, "participants")
    bookings = _rows(result, "bookings")
    registrations = _rows(result, "registrations")
    obligations = _rows(result, "obligations")
    payment_intents = _rows(result, "payment_intents")

    # The catalogue adds names and time zones. Own records are shown without it.
    catalog = published_catalog()
    registration_forms, catalog_unavailable = _registration_forms(
        catalog, participants, selected_session
    )
    resources = rows_by_id(catalog, "resources")
    programs = rows_by_id(catalog, "programs")
    sessions = rows_by_id(catalog, "sessions")
    names = {
        str(row.get("id")): row["snapshot"].get("name", "")
        for row in participants if isinstance(row.get("snapshot"), dict)
    }

    def booking(row):
        place = resources.get(str(row.get("resource_id")), {})
        return {
            "record": row,
            "name": place.get("name", ""),
            "zone": place.get("timezone"),
            "starts_at": row.get("starts_at"),
            "ends_at": row.get("ends_at"),
        }

    def registration(row):
        session = sessions.get(str(row.get("session_id")), {})
        program = programs.get(str(session.get("program_id")), {})
        return {
            "record": row,
            "name": program.get("title", ""),
            "zone": program.get("timezone"),
            "starts_at": session.get("starts_at"),
            "ends_at": session.get("ends_at"),
            "person": names.get(str(row.get("participant_id")), ""),
        }

    booked = [booking(row) for row in bookings]
    registered = [registration(row) for row in registrations]
    owed_for = {
        str(item["record"].get("id")): item for item in booked + registered
    }

    return {
        "mode": "household",
        "title": "Household",
        "context_id": command_id,
        "household": result.get("household"),
        "participant_form": ParticipantForm(auto_id="new-participant-%s"),
        "participants": [
            {"record": row, "edit_form": _participant_edit_form(row)}
            for row in participants
        ],
        "bookings": [
            {
                **item,
                "reschedule_form": RescheduleForm(
                    initial={"expected_revision": item["record"].get("revision")},
                    auto_id="booking-%s-move-%%s" % item["record"].get("id"),
                    zone_name=item["zone"],
                ),
            }
            for item in booked
        ],
        "registrations": registered,
        "obligations": [
            {
                "record": {"currency": "", **row},
                "owed_for": owed_for.get(str(row.get("entity_id")), _NOT_LISTED),
                "payment_form": CheckoutForm(
                    initial={"obligation_id": row.get("id")},
                    auto_id="obligation-%s-%%s" % row.get("id"),
                ),
            }
            for row in obligations
        ],
        "payment_intents": [
            {
                "record": {"currency": "", **row},
                "read_form": CheckoutReadForm(
                    initial={"intent_id": row.get("id")},
                    auto_id="checkout-%s-%%s" % row.get("id"),
                ),
            }
            for row in payment_intents
        ],
        "registration_forms": registration_forms,
        "catalog_unavailable": catalog_unavailable,
    }
