/** Pure HTML builders for the boxes about released copies. Every value is escaped.
 *  Nothing here is chosen beforehand, and no text says that a copy is safe. */
import { escapeHtml, formatDate, renderNotice, outside } from "./pile-render.ts";

export const QUESTION = "May other people get this copy too?";
export const REASON_LIMIT = 2000;
export const TITLE_LIMIT = 300;

const REDACTED = "redacted copy";
const STOP = "Do not offer this copy any more";
const WARN_HELP = "Townlight cannot know who a copy is about. You decide.";

export const isRedacted = (copy: any): boolean => copy?.status === REDACTED;

/** Nobody said yet who may have this copy, and a person can say it now. */
export const isOpenQuestion = (copy: any): boolean =>
  !copy?.audience && !copy?.reused && copy?.can_offer === true;

export const copyTitle = (copy: any): string => String(copy?.title || copy?.file_name || "Copy");

/** The title as the service saves it: in one line. */
export const oneLine = (text: string): string => text.trim().split(/\s+/).join(" ");

/** The Records service writes this note at every copy that it attaches again. It gives the words with
 *  a copy that is released as is. With a redacted copy it gives none, but it writes them too. */
const SAME_COPY = "Same copy as released before";

/** What the requester will read about this copy: the title, the file name, the note and the own reason. */
export function outgoing(offer: any, typed: string): string {
  const title = oneLine(typed) || (offer.needs_title ? "" : String(offer.title || ""));
  const note = `the note “${offer.new_basis || SAME_COPY}”`;
  return `The requester will read: ${title ? `“${title}”` : "a new title that you still have to write"}, ${offer.new_file_name ?? offer.file_name}, ${
    isRedacted(offer) ? `${note}, and your reason` : `and ${note}`
  }.`;
}

/** The title field is open when the clerk opened it, when it is needed, and as long as it has a text.
 *  A text in it is sent with the copy, so it must be on the screen. */
export const titleOpen = (offer: any, forms: any, text: (what: string, id: string) => string): boolean =>
  Boolean(offer.needs_title || forms[offer.copy_id] === "title" || text("title", offer.copy_id));

/** Every field that this offer needs has a text. */
export const canAttach = (offer: any, text: (what: string, id: string) => string): boolean =>
  (isRedacted(offer) ? Boolean(text("reason", offer.copy_id).trim()) : Boolean(offer.new_basis)) &&
  (!offer.needs_title || Boolean(text("title", offer.copy_id).trim()));

/** The id of a control or a heading. It keeps the focus in its place when the box is drawn again. */
export const reuseId = (what: string, copyId: unknown): string => `pile-reuse-${what}-${String(copyId ?? "")}`;

export function fileSize(value: unknown): string {
  const size = Number(value);
  if (value === null || value === undefined || !Number.isFinite(size) || size < 0) return "";
  if (size < 1024) return `${size} byte${size === 1 ? "" : "s"}`;
  let shown = size / 1024;
  let unit = "KB";
  for (const larger of ["MB", "GB"]) {
    if (shown < 1024) break;
    shown /= 1024;
    unit = larger;
  }
  return `${shown < 10 ? shown.toFixed(1) : Math.round(shown)} ${unit}`;
}

type ButtonOptions = { primary?: boolean; quiet?: boolean; disabled?: boolean; describe?: string; expanded?: boolean };

function button(action: string, copy: any, label: string, options: ButtonOptions = {}): string {
  const look = options.primary ? " pile-btn-primary" : options.quiet ? " pile-btn-quiet" : "";
  return `<button type="button" class="pile-btn${look}" id="${escapeHtml(reuseId(action, copy.copy_id))}" data-reuse-action="${action}" data-copy="${escapeHtml(
    copy.copy_id,
  )}" aria-label="${escapeHtml(`${label}: ${outside(copyTitle(copy))}`)}"${
    options.describe ? ` aria-describedby="${escapeHtml(options.describe)}"` : ""
  }${options.expanded === undefined ? "" : ` aria-expanded="${options.expanded}"`}${
    options.disabled ? " disabled" : ""
  }>${escapeHtml(label)}</button>`;
}

