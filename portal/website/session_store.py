# SPDX-License-Identifier: Apache-2.0
"""Django's database sessions, where only the records pages change their own part.

A session is saved as a whole. Without this, a 311 or Parks page that was opened
before a records request was sent would write back the session without its new
private link, and the person could never open that request again.
"""
from django.contrib.sessions.backends.db import SessionStore as DatabaseSession
from django.db import transaction

RECORDS_VAULT = "records_requests_vault"


class SessionStore(DatabaseSession):
    changes_records = False  # records_session sets this while it saves

    def save(self, must_create=False):
        if must_create or self.session_key is None or self.changes_records:
            return super().save(must_create)
        with transaction.atomic():
            self._take_stored_links()
            return super().save(must_create)

    def cycle_key(self):
        """A sign-in copies the session to a new key: copy the links of now."""
        with transaction.atomic():
            self._take_stored_links()
            super().cycle_key()

    def _take_stored_links(self):
        mine = self._get_session()
        row = self.model.objects.select_for_update().filter(pk=self.session_key).first()
        if row is None:
            return
        stored = self.decode(row.session_data).get(RECORDS_VAULT)
        if stored is None:
            mine.pop(RECORDS_VAULT, None)
        else:
            mine[RECORDS_VAULT] = stored
