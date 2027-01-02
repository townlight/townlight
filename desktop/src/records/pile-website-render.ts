/** Pure HTML builders for the town website: the settings, the line above the list, and the box
 *  "Requester's private page". Every value is escaped. Every tick box starts empty. */
import { escapeHtml, formatMoment, formatReceived, outside, renderNotice } from "./pile-render.ts";
import { fileSize } from "./pile-reuse-render.ts";

export const CONTACT_LIMIT = 500;
export const REASON_LIMIT = 2000;
export const DAY_CHOICES = [7, 14, 30, 60, 90];
export const ANSWER = "answer";

const count = (value: unknown): number => {
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? Math.floor(number) : 0;
};

/** The id of a control. It keeps the focus in its place when the box is drawn again. */
export const siteId = (what: string, id: unknown = ""): string => `pile-site-${what}${id ? `-${String(id)}` : ""}`;

type ButtonOptions = { id?: string; primary?: boolean; quiet?: boolean; disabled?: boolean; describe?: string; name?: string };

function button(action: string, label: string, options: ButtonOptions = {}): string {
  const look = options.primary ? " pile-btn-primary" : options.quiet ? " pile-btn-quiet" : "";
  return `<button type="button" class="pile-btn${look}" id="${escapeHtml(siteId(action, options.id))}" data-site-action="${action}"${
    options.id ? ` data-id="${escapeHtml(options.id)}"` : ""
  }${options.name ? ` aria-label="${escapeHtml(options.name)}"` : ""}${
    options.describe ? ` aria-describedby="${escapeHtml(options.describe)}"` : ""
  }${options.disabled ? " disabled" : ""}>${escapeHtml(label)}</button>`;
}

const actions = (...buttons: string[]): string =>
  `<div class="pile-answer-actions">${buttons.filter(Boolean).join("")}</div>`;

// ---- the line above the list --------------------------------------------

export function renderWebsiteLine(website: any, active: boolean): string {
  const fresh = count(website?.new_since_yesterday);
  const answered = count(website?.answered_you);
  if (!website || (!website.on && !fresh && !answered && !active)) return "";
  const words = `In ${answered} request${answered === 1 ? "" : "s"} the person answered your question.`;
  return `<p class="pile-site-line">From the website since yesterday: ${fresh} new.
    ${
      answered || active
        ? `<button type="button" class="pile-link" data-pile-website-view aria-pressed="${active}">${escapeHtml(words)}</button>`
        : ""
    }</p>`;
}

// ---- settings -----------------------------------------------------------

const NOT_CONNECTED =
  "This PC is not connected to a town website. Ask your IT person. Everything else in Records works without it.";

const PAUSED = "The website connection is off, because a backup was restored on this PC.";

function connectionLines(connection: any, busy = ""): string {
  if (connection.paused) {
    return `<div data-site-paused>${renderNotice({
      kind: "warn",
      message: `${PAUSED} Nothing goes to the website and nothing comes from it.`,
    })}
      <p>The backup does not know what people did after it was made. Check these things first:</p>
      <ul>
        <li>Look at each request with a private page. Take back each answer or file that came back.</li>
        <li>Look at each released file that was stopped after the backup. Stop it again.</li>
        <li>After you connect, make a new private link for each request whose link does not open.</li>
      </ul>
      ${actions(button("resume", busy === "resume" ? "Connecting…" : "I checked this. Connect the website again", { disabled: Boolean(busy) }))}</div>`;
  }
  if (!connection.connected) {
    return `<p><strong>${NOT_CONNECTED}</strong></p>${
      connection.problem ? `<p class="pile-help">For your IT person: ${escapeHtml(outside(connection.problem))}</p>` : ""
    }`;
  }
  const waiting = count(connection.waiting);
  const oldest = connection.oldest_waiting_at ? ` The oldest is from ${formatMoment(connection.oldest_waiting_at)}.` : "";
  const last = connection.last_connected_at
    ? `The website last connected on ${formatMoment(connection.last_connected_at)}.${
        connection.answers_now ? "" : " It does not answer now. Townlight tries again by itself."
      } ${waiting} request${waiting === 1 ? " is" : "s are"} waiting there${connection.answers_now ? "" : ", as far as Townlight knows"}.${waiting ? oldest : ""}`
    : "The website has not answered since Townlight started. Townlight tries again by itself.";
  const unreadable = count(connection.unreadable);
  const stuck = count(connection.stuck);
  return `<p>${escapeHtml(last)}</p>
    ${
      unreadable
        ? renderNotice({
            kind: "warn",
            message: `${unreadable} message${unreadable === 1 ? "" : "s"} on the website could not be read. ${unreadable === 1 ? "It" : "One of them"} can be a records request. Ask your IT person to look at the key file of the website.`,
          })
        : ""
    }
    ${
      stuck
        ? renderNotice({
            kind: "warn",
            message: `${stuck} message${stuck === 1 ? "" : "s"} from the website failed for more than an hour. ${stuck === 1 ? "It" : "One of them"} can be a records request. Ask your IT person to look at the log of this PC.`,
          })
        : ""
    }`;
}