/** The notice of one copy, with a button that belongs to this copy. */
export const copyNotice = (kind: string, message: string, copyId: string, action = "", label = "", document?: string): any => ({
  kind,
  message,
  ...(document ? { document } : {}),
  ...(action
    ? {
        actionLabel: label,
        actionAttr: `data-reuse-action="${action}" data-copy="${escapeHtml(copyId)}" id="${escapeHtml(reuseId(action, copyId))}"`,
      }
    : {}),
});

const actions = (...buttons: string[]): string =>
  `<div class="pile-answer-actions">${buttons.filter(Boolean).join("")}</div>`;

function facts(copy: any): string {
  const line = [outside(copy.file_name), fileSize(copy.size_bytes), isRedacted(copy) ? "Parts are blacked out" : "Released as is"]
    .filter(Boolean)
    .join(" · ");
  return `<p class="pile-reuse-file">${escapeHtml(line)}</p>`;
}

const hashLine = (copy: any): string =>
  `<p class="pile-reuse-hash">File hash (SHA-256) <code>${escapeHtml(copy.sha256 || "")}</code></p>`;

const itemHead = (copy: any): string =>
  `<h4 id="${escapeHtml(reuseId("copy", copy.copy_id))}" tabindex="-1">${escapeHtml(outside(copyTitle(copy)))}</h4>`;

/** A text field comes out empty. The view sets its text as a value, never as HTML. */
function reasonField(what: string, copy: any, label: string, describe: string, busy: boolean, rows = 3, needed = true): string {
  const id = escapeHtml(reuseId(what, copy.copy_id));
  return `<label class="pile-answer-label" for="${id}">${escapeHtml(label)}</label>
    <textarea id="${id}" class="pile-answer-text pile-reuse-reason" rows="${rows}"${needed ? " required" : ""} data-reuse-text="${what}" data-copy="${escapeHtml(
      copy.copy_id,
    )}" aria-describedby="${escapeHtml(describe)}"${busy ? " readonly" : ""}></textarea>`;
}

const retry = (kind: string, message: string, document?: string): string =>
  renderNotice({
    kind: "error",
    message,
    document,
    ...(kind === "permission" ? {} : { actionLabel: "Try again", actionAttr: 'data-reuse-action="reload" id="pile-reuse-reload"' }),
  });

const waiting = (text: string): string =>
  `<div class="pile-state pile-state-inline" role="status" aria-busy="true"><span class="pile-spinner" aria-hidden="true"></span><p>${escapeHtml(
    text,
  )}</p></div>`;

/** Reasons that were typed for a copy that is not on the screen any more. */
function leftOver(texts: any[]): string {
  return texts
    .map((entry) => {
      const id = escapeHtml(`pile-reuse-left-${entry.key}`);
      return `<div class="pile-answer-kept">
        <label class="pile-answer-label" for="${id}">Your text for “${escapeHtml(outside(entry.title))}” (not saved)</label>
        <textarea id="${id}" class="pile-answer-text pile-reuse-reason" rows="3" readonly data-reuse-left="${escapeHtml(entry.key)}"></textarea>
        <div class="pile-answer-actions"><button type="button" class="pile-btn pile-btn-quiet" id="pile-reuse-drop-${escapeHtml(
          entry.key,
        )}" data-reuse-action="drop" data-key="${escapeHtml(entry.key)}" aria-label="${escapeHtml(
          `Remove this text: ${outside(entry.title)}`,
        )}">Remove this text</button></div>
      </div>`;
    })
    .join("");
}

// ---- an open request: copies of earlier answers -------------------------

const decisionWord = (value: unknown): string =>
  value === "release" ? "Release" : value === "redact" ? "Redact" : String(value ?? "");

