# SPDX-License-Identifier: Apache-2.0
"""Django forms for resident parks and recreation operations."""
import uuid
from datetime import date, datetime, timedelta, timezone as dt_timezone

from django import forms
from django.core.validators import RegexValidator
from django.utils.dateformat import format as date_format

from . import local_time
from .plain_form import PlainForm

BCP47 = RegexValidator(
    r"^[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})?$",
    "Enter a short language code, for example en or es.",
)
LOCAL_FORMAT = "%Y-%m-%dT%H:%M"
NO_DATE = "Enter a date and a time, for example 2027-07-04T14:00."
NO_OFFSET = (
    "Enter the date, the time and the difference from UTC, "
    "for example 2027-07-04T14:00-06:00."
)


def _parse(raw):
    """Return the datetime in ``raw``, or None. A date without a time is not enough."""
    if isinstance(raw, str):
        raw = raw.strip()
        if len(raw) <= len("2027-07-04T"):
            return None
        try:
            raw = datetime.fromisoformat(raw)
        except ValueError:
            return None
    if not isinstance(raw, datetime) or not 2000 <= raw.year <= 2100:
        return None
    return raw


class LocalDateTimeInput(forms.DateTimeInput):
    """A date and time picker on the clock of the place that is booked."""
    input_type = "datetime-local"
    zone = None

    def format_value(self, value):
        moment = _parse(value)
        if moment is None or self.zone is None:
            return super().format_value(value)
        if moment.utcoffset() is not None:
            moment = moment.astimezone(self.zone)
        return moment.strftime(LOCAL_FORMAT)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        # A picker drops text that it cannot read. Show it in a plain text box,
        # so the resident can correct what they typed.
        if self.zone is None or (value and _parse(value) is None):
            context["widget"]["type"] = "text"
        return context


class PlaceDateTimeField(forms.DateTimeField):
    """Read a clock time in the place's time zone, or an ISO time with an offset."""
    widget = LocalDateTimeInput
    zone = None

    def to_python(self, value):
        if value in self.empty_values:
            return None
        moment = _parse(value)
        if moment is None:
            raise forms.ValidationError(NO_DATE if self.zone else NO_OFFSET)
        if moment.utcoffset() is not None:
            return moment
        if self.zone is None:
            raise forms.ValidationError(NO_OFFSET)
        found = local_time.readings(moment, self.zone)
        if not found:
            later = local_time.after_gap(moment, self.zone)
            raise forms.ValidationError(
                "The clocks go forward on that day, so %s does not exist. "
                "Choose %s or later." % (
                    date_format(moment, "P"), date_format(later, "P")))
        return found[0]


