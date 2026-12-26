/** Pure HTML builders for the answer boxes of the request pile. Every value is escaped.
 *  Letter boxes come out empty: the view sets their text as a value, never as HTML. */
import { escapeHtml, formatMoment, outside, renderNotice } from "./pile-render.ts";

const KINDS = [
  { value: "copies", label: "Released copies" },
  { value: "not_kept", label: "We do not keep this" },
  { value: "question", label: "Question to the requester" },
  { value: "acknowledgement", label: "Acknowledgement" },
];

const FIELD_HELP: Record<string, string> = {
  name: "the name of the requester",
  number: "the request number",
  received: "the day the request arrived",
  due: "the due date",
  records: "the records you do not keep",
  keepers: "who keeps them",
  missing: "what the request does not say",
  copies: "the released copies, one on each line",
};

export function answerKindLabel(kind: unknown): string {
  const key = String(kind ?? "");
  return KINDS.find((item) => item.value === key)?.label || key;
}

/** Questions and acknowledgements are messages. They are never the response of the request. */
export function isMessageKind(kind: unknown): boolean {
  return kind === "question" || kind === "acknowledgement";
}

const off = (disabled: unknown): string => (disabled ? " disabled" : "");

function button(action: string, label: string, options: any = {}): string {
  const look = options.primary ? " pile-btn-primary" : options.quiet ? " pile-btn-quiet" : "";
  return `<button type="button" class="pile-btn${look}" data-answer-action="${action}"${
    options.extra || ""
  }${off(options.disabled)}>${escapeHtml(label)}</button>`;
}

function kindSelect(id: string, kinds: any[], chosen: string, disabled: boolean): string {
  const known = kinds.some((item) => item.kind === chosen);
  return `<label class="pile-answer-label" for="${id}">Kind of answer</label>
    <select id="${id}" class="pile-answer-kind" aria-describedby="${id}-help"${off(disabled)}>
      ${known ? "" : `<option value="" selected>Choose a kind</option>`}
      ${kinds
        .map(
          (item) =>
            `<option value="${escapeHtml(item.kind)}"${item.kind === chosen ? " selected" : ""}${off(
              item.can_use === false,
            )}>${escapeHtml(answerKindLabel(item.kind))}</option>`,
        )
        .join("")}
    </select>
    <p class="pile-help" id="${id}-help">Another kind puts another letter in the box below.</p>`;
}

/** Text of the clerk that another text took the place of. It stays until the clerk removes it. */
function keptText(id: string, kept: string, disabled: boolean, fits = true): string {
  if (!kept) return "";
  return `<div class="pile-answer-kept">
    <label class="pile-answer-label" for="${id}">Your earlier text (not saved)</label>
    <textarea id="${id}" class="pile-answer-text" rows="5" readonly></textarea>
    <div class="pile-answer-actions">
      ${button("use-kept", "Use my earlier text", { disabled: disabled || !fits })}
      ${button("drop-kept", "Remove my earlier text", { quiet: true, disabled })}
    </div>
  </div>`;
}

function loadingLine(text: string): string {
  return `<div class="pile-state pile-state-inline" role="status" aria-busy="true"><span class="pile-spinner" aria-hidden="true"></span><p>${escapeHtml(
    text,
  )}</p></div>`;
}

const STEP_STATE: Record<string, string> = {
  package: "The response is exported. The request is not closed yet.",
  fulfil: "The response is exported. The request is not closed yet.",
  close: "The request is marked answered. It is not closed yet.",
};

/** What is done and what is missing, in words. Empty before the first step. */
export function stepState(nextStep: unknown): string {
  return STEP_STATE[String(nextStep ?? "")] || "";
}

function copyList(copies: any[]): string {
  if (!copies.length) return "";
  return `<details class="pile-answer-copies"><summary>Copies in this answer (${copies.length})</summary><ul>${copies
    .map(
      (copy) =>
        `<li><strong>${escapeHtml(outside(copy?.title || copy?.file_name || "Copy"))}</strong> <span>${escapeHtml(
          [outside(copy?.file_name), copy?.status].filter(Boolean).join(" · "),
        )}</span> <code>${escapeHtml(copy?.sha256 || "")}</code></li>`,
    )
    .join("")}</ul></details>`;
}

