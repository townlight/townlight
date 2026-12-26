# Mail sign-in: synthetic tenant test plan

Status: **plan only, not yet run.** The Microsoft 365 and Google Workspace sign-in code is proved against a local stand-in of the official endpoints, with made-up data. Live OAuth against a real Microsoft or Google tenant stays **unproven** until someone runs the checks below in a synthetic tenant. Do not say it works with a real mailbox until then.

No credentials, tokens, client secrets, or tenant IDs belong in any repository, issue, pull request, screenshot, or log. Use made-up test accounts only.

## 1. Microsoft 365 synthetic tenant

Use a Microsoft 365 Developer Program sandbox tenant (documented at Microsoft Learn: "Microsoft 365 Developer Program" and "Instant sandbox"). This is a test tenant with made-up users on the `<tenant>.onmicrosoft.com` domain, not a town's real tenant.

Suggested made-up accounts (replace `<tenant>` with the sandbox name):

| Purpose | Made-up account |
|---|---|
| Mailbox owner and clerk sign-in | `records.clerk@<tenant>.onmicrosoft.com` |
| Shared mailbox (open with own account) | `records.shared@<tenant>.onmicrosoft.com` |
| A second, unrelated account for the wrong-account check | `other.clerk@<tenant>.onmicrosoft.com` |

### App registration in the sandbox

Follow the 7 steps in [Sign in with Microsoft 365](records-mail-sign-in-microsoft-365.md), in the sandbox tenant:

1. Entra ID > App registrations > New registration.
2. Name: "Townlight request mailbox (synthetic test)". Account type: single tenant only.
3. Redirect: mobile and desktop apps, `http://localhost/townlight-mail`.
4. API permissions: Microsoft Graph > Delegated > `Mail.Read`. For the shared mailbox check, register a second app with `Mail.Read.Shared` instead.
5. Grant admin consent.
6. Copy only the Application (client) ID and Directory (tenant) ID into the test PC's Townlight settings, never into a file in the repo.

### Checks

- [ ] **M1 Normal sign-in**: choose Microsoft 365, enter the two IDs, `records.clerk@<tenant>.onmicrosoft.com`, folder `Inbox`. The browser opens `https://login.microsoftonline.com/...`, sign-in succeeds, Townlight shows who signed in, **Use this mailbox** saves it, and the status says "Signed in with Microsoft as records.clerk@<tenant>.onmicrosoft.com since <date>.".
- [ ] **M2 Read only**: send one made-up email to the mailbox. **Read the mailbox** shows the message once. The mailbox still has the same read/unread state, folder, and message count as before (check in Outlook on the web).
- [ ] **M3 Wrong account**: sign in as `other.clerk@<tenant>.onmicrosoft.com` for the `records.clerk` mailbox. Townlight refuses and says "You signed in as ..., but the mailbox is ..., or tick the shared mailbox box." Nothing is saved.
- [ ] **M4 Shared mailbox**: with the `Mail.Read.Shared` app, tick the shared mailbox box and sign in with `records.clerk` for `records.shared@<tenant>.onmicrosoft.com`. Townlight reads only the shared mailbox. With the box ticked, the wrong-account refusal does not appear. Untick the box: the wrong-account refusal appears again.
- [ ] **M5 Admin consent missing**: use an app whose admin consent was not granted. Townlight says "Microsoft needs your administrator's approval. Ask them to do step 6, then sign in again."
- [ ] **M6 Too-wide app**: add another permission (for example `Mail.ReadWrite`) to a test app. Townlight refuses with "This app can do more than read mail, so Townlight did not use it. Ask your administrator to leave only Mail.Read.".
- [ ] **M7 No read permission**: use an app with no `Mail.Read`. Townlight says Microsoft did not give the permission to read mail.
- [ ] **M8 Wrong registration**: use a client ID from another app or a wrong redirect. Townlight says Microsoft did not accept the app registration.
- [ ] **M9 Cancelled sign-in**: choose **Cancel** in the browser, or press **Cancel** in Townlight. The screen says "The sign-in was not finished. Nothing was changed." Nothing is saved.
- [ ] **M10 Timeout**: leave a sign-in open for 10 minutes. It ends by itself; the next poll says the sign-in is not open any more.
- [ ] **M11 Folder and date**: choose a folder name that does not exist (expect "Townlight did not find the folder <name> in this mailbox."). Then choose a folder that exists and a **Read mail that arrived on or after** date; only messages from that day on are read.
- [ ] **M12 Sign in again**: change the test account's password (or revoke the session / delete the app's consent). The next read shows a problem with **Sign in again**. After signing in again, reading works and nothing is lost.
- [ ] **M13 Forget sign-in**: choose **Forget sign-in**. Townlight says the sign-in was forgotten on this PC and reminds you to delete the app registration at Microsoft. The saved token is gone; **Read the mailbox** says no login is set up.
- [ ] **M14 Shared staff PC**: on a PC where Townlight is set as a shared staff PC, Settings shows "Do the mailbox sign-in on the city host PC." and no sign-in button. The Rust command refuses with the same sentence.

## 2. Google Workspace synthetic tenant

