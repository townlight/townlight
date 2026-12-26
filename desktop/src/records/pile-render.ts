/** Pure HTML builders for the request pile. Every value from a request is escaped. */

export function escapeHtml(value: unknown): string {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const DIRECTION_MARKS = /[\u202A-\u202E\u2066-\u2069]/g;
const RIGHT_TO_LEFT = /[\u0590-\u08FF\u200F\uFB1D-\uFDFF\uFE70-\uFEFC\u{10800}-\u{10FFF}\u{1E800}-\u{1EFFF}]/u;

/** Text from outside that stands in one line with other words. A mark in it that turns text
 *  around is left out, and a right-to-left name stays in its own place. So it can never change
 *  how the words next to it look. A text that has its own block does not need this. */
export function outside(value: unknown): string {
  const text = String(value ?? "").replace(DIRECTION_MARKS, "");
  return RIGHT_TO_LEFT.test(text) ? `\u2068${text}\u2069` : text;
}

export const FILTERS = [
  { value: "due", label: "Due first" },
  { value: "repeats", label: "Repeats" },
  { value: "too_vague", label: "Too vague" },
  { value: "not_kept", label: "We do not keep this" },
  { value: "answered", label: "Answered" },
];

const VIEW_LABELS: Record<string, string> = {
  due: "Due first",
  overdue: "Overdue",
  due_this_week: "Due this week",
  needs_look: "Needs a look",
  too_vague: "Too vague",
  not_kept: "We do not keep this",
  repeats: "Repeats",
  answered: "Answered",
  answered_you: "Answered you",
};
const SERVER_VIEWS = new Set(Object.keys(VIEW_LABELS));

export const NO_LAW_CHOICE = "__no_law__";

export function filterLabel(filter: string): string {
  return VIEW_LABELS[filter] || "Due first";
}

export function serverView(filter: string): string {
  return SERVER_VIEWS.has(filter) ? filter : "due";
}

export function firstVisitDone(settings: any): boolean {
  if (!settings) return false;
  if (settings.first_visit === true) return false;
  if (settings.first_visit === false) return true;
  if (settings.rule_id) return true;
  return Number(settings.version) > 1;
}

const WEEKDAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTH_NAMES = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

/** "2027-08-30" becomes "Mon, Aug 30, 2027". Other text is returned as-is. */
export function formatDate(value: unknown): string {
  const text = String(value ?? "").trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(text);
  if (!match) return text;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const date = new Date(Date.UTC(year, month - 1, day));
  if (
    !Number.isFinite(date.getTime()) ||
    date.getUTCFullYear() !== year ||
    date.getUTCMonth() !== month - 1 ||
    date.getUTCDate() !== day
  ) {
    return text;
  }
  return `${WEEKDAY_NAMES[date.getUTCDay()]}, ${MONTH_NAMES[month - 1]} ${day}, ${year}`;
}

export function safeHref(url: unknown): string {
  if (typeof url !== "string") return "";
  const trimmed = url.trim();
  return /^https?:\/\//i.test(trimmed) ? trimmed : "";
}

const ICON_LATE = `<svg class="pile-icon" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M8 1.5 15 14H1L8 1.5Z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><path d="M8 5.5v4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><circle cx="8" cy="11.8" r="0.9" fill="currentColor"/></svg>`;
const ICON_SOON = `<svg class="pile-icon" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><circle cx="8" cy="8" r="6.3" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M8 4.5V8l2.4 1.6" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const ICON_WARN_SMALL = `<svg class="pile-icon pile-icon-small" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M8 1.5 15 14H1L8 1.5Z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><path d="M8 5.5v4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>`;

export function formatReceived(value: unknown): string {
  const text = String(value ?? "").trim();
  if (!text) return "Not given";
  const match = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(text);
  if (!match) return text;
  const datePart = `${match[1]}-${match[2]}-${match[3]}`;
  const dateText = formatDate(datePart);
  if (match[4] === undefined) return dateText;
  const hour = Number(match[4]);
  const minute = Number(match[5]);
  if (!Number.isInteger(hour) || !Number.isInteger(minute) || hour > 23 || minute > 59) return text;
  const hour12 = hour % 12 === 0 ? 12 : hour % 12;
  const suffix = hour < 12 ? "AM" : "PM";
  return `${dateText} ${hour12}:${match[5]} ${suffix}`;
}

/** Marks hold an object of evidence; show its words, never "[object Object]". */
export function formatEvidence(evidence: unknown): string {
  if (evidence === null || evidence === undefined) return "";
  if (typeof evidence === "string") return evidence;
  if (typeof evidence === "number" || typeof evidence === "boolean") return String(evidence);
  if (Array.isArray(evidence)) {
    return evidence.map((item) => formatEvidence(item)).filter(Boolean).join(", ");
  }
  if (typeof evidence === "object") {
    const record = evidence as Record<string, unknown>;
    const parts: string[] = [];
    if (Array.isArray(record.attachment_names)) {
      const names = record.attachment_names.map(String).filter(Boolean);
      if (names.length) parts.push(`Files: ${names.join(", ")}`);
    }
    if (Array.isArray(record.words)) {
      const words = record.words.map(String).filter(Boolean);
      if (words.length) parts.push(`Words: ${words.join(", ")}`);
    }
    for (const [key, value] of Object.entries(record)) {
      if (key === "attachment_names" || key === "words") continue;
      const text = formatEvidence(value);
      if (text) parts.push(text);
    }
    return parts.join(". ");
  }
  return String(evidence);
}

export function formatDays(value: unknown): string {
  const text = String(value ?? "").trim();
  if (!text) return "";
  return /^\d+$/.test(text) ? `${text} days` : text;
}

export function dueInfo(item: any, today?: string): { state: string; text: string } {
  const dueState = String(item?.due_state || "");
  if (dueState === "closed") return { state: "closed", text: "Closed" };
  if (!item?.due_on || dueState === "none") return { state: "none", text: "No due date yet" };
  let days: number | null =
    typeof item?.days_left === "number" && Number.isFinite(item.days_left) ? item.days_left : null;
  if (days === null && today && typeof item.due_on === "string") {
    const due = Date.parse(`${item.due_on}T00:00:00Z`);
    const base = Date.parse(`${today}T00:00:00Z`);
    if (Number.isFinite(due) && Number.isFinite(base)) {
      days = Math.round((due - base) / 86400000);
    }
  }
  if (dueState === "overdue" || (days !== null && days < 0)) {
    const late = days === null ? null : Math.abs(days);
    const text = late === null || late === 0 ? "Overdue" : `${late} day${late === 1 ? "" : "s"} late`;
    return { state: "overdue", text };
  }
  if (days === 0) return { state: "soon", text: "Due today" };
  if (days !== null && days > 0) {
    return {
      state: dueState === "soon" || days <= 2 ? "soon" : "later",
      text: `${days} day${days === 1 ? "" : "s"} left`,
    };
  }
  return { state: dueState || "later", text: `Due ${formatDate(item.due_on)}` };
}

export function markLabel(kind: unknown): string {
  const key = String(kind ?? "")
    .trim()
    .toLowerCase()
    .replace(/[\s-]+/g, "_");
  if (key === "too_vague" || key === "vague") return "Too vague";
  if (key === "not_kept" || key === "not_kept_here") return "We do not keep this";
  if (key === "needs_reading" || key === "must_read" || key === "person_must_read")
    return "A person must read this";
  if (!key) return "Mark";
  return key.charAt(0).toUpperCase() + key.slice(1).replace(/_/g, " ");
}

export function relationKind(relation: unknown): "same_subject" | "same_request" {
  const text = String(relation ?? "")
    .toLowerCase()
    .replace(/[\s-]+/g, "_");
  return text.includes("subject") ? "same_subject" : "same_request";
}

export function relationLabel(relation: unknown): string {
  return relationKind(relation) === "same_subject" ? "Same subject" : "Same request";
}

export function relationHelp(relation: unknown): string {
  return relationKind(relation) === "same_subject"
    ? "The same thing, but a different ask or period."
    : "The same records, the same thing, the same period. One search answers all of them.";
}

/** The exact name of a document that the service says the clerk must type.
 *  The service does not clean it, so it is shown as plain text on its own line,
 *  never through the filter for error sentences. */
export function renderDocumentLine(documentName: unknown): string {
  if (typeof documentName !== "string" || documentName === "") return "";
  return `<p class="pile-notice-document" data-pile-document>${escapeHtml(documentName)}</p>`;
}

export function renderNotice(notice: any): string {
  if (!notice || !notice.message) return "";
  const kind = ["error", "conflict", "success", "info", "warn"].includes(notice.kind)
    ? notice.kind
    : "info";
  const role = kind === "success" || kind === "info" ? "status" : "alert";
  const action =
    notice.actionAttr && notice.actionLabel
      ? `<button type="button" class="pile-btn pile-btn-small" ${notice.actionAttr}>${escapeHtml(notice.actionLabel)}</button>`
      : "";
  return `<div class="pile-notice is-${kind}" role="${role}" tabindex="-1"><p>${escapeHtml(String(notice.message).replace(DIRECTION_MARKS, ""))}</p>${renderDocumentLine(notice.document)}${action}</div>`;
}

export function renderShell(): string {
  return `<section class="pile" data-pile-view aria-labelledby="pile-title">
  <header class="pile-head">
    <div class="pile-head-copy">
      <p class="eyebrow">Townlight Records</p>
      <h1 class="pile-title" id="pile-title">Request pile</h1>
      <p class="pile-lead">See what is due first, what repeats, and what needs a person to look. Townlight suggests. You decide.</p>
    </div>
    <div class="pile-head-actions">
      <button type="button" class="pile-btn pile-btn-primary" data-pile-action="add-requests">Add requests</button>
      <button type="button" class="pile-btn" data-pile-action="toggle-settings" aria-expanded="false" aria-controls="pile-settings">Settings</button>
    </div>
  </header>
  <div data-pile-banner></div>
  <div data-pile-unsaved="list"></div>
  <div data-pile-live class="sr-only" role="status" aria-live="polite"></div>
  <div data-pile-setup></div>
  <div class="pile-work" data-pile-work hidden>
    <section class="pile-stats" data-pile-stats aria-label="Request counts"></section>
    <section class="pile-filters" aria-label="Filter requests">
      <div class="pile-filter-row" data-pile-filters role="group" aria-label="Request filters"></div>
      <p class="pile-help pile-repeats-help">Townlight finds many repeats, but not all. Use search to look for more.</p>
      <form class="pile-search" data-pile-search-form role="search">
        <label class="sr-only" for="pile-search-input">Search requests</label>
        <input class="pile-search-input" id="pile-search-input" type="search" data-pile-search placeholder="Search requester, number, or text" autocomplete="off" />
        <button type="submit" class="pile-btn">Search</button>
        <button type="button" class="pile-btn pile-btn-quiet" data-pile-action="clear-search" hidden>Clear search</button>
      </form>
    </section>
    <div data-pile-website-line></div>
    <section data-pile-list></section>
  </div>
  <section class="pile-inline" id="pile-add" data-pile-add hidden></section>
  <section class="pile-inline" id="pile-settings" data-pile-settings hidden></section>
  <div data-pile-panel-host></div>
</section>`;
}

export function renderFilters(activeFilter: string): string {
  return FILTERS.map(
    (item) =>
      `<button type="button" class="pile-filter${
        activeFilter === item.value ? " is-active" : ""
      }" data-pile-filter="${item.value}" aria-pressed="${activeFilter === item.value}">${escapeHtml(
        item.label,
      )}</button>`,
  ).join("");
}

export function renderStats(counts: any, activeFilter: string, status: any = {}): string {
  const c = counts && typeof counts === "object" ? counts : null;
  const hasCounts = Boolean(c && Object.keys(c).length > 0);
  const loading = Boolean(status.loading);
  const failed = Boolean(status.error);
  const definitions = [
    { value: "due", label: "Open", hint: "all open requests" },
    { value: "overdue", label: "Overdue", hint: "past the due date" },
    { value: "due_this_week", label: "Due this week", hint: "today to Sunday" },
    { value: "needs_look", label: "Needs a look", hint: "needs a check" },
  ];
  const values: Record<string, string> = hasCounts
    ? {
        due: String(Number(c.open) || 0),
        overdue: String(Number(c.overdue) || 0),
        due_this_week: String(Number(c.due_this_week) || 0),
        needs_look: String(Number(c.needs_look) || 0),
      }
    : { due: "...", overdue: "...", due_this_week: "...", needs_look: "..." };
  const note = loading
    ? `<p class="pile-stats-note">Updating counts…</p>`
    : failed
      ? hasCounts
        ? `<p class="pile-stats-note">Counts could not be updated. Showing the last known numbers.</p>`
        : `<p class="pile-stats-note">Counts could not be loaded.</p>`
      : "";
  return `${definitions
    .map((item) => {
      const shown = values[item.value];
      const spoken = shown === "..." ? "loading" : shown;
      return `<button type="button" class="pile-stat${
        activeFilter === item.value ? " is-active" : ""
      }" data-pile-stat="${item.value}" aria-label="${escapeHtml(item.label)}, ${escapeHtml(
        spoken,
      )}" aria-pressed="${activeFilter === item.value}">
        <span class="pile-stat-label">${escapeHtml(item.label)}</span>
        <span class="pile-stat-value">${shown}</span>
        <span class="pile-stat-hint">${escapeHtml(item.hint)}</span>
      </button>`;
    })
    .join("")}${note}`;
}

