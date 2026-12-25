# SPDX-License-Identifier: Apache-2.0
"""The last recovery step must show the resident the replacement token."""
import os
import tempfile
import uuid
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.test import TestCase, override_settings

from website.resident_inbox import acknowledge_command, claim_commands

REQUEST_ID = "f3f77169-08fd-4d37-896e-777c5e6415c1"


@override_settings(SECURE_SSL_REDIRECT=False, SESSION_COOKIE_SECURE=False,
                   CSRF_COOKIE_SECURE=False)
class RecoveryPageTests(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        key = os.path.join(directory.name, "resident.key")
        with open(key, "wb") as handle:
            handle.write(Fernet.generate_key())
        environment = patch.dict(os.environ, {"TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE": key})
        environment.start()
        self.addCleanup(environment.stop)

    def test_completed_recovery_shows_tracking_number_and_new_token(self):
        command_id = str(uuid.uuid4())
        sent = self.client.post("/service-requests/recover/", {
            "action": "complete", "command_id": command_id,
            "challenge_id": str(uuid.uuid4()), "code": "123456",
        })
        self.assertContains(sent, "being processed")
        session_key = self.client.session.session_key
        claimed, = claim_commands(session_key)
        acknowledge_command(
            session_key, claimed["id"], claimed["lease_id"], claimed["payload_sha256"],
            {"recovered": True, "request": {"id": REQUEST_ID}})

        page = self.client.get(f"/service-requests/commands/{command_id}/")
        self.assertContains(page, "Access restored")
        self.assertContains(page, "<code>TL311-f3f7716908fd4d37896e777c5e6415c1</code>", html=True)
        self.assertContains(page, f"<code>{claimed['payload']['new_token']}</code>", html=True)
        self.assertEqual(page["Referrer-Policy"], "no-referrer")
