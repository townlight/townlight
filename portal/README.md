# Townlight Portal

Wagtail provides public city pages and a meeting archive. A configured shared Windows host sends approved packets and recordings to the website. The synthetic PrimeGov fixture remains available for demonstrations and never contacts a real tenant.

Townlight Beta 1 now includes the approved resident-facing design: a city-branded home and task finder, editable service guidance, searchable/filtered public meetings, recording playback, approved meeting document pages and optional provenance details. Pages are server-rendered and responsive; navigation and filters work without JavaScript. Existing component versions are retained.

## City presentation and editing

Edit the home in Wagtail for the city name/prefix, logo and hero image, heading/introduction, address/hours and synthetic-demo notice. Edit Service pages for kind, summary, body, next steps, optional questions, department/contact details and designated HTTPS service link. Normal page approval and privacy rules apply. The original illustrations are fallbacks; a city can supply approved imagery. Only live/public services appear in navigation and title search. The task finder accepts published page identities, not arbitrary redirect URLs.

`setup_demo` creates fictional Juniper Falls content only when no Townlight home is configured, and preserves existing content on subsequent runs. Its service links use `.example` domains and are explicitly illustrative. Upgrade a separate existing portal by backing up its database, media and private releases, running `migrate` and `collectstatic`, then editing its presentation fields; no page text is automatically replaced. City-approved contact, privacy and accessibility content is configured by the adopting city.

Residents use `/meetings/?period=upcoming|past|all` with `q`, `series` and `page` filters. Series uses actual public titles. `/search/?q=records` searches published page and meeting titles. Public agenda, packet and minutes pages open at `/meetings/<pk>/documents/<agenda|packet|minutes>/` where available. An approved council packet provides a public HTML index and the exact PDF. Withdrawing the recording removes its playback and download while leaving a published packet available. Withdrawing the last published item hides the meeting. Synthetic PrimeGov links retain their illustrative labels.

Residents choose Parks times on the local clock of the place. A form that needs a correction comes back with the typed text and the problem next to the field, but a typed access token or recovery code is never written back. `/communications/preferences/` first asks the city's computer for the saved choices, and then shows them. The browser checks in `website/test_site_accessibility.py` run only when `TOWNLIGHT_PLAYWRIGHT_MODULE` names an installed Playwright module.

Records requests at `/records-requests/` are available in Townlight for Windows 1.13.0.3 and the matching portal at the 1.13.0.3 tag. A person sends a request without an account and gets a private link at once. `website/records_store.py` says what this server keeps and for how long, and `website/records_views.py` holds the pages. The checks are in `website/test_records_*.py`; the check with the real 311 host code is `website/tests/test_records_flow.py` and needs pytest-django and the 311, Parks and Communications packages. See "Public records requests: what city IT must set" in the [portal guide](../docs/portal/guide.md).

The historical scope of public 1.9.3.2 added no resident accounts, transactions, fee calculator, new vendor connector or live-stream host. The 1.10.0.1 source candidate adds resident 311 private inbox/tracking, Parks bookings/registration and Communications subscription consent; those flows require a separately configured resident portal, SMTP and optional payment service, and its local runtime is never exposed. See the [Windows 1.10.0.1 source candidate guide](../docs/windows-311-communications-parks.md). See the [portal guide](../docs/portal/guide.md) for complete field specifications, examples and existing publication controls.

## Local setup

Use Python 3.13 and install the pinned dependencies with `python -m pip install --require-hashes -r requirements.lock`. Run `python manage.py migrate`, `python manage.py setup_demo`, and `python manage.py createsuperuser`; start with `python manage.py runserver 127.0.0.1:8000`. The public archive is `/meetings/` and the Wagtail admin is `/admin/`. Run `python manage.py test website` for portal tests.