const SAVE_LABEL: Record<string, string> = {
  question: "Save this question",
  acknowledgement: "Save this acknowledgement",
};

/** Only this kind closes a request without a record. So a person must say that the letter covers it all. */
export const needsWholeTick = (data: any): boolean => data?.kind === "not_kept";

/** Why the button does not work yet. Empty after the tick. */
export const wholeTickHelp = (ticked: boolean): string =>
  ticked ? "" : "The approve button works after you read the whole request and tick this box.";

/** What a person must still do on the other tab before this request can be closed. The service counts it. */
export const beforeClose = (data: any): string[] =>
  (Array.isArray(data?.before_close) ? data.before_close : []).map(String).filter(Boolean);
export const BEFORE_CLOSE = "Do this before you close the request:";

/** The request or its answer could not be read again. */
export const problemWords = (problem: any): string =>
  `The request could not be read again. No letter can be approved before that. ${problem?.message || ""}`.trim();

function problemBox(letter: any): string {
  if (!letter.problem) return "";
  return renderNotice({
    kind: "error",
    message: problemWords(letter.problem),
    document: letter.problem.document,
    ...(letter.problem.kind === "permission"
      ? {}
      : { actionLabel: "Reload request", actionAttr: 'data-answer-action="reload"' }),
  });
}

function beforeList(letter: any): string {
  const items = beforeClose(letter.data);
  if (!items.length) return "";
  return `<div class="pile-notice is-warn pile-answer-before"><div id="pile-answer-before"><p><strong>${BEFORE_CLOSE}</strong></p>
      <ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul></div>
      <button type="button" class="pile-btn" data-pile-work-request="${escapeHtml(letter.id)}">Work on one request</button></div>`;
}

function wholeTick(letter: any, working: boolean): string {
  const words = (Array.isArray(letter.data.more_words) ? letter.data.more_words : []).filter(Boolean);
  const warning = words.length
    ? `<div class="pile-notice is-warn"><p id="pile-answer-more"><strong>Check this first.</strong> The request also has these words: ${escapeHtml(
        words.map(outside).join(", "),
      )}.</p></div>`
    : "";
  return `${warning}<label class="pile-check"><input type="checkbox" id="pile-answer-whole" aria-describedby="${
    words.length ? "pile-answer-more " : ""
  }pile-answer-whole-help"${letter.whole ? " checked" : ""}${working || letter.problem ? " disabled" : ""} /> I read the whole request. It asks for nothing else.</label>
    <p class="pile-help" id="pile-answer-whole-help">${wholeTickHelp(Boolean(letter.whole))}</p>`;
}

