import { createAnswerDesk } from "./pile-answer.ts";
import { createPileClient } from "./pile-client.ts";
import { createWebsiteDesk } from "./pile-website.ts";
import { renderWebsiteLine } from "./pile-website-render.ts";
import {
  addButtonLabel,
  buildImportResultText,
  pilesStillWait,
  computeAddCount,
  draftFromSettings,
  renderLocalAI,
  escapeHtml,
  firstVisitDone,
  NO_LAW_CHOICE,
  pileTakesAnswer,
  renderAddSection,
  renderFilters,
  renderList,
  isOpenRequest,
  isReadingMark,
  renderNotice,
  renderPilePanel,
  renderRequestPanel,
  renderRuleDetails,
  renderSettingsSection,
  renderSetup,
  renderShell,
  renderStats,
  rowAddable,
  rowKey,
  serverView,
} from "./pile-render.ts";

type PileInvoke = (
  command: string,
  args: Record<string, unknown>,
) => Promise<unknown>;

type ViewOptions = {
  isSharedStaff?: () => boolean;
  onWorkRequest?: (
    id: string,
  ) =>
    | Promise<{ ok: boolean; message?: string } | void>
    | { ok: boolean; message?: string }
    | void;
};

type ErrorInfo = { kind: string; message: string; again?: boolean; document?: string };

type Notice = {
  kind?: string;
  message?: string;
  document?: string;
  actionLabel?: string;
  actionAttr?: string;
} | null;

function blankState() {
  return {
    started: false,
    settings: null as any,
    settingsLoading: false,
    settingsError: null as ErrorInfo | null,
    settingsOpen: false,
    settingsSaving: false,
    settingsDraft: null as any,
    settingsDraftBase: null as any,
    settingsNotice: null as Notice,
    lawChoice: "",
    lawNotice: null as Notice,
    lawSaving: false,
    mailboxDraft: null as any,
    mailboxNotice: null as Notice,
    mailboxBusy: "" as "" | "save" | "forget",
    mailboxPassword: "",
    mailboxKind: "imap" as "imap" | "microsoft" | "google",
    signIn: null as null | {
      id: string;
      state: "waiting" | "ready" | "failed";
      signed_in_as?: string;
      message?: string;
      ends_at?: string;
    },
    signInBusy: "" as "" | "start" | "poll" | "use" | "cancel",
    signInNotice: null as Notice,
    localAI: null as any,
    localAILoading: false,
    localAIError: null as ErrorInfo | null,
    localAINotice: null as Notice,
    localAIBusy: false,
    listStale: false,
    list: null as any,
    counts: null as any,
    /** The numbers of the town website from the last list. */
    website: null as any,
    listLoading: false,
    listError: null as ErrorInfo | null,
    filter: "due",
    search: "",
    offset: 0,
    limit: 50,
    detailId: "",
    detail: null as any,
    detailLoading: false,
    detailError: null as ErrorInfo | null,
    detailNotice: null as Notice,
    original: null as any,
    panelRetry: null as null | (() => Promise<void>),
    textOpen: false,
    dueDraft: "",
    dueSaving: false,
    receivedDraft: "",
    receivedSaving: false,
    markBusy: "",
    /** Marks that this person decided since the request was opened. */
    decidedHere: new Set<string>(),
    /** This person decided the pile on the screen since it was opened. */
    pileDecidedHere: false,
    pileId: "",
    pile: null as any,
    pileLoading: false,
    pileError: null as ErrorInfo | null,
    pileNotice: null as Notice,
    pileSaving: false,
    pileTakeOut: new Set<string>(),
    panelMode: null as null | "request" | "pile",
    panelTrigger: null as null | { type: "request" | "pile"; id: string },
    addOpen: false,
    addLoading: false,
    addLoadingText: "",
    addBusy: "" as "" | "read" | "files" | "add" | "discard" | "page",
    addError: null as ErrorInfo | null,
    addNotice: null as Notice,
    addRetry: null as null | (() => Promise<void>),
    importQueue: null as null | {
      batches: File[][];
      nextIndex: number;
      totalFiles: number;
      totalBytes: number;
      activeBatch: number;
    },
    skippedFiles: [] as string[],
    lastImportAction: null as null | { type: "files"; files: any[] } | { type: "mailbox" },
    importData: null as any,
    importChecked: new Map<string, boolean>(),
    importRowsById: new Map<string, any>(),
    importOffset: 0,
    importLimit: 50,
    resultText: "",
    /** An import whose piles still wait. The same call again finishes them. */
    pilesWait: "",
    bannerNotice: null as Notice,
    lastRenderedFilter: "",
  };
}

const GENERAL_ERROR = "Townlight could not complete that step. Try again.";
const UNSAFE_ERROR_WORDS = ["traceback", "exception", "file \"", "sqlalchemy", "http://", "https://"];