Set a unique `TOWNLIGHT_SECRET_KEY`, `TOWNLIGHT_DEBUG=0`, allowed hosts, TLS and appropriate static/media service before deployment. Protect the database, private release directory and backups. `TOWNLIGHT_RELEASE_ROOT` selects an absolute private directory outside public media; its default is `private-releases` under the portal directory. `TOWNLIGHT_DATABASE_URL` is the required PostgreSQL connection URL (for example `postgresql://user:password@localhost:5432/townlight`) and `TOWNLIGHT_BRAND` the site name. The website requires PostgreSQL and does not fall back to SQLite.

## Production deployment

Use `runserver` only for local demonstration. Set `TOWNLIGHT_DEBUG=0`, a unique `TOWNLIGHT_SECRET_KEY` of at least 50 characters, `TOWNLIGHT_ALLOWED_HOSTS`, HTTPS `TOWNLIGHT_BASE_URL`, HTTPS `TOWNLIGHT_CSRF_TRUSTED_ORIGINS` and `TOWNLIGHT_STATIC_ROOT`; run migrations and `python manage.py collectstatic`, then supervise `python serve.py --port 8000`. Waitress listens only on loopback. Stop the service and synchronization before backing up the PostgreSQL database and private release directory together. Restore and verify both in an isolated environment.

Use a same-host TLS reverse proxy; enable `TOWNLIGHT_TRUST_TLS_PROXY=1` only when it strips client forwarded headers, supplies its own HTTPS scheme and sets the canonical Host. Serve collected static assets only and proxy all other routes. Do not expose the native desktop port or private release directory. For a minimal Nginx example and detailed operational guidance see [the portal guide](../docs/portal/guide.md).

## Publication

On a configured shared Windows host, staff publish from **Meetings → City website publication**. Send an exact approved public council packet or select an eligible recording from a fulfilled Records request. A queued or retrying status means the website has not yet confirmed the action. The local Windows host continues delivering queued copies and withdrawals after staff sign out. It retries the same bytes after an outage or restart. Refresh the status in the meeting before treating a copy or withdrawal as live.

For unattended delivery, configure these values under the named Windows host account and the separately supervised website service.

| Where | Setting |
| --- | --- |
| Windows host | `TOWNLIGHT_SHARED_STAFF_HOST=1`, `TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN` set to the canonical website HTTPS origin, and `TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE` pointing to an absolute file containing a random 32-byte base64url token without padding. |
| Website | `TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE` pointing to an absolute file containing the lowercase SHA-256 of the token text without its line terminator. Run the existing `migrate` step before enabling delivery. |

Restrict both credential files to their service accounts. Serve `/townlight/v1/publications/` over the website's canonical HTTPS origin and preserve its Authorization and Content-Length headers. For a city-issued certificate, install the issuing CA in the Windows trust store available to the publisher's service identity and make sure the certificate covers the configured hostname. Allow upload bodies of the configured recording limit plus 2 MiB on this route, and provision the private disk accordingly. The worker and receiver read their credential files on each request. Rotate the matching files to replace the token, or remove the digest file to revoke delivery. Existing public pages stay visible until an authorized withdrawal reaches the website.

The approved packet PDF and public agenda are available together on the resident meeting page. A corrected packet or recording replaces its own copy. Withdraw either independently. Captions are a third kind, `captions`: one WebVTT file that carries the SHA-256 of its recording. The website refuses captions for a recording that it does not show. When that recording is replaced or withdrawn, its captions go too, and they do not come back by themselves. Residents get the captions at `/meetings/<pk>/captions.vtt` and the same words at `/meetings/<pk>/transcript/`. Staff choose the file, confirm that they checked it, and send it from the same screen. A website without this version refuses the kind with HTTP 400, and the staff screen says that the website must be updated first. The same request can be retried safely, also when the reply of the website is lost, and older requests cannot overwrite a newer correction or withdrawal. No Windows share, Station service, profile file or staff session proof is exposed publicly. Preserve the host profile's `publisher` directory alongside the city backup, and the website's database and private release directory together. If restoring to an earlier host queue, reconcile its state against the website before sending further revisions.

