import assert from "node:assert/strict";
import { renderAddSection, renderSettingsSection } from "../src/records/pile-render.ts";
import { createPileClient } from "../src/records/pile-client.ts";

const imapMailbox = {
  configured: true,
  kind: "imap",
  host: "mail.example.invalid",
  port: 993,
  username: "records@example.invalid",
  folder: "INBOX",
  last_read_at: null,
  last_problem: null,
};
const signedInMailbox = {
  configured: true,
  kind: "microsoft",
  address: "records@example.invalid",
  shared: false,
  client_id: "22222222-2222-4222-8222-222222222222",
  tenant_id: "11111111-1111-4111-8111-111111111111",
  signed_in_as: "records@example.invalid",
  signed_in_at: "2027-08-21 08:01",
  read_from: null,
  host: "",
  port: 993,
  username: "",
  folder: "Inbox",
  last_read_at: null,
  last_problem: null,
};
const baseSettings = (mailbox) => ({
  version: 1,
  rule_id: null,
  after_hours_cutoff: null,
  count_only_open_weekdays: false,
  open_weekdays: [0, 1, 2, 3, 4],
  closed_dates: [],
  not_kept: [],
  rules: [],
  mailbox,
});
const html = (opts = {}, mailbox = imapMailbox) =>
  renderSettingsSection({ open: true, settings: baseSettings(mailbox), ...opts });

// --- Mailbox login section: choices, forms, status ---
const imap = html();
assert.ok(imap.includes('data-pile-mailbox-kind value="imap" checked'));
assert.ok(imap.includes('data-pile-mailbox-kind value="microsoft"'));
assert.ok(imap.includes('data-pile-mailbox-kind value="google"'));
assert.ok(imap.includes("Choose the mail service. Microsoft 365 and Google sign in through your web browser."));
assert.ok(imap.includes("Save mailbox login"));
assert.ok(imap.includes("Forget login"));
assert.ok(!imap.includes("Sign in with Microsoft"));
assert.ok(!imap.includes("Sign in with Google"));
assert.ok(!imap.includes("Microsoft 365 does not allow a password login"));
assert.ok(!imap.includes("data-pile-mailbox-sign-in-form"));

const ms = html({ mailboxKind: "microsoft" });
assert.ok(ms.includes("data-pile-mailbox-sign-in-form"));
assert.ok(ms.includes("Your Microsoft 365 administrator must do 7 steps once."));
assert.equal((ms.match(/<details class="pile-help">/g) || []).length, 1);
assert.ok(ms.includes("Open entra.microsoft.com and sign in as administrator."));
assert.ok(ms.includes("Mail.Read.Shared instead"));
assert.ok(ms.includes('name="client_id"'));
assert.ok(ms.includes('name="tenant_id"'));
assert.ok(ms.includes('name="address"'));
assert.ok(ms.includes('name="folder" value="Inbox"'));
assert.ok(ms.includes('name="read_from"'));
assert.ok(ms.includes('name="shared"'));
assert.ok(ms.includes('data-pile-shared-note hidden'));
assert.ok(ms.includes("Sign in with Microsoft"));
assert.ok(!ms.includes("Save mailbox login"));
assert.ok(!ms.includes('type="password"'));

const google = html({ mailboxKind: "google" });
assert.ok(google.includes("Your Google Workspace administrator must do 6 steps once."));
assert.ok(google.includes("Trust internal apps"));
assert.ok(google.includes("Internal"));
assert.ok(google.includes('name="client_secret" value=""'));
assert.ok(google.includes('placeholder=""'));
assert.ok(google.includes("Sign in with Google"));
assert.ok(!google.includes('name="tenant_id"'));
assert.ok(!google.includes('name="shared"'));

const googleSaved = html(
  { mailboxKind: "google" },
  { ...signedInMailbox, kind: "google", tenant_id: "", signed_in_as: "records@example.invalid" },
);
assert.ok(googleSaved.includes('placeholder="Leave empty to keep the saved one."'));

// Shared staff PC never gets a start button or browser-open action.
const sharedMs = html({ mailboxKind: "microsoft", isSharedStaff: true });
assert.ok(sharedMs.includes("Do the mailbox sign-in on the city host PC."));
assert.ok(!sharedMs.includes('data-pile-action="start-mailbox-sign-in"'));
const sharedGoogle = html({ mailboxKind: "google", isSharedStaff: true });
assert.ok(sharedGoogle.includes("Do the mailbox sign-in on the city host PC."));
assert.ok(!sharedGoogle.includes('data-pile-action="start-mailbox-sign-in"'));
const sharedSignedIn = html({ isSharedStaff: true }, signedInMailbox);
assert.ok(sharedSignedIn.includes("Signed in with Microsoft as records@example.invalid since August 21."));
assert.ok(sharedSignedIn.includes("Forget sign-in"));
assert.ok(!sharedSignedIn.includes('data-pile-action="sign-in-again"'));