/** What the website does now is what it was told last, not what was saved here. */
function stateLine(saved: any, connection: any): string {
  const told = connection?.connected ? connection.told_open : null;
  if (saved.on) {
    if (told === true) return "<strong>On.</strong> People can send records requests on the town website.";
    return told === false
      ? "<strong>On, but the website does not know it yet.</strong> Townlight tells it when it answers."
      : "<strong>On here.</strong> Townlight does not know yet if the website takes new requests.";
  }
  if (told === true) {
    return "<strong>Off, but the website does not know it yet.</strong> It still takes new requests. Townlight tells it when it answers.";
  }
  if (told === false) {
    return "<strong>Off.</strong> New requests are closed on the website. People can still open the requests they already sent.";
  }
  // Nobody ever turned it on here, and there is no website.
  if (connection && !connection.connected && !saved.contact) return "<strong>Off.</strong>";
  return "<strong>Off here.</strong> Townlight does not know yet if the website has closed new requests.";
}

export function renderWebsiteSettings(view: any): string {
  const { saved, connection, connectionError, loading, busy, notice, draft, typing } = view;
  const heading = `<h3 id="pile-site-heading" tabindex="-1">Town website</h3>`;
  if (!saved && !connection && !connectionError) {
    return `${heading}<p class="pile-ai-status" role="status" aria-busy="true">Loading…</p>`;
  }
  const on = Boolean(saved?.on);
  const connected = Boolean(connection?.connected);
  const look = button("connection", loading ? "Looking…" : "Look again", { quiet: true, disabled: loading || Boolean(busy) });
  const problem = connectionError
    ? renderNotice({
        kind: "warn",
        message: `Townlight could not read the state of the connection. ${connectionError.message}`,
        document: connectionError.document,
      })
    : "";
  const state = `<div data-site-state>${saved ? `<p class="pile-ai-status">${stateLine(saved, connection)}</p>` : ""}
    ${connection ? connectionLines(connection, busy) : ""}${problem}</div>${actions(look)}`;
  // A field that a person writes in stays, also when the connection goes away.
  const writes = typing || draft !== undefined;
  if (!saved || (!connected && !on && !saved.contact && !writes)) return `${heading}${renderNotice(notice)}${state}`;
  const changed = draft !== undefined && draft !== saved.contact;
  return `${heading}
    <p class="pile-help">Let people send records requests on the town website. They come into this same pile. A person answers each one.</p>
    ${state}
    <label class="pile-answer-label" for="pile-site-help-text">What people see if they need help</label>
    <textarea id="pile-site-help-text" class="pile-answer-text pile-reuse-reason" rows="3" maxlength="${CONTACT_LIMIT}" required aria-describedby="pile-site-help-text-help"${
      busy ? " readonly" : ""
    }></textarea>
    <p class="pile-help" id="pile-site-help-text-help">Write the name of the office, a phone number and an email. Everybody can read this on the town website. Up to ${CONTACT_LIMIT} characters.</p>
    ${renderNotice(notice)}
    ${actions(
      on
        ? button("contact", busy === "contact" ? "Saving…" : "Save this text", { primary: true, disabled: Boolean(busy) || !changed })
        : button("on", busy === "on" ? "Saving…" : "Turn on", { primary: true, disabled: Boolean(busy) || !connected }),
      on ? button("off", busy === "off" ? "Saving…" : "Turn off", { disabled: Boolean(busy) }) : "",
    )}`;
}

// ---- one request --------------------------------------------------------

export const isLive = (release: any): boolean => release?.state === "on_page" || release?.state === "stopped";
export const releasesOf = (site: any): any[] => (Array.isArray(site?.releases) ? site.releases : []);
export const releaseName = (release: any): string =>
  release?.kind === ANSWER ? "The answer" : outside(release?.file_name || "File");