A fourth kind, `described`, is a second approved MP4 copy with a voice that tells what is on the picture. It carries the SHA-256 of the recording that it belongs to, and follows the same rules as captions. Residents get it at `/meetings/<pk>/described/`. The captions manifest can name a language, for example `es`. An older website refuses a described copy and a captions language, so update the website before the Windows host.

### An item that is stuck on its number

If the reply of the website is lost, the next correction or withdrawal still goes through, when both the Windows host and the website have this version. The website then names the item that it has and the job that sent it. The host continues only if that job is its own.

The staff screen can say that the website "has a version of this item that this queue does not recognise (number 3, file 0123456789ab)". This happens after a restore of an older host backup, and for an item that was already stuck before the update. Nothing changes on the website until a person decides. After a restore, the screen can also show an old state. Select **Withdraw** or send the item again: the host always asks the website, and the screen shows its answer.

To free the item:

1. Look at the item on the website. Decide if it must be replaced or withdrawn.
2. Stop the Windows host services. Copy the `publisher` folder of the host profile to a safe place.
3. In `publisher/queue.sqlite3`, set the number from the message, with any SQLite tool. `ITEM-ID` is the ID of the meeting, dataset or article. `KIND` is `packet`, `recording`, `captions`, `described`, `dataset` or `article`. The `jobs` table in the same file lists both (`meeting_id` and `kind`) for each item with the state `rejected`.

```sql
INSERT OR REPLACE INTO publication_sequence (meeting_id, kind, sequence) VALUES ('ITEM-ID', 'KIND', NUMBER);
```

4. Start the services. Staff send the correction or the withdrawal again. It replaces what the website has.

### After a restore of the website

The website can come back older than the Windows host. It then shows old items, and an item that was withdrawn after the backup can be public again. Do this at once:

1. Keep the website closed to the public until step 4 is done. Its database and its private release folder must come from the same backup.
2. In **Meetings → City website publication**, go through each item that staff sent or withdrew after the time of the backup. Withdraw it or send it again, also when the screen says that the website confirmed it. The `jobs` table lists them: `SELECT meeting_id, kind, action, datetime(created_at, 'unixepoch') FROM jobs ORDER BY created_at DESC;`
3. A website that takes only signed items (`TOWNLIGHT_PORTAL_TRUSTED_KEYS_FILE` is set) also checks that no number is left out. The staff screen then says that the website and the queue "do not agree on the next number of this item (the website has number 1)". Do steps 2 to 4 of "An item that is stuck on its number" with the number from that message. Use 0 if the message says 0. Do not remove the trusted keys to get past this.
4. Look at the website as a resident would. Then open it to the public again.

A website without signed items takes the later number, so step 3 is not necessary there.

### Historical manual bridge

The existing Wagtail superuser workflow continues to serve the legacy manual archive. If a meeting was already published through that workflow, withdraw the old projection before switching that meeting to unattended delivery.

Configure `TOWNLIGHT_NATIVE_ORIGIN` to the trusted private native runtime origin (HTTPS or loopback HTTP), `TOWNLIGHT_NATIVE_PROOF_FILE` to an absolute server-only file containing the native session proof, and optionally `TOWNLIGHT_DISPLAY_TIMEZONE` to an IANA zone (default `UTC`). Restrict the proof file to the portal service account. A native principal needs both Meetings and Records permissions. The proof is not sent to the browser.

A Wagtail superuser opens **Townlight publication** in the admin, enters the Records request UUID, selects **Find approved releases**, and chooses the intended result. The form fills the IDs and expected hash but leaves explicit approval unchecked. Review the selection and public content, select publish or withdraw, and explicitly approve. Wagtail editors cannot use this cross-module publisher. An operator can instead run `python manage.py sync_townlight selection.json` with a private local selection file:

```json
{"action":"publish","approve_publication":true,"archive_id":"00000000-0000-4000-8000-000000000001","meeting_id":"00000000-0000-4000-8000-000000000002","recording_id":"00000000-0000-4000-8000-000000000003","request_id":"00000000-0000-4000-8000-000000000004","release_copy_id":"00000000-0000-4000-8000-000000000005","expected_release_sha256":"0000000000000000000000000000000000000000000000000000000000000000"}
```

These example identifiers are placeholders. Use `action: "withdraw"` with the same selection fields to explicitly hide an existing archive projection and its release URL. A failed sync leaves the previous publication intact. Repeating a successful sync updates the same archive identity. Publication requires a public non-closed Meetings archive, completed matching Station recording, fulfilled Records request, current approved response and completed verified artifacts, and the latest eligible managed release copy. The separate explicit approval authorizes export; a prepared release copy alone is not public.

`python manage.py export_public <empty-directory>` exports published public pages, meeting metadata and approved release bytes with hashes. `/source/` offers allowlisted portal source and the native bridge when run from this repository checkout. Full corresponding Townlight source is maintained at https://github.com/townlight/townlight; operators must make the exact deployed version and modifications available, including the bridge and dependencies. The portal code is Apache-2.0; vendored CivicCast code retains Apache-2.0 terms in `UPSTREAM.md` and `LICENSE-CIVICCAST-APACHE-2.0`.

The runtime and portal stream release bytes through private temporary and release files. `TOWNLIGHT_PORTAL_MAX_BYTES` sets the maximum on both services; its default is 8 GiB, with an upper bound of 64 GiB. Provide enough private disk space for the bundle, staged copy, and retained prior releases. Back up the private release directory with the portal database.

The lookup calls authenticated `GET /desktop/v1/portal/selections?request_id=<UUID>` and returns `{"selections":[{"title":"<public archive title>","selection":{...}}]}`. Each selection contains all publication fields with `approve_publication: false`; selecting a choice sends `request_id`, `release_copy_id`, and `archive_id` as query parameters and fills the form. Both Meetings and Records permissions remain required.

Use an active native sign-in authorized for both modules. The active profile's `config/local-session.json` contains `session_hash`, an active session proof rather than a durable service token. Copy it without printing into an absolute file in a directory already restricted to the portal service account; replace the private path placeholders:

```powershell
[System.IO.File]::WriteAllText('<protected-absolute-path>\portal-proof.txt', (Get-Content -LiteralPath '<active-profile>\config\local-session.json' -Raw | ConvertFrom-Json).session_hash, [System.Text.UTF8Encoding]::new($false))
```

Refresh the proof after session expiry, sign-out, account change or credential change.

The default 8 GiB portal transport limit is not the end-to-end recording limit: the inherited Records managed-file receipt limits both originals and release copies to 2,147,483,647 bytes. At 6,000 kbps video, roughly 47 minutes approaches 2 GiB before audio and container overhead. Plan duration and bitrate before capture; for example, 2,000 kbps video plus audio for two hours is roughly 1.9 GB depending on actual rates and overhead. Measure the file and leave margin. No automatic transcoding is performed.

## Separately deployed resident portal beta

[Portal source for Windows 1.13.0.3](https://github.com/townlight/townlight/tree/townlight-windows-v1.13.0.3/portal) · [Portal guide](https://townlight.github.io/manuals/portal.html). Townlight sends staff-approved meeting packets and eligible Records releases to a separately deployed resident portal. The portal that matches Windows 1.13.0.3 is the `portal/` folder at the release tag; it is also inside `Townlight-Windows-1.13.0.3-Corresponding-Source.zip`. Includes the approved city-facing website and the Meetings → Station → Records publication workflow. Deploy the portal and matching native bridge separately; the signed Windows installer is unchanged and does not install them. Acceptance uses synthetic data; CivicCast remains separate. The [November 2026 portal prerelease](https://github.com/townlight/townlight/releases/tag/townlight-beta-1-resident-portal) is an older portal kept for history.
