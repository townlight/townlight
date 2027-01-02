# Townlight Portal guide

## Windows 1.13.0.3 current release

Townlight for Windows 1.13.0.3 is the current signed public beta. See the [release notes](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.13.0.3) and [acceptance record](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.13.0.3/ACCEPTANCE-Windows-1.13.0.3.md).

The shared-host publisher and its integration with the separately deployed Townlight Portal ship in Townlight for Windows 1.13.0.3. The MSI installs the Windows desktop only; the Wagtail portal server remains a separate deployment.

Townlight for Windows 1.13.0.3 was tested on the exact signed installer: a fresh installation and an upgrade from 1.13.0.2 passed in strict mode, and uninstall kept every city data file unchanged. These tests use synthetic data and a test portal, not real city data.

## Windows shared-host publication

In the shared Meetings workspace, review the public council packet and approve the exact revision for publication. When publishing a recording, select the approved Records release copy and explicitly approve it for publication. The host sends the queued items even after staff sign out. Check the status in Meetings. During an outage, previously published material remains available while delivery retries. To correct a packet, approve and send a new revision. To remove a recording, withdraw that recording and confirm it is gone from the public meeting page. The approved packet remains available unless separately withdrawn.

For city IT, run the existing portal migrations before connecting the Windows host. Configure `TOWNLIGHT_PUBLISHER_PUBLISH_ORIGIN` on the Windows host with the canonical HTTPS portal origin. Set `TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE` to a private absolute path readable by the Windows service identity. Put a random 32-byte base64url token without padding in that file. On the portal, set `TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE` to a private absolute path containing the SHA-256 of the token text without a trailing line break. Restrict both credential files to their service owners and rotate both if the token is exposed. The Windows host initiates publication; the public website does not need access to the staff network. See the [portal deployment README](https://github.com/townlight/townlight/blob/main/portal/README.md) for proxy and upload settings.

## For staff: prepare and publish

1. In Meetings, publish the intended non-closed meeting archive. Review its title, scheduled time, agenda, packet, minutes and summary for public use.
2. Complete the corresponding Station recording and the Records request and release workflow. Records must have a current approved response, completed verified artifacts, a fulfilled request and an eligible managed release copy with verified lineage to that recording. Keep the original private.
3. Obtain the Records request UUID from the trusted staff workflow. A fulfilled request or prepared copy is not consent to publish.
4. A Wagtail superuser opens **Townlight publication** in `/admin/`, enters the request UUID, selects **Find approved releases**, and chooses the intended result. The form fills the archive, meeting, recording, request and release-copy IDs and expected SHA-256; approval remains unchecked. Review the selection and public content, select **Publish or update**, and explicitly approve. Confirm the resulting meeting page and approved file as a resident would. Ordinary Wagtail editors cannot use this publisher.
5. To remove it from the public archive, use the same selection and hash, choose **Withdraw**, and explicitly approve. Verify that the meeting and file are no longer accessible. Withdrawal hides the projection; retain source records and follow local retention policy.

### Captions and transcript

Send a captions file for each recording, unless the recording has captions in the picture. Without captions, a resident who cannot hear the recording has no way to follow it. The website shows the captions in the player and makes a transcript page from the same words. If there is no captions file, the meeting page says so.

**Get a captions file.** The website takes one kind of file: WebVTT. Its name ends in `.vtt`, it is plain UTF-8 text, and it is at most 2 MB. Townlight does not make this file. Make it from the approved public copy, not from the private original.

- Some video programs make captions from the sound and let you download them. Microsoft's help says that Stream downloads captions as a WebVTT file, from **Video settings**, **Transcript and captions**. YouTube's help says that YouTube Studio downloads them from **Subtitles**, **Edit**, **Options**, **Download subtitles**. We read those help pages on December 25, 2026, and did not try the programs. An `.srt` or `.sbv` file does not work; save it as WebVTT first.
- A captioning company can make the file. Ask for WebVTT without styles.
- You can type a short one in a text editor:

```text
WEBVTT

00:00:01.000 --> 00:00:04.000
<v Chair>The meeting will come to order.

00:00:04.500 --> 00:00:06.000
<v Clerk>All members are here.
```

**Check it.** Play the recording with the captions, in the program that made them or in a player that opens a `.vtt` file. Correct the words, the names and the times. A computer makes mistakes with names and street names. Residents can download the whole file, so remove private notes. The staff screen checks the form of the file, but it cannot tell if the words are right.

**Send it.**

1. In **Meetings**, open the meeting and go to **City website publication**. Send the approved recording first, and select **Refresh website status and approved packets** until the status says that the website confirmed it.
2. Choose the same request and recording again if the screen no longer shows them.
3. Choose the captions file and its language. Read the captions on the screen, tick the box that says that you checked it, and select **Send captions to website**. If the file has a problem, the screen names the line.
4. When the status says that the website confirmed the captions, open the meeting page as a resident would. Turn on the captions in the player and open the transcript.

To correct captions, send a new file. To remove them, choose **Captions** under **Withdraw item**. The captions belong to one exact recording. When you replace or withdraw the recording, its captions go too, and you must send captions again for the new one. If the status says that the website cannot show captions yet, city IT must update the website first. Update the website before the Windows app: an older website does not accept the language. The older **Townlight publication** page in `/admin/` cannot send captions.

### Audio description

A person who cannot see the picture misses a slide or a map that nobody describes. Ask speakers to say aloud what a slide or a map shows. That is the best way, and then you need nothing more.

If the recording does not do this, make a second MP4 copy with a voice that also tells what is on the picture. Townlight does not make this copy. Approve and release it in Records, as you do with the normal recording. Then:

1. Send the normal recording first, and wait until the status says that the website confirmed it.
2. In **Eligible recording copy**, choose the second copy. Select **Send as the copy with audio description**.

The meeting page then shows this copy below the normal recording. The captions and the transcript belong to the normal recording. When you replace or withdraw the normal recording, the second copy goes too. To remove only the second copy, choose **Copy with audio description** under **Withdraw item**.

An unsuccessful synchronization leaves the previous publication intact. Repeating a successful publication updates the same archive identity. If source records change, review and explicitly publish again; do not assume a source error withdraws a prior version.

## Residents

![Actual Wagtail homepage with fictional Juniper Falls content](https://townlight.org/assets/portal-home.png)

The meeting archive is at `/meetings/`. A published meeting page at `/meetings/<pk>/` presents the approved public meeting text and links to its release at `/meetings/<pk>/release/`. The approved release bytes are served with the selected MIME type and support byte ranges for video playback. Public text is filtered; requester contact information, internal notes, raw payloads, local paths and session proof are not public fields. This integration is for completed release copies, not live YouTube streaming. Station's separate CivicCast and YouTube workflows retain their own controls.

The city-branded homepage presents a resident task finder, service information and the latest published playable recording when one is available. The archive offers upcoming, past and all dates, title search, a meeting-series selector and 20 results per page. Meeting series uses the actual public title: the source contract does not supply a separate board taxonomy. Each date uses that meeting's configured IANA time zone. Cancelled entries remain identifiable, with no offered playback or documents.

![Actual public meeting page with a synthetic approved recording](https://townlight.org/assets/portal-meeting.png)

On a native Townlight meeting, open **Agenda**, **Meeting packet** or **Approved minutes** to read the actual approved text in a separate printable page. These are text documents, not invented PDF attachments. Video controls play the approved release; **Download approved release** retrieves the same checked bytes. Expand **About this public record** for provenance IDs, hashes and precise timestamps. The sample PrimeGov meetings label their links as synthetic (made-up) references. Those links do not open real downloads or videos.

**Search** matches published service-page titles and published meeting titles only, with at most 50 results of each type. It excludes drafts, restricted city pages, withdrawn meetings and private staff content. It does not search the bodies of documents, external systems or private Records requests. Service buttons name the destination host before taking a resident to the city's configured existing service. Applications, requests and payments stay in that designated system. Navigation, the task finder and filters work without JavaScript; JavaScript enhances the mobile menu.

### Public records requests

*Available in Townlight for Windows 1.13.0.3 and the matching portal at the 1.13.0.3 tag. It also needs the matching Townlight update on the city's computer.*

A person can ask for public records at `/records-requests/` without an account and without a puzzle. It works without JavaScript, so an AI agent can fill in the form too.

- The person gets a private link at once, also when the city's computer is off. **The website sends no email.** The person must save the link.
- The page behind the link shows the request number, the status, the date that the town set, the town's questions, and the released files. The person can answer a question there.
- Anyone with the link can open the request and its files. The town can make a new link, and then the old link stops working.
- No page lists requests or shows how many there are. The request text, the name and the contact are not shown on the website, also not on the private page.
- A file is brought from the city's computer when the person asks for it. The person chooses **Get this file**, waits, chooses **Look again**, and then **Save the file**. This works only while the city's computer is on.
- If the website could not save a request, it says "We did NOT get your request" and the text stays in the box.

### How long the website keeps messages

*On `main` for the next release.* The website deletes finished 311, Parks and email news messages after 30 days. It deletes an answer that only showed personal data after one day. The city's computer keeps the records.

## City editors: branding and service content

1. Open the home page in Wagtail. Set **Brand name**, **Brand prefix**, the optional city **Logo** and **Hero image**, the **Hero title**, introduction, address and hours. Uploaded imagery must be approved for public use. With no uploaded images, the original generic civic emblem and illustrations are used. The page title is the fallback brand name; `TOWNLIGHT_BRAND` remains the administrative site-name/fallback setting. Existing versions stay unchanged and the suite label is **Townlight Beta 1**.
2. Create or edit a **Service page** under the home page. Set its title, kind, summary, section heading and body. Enter one next step per line. Optional question/answer blocks become expandable common questions. Set the department and public contact details where relevant.
3. For a handoff, enter the designated HTTPS **Destination URL** and clear **Destination label**. Addresses containing credentials and non-HTTPS schemes are rejected. The resident sees the destination host. This field is a link, not a vendor connector or new portal transaction. Verify it against the city's authorized service before use.
4. Page kinds determine icons and shared links. `records`, `permits`, `code`, `planning` and `contact` are resident service entries. `government` supplies the government navigation link; `privacy` and `accessibility` supply footer/utility links. Only live, public pages appear. Use Wagtail's existing editor submission and moderator approval workflow; editing a draft does not update public pages.
5. Review the public home, service page and phone layout after publishing. Unpublishing or restricting a page removes it from navigation, the task finder and title search. Configure city-approved privacy, accessibility and contact content; the fictional demonstration's notices are examples, not an adopted city's policies.

The footer shows a link to news and open data only after the city has published something there, and a link to Parks after the city's computer has sent the Parks catalogue for the first time. The Parks link stays when that catalogue is more than 24 hours old. The Parks pages then say that the information is not up to date, until the city's computer sends it again. It shows the email news link when the resident forms are set up. Set `TOWNLIGHT_DISPLAY_TIMEZONE` to the city's time zone, so residents see the times on their 311 requests on the local clock.

`setup_demo` creates the fictional **Juniper Falls** homepage and eight information pages on a fresh portal. The persistent synthetic notice is controlled by the home page's **Synthetic demo** field. Example service destinations use reserved `.example` domains and do not operate real services. Repeating the command preserves any existing Townlight home and its editorial content; it does not replace a city's website. Existing deployments receive additive fields through `migrate`; no existing text is overwritten. Configure their home and service pages through Wagtail after migration.

No resident account framework, official fee calculation, payment processor, live-stream host or new vendor integration is introduced by this interface.

## Deployment and setup

The portal is a separate Wagtail deployment with its own database. Keep the native desktop runtime bound to loopback; do not expose it to the internet. Arrange a trusted private connection between the portal service and native runtime. The bridge accepts HTTPS origins or loopback HTTP origins; it does not follow redirects or use environment proxies. Restrict the server-side proof file to the portal service account and provision a native principal with both Meetings and Records permissions. Never put the proof in a browser, selection file, log or public document.

From the `portal` directory, use Python 3.13, install `python -m pip install --require-hashes -r requirements.lock`, run `python manage.py migrate`, `python manage.py setup_demo`, and `python manage.py createsuperuser`. For local evaluation run `python manage.py runserver 127.0.0.1:8000`. Set a unique `TOWNLIGHT_SECRET_KEY`, `TOWNLIGHT_DEBUG=0`, allowed hosts, TLS and appropriate static and media service before deployment. The website requires PostgreSQL and does not fall back to SQLite. Set `TOWNLIGHT_DATABASE_URL` to the connection URL, for example `postgresql://user:password@host:5432/name`; `TOWNLIGHT_BRAND` selects the site name. Protect the database and the private release directory together. `TOWNLIGHT_RELEASE_ROOT` is an absolute private directory outside public media; by default it is `private-releases` under the portal directory. These setup steps do not commission a hosted site or alter the already released installer.

Set `TOWNLIGHT_NATIVE_ORIGIN` to the trusted native origin and `TOWNLIGHT_NATIVE_PROOF_FILE` to an absolute private proof-file path. Sign in to the active native desktop with an account authorized for both modules. The active profile's `config/local-session.json` contains `session_hash`; this is an active session proof, not a durable service token. Copy it without displaying it into an absolute file in a directory already restricted to the portal service account. Replace both placeholders in this PowerShell command with the actual private paths:

```powershell
[System.IO.File]::WriteAllText('<protected-absolute-path>\portal-proof.txt', (Get-Content -LiteralPath '<active-profile>\config\local-session.json' -Raw | ConvertFrom-Json).session_hash, [System.Text.UTF8Encoding]::new($false))
```

Refresh the protected proof after session expiry, sign-out, account change or credential change. Do not print or publish it. `TOWNLIGHT_DISPLAY_TIMEZONE` is an IANA time zone, defaulting to `UTC`. A private selection file can drive the same operation from the portal directory:

```json
{"action":"publish","approve_publication":true,"archive_id":"00000000-0000-4000-8000-000000000001","meeting_id":"00000000-0000-4000-8000-000000000002","recording_id":"00000000-0000-4000-8000-000000000003","request_id":"00000000-0000-4000-8000-000000000004","release_copy_id":"00000000-0000-4000-8000-000000000005","expected_release_sha256":"0000000000000000000000000000000000000000000000000000000000000000"}
```

These IDs and hash are placeholders. Run `python manage.py sync_townlight selection.json`. For withdrawal change `action` to `withdraw`, retain the selection fields and explicit approval, and verify removal. Restrict the selection file because it contains internal identifiers.

## Development runtime for earlier installers

The procedure below is for a separately prepared development runtime used with earlier installers; it does not update the signed host runtime or establish acceptance for a published MSI.

Prepare a separate matching native runtime with the compatible Records, Meetings, Core, Access and Notice dependencies, normal activation, profile and database contracts. Do not patch the installed host runtime. From the suite source root, build the candidate wheel into a chosen output directory:

```powershell
python -m pip wheel --no-deps --wheel-dir '<wheel-output>' desktop/runtime/python-services
```

In the separately prepared matching runtime, use its Python executable to install the built `townlight_runtime-0.2.0-py3-none-any.whl` with `python -m pip install --no-deps --force-reinstall '<wheel-output>\townlight_runtime-0.2.0-py3-none-any.whl'`. Preserve the intended profile, activation and database configuration; use `meetings-beta` or a higher applicable product profile. With that runtime's Python, start `python -m townlight_runtime.services`; it binds `127.0.0.1:15480` by default, or the port selected by `TOWNLIGHT_RUNTIME_PORT`. Keep this private and provide the portal's server-side active proof and trusted origin as described above. Verify the authenticated selections endpoint with a real eligible request in the prepared environment before relying on publication. See [verification and test inputs](verification.md) for the test script and its options. These instructions do not upgrade the old installer or establish installed or public deployment acceptance.

## Production service and reverse proxy

`runserver` is for local demonstration only. For deployment set `TOWNLIGHT_DEBUG=0`, a unique `TOWNLIGHT_SECRET_KEY` of at least 50 characters, `TOWNLIGHT_ALLOWED_HOSTS` to the canonical host, `TOWNLIGHT_BASE_URL` to the HTTPS origin, `TOWNLIGHT_CSRF_TRUSTED_ORIGINS` to that HTTPS origin, and `TOWNLIGHT_STATIC_ROOT` to the private deployment's collected-static directory. Run `python manage.py migrate`, then `python manage.py collectstatic`, and start `python serve.py --port 8000` under a supervised service account. Waitress binds only `127.0.0.1`; stop the supervised service cleanly before backup or maintenance. In production Django enables secure cookies, HTTPS redirect and HSTS.

Terminate TLS in a reverse proxy on the same host. Set `TOWNLIGHT_TRUST_TLS_PROXY=1` only when the proxy removes client-supplied forwarded headers and sets its own HTTPS scheme and canonical Host. Never expose the native desktop port. Replace the example hostname, certificate and static directory with deployment values; serve only collected static files directly. The application handles all other routes, including approved release files:

```nginx
server {
    listen 443 ssl;
    server_name town.example.gov;
    ssl_certificate /etc/ssl/town/fullchain.pem;
    ssl_certificate_key /etc/ssl/town/privkey.pem;

    # A location that sets no header of its own takes these.
    proxy_set_header Host town.example.gov;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For "";
    proxy_set_header X-Forwarded-Host "";
    proxy_set_header Forwarded "";

    # Without these, nginx refuses all that is larger than 1 MB.
    client_max_body_size 16m;
    location /townlight/v1/ {
        # Only the city's computer. Put its public address here.
        allow 203.0.113.10;
        deny all;
        proxy_pass http://127.0.0.1:8000;
    }
    location /townlight/v1/publications/ {
        allow 203.0.113.10;
        deny all;
        client_max_body_size 8194m;
        proxy_pass http://127.0.0.1:8000;
    }
    location /townlight/v1/resident/ {
        allow 203.0.113.10;
        deny all;
        client_max_body_size 64m;
        proxy_pass http://127.0.0.1:8000;
    }

    location /static/ { alias /srv/townlight/static/; }
    location /media/images/ { alias /srv/townlight/media/images/; }
    location / { proxy_pass http://127.0.0.1:8000; }
}
```

The sizes in the sample fit the limits of the website. A 311 photo can have 10 MB, and the form around it needs a little more. The city's computer sends recordings to `/townlight/v1/publications/`: at most 8 GB and 2 MB around it. If you set `TOWNLIGHT_PORTAL_MAX_BYTES` to another number, change that size too. nginx and the website each keep a large upload in a temporary directory, so those disks need the room.

**Let only the city's computer use `/townlight/v1/`.** nginx and the website take a whole upload before the website looks at the token. Without `allow` and `deny`, a stranger can fill the disk with large uploads and never needs the token. In the sample, replace `203.0.113.10` in all three places with the address that the city's computer has on the internet. Add a second `allow` line if it also uses IPv6. If a load balancer or a content network stands in front of nginx, nginx sees only the address of that one: set the rule there. The other pages still take up to 16 MB from anybody.

If the address of the city's computer changes, ask the internet provider for a fixed one. If that is not possible, limit the uploads that run at the same time from one address. Put this in the `http` block:

```nginx
limit_conn_zone $binary_remote_addr zone=uploads:10m;
```

Then put `limit_conn uploads 4;` in the three locations in place of `allow` and `deny`. This is weaker. It does not stop a stranger with many addresses, and one address can still send 4 uploads of 8 GB at the same time. So also set the 8194m to a little more than your largest recording, and keep the temporary directories on another disk than the database. Set the nginx one with `client_body_temp_path`, and the one of the website with the environment variable `TMPDIR`.

Keep the release directory outside every public static or media alias. Test the deployed HTTPS origin, admin, archive, range playback and explicit withdrawal using an approved synthetic record before use.

`TOWNLIGHT_MEDIA_ROOT` selects Wagtail's uploaded-media storage (default `portal/media`). The image alias above serves generated branding renditions from that root's `images` directory. Set the actual path for the deployment. Do not alias the entire media root: Wagtail document downloads may have their own access restrictions, and private releases must never be placed there. Back up the full media root privately, including originals, with the database.

### Public records requests: what city IT must set

*Available in Townlight for Windows 1.13.0.3 and the matching portal at the 1.13.0.3 tag.*

The page shows only after the city's computer has sent its first records state. Before that, there is no link to it and it takes no request. The website stops taking new requests when the town turns them off, or when the city's computer has not been in contact for 14 days. Links that people already have still open.

**1. Set these before you use it.**

| Setting | What it does |
| --- | --- |
| `TOWNLIGHT_PORTAL_RESIDENT_KEY_FILE` | The key file that encrypts requests, answers and files on this server. The 311 forms use the same file. |
| `TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_SHA256_FILE` | The digest of the token of the city's computer, as for the 311 forms. |
| `TOWNLIGHT_DISPLAY_TIMEZONE` | The town's time zone, for example `America/Denver`. Without it, times show in UTC and say so. |
| `TOWNLIGHT_BASE_URL`, `TOWNLIGHT_ALLOWED_HOSTS` | The HTTPS address of the site. The private link is made from the host name of the visit. |
| `TOWNLIGHT_PORTAL_RESIDENT_COMMANDS_PER_HOUR` | How many new requests one browser can send in one hour, the same number as for the 311 forms. |

Run `python manage.py migrate`. This version has migration 0014.

**2. Keep private links out of every log.** The link holds a secret in its address. The website hides it in its own log, but it cannot change the logs of nginx, a load balancer, a web firewall or a content network. Turn off logging of `/records-requests/private` in each of them. For nginx:

```nginx
# In the http block, outside the server blocks:
limit_req_zone $binary_remote_addr zone=records:10m rate=60r/m;

# The server on port 80 sees the address too.
server {
    listen 80;
    server_name town.example.gov;
    access_log off;
    error_log /dev/null;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name town.example.gov;
    ssl_certificate /etc/ssl/town/fullchain.pem;
    ssl_certificate_key /etc/ssl/town/privkey.pem;

    # A location that sets no header of its own takes these.
    proxy_set_header Host town.example.gov;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For "";
    proxy_set_header X-Forwarded-Host "";
    proxy_set_header Forwarded "";

    location /static/ { alias /srv/townlight/static/; }
    location /media/images/ { alias /srv/townlight/media/images/; }

    # The private link. nginx writes the address into the error log too,
    # for example when it slows a visitor down, so both logs are off.
    location ~* ^/records-requests/private {
        access_log off;
        error_log /dev/null;
        limit_req zone=records burst=30 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:8000;
    }
    location /records-requests/ {
        limit_req zone=records burst=30 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:8000;
    }

    # Without these, nginx refuses all that is larger than 1 MB: photos in the
    # 311 forms, file parts, and what the city's computer publishes.
    client_max_body_size 16m;
    location /townlight/v1/ {
        # Only the city's computer. Put its public address here.
        allow 203.0.113.10;
        deny all;
        proxy_pass http://127.0.0.1:8000;
    }
    location /townlight/v1/publications/ {
        allow 203.0.113.10;
        deny all;
        client_max_body_size 8194m;
        proxy_pass http://127.0.0.1:8000;
    }
    location /townlight/v1/resident/ {
        allow 203.0.113.10;
        deny all;
        client_max_body_size 64m;
        proxy_pass http://127.0.0.1:8000;
    }
    location / { proxy_pass http://127.0.0.1:8000; }
}
```

One link can send 20 answers in one hour and 200 in all. The rate limit of nginx counts by network address. Many people behind one address, for example in a library, share it. Raise the numbers if that is a problem.

**3. Back up the key file.** Keep a copy of the key file apart from the database backup. Without the key, waiting requests, saved statuses and the links in open sessions cannot be read. The database backup holds encrypted requests of people, so protect it too. If you must use a new key file, the website goes on. Rows that it cannot read step aside, and the city's computer is told how many there are. If the old key comes back, they are tried again within an hour.

**4. Know what stays on this server, and for how long.**

| What | How long |
| --- | --- |
| A new request, encrypted | Until the city's computer has it, and then at most 30 days for repair. Above 20,000 copies or 2 GB, the oldest copies go first. A request that still waits is never removed for this. |
| A question to the city's computer about one link | Until it is answered, at most 24 hours |
| An answer from the requester | Until the city's computer has it. If that computer refuses it, its time stays 14 days and its text does not. If it takes it, its time stays one hour, to count the answers. |
| The page with messages, answer and file list | 15 minutes, and only the newest one for each link. Above 2 GB for all links together, the oldest go first. |
| The last status: number, status word and dates | 14 days, and never after 90 days from the closing of the request |
| The parts of a file | 15 minutes after the last part arrived |
| A replaced link, only its SHA-256 | 60 days |

On a shared computer, a person can choose **Close this request on this computer**. That browser then forgets the link, and forms that it loaded before stop working. The link itself still works.

The website checks the time at each reading, and removes old rows a few at a time while it runs. During a download, one file passes through an unnamed temporary file of the operating system without encryption. Use an encrypted disk.

**5. After the city's computer was restored from a backup,** offer it the requests again that it got after the backup. Use the day of the backup, or a day before it:

```text
python manage.py requeue_records_requests --since 2026-12-20
```

The day is a day on the town's clock. It counts requests that were sent, or were picked up by the city's computer, on that day or later. The command prints only counts. It reaches back 30 days, or less when there were more copies than the table above allows. A request that the city's computer still has stays one request. If the town made a new link after the backup, make a new link for that request again: the city's computer has forgotten the new one, and the old one stays closed here.

**6. Limits.** At most 2,000 new requests wait for the city's computer. After that the page says that it did not get the request. A released file can be 100 MB at most (25 parts of 4 MiB). One link gets one file at a time, and this server holds at most 20 files at the same time, so keep about 4 GB free for the database.

## Architecture and API

![Townlight portal architecture](https://townlight.org/assets/portal-architecture.svg)

The server calls `POST /desktop/v1/portal/bundle` with the selection JSON and the `X-Townlight-Session` header. The native principal must have both `townlight_meetings` and `townlight_records` permissions. The returned ZIP contains `manifest.json` and, for publication, `release.bin`; the portal validates identity, hashes, sizes and allowable fields before an atomic update. Withdrawal carries a manifest without release bytes. The public projection includes meeting text and ID/hash provenance, not the private source payload. The bridge streams bundles and release bytes through private files. Set `TOWNLIGHT_PORTAL_MAX_BYTES` consistently on both services; the default is 8 GiB and the maximum is 64 GiB. Allow private disk space for the bundle, staged copy and retained releases. The portal serves MP4 or octet-stream releases. The transport limit applies to the portal bundle. Verify the complete approval and publication path at the recording sizes your city uses. At Station's default 6,000 kbps video rate, approximately 47 minutes reaches 2 GiB before accounting for audio and container overhead. Plan capture duration and bitrate before recording: for example, 2,000 kbps video plus audio for two hours is roughly 1.9 GB, depending on actual rates and overhead. Measure the resulting files and leave margin. The portal does not automatically transcode recordings. Consult the checked-in bridge and portal source for the exact contract and errors; do not log session proofs.

`python manage.py export_public <empty-directory>` exports published pages, metadata and approved release bytes with hashes. Secure the export as appropriate. Stop the portal and any synchronization before taking a consistent backup. Dump the database with `pg_dump -Fc`, and copy the private release directory and media root together; preserve private configuration and proof separately. Restore the matched database with `pg_restore` and the releases and media into an isolated environment, set permissions and paths, then verify public pages, approved file hashes and withdrawal state before resuming service. A failed source sync preserves the prior projection; investigate permissions, source eligibility, IDs, expected hash, connection and proof-file access before retrying. An explicit withdrawal is necessary to remove a previously published item.

The export also includes city branding fields, all published service guidance, destinations, contact details, question/answer blocks and the original uploaded logo/hero files referenced by the published home, with hashes. It excludes draft/restricted page content and unreferenced uploads. Back up Wagtail's media directory with its database as well as the private approved releases; city-uploaded branding is stored in media and its generated renditions must be served by the deployment. The public export is a portable content bundle, not a replacement for a consistent full backup or a one-command restore.

### Public presentation routes

| Route | Behavior and example |
| --- | --- |
| `GET /` | City home, live/public service navigation and latest published playable recording |
| `GET /find-service/?service=meetings` | Task finder redirects to the archive; a numeric ID selects a live/public service under this site's home; arbitrary redirect destinations are refused |
| `GET /meetings/?period=past&q=Council&series=Council%20Meeting&page=1` | Published-title filters; `period` is `upcoming`, `past` or `all`; series matches a full public title; pages contain at most 20 results |
| `GET /meetings/<pk>/` | Published meeting and available public materials; unpublished identity returns 404 |
| `GET /meetings/<pk>/documents/agenda/` | Approved native agenda text; `packet` and `minutes` select the other approved text documents; unavailable, cancelled, non-native or unpublished material returns 404 |
| `GET /meetings/<pk>/release/` | Existing integrity-checked approved release route with byte ranges; publication status is checked on every request |
| `GET /search/?q=records` | Live/public service title and published meeting title search; no private or external search |
| `GET /<service-slug>/` | Wagtail-published guidance and any configured service handoff |
| `/records-requests/` | Send a records request, or open one with its private link or code. Available in Windows 1.13.0.3 and the matching portal at the 1.13.0.3 tag |
| `GET /records-requests/private/<code>/` | Keeps the code in the encrypted session and redirects; it shows no page. Available in Windows 1.13.0.3 and the matching portal at the 1.13.0.3 tag |
| `/records-requests/mine/<id>/` | One request. The ID means something only in the browser that opened the link. Available in Windows 1.13.0.3 and the matching portal at the 1.13.0.3 tag |
| `POST /townlight/v1/resident/records-state/` | For the city's computer only: intake on or off, the contact line and the replaced links. Available in Windows 1.13.0.3 and the matching portal at the 1.13.0.3 tag |
| `GET /source/` | Allowlisted corresponding portal source, including deployed CSS, JavaScript, SVG illustrations, templates and native bridge source when present |

These resident routes create no records or accounts. The private native API and explicit publication approval contract below are unchanged.

### Editable data and presentation specifications

| Model | Additional presentation fields |
| --- | --- |
| HomePage | Brand name (120 characters), prefix (40), hero title (160), introduction, address, hours, synthetic notice flag and optional Wagtail logo/hero image references |
| ServicePage | Kind (20), summary (300), heading (180), body and next-step text, destination URL and label (120), department (120), public contact text and Wagtail question/answer blocks |
| Meeting | Existing public identity, timestamps/time zone, cancellation/publication status, agenda/document projection and approved release/provenance fields; no invented board metadata |

The layouts reuse the approved civic navy/teal, warm white and gold design with local fonts and original local illustrations. CSS and a small menu script ship in `portal/website/static/website/`; there are no remote fonts, analytics or client-side vendor calls. Existing Wagtail permissions, revisions, media storage and static collection are reused. Focus styles, skip navigation, semantic headings, phone layouts, reduced-motion handling and printable document styling are included. Accessible source material, captions/transcripts where applicable and the adopting city's assistance contact remain part of its content responsibilities; no accessibility certification is claimed.

### Bundle contract and errors

For discovery, the trusted portal server can call `GET /desktop/v1/portal/selections?request_id=<UUID>` with `X-Townlight-Session`. The native actor must have both module permissions. The JSON response is `{"selections":[{"title":"<public archive title>","selection":{...}}]}`; each `selection` has all publication request fields, with `action` set to `publish` and `approve_publication` set to `false`. The Wagtail lookup uses this endpoint. Selecting a result supplies `request_id`, `release_copy_id` and `archive_id` as query parameters and fills the form without granting approval. An empty list means no eligible choice was returned; review source readiness and the request.

The JSON request requires `action` (`publish` or `withdraw`), boolean `approve_publication` set to `true`, UUIDs `archive_id`, `meeting_id`, `recording_id`, `request_id`, `release_copy_id`, and a 64-character lowercase `expected_release_sha256`. No extra request fields are accepted. Send it only from the trusted portal server with `X-Townlight-Session` containing its private session proof. For example, the supported operator command `python manage.py sync_townlight selection.json` reads the selection illustrated above and supplies that header from the protected proof file.

A successful publish returns `application/zip` with `manifest.json` and `release.bin`. Manifest version 1 contains `version`, `action`, `archive_id`, `meeting_id`, `recording_id`, `request_id`, `release_copy_id`, `original_sha256`, `title`, timezone-aware `scheduled_start`, `agenda`, `packet`, `minutes`, `summary`, and `release`. The `release` object contains `path` (`release.bin`), `sha256`, `size`, and `media_type`. Withdrawal returns a ZIP containing only `manifest.json` with `version`, `action` and `archive_id`. The portal validates the selection, manifest and bytes before changing its projection.

Invalid input or missing explicit approval is rejected; authorization failures are rejected by the native identity layer. Unavailable or changed source data produces HTTP 409 with `Publication sources unavailable or changed`; the portal command reports synchronization failure and retains the existing publication. Resolve the underlying staff-side source, identity, hash or connectivity issue before retrying. Do not publish error logs containing proof or private source details.

## Source, license and demonstration data

The sample PrimeGov connection is for demonstration. It does not contact a real PrimeGov site. Townlight-owned portal code is Apache-2.0; vendored CivicCast code retains its Apache-2.0 notices. `/source/` offers allowlisted portal source and the native bridge from a repository checkout. Operators must provide the exact deployed corresponding source, modifications and dependencies as required by their license obligations. See the repository licenses, `portal/UPSTREAM.md`, and the existing [terms and license](https://townlight.org/terms.html); no city-specific legal terms are supplied here.

## Subject index

- Approval and selection: For staff: prepare and publish
- Database and recovery: Deployment and setup; Architecture and API
- Proof and permissions: Deployment and setup; Architecture and API
- Resident pages and file: Residents
- Branding and city service guidance: City editors: branding and service content
- Search, filtering and document routes: Public presentation routes
- Data fields and responsive design: Editable data and presentation specifications
- Source and license: Source, license and demonstration data
- Withdrawal: For staff: prepare and publish; Architecture and API

## Earlier releases

### Windows 1.9.2.1 published shared-host workflow

Windows 1.9.2.1 included the shared-host publisher and its integration with the separately deployed Townlight Portal. The MSI installed the Windows desktop only; the portal server remained a separate deployment. The Windows 1.9.2.1 MSI included the native bridge endpoints; the Portal server remained a separate deployment.

Acceptance used synthetic data and a test portal on the physical Windows host with a clean Windows Sandbox guest on the same PC. It did not establish recovery under another Windows account, on a production portal or in city network operation, direct MSI upgrade from an earlier version, new hardware or broadcast acceptance, or PDF/UA and full assistive-technology review. The release acceptance covered a test portal with synthetic data on the physical Windows host and a clean Windows Sandbox guest on the same PC. It did not establish production portal or city network operation.

[Windows release](https://github.com/townlight/townlight/releases/tag/townlight-windows-v1.9.2.1) · [Windows acceptance and limits](https://github.com/townlight/townlight/releases/download/townlight-windows-v1.9.2.1/ACCEPTANCE-Windows-1.9.2.1.md) · [Shared staff guide at the signed source commit](https://github.com/townlight/townlight/blob/1bc45be5a14aa969e53b87b1cef1f278dadc79a4/docs/installer/windows-shared-staff.md)

### Windows 1.9.1.1 acceptance

Windows 1.9.1.1 was an earlier signed public beta; see its release and acceptance for its original scope.