Use a Google Workspace developer/test domain (a test Workspace domain or a Cloud Identity/Workspace trial account set up for testing, with test users only) and a Google Cloud project in that organization.

Suggested made-up accounts:

| Purpose | Made-up account |
|---|---|
| Mailbox owner and clerk sign-in | `records.clerk@<test-domain>.example` |
| Second account for the wrong-account check | `other.clerk@<test-domain>.example` |

### OAuth client in the test organization

Follow the 6 steps in [Sign in with Google Workspace](records-mail-sign-in-google-workspace.md), in the test organization:

1. Google Cloud project "Townlight request mailbox (synthetic test)".
2. Enable the Gmail API.
3. Google Auth platform: app name, support email, audience **Internal**.
4. Create client > Desktop app.
5. Copy only the client ID and client secret (if shown) into the test PC's Townlight settings, never into the repo or a log.
6. If the sign-in is blocked, Admin console > Security > Access and data control > API controls > Trust internal apps.

### Checks

- [ ] **G1 Normal sign-in**: choose Google, enter client ID, client secret, `records.clerk@<test-domain>.example`, folder `Inbox`. The browser opens `https://accounts.google.com/...`, sign-in succeeds, Townlight shows who signed in, **Use this mailbox** saves it, and the status says "Signed in with Google as records.clerk@<test-domain>.example since <date>.".
- [ ] **G2 Secret not shown again**: after saving, the client secret box is empty and the page does not contain the typed secret. Reopening Settings shows the placeholder "Leave empty to keep the saved one.".
- [ ] **G3 Read only**: send one made-up email. **Read the mailbox** shows it once. The Gmail mailbox is unchanged (same labels, unread state, and message count in Gmail).
- [ ] **G4 Wrong account**: sign in as `other.clerk@<test-domain>.example` for `records.clerk`. Townlight refuses with "You signed in as ..., but the mailbox is .... Sign in with that account.".
- [ ] **G5 Blocked app**: with the app not trusted by an administrator who blocks internal apps, the sign-in stops and Townlight says "Your Google administrator does not allow this app yet. Give them the step 'Trust internal apps'.". After trusting internal apps and **Sign in again**, it works.
- [ ] **G6 Too-wide app**: add another scope (for example `gmail.modify`). Townlight refuses with the "can do more than read mail" sentence.
- [ ] **G7 No read scope**: sign in without granting Gmail read access. Townlight says Google did not give the permission to read mail.
- [ ] **G8 Wrong registration or secret**: use a wrong client secret or client ID. Townlight says Google did not accept the app registration (or the client ID/secret is not right).
- [ ] **G9 Cancelled sign-in, timeout**: press Cancel or let the 10 minutes run out; "The sign-in was not finished. Nothing was changed." Nothing is saved.
- [ ] **G10 Folder and date**: missing folder name, existing folder, and a **Read mail that arrived on or after** date behave as in M11.
- [ ] **G11 Sign in again without typing the secret**: click **Sign in again**. The browser opens; the saved client secret is reused for the same client ID and is never typed again.
- [ ] **G12 Expired or revoked grant**: revoke Townlight's access in the test account's Google Account permissions. The next read shows a problem with **Sign in again**; signing in again restores reading without losing anything.
- [ ] **G13 Forget sign-in tells Google**: choose **Forget sign-in**. The message says whether Townlight told Google to end the permission (check the test account's Google permissions page). The saved token is gone.
- [ ] **G14 Shared staff PC**: same check as M14 on a shared staff PC.

## 3. Common checks (both providers)

- [ ] **C1 No secrets in logs or on screen**: during all the checks, search the Townlight logs and the screen text for the tokens, authorization codes, client secret, state, nonce, and PKCE verifier. None may appear. The browser sign-in address is opened in the browser, not shown in the app or written to a log.
- [ ] **C2 Only official pages open**: the opened address starts with `https://login.microsoftonline.com/` (Microsoft) or `https://accounts.google.com/` (Google). A made-up other address is refused with "Townlight can only open Microsoft or Google sign-in pages.".
- [ ] **C3 Database**: migration `037_mail_sign_in` is applied on the test Records database; the refresh token (and Google client secret, if given) is stored encrypted, not in plain text. `request_mail_seen` exists and records what was read.
- [ ] **C4 Restart**: close and reopen Townlight during a waiting sign-in. The sign-in ends; nothing half-saved is shown. The saved sign-in still works after a restart.
- [ ] **C5 Two reads together**: trigger two mailbox reads at the same time. A message is added once; the other preview marks it "Already in the pile.".
- [ ] **C6 Revoke and clean up**: after the run, delete the synthetic app registrations and test project, remove the test credentials from the test PC, and keep only redacted results (counts and pass/fail, no tokens or IDs).

## 4. How to record the result

Record for each check: pass/fail, date, Townlight version/commit, provider, and the screen sentence seen (redacted of account names if needed). Do not paste tokens, client secrets, authorization codes, state, nonce, or private mailbox contents.

Until this plan has been run with real synthetic tenants and the results recorded, the honest status is: **live OAuth unproven; stand-in tests only.**