/** History only. The heading says so, and nothing of it goes into a field. */
function earlierDecisions(offer: any): string {
  const rows = Array.isArray(offer.decisions) ? offer.decisions : [];
  const list = rows
    .map(
      (row: any) =>
        `<li><strong>${escapeHtml(decisionWord(row?.decision))}:</strong> ${escapeHtml(row?.basis || "No reason is saved.")} <span class="pile-sub">${escapeHtml(
          [row?.person, row?.on ? formatDate(row.on) : ""].filter(Boolean).join(", "),
        )}</span></li>`,
    )
    .join("");
  return `<div class="pile-reuse-history" id="${escapeHtml(reuseId("history", offer.copy_id))}">
    <h5>What was decided then</h5>
    <p class="pile-help">This is history. It is not the decision for this request.</p>
    ${list ? `<ul>${list}</ul>` : `<p>${escapeHtml(offer.decisions_note || "No earlier decision is saved.")}</p>`}
  </div>`;
}

function renderOffer(offer: any, view: any): string {
  const id = offer.copy_id;
  const redacted = isRedacted(offer);
  const busy = Boolean(view.busy || view.locked);
  const notice = renderNotice(view.notices[id]);
  const from = [
    offer.released_on ? `Released on ${formatDate(offer.released_on)}` : "Released",
    offer.released_by ? ` by ${offer.released_by}` : "",
    offer.number ? `, request ${offer.number}` : ", for an earlier request",
    ".",
  ].join("");
  const save = button("save", offer, view.busy === `save:${id}` ? "Saving..." : "Save a copy to look at", { disabled: busy });
  const open = Boolean(view.history[id]);
  const head = `${itemHead(offer)}
    ${facts(offer)}
    <p>${escapeHtml(from)}</p>
    ${offer.why ? `<p><strong>Why:</strong> ${escapeHtml(outside(offer.why))}</p>` : ""}
    ${hashLine(offer)}`;
  if (offer.attached) {
    return `<article class="pile-reuse-item">${head}
      <p class="pile-answer-state"><span class="pile-badge pile-badge-ok">Attached</span> This request has this copy.</p>
      ${notice}${actions(save)}</article>`;
  }
  // For a copy with blacked-out parts the earlier reason stands above the field. It is never filled in.
  const history = redacted
    ? earlierDecisions(offer)
    : `${actions(button("history", offer, open ? "Hide the earlier decision" : "See the earlier decision", { quiet: true, expanded: open }))}
      ${open ? earlierDecisions(offer) : ""}`;
  const record = reuseId("record", id);
  const help = reuseId("reason-help", id);
  const known = redacted || Boolean(offer.new_basis);
  const words = redacted
    ? "Redact, with your own reason from the field above."
    : `Release: “${escapeHtml(offer.new_basis)}”.`;
  const titled = titleOpen(offer, view.forms, view.text);
  const titleHelp = reuseId("title-help", id);
  const out = reuseId("out", id);
  return `<article class="pile-reuse-item">${head}
    ${actions(save)}
    ${history}
    ${
      redacted
        ? `${reasonField("reason", offer, "Your reason for the blacked-out parts", help, busy)}
          <p class="pile-help" id="${escapeHtml(help)}">Write your own reason. The button works after that. The reason also shows on the public status page of this request, so write no private facts and no number of another request in it.</p>`
        : ""
    }
    ${
      offer.needs_title
        ? `<div class="pile-reuse-history"><p><strong>Title then:</strong> ${escapeHtml(outside(copyTitle(offer)))}</p>
          ${offer.title_note ? `<p class="pile-help">${escapeHtml(offer.title_note)}</p>` : ""}</div>`
        : actions(
            button("title-field", offer, titled ? "Keep the title" : "Use another title", { quiet: true, disabled: busy, expanded: titled }),
          )
    }
    ${
      titled
        ? `${reasonField("title", offer, "New title for this request", titleHelp, busy, 2, Boolean(offer.needs_title))}
          <p class="pile-help" id="${escapeHtml(titleHelp)}">The requester can read this title. Do not name another person or another request in it.</p>`
        : ""
    }
    <p>Attach it only if it is right for this requester today: the law still allows it, it is not about a private person, and no newer version exists.</p>
    <p class="pile-note pile-reuse-out" id="${escapeHtml(out)}">${escapeHtml(outgoing(offer, view.text("title", id)))}</p>
    ${
      known
        ? `<p class="pile-note" id="${escapeHtml(record)}">Your press attaches this one copy and saves this decision for this request, in your name: <strong>${words}</strong> It approves nothing and closes nothing.</p>`
        : `<p class="pile-note" id="${escapeHtml(record)}">The Records service did not say what the press will save. Reload the request.</p>`
    }
    ${notice}
    ${actions(
      button("attach", offer, view.attaching === id ? "Attaching..." : "Attach this copy", {
        primary: true,
        disabled: busy || !canAttach(offer, view.text),
        describe: `${out} ${record}${redacted ? ` ${help}` : ""}${titled ? ` ${titleHelp}` : ""}`,
      }),
    )}
  </article>`;
}

