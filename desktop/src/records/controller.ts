/** Canonical Records milestone controller. Never merges a legacy JSON snapshot. */
import {createRecordsClient, isRecordsAction, isPublicRecordsAction} from "./client.ts";
import type {Invoke, RecordsPageKind, RecordsState} from "./client.ts";
import {createAccessClient} from "./access-client.ts";
import type {AccessState} from "./access-client.ts";

type Paging = { next_cursor: string | null; total: number };
type AccessSnapshot = { reviews?: unknown[]; drafts?: unknown[]; audit_events?: unknown[] };
type State = RecordsState & {
  access?: AccessSnapshot;
  demo_fixture?: object | null;
  records_paging?: Partial<Record<RecordsPageKind, Paging>>;
};
type Result = { accepted?: boolean; status?: string; message?: string; next_action?: string; state?: State; search_results?: unknown[];
  search_page?: { q: string; next_cursor: string | null; total: number };
  next_steps?: string[]; disclaimer?: string; path?: string; size_bytes?: number; sha256?: string;
  request?: { id?: string; request_id?: string } };

const PAGE_LIMIT = 50;
const SEARCH_LIMIT = 25;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function canonicalWork(snapshot: State) {
  // Explicit unavailable product collections, not data read from the retired writer.
  return {schema_version:1, demo_fixture:null, meeting_bodies:[], meeting_members:[], agenda_intakes:[],
    meetings:[], code_sources:[], code_handoffs:[], adopted_legislation:[], audit_entries:[],
    publication_events:[], notification_events:[], access:{reviews:[], audit_events:[]}, ...snapshot};
}

/** The walk-up screen may hold one verified request and nothing else, whatever the server sent. */
function publicWork(snapshot: State | undefined, verifiedNumber = "") {
  const number = verifiedNumber.trim().toLowerCase();
  const own = (snapshot?.records_requests ?? []).find(request =>
    number !== "" && String(request.public_tracking_number ?? "").toLowerCase() === number);
  return canonicalWork({demo_fixture: snapshot?.demo_fixture ?? null, records_requests: own ? [own] : []});
}

function errorText(error: unknown): string {
  if (error && typeof error === "object") {
    const shaped = error as { code?: unknown; message?: unknown; detail?: unknown; error?: { code?: unknown; message?: unknown } };
    return [shaped.code ?? shaped.error?.code, shaped.message ?? shaped.error?.message ?? shaped.detail]
      .filter(value => value !== undefined && value !== null).map(String).join(" ");
  }
  return String(error ?? "");
}

/** A server or gateway without a paged route answers 404 or "only on the city host". */
function isMissingRoute(error: unknown): boolean {
  const text = errorText(error);
  return /\bnot-found\b/i.test(text) || /\b404\b/.test(text) || /only available on the city host/i.test(text);
}

function isNotFound(error: unknown): boolean {
  const text = errorText(error);
  return /\bnot-found\b/i.test(text) || /\b404\b/.test(text);
}

function assertPage(page: unknown, label: string): { items: Record<string, unknown>[]; next_cursor: string | null; total: number } {
  const value = page as { items?: unknown; next_cursor?: unknown; total?: unknown } | null;
  if (!value || typeof value !== "object" || !Array.isArray(value.items)) {
    throw new Error(`Records returned an unreadable ${label} page. Refresh before repeating a change.`);
  }
  return {
    items: value.items as Record<string, unknown>[],
    next_cursor: typeof value.next_cursor === "string" && value.next_cursor ? value.next_cursor : null,
    total: Number.isFinite(Number(value.total)) ? Number(value.total) : value.items.length,
  };
}

function accessSnapshot(value: unknown): AccessSnapshot | null {
  if (!value || typeof value !== "object") return null;
  const shaped = value as { access?: unknown };
  const state = (shaped.access && typeof shaped.access === "object" ? shaped.access : value) as AccessSnapshot;
  if (!Array.isArray(state.reviews) && !Array.isArray(state.drafts) && !Array.isArray(state.audit_events)) return null;
  return {
    reviews: Array.isArray(state.reviews) ? state.reviews : [],
    drafts: Array.isArray(state.drafts) ? state.drafts : [],
    audit_events: Array.isArray(state.audit_events) ? state.audit_events : [],
  };
}