class PlaceTimesForm(PlainForm):
    """Start and end times read on the clock of one place."""
    def __init__(self, *args, zone_name=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.zone = local_time.zone(zone_name)
        self._twice = {}
        if self.zone:
            help_text = "Use the local time at this place: %s." % local_time.zone_words(zone_name)
        else:
            help_text = "Include the difference from UTC, for example 2027-07-04T14:00-06:00."
        for name in ("starts_at", "ends_at"):
            field = self.fields[name]
            field.zone = field.widget.zone = self.zone
            field.help_text = help_text
            if self.is_bound and self.zone:
                self._ask_which(name)

    def _ask_which(self, name):
        """When the clocks go back an hour happens twice, so ask which one is meant."""
        moment = _parse(self.data.get(self.add_prefix(name)))
        if moment is None or moment.utcoffset() is not None:
            return
        found = local_time.readings(moment, self.zone)
        if len(found) != 2:
            return
        self._twice[name] = found
        clock = date_format(moment, "P")
        self.fields[name + "_clock"] = forms.ChoiceField(
            label="Which %s for %s (required)" % (
                clock, "the start" if name == "starts_at" else "the end"),
            choices=(
                ("", "Choose one"),
                ("first", "The first %s (%s), before the clocks go back" % (clock, found[0].tzname())),
                ("second", "The second %s (%s), after the clocks go back" % (clock, found[1].tzname())),
            ),
            error_messages={"required": (
                "The clocks go back on that day, so %s happens twice. "
                "Choose which one you mean." % clock)},
        )
        order = list(self.fields)
        order.remove(name + "_clock")
        order.insert(order.index(name) + 1, name + "_clock")
        self.order_fields(order)

    def clean(self):
        cleaned = super().clean()
        for name, found in self._twice.items():
            choice = cleaned.get(name + "_clock")
            if choice and cleaned.get(name):
                cleaned[name] = found[choice == "second"]
        starts, ends = cleaned.get("starts_at"), cleaned.get("ends_at")
        # Compare real moments: on one clock, 1:15 can come after 1:30.
        if starts and ends and not self.has_error("starts_at_clock") and not self.has_error(
                "ends_at_clock") and _utc(ends) <= _utc(starts):
            self.add_error("ends_at", "The end must be after the start.")
        return cleaned


def _utc(value):
    return value.astimezone(dt_timezone.utc)


def _iso_utc(value):
    return _utc(value).isoformat()


class HouseholdForm(PlainForm):
    contact_name = forms.CharField(
        max_length=200, widget=forms.TextInput(attrs={"autocomplete": "name"}))
    email = forms.EmailField(
        max_length=254, widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    phone = forms.CharField(
        max_length=50, required=False, widget=forms.TextInput(attrs={"autocomplete": "tel"}))
    address = forms.CharField(
        max_length=1000, required=False,
        widget=forms.Textarea(attrs={"autocomplete": "street-address"}))
    language = forms.CharField(
        max_length=16, initial="en", validators=[BCP47],
        help_text="The short code of your language, for example en for English or es for Spanish.")

    def payload(self):
        data = self.cleaned_data
        return {
            "household": {
                "contact_name": data["contact_name"],
                "email": data["email"],
                "phone": data["phone"],
                "address": data["address"],
                "language": data["language"],
            }
        }


class ParticipantForm(PlainForm):
    name = forms.CharField(max_length=200)
    birth_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    accommodations = forms.CharField(
        max_length=5000, required=False, widget=forms.Textarea
    )

    def clean_birth_date(self):
        value = self.cleaned_data["birth_date"]
        if value > date.today():
            raise forms.ValidationError("Birth date cannot be in the future.")
        return value

    def payload(self):
        data = self.cleaned_data
        return {
            "participant": {
                "name": data["name"],
                "birth_date": data["birth_date"].isoformat(),
                "accommodations": data["accommodations"],
            }
        }


class BookingForm(PlaceTimesForm):
    resource_id = forms.UUIDField(widget=forms.HiddenInput)
    expected_resource_revision = forms.IntegerField(
        min_value=1, widget=forms.HiddenInput
    )
    starts_at = PlaceDateTimeField()
    ends_at = PlaceDateTimeField()
    purpose = forms.CharField(max_length=2000, widget=forms.Textarea)
    repeat_weeks = forms.IntegerField(
        min_value=1, max_value=52, initial=1, label="Number of weeks",
        help_text=(
            "Enter 1 for one booking. Enter 2 to 52 to book the same day of the "
            "week and the same local time for that many weeks in a row."),
        widget=forms.NumberInput(attrs={"min": 1, "max": 52}),
    )

    def clean(self):
        cleaned = super().clean()
        starts = cleaned.get("starts_at")
        ends = cleaned.get("ends_at")
        weeks = cleaned.get("repeat_weeks")
        if starts and ends and weeks:
            for index in range(1, weeks):
                for moment in (starts, ends):
                    later = moment + timedelta(weeks=index)
                    if later.tzinfo is self.zone and self.zone and len(
                            local_time.readings(later.replace(tzinfo=None), self.zone)) != 1:
                        self.add_error("repeat_weeks", (
                            "The clocks change on %s, so that time is missing or "
                            "happens twice. Book fewer weeks, and book that day "
                            "on its own." % date_format(later, "F j, Y")))
                        return cleaned
            # The first week keeps the exact moment, which can be the second of
            # two equal clock times; adding a timedelta would forget that.
            cleaned["occurrences"] = [
                {
                    "starts_at": _iso_utc(starts + timedelta(weeks=index) if index else starts),
                    "ends_at": _iso_utc(ends + timedelta(weeks=index) if index else ends),
                }
                for index in range(weeks)
            ]
        return cleaned

    def payload(self):
        data = self.cleaned_data
        return {
            "resource_id": str(data["resource_id"]),
            "expected_resource_revision": data["expected_resource_revision"],
            "occurrences": data["occurrences"],
            "purpose": data["purpose"],
        }


class AvailabilityForm(PlaceTimesForm):
    resource_id = forms.UUIDField(widget=forms.HiddenInput)
    starts_at = PlaceDateTimeField()
    ends_at = PlaceDateTimeField()

    def payload(self):
        data = self.cleaned_data
        return {
            "resource_id": str(data["resource_id"]),
            "starts_at": _iso_utc(data["starts_at"]),
            "ends_at": _iso_utc(data["ends_at"]),
        }


class CancelForm(PlainForm):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    reason = forms.CharField(max_length=2000, widget=forms.Textarea)

    def payload(self):
        data = self.cleaned_data
        return {
            "expected_revision": data["expected_revision"],
            "reason": data["reason"],
        }


class RescheduleForm(PlaceTimesForm, CancelForm):
    starts_at = PlaceDateTimeField()
    ends_at = PlaceDateTimeField()

    def payload(self):
        data = self.cleaned_data
        return {
            "expected_revision": data["expected_revision"],
            "reason": data["reason"],
            "starts_at": _iso_utc(data["starts_at"]),
            "ends_at": _iso_utc(data["ends_at"]),
        }


def _participant_choice(item):
    participant_id = item["id"]
    snapshot = item.get("snapshot") or {}
    return str(participant_id), str(snapshot.get("name", ""))


class RegistrationForm(PlainForm):
    session_id = forms.UUIDField(widget=forms.HiddenInput)
    expected_session_revision = forms.IntegerField(
        min_value=1, widget=forms.HiddenInput
    )
    participant_id = forms.ChoiceField(choices=(), label="Who to register")

    def __init__(self, *args, own_participants=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["participant_id"].choices = [
            _participant_choice(item) for item in (own_participants or [])
        ]

    def clean_participant_id(self):
        try:
            return str(uuid.UUID(str(self.cleaned_data["participant_id"])))
        except (ValueError, TypeError, AttributeError):
            raise forms.ValidationError("Choose one of your participants.")

    def payload(self):
        data = self.cleaned_data
        return {
            "session_id": str(data["session_id"]),
            "expected_session_revision": data["expected_session_revision"],
            "participant_id": data["participant_id"],
        }


class CheckoutForm(forms.Form):
    obligation_id = forms.UUIDField(widget=forms.HiddenInput)

    def payload(self):
        return {"obligation_id": str(self.cleaned_data["obligation_id"])}


class CheckoutReadForm(forms.Form):
    intent_id = forms.UUIDField(widget=forms.HiddenInput)

    def payload(self):
        return {"intent_id": str(self.cleaned_data["intent_id"])}


class RefreshForm(forms.Form):
    def payload(self):
        return {}


class ParticipantEditForm(ParticipantForm):
    participant_id = forms.UUIDField(widget=forms.HiddenInput)
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)

    def payload(self):
        data = super().payload()
        data.update({
            "participant_id": str(self.cleaned_data["participant_id"]),
            "expected_revision": self.cleaned_data["expected_revision"],
        })
        return data