export function renderAnswerBox(letter: any): string {
  const heading = `<h3 id="pile-answer-heading" tabindex="-1">Answer</h3>`;
  const notice = renderNotice(letter.notice);
  const data = letter.data;
  if (!data) {
    if (letter.error) {
      return `${heading}${renderNotice({
        kind: "error",
        message: letter.error.message,
        document: letter.error.document,
        ...(letter.error.kind === "permission"
          ? {}
          : { actionLabel: "Try again", actionAttr: 'data-answer-action="reload"' }),
      })}`;
    }
    return `${heading}${loadingLine("Getting the answer ready…")}`;
  }
  const working = Boolean(letter.busy || letter.loading);
  const done = data.next_step === "done";
  const problem = letter.loading ? "" : problemBox(letter);
  const locked = done || letter.approved || Boolean(letter.sent);
  const kinds = Array.isArray(data.kinds) ? data.kinds : [];
  const message = isMessageKind(data.kind);
  const whyNot = kinds.filter((item: any) => item?.can_use === false && item.why_not);
  const whyText = data.why
    ? `<p class="pile-answer-why" id="pile-answer-why"><strong>Why:</strong> ${escapeHtml(outside(data.why))}</p>`
    : "";
  // `why` can say what a person must read before the close. So it stands right above that button.
  const closing = letter.approved && !letter.unread && !done && !letter.sent;
  const why = closing ? "" : whyText;

  let state = "";
  if (done) {
    state = `<p class="pile-answer-state"><span class="pile-badge pile-badge-ok">Closed</span> This request is answered and closed.</p>`;
  } else if (letter.sent) {
    state = `<p class="pile-answer-state"><span class="pile-badge pile-badge-ok">Saved</span> ${
      letter.sent === "question" ? "The question" : "The acknowledgement"
    } is saved in the local list of notices. The request stays open.</p>`;
  } else if (letter.unread) {
    state = `<p class="pile-answer-state"><span class="pile-badge pile-badge-warn">New letter</span> Another letter is approved for this request now. Read it before you go on.</p>`;
  } else if (letter.approved) {
    state = `<p class="pile-answer-state"><span class="pile-badge pile-badge-ok">Approved</span> ${escapeHtml(
      stepState(data.next_step) || "A person approved this letter. The request is not closed yet.",
    )}</p>`;
  } else if (letter.changing) {
    state = `<p class="pile-answer-state"><span class="pile-badge pile-badge-warn">Changing</span> The approved letter counts until you approve the new one.</p>`;
  } else if (letter.other) {
    state = `<p class="pile-answer-state"><span class="pile-badge pile-badge-warn">Not approved</span> This text is not approved. The approved letter counts until you approve the new one.</p>`;
  } else if (data.source === "saved") {
    state = `<p class="pile-answer-state"><span class="pile-badge">Draft</span> This request already has a draft.</p>`;
  }

  const choose =
    done || letter.approved || letter.sent || !kinds.length
      ? ""
      : `${kindSelect("pile-answer-kind", kinds, String(data.kind || ""), working)}
        ${
          whyNot.length
            ? `<ul class="pile-answer-why-not">${whyNot
                .map(
                  (item: any) =>
                    `<li><strong>${escapeHtml(answerKindLabel(item.kind))}:</strong> ${escapeHtml(item.why_not)}</li>`,
                )
                .join("")}</ul>`
            : ""
        }`;

  const own = `<button type="button" class="pile-btn" data-pile-work-request="${escapeHtml(
    letter.id,
  )}">Write my own answer</button>`;
  if (!data.kind && !data.text) {
    return `${heading}${why}${state}${problem}${notice}${choose}
      ${done ? "" : `<p class="pile-help">You can write the answer yourself on the tab “Work on one request”.</p><div class="pile-answer-actions">${own}</div>`}
      ${keptText("pile-answer-kept", letter.kept, working, false)}`;
  }

  const textLabel =
    letter.approved || (done && letter.matches) ? "Approved letter" : letter.sent ? "Saved letter" : "Letter";
  const swap =
    locked || !data.kind || letter.other
      ? ""
      : data.source === "saved"
        ? button("standard", "Use the standard answer instead", { disabled: working })
        : letter.standard
          ? button("saved-draft", "Show the saved draft again", { disabled: working })
          : "";
  const contact = letter.contact
    ? button("copy-address", "Copy the address")
    : `<p class="pile-help">This request has no address to copy.</p>`;
  const copying = `${button("copy-letter", "Copy the letter")}${contact}`;

  const keepApproved = letter.other
    ? button("keep-approved", "Keep the approved letter", { quiet: true, disabled: working })
    : "";
  let actions = "";
  if (done) {
    actions = "";
  } else if (letter.sent) {
    actions = `<div class="pile-answer-actions">${copying}${button(
      "again",
      letter.sent === "question" ? "Write another question" : "Write another answer",
      { quiet: true, disabled: working },
    )}${keepApproved}</div>`;
  } else if (letter.unread) {
    actions = `<div class="pile-answer-actions">${button("read-new", "I read the new letter", {
      primary: true,
      disabled: working || !letter.shown,
    })}</div>`;
  } else if (letter.approved) {
    const before = beforeList(letter);
    actions = `<div class="pile-answer-actions">${copying}</div>
      ${whyText}
      ${messagesPart(letter)}
      ${before}
      <div class="pile-answer-actions">${button(
        "finish",
        letter.busy === "finish" ? "Closing..." : "Mark answered and close",
        {
          primary: true,
          disabled: working || !letter.shown || Boolean(before),
          extra: ` aria-describedby="${whyText ? "pile-answer-why " : ""}${before ? "pile-answer-before " : ""}pile-answer-help"`,
        },
      )}${data.next_step === "close" ? "" : button("change", "Change the letter", { quiet: true, disabled: working })}</div>`;
  } else if (letter.answered) {
    actions = `<p class="pile-note">This request is already answered or closed. No letter can be approved.</p>`;
  } else {
    const confirms =
      data.confirms_mark && !message
        ? `<p class="pile-note" id="pile-answer-confirms">This also confirms the mark: We do not keep this.</p>`
        : "";
    const tick = needsWholeTick(data);
    const describe = `${tick ? "pile-answer-whole-help " : ""}${confirms ? "pile-answer-confirms " : ""}pile-answer-help`;
    actions = `${message ? "" : beforeList(letter)}${tick ? wholeTick(letter, working) : ""}${confirms}<div class="pile-answer-actions">${
      data.kind
        ? button(
            "save",
            letter.busy === "save" ? "Saving..." : SAVE_LABEL[data.kind] || "Approve this answer",
            {
              primary: true,
              disabled: working || !letter.shown || Boolean(letter.problem) || (tick && !letter.whole),
              extra: ` aria-describedby="${describe}" aria-keyshortcuts="Control+Enter"`,
            },
          )
        : own
    }${swap}${keepApproved}</div>`;
  }
  const help = done || (letter.answered && !locked)
    ? ""
    : message
    ? "Townlight sends nothing. It puts this letter in the local list of notices. Send the letter yourself."
    : "Townlight sends nothing. Send the letter yourself, then mark the request answered.";
  return `${heading}${why}${state}${choose}
    ${letter.loading ? loadingLine("Getting the letter ready…") : ""}
    <label class="pile-answer-label" for="pile-answer-text">${textLabel}</label>
    <textarea id="pile-answer-text" class="pile-answer-text" rows="18"${locked || !data.kind ? " readonly" : ""}${
      working ? ' readonly aria-busy="true"' : ""
    } spellcheck="true"></textarea>
    ${data.kind === "copies" ? copyList(Array.isArray(data.copies) ? data.copies : []) : ""}
    ${problem}
    ${notice}
    ${actions}
    ${help ? `<p class="pile-help pile-answer-help" id="pile-answer-help">${help}</p>` : ""}
    ${keptText("pile-answer-kept", letter.kept, working, !locked && Boolean(data.kind))}`;
}

