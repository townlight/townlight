import { createPileClient } from "./pile-client.ts";
import {
  addButtonLabel,
  buildImportResultText,
  computeAddCount,
  draftFromSettings,
  escapeHtml,
  firstVisitDone,
  NO_LAW_CHOICE,
  renderAddSection,
  renderFilters,
  renderList,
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
  args: { request: Record<string, unknown> },
) => Promise<unknown>;

type ViewOptions = {
  onWorkRequest?: (id: string) => void;
};

type ErrorInfo = { kind: string; message: string };

type Notice = {
  kind?: string;
  message?: string;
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
    settingsNotice: null as Notice,
    lawChoice: "",
    lawNotice: null as Notice,
    mailboxDraft: null as any,
    mailboxNotice: null as Notice,
    list: null as any,
    counts: null as any,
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
    dueDraft: "",
    pileId: "",
    pile: null as any,
    pileLoading: false,
    pileError: null as ErrorInfo | null,
    pileNotice: null as Notice,
    pileRetry: null as null | (() => Promise<void>),
    pileTakeOut: new Set<string>(),
    panelMode: null as null | "request" | "pile",
    panelTrigger: null as null | { type: "request" | "pile"; id: string },
    addOpen: false,
    addLoading: false,
    addLoadingText: "",
    addError: null as ErrorInfo | null,
    addNotice: null as Notice,
    addRetry: null as null | (() => Promise<void>),
    lastImportAction: null as null | { type: "files"; files: any[] } | { type: "mailbox" },
    importData: null as any,
    importChecked: new Map<string, boolean>(),
    importRowsById: new Map<string, any>(),
    importOffset: 0,
    importLimit: 50,
    resultText: "",
    bannerNotice: null as Notice,
    lastRenderedFilter: "",
  };
}

const GENERAL_ERROR = "Townlight could not complete that step. Try again.";
const UNSAFE_ERROR_WORDS = ["traceback", "exception", "file \"", "sqlalchemy", "http://", "https://"];