/** What a person can tick now: the answer, and each copy that may go out and is not on the page. */
export function choicesOf(site: any): any[] {
  if (!site?.can_put) return [];
  const live = releasesOf(site).filter(isLive);
  const copies = (Array.isArray(site.copies) ? site.copies : [])
    .filter((copy: any) => !live.some((release) => release.copy_id === copy.copy_id))
    .map((copy: any) => ({ key: String(copy.copy_id), ...copy }));
  const answer = live.some((release) => release.kind === ANSWER)
    ? []
    : [{ key: ANSWER, can_put: true, text: String(site.answer_text || "") }];
  return [...answer, ...copies];
}

/** The button names exactly what goes out. */
export function putLabel(files: number, answer: boolean): string {
  const some = files ? `${files} file${files === 1 ? "" : "s"}` : "";
  const what = [some, answer ? "the answer" : ""].filter(Boolean).join(" and ");
  return what ? `Put ${what} on the page` : "Put on the page";
}

function choice(item: any, view: any): string {
  const id = siteId("tick", item.key);
  const busy = Boolean(view.busy);
  const tick = (label: string, describe: string) =>
    `<label class="pile-check"><input type="checkbox" id="${escapeHtml(id)}" data-site-tick="${escapeHtml(item.key)}" aria-describedby="${escapeHtml(
      describe,
    )}"${view.ticked.has(item.key) ? " checked" : ""}${busy ? " disabled" : ""} /> <span>${escapeHtml(label)}</span></label>`;
  if (item.key === ANSWER) {
    const text = siteId("answer-text");
    return `<li>${tick("The answer", text)}
      <div class="pile-fulltext pile-site-answer" id="${text}">${escapeHtml(item.text)}</div></li>`;
  }
  const facts = siteId("facts", item.key);
  const kind = item.kind === "redacted copy" ? "redacted copy" : "release-ready copy";
  const note = item.note ? siteId("note", item.key) : "";
  const line = [item.title && item.title !== item.file_name ? outside(item.title) : "", fileSize(item.size_bytes), kind].filter(Boolean).join(" · ");
  return `<li>${
    item.can_put ? tick(outside(item.file_name), `${facts} ${note}`.trim()) : `<p><strong>${escapeHtml(outside(item.file_name))}</strong></p>`
  }<p class="pile-help" id="${escapeHtml(facts)}">${escapeHtml(line)}</p>${
    note ? `<p class="pile-note" id="${escapeHtml(note)}">${escapeHtml(outside(item.note))}</p>` : ""
  }${
    item.can_put ? "" : `<p class="pile-note">${escapeHtml(item.why_not || "This file cannot go on the page.")}</p>`
  }</li>`;
}

function putForm(site: any, view: any): string {
  const items = choicesOf(site);
  if (!items.length) return "";
  const ready = items.filter((item) => item.can_put && view.ticked.has(item.key));
  const files = ready.filter((item) => item.key !== ANSWER).length;
  const days = Number(view.days || site.days) || 30;
  const choices = [...new Set([...DAY_CHOICES, days])].sort((one, two) => one - two);
  const busy = view.busy === "put";
  return `<fieldset class="pile-site-put"><legend>Put the answer on the private page</legend>
    <p class="pile-help">Tick each thing that this requester may have. Read the answer and look at each file first. Nothing is ticked for you.</p>
    <ul class="pile-site-list">${items.map((item) => choice(item, view)).join("")}</ul>
    <label class="pile-answer-label" for="pile-site-days">The requester can get these things for</label>
    <select id="pile-site-days" class="pile-answer-kind"${view.busy ? " disabled" : ""}>${choices
      .map((value) => `<option value="${value}"${value === days ? " selected" : ""}>${value} days</option>`)
      .join("")}</select>
    <p class="pile-note" id="pile-site-put-help">Anyone with the private link can open what you put there. You can take it back later, but Townlight cannot remove what the requester already saved.</p>
    ${actions(
      button("put", busy ? "Putting it on the page…" : putLabel(files, ready.length > files), {
        primary: true,
        disabled: Boolean(view.busy) || !ready.length,
        describe: "pile-site-put-help",
      }),
    )}
  </fieldset>`;
}

