/** Canonical Records milestone controller. Never merges a legacy JSON snapshot. */
import {createRecordsClient, isRecordsAction, isPublicRecordsAction} from "./client.ts";
import type {Invoke, RecordsState} from "./client.ts";
import {createAccessClient} from "./access-client.ts";
import type {AccessState} from "./access-client.ts";

type State = RecordsState & {access?: object; demo_fixture?: object | null};
type Result = {accepted?: boolean; message?: string; state?: State; search_results?: unknown[];
  next_steps?: string[]; disclaimer?: string; path?: string; size_bytes?: number; sha256?: string};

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

export function createRecordsController(invoke: Invoke) {
  const records = createRecordsClient(invoke);
  const access = createAccessClient(invoke);
  const refresh = async (publicOnly: boolean, sharedStaff = false) => publicOnly ? publicWork(await records.refresh(true)) :
    canonicalWork(sharedStaff ? await records.refresh(false) :
    await invoke<State>("suite_domain_request", {request:{operation:"state"}}));
  return {
    refresh,
    async action(action: string, payload: Record<string, string>, current: RecordsState, sharedStaff = false) {
      let result: Result;
      if (action === "load-demo-town") {
        result = await invoke<Result>("supervisor_action", {action:"load-records-demo", serviceId:null});
      } else if (isPublicRecordsAction(action)) {
        result = await records.publicAction(action, payload);
        const accepted = result.accepted === true;
        const number = action === "submit-public-records-request" ? /\bREQ-\d+\b/.exec(result.message ?? "")?.[0] : payload.trackingNumber;
        result = {accepted, message: result.message, state: publicWork(result.state, accepted ? number : "")};
      } else if (isRecordsAction(action)) {
        result = await records.action(action, payload, current, sharedStaff) as Result;
        if (action === "download-records-attachment" && typeof result.path === "string") {
          result.message = `Private attachment saved to ${result.path} (${String(result.size_bytes)} bytes, SHA-256 ${String(result.sha256)}).`;
        }
      } else if (action === "accessibility-review" || action.startsWith("townlight_access-")) {
        result = await access.action(action, payload, current.access as AccessState | undefined) as Result;
      } else if (action === "search-city-knowledge") {
        result = await invoke<Result>("suite_domain_request", {request:{operation:"search", query:payload.query ?? ""}});
      } else if (action === "open-exports-folder") {
        const folder = payload.folder || "all";
        if (!["all", "records", "access"].includes(folder)) throw new Error("This export folder is not available in the Records candidate.");
        result = await invoke<Result>("open_domain_exports", {request:{folder}});
      } else {
        throw new Error("This operation is not integrated in the Records candidate. No legacy writer was called.");
      }
      // A public answer always has its own state: only the verified request.
      const state = result.state ? canonicalWork(result.state) : await refresh(false, sharedStaff);
      return {accepted: result.accepted ?? true, action, status: result.accepted === false ? "Needs attention" : "Saved", message: result.message ?? "Records work saved.",
        next_action: "Review the current saved work.", next_steps: result.next_steps ?? [], disclaimer: result.disclaimer ?? "",
        search_results: result.search_results ?? [], state};
    },
  };
}