function renderDue(item: any, today?: string): string {
  const info = dueInfo(item, today);
  const icon = info.state === "overdue" ? ICON_LATE : info.state === "soon" ? ICON_SOON : "";
  const cls =
    info.state === "overdue" ? "pile-due is-late" : info.state === "soon" ? "pile-due is-soon" : "pile-due";
  const date = item?.due_on ? `<span class="pile-sub">Due ${escapeHtml(formatDate(item.due_on))}</span>` : "";
  return `<span class="${cls}">${icon}<span class="pile-due-word">${escapeHtml(
    info.text,
  )}</span></span>${date}`;
}

function renderPileCell(item: any): string {
  const piles = (Array.isArray(item?.piles) ? item.piles : []).filter(
    (pile: any) => pile && pile.state !== "dismissed",
  );
  if (piles.length === 0) {
    return `<span class="pile-muted" aria-label="Not in a pile">—</span>`;
  }
  const first = piles[0];
  const size = Number(first.size) || 1;
  const extra = piles.length > 1 ? `<span class="pile-sub">+${piles.length - 1} more</span>` : "";
  return `<button type="button" class="pile-link pile-pile-jump" data-pile-open-pile="${escapeHtml(
    first.id,
  )}">Pile of ${escapeHtml(size)}</button><span class="pile-sub">${escapeHtml(
    first.label || relationLabel(first.relation),
  )}</span>${extra}`;
}

function renderMarksCell(item: any): string {
  const marks = (Array.isArray(item?.marks) ? item.marks : []).filter(
    (mark: any) => mark && mark.state !== "dismissed",
  );
  if (marks.length === 0) {
    return `<span class="pile-muted" aria-label="No marks">—</span>`;
  }
  return `<span class="pile-mark-list">${marks
    .map(
      (mark: any) =>
        `<span class="pile-badge pile-badge-mark" title="Townlight suggests">${escapeHtml(
          markLabel(mark.kind),
        )}${mark.state === "confirmed" ? " (confirmed)" : ""}</span>`,
    )
    .join("")}</span>`;
}

export function renderList(opts: any): string {
  const { loading, error, permission, items, total, offset, limit, filter, search, today, selectedId } =
    opts;
  const rows = Array.isArray(items) ? items : [];
  if (loading && rows.length === 0) {
    return `<div class="pile-state" role="status" aria-busy="true"><span class="pile-spinner" aria-hidden="true"></span><h2>Loading requests…</h2><p>Getting the request pile ready.</p></div>`;
  }
  if (error && (permission || error.kind === "permission")) {
    return `<div class="pile-state pile-state-error"><h2>You do not have permission</h2><p>${escapeHtml(
      error.message ||
        "You do not have permission to use the request pile. Ask a Townlight administrator for Records staff access.",
    )}</p></div>`;
  }
  if (error && rows.length === 0) {
    return `<div class="pile-state pile-state-error" role="alert"><h2>Requests could not be loaded</h2><p>${escapeHtml(
      error.message || "The request pile did not answer.",
    )}</p>${renderDocumentLine(error.document)}<button type="button" class="pile-btn" data-pile-retry="list">Try again</button></div>`;
  }
  const totalCount = Math.max(0, Number(total) || 0);
  const query = String(search || "").trim();
  if (rows.length === 0) {
    const allOpenEmpty = filter === "due" && !query;
    const title = query
      ? "No requests match your search"
      : filter !== "due"
        ? "No requests in this view"
        : "No requests yet";
    const body = allOpenEmpty
      ? "Add requests from email files or a list to start the pile."
      : query
        ? "Try another name, number, or word, or clear the search."
        : "Choose Due first to see all open requests, or add requests.";
    return `<div class="pile-card"><div class="pile-empty"><div class="pile-empty-icon" aria-hidden="true">▤</div><h2>${escapeHtml(
      title,
    )}</h2><p>${escapeHtml(body)}</p></div></div>`;
  }
  const activeLabel = filterLabel(filter);
  const pageSize = Number(limit) || 50;
  const start = totalCount === 0 ? 0 : offset + 1;
  const end = offset + rows.length;
  const pages = Math.max(1, Math.ceil(totalCount / pageSize));
  const pageNumber = Math.floor(offset / pageSize) + 1;
  const subtitle = query
    ? `Search: “${escapeHtml(query)}” · Showing ${start}–${end} of ${totalCount}`
    : `Showing ${start}–${end} of ${totalCount} · Page ${pageNumber} of ${pages}`;
  const softError =
    error && rows.length > 0
      ? `<div class="pile-notice is-warn" role="alert"><p>${escapeHtml(
          error.message || "The request pile did not answer.",
        )} Showing the last loaded requests.</p>${renderDocumentLine(error.document)}<button type="button" class="pile-btn pile-btn-small" data-pile-retry="list">Try again</button></div>`
      : "";
  const bodyRows = rows
    .map((item: any) => {
      const id = String(item?.id ?? "");
      const selected = selectedId && id === selectedId;
      return `<tr data-pile-row="${escapeHtml(id)}" class="${selected ? "is-selected" : ""}">
        <td>${renderDue(item, today)}</td>
        <td><button type="button" class="pile-link" data-pile-open-request="${escapeHtml(
          id,
        )}">${escapeHtml(item?.tracking_number || id)}</button>${
          item?.due_reviewed ? `<span class="pile-sub">Date checked</span>` : ""
        }</td>
        <td>${escapeHtml(outside(item?.requester || "No name"))}${
          item?.received_guessed
            ? `<span class="pile-sub pile-warn-text">${ICON_WARN_SMALL} Received date guessed</span>`
            : ""
        }</td>
        <td class="pile-text-cell">${escapeHtml(outside(item?.text_start || "No text"))}</td>
        <td>${renderPileCell(item)}</td>
        <td>${renderMarksCell(item)}</td>
      </tr>`;
    })
    .join("");
  return `<div class="pile-card"${loading ? ' aria-busy="true"' : ""}>
    <div class="pile-card-head">
      <div>
        <h2 class="pile-card-title">${escapeHtml(activeLabel)}</h2>
        <p class="pile-card-sub">${subtitle}</p>
      </div>
      <p class="pile-suggest-note">Townlight suggests marks and piles. A person decides each one.</p>
    </div>
    ${softError}
    <div class="pile-table-wrap" role="region" aria-label="Request list" tabindex="0">
      <table class="pile-table">
        <caption class="sr-only">Requests, ${escapeHtml(activeLabel)}</caption>
        <thead>
          <tr>
            <th scope="col">Due</th>
            <th scope="col">Number</th>
            <th scope="col">Requester</th>
            <th scope="col">Request</th>
            <th scope="col">Pile</th>
            <th scope="col">Marks</th>
          </tr>
        </thead>
        <tbody>${bodyRows}</tbody>
      </table>
    </div>
    <nav class="pile-pager" aria-label="Request pages">
      <button type="button" class="pile-btn pile-btn-small" data-pile-page="prev" ${
        offset === 0 ? "disabled" : ""
      }>Previous</button>
      <span class="pile-pager-text">Page ${pageNumber} of ${pages}</span>
      <button type="button" class="pile-btn pile-btn-small" data-pile-page="next" ${
        offset + pageSize >= totalCount ? "disabled" : ""
      }>Next</button>
    </nav>
  </div>`;
}

function ruleLink(rule: any): string {
  const url = safeHref(rule?.law_url);
  const label = String(rule?.law || "Law text");
  return url
    ? `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>`
    : escapeHtml(label);
}

export function renderRuleDetails(rule: any): string {
  if (!rule) return `<p class="pile-help">No law is chosen. Due dates are set by hand.</p>`;
  const notes = Array.isArray(rule.notes) ? rule.notes : [];
  return `<div class="pile-rule-details">
    <p><strong>${escapeHtml(rule.title || rule.id || "Records law")}</strong>${rule.state ? ` · ${escapeHtml(rule.state)}` : ""}</p>
    <p>${escapeHtml(formatDays(rule.days))}${rule.checked_on ? ` · Checked ${escapeHtml(formatDate(rule.checked_on))}` : ""}</p>
    <p>Law: ${ruleLink(rule)}</p>
    ${notes.length ? `<ul>${notes.map((note: any) => `<li>${escapeHtml(outside(note))}</li>`).join("")}</ul>` : ""}
  </div>`;
}