/** A copy that this request holds was withdrawn. The service refuses its answer. */
function stoppedCopies(copies: any[], requestId: string): string {
  const stopped = copies.filter((copy) => copy?.stopped);
  if (!stopped.length) return "";
  return `<div class="pile-notice is-warn pile-answer-before"><div>
      <p><strong>No longer offered to others:</strong> ${escapeHtml(stopped.map((copy: any) => outside(copyTitle(copy))).join(", "))}. This request cannot be answered with ${
        stopped.length === 1 ? "this copy" : "these copies"
      }.</p>
      <p>The way out: on “Work on one request”, attach a newer release copy to the same document. Then come back, read the answer, and approve it again. If there is no newer copy, start a new request.</p></div>
      <button type="button" class="pile-btn" id="pile-reuse-work" data-pile-work-request="${escapeHtml(requestId)}">Work on one request</button></div>`;
}

function renderBefore(view: any): string {
  const found = view.offers;
  const items = Array.isArray(found?.items) ? found.items : [];
  const stopped = stoppedCopies(view.copies || [], view.id);
  const limit = found?.limit_reached
    ? `<p class="pile-help">Townlight looked only at the ${escapeHtml(
        Number(found.looked_at || 0).toLocaleString("en-US"),
      )} newest answers with a copy for anyone.</p>`
    : "";
  // Without its own copies nobody knows if this request has one that was stopped.
  const failed = view.offersError || view.copiesError;
  const problem = failed
    ? retry(
        failed.kind,
        [
          view.offersError && "Townlight could not look for copies that were released before.",
          view.copiesError && "Townlight could not read the copies of this request.",
          failed.message,
        ].filter(Boolean).join(" "),
        failed.document,
      )
    : "";
  const left = leftOver(view.left);
  const line = !found
    ? view.offersError ? "" : waiting("Looking for copies that were released before…")
    : items.length
      ? ""
      : found.why_none
        ? `<p>${escapeHtml(found.why_none)}</p>`
        : limit
          ? "<p>Townlight found no copy for the same request.</p>"
          : "";
  if (!items.length && !line && !limit && !problem && !stopped && !left) return "";
  return `<h3 id="pile-reuse-heading" tabindex="-1">${items.length ? "These copies were released before" : "Copies released before"}</h3>
    ${stopped}${problem}${line}
    ${
      items.length
        ? `<p class="pile-help">They were released for a request that asks for the same. Townlight only offers them. You decide for each copy.</p>`
        : ""
    }
    ${limit}
    ${items.map((offer: any) => renderOffer(offer, view)).join("")}
    ${left}`;
}

// ---- an answered request: who may have its copies -----------------------

/** "Anyone" can be saved while another answer with the same file still says no. */
export const isOffered = (copy: any): boolean => copy.can_offer === true && !copy.waiting;