const TAKE_BACK_FILE =
  "New downloads stop now. A copy already on the website is closed within 15 minutes. If the requester already saved the file, Townlight cannot remove it.";
const TAKE_BACK_ANSWER =
  "The website stops showing the answer within 15 minutes. The requester can have read or saved it already. Townlight cannot undo that.";

function takeBackForm(release: any, view: any): string {
  const id = String(release.id);
  const help = siteId("reason-help", id);
  const field = siteId("reason", id);
  const busy = Boolean(view.busy);
  return `<div role="group" class="pile-reuse-choice" aria-label="${escapeHtml(`Take back: ${releaseName(release)}`)}">
    <label class="pile-answer-label" for="${escapeHtml(field)}">Why do you take this back?</label>
    <textarea id="${escapeHtml(field)}" class="pile-answer-text pile-reuse-reason" rows="2" required data-site-reason="${escapeHtml(id)}" aria-describedby="${escapeHtml(help)}"${
      busy ? " readonly" : ""
    }></textarea>
    <p class="pile-help" id="${escapeHtml(help)}">${
      release.kind === ANSWER ? TAKE_BACK_ANSWER : TAKE_BACK_FILE
    } The page then says that the town took something back. Only staff see your name and your reason.</p>
    ${actions(
      button("take", view.busy === `take:${id}` ? "Taking it back…" : "Take back", {
        id,
        primary: true,
        disabled: busy || !view.reason(id).trim(),
        describe: help,
        name: `Take back now: ${releaseName(release)}`,
      }),
      button("take-cancel", "Cancel", { id, quiet: true, disabled: busy, name: `Cancel: ${releaseName(release)}` }),
    )}
  </div>`;
}

function renderRelease(release: any, site: any, view: any): string {
  const id = String(release.id);
  const file = release.kind !== ANSWER;
  const by = (name: unknown): string => (name ? ` by ${outside(name)}` : "");
  const lines: string[] = [];
  let badge = "";
  if (release.state === "taken_back") {
    badge = `<span class="pile-badge pile-badge-warn">Taken back</span>`;
    lines.push(`Taken back on ${formatReceived(release.taken_back_at)}${by(release.taken_back_by)}. Reason: ${outside(release.reason || "not given")}`);
  } else if (release.state === "over") {
    badge = `<span class="pile-badge">Time is over</span>`;
    lines.push(`It was on the page until ${formatReceived(release.until)}. The requester cannot get it there any more.`);
  } else if (release.state === "stopped") {
    badge = `<span class="pile-badge pile-badge-warn">Does not go out</span>`;
    lines.push(outside(release.why_stopped || "Townlight does not give this out any more."));
  } else {
    badge = `<span class="pile-badge pile-badge-ok">On the page</span>`;
    lines.push(`On the page since ${formatReceived(release.put_at)}${by(release.put_by)}, until ${formatReceived(release.until)}.`);
  }
  if (file) {
    lines.push(
      release.first_sent_at
        ? `Sent to the requester's page on ${formatReceived(release.first_sent_at)}.`
        : release.state === "on_page"
          ? "Not opened yet."
          : "It was not opened on the page.",
    );
  }
  const open = view.forms.has(id);
  const live = isLive(release);
  const answer = releasesOf(site).find((other) => other.kind === ANSWER && isLive(other));
  // A letter can still name the file that is gone.
  const letter =
    file && release.state === "taken_back" && answer
      ? `<div class="pile-notice is-warn"><p>${
          answer.state === "on_page"
            ? "The answer letter is still on the page. It can still name this file. Read it, and take it back too if it does."
            : "The answer letter does not go out now, but nobody took it back. It can still name this file. Read it, and take it back too if it does."
        }</p>${
          view.forms.has(String(answer.id))
            ? ""
            : button("take-form", "Take back the answer too", { id: String(answer.id), disabled: Boolean(view.busy) }).replace(
                / id="[^"]*"/,
                ` id="${escapeHtml(siteId("take-letter", id))}"`,
              )
        }</div>`
      : "";
  // A copy that came from an earlier request is stopped there.
  const first = file && release.state === "taken_back" && release.copy_id ? view.stopAt(String(release.copy_id)) : "";
  const elsewhere = first
    ? `<p class="pile-note">${escapeHtml(`To stop this copy for everybody, open request ${outside(first)}.`)}</p>`
    : "";
  const everybody =
    file && release.state === "taken_back" && release.copy_id && view.canStop(String(release.copy_id))
      ? `<div class="pile-reuse-choice"><p><strong>Is this copy wrong for everybody?</strong></p>
        <p class="pile-help">You took it back from this one page. Townlight can still offer it for other requests, if a person allows that.</p>
        ${actions(button("everybody", "Do not offer this copy any more", { id, disabled: Boolean(view.busy), name: `Do not offer this copy any more: ${releaseName(release)}` }))}</div>`
      : "";
  return `<li class="pile-reuse-item"><h5 id="${escapeHtml(siteId("release", id))}" tabindex="-1">${escapeHtml(releaseName(release))}</h5>
    <p class="pile-answer-state">${badge}${file ? ` ${escapeHtml(fileSize(release.size_bytes))}` : ""}</p>
    ${lines.map((line) => `<p>${escapeHtml(line)}</p>`).join("")}
    ${renderNotice(view.notices[id])}
    ${letter}${everybody}${elsewhere}
    ${
      !live
        ? ""
        : open
          ? takeBackForm(release, view)
          : actions(button("take-form", "Take back", { id, disabled: Boolean(view.busy), name: `Take back: ${releaseName(release)}` }))
    }</li>`;
}