// Sign-in panel: waiting, ready, failed. The browser address is never rendered.
const openUrl = "https://login.microsoftonline.com/11111111-1111-4111-8111-111111111111/oauth2/v2.0/authorize?state=made-up-state";
const waiting = html({
  mailboxKind: "microsoft",
  signIn: { id: "11111111-1111-4111-8111-111111111777", state: "waiting", open_url: openUrl, ends_at: "2027-08-21 08:10" },
});
assert.ok(waiting.includes("Your web browser is open. Sign in there, then come back here. This stops after 10 minutes."));
assert.ok(waiting.includes('data-pile-action="cancel-mailbox-sign-in"'));
assert.ok(!waiting.includes("made-up-state"));
assert.ok(!waiting.includes("open_url"));
assert.ok(waiting.includes('data-pile-mailbox-kind value="microsoft" checked disabled'));

const ready = html({
  mailboxKind: "microsoft",
  signIn: { id: "11111111-1111-4111-8111-111111111777", state: "ready", message: "You signed in as records@example.invalid." },
});
assert.ok(ready.includes("You signed in as records@example.invalid."));
assert.ok(ready.includes("Use this mailbox"));
assert.ok(ready.includes(">Cancel<"));

const failed = html({
  mailboxKind: "microsoft",
  signIn: { id: "11111111-1111-4111-8111-111111111777", state: "failed", message: "The sign-in was not finished. Nothing was changed." },
});
assert.ok(failed.includes("The sign-in was not finished. Nothing was changed."));
assert.ok(failed.includes(">Dismiss<"));
assert.ok(!failed.includes('checked disabled'));

// Signed-in mailbox status, last read, problem line, and escaping.
const signed = html({}, signedInMailbox);
assert.ok(signed.includes("Signed in with Microsoft as records@example.invalid since August 21."));
assert.ok(signed.includes("Not read yet."));
assert.ok(signed.includes('data-pile-action="sign-in-again"'));
assert.ok(signed.includes('data-pile-action="forget-mailbox"'));
assert.ok(signed.includes("Forget sign-in"));
const problem = html({}, { ...signedInMailbox, last_read_at: "2027-08-21 08:00", last_problem: "The sign-in ended. Sign in again." });
assert.ok(problem.includes("Last read:"));
assert.ok(problem.includes("The sign-in ended. Sign in again."));
assert.ok(problem.includes('data-pile-action="sign-in-again"'));
const escaped = html({}, { ...signedInMailbox, signed_in_as: '<img src=x onerror="alert(1)">' });
assert.ok(!escaped.includes("<img src=x"));
assert.ok(escaped.includes("&lt;img src=x"));

// Add section mailbox line for a signed-in mailbox and for IMAP.
const addSigned = renderAddSection({ open: true, settings: baseSettings(signedInMailbox) });
assert.ok(addSigned.includes("Mailbox: records@example.invalid with Microsoft 365 (Inbox)"));
const addGoogle = renderAddSection({ open: true, settings: baseSettings({ ...signedInMailbox, kind: "google", signed_in_as: "" }) });
assert.ok(addGoogle.includes("Mailbox: records@example.invalid with Google (Inbox)"));
const addImap = renderAddSection({ open: true, settings: baseSettings(imapMailbox) });
assert.ok(addImap.includes("Mailbox: records@example.invalid on mail.example.invalid (INBOX)"));
const addNone = renderAddSection({ open: true, settings: baseSettings({ configured: false }) });
assert.ok(addNone.includes("No mailbox login is set up yet. Open Settings to add it."));

// --- Client adapter: strict command names and argument shapes ---
const calls = [];
const invoke = async (command, args) => {
  calls.push({ command, args });
  return { ok: true };
};
const client = createPileClient(invoke);
const startPayload = {
  kind: "microsoft",
  client_id: "22222222-2222-4222-8222-222222222222",
  tenant_id: "11111111-1111-4111-8111-111111111111",
  client_secret: null,
  address: "records@example.invalid",
  shared: false,
  folder: "Inbox",
  read_from: null,
};
await client.startMailboxSignIn(startPayload);
assert.deepEqual(calls[0], {
  command: "records_domain_request",
  args: { request: { operation: "start-pile-mailbox-sign-in", ...startPayload } },
});
await client.getMailboxSignIn("11111111-1111-4111-8111-111111111777");
assert.deepEqual(calls[1], {
  command: "records_domain_request",
  args: { request: { operation: "get-pile-mailbox-sign-in", id: "11111111-1111-4111-8111-111111111777" } },
});
await client.useMailboxSignIn("11111111-1111-4111-8111-111111111777", 3);
assert.deepEqual(calls[2], {
  command: "records_domain_request",
  args: { request: { operation: "use-pile-mailbox-sign-in", id: "11111111-1111-4111-8111-111111111777", version: 3 } },
});
await client.cancelMailboxSignIn("11111111-1111-4111-8111-111111111777");
assert.deepEqual(calls[3], {
  command: "records_domain_request",
  args: { request: { operation: "cancel-pile-mailbox-sign-in", id: "11111111-1111-4111-8111-111111111777" } },
});
await client.openMailSignInBrowser(openUrl);
assert.deepEqual(calls[4], {
  command: "open_mail_sign_in",
  args: { url: openUrl },
});
assert.equal(Object.keys(calls[4].args).length, 1);
assert.equal(calls.length, 5);

console.log("PASS: Mailbox sign-in screens choose the mail service, render waiting/ready/failed states without the browser address, hide sign-in on shared staff PCs, and the client sends strict payloads.");