const AUDIENCE: Record<string, { badge: string; words: string }> = {
  anyone: { badge: "Anyone", words: "Anyone who asks may have this copy." },
  requester_only: { badge: "Only this requester", words: "Townlight does not offer this copy to others." },
  withdrawn: { badge: "Not offered any more", words: "Townlight does not offer this copy to others any more." },
};

function chooser(copy: any, view: any, later: boolean): string {
  const id = copy.copy_id;
  const busy = Boolean(view.busy);
  const canAnyone = copy.can_offer === true;
  const tick = canAnyone && copy.needs_check && copy.audience !== "anyone";
  const ticked = view.checked.has(id);
  const [ask, why, warn, help] = ["ask", "why", "warn", "check-help"].map((what) => escapeHtml(reuseId(what, id)));
  const describe = [copy.warning && warn, tick && help, !canAnyone && copy.why_not && why].filter(Boolean).join(" ");
  return `<div role="group" aria-labelledby="${ask}" class="pile-reuse-choice">
    <p id="${ask}"><strong>${QUESTION}</strong></p>
    <p class="pile-help">${WARN_HELP}${copy.audience ? "" : " Without an answer, Townlight does not offer it."}</p>
    ${copy.warning ? `<div class="pile-notice is-warn"><p id="${warn}">${escapeHtml(outside(copy.warning))}</p></div>` : ""}
    ${copy.waiting ? `<p class="pile-note">${escapeHtml(copy.waiting)}</p>` : ""}
    ${canAnyone || !copy.why_not ? "" : `<p class="pile-note" id="${why}">${escapeHtml(copy.why_not)}</p>`}
    ${
      tick
        ? `<label class="pile-check"><input type="checkbox" id="${escapeHtml(reuseId("check", id))}" data-reuse-check="${escapeHtml(
            id,
          )}" aria-describedby="${help}"${ticked ? " checked" : ""}${busy ? " disabled" : ""} /> I checked: this copy is not about the requester or another private person.</label>
          <p class="pile-help" id="${help}">“Anyone who asks may have this copy” works after you tick this box.</p>`
        : ""
    }
    ${actions(
      copy.audience === "anyone"
        ? ""
        : button("anyone", copy, "Anyone who asks may have this copy", {
            disabled: busy || !canAnyone || (tick && !ticked),
            describe,
          }),
      copy.audience === "requester_only" ? "" : button("requester_only", copy, "Only this requester", { disabled: busy }),
      // A mistake in the copy must not wait for another choice first.
      copy.audience ? "" : button("stop", copy, STOP, { quiet: true, disabled: busy }),
      later
        ? button("later", copy, "Decide later", { disabled: busy })
        : button("cancel", copy, "Cancel", { quiet: true, disabled: busy }),
    )}
  </div>`;
}

function stopForm(copy: any, view: any): string {
  const id = copy.copy_id;
  const help = reuseId("stop-help", id);
  const given = Number(copy.given_to_answers) || 0;
  const busy = Boolean(view.busy);
  return `<div role="group" class="pile-reuse-choice" aria-label="${escapeHtml(`Do not offer this copy any more: ${outside(copyTitle(copy))}`)}">
    ${
      given
        ? `<div class="pile-notice is-warn"><p>${given} answered request${given === 1 ? "" : "s"} got this copy again. Townlight cannot take ${
            given === 1 ? "it" : "those"
          } back.</p></div>`
        : ""
    }
    ${reasonField("stop-reason", copy, "Why must this copy not be offered any more?", help, busy)}
    <p class="pile-help" id="${escapeHtml(help)}">Write the reason. The button works after that. A request that is still open and has this copy cannot be answered with it any more. If the file is on a requester's private page, Townlight takes it off that page too.</p>
    ${actions(
      button("withdrawn", copy, STOP, {
        primary: true,
        disabled: busy || !view.text("stop-reason", id).trim(),
        describe: help,
      }),
      button("cancel", copy, "Cancel", { quiet: true, disabled: busy }),
    )}
  </div>`;
}

