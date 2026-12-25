# SPDX-License-Identifier: Apache-2.0
"""Base form for residents: every required field says so in its label."""
from django import forms
from django.forms.utils import pretty_name


class PlainForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if field.required and not field.widget.is_hidden:
                field.label = "%s (required)" % (field.label or pretty_name(name))