/** All that the requester of a website request wrote, so nothing counts as read that is not here. */
function messagesPart(letter: any): string {
  if (!letter.website) return "";
  if (!letter.messages) {
    return `<p class="pile-note">Townlight could not read the messages of the requester. It tries again before it closes the request.</p>`;
  }
  const isNew = (item: any) => letter.fresh.includes(item.id);
  const part = (items: any[], title: string, id = "") =>
    items.length
      ? `<h4${id ? ` id="${id}" tabindex="-1"` : ""}>${title}${items.length === 1 ? "" : "s"} of the requester</h4>${items
          .map(
            (item: any) =>
              `<p class="pile-help">${escapeHtml(formatMoment(new Date(item.at * 1000).toISOString()))}</p><div class="pile-fulltext">${escapeHtml(item.text)}</div>`,
          )
          .join("")}`
      : "";
  const fresh = letter.messages.filter(isNew);
  const older = letter.messages.filter((item: any) => !isNew(item));
  return `${part(older, fresh.length ? "Earlier message" : "Message")}${part(fresh, "New message", "pile-answer-messages")}`;
}

/** The bar above a letter while the clerk goes through a pile, one request at a time. */
export function renderRunBar(run: any): string {
  if (!run) return "";
  const count = run.total ? `${run.answered} of ${run.total} answered. ` : "";
  return `<div class="pile-run" role="group" aria-label="Go through this pile">
    <p><strong>One request at a time.</strong> ${escapeHtml(count)}Each letter needs its own approval.</p>
    <div class="pile-answer-actions">
      ${button("skip", run.moved ? "Next request" : "Skip", { disabled: run.busy })}
      ${button("stop", "Stop")}
    </div>
    ${renderNotice(run.notice)}
  </div>`;
}

const MEMBER_STATE: Record<string, { label: string; look: string }> = {
  to_approve: { label: "To approve", look: "" },
  question_saved: { label: "Question saved", look: "pile-badge-ok" },
  approved: { label: "Approved, not closed", look: "pile-badge-warn" },
  answered: { label: "Answered", look: "pile-badge-ok" },
  needs_look: { label: "Needs a look", look: "pile-badge-warn" },
};