function renderOwnCopy(copy: any, view: any): string {
  const id = copy.copy_id;
  const busy = Boolean(view.busy);
  const form = view.forms[id];
  const known = AUDIENCE[String(copy.audience)];
  const asks = isOpenQuestion(copy) && !view.later.has(id);
  const saves = copy.reused ? !copy.stopped : copy.audience === "anyone" && isOffered(copy);
  const save = saves ? button("save", copy, view.busy === `save:${id}` ? "Saving..." : "Save a copy", { disabled: busy }) : "";
  const head = `${itemHead(copy)}${facts(copy)}${hashLine(copy)}`;
  const notice = renderNotice(view.notices[id]);
  if (copy.reused) {
    return `<article class="pile-reuse-item">${head}
      <p class="pile-note">${escapeHtml(copy.why_not || "")}</p>
      ${
        copy.first_number
          ? `<p>First released for request ${escapeHtml(copy.first_number)}. Look for it with the filter “Answered”.</p>`
          : ""
      }
      ${copy.stopped ? `<p class="pile-answer-state"><span class="pile-badge pile-badge-warn">Not offered any more</span> This answer stays as it is.</p>` : ""}
      ${notice}${save ? actions(save) : ""}</article>`;
  }
  let state = "";
  if (known) {
    const who = [copy.decided_by ? ` by ${outside(copy.decided_by)}` : "", copy.decided_on ? ` on ${formatDate(copy.decided_on)}` : ""].join("");
    state = `<p class="pile-answer-state"><span class="pile-badge${copy.audience === "anyone" ? "" : " pile-badge-warn"}">${known.badge}</span> ${
      copy.audience === "anyone" && !isOffered(copy)
        ? "A person said that anyone may have this copy, but Townlight does not offer it now."
        : known.words
    }${who ? ` Decided${escapeHtml(who)}.` : ""}</p>
      ${copy.reason ? `<p><strong>Reason:</strong> ${escapeHtml(outside(copy.reason))}</p>` : ""}
      ${
        Number(copy.given_to_answers) > 0
          ? `<p>${Number(copy.given_to_answers)} answered request${Number(copy.given_to_answers) === 1 ? "" : "s"} got this copy again.</p>`
          : ""
      }`;
  } else if (!asks && !form) {
    state = `<p class="pile-answer-state"><span class="pile-badge">No answer yet</span> Townlight does not offer this copy to others.</p>`;
  }
  // Right after the saving, the notice has the same sentence.
  const held = copy.why_not || copy.waiting;
  const whyNot =
    held && !asks && !form && !String(view.notices[id]?.message || "").includes(held)
      ? `<p class="pile-note">${escapeHtml(held)}</p>`
      : "";
  let body = "";
  if (form === "stop") body = stopForm(copy, view);
  else if (form === "choose" || asks) body = chooser(copy, view, asks && !form);
  else {
    body = actions(
      save,
      button("change", copy, known ? "Change" : "Decide now", { disabled: busy }),
      copy.audience !== "withdrawn" ? button("stop", copy, STOP, { quiet: true, disabled: busy }) : "",
    );
  }
  return `<article class="pile-reuse-item">${head}${state}${whyNot}${notice}${body}</article>`;
}

function renderOwn(view: any): string {
  const copies = view.copies;
  const left = leftOver(view.left);
  const problem = view.copiesError ? retry(view.copiesError.kind, `The released copies could not be read. ${view.copiesError.message}`, view.copiesError.document) : "";
  if (copies && !copies.length && !problem && !left) return "";
  return `<h3 id="pile-reuse-heading" tabindex="-1">Released copies</h3>
    ${problem}
    ${!copies && !problem ? waiting("Reading the released copies…") : ""}
    ${(copies || []).map((copy: any) => renderOwnCopy(copy, view)).join("")}
    ${left}`;
}

export const renderReuse = (view: any): string => (view.answered ? renderOwn(view) : renderBefore(view));
