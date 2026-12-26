# SPDX-License-Identifier: Apache-2.0
import logging
import re

from django.apps import AppConfig

# A private records link has its secret in the address. Django writes the address
# of a refused request to its log, also before a view runs (for example for a
# wrong host name), so the secret is taken out here.
PRIVATE_ADDRESS = re.compile(r"(/records-requests/private/)[^\s?#\"']{1,2000}", re.IGNORECASE)
# The same secret in a mistyped address: 43 characters that stand alone.
SECRET = re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{43}(?![A-Za-z0-9_-])")
LOGGERS = (
    "django.request", "django.server", "django.security.csrf",
    "django.security.DisallowedHost", "django.security.RequestDataTooBig",
    "django.security.SuspiciousOperation",
)


def _hidden(value):
    if isinstance(value, str):
        return SECRET.sub("[hidden]", PRIVATE_ADDRESS.sub(r"\1[hidden]", value))
    return value


def hide_private_address(record):
    record.msg = _hidden(record.msg)
    if isinstance(record.args, tuple):
        record.args = tuple(_hidden(value) for value in record.args)
    return True


class WebsiteConfig(AppConfig):
    name = "website"

    def ready(self):
        for name in LOGGERS:
            logging.getLogger(name).addFilter(hide_private_address)