export function renderPileAnswerBox(wording: any): string {
  const heading = `<h3 id="pile-wording-heading" tabindex="-1">One answer for this pile</h3>`;
  const data = wording.data;
  if (!data) {
    if (wording.error) {
      return `${heading}${renderNotice({
        kind: "error",
        message: wording.error.message,
        document: wording.error.document,
        ...(wording.error.kind === "permission"
          ? {}
          : { actionLabel: "Try again", actionAttr: 'data-answer-action="wording-reload"' }),
      })}`;
    }
    return `${heading}${loadingLine("Getting the answer for this pile ready…")}`;
  }
  const working = Boolean(wording.busy || wording.loading);
  const members = Array.isArray(data.members) ? data.members : [];
  const listed = Number(wording.listed) || members.length;
  const rows = members
    .map((member: any) => {
      const known = MEMBER_STATE[String(member?.state)] || { label: String(member?.state ?? ""), look: "" };
      const number = member?.number || member?.request_id;
      return `<li>
        <button type="button" class="pile-link" data-answer-member="${escapeHtml(member?.request_id)}"${off(
          working,
        )}>${escapeHtml(number)}</button>
        <span class="pile-answer-member-name">${escapeHtml(outside(member?.name || "No name"))}</span>
        <span class="pile-badge ${known.look}">${escapeHtml(known.label)}</span>
        ${member?.why ? `<span class="pile-sub">${escapeHtml(outside(member.why))}</span>` : ""}
      </li>`;
    })
    .join("");
  const offset = Number(wording.offset) || 0;
  const pager =
    listed > members.length || offset > 0
      ? `<nav class="pile-pager" aria-label="Pages of this pile">
          ${button("members-prev", "Previous", { disabled: working || offset === 0 })}
          <span class="pile-pager-text">${offset + 1}–${offset + members.length} of ${listed}</span>
          ${button("members-next", "Next", { disabled: working || offset + members.length >= listed })}
        </nav>`
      : "";
  const left = Boolean(data.next_request_id);
  return `${heading}
    <p class="pile-help">Write the text once. This saves only the words and approves nothing. Then you read and approve each letter, one request at a time.</p>
    ${kindSelect(
      "pile-wording-kind",
      ["not_kept", "question", "copies"].map((kind) => ({ kind })),
      wording.kind,
      working,
    )}
    <label class="pile-answer-label" for="pile-wording-text">Text with fields</label>
    <textarea id="pile-wording-text" class="pile-answer-text" rows="10" aria-describedby="pile-wording-fields"${
      working ? " readonly" : ""
    }></textarea>
    ${renderFields(wording.fields, "pile-wording-fields")}
    ${renderNotice(wording.notice)}
    <div class="pile-answer-actions">
      ${button("wording-save", wording.busy ? "Saving..." : "Use this text for this pile", { disabled: working })}
      ${button("run-start", "Start with the first", { primary: true, disabled: working || !left })}
    </div>
    <p class="pile-help">${
      data.answer
        ? "This pile has its own text."
        : "This pile has no text of its own yet. Without one, each letter uses the standard answer."
    }</p>
    ${keptText("pile-wording-kept", wording.kept, working)}
    <p class="pile-answer-count"><strong>${escapeHtml(countLine(data.counts, Number(wording.total) || 0))}</strong>${
      left ? "" : " No request in this pile waits for an approval."
    }</p>
    <ul class="pile-answer-members">${rows}</ul>
    ${pager}`;
}

export function countLine(counts: any, total: number): string {
  const answered = Number(counts?.answered) || 0;
  const look = Number(counts?.needs_look) || 0;
  return `${answered} of ${total} answered.${look ? ` ${look} need${look === 1 ? "s" : ""} a look.` : ""}`;
}

function renderFields(fields: any, id: string): string {
  const names = (Array.isArray(fields) ? fields : [])
    .map((field) => String(typeof field === "string" ? field : (field?.name ?? "")).replace(/[{}]/g, ""))
    .filter(Boolean);
  if (!names.length) return `<p class="pile-help" id="${id}">Townlight fills in the fields in braces.</p>`;
  return `<details class="pile-answer-fields" id="${id}"><summary>Fields that Townlight fills in</summary><ul>${names
    .map(
      (name) =>
        `<li><code>{${escapeHtml(name)}}</code>${FIELD_HELP[name] ? ` ${escapeHtml(FIELD_HELP[name])}` : ""}</li>`,
    )
    .join("")}</ul><p class="pile-help">A line with an empty field is left out.</p></details>`;
}

