# SPDX-License-Identifier: Apache-2.0
import unicodedata
import uuid

from django import forms

from .plain_form import PlainForm
from .records_store import valid_token
from .resident_forms import SecretInput

MAX_TEXT = 20_000
MAX_ANSWER = 8_000
NOT_OPEN = (
    "This link does not open a request. "
    "Check that you copied all of it, or contact the town."
)


class PlainText(forms.CharField):
    """Text as the person sees it: one mark for each line end, no invisible controls.

    A browser counts a line end as one character but sends two, so the limit is
    counted here on the same text that the person typed.
    """
    def to_python(self, value):
        if isinstance(value, str):
            value = value.replace("\r\n", "\n").replace("\r", "\n")
            value = "".join(
                char for char in value if char in "\n\t" or unicodedata.category(char) != "Cc")
        return super().to_python(value)

    def validate(self, value):
        super().validate(value)
        if len(value) > self.max_length:
            raise forms.ValidationError(
                f"This text is too long. You can use up to {self.max_length:,} characters. "
                f"You used {len(value):,}.", code="max_length")

    def widget_attrs(self, widget):
        # With "maxlength" a browser cuts pasted text without a word.
        attrs = super().widget_attrs(widget)
        attrs.pop("maxlength", None)
        return attrs


def _box(rows):
    return forms.Textarea(attrs={"rows": rows})


class _SentForm(PlainForm):
    """A form with an id, so that the same form sent twice counts once."""
    command_id = forms.CharField(required=False, widget=forms.HiddenInput, initial=uuid.uuid4)

    def clean_command_id(self):
        try:
            return str(uuid.UUID(self.cleaned_data["command_id"][:64]))
        except ValueError:
            # Without an id, the same text from the same browser counts once.
            return ""

    def too_long(self):
        return any(error.code == "max_length"
                   for errors in self.errors.as_data().values() for error in errors)


class RecordsRequestForm(_SentForm):
    text = PlainText(
        max_length=MAX_TEXT, label="What records do you want?", widget=_box(8),
        help_text="Say what, from when, and about whom or what. One request is enough.",
        error_messages={"required": "Write which records you want."})
    name = PlainText(
        max_length=200, required=False, label="Your name (optional)",
        widget=forms.TextInput(attrs={"autocomplete": "name"}))
    contact = PlainText(
        max_length=500, required=False, label="Email or phone (optional)",
        widget=forms.TextInput(attrs={"autocomplete": "email"}),
        help_text="The town uses this only to reach you about this request.")


class RecordsAnswerForm(_SentForm):
    text = PlainText(
        max_length=MAX_ANSWER, label="Your answer", widget=_box(6),
        error_messages={"required": "Write your answer."})


class RecordsOpenForm(PlainForm):
    code = forms.CharField(
        max_length=2000, label="Private link or private code",
        widget=SecretInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
        help_text="You can paste the whole link. The code is its last part.",
        error_messages={"required": "Paste your private link or code.", "max_length": NOT_OPEN})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, auto_id="open-%s", **kwargs)

    def clean_code(self):
        value = self.cleaned_data["code"].strip().rstrip("/").rsplit("/", 1)[-1]
        if not valid_token(value):
            raise forms.ValidationError(NOT_OPEN, code="not-open")
        return value