/** Show a plain error sentence from the service only when it is short and safe. */
export function safeServiceText(value: unknown): string {
  const text = String(value ?? "").trim();
  if (!text || text.length > 300) return "";
  if (!/[A-Za-z]/.test(text)) return "";
  if (/[\u0000-\u001f\u007f<>{}`\\]/.test(text)) return "";
  const lower = text.toLowerCase();
  if (UNSAFE_ERROR_WORDS.some((word) => lower.includes(word))) return "";
  return text;
}

function describeError(error: any): ErrorInfo {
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
    const lower = `${code} ${raw}`.toLowerCase();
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
      };
    }
    return { kind: "error", message: text };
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

function bytesToBase64(bytes: Uint8Array): string {
  const chunk = 0x8000;
  let binary = "";
  for (let index = 0; index < bytes.length; index += chunk) {
    const part = bytes.subarray(index, index + chunk);
    binary += String.fromCharCode.apply(null, Array.from(part) as unknown as number[]);
  }
  return btoa(binary);
}

async function readFilePayload(file: File): Promise<{ file_name: string; sha256: string; content_base64: string }> {
  const buffer = await file.arrayBuffer();
  if (!globalThis.crypto || !globalThis.crypto.subtle) {
    throw new Error("This computer cannot read files safely. Use the Windows app on a secure connection.");
  }
  const digest = await globalThis.crypto.subtle.digest("SHA-256", buffer);
  return {
    file_name: file.name,
    sha256: hexFromBuffer(digest),
    content_base64: bytesToBase64(new Uint8Array(buffer)),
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
  let listToken = 0;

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
    });
  }

  function renderStatsRegion(): void {
    const el = q("[data-pile-stats]");
    if (!el) return;
    el.innerHTML = renderStats(state.list?.counts || {}, state.filter);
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
    });
  }

  function renderSettingsRegion(): void {
    const el = q("[data-pile-settings]");
    if (!el) return;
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
      busy: state.settingsSaving,
    });
  }

  function renderPanelOnly(focusPanel = false): void {
    const host = q("[data-pile-panel-host]");
    if (!host) return;
    const hadFocus = panelHadFocus();
    if (!state.panelMode) {
      host.innerHTML = "";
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
      });
    }
    if (focusPanel || hadFocus) {
      q("[data-pile-panel]")?.focus({ preventScroll: true });
    }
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
    renderListRegion();
    renderAddRegion();
    renderSettingsRegion();
    renderPanelOnly();
  }

  async function loadSettings(): Promise<void> {
    state.settingsLoading = true;
    state.settingsError = null;
    renderAll();
    try {
      const response = await client.getSettings();
      state.settings = response || {};
      state.settingsError = null;
    } catch (error) {
      state.settingsError = describeError(error);
    } finally {
      state.settingsLoading = false;
      renderAll();
    }
  }

  async function loadRequests(): Promise<void> {
    const token = ++listToken;
    const filter = state.filter;
    const search = state.search.trim();
    state.listLoading = true;
    state.listError = null;
    state.list = null;
    renderAll();
    try {
      const response = await client.listRequests(
        serverView(filter),
        search,
        state.offset,
        state.limit,
      );
      if (token !== listToken) return;
      state.list = response || { counts: {}, items: [], total: 0, today: "" };
      if (state.list.counts) state.counts = state.list.counts;
      state.listError = null;
    } catch (error) {
      if (token !== listToken) return;
      state.list = null;
      state.listError = describeError(error);
    } finally {
      if (token === listToken) {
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
    if (state.original?.url) {
      try {
        URL.revokeObjectURL(state.original.url);
      } catch {
        // The URL is already gone.
      }
    }
    state.original = null;
  }

  function base64ToBytes(value: string): Uint8Array {
    const binary = atob(value || "");
    const bytes = new Uint8Array(binary.length);
    for (let index = 0; index < binary.length; index += 1) {
      bytes[index] = binary.charCodeAt(index);
    }
    return bytes;
  }

  const IMAGE_TYPES = new Set(["image/png", "image/jpeg", "image/jpg", "image/gif", "image/webp"]);

  async function openOriginal(): Promise<void> {
    const detail = state.detail;
    if (!detail?.id) return;
    const id = state.detailId;
    clearOriginal();
    state.original = { loading: true };
    renderPanelOnly(false);
    try {
      const data = await client.getOriginal(id);
      if (state.panelMode !== "request" || state.detailId !== id) return;
      if (!data || typeof data !== "object" || typeof data.content_base64 !== "string") {
        throw new Error("The original file could not be read.");
      }
      const mediaType = String(data.media_type || "application/octet-stream");
      const bytes = base64ToBytes(data.content_base64);
      const url = URL.createObjectURL(new Blob([bytes], { type: mediaType }));
      state.original = {
        url,
        fileName: String(data.file_name || "Original file"),
        mediaType,
        kind: IMAGE_TYPES.has(mediaType.toLowerCase()) ? "image" : "file",
      };
      renderPanelOnly(false);
      q("[data-pile-original-host]")?.scrollIntoView({ block: "center" });
    } catch (error) {
      if (state.panelMode !== "request" || state.detailId !== id) return;
      const info = describeError(error);
      state.original = { error: info.message };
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
    clearOriginal();
    state.panelMode = "request";
    state.detailId = id;
    state.detail = null;
    state.detailError = null;
    state.detailNotice = null;
    state.detailLoading = true;
    state.dueDraft = "";
    state.panelRetry = null;
    state.panelTrigger = trigger;
    state.bannerNotice = null;
    renderAll();
    renderPanelOnly(true);
    try {
      const response = await client.getRequest(id);
      if (state.detailId !== id || state.panelMode !== "request") return;
      state.detail = response || null;
      state.detailError = null;
    } catch (error) {
      if (state.detailId !== id || state.panelMode !== "request") return;
      state.detailError = describeError(error);
      state.detail = null;
    } finally {
      if (state.detailId === id && state.panelMode === "request") {
        state.detailLoading = false;
        renderPanelOnly(false);
      }
    }
  }

  async function loadDetailKeep(id: string, keepNotice = false): Promise<void> {
    const keepDraft = state.dueDraft;
    state.detailLoading = true;
    state.detailError = null;
    if (!keepNotice) state.detailNotice = null;
    renderAll();
    try {
      const response = await client.getRequest(id);
      if (state.detailId !== id || state.panelMode !== "request") return;
      state.detail = response || null;
      state.dueDraft = keepDraft;
      state.detailError = null;
      if (keepNotice) {
        state.detailNotice = { kind: "info", message: "Request reloaded. Your typing is kept." };
      }
    } catch (error) {
      if (state.detailId !== id || state.panelMode !== "request") return;
      state.detailError = describeError(error);
    } finally {
      if (state.detailId === id && state.panelMode === "request") {
        state.detailLoading = false;
        renderPanelOnly(false);
      }
    }
  }

  async function openPilePanel(
    id: string,
    trigger: { type: "pile"; id: string } | null,
  ): Promise<void> {
    state.panelMode = "pile";
    state.pileId = id;
    state.pile = null;
    state.pileError = null;
    state.pileNotice = null;
    state.pileLoading = true;
    state.pileTakeOut = new Set<string>();
    state.pileRetry = null;
    state.panelTrigger = trigger;
    state.bannerNotice = null;
    renderAll();
    renderPanelOnly(true);
    try {
      const response = await client.getPile(id);
      if (state.pileId !== id || state.panelMode !== "pile") return;
      state.pile = response || null;
      state.pileError = null;
    } catch (error) {
      if (state.pileId !== id || state.panelMode !== "pile") return;
      state.pileError = describeError(error);
      state.pile = null;
    } finally {
      if (state.pileId === id && state.panelMode === "pile") {
        state.pileLoading = false;
        renderPanelOnly(false);
      }
    }
  }

  async function loadPileKeep(id: string): Promise<void> {
    const keep = new Set(state.pileTakeOut);
    state.pileLoading = true;
    state.pileError = null;
    renderAll();
    try {
      const response = await client.getPile(id);
      if (state.pileId !== id || state.panelMode !== "pile") return;
      state.pile = response || null;
      state.pileTakeOut = keep;
      state.pileError = null;
      state.pileNotice = { kind: "info", message: "Pile reloaded. Your choices are kept." };
    } catch (error) {
      if (state.pileId !== id || state.panelMode !== "pile") return;
      state.pileError = describeError(error);
    } finally {
      if (state.pileId === id && state.panelMode === "pile") {
        state.pileLoading = false;
        renderPanelOnly(false);
      }
    }
  }

  function closePanel(): void {
    const trigger = state.panelTrigger;
    clearOriginal();
    state.panelMode = null;
    state.detailId = "";
    state.detail = null;
    state.detailError = null;
    state.detailNotice = null;
    state.detailLoading = false;
    state.pileId = "";
    state.pile = null;
    state.pileError = null;
    state.pileNotice = null;
    state.pileLoading = false;
    state.pileTakeOut = new Set();
    state.panelTrigger = null;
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
    const detail = state.detail;
    if (!detail?.id) return;
    const id = state.detailId;
    const version = Number(detail.version) || 0;
    const typed = dueOn;
    try {
      const item = await client.setDueDate(detail.id, dueOn, version);
      if (state.panelMode !== "request" || state.detailId !== id) return;
      state.detail = mergeItemIntoDetail(state.detail, item);
      updateListWithItem(item);
      state.dueDraft = "";
      state.detailNotice = dueOn
        ? { kind: "success", message: "Saved your date for this request." }
        : { kind: "success", message: "The counted date is saved as checked by a person." };
      announce(state.detailNotice.message || "");
      renderAll();
      renderPanelOnly(true);
    } catch (error) {
      if (state.panelMode !== "request" || state.detailId !== id) return;
      const info = describeError(error);
      state.dueDraft = typed || state.dueDraft;
      if (info.kind === "conflict") {
        state.detailNotice = {
          kind: "conflict",
          message:
            "This request was changed by someone else. Your date is kept. Reload the request to see the new version, then try again.",
          actionLabel: "Reload request",
          actionAttr: 'data-pile-action="reload-detail"',
        };
      } else {
        state.detailNotice = {
          kind: "error",
          message: info.message,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-panel-action"',
        };
        state.panelRetry = () => sendDueDate(typed);
      }
      updatePanelNotice(state.detailNotice);
    }
  }

  function dueFromInput(): void {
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

  async function decideMark(markId: string, decision: "confirm" | "dismiss"): Promise<void> {
    const id = state.detailId;
    try {
      const response = await client.decideMark(markId, decision);
      if (state.panelMode !== "request" || state.detailId !== id || !state.detail) return;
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
      state.detail.marks = apply(Array.isArray(state.detail.marks) ? state.detail.marks : []);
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
            : "Mark dismissed. It left the list.",
      };
      announce(state.detailNotice.message || "");
      renderAll();
      renderPanelOnly(true);
    } catch (error) {
      const info = describeError(error);
      state.detailNotice = {
        kind: "error",
        message: info.message,
        actionLabel: "Try again",
        actionAttr: 'data-pile-action="retry-panel-action"',
      };
      state.panelRetry = () => decideMark(markId, decision);
      updatePanelNotice(state.detailNotice);
    }
  }

  async function decidePile(decision: "confirm" | "dismiss"): Promise<void> {
    const id = state.pileId;
    if (!state.pile) return;
    const remove = Array.from(
      root?.querySelectorAll<HTMLInputElement>("[data-pile-takeout]:checked") || [],
    ).map((input) => input.value);
    const version = Number(state.pile.version) || 0;
    try {
      const response = await client.decidePile(id, decision, remove, version);
      if (decision === "dismiss") {
        state.panelMode = null;
        state.pileId = "";
        state.pile = null;
        state.pileTakeOut = new Set();
        state.panelTrigger = null;
        state.bannerNotice = {
          kind: "success",
          message: "Pile separated. These requests stay in the list.",
        };
        announce("Pile separated. These requests stay in the list.");
        await loadRequests();
        renderAll();
        focusSelector("#pile-search-input");
        return;
      }
      if (state.panelMode !== "pile" || state.pileId !== id) return;
      state.pile =
        response && typeof response === "object"
          ? { ...state.pile, ...response }
          : { ...state.pile, state: "confirmed" };
      state.pileTakeOut = new Set();
      state.pileNotice = { kind: "success", message: "Pile kept together." };
      state.bannerNotice = null;
      announce("Pile kept together.");
      await loadRequests();
      renderAll();
      renderPanelOnly(true);
    } catch (error) {
      if (state.panelMode !== "pile" || state.pileId !== id) return;
      const info = describeError(error);
      if (info.kind === "conflict") {
        state.pileNotice = {
          kind: "conflict",
          message:
            "This pile was changed by someone else. Your choices are kept. Reload the pile to see the new version, then try again.",
          actionLabel: "Reload pile",
          actionAttr: 'data-pile-action="reload-pile"',
        };
      } else {
        state.pileNotice = {
          kind: "error",
          message: info.message,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-panel-action"',
        };
        state.pileRetry = () => decidePile(decision);
      }
      updatePanelNotice(state.pileNotice);
    }
  }

  async function setFilter(filter: string, focusKey: "stat" | "filter"): Promise<void> {
    if (state.filter === filter) return;
    state.filter = filter;
    state.offset = 0;
    state.bannerNotice = null;
    await loadRequests();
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
    await loadRequests();
    focusSelector(`[data-pile-page="${direction}"]`);
  }

  async function runSearch(value: string): Promise<void> {
    const next = value.trim();
    if (next === state.search) return;
    state.search = next;
    state.offset = 0;
    state.bannerNotice = null;
    await loadRequests();
    const clearBtn = q<HTMLButtonElement>('[data-pile-action="clear-search"]');
    if (clearBtn) clearBtn.hidden = !state.search;
  }

  function clearSearch(): void {
    if (searchTimer !== null) window.clearTimeout(searchTimer);
    searchTimer = null;
    state.search = "";
    state.offset = 0;
    const input = q<HTMLInputElement>("[data-pile-search]");
    if (input) input.value = "";
    void loadRequests();
    input?.focus();
  }

  function toggleSettings(): void {
    state.settingsOpen = !state.settingsOpen;
    if (state.settingsOpen) {
      state.settingsDraft = state.settings ? draftFromSettings(state.settings) : null;
      state.settingsNotice = null;
      state.mailboxNotice = null;
      state.mailboxDraft = null;
      if (!state.settings && !state.settingsLoading) {
        void loadSettings().then(() => {
          if (state.settings && !state.settingsDraft) {
            state.settingsDraft = draftFromSettings(state.settings);
            renderSettingsRegion();
          }
        });
      }
    }
    renderAll();
    if (state.settingsOpen) {
      focusSelector("#pile-rule-select");
    } else {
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
    state.settingsSaving = true;
    state.settingsNotice = null;
    renderSettingsRegion();
    try {
      const response = await client.saveSettings(payload);
      state.settings = response || { ...state.settings, ...payload };
      state.settingsDraft = null;
      state.settingsNotice = {
        kind: "success",
        message: "Settings saved. Townlight counted due dates again and refreshed the suggestions.",
      };
      state.lawNotice = null;
      announce("Settings saved.");
      await loadRequests();
      renderAll();
      renderSettingsRegion();
      focusSelector("#pile-settings-title");
    } catch (error) {
      const info = describeError(error);
      if (info.kind === "conflict") {
        state.settingsNotice = {
          kind: "conflict",
          message:
            "These settings were changed by someone else. Your typing is kept. Reload settings to see the new version, then save again.",
          actionLabel: "Reload settings",
          actionAttr: 'data-pile-action="reload-settings"',
        };
      } else {
        state.settingsNotice = {
          kind: "error",
          message: info.message,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-save-settings"',
        };
      }
      renderSettingsRegion();
    } finally {
      state.settingsSaving = false;
    }
  }

  async function reloadSettings(): Promise<void> {
    const keepDraft = state.settingsDraft;
    try {
      const response = await client.getSettings();
      state.settings = response || {};
      state.settingsError = null;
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
      const info = describeError(error);
      if (state.settingsOpen) {
        state.settingsNotice = {
          kind: "error",
          message: info.message,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="reload-settings"',
        };
      } else {
        state.lawNotice = {
          kind: "error",
          message: info.message,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="reload-settings"',
        };
      }
      renderAll();
    }
  }

  async function saveLawFromChoice(): Promise<void> {
    if (!state.settings) return;
    const selected = root?.querySelector<HTMLInputElement>("[data-pile-law-form] input[name='rule_id']:checked");
    if (selected && selected.value) state.lawChoice = selected.value;
    if (!state.lawChoice) {
      state.lawNotice = { kind: "error", message: "Choose one law to continue, or choose \"My state is not in this list\"." };
      renderAll();
      const first = q<HTMLInputElement>("[data-pile-law-form] input[name='rule_id']");
      first?.focus();
      return;
    }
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
    state.lawNotice = null;
    renderAll();
    try {
      const response = await client.saveSettings(payload);
      state.settings = response || { ...state.settings, ...payload };
      state.settingsDraft = null;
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
      renderAll();
      focusSelector("#pile-search-input");
    } catch (error) {
      const info = describeError(error);
      if (info.kind === "conflict") {
        state.lawNotice = {
          kind: "conflict",
          message:
            "These settings were changed by someone else. Your choice is kept. Reload settings to see the new version, then save again.",
          actionLabel: "Reload settings",
          actionAttr: 'data-pile-action="reload-settings"',
        };
      } else {
        state.lawNotice = {
          kind: "error",
          message: info.message,
          actionLabel: "Try again",
          actionAttr: 'data-pile-action="retry-save-law"',
        };
      }
      renderAll();
    }
  }

  function readMailboxDraft(): any {
    const form = q<HTMLFormElement>("[data-pile-mailbox-form]");
    if (!form) return state.mailboxDraft || {};
    const value = (name: string): string =>
      (form.querySelector(`[name="${name}"]`) as HTMLInputElement | null)?.value ?? "";
    return {
      host: value("host"),
      port: value("port"),
      username: value("username"),
      folder: value("folder"),
    };
  }

  async function saveMailboxFromForm(): Promise<void> {
    const form = q<HTMLFormElement>("[data-pile-mailbox-form]");
    if (!form) return;
    const draft = readMailboxDraft();
    state.mailboxDraft = draft;
    const passwordInput = form.querySelector<HTMLInputElement>('[name="password"]');
    const password = passwordInput?.value || "";
    const host = String(draft.host || "").trim();
    const port = Number(draft.port);
    const username = String(draft.username || "").trim();
    const folder = String(draft.folder || "").trim() || "INBOX";
    if (!host) {
      state.mailboxNotice = { kind: "error", message: "Enter the mail server host." };
      renderSettingsRegion();
      return;
    }
    if (!Number.isInteger(port) || port < 1 || port > 65535) {
      state.mailboxNotice = { kind: "error", message: "Enter a port number from 1 to 65535." };
      renderSettingsRegion();
      return;
    }
    if (!username) {
      state.mailboxNotice = { kind: "error", message: "Enter the mailbox username." };
      renderSettingsRegion();
      return;
    }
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
      state.settings = { ...state.settings, mailbox: response };
      state.mailboxDraft = null;
      state.mailboxNotice = {
        kind: "success",
        message: "Mailbox login saved. Townlight reads new messages only.",
      };
      announce("Mailbox login saved.");
      renderAll();
      renderSettingsRegion();
    } catch (error) {
      const info = describeError(error);
      state.mailboxDraft = { host, port, username, folder };
      state.mailboxNotice = {
        kind: info.kind === "conflict" ? "conflict" : "error",
        message:
          info.kind === "conflict"
            ? "The mailbox login was changed by someone else. Enter the password again and try again."
            : info.message,
        actionLabel: "Try again",
        actionAttr: 'data-pile-action="retry-save-mailbox"',
      };
      state.settingsDraft = state.settingsDraft;
      renderSettingsRegion();
    }
  }

  async function forgetMailbox(): Promise<void> {
    try {
      const response = await client.forgetMailbox();
      state.settings = {
        ...state.settings,
        mailbox: response && typeof response === "object" ? response : { ...state.settings?.mailbox, configured: false },
      };
      state.mailboxDraft = null;
      state.mailboxNotice = {
        kind: "success",
        message: "Mailbox login forgotten. No mail was changed.",
      };
      announce("Mailbox login forgotten.");
      renderAll();
      renderSettingsRegion();
    } catch (error) {
      const info = describeError(error);
      state.mailboxNotice = {
        kind: "error",
        message: info.message,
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
    state.addOpen = true;
    state.addLoading = false;
    state.addError = null;
    state.addNotice = null;
    state.resultText = "";
    state.importData = null;
    state.importChecked = new Map();
    state.importRowsById = new Map();
    state.importOffset = 0;
    state.lastImportAction = null;
    state.addRetry = null;
    state.bannerNotice = null;
    state.settingsOpen = false;
    renderAll();
    focusSelector("#pile-file-input");
  }

  function closeAdd(): void {
    state.addOpen = false;
    state.addLoading = false;
    state.addError = null;
    state.addNotice = null;
    state.importData = null;
    state.importChecked = new Map();
    state.importRowsById = new Map();
    state.resultText = "";
    state.lastImportAction = null;
    state.addRetry = null;
    renderAll();
    focusSelector('[data-pile-action="add-requests"]');
  }

  function rememberImportRows(importData: any): void {
    if (!importData || !Array.isArray(importData.rows)) return;
    for (const row of importData.rows) {
      state.importRowsById.set(rowKey(row), row);
    }
  }

  async function ensureImportRows(): Promise<void> {
    if (!state.importData?.id) return;
    const rows = Array.isArray(state.importData.rows) ? state.importData.rows : null;
    const total = Number(state.importData.total) || 0;
    if ((!rows || (rows.length === 0 && total > 0)) && (total > 0 || !rows)) {
      try {
        const page = await client.getImport(state.importData.id, 0, state.importLimit);
        if (page && typeof page === "object") {
          state.importData = { ...state.importData, ...page };
          state.importOffset = 0;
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
  ): Promise<void> {
    state.lastImportAction = action;
    state.addLoading = true;
    state.addLoadingText = loadingText;
    state.addError = null;
    state.addNotice = null;
    state.importData = null;
    state.importChecked = new Map();
    state.importRowsById = new Map();
    state.importOffset = 0;
    state.resultText = "";
    state.addRetry = () => runImport(action, loadingText);
    renderAll();
    try {
      const response =
        action.type === "files" ? await client.createImport(action.files, null) : await client.readMailbox();
      state.importData = response || null;
      state.importOffset = 0;
      await ensureImportRows();
    } catch (error) {
      state.addError = describeError(error);
      if (state.addError.kind === "conflict") {
        state.addError = {
          kind: "conflict",
          message: "This import changed by someone else. Reload and try again.",
        };
      }
    } finally {
      state.addLoading = false;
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

  async function readFiles(files: FileList | File[] | null): Promise<void> {
    const list = Array.from(files || []);
    if (list.length === 0) return;
    state.addOpen = true;
    state.addLoading = true;
    state.addLoadingText = `Reading ${list.length} file${list.length === 1 ? "" : "s"}…`;
    state.addError = null;
    state.addNotice = null;
    state.importData = null;
    state.resultText = "";
    renderAll();
    try {
      const payloads = [];
      for (const file of list) {
        payloads.push(await readFilePayload(file));
      }
      await runImport({ type: "files", files: payloads }, "Reading requests…");
    } catch (error) {
      state.addError = describeError(error);
      state.addLoading = false;
      state.addRetry = () => readFiles(list);
      renderAll();
    }
  }

  async function readMailbox(): Promise<void> {
    state.addOpen = true;
    await runImport({ type: "mailbox" }, "Reading the mailbox for new messages…");
  }

  async function fetchImportPage(offset: number): Promise<void> {
    if (!state.importData?.id) return;
    state.addLoading = true;
    state.addLoadingText = "Loading preview rows…";
    state.addError = null;
    renderAll();
    try {
      const page = await client.getImport(state.importData.id, offset, state.importLimit);
      if (page && typeof page === "object") {
        state.importData = { ...state.importData, ...page };
        state.importOffset = offset;
        rememberImportRows(state.importData);
      }
    } catch (error) {
      state.addError = describeError(error);
      state.addRetry = () => fetchImportPage(offset);
    } finally {
      state.addLoading = false;
      renderAll();
      focusSelector(offset > 0 ? '[data-pile-import-page="next"]' : '[data-pile-import-page="prev"]');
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
      button.textContent = addButtonLabel(count);
      button.disabled = count === 0;
    }
  }

  async function addImport(): Promise<void> {
    if (!state.importData?.id) return;
    const leaveOut: string[] = [];
    for (const [key, row] of state.importRowsById.entries()) {
      if (!rowAddable(row)) continue;
      if (state.importChecked.get(key) === false) leaveOut.push(key);
    }
    state.addLoading = true;
    state.addLoadingText = "Adding requests to the pile…";
    state.addError = null;
    state.addNotice = null;
    state.addRetry = null;
    renderAll();
    try {
      const result = await client.addImport(state.importData.id, leaveOut);
      state.resultText = buildImportResultText(result);
      state.importData = null;
      state.importChecked = new Map();
      state.importRowsById = new Map();
      state.lastImportAction = null;
      state.addNotice = null;
      announce(state.resultText);
      await loadRequests();
      renderAll();
      focusSelector(".pile-result");
    } catch (error) {
      const info = describeError(error);
      if (info.kind === "conflict") {
        state.addError = {
          kind: "conflict",
          message: "This import was changed by someone else. Reload the preview and try again.",
        };
        state.addRetry = () => fetchImportPage(state.importOffset);
      } else {
        state.addError = info;
        state.addRetry = () => addImport();
      }
    } finally {
      state.addLoading = false;
      renderAll();
    }
  }

  async function discardImport(): Promise<void> {
    if (!state.importData?.id) return;
    state.addLoading = true;
    state.addLoadingText = "Discarding preview…";
    state.addError = null;
    state.addNotice = null;
    state.addRetry = null;
    renderAll();
    try {
      await client.discardImport(state.importData.id);
      state.importData = null;
      state.importChecked = new Map();
      state.importRowsById = new Map();
      state.resultText = "";
      state.lastImportAction = null;
      state.addNotice = { kind: "success", message: "Import discarded. Nothing was added." };
      announce("Import discarded. Nothing was added.");
    } catch (error) {
      state.addError = describeError(error);
      state.addRetry = () => discardImport();
    } finally {
      state.addLoading = false;
      renderAll();
    }
  }

  async function reloadImport(): Promise<void> {
    if (!state.importData?.id) return;
    await fetchImportPage(state.importOffset);
  }

  function onInput(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    if (!target) return;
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
  }

  function onChange(event: Event): void {
    const target = event.target as HTMLInputElement | HTMLSelectElement | null;
    if (!target) return;
    if (target.matches("[data-pile-files]")) {
      const files = (target as HTMLInputElement).files;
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
    if (target.matches("[data-pile-rule-select]")) {
      const draft = readSettingsDraft();
      state.settingsDraft = draft;
      const rules = Array.isArray(state.settings?.rules) ? state.settings.rules : [];
      const rule = rules.find((item: any) => item?.id === draft?.rule_id) || null;
      const details = q("[data-pile-rule-details]");
      if (details) details.innerHTML = renderRuleDetails(rule);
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
      void saveMailboxFromForm();
      return;
    }
  }

  function onKeydown(event: KeyboardEvent): void {
    if (event.key === "Escape" && state.panelMode) {
      event.preventDefault();
      closePanel();
    }
  }

  function onClick(event: MouseEvent): void {
    const target = event.target as HTMLElement | null;
    if (!target) return;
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
          state.settingsOpen = false;
          renderAll();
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
        case "open-original":
          void openOriginal();
          return;
        case "save-original":
          saveOriginal();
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
        case "add-import":
          void addImport();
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
        case "forget-mailbox":
          void forgetMailbox();
          return;
        case "reload-detail":
          state.detailNotice = null;
          void loadDetailKeep(state.detailId, true);
          return;
        case "retry-panel-action":
          void state.panelRetry?.();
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
      if (id) void openRequestPanel(id, { type: "request", id });
      return;
    }
    const openPile = target.closest<HTMLElement>("[data-pile-open-pile]");
    if (openPile) {
      const id = openPile.dataset.pileOpenPile || "";
      if (id) void openPilePanel(id, { type: "pile", id });
      return;
    }
    const workButton = target.closest<HTMLElement>("[data-pile-work-request]");
    if (workButton) {
      const id = workButton.dataset.pileWorkRequest || state.detailId;
      if (id && options.onWorkRequest) options.onWorkRequest(id);
      return;
    }
    if (target.closest(".pile-link, button, a, input, label, select, textarea")) return;
    const row = target.closest<HTMLElement>("tr[data-pile-row]");
    if (row) {
      const id = row.dataset.pileRow || "";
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
    }
  }

  function reset(): void {
    clearOriginal();
    if (searchTimer !== null) window.clearTimeout(searchTimer);
    searchTimer = null;
    listToken += 1;
    state = blankState();
    root = null;
  }

  return {
    render: () => renderShell(),
    bind,
    reset,
  };
}