export function renderSetup(opts: any): string {
  const { settings, loading, error, lawChoice } = opts;
  if (loading) {
    return `<div class="pile-state" role="status" aria-busy="true"><span class="pile-spinner" aria-hidden="true"></span><h2>Loading…</h2><p>Getting the law settings ready.</p></div>`;
  }
  if (error) {
    if (error.kind === "permission") {
      return `<div class="pile-state pile-state-error"><h2>You do not have permission</h2><p>${escapeHtml(
        error.message,
      )}</p></div>`;
    }
    return `<section class="pile-setup" aria-labelledby="pile-setup-title">
      <p class="eyebrow">First step</p>
      <h2 id="pile-setup-title">Choose your state's law</h2>
      <div class="pile-notice is-error" role="alert"><p>${escapeHtml(
        error.message || "The settings could not be loaded.",
      )}</p>${renderDocumentLine(error.document)}<button type="button" class="pile-btn pile-btn-small" data-pile-retry="settings">Try again</button></div>
    </section>`;
  }
  const rules = Array.isArray(settings?.rules) ? settings.rules : [];
  if (rules.length === 0) {
    return `<section class="pile-setup" aria-labelledby="pile-setup-title">
      <p class="eyebrow">First step</p>
      <h2 id="pile-setup-title">Choose your state's law</h2>
      <p class="pile-lead">No laws are available yet. Ask a Townlight administrator to check that the Records service is running.</p>
      <button type="button" class="pile-btn" data-pile-retry="settings">Try again</button>
    </section>`;
  }
  const cards = rules
    .map((rule: any) => {
      const id = String(rule.id ?? "");
      const checked = lawChoice === id ? " checked" : "";
      const notes = Array.isArray(rule.notes) ? rule.notes : [];
      return `<div class="pile-rule-card${lawChoice === id ? " is-checked" : ""}">
        <label class="pile-rule-pick">
          <input type="radio" name="rule_id" value="${escapeHtml(id)}"${checked} />
          <span class="pile-rule-copy">
            <strong class="pile-rule-title">${escapeHtml(rule.title || id || "Records law")}</strong>
            <span class="pile-rule-meta">${escapeHtml(rule.state || "")}${
              rule.state ? " · " : ""
            }${escapeHtml(rule.days || "")}</span>
          </span>
        </label>
        <p class="pile-rule-law">Law: ${ruleLink(rule)}</p>
        ${notes.length ? `<ul class="pile-rule-notes">${notes.map((note: any) => `<li>${escapeHtml(outside(note))}</li>`).join("")}</ul>` : ""}
      </div>`;
    })
    .join("");
  const noLawChecked = lawChoice === NO_LAW_CHOICE;
  const noLawCard = `<div class="pile-rule-card${noLawChecked ? " is-checked" : ""}">
        <label class="pile-rule-pick">
          <input type="radio" name="rule_id" value="${NO_LAW_CHOICE}"${noLawChecked ? " checked" : ""} />
          <span class="pile-rule-copy">
            <strong class="pile-rule-title">My state is not in this list</strong>
            <span class="pile-rule-meta">Go on with no law. You set each due date by hand.</span>
          </span>
        </label>
        <p class="pile-rule-law">Townlight will not count due dates. Each request says "No due date yet" until you set a date.</p>
      </div>`;
  return `<section class="pile-setup" aria-labelledby="pile-setup-title">
    <p class="eyebrow">First step</p>
    <h2 id="pile-setup-title">Choose your state's law</h2>
    <p class="pile-lead">Pick the records law this town follows. Townlight uses it to count due dates and to show the law with each count.</p>
    ${renderNotice(opts.notice)}
    <form data-pile-law-form novalidate>
      <fieldset class="pile-rule-list">
        <legend class="sr-only">State records law</legend>
        ${cards}
        ${noLawCard}
      </fieldset>
      <button type="submit" class="pile-btn pile-btn-primary"${
        opts.busy ? " disabled" : ""
      }>${opts.busy ? "Saving..." : "Save choice"}</button>
    </form>
  </section>`;
}

export function renderOriginal(original: any): string {
  if (!original) return "";
  if (original.loading) {
    return `<p class="pile-note" role="status">Opening the original…</p>`;
  }
  if (original.error) {
    return `<div class="pile-notice is-error" role="alert"><span>${escapeHtml(original.error)}</span>${renderDocumentLine(
      original.document,
    )}</div>`;
  }
  if (!original.url) return "";
  const name = escapeHtml(outside(original.fileName || "Original file"));
  const saveButton = `<button type="button" class="pile-btn pile-btn-small" data-pile-action="save-original">Save the original file</button>`;
  if (original.kind === "image") {
    return `<figure class="pile-original-figure">
      <img class="pile-original-img" src="${escapeHtml(original.url)}" alt="Original scan: ${name}" />
      <figcaption>${name} — shown as a picture. Nothing in the file can run.</figcaption>
    </figure>
    ${saveButton}`;
  }
  return `<div class="pile-original-file">
    <p><strong>${name}</strong> is not a picture. Save it and open it in a safe viewer.</p>
    <p class="pile-help">Nothing in the file runs in Townlight.</p>
    ${saveButton}
  </div>`;
}

/** The first lines of a long request text, or "" when the text is short enough to show whole. */
export function firstLines(text: string): string {
  const lines = text.split(/\r\n?|\n/);
  if (lines.length <= 12 && text.length <= 900) return "";
  const cut = Array.from(lines.slice(0, 8).join("\n")).slice(0, 600).join("").trimEnd();
  return `${cut}\n…`;
}

/** "Yes" on this mark would only say that the file still must be read. So it has one button. */
/** Not answered and not closed yet. */
export const isOpenRequest = (detail: any): boolean =>
  !["fulfilled", "closed"].includes(String(detail?.status || "").toLowerCase());

export const isReadingMark = (mark: any): boolean => markLabel(mark?.kind) === "A person must read this";