function linkPart(site: any, view: any): string {
  const changed = site.link_changed_at
    ? `<p>The link was last changed on ${escapeHtml(formatReceived(site.link_changed_at))}${
        site.link_changed_by ? ` by ${escapeHtml(outside(site.link_changed_by))}` : ""
      }.</p>`
    : "";
  const heading = `<h4 id="pile-site-link-heading" tabindex="-1">Private link</h4>`;
  if (view.link) {
    return `${heading}<div class="pile-site-link">
      <p><strong>This is the new private link. Townlight shows it only now.</strong> Anyone with this link can open the request and its files. Give it only to the requester.</p>
      <label class="pile-answer-label" for="pile-site-link">New private link</label>
      <textarea id="pile-site-link" class="pile-answer-text pile-reuse-reason" rows="3" readonly autocomplete="off" spellcheck="false" aria-describedby="pile-site-link-help"></textarea>
      <p class="pile-help" id="pile-site-link-help">The old link gets no more news and no files. The status that the website saved under it is closed within 15 minutes when this PC is connected.</p>
      ${renderNotice(view.notices.link)}
      ${actions(button("copy-link", "Copy"), button("print-link", "Print"), button("hide-link", "I gave it to the requester. Hide it.", { quiet: true }))}
    </div>`;
  }
  const why = view.connection?.paused ? PAUSED : view.connection && !view.connection.connected ? NOT_CONNECTED : "";
  return `${heading}${changed}
    <p id="pile-site-new-help">Use this when the requester lost the link. Check first that you are talking to the requester. The old link stops working.</p>
    ${why ? `<p class="pile-note">${why}</p>` : ""}
    ${renderNotice(view.notices.link)}
    ${actions(
      button("new-link", view.busy === "link" ? "Making the link…" : "Make a new private link", {
        disabled: Boolean(view.busy) || Boolean(why),
        describe: "pile-site-new-help",
      }),
    )}`;
}

export function renderPrivatePage(site: any, view: any): string {
  const releases = releasesOf(site);
  const live = releases.some((release) => release.state === "on_page");
  return `<h3 id="pile-site-page-heading" tabindex="-1">Requester's private page</h3>
    <p>${escapeHtml(`Sent on the town website, ${formatReceived(site.sent_at)}.`)}</p>
    <p>The requester sees the request number, the status, the dates, and your questions and messages word for word. They do not see searches, exemption notes, names of staff or draft text.</p>
    <p class="pile-help">${
      site.can_put
        ? "To read what the requester wrote"
        : "To write a question, or to read what the requester answered"
    }, press “Work on this request”.</p>
    ${renderNotice(view.notices.page)}
    ${site.can_put ? putForm(site, view) : `<p class="pile-note">${escapeHtml(site.why_not || "Nothing can go on the page now.")}</p>`}
    ${
      releases.length
        ? `<h4 id="pile-site-list-heading">What was put on the page</h4>
        ${live ? `<p>The requester is not told by email. Tell them in your usual way.</p>` : ""}
        <ul class="pile-site-list">${releases.map((release) => renderRelease(release, site, view)).join("")}</ul>`
        : ""
    }
    ${linkPart(site, view)}`;
}