/** Show a plain error sentence from the service only when it is short and safe. */
export function safeServiceText(value: unknown): string {
  const text = String(value ?? "").trim();
  if (!text || text.length > 1000) return "";
  if (!/[A-Za-z]/.test(text)) return "";
  if (/[\u0000-\u001f\u007f<>{}`\\]/.test(text)) return "";
  const lower = text.toLowerCase();
  if (UNSAFE_ERROR_WORDS.some((word) => lower.includes(word))) return "";
  return text;
}

function refusalDocument(error: any): string {
  if (!error || typeof error !== "object") return "";
  const value = typeof error.document === "string" ? error.document : error.error?.document;
  return typeof value === "string" ? value : "";
}

function describeError(error: any): ErrorInfo {
  const info = describeErrorPlain(error);
  const document = refusalDocument(error);
  return document ? { ...info, document } : info;
}

function describeErrorPlain(error: any): ErrorInfo {
  if (error && typeof error === "object") {
    const code = String(error.code ?? error.error?.code ?? "");
    const raw = String(
      error.detail ??
        error.error?.message ??
        error.message ??
        (typeof error === "string" ? error : "") ??
        "",
    ).trim();
    const text = safeServiceText(raw) || GENERAL_ERROR;
    // A refusal can end with the title of a document. Its words do not tell what kind of fault it is.
    const lower = (code === "invalid-input" ? code : `${code} ${raw}`).toLowerCase();
    if (
      code === "access-denied" ||
      /access.denied|permission|not allowed|unauthori[sz]ed|forbidden|\b401\b|\b403\b/.test(lower)
    ) {
      return {
        kind: "permission",
        message:
          "You do not have permission to use the request pile. Ask a Townlight administrator for Records staff access.",
      };
    }
    // The step was done or the file was not written. The words of the app say which one.
    if (code === "export-incomplete" || code === "not-finished") {
      return { kind: "error", message: text };
    }
    // Only here can the same press work a moment later: no connection, time limit, 5xx.
    const again = code === "service-unavailable" || code === "not-ready";
    if (code === "conflict" || /\b409\b|changed by someone|conflict/.test(lower)) {
      return { kind: "conflict", message: text };
    }
    if (code === "too-large" || /\b413\b|too large/.test(lower)) {
      return {
        kind: "too-large",
        message: "That file or request is too large. Choose a smaller file or fewer files at once.",
      };
    }
    if (code === "not-found" || /\b404\b/.test(lower)) {
      return { kind: "not-found", message: text };
    }
    if (code === "invalid-input" || /\b400\b|\b422\b/.test(lower)) {
      return { kind: "invalid", message: text };
    }
    if (code === "operation-outcome-unknown" || error.outcome_unknown) {
      return {
        kind: "unknown",
        message: "Townlight could not confirm the result. Reload before trying again.",
        again,
      };
    }
    return { kind: "error", message: text, again };
  }
  const raw = String(error ?? "").trim();
  const text = safeServiceText(raw) || GENERAL_ERROR;
  if (/access|permission|forbidden/i.test(raw)) {
    return {
      kind: "permission",
      message:
        "You do not have permission to use the request pile. Ask a Townlight administrator for Records staff access.",
    };
  }
  if (/conflict|409|changed by someone/i.test(raw)) return { kind: "conflict", message: text };
  if (/too large|413/i.test(raw)) {
    return {
      kind: "too-large",
      message: "That file or request is too large. Choose a smaller file or fewer files at once.",
    };
  }
  return { kind: "error", message: text };
}

function hexFromBuffer(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let hex = "";
  for (let index = 0; index < bytes.length; index += 1) {
    hex += bytes[index].toString(16).padStart(2, "0");
  }
  return hex;
}

async function bytesToBase64(bytes: Uint8Array): Promise<string> {
  const chunk = 0x8000;
  let binary = "";
  for (let index = 0; index < bytes.length; index += chunk) {
    const part = bytes.subarray(index, index + chunk);
    binary += String.fromCharCode.apply(null, Array.from(part) as unknown as number[]);
    // Let the window paint and respond while a large file is read.
    if (index > 0 && index % (chunk * 8) === 0) {
      await new Promise((resolve) => setTimeout(resolve, 0));
    }
  }
  return btoa(binary);
}

async function readFilePayload(file: File): Promise<{ file_name: string; sha256: string; content_base64: string }> {
  const buffer = await file.arrayBuffer();
  if (!globalThis.crypto || !globalThis.crypto.subtle) {
    throw new Error("This computer cannot read files safely. Use the Windows app on a secure connection.");
  }
  const digest = await globalThis.crypto.subtle.digest("SHA-256", buffer);
  await new Promise((resolve) => setTimeout(resolve, 0));
  return {
    file_name: file.name,
    sha256: hexFromBuffer(digest),
    content_base64: await bytesToBase64(new Uint8Array(buffer)),
  };
}

function parseClosedDates(raw: string): { dates: string[]; bad: string | null } {
  const dates: string[] = [];
  for (const line of String(raw || "").split(/\r?\n/)) {
    const value = line.trim();
    if (!value) continue;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return { dates, bad: value };
    const time = Date.parse(`${value}T00:00:00Z`);
    if (!Number.isFinite(time) || new Date(time).toISOString().slice(0, 10) !== value) {
      return { dates, bad: value };
    }
    dates.push(value);
  }
  return { dates, bad: null };
}

function parsePhrases(value: any): string[] {
  if (Array.isArray(value)) return value.map((item) => String(item).trim()).filter(Boolean);
  return String(value || "")
    .split(/[,\n;]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function attrEscape(value: string): string {
  if (typeof CSS !== "undefined" && typeof CSS.escape === "function") return CSS.escape(value);
  return String(value).replace(/["\\]/g, "\\$&");
}

export function createPileView(invoke: PileInvoke, options: ViewOptions = {}) {
  const client = createPileClient(invoke);
  const boundRoots = new WeakSet<Element>();
  let state = blankState();
  let root: HTMLElement | null = null;
  let searchTimer: number | null = null;
  let signInTimer: number | null = null;
  let localAITimer = 0;
  const revisions: Record<string, number> = {};

  /** One check used by every call: a newer call in the same scope wins. */
  function begin(scope: string): number {
    revisions[scope] = (revisions[scope] || 0) + 1;
    return revisions[scope];
  }

  function alive(scope: string, token: number): boolean {
    return revisions[scope] === token;
  }

  const MAX_BATCH_FILES = 200;
  const MAX_BATCH_BYTES = 24 * 1024 * 1024;

  const q = <T extends Element = HTMLElement>(selector: string): T | null =>
    root ? root.querySelector<T>(selector) : null;

  function announce(message: string): void {
    const live = q("[data-pile-live]");
    if (!live) return;
    if (live.textContent === message) {
      live.textContent = `${message}\u200b`;
    } else {
      live.textContent = message;
    }
  }

  function panelHadFocus(): boolean {
    const active = document.activeElement as HTMLElement | null;
    return Boolean(active && active.closest && active.closest("[data-pile-panel]"));
  }

  function focusSelector(selector: string): void {
    const target = q(selector);
    if (target && typeof (target as HTMLElement).focus === "function") {
      (target as HTMLElement).focus({ preventScroll: true });
    }
  }

  /** The number of each request whose details came, also when the clerk is on another one by then. */
  const numbers = new Map<string, string>();

  const desk = createAnswerDesk({
    client,
    q,
    announce,
    describeError,
    openRequest: (id) => openRequestPanel(id, { type: "request", id }),
    openPile: (id) => openPilePanel(id, { type: "pile", id }),
    requestChanged: (id) => {
      void readDetails(id).then((problem) => desk.detailsRead(id, problem));
      pilesChanged();
    },
    readDetails,
    numberOf: (id) => numbers.get(id) || state.list?.items?.find((item: any) => item?.id === id)?.tracking_number || "",
    wordsHash: (id) =>
      state.panelMode === "request" && state.detailId === id ? String(state.detail?.words_sha256 || "") : "",
    isAnswered: (id) => state.panelMode === "request" && state.detailId === id && !isOpenRequest(state.detail),
    listChanged: () => pilesChanged(),
    reloadPile: () => loadPileKeep(state.pileId),
    more: () => site,
  });

  const site = createWebsiteDesk({
    client,
    q,
    announce,
    tell: (message, place = "") => desk.say(message, place),
    describeError,
    draw: () => desk.draw(),
    session: () => desk.session(),
    numberOf: (id) => numbers.get(id) || "",
    detail: () => (state.panelMode === "request" ? state.detail : null),
    adopt: (id, detail) => {
      if (state.panelMode !== "request" || state.detailId !== id) return;
      // A read that is still on its way has older facts.
      detailsRead = Promise.resolve(null);
      state.detail = detail;
      state.detailLoading = false;
      updateListWithItem(detail);
      renderPanelOnly(false);
    },
    readDetails,
    settings: () => state.settings,
    settingsOpen: () => state.settingsOpen,
    adoptSettings: (settings) => {
      if (state.settings && settings?.website) state.settings = { ...state.settings, website: settings.website };
    },
    listChanged: () => pilesChanged(),
    tellAway: (request, kind, message, document) => desk.tellAway(request, kind, message, document),
    canStop: (copyId) => desk.canStop(copyId),
    openStop: (copyId) => desk.openStop(copyId),
    stopAt: (copyId) => desk.stopAt(copyId),
  });

  type SavedUi = { scrollY: number; panelScroll: number; focusSel: string | null } | null;

  function selectorForFocus(active: HTMLElement | null): string | null {
    if (!active || !root || !root.contains(active)) return null;
    if (active.matches("[data-pile-panel]")) return "[data-pile-panel]";
    if (active.id) return `#${attrEscape(active.id)}`;
    if (active.dataset.pileMarkId && active.dataset.pileAction) {
      return `[data-pile-action="${attrEscape(active.dataset.pileAction)}"][data-pile-mark-id="${attrEscape(
        active.dataset.pileMarkId,
      )}"]`;
    }
    if (active.dataset.pileDecision) {
      return `[data-pile-decision="${attrEscape(active.dataset.pileDecision)}"]`;
    }
    if (active.dataset.pileOpenRequest) {
      return `[data-pile-open-request="${attrEscape(active.dataset.pileOpenRequest)}"]`;
    }
    if (active.dataset.pileOpenPile) {
      return `[data-pile-open-pile="${attrEscape(active.dataset.pileOpenPile)}"]`;
    }
    if (active.dataset.pileAction) return `[data-pile-action="${attrEscape(active.dataset.pileAction)}"]`;
    if (active.dataset.pileRetry) return `[data-pile-retry="${attrEscape(active.dataset.pileRetry)}"]`;
    if (active.dataset.pileStat) return `[data-pile-stat="${attrEscape(active.dataset.pileStat)}"]`;
    if (active.matches("[data-pile-website-view]")) return "[data-pile-website-view]";
    if (active.dataset.pileFilter) return `[data-pile-filter="${attrEscape(active.dataset.pileFilter)}"]`;
    if (active.matches("[data-pile-due-input]")) return "[data-pile-due-input]";
    if (active.matches("[data-pile-received-input]")) return "[data-pile-received-input]";
    if (active.matches("[data-pile-search]")) return "[data-pile-search]";
    if (active.matches("[data-pile-takeout]")) {
      return `[data-pile-takeout][value="${attrEscape((active as HTMLInputElement).value)}"]`;
    }
    return null;
  }

  function captureUi(): SavedUi {
    if (!root) return null;
    const panel = q("[data-pile-panel]");
    const active = document.activeElement as HTMLElement | null;
    return {
      scrollY: window.scrollY,
      panelScroll: panel ? panel.scrollTop : 0,
      focusSel: selectorForFocus(active),
    };
  }

  function restoreUi(saved: SavedUi): void {
    // Never pull a person out of a letter to go back to an older place.
    if (!saved || !root || desk.typing()) return;
    window.scrollTo({ top: saved.scrollY });
    const panel = q("[data-pile-panel]");
    if (panel) panel.scrollTop = saved.panelScroll;
    if (saved.focusSel) {
      const target = q(saved.focusSel);
      if (target && typeof (target as HTMLElement).focus === "function") {
        (target as HTMLElement).focus({ preventScroll: true });
      } else if (panel) {
        panel.focus({ preventScroll: true });
      }
    }
  }

  const SETTINGS_FIELDS = [
    { key: "rule_id", label: "Which law" },
    { key: "closed_dates", label: "Closed days" },
    { key: "after_hours_cutoff", label: "After-hours time" },
    { key: "count_only_open_weekdays", label: "Only open weekdays" },
    { key: "open_weekdays", label: "Open weekdays" },
    { key: "not_kept", label: "Records we do not keep" },
  ];

  function normalizeDraft(draft: any): any {
    const d = draft || {};
    return {
      rule_id: String(d.rule_id || ""),
      closed_dates: String(d.closed_dates ?? "")
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean)
        .join("\n"),
      after_hours_cutoff: String(d.after_hours_cutoff || "").trim(),
      count_only_open_weekdays: Boolean(d.count_only_open_weekdays),
      open_weekdays: Array.from(
        new Set((Array.isArray(d.open_weekdays) ? d.open_weekdays : []).map(Number)),
      )
        .filter((day) => Number.isInteger(day))
        .sort((a, b) => a - b)
        .join(","),
      not_kept: (Array.isArray(d.not_kept) ? d.not_kept : [])
        .map((row: any) => ({
          label: String(row?.label || "").trim(),
          phrases: parsePhrases(row?.phrases).join(","),
          kept_by: String(row?.kept_by || "").trim(),
        }))
        .filter((row: any) => row.label || row.phrases || row.kept_by),
    };
  }

  function draftFieldChanged(a: any, b: any, key: string): boolean {
    const na = normalizeDraft(a);
    const nb = normalizeDraft(b);
    return JSON.stringify(na[key]) !== JSON.stringify(nb[key]);
  }

  function describeDraftField(draft: any, key: string, rules: any[] = []): string {
    const d = draft || {};
    const dayNames = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
    if (key === "rule_id") {
      const id = String(d.rule_id || "");
      if (!id) return "no law";
      const rule = rules.find((item: any) => item?.id === id);
      return rule ? `${rule.state ? `${rule.state} — ` : ""}${rule.title || id}` : id;
    }
    if (key === "closed_dates") {
      const dates = String(d.closed_dates ?? "")
        .split(/\r?\n/)
        .map((line: string) => line.trim())
        .filter(Boolean);
      return dates.length ? dates.join(", ") : "none";
    }
    if (key === "after_hours_cutoff") return String(d.after_hours_cutoff || "").trim() || "none";
    if (key === "count_only_open_weekdays") return d.count_only_open_weekdays ? "on" : "off";
    if (key === "open_weekdays") {
      const days = (Array.isArray(d.open_weekdays) ? d.open_weekdays : [])
        .map(Number)
        .sort((a: number, b: number) => a - b);
      return days.length ? days.map((day: number) => dayNames[day] || String(day)).join(", ") : "none";
    }
    if (key === "not_kept") {
      const labels = (Array.isArray(d.not_kept) ? d.not_kept : [])
        .map((row: any) => String(row?.label || "").trim())
        .filter(Boolean);
      return labels.length ? labels.join(", ") : "none";
    }
    return String(d[key] ?? "");
  }

  function rememberSettingsBase(settings: any): void {
    state.settingsDraftBase = draftFromSettings(settings);
  }

  function captureDrafts(): void {
    if (q("[data-pile-settings-form]")) {
      state.settingsDraft = readSettingsDraft();
    }
    if (q("[data-pile-mailbox-form]")) {
      state.mailboxDraft = readMailboxDraft();
      const pass = q<HTMLInputElement>('[data-pile-mailbox-form] [name="password"]');
      if (pass) state.mailboxPassword = pass.value;
    }
  }

  function updateMailboxPasswordNote(): void {
    const note = q<HTMLElement>("[data-pile-mailbox-repassword]");
    if (!note) return;
    const form = q<HTMLFormElement>("[data-pile-mailbox-form]");
    const saved = state.settings?.mailbox || {};
    if (!form || !saved.configured) {
      note.hidden = true;
      return;
    }
    const value = (name: string): string =>
      (form.querySelector(`[name="${name}"]`) as HTMLInputElement | null)?.value ?? "";
    const changed =
      value("host") !== String(saved.host ?? "") ||
      String(value("port")) !== String(saved.port ?? 993) ||
      value("username") !== String(saved.username ?? "");
    note.hidden = !(changed && !state.mailboxPassword);
  }

  function mbText(bytes: number): string {
    const mb = bytes / (1024 * 1024);
    return `${mb.toFixed(mb >= 10 ? 0 : 1)} MB`;
  }

  function splitFileBatches(files: File[]): { batches: File[][]; skipped: string[] } {
    const skipped: string[] = [];
    const kept: File[] = [];
    for (const file of files) {
      if (file.size > MAX_BATCH_BYTES) skipped.push(file.name);
      else kept.push(file);
    }
    const batches: File[][] = [];
    let current: File[] = [];
    let currentBytes = 0;
    for (const file of kept) {
      if (
        current.length >= MAX_BATCH_FILES ||
        (current.length > 0 && currentBytes + file.size > MAX_BATCH_BYTES)
      ) {
        batches.push(current);
        current = [];
        currentBytes = 0;
      }
      current.push(file);
      currentBytes += file.size;
    }
    if (current.length) batches.push(current);
    return { batches, skipped };
  }

  function batchSummary(): any {
    const queue = state.importQueue;
    if (!queue) return null;
    const overFiles = queue.totalFiles > MAX_BATCH_FILES;
    const overBytes = queue.totalBytes > MAX_BATCH_BYTES;
    if (!overFiles && !overBytes) return null;
    const remaining = queue.nextIndex < queue.batches.length ? queue.batches[queue.nextIndex] : null;
    const text = `You chose ${queue.totalFiles} file${queue.totalFiles === 1 ? "" : "s"} (${mbText(
      queue.totalBytes,
    )}). Townlight reads at most ${MAX_BATCH_FILES} files or 24 MB at a time. It will do this in ${
      queue.batches.length
    } go${queue.batches.length === 1 ? "" : "es"}, each with its own preview.`;
    return {
      text,
      actionLabel: remaining
        ? `${queue.nextIndex === 0 ? "Read the first" : "Read the next"} ${remaining.length} file${
            remaining.length === 1 ? "" : "s"
          }${queue.batches.length > 1 ? ` (go ${queue.nextIndex + 1} of ${queue.batches.length})` : ""}`
        : null,
    };
  }

  function renderListRegion(): void {
    const el = q("[data-pile-list]");
    if (!el) return;
    const list = state.list;
    const items = Array.isArray(list?.items) ? list.items.slice() : [];
    const total = Number(list?.total) || 0;
    const today = String(list?.today || "");
    el.innerHTML = renderList({
      loading: state.listLoading,
      error: state.listError,
      permission: state.listError?.kind === "permission",
      items,
      total,
      offset: state.offset,
      limit: state.limit,
      filter: state.filter,
      search: state.search,
      today,
      selectedId: state.panelMode === "request" ? state.detailId : "",
    });
  }

  function renderBanner(): void {
    const el = q("[data-pile-banner]");
    if (!el) return;
    const parts: string[] = [];
    if (state.bannerNotice) parts.push(renderNotice(state.bannerNotice));
    if (state.settings?.problem) {
      parts.push(renderNotice({ kind: "warn", message: state.settings.problem }));
    }
    if (state.settingsError && state.settings?.rule_id && state.settingsError.kind !== "permission") {
      parts.push(
        renderNotice({
          kind: "warn",
          message:
            "Some settings could not be loaded. The list still works, but due dates and new imports may not be correct.",
          actionLabel: "Try again",
          actionAttr: 'data-pile-retry="settings"',
        }),
      );
    } else if (!state.settings && state.settingsError && state.list) {
      parts.push(
        renderNotice({
          kind: state.settingsError.kind === "permission" ? "error" : "warn",
          message:
            state.settingsError.kind === "permission"
              ? state.settingsError.message
              : "Some settings could not be loaded. The list still works, but due dates and new imports may not be correct.",
          document: state.settingsError.kind === "permission" ? state.settingsError.document : undefined,
          actionLabel: state.settingsError.kind === "permission" ? "" : "Try again",
          actionAttr: 'data-pile-retry="settings"',
        }),
      );
    }
    el.innerHTML = parts.join("");
  }

  function setupVisible(): boolean {
    const hasSettings = Boolean(state.settings);
    const needsLaw = hasSettings && !firstVisitDone(state.settings);
    const loadingFirst = !hasSettings && state.settingsLoading;
    const failedWithoutData = !hasSettings && Boolean(state.settingsError);
    return loadingFirst || needsLaw || (failedWithoutData && !state.list);
  }

  function renderSetupRegion(): void {
    const el = q("[data-pile-setup]");
    if (!el) return;
    const showSetup = setupVisible();
    if (!showSetup) {
      el.innerHTML = "";
      return;
    }
    const hasSettings = Boolean(state.settings);
    const loadingFirst = !hasSettings && state.settingsLoading;
    const failedWithoutData = !hasSettings && Boolean(state.settingsError);
    el.innerHTML = renderSetup({
      settings: state.settings,
      loading: loadingFirst,
      error: failedWithoutData ? state.settingsError : null,
      lawChoice: state.lawChoice,
      notice: state.lawNotice,
      busy: state.lawSaving,
    });
  }

  function renderStatsRegion(): void {
    const el = q("[data-pile-stats]");
    if (!el) return;
    el.innerHTML = renderStats(state.counts, state.filter, {
      loading: state.listLoading,
      error: state.listError,
    });
  }

  function renderFiltersRegion(): void {
    const el = q("[data-pile-filters]");
    if (!el) return;
    if (state.lastRenderedFilter !== state.filter || !el.innerHTML) {
      el.innerHTML = renderFilters(state.filter);
      state.lastRenderedFilter = state.filter;
    } else {
      el.querySelectorAll<HTMLButtonElement>("[data-pile-filter]").forEach((button) => {
        const active = button.dataset.pileFilter === state.filter;
        button.classList.toggle("is-active", active);
        button.setAttribute("aria-pressed", String(active));
      });
    }
  }

  function renderWebsiteLineRegion(): void {
    const el = q("[data-pile-website-line]");
    if (!el) return;
    const html = renderWebsiteLine(state.website, state.filter === "answered_you");
    if (el.innerHTML !== html) el.innerHTML = html;
  }

  function renderAddRegion(): void {
    const el = q("[data-pile-add]");
    if (!el) return;
    el.hidden = !state.addOpen;
    if (!state.addOpen) {
      el.innerHTML = "";
      return;
    }
    el.innerHTML = renderAddSection({
      open: state.addOpen,
      settings: state.settings,
      loading: state.addLoading,
      addBusy: state.addBusy,
      loadingText: state.addLoadingText,
      error: state.addError,
      permission: state.addError?.kind === "permission",
      notice: state.addNotice,
      importData: state.importData,
      checked: state.importChecked,
      observedRows: Array.from(state.importRowsById.values()),
      offset: state.importOffset,
      limit: state.importLimit,
      resultText: state.resultText,
      pilesWait: state.pilesWait,
      batch: batchSummary(),
      skippedFiles: state.skippedFiles,
    });
  }

  function renderSettingsRegion(): void {
    const el = q("[data-pile-settings]");
    if (!el) return;
    const held = desk.hold();
    el.hidden = !state.settingsOpen;
    if (!state.settingsOpen) {
      el.innerHTML = "";
      return;
    }
    el.innerHTML = renderSettingsSection({
      open: state.settingsOpen,
      loading: state.settingsLoading && !state.settings,
      error: state.settingsError && !state.settings ? state.settingsError : null,
      permission: state.settingsError?.kind === "permission",
      settings: state.settings,
      draft: state.settingsDraft,
      notice: state.settingsNotice,
      mailboxDraft: state.mailboxDraft,
      mailboxNotice: state.mailboxNotice,
      mailboxBusy: state.mailboxBusy,
      mailboxPassword: state.mailboxPassword,
      mailboxKind: state.mailboxKind,
      signIn: state.signIn,
      signInBusy: state.signInBusy,
      signInNotice: state.signInNotice,
      isSharedStaff: Boolean(options.isSharedStaff?.()),
      localAI: localAIOptions(),
      saving: state.settingsSaving,
      busy: state.settingsSaving,
    });
    if (state.mailboxPassword) {
      const pass = el.querySelector<HTMLInputElement>('[data-pile-mailbox-form] [name="password"]');
      if (pass) pass.value = state.mailboxPassword;
    }
    desk.mount();
    if (held) desk.release(held);
  }

  function localAIOptions(): any {
    return {
      status: state.localAI,
      loading: state.localAILoading,
      error: state.localAIError,
      notice: state.localAINotice,
      busy: state.localAIBusy,
    };
  }

  /** Draws only what changed here, so typed text and focus stay where they are. */
  function renderLocalAIRegion(): void {
    const el = q("[data-pile-ai]");
    if (!el) return;
    const next = document.createElement("div");
    next.innerHTML = renderLocalAI(localAIOptions());
    const oldState = el.querySelector("[data-pile-ai-state]");
    const newState = next.querySelector("[data-pile-ai-state]");
    if (oldState && newState) {
      if (oldState.innerHTML !== newState.innerHTML) oldState.innerHTML = newState.innerHTML;
      newState.innerHTML = oldState.innerHTML;
    }
    if (el.innerHTML === next.innerHTML) return;
    const focused = el.contains(document.activeElement);
    el.innerHTML = next.innerHTML;
    if (focused) focusLocalAI();
  }

  function focusLocalAI(): void {
    (q("[data-pile-ai] button:not([disabled])") || q("#pile-ai-heading"))?.focus({
      preventScroll: true,
    });
  }

  /** The piles changed. Read the list now, or when it is on the screen again. */
  function pilesChanged(): void {
    if (state.settingsOpen || state.addOpen) state.listStale = true;
    else void loadRequests({ keep: true });
  }

  function refreshStaleList(): void {
    if (!state.listStale || state.addOpen) return;
    state.listStale = false;
    void loadRequests({ keep: true });
  }

  function watchLocalAI(): void {
    window.clearTimeout(localAITimer);
    if (!state.localAI?.enabled) return;
    localAITimer = window.setTimeout(
      () => {
        if (root?.isConnected && !state.localAIBusy) void loadLocalAI();
        else watchLocalAI();
      },
      state.settingsOpen ? 5000 : 60000,
    );
  }

  const localAIPhase = (status: any): string =>
    !status?.enabled ? "off" : status.worker_running ? String(status.phase) : "stopped";
  const LOCAL_AI_NEWS: Record<string, string> = {
    downloading: "The local AI is downloading its models.",
    comparing: "The local AI is comparing requests.",
    ready: "The local AI has compared all open requests.",
    problem: "The local AI has a problem. Settings shows the reason.",
    stopped: "The local AI is on, but it is not working now.",
  };

  async function loadLocalAI(): Promise<void> {
    if (state.localAIBusy) return;
    const token = begin("local-ai");
    state.localAILoading = true;
    if (!state.localAI) state.localAIError = null;
    renderLocalAIRegion();
    try {
      const response = await client.getLocalAI();
      if (!alive("local-ai", token)) return;
      const before = state.localAI;
      state.localAI = response || null;
      state.localAIError = null;
      if (before) {
        const phase = localAIPhase(state.localAI);
        if (phase !== localAIPhase(before) && LOCAL_AI_NEWS[phase]) announce(LOCAL_AI_NEWS[phase]);
        if (
          state.localAI?.finished_at !== before.finished_at ||
          state.localAI?.enabled !== before.enabled
        ) {
          pilesChanged();
        }
      }
    } catch (error) {
      if (!alive("local-ai", token)) return;
      state.localAIError = describeError(error);
    } finally {
      if (alive("local-ai", token)) {
        state.localAILoading = false;
        renderLocalAIRegion();
        watchLocalAI();
      }
    }
  }

  async function setLocalAI(enabled: boolean): Promise<void> {
    if (state.localAIBusy) return;
    const token = begin("local-ai");
    let known = true;
    state.localAIBusy = true;
    state.localAINotice = null;
    renderLocalAIRegion();
    try {
      const response = await client.setLocalAI(enabled);
      state.localAI = response || null;
      const said = String(response?.message || "");
      const message =
        said ||
        (enabled
          ? "The local AI is on. The work starts soon."
          : "The local AI is off. Townlight finds repeats with its fixed rules again.");
      state.localAINotice = { kind: said ? "warn" : "success", message };
      announce(message);
      pilesChanged();
    } catch (error) {
      known = false;
      const info = describeError(error);
      state.localAINotice = {
        kind: "error",
        message:
          info.kind === "permission"
            ? "Only a Townlight administrator can turn the local AI on or off."
            : info.message,
        document: info.kind === "permission" ? undefined : info.document,
      };
    } finally {
      state.localAIBusy = false;
      const active = document.activeElement;
      renderLocalAIRegion();
      if (state.settingsOpen && (!active || active === document.body)) focusLocalAI();
      if (known) watchLocalAI();
      else if (alive("local-ai", token)) void loadLocalAI();
    }
  }

  function renderPanelOnly(focusPanel = false): void {
    const host = q("[data-pile-panel-host]");
    if (!host) return;
    const hadFocus = panelHadFocus();
    const onTitle = document.activeElement?.id === "pile-panel-title";
    const held = focusPanel ? null : desk.hold();
    const scroll = focusPanel ? 0 : (q("[data-pile-panel]")?.scrollTop ?? 0);
    if (!state.panelMode) {
      host.innerHTML = "";
      desk.mount();
      return;
    }
    if (state.panelMode === "request") {
      host.innerHTML = renderRequestPanel({
        loading: state.detailLoading,
        error: state.detailError,
        permission: state.detailError?.kind === "permission",
        detail: state.detail,
        settings: state.settings,
        dueDraft: state.dueDraft,
        notice: state.detailNotice,
        today: state.list?.today || "",
        original: state.original,
        dueSaving: state.dueSaving,
        receivedDraft: state.receivedDraft,
        receivedSaving: state.receivedSaving,
        markBusy: state.markBusy,
        decidedHere: state.decidedHere,
        inRun: desk.running(),
        textOpen: state.textOpen,
      });
    } else {
      host.innerHTML = renderPilePanel({
        loading: state.pileLoading,
        error: state.pileError,
        permission: state.pileError?.kind === "permission",
        pile: state.pile,
        notice: state.pileNotice,
        takeOut: state.pileTakeOut,
        today: state.list?.today || "",
        pileSaving: state.pileSaving,
        decidedHere: state.pileDecidedHere,
      });
    }
    desk.mount();
    const panel = q("[data-pile-panel]");
    if (panel && scroll) panel.scrollTop = scroll;
    if (held) desk.release(held);
    else if (onTitle && !focusPanel) q("#pile-panel-title")?.focus({ preventScroll: true });
    else if (focusPanel || hadFocus) panel?.focus({ preventScroll: true });
  }

  function renderAll(): void {
    if (!root) return;
    const ready = firstVisitDone(state.settings);
    const addBtn = q<HTMLButtonElement>('[data-pile-action="add-requests"]');
    if (addBtn) {
      addBtn.disabled = !ready;
      addBtn.title = ready ? "" : "Choose your state's law first.";
    }
    const settingsBtn = q<HTMLButtonElement>('[data-pile-action="toggle-settings"]');
    if (settingsBtn) {
      settingsBtn.setAttribute("aria-expanded", String(state.settingsOpen));
      settingsBtn.classList.toggle("is-active", state.settingsOpen);
    }
    const searchInput = q<HTMLInputElement>("[data-pile-search]");
    if (searchInput && document.activeElement !== searchInput && searchInput.value !== state.search) {
      searchInput.value = state.search;
    }
    const clearBtn = q<HTMLButtonElement>('[data-pile-action="clear-search"]');
    if (clearBtn) clearBtn.hidden = !state.search;
    const work = q("[data-pile-work]");
    if (work) work.hidden = setupVisible() || state.addOpen || state.settingsOpen;
    renderBanner();
    renderSetupRegion();
    renderStatsRegion();
    renderFiltersRegion();
    renderWebsiteLineRegion();
    renderListRegion();
    renderAddRegion();
    renderSettingsRegion();
    renderPanelOnly();
  }

  async function loadSettings(): Promise<void> {
    const token = begin("settings");
    state.settingsLoading = true;
    state.settingsError = null;
    renderAll();
    try {
      const response = await client.getSettings();
      if (!alive("settings", token)) return;
      state.settings = response || {};
      state.settingsError = null;
      if (!state.settingsDraft) state.settingsDraft = draftFromSettings(state.settings);
      rememberSettingsBase(state.settings);
    } catch (error) {
      if (!alive("settings", token)) return;
      state.settingsError = describeError(error);
    } finally {
      if (alive("settings", token)) {
        state.settingsLoading = false;
        renderAll();
      }
    }
  }

  async function loadRequests(opts: { keep?: boolean } = {}): Promise<void> {
    const token = begin("list");
    const filter = state.filter;
    const search = state.search.trim();
    const keep = Boolean(opts.keep && state.list);
    state.listLoading = true;
    state.listError = null;
    if (!keep) state.list = null;
    if (keep) {
      renderStatsRegion();
      q("[data-pile-list] .pile-card")?.setAttribute("aria-busy", "true");
    } else {
      renderAll();
    }
    try {
      const response = await client.listRequests(
        serverView(filter),
        search,
        state.offset,
        state.limit,
      );
      if (!alive("list", token)) return;
      state.list = response || { counts: {}, items: [], total: 0, today: "" };
      if (state.list.counts) state.counts = state.list.counts;
      state.website = state.list.website || null;
      state.listError = null;
    } catch (error) {
      if (!alive("list", token)) return;
      const info = describeError(error);
      if (!(keep && state.list)) state.list = null;
      state.listError = info;
    } finally {
      if (alive("list", token)) {
        state.listLoading = false;
        renderAll();
      }
    }
  }

  async function start(): Promise<void> {
    state.started = true;
    state.settingsLoading = true;
    state.listLoading = true;
    renderAll();
    void loadLocalAI();
    await Promise.all([loadSettings(), loadRequests()]);
  }

  function mergeItemIntoDetail(base: any, item: any): any {
    if (!base) return item || base;
    if (!item || typeof item !== "object") return base;
    const next = { ...base };
    for (const [key, value] of Object.entries(item)) {
      if (value !== undefined) next[key] = value;
    }
    return next;
  }

  function updateListWithItem(item: any): void {
    if (!state.list || !Array.isArray(state.list.items) || !item?.id) return;
    state.list.items = state.list.items.map((existing: any) =>
      existing?.id === item.id ? { ...existing, ...item } : existing,
    );
  }

  function clearOriginal(): void {
    state.original = null;
  }

  const IMAGE_TYPES = new Set(["image/png", "image/jpeg", "image/jpg", "image/gif", "image/webp"]);

  async function openOriginal(): Promise<void> {
    const detail = state.detail;
    if (!detail?.id) return;
    const id = state.detailId;
    const token = begin("original");
    state.original = { loading: true };
    renderPanelOnly(false);
    try {
      const data = await client.getOriginal(id);
      if (!alive("original", token) || state.panelMode !== "request" || state.detailId !== id) return;
      if (!data || typeof data !== "object" || typeof data.content_base64 !== "string") {
        throw new Error("The original file could not be read.");
      }
      const mediaType = String(data.media_type || "application/octet-stream");
      // CSP allows data: pictures, not blob: URLs. Show bytes as a data address.
      const safeType = /^[A-Za-z0-9.+-]+\/[A-Za-z0-9.+-]+$/.test(mediaType)
        ? mediaType
        : "application/octet-stream";
      const url = `data:${safeType};base64,${data.content_base64}`;
      state.original = {
        url,
        fileName: String(data.file_name || "Original file"),
        mediaType,
        kind: IMAGE_TYPES.has(mediaType.toLowerCase()) ? "image" : "file",
      };
      renderPanelOnly(false);
      q("[data-pile-original-host]")?.scrollIntoView({ block: "center" });
    } catch (error) {
      if (!alive("original", token) || state.panelMode !== "request" || state.detailId !== id) return;
      const info = describeError(error);
      state.original = { error: info.message, document: info.document };
      renderPanelOnly(false);
      q("[data-pile-original-host]")?.scrollIntoView({ block: "center" });
    }
  }

  function saveOriginal(): void {
    const original = state.original;
    if (!original?.url) return;
    const anchor = document.createElement("a");
    anchor.href = original.url;
    anchor.download = original.fileName || "request-original";
    anchor.rel = "noopener";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  }

  async function openRequestPanel(
    id: string,
    trigger: { type: "request"; id: string } | null,
  ): Promise<void> {
    begin("detail");
    begin("pile");
    begin("original");
    clearOriginal();
    desk.leave();
    state.panelMode = "request";
    state.detailId = id;
    state.detail = null;
    state.detailError = null;
    state.detailNotice = null;
    state.detailLoading = true;
    state.textOpen = false;
    state.dueDraft = "";
    state.dueSaving = false;
    state.receivedDraft = "";
    state.receivedSaving = false;
    state.markBusy = "";
    state.decidedHere = new Set<string>();
    state.panelRetry = null;
    state.panelTrigger = trigger;
    state.bannerNotice = null;
    renderAll();
    renderPanelOnly(true);
    site.open(id);
    const details = readDetails(id);
    desk.openLetter(id, details);
    await details;
  }

  /** The newest read of the details. An older one waits for it, so nobody goes on with old words. */
  let detailsRead: Promise<ErrorInfo | null> = Promise.resolve(null);

  /** Reads the details of the open request and shows them. Typing, notices and place stay.
   *  It gives the problem, or null. The answer box needs the words that are on the screen. */
  function readDetails(id: string): Promise<ErrorInfo | null> {
    const isOpen = () => state.panelMode === "request" && state.detailId === id;
    const read: Promise<ErrorInfo | null> = (async () => {
      let problem: ErrorInfo | null = null;
      let shown = false;
      try {
        const response = await client.getRequest(id);
        if (response?.tracking_number) numbers.set(id, String(response.tracking_number));
        shown = Boolean(state.detail);
        if (detailsRead !== read) return isOpen() ? detailsRead : null;
        if (!isOpen()) return null;
        if (!response) throw new Error("");
        // The tick was for the words of before.
        if (state.detail && response.words_sha256 !== state.detail.words_sha256) desk.clearTick();
        state.detail = response;
        state.detailError = null;
        updateListWithItem(response);
        site.detailsShown();
        if (!/^[0-9a-f]{64}$/.test(String(response.words_sha256 || ""))) {
          problem = { kind: "error", message: "The Records service did not say which words these are." };
        }
      } catch (error) {
        if (detailsRead !== read) return isOpen() ? detailsRead : null;
        if (!isOpen()) return null;
        problem = describeError(error);
        shown = Boolean(state.detail);
        // A request that is on the screen stays there. The answer box says what is wrong.
        if (!state.detail) state.detailError = problem;
      }
      const ui = shown ? captureUi() : null;
      state.detailLoading = false;
      renderPanelOnly(false);
      restoreUi(ui);
      return problem;
    })();
    detailsRead = read;
    return read;
  }

  /** "Reload request": the details and the answer come new, and the typing stays. */
  async function loadDetailKeep(id: string, keepNotice = false): Promise<void> {
    begin("detail");
    state.detailLoading = true;
    state.detailError = null;
    if (!keepNotice) state.detailNotice = null;
    renderAll();
    const details = readDetails(id);
    desk.refresh(id, "", details);
    const problem = await details;
    if (state.detailId !== id || state.panelMode !== "request") return;
    desk.detailsRead(id, problem);
    if (!keepNotice || !state.detail) return;
    state.detailNotice = problem
      ? {
          kind: "error",
          message: `The request could not be read again. ${problem.message}`,
          document: problem.document,
          actionLabel: "Reload request",
          actionAttr: 'data-pile-action="reload-detail"',
        }
      : { kind: "info", message: "Request reloaded. Your typing is kept." };
    renderPanelOnly(false);
  }

  async function openPilePanel(
    id: string,
    trigger: { type: "pile"; id: string } | null,
  ): Promise<void> {
    const token = begin("pile");
    begin("detail");
    begin("original");
    clearOriginal();
    desk.leave();
    state.panelMode = "pile";
    state.pileId = id;
    state.pile = null;
    state.pileError = null;
    state.pileNotice = null;
    state.pileLoading = true;
    state.pileSaving = false;
    state.pileDecidedHere = false;
    state.pileTakeOut = new Set<string>();
    state.panelRetry = null;
    state.panelTrigger = trigger;
    state.bannerNotice = null;
    renderAll();
    renderPanelOnly(true);
    try {
      const response = await client.getPile(id);
      if (!alive("pile", token) || state.pileId !== id || state.panelMode !== "pile") return;
      state.pile = response || null;
      state.pileError = null;
    } catch (error) {
      if (!alive("pile", token) || state.pileId !== id || state.panelMode !== "pile") return;
      state.pileError = describeError(error);
      state.pile = null;
    } finally {
      if (alive("pile", token) && state.pileId === id && state.panelMode === "pile") {
        state.pileLoading = false;
        renderPanelOnly(false);
        syncPileAnswer();
      }
    }
  }

  /** Shows "One answer for this pile" when a person confirmed the pile as the same request. */
  function syncPileAnswer(): void {
    if (state.panelMode === "pile" && !state.pileError && pileTakesAnswer(state.pile)) {
      desk.showPile(state.pile);
    }
  }

  async function loadPileKeep(id: string): Promise<void> {
    const token = begin("pile");
    const keep = new Set(state.pileTakeOut);
    state.pileLoading = true;
    state.pileError = null;
    renderAll();
    try {
      const response = await client.getPile(id);
      if (!alive("pile", token) || state.pileId !== id || state.panelMode !== "pile") return;
      state.pile = response || null;
      state.pileTakeOut = keep;
      state.pileError = null;
      state.pileNotice = { kind: "info", message: "Pile reloaded. Your choices are kept." };
    } catch (error) {
      if (!alive("pile", token) || state.pileId !== id || state.panelMode !== "pile") return;
      state.pileError = describeError(error);
    } finally {
      if (alive("pile", token) && state.pileId === id && state.panelMode === "pile") {
        state.pileLoading = false;
        renderPanelOnly(false);
        syncPileAnswer();
      }
    }
  }

  function closePanel(): void {
    const trigger = state.panelTrigger;
    begin("detail");
    begin("pile");
    begin("original");
    clearOriginal();
    desk.stopRun();
    desk.leave();
    desk.clearAway();
    state.panelMode = null;
    state.detailId = "";
    state.detail = null;
    state.detailError = null;
    state.detailNotice = null;
    state.detailLoading = false;
    state.dueSaving = false;
    state.markBusy = "";
    state.pileId = "";
    state.pile = null;
    state.pileError = null;
    state.pileNotice = null;
    state.pileLoading = false;
    state.pileSaving = false;
    state.pileTakeOut = new Set();
    state.panelTrigger = null;
    state.panelRetry = null;
    renderAll();
    let target: HTMLElement | null = null;
    if (trigger?.type === "request") {
      target = q(`[data-pile-open-request="${attrEscape(trigger.id)}"]`);
    } else if (trigger?.type === "pile") {
      target = q(`[data-pile-open-pile="${attrEscape(trigger.id)}"]`);
    }
    if (!target) target = q("#pile-search-input");
    target?.focus({ preventScroll: true });
  }

  function updatePanelNotice(notice: Notice): void {
    const el = q("[data-pile-panel-notice]");
    if (el) el.innerHTML = renderNotice(notice);
  }

  async function sendDueDate(dueOn: string | null): Promise<void> {
    if (state.dueSaving || state.receivedSaving || state.markBusy) return;
    const detail = state.detail;
    if (!detail?.id) return;
    const token = begin("detail");
    const id = state.detailId;
    const version = Number(detail.version) || 0;
    const typed = dueOn;
    const ui = captureUi();
    state.dueSaving = true;
    state.panelRetry = null;
    state.detailNotice = null;
    renderPanelOnly(false);
    try {
      const item = await client.setDueDate(detail.id, dueOn, version);
      if (!alive("detail", token) || state.panelMode !== "request" || state.detailId !== id) return;
      state.detail = mergeItemIntoDetail(state.detail, item);
      updateListWithItem(item);
      state.dueDraft = "";
      state.detailNotice = dueOn
        ? { kind: "success", message: "Saved your date for this request." }
        : { kind: "success", message: "The counted date is saved as checked by a person." };
      announce(state.detailNotice.message || "");
      await loadRequests({ keep: true });
      if (!alive("detail", token) || state.panelMode !== "request" || state.detailId !== id) return;
      state.dueSaving = false;
      renderAll();
      restoreUi(ui);
      desk.refresh(id);
    } catch (error) {
      if (!alive("detail", token) || state.panelMode !== "request" || state.detailId !== id) return;
      state.dueSaving = false;
      const info = describeError(error);
      state.dueDraft = typed ?? state.dueDraft;
      if (info.kind === "conflict") {
        state.detailNotice = {
          kind: "conflict",
          message:
            "This request was changed by someone else. Your date is kept. Reload the request to see the new version, then try again.",
          actionLabel: "Reload request",
          actionAttr: 'data-pile-action="reload-detail"',
        };
        state.panelRetry = null;
      } else {
        state.detailNotice = {
          kind: "error",
          message: info.message,
          document: info.document,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-panel-action"',
        };
        state.panelRetry = () => sendDueDate(typed);
      }
      renderPanelOnly(false);
      restoreUi(ui);
    }
  }

  function dueFromInput(): void {
    if (state.dueSaving || state.receivedSaving || state.markBusy) return;
    const input = q<HTMLInputElement>("[data-pile-due-input]");
    const value = (input?.value || state.dueDraft || "").trim();
    state.dueDraft = value;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      state.detailNotice = { kind: "error", message: "Choose a date first." };
      updatePanelNotice(state.detailNotice);
      input?.focus();
      return;
    }
    void sendDueDate(value);
  }

  /** `null` confirms the date on the screen. */
  async function sendReceivedDate(receivedOn: string | null): Promise<void> {
    if (state.dueSaving || state.receivedSaving || state.markBusy) return;
    const detail = state.detail;
    if (!detail?.id) return;
    const token = begin("detail");
    const id = state.detailId;
    const here = () => alive("detail", token) && state.panelMode === "request" && state.detailId === id;
    const ui = captureUi();
    state.receivedSaving = true;
    state.panelRetry = null;
    state.detailNotice = null;
    renderPanelOnly(false);
    try {
      const { notice, ...item } = await client.setReceivedDate(detail.id, receivedOn, Number(detail.version) || 0);
      if (!here()) return;
      // The due date can be counted again. Its explanation is only in the full request.
      const [fresh] = await Promise.all([client.getRequest(id).catch(() => null), loadRequests({ keep: true })]);
      if (!here()) return;
      state.detail = fresh || {
        ...mergeItemIntoDetail(state.detail, item),
        due_explanation: "",
        skipped_days: [],
      };
      updateListWithItem(item);
      state.receivedDraft = "";
      const saved = receivedOn
        ? "Saved your received date for this request."
        : "The received date is saved as checked by a person.";
      const message = [saved, String(notice || "")].filter(Boolean).join(" ");
      state.detailNotice = { kind: notice ? "warn" : "success", message };
      state.receivedSaving = false;
      renderAll();
      restoreUi(ui);
      // "The date is right" is gone now. Keep the focus in this place.
      if (document.activeElement?.matches("[data-pile-panel]")) q("#pile-received-heading")?.focus({ preventScroll: true });
      announce(message);
      desk.refresh(id, message);
    } catch (error) {
      if (!here()) return;
      state.receivedSaving = false;
      const info = describeError(error);
      state.receivedDraft = receivedOn ?? state.receivedDraft;
      if (info.kind === "conflict" && !/answered or closed/.test(info.message)) {
        state.detailNotice = {
          kind: "conflict",
          message:
            "This request was changed by someone else. Your date is kept. Reload the request to see the new version, then try again.",
          actionLabel: "Reload request",
          actionAttr: 'data-pile-action="reload-detail"',
        };
      } else if (info.kind === "conflict") {
        state.detailNotice = {
          kind: "conflict",
          message: info.message,
          document: info.document,
          actionLabel: "Reload request",
          actionAttr: 'data-pile-action="reload-detail"',
        };
      } else {
        state.detailNotice = {
          kind: "error",
          message: info.message,
          document: info.document,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-panel-action"',
        };
        state.panelRetry = () => sendReceivedDate(receivedOn);
      }
      renderPanelOnly(false);
      restoreUi(ui);
    }
  }

  function receivedFromInput(): void {
    if (state.dueSaving || state.receivedSaving || state.markBusy) return;
    const input = q<HTMLInputElement>("[data-pile-received-input]");
    const value = (input?.value || "").trim();
    state.receivedDraft = value;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      state.detailNotice = { kind: "error", message: "Choose a date first." };
      updatePanelNotice(state.detailNotice);
      input?.focus();
      return;
    }
    void sendReceivedDate(value);
  }

  async function decideMark(markId: string, decision: "confirm" | "dismiss"): Promise<void> {
    if (state.markBusy || state.dueSaving || state.receivedSaving) return;
    const id = state.detailId;
    if (state.panelMode !== "request" || !state.detail) return;
    const token = begin("detail");
    const ui = captureUi();
    state.markBusy = `${markId}:${decision}`;
    state.panelRetry = null;
    renderPanelOnly(false);
    try {
      const response = await client.decideMark(markId, decision);
      if (!alive("detail", token) || state.panelMode !== "request" || state.detailId !== id || !state.detail) return;
      state.decidedHere.add(markId);
      const read = decision === "dismiss" && state.detail.marks?.some((mark: any) => mark?.id === markId && isReadingMark(mark));
      const apply = (marks: any[]) =>
        decision === "dismiss"
          ? marks.filter((mark) => mark?.id !== markId)
          : marks.map((mark) =>
              mark?.id === markId
                ? {
                    ...mark,
                    ...(response && typeof response === "object" ? response : {}),
                    state: "confirmed",
                  }
                : mark,
            );
      // A file that was read stays on the open request, so the clerk sees what they decided.
      state.detail.marks = read
        ? state.detail.marks.map((mark: any) => (mark?.id === markId ? { ...mark, state: "dismissed" } : mark))
        : apply(Array.isArray(state.detail.marks) ? state.detail.marks : []);
      if (state.list?.items) {
        state.list.items = state.list.items.map((item: any) =>
          item?.id === id
            ? { ...item, marks: apply(Array.isArray(item.marks) ? item.marks : []) }
            : item,
        );
      }
      state.detailNotice = {
        kind: "success",
        message:
          decision === "confirm"
            ? "Mark confirmed. It stays on this request."
            : read
              ? "You read the file."
              : "Mark dismissed. It left the list.",
      };
      announce(state.detailNotice.message || "");
      // The tick was for the marks of before.
      desk.clearTick();
      await loadRequests({ keep: true });
      if (!alive("detail", token) || state.panelMode !== "request" || state.detailId !== id) return;
      state.markBusy = "";
      renderAll();
      restoreUi(ui);
      desk.refresh(id);
    } catch (error) {
      if (!alive("detail", token) || state.panelMode !== "request" || state.detailId !== id) return;
      state.markBusy = "";
      const info = describeError(error);
      state.detailNotice = {
        kind: "error",
        message: info.message,
        document: info.document,
        actionLabel: "Try again",
        actionAttr: 'data-pile-action="retry-panel-action"',
      };
      state.panelRetry = () => decideMark(markId, decision);
      renderPanelOnly(false);
      restoreUi(ui);
    }
  }

  async function decidePile(decision: "confirm" | "dismiss"): Promise<void> {
    if (state.pileSaving) return;
    const id = state.pileId;
    if (!state.pile) return;
    const token = begin("pile");
    const ui = captureUi();
    const members = Array.isArray(state.pile.members) ? state.pile.members : [];
    const pileState = String(state.pile.state || "pending");
    const pending = pileState !== "confirmed" && pileState !== "dismissed";
    const suggestedIds = members
      .filter((member: any) => member?.state === "suggested")
      .map((member: any) => String(member?.request?.id ?? ""));
    const declaredNew = Number(state.pile.new_members) || 0;
    const decidingNew = !pending && (declaredNew > 0 || suggestedIds.length > 0);
    const checked = Array.from(
      root?.querySelectorAll<HTMLInputElement>("[data-pile-takeout]:checked") || [],
    ).map((input) => input.value);
    const remove = decidingNew
      ? decision === "dismiss"
        ? suggestedIds
        : checked.filter((value) => suggestedIds.includes(value))
      : checked;
    const version = Number(state.pile.version) || 0;
    state.pileSaving = true;
    state.panelRetry = null;
    renderPanelOnly(false);
    try {
      const response = await client.decidePile(id, decision, remove, version);
      if (!alive("pile", token) || state.panelMode !== "pile" || state.pileId !== id) return;
      if (decision === "dismiss" && !decidingNew) {
        begin("detail");
        begin("original");
        desk.leave();
        state.panelMode = null;
        state.pileId = "";
        state.pile = null;
        state.pileTakeOut = new Set();
        state.panelTrigger = null;
        state.pileSaving = false;
        state.bannerNotice = {
          kind: "success",
          message: "Pile separated. These requests stay in the list.",
        };
        announce("Pile separated. These requests stay in the list.");
        await loadRequests({ keep: true });
        renderAll();
        restoreUi(ui);
        focusSelector("#pile-search-input");
        return;
      }
      state.pile =
        response && typeof response === "object"
          ? { ...state.pile, ...response }
          : {
              ...state.pile,
              ...(decidingNew ? {} : { state: decision === "confirm" ? "confirmed" : "dismissed" }),
            };
      state.pileTakeOut = new Set();
      if (!decidingNew) state.pileDecidedHere = true;
      const message = decidingNew
        ? decision === "confirm"
          ? "New requests added to this pile."
          : "New requests were not added."
        : "Pile kept together.";
      state.pileNotice = { kind: "success", message };
      state.bannerNotice = null;
      announce(message);
      await loadRequests({ keep: true });
      if (!alive("pile", token) || state.panelMode !== "pile" || state.pileId !== id) return;
      state.pileSaving = false;
      renderAll();
      restoreUi(ui);
      syncPileAnswer();
    } catch (error) {
      if (!alive("pile", token) || state.panelMode !== "pile" || state.pileId !== id) return;
      state.pileSaving = false;
      const info = describeError(error);
      if (info.kind === "conflict") {
        state.pileNotice = {
          kind: "conflict",
          message:
            "This pile was changed by someone else. Your choices are kept. Reload the pile to see the new version, then try again.",
          actionLabel: "Reload pile",
          actionAttr: 'data-pile-action="reload-pile"',
        };
        state.panelRetry = null;
      } else {
        state.pileNotice = {
          kind: "error",
          message: info.message,
          document: info.document,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-panel-action"',
        };
        state.panelRetry = () => decidePile(decision);
      }
      renderPanelOnly(false);
      restoreUi(ui);
    }
  }

  async function setFilter(filter: string, focusKey: "stat" | "filter" | "website"): Promise<void> {
    if (state.filter === filter) return;
    state.filter = filter;
    state.offset = 0;
    state.bannerNotice = null;
    state.panelRetry = null;
    await loadRequests();
    if (focusKey === "website" && q("[data-pile-website-view]")) {
      focusSelector("[data-pile-website-view]");
      return;
    }
    focusSelector(
      focusKey === "stat" ? `[data-pile-stat="${filter}"]` : `[data-pile-filter="${filter}"]`,
    );
  }

  async function goPage(direction: "prev" | "next"): Promise<void> {
    const total = Number(state.list?.total) || 0;
    if (direction === "prev") {
      state.offset = Math.max(0, state.offset - state.limit);
    } else {
      if (state.offset + state.limit >= total) return;
      state.offset = state.offset + state.limit;
    }
    state.panelRetry = null;
    await loadRequests();
    focusSelector(`[data-pile-page="${direction}"]`);
  }

  async function runSearch(value: string): Promise<void> {
    const next = value.trim();
    if (next === state.search) return;
    state.search = next;
    state.offset = 0;
    state.bannerNotice = null;
    state.panelRetry = null;
    await loadRequests();
    const clearBtn = q<HTMLButtonElement>('[data-pile-action="clear-search"]');
    if (clearBtn) clearBtn.hidden = !state.search;
  }

  function clearSearch(): void {
    if (searchTimer !== null) window.clearTimeout(searchTimer);
    searchTimer = null;
    state.search = "";
    state.offset = 0;
    state.panelRetry = null;
    const input = q<HTMLInputElement>("[data-pile-search]");
    if (input) input.value = "";
    void loadRequests();
    input?.focus();
  }

  function toggleSettings(): void {
    state.settingsOpen = !state.settingsOpen;
    if (state.settingsOpen) {
      state.settingsDraft = state.settings ? draftFromSettings(state.settings) : null;
      if (state.settings) rememberSettingsBase(state.settings);
      state.settingsNotice = null;
      state.mailboxNotice = null;
      state.signInNotice = null;
      state.mailboxDraft = null;
      state.mailboxPassword = "";
      const savedKind = String(state.settings?.mailbox?.kind || "imap");
      state.mailboxKind = savedKind === "microsoft" || savedKind === "google" ? savedKind : "imap";
      if (state.signIn?.state === "waiting" && signInTimer === null) {
        scheduleSignInPoll(state.signIn.id, begin("signin"));
      }
      if (!state.localAIBusy) state.localAINotice = null;
      void loadLocalAI();
      void desk.openTexts();
      site.openSettings();
      if (!state.settings && !state.settingsLoading) {
        void loadSettings().then(() => {
          if (state.settings && !state.settingsDraft) {
            state.settingsDraft = draftFromSettings(state.settings);
            rememberSettingsBase(state.settings);
            renderSettingsRegion();
          }
        });
      }
    } else {
      begin("settings");
      begin("mailbox");
      begin("law");
      begin("signin");
      stopSignInPolling();
      state.settingsSaving = false;
      state.mailboxBusy = "";
      state.signInBusy = "";
      state.lawSaving = false;
      state.mailboxPassword = "";
    }
    renderAll();
    if (state.settingsOpen) {
      focusSelector("#pile-rule-select");
    } else {
      refreshStaleList();
      focusSelector('[data-pile-action="toggle-settings"]');
    }
  }

  function readSettingsDraft(): any {
    const form = q<HTMLFormElement>("[data-pile-settings-form]");
    if (!form) return state.settingsDraft || (state.settings ? draftFromSettings(state.settings) : null);
    const field = (name: string): string =>
      (form.querySelector(`[name="${name}"]`) as HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement | null)
        ?.value ?? "";
    const notKeptRows = Array.from(form.querySelectorAll("[data-not-kept-row]")).map((row) => ({
      label:
        (row.querySelector('[data-not-kept-field="label"]') as HTMLInputElement | null)?.value ?? "",
      phrases:
        (row.querySelector('[data-not-kept-field="phrases"]') as HTMLInputElement | null)?.value ?? "",
      kept_by:
        (row.querySelector('[data-not-kept-field="kept_by"]') as HTMLInputElement | null)?.value ?? "",
    }));
    const weekdays = Array.from(
      form.querySelectorAll<HTMLInputElement>("[data-pile-weekday]:checked"),
    ).map((input) => Number(input.value));
    return {
      rule_id: field("rule_id"),
      closed_dates: field("closed_dates"),
      after_hours_cutoff: field("after_hours_cutoff"),
      count_only_open_weekdays: Boolean(
        (form.querySelector('[name="count_only_open_weekdays"]') as HTMLInputElement | null)?.checked,
      ),
      open_weekdays: weekdays,
      not_kept: notKeptRows,
    };
  }

  function addNotKept(): void {
    const draft = readSettingsDraft();
    if (!draft) return;
    draft.not_kept = [...(draft.not_kept || []), { label: "", phrases: "", kept_by: "" }];
    state.settingsDraft = draft;
    renderSettingsRegion();
    const rows = root?.querySelectorAll("[data-not-kept-row]") || [];
    const last = rows[rows.length - 1]?.querySelector("input");
    (last as HTMLInputElement | null)?.focus();
  }

  function removeNotKept(index: number): void {
    const draft = readSettingsDraft();
    if (!draft) return;
    draft.not_kept = (draft.not_kept || []).filter((_: any, i: number) => i !== index);
    state.settingsDraft = draft;
    renderSettingsRegion();
    focusSelector('[data-pile-action="add-not-kept"]');
  }

  async function saveSettingsFromDraft(prefilled?: any): Promise<void> {
    if (state.settingsSaving || state.mailboxBusy) return;
    captureDrafts();
    const draft = prefilled || readSettingsDraft();
    if (!draft || !state.settings) return;
    state.settingsDraft = draft;
    const ruleId = String(draft.rule_id || "");
    const closed = parseClosedDates(draft.closed_dates);
    if (closed.bad) {
      state.settingsNotice = {
        kind: "error",
        message: "Closed days must be dates like 2026-12-25, one per line.",
      };
      renderSettingsRegion();
      focusSelector("#pile-closed-dates");
      return;
    }
    const cutoff = String(draft.after_hours_cutoff || "").trim();
    if (cutoff && !/^([01]\d|2[0-3]):[0-5]\d$/.test(cutoff)) {
      state.settingsNotice = {
        kind: "error",
        message: "After-hours time must be HH:MM, such as 17:00, or empty for none.",
      };
      renderSettingsRegion();
      focusSelector("#pile-after-hours");
      return;
    }
    const openWeekdays = Array.from(
      new Set((draft.open_weekdays || []).map((day: any) => Number(day))),
    )
      .filter((day) => Number.isInteger(day) && day >= 0 && day <= 6)
      .sort();
    if (draft.count_only_open_weekdays && openWeekdays.length === 0) {
      state.settingsNotice = { kind: "error", message: "Choose at least one open weekday." };
      renderSettingsRegion();
      return;
    }
    const notKept: { label: string; phrases: string[]; kept_by: string }[] = [];
    for (const row of Array.isArray(draft.not_kept) ? draft.not_kept : []) {
      const label = String(row.label || "").trim();
      const phrases = parsePhrases(row.phrases);
      const keptBy = String(row.kept_by || "").trim();
      if (!label && phrases.length === 0 && !keptBy) continue;
      if (!label) {
        state.settingsNotice = {
          kind: "error",
          message: "Each record we do not keep needs a record name.",
        };
        renderSettingsRegion();
        return;
      }
      notKept.push({ label, phrases, kept_by: keptBy });
    }
    const payload = {
      rule_id: ruleId || null,
      after_hours_cutoff: cutoff || null,
      count_only_open_weekdays: Boolean(draft.count_only_open_weekdays),
      open_weekdays: openWeekdays,
      closed_dates: closed.dates,
      not_kept: notKept,
      version: Number(state.settings.version) || 0,
    };
    const token = begin("settings");
    state.settingsSaving = true;
    state.settingsNotice = null;
    renderSettingsRegion();
    try {
      const response = await client.saveSettings(payload);
      if (!alive("settings", token)) return;
      state.settings = response || { ...state.settings, ...payload };
      state.settingsDraft = null;
      rememberSettingsBase(state.settings);
      state.settingsNotice = {
        kind: "success",
        message:
          state.settings.problem
            ? "Settings saved. Townlight did not count due dates. It refreshed the suggestions."
            : !state.settings.rule_id
            ? "Settings saved. No law is chosen, so Townlight removed the due dates that no person checked. It refreshed the suggestions."
            : "Settings saved. Townlight counted due dates again and refreshed the suggestions.",
      };
      state.lawNotice = null;
      announce("Settings saved.");
      await loadRequests();
      if (!alive("settings", token)) return;
      state.settingsSaving = false;
      renderAll();
      renderSettingsRegion();
      focusSelector("#pile-settings-title");
    } catch (error) {
      if (!alive("settings", token)) return;
      const info = describeError(error);
      if (info.kind === "conflict") {
        let fresh: any = null;
        try {
          fresh = await client.getSettings();
        } catch {
          fresh = null;
        }
        if (!alive("settings", token)) return;
        state.settingsSaving = false;
        if (fresh) {
          const base = state.settingsDraftBase || draftFromSettings(state.settings);
          const freshDraft = draftFromSettings(fresh);
          const merged: any = {};
          const both: { field: any; mine: string; theirs: string }[] = [];
          for (const field of SETTINGS_FIELDS) {
            const mineChanged = draftFieldChanged(draft, base, field.key);
            const theirsChanged = draftFieldChanged(freshDraft, base, field.key);
            if (mineChanged && theirsChanged) {
              merged[field.key] = (draft as any)[field.key];
              both.push({
                field,
                mine: describeDraftField(draft, field.key, fresh.rules),
                theirs: describeDraftField(freshDraft, field.key, fresh.rules),
              });
            } else if (mineChanged) {
              merged[field.key] = (draft as any)[field.key];
            } else {
              merged[field.key] = freshDraft[field.key];
            }
          }
          state.settings = fresh;
          state.settingsDraft = merged;
          state.settingsDraftBase = freshDraft;
          state.settingsNotice = {
            kind: "conflict",
            message: both.length
              ? `Settings were changed by someone else. Both you and someone else changed: ${both
                  .map((item) => `${item.field.label} (yours: ${item.mine}; saved now: ${item.theirs})`)
                  .join("; ")}. Your values stay in the form there. Check them, then save again.`
              : "Settings were changed by someone else. Your changes are kept. Other fields now show the saved settings. Check them, then save again.",
          };
        } else {
          state.settingsNotice = {
            kind: "conflict",
            message:
              "These settings were changed by someone else. Your typing is kept. Reload settings to see the new version, then save again.",
            actionLabel: "Reload settings",
            actionAttr: 'data-pile-action="reload-settings"',
          };
        }
      } else {
        state.settingsSaving = false;
        state.settingsNotice = {
          kind: "error",
          message: info.message,
          document: info.document,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-save-settings"',
        };
      }
      renderSettingsRegion();
    }
  }

  async function reloadSettings(): Promise<void> {
    if (state.settingsSaving || state.mailboxBusy) return;
    const token = begin("settings");
    captureDrafts();
    const keepDraft = state.settingsDraft;
    try {
      const response = await client.getSettings();
      if (!alive("settings", token)) return;
      state.settings = response || {};
      state.settingsError = null;
      rememberSettingsBase(state.settings);
      if (keepDraft) {
        state.settingsDraft = keepDraft;
        state.settingsNotice = {
          kind: "info",
          message: "Settings reloaded. Your typing is kept. Save again to apply it.",
        };
      } else {
        state.settingsDraft = response ? draftFromSettings(response) : null;
        state.settingsNotice = { kind: "success", message: "Settings reloaded." };
      }
      state.lawNotice = {
        kind: "info",
        message: "Settings reloaded. Your choice is kept.",
      };
      renderAll();
      if (state.settingsOpen) focusSelector(".pile-notice");
    } catch (error) {
      if (!alive("settings", token)) return;
      const info = describeError(error);
      if (state.settingsOpen) {
        state.settingsNotice = {
          kind: "error",
          message: info.message,
          document: info.document,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="reload-settings"',
        };
      } else {
        state.lawNotice = {
          kind: "error",
          message: info.message,
          document: info.document,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="reload-settings"',
        };
      }
      renderAll();
    }
  }

  async function saveLawFromChoice(): Promise<void> {
    if (state.lawSaving || !state.settings) return;
    const selected = root?.querySelector<HTMLInputElement>("[data-pile-law-form] input[name='rule_id']:checked");
    if (selected && selected.value) state.lawChoice = selected.value;
    if (!state.lawChoice) {
      state.lawNotice = { kind: "error", message: "Choose one law to continue, or choose \"My state is not in this list\"." };
      renderAll();
      const first = q<HTMLInputElement>("[data-pile-law-form] input[name='rule_id']");
      first?.focus();
      return;
    }
    const token = begin("law");
    const noLaw = state.lawChoice === NO_LAW_CHOICE;
    const base = draftFromSettings(state.settings);
    const payload = {
      rule_id: noLaw ? null : state.lawChoice,
      after_hours_cutoff: state.settings.after_hours_cutoff ?? null,
      count_only_open_weekdays: Boolean(base.count_only_open_weekdays),
      open_weekdays: base.open_weekdays,
      closed_dates: Array.isArray(state.settings.closed_dates) ? state.settings.closed_dates : [],
      not_kept: Array.isArray(state.settings.not_kept) ? state.settings.not_kept : [],
      version: Number(state.settings.version) || 0,
    };
    state.lawSaving = true;
    state.lawNotice = null;
    renderAll();
    try {
      const response = await client.saveSettings(payload);
      if (!alive("law", token)) return;
      state.settings = response || { ...state.settings, ...payload };
      state.settingsDraft = null;
      rememberSettingsBase(state.settings);
      state.lawNotice = null;
      state.lawChoice = "";
      state.settingsNotice = noLaw
        ? {
            kind: "success",
            message: "No law chosen. Set each due date by hand.",
          }
        : {
            kind: "success",
            message: "Law saved. Townlight now counts due dates with this law.",
          };
      const rule = (state.settings.rules || []).find((item: any) => item.id === payload.rule_id);
      const text = noLaw
        ? "No law chosen. Set each due date by hand."
        : `Law saved${rule?.law ? `: ${rule.law}` : ""}. Townlight now counts due dates with this law.`;
      announce(text);
      await loadRequests();
      if (!alive("law", token)) return;
      state.lawSaving = false;
      renderAll();
      focusSelector("#pile-search-input");
    } catch (error) {
      if (!alive("law", token)) return;
      const info = describeError(error);
      if (info.kind === "conflict") {
        let fresh: any = null;
        try {
          fresh = await client.getSettings();
        } catch {
          fresh = null;
        }
        if (!alive("law", token)) return;
        if (fresh) {
          const baseDraft = state.settingsDraftBase || draftFromSettings(state.settings);
          const freshDraft = draftFromSettings(fresh);
          const both =
            draftFieldChanged({ ...baseDraft, rule_id: state.lawChoice === NO_LAW_CHOICE ? "" : state.lawChoice }, baseDraft, "rule_id") &&
            draftFieldChanged(freshDraft, baseDraft, "rule_id");
          state.settings = fresh;
          state.settingsDraftBase = freshDraft;
          state.lawNotice = {
            kind: "conflict",
            message: both
              ? `Settings were changed by someone else. Both you and someone else changed: Which law (yours: ${describeDraftField(
                  { rule_id: state.lawChoice === NO_LAW_CHOICE ? "" : state.lawChoice },
                  "rule_id",
                  fresh.rules,
                )}; saved now: ${describeDraftField(freshDraft, "rule_id", fresh.rules)}). Your choice is kept. Check it and save again.`
              : "Settings were changed by someone else. Your choice is kept. Check the other settings and save again.",
            actionLabel: "Save choice again",
            actionAttr: 'data-pile-action="retry-save-law"',
          };
        } else {
          state.lawNotice = {
            kind: "conflict",
            message:
              "These settings were changed by someone else. Your choice is kept. Reload settings to see the new version, then save again.",
            actionLabel: "Reload settings",
            actionAttr: 'data-pile-action="reload-settings"',
          };
        }
      } else {
        state.lawNotice = {
          kind: "error",
          message: info.message,
          document: info.document,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-save-law"',
        };
      }
      state.lawSaving = false;
      renderAll();
    }
  }

  function readMailboxDraft(): any {
    const form = q<HTMLFormElement>("[data-pile-mailbox-form]");
    if (!form) return state.mailboxDraft || {};
    const value = (name: string): string =>
      (form.querySelector(`[name="${name}"]`) as HTMLInputElement | null)?.value ?? "";
    if (form.matches("[data-pile-mailbox-sign-in-form]")) {
      const sharedInput = form.querySelector<HTMLInputElement>('[name="shared"]');
      return {
        ...(state.mailboxDraft || {}),
        kind: state.mailboxKind,
        client_id: value("client_id"),
        tenant_id: form.querySelector('[name="tenant_id"]') ? value("tenant_id") : null,
        client_secret: value("client_secret"),
        address: value("address"),
        shared: sharedInput ? sharedInput.checked : false,
        folder: value("folder") || "Inbox",
        read_from: value("read_from"),
      };
    }
    return {
      ...(state.mailboxDraft || {}),
      host: value("host"),
      port: value("port"),
      username: value("username"),
      folder: value("folder"),
    };
  }

  function stopSignInPolling(): void {
    if (signInTimer !== null) window.clearTimeout(signInTimer);
    signInTimer = null;
  }

  function scheduleSignInPoll(id: string, token: number): void {
    stopSignInPolling();
    signInTimer = window.setTimeout(() => {
      signInTimer = null;
      void pollMailboxSignIn(id, token);
    }, 1000);
  }

  async function pollMailboxSignIn(id: string, token: number): Promise<void> {
    if (!alive("signin", token) || !state.signIn || state.signIn.id !== id) return;
    try {
      const answer = await client.getMailboxSignIn(id);
      if (!alive("signin", token) || !state.signIn || state.signIn.id !== id) return;
      const nextState = String(answer?.state || "");
      if (nextState !== "waiting" && nextState !== "ready" && nextState !== "failed") {
        throw new Error("Townlight did not understand the answer from the sign-in service.");
      }
      const changed =
        nextState !== state.signIn.state ||
        String(answer?.signed_in_as || "") !== String(state.signIn.signed_in_as || "") ||
        String(answer?.message || "") !== String(state.signIn.message || "") ||
        String(answer?.ends_at || "") !== String(state.signIn.ends_at || "");
      state.signIn = {
        ...state.signIn,
        state: nextState,
        signed_in_as: String(answer?.signed_in_as || ""),
        message: String(answer?.message || ""),
        ends_at: String(answer?.ends_at || ""),
      };
      if (changed && state.settingsOpen && state.settings) renderSettingsRegion();
      if (nextState === "waiting") {
        if (state.settingsOpen) scheduleSignInPoll(id, token);
        return;
      }
      stopSignInPolling();
      if (nextState === "ready") announce("The mailbox sign-in is ready.");
    } catch (error: any) {
      if (!alive("signin", token) || !state.signIn || state.signIn.id !== id) return;
      stopSignInPolling();
      const info = describeError(error);
      state.signIn = null;
      state.signInBusy = "";
      state.signInNotice = { kind: "error", message: info.message || "This sign-in is not open any more. Sign in again." };
      if (state.settingsOpen && state.settings) renderSettingsRegion();
    }
  }

  async function startMailboxSignIn(prefill?: any): Promise<void> {
    if (state.mailboxBusy || state.signInBusy || state.settingsSaving) return;
    if (options.isSharedStaff?.()) {
      state.signInNotice = { kind: "error", message: "Do the mailbox sign-in on the city host PC." };
      if (state.settingsOpen && state.settings) renderSettingsRegion();
      return;
    }
    captureDrafts();
    const draft = prefill || readMailboxDraft();
    state.mailboxDraft = draft;
    const kind = draft.kind === "google" ? "google" : draft.kind === "microsoft" ? "microsoft" : "";
    if (!kind) return;
    // A new try replaces a finished (failed) one; a waiting or ready one is never dropped here.
    if (state.signIn && state.signIn.state === "failed") state.signIn = null;
    const clientId = String(draft.client_id || "").trim();
    const tenantId = String(draft.tenant_id || "").trim();
    const address = String(draft.address || "").trim();
    const folder = String(draft.folder || "").trim() || "Inbox";
    const readFrom = String(draft.read_from || "").trim();
    const clientSecret = String(draft.client_secret || "");
    const missing = !clientId
      ? "Enter the Application (client) ID."
      : kind === "microsoft" && !tenantId
      ? "Enter the Directory (tenant) ID."
      : !address
      ? "Enter the mailbox address."
      : "";
    if (missing) {
      state.signInNotice = { kind: "error", message: missing };
      if (state.settingsOpen && state.settings) renderSettingsRegion();
      return;
    }
    const token = begin("signin");
    state.signInBusy = "start";
    state.signInNotice = null;
    if (state.settingsOpen && state.settings) renderSettingsRegion();
    let started: any = null;
    try {
      started = await client.startMailboxSignIn({
        kind,
        client_id: clientId,
        tenant_id: kind === "microsoft" ? tenantId : null,
        client_secret: kind === "google" && clientSecret ? clientSecret : null,
        address,
        shared: kind === "microsoft" ? Boolean(draft.shared) : false,
        folder,
        read_from: readFrom || null,
      });
      if (!alive("signin", token)) return;
      const id = String(started?.id || "");
      const openUrl = String(started?.open_url || "");
      if (!id || !openUrl) throw new Error("Townlight did not receive the browser sign-in address. Try again.");
      state.signInBusy = "";
      state.signIn = { id, state: "waiting", ends_at: String(started?.ends_at || "") };
      // Keep the browser address only for the one call; it carries state and nonce.
      if (state.mailboxDraft && "client_secret" in state.mailboxDraft) {
        state.mailboxDraft = { ...state.mailboxDraft, client_secret: "" };
      }
      if (state.settingsOpen && state.settings) renderSettingsRegion();
      try {
        await client.openMailSignInBrowser(openUrl);
      } catch (openError: any) {
        if (!alive("signin", token)) return;
        stopSignInPolling();
        try {
          await client.cancelMailboxSignIn(id);
        } catch {
          // The sign-in ends by itself when the program closes or after 10 minutes.
        }
        if (!alive("signin", token)) return;
        state.signIn = null;
        state.signInNotice = {
          kind: "error",
          message: describeError(openError).message || "Townlight could not open the web browser. Try again.",
        };
        if (state.settingsOpen && state.settings) renderSettingsRegion();
        return;
      }
      if (state.settingsOpen && state.settings) scheduleSignInPoll(id, token);
      announce("Your web browser is open.");
    } catch (error: any) {
      if (!alive("signin", token)) return;
      state.signInBusy = "";
      const info = describeError(error);
      state.signInNotice = { kind: info.kind === "conflict" ? "conflict" : "error", message: info.message };
      if (state.settingsOpen && state.settings) renderSettingsRegion();
    }
  }

  async function signInAgain(): Promise<void> {
    if (state.mailboxBusy || state.signInBusy || state.settingsSaving) return;
    const saved = state.settings?.mailbox || {};
    const kind = saved.kind === "google" ? "google" : "microsoft";
    state.mailboxKind = kind;
    await startMailboxSignIn({
      kind,
      client_id: String(saved.client_id || ""),
      tenant_id: String(saved.tenant_id || ""),
      client_secret: "",
      address: String(saved.address || ""),
      shared: Boolean(saved.shared),
      folder: String(saved.folder || "Inbox"),
      read_from: "",
    });
  }

  async function useMailboxSignIn(): Promise<void> {
    if (!state.signIn || state.signIn.state !== "ready" || state.signInBusy || state.mailboxBusy) return;
    const token = begin("signin");
    const id = state.signIn.id;
    state.signInBusy = "use";
    state.signInNotice = null;
    if (state.settingsOpen && state.settings) renderSettingsRegion();
    try {
      const response = await client.useMailboxSignIn(id, Number(state.settings?.version) || 0);
      if (!alive("signin", token)) return;
      stopSignInPolling();
      state.settings = { ...state.settings, mailbox: response };
      state.signIn = null;
      state.signInBusy = "";
      state.mailboxDraft = null;
      state.mailboxNotice = { kind: "success", message: "Mailbox login saved. Townlight reads new messages only." };
      announce("Mailbox login saved.");
      renderAll();
      if (state.settingsOpen) renderSettingsRegion();
    } catch (error: any) {
      if (!alive("signin", token)) return;
      state.signInBusy = "";
      const info = describeError(error);
      if (info.kind === "conflict") {
        state.signInNotice = {
          kind: "conflict",
          message: "The settings were changed by someone else. Reload and try again.",
        };
      } else {
        state.signIn = null;
        state.signInNotice = { kind: "error", message: info.message };
      }
      if (state.settingsOpen && state.settings) renderSettingsRegion();
    }
  }

  async function cancelMailboxSignIn(): Promise<void> {
    if (state.signInBusy === "use" || state.mailboxBusy || state.settingsSaving) return;
    const id = state.signIn?.id;
    const wasFailed = state.signIn?.state === "failed";
    const token = begin("signin");
    stopSignInPolling();
    state.signInBusy = "cancel";
    if (state.settingsOpen && state.settings) renderSettingsRegion();
    try {
      if (id) await client.cancelMailboxSignIn(id);
    } catch {
      // Not open any more is the same as cancelled for the screen.
    }
    if (!alive("signin", token)) return;
    state.signIn = null;
    state.signInBusy = "";
    if (wasFailed) {
      state.signInNotice = null;
    } else {
      state.signInNotice = { kind: "info", message: "The sign-in was not finished. Nothing was changed." };
      announce("The sign-in was not finished.");
    }
    if (state.settingsOpen && state.settings) renderSettingsRegion();
  }

  async function saveMailboxFromForm(): Promise<void> {
    if (state.mailboxBusy || state.settingsSaving) return;
    const form = q<HTMLFormElement>("[data-pile-mailbox-form]");
    if (!form) return;
    captureDrafts();
    const draft = readMailboxDraft();
    state.mailboxDraft = draft;
    const passwordInput = form.querySelector<HTMLInputElement>('[name="password"]');
    const password = passwordInput?.value || state.mailboxPassword || "";
    state.mailboxPassword = password;
    const host = String(draft.host || "").trim();
    const port = Number(draft.port);
    const username = String(draft.username || "").trim();
    const folder = String(draft.folder || "").trim() || "INBOX";
    if (!host) {
      state.mailboxNotice = { kind: "error", message: "Enter the mail server host." };
      renderSettingsRegion();
      focusSelector('[data-pile-mailbox-form] [name="host"]');
      return;
    }
    if (!Number.isInteger(port) || port < 1 || port > 65535) {
      state.mailboxNotice = { kind: "error", message: "Enter a port number from 1 to 65535." };
      renderSettingsRegion();
      focusSelector('[data-pile-mailbox-form] [name="port"]');
      return;
    }
    if (!username) {
      state.mailboxNotice = { kind: "error", message: "Enter the mailbox username." };
      renderSettingsRegion();
      focusSelector('[data-pile-mailbox-form] [name="username"]');
      return;
    }
    const saved = state.settings?.mailbox || {};
    const changedConnection =
      Boolean(saved.configured) &&
      (host !== String(saved.host ?? "") ||
        port !== Number(saved.port ?? 993) ||
        username !== String(saved.username ?? ""));
    if (changedConnection && !password) {
      state.mailboxNotice = {
        kind: "error",
        message: "Enter the password again because the mail server, port, or username changed.",
      };
      renderSettingsRegion();
      focusSelector('[data-pile-mailbox-form] [name="password"]');
      return;
    }
    if (!saved.configured && !password) {
      state.mailboxNotice = { kind: "error", message: "Enter the mailbox password." };
      renderSettingsRegion();
      focusSelector('[data-pile-mailbox-form] [name="password"]');
      return;
    }
    const token = begin("mailbox");
    state.mailboxBusy = "save";
    state.mailboxNotice = null;
    renderSettingsRegion();
    try {
      const response = await client.saveMailbox({
        host,
        port,
        username,
        folder,
        password: password ? password : null,
      });
      if (!alive("mailbox", token)) return;
      state.settings = { ...state.settings, mailbox: response };
      state.mailboxDraft = null;
      state.mailboxPassword = "";
      state.mailboxBusy = "";
      state.mailboxKind = "imap";
      stopSignInPolling();
      state.signIn = null;
      state.signInBusy = "";
      state.mailboxNotice = {
        kind: "success",
        message: password
          ? "Mailbox login saved. Townlight reads new messages only."
          : "Mailbox login saved. The saved password is kept. Townlight reads new messages only.",
      };
      announce("Mailbox login saved.");
      renderAll();
      renderSettingsRegion();
    } catch (error) {
      if (!alive("mailbox", token)) return;
      state.mailboxBusy = "";
      const info = describeError(error);
      state.mailboxDraft = { host, port, username, folder };
      state.mailboxNotice = {
        kind: info.kind === "conflict" ? "conflict" : "error",
        message:
          info.kind === "conflict"
            ? "The mailbox login was changed by someone else. Your typing is kept. Check the fields and try again."
            : info.message,
        document: info.kind === "conflict" ? undefined : info.document,
        actionLabel: "Try again",
        actionAttr: 'data-pile-action="retry-save-mailbox"',
      };
      renderSettingsRegion();
    }
  }

  async function forgetMailbox(): Promise<void> {
    if (state.mailboxBusy || state.settingsSaving) return;
    captureDrafts();
    const token = begin("mailbox");
    state.mailboxBusy = "forget";
    state.mailboxNotice = null;
    renderSettingsRegion();
    try {
      const response = await client.forgetMailbox();
      if (!alive("mailbox", token)) return;
      const rawMailbox = response && typeof response === "object" ? (response as any) : null;
      const serverMessage = rawMailbox && typeof rawMailbox.message === "string" ? rawMailbox.message.trim() : "";
      if (rawMailbox) {
        const view = { ...rawMailbox };
        delete view.message;
        state.settings = { ...state.settings, mailbox: view };
      } else {
        state.settings = { ...state.settings, mailbox: { ...state.settings?.mailbox, configured: false } };
      }
      state.mailboxDraft = null;
      state.mailboxPassword = "";
      state.mailboxBusy = "";
      stopSignInPolling();
      state.signIn = null;
      state.signInBusy = "";
      state.mailboxNotice = {
        kind: "success",
        message: serverMessage || "Mailbox login forgotten. No mail was changed.",
      };
      announce("Mailbox login forgotten.");
      renderAll();
      renderSettingsRegion();
    } catch (error) {
      if (!alive("mailbox", token)) return;
      state.mailboxBusy = "";
      const info = describeError(error);
      state.mailboxNotice = {
        kind: "error",
        message: info.message,
        document: info.document,
        actionLabel: "Try again",
        actionAttr: 'data-pile-action="forget-mailbox"',
      };
      renderSettingsRegion();
    }
  }

  function openAdd(): void {
    if (!firstVisitDone(state.settings)) {
      announce("Choose your state's law before adding requests.");
      return;
    }
    begin("import");
    if (state.settingsOpen) {
      begin("settings");
      begin("mailbox");
      begin("law");
    }
    state.addOpen = true;
    state.addLoading = false;
    state.addBusy = "";
    state.addError = null;
    state.addNotice = null;
    state.resultText = "";
    state.importData = null;
    state.importChecked = new Map();
    state.importRowsById = new Map();
    state.importOffset = 0;
    state.importLimit = 50;
    state.importQueue = null;
    state.skippedFiles = [];
    state.lastImportAction = null;
    state.addRetry = null;
    state.bannerNotice = null;
    state.settingsOpen = false;
    state.settingsSaving = false;
    state.mailboxBusy = "";
    state.lawSaving = false;
    state.mailboxPassword = "";
    renderAll();
    focusSelector("#pile-file-input");
  }

  function closeAdd(): void {
    begin("import");
    state.addOpen = false;
    state.addLoading = false;
    state.addBusy = "";
    state.addError = null;
    state.addNotice = null;
    state.importData = null;
    state.importChecked = new Map();
    state.importRowsById = new Map();
    state.importQueue = null;
    state.skippedFiles = [];
    state.resultText = "";
    state.lastImportAction = null;
    state.addRetry = null;
    renderAll();
    refreshStaleList();
    focusSelector('[data-pile-action="add-requests"]');
  }

  function rememberImportRows(importData: any): void {
    if (!importData || !Array.isArray(importData.rows)) return;
    for (const row of importData.rows) {
      state.importRowsById.set(rowKey(row), row);
    }
  }

  function adoptImportPageSize(importData: any): void {
    const rows = Array.isArray(importData?.rows) ? importData.rows : [];
    if (rows.length > 0) state.importLimit = Math.max(1, Math.min(1000, rows.length));
  }

  async function ensureImportRows(token: number): Promise<void> {
    if (!state.importData?.id) return;
    const rows = Array.isArray(state.importData.rows) ? state.importData.rows : null;
    const total = Number(state.importData.total) || 0;
    if ((!rows || (rows.length === 0 && total > 0)) && (total > 0 || !rows)) {
      try {
        const page = await client.getImport(state.importData.id, 0, state.importLimit);
        if (!alive("import", token)) return;
        if (page && typeof page === "object") {
          state.importData = { ...state.importData, ...page };
          state.importOffset = 0;
          adoptImportPageSize(state.importData);
          rememberImportRows(state.importData);
        }
      } catch {
        // Keep the import preview that the service already returned.
      }
    } else {
      rememberImportRows(state.importData);
    }
  }

  async function runImport(
    action: { type: "files"; files: any[] } | { type: "mailbox" },
    loadingText: string,
    busyKind: "files" | "read" = action.type === "mailbox" ? "read" : "files",
    token = begin("import"),
  ): Promise<void> {
    state.lastImportAction = action;
    state.addLoading = true;
    state.addBusy = busyKind;
    state.addLoadingText = loadingText;
    state.addError = null;
    state.addNotice = null;
    state.importData = null;
    state.importChecked = new Map();
    state.importRowsById = new Map();
    state.importOffset = 0;
    state.resultText = "";
    state.addRetry = () => runImport(action, loadingText, busyKind);
    renderAll();
    try {
      const response =
        action.type === "files" ? await client.createImport(action.files, null) : await client.readMailbox();
      if (!alive("import", token)) return;
      state.importData = response || null;
      state.importOffset = 0;
      adoptImportPageSize(state.importData);
      await ensureImportRows(token);
      if (!alive("import", token)) return;
    } catch (error) {
      if (!alive("import", token)) return;
      state.addError = describeError(error);
      if (state.addError.kind === "conflict") {
        state.addError = {
          kind: "conflict",
          message: "This import changed by someone else. Reload and try again.",
        };
      }
    } finally {
      if (alive("import", token)) {
        state.addLoading = false;
        state.addBusy = "";
        renderAll();
        if (state.importData) {
          const counts = state.importData.counts || {};
          announce(
            `Preview ready. ${Number(counts.ready) || 0} ready, ${Number(counts.problem) || 0} with a problem, ${Number(
              counts.already_here,
            ) || 0} already here.`,
          );
          focusSelector('[data-pile-action="add-import"], #pile-file-input');
        }
      }
    }
  }

  async function readFileBatch(batch: File[], batchLabel: string): Promise<void> {
    const token = begin("import");
    state.addOpen = true;
    state.addLoading = true;
    state.addBusy = "files";
    state.addLoadingText = `Reading ${batch.length} file${batch.length === 1 ? "" : "s"}${batchLabel}…`;
    state.addError = null;
    state.addNotice = null;
    state.importData = null;
    state.importChecked = new Map();
    state.importRowsById = new Map();
    state.importOffset = 0;
    state.resultText = "";
    state.addRetry = () => readFileBatch(batch, batchLabel);
    renderAll();
    try {
      const payloads = [];
      for (let index = 0; index < batch.length; index += 1) {
        if (!alive("import", token)) return;
        const text = `Reading file ${index + 1} of ${batch.length}${batchLabel}…`;
        state.addLoadingText = text;
        const status = q("[data-pile-add] .pile-state-inline p");
        if (status) status.textContent = text;
        await new Promise((resolve) => setTimeout(resolve, 0));
        payloads.push(await readFilePayload(batch[index]));
      }
      if (!alive("import", token)) return;
      await runImport({ type: "files", files: payloads }, "Reading requests…", "files", token);
    } catch (error) {
      if (!alive("import", token)) return;
      state.addError = describeError(error);
      state.addLoading = false;
      state.addBusy = "";
      state.addRetry = () => readFileBatch(batch, batchLabel);
      renderAll();
    }
  }

  function startNextBatch(): void {
    const queue = state.importQueue;
    if (!queue || state.addLoading) return;
    if (queue.nextIndex >= queue.batches.length) {
      state.importQueue = null;
      renderAddRegion();
      return;
    }
    const batch = queue.batches[queue.nextIndex];
    const label = queue.batches.length > 1 ? ` (go ${queue.nextIndex + 1} of ${queue.batches.length})` : "";
    queue.nextIndex += 1;
    void readFileBatch(batch, label);
  }

  function advanceQueue(): void {
    const queue = state.importQueue;
    if (!queue) return;
    if (queue.nextIndex < queue.batches.length) {
      startNextBatch();
    } else {
      state.importQueue = null;
    }
  }

  async function readFiles(files: FileList | File[] | null): Promise<void> {
    if (state.addLoading) return;
    const list = Array.from(files || []);
    if (list.length === 0) return;
    state.addOpen = true;
    state.addError = null;
    state.addNotice = null;
    state.resultText = "";
    state.importData = null;
    state.importChecked = new Map();
    state.importRowsById = new Map();
    state.importOffset = 0;
    state.addRetry = null;
    const { batches, skipped } = splitFileBatches(list);
    state.skippedFiles = skipped;
    const totalBytes = list.reduce((sum, file) => sum + (Number(file.size) || 0), 0);
    const keptFiles = batches.flat();
    const keptBytes = keptFiles.reduce((sum, file) => sum + (Number(file.size) || 0), 0);
    const overLimit = keptFiles.length > MAX_BATCH_FILES || keptBytes > MAX_BATCH_BYTES;
    if (batches.length === 0) {
      state.importQueue = null;
      state.addLoading = false;
      state.addBusy = "";
      renderAll();
      return;
    }
    if (overLimit || batches.length > 1) {
      state.importQueue = {
        batches,
        nextIndex: 0,
        totalFiles: list.length,
        totalBytes,
        activeBatch: -1,
      };
      state.addLoading = false;
      state.addBusy = "";
      renderAll();
      return;
    }
    state.importQueue = null;
    void readFileBatch(batches[0], "");
  }

  async function readMailbox(): Promise<void> {
    if (state.addLoading) return;
    state.addOpen = true;
    await runImport({ type: "mailbox" }, "Reading the mailbox for new messages…", "read");
  }

  async function fetchImportPage(offset: number): Promise<void> {
    if (state.addLoading || !state.importData?.id) return;
    const token = begin("import");
    state.addLoading = true;
    state.addBusy = "page";
    state.addLoadingText = "Loading preview rows…";
    state.addError = null;
    renderAll();
    try {
      const page = await client.getImport(state.importData.id, offset, state.importLimit);
      if (!alive("import", token)) return;
      if (page && typeof page === "object") {
        state.importData = { ...state.importData, ...page };
        state.importOffset = offset;
        rememberImportRows(state.importData);
      }
    } catch (error) {
      if (!alive("import", token)) return;
      state.addError = describeError(error);
      state.addRetry = () => fetchImportPage(offset);
    } finally {
      if (alive("import", token)) {
        state.addLoading = false;
        state.addBusy = "";
        renderAll();
        focusSelector(offset > 0 ? '[data-pile-import-page="next"]' : '[data-pile-import-page="prev"]');
      }
    }
  }

  function updateAddControls(): void {
    const rows =
      state.importRowsById.size > 0
        ? Array.from(state.importRowsById.values())
        : state.importData?.rows || [];
    const count = computeAddCount(rows, state.importChecked, Number(state.importData?.counts?.ready) || 0);
    const button = q<HTMLButtonElement>('[data-pile-action="add-import"]');
    if (button) {
      button.textContent = state.addBusy === "add" ? "Adding..." : addButtonLabel(count);
      button.disabled = count === 0 || state.addLoading;
    }
  }

  /** With `again`, the import that is already added: it makes no new request, it finishes the piles. */
  async function addImport(again = ""): Promise<void> {
    const id = again || state.importData?.id;
    if (state.addLoading || !id) return;
    const leaveOut: string[] = [];
    for (const [key, row] of again ? [] : state.importRowsById.entries()) {
      if (!rowAddable(row)) continue;
      if (state.importChecked.get(key) === false) leaveOut.push(key);
    }
    const token = begin("import");
    state.addLoading = true;
    state.addBusy = "add";
    state.addLoadingText = again ? "Finishing the piles…" : "Adding requests to the pile…";
    state.addError = null;
    state.addNotice = null;
    state.addRetry = null;
    renderAll();
    try {
      const result = await client.addImport(id, leaveOut);
      if (!alive("import", token)) return;
      state.pilesWait = pilesStillWait(result) ? id : "";
      state.resultText = !again
        ? buildImportResultText(result)
        : state.pilesWait
        ? String(result.message)
        : "The piles are finished.";
      state.importData = null;
      state.importChecked = new Map();
      state.importRowsById = new Map();
      state.lastImportAction = null;
      state.addNotice = null;
      state.addLoading = false;
      state.addBusy = "";
      announce(state.resultText);
      await loadRequests();
      if (!alive("import", token)) return;
      renderAll();
      focusSelector(".pile-result");
      advanceQueue();
    } catch (error) {
      if (!alive("import", token)) return;
      state.addLoading = false;
      state.addBusy = "";
      const info = describeError(error);
      if (info.kind === "conflict" && !again) {
        state.addError = {
          kind: "conflict",
          message: "This import was changed by someone else. Reload the preview and try again.",
        };
        state.addRetry = () => fetchImportPage(state.importOffset);
      } else {
        state.addError = info;
        state.addRetry = () => addImport(again);
      }
      renderAll();
    }
  }

  async function discardImport(): Promise<void> {
    if (state.addLoading || !state.importData?.id) return;
    const token = begin("import");
    state.addLoading = true;
    state.addBusy = "discard";
    state.addLoadingText = "Discarding preview…";
    state.addError = null;
    state.addNotice = null;
    state.addRetry = null;
    renderAll();
    try {
      await client.discardImport(state.importData.id);
      if (!alive("import", token)) return;
      state.importData = null;
      state.importChecked = new Map();
      state.importRowsById = new Map();
      state.resultText = "";
      state.lastImportAction = null;
      state.addLoading = false;
      state.addBusy = "";
      state.addNotice = { kind: "success", message: "Import discarded. Nothing was added." };
      announce("Import discarded. Nothing was added.");
      renderAll();
      advanceQueue();
    } catch (error) {
      if (!alive("import", token)) return;
      state.addLoading = false;
      state.addBusy = "";
      state.addError = describeError(error);
      state.addRetry = () => discardImport();
      renderAll();
    }
  }

  async function reloadImport(): Promise<void> {
    if (state.addLoading || !state.importData?.id) return;
    await fetchImportPage(state.importOffset);
  }

  function onInput(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    if (!target || desk.onInput(event)) return;
    if (target.matches("[data-pile-search]")) {
      const value = target.value;
      if (searchTimer !== null) window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        searchTimer = null;
        void runSearch(value);
      }, 300);
      return;
    }
    if (target.matches("[data-pile-due-input]")) {
      state.dueDraft = target.value;
      return;
    }
    if (target.matches("[data-pile-received-input]")) {
      state.receivedDraft = target.value;
      return;
    }
    if (target.closest("[data-pile-settings-form]")) {
      state.settingsDraft = readSettingsDraft();
      return;
    }
    if (target.closest("[data-pile-mailbox-form]")) {
      if (target.matches('[name="password"]')) state.mailboxPassword = target.value;
      state.mailboxDraft = readMailboxDraft();
      updateMailboxPasswordNote();
      return;
    }
  }

  function onChange(event: Event): void {
    const target = event.target as HTMLInputElement | HTMLSelectElement | null;
    if (!target || desk.onChange(event)) return;
    if (target.matches("[data-pile-mailbox-kind]")) {
      captureDrafts();
      const kind = String((target as HTMLInputElement).value || "imap");
      state.mailboxKind = kind === "microsoft" || kind === "google" ? kind : "imap";
      state.mailboxNotice = null;
      state.signInNotice = null;
      if (state.signIn?.state === "failed") state.signIn = null;
      renderSettingsRegion();
      return;
    }
    if (target.matches("[data-pile-mailbox-form] [name='shared']")) {
      const note = q<HTMLElement>("[data-pile-shared-note]");
      if (note) note.hidden = !(target as HTMLInputElement).checked;
      state.mailboxDraft = readMailboxDraft();
      return;
    }
    if (target.matches("[data-pile-files]")) {
      const files = Array.from((target as HTMLInputElement).files || []);
      (target as HTMLInputElement).value = "";
      void readFiles(files);
      return;
    }
    if (target.matches("[data-pile-row-check]")) {
      state.importChecked.set(target.value, (target as HTMLInputElement).checked);
      updateAddControls();
      return;
    }
    if (target.matches("[data-pile-takeout]")) {
      if ((target as HTMLInputElement).checked) state.pileTakeOut.add(target.value);
      else state.pileTakeOut.delete(target.value);
      return;
    }
    if (target.closest("[data-pile-settings-form]")) {
      const draft = readSettingsDraft();
      state.settingsDraft = draft;
      if (target.matches("[data-pile-rule-select]")) {
        const rules = Array.isArray(state.settings?.rules) ? state.settings.rules : [];
        const rule = rules.find((item: any) => item?.id === draft?.rule_id) || null;
        const details = q("[data-pile-rule-details]");
        if (details) details.innerHTML = renderRuleDetails(rule);
      }
      return;
    }
    if (target.closest("[data-pile-mailbox-form]")) {
      if (target.matches('[name="password"]')) {
        state.mailboxPassword = (target as HTMLInputElement).value;
      }
      state.mailboxDraft = readMailboxDraft();
      updateMailboxPasswordNote();
      return;
    }
    if (target.matches("[data-pile-law-form] input[name='rule_id']")) {
      state.lawChoice = (target as HTMLInputElement).value;
      root?.querySelectorAll<HTMLElement>(".pile-rule-card").forEach((card) => {
        const input = card.querySelector<HTMLInputElement>("input[name='rule_id']");
        card.classList.toggle("is-checked", Boolean(input?.checked));
      });
    }
  }

  function onSubmit(event: Event): void {
    const form = event.target as HTMLFormElement | null;
    if (!form) return;
    if (form.matches("[data-pile-search-form]")) {
      event.preventDefault();
      if (searchTimer !== null) window.clearTimeout(searchTimer);
      searchTimer = null;
      const input = form.querySelector<HTMLInputElement>("[data-pile-search]");
      void runSearch(input?.value || "");
      return;
    }
    if (form.matches("[data-pile-law-form]")) {
      event.preventDefault();
      void saveLawFromChoice();
      return;
    }
    if (form.matches("[data-pile-received-form]")) {
      event.preventDefault();
      receivedFromInput();
      return;
    }
    if (form.matches("[data-pile-due-form]")) {
      event.preventDefault();
      dueFromInput();
      return;
    }
    if (form.matches("[data-pile-settings-form]")) {
      event.preventDefault();
      void saveSettingsFromDraft();
      return;
    }
    if (form.matches("[data-pile-mailbox-form]")) {
      event.preventDefault();
      if (form.matches("[data-pile-mailbox-sign-in-form]")) void startMailboxSignIn();
      else void saveMailboxFromForm();
      return;
    }
  }

  function onKeydown(event: KeyboardEvent): void {
    if (desk.onKeydown(event)) return;
    if (event.key === "Escape" && state.panelMode) {
      event.preventDefault();
      closePanel();
    }
  }

  function onClick(event: MouseEvent): void {
    const target = event.target as HTMLElement | null;
    if (!target || desk.onClick(event)) return;
    const actionEl = target.closest<HTMLElement>("[data-pile-action], [data-pile-retry], [data-pile-decision]");
    if (actionEl) {
      const action = actionEl.dataset.pileAction;
      const retry = actionEl.dataset.pileRetry;
      const decision = actionEl.dataset.pileDecision;
      if (retry === "list") {
        void loadRequests();
        return;
      }
      if (retry === "settings") {
        void loadSettings();
        return;
      }
      if (retry === "detail") {
        void loadDetailKeep(state.detailId);
        return;
      }
      if (retry === "pile") {
        void loadPileKeep(state.pileId);
        return;
      }
      if (decision === "confirm" || decision === "dismiss") {
        void decidePile(decision);
        return;
      }
      switch (action) {
        case "add-requests":
          openAdd();
          return;
        case "toggle-settings":
          toggleSettings();
          return;
        case "close-settings":
          begin("settings");
          begin("mailbox");
          begin("law");
          begin("signin");
          stopSignInPolling();
          state.settingsOpen = false;
          state.settingsSaving = false;
          state.mailboxBusy = "";
          state.signInBusy = "";
          state.mailboxPassword = "";
          renderAll();
          refreshStaleList();
          focusSelector('[data-pile-action="toggle-settings"]');
          return;
        case "close-add":
          closeAdd();
          return;
        case "clear-search":
          clearSearch();
          return;
        case "close-panel":
          closePanel();
          return;
        case "toggle-text":
          state.textOpen = !state.textOpen;
          renderPanelOnly(false);
          q('[data-pile-action="toggle-text"]')?.focus({ preventScroll: true });
          return;
        case "open-original":
          void openOriginal();
          return;
        case "save-original":
          saveOriginal();
          return;
        case "received-right":
          state.receivedDraft = "";
          void sendReceivedDate(null);
          return;
        case "due-right":
          state.dueDraft = "";
          void sendDueDate(null);
          return;
        case "mark-yes":
          void decideMark(actionEl.dataset.pileMarkId || "", "confirm");
          return;
        case "mark-no":
          void decideMark(actionEl.dataset.pileMarkId || "", "dismiss");
          return;
        case "read-mailbox":
          void readMailbox();
          return;
        case "read-batch":
          startNextBatch();
          return;
        case "add-import":
          void addImport();
          return;
        case "finish-piles":
          void addImport(state.pilesWait);
          return;
        case "discard-import":
          void discardImport();
          return;
        case "retry-import":
          void state.addRetry?.();
          return;
        case "reload-import":
          void reloadImport();
          return;
        case "add-not-kept":
          addNotKept();
          return;
        case "remove-not-kept":
          removeNotKept(Number(actionEl.dataset.index));
          return;
        case "reload-settings":
          void reloadSettings();
          return;
        case "retry-save-settings":
          void saveSettingsFromDraft();
          return;
        case "retry-save-law":
          void saveLawFromChoice();
          return;
        case "retry-save-mailbox":
          void saveMailboxFromForm();
          return;
        case "reload-local-ai":
          void loadLocalAI();
          return;
        case "local-ai-on":
          void setLocalAI(true);
          return;
        case "local-ai-off":
          void setLocalAI(false);
          return;
        case "forget-mailbox":
          void forgetMailbox();
          return;
        case "start-mailbox-sign-in":
          void startMailboxSignIn();
          return;
        case "use-mailbox-sign-in":
          void useMailboxSignIn();
          return;
        case "cancel-mailbox-sign-in":
          void cancelMailboxSignIn();
          return;
        case "sign-in-again":
          void signInAgain();
          return;
        case "reload-detail":
          state.detailNotice = null;
          void loadDetailKeep(state.detailId, true);
          return;
        case "retry-panel-action":
          if (state.panelRetry) void state.panelRetry();
          return;
        case "reload-pile":
          state.pileNotice = null;
          void loadPileKeep(state.pileId);
          return;
        default:
          break;
      }
    }
    const stat = target.closest<HTMLElement>("[data-pile-stat]");
    if (stat) {
      void setFilter(stat.dataset.pileStat || "due", "stat");
      return;
    }
    const filter = target.closest<HTMLElement>("[data-pile-filter]");
    if (filter) {
      void setFilter(filter.dataset.pileFilter || "due", "filter");
      return;
    }
    if (target.closest("[data-pile-website-view]")) {
      void setFilter(state.filter === "answered_you" ? "due" : "answered_you", "website");
      return;
    }
    const page = target.closest<HTMLElement>("[data-pile-page]");
    if (page) {
      void goPage(page.dataset.pilePage === "prev" ? "prev" : "next");
      return;
    }
    const importPage = target.closest<HTMLElement>("[data-pile-import-page]");
    if (importPage && state.importData?.id) {
      const direction = importPage.dataset.pileImportPage === "prev" ? "prev" : "next";
      const nextOffset =
        direction === "prev"
          ? Math.max(0, state.importOffset - state.importLimit)
          : state.importOffset + state.importLimit;
      void fetchImportPage(nextOffset);
      return;
    }
    const openRequest = target.closest<HTMLElement>("[data-pile-open-request]");
    if (openRequest) {
      const id = openRequest.dataset.pileOpenRequest || "";
      desk.stopRun();
      if (id) void openRequestPanel(id, { type: "request", id });
      return;
    }
    const openPile = target.closest<HTMLElement>("[data-pile-open-pile]");
    if (openPile) {
      const id = openPile.dataset.pileOpenPile || "";
      desk.stopRun();
      if (id) void openPilePanel(id, { type: "pile", id });
      return;
    }
    const workButton = target.closest<HTMLElement>("[data-pile-work-request]");
    if (workButton) {
      const id = workButton.dataset.pileWorkRequest || state.detailId;
      if (id && options.onWorkRequest) {
        const token = begin("work");
        void Promise.resolve(options.onWorkRequest(id)).then((result: any) => {
          if (!alive("work", token)) return;
          if (result && result.ok === false) {
            state.bannerNotice = {
              kind: "error",
              message: String(result.message || "This request could not be opened. Try again."),
            };
            renderAll();
            announce(state.bannerNotice.message || "");
          }
        });
      }
      return;
    }
    if (target.closest(".pile-link, button, a, input, label, select, textarea")) return;
    const row = target.closest<HTMLElement>("tr[data-pile-row]");
    if (row) {
      const id = row.dataset.pileRow || "";
      desk.stopRun();
      if (id) void openRequestPanel(id, { type: "request", id });
    }
  }

  function bind(parent: ParentNode = document): void {
    const element = parent as Element;
    const found =
      typeof element?.matches === "function" && element.matches("[data-pile-view]")
        ? (parent as HTMLElement)
        : parent.querySelector<HTMLElement>("[data-pile-view]");
    if (!found || boundRoots.has(found)) return;
    boundRoots.add(found);
    root = found;
    state.lastRenderedFilter = "";
    root.addEventListener("click", onClick);
    root.addEventListener("change", onChange);
    root.addEventListener("input", onInput);
    root.addEventListener("submit", onSubmit);
    root.addEventListener("keydown", onKeydown as EventListener);
    if (!state.started) {
      void start();
    } else {
      renderAll();
      // The person can have worked on this request on the other tab.
      if (state.panelMode === "request") desk.refresh(state.detailId);
    }
  }

  function reset(): void {
    clearOriginal();
    desk.reset();
    numbers.clear();
    if (searchTimer !== null) window.clearTimeout(searchTimer);
    searchTimer = null;
    stopSignInPolling();
    for (const key of Object.keys(revisions)) revisions[key] += 1;
    state = blankState();
    root = null;
  }

  return {
    render: () => renderShell(),
    bind,
    reset,
    /** Asks before a text that nobody saved is lost. */
    canLeave: () => desk.canLeave(),
    /** The pile is not on the screen now. A new private link must not wait in the memory. */
    hide: () => site.hide(),
  };
}