function renderRequestDetailBody(opts: any): string {
  const { detail, settings, dueDraft, notice, today } = opts;
  const dueSaving = Boolean(opts.dueSaving);
  const markBusy = String(opts.markBusy || "");
  const receivedSaving = Boolean(opts.receivedSaving);
  const anyBusy = dueSaving || receivedSaving || Boolean(markBusy);
  const marks = (Array.isArray(detail.marks) ? detail.marks : []).filter(
    (mark: any) => mark && (mark.state !== "dismissed" || isReadingMark(mark)),
  );
  const piles = (Array.isArray(detail.piles) ? detail.piles : []).filter(
    (pile: any) => pile && pile.state !== "dismissed",
  );
  const skipped = Array.isArray(detail.skipped_days) ? detail.skipped_days : [];
  const rules = Array.isArray(settings?.rules) ? settings.rules : [];
  const rule = rules.find((item: any) => item?.id === settings?.rule_id) || null;
  const hasLaw = Boolean(settings?.rule_id);
  const source = detail.source || {};
  const sourceKind = String(source.kind || "").trim().toLowerCase();
  const sourceLabel =
    sourceKind === "files" || sourceKind === "file" || sourceKind === "upload"
      ? "File"
      : sourceKind === "mailbox"
        ? "Mailbox"
        : sourceKind
          ? sourceKind.charAt(0).toUpperCase() + sourceKind.slice(1)
          : "Source";
  const sentOnWebsite = sourceKind === "website" && detail.website
    ? `Sent on the town website, ${formatReceived(detail.website.sent_at)}.`
    : "";
  const attachments = Array.isArray(source.attachment_names) ? source.attachment_names : [];
  const info = dueInfo(detail, today);
  const dueText = detail.due_on ? `${info.text} · ${formatDate(detail.due_on)}` : info.text;

  const markCards = marks.length
    ? marks
        .map((mark: any) => {
          const confirmed = mark.state === "confirmed";
          const evidenceText = formatEvidence(mark.evidence);
          const evidence = evidenceText
            ? `<p class="pile-evidence"><strong>Evidence:</strong> ${escapeHtml(outside(evidenceText))}</p>`
            : "";
          const busy = anyBusy;
          const yesLabel = markBusy === `${mark.id}:confirm` ? "Saving..." : "Yes";
          const noLabel = markBusy === `${mark.id}:dismiss` ? "Saving..." : "No, it is fine";
          const reading = isReadingMark(mark);
          const wasRead = reading && mark.state === "dismissed";
          // "You" only for the press of a moment ago. Another clerk can have decided the rest.
          const mine = Boolean(opts.decidedHere?.has(mark.id));
          const actions = wasRead
            ? mine
              ? `<p class="pile-note">You read the file.</p>`
              : ""
            : reading
            ? `<div class="pile-mark-actions">
                <button type="button" class="pile-btn pile-btn-small" data-pile-action="mark-no" data-pile-mark-id="${escapeHtml(mark.id)}"${busy ? " disabled" : ""}>${
                  markBusy === `${mark.id}:dismiss` ? "Saving..." : "I read the file"
                }</button>
              </div>`
            : confirmed
            ? mine
              ? `<p class="pile-note">You confirmed this mark.</p>`
              : ""
            : `<div class="pile-mark-actions">
                <button type="button" class="pile-btn pile-btn-small" data-pile-action="mark-yes" data-pile-mark-id="${escapeHtml(mark.id)}"${busy ? " disabled" : ""}>${escapeHtml(yesLabel)}</button>
                <button type="button" class="pile-btn pile-btn-small" data-pile-action="mark-no" data-pile-mark-id="${escapeHtml(mark.id)}"${busy ? " disabled" : ""}>${escapeHtml(noLabel)}</button>
              </div>`;
          return `<article class="pile-mark" data-pile-mark="${escapeHtml(mark.id)}">
            <div class="pile-mark-head">
              <h4>${escapeHtml(markLabel(mark.kind))}</h4>
              <span class="pile-badge pile-badge-suggest">${
                wasRead
                  ? mine
                    ? "You read the file"
                    : "The file was read"
                  : confirmed
                    ? mine
                      ? "You confirmed this"
                      : "Confirmed"
                    : "Townlight suggests"
              }</span>
            </div>
            <p class="pile-reason">${escapeHtml(outside(mark.reason || "No reason was given."))}</p>
            ${evidence}
            ${actions}
          </article>`;
        })
        .join("")
    : `<p class="pile-empty-note">No marks on this request.</p>`;

  const pileLinks = piles.length
    ? piles
        .map((pile: any) => {
          const size = Number(pile.size) || 0;
          return `<button type="button" class="pile-pile-link" data-pile-open-pile="${escapeHtml(pile.id)}">
            <strong>${escapeHtml(outside(pile.label || relationLabel(pile.relation)))}</strong>
            <span>${escapeHtml(relationLabel(pile.relation))} · ${escapeHtml(size)} request${
              size === 1 ? "" : "s"
            }${pile.state === "confirmed" ? " · kept together" : ""}</span>
          </button>`;
        })
        .join("")
    : `<p class="pile-empty-note">This request is not in a pile.</p>`;

  const fullText = String(detail.full_text || "No text was found in this request.");
  const receivedOpen = Boolean(detail.received_guessed || detail.received_unreadable);
  const requestOpen = isOpenRequest(detail);
  const receivedBox =
    requestOpen || receivedOpen || detail.received_checked
      ? `<section class="pile-section" aria-labelledby="pile-received-heading">
      <h3 id="pile-received-heading" tabindex="-1">Received date</h3>
      <p class="pile-due-summary"><strong>${escapeHtml(formatReceived(detail.received_at))}</strong>${
        receivedOpen
          ? `<span class="pile-badge pile-badge-warn">${
              detail.received_unreadable ? "Received date could not be read" : "Received date guessed"
            }</span>`
          : detail.received_checked
            ? `<span class="pile-badge pile-badge-ok">Checked by ${escapeHtml(
                detail.received_checked_by || "a person",
              )}</span>`
            : ""
      }</p>
      ${
        receivedOpen && requestOpen
          ? `<p class="pile-explanation">A letter with this date can be approved only after a person checked the date.</p>`
          : ""
      }
      ${
        requestOpen
          ? `<div class="pile-due-actions">
        ${
          receivedOpen
            ? `<button type="button" class="pile-btn" data-pile-action="received-right" aria-label="The date is right: received date"${
                anyBusy ? " disabled" : ""
              }>${receivedSaving ? "Saving..." : "The date is right"}</button>`
            : ""
        }
        <form class="pile-due-form" data-pile-received-form novalidate>
          <label for="pile-received-date-input">Another date</label>
          <input id="pile-received-date-input" type="date" data-pile-received-input aria-label="Another date: received date" value="${escapeHtml(
            opts.receivedDraft || "",
          )}"${anyBusy ? " disabled" : ""} />
          <button type="submit" class="pile-btn" aria-label="Use another date: received date"${anyBusy ? " disabled" : ""}>${
            receivedSaving ? "Saving..." : "Use another date"
          }</button>
        </form>
      </div>`
          : ""
      }
    </section>`
      : "";
  const answerBox = `<section class="pile-section pile-reuse" data-pile-reuse aria-labelledby="pile-reuse-heading"></section>
    <section class="pile-section pile-answer" data-pile-answer aria-labelledby="pile-answer-heading"></section>${
      detail.website
        ? `
    <section class="pile-section pile-reuse" data-pile-website aria-labelledby="pile-site-page-heading"></section>`
        : ""
    }`;

  return `<div data-pile-panel-notice>${renderNotice(notice)}</div>
    ${opts.inRun ? `<div data-pile-run></div>` : ""}
    <dl class="pile-meta">
      <div><dt>Number</dt><dd>${escapeHtml(detail.tracking_number || detail.id || "—")}</dd></div>
      <div><dt>Requester</dt><dd>${escapeHtml(outside(detail.requester || "No name"))}</dd></div>
      <div><dt>Received</dt><dd>${escapeHtml(formatReceived(detail.received_at))}</dd></div>
      <div><dt>Contact</dt><dd>${escapeHtml(outside(detail.contact || "Not given"))}</dd></div>
      <div><dt>Status</dt><dd>${escapeHtml(detail.status || "Open")}</dd></div>
    </dl>
    ${receivedBox}
    <section class="pile-section" aria-labelledby="pile-text-heading">
      <h3 id="pile-text-heading">Request text</h3>
      <p class="pile-help">Text from the requester is shown as plain words. Townlight never follows links or runs it.</p>
      <div class="pile-fulltext" id="pile-fulltext">${escapeHtml(
        opts.textOpen ? fullText : firstLines(fullText) || fullText,
      )}</div>
      ${
        firstLines(fullText)
          ? `${opts.textOpen ? "" : `<p class="pile-note">This is only the first part of the request.</p>`}
      <button type="button" class="pile-btn pile-btn-small" data-pile-action="toggle-text" aria-controls="pile-fulltext" aria-expanded="${Boolean(
              opts.textOpen,
            )}">Show ${opts.textOpen ? "less" : "all"} of the request</button>`
          : ""
      }
    </section>
    ${opts.inRun ? answerBox : ""}
    <section class="pile-section" aria-labelledby="pile-due-heading">
      <h3 id="pile-due-heading">Due date</h3>
      <p class="pile-due-summary"><strong>${escapeHtml(dueText)}</strong>${
        detail.due_reviewed
          ? `<span class="pile-badge pile-badge-ok">Checked by a person</span>`
          : `<span class="pile-badge">Counted by Townlight</span>`
      }</p>
      ${
        rule
          ? `<p class="pile-law">Counted under ${ruleLink(rule)}${rule.days ? ` · ${escapeHtml(formatDays(rule.days))}` : ""}</p>`
          : ""
      }
      ${
        detail.due_explanation
          ? `<p class="pile-explanation">${escapeHtml(detail.due_explanation)}</p>`
          : `<p class="pile-explanation">Townlight counted this date from the received date, the law, and closed days.</p>`
      }
      ${hasLaw || !requestOpen ? "" : `<p class="pile-note">No law is chosen. Set the due date by hand.</p>`}
      ${
        skipped.length
          ? `<div class="pile-skipped"><h4>Days skipped</h4><ul>${skipped
              .map(
                (day: any) =>
                  `<li><strong>${escapeHtml(formatDate(day?.date || ""))}</strong> ${escapeHtml(day?.why || "")}</li>`,
              )
              .join("")}</ul></div>`
          : ""
      }
      ${
        detail.outside_limit_on
          ? `<p class="pile-note">Outside limit on ${escapeHtml(formatDate(detail.outside_limit_on))}.</p>`
          : ""
      }
      ${
        requestOpen
          ? `<div class="pile-due-actions">
        ${
          hasLaw && detail.due_on
            ? `<button type="button" class="pile-btn" data-pile-action="due-right"${
                anyBusy ? " disabled" : ""
              }>${dueSaving ? "Saving..." : "The date is right"}</button>`
            : ""
        }
        <form class="pile-due-form" data-pile-due-form novalidate>
          <label for="pile-due-date-input">Another date</label>
          <input id="pile-due-date-input" type="date" data-pile-due-input value="${escapeHtml(
            dueDraft || "",
          )}"${anyBusy ? " disabled" : ""} />
          <button type="submit" class="pile-btn"${anyBusy ? " disabled" : ""}>${
            dueSaving ? "Saving..." : "Use another date"
          }</button>
        </form>
      </div>`
          : ""
      }
    </section>
    <section class="pile-section" aria-labelledby="pile-marks-heading">
      <h3 id="pile-marks-heading">Marks</h3>
      <p class="pile-help">Townlight suggests marks. A person decides each one.</p>
      ${markCards}
    </section>
    ${opts.inRun ? "" : answerBox}
    <section class="pile-section" aria-labelledby="pile-piles-heading">
      <h3 id="pile-piles-heading">Piles</h3>
      <p class="pile-help">Townlight suggests piles. A person decides each one.</p>
      <div class="pile-pile-links">${pileLinks}</div>
    </section>
    <section class="pile-section" aria-labelledby="pile-source-heading">
      <h3 id="pile-source-heading">Where this came from</h3>
      <p>${escapeHtml(sentOnWebsite || sourceLabel)}${
        source.name ? ` · ${escapeHtml(outside(source.name))}` : ""
      }${source.message_id ? ` · Message ${escapeHtml(outside(source.message_id))}` : ""}</p>
      ${attachments.length ? `<p>Attachments: ${attachments.map((name: any) => escapeHtml(outside(name))).join(", ")}</p>` : ""}
      ${detail.has_original ? `<div class="pile-original-box">
        <p class="pile-note">The original file is saved with this request. A person must read it.</p>
        <button type="button" class="pile-btn pile-btn-small" data-pile-action="open-original">Open the original</button>
        <div data-pile-original-host>${renderOriginal(opts.original)}</div>
      </div>` : `<p class="pile-note">No original file is saved with this request.</p>`}
    </section>
    <div class="pile-panel-actions">
      <button type="button" class="pile-btn pile-btn-primary" data-pile-work-request="${escapeHtml(
        detail.id,
      )}">Work on this request</button>
    </div>`;
}

export function renderRequestPanel(opts: any): string {
  const { loading, error, detail, permission } = opts;
  const title = detail ? detail.tracking_number || "Request" : "Request";
  const eyebrow = "Request";
  let body = "";
  if (loading && !detail) {
    body = `<div class="pile-state pile-state-panel" role="status" aria-busy="true"><span class="pile-spinner" aria-hidden="true"></span><p>Loading request…</p></div>`;
  } else if (error) {
    body = `<div data-pile-panel-notice>${renderNotice(opts.notice)}</div><div class="pile-state pile-state-panel pile-state-error" role="alert"><h3>${
      permission || error.kind === "permission" ? "You do not have permission" : "This request could not be loaded"
    }</h3><p>${escapeHtml(error.message || "The request did not answer.")}</p>${renderDocumentLine(error.document)}${
      permission || error.kind === "permission"
        ? ""
        : `<button type="button" class="pile-btn" data-pile-retry="detail">Try again</button>`
    }</div>`;
  } else if (detail) {
    body = renderRequestDetailBody(opts);
  }
  return `<aside class="pile-panel" data-pile-panel tabindex="-1" aria-labelledby="pile-panel-title">
    <div class="pile-panel-head">
      <div>
        <p class="eyebrow">${escapeHtml(eyebrow)}</p>
        <h2 id="pile-panel-title" tabindex="-1">${escapeHtml(title)}</h2>
      </div>
      <button type="button" class="pile-btn pile-btn-quiet" data-pile-action="close-panel" aria-label="Close request details">Close</button>
    </div>
    <div class="pile-panel-body"><div data-pile-unsaved="panel"></div>${body}</div>
  </aside>`;
}

/** Only a pile that a person confirmed as the same request can have one text. */
export function pileTakesAnswer(pile: any): boolean {
  return pile?.state === "confirmed" && pile.relation === "same_request";
}

export function renderPilePanel(opts: any): string {
  const { loading, error, pile, notice, takeOut, today, permission } = opts;
  let body = "";
  if (loading && !pile) {
    body = `<div class="pile-state pile-state-panel" role="status" aria-busy="true"><span class="pile-spinner" aria-hidden="true"></span><p>Loading pile…</p></div>`;
  } else if (error) {
    body = `<div data-pile-panel-notice>${renderNotice(notice)}</div><div class="pile-state pile-state-panel pile-state-error" role="alert"><h3>${
      permission || error.kind === "permission" ? "You do not have permission" : "This pile could not be loaded"
    }</h3><p>${escapeHtml(error.message || "The pile did not answer.")}</p>${renderDocumentLine(error.document)}${
      permission || error.kind === "permission"
        ? ""
        : `<button type="button" class="pile-btn" data-pile-retry="pile">Try again</button>`
    }</div>`;
  } else if (pile) {
    const members = Array.isArray(pile.members) ? pile.members : [];
    const pileState = String(pile.state || "pending");
    const pending = pileState !== "confirmed" && pileState !== "dismissed";
    const suggested = members.filter((member: any) => member?.state === "suggested");
    const declaredNew = Number(pile.new_members);
    const newCount =
      Number.isFinite(declaredNew) && declaredNew > 0
        ? declaredNew
        : suggested.length;
    const decidingNew = !pending && (newCount > 0 || suggested.length > 0);
    const busy = Boolean(opts.pileSaving);
    const stateText = pending
      ? "Townlight suggests these requests belong together. You decide."
      : pileState === "confirmed"
        ? opts.decidedHere
          ? "You said these requests belong together."
          : "These requests belong together. A person decided this."
        : "These requests are separate. A person decided this.";
    const laterText =
      pending || decidingNew
        ? ""
        : "Townlight may suggest new requests for this pile later. You decide each one.";
    const memberItem = (member: any, withCheckbox: boolean) => {
      const request = member?.request || {};
      const id = String(request.id ?? "");
      const checked = takeOut && takeOut.has(id) ? " checked" : "";
      const tracking = request.tracking_number || id || "Request";
      const info = dueInfo(request, today);
      return `<li class="pile-member">
          <div class="pile-member-head">
            <strong class="pile-member-title">${escapeHtml(tracking)}</strong>
            <span>${escapeHtml(outside(request.requester || "No name"))}</span>
            <span class="pile-due${info.state === "overdue" ? " is-late" : info.state === "soon" ? " is-soon" : ""}">${escapeHtml(
              info.text,
            )}</span>
          </div>
          <p class="pile-member-text">${escapeHtml(outside(request.text_start || "No text"))}</p>
          <p class="pile-member-reason"><strong>Why:</strong> ${escapeHtml(
            outside(member?.reason || "Townlight found the same words."),
          )}</p>
          ${
            withCheckbox
              ? `<label class="pile-takeout">
            <input type="checkbox" data-pile-takeout value="${escapeHtml(id)}"${checked}${
                  busy ? " disabled" : ""
                } />
            <span>Take out <span class="sr-only">${escapeHtml(tracking)}</span></span>
          </label>`
              : ""
          }
        </li>`;
    };
    let membersHtml = "";
    let actionsHtml = "";
    if (pending) {
      membersHtml = `<ul class="pile-member-list">${members
        .map((member: any) => memberItem(member, true))
        .join("")}</ul>`;
      actionsHtml = `<div class="pile-decision-actions" role="group" aria-label="Decide this pile">
        <button type="button" class="pile-btn pile-btn-primary" data-pile-decision="confirm"${
          busy ? " disabled" : ""
        }>${busy ? "Saving..." : "Yes, keep together"}</button>
        <button type="button" class="pile-btn" data-pile-decision="dismiss"${
          busy ? " disabled" : ""
        }>${busy ? "Saving..." : "No, separate"}</button>
      </div>`;
    } else if (decidingNew) {
      const existing = members.filter((member: any) => member?.state !== "suggested");
      membersHtml = `${
        existing.length
          ? `<ul class="pile-member-list">${existing
              .map((member: any) => memberItem(member, false))
              .join("")}</ul>`
          : ""
      }
      <div class="pile-new-members">
        <h3>${newCount} new request${newCount === 1 ? "" : "s"} may belong here</h3>
        <p class="pile-help">Townlight found new requests that may fit this pile. Decide only these.</p>
        <ul class="pile-member-list">${suggested
          .map((member: any) => memberItem(member, true))
          .join("")}</ul>
        <div class="pile-decision-actions" role="group" aria-label="Decide new requests for this pile">
          <button type="button" class="pile-btn pile-btn-primary" data-pile-decision="confirm"${
            busy ? " disabled" : ""
          }>${busy ? "Saving..." : "Yes, add them"}</button>
          <button type="button" class="pile-btn" data-pile-decision="dismiss"${
            busy ? " disabled" : ""
          }>${busy ? "Saving..." : "No"}</button>
        </div>
      </div>`;
    } else {
      membersHtml = `<ul class="pile-member-list">${members
        .map((member: any) => memberItem(member, false))
        .join("")}</ul>`;
    }
    body = `<div data-pile-panel-notice>${renderNotice(notice)}</div>
      <div class="pile-relation-box">
        <p class="pile-relation-name">${escapeHtml(relationLabel(pile.relation))}</p>
        <p class="pile-relation-help">${escapeHtml(relationHelp(pile.relation))}</p>
        <p class="pile-note">${escapeHtml(stateText)}</p>
        ${laterText ? `<p class="pile-note">${escapeHtml(laterText)}</p>` : ""}
      </div>
      ${
        pileTakesAnswer(pile)
          ? `<section class="pile-section pile-answer" data-pile-wording aria-labelledby="pile-wording-heading"></section>
      <h3 class="pile-members-heading">Requests in this pile</h3>`
          : ""
      }
      ${membersHtml}
      ${actionsHtml}`;
  }
  const label = pile?.label || (pile ? relationLabel(pile.relation) : "Pile");
  return `<aside class="pile-panel" data-pile-panel tabindex="-1" aria-labelledby="pile-panel-title">
    <div class="pile-panel-head">
      <div>
        <p class="eyebrow">Pile</p>
        <h2 id="pile-panel-title" tabindex="-1">${escapeHtml(outside(label))}</h2>
      </div>
      <button type="button" class="pile-btn pile-btn-quiet" data-pile-action="close-panel" aria-label="Close pile details">Close</button>
    </div>
    <div class="pile-panel-body"><div data-pile-unsaved="panel"></div>${body}</div>
  </aside>`;
}

export function rowIsProblem(row: any): boolean {
  return Boolean(row?.problem) || row?.state === "problem";
}

export function rowIsAlreadyHere(row: any): boolean {
  return row?.state === "already_here";
}

export function rowNeedsReading(row: any): boolean {
  return Boolean(row?.needs_reading) || row?.state === "needs_reading";
}

export function rowAddable(row: any): boolean {
  return !rowIsProblem(row) && !rowIsAlreadyHere(row) && row?.state !== "left_out";
}

export function rowKey(row: any): string {
  return String(row?.id ?? row?.position ?? "");
}

export function computeAddCount(rows: any[], checked: Map<string, boolean>, readyTotal?: number): number {
  const list = Array.isArray(rows) ? rows : [];
  const addable = list.filter(rowAddable);
  const unchecked = addable.filter(
    (row) => checked.has(rowKey(row)) && checked.get(rowKey(row)) === false,
  ).length;
  const checkedCount = addable.filter(
    (row) => (checked.has(rowKey(row)) ? checked.get(rowKey(row)) !== false : true),
  ).length;
  const total = Number(readyTotal);
  if (Number.isFinite(total) && (total > 0 || addable.length === 0) && total >= checkedCount) {
    return Math.max(0, total - unchecked);
  }
  return checkedCount;
}

export function addButtonLabel(count: number): string {
  return `Add ${count} request${count === 1 ? "" : "s"}`;
}

/** The service says with `piles_wait` when the tries ran out and the clerk must
 *  add the same import again. The words of `message` are not read for this. */
export const pilesStillWait = (result: any): boolean => result?.piles_wait === true;

export function buildImportResultText(result: any): string {
  const added = Number(result?.added) || 0;
  const leftOut = Number(result?.left_out) || 0;
  const already = Number(result?.already_here) || 0;
  const problems = Number(result?.problems ?? result?.problem) || 0;
  const piles = Array.isArray(result?.piles) ? result.piles.length : Number(result?.piles) || 0;
  const marks = Array.isArray(result?.marks) ? result.marks.length : Number(result?.marks) || 0;
  let line = `Added ${added} request${added === 1 ? "" : "s"}.`;
  if (leftOut) line += ` ${leftOut} left out.`;
  if (already) line += ` ${already} already here.`;
  if (problems) line += ` ${problems} had a problem.`;
  if (piles || marks) {
    line += ` Townlight suggested ${piles} pile${piles === 1 ? "" : "s"} and ${marks} mark${
      marks === 1 ? "" : "s"
    }.`;
  }
  if (result?.message) line += ` ${result.message}`;
  line += " No message was sent.";
  return line;
}

function renderImportPreview(opts: any): string {
  const { importData, checked, offset, limit, today } = opts;
  const busyKind = String(opts.addBusy || "");
  const busy = Boolean(busyKind || opts.loading);
  const counts = importData.counts || {};
  const rows = Array.isArray(importData.rows) ? importData.rows : [];
  const columns = Array.isArray(importData.columns) ? importData.columns : [];
  const total = Math.max(Number(importData.total) || rows.length, rows.length);
  const columnNames = columns
    .map((column: any) =>
      typeof column === "string" ? column : String(column?.name ?? column?.label ?? column?.key ?? ""),
    )
    .filter(Boolean);
  const summaryParts = [
    `<span><strong>${Number(counts.rows) || rows.length}</strong> rows read</span>`,
    `<span><strong>${Number(counts.ready) || 0}</strong> ready</span>`,
    `<span><strong>${Number(counts.problem) || 0}</strong> with a problem</span>`,
    `<span><strong>${Number(counts.already_here) || 0}</strong> already here</span>`,
  ];
  if (Number(counts.needs_reading) > 0) {
    summaryParts.push(
      `<span><strong>${Number(counts.needs_reading)}</strong> need a person to read</span>`,
    );
  }
  if (typeof importData.mailbox_left === "number") {
    summaryParts.push(
      `<span><strong>${importData.mailbox_left}</strong> left in the mailbox</span>`,
    );
  }
  const mailboxMessage = importData.message
    ? `<p class="pile-import-message" role="status">${escapeHtml(outside(importData.message))}</p>`
    : "";
  const rowHtml = rows
    .map((row: any) => {
      const key = rowKey(row);
      const addable = rowAddable(row);
      const problem = rowIsProblem(row);
      const already = rowIsAlreadyHere(row);
      const needsReading = rowNeedsReading(row);
      const isChecked = addable && (checked.has(key) ? checked.get(key) !== false : true);
      const sender = outside(row.sender || row.contact || "Unknown sender");
      const stateLabel = problem ? "Problem" : already ? "Already here" : row.state === "left_out" ? "Left out" : needsReading ? "Needs reading" : "Ready";
      const stateClass = problem ? "is-problem" : already || row.state === "left_out" ? "is-already" : needsReading ? "is-reading" : "is-ready";
      const baseNote = problem
        ? row.problem || "This row has a problem."
        : already
          ? "Already in the pile."
          : needsReading
            ? "A person must read this."
            : "";
      const rowNotice = String(row.notice || "").trim();
      const note = rowNotice && rowNotice !== baseNote ? (baseNote ? `${baseNote} ${rowNotice}` : rowNotice) : baseNote;
      const guess = row.received_guessed ? " (guessed)" : "";
      const attachments = Array.isArray(row.attachment_names) && row.attachment_names.length
        ? `<span class="pile-sub">Attachments: ${row.attachment_names.map((name: any) => escapeHtml(outside(name))).join(", ")}</span>`
        : "";
      return `<tr>
        <td><input type="checkbox" data-pile-row-check value="${escapeHtml(key)}"${
          isChecked ? " checked" : ""
        }${addable && !busy ? "" : " disabled"} aria-label="${
          addable ? `Add request from ${escapeHtml(sender)}` : `Cannot add ${escapeHtml(sender)}`
        }" /></td>
        <td><span class="pile-badge pile-state-badge ${stateClass}">${escapeHtml(stateLabel)}</span></td>
        <td>${escapeHtml(sender)}</td>
        <td>${escapeHtml(row.received_at ? formatReceived(row.received_at) + guess : "Not given")}</td>
        <td class="pile-text-cell">${escapeHtml(outside(row.text_start || "No text"))}${attachments}</td>
        <td>${escapeHtml(outside(note))}</td>
      </tr>`;
    })
    .join("");
  const addCount = computeAddCount(
    Array.isArray(opts.observedRows) && opts.observedRows.length ? opts.observedRows : rows,
    checked,
    Number(importData.counts?.ready) || 0,
  );
  const pageStart = rows.length ? offset + 1 : 0;
  const pageEnd = offset + rows.length;
  const pager =
    total > (Number(limit) || 50) || offset > 0
      ? `<nav class="pile-pager" aria-label="Preview pages">
          <button type="button" class="pile-btn pile-btn-small" data-pile-import-page="prev" ${
            offset === 0 || busy ? "disabled" : ""
          }>Previous</button>
          <span class="pile-pager-text">Rows ${pageStart}–${pageEnd} of ${total}</span>
          <button type="button" class="pile-btn pile-btn-small" data-pile-import-page="next" ${
            pageEnd >= total || busy ? "disabled" : ""
          }>Next</button>
        </nav>`
      : "";
  return `<div class="pile-import-card">
    <div class="pile-card-head">
      <div>
        <h3>Preview: ${escapeHtml(importData.source_name || "new requests")}</h3>
        <p class="pile-card-sub">${summaryParts.join(" · ")}</p>
      </div>
    </div>
    ${mailboxMessage}
    ${columnNames.length ? `<p class="pile-columns"><strong>Column names:</strong> ${columnNames.map((name: string) => escapeHtml(name)).join(", ")}</p>` : ""}
    ${
      rows.length
        ? `<p class="pile-help">Tick the rows to add. Clear a row to leave it out.</p>
      <div class="pile-table-wrap" role="region" aria-label="Preview rows" tabindex="0">
        <table class="pile-table pile-import-table">
          <caption class="sr-only">Requests ready to add</caption>
          <thead><tr><th scope="col">Add</th><th scope="col">State</th><th scope="col">From</th><th scope="col">Received</th><th scope="col">Request</th><th scope="col">Note</th></tr></thead>
          <tbody>${rowHtml}</tbody>
        </table>
      </div>
      ${pager}
      <div class="pile-import-actions">
        <button type="button" class="pile-btn pile-btn-primary" data-pile-action="add-import" ${
          addCount === 0 || busy ? "disabled" : ""
        }>${busyKind === "add" ? "Adding..." : escapeHtml(addButtonLabel(addCount))}</button>
        <button type="button" class="pile-btn" data-pile-action="discard-import"${
          busy ? " disabled" : ""
        }>${busyKind === "discard" ? "Discarding..." : "Discard preview"}</button>
      </div>`
        : `<p class="pile-empty-note">No requests were found. Check that the files have a list of requests or email messages.</p>
      <button type="button" class="pile-btn" data-pile-action="discard-import"${
        busy ? " disabled" : ""
      }>${busyKind === "discard" ? "Discarding..." : "Discard preview"}</button>`
    }
  </div>`;
}

export function renderAddSection(opts: any): string {
  if (!opts.open) return "";
  const { settings, loading, error, permission, importData, resultText } = opts;
  const busyKind = String(opts.addBusy || "");
  const busy = Boolean(loading || busyKind);
  const mailbox = settings?.mailbox;
  const mailboxConfigured = Boolean(mailbox?.configured);
  const mailboxKind = String(mailbox?.kind || "imap");
  const mailboxLine = mailboxConfigured
    ? mailboxKind === "imap"
      ? `<p class="pile-mailbox-line">Mailbox: ${escapeHtml(mailbox.username || "")} on ${escapeHtml(
          mailbox.host || "",
        )} (${escapeHtml(mailbox.folder || "INBOX")})</p>`
      : `<p class="pile-mailbox-line">Mailbox: ${escapeHtml(
          mailbox.signed_in_as || mailbox.address || "",
        )} with ${mailboxKind === "microsoft" ? "Microsoft 365" : "Google"} (${escapeHtml(
          mailbox.folder || "Inbox",
        )})</p>`
    : `<p class="pile-help">No mailbox login is set up yet. Open Settings to add it.</p>`;
  const errorBox = error
    ? `<div class="pile-notice is-error" role="alert"><p>${escapeHtml(error.message)}</p>${renderDocumentLine(error.document)}${
        permission || error.kind === "permission"
          ? ""
          : `<button type="button" class="pile-btn pile-btn-small" data-pile-action="retry-import"${
              busy ? " disabled" : ""
            }>Try again</button>`
      }</div>`
    : "";
  const loadingLine = loading
    ? `<div class="pile-state pile-state-inline" role="status" aria-busy="true"><span class="pile-spinner" aria-hidden="true"></span><p>${escapeHtml(
        opts.loadingText || "Reading requests…",
      )}</p></div>`
    : "";
  const resultBox = resultText
    ? `<div class="pile-result" role="status" tabindex="-1"><h3>${resultText.startsWith("Added") ? "Requests added" : "Piles"}</h3><p>${escapeHtml(
        resultText,
      )}</p>${
        opts.pilesWait
          ? `<button type="button" class="pile-btn pile-btn-small" data-pile-action="finish-piles"${busy ? " disabled" : ""}>Add the same import again</button>`
          : ""
      }</div>`
    : "";
  const batch = opts.batch || null;
  const batchBox = batch
    ? `<div class="pile-notice is-info" role="status"><p>${escapeHtml(batch.text)}</p>${
        batch.actionLabel
          ? `<button type="button" class="pile-btn pile-btn-small" data-pile-action="read-batch"${
              busy ? " disabled" : ""
            }>${escapeHtml(batch.actionLabel)}</button>`
          : ""
      }</div>`
    : "";
  const skippedBox =
    Array.isArray(opts.skippedFiles) && opts.skippedFiles.length
      ? `<div class="pile-notice is-warn" role="status"><p>${escapeHtml(
          `${opts.skippedFiles.join(", ")} ${opts.skippedFiles.length === 1 ? "is" : "are"} over 24 MB and ${
            opts.skippedFiles.length === 1 ? "was" : "were"
          } left out. Townlight reads at most 24 MB for one file.`,
        )}</p></div>`
      : "";
  return `<div class="pile-section-head">
      <div>
        <p class="eyebrow">Bring requests in</p>
        <h2 id="pile-add-title">Add requests</h2>
      </div>
      <button type="button" class="pile-btn" data-pile-action="close-add">Back to the list</button>
    </div>
    <p class="pile-help">Choose email files or a list, or read new messages from the mailbox. Townlight adds requests to the pile and sends nothing.</p>
    <div class="pile-add-grid">
      <div class="pile-add-box">
        <h3>Choose files</h3>
        <p class="pile-help">Email messages (.eml), lists (.csv, .xlsx), text (.txt), pictures (.png, .jpg, .tif), or PDF (.pdf). You can choose several at once.</p>
        <label for="pile-file-input">Files</label>
        <input id="pile-file-input" type="file" multiple accept=".eml,.csv,.xlsx,.txt,.png,.jpg,.tif,.pdf" data-pile-files${
          busy ? " disabled" : ""
        } />
      </div>
      <div class="pile-add-box">
        <h3>Read the mailbox</h3>
        <p class="pile-help">Townlight reads new messages only. It never moves, marks, answers, or deletes mail.</p>
        ${mailboxLine}
        <button type="button" class="pile-btn" data-pile-action="read-mailbox"${
          busy ? " disabled" : ""
        }>${busyKind === "read" ? "Reading..." : "Read the mailbox"}</button>
      </div>
    </div>
    ${renderNotice(opts.notice)}
    ${batchBox}
    ${skippedBox}
    ${loadingLine}
    ${errorBox}
    ${importData ? renderImportPreview(opts) : ""}
    ${resultBox}`;
}

export function draftFromSettings(settings: any): any {
  const notKept = Array.isArray(settings?.not_kept)
    ? settings.not_kept.map((item: any) => ({
        label: String(item?.label ?? ""),
        phrases: Array.isArray(item?.phrases) ? item.phrases.map(String) : [],
        kept_by: String(item?.kept_by ?? ""),
      }))
    : [];
  return {
    rule_id: settings?.rule_id ? String(settings.rule_id) : "",
    closed_dates: Array.isArray(settings?.closed_dates)
      ? settings.closed_dates.join("\n")
      : String(settings?.closed_dates ?? ""),
    after_hours_cutoff: settings?.after_hours_cutoff ? String(settings.after_hours_cutoff) : "",
    count_only_open_weekdays: Boolean(settings?.count_only_open_weekdays),
    open_weekdays: Array.isArray(settings?.open_weekdays)
      ? settings.open_weekdays.map((day: any) => Number(day))
      : [0, 1, 2, 3, 4],
    not_kept: notKept,
  };
}

const WEEKDAYS = [
  { value: 0, label: "Monday" },
  { value: 1, label: "Tuesday" },
  { value: 2, label: "Wednesday" },
  { value: 3, label: "Thursday" },
  { value: 4, label: "Friday" },
  { value: 5, label: "Saturday" },
  { value: 6, label: "Sunday" },
];

/** A moment the service gives in UTC, in the time of this computer. */
export function formatMoment(value: unknown): string {
  const moment = new Date(String(value ?? ""));
  if (Number.isNaN(moment.getTime())) return "Not given";
  const local = new Date(moment.getTime() - moment.getTimezoneOffset() * 60000);
  return formatReceived(local.toISOString().slice(0, 16));
}

function aboutTime(seconds: unknown): string {
  const value = Number(seconds);
  if (seconds === null || seconds === undefined || !Number.isFinite(value)) return "";
  if (value < 90) return " About 1 minute left in this step.";
  if (value < 5400) return ` About ${Math.round(value / 60)} minutes left in this step.`;
  return ` About ${Math.round(value / 3600)} hours left in this step.`;
}

/** The local AI step of the repeat finder: what it does, how far it is, and one on/off button. */
export function renderLocalAI(opts: any): string {
  const { status, loading, error, notice, busy } = opts;
  const heading = `<h3 id="pile-ai-heading" tabindex="-1">Find repeats with a local AI</h3>`;
  if (!status) {
    if (error) {
      return `${heading}${renderNotice({
        kind: "error",
        message: error.message,
        document: error.document,
        ...(error.kind === "permission"
          ? {}
          : { actionLabel: "Try again", actionAttr: 'data-pile-action="reload-local-ai"' }),
      })}`;
    }
    return loading
      ? `${heading}<p class="pile-ai-status" role="status" aria-busy="true">Loading…</p>`
      : heading;
  }
  const on = Boolean(status.enabled);
  const size = `${(Number(status.download_bytes || 0) / 1e9).toFixed(1)} GB`;
  const done = Number(status.done) || 0;
  const total = Number(status.total) || 0;
  const bar = (label: string) =>
    total > 0
      ? `<progress class="pile-ai-bar" max="${total}" value="${Math.min(done, total)}" aria-label="${label}"></progress>`
      : "";
  let state = "";
  if (!on) {
    state = `<p class="pile-ai-status"><strong>Off.</strong> Townlight finds repeats with fixed rules. It uses no AI.</p>`;
  } else if (!status.worker_running) {
    state = `<p class="pile-ai-status"><strong>On, but not working now.</strong> Townlight has seen no work for some time. If this stays, ask your administrator to look at System Health.</p>`;
  } else if (status.phase === "downloading") {
    state = `<p class="pile-ai-status"><strong>On. Downloading the models.</strong> ${(done / 1e9).toFixed(1)} of ${(total / 1e9).toFixed(1)} GB.</p>${bar("Download")}`;
  } else if (status.phase === "comparing") {
    state = `<p class="pile-ai-status"><strong>On. Comparing requests.</strong> Step ${Number(status.step) || 1}: ${done} of ${total} done.${escapeHtml(aboutTime(status.seconds_left))} More steps can follow. You can keep working.</p>${bar("Comparing requests")}`;
  } else if (status.phase === "ready") {
    state = `<p class="pile-ai-status"><strong>On. All open requests are compared.</strong> Last finished: ${escapeHtml(formatMoment(status.finished_at))}.</p>`;
  } else if (status.phase === "problem") {
    state = `<p class="pile-ai-status"><strong>On, but there is a problem.</strong> ${escapeHtml(status.problem)}</p>`;
  } else {
    state = `<p class="pile-ai-status"><strong>On.</strong> The work starts soon.</p>`;
  }
  const button = status.may_change
    ? `<div class="pile-form-actions"><button type="button" class="pile-btn${on ? "" : " pile-btn-primary"}" data-pile-action="${
        on ? "local-ai-off" : "local-ai-on"
      }"${busy ? " disabled" : ""}>${
        busy ? "Saving..." : on ? "Turn off the local AI" : "Turn on the local AI"
      }</button></div>`
    : `<p class="pile-help">Only a Townlight administrator can turn this ${on ? "off" : "on"}.</p>`;
  return `${heading}
    <p class="pile-help">The local AI finds more people who ask for the same records in their own words. It runs on the city computer. No request text leaves that computer.</p>
    <p class="pile-help">It only suggests piles, and it can be wrong. You confirm or dismiss each pile. It sends nothing and answers nobody.</p>
    <p class="pile-help">It needs two models, a ${size} download from ollama.com, and about 5 GB of free memory. With a graphics card, a few hundred requests can take a few hours. Without one, they can take days.</p>
    ${renderNotice(error ? { kind: "warn", message: "Townlight could not read the newest state. It tries again by itself." } : null)}
    ${renderNotice(notice)}
    <div data-pile-ai-state>${state}</div>
    ${button}`;
}

export function renderSettingsSection(opts: any): string {
  if (!opts.open) return "";
  const { loading, error, permission, settings, notice, mailboxNotice } = opts;
  const saving = Boolean(opts.saving);
  const mailboxBusy = String(opts.mailboxBusy || "");
  const anyBusy = saving || Boolean(mailboxBusy);
  const mailboxPassword = String(opts.mailboxPassword || "");
  const heading = `<div class="pile-section-head">
      <div>
        <p class="eyebrow">Request pile</p>
        <h2 id="pile-settings-title" tabindex="-1">Settings</h2>
      </div>
      <button type="button" class="pile-btn" data-pile-action="close-settings">Back to the list</button>
    </div>`;
  if (loading && !settings) {
    return `<div class="pile-section-head"><div><p class="eyebrow">Request pile</p><h2 id="pile-settings-title" tabindex="-1">Settings</h2></div><button type="button" class="pile-btn" data-pile-action="close-settings">Back to the list</button></div><div class="pile-state pile-state-inline" role="status" aria-busy="true"><span class="pile-spinner" aria-hidden="true"></span><p>Loading settings…</p></div>`;
  }
  if (error) {
    return `${heading}<div class="pile-notice is-error" role="alert"><p>${escapeHtml(
      error.message || "The settings could not be loaded.",
    )}</p>${renderDocumentLine(error.document)}${
      permission || error.kind === "permission"
        ? ""
        : `<button type="button" class="pile-btn pile-btn-small" data-pile-retry="settings">Try again</button>`
    }</div>`;
  }
  if (!settings) return heading;
  const draft = opts.draft || draftFromSettings(settings);
  const rules = Array.isArray(settings.rules) ? settings.rules : [];
  const selectedRule = rules.find((rule: any) => rule?.id === draft.rule_id) || null;
  const notKept = Array.isArray(draft.not_kept) ? draft.not_kept : [];
  const notKeptRows = notKept
    .map(
      (row: any, index: number) => `<div class="pile-not-kept-row" data-not-kept-row="${index}">
        <label>Record name<input type="text" data-not-kept-field="label" data-index="${index}" value="${escapeHtml(
          row.label || "",
        )}" /></label>
        <label>Words in a request<input type="text" data-not-kept-field="phrases" data-index="${index}" value="${escapeHtml(
          Array.isArray(row.phrases) ? row.phrases.join(", ") : row.phrases || "",
        )}" /></label>
        <label>Who keeps it<input type="text" data-not-kept-field="kept_by" data-index="${index}" value="${escapeHtml(
          row.kept_by || "",
        )}" /></label>
        <button type="button" class="pile-btn pile-btn-small" data-pile-action="remove-not-kept" data-index="${index}" aria-label="Remove record we do not keep ${
          index + 1
        }">Remove</button>
      </div>`,
    )
    .join("");
  const weekdayBoxes = WEEKDAYS.map(
    (day) => `<label class="pile-weekday"><input type="checkbox" data-pile-weekday value="${day.value}" ${
      draft.open_weekdays.includes(day.value) ? "checked" : ""
    } /> ${day.label}</label>`,
  ).join("");
  const savedMailbox = settings.mailbox || {};
  const savedKind = ["microsoft", "google"].includes(String(savedMailbox.kind || ""))
    ? String(savedMailbox.kind)
    : "imap";
  const mailboxKind = ["imap", "microsoft", "google"].includes(String(opts.mailboxKind || ""))
    ? String(opts.mailboxKind)
    : savedKind;
  const mailbox = opts.mailboxDraft || savedMailbox || {};
  const mailboxConfigured = Boolean(settings.mailbox?.configured);
  const isSharedStaff = Boolean(opts.isSharedStaff);
  const signIn = opts.signIn || null;
  const signInBusy = String(opts.signInBusy || "");
  const mailboxBusyNow = Boolean(mailboxBusy || signInBusy);
  const signInLive = Boolean(signIn && signIn.state !== "failed");
  const changedConnection =
    mailboxConfigured &&
    (String(mailbox.host ?? "") !== String(savedMailbox.host ?? "") ||
      String(mailbox.port ?? 993) !== String(savedMailbox.port ?? 993) ||
      String(mailbox.username ?? "") !== String(savedMailbox.username ?? ""));
  const needsPasswordNote = changedConnection && !mailboxPassword;
  const formatSignedDay = (value: unknown): string => {
    const text = String(value ?? "").trim();
    if (!text) return "";
    const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(text);
    if (!match) return "";
    const when = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
    if (Number.isNaN(when.getTime())) return "";
    return when.toLocaleDateString("en-US", { month: "long", day: "numeric", timeZone: "UTC" });
  };
  const savedProvider = savedKind === "microsoft" ? "Microsoft" : savedKind === "google" ? "Google" : "";
  const signedInName = String(savedMailbox.signed_in_as || savedMailbox.address || "");
  const signedSince = formatSignedDay(savedMailbox.signed_in_at);
  const signInAgainButton =
    mailboxConfigured && savedKind !== "imap" && !isSharedStaff
      ? `<button type="button" class="pile-btn pile-btn-small" data-pile-action="sign-in-again"${
          anyBusy || signInBusy ? " disabled" : ""
        }>Sign in again</button>`
      : "";
  const forgetSignedInButton =
    mailboxConfigured && savedKind !== "imap"
      ? `<button type="button" class="pile-btn pile-btn-danger pile-btn-small" data-pile-action="forget-mailbox" ${
          anyBusy || signInBusy ? "disabled" : ""
        }>${mailboxBusy === "forget" ? "Forgetting..." : "Forget sign-in"}</button>`
      : "";
  const mailboxStatus =
    mailboxConfigured && savedKind !== "imap"
      ? `<p class="pile-mailbox-status"><strong>Signed in with ${savedProvider} as ${escapeHtml(
          signedInName,
        )}${signedSince ? ` since ${escapeHtml(signedSince)}` : ""}.</strong>${
          savedMailbox.last_read_at
            ? ` Last read: ${escapeHtml(formatReceived(savedMailbox.last_read_at))}.`
            : " Not read yet."
        }</p>${
          savedMailbox.last_problem
            ? `<p class="pile-mailbox-status pile-mailbox-problem is-error" role="alert"><strong>${escapeHtml(
                savedMailbox.last_problem,
              )}</strong> ${signInAgainButton}</p>`
            : ""
        }<div class="pile-form-actions">${signInAgainButton}${forgetSignedInButton}</div>`
      : mailboxConfigured
      ? `<p class="pile-mailbox-status"><strong>Mailbox login is saved.</strong> ${escapeHtml(
          savedMailbox.username || "",
        )} on ${escapeHtml(savedMailbox.host || "")}, port ${escapeHtml(
          savedMailbox.port ?? "",
        )}, folder ${escapeHtml(savedMailbox.folder || "INBOX")}.${
          savedMailbox.last_read_at
            ? ` Last read ${escapeHtml(formatReceived(savedMailbox.last_read_at))}.`
            : " Not read yet."
        }${savedMailbox.last_problem ? ` Last problem: ${escapeHtml(savedMailbox.last_problem)}` : ""}</p>`
      : `<p class="pile-mailbox-status">No mailbox login is saved.</p>`;
  const draftMatchesKind = mailbox.kind === mailboxKind || (mailboxKind === "imap" && !mailbox.kind);
  const draftFolder =
    mailboxKind === "imap"
      ? String(mailbox.folder || "INBOX")
      : draftMatchesKind && mailbox.folder
      ? String(mailbox.folder)
      : "Inbox";
  const draftReadFrom = mailboxKind !== "imap" && draftMatchesKind ? String(mailbox.read_from ?? "") : "";
  const draftShared = mailboxKind === "microsoft" && draftMatchesKind && Boolean(mailbox.shared);
  const choiceButton = (kind: string, label: string): string =>
    `<label class="pile-check"><input type="radio" name="pile-mailbox-kind" data-pile-mailbox-kind value="${kind}" ${
      mailboxKind === kind ? "checked" : ""
    }${anyBusy || signInBusy || signInLive ? " disabled" : ""} /> ${label}</label>`;
  const choices = `<fieldset class="pile-fieldset"><legend>Mail service</legend>
      <div class="pile-weekdays" role="radiogroup" aria-label="Mail service">
        ${choiceButton("microsoft", "Microsoft 365")}
        ${choiceButton("google", "Google")}
        ${choiceButton("imap", "Other mail server")}
      </div>
    </fieldset>`;
  const signInPanel = signIn
    ? signIn.state === "waiting"
      ? `<div class="pile-notice is-info" role="status"><p>Your web browser is open. Sign in there, then come back here. This stops after 10 minutes.</p><button type="button" class="pile-btn pile-btn-small" data-pile-action="cancel-mailbox-sign-in">Cancel</button></div>`
      : signIn.state === "ready"
      ? `<div class="pile-notice is-success" role="status"><p>${escapeHtml(
          String(signIn.message || "You signed in. Check the account, then choose Use this mailbox."),
        )}</p><div class="pile-form-actions"><button type="button" class="pile-btn pile-btn-primary" data-pile-action="use-mailbox-sign-in"${
          signInBusy ? " disabled" : ""
        }>${signInBusy === "use" ? "Saving..." : "Use this mailbox"}</button><button type="button" class="pile-btn" data-pile-action="cancel-mailbox-sign-in"${
          signInBusy ? " disabled" : ""
        }>Cancel</button></div></div>`
      : `<div class="pile-notice is-error" role="alert"><p>${escapeHtml(
          String(signIn.message || "The sign-in was not finished. Nothing was changed."),
        )}</p><button type="button" class="pile-btn pile-btn-small" data-pile-action="cancel-mailbox-sign-in"${
          signInBusy ? " disabled" : ""
        }>Dismiss</button></div>`
    : "";
  const serverOnlyNote = isSharedStaff
    ? `<p class="pile-help">Do the mailbox sign-in on the city host PC.</p>`
    : "";
  const startLabel =
    mailboxKind === "microsoft" ? "Sign in with Microsoft" : "Sign in with Google";
  const startButton = isSharedStaff
    ? serverOnlyNote
    : `<button type="button" class="pile-btn pile-btn-primary" data-pile-action="start-mailbox-sign-in"${
        anyBusy || signInBusy ? " disabled" : ""
      }>${signInBusy === "start" ? "Opening..." : startLabel}</button>`;
  const savedSecretNote =
    mailboxKind === "google" && savedKind === "google" && mailboxConfigured
      ? "Leave empty to keep the saved one."
      : "";
  const providerForm =
    mailboxKind === "microsoft"
      ? `<form class="pile-mailbox-form" data-pile-mailbox-form data-pile-mailbox-sign-in-form novalidate autocomplete="off">
        <p class="pile-help">Townlight reads new messages only. It never moves, marks, answers, or deletes mail. Microsoft will also not let it: the permission is for reading only.</p>
        <p class="pile-help">Your Microsoft 365 administrator must do 7 steps once.</p>
        <details class="pile-help"><summary>Show the steps</summary><ol>
          <li>Open entra.microsoft.com and sign in as administrator.</li>
          <li>Entra ID &gt; App registrations &gt; New registration.</li>
          <li>Name: "Townlight request mailbox". Account type: single tenant only.</li>
          <li>Redirect: the type for mobile and desktop apps, http://localhost/townlight-mail. Register.</li>
          <li>API permissions &gt; Add &gt; Microsoft Graph &gt; Delegated &gt; Mail.Read. For a shared mailbox choose Mail.Read.Shared instead.</li>
          <li>Grant admin consent.</li>
          <li>Copy the Application (client) ID and the Directory (tenant) ID into Townlight.</li>
        </ol></details>
        <div class="pile-field-grid">
          <label>Application (client) ID<input type="text" name="client_id" value="${escapeHtml(
            mailbox.client_id || "",
          )}" autocomplete="off"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label>Directory (tenant) ID<input type="text" name="tenant_id" value="${escapeHtml(
            mailbox.tenant_id || "",
          )}" autocomplete="off"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label>Mailbox address<input type="email" name="address" value="${escapeHtml(
            mailbox.address || "",
          )}" autocomplete="off"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label>Folder<input type="text" name="folder" value="${escapeHtml(
            draftFolder,
          )}" autocomplete="off"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label class="pile-wide">Read mail that arrived on or after<input type="date" name="read_from" value="${escapeHtml(
            draftReadFrom,
          )}"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label class="pile-check pile-wide"><input type="checkbox" name="shared" ${
            draftShared ? "checked" : ""
          }${anyBusy || signInBusy ? " disabled" : ""} /> This is a shared mailbox that I open with my own account</label>
        </div>
        <p class="pile-help" data-pile-shared-note${draftShared ? "" : " hidden"}>Then Microsoft lets this sign-in read every mailbox you can open. Townlight reads only the one above. Safer: use an account that is only for records requests.</p>
        <div class="pile-form-actions">${startButton}</div>
      </form>`
      : mailboxKind === "google"
      ? `<form class="pile-mailbox-form" data-pile-mailbox-form data-pile-mailbox-sign-in-form novalidate autocomplete="off">
        <p class="pile-help">Townlight reads new messages only. It never moves, marks, answers, or deletes mail. Google will also not let it: the permission is for reading only.</p>
        <p class="pile-help">Your Google Workspace administrator must do 6 steps once.</p>
        <details class="pile-help"><summary>Show the steps</summary><ol>
          <li>Open console.cloud.google.com with an account of the town.</li>
          <li>Make a project "Townlight request mailbox".</li>
          <li>Turn on the Gmail API.</li>
          <li>Google Auth platform: app name, support email, audience Internal.</li>
          <li>Clients &gt; Create client &gt; Desktop app.</li>
          <li>Copy the client ID, and the client secret if one is shown, into Townlight.</li>
        </ol><p>If Google says the administrator blocks it: Admin console &gt; Security &gt; Access and data control &gt; API controls &gt; Trust internal apps.</p></details>
        <div class="pile-field-grid">
          <label>Client ID<input type="text" name="client_id" value="${escapeHtml(
            mailbox.client_id || "",
          )}" autocomplete="off"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label>Client secret (only if Google shows one)<input type="password" name="client_secret" value="" autocomplete="new-password" placeholder="${escapeHtml(
            savedSecretNote,
          )}"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label>Mailbox address<input type="email" name="address" value="${escapeHtml(
            mailbox.address || "",
          )}" autocomplete="off"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label>Folder<input type="text" name="folder" value="${escapeHtml(
            draftFolder,
          )}" autocomplete="off"${anyBusy || signInBusy ? " disabled" : ""} /></label>
          <label class="pile-wide">Read mail that arrived on or after<input type="date" name="read_from" value="${escapeHtml(
            draftReadFrom,
          )}"${anyBusy || signInBusy ? " disabled" : ""} /></label>
        </div>
        <div class="pile-form-actions">${startButton}</div>
      </form>`
      : `<form class="pile-mailbox-form" data-pile-mailbox-form novalidate autocomplete="off">
        <div class="pile-field-grid">
          <label>Mail server host<input type="text" name="host" value="${escapeHtml(
            mailbox.host || "",
          )}" autocomplete="off"${mailboxBusy ? " disabled" : ""} /></label>
          <label>Port<input type="number" name="port" min="1" max="65535" step="1" value="${escapeHtml(
            mailbox.port ?? 993,
          )}"${mailboxBusy ? " disabled" : ""} /></label>
          <label>Username<input type="text" name="username" value="${escapeHtml(
            mailbox.username || "",
          )}" autocomplete="off"${mailboxBusy ? " disabled" : ""} /></label>
          <label>Folder<input type="text" name="folder" value="${escapeHtml(
            mailbox.folder || "INBOX",
          )}" autocomplete="off"${mailboxBusy ? " disabled" : ""} /></label>
          <label class="pile-wide">Password<input type="password" name="password" value="" autocomplete="new-password" placeholder="${
            mailboxConfigured ? "Leave blank to keep the saved password" : "Mailbox password"
          }"${mailboxBusy ? " disabled" : ""} /></label>
        </div>
        <p class="pile-help">If you change the mail server, port, or username, enter the password again before you save.</p>
        <p class="pile-help pile-mailbox-repassword" data-pile-mailbox-repassword${
          needsPasswordNote ? "" : " hidden"
        }>Changing the mail server, port, or username needs the password again. Enter the password before you save.</p>
        <div class="pile-form-actions">
          <button type="submit" class="pile-btn pile-btn-primary"${
            anyBusy ? " disabled" : ""
          }>${mailboxBusy === "save" ? "Saving..." : "Save mailbox login"}</button>
          <button type="button" class="pile-btn pile-btn-danger" data-pile-action="forget-mailbox" ${
            savedKind === "imap" && mailboxConfigured && !anyBusy ? "" : "disabled"
          }>${mailboxBusy === "forget" ? "Forgetting..." : "Forget login"}</button>
        </div>
      </form>`;
  return `${heading}
    ${renderNotice(notice)}
    <form class="pile-settings-form" data-pile-settings-form novalidate>
      <fieldset class="pile-fieldset">
        <legend>Which law</legend>
        <label for="pile-rule-select">Law</label>
        <select id="pile-rule-select" name="rule_id" data-pile-rule-select${
          saving ? " disabled" : ""
        }>
          <option value="">No law — set due dates by hand</option>
          ${
            draft.rule_id && !selectedRule
              ? `<option value="${escapeHtml(draft.rule_id)}" selected>The saved law (not in the list now)</option>`
              : ""
          }
          ${rules
            .map(
              (rule: any) =>
                `<option value="${escapeHtml(rule.id)}" ${
                  draft.rule_id === rule.id ? "selected" : ""
                }>${escapeHtml(
                  `${rule.state ? `${rule.state} — ` : ""}${rule.title || rule.id}`,
                )}</option>`,
            )
            .join("")}
        </select>
        <p class="pile-help">Townlight counts due dates with the law you choose here.</p>
        <div data-pile-rule-details>${renderRuleDetails(selectedRule)}</div>
      </fieldset>
      <fieldset class="pile-fieldset">
        <legend>Closed days</legend>
        <label for="pile-closed-dates">Closed days</label>
        <textarea id="pile-closed-dates" name="closed_dates" rows="3" placeholder="2026-12-25">${escapeHtml(
          draft.closed_dates,
        )}</textarea>
        <p class="pile-help">Add days the office is closed, one YYYY-MM-DD date per line.</p>
      </fieldset>
      <fieldset class="pile-fieldset">
        <legend>After-hours time</legend>
        <label for="pile-after-hours">After-hours time</label>
        <input id="pile-after-hours" name="after_hours_cutoff" type="text" inputmode="numeric" placeholder="17:00" value="${escapeHtml(
          draft.after_hours_cutoff,
        )}" />
        <p class="pile-help">Requests after this local time count as received on the next working day. Leave empty for none.</p>
      </fieldset>
      <fieldset class="pile-fieldset">
        <legend>Only open weekdays</legend>
        <label class="pile-check"><input type="checkbox" name="count_only_open_weekdays" ${
          draft.count_only_open_weekdays ? "checked" : ""
        } /> Only open weekdays</label>
        <p class="pile-help">Skip weekdays on which the office is never open when counting days.</p>
        <div class="pile-weekdays" role="group" aria-label="Open weekdays">${weekdayBoxes}</div>
      </fieldset>
      <fieldset class="pile-fieldset">
        <legend>Records we do not keep</legend>
        <p class="pile-help">List records this town does not keep, with who does keep them. Townlight cannot know a record does not exist; a search shows that.</p>
        <div class="pile-not-kept-list" data-pile-not-kept-list>${
          notKeptRows || `<p class="pile-empty-note">No records listed yet.</p>`
        }</div>
        <button type="button" class="pile-btn pile-btn-small" data-pile-action="add-not-kept">Add a record we do not keep</button>
      </fieldset>
      <div class="pile-form-actions">
        <button type="submit" class="pile-btn pile-btn-primary"${
          anyBusy ? " disabled" : ""
        }>${saving ? "Saving..." : "Save settings"}</button>
        <button type="button" class="pile-btn" data-pile-action="reload-settings"${
          anyBusy ? " disabled" : ""
        }>Reload settings</button>
      </div>
    </form>
    <section class="pile-mailbox" data-pile-texts aria-labelledby="pile-texts-heading"></section>
    <section class="pile-mailbox pile-reuse" data-pile-site aria-labelledby="pile-site-heading"></section>
    <section class="pile-mailbox pile-ai" data-pile-ai aria-labelledby="pile-ai-heading">${renderLocalAI(
      opts.localAI || {},
    )}</section>
    <section class="pile-mailbox" aria-labelledby="pile-mailbox-heading">
      <h3 id="pile-mailbox-heading">Mailbox login</h3>
      <p class="pile-help">Townlight reads new messages only. It never moves, marks, answers, or deletes mail.</p>
      <p class="pile-help">Choose the mail service. Microsoft 365 and Google sign in through your web browser. Other mail servers use a password login; Google needs an app password there. You can also save the emails as .eml files and add them here.</p>
      ${renderNotice(mailboxNotice)}
      ${mailboxStatus}
      ${choices}
      ${renderNotice(opts.signInNotice)}
      ${signInPanel}
      ${providerForm}
    </section>`;
}