/** A visitor reads these words. They must not speak about saved staff work. */
function publicWords(action: string, accepted: boolean): Pick<Result, "status" | "next_action"> {
  if (action === "submit-public-records-request") {
    return accepted
      ? {status: "Request sent", next_action: "Write down your request number. You need it to check your request."}
      : {status: "Request not sent", next_action: "Check what you typed, then send the request again."};
  }
  if (action === "add-public-records-message") {
    return accepted
      ? {status: "Message sent", next_action: "City staff will read your message."}
      : {status: "Message not sent", next_action: "Check the request number and the contact, then try again."};
  }
  return accepted
    ? {status: "Request found", next_action: "Your request is below."}
    : {status: "Request not found", next_action: "Check the request number and the contact, then try again."};
}

export function createRecordsController(invoke: Invoke) {
  const records = createRecordsClient(invoke);
  const access = createAccessClient(invoke);
  // The paged routes do not carry the fictional demo marker; keep the one the app loaded.
  let demoFixture: object | null = null;

  async function loadRequest(requestId: string) {
    try {
      return await records.requestView(requestId);
    } catch (error) {
      if (!isMissingRoute(error)) throw error;
      return invoke("records_domain_request", {request: {operation: "view", request_id: requestId}});
    }
  }

  async function pagedWork(sharedStaff: boolean, preferredRequestId = "") {
    const [requestsPage, notificationsPage, publicationsPage, auditPage, accessResult] = await Promise.all([
      records.page("requests", {limit: PAGE_LIMIT}),
      records.page("notifications", {limit: PAGE_LIMIT}),
      records.page("publications", {limit: PAGE_LIMIT}),
      records.page("audit", {limit: PAGE_LIMIT}),
      sharedStaff ? Promise.resolve(null) : access.refresh().catch(() => null),
    ]);
    const requests = assertPage(requestsPage, "requests");
    const notifications = assertPage(notificationsPage, "notifications");
    const publications = assertPage(publicationsPage, "publications");
    const audit = assertPage(auditPage, "audit");
    let requestItems = requests.items;
    const wanted = preferredRequestId.trim();
    let target = wanted
      ? requestItems.findIndex(item => item?.id === wanted || item?.request_id === wanted)
      : 0;
    if (target < 0 && wanted && UUID_PATTERN.test(wanted)) {
      try {
        const view = await records.requestView(wanted);
        if (view && typeof view === "object" && view.request_id) {
          requestItems = [view as Record<string, unknown>, ...requestItems];
          target = 0;
        }
      } catch (error) {
        if (!isNotFound(error)) throw error;
      }
    } else if (target >= 0) {
      const summary = requestItems[target];
      const requestId = typeof summary?.request_id === "string" ? summary.request_id : "";
      if (requestId && !Array.isArray(summary.documents)) {
        try {
          const view = await records.requestView(requestId);
          if (view && typeof view === "object") requestItems[target] = {...summary, ...view};
        } catch (error) {
          if (!isNotFound(error)) throw error;
        }
      }
    }
    const accessState = accessSnapshot(accessResult);
    return canonicalWork({
      records_requests: requestItems as State["records_requests"],
      notification_events: notifications.items as State["notification_events"],
      publication_events: publications.items,
      audit_entries: audit.items,
      ...(demoFixture ? {demo_fixture: demoFixture} : {}),
      ...(accessState ? {access: accessState} : {}),
      records_paging: {
        requests: {next_cursor: requests.next_cursor, total: requests.total},
        notifications: {next_cursor: notifications.next_cursor, total: notifications.total},
        publications: {next_cursor: publications.next_cursor, total: publications.total},
        audit: {next_cursor: audit.next_cursor, total: audit.total},
      },
    });
  }

  async function refreshStaff(sharedStaff: boolean, preferredRequestId = "") {
    try {
      return await pagedWork(sharedStaff, preferredRequestId);
    } catch (error) {
      if (!isMissingRoute(error)) throw error;
      const legacy: State = sharedStaff ? await records.refresh(false) :
        await invoke<State>("suite_domain_request", {request: {operation: "state"}});
      if (legacy?.demo_fixture) demoFixture = legacy.demo_fixture;
      return canonicalWork(legacy);
    }
  }

  const refresh = async (publicOnly: boolean, sharedStaff = false, preferredRequestId = "") =>
    publicOnly ? publicWork(await records.refresh(true)) :
      await refreshStaff(sharedStaff, preferredRequestId);

  async function searchRecords(query: string, options: {cursor?: string} = {}) {
    const words = String(query ?? "").trim();
    if (!words) throw {code: "invalid-input", message: "Enter words to search for."};
    if (words.length > 200) throw {code: "invalid-input", message: "The Records search words can be at most 200 characters."};
    try {
      const page = await records.search(words, {limit: SEARCH_LIMIT, cursor: options.cursor ?? ""});
      return {...assertPage(page, "search"), legacy: null as Result | null};
    } catch (error) {
      if (options.cursor || !isMissingRoute(error)) throw error;
      const legacy = await invoke<Result>("suite_domain_request", {request: {operation: "search", query: words}});
      return {items: [] as Record<string, unknown>[], next_cursor: null, total: 0, legacy};
    }
  }

  return {
    refresh,
    loadRequest,
    async page(kind: RecordsPageKind, options: {limit?: number; cursor?: string; q?: string; sharedStaff?: boolean} = {}) {
      return records.page(kind, {limit: options.limit ?? PAGE_LIMIT, cursor: options.cursor ?? "", q: options.q ?? ""});
    },
    search: searchRecords,
    async action(action: string, payload: Record<string, string>, current: RecordsState, sharedStaff = false) {
      let result: Result;
      let preferredRequestId = "";
      if (action === "load-demo-town") {
        result = await invoke<Result>("supervisor_action", {action: "load-records-demo", serviceId: null});
      } else if (isPublicRecordsAction(action)) {
        result = await records.publicAction(action, payload);
        const accepted = result.accepted === true;
        const number = action === "submit-public-records-request" ? /\bREQ-\d+\b/.exec(result.message ?? "")?.[0] : payload.trackingNumber;
        result = {accepted, message: result.message, ...publicWords(action, accepted),
          state: publicWork(result.state, accepted ? number : "")};
      } else if (isRecordsAction(action)) {
        result = await records.action(action, payload, current, sharedStaff) as Result;
        const selected = current.records_requests?.find(item => item.id === payload.recordsRequestId);
        preferredRequestId = String(result.request?.request_id || result.request?.id || selected?.request_id || "");
        if (action === "download-records-attachment" && typeof result.path === "string") {
          result.message = `Private attachment saved to ${result.path} (${String(result.size_bytes)} bytes, SHA-256 ${String(result.sha256)}).`;
        }
      } else if (action === "accessibility-review" || action.startsWith("townlight_access-")) {
        result = await access.action(action, payload, current.access as AccessState | undefined) as Result;
      } else if (action === "search-city-knowledge") {
        const page = await searchRecords(payload.query ?? "");
        if (page.legacy) {
          result = page.legacy;
        } else {
          const items = page.items;
          const total = page.total || items.length;
          result = {
            accepted: true,
            status: "Search complete",
            message: items.length ? `${items.length} of ${total} matching records found.` : "No matching records found.",
            next_action: "Open a result or refine the search terms.",
            search_results: items,
            search_page: {q: (payload.query ?? "").trim(), next_cursor: page.next_cursor, total},
          };
        }
      } else if (action === "open-exports-folder") {
        const folder = payload.folder || "all";
        if (!["all", "records", "access"].includes(folder)) throw new Error("This export folder is not available in the Records candidate.");
        result = await invoke<Result>("open_domain_exports", {request: {folder}});
      } else {
        throw new Error("This operation is not integrated in the Records candidate. No legacy writer was called.");
      }
      // A public answer always has its own state: only the verified request.
      // A paged search leaves the loaded city work as it is.
      if (result.state?.demo_fixture) demoFixture = result.state.demo_fixture;
      const state = action === "search-city-knowledge" && !result.state
        ? undefined
        : result.state ? canonicalWork(result.state) : await refresh(false, sharedStaff, preferredRequestId);
      return {accepted: result.accepted ?? true, action,
        status: result.status ?? (result.accepted === false ? "Needs attention" : "Saved"),
        message: result.message ?? "Records work saved.",
        next_action: isPublicRecordsAction(action) ? result.next_action : "Review the current saved work.", next_steps: result.next_steps ?? [], disclaimer: result.disclaimer ?? "",
        search_results: result.search_results ?? [], state,
        ...(result.search_page ? {search_page: result.search_page} : {})};
    },
  };
}