export function renderAnswerTexts(texts: any): string {
  const heading = `<h3 id="pile-texts-heading" tabindex="-1">Standard answers</h3>`;
  const intro = `<p class="pile-help">Townlight fills in these texts for each request. A person reads and approves each letter. Ask your town's lawyer which sentences your state needs.</p>`;
  if (!texts.items) {
    if (texts.error) {
      return `${heading}${intro}${renderNotice({
        kind: "error",
        message: texts.error.message,
        document: texts.error.document,
        ...(texts.error.kind === "permission"
          ? {}
          : { actionLabel: "Try again", actionAttr: 'data-answer-action="texts-reload"' }),
      })}`;
    }
    return `${heading}${intro}${loadingLine("Loading the standard answers…")}`;
  }
  return `${heading}${intro}${renderFields(texts.fields, "pile-texts-fields")}
    ${texts.items
      .map((item: any) => {
        const kind = escapeHtml(item.kind);
        const name = answerKindLabel(item.kind);
        const busy = Boolean(texts.busy);
        const named = (label: string) => ` data-kind="${kind}" aria-label="${escapeHtml(`${label}: ${name}`)}"`;
        return `<div class="pile-answer-standard">
          <label class="pile-answer-label" for="pile-text-${kind}">${escapeHtml(name)}</label>
          <textarea id="pile-text-${kind}" class="pile-answer-text" rows="8" data-answer-text-kind="${kind}" aria-describedby="pile-text-state-${kind} pile-texts-fields"${
            texts.busy === item.kind ? " readonly" : ""
          }></textarea>
          <p class="pile-help" id="pile-text-state-${kind}">${
            item.built_in ? "This is the built-in text." : "This is the text of your town."
          }${
            texts.drafts[item.kind] === undefined ? "" : " You changed it and did not save it yet."
          }</p>
          ${renderNotice(texts.notices[item.kind])}
          <div class="pile-answer-actions">
            ${button("text-save", texts.busy === item.kind ? "Saving..." : "Save", { disabled: busy, extra: named("Save") })}
            ${button("text-built-in", "Use the built-in text again", {
              quiet: true,
              disabled: busy,
              extra: named("Use the built-in text again"),
            })}
          </div>
          ${
            texts.kept[item.kind]
              ? `<div class="pile-answer-kept"><label class="pile-answer-label" for="pile-text-kept-${kind}">Your earlier text (not saved)</label>
                <textarea id="pile-text-kept-${kind}" class="pile-answer-text" rows="5" readonly data-answer-kept-kind="${kind}"></textarea>
                <div class="pile-answer-actions">${button("text-use-kept", "Use my earlier text", {
                  disabled: busy,
                  extra: named("Use my earlier text"),
                })}${button("text-drop-kept", "Remove my earlier text", {
                  quiet: true,
                  disabled: busy,
                  extra: named("Remove my earlier text"),
                })}</div></div>`
              : ""
          }
        </div>`;
      })
      .join("")}`;
}

/** Letters that nobody saved, by name, with a way back to each one. */
export function renderUnsaved(entries: any[], away: any): string {
  const list = entries.length
    ? `<div class="pile-notice is-warn pile-unsaved" role="group" aria-label="Letters that are not saved"><p>Not saved. Townlight keeps ${
        entries.length === 1 ? "this text" : "these texts"
      } until you go to Resident/Public, sign out, or close the app.</p><ul>${entries
        .map(
          (entry) =>
            `<li><span>${escapeHtml(outside(entry.label))}</span> ${button("unsaved-open", "Open it", {
              extra: ` data-key="${escapeHtml(entry.key)}" aria-label="${escapeHtml(`Open ${outside(entry.label)}`)}"`,
            })}${button("unsaved-drop", "Throw it away", {
              quiet: true,
              extra: ` data-key="${escapeHtml(entry.key)}" aria-label="${escapeHtml(`Throw away ${outside(entry.label)}`)}"`,
            })}</li>`,
        )
        .join("")}</ul></div>`
    : "";
  return `${renderNotice(away)}${list}`;
}
