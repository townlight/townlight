import { expect, test, type Page } from "@playwright/test";
import { mkdirSync, readFileSync } from "node:fs";

const SHOTS = process.env.PILE_SHOTS || "C:/dev/townlight-build/clerk-pile/shots/w47";
const tauriConfig = JSON.parse(
  readFileSync(new URL("../../src-tauri/tauri.conf.json", import.meta.url), "utf8"),
);
const APP_CSP = Object.entries(tauriConfig.app.security.csp as Record<string, string>)
  .map(([key, value]) => `${key} ${value}`)
  .join("; ");

const IDS = {
  R1: "11111111-1111-4111-8111-111111111101",
  R2: "11111111-1111-4111-8111-111111111102",
  R3: "11111111-1111-4111-8111-111111111103",
  R4: "11111111-1111-4111-8111-111111111104",
  P1: "22222222-2222-4222-8222-222222222201",
  P2: "22222222-2222-4222-8222-222222222202",
  M1: "33333333-3333-4333-8333-333333333301",
  M2: "33333333-3333-4333-8333-333333333302",
  M3: "33333333-3333-4333-8333-333333333303",
  IMPORT: "44444444-4444-4444-8444-444444444401",
};

type BootOptions = {
  firstVisit?: boolean;
  noLaw?: boolean;
  empty?: boolean;
  sharedStaff?: boolean;
  failListOnce?: boolean;
  failSettingsOnce?: boolean;
  denyList?: boolean;
  denySettings?: boolean;
  denyDetail?: boolean;
  delayList?: number;
  delaySettings?: number;
  hostile?: string;
  settingsOverride?: Record<string, any>;
  localAI?: Record<string, any>;
  failLocalAIOnce?: boolean;
  /** So many made-up requests in one confirmed pile, each with its own mark. */
  answerPile?: number;
};

const PILE = "22222222-2222-4222-8222-222222222203";
const memberId = (n: number) => `55555555-5555-4555-8555-${String(n).padStart(12, "0")}`;

async function installMock(page: Page, options: BootOptions = {}) {
  await page.route("**/*", async (route) => {
    if (route.request().resourceType() !== "document") return route.continue();
    const response = await route.fetch();
    await route.fulfill({
      response,
      headers: { ...response.headers(), "content-security-policy": APP_CSP },
    });
  });
  await page.addInitScript(
    ({ ids, options }) => {
      const w = window as any;
      const today = "2027-09-01";
      const clone = (value: any) => (value === undefined ? value : JSON.parse(JSON.stringify(value)));
      const endOfWeek = (date: string) => {
        const base = Date.parse(`${date}T00:00:00Z`);
        const day = new Date(base).getUTCDay();
        const end = new Date(base + ((7 - day) % 7) * 86400000);
        return end.toISOString().slice(0, 10);
      };
      const kindKey = (kind: any) =>
        String(kind || "")
          .toLowerCase()
          .replace(/[\s-]+/g, "_");
      const liveMarks = (item: any) =>
        (Array.isArray(item.marks) ? item.marks : []).filter((m: any) => m && m.state !== "dismissed");
      const livePiles = (item: any) =>
        (Array.isArray(item.piles) ? item.piles : []).filter((p: any) => p && p.state !== "dismissed");

      const item1 = {
        id: ids.R1,
        tracking_number: "REQ-2027-0001",
        requester: "Avery Example",
        contact: "avery@example.invalid",
        received_at: "2027-08-17T09:15:00",
        received_guessed: false,
        due_on: "2027-08-30",
        days_left: -2,
        due_state: "overdue",
        due_reviewed: false,
        text_start: "Please send all trail maintenance schedules for 2026 and 2027.",
        status: "received",
        version: 3,
        piles: [
          { id: ids.P1, relation: "same_request", label: "Trail maintenance schedules", size: 2, state: "pending" },
        ],
        marks: [
          {
            id: ids.M1,
            kind: "too_vague",
            reason: "The request names no record or period a clerk can search.",
            evidence: "all records",
            state: "pending",
          },
        ],
      };
      const item2 = {
        id: ids.R2,
        tracking_number: "REQ-2027-0002",
        requester: "Blake Sample",
        contact: "blake@example.invalid",
        received_at: "2027-09-01T08:00:00",
        received_guessed: true,
        due_on: "2027-09-01",
        days_left: 0,
        due_state: "soon",
        due_reviewed: false,
        text_start: "Please send the 2027 draft budget memo.",
        status: "received",
        version: 1,
        piles: [
          { id: ids.P2, relation: "same_subject", label: "Budget questions", size: 2, state: "pending" },
        ],
        marks: [
          {
            id: ids.M2,
            kind: "needs_reading",
            reason: "This request is a scan with no readable text.",
            evidence: { attachment_names: ["scan.pdf"] },
            state: "pending",
          },
        ],
      };
      const item3 = {
        id: ids.R3,
        tracking_number: "REQ-2027-0003",
        requester: "Casey Muster",
        contact: "casey@example.invalid",
        received_at: "2027-08-31T14:30:00",
        received_guessed: false,
        due_on: "2027-09-06",
        days_left: 5,
        due_state: "later",
        due_reviewed: true,
        text_start: "Please send all police body camera video from 2025.",
        status: "received",
        version: 2,
        piles: [],
        marks: [
          {
            id: ids.M3,
            kind: "not_kept",
            reason: "Your list says the Police Records Unit keeps body camera video.",
            evidence: "body camera",
            state: "pending",
          },
        ],
      };
      const item4 = {
        ...clone(item1),
        id: ids.R4,
        tracking_number: "REQ-2027-0004",
        requester: "Drew Sample",
        text_start: "Please send trail maintenance schedules for 2026 and 2027 too.",
        piles: [],
      };

      const details: Record<string, any> = {
        [ids.R1]: {
          full_text:
            "Please send all trail maintenance schedules for 2026 and 2027.\n\nAlso see https://evil.example/phish and <img src=x onerror=window.__pwned=1><script>window.__pwned=2</script>",
          skipped_days: [{ date: "2027-08-20", why: "Closed day: Town office closed for a power cut" }],
          due_explanation:
            "Received Tuesday 17 August 2027. Day 1 is Wednesday 18 August 2027. Skipped 20 August because the office was closed. The third working day is Monday 30 August 2027.",
          outside_limit_on: null,
          source: {
            kind: "email",
            name: "trail-request.eml",
            message_id: "<msg-1@example.invalid>",
            attachment_names: ["schedule.pdf"],
          },
          has_original: true,
        },
        [ids.R2]: {
          full_text: "Please send the 2027 draft budget memo.",
          skipped_days: [],
          due_explanation: "Received Wednesday 1 September 2027. The due date is today.",
          outside_limit_on: null,
          source: { kind: "upload", name: "scan.pdf", message_id: null, attachment_names: ["scan.pdf"] },
          has_original: true,
        },
        [ids.R3]: {
          full_text: "Please send all police body camera video from 2025.",
          skipped_days: [],
          due_explanation: "Received Tuesday 31 August 2027. Day 1 is Wednesday 1 September 2027.",
          outside_limit_on: null,
          source: { kind: "email", name: "video-request.eml", message_id: null, attachment_names: [] },
          has_original: false,
        },
      };

      const settings = {
        version: 1,
        rule_id: options.firstVisit ? null : "co_cora",
        timezone: "America/Denver",
        after_hours_cutoff: "17:00",
        count_only_open_weekdays: false,
        open_weekdays: [0, 1, 2, 3, 4],
        closed_dates: ["2027-08-20"],
        not_kept: [
          { label: "Police body camera video", phrases: ["body camera", "police video"], kept_by: "Police Records Unit" },
        ],
        rules: [
          {
            id: "co_cora",
            state: "Colorado",
            title: "Colorado Open Records Act",
            days: "3 working days",
            law: "C.R.S. 24-72-203(3)(b)",
            law_url: "https://leg.colorado.gov/crs-24-72-203",
            checked_on: "2026-12-01",
            notes: ["The law presumes three working days is reasonable."],
          },
          {
            id: "ma_public_records",
            state: "Massachusetts",
            title: "Massachusetts public records",
            days: "10 business days",
            law: "M.G.L. c. 66 s. 10",
            law_url: "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleX/Chapter66/Section10",
            checked_on: "2026-12-01",
            notes: ["A Saturday request counts on the next business day."],
          },
        ],
        mailbox: {
          configured: true,
          host: "mail.example.invalid",
          port: 993,
          username: "records@example.invalid",
          folder: "INBOX",
          last_read_at: "2027-08-21 08:00",
          last_problem: null,
        },
      };
      if (options.hostile) settings.not_kept[0].label = `Not kept ${options.hostile}`;
      if (options.settingsOverride) Object.assign(settings, clone(options.settingsOverride));

      const piles: Record<string, any> = {
        [ids.P1]: {
          id: ids.P1,
          relation: "same_request",
          label: "Trail maintenance schedules",
          state: "pending",
          version: 2,
          members: [
            { request: clone(item1), reason: "Both ask for trail maintenance schedules for the same years.", state: "pending" },
            {
              request: clone(item4),
              reason: "This asks for the same trail maintenance schedules.",
              state: "pending",
            },
          ],
        },
        [ids.P2]: {
          id: ids.P2,
          relation: "same_subject",
          label: "Budget questions",
          state: "pending",
          version: 1,
          members: [
            { request: clone(item2), reason: "Both ask about the 2027 town budget.", state: "pending" },
            {
              request: { ...clone(item3), id: "11111111-1111-4111-8111-111111111199", tracking_number: "REQ-2027-0099", text_start: "Please send the 2027 budget calendar." },
              reason: "Both ask about the 2027 town budget calendar.",
              state: "pending",
            },
          ],
        },
      };

      const importRowsSmall = [
        {
          id: "row-1",
          position: 1,
          sender: "Dana Example",
          contact: "dana@example.invalid",
          received_at: "2027-08-30T10:00:00",
          received_guessed: false,
          text_start: "Please send the 2026 trail budget.",
          state: "ready",
          needs_reading: false,
          problem: null,
          attachment_names: [],
        },
        {
          id: "row-2",
          position: 2,
          sender: "Eli Sample",
          contact: "eli@example.invalid",
          received_at: "2027-08-31T11:00:00",
          received_guessed: false,
          text_start: "Please send the meeting minutes for May.",
          state: "ready",
          needs_reading: false,
          problem: null,
          attachment_names: [],
        },
        {
          id: "row-3",
          position: 3,
          sender: "Faye Muster",
          contact: "faye@example.invalid",
          received_at: "2027-09-01T09:00:00",
          received_guessed: true,
          text_start: "Please send the road repair schedule.",
          state: "ready",
          needs_reading: false,
          problem: null,
          attachment_names: ["roads.pdf"],
        },
        {
          id: "row-4",
          position: 4,
          sender: "Gale Example",
          contact: "gale@example.invalid",
          received_at: "2027-09-01T09:30:00",
          received_guessed: false,
          text_start: "Scanned request, no text was read.",
          state: "ready",
          needs_reading: true,
          problem: null,
          attachment_names: ["scan.pdf"],
        },
        {
          id: "row-5",
          position: 5,
          sender: "Harper Sample",
          contact: "harper@example.invalid",
          received_at: null,
          received_guessed: false,
          text_start: "",
          state: "problem",
          needs_reading: false,
          problem: "This row has no request text.",
          attachment_names: [],
        },
        {
          id: "row-6",
          position: 6,
          sender: "Ira Muster",
          contact: "ira@example.invalid",
          received_at: "2027-08-29T12:00:00",
          received_guessed: false,
          text_start: "Please send the 2026 trail budget.",
          state: "already_here",
          needs_reading: false,
          problem: null,
          attachment_names: [],
        },
      ];

      const workRequest = {
        id: ids.R1,
        request_id: ids.R1,
        created_at_unix_seconds: 1,
        updated_at_unix_seconds: 1,
        requester: "Avery Example",
        requester_contact: "avery@example.invalid",
        submitted_via: "request pile",
        public_tracking_number: "REQ-2027-0001",
        summary: "Please send all trail maintenance schedules for 2026 and 2027.",
        deadline: "2027-08-30",
        deadline_basis: "Colorado Open Records Act",
        status: "received",
        assigned_to: "",
        citations: [],
        search_notes: [],
        search_sessions: [],
        exemption_reviews: [],
        exemption_decisions: [],
        fee_line_items: [],
        approval_notes: [],
        messages: [],
        documents: [],
        release_packages: [],
        exports: [],
        timeline: [],
        public_status_events: [],
        response_draft: "",
        approved_at_unix_seconds: null,
        fulfilled_at_unix_seconds: null,
      };
      const work = {
        schema_version: 1,
        demo_fixture: null,
        meeting_bodies: [],
        meeting_members: [],
        agenda_intakes: [],
        meetings: [],
        records_requests: [workRequest],
        code_sources: [],
        code_handoffs: [],
        adopted_legislation: [],
        audit_entries: [],
        publication_events: [],
        notification_events: [],
        access: { reviews: [], audit_events: [] },
      };
      const module = (id: string, display_name: string, role: string) => ({
        id,
        display_name,
        role,
        version: "beta",
        required: id === "townlight_core",
        selectable: id !== "townlight_core",
        installed: true,
        enabled: true,
        contract_ready: true,
        blocked_reason: null,
        dependencies: id === "townlight_core" ? [] : ["townlight_core"],
        proof_required: ["records-beta-acceptance"],
        backup_restore_hooks: [],
        route_count: 1,
        service_count: 1,
        permission_count: 1,
        task_count: 1,
        model_required: false,
      });
      const appState = {
        product_name: "Townlight",
        status_label: "Townlight Records",
        local_only: true,
        domain_authority: "python-records",
        shared_staff: Boolean(options.sharedStaff),
        modules: [
          module("townlight_core", "Townlight Core", "shared platform"),
          module("townlight_records", "Townlight Records", "records workflow"),
          module("townlight_notice", "Townlight Notice", "public notice workflow"),
          module("townlight_access", "Townlight Access", "accessibility review"),
        ],
        module_profiles: [
          {
            id: "records-beta",
            label: "Townlight Records",
            description: "Core + Records + Notice + Access",
            selected: true,
            disabled: false,
            module_count: 4,
          },
        ],
        module_selection: {
          profile_id: "records-beta",
          profile_label: "Townlight Records",
          installed_module_ids: ["townlight_core", "townlight_records", "townlight_notice", "townlight_access"],
          enabled_module_ids: ["townlight_core", "townlight_records", "townlight_notice", "townlight_access"],
          disabled_module_ids: ["townlight_meetings", "townlight_code"],
          last_updated_unix_seconds: 1,
        },
        first_run: { finished: true, status: "Ready", steps: [], locations: {} },
        access: {
          configured: true,
          signed_in: true,
          role: "local-admin",
          operator_email: "clerk@example.invalid",
        },
        health: [],
        city_work: work,
      };

      if (options.noLaw) {
        settings.rule_id = null;
        settings.version = 2;
        for (const item of [item1, item2, item3, item4]) {
          item.due_on = null;
          item.days_left = null;
          item.due_state = "none";
        }
      }
      const db: any = {
        today,
        items: [item1, item2, item3],
        details,
        piles,
        settings,
        work,
        appState,
        importRows: importRowsSmall,
        importColumns: ["Requester", "Email", "Request text", "Received"],
        lastImport: null,
        bigItems: null,
        original: null,
      };
      const flags: any = {
        empty: Boolean(options.empty),
        big: false,
        failOnce: {},
        fail: {},
        deny: {},
        conflictOnce: {},
        delay: {},
        delayNext: {},
        failSuiteState: false,
        missingPaged: false,
      };
      if (options.failListOnce) flags.failOnce["list-pile-requests"] = true;
      if (options.failLocalAIOnce) flags.failOnce["get-pile-local-ai"] = true;
      if (options.failSettingsOnce) flags.failOnce["get-pile-settings"] = true;
      if (options.denyList) flags.deny["list-pile-requests"] = true;
      if (options.denySettings) flags.deny["get-pile-settings"] = true;
      if (options.denyDetail) flags.deny["get-pile-request"] = true;
      if (options.delayList) flags.delay["list-pile-requests"] = options.delayList;
      if (options.delaySettings) flags.delay["get-pile-settings"] = options.delaySettings;

      (db as any).localAI = {
        enabled: false,
        phase: "off",
        step: 0,
        done: 0,
        total: 0,
        seconds_left: null,
        problem: "",
        finished_at: null,
        worker_running: true,
        may_change: true,
        download_bytes: 7222807363,
        models: [],
        ...options.localAI,
      };
      // ---- answers: the same shape and rules as request_pile/answers.py of the service, in small.
      /** SHA-256 of the exact text in UTF-8, as text_hash of the service does it. Without a promise. */
      const textHash = (text: string) => {
        const primes: number[] = [];
        for (let n = 2; primes.length < 64; n += 1) if (primes.every((p) => n % p)) primes.push(n);
        const part = (value: number) => ((value - Math.floor(value)) * 2 ** 32) | 0;
        const k = primes.map((p) => part(Math.cbrt(p)));
        let h = primes.slice(0, 8).map((p) => part(Math.sqrt(p)));
        const input = new TextEncoder().encode(text);
        const size = Math.ceil((input.length + 9) / 64) * 64;
        const bytes = new Uint8Array(size);
        bytes.set(input);
        bytes[input.length] = 0x80;
        new DataView(bytes.buffer).setUint32(size - 4, input.length * 8);
        const turn = (x: number, n: number) => (x >>> n) | (x << (32 - n));
        for (let at = 0; at < size; at += 64) {
          const block = new DataView(bytes.buffer, at, 64);
          const w: number[] = Array.from({ length: 16 }, (_, n) => block.getInt32(n * 4));
          for (let n = 16; n < 64; n += 1) {
            const a = w[n - 15];
            const b = w[n - 2];
            w[n] = (w[n - 16] + (turn(a, 7) ^ turn(a, 18) ^ (a >>> 3)) + w[n - 7] + (turn(b, 17) ^ turn(b, 19) ^ (b >>> 10))) | 0;
          }
          let [a, b, c, d, e, f, g, i] = h;
          for (let n = 0; n < 64; n += 1) {
            const one = (i + (turn(e, 6) ^ turn(e, 11) ^ turn(e, 25)) + ((e & f) ^ (~e & g)) + k[n] + w[n]) | 0;
            const two = ((turn(a, 2) ^ turn(a, 13) ^ turn(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
            [i, g, f, e, d, c, b, a] = [g, f, e, (d + one) | 0, c, b, a, (one + two) | 0];
          }
          h = [a, b, c, d, e, f, g, i].map((value, n) => (value + h[n]) | 0);
        }
        return h.map((value) => (value >>> 0).toString(16).padStart(8, "0")).join("");
      };
      const wordsHash = (id: string) => textHash(String(db.details[id]?.full_text ?? ""));
      const KINDS = ["copies", "not_kept", "question", "acknowledgement"];
      const FIELDS = ["name", "number", "received", "due", "records", "keepers", "missing", "copies"];
      // The exact texts of the service.
      const builtIn: Record<string, string> = {
        copies: "Dear {name},\n\nThis is the answer to your records request {number}, received {received}.\n\nWe release these copies:\n\n{copies}\n\nRecords office",
        not_kept: "Dear {name},\n\nThis is about your records request {number}, received {received}.\n\nThe town does not keep {records}.\n\n{keepers}\n\nIf you think this is wrong, or you want other records, please answer this letter.\n\nRecords office",
        question: "Dear {name},\n\nThis is about your records request {number}, received {received}.\n\nWe need to know more before we can search. Please tell us {missing}.\n\nRecords office",
        acknowledgement: "Dear {name},\n\nWe received your records request on {received}. Its number is {number}.\n\nWe plan to answer by {due}.\n\nRecords office",
      };
      db.answerTexts = KINDS.map((kind) => ({ kind, body: builtIn[kind], built_in: true, version: 0 }));
      db.answers = {};
      db.pileAnswers = {};
      const answerOf = (id: string) =>
        (db.answers[id] ||= { draft: "", approved: null, edited: false, kind: null, letters: [], done: [], copies: [] });
      const markOf = (item: any, kind: string) => liveMarks(item).find((mark: any) => mark.kind === kind);
      const STEPS = ["export", "package", "fulfil", "close"];
      const nextStep = (item: any) => {
        const saved = answerOf(item.id);
        if (item.status === "closed") return "done";
        if (!saved.approved) return "approve";
        const steps = STEPS.filter((step) => step !== "package" || saved.kind !== "not_kept" || markOf(item, "needs_reading"));
        return steps.find((step) => !saved.done.includes(step)) || "done";
      };
      const whyNot = (item: any, wording: any = null): Record<string, string> => {
        const saved = answerOf(item.id);
        const out: Record<string, string> = {};
        // A guessed date never goes into a letter as a fact.
        if (item.received_guessed || item.received_unreadable) {
          for (const { kind, body } of db.answerTexts) {
            const text = wording?.kind === kind ? wording.body : body;
            if (text.includes("{received}")) out[kind] = "The received date is a guess, and nobody has checked it. Confirm or correct the received date first.";
            else if (text.includes("{due}") && !item.due_reviewed)
              out[kind] = "The due date was counted from a guessed received date. Check the received date, or set the due date yourself.";
          }
        }
        if (saved.noCopy) out.copies = "Not every document has a release copy yet. Attach the missing copies first.";
        if (saved.partOnly) out.not_kept = "Only part of this request is about records you do not keep. Answer the other part too.";
        // Suggested and confirmed both say: it still must be read. Only the dismissal says that a person read it.
        if (markOf(item, "needs_reading"))
          out.not_kept = "A file of this request has no text that Townlight can read. Open the file, read it, and press: I read the file.";
        if (!saved.copies.length) out.copies = "No document is attached to this request.";
        if (!markOf(item, "not_kept")) out.not_kept = "Townlight did not find a record from your list in this request.";
        if (markOf(item, "too_vague")?.state !== "confirmed") out.question = "Nobody confirmed that this request is too vague.";
        if (item.status !== "received") out.acknowledgement = "Work on this request already started, so it needs no acknowledgement.";
        return out;
      };
      const readAnswer = (req: any) => {
        const item = db.items.find((entry: any) => entry.id === req.id);
        if (!item) throw { code: "not-found", message: "This request was not found." };
        const saved = answerOf(item.id);
        const step = nextStep(item);
        // As in the service: marked answered counts as answered, also when the close is still missing.
        const done = step === "done" || step === "close";
        const wording = req.pile_id ? db.pileAnswers[req.pile_id] : null;
        const not = whyNot(item, wording);
        let kind = req.kind || null;
        if (done) kind = saved.kind;
        else if (kind && not[kind]) throw { code: "invalid-input", message: not[kind] };
        else if (!kind && saved.approved) kind = saved.kind;
        else if (!kind && saved.draft) kind = ["copies", "not_kept"].find((name) => !not[name]) || null;
        else if (!kind && wording)
          kind = not[wording.kind] || (wording.kind === "not_kept" && saved.moreWords?.length) ? null : wording.kind;
        // A guess that the request asks for more never blocks the kind. Townlight only does not pick it.
        else if (!kind) kind = KINDS.find((name) => !not[name] && !(name === "not_kept" && saved.moreWords?.length)) || null;
        const own = wording?.kind === kind;
        const body = own ? wording.body : db.answerTexts.find((entry: any) => entry.kind === kind)?.body || "";
        const long = (day: string) =>
          new Date(`${day.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-US", {
            timeZone: "UTC", year: "numeric", month: "long", day: "numeric",
          });
        const values: Record<string, string> = {
          name: item.requester,
          number: item.tracking_number,
          received: long(item.received_at),
          due: long(String(item.due_on)),
          records: "police body camera video",
          keepers: "Police Records Unit keeps it.",
          missing: "which record and which dates",
          copies: saved.copies.map((copy: any) => `${copy.title}, ${copy.file_name}`).join("\n"),
        };
        const letter = body.replace(/\{([a-z]+)\}/g, (_: string, name: string) => values[name]);
        // As in the service: a person must choose the letter when the request may ask for more.
        const mayAskMore = Boolean(saved.moreWords?.length) && !not.not_kept && !done && !saved.approved;
        const MAY_ASK_MORE = "The request may ask for more than the records on your list. Read the whole request, then choose the letter.";
        const showSaved = Boolean(saved.draft) && (!kind || done || (!req.standard && ["copies", "not_kept"].includes(kind)));
        const mark = markOf(item, "not_kept");
        const why: Record<string, string> = {
          copies: `${saved.copies.length} released copies are attached.`,
          not_kept:
            mark?.state === "confirmed"
              ? "Robin Clerk confirmed that the town does not keep police body camera video."
              : "Your list says that the town does not keep police body camera video. Nobody has confirmed this yet.",
          question: "Robin Clerk confirmed that this request is too vague.",
          acknowledgement: `This request is new and has no acknowledgement yet.${mayAskMore ? ` ${MAY_ASK_MORE}` : ""}`,
        };
        return clone({
          request_id: item.id,
          number: item.tracking_number,
          kind,
          kinds: KINDS.map((name) => ({ kind: name, can_use: !done && !not[name], why_not: done ? "This request is already answered or closed." : not[name] || null })),
          why: done ? "This request is already answered or closed." : kind ? why[kind] : mayAskMore ? MAY_ASK_MORE : Object.values(not).find((reason) => reason.includes("guessed") || reason.includes("a guess")) || "Townlight has no standard answer for this request. Write your own answer.",
          text: showSaved ? saved.draft : letter,
          source: showSaved ? "saved" : own ? "pile" : "standard",
          before_close: done || !["copies", "not_kept"].includes(kind) ? [] : saved.beforeClose || [],
          more_words: kind === "not_kept" && !done ? saved.moreWords || [] : [],
          copies: saved.copies,
          contact: item.contact,
          saved_response_sha256: textHash(saved.draft),
          approved_response_sha256: saved.approved,
          basis_sha256: kind && !done ? textHash([kind, body, JSON.stringify(values), saved.letters.length].join("|")) : null,
          confirms_mark: kind === "not_kept" && !done && mark?.state !== "confirmed",
          next_step: step,
          ...(db.answerExtra?.[item.id] || {}),
        });
      };
      const saveAnswer = (req: any) => {
        const item = db.items.find((entry: any) => entry.id === req.id);
        const saved = answerOf(item.id);
        const now = readAnswer({ id: req.id, kind: req.kind, pile_id: req.pile_id });
        if (req.words_sha256 !== wordsHash(req.id))
          throw { code: "conflict", message: "The words of the request changed. Reload the request and read it again." };
        if (now.saved_response_sha256 !== req.expected_response_sha256)
          throw { code: "conflict", message: "Someone else changed the answer of this request. Reload and read it again." };
        if (now.basis_sha256 !== req.basis_sha256)
          throw { code: "conflict", message: "The facts behind this letter changed. Reload and read the letter again." };
        if (req.kind === "not_kept" && req.asks_nothing_else !== true)
          throw { code: "invalid-input", message: "Read the whole request. Then tick: It asks for nothing else." };
        const day = (value: string) =>
          new Date(`${value.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-US", {
            timeZone: "UTC", year: "numeric", month: "long", day: "numeric",
          });
        const old = item.received_before && day(item.received_before);
        const used = (db.pileAnswers[req.pile_id] || db.answerTexts.find((entry: any) => entry.kind === req.kind)).body;
        if (old && used.includes("{received}") && req.text.includes(old) && !req.text.includes(day(item.received_at)))
          throw {
            code: "invalid-input",
            message: `The letter still has the old received date, ${old}. The received date is now ${day(item.received_at)}. Correct the letter.`,
          };
        saved.letters.push({ kind: req.kind, text: req.text });
        if (["question", "acknowledgement"].includes(req.kind)) {
          item.status = req.kind === "question" ? "clarification" : "received";
          return readAnswer({ id: req.id, pile_id: req.pile_id });
        }
        saved.draft = req.text;
        saved.approved = textHash(req.text);
        saved.kind = req.kind;
        saved.done = [];
        item.status = "approved";
        const mark = markOf(item, "not_kept");
        if (req.kind === "not_kept" && mark) mark.state = "confirmed";
        return readAnswer({ id: req.id, pile_id: req.pile_id });
      };
      /** Another person saves and approves a letter. */
      db.approveOther = (id: string, text: string) => {
        const saved = answerOf(id);
        Object.assign(saved, { draft: text, approved: textHash(text), kind: "not_kept", done: [] });
        db.items.find((entry: any) => entry.id === id).status = "approved";
      };
      /** finish_steps of domain_client.rs: before each step it reads the answer, compares the approved
       *  hash, and then does the step that the answer names. It stops at the first error. */
      const finishAnswer = (req: any) => {
        const item = db.items.find((entry: any) => entry.id === req.id);
        const saved = answerOf(item.id);
        const done: string[] = [];
        for (;;) {
          const answer = readAnswer({ id: req.id });
          const step = answer.next_step;
          if (step === "approve")
            throw { code: "conflict", message: "This answer is not approved now. Read and approve the letter again." };
          if (answer.approved_response_sha256 !== req.approved_response_sha256)
            throw { code: "conflict", message: "Someone else changed the answer of this request. Reload and read it again." };
          if (step === "done") return answer;
          if (done.at(-1) === step || done.length >= 8)
            throw { code: "not-finished", message: "Townlight did a step, but the request does not show it. Reload the request and look at it before you go on." };
          // As in the service: what is missing on the other tab stops the close with a 4xx.
          if (step !== "export" && saved.beforeClose?.length)
            throw { code: "invalid-input", message: saved.beforeClose[0] };
          if (flags.failStep === step) {
            flags.failStep = "";
            throw { code: flags.failCode || "service-unavailable", message: flags.failText || "Records could not do this step.", outcome_unknown: Boolean(flags.failUnknown) };
          }
          saved.done.push(step);
          (db.steps ||= []).push(`${item.tracking_number}:${step}`);
          if (step === "close") item.status = "closed";
          done.push(step);
          if (flags.copyAfterStep === step) {
            // A copy changed: the approval does not count any more, and each file must be made again.
            flags.copyAfterStep = "";
            Object.assign(saved, { approved: null, done: [] });
            item.status = "drafted";
          }
          if (flags.otherAfterStep === step) {
            flags.otherAfterStep = "";
            db.approveOther(item.id, "Letter B of another clerk.");
          }
        }
      };
      const memberState = (item: any, wording: any): [string, string] => {
        const saved = answerOf(item.id);
        if (item.status === "closed" || saved.done.includes("fulfil")) return ["answered", ""];
        if (saved.approved) return ["approved", ""];
        if (saved.letters.at(-1)?.kind === "question") return ["question_saved", ""];
        const not = whyNot(item, wording);
        const guess = Object.values(not).find((reason) => reason.includes("a guess"));
        if (!wording && guess) return ["needs_look", guess];
        if (wording?.kind === "not_kept" && !not.not_kept && saved.moreWords?.length && !saved.approved)
          return ["needs_look", "The request may ask for more than the records on your list. Read the whole request, then choose the letter."];
        if (wording ? not[wording.kind] : ["copies", "not_kept", "question"].every((kind) => not[kind]))
          return ["needs_look", wording ? not[wording.kind] : "Townlight has no standard answer for this request. Write your own answer."];
        return ["to_approve", ""];
      };
      const pileAnswers = (req: any) => {
        const wording = db.pileAnswers[req.id] || null;
        const all = db.piles[req.id].members.map((member: any) => {
          const item = db.items.find((entry: any) => entry.id === member.request.id) || member.request;
          const [state, why] = member.state === "suggested" ? ["needs_look", "Not confirmed in this pile."] : memberState(item, wording);
          return { request_id: item.id, number: item.tracking_number, name: item.requester, state, why };
        });
        const count = (name: string) => all.filter((member: any) => member.state === name).length;
        const fresh = db.piles[req.id].members.filter((member: any) => member.state === "suggested").length;
        return clone({
          answer: wording,
          counts: {
            total: all.length - fresh,
            new_members: fresh,
            ...Object.fromEntries(["answered", "approved", "question_saved", "to_approve", "needs_look"].map((name) => [name, count(name)])),
          },
          members: all.slice(req.offset, req.offset + req.limit),
          next_request_id:
            (all.find((member: any) => member.state === "to_approve") || all.find((member: any) => member.state === "approved"))?.request_id || null,
        });
      };
      if (options.answerPile) {
        const pileId = "22222222-2222-4222-8222-222222222203";
        const members = Array.from({ length: options.answerPile }, (_, index) => ({
          ...clone(item3),
          id: `55555555-5555-4555-8555-${String(index + 1).padStart(12, "0")}`,
          tracking_number: `REQ-2027-1${String(index + 1).padStart(3, "0")}`,
          requester: `Member ${index + 1} Example`,
          contact: `member${index + 1}@example.invalid`,
          piles: [{ id: pileId, relation: "same_request", label: "Body camera video", size: options.answerPile, state: "confirmed" }],
          marks: [{ ...clone(item3.marks[0]), id: `66666666-6666-4666-8666-${String(index + 1).padStart(12, "0")}` }],
        }));
        for (const item of members) details[item.id] = clone(details[ids.R3]);
        db.items.push(...members);
        piles[pileId] = {
          id: pileId,
          relation: "same_request",
          label: "Body camera video",
          state: "confirmed",
          version: 4,
          members: members.map((item) => ({ request: clone(item), reason: "The same words.", state: "confirmed" })),
        };
      }
      // ---- released copies: the same shape and rules as request_pile/released_before.py, in small.
      (db as any).copies = {};
      (db as any).offers = {};
      const NOT_YET = "Answer this request first. After that you can say who may have this copy.";
      const OTHER_TITLE = "This title may also name the earlier request or the person who asked. Write another title.";
      const ownCopies = (id: string) => {
        const item = db.items.find((entry: any) => entry.id === id);
        const answered = ["done", "close"].includes(nextStep(item));
        return (db.copies[id] || []).map((copy: any) => (answered || copy.reused ? copy : { ...copy, can_offer: false, why_not: NOT_YET }));
      };
      const decideCopy = (req: any) => {
        const copy = (db.copies[req.id] || []).find((entry: any) => entry.copy_id === req.copy_id);
        const shown = ownCopies(req.id).find((entry: any) => entry.copy_id === req.copy_id);
        if (!copy) throw { code: "not-found", message: "This copy was not found." };
        if (copy.version !== req.version) throw { code: "conflict", message: "Someone else changed this choice. Reload and try again." };
        if (copy.reused || shown.why_not === NOT_YET || (req.audience === "anyone" && !shown.can_offer))
          throw { code: "invalid-input", message: shown.why_not };
        if (req.audience === "withdrawn" && !req.reason.trim())
          throw { code: "invalid-input", message: "Write why this copy must not be offered any more." };
        if (req.audience === "anyone" && copy.needs_check && !req.checked)
          throw { code: "invalid-input", message: "Check first that this copy is not about a private person." };
        Object.assign(copy, {
          audience: req.audience, reason: req.reason, decided_by: "Dana Lee", decided_on: today,
          ...(req.audience === "anyone" && copy.held_after ? { waiting: copy.held_after } : {}),
          version: copy.version + 1, needs_check: Boolean(copy.warning) || req.audience === "withdrawn",
        });
        // The same file leaves every private page.
        if (req.audience === "withdrawn") {
          for (const site of Object.values(db.sites || {}) as any[]) {
            for (const release of site.releases) if (release.copy_id === req.copy_id && release.state === "on_page") Object.assign(release, { state: "taken_back", taken_back_by: "Dana Lee", taken_back_at: "2027-09-01T11:00:00-06:00", reason: req.reason });
          }
        }
        return clone(copy);
      };
      const attachCopy = (req: any) => {
        const offer = (db.offers[req.id]?.items || []).find((entry: any) => entry.copy_id === req.copy_id);
        if (!offer || offer.version !== req.version || offer.sha256 !== req.sha256)
          throw { code: "conflict", message: "This copy is no longer offered to others. Reload the page." };
        if (offer.attached) throw { code: "conflict", message: "This copy is already attached to this request." };
        if (offer.status === "redacted copy" && !req.reason.trim())
          throw { code: "invalid-input", message: "Write your own reason for the blacked-out parts." };
        const title = req.title || offer.title;
        if (offer.needs_title && title.includes(offer.title)) throw { code: "invalid-input", message: req.title ? OTHER_TITLE : offer.title_note };
        offer.attached = true;
        const saved = answerOf(req.id);
        saved.copies.push({ id: `new-${offer.copy_id}`, title, file_name: offer.new_file_name, status: offer.status, sha256: offer.sha256 });
        Object.assign(saved, { approved: null, done: [] });
        (db.copies[req.id] ||= []).push({
          ...offer, copy_id: `new-${offer.copy_id}`, title, file_name: offer.new_file_name, audience: null, reason: "", decided_by: "", decided_on: null, version: 0, warning: "",
          needs_check: false, can_offer: false, reused: true, stopped: false, first_number: offer.number, given_to_answers: 0,
          why_not: "This copy was released before, for an earlier request. Who may have it is answered there.",
        });
        return { attached: true, copy_id: offer.copy_id, sha256: offer.sha256 };
      };
      // ---- the town website: the same shape and rules as requests/website.py of the service, in small.
      db.settings.website ||= { on: false, contact: "", version: 0 };
      db.sites = {};
      db.connection = {
        connected: true, paused: false, problem: "", origin: "https://town.example", last_connected_at: "2027-09-01T10:15:00-06:00", answers_now: true,
        waiting: 0, oldest_waiting_at: null, unreadable: 0, told_open: false, told_at: "2027-09-01T10:15:00-06:00", stuck: 0,
      };
      const AT = "2027-09-01T11:00:00-06:00";
      const UNTIL = "2027-10-01T11:00:00-06:00";
      const isAnswered = (item: any) => ["done", "close"].includes(nextStep(item));
      const siteOf = (item: any) => {
        const saved = db.sites[item.id];
        if (!saved) return null;
        const can = isAnswered(item) && !saved.blocked;
        return {
          sent_at: saved.sent_at, can_put: can,
          why_not: can ? null : saved.blocked || "Answer this request first. After that you can put the answer on the private page.",
          answer_text: can ? answerOf(item.id).draft : "", copies: can ? saved.copies : [], days: 30, releases: saved.releases,
          link_changed_at: saved.link_changed_at || null, link_changed_by: saved.link_changed_by || "",
        };
      };
      const detailOf = (id: string) => {
        const item = db.items.find((entry: any) => entry.id === id);
        if (!item) throw { code: "not-found", message: "The request was not found." };
        return clone({ ...item, ...(db.details[item.id] || {}), words_sha256: wordsHash(item.id), website: siteOf(item) });
      };
      const live = (release: any) => ["on_page", "stopped"].includes(release.state);
      const putOnPage = (req: any) => {
        const item = db.items.find((entry: any) => entry.id === req.id);
        const site = db.sites[req.id];
        const shown = siteOf(item)!;
        if (Number(req.version) !== Number(item.version)) throw { code: "conflict", message: "Someone else changed this request. Look at it again." };
        if (!shown.can_put) throw { code: "invalid-input", message: shown.why_not };
        if (!req.answer && !req.copy_ids.length) throw { code: "invalid-input", message: "Tick the answer or at least one file." };
        const base = { state: "on_page", why_stopped: "", put_by: "Dana Lee", put_at: AT, until: UNTIL, first_sent_at: null, last_sent_at: null, taken_back_by: "", taken_back_at: null, reason: "" };
        const rows = [
          ...(req.answer ? [{ ...base, kind: "answer", copy_id: null, file_name: "", size_bytes: 0, sha256: "" }] : []),
          ...req.copy_ids.map((id: string) => {
            const copy = site.copies.find((entry: any) => entry.copy_id === id);
            return { ...base, kind: "file", copy_id: id, file_name: copy.file_name, size_bytes: copy.size_bytes, sha256: "ab".repeat(32) };
          }),
        ];
        for (const row of rows) {
          if (site.releases.some((other: any) => live(other) && other.kind === row.kind && other.copy_id === row.copy_id))
            throw { code: "invalid-input", message: "This is already on the private page. Take it back first." };
        }
        for (const row of flags.putOther ? rows.slice(1) : rows) {
          db.releaseCount = (db.releaseCount || 0) + 1;
          site.releases.push({ id: `99999999-9999-4999-8999-${String(db.releaseCount).padStart(12, "0")}`, ...row });
        }
        item.version += 1;
        return detailOf(req.id);
      };
      const takeBack = (release: any, reason: string) =>
        Object.assign(release, { state: "taken_back", taken_back_by: "Dana Lee", taken_back_at: AT, reason });
      const state = { calls: [] as any[], opened: [] as any[], db: db as any, flags };
      w.__pile = state;

      const liveItem = (item: any) => {
        const fresh = db.items.find((entry: any) => entry.id === item.id);
        return fresh ? clone(fresh) : clone(item);
      };
      const needsLook = (item: any) =>
        liveMarks(item).some((mark: any) => kindKey(mark.kind) === "needs_reading") ||
        Boolean(item.received_guessed) ||
        !item.requester ||
        item.due_state === "none";
      const countsFor = (list: any[]) => {
        const end = endOfWeek(today);
        return {
          open: list.length,
          overdue: list.filter((item) => item.due_state === "overdue").length,
          due_this_week: list.filter((item) => item.due_on >= today && item.due_on <= end).length,
          needs_look: list.filter(needsLook).length,
          too_vague: list.filter((item) =>
            liveMarks(item).some((mark: any) => ["too_vague", "vague"].includes(kindKey(mark.kind))),
          ).length,
          not_kept: list.filter((item) =>
            liveMarks(item).some((mark: any) => ["not_kept", "not_kept_here"].includes(kindKey(mark.kind))),
          ).length,
          repeats: list.filter((item) => livePiles(item).length > 0).length,
        };
      };
      const matchesView = (item: any, view: string) => {
        if (view === "overdue") return item.due_state === "overdue";
        if (view === "due_this_week")
          return Boolean(item.due_on) && item.due_on >= today && item.due_on <= endOfWeek(today);
        if (view === "repeats") return livePiles(item).length > 0;
        if (view === "too_vague")
          return liveMarks(item).some((mark: any) => ["too_vague", "vague"].includes(kindKey(mark.kind)));
        if (view === "not_kept")
          return liveMarks(item).some(
            (mark: any) => ["not_kept", "not_kept_here"].includes(kindKey(mark.kind)),
          );
        if (view === "needs_look") return needsLook(item);
        if (view === "answered_you") return Boolean(db.sites[item.id]?.wrote_back);
        if (view === "answered") return ["done", "close"].includes(nextStep(item));
        return true;
      };
      const ensureBig = () => {
        if (db.bigItems) return db.bigItems;
        db.bigItems = Array.from({ length: 2400 }, (_, index) => ({
          id: `44444444-4444-4444-8444-${String(index + 1).padStart(12, "0")}`,
          tracking_number: `REQ-2027-${String(index + 1).padStart(4, "0")}`,
          requester: `Requester ${String(index + 1).padStart(4, "0")}`,
          contact: `requester${index + 1}@example.invalid`,
          received_at: "2027-08-25T09:00:00",
          received_guessed: false,
          due_on: "2027-09-06",
          days_left: 5,
          due_state: "later",
          due_reviewed: false,
          text_start: `Request number ${index + 1} about fictional town records.`,
          status: "received",
          version: 1,
          piles: [],
          marks: [],
        }));
        return db.bigItems;
      };
      const addableRow = (row: any) =>
        !(row.problem || row.state === "problem") && row.state !== "already_here";
      const buildImport = (meta: any, offset: number, limit: number) => {
        const rows = Array.isArray(meta?.rows) ? meta.rows : [];
        const counts = {
          rows: rows.length,
          ready: rows.filter(addableRow).length,
          problem: rows.filter((row: any) => row.problem || row.state === "problem").length,
          needs_reading: rows.filter((row: any) => row.needs_reading || row.state === "needs_reading").length,
          already_here: rows.filter((row: any) => row.state === "already_here").length,
        };
        return {
          id: ids.IMPORT,
          source_kind: meta.source_kind,
          source_name: meta.source_name,
          state: "preview",
          counts,
          mapping: null,
          columns: db.importColumns,
          total: rows.length,
          rows: clone(rows.slice(offset, offset + limit)),
        };
      };

      const countNames: Record<string, string> = {
        documents: "document_count",
        messages: "message_count",
        timeline: "timeline_count",
        search_sessions: "search_session_count",
        exemption_decisions: "exemption_decision_count",
        fee_line_items: "fee_line_item_count",
        release_packages: "release_package_count",
        public_status_events: "public_status_event_count",
        clarification_notes: "clarification_note_count",
        search_notes: "search_note_count",
      };
      const requestSummary = (request: any) => {
        const summary: any = { ...request };
        for (const key of Object.keys(countNames)) {
          summary[countNames[key]] = Array.isArray(request[key]) ? request[key].length : 0;
          delete summary[key];
        }
        for (const key of ["citations", "exemption_reviews", "exports", "approval_notes"]) delete summary[key];
        return summary;
      };
      const newestFirst = (items: any[]) => [...items].sort((a, b) => {
        const time = (Number(b?.created_at_unix_seconds) || 0) - (Number(a?.created_at_unix_seconds) || 0);
        return time || String(b?.id || "").localeCompare(String(a?.id || ""));
      });
      const pageOf = (all: any[], req: any, project: (item: any) => any = (item) => item, filter = true) => {
        const limit = Math.min(100, Math.max(1, Number(req.limit) || 50));
        const q = String(req.q || "").trim().toLowerCase();
        const matched = filter && q ? all.filter((item) => JSON.stringify(item).toLowerCase().includes(q)) : all;
        const start = req.cursor ? Number(String(req.cursor).replace(/^offset_/, "")) || 0 : 0;
        const slice = matched.slice(start, start + limit);
        return {
          items: clone(slice.map(project)),
          next_cursor: start + limit < matched.length ? `offset_${start + limit}` : null,
          total: matched.length,
        };
      };
      const requestHaystack = (request: any) => [
        request.requester, request.summary, request.public_tracking_number, request.status, request.assigned_to,
        request.requester_contact, request.submitted_via, request.deadline_basis,
        ...(request.messages || []).map((message: any) => [message.author, message.author_role, message.body].join(" ")),
        ...(request.documents || []).map((document: any) => [document.title, document.citation, document.status].join(" ")),
        ...(request.search_sessions || []).map((session: any) => [session.query, session.locations, session.reviewer].join(" ")),
        ...(request.exemption_decisions || []).map((decision: any) => [decision.source, decision.finding, decision.kind].join(" ")),
        ...(request.timeline || []).map((entry: any) => [entry.action, entry.actor, entry.note].join(" ")),
      ].join(" ").toLowerCase();

      const finish = async (req: any) => {
        const op = req.operation;
        const failOnceNow = Boolean(flags.failOnce[op]);
        if (failOnceNow) flags.failOnce[op] = false;
        if (flags.delayNext[op]?.length) {
          const ms = flags.delayNext[op].shift();
          if (ms) await new Promise((resolve) => setTimeout(resolve, ms));
        } else if (flags.delay[op]) await new Promise((resolve) => setTimeout(resolve, flags.delay[op]));
        if (flags.deny[op]) throw { code: "access-denied", message: "Denied for this test." };
        if (failOnceNow) {
          throw new Error(flags.failMessage || flags.fail[op] || "The service is offline for this test.");
        }
        if (flags.fail[op]) throw new Error(flags.failMessage || "The service is offline for this test.");
        if (flags.refuse?.[op]) {
          const refused = flags.refuse[op];
          if (refused && typeof refused === "object") {
            throw {
              code: refused.code || "invalid-input",
              message: refused.message || "",
              ...(refused.document !== undefined ? { document: refused.document } : {}),
            };
          }
          throw { code: "invalid-input", message: refused };
        }
        const conflict = () => {
          if (flags.conflictOnce[op]) {
            flags.conflictOnce[op] = false;
            throw { code: "conflict", message: "Records reported a conflict." };
          }
        };
        switch (op) {
          case "get-pile-settings":
            return clone(db.settings);
          case "save-pile-settings": {
            conflict();
            if (Number(req.version) !== Number(db.settings.version)) {
              throw { code: "conflict", message: "Records reported a conflict." };
            }
            db.settings = {
              ...db.settings,
              rule_id: req.rule_id ?? null,
              after_hours_cutoff: req.after_hours_cutoff,
              count_only_open_weekdays: req.count_only_open_weekdays,
              open_weekdays: req.open_weekdays,
              closed_dates: req.closed_dates,
              not_kept: req.not_kept,
              version: Number(db.settings.version) + 1,
            };
            if (!db.settings.rule_id) {
              for (const item of db.items) {
                if (item.due_reviewed) continue;
                item.due_on = null;
                item.days_left = null;
                item.due_state = "none";
              }
            }
            return clone(db.settings);
          }
          case "save-pile-mailbox": {
            conflict();
            db.settings.mailbox = {
              configured: true,
              host: req.host,
              port: req.port,
              username: req.username,
              folder: req.folder,
              last_read_at: null,
              last_problem: null,
            };
            return clone(db.settings.mailbox);
          }
          case "forget-pile-mailbox": {
            const signedInKind = db.settings.mailbox.kind;
            db.settings.mailbox = {
              configured: false,
              host: "",
              port: 993,
              username: "",
              folder: "INBOX",
              last_read_at: null,
              last_problem: null,
            };
            if (signedInKind === "google") {
              return {
                ...clone(db.settings.mailbox),
                message: "Sign-in forgotten on this PC. No mail was changed. Townlight also told Google to end the permission.",
              };
            }
            if (signedInKind === "microsoft") {
              return {
                ...clone(db.settings.mailbox),
                message: "Sign-in forgotten on this PC. No mail was changed. To remove Townlight's permission at Microsoft too, ask your administrator to delete the app registration.",
              };
            }
            return clone(db.settings.mailbox);
          }
          case "start-pile-mailbox-sign-in": {
            conflict();
            const id = "11111111-1111-4111-8111-111111111777";
            db.mailSignIn = {
              id,
              state: flags.signInState || "waiting",
              signed_in_as: flags.signInAs || "",
              message: flags.signInMessage || "",
              ends_at: "2027-08-21 08:10",
              kind: req.kind,
              client_id: req.client_id || "",
              tenant_id: req.tenant_id || "",
            };
            return {
              id,
              open_url:
                req.kind === "microsoft"
                  ? "https://login.microsoftonline.com/11111111-1111-4111-8111-111111111111/oauth2/v2.0/authorize?state=made-up-state"
                  : "https://accounts.google.com/o/oauth2/v2/auth?state=made-up-state",
              ends_at: "2027-08-21 08:10",
            };
          }
          case "get-pile-mailbox-sign-in": {
            if (!db.mailSignIn || db.mailSignIn.id !== req.id) {
              throw { code: "not-found", message: "The sign-in is not open any more. Sign in again." };
            }
            if (flags.signInNext) {
              db.mailSignIn = { ...db.mailSignIn, ...flags.signInNext };
              flags.signInNext = null;
            }
            return clone({
              id: db.mailSignIn.id,
              state: db.mailSignIn.state,
              signed_in_as: db.mailSignIn.signed_in_as,
              message: db.mailSignIn.message,
              ends_at: db.mailSignIn.ends_at,
            });
          }
          case "use-pile-mailbox-sign-in": {
            conflict();
            if (!db.mailSignIn || db.mailSignIn.state !== "ready") {
              throw { code: "invalid", message: "The sign-in is not finished yet." };
            }
            if (Number(req.version) !== Number(db.settings.version)) {
              throw { code: "conflict", message: "Records reported a conflict." };
            }
            db.settings.mailbox = {
              kind: db.mailSignIn.kind,
              address: "records@example.invalid",
              shared: false,
              client_id: db.mailSignIn.client_id || "22222222-2222-4222-8222-222222222222",
              tenant_id: db.mailSignIn.kind === "microsoft"
                ? db.mailSignIn.tenant_id || "11111111-1111-4111-8111-111111111111"
                : "",
              signed_in_as: db.mailSignIn.signed_in_as || "records@example.invalid",
              signed_in_at: "2027-08-21 08:01",
              read_from: null,
              configured: true,
              host: "",
              port: 993,
              username: "",
              folder: "Inbox",
              last_read_at: null,
              last_problem: null,
            };
            db.settings.version = Number(db.settings.version) + 1;
            db.mailSignIn = null;
            return clone(db.settings.mailbox);
          }
          case "cancel-pile-mailbox-sign-in": {
            db.mailSignIn = null;
            return {};
          }
          case "get-pile-local-ai":
            return clone(db.localAI);
          case "set-pile-local-ai":
            db.localAI = { ...db.localAI, enabled: req.enabled, phase: req.enabled ? "waiting" : "off" };
            return {
              ...clone(db.localAI),
              message: req.enabled ? "" : db.localAIMessage || "",
              piles_wait: Boolean((db.localAIWaits || []).shift()),
            };
          case "forget-pile-mailbox": {
            db.settings.mailbox = {
              configured: false,
              host: "",
              port: 993,
              username: "",
              folder: "INBOX",
              last_read_at: null,
              last_problem: null,
            };
            return clone(db.settings.mailbox);
          }
          case "create-pile-import": {
            conflict();
            const files = Array.isArray(req.files) ? req.files : [];
            db.lastImport = {
              source_kind: "files",
              source_name: files.map((file: any) => file.file_name).join(", "),
              rows: db.importRows,
            };
            return buildImport(db.lastImport, 0, 100);
          }
          case "create-pile-mailbox-import": {
            conflict();
            db.lastImport = {
              source_kind: "mailbox",
              source_name: "Mailbox new messages",
              rows: db.importRows,
            };
            return buildImport(db.lastImport, 0, 50);
          }
          case "get-pile-import": {
            const meta = db.lastImport || { source_kind: "files", source_name: "Import", rows: db.importRows };
            return buildImport(meta, Number(req.offset) || 0, Number(req.limit) || 50);
          }
          case "add-pile-import": {
            conflict();
            const rows = db.lastImport?.rows || db.importRows;
            const leave = Array.isArray(req.leave_out) ? req.leave_out.map(String) : [];
            const added = rows.filter((row: any) => addableRow(row) && !leave.includes(String(row.id))).length;
            return {
              added,
              left_out: leave.length,
              already_here: rows.filter((row: any) => row.state === "already_here").length,
              problems: rows.filter((row: any) => row.problem || row.state === "problem").length,
              piles: 2,
              marks: 3,
              message: (db.addMessages || []).shift() || "Due dates were counted and suggestions were refreshed.",
              piles_wait: Boolean((db.addWaits || []).shift()),
            };
          }
          case "discard-pile-import":
            return { id: req.id, state: "discarded" };
          case "list-pile-requests": {
            let all = flags.empty ? [] : flags.big ? ensureBig() : db.items;
            const counts = countsFor(all);
            let filtered = all.filter((item: any) => matchesView(item, req.view || "due"));
            const search = String(req.search || "").trim().toLowerCase();
            if (search) {
              filtered = filtered.filter((item: any) =>
                `${item.tracking_number} ${item.requester} ${item.text_start}`.toLowerCase().includes(search),
              );
            }
            const offset = Number(req.offset) || 0;
            const limit = Math.min(Number(req.limit) || 50, 100);
            return {
              total: filtered.length,
              website: flags.noWebsite ? undefined : {
                on: db.settings.website.on,
                new_since_yesterday: Number(db.newSinceYesterday) || 0,
                answered_you: all.filter((item: any) => db.sites[item.id]?.wrote_back).length,
              },
              counts,
              today,
              items: clone(filtered.slice(offset, offset + limit)),
            };
          }
          case "get-pile-request": {
            return detailOf(req.id);
          }
          case "get-records-website-connection":
            return clone(db.connection);
          case "resume-records-website":
            Object.assign(db.connection, { connected: true, paused: false, problem: "", origin: "https://town.example" });
            return clone(db.connection);
          case "save-records-website": {
            conflict();
            const saved = db.settings.website;
            if (Number(req.version) !== Number(saved.version))
              throw { code: "conflict", message: "The settings were changed by someone else. Reload and try again." };
            if (req.on && !req.contact.trim())
              throw { code: "invalid-input", message: "Write first who helps people: the name of the office, a phone number or an email." };
            db.settings = { ...db.settings, website: { on: req.on, contact: req.contact, version: saved.version + 1 } };
            return clone(db.settings);
          }
          case "put-on-private-page": {
            conflict();
            const page = putOnPage(req);
            if (flags.losePut) throw { code: "operation-outcome-unknown", message: "The answer did not come back.", outcome_unknown: true };
            return page;
          }
          case "take-back-from-private-page": {
            const release = db.sites[req.id].releases.find((entry: any) => entry.id === req.release_id);
            if (!req.reason.trim()) throw { code: "invalid-input", message: "Write why you take this back." };
            if (release.state !== "taken_back") takeBack(release, req.reason);
            db.items.find((entry: any) => entry.id === req.id).version += 1;
            return detailOf(req.id);
          }
          case "make-new-private-link": {
            conflict();
            const item = db.items.find((entry: any) => entry.id === req.id);
            if (Number(req.version) !== Number(item.version)) throw { code: "conflict", message: "Someone else changed this request. Look at it again." };
            item.version += 1;
            Object.assign(db.sites[req.id], { link_changed_at: AT, link_changed_by: "Dana Lee" });
            if (flags.loseLink) throw { code: "operation-outcome-unknown", message: "The answer did not come back.", outcome_unknown: true };
            db.linkCount = (db.linkCount || 0) + 1;
            const token = `made-up-token-${db.linkCount}`.padEnd(43, "x");
            return clone({ token, path: `/records-requests/private/${token}/`, website: siteOf(item) });
          }
          case "get-pile-request-original":
            return clone(db.original || { file_name: "original.pdf", media_type: "application/pdf", content_base64: "U3ludGhldGlj" });
          case "set-pile-due-date": {
            conflict();
            const item = db.items.find((entry: any) => entry.id === req.id);
            if (!item) throw { code: "not-found", message: "The request was not found." };
            if (Number(req.version) !== Number(item.version)) {
              throw { code: "conflict", message: "Records reported a conflict." };
            }
            if (req.due_on === null && !db.settings.rule_id) {
              throw { code: "invalid-input", message: "No law rule is chosen yet, so there is no counted due date to accept." };
            }
            if (typeof req.due_on === "string" && req.due_on) item.due_on = req.due_on;
            item.due_reviewed = true;
            item.version = Number(item.version) + 1;
            const diff = Math.round(
              (Date.parse(`${item.due_on}T00:00:00Z`) - Date.parse(`${today}T00:00:00Z`)) / 86400000,
            );
            item.days_left = diff;
            item.due_state = diff < 0 ? "overdue" : diff <= 2 ? "soon" : "later";
            return clone(item);
          }
          case "set-pile-received-date": {
            conflict();
            const item = db.items.find((entry: any) => entry.id === req.id);
            if (!item) throw { code: "not-found", message: "This request was not found." };
            if (req.version !== item.version)
              throw { code: "conflict", message: "The request was changed by someone else. Reload and try again." };
            if (["closed", "fulfilled"].includes(item.status))
              throw { code: "conflict", message: "This request is already answered or closed." };
            if (req.received_on > today) throw { code: "invalid-input", message: "The received date cannot be in the future." };
            const moved = req.received_on && req.received_on !== item.received_at.slice(0, 10);
            if (moved) item.received_before = item.received_at;
            if (moved) item.received_at = `${req.received_on}T12:00:00-06:00`;
            Object.assign(item, {
              received_guessed: false,
              received_unreadable: false,
              received_checked: true,
              received_checked_by: "Dana Lee",
              received_checked_at: "2027-09-01T09:00:00-06:00",
              version: item.version + 1,
            });
            if (!item.due_reviewed) {
              item.due_on = "2027-09-02";
              db.details[item.id].due_explanation = `Counted again from ${item.received_at.slice(0, 10)}.`;
            }
            const letter = answerOf(item.id);
            if (moved && letter.approved) Object.assign(letter, { approved: null, done: [] });
            return clone({
              ...item,
              notice: item.due_reviewed
                ? "A person set or checked the due date, so it did not change. Check that it still fits the received date."
                : "",
            });
          }
          case "decide-pile-mark": {
            conflict();
            let found: any = null;
            for (const item of db.items) {
              const mark = (item.marks || []).find((entry: any) => entry.id === req.id);
              if (mark) {
                const reading = mark.kind === "needs_reading" && req.decision === "dismiss" && mark.state === "confirmed";
                if (["confirmed", "dismissed"].includes(mark.state) && !reading)
                  throw { code: "conflict", message: "This mark was already decided." };
                mark.state = req.decision === "confirm" ? "confirmed" : "dismissed";
                found = mark;
              }
            }
            if (!found) throw { code: "not-found", message: "The mark was not found." };
            return clone(found);
          }
          case "get-pile": {
            const pile = db.piles[req.id];
            if (!pile) throw { code: "not-found", message: "The pile was not found." };
            return clone({
              ...pile,
              members: pile.members.map((member: any) => ({
                ...member,
                request: liveItem(member.request),
              })),
            });
          }
          case "decide-pile": {
            conflict();
            const pile = db.piles[req.id];
            if (!pile) throw { code: "not-found", message: "The pile was not found." };
            if (Number(req.version) !== Number(pile.version)) {
              throw { code: "conflict", message: "Records reported a conflict." };
            }
            const decision = req.decision === "confirm" || req.decision === "dismiss" ? req.decision : "dismiss";
            const remove = Array.isArray(req.remove) ? req.remove.map(String) : [];
            if (decision === "confirm") {
              pile.members = pile.members
                .filter((member: any) => !remove.includes(String(member.request.id)))
                .map((member: any) =>
                  member.state === "suggested" ? { ...member, state: "confirmed" } : member,
                );
              pile.state = "confirmed";
              pile.new_members = 0;
              for (const item of db.items) {
                item.piles = (item.piles || []).map((entry: any) =>
                  entry.id === pile.id ? { ...entry, state: "confirmed", size: pile.members.length } : entry,
                );
              }
            } else if (pile.state === "confirmed") {
              // New suggestions on a confirmed pile: dismiss removes only those new members.
              pile.members = pile.members.filter(
                (member: any) =>
                  !(member.state === "suggested" && remove.includes(String(member.request.id))),
              );
              pile.new_members = 0;
            } else {
              pile.state = "dismissed";
              for (const item of db.items) {
                item.piles = (item.piles || []).filter((entry: any) => entry.id !== pile.id);
              }
            }
            pile.version = Number(pile.version) + 1;
            return clone({
              ...pile,
              members: pile.members.map((member: any) => ({
                ...member,
                request: liveItem(member.request),
              })),
            });
          }
          case "get-answer-texts":
            return clone({ texts: db.answerTexts, fields: FIELDS });
          case "save-answer-text": {
            conflict();
            const text = db.answerTexts.find((entry: any) => entry.kind === req.kind);
            if (text.version !== req.version)
              throw { code: "conflict", message: "Someone else changed this text. Reload and try again." };
            if (/\{(?!(name|number|received|due|records|keepers|missing|copies)\})/.test(req.body || ""))
              throw { code: "invalid-input", message: "The text has a field that Townlight does not know. Use only the fields in the list." };
            Object.assign(text, req.body === null
              ? { body: builtIn[req.kind], built_in: true, version: text.version + 1 }
              : { body: req.body, built_in: false, version: text.version + 1 });
            return clone({ texts: db.answerTexts, fields: FIELDS });
          }
          case "requests-page":
            return pageOf(newestFirst(db.work.records_requests || []), req, requestSummary);
          case "request-view": {
            const found = (db.work.records_requests || []).find((item: any) => (
              item.id === req.request_id || item.request_id === req.request_id
            ));
            if (!found) throw { code: "not-found", message: "The Records request or operation was not found. Refresh before continuing." };
            return clone(found);
          }
          case "notifications-page":
            return pageOf(newestFirst(db.work.notification_events || []), req);
          case "publications-page":
            return pageOf(newestFirst(db.work.publication_events || []), req);
          case "audit-page":
            return pageOf([...(db.work.audit_entries || [])].sort((a, b) => String(b?.id || "").localeCompare(String(a?.id || ""))), req);
          case "search-records": {
            const q = String(req.q || "").trim();
            if (!q) throw { code: "invalid-input", message: "Enter words to search for." };
            const needle = q.toLowerCase();
            const rank: Record<string, number> = { request: 0, notification: 1, publication: 2, audit: 3 };
            const found: any[] = [];
            for (const request of newestFirst(db.work.records_requests || [])) {
              if (!requestHaystack(request).includes(needle)) continue;
              found.push({ module_id: "townlight_records", kind: "request", id: request.id, request_id: request.request_id,
                title: `Records request: ${request.requester}`, snippet: request.summary,
                citation: (request.citations || [])[0] || request.public_tracking_number || "Local records request", status: request.status });
            }
            for (const event of newestFirst((db.work.notification_events || []).filter((entry: any) => entry.module_id === "townlight_records"))) {
              if (![event.subject, event.body, event.audience, event.channel, event.status].join(" ").toLowerCase().includes(needle)) continue;
              found.push({ module_id: "townlight_core", kind: "notification", id: event.id, title: `Notification: ${event.subject}`,
                snippet: event.body, citation: event.channel, status: event.status });
            }
            for (const event of newestFirst(db.work.publication_events || [])) {
              if (![event.source_module, event.record_type, event.source_record_id, event.public_payload, event.payload_hash].join(" ").toLowerCase().includes(needle)) continue;
              found.push({ module_id: event.source_module, kind: "publication", id: event.id, title: `${event.record_type}: ${event.source_record_id}`,
                snippet: String(event.public_payload || "").slice(0, 1000), citation: String(event.payload_hash || "").slice(0, 12), status: "published" });
            }
            for (const entry of [...(db.work.audit_entries || [])].sort((a, b) => String(b?.id || "").localeCompare(String(a?.id || "")))) {
              if (![entry.module_id, entry.action, entry.summary, entry.entry_hash].join(" ").toLowerCase().includes(needle)) continue;
              found.push({ module_id: entry.module_id, kind: "audit", id: entry.id, title: entry.action, snippet: entry.summary,
                citation: String(entry.entry_hash || "").slice(0, 12), status: "recorded" });
            }
            found.sort((a, b) => (rank[a.kind] - rank[b.kind])
              || (Number(b.created_at_unix_seconds) || 0) - (Number(a.created_at_unix_seconds) || 0)
              || String(b.id || "").localeCompare(String(a.id || "")));
            return pageOf(found, { limit: req.limit, cursor: req.cursor }, (item) => item, false);
          }
          case "view":
            return clone({ request_id: req.request_id, messages: db.messages?.[req.request_id] || [] });
          case "get-request-answer":
            return { ...readAnswer(req), ...(db.lateWhy ? { why: db.lateWhy } : {}) };
          case "save-request-answer":
            conflict();
            return saveAnswer(req);
          case "finish-records-request":
            return finishAnswer(req);
          case "save-pile-answer": {
            conflict();
            const old = db.pileAnswers[req.id];
            if (Number(old?.version || 0) !== req.version)
              throw { code: "conflict", message: "Someone else changed this text. Reload and try again." };
            db.pileAnswers[req.id] = { kind: req.kind, body: req.body, version: req.version + 1 };
            return clone(db.pileAnswers[req.id]);
          }
          case "list-pile-answers":
            return pileAnswers(req);
          case "get-request-copies":
            return clone({ items: ownCopies(req.id) });
          case "save-copy-audience":
            conflict();
            if (flags.loseAudience) {
              decideCopy(req);
              throw { code: "operation-outcome-unknown", message: "The answer did not come back.", outcome_unknown: true };
            }
            return decideCopy(req);
          case "get-released-before":
            return clone(db.offers[req.id] || { looked_at: 0, limit_reached: false, why_none: null, items: [] });
          case "attach-released-copy": {
            conflict();
            const attached = attachCopy(req);
            // The copy is attached, but its answer does not come back.
            if (flags.loseAttach) throw { code: "operation-outcome-unknown", message: "The answer did not come back.", outcome_unknown: true };
            return attached;
          }
          case "attach-release-copy":
            return { action: "add-records-release-copy", message: "Saved for this test.", state: clone(db.work) };
          case "create":
            return { accepted: false, message: "Refused for this test.", state: clone(db.work) };
          case "attach-document":
            return { action: "add-records-document", message: "Saved for this test.", state: clone(db.work) };
          case "save-release-copy":
            conflict();
            return { path: `C:\\Townlight\\exports\\records\\${req.file_name}`, file_name: req.file_name, size_bytes: req.size_bytes, sha256: req.sha256 };
          default:
            throw new Error(`Unexpected records_domain_request operation ${op}`);
        }
      };

      w.__TAURI_INTERNALS__ = {
        invoke: async (cmd: string, args: any = {}) => {
          if (cmd === "get_app_state") {
            const app = clone(db.appState);
            app.city_work = clone(db.work);
            return app;
          }
          if (cmd === "suite_domain_request" && args?.request?.operation === "state") {
            if (flags.failSuiteState) throw new Error("The service is offline for this test.");
            return clone(db.work);
          }
          if (cmd === "access_domain_request") return { reviews: [], drafts: [], audit_events: [] };
          if (cmd === "records_domain_request") {
            const request = args?.request || {};
            state.calls.push({ command: cmd, operation: request.operation, request: clone(request) });
            if (request.operation === "state") return clone(db.work);
            if (flags.failSuiteState) throw new Error("The service is offline for this test.");
            if (flags.missingPaged && [
              "requests-page", "request-view", "notifications-page", "publications-page", "audit-page", "search-records",
            ].includes(request.operation)) {
              throw { code: "not-found", message: "The Records request or operation was not found. Refresh before continuing." };
            }
            return finish(request);
          }
          if (cmd === "choose_file_path") {
            if (flags.pickDelay) await new Promise((resolve) => setTimeout(resolve, flags.pickDelay));
            return "C:\\made-up\\picked.pdf";
          }
          if (cmd === "open_domain_exports") {
            state.opened.push(clone(args));
            return {};
          }
          if (cmd === "open_mail_sign_in") {
            state.opened.push({ command: cmd, ...clone(args) });
            return {};
          }
          if (cmd === "auth_action" && args?.action === "sign-out") {
            // The next person signs in at once.
            db.appState.access.operator_email = "next@example.invalid";
            return { accepted: true, status: "Signed out", message: "Signed out.", next_action: "" };
          }
          throw new Error(`Unexpected command ${cmd} ${args?.request?.operation || ""}`);
        },
      };
    },
    { ids: IDS, options },
  );
}

async function boot(page: Page, options: BootOptions = {}) {
  await installMock(page, options);
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "Primary" })).toBeVisible();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
}

async function openRecords(page: Page) {
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
}

const pileCalls = (page: Page, operation: string) =>
  page.evaluate(
    (op) =>
      (window as any).__pile.calls
        .filter((call: any) => call.operation === op)
        .map((call: any) => {
          const { operation: _operation, ...request } = call.request;
          return request;
        }),
    operation,
  );

test("first visit shows Choose your state's law and Records opens on Request pile", async ({ page }) => {
  await boot(page, { firstVisit: true });
  await expect(page.getByRole("tab", { name: "Request pile" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "false");
  await expect(page.getByRole("heading", { name: "Choose your state's law" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Add requests" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Save choice" })).toBeVisible();
  await page.getByRole("radio", { name: /Colorado Open Records Act/ }).check();
  await page.getByRole("button", { name: "Save choice" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(1);
  const [settingsCall] = await pileCalls(page, "save-pile-settings");
  expect(settingsCall.rule_id).toBe("co_cora");
  expect(settingsCall.version).toBe(1);
  await expect(page.getByRole("heading", { name: "Choose your state's law" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Add requests" })).toBeEnabled();
  await expect(page.locator('[data-pile-stat="due"]')).toBeVisible();
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.getByRole("heading", { name: "Request Intake" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
  await page.getByRole("tab", { name: "Request pile" }).click();
  await expect(page.getByRole("heading", { name: "Request pile" })).toBeVisible();
});

test("list shows counts, due words with icons, pile counts, marks, filters, search", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("heading", { name: "Request pile" })).toBeVisible();
  const stats = page.locator("[data-pile-stats]");
  const filters = page.locator("[data-pile-filters]");
  await expect(stats.locator('[data-pile-stat="due"]')).toContainText("3");
  await expect(stats.locator('[data-pile-stat="overdue"]')).toContainText("1");
  await expect(stats.locator('[data-pile-stat="due_this_week"]')).toContainText("1");
  await expect(stats.locator('[data-pile-stat="needs_look"]')).toContainText("1");
  await expect(page.getByRole("columnheader", { name: "Due" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Number" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Requester", exact: true })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Request", exact: true })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Pile" })).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "Marks" })).toBeVisible();
  const list = page.locator("[data-pile-list]");
  await expect(list).toContainText("2 days late");
  await expect(list).toContainText("Due today");
  await expect(list).toContainText("5 days left");
  await expect(list).toContainText("Due Mon, Aug 30, 2027");
  await expect(list.locator(".pile-due.is-late svg")).toHaveCount(1);
  await expect(list.locator(".pile-due.is-soon svg")).toHaveCount(1);
  await expect(list).toContainText("Pile of 2");
  await expect(list).toContainText("Too vague");
  await expect(list).toContainText("Townlight suggests");

  await stats.locator('[data-pile-stat="overdue"]').click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("overdue");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(1);
  await expect(list).toContainText("REQ-2027-0001");

  await stats.locator('[data-pile-stat="due_this_week"]').click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("due_this_week");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(1);
  await expect(list).toContainText("REQ-2027-0002");
  await expect(page.locator(".pile-filter.is-active")).toHaveCount(0);

  await filters.getByRole("button", { name: "Repeats", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("repeats");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(2);
  await filters.getByRole("button", { name: "Too vague", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("too_vague");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(1);
  await filters.getByRole("button", { name: "We do not keep this", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("not_kept");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(1);
  await expect(list).toContainText("REQ-2027-0003");
  await stats.locator('[data-pile-stat="needs_look"]').click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("needs_look");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(1);
  await expect(list).toContainText("REQ-2027-0002");
  await filters.getByRole("button", { name: "Due first", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("due");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(3);

  await page.getByLabel("Search requests").fill("Casey");
  await page.getByLabel("Search requests").press("Enter");
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.search).toBe("Casey");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(1);
  await expect(list).toContainText("REQ-2027-0003");
  await page.getByRole("button", { name: "Clear search" }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.search || "").toBe("");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(3);
});

test("2,400 requests page 50 at a time", async ({ page }) => {
  await boot(page);
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(3);
  await page.evaluate(() => {
    (window as any).__pile.flags.big = true;
  });
  await page.getByRole("button", { name: "Repeats", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("repeats");
  await page.getByRole("button", { name: "Due first", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("due");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(50);
  await expect(page.locator("[data-pile-list]")).toContainText("Showing 1–50 of 2400 · Page 1 of 48");
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.offset).toBe(50);
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(50);
  await expect(page.locator("[data-pile-list]")).toContainText("Showing 51–100 of 2400 · Page 2 of 48");
  await expect(page.getByRole("button", { name: "REQ-2027-0051" })).toBeVisible();
  await page.getByRole("button", { name: "Previous" }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.offset).toBe(0);
});

test("request side panel: untrusted text, due count, dates, marks, work link, focus", async ({ page }) => {
  await boot(page);
  const rowButton = page.getByRole("button", { name: "REQ-2027-0001" });
  await rowButton.click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.activeElement?.matches("[data-pile-panel]"))).toBe(true);
  await expect(panel).toContainText("Please send all trail maintenance schedules for 2026 and 2027.");
  await expect(panel).toContainText("https://evil.example/phish");
  await expect(panel).toContainText("<img src=x onerror=window.__pwned=1>");
  await expect(panel.locator("img, script")).toHaveCount(0);
  await expect(panel.locator('a[href*="evil.example"]')).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__pwned)).toBeFalsy();
  await expect(panel.getByRole("link", { name: "C.R.S. 24-72-203(3)(b)" })).toHaveAttribute(
    "href",
    "https://leg.colorado.gov/crs-24-72-203",
  );
  await expect(panel).toContainText("Skipped 20 August because the office was closed");
  await expect(panel).toContainText("Fri, Aug 20, 2027");
  await expect(panel).toContainText("Closed day: Town office closed for a power cut");
  await expect(panel).toContainText("3 working days");
  await expect(panel).toContainText("Townlight suggests");
  await expect(panel).toContainText("The request names no record or period a clerk can search.");

  await panel.getByRole("button", { name: "The date is right" }).click();
  await expect.poll(async () => (await pileCalls(page, "set-pile-due-date")).length).toBe(1);
  let dueCalls = await pileCalls(page, "set-pile-due-date");
  expect(dueCalls[0]).toMatchObject({ id: IDS.R1, due_on: null, version: 3 });
  await expect(panel).toContainText("The counted date is saved as checked by a person.");

  await panel.getByLabel("Another date", { exact: true }).fill("2027-09-03");
  await panel.getByRole("button", { name: "Use another date", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "set-pile-due-date")).length).toBe(2);
  dueCalls = await pileCalls(page, "set-pile-due-date");
  expect(dueCalls[1]).toMatchObject({ id: IDS.R1, due_on: "2027-09-03", version: 4 });
  await expect(panel).toContainText("Saved your date for this request.");

  await page.evaluate(() => {
    (window as any).__pile.flags.conflictOnce["set-pile-due-date"] = true;
  });
  await panel.getByLabel("Another date", { exact: true }).fill("2027-09-04");
  await panel.getByRole("button", { name: "Use another date", exact: true }).click();
  await expect(panel).toContainText("changed by someone else");
  await expect(panel.getByLabel("Another date", { exact: true })).toHaveValue("2027-09-04");
  await panel.getByRole("button", { name: "Reload request" }).click();
  await expect(panel).toContainText("Your typing is kept");
  await expect(panel.getByLabel("Another date", { exact: true })).toHaveValue("2027-09-04");
  await panel.getByRole("button", { name: "Use another date", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "set-pile-due-date")).length).toBe(4);
  dueCalls = await pileCalls(page, "set-pile-due-date");
  expect(dueCalls[3]).toMatchObject({ id: IDS.R1, due_on: "2027-09-04", version: 5 });

  await panel.getByRole("button", { name: "Yes", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "decide-pile-mark")).length).toBe(1);
  expect((await pileCalls(page, "decide-pile-mark"))[0]).toEqual({ id: IDS.M1, decision: "confirm" });
  await expect(panel).toContainText("You confirmed this mark.");

  await page.keyboard.press("Escape");
  await expect(page.locator("[data-pile-panel]")).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => document.activeElement?.getAttribute("data-pile-open-request"))).toBe(
    IDS.R1,
  );

  await rowButton.click();
  await expect(page.locator("[data-pile-panel]")).toBeVisible();
  await page.locator("[data-pile-panel]").getByRole("button", { name: "Work on this request" }).click();
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".workflow-record").filter({ hasText: "Avery Example" })).toContainText(
    "Selected for actions",
  );
});

test("pile side panel: same request, take out, keep or separate, conflict keeps choices", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "Pile of 2" }).first().click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toBeVisible();
  await expect(panel.getByRole("heading", { name: "Trail maintenance schedules" })).toBeVisible();
  await expect(panel).toContainText("Same request");
  await expect(panel).toContainText("The same records, the same thing, the same period. One search answers all of them.");
  await expect(panel).toContainText("REQ-2027-0001");
  await expect(panel).toContainText("REQ-2027-0004");
  await expect(panel).toContainText("Both ask for trail maintenance schedules for the same years.");
  await expect(panel.getByRole("checkbox")).toHaveCount(2);
  await panel.getByRole("checkbox", { name: /REQ-2027-0004/ }).check();
  await panel.getByRole("button", { name: "Yes, keep together" }).click();
  await expect.poll(async () => (await pileCalls(page, "decide-pile")).length).toBe(1);
  let decideCalls = await pileCalls(page, "decide-pile");
  expect(decideCalls[0]).toMatchObject({
    id: IDS.P1,
    decision: "confirm",
    remove: [IDS.R4],
    version: 2,
  });
  await expect(panel).toContainText("Pile kept together.");
  await expect(panel).toContainText("You said these requests belong together.");
  await expect(panel.getByRole("button", { name: "Yes, keep together" })).toHaveCount(0);
  await expect(panel.getByRole("button", { name: "No, separate" })).toHaveCount(0);
  await expect(panel).toContainText("Townlight may suggest new requests for this pile later. You decide each one.");
  await page.keyboard.press("Escape");

  await page.locator(`tr[data-pile-row="${IDS.R2}"] [data-pile-open-pile]`).click();
  await expect(panel).toContainText("Same subject");
  await expect(panel).toContainText("The same thing, but a different ask or period.");
  await page.evaluate(() => {
    (window as any).__pile.flags.conflictOnce["decide-pile"] = true;
  });
  await panel.getByRole("checkbox", { name: /REQ-2027-0002/ }).check();
  await panel.getByRole("button", { name: "No, separate" }).click();
  await expect(panel).toContainText("changed by someone else");
  await expect(panel.getByRole("checkbox", { name: /REQ-2027-0002/ })).toBeChecked();
  await panel.getByRole("button", { name: "Reload pile" }).click();
  await expect(panel).toContainText("Your choices are kept");
  await expect(panel.getByRole("checkbox", { name: /REQ-2027-0002/ })).toBeChecked();
  await panel.getByRole("button", { name: "No, separate" }).click();
  await expect.poll(async () => (await pileCalls(page, "decide-pile")).length).toBe(3);
  decideCalls = await pileCalls(page, "decide-pile");
  expect(decideCalls[2]).toMatchObject({
    id: IDS.P2,
    decision: "dismiss",
    remove: [IDS.R2],
    version: 1,
  });
  await expect(page.locator("[data-pile-panel]")).toHaveCount(0);
  await expect(page.locator("[data-pile-banner]")).toContainText("Pile separated. These requests stay in the list.");

  await page.locator(`tr[data-pile-row="${IDS.R1}"] [data-pile-open-pile]`).click();
  await expect(page.locator("[data-pile-panel]")).toContainText("Same request");
  // The pile was opened again: the words do not say who decided it.
  await expect(page.locator("[data-pile-panel]")).toContainText("These requests belong together. A person decided this.");
  await expect(page.locator("[data-pile-panel]").getByRole("button", { name: "No, separate" })).toHaveCount(0);
});

test("add requests: files send base64 and sha256, preview, leave out, add, mailbox, discard", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "Add requests" }).click();
  const add = page.locator("#pile-add");
  await expect(add).toBeVisible();
  await expect(page.locator("[data-pile-work]")).toBeHidden();
  await expect(add.getByRole("button", { name: "Back to the list" })).toBeVisible();
  await expect(add.getByLabel("Files")).toHaveAttribute("accept", /\.eml/);
  await expect(add.getByLabel("Files")).toHaveAttribute("accept", /\.pdf/);
  await add.getByLabel("Files").setInputFiles([
    { name: "one.eml", mimeType: "message/rfc822", buffer: Buffer.from("Synthetic request one") },
    { name: "list.csv", mimeType: "text/csv", buffer: Buffer.from("Requester,Request\nDana,Trail budget") },
  ]);
  await expect.poll(async () => (await pileCalls(page, "create-pile-import")).length).toBe(1);
  const importCall = (await pileCalls(page, "create-pile-import"))[0];
  expect(importCall.files).toHaveLength(2);
  expect(importCall.files[0].file_name).toBe("one.eml");
  expect(importCall.files[0].content_base64).toBe(Buffer.from("Synthetic request one").toString("base64"));
  expect(importCall.files[0].sha256).toBe("8c9ad4b37728a8215045ca3b079c040f96d0078ead9e2d170642abef12d8fee9");
  expect(importCall.mapping).toBeNull();
  await expect(add).toContainText("6 rows read");
  await expect(add).toContainText("4 ready");
  await expect(add).toContainText("1 with a problem");
  await expect(add).toContainText("1 already here");
  await expect(add).toContainText("Requester, Email, Request text, Received");
  await expect(add).toContainText("This row has no request text.");
  await expect(add.getByRole("checkbox")).toHaveCount(6);
  await expect(add.getByRole("checkbox").nth(4)).toBeDisabled();
  await expect(add.getByRole("button", { name: "Add 4 requests" })).toBeVisible();
  await add.getByRole("checkbox", { name: "Add request from Dana Example" }).uncheck();
  await expect(add.getByRole("button", { name: "Add 3 requests" })).toBeVisible();
  await add.getByRole("button", { name: "Add 3 requests" }).click();
  await expect.poll(async () => (await pileCalls(page, "add-pile-import")).length).toBe(1);
  const addCall = (await pileCalls(page, "add-pile-import"))[0];
  expect(addCall.id).toBe(IDS.IMPORT);
  expect(addCall.leave_out).toEqual(["row-1"]);
  await expect(add.locator(".pile-result")).toContainText("Added 3 requests.");
  await expect(add.locator(".pile-result")).toContainText("No message was sent.");
  await expect(add.locator(".pile-result")).toContainText("1 left out");
  await expect(add.locator(".pile-result")).toContainText("1 already here");
  await expect(add.locator(".pile-result")).toContainText("1 had a problem");

  await add.getByRole("button", { name: "Read the mailbox" }).click();
  await expect.poll(async () => (await pileCalls(page, "create-pile-mailbox-import")).length).toBe(1);
  await expect(add).toContainText("Preview: Mailbox new messages");
  await add.getByRole("button", { name: "Discard preview" }).click();
  await expect.poll(async () => (await pileCalls(page, "discard-pile-import")).length).toBe(1);
  await expect(add).toContainText("Import discarded. Nothing was added.");

  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.flags.failOnce["create-pile-mailbox-import"] = true;
    pile.flags.fail["create-pile-mailbox-import"] = "The mailbox could not be reached.";
  });
  await add.getByRole("button", { name: "Read the mailbox" }).click();
  await expect(add).toContainText("The mailbox could not be reached.");
  await page.evaluate(() => {
    (window as any).__pile.flags.fail["create-pile-mailbox-import"] = "";
  });
  await add.getByRole("button", { name: "Try again" }).click();
  await expect(add).toContainText("Preview: Mailbox new messages");

  // A 212-row list shows the total ready count on the Add button and pages rows.
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.db.importRows = Array.from({ length: 212 }, (_, index) => ({
      id: `big-row-${index + 1}`,
      position: index + 1,
      sender: `Sender ${String(index + 1).padStart(3, "0")}`,
      contact: `sender${index + 1}@example.invalid`,
      received_at: "2027-08-31T10:00:00",
      received_guessed: false,
      text_start: `Request number ${index + 1} for records.`,
      state: "ready",
      needs_reading: false,
      problem: null,
      attachment_names: [],
    }));
  });
  await add.getByRole("button", { name: "Read the mailbox" }).click();
  await expect(add.getByRole("button", { name: "Add 212 requests" })).toBeVisible();
  await expect(add).toContainText("Rows 1–50 of 212");
  await add.getByRole("checkbox", { name: "Add request from Sender 001" }).uncheck();
  await expect(add.getByRole("button", { name: "Add 211 requests" })).toBeVisible();
  await add.getByRole("button", { name: "Next" }).click();
  await expect.poll(async () => (await pileCalls(page, "get-pile-import")).at(-1)?.offset).toBe(50);
  await expect(add).toContainText("Rows 51–100 of 212");
  await expect(add.getByRole("button", { name: "Add 211 requests" })).toBeVisible();
  await add.getByRole("button", { name: "Previous" }).click();
  await expect.poll(async () => (await pileCalls(page, "get-pile-import")).at(-1)?.offset).toBe(0);
  await expect(add.getByRole("checkbox", { name: "Add request from Sender 001" })).not.toBeChecked();
  await add.getByRole("checkbox", { name: "Add request from Sender 001" }).check();
  await expect(add.getByRole("button", { name: "Add 212 requests" })).toBeVisible();
  await add.getByRole("button", { name: "Add 212 requests" }).click();
  await expect.poll(async () => (await pileCalls(page, "add-pile-import")).length).toBe(2);
  await expect(add.locator(".pile-result")).toContainText("Added 212 requests.");
  await expect(add.locator(".pile-result")).toContainText("No message was sent.");
});

test("settings save, conflict keeps typing, mailbox password is never filled back", async ({ page }) => {
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await expect(settings).toBeVisible();
  await expect(page.locator("[data-pile-work]")).toBeHidden();
  await expect(settings.getByRole("button", { name: "Back to the list" })).toBeVisible();
  await expect(settings.getByLabel("Law", { exact: true })).toBeVisible();
  await expect(settings.getByText("Townlight counts due dates with the law you choose here.")).toBeVisible();
  await expect(settings.getByLabel("Closed days")).toHaveValue("2027-08-20");
  await expect(settings.getByLabel("After-hours time")).toHaveValue("17:00");
  await expect(settings.getByLabel("Only open weekdays")).toBeVisible();
  await expect(settings.getByRole("group", { name: "Open weekdays", exact: true })).toBeVisible();
  await expect(settings.locator('[data-pile-weekday][value="0"]')).toBeChecked();
  await expect(settings.locator('[data-pile-weekday][value="4"]')).toBeChecked();
  await expect(settings.locator('[data-pile-weekday][value="6"]')).not.toBeChecked();
  await expect(settings.getByRole("heading", { name: "Mailbox login" })).toBeVisible();
  await expect(settings.getByText("Townlight reads new messages only. It never moves, marks, answers, or deletes mail.").first()).toBeVisible();

  await settings.getByLabel("Closed days").fill("2027-12-24\n2027-12-25");
  await settings.getByLabel("After-hours time").fill("16:00");
  await settings.getByLabel("Only open weekdays").check();
  await settings.getByRole("button", { name: "Add a record we do not keep" }).click();
  const rows = settings.locator("[data-not-kept-row]");
  await expect(rows).toHaveCount(2);
  await rows.nth(1).getByLabel("Record name").fill("School bus routes");
  await rows.nth(1).getByLabel("Words in a request").fill("bus route, school bus");
  await rows.nth(1).getByLabel("Who keeps it").fill("School District");
  await settings.getByRole("button", { name: "Save settings" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(1);
  const [firstSave] = await pileCalls(page, "save-pile-settings");
  expect(firstSave).toMatchObject({
    rule_id: "co_cora",
    after_hours_cutoff: "16:00",
    count_only_open_weekdays: true,
    open_weekdays: [0, 1, 2, 3, 4],
    closed_dates: ["2027-12-24", "2027-12-25"],
    version: 1,
  });
  expect(firstSave.not_kept[1]).toEqual({
    label: "School bus routes",
    phrases: ["bus route", "school bus"],
    kept_by: "School District",
  });
  await expect(settings).toContainText("Settings saved.");

  await settings.getByLabel("Closed days").fill("2027-12-31");
  await page.evaluate(() => {
    (window as any).__pile.flags.conflictOnce["save-pile-settings"] = true;
  });
  await settings.getByRole("button", { name: "Save settings" }).click();
  await expect(settings).toContainText("changed by someone else");
  await expect(settings.getByLabel("Closed days")).toHaveValue("2027-12-31");
  await settings.getByRole("button", { name: "Save settings" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(3);
  const saves = await pileCalls(page, "save-pile-settings");
  expect(saves[2]).toMatchObject({ closed_dates: ["2027-12-31"], version: 2 });

  const password = settings.locator('input[type="password"]');
  await expect(password).toHaveValue("");
  await settings.getByLabel("Mail server host").fill("imap.example.invalid");
  await settings.getByLabel("Port").fill("993");
  await settings.getByLabel("Username").fill("records@example.invalid");
  await settings.getByLabel("Folder").fill("INBOX");
  await password.fill("synthetic-secret-pw");
  await settings.getByRole("button", { name: "Save mailbox login" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-mailbox")).length).toBe(1);
  let mailboxCalls = await pileCalls(page, "save-pile-mailbox");
  expect(mailboxCalls[0]).toEqual({
    host: "imap.example.invalid",
    port: 993,
    username: "records@example.invalid",
    folder: "INBOX",
    password: "synthetic-secret-pw",
  });
  await expect(settings.locator('input[type="password"]')).toHaveValue("");
  expect(await settings.innerHTML()).not.toContain("synthetic-secret-pw");
  await expect(settings.locator('input[type="password"]')).toHaveAttribute(
    "placeholder",
    "Leave blank to keep the saved password",
  );
  await expect(settings).toContainText("Mailbox login saved.");

  await settings.getByLabel("Folder").fill("Records");
  await settings.getByRole("button", { name: "Save mailbox login" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-mailbox")).length).toBe(2);
  mailboxCalls = await pileCalls(page, "save-pile-mailbox");
  expect(mailboxCalls[1]).toMatchObject({ host: "imap.example.invalid", folder: "Records", password: null });

  await settings.getByRole("button", { name: "Forget login" }).click();
  await expect.poll(async () => (await pileCalls(page, "forget-pile-mailbox")).length).toBe(1);
  await expect(settings).toContainText("No mailbox login is saved.");
});

test("states: loading, empty, error with Try again, partial, no permission", async ({ page }) => {
  await installMock(page, { delayList: 900, delaySettings: 600 });
  await page.goto("/");
  await openRecords(page);
  await expect(page.getByText("Loading…")).toBeVisible();
  const loadingStats = page.locator("[data-pile-stats]");
  await expect(loadingStats.locator('[data-pile-stat="due"]')).toHaveAttribute("aria-label", "Open, loading");
  await expect(loadingStats.locator('[data-pile-stat="due"]')).toContainText("...");
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await expect(loadingStats.locator('[data-pile-stat="due"]')).toContainText("3");

  const emptyPage = await page.context().newPage();
  await installMock(emptyPage, { empty: true });
  await emptyPage.goto("/");
  await emptyPage.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(emptyPage.getByRole("heading", { name: "No requests yet" })).toBeVisible();
  await expect(emptyPage.getByText("Add requests from email files or a list to start the pile.")).toBeVisible();
  await emptyPage.getByRole("button", { name: "Add requests" }).click();
  await expect(emptyPage.locator("#pile-add")).toBeVisible();
  await emptyPage.close();

  const errorPage = await page.context().newPage();
  await installMock(errorPage, { failListOnce: true });
  await errorPage.goto("/");
  await errorPage.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(errorPage.getByRole("heading", { name: "Requests could not be loaded" })).toBeVisible();
  await errorPage.getByRole("button", { name: "Try again" }).click();
  await expect(errorPage.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await errorPage.close();

  const partialPage = await page.context().newPage();
  await installMock(partialPage, { failSettingsOnce: true });
  await partialPage.goto("/");
  await partialPage.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(partialPage.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await expect(partialPage.getByText("Some settings could not be loaded.")).toBeVisible();
  await partialPage.getByRole("button", { name: "Try again" }).click();
  await expect(partialPage.getByText("Some settings could not be loaded.")).toHaveCount(0);
  await expect(partialPage.getByRole("button", { name: "Add requests" })).toBeEnabled();
  await partialPage.close();

  const denyPage = await page.context().newPage();
  await installMock(denyPage, { denyList: true });
  await denyPage.goto("/");
  await denyPage.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(denyPage.getByRole("heading", { name: "You do not have permission" })).toBeVisible();
  await expect(denyPage.getByText("Ask a Townlight administrator for Records staff access.")).toBeVisible();
  await denyPage.close();

  const denySettingsPage = await page.context().newPage();
  await installMock(denySettingsPage, { denySettings: true, denyList: true });
  await denySettingsPage.goto("/");
  await denySettingsPage
    .getByRole("navigation", { name: "Primary" })
    .getByRole("button", { name: /Records Requests/ })
    .click();
  await expect(denySettingsPage.getByRole("heading", { name: "You do not have permission" })).toBeVisible();
  await denySettingsPage.close();
});

test("untrusted text stays literal in list, panel, pile, preview, settings, and no links are made", async ({
  page,
}) => {
  const hostile = '<img src=x onerror=window.__pwned=1><script>window.__pwned=2</script>';
  await boot(page, { hostile });
  await page.evaluate(
    ({ hostile, ids }) => {
      const db = (window as any).__pile.db;
      const item = db.items[1];
      item.requester = hostile;
      item.tracking_number = `REQ-${hostile}`;
      item.text_start = `Please see https://evil.example/phish ${hostile}`;
      db.details[ids.R2].full_text = `Full text ${hostile} https://evil.example/phish`;
      db.details[ids.R2].due_explanation = `Counted ${hostile}`;
      db.details[ids.R2].skipped_days = [{ date: "2027-09-01", why: `<b>${hostile}</b>` }];
      db.piles[ids.P2].label = `Pile ${hostile}`;
      db.piles[ids.P2].members[0].reason = `Reason ${hostile}`;
      db.importRows[0].sender = hostile;
      db.importRows[0].text_start = `Import ${hostile}`;
      db.importRows[0].attachment_names = [hostile];
      db.importRows[0].problem = `<b>Problem ${hostile}</b>`;
    },
    { hostile, ids: IDS },
  );
  // The pile loaded before these edits; reload it.
  await page.getByRole("button", { name: "Repeats", exact: true }).click();
  await page.getByRole("button", { name: "Due first", exact: true }).click();
  const list = page.locator("[data-pile-list]");
  await expect(list).toContainText(hostile);
  await expect(list.locator("img, script")).toHaveCount(0);
  await expect(list.locator('a[href*="evil.example"]')).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__pwned)).toBeFalsy();

  await list.locator("tr[data-pile-row]").nth(1).locator("[data-pile-open-request]").click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText(`Full text ${hostile} https://evil.example/phish`);
  await expect(panel.locator("img, script")).toHaveCount(0);
  await expect(panel.locator('a[href*="evil.example"]')).toHaveCount(0);
  await expect(panel).toContainText(`<b>${hostile}</b>`);

  await panel.locator("[data-pile-open-pile]").click();
  await expect(panel).toContainText(`Pile ${hostile}`);
  await expect(panel).toContainText(`Reason ${hostile}`);
  await expect(panel.locator("img, script")).toHaveCount(0);
  await page.keyboard.press("Escape");

  await page.getByRole("button", { name: "Add requests" }).click();
  const add = page.locator("#pile-add");
  await page.evaluate(() => {
    const db = (window as any).__pile.db;
    db.importRows = db.importRows.map((row: any) => ({ ...row, state: "ready", problem: null }));
  });
  await add.getByRole("button", { name: "Read the mailbox" }).click();
  await expect(add).toContainText(`Import ${hostile}`);
  await expect(add.locator("img, script")).toHaveCount(0);
  await add.getByRole("button", { name: "Back to the list" }).click();

  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await expect(settings.locator('[data-not-kept-field="label"]').first()).toHaveValue(`Not kept ${hostile}`);
  await expect(settings.locator("img, script")).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__pwned)).toBeFalsy();
});

test("keyboard only: tabs, open panel, Escape returns focus, visible focus", async ({ page }) => {
  await boot(page);
  const pileTab = page.getByRole("tab", { name: "Request pile" });
  await pileTab.focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
  await expect.poll(() => page.evaluate(() => document.activeElement?.getAttribute("data-records-tab"))).toBe("work");
  await page.keyboard.press("ArrowLeft");
  await expect(page.getByRole("tab", { name: "Request pile" })).toHaveAttribute("aria-selected", "true");
  await expect.poll(() => page.evaluate(() => document.activeElement?.getAttribute("data-records-tab"))).toBe("pile");

  await page.getByLabel("Search requests").focus();
  let reached = false;
  for (let index = 0; index < 18; index += 1) {
    await page.keyboard.press("Tab");
    reached = await page.evaluate(() => Boolean(document.activeElement?.hasAttribute("data-pile-open-request")));
    if (reached) break;
  }
  expect(reached).toBe(true);
  const focusedId = await page.evaluate(() => document.activeElement?.getAttribute("data-pile-open-request"));
  const outline = await page.evaluate(() => {
    const style = getComputedStyle(document.activeElement as Element);
    return `${style.outlineStyle} ${style.outlineWidth}`;
  });
  expect(outline).not.toContain("none");
  await page.keyboard.press("Enter");
  await expect(page.locator("[data-pile-panel]")).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.activeElement?.matches("[data-pile-panel]"))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(page.locator("[data-pile-panel]")).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => document.activeElement?.getAttribute("data-pile-open-request"))).toBe(
    focusedId,
  );
});

test("no page overflow at 860 and 1400, and shared staff PCs use records_domain_request", async ({ browser, baseURL }) => {
  const url = baseURL || "http://127.0.0.1:5174";
  for (const width of [1400, 860, 700]) {
    const context = await browser.newContext({ viewport: { width, height: 1000 } });
    const page = await context.newPage();
    await installMock(page);
    await page.goto(url);
    await openRecords(page);
    await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
    await page.getByRole("button", { name: "REQ-2027-0001" }).click();
    await expect(page.locator("[data-pile-panel]")).toBeVisible();
    const panelOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(panelOverflow).toBeLessThanOrEqual(0);
    await context.close();
  }
  const sharedContext = await browser.newContext({ viewport: { width: 1400, height: 1000 } });
  const shared = await sharedContext.newPage();
  await installMock(shared, { sharedStaff: true });
  await shared.goto(url);
  await openRecords(shared);
  await expect(shared.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  const commands = await shared.evaluate(() =>
    Array.from(new Set((window as any).__pile.calls.map((call: any) => call.command))),
  );
  expect(commands).toEqual(["records_domain_request"]);
  const pageCalls = await shared.evaluate(() =>
    (window as any).__pile.calls.filter((call: any) => call.operation === "requests-page").length,
  );
  expect(pageCalls).toBeGreaterThan(0);
  const stateCalls = await shared.evaluate(() =>
    (window as any).__pile.calls.filter((call: any) => call.operation === "state").length,
  );
  expect(stateCalls).toBe(0);
  await sharedContext.close();
});

test("a late request says so on one line in a narrow window", async ({ browser, baseURL }) => {
  const context = await browser.newContext({ viewport: { width: 400, height: 900 } });
  const page = await context.newPage();
  await installMock(page);
  await page.goto(baseURL || "http://127.0.0.1:5174");
  await openRecords(page);
  const word = page.locator("[data-pile-list] .is-late .pile-due-word").first();
  await expect(word).toHaveText(/^\d+ days? late$/);
  expect(await word.evaluate((node) => {
    const range = document.createRange();
    range.selectNodeContents(node);
    return range.getClientRects().length;
  })).toBe(1);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await context.close();
});

test("save review screenshots at 1400 and 860", async ({ browser, baseURL }) => {
  test.setTimeout(180_000);
  mkdirSync(SHOTS, { recursive: true });
  const url = baseURL || "http://127.0.0.1:5174";
  const shot = async (name: string, width: number, scenario: (page: Page) => Promise<void>, options: BootOptions = {}) => {
    const context = await browser.newContext({ viewport: { width, height: 1100 } });
    const page = await context.newPage();
    await installMock(page, options);
    await page.goto(url);
    await page
      .getByRole("navigation", { name: "Primary" })
      .getByRole("button", { name: /Records Requests/ })
      .click();
    await scenario(page);
    await page.screenshot({ path: `${SHOTS}/${name}-${width}.png`, fullPage: true });
    await context.close();
  };
  for (const width of [1400, 860]) {
    await shot("list", width, async (page) => {
      await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
    });
    await shot(
      "pile",
      width,
      async (page) => {
        await page.getByRole("button", { name: "Pile of 2" }).first().click();
        await expect(page.locator("[data-pile-panel]")).toContainText("Same request");
      },
    );
    await shot("preview", width, async (page) => {
      await page.getByRole("button", { name: "Add requests" }).click();
      await page.getByRole("button", { name: "Read the mailbox" }).click();
      await expect(page.locator("#pile-add")).toContainText("Preview: Mailbox new messages");
    });
    await shot("request", width, async (page) => {
      await page.getByRole("button", { name: "REQ-2027-0001" }).click();
      await expect(page.locator("[data-pile-panel]")).toContainText("Request text");
    });
    await shot("pile-new-members", width, async (page) => {
      await page.evaluate((ids) => {
        const db = (window as any).__pile.db;
        const pile = db.piles[ids.P1];
        pile.state = "confirmed";
        pile.version = 4;
        pile.new_members = 1;
        pile.members = pile.members.map((member: any) => ({ ...member, state: "confirmed" }));
        pile.members.push({
          request: {
            ...db.items[0],
            id: "11111111-1111-4111-8111-111111111105",
            tracking_number: "REQ-2027-0005",
            requester: "Erin Example",
            text_start: "Please send the 2027 trail maintenance schedule.",
          },
          reason: "This also asks for trail maintenance schedules.",
          state: "suggested",
        });
      }, IDS);
      await page.locator(`tr[data-pile-row="${IDS.R1}"] [data-pile-open-pile]`).click();
      await expect(page.locator("[data-pile-panel]")).toContainText("1 new request may belong here");
    });
    await shot("settings", width, async (page) => {
      await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
      await expect(page.locator("#pile-settings")).toContainText("Choose the mail service");
    });
    await shot("settings-repassword", width, async (page) => {
      await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
      await page.locator("#pile-settings").getByLabel("Mail server host").fill("imap2.example.invalid");
      await expect(page.locator("[data-pile-mailbox-repassword]")).toBeVisible();
    });
    await shot("settings-conflict", width, async (page) => {
      await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
      const settings = page.locator("#pile-settings");
      await settings.getByLabel("Closed days").fill("2027-12-31");
      await page.evaluate(() => {
        const db = (window as any).__pile.db;
        db.settings.version = 2;
        db.settings.closed_dates = ["2027-12-25"];
      });
      await settings.getByRole("button", { name: "Save settings" }).click();
      await expect(settings.locator(".pile-notice")).toContainText("changed by someone else");
    });
    await shot("batch-limit", width, async (page) => {
      await page.getByRole("button", { name: "Add requests" }).click();
      await page.evaluate(() => {
        const dt = new DataTransfer();
        for (let index = 0; index < 205; index += 1) {
          dt.items.add(new File([`Request ${index + 1}`], `file-${index + 1}.txt`, { type: "text/plain" }));
        }
        const input = document.querySelector("[data-pile-files]") as HTMLInputElement;
        input.files = dt.files;
        input.dispatchEvent(new Event("change", { bubbles: true }));
      });
      await expect(page.locator("#pile-add")).toContainText("You chose 205 files");
    });
    await shot("preview-files", width, async (page) => {
      await page.evaluate(() => {
        const db = (window as any).__pile.db;
        db.importRows = Array.from({ length: 130 }, (_, index) => ({
          id: `shot-row-${index + 1}`,
          position: index + 1,
          sender: `Shot Sender ${String(index + 1).padStart(3, "0")}`,
          contact: `sender${index + 1}@example.invalid`,
          received_at: "2027-08-31T19:58:00-06:00",
          received_guessed: false,
          text_start: `Request number ${index + 1} for records.`,
          state: "ready",
          needs_reading: false,
          problem: null,
          attachment_names: [],
        }));
      });
      await page.getByRole("button", { name: "Add requests" }).click();
      await page.locator("#pile-add").getByLabel("Files").setInputFiles([
        { name: "list.csv", mimeType: "text/csv", buffer: Buffer.from("Requester,Request\nShot,List") },
      ]);
      await expect(page.locator("#pile-add")).toContainText("Rows 1–100 of 130");
    });
    await shot(
      "first-visit",
      width,
      async (page) => {
        await expect(page.getByRole("heading", { name: "Choose your state's law" })).toBeVisible();
      },
      { firstVisit: true },
    );
    await shot(
      "empty",
      width,
      async (page) => {
        await expect(page.getByRole("heading", { name: "No requests yet" })).toBeVisible();
      },
      { empty: true },
    );
    await shot(
      "error",
      width,
      async (page) => {
        await expect(page.getByRole("heading", { name: "Requests could not be loaded" })).toBeVisible();
      },
      { failListOnce: true },
    );
  }
});

test("first visit can go on with no law; due dates are set by hand", async ({ page }) => {
  await boot(page, { firstVisit: true });
  await page.getByRole("radio", { name: /My state is not in this list/ }).check();
  await page.getByRole("button", { name: "Save choice" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(1);
  const [call] = await pileCalls(page, "save-pile-settings");
  expect(call.rule_id).toBeNull();
  await expect(page.getByRole("heading", { name: "Choose your state's law" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Add requests" })).toBeEnabled();
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
});

test("saved no-law choice keeps the first step away and shows No due date yet", async ({ page }) => {
  await boot(page, { noLaw: true });
  await expect(page.getByRole("heading", { name: "Choose your state's law" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Add requests" })).toBeEnabled();
  const list = page.locator("[data-pile-list]");
  await expect(list).toContainText("No due date yet");
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText("No law is chosen. Set the due date by hand.");
  await expect(panel.getByRole("button", { name: "The date is right" })).toHaveCount(0);
  await panel.getByLabel("Another date", { exact: true }).fill("2027-10-01");
  await panel.getByRole("button", { name: "Use another date", exact: true }).click();
  await expect(panel).toContainText("Saved your date for this request.");
  await expect(panel).toContainText("Fri, Oct 1, 2027");
});

test("open the original shows a picture safely and saves other files", async ({ page }) => {
  await boot(page);
  const png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Z3QAAAABJRU5ErkJggg==";
  const blobAllowed = await page.evaluate(async (base64) => {
    const bytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: "image/png" }));
    const img = new Image();
    const result = await new Promise<boolean>((resolve) => {
      img.onload = () => resolve(true);
      img.onerror = () => resolve(false);
      img.src = url;
      setTimeout(() => resolve(img.naturalWidth > 0), 800);
    });
    URL.revokeObjectURL(url);
    return result;
  }, png);
  expect(blobAllowed).toBe(false);
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  const panel = page.locator("[data-pile-panel]");
  await panel.getByRole("button", { name: "Open the original" }).click();
  await expect.poll(async () => (await pileCalls(page, "get-pile-request-original")).length).toBe(1);
  await expect(panel).toContainText("original.pdf");
  await expect(panel).toContainText("is not a picture");
  await expect(panel.getByRole("button", { name: "Save the original file" })).toBeVisible();
  await expect(panel.locator("script")).toHaveCount(0);

  await page.keyboard.press("Escape");
  await page.evaluate((base64) => {
    (window as any).__pile.db.original = {
      file_name: "scan.png",
      media_type: "image/png",
      content_base64: base64,
    };
  }, png);
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  await panel.getByRole("button", { name: "Open the original" }).click();
  await expect(panel.locator("img.pile-original-img")).toBeVisible();
  await expect(panel.locator("img.pile-original-img")).toHaveAttribute("src", /^data:image\/png;base64,/);
  await expect
    .poll(() =>
      panel
        .locator("img.pile-original-img")
        .evaluate((img) => (img as HTMLImageElement).complete && (img as HTMLImageElement).naturalWidth > 0),
    )
    .toBe(true);
  await expect(panel).toContainText("shown as a picture");
});

test("unsafe service error text is replaced by the general sentence", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "Add requests" }).click();
  const add = page.locator("#pile-add");
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.flags.failOnce["create-pile-mailbox-import"] = true;
    pile.flags.failMessage = "<script>alert(1)</script> failed";
  });
  await add.getByRole("button", { name: "Read the mailbox" }).click();
  await expect(add).toContainText("Townlight could not complete that step. Try again.");
  await expect(add).not.toContainText("alert(1)");
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.flags.failOnce["create-pile-mailbox-import"] = true;
    pile.flags.failMessage = "The mailbox login is not set up yet.";
  });
  await add.getByRole("button", { name: "Read the mailbox" }).click();
  await expect(add).toContainText("The mailbox login is not set up yet.");
});

test("mark evidence object shows its words, not [object Object]", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "REQ-2027-0002" }).click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText("Files: scan.pdf");
  await expect(panel).not.toContainText("[object Object]");
});

test("a link from another module lands on Work on one request", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("tab", { name: "Request pile" })).toHaveAttribute("aria-selected", "true");
  await page.evaluate(async (id) => {
    const mod = await import("/src/main.js");
    await mod.openModuleRecords(id);
  }, IDS.R1);
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("heading", { name: "Request Intake" })).toBeVisible();
});

test("work on this request stays on the pile when the refresh fails or the request is missing", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  const panel = page.locator("[data-pile-panel]");
  await page.evaluate(() => {
    (window as any).__pile.flags.failSuiteState = true;
  });
  await panel.getByRole("button", { name: "Work on this request" }).click();
  await expect(page.locator("[data-pile-banner]")).toContainText(
    "This request could not be opened. Try again.",
  );
  await expect(page.getByRole("tab", { name: "Request pile" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("[data-pile-panel]")).toBeVisible();

  await page.evaluate((ids) => {
    const pile = (window as any).__pile;
    pile.flags.failSuiteState = false;
    pile.db.work.records_requests = [
      {
        ...pile.db.work.records_requests[0],
        id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        request_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        requester: "Other Person",
      },
    ];
  }, IDS);
  await panel.getByRole("button", { name: "Work on this request" }).click();
  await expect(page.locator("[data-pile-banner]")).toContainText(
    "This request could not be opened. Try again.",
  );
  await expect(page.getByRole("tab", { name: "Request pile" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".workflow-record").filter({ hasText: "Other Person" })).toHaveCount(0);

  await page.evaluate((ids) => {
    const pile = (window as any).__pile;
    const base = pile.db.work.records_requests[0];
    const asked = { ...base, id: ids.R1, request_id: ids.R1, requester: "Avery Example", public_tracking_number: "REQ-2027-0001", created_at_unix_seconds: 1, updated_at_unix_seconds: 1 };
    const newest = { ...base, id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", request_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", requester: "Newest Other", created_at_unix_seconds: 9999, updated_at_unix_seconds: 9999 };
    const rest = Array.from({ length: 2398 }, (_, index) => ({
      ...base,
      id: `44444444-4444-4444-8444-${String(index + 10).padStart(12, "0")}`,
      request_id: `44444444-4444-4444-8444-${String(index + 10).padStart(12, "0")}`,
      requester: `Other ${index + 1}`,
      created_at_unix_seconds: 2,
      updated_at_unix_seconds: 2,
    }));
    pile.db.work.records_requests = [asked, newest, ...rest];
  }, IDS);
  await panel.getByRole("button", { name: "Work on this request" }).click();
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".workflow-record").filter({ hasText: "Avery Example" })).toContainText(
    "Selected for actions",
  );
  await expect(page.locator(".workflow-record").filter({ hasText: "Newest Other" })).not.toContainText(
    "Selected for actions",
  );
});

test("a failed pile decision retries that decision, and a new panel clears the old retry", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  const panel = page.locator("[data-pile-panel]");
  await page.evaluate(() => {
    (window as any).__pile.flags.failOnce["set-pile-due-date"] = true;
  });
  await panel.getByRole("button", { name: "The date is right" }).click();
  await expect(panel).toContainText("Try again");
  await page.keyboard.press("Escape");

  await page.getByRole("button", { name: "Pile of 2" }).first().click();
  const pilePanel = page.locator("[data-pile-panel]");
  await expect(pilePanel.getByRole("button", { name: "Try again" })).toHaveCount(0);
  await page.evaluate(() => {
    (window as any).__pile.flags.failOnce["decide-pile"] = true;
  });
  await pilePanel.getByRole("button", { name: "No, separate" }).click();
  await expect(pilePanel).toContainText("Try again");
  await pilePanel.getByRole("button", { name: "Try again" }).click();
  await expect.poll(async () => (await pileCalls(page, "decide-pile")).length).toBe(2);
  const calls = await pileCalls(page, "decide-pile");
  expect(calls[1]).toMatchObject({ id: IDS.P1, decision: "dismiss" });
  expect(await pileCalls(page, "set-pile-due-date")).toHaveLength(1);
});

test("typed password stays until saved or Settings closes; typed settings survive mailbox actions and back", async ({ page }) => {
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  const password = settings.locator('input[type="password"]');
  await expect(password).toHaveValue("");

  await settings.getByLabel("Closed days").fill("2027-11-11");
  await settings.getByLabel("Mail server host").fill("imap2.example.invalid");
  await expect(settings.locator("[data-pile-mailbox-repassword]")).toBeVisible();
  await settings.getByRole("button", { name: "Save mailbox login" }).click();
  await expect(settings).toContainText(
    "Enter the password again because the mail server, port, or username changed.",
  );
  expect(await pileCalls(page, "save-pile-mailbox")).toHaveLength(0);

  await password.fill("kept-secret-pw");
  await expect(settings.locator("[data-pile-mailbox-repassword]")).toBeHidden();
  await page.evaluate(() => {
    (window as any).__pile.flags.failOnce["save-pile-mailbox"] = true;
  });
  await settings.getByRole("button", { name: "Save mailbox login" }).click();
  await expect(settings).toContainText("Try again");
  await expect(settings.locator('input[type="password"]')).toHaveValue("kept-secret-pw");
  await expect(settings.getByLabel("Closed days")).toHaveValue("2027-11-11");

  await settings.getByLabel("Mail server host").fill("");
  await settings.getByRole("button", { name: "Save mailbox login" }).click();
  await expect(settings).toContainText("Enter the mail server host.");
  await expect(settings.locator('input[type="password"]')).toHaveValue("kept-secret-pw");

  await settings.getByLabel("Mail server host").fill("imap2.example.invalid");
  await settings.getByRole("button", { name: "Save mailbox login" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-mailbox")).length).toBe(2);
  const mailboxCalls = await pileCalls(page, "save-pile-mailbox");
  expect(mailboxCalls[1].password).toBe("kept-secret-pw");
  await expect(settings.locator('input[type="password"]')).toHaveValue("");
  await expect(settings.getByLabel("Closed days")).toHaveValue("2027-11-11");

  await settings.getByLabel("Folder").fill("NextFolder");
  await settings.locator('input[type="password"]').fill("second-secret");
  await settings.getByRole("button", { name: "Save settings" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(1);
  await expect(settings.getByLabel("Folder")).toHaveValue("NextFolder");
  await expect(settings.locator('input[type="password"]')).toHaveValue("second-secret");

  await settings.getByLabel("Closed days").fill("2027-12-01");
  await settings.getByRole("button", { name: "Forget login" }).click();
  await expect.poll(async () => (await pileCalls(page, "forget-pile-mailbox")).length).toBe(1);
  await expect(settings.getByLabel("Closed days")).toHaveValue("2027-12-01");
  await expect(settings.locator('input[type="password"]')).toHaveValue("");

  await settings.locator('input[type="password"]').fill("temp-secret");
  await settings.getByRole("button", { name: "Back to the list" }).click();
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  await expect(page.locator("#pile-settings input[type=password]")).toHaveValue("");
});

test("a second click during a write does nothing and buttons say what happens", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "Add requests" }).click();
  const add = page.locator("#pile-add");
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["create-pile-mailbox-import"] = [500];
  });
  await add.getByRole("button", { name: "Read the mailbox" }).click();
  const reading = add.getByRole("button", { name: "Reading..." });
  await expect(reading).toBeDisabled();
  await reading.click({ force: true });
  await expect.poll(async () => (await pileCalls(page, "create-pile-mailbox-import")).length).toBe(1);
  await expect(add.getByRole("button", { name: "Discard preview" })).toBeVisible();

  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["discard-pile-import"] = [500];
  });
  await add.getByRole("button", { name: "Discard preview" }).click();
  await expect(add.getByRole("button", { name: "Discarding..." })).toBeDisabled();
  await expect.poll(async () => (await pileCalls(page, "discard-pile-import")).length).toBe(1);
  await expect(add.getByRole("button", { name: "Read the mailbox" })).toBeVisible();

  await add.getByRole("button", { name: "Read the mailbox" }).click();
  await expect(add.getByRole("button", { name: "Add 4 requests" })).toBeVisible();
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["add-pile-import"] = [500];
  });
  await add.getByRole("button", { name: "Add 4 requests" }).click();
  await expect(add.getByRole("button", { name: "Adding..." })).toBeDisabled();
  await expect.poll(async () => (await pileCalls(page, "add-pile-import")).length).toBe(1);
  await add.getByRole("button", { name: "Back to the list" }).click();

  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await settings.getByLabel("Closed days").fill("2027-10-10");
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["save-pile-settings"] = [500];
  });
  await settings.getByRole("button", { name: "Save settings" }).click();
  await expect(settings.getByRole("button", { name: "Saving..." })).toBeDisabled();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(1);
  await expect(settings).toContainText("Settings saved.");

  await settings.locator('input[type="password"]').fill("pw-busy");
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["save-pile-mailbox"] = [500];
  });
  await settings.getByRole("button", { name: "Save mailbox login" }).click();
  await expect(settings.getByRole("button", { name: "Saving..." })).toBeDisabled();
  await expect(settings).toContainText("Mailbox login saved.");
  await expect.poll(async () => (await pileCalls(page, "save-pile-mailbox")).length).toBe(1);

  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["forget-pile-mailbox"] = [500];
  });
  await settings.getByRole("button", { name: "Forget login" }).click();
  await expect(settings.getByRole("button", { name: "Forgetting..." })).toBeDisabled();
  await expect(settings).toContainText("Mailbox login forgotten.");
  await settings.getByRole("button", { name: "Back to the list" }).click();

  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  const panel = page.locator("[data-pile-panel]");
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["set-pile-due-date"] = [500];
  });
  await panel.getByRole("button", { name: "The date is right" }).click();
  await expect(panel.getByRole("button", { name: "Saving...", exact: true }).first()).toBeDisabled();
  await expect(panel).toContainText("The counted date is saved as checked by a person.");

  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["decide-pile-mark"] = [500];
  });
  await panel.getByRole("button", { name: "Yes", exact: true }).click();
  await expect(panel.getByRole("button", { name: "Saving...", exact: true }).first()).toBeDisabled();
  await expect(panel).toContainText("You confirmed this mark.");
  await page.keyboard.press("Escape");

  await page.getByRole("button", { name: "Pile of 2" }).first().click();
  const pilePanel = page.locator("[data-pile-panel]");
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["decide-pile"] = [500];
  });
  await pilePanel.getByRole("button", { name: "No, separate" }).click();
  await expect(pilePanel.getByRole("button", { name: "Saving...", exact: true }).first()).toBeDisabled();
  await expect(page.locator("[data-pile-banner]")).toContainText("Pile separated. These requests stay in the list.");

  const lawPage = await page.context().newPage();
  await installMock(lawPage, { firstVisit: true });
  await lawPage.goto("/");
  await lawPage.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await lawPage.getByRole("radio", { name: /Colorado Open Records Act/ }).check();
  await lawPage.evaluate(() => {
    (window as any).__pile.flags.delayNext["save-pile-settings"] = [500];
  });
  await lawPage.getByRole("button", { name: "Save choice" }).click();
  await expect(lawPage.getByRole("button", { name: "Saving..." })).toBeDisabled();
  await expect(lawPage.getByRole("heading", { name: "Choose your state's law" })).toHaveCount(0);
  await lawPage.close();
});

test("confirmed pile with new suggested members asks about only the new ones", async ({ page }) => {
  await boot(page);
  await page.evaluate((ids) => {
    const db = (window as any).__pile.db;
    const pile = db.piles[ids.P1];
    pile.state = "confirmed";
    pile.version = 4;
    pile.new_members = 1;
    pile.members = pile.members.map((member: any) => ({ ...member, state: "confirmed" }));
    const item5 = {
      ...db.items[0],
      id: "11111111-1111-4111-8111-111111111105",
      tracking_number: "REQ-2027-0005",
      requester: "Erin Example",
      text_start: "Please send the 2027 trail maintenance schedule.",
    };
    pile.members.push({
      request: item5,
      reason: "This also asks for trail maintenance schedules.",
      state: "suggested",
    });
  }, IDS);
  await page.locator(`tr[data-pile-row="${IDS.R1}"] [data-pile-open-pile]`).click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText("1 new request may belong here");
  await expect(panel).toContainText("REQ-2027-0005");
  await expect(panel.getByRole("checkbox")).toHaveCount(1);
  await expect(panel.getByRole("button", { name: "Yes, add them" })).toBeVisible();
  await expect(panel.getByRole("button", { name: "No", exact: true })).toBeVisible();
  await panel.getByRole("checkbox", { name: /REQ-2027-0005/ }).check();
  await panel.getByRole("button", { name: "Yes, add them" }).click();
  await expect.poll(async () => (await pileCalls(page, "decide-pile")).length).toBe(1);
  let calls = await pileCalls(page, "decide-pile");
  expect(calls[0]).toMatchObject({
    id: IDS.P1,
    decision: "confirm",
    remove: ["11111111-1111-4111-8111-111111111105"],
    version: 4,
  });
  await expect(panel).toContainText("New requests added to this pile.");
  await expect(panel.getByRole("button", { name: "Yes, add them" })).toHaveCount(0);
  await expect(panel.locator(".pile-member").first()).toContainText("REQ-2027-0001");
  await expect(panel.getByRole("checkbox")).toHaveCount(0);
  await page.keyboard.press("Escape");

  await page.evaluate((ids) => {
    const db = (window as any).__pile.db;
    const pile = db.piles[ids.P1];
    pile.new_members = 1;
    const item5 = {
      ...db.items[0],
      id: "11111111-1111-4111-8111-111111111105",
      tracking_number: "REQ-2027-0005",
      requester: "Erin Example",
      text_start: "Please send the 2027 trail maintenance schedule.",
    };
    pile.members.push({
      request: item5,
      reason: "A second new suggestion.",
      state: "suggested",
    });
  }, IDS);
  await page.locator(`tr[data-pile-row="${IDS.R1}"] [data-pile-open-pile]`).click();
  await expect(panel).toContainText("1 new request may belong here");
  await panel.getByRole("button", { name: "No", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "decide-pile")).length).toBe(2);
  calls = await pileCalls(page, "decide-pile");
  expect(calls[1]).toMatchObject({
    id: IDS.P1,
    decision: "dismiss",
    remove: ["11111111-1111-4111-8111-111111111105"],
    version: 5,
  });
  await expect(panel).toContainText("New requests were not added.");
  // The pile was confirmed before. This press was only about the new requests.
  await expect(panel).toContainText("These requests belong together. A person decided this.");
});

test("settings conflict keeps only changed fields and names fields both changed", async ({ page }) => {
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await settings.getByLabel("Closed days").fill("2027-12-31");
  await settings.getByLabel("After-hours time").fill("16:30");
  await page.evaluate(() => {
    const db = (window as any).__pile.db;
    db.settings.version = 2;
    db.settings.closed_dates = ["2027-12-25"];
    db.settings.count_only_open_weekdays = true;
    db.settings.open_weekdays = [0, 1, 2];
  });
  await settings.getByRole("button", { name: "Save settings" }).click();
  const notice = settings.locator(".pile-notice");
  await expect(notice).toContainText("changed by someone else");
  await expect(notice).toContainText("Closed days");
  await expect(notice).toContainText("yours: 2027-12-31");
  await expect(notice).toContainText("saved now: 2027-12-25");
  await expect(notice).not.toContainText("After-hours time (");
  await expect(settings.getByLabel("Closed days")).toHaveValue("2027-12-31");
  await expect(settings.getByLabel("After-hours time")).toHaveValue("16:30");
  await expect(settings.getByLabel("Only open weekdays")).toBeChecked();
  await expect(settings.locator('[data-pile-weekday][value="2"]')).toBeChecked();
  await expect(settings.locator('[data-pile-weekday][value="4"]')).not.toBeChecked();
  await settings.getByRole("button", { name: "Save settings" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(2);
  const saves = await pileCalls(page, "save-pile-settings");
  expect(saves[1]).toMatchObject({
    version: 2,
    closed_dates: ["2027-12-31"],
    after_hours_cutoff: "16:30",
    count_only_open_weekdays: true,
    open_weekdays: [0, 1, 2],
  });
});

test("after a decision the list and counts reload and keep panel, scroll and focus", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText("Request text");
  await panel.evaluate((el) => {
    el.scrollTop = 120;
  });
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["list-pile-requests"] = [500];
  });
  const before = await panel.evaluate((el) => el.scrollTop);
  expect(before).toBeGreaterThan(0);
  await panel.getByRole("button", { name: "The date is right" }).focus();
  await panel.evaluate((el, value) => {
    el.scrollTop = value;
  }, before);
  const listCallsBefore = (await pileCalls(page, "list-pile-requests")).length;
  await page.evaluate(() => {
    (document.activeElement as HTMLElement).click();
  });
  const stats = page.locator("[data-pile-stats]");
  await expect(stats).toContainText("Updating counts…");
  await expect(stats.locator('[data-pile-stat="due"]')).toContainText("3");
  await expect(panel).toContainText("The counted date is saved as checked by a person.");
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).length).toBeGreaterThan(
    listCallsBefore,
  );
  await expect(stats).not.toContainText("Updating counts…");
  await expect(panel).toBeVisible();
  await expect(panel).toContainText("The counted date is saved as checked by a person.");
  await expect.poll(() => page.evaluate(() => document.activeElement?.getAttribute("data-pile-action"))).toBe(
    "due-right",
  );
  await expect.poll(() => panel.evaluate((el) => el.scrollTop)).toBe(before);

  await page.evaluate(() => {
    (window as any).__pile.flags.failOnce["list-pile-requests"] = true;
  });
  await panel.getByRole("button", { name: "Yes", exact: true }).focus();
  await page.evaluate(() => {
    (document.activeElement as HTMLElement).click();
  });
  await expect(panel).toContainText("You confirmed this mark.");
  await expect.poll(() => page.evaluate(() => Boolean(document.activeElement?.matches("[data-pile-panel]")))).toBe(
    true,
  );
  await expect(stats).toContainText("Counts could not be updated. Showing the last known numbers.");
  await expect(stats.locator('[data-pile-stat="due"]')).toContainText("3");
  await expect(page.locator("[data-pile-list]")).toContainText("REQ-2027-0001");
  await expect(panel).toBeVisible();
});

test("large file sets are offered in goes and a file over 24 MB is named and left out", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "Add requests" }).click();
  const add = page.locator("#pile-add");
  const files = Array.from({ length: 205 }, (_, index) => ({
    name: `file-${String(index + 1).padStart(3, "0")}.txt`,
    mimeType: "text/plain",
    buffer: Buffer.from(`Request ${index + 1}`),
  }));
  await add.getByLabel("Files").setInputFiles(files);
  await expect(add).toContainText("You chose 205 files");
  await expect(add).toContainText("Townlight reads at most 200 files or 24 MB at a time.");
  await expect(add).toContainText("2 goes, each with its own preview");
  const first = add.getByRole("button", { name: "Read the first 200 files (go 1 of 2)" });
  await expect(first).toBeVisible();
  await first.click();
  await expect.poll(async () => (await pileCalls(page, "create-pile-import")).length).toBe(1);
  let calls = await pileCalls(page, "create-pile-import");
  expect(calls[0].files).toHaveLength(200);
  await expect(add).toContainText("Preview:");
  await add.getByRole("button", { name: "Add 4 requests" }).click();
  await expect.poll(async () => (await pileCalls(page, "create-pile-import")).length).toBe(2);
  calls = await pileCalls(page, "create-pile-import");
  expect(calls[1].files).toHaveLength(5);
  await expect(add).toContainText("Preview:");

  await add.getByRole("button", { name: "Discard preview" }).click();
  await expect.poll(async () => (await pileCalls(page, "discard-pile-import")).length).toBe(1);
  await page.evaluate(() => {
    const dt = new DataTransfer();
    dt.items.add(new File([new Uint8Array(13 * 1024 * 1024)], "part-a.pdf", { type: "application/pdf" }));
    dt.items.add(new File([new Uint8Array(13 * 1024 * 1024)], "part-b.pdf", { type: "application/pdf" }));
    const input = document.querySelector("[data-pile-files]") as HTMLInputElement;
    input.files = dt.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await expect(add).toContainText("You chose 2 files (26 MB)");
  await expect(add).toContainText("Read the first 1 file (go 1 of 2)");

  await page.evaluate(() => {
    const dt = new DataTransfer();
    dt.items.add(new File([new Uint8Array(24 * 1024 * 1024 + 1024)], "huge.pdf", { type: "application/pdf" }));
    dt.items.add(new File(["Small request"], "small.txt", { type: "text/plain" }));
    const input = document.querySelector("[data-pile-files]") as HTMLInputElement;
    input.files = dt.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await expect.poll(async () => (await pileCalls(page, "create-pile-import")).length).toBe(3);
  calls = await pileCalls(page, "create-pile-import");
  expect(calls[2].files.map((file: any) => file.file_name)).toEqual(["small.txt"]);
  await expect(add).toContainText("huge.pdf is over 24 MB and was left out.");
});

test("a late answer never changes a newer panel, settings view or Add view", async ({ page }) => {
  await boot(page);
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.flags.failOnce["get-pile-request"] = true;
    pile.flags.delayNext["get-pile-request"] = [400, 10];
  });
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  await page.locator(`[data-pile-open-request="${IDS.R2}"]`).evaluate((el) => (el as HTMLElement).click());
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText("Blake Sample");
  await page.waitForTimeout(600);
  await expect(panel).toContainText("Blake Sample");
  await expect(panel).not.toContainText("This request could not be loaded");
  await page.keyboard.press("Escape");

  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await settings.getByLabel("Closed days").fill("2027-10-01");
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["save-pile-settings"] = [400];
  });
  await settings.getByRole("button", { name: "Save settings" }).click();
  await settings.getByRole("button", { name: "Back to the list" }).click();
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  await expect(page.locator("#pile-settings").getByLabel("Closed days")).toHaveValue("2027-08-20");
  await page.waitForTimeout(600);
  await expect(page.locator("#pile-settings")).not.toContainText("Settings saved.");
  await expect(page.locator("#pile-settings").getByLabel("Closed days")).toHaveValue("2027-08-20");
  await page.locator("#pile-settings").getByRole("button", { name: "Back to the list" }).click();

  await page.getByRole("button", { name: "Add requests" }).click();
  const add = page.locator("#pile-add");
  await page.evaluate(() => {
    (window as any).__pile.flags.delayNext["create-pile-mailbox-import"] = [400];
  });
  await add.getByRole("button", { name: "Read the mailbox" }).click();
  await add.getByRole("button", { name: "Back to the list" }).click();
  await page.getByRole("button", { name: "Add requests" }).click();
  await page.waitForTimeout(600);
  await expect(page.locator("#pile-add")).not.toContainText("Preview:");
});

test("tile numbers are read by screen readers and only one live status line exists", async ({ page }) => {
  await boot(page);
  const stats = page.locator("[data-pile-stats]");
  await expect(stats.locator('[data-pile-stat="overdue"]')).toHaveAttribute("aria-label", "Overdue, 1");
  await expect(stats.locator('[data-pile-stat="due"]')).toHaveAttribute("aria-label", "Open, 3");
  await expect(page.locator("[data-pile-view] [aria-live]")).toHaveCount(1);
  await expect(page.locator("[data-pile-live]")).toHaveAttribute("aria-live", "polite");
  expect(await page.locator("[data-pile-list]").getAttribute("aria-live")).toBeNull();
});

test("a file preview uses the 100 rows the service returned without duplicates", async ({ page }) => {
  await boot(page);
  await page.evaluate(() => {
    const db = (window as any).__pile.db;
    db.importRows = Array.from({ length: 130 }, (_, index) => ({
      id: `page-row-${index + 1}`,
      position: index + 1,
      sender: `Page Sender ${String(index + 1).padStart(3, "0")}`,
      contact: `sender${index + 1}@example.invalid`,
      received_at: "2027-08-31T10:00:00",
      received_guessed: false,
      text_start: `Request number ${index + 1} for records.`,
      state: "ready",
      needs_reading: false,
      problem: null,
      attachment_names: [],
    }));
  });
  await page.getByRole("button", { name: "Add requests" }).click();
  const add = page.locator("#pile-add");
  await add.getByLabel("Files").setInputFiles([
    { name: "list.csv", mimeType: "text/csv", buffer: Buffer.from("Requester,Request\nPage,List") },
  ]);
  await expect.poll(async () => (await pileCalls(page, "create-pile-import")).length).toBe(1);
  await expect(add).toContainText("Rows 1–100 of 130");
  await expect(add.getByRole("checkbox")).toHaveCount(100);
  await expect(add.getByRole("checkbox", { name: "Add request from Page Sender 100" })).toBeVisible();
  await add.getByRole("button", { name: "Next" }).click();
  await expect.poll(async () => (await pileCalls(page, "get-pile-import")).at(-1)?.offset).toBe(100);
  await expect(add).toContainText("Rows 101–130 of 130");
  await expect(add.getByRole("checkbox")).toHaveCount(30);
  await expect(add.getByRole("checkbox", { name: "Add request from Page Sender 101" })).toBeVisible();
  await expect(add.getByRole("checkbox", { name: "Add request from Page Sender 001" })).toHaveCount(0);
});

test("received times show as written in 12-hour time without timezone conversion", async ({ page }) => {
  await boot(page);
  await page.evaluate(() => {
    const db = (window as any).__pile.db;
    db.items[0].received_at = "2027-08-17T19:58:00-06:00";
    db.items[2].received_at = "2027-08-31T00:05:00+09:00";
  });
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText("Tue, Aug 17, 2027 7:58 PM");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "REQ-2027-0003" }).click();
  await expect(panel).toContainText("Tue, Aug 31, 2027 12:05 AM");
});

test("first_visit from settings decides the first step and version is fallback only", async ({ page }) => {
  const notFirst = await page.context().newPage();
  await installMock(notFirst, {
    settingsOverride: { first_visit: false, rule_id: null, version: 1 },
  });
  await notFirst.goto("/");
  await notFirst.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(notFirst.getByRole("heading", { name: "Choose your state's law" })).toHaveCount(0);
  await expect(notFirst.getByRole("button", { name: "Add requests" })).toBeEnabled();
  await notFirst.close();

  const stillFirst = await page.context().newPage();
  await installMock(stillFirst, {
    settingsOverride: { first_visit: true, rule_id: "co_cora", version: 5 },
  });
  await stillFirst.goto("/");
  await stillFirst.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(stillFirst.getByRole("heading", { name: "Choose your state's law" })).toBeVisible();
  await expect(stillFirst.getByRole("button", { name: "Add requests" })).toBeDisabled();
  await stillFirst.close();

  const fallback = await page.context().newPage();
  await installMock(fallback, {
    settingsOverride: { rule_id: null, version: 2 },
  });
  await fallback.goto("/");
  await fallback.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(fallback.getByRole("heading", { name: "Choose your state's law" })).toHaveCount(0);
  await fallback.close();
});

test("a problem with the law rules shows above the list", async ({ page }) => {
  const problem = "The law rules could not be read. Due dates are not counted. Ask a Townlight administrator.";
  await installMock(page, { settingsOverride: { first_visit: false, rule_id: "co_cora", rules: [], problem } });
  await page.goto("/");
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(page.locator("[data-pile-banner]")).toContainText(problem);
  await expect(page.locator("[data-pile-list] [data-pile-row]").first()).toBeVisible();
  // Saving another setting must send the saved law back, never "no law".
  await page.locator('[data-pile-action="toggle-settings"]').click();
  await expect(page.locator("[data-pile-rule-select]")).toHaveValue("co_cora");
  await page.getByLabel("After-hours time").fill("16:30");
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(1);
  expect((await pileCalls(page, "save-pile-settings"))[0].rule_id).toBe("co_cora");
  await expect(page.getByText("Townlight did not count due dates.")).toBeVisible();
});

test("choosing no law in settings says that unchecked due dates were removed", async ({ page }) => {
  await boot(page);
  await page.locator('[data-pile-action="toggle-settings"]').click();
  await page.locator("[data-pile-rule-select]").selectOption("");
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-settings")).length).toBe(1);
  expect((await pileCalls(page, "save-pile-settings"))[0].rule_id).toBeNull();
  await expect(page.getByText("Townlight removed the due dates that no person checked.")).toBeVisible();
  await expect(page.getByText("Townlight did not count due dates.")).toHaveCount(0);
});

test("settings shows mailbox sign-in help and the Repeats note", async ({ page }) => {
  await boot(page);
  await expect(
    page.getByText("Townlight finds many repeats, but not all. Use search to look for more."),
  ).toBeVisible();
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await expect(
    settings.getByText(
      "Choose the mail service. Microsoft 365 and Google sign in through your web browser. Other mail servers use a password login; Google needs an app password there. You can also save the emails as .eml files and add them here.",
    ),
  ).toBeVisible();
  await expect(
    settings.getByText(
      "If you change the mail server, port, or username, enter the password again before you save.",
    ),
  ).toBeVisible();
});

test("mailbox sign-in: Microsoft 365 steps, browser open once, waiting, ready, use mailbox", async ({ page }) => {
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await expect(settings.locator('[data-pile-mailbox-kind][value="imap"]')).toBeChecked();
  await settings.getByRole("radio", { name: "Microsoft 365" }).check();
  await expect(settings.getByLabel("Application (client) ID")).toBeVisible();
  await expect(settings.getByText("Your Microsoft 365 administrator must do 7 steps once.")).toBeVisible();
  await expect(settings.locator("details.pile-help ol li")).toHaveCount(7);
  await settings.locator("details.pile-help summary").click();
  await expect(settings.locator("details.pile-help li").first()).toContainText("entra.microsoft.com");

  // Local checks before any call goes out.
  await settings.getByRole("button", { name: "Sign in with Microsoft" }).click();
  await expect(settings.locator(".pile-notice").filter({ hasText: "Enter the Application (client) ID." })).toBeVisible();
  await expect.poll(async () => (await pileCalls(page, "start-pile-mailbox-sign-in")).length).toBe(0);
  await settings.getByLabel("Application (client) ID").fill("22222222-2222-4222-8222-222222222222");
  await settings.getByRole("button", { name: "Sign in with Microsoft" }).click();
  await expect(settings.locator(".pile-notice").filter({ hasText: "Enter the Directory (tenant) ID." })).toBeVisible();
  await expect.poll(async () => (await pileCalls(page, "start-pile-mailbox-sign-in")).length).toBe(0);

  await settings.getByLabel("Directory (tenant) ID").fill("11111111-1111-4111-8111-111111111111");
  await settings.getByLabel("Mailbox address").fill("records@example.invalid");
  await settings.getByLabel("This is a shared mailbox that I open with my own account").check();
  await expect(settings.locator("[data-pile-shared-note]")).toBeVisible();
  await settings.getByRole("button", { name: "Sign in with Microsoft" }).click();
  await expect.poll(async () => (await pileCalls(page, "start-pile-mailbox-sign-in")).length).toBe(1);
  expect((await pileCalls(page, "start-pile-mailbox-sign-in"))[0]).toEqual({
    kind: "microsoft",
    client_id: "22222222-2222-4222-8222-222222222222",
    tenant_id: "11111111-1111-4111-8111-111111111111",
    client_secret: null,
    address: "records@example.invalid",
    shared: true,
    folder: "Inbox",
    read_from: null,
  });
  expect(await page.evaluate(() => (window as any).__pile.opened)).toEqual([
    {
      command: "open_mail_sign_in",
      url: "https://login.microsoftonline.com/11111111-1111-4111-8111-111111111111/oauth2/v2.0/authorize?state=made-up-state",
    },
  ]);
  await expect(
    settings.getByText("Your web browser is open. Sign in there, then come back here. This stops after 10 minutes."),
  ).toBeVisible();
  // The browser address carries the request state; it is never shown or logged in the page.
  expect(await page.content()).not.toContain("made-up-state");
  await expect(settings.locator('[data-pile-mailbox-kind][value="microsoft"]')).toBeDisabled();

  await page.evaluate(() => {
    (window as any).__pile.flags.signInNext = {
      state: "ready",
      signed_in_as: "records@example.invalid",
      message: "You signed in as records@example.invalid.",
    };
  });
  await expect(settings.getByText("You signed in as records@example.invalid.")).toBeVisible({ timeout: 10_000 });
  await settings.getByRole("button", { name: "Use this mailbox" }).click();
  await expect.poll(async () => (await pileCalls(page, "use-pile-mailbox-sign-in")).length).toBe(1);
  expect((await pileCalls(page, "use-pile-mailbox-sign-in"))[0]).toEqual({
    id: "11111111-1111-4111-8111-111111111777",
    version: 1,
  });
  await expect(settings).toContainText("Signed in with Microsoft as records@example.invalid");
  await expect(settings).toContainText("Mailbox login saved.");
  await expect(settings.getByRole("button", { name: "Sign in again" })).toBeVisible();
  await expect(settings.getByRole("button", { name: "Forget sign-in" })).toBeVisible();
  expect(await settings.innerHTML()).not.toContain("records-token-secret");
});

test("mailbox sign-in: Google cancel, failed dismiss, use, sign in again, and forget", async ({ page }) => {
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await settings.getByRole("radio", { name: "Google" }).check();
  await expect(settings.getByText("Your Google Workspace administrator must do 6 steps once.")).toBeVisible();
  await expect(settings.locator("details.pile-help ol li")).toHaveCount(6);
  await settings.getByLabel("Client ID").fill("333333333333-made-up.apps.googleusercontent.com");
  await settings.getByLabel("Client secret (only if Google shows one)").fill("synthetic-google-secret");
  await settings.getByLabel("Mailbox address").fill("records@example.invalid");
  await settings.getByRole("button", { name: "Sign in with Google" }).click();
  await expect.poll(async () => (await pileCalls(page, "start-pile-mailbox-sign-in")).length).toBe(1);
  expect((await pileCalls(page, "start-pile-mailbox-sign-in"))[0]).toEqual({
    kind: "google",
    client_id: "333333333333-made-up.apps.googleusercontent.com",
    tenant_id: null,
    client_secret: "synthetic-google-secret",
    address: "records@example.invalid",
    shared: false,
    folder: "Inbox",
    read_from: null,
  });
  expect(await page.evaluate(() => (window as any).__pile.opened)).toEqual([
    {
      command: "open_mail_sign_in",
      url: "https://accounts.google.com/o/oauth2/v2/auth?state=made-up-state",
    },
  ]);
  // The typed client secret is cleared after it is sent and never written back into the page.
  expect(await settings.innerHTML()).not.toContain("synthetic-google-secret");
  await expect(settings.getByLabel("Client secret (only if Google shows one)")).toHaveValue("");
  await settings.getByRole("button", { name: "Cancel" }).click();
  await expect.poll(async () => (await pileCalls(page, "cancel-pile-mailbox-sign-in")).length).toBe(1);
  await expect(settings).toContainText("The sign-in was not finished. Nothing was changed.");

  // Second try sends no secret; the server keeps the saved one for the same client ID.
  await settings.getByRole("button", { name: "Sign in with Google" }).click();
  await expect.poll(async () => (await pileCalls(page, "start-pile-mailbox-sign-in")).length).toBe(2);
  expect((await pileCalls(page, "start-pile-mailbox-sign-in"))[1]).toMatchObject({
    kind: "google",
    client_id: "333333333333-made-up.apps.googleusercontent.com",
    client_secret: null,
  });
  await page.evaluate(() => {
    (window as any).__pile.flags.signInNext = {
      state: "failed",
      message: "The sign-in was not finished. Nothing was changed.",
    };
  });
  await expect(settings.getByRole("button", { name: "Dismiss" })).toBeVisible({ timeout: 10_000 });
  await settings.getByRole("button", { name: "Dismiss" }).click();
  await expect.poll(async () => (await pileCalls(page, "cancel-pile-mailbox-sign-in")).length).toBe(2);
  await expect(settings.getByRole("button", { name: "Dismiss" })).toHaveCount(0);

  // Third try succeeds and the mailbox is saved.
  await settings.getByRole("button", { name: "Sign in with Google" }).click();
  await expect.poll(async () => (await pileCalls(page, "start-pile-mailbox-sign-in")).length).toBe(3);
  await page.evaluate(() => {
    (window as any).__pile.flags.signInNext = {
      state: "ready",
      signed_in_as: "records@example.invalid",
      message: "You signed in as records@example.invalid.",
    };
  });
  await expect(settings.getByRole("button", { name: "Use this mailbox" })).toBeVisible({ timeout: 10_000 });
  await settings.getByRole("button", { name: "Use this mailbox" }).click();
  await expect.poll(async () => (await pileCalls(page, "use-pile-mailbox-sign-in")).length).toBe(1);
  await expect(settings).toContainText("Signed in with Google as records@example.invalid");

  // Sign in again uses the saved mailbox details and no secret.
  await settings.getByRole("button", { name: "Sign in again" }).click();
  await expect.poll(async () => (await pileCalls(page, "start-pile-mailbox-sign-in")).length).toBe(4);
  expect((await pileCalls(page, "start-pile-mailbox-sign-in"))[3]).toEqual({
    kind: "google",
    client_id: "333333333333-made-up.apps.googleusercontent.com",
    tenant_id: null,
    client_secret: null,
    address: "records@example.invalid",
    shared: false,
    folder: "Inbox",
    read_from: null,
  });
  await settings.getByRole("button", { name: "Cancel" }).click();
  await expect.poll(async () => (await pileCalls(page, "cancel-pile-mailbox-sign-in")).length).toBe(3);
  await expect(settings.getByLabel("Client secret (only if Google shows one)")).toHaveAttribute(
    "placeholder",
    "Leave empty to keep the saved one.",
  );
  await settings.getByRole("button", { name: "Forget sign-in" }).click();
  await expect.poll(async () => (await pileCalls(page, "forget-pile-mailbox")).length).toBe(1);
  await expect(settings).toContainText("Townlight also told Google to end the permission.");
  await expect(settings).toContainText("No mailbox login is saved.");
});

test("mailbox sign-in: shared staff PC shows the city host sentence and no sign-in button", async ({ page }) => {
  await boot(page, { sharedStaff: true });
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const settings = page.locator("#pile-settings");
  await settings.getByRole("radio", { name: "Microsoft 365" }).check();
  await expect(settings.getByText("Do the mailbox sign-in on the city host PC.")).toBeVisible();
  await expect(settings.getByRole("button", { name: "Sign in with Microsoft" })).toHaveCount(0);
  await settings.getByRole("radio", { name: "Google" }).check();
  await expect(settings.getByText("Do the mailbox sign-in on the city host PC.")).toBeVisible();
  await expect(settings.getByRole("button", { name: "Sign in with Google" })).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__pile.opened)).toEqual([]);
});

async function openLocalAI(page: Page, localAI: Record<string, any> = {}) {
  await boot(page, { localAI });
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const section = page.locator("[data-pile-ai]");
  await expect(section.locator("[data-pile-ai-state], .pile-notice").first()).toBeVisible();
  return section;
}

test("local AI is off at first, says what it costs, and an administrator can turn it on and off", async ({ page }) => {
  const section = await openLocalAI(page);
  await expect(section).toContainText("Off. Townlight finds repeats with fixed rules. It uses no AI.");
  await expect(section).toContainText("No request text leaves that computer.");
  await expect(section).toContainText("You confirm or dismiss each pile.");
  await page.locator("#pile-closed-dates").fill("2027-12-24");
  await section.getByRole("button", { name: "Turn on the local AI" }).click();
  await expect(section).toContainText("The local AI is on. The work starts soon.");
  const off = section.getByRole("button", { name: "Turn off the local AI" });
  await expect(off).toBeFocused();
  await expect(page.locator("#pile-closed-dates")).toHaveValue("2027-12-24");
  await off.click();
  await expect(section).toContainText("fixed rules again");
  expect((await pileCalls(page, "set-pile-local-ai")).map((call: any) => call.enabled)).toEqual([true, false]);
});

test("turning the local AI off says when the piles still wait", async ({ page }) => {
  const words = "The local AI is off. The piles are not finished yet, because requests changed during the work. The next import of requests finishes them.";
  const section = await openLocalAI(page, { enabled: true, phase: "ready", worker_running: true });
  await setPile(page, `pile.db.localAIMessage = ${JSON.stringify(words)};`);
  await section.getByRole("button", { name: "Turn off the local AI" }).click();
  await expect(section.getByRole("alert")).toHaveText(words);
  await expect(section).not.toContainText("fixed rules again");
  await expect(page.locator("[data-pile-view] [aria-live]").filter({ hasText: words }).first()).toBeAttached();
  await section.getByRole("button", { name: "Turn on the local AI" }).click();
  await expect(section).toContainText("The local AI is on. The work starts soon.");
  await expect(section).not.toContainText("not finished yet");
});

test("an import whose piles still wait says it, and a button finishes them", async ({ page }) => {
  const words = "Due dates were counted and suggestions were refreshed. The piles are not finished yet, because requests changed during the work. Add the same import again to finish them.";
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Add requests" }).first().click();
  await page.locator("[data-pile-add]").getByRole("button", { name: "Read the mailbox" }).click();
  await expect(page.locator('[data-pile-action="add-import"]')).toBeEnabled();
  await setPile(page, `pile.db.addMessages = [${JSON.stringify(words)}, ${JSON.stringify(words)}]; pile.db.addWaits = [true, true, false];`);
  await page.locator('[data-pile-action="add-import"]').click();
  const result = page.locator(".pile-result");
  await expect(result).toContainText(words);
  const again = result.getByRole("button", { name: "Add the same import again" });
  if (process.env.PILE_SHOTS) await result.screenshot({ path: `${process.env.PILE_SHOTS}/round3-import.png` });
  await again.click();
  await expect(result).toContainText("The piles are not finished yet");
  await expect(result).toBeFocused();
  // The second answer says again what is in the import. These are no new requests.
  await expect(result).not.toContainText("Added ");
  await setPile(page, `pile.flags.failOnce["add-pile-import"] = true;`);
  await again.click();
  await expect(page.locator("[data-pile-add]").getByRole("alert")).toContainText("The service is offline");
  await page.locator('[data-pile-action="retry-import"]').click();
  await expect(result).toContainText("The piles are finished.");
  await expect(again).toHaveCount(0);
  const calls = await pileCalls(page, "add-pile-import");
  expect(calls).toHaveLength(4);
  expect(new Set(calls.map((call: any) => call.id)).size).toBe(1);
});

test("a long sentence of the service that ends with a title shows in the list and in a refusal", async ({ page }) => {
  await boot(page);
  // The words are made up: the app shows what the service sends. Words of a title must not change the kind of fault.
  const words = `${"This is a made-up reason of the service. ".repeat(12)}Document: 401 Main Street conflict, permission file too large`;
  await setBefore(page, IDS.R3, [words]);
  await openRequest(page, IDS.R3);
  await expect(answerBox(page).locator(".pile-answer-before li")).toHaveText(words);
  await expect(answerBox(page).getByRole("button", { name: "Work on one request" })).toBeVisible();
  // The reason came after the box was read.
  await setPile(page, `delete pile.db.answers["${IDS.R3}"].beforeClose; pile.flags.refuse = { "finish-records-request": ${JSON.stringify(words)} };`);
  const close = await approveSite(page, IDS.R3);
  await close.click();
  await expect(answerBox(page).getByRole("alert").first()).toContainText(words);
});

test("the Add the same import again button follows piles_wait, not the words of the message", async ({ page }) => {
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Add requests" }).first().click();
  await page.locator("[data-pile-add]").getByRole("button", { name: "Read the mailbox" }).click();
  await expect(page.locator('[data-pile-action="add-import"]')).toBeEnabled();
  // Made-up words that look like the old sentence, but the service says the piles do not wait.
  const lookAlike = "Due dates were counted. Add the same import again to finish them.";
  await setPile(page, `pile.db.addMessages = [${JSON.stringify(lookAlike)}]; pile.db.addWaits = [false];`);
  await page.locator('[data-pile-action="add-import"]').click();
  const result = page.locator(".pile-result");
  await expect(result).toBeVisible();
  await expect(result.getByRole("button", { name: "Add the same import again" })).toHaveCount(0);
  // And the other way: piles_wait true with words that do not have the old sentence.
  await page.locator("[data-pile-add]").getByRole("button", { name: "Read the mailbox" }).click();
  await expect(page.locator('[data-pile-action="add-import"]')).toBeEnabled();
  await setPile(page, `pile.db.addMessages = ["The service says the piles wait."]; pile.db.addWaits = [true];`);
  await page.locator('[data-pile-action="add-import"]').click();
  await expect(result.getByRole("button", { name: "Add the same import again" })).toBeVisible();
});

test("a refusal about a document on the add screen shows the exact name as plain text on its own line", async ({ page }) => {
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Add requests" }).first().click();
  await page.locator("[data-pile-add]").getByRole("button", { name: "Read the mailbox" }).click();
  await expect(page.locator('[data-pile-action="add-import"]')).toBeEnabled();
  const sentence = "A decision to keep something back can be about one document. Save a new decision with exactly the name of this document as the source.";
  // The name is not cleaned by the service: angle brackets, a backslash, a web address and a line break stay.
  const name = "<Plan> \\ 2020\nhttps://example.invalid/plan";
  await setPile(page, `pile.flags.refuse = { "add-pile-import": { message: ${JSON.stringify(sentence)}, document: ${JSON.stringify(name)} } };`);
  await page.locator('[data-pile-action="add-import"]').click();
  const alert = page.locator("[data-pile-add] .pile-notice.is-error");
  await expect(alert).toContainText(sentence);
  const line = alert.locator("[data-pile-document]");
  await expect(line).toHaveCount(1);
  expect(await line.textContent()).toBe(name);
  expect(await line.evaluate((el) => getComputedStyle(el).whiteSpace)).toBe("pre-wrap");
  expect(await line.evaluate((el) => el.children.length)).toBe(0);
  expect(await line.innerHTML()).toContain("&lt;Plan&gt;");
  await expect(alert.locator("p").first()).toHaveText(sentence);
});

test("a refusal about a document before the close shows the exact name on its own line", async ({ page }) => {
  await boot(page);
  await setSite(page, IDS.R3);
  const sentence = "A decision to black out parts can be about one document, and a copy in this answer is the whole file. Attach a copy without the private parts. Or save a new decision with exactly the name of this document as the source: release to give it out, exempt to keep it back.";
  const name = "Exception report";
  await setPile(page, `pile.flags.refuse = { "finish-records-request": { message: ${JSON.stringify(sentence)}, document: ${JSON.stringify(name)} } };`);
  const close = await approveSite(page, IDS.R3);
  await close.click();
  const alert = answerBox(page).getByRole("alert").first();
  await expect(alert).toContainText(sentence);
  const line = alert.locator("[data-pile-document]");
  await expect(line).toHaveCount(1);
  expect(await line.textContent()).toBe(name);
  await expect(alert.locator("p").first()).not.toContainText(name);
});

test("a document refusal on the Records tab shows the exact name as plain text", async ({ page }) => {
  await boot(page);
  await setWork(page);
  await openWork(page, IDS.R1);
  const sentence = "A decision to keep something back can be about one document.";
  const name = "<Plan> \\ 2020\nhttps://example.invalid/plan";
  await setPile(page, `pile.flags.refuse = { create: { message: ${JSON.stringify(sentence)}, document: ${JSON.stringify(name)} } };`);
  await page.locator('button[data-work-action="create-records-request"]').click();
  const result = page.locator("#records-panel-work .action-result");
  await expect(result).toContainText(sentence);
  const line = result.locator(".action-result-document");
  await expect(line).toHaveCount(1);
  expect(await line.textContent()).toBe(name);
  expect(await line.innerHTML()).toContain("&lt;Plan&gt;");
  expect(await line.evaluate((el) => el.children.length)).toBe(0);
});

test("staff who are not administrators see the local AI state but no button", async ({ page }) => {
  const section = await openLocalAI(page, { may_change: false });
  await expect(section).toContainText("Only a Townlight administrator can turn this on.");
  await expect(section.getByRole("button")).toHaveCount(0);
});

for (const [name, state, words] of [
  ["downloading", { phase: "downloading", done: 3.6e9, total: 7222807363 }, "Downloading the models. 3.6 of 7.2 GB."],
  ["comparing", { phase: "comparing", step: 2, done: 40, total: 900, seconds_left: 4000 },
    "Step 2: 40 of 900 done. About 67 minutes left in this step."],
  ["ready", { phase: "ready", finished_at: "2027-09-01T18:00:00+00:00" }, "All open requests are compared."],
  ["problem", { phase: "problem", problem: "The local AI program does not answer." },
    "there is a problem. The local AI program does not answer."],
  ["stopped", { phase: "comparing", worker_running: false }, "On, but not working now."],
] as [string, Record<string, any>, string][]) {
  test(`local AI state: ${name}`, async ({ page }) => {
    const section = await openLocalAI(page, { enabled: true, ...state });
    await expect(section).toContainText(words);
    await expect(section.getByRole("button", { name: "Turn off the local AI" })).toBeVisible();
    await expect(section.locator("progress")).toHaveCount(["downloading", "comparing"].includes(name) ? 1 : 0);
    await page.setViewportSize({ width: 390, height: 800 });
    expect(await section.evaluate((el) => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
  });
}

test("the local AI state moves by itself and the list is read again when it is ready", async ({ page }) => {
  const section = await openLocalAI(page, { enabled: true, phase: "comparing", step: 1, done: 1, total: 9 });
  const lists = (await pileCalls(page, "list-pile-requests")).length;
  await page.evaluate(() => {
    Object.assign((window as any).__pile.db.localAI, {
      phase: "ready",
      finished_at: "2027-09-01T18:00:00+00:00",
    });
  });
  await expect(section).toContainText("All open requests are compared.", { timeout: 9000 });
  await page.locator("[data-pile-settings]").getByRole("button", { name: "Back to the list" }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).length).toBe(lists + 1);
});

test("a failed local AI switch says so and can be tried again", async ({ page }) => {
  const section = await openLocalAI(page);
  await page.evaluate(() => { (window as any).__pile.flags.failOnce["set-pile-local-ai"] = true; });
  await section.getByRole("button", { name: /Turn on/ }).click();
  await expect(section.getByRole("alert")).toBeVisible();
  await section.getByRole("button", { name: /Turn on/ }).click();
  await expect(section).toContainText("The local AI is on.");
});

test("a failed first look at the local AI can be tried again", async ({ page }) => {
  await boot(page, { failLocalAIOnce: true });
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  await expect(page.locator("[data-pile-ai]").getByRole("button", { name: /Turn on/ })).toBeVisible();
});

test("typing stays where it is while the local AI state moves and a switch is saved", async ({ page }) => {
  const section = await openLocalAI(page, { enabled: true, phase: "comparing", step: 1, done: 1, total: 9 });
  const days = page.locator("#pile-closed-dates");
  await page.evaluate(() => { (window as any).__pile.flags.delayNext["set-pile-local-ai"] = [1500]; });
  await section.getByRole("button", { name: "Turn off the local AI" }).click();
  await days.click();
  await days.pressSequentially("2027-12-24", { delay: 20 });
  await expect(section).toContainText("fixed rules again");
  await expect(days).toBeFocused();
  await expect(days).toHaveValue(/2027-12-24$/);
});

test("one failed look keeps the local AI state and its off button, and goes on", async ({ page }) => {
  const section = await openLocalAI(page, { enabled: true, phase: "comparing", step: 1, done: 1, total: 9 });
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.flags.failOnce["get-pile-local-ai"] = true;
    pile.db.localAI.done = 7;
  });
  await expect(section).toContainText("could not read the newest state", { timeout: 9000 });
  await expect(section.getByRole("button", { name: "Turn off the local AI" })).toBeVisible();
  await expect(section).toContainText("7 of 9 done", { timeout: 9000 });
  await expect(section).not.toContainText("could not read the newest state");
});

test("a person who is no longer an administrator gets a clear answer", async ({ page }) => {
  const section = await openLocalAI(page);
  await page.evaluate(() => { (window as any).__pile.flags.deny["set-pile-local-ai"] = true; });
  await section.getByRole("button", { name: /Turn on/ }).click();
  await expect(section.getByRole("alert")).toContainText("Only a Townlight administrator can turn the local AI on or off.");
});

// ---- answers ---------------------------------------------------------------

const answerBox = (page: Page) => page.locator("[data-pile-answer]");
const letterBox = (page: Page) => page.locator("#pile-answer-text");
const openRequest = (page: Page, id: string) =>
  page.locator(`[data-pile-open-request="${id}"]`).evaluate((el) => (el as HTMLElement).click());
const openAnswerPile = (page: Page) =>
  page.locator(`[data-pile-open-pile="${PILE}"]`).first().evaluate((el) => (el as HTMLElement).click());
const setPile = (page: Page, change: string) =>
  page.evaluate((code) => new Function("pile", code)((window as any).__pile), change);

test("one request: read the letter, approve, copy, mark answered and close, with a tick and four presses", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await boot(page);
  await page.getByRole("button", { name: "REQ-2027-0003" }).click();
  const box = answerBox(page);
  await expect(letterBox(page)).toHaveValue(/Dear Casey Muster,\n[^]*REQ-2027-0003[^]*does not keep police body camera video\.\n\nPolice Records Unit keeps it\.\n\nIf you think this is wrong, or you want other records, please answer this letter\.\n\nRecords office$/);
  await expect(box).toContainText("Nobody has confirmed this yet.");
  await expect(box).toContainText("This also confirms the mark: We do not keep this.");
  await expect(box).toContainText("Townlight sends nothing. Send the letter yourself, then mark the request answered.");
  await expect(box.getByLabel("Kind of answer")).toHaveValue("not_kept");
  await expect(box.locator("option", { hasText: "Released copies" })).toBeDisabled();
  await expect(box).toContainText("Released copies: No document is attached to this request.");
  await expect(box.getByRole("button", { name: "Copy the letter" })).toHaveCount(0);
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);

  const letter = await letterBox(page).inputValue();
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box).toContainText("Approved. Copy the letter and send it yourself.");
  await expect(page.locator("[data-pile-live]")).toContainText("Approved. Copy the letter");
  const [shown] = await pileCalls(page, "get-request-answer");
  expect(shown).toEqual({ id: IDS.R3, kind: null, pile_id: null, standard: false });
  const saves = await pileCalls(page, "save-request-answer");
  expect(saves).toHaveLength(1);
  expect(Object.keys(saves[0]).sort()).toEqual(["asks_nothing_else", "basis_sha256", "expected_response_sha256", "id", "kind", "pile_id", "text", "words_sha256"]);
  expect(saves[0]).toMatchObject({ id: IDS.R3, kind: "not_kept", text: letter, pile_id: null, asks_nothing_else: true });
  await expect(box.getByRole("button", { name: "Copy the letter" })).toBeFocused();
  await expect(page.locator(`[data-pile-mark="${IDS.M3}"]`)).toContainText("Confirmed");

  await box.getByRole("button", { name: "Copy the letter" }).click();
  await expect(box).toContainText("The letter is copied.");
  expect((await page.evaluate(() => navigator.clipboard.readText())).replace(/\r\n/g, "\n")).toBe(letter);
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box).toContainText("This request is answered and closed.");
  await expect(box.getByRole("button")).toHaveCount(0);
  await expect(letterBox(page)).toHaveValue(letter);
  const [finish] = await pileCalls(page, "finish-records-request");
  expect(finish.id).toBe(IDS.R3);
  expect(finish.approved_response_sha256).toMatch(/^[0-9a-f]{64}$/);
  expect(await page.evaluate(() => (window as any).__pile.db.steps)).toEqual([
    "REQ-2027-0003:export", "REQ-2027-0003:fulfil", "REQ-2027-0003:close",
  ]);
});

for (const [name, key] of [["Enter on the button", "Enter"], ["Ctrl+Enter", "Control+Enter"]]) {
  test(`a held key approves one request and does nothing more: ${name}`, async ({ page }) => {
    await boot(page, { answerPile: 3 });
    await openAnswerPile(page);
    await page.getByRole("button", { name: "Start with the first" }).click();
    const approve = page.getByRole("button", { name: "Approve this answer" });
    await readWhole(page);
    await expect(approve).toBeEnabled();
    if (key === "Enter") await approve.focus();
    else {
      await letterBox(page).focus();
      await letterBox(page).evaluate((box) => box.scrollIntoView({ block: "end" }));
      await page.keyboard.down("Control");
    }
    await page.keyboard.down("Enter");
    // The key stays down: the browser sends the same press again and again.
    for (let i = 0; i < 25; i += 1) {
      await page.waitForTimeout(20);
      await page.keyboard.down("Enter");
    }
    await expect(page.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
    await page.getByRole("button", { name: "Mark answered and close" }).focus();
    for (let i = 0; i < 10; i += 1) await page.keyboard.down("Enter");
    await page.keyboard.up("Enter");
    if (key !== "Enter") await page.keyboard.up("Control");
    await page.waitForTimeout(200);
    expect(await pileCalls(page, "save-request-answer")).toHaveLength(1);
    expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
    // A new press of the same key closes this one. Held again, it does not approve the next one.
    if (key !== "Enter") await page.keyboard.down("Control");
    for (let i = 0; i < 25; i += 1) {
      await page.keyboard.down("Enter");
      await page.waitForTimeout(20);
    }
    await expect(page.locator("#pile-panel-title")).toHaveText("REQ-2027-1002");
    await page.keyboard.up("Enter");
    if (key !== "Enter") await page.keyboard.up("Control");
    expect(await pileCalls(page, "finish-records-request")).toHaveLength(1);
    expect(await pileCalls(page, "save-request-answer")).toHaveLength(1);
  });
}

test("a double click approves and does not also close", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "REQ-2027-0003" }).click();
  const approve = answerBox(page).getByRole("button", { name: "Approve this answer" });
  await readWhole(page);
  await expect(approve).toBeEnabled();
  await approve.dblclick();
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(1);
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
});

test("approve works only after the letter is painted, and Ctrl+Enter only when it is in view", async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 620 });
  await boot(page);
  await page.evaluate(() => {
    const w = window as any;
    w.realFrame = w.requestAnimationFrame;
    w.heldFrames = [];
    w.requestAnimationFrame = (call: any) => w.heldFrames.push(call);
  });
  await page.getByRole("button", { name: "REQ-2027-0003" }).click();
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  const approve = answerBox(page).getByRole("button", { name: "Approve this answer" });
  await readWhole(page);
  // The tick alone does not open the button before the letter is painted.
  await expect(approve).toBeDisabled();
  await letterBox(page).focus();
  await page.keyboard.press("Control+Enter");
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
  await page.evaluate(() => {
    const w = window as any;
    w.requestAnimationFrame = w.realFrame;
    w.heldFrames.forEach((call: any) => w.requestAnimationFrame(call));
  });
  await expect(approve).toBeEnabled();

  await letterBox(page).focus();
  await page.locator("[data-pile-panel]").evaluate((panel) => {
    panel.scrollTop = 0;
  });
  await expect(letterBox(page)).not.toBeInViewport();
  await page.keyboard.press("Control+Enter");
  await expect(letterBox(page)).toBeInViewport();
  await expect(page.locator("[data-pile-live]")).toContainText("Read it, then press Ctrl and Enter again.");
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
  await page.keyboard.press("Control+Enter");
  await expect(answerBox(page)).toContainText("Approved. Copy the letter");
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(1);
});

test("a slow answer for one request never shows under another one", async ({ page }) => {
  await boot(page);
  await dateChecked(page);
  await setPile(page, 'pile.flags.delayNext["get-request-answer"] = [500, 0];');
  await openRequest(page, IDS.R3);
  await openRequest(page, IDS.R2);
  await expect(letterBox(page)).toHaveValue(/Blake Sample/);
  await page.waitForTimeout(700);
  await expect(letterBox(page)).toHaveValue(/Blake Sample/);
  await expect(answerBox(page)).not.toContainText("body camera");

  // The same for a slow approval, good and bad. The message names the request.
  for (const [fail, words] of [[false, "The answer for REQ-2027-0003 is approved."], [true, "The answer for REQ-2027-0001 was not saved."]] as const) {
    const id = fail ? IDS.R1 : IDS.R3;
    await openRequest(page, id);
    const main = answerBox(page).locator('[data-answer-action="save"]');
    await readWhole(page);
    await expect(main).toBeEnabled();
    await setPile(page, `pile.flags.delayNext["save-request-answer"] = [400]; pile.flags.conflictOnce["save-request-answer"] = ${fail};`);
    await main.click();
    await openRequest(page, IDS.R2);
    await expect(letterBox(page)).toHaveValue(/Blake Sample/);
    await expect(page.locator("[data-pile-panel]")).toContainText(words);
    await expect(answerBox(page)).not.toContainText("Approved");
    await expect(letterBox(page)).toHaveValue(/Blake Sample/);
  }
});

test("a letter that nobody saved stays, with a word, on every way out", async ({ page }) => {
  await boot(page);
  await dateChecked(page);
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await letterBox(page).fill("My own words for Casey.");
  await openRequest(page, IDS.R2);
  const panel = page.locator("[data-pile-panel]");
  await expect(panel.getByRole("group", { name: "Letters that are not saved" })).toContainText("the letter for REQ-2027-0003");
  await expect(page.locator("[data-pile-live]")).toContainText("The letter for REQ-2027-0003 is not saved.");
  await panel.getByRole("button", { name: "Open the letter for REQ-2027-0003" }).click();
  await expect(letterBox(page)).toHaveValue("My own words for Casey.");
  await expect(answerBox(page)).toContainText("Your text that was not saved is in the box again.");

  // Escape, and the other tab of Records.
  await letterBox(page).press("Escape");
  await expect(panel).toHaveCount(0);
  const list = page.locator('[data-pile-unsaved="list"]');
  await expect(list).toContainText("the letter for REQ-2027-0003");
  await list.getByRole("button", { name: "Open the letter for REQ-2027-0003" }).click();
  await expect(letterBox(page)).toHaveValue("My own words for Casey.");
  await page.getByRole("tab", { name: "Work on one request" }).evaluate((el) => (el as HTMLElement).click());
  await expect(page.getByRole("heading", { name: "Request Intake" })).toBeVisible();
  await page.getByRole("tab", { name: "Request pile" }).click();
  await expect(letterBox(page)).toHaveValue("My own words for Casey.");
  // Closing the window asks first.
  expect(
    await page.evaluate(() => {
      const event = new Event("beforeunload", { cancelable: true });
      window.dispatchEvent(event);
      return event.defaultPrevented;
    }),
  ).toBe(true);

  // The facts changed in the meantime: the new letter is in the box, the typed text below it.
  await openRequest(page, IDS.R2);
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").requester = "Casey Newname";`);
  await panel.getByRole("button", { name: "Open the letter for REQ-2027-0003" }).click();
  await expect(letterBox(page)).toHaveValue(/Casey Newname/);
  await expect(page.getByLabel("Your earlier text (not saved)")).toHaveValue("My own words for Casey.");
  await answerBox(page).getByRole("button", { name: "Use my earlier text" }).click();
  await expect(letterBox(page)).toHaveValue("My own words for Casey.");
  await answerBox(page).getByLabel("Kind of answer").selectOption("acknowledgement");
  await expect(letterBox(page)).toHaveValue(/We received your records request/);
  await expect(page.getByLabel("Your earlier text (not saved)")).toHaveValue("My own words for Casey.");
  await answerBox(page).getByRole("button", { name: "Remove my earlier text" }).click();
  await openRequest(page, IDS.R2);
  await expect(letterBox(page)).toHaveValue(/Blake Sample/);
  await expect(panel.getByRole("group", { name: "Letters that are not saved" })).toHaveCount(0);

  await letterBox(page).fill("Throw this away.");
  await panel.getByRole("button", { name: "Close request details" }).click();
  await list.getByRole("button", { name: "Throw away the letter for REQ-2027-0002" }).click();
  await expect(list).toBeEmpty();
});

test("typing in a letter goes on while the list and the request are read again", async ({ page }) => {
  await page.clock.install();
  await boot(page, { localAI: { enabled: true, phase: "comparing", total: 5 } });
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await letterBox(page).click();
  await letterBox(page).evaluate((box: HTMLTextAreaElement) => box.setSelectionRange(5, 5));
  const before = await page.locator("[data-pile-panel]").evaluate((panel) => panel.scrollTop);
  await setPile(page, 'Object.assign(pile.db.localAI, { phase: "ready", finished_at: "2027-09-01T00:00:00Z" });');
  const lists = (await pileCalls(page, "list-pile-requests")).length;
  await page.clock.runFor(61_000);
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).length).toBeGreaterThan(lists);
  await expect(letterBox(page)).toBeFocused();
  await page.keyboard.type("est");
  await expect(letterBox(page)).toHaveValue(/^Dear est ?Casey/);
  expect(await page.locator("[data-pile-panel]").evaluate((panel) => panel.scrollTop)).toBe(before);
});

test("a close that fails after the request is marked answered can be pressed again", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  const letter = await letterBox(page).inputValue();
  await setPile(page, 'pile.flags.failStep = "close";');
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box).toContainText("The request is marked answered. It is not closed yet.");
  await expect(box.getByRole("alert")).toContainText("Press the button again.");
  await expect(letterBox(page)).toHaveValue(letter);
  await expect(box.getByRole("button", { name: "Change the letter" })).toHaveCount(0);
  // Also after the clerk left the request and came back.
  await openRequest(page, IDS.R2);
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(letter);
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box).toContainText("This request is answered and closed.");
  expect(await page.evaluate(() => (window as any).__pile.db.steps)).toEqual([
    "REQ-2027-0003:export", "REQ-2027-0003:fulfil", "REQ-2027-0003:close",
  ]);
});

test("copying fails: the letter is marked for Ctrl+C and the address is shown", async ({ page }) => {
  await boot(page);
  await page.evaluate(() => {
    navigator.clipboard.writeText = () => Promise.reject(new Error("no"));
  });
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await box.getByRole("button", { name: "Copy the letter" }).click();
  await expect(box.getByRole("alert")).toContainText("Townlight could not copy the letter. It is marked now. Press Ctrl+C.");
  await expect(letterBox(page)).toBeFocused();
  expect(await letterBox(page).evaluate((el: HTMLTextAreaElement) => el.selectionEnd - el.selectionStart === el.value.length)).toBe(true);
  await box.getByRole("button", { name: "Copy the address" }).click();
  await expect(box.getByRole("alert")).toContainText("Copy it by hand: ");
  await expect(box.getByRole("alert")).toContainText("@");
});

test("keyboard only: one request of a pile from the list to the next one", async ({ page }) => {
  await boot(page, { answerPile: 2 });
  /** Tab until this control has the focus. It must be in view and not under the head of the panel. */
  const tabTo = async (name: RegExp) => {
    for (let i = 0; i < 80; i += 1) {
      await page.keyboard.press("Tab");
      const at = await page.evaluate(() => {
        const el = document.activeElement as HTMLElement;
        const rect = el.getBoundingClientRect();
        const top = document.elementFromPoint(rect.left + rect.width / 2, rect.top + Math.min(rect.height / 2, 12));
        return {
          text: (el.getAttribute("aria-label") || (el as any).labels?.[0]?.textContent || el.textContent || "").trim(),
          seen: Boolean(top && (el === top || el.contains(top) || top.contains(el))),
        };
      });
      if (name.test(at.text)) {
        expect(at.seen, `${name} is in view`).toBe(true);
        return;
      }
    }
    throw new Error(`No way to ${name} with Tab`);
  };
  await openAnswerPile(page);
  await expect(page.getByRole("button", { name: "Start with the first" })).toBeEnabled();
  await tabTo(/^Text with fields$/);
  await page.keyboard.press("Control+End");
  await page.keyboard.type(" Thank you.");
  await tabTo(/^Use this text for this pile$/);
  await page.keyboard.press("Enter");
  await expect(page.locator("[data-pile-wording]")).toContainText("The text is saved for this pile.");
  await tabTo(/^Start with the first$/);
  await page.keyboard.press("Space");
  await expect(page.locator("#pile-panel-title")).toBeFocused();
  await expect(page.locator("#pile-panel-title")).toHaveText("REQ-2027-1001");
  await readWhole(page);
  await expect(page.getByRole("button", { name: "Approve this answer" })).toBeEnabled();
  await tabTo(/^Letter$/);
  await expect(letterBox(page)).toHaveValue(/Thank you\.$/);
  await tabTo(/^Approve this answer$/);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Copy the letter" })).toBeFocused();
  await tabTo(/^Mark answered and close$/);
  await page.keyboard.press("Enter");
  await expect(page.locator("#pile-panel-title")).toHaveText("REQ-2027-1002");
  await expect(page.locator("#pile-panel-title")).toBeFocused();
  await expect(page.locator("[data-pile-live]")).toContainText("The letter for REQ-2027-1002 is ready.");
});

test("a failed close says what is done, and the same button goes on from there", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await setPile(page, 'pile.flags.failStep = "fulfil";');
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box).toContainText("The response is exported. The request is not closed yet.");
  await expect(box.getByRole("alert")).toContainText("Records could not do this step. The request is not closed yet. Press the button again.");
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeFocused();
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box).toContainText("This request is answered and closed.");
  expect(await page.evaluate(() => (window as any).__pile.db.steps)).toEqual([
    "REQ-2027-0003:export", "REQ-2027-0003:fulfil", "REQ-2027-0003:close",
  ]);
});

test("someone else changed the facts: the approval is refused and nothing typed is lost", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await letterBox(page).fill("Dear Casey, my own words.");
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").due_on = "2027-09-09";`);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box.getByRole("alert")).toContainText("The facts behind this letter changed. Reload and read the letter again.");
  await expect(letterBox(page)).toHaveValue("Dear Casey, my own words.");
  await box.getByRole("button", { name: "Reload request" }).click();
  await expect(letterBox(page)).toHaveValue(/Dear Casey Muster/);
  await expect(page.getByLabel("Your earlier text (not saved)")).toHaveValue("Dear Casey, my own words.");
  await box.getByRole("button", { name: "Use my earlier text" }).click();
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box).toContainText("Approved. Copy the letter");
  expect((await pileCalls(page, "save-request-answer")).at(-1)!.text).toBe("Dear Casey, my own words.");
});

test("a draft that a person wrote is shown, and the standard answer changes only the box", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.answers["${IDS.R3}"] = { draft: "A person wrote this.", approved: null, kind: null, letters: [], done: [], copies: [] };`);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await expect(letterBox(page)).toHaveValue("A person wrote this.");
  await expect(box).toContainText("This request already has a draft.");
  await box.getByRole("button", { name: "Use the standard answer instead" }).click();
  await expect(letterBox(page)).toHaveValue(/does not keep police body camera video/);
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
  expect((await pileCalls(page, "get-request-answer")).at(-1)).toMatchObject({ standard: true, kind: "not_kept" });
  await box.getByRole("button", { name: "Show the saved draft again" }).click();
  await expect(letterBox(page)).toHaveValue("A person wrote this.");
});

test("an approved letter can change only through a new approval", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(letterBox(page)).toHaveJSProperty("readOnly", true);
  const first = await letterBox(page).inputValue();
  await box.getByRole("button", { name: "Change the letter" }).click();
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);
  await expect(box).toContainText("The approved letter counts until you approve the new one.");
  await letterBox(page).fill("A better letter.");
  await box.getByRole("button", { name: "Keep the approved letter" }).click();
  await expect(letterBox(page)).toHaveValue(first);
  await expect(page.getByLabel("Your earlier text (not saved)")).toHaveValue("A better letter.");
  await box.getByRole("button", { name: "Change the letter" }).click();
  await box.getByRole("button", { name: "Use my earlier text" }).click();
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  const saves = await pileCalls(page, "save-request-answer");
  expect(saves.map((call: any) => call.text)).toEqual([first, "A better letter."]);
});

test("a question is saved as a message and never closes the request", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R1);
  const box = answerBox(page);
  await expect(box.getByRole("button", { name: "Save this acknowledgement" })).toBeEnabled();
  await page.locator(`[data-pile-mark="${IDS.M1}"]`).getByRole("button", { name: "Yes" }).click();
  await expect(box.getByRole("button", { name: "Save this question" })).toBeEnabled();
  await expect(letterBox(page)).toHaveValue(/Please tell us which record and which dates\./);
  await expect(box).toContainText("It puts this letter in the local list of notices. Send the letter yourself.");
  await box.getByRole("button", { name: "Save this question" }).click();
  await expect(box).toContainText("The question is saved in the local list of notices. The request stays open.");
  await expect(box.getByRole("button", { name: "Copy the letter" })).toBeVisible();
  await expect(box.getByRole("button", { name: "Copy the address" })).toBeVisible();
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);
  await expect(letterBox(page)).toHaveValue(/Please tell us/);
  await page.keyboard.press("Control+Enter");
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(1);
});

test("a kind that does not fit any more gives way, with the reason, and typed text stays", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/does not keep police body camera video/);
  await letterBox(page).fill("My own words.");
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").marks = [];`);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box.getByRole("alert")).toContainText("Townlight did not find a record from your list in this request.");
  await box.getByRole("button", { name: "Reload request" }).click();
  await expect(box.getByLabel("Kind of answer")).toHaveValue("acknowledgement");
  await expect(letterBox(page)).toHaveValue(/We received your records request/);
  await expect(page.getByLabel("Your earlier text (not saved)")).toHaveValue("My own words.");
});

test("no standard answer fits: the box says why and opens the work tab", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R1}").status = "searching";`);
  await openRequest(page, IDS.R1);
  const box = answerBox(page);
  await expect(box).toContainText("Townlight has no standard answer for this request. Write your own answer.");
  await expect(letterBox(page)).toHaveCount(0);
  await box.getByRole("button", { name: "Write my own answer" }).click();
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
});

test("a pile of four: one text, then a tick and three presses for each request", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await boot(page, { answerPile: 4 });
  let presses = 0;
  const press = async (name: string) => {
    presses += 1;
    await page.getByRole("button", { name, exact: true }).click();
  };
  presses += 1;
  await openAnswerPile(page);
  const box = page.locator("[data-pile-wording]");
  await expect(box).toContainText("0 of 4 answered.");
  await expect(box.getByRole("listitem").filter({ hasText: "REQ-2027-1001" })).toContainText("To approve");
  await expect(box.getByLabel("Kind of answer")).toHaveValue("not_kept");
  await box.getByLabel("Text with fields").fill("Hello {name}. We do not have {records}. {number}");
  await press("Use this text for this pile");
  await expect(box).toContainText("The text is saved for this pile. No request is approved.");
  expect(await pileCalls(page, "save-pile-answer")).toEqual([
    { id: PILE, kind: "not_kept", body: "Hello {name}. We do not have {records}. {number}", version: 0, pile_version: 4 },
  ]);
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
  await press("Start with the first");
  for (let n = 1; n <= 4; n += 1) {
    await expect(page.locator("#pile-panel-title")).toHaveText(`REQ-2027-100${n}`);
    await expect(page.locator("#pile-panel-title")).toBeFocused();
    await expect(page.locator("[data-pile-run]")).toContainText(`${n - 1} of 4 answered.`);
    await expect(letterBox(page)).toHaveValue(`Hello Member ${n} Example. We do not have police body camera video. REQ-2027-100${n}`);
    await expect(letterBox(page)).toBeInViewport();
    // The next request never starts with a tick.
    await expect(wholeTick(page)).not.toBeChecked();
    presses += 1;
    await wholeTick(page).check();
    await press("Approve this answer");
    await press("Copy the letter");
    await press("Mark answered and close");
  }
  await expect(box).toContainText("4 of 4 answered.");
  await expect(box).toContainText("No other request in this pile waits for an approval.");
  await expect(page.locator("#pile-panel-title")).toBeFocused();
  expect(presses).toBe(3 + 4 * 4);
  const saves = await pileCalls(page, "save-request-answer");
  expect(saves.map((call: any) => call.id)).toEqual([1, 2, 3, 4].map(memberId));
  expect(saves.every((call: any) => call.pile_id === PILE)).toBe(true);
});

test("going through a pile: Skip, a request opened alone, Stop, and a failed next", async ({ page }) => {
  await boot(page, { answerPile: 4 });
  await setPile(page, `pile.db.items.find((item) => item.id === "${memberId(3)}").marks = [];`);
  await openAnswerPile(page);
  const box = page.locator("[data-pile-wording]");
  await expect(box).toContainText("0 of 4 answered. 1 needs a look.");
  await expect(box.getByRole("listitem").filter({ hasText: "REQ-2027-1003" })).toContainText("Needs a look");
  // A text or a kind that is not saved for the pile must not be used by accident.
  await box.getByLabel("Kind of answer").selectOption("copies");
  await box.getByRole("button", { name: "Start with the first" }).click();
  await expect(box.getByRole("alert")).toContainText("The text for this pile is not saved.");
  await box.getByLabel("Kind of answer").selectOption("not_kept");
  await box.getByRole("button", { name: "Start with the first" }).click();
  const title = page.locator("#pile-panel-title");
  await expect(title).toHaveText("REQ-2027-1001");
  await letterBox(page).fill("Half a letter.");
  await page.getByRole("button", { name: "Skip" }).click();
  await expect(title).toHaveText("REQ-2027-1002");
  await expect(page.locator("[data-pile-panel]")).toContainText("the letter for REQ-2027-1001");
  await readWhole(page);
  await page.getByRole("button", { name: "Approve this answer" }).click();
  await setPile(page, 'pile.flags.failOnce["list-pile-answers"] = true;');
  await page.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(page.locator("[data-pile-run]").getByRole("alert")).toContainText("The next request could not be opened.");
  await page.getByRole("button", { name: "Next request" }).click();
  await expect(title).toHaveText("REQ-2027-1004");
  await page.getByRole("button", { name: "Stop" }).click();
  await expect(title).toHaveText("Body camera video");
  await expect(box).toContainText("1 of 4 answered. 1 needs a look.");
  await box.getByRole("button", { name: "REQ-2027-1003" }).click();
  await expect(title).toHaveText("REQ-2027-1003");
  await expect(page.locator("[data-pile-run]")).toHaveCount(0);
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(1);
});

test("one answer for a pile shows only for a confirmed pile of the same request", async ({ page }) => {
  await boot(page);
  for (const id of [IDS.P1, IDS.P2]) {
    await page.locator(`[data-pile-open-pile="${id}"]`).first().evaluate((el) => (el as HTMLElement).click());
    await expect(page.locator("#pile-panel-title")).not.toHaveText("Pile");
    await expect(page.locator("[data-pile-wording]")).toHaveCount(0);
    await page.getByRole("button", { name: "Yes, keep together" }).click();
    await expect(page.locator("[data-pile-panel]")).toContainText("Pile kept together.");
    await expect(page.locator("[data-pile-wording]")).toHaveCount(id === IDS.P1 ? 1 : 0);
  }
});

test("a text for a pile that someone else saved first is shown, and yours stays below it", async ({ page }) => {
  await boot(page, { answerPile: 2 });
  await openAnswerPile(page);
  const box = page.locator("[data-pile-wording]");
  await box.getByLabel("Text with fields").fill("Mine {records}");
  await setPile(page, `pile.db.pileAnswers["${PILE}"] = { kind: "not_kept", body: "Theirs {records}", version: 1 };`);
  await box.getByRole("button", { name: "Use this text for this pile" }).click();
  await expect(box.getByRole("alert")).toContainText("Someone else changed this text. Reload and try again.");
  await box.getByRole("button", { name: "Reload", exact: true }).click();
  await expect(box.getByLabel("Text with fields")).toHaveValue("Theirs {records}");
  await expect(box.getByLabel("Your earlier text (not saved)")).toHaveValue("Mine {records}");
  await box.getByRole("button", { name: "Use my earlier text" }).click();
  await openRequest(page, IDS.R2);
  await expect(page.locator("[data-pile-panel]")).toContainText("the text for the pile Body camera video");
  await page.getByRole("button", { name: "Open the text for the pile Body camera video" }).click();
  await expect(box.getByLabel("Text with fields")).toHaveValue("Mine {records}");
  await box.getByRole("button", { name: "Use this text for this pile" }).click();
  await expect(box).toContainText("The text is saved for this pile.");
  expect((await pileCalls(page, "save-pile-answer")).at(-1)).toMatchObject({ body: "Mine {records}", version: 1 });
});

test("standard answers in Settings: save, unknown field, conflict, built-in text", async ({ page }) => {
  await boot(page);
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const section = page.locator("[data-pile-texts]");
  await expect(section).toContainText("Ask your town's lawyer which sentences your state needs.");
  await expect(section.getByRole("textbox")).toHaveCount(4);
  const text = section.getByLabel("We do not keep this", { exact: true });
  await text.fill("No {records} here. {fee}");
  await section.getByRole("button", { name: "Save: We do not keep this" }).click();
  await expect(section.getByRole("alert")).toContainText("The text has a field that Townlight does not know.");
  await expect(text).toHaveValue("No {records} here. {fee}");
  await text.fill("No {records} here.");
  await section.getByRole("button", { name: "Save: We do not keep this" }).click();
  await expect(section).toContainText("Saved. New letters use this text.");
  await expect(section).toContainText("This is the text of your town.");
  expect((await pileCalls(page, "save-answer-text")).at(-1)).toEqual({ kind: "not_kept", body: "No {records} here.", version: 0 });

  await text.fill("My newer text {records}");
  await setPile(page, 'Object.assign(pile.db.answerTexts[1], { body: "Their text {records}", version: 2 });');
  await section.getByRole("button", { name: "Save: We do not keep this" }).click();
  await section.getByRole("button", { name: "Reload", exact: true }).click();
  await expect(text).toHaveValue("Their text {records}");
  await expect(section.getByLabel("Your earlier text (not saved)")).toHaveValue("My newer text {records}");
  await section.getByRole("button", { name: "Remove my earlier text: We do not keep this" }).click();
  await section.getByRole("button", { name: "Use the built-in text again: We do not keep this" }).click();
  await expect(section).toContainText("The built-in text is used again.");
  await expect(text).toHaveValue(/^Dear \{name\},/);
  await expect(section.getByLabel("Your earlier text (not saved)")).toHaveValue("Their text {records}");
  expect((await pileCalls(page, "save-answer-text")).at(-1)).toEqual({ kind: "not_kept", body: null, version: 2 });
  // The version goes on after a reset. Whether a text is built in comes from `built_in` only.
  await expect(section.locator("#pile-text-state-not_kept")).toContainText("This is the built-in text.");
  await section.getByRole("button", { name: "Remove my earlier text: We do not keep this" }).click();
  await text.fill("A third text {records}");
  await section.getByRole("button", { name: "Save: We do not keep this" }).click();
  await expect(section.locator("#pile-text-state-not_kept")).toContainText("This is the text of your town.");
  expect((await pileCalls(page, "save-answer-text")).at(-1)).toEqual({ kind: "not_kept", body: "A third text {records}", version: 3 });

  // Text that is not saved is still there after Settings was closed, and says so.
  const question = section.getByLabel("Question to the requester", { exact: true });
  await question.fill("Half a question {missing}");
  await page.locator("#pile-settings").getByRole("button", { name: "Back to the list" }).click();
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  await expect(question).toHaveValue("Half a question {missing}");
  await expect(section).toContainText("You changed it and did not save it yet.");
});

test("hostile words stay plain text in every answer box", async ({ page }) => {
  const evil = `</textarea><script>window.__pwned=3</script><img src=x onerror="window.__pwned=4">`;
  await boot(page, { answerPile: 2 });
  await page.evaluate(
    ({ evil, id, member, pileId }) => {
      const { db } = (window as any).__pile;
      for (const key of [id, member]) db.items.find((item: any) => item.id === key).requester = evil;
      const copy = { id: "c1", title: evil, file_name: evil, status: evil, sha256: evil };
      db.answers[id] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [copy] };
      const kinds = ["copies", "not_kept", "question", "acknowledgement"].map((kind) => ({
        kind, can_use: kind === "copies", why_not: kind === "copies" ? null : evil,
      }));
      db.answerExtra = { [id]: { why: evil, contact: evil, number: evil, kinds } };
      db.pileAnswers[pileId] = { kind: "not_kept", body: `${evil} {records}`, version: 1 };
      db.piles[pileId].label = evil;
      db.answerTexts[0].body = evil;
    },
    { evil, id: IDS.R3, member: memberId(1), pileId: PILE },
  );
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(evil);
  await expect(answerBox(page)).toContainText(`Question to the requester: ${evil}`);
  await letterBox(page).press("End");
  await page.keyboard.type("x");
  // A late error of the service, about a request that was left, with hostile words in it.
  await setPile(page, 'pile.flags.delayNext["save-request-answer"] = [200]; pile.flags.conflictOnce["save-request-answer"] = true;');
  await readWhole(page);
  await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
  await openAnswerPile(page);
  await expect(page.locator("[data-pile-panel]")).toContainText(`The answer for ${evil} was not saved.`);
  await expect(page.locator("[data-pile-panel]")).toContainText(`the letter for ${evil}`);
  await expect(page.locator("[data-pile-wording]").getByLabel("Text with fields")).toHaveValue(`${evil} {records}`);
  await page.getByRole("button", { name: "Start with the first" }).click();
  await expect(letterBox(page)).toHaveValue(/onerror/);
  await page.keyboard.press("Escape");
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  await expect(page.locator("[data-pile-texts]").getByLabel("Released copies", { exact: true })).toHaveValue(evil);
  expect(await page.evaluate(() => (window as any).__pwned)).toBeUndefined();
  await expect(page.locator("[data-pile-view] script, [data-pile-view] img")).toHaveCount(0);
});

/** Real answers of the Records service, made in its own test run with made-up data. Do not edit by hand. */
const REAL_ANSWERS = {
  "texts": {
    "texts": [
      {
        "kind": "copies",
        "body": "Dear {name},\n\nThis is the answer to your records request {number}, received {received}.\n\nWe release these copies:\n\n{copies}\n\nRecords office",
        "built_in": true,
        "version": 0
      },
      {
        "kind": "not_kept",
        "body": "Dear {name},\n\nThis is about your records request {number}, received {received}.\n\nThe town does not keep {records}.\n\n{keepers}\n\nIf you think this is wrong, or you want other records, please answer this letter.\n\nRecords office",
        "built_in": true,
        "version": 0
      },
      {
        "kind": "question",
        "body": "Dear {name},\n\nThis is about your records request {number}, received {received}.\n\nWe need to know more before we can search. Please tell us {missing}.\n\nRecords office",
        "built_in": true,
        "version": 0
      },
      {
        "kind": "acknowledgement",
        "body": "Dear {name},\n\nWe received your records request on {received}. Its number is {number}.\n\nWe plan to answer by {due}.\n\nRecords office",
        "built_in": true,
        "version": 0
      }
    ],
    "fields": [
      "name",
      "number",
      "received",
      "due",
      "records",
      "keepers",
      "missing",
      "copies"
    ]
  },
  "letter": {
    "request_id": "75fc332b-c770-43c2-bd58-00e3d1050ae9",
    "number": "REQ-0001",
    "kind": "not_kept",
    "kinds": [
      {
        "kind": "copies",
        "can_use": false,
        "why_not": "No document is attached to this request."
      },
      {
        "kind": "not_kept",
        "can_use": true,
        "why_not": null
      },
      {
        "kind": "question",
        "can_use": false,
        "why_not": "Nobody confirmed that this request is too vague."
      },
      {
        "kind": "acknowledgement",
        "can_use": true,
        "why_not": null
      }
    ],
    "why": "Your list says that the town does not keep police reports. Nobody has confirmed this yet.",
    "text": "Dear Eve Marsh,\n\nThis is about your records request REQ-0001, received August 2, 2027.\n\nThe town does not keep police reports.\n\nThe county sheriff keeps them.\n\nIf you think this is wrong, or you want other records, please answer this letter.\n\nRecords office",
    "source": "standard",
    "copies": [],
    "contact": "eve@example.org",
    "saved_response_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "approved_response_sha256": null,
    "basis_sha256": "3a950e9c211944375ebf2e655a518b75f778aca291f5e9238b7341b649eab0f0",
    "confirms_mark": true,
    "next_step": "approve",
    "before_close": [],
    "more_words": []
  },
  "ask": {
    "kind": "not_kept",
    "text": "Dear Eve Marsh,\nAbout REQ-0001: the town does not keep police reports.\nThe county sheriff keeps them.\nRecords office",
    "pile_id": "1d8935af-11bf-404c-a0bd-ba1ce005ed63",
    "expected_response_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "basis_sha256": "e7cc2e251bbde02a5514682dc201b6141da4fa0bd2a5b5a39e9c271bba0aa355",
    "asks_nothing_else": true
  },
  "approved": {
    "request_id": "75fc332b-c770-43c2-bd58-00e3d1050ae9",
    "number": "REQ-0001",
    "kind": "not_kept",
    "kinds": [
      {
        "kind": "copies",
        "can_use": false,
        "why_not": "No document is attached to this request."
      },
      {
        "kind": "not_kept",
        "can_use": true,
        "why_not": null
      },
      {
        "kind": "question",
        "can_use": false,
        "why_not": "Nobody confirmed that this request is too vague."
      },
      {
        "kind": "acknowledgement",
        "can_use": false,
        "why_not": "Work on this request already started, so it needs no acknowledgement."
      }
    ],
    "why": "Synthetic Records Officer confirmed that the town does not keep police reports.",
    "text": "Dear Eve Marsh,\nAbout REQ-0001: the town does not keep police reports.\nThe county sheriff keeps them.\nRecords office",
    "source": "saved",
    "copies": [],
    "contact": "eve@example.org",
    "saved_response_sha256": "e90672555ba40aa4c71c088816d0acdd157f48225193459eb9a61866c2fa7ef1",
    "approved_response_sha256": "e90672555ba40aa4c71c088816d0acdd157f48225193459eb9a61866c2fa7ef1",
    "basis_sha256": "e31372f544ae82619728861560add4e96e3e0f0ec9bba398e87bceb3046de20d",
    "confirms_mark": false,
    "next_step": "export",
    "before_close": [],
    "more_words": []
  },
  "pile": {
    "answer": {
      "kind": "not_kept",
      "body": "Dear {name},\nAbout {number}: the town does not keep {records}.\n{keepers}\nRecords office",
      "version": 1
    },
    "counts": {
      "total": 2,
      "new_members": 1,
      "answered": 0,
      "approved": 1,
      "question_saved": 0,
      "to_approve": 1,
      "needs_look": 1
    },
    "members": [
      {
        "request_id": "008f56f9-ae91-4981-9cef-5949567ebc2f",
        "number": "REQ-0002",
        "name": "Ann Ordway",
        "state": "to_approve",
        "why": ""
      },
      {
        "request_id": "1bacfbee-7749-493c-83e0-e16afbe3846f",
        "number": "REQ-0003",
        "name": "Eve Marsh",
        "state": "needs_look",
        "why": "Not confirmed in this pile."
      },
      {
        "request_id": "75fc332b-c770-43c2-bd58-00e3d1050ae9",
        "number": "REQ-0001",
        "name": "Eve Marsh",
        "state": "approved",
        "why": ""
      }
    ],
    "next_request_id": "008f56f9-ae91-4981-9cef-5949567ebc2f"
  },
  "none": {
    "request_id": "1bacfbee-7749-493c-83e0-e16afbe3846f",
    "number": "REQ-0003",
    "kind": null,
    "kinds": [
      {
        "kind": "copies",
        "can_use": false,
        "why_not": "No document is attached to this request."
      },
      {
        "kind": "not_kept",
        "can_use": false,
        "why_not": "Townlight did not find a record from your list in this request."
      },
      {
        "kind": "question",
        "can_use": false,
        "why_not": "Nobody confirmed that this request is too vague."
      },
      {
        "kind": "acknowledgement",
        "can_use": false,
        "why_not": "Work on this request already started, so it needs no acknowledgement."
      }
    ],
    "why": "Townlight has no standard answer for this request. Write your own answer.",
    "text": "",
    "source": "standard",
    "copies": [],
    "contact": "eve@example.org",
    "saved_response_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "approved_response_sha256": null,
    "basis_sha256": null,
    "confirms_mark": false,
    "next_step": "approve",
    "before_close": [],
    "more_words": []
  },
  "reset": {
    "kind": "not_kept",
    "body": "Dear {name},\n\nThis is about your records request {number}, received {received}.\n\nThe town does not keep {records}.\n\n{keepers}\n\nIf you think this is wrong, or you want other records, please answer this letter.\n\nRecords office",
    "built_in": true,
    "version": 4
  },
  "more": {
    "kind": "acknowledgement",
    "kinds": [
      {
        "kind": "copies",
        "can_use": false,
        "why_not": "No document is attached to this request."
      },
      {
        "kind": "not_kept",
        "can_use": true,
        "why_not": null
      },
      {
        "kind": "question",
        "can_use": false,
        "why_not": "Nobody confirmed that this request is too vague."
      },
      {
        "kind": "acknowledgement",
        "can_use": true,
        "why_not": null
      }
    ],
    "why": "This request is new and has no acknowledgement yet. The request may ask for more than the records on your list. Read the whole request, then choose the letter.",
    "text": "Dear Eve Marsh,\n\nWe received your records request on August 2, 2027. Its number is REQ-0004.\n\nWe plan to answer by August 5, 2027.\n\nRecords office",
    "source": "standard",
    "basis_sha256": "0e1742e150c749143a42aa1f7b2332ec6872e25078941557b539d20165a24e28",
    "confirms_mark": false,
    "next_step": "approve",
    "before_close": [],
    "more_words": []
  },
  "chosen": {
    "kind": "not_kept",
    "kinds": [
      {
        "kind": "copies",
        "can_use": false,
        "why_not": "No document is attached to this request."
      },
      {
        "kind": "not_kept",
        "can_use": true,
        "why_not": null
      },
      {
        "kind": "question",
        "can_use": false,
        "why_not": "Nobody confirmed that this request is too vague."
      },
      {
        "kind": "acknowledgement",
        "can_use": true,
        "why_not": null
      }
    ],
    "why": "Your list says that the town does not keep police reports. Nobody has confirmed this yet.",
    "text": "Dear Eve Marsh,\n\nThis is about your records request REQ-0004, received August 2, 2027.\n\nThe town does not keep police reports.\n\nThe county sheriff keeps them.\n\nIf you think this is wrong, or you want other records, please answer this letter.\n\nRecords office",
    "source": "standard",
    "basis_sha256": "f9c564ce2fdbe3f508aa01f58012bfc3dd5488ba2916bff497e5aee007454d4e",
    "confirms_mark": true,
    "next_step": "approve",
    "before_close": [],
    "more_words": [
      "payroll records"
    ]
  },
  "unread": {
    "kind": "acknowledgement",
    "kinds": [
      {
        "kind": "copies",
        "can_use": false,
        "why_not": "No document is attached to this request."
      },
      {
        "kind": "not_kept",
        "can_use": false,
        "why_not": "A file of this request has no text that Townlight can read. Open the file, read it, and press: I read the file."
      },
      {
        "kind": "question",
        "can_use": false,
        "why_not": "Nobody confirmed that this request is too vague."
      },
      {
        "kind": "acknowledgement",
        "can_use": true,
        "why_not": null
      }
    ],
    "why": "This request is new and has no acknowledgement yet. A file of this request has no text that Townlight can read. Open the file, read it, and press: I read the file.",
    "text": "Dear Eve Marsh,\n\nWe received your records request on August 2, 2027. Its number is REQ-0005.\n\nWe plan to answer by August 5, 2027.\n\nRecords office",
    "source": "standard",
    "basis_sha256": "5ccc946e8d1a21e39a9261facfd0d737ad3560a297cf48e961199b4447dfe6bf",
    "confirms_mark": false,
    "next_step": "approve",
    "before_close": [],
    "more_words": []
  },
  "guessed": {
    "kind": null,
    "kinds": [
      {
        "kind": "copies",
        "can_use": false,
        "why_not": "No document is attached to this request."
      },
      {
        "kind": "not_kept",
        "can_use": false,
        "why_not": "The received date is a guess, and nobody has checked it. Confirm or correct the received date first."
      },
      {
        "kind": "question",
        "can_use": false,
        "why_not": "Nobody confirmed that this request is too vague."
      },
      {
        "kind": "acknowledgement",
        "can_use": false,
        "why_not": "The received date is a guess, and nobody has checked it. Confirm or correct the received date first."
      }
    ],
    "why": "The received date is a guess, and nobody has checked it. Confirm or correct the received date first.",
    "text": "",
    "source": "standard",
    "basis_sha256": null,
    "confirms_mark": false,
    "next_step": "approve",
    "before_close": [],
    "more_words": []
  },
  "members": [
    {
      "request_id": "3ca5299e-685b-420d-9367-4e60389dafff",
      "number": "REQ-0004",
      "name": "Eve Marsh",
      "state": "needs_look",
      "why": "The request may ask for more than the records on your list. Read the whole request, then choose the letter."
    },
    {
      "request_id": "73e9c8e8-73cb-40ba-ac37-9df0d21efa83",
      "number": "REQ-0006",
      "name": "Eve Marsh",
      "state": "needs_look",
      "why": "The received date is a guess, and nobody has checked it. Confirm or correct the received date first."
    },
    {
      "request_id": "fd325eaf-e8f6-4ade-a060-554b44de41f0",
      "number": "REQ-0005",
      "name": "Eve Marsh",
      "state": "needs_look",
      "why": "A file of this request has no text that Townlight can read. Open the file, read it, and press: I read the file."
    }
  ],
  "receivedAsk": {
    "received_on": "2026-11-02",
    "version": 2
  },
  "received": {
    "id": "a6ecf51b-54bd-45f2-b7b7-45c4494a2517",
    "tracking_number": "REQ-0008",
    "requester": "Eve Marsh",
    "contact": "eve@example.org",
    "received_at": "2026-11-02T12:00:00-07:00",
    "received_guessed": false,
    "received_unreadable": false,
    "received_checked": true,
    "received_checked_by": "Synthetic Records Officer",
    "received_checked_at": "2026-12-25T13:33:56.887884-07:00",
    "due_on": "2026-11-10",
    "days_left": -45,
    "due_state": "overdue",
    "due_reviewed": true,
    "text_start": "Please send the police reports for 14 Kestrel Lane in 2020.",
    "status": "received",
    "version": 3,
    "piles": [],
    "marks": [],
    "notice": "A person set or checked the due date, so it did not change. Check that it still fits the received date."
  },
  "reworded": {
    "kind": "not_kept",
    "next_step": "approve",
    "why": "Synthetic Records Officer confirmed that the town does not keep police reports. The words of the request changed after the letter was approved. Read and approve the letter again."
  },
  "missing": {
    "kind": "copies",
    "next_step": "approve",
    "before_close": [
      "Save release, redact, or exempt decisions before building a release package."
    ]
  },
  "missingCopy": {
    "kind": "copies",
    "next_step": "export",
    "before_close": [
      "Attach a redacted copy before packaging these decisions.",
      "The file of the release copy copy-fff993.txt is missing or was changed. Attach the release copy again."
    ]
  }
};

test("the real answers of the service show the right letter, states and buttons", async ({ page }) => {
  await boot(page, { answerPile: 3 });
  // Hand the answers of the service to the screen as they are. Only the ids fit the list of this test.
  await page.evaluate(
    ({ real, ids }) => {
      const w = window as any;
      const core = w.__TAURI__?.core ?? w.__TAURI_INTERNALS__;
      const before = core.invoke;
      const first = real.letter.request_id;
      const map: Record<string, string> = {
        [real.none.request_id]: ids.R1,
        [first]: ids.M1,
        [real.pile.next_request_id]: ids.M2,
        [real.received.id]: ids.R2,
      };
      const fit = (value: any) =>
        JSON.parse(Object.entries(map).reduce((text, [from, to]) => text.split(from).join(to), JSON.stringify(value)));
      w.realCalls = [];
      let saved = false;
      let dated = false;
      w.realMembers = false;
      w.realReworded = false;
      const short: Record<string, any> = { [ids.R3]: real.more, [ids.M3]: real.unread, [ids.R2]: real.guessed };
      core.invoke = async (command: string, args: any) => {
        const req = args?.request;
        const answers: Record<string, () => any> = {
          "get-answer-texts": () => real.texts,
          "list-pile-answers": () => (w.realMembers ? { ...real.pile, members: real.members } : real.pile),
          "get-request-answer": () =>
            short[req.id] && !(req.id === ids.R2 && dated) ? { ...real.letter, ...(req.id === ids.R3 && req.kind === "not_kept" ? real.chosen : short[req.id]), request_id: req.id }
              : req.id === ids.R1 ? real.none
              : req.id === ids.M2 ? { ...real.none, request_id: ids.M2, text: "A draft of a person.", source: "saved" }
                : saved ? { ...real.approved, ...(w.realReworded ? real.reworded : {}) } : real.letter,
          "save-request-answer": () => ((saved = true), real.approved),
          "set-pile-received-date": () => ((dated = true), real.received),
          "save-answer-text": () => ({
            ...real.texts,
            texts: real.texts.texts.map((text: any) => (text.kind === "not_kept" ? real.reset : text)),
          }),
        };
        const answer = command === "records_domain_request" && answers[req?.operation];
        if (dated && req?.operation === "get-pile-request" && req.id === ids.R2)
          return { ...(await before(command, args)), ...fit(real.received), notice: undefined };
        if (!answer) return before(command, args);
        w.realCalls.push(req);
        return fit(answer());
      };
    },
    { real: REAL_ANSWERS, ids: { R1: IDS.R1, R2: IDS.R2, R3: IDS.R3, M1: memberId(1), M2: memberId(2), M3: memberId(3) } },
  );
  const box = answerBox(page);
  await openRequest(page, IDS.R1);
  await expect(box).toContainText("Why: Townlight has no standard answer for this request. Write your own answer.");
  await expect(box.getByRole("button", { name: "Write my own answer" })).toBeVisible();
  await expect(box.locator('[data-answer-action="save"]')).toHaveCount(0);

  await openAnswerPile(page);
  const pile = page.locator("[data-pile-wording]");
  await expect(pile).toContainText("0 of 2 answered. 1 needs a look.");
  await expect(pile.getByRole("listitem").filter({ hasText: "REQ-0003" })).toContainText("Needs a look");
  await expect(pile.getByRole("listitem").filter({ hasText: "REQ-0003" })).toContainText("Not confirmed in this pile.");
  await expect(pile.getByRole("listitem").filter({ hasText: "REQ-0002" })).toContainText("To approve");
  await expect(pile.getByRole("listitem").filter({ hasText: "REQ-0001" })).toContainText("Approved");
  await expect(pile.getByLabel("Text with fields")).toHaveValue(REAL_ANSWERS.pile.answer.body);
  // The list says "To approve", but the full check finds no letter that fits.
  await pile.getByRole("button", { name: "Start with the first" }).click();
  await expect(letterBox(page)).toHaveValue("A draft of a person.");
  await expect(letterBox(page)).toHaveJSProperty("readOnly", true);
  await expect(box.locator('[data-answer-action="save"]')).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Skip" })).toBeEnabled();

  await openRequest(page, memberId(1));
  await expect(letterBox(page)).toHaveValue(REAL_ANSWERS.letter.text);
  await expect(box).toContainText("This also confirms the mark: We do not keep this.");
  // The answer of the service approves the text that was sent, so send that text.
  await letterBox(page).fill(REAL_ANSWERS.approved.text);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  await expect(letterBox(page)).toHaveValue(REAL_ANSWERS.approved.text);
  const calls = await page.evaluate(() => (window as any).realCalls);
  expect(calls.at(-1)).toMatchObject({
    operation: "save-request-answer",
    kind: "not_kept",
    text: REAL_ANSWERS.approved.text,
    expected_response_sha256: REAL_ANSWERS.letter.saved_response_sha256,
    basis_sha256: REAL_ANSWERS.letter.basis_sha256,
    asks_nothing_else: REAL_ANSWERS.ask.asks_nothing_else,
  });
  // The words of the request changed after the approval: the reason, a new tick, and no close.
  await page.evaluate(() => ((window as any).realReworded = true));
  await openRequest(page, IDS.R1);
  await openRequest(page, memberId(1));
  await expect(box).toContainText(`Why: ${REAL_ANSWERS.reworded.why}`);
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);
  await expect(box.getByRole("button", { name: "Approve this answer" })).toBeDisabled();
  await expect(wholeTick(page)).not.toBeChecked();

  // The reasons of the service, word for word.
  for (const [id, real] of [
    [IDS.R3, REAL_ANSWERS.more],
    [memberId(3), REAL_ANSWERS.unread],
    [IDS.R2, REAL_ANSWERS.guessed],
  ] as const) {
    await openRequest(page, id);
    await expect(box).toContainText(`Why: ${real.why}`);
    for (const entry of real.kinds.filter((item) => item.why_not))
      await expect(box.locator(".pile-answer-why-not")).toContainText(entry.why_not!);
  }
  await expect(box.locator('[data-answer-action="save"]')).toHaveCount(0);
  // The service offers another kind, but the clerk can choose this one.
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(REAL_ANSWERS.more.text);
  await box.getByLabel("Kind of answer").selectOption("not_kept");
  await expect(letterBox(page)).toHaveValue(REAL_ANSWERS.chosen.text);
  await expect(box).toContainText(`The request also has these words: ${REAL_ANSWERS.chosen.more_words.join(", ")}.`);
  expect((await page.evaluate(() => (window as any).realCalls)).at(-1)).toMatchObject({ operation: "get-request-answer", kind: "not_kept" });
  await openRequest(page, IDS.R2);
  const received = page.locator("section[aria-labelledby='pile-received-heading']");
  await received.getByLabel("Another date: received date", { exact: true }).fill(REAL_ANSWERS.receivedAsk.received_on);
  await received.getByRole("button", { name: "Use another date" }).click();
  await expect(page.locator("[data-pile-panel]")).toContainText(REAL_ANSWERS.received.notice);
  await expect(received).toContainText(`Checked by ${REAL_ANSWERS.received.received_checked_by}`);
  const asked = (await page.evaluate(() => (window as any).realCalls)).filter(
    (call: any) => call.operation === "set-pile-received-date",
  );
  expect(asked).toMatchObject([{ received_on: REAL_ANSWERS.receivedAsk.received_on, version: 1 }]);

  // The members of a pile, each with the reason of the service in full.
  await page.evaluate(() => ((window as any).realMembers = true));
  await openAnswerPile(page);
  for (const member of REAL_ANSWERS.members)
    await expect(pile.getByRole("listitem").filter({ hasText: member.number })).toContainText(member.why);

  // After a reset the version is not 0, and the text is still the built-in one.
  await page.keyboard.press("Escape");
  await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
  const texts = page.locator("[data-pile-texts]");
  await texts.getByRole("button", { name: "Use the built-in text again: We do not keep this" }).click();
  await expect(texts).toContainText("The built-in text is used again.");
  await expect(texts.locator("#pile-text-state-not_kept")).toContainText("This is the built-in text.");
  await texts.getByRole("button", { name: "Save: We do not keep this" }).click();
  await expect
    .poll(async () => (await page.evaluate(() => (window as any).realCalls)).filter((call: any) => call.operation === "save-answer-text").at(-1).version)
    .toBe(REAL_ANSWERS.reset.version);
});

// ---- the text on the screen is the text that is approved, copied and closed with ----

const APPROVED = "Approved letter of this test.";
const wholeTick = (page: Page) => page.getByLabel("I read the whole request. It asks for nothing else.");
/** The clerk read the request. Only a "We do not keep this" letter asks for the tick. */
async function readWhole(page: Page) {
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeVisible();
  await expect(letterBox(page)).not.toHaveAttribute("aria-busy", "true");
  if (await wholeTick(page).count()) await wholeTick(page).check();
}
/** A person checked the received date of the second request, so its letters can have the date. */
const dateChecked = (page: Page) =>
  setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R2}").received_guessed = false;`);
const approveOther = (page: Page, id: string, text: string) =>
  setPile(page, `pile.db.approveOther(${JSON.stringify(id)}, ${JSON.stringify(text)});`);
const notApproved = async (page: Page) => {
  const box = answerBox(page);
  await expect(box.locator("label[for='pile-answer-text']")).not.toHaveText("Approved letter");
  await expect(box.locator(".pile-badge-ok", { hasText: "Approved" })).toHaveCount(0);
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);
};

test("another kind of letter never stands as the approved one", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").marks.push({ ...pile.db.items.find((item) => item.id === "${IDS.R1}").marks[0], state: "confirmed" });`);
  await approveOther(page, IDS.R3, APPROVED);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await expect(letterBox(page)).toHaveValue(APPROVED);
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  await box.getByRole("button", { name: "Change the letter" }).click();
  await box.getByLabel("Kind of answer").selectOption("question");
  await expect(letterBox(page)).toHaveValue(/Please tell us/);
  await notApproved(page);
  await box.getByRole("button", { name: "Save this question" }).click();
  await expect(box).toContainText("The question is saved in the local list of notices.");
  await notApproved(page);
  await box.getByRole("button", { name: "Write another question" }).click();
  await expect(box.getByRole("button", { name: "Save this question" })).toBeEnabled();
  await expect(letterBox(page)).toHaveValue(/Please tell us/);
  await notApproved(page);
  await expect(box).toContainText("The approved letter counts until you approve the new one.");
  await box.getByRole("button", { name: "Keep the approved letter" }).click();
  await expect(letterBox(page)).toHaveValue(APPROVED);
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
});

test("the standard letter never stands as approved after the draft was approved on the other tab", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.answers["${IDS.R3}"] = { draft: "A person wrote this.", approved: null, kind: null, letters: [], done: [], copies: [] };`);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await box.getByRole("button", { name: "Use the standard answer instead" }).click();
  await expect(letterBox(page)).toHaveValue(/does not keep police body camera video/);
  await page.getByRole("tab", { name: "Work on one request" }).evaluate((el) => (el as HTMLElement).click());
  await expect(page.getByRole("heading", { name: "Request Intake" })).toBeVisible();
  await approveOther(page, IDS.R3, "A person wrote this.");
  const reads = (await pileCalls(page, "get-request-answer")).length;
  await page.getByRole("tab", { name: "Request pile" }).click();
  await expect.poll(async () => (await pileCalls(page, "get-request-answer")).length).toBeGreaterThan(reads);
  await expect(letterBox(page)).toHaveValue(/does not keep police body camera video/);
  await readWhole(page);
  await expect(box.getByRole("button", { name: "Approve this answer" })).toBeEnabled();
  await notApproved(page);
  await box.getByRole("button", { name: "Keep the approved letter" }).click();
  await expect(letterBox(page)).toHaveValue("A person wrote this.");
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
});

test("a wrong approved hash is never shown as approved, and Windows line ends are no difference", async ({ page }) => {
  await boot(page);
  await approveOther(page, IDS.R3, "Line one.\r\nLine two.");
  await openRequest(page, IDS.R3);
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  await expect(letterBox(page)).toHaveValue("Line one.\nLine two.");
  await openRequest(page, IDS.R2);
  await approveOther(page, IDS.R3, "Line one.");
  await setPile(page, `pile.db.answers["${IDS.R3}"].approved = "a".repeat(64);`);
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue("Line one.");
  await notApproved(page);
  await expect(answerBox(page).getByRole("button", { name: "Copy the letter" })).toHaveCount(0);
});

for (const [when, change] of [
  ["before the close", 'pile.db.approveOther(ID, "Letter B of another clerk.");'],
  ["between two steps of the close", 'pile.flags.otherAfterStep = "export";'],
]) {
  test(`someone else approved another letter ${when}: it needs its own reading press`, async ({ page }) => {
    await boot(page);
    await openRequest(page, IDS.R3);
    const box = answerBox(page);
    const close = box.getByRole("button", { name: "Mark answered and close" });
    await readWhole(page);
    await box.getByRole("button", { name: "Approve this answer" }).click();
    await expect(close).toBeEnabled();
    await setPile(page, change.replace("ID", JSON.stringify(IDS.R3)));
    await close.click();
    await expect(letterBox(page)).toHaveValue("Letter B of another clerk.");
    await expect(box.getByRole("alert")).toContainText("The text in the box is new.");
    await expect(box.getByRole("alert")).toContainText("If you already sent a letter, you sent a different one.");
    await expect(box).not.toContainText("Press the button again.");
    await expect(close).toHaveCount(0);
    await letterBox(page).focus();
    await page.keyboard.press("Control+Enter");
    expect(await pileCalls(page, "finish-records-request")).toHaveLength(1);
    // Leaving and coming back does not count as reading.
    await openRequest(page, IDS.R2);
    await openRequest(page, IDS.R3);
    await expect(letterBox(page)).toHaveValue("Letter B of another clerk.");
    await expect(close).toHaveCount(0);
    await box.getByRole("button", { name: "I read the new letter" }).click();
    await close.click();
    await expect(box).toContainText("This request is answered and closed.");
    const finishes = await pileCalls(page, "finish-records-request");
    expect(finishes).toHaveLength(2);
    expect(finishes[1].approved_response_sha256).not.toBe(finishes[0].approved_response_sha256);
  });
}

test("someone else closed the request with another letter: the screen does not call it yours", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await approveOther(page, IDS.R3, "Letter B of another clerk.");
  await setPile(page, `pile.db.answers["${IDS.R3}"].done = ["export", "fulfil", "close"]; pile.db.items.find((item) => item.id === "${IDS.R3}").status = "closed";`);
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(letterBox(page)).toHaveValue("Letter B of another clerk.");
  await expect(box.getByRole("alert")).toContainText("If you already sent a letter, you sent a different one.");
});

for (const place of ["#pile-search-input", "#pile-text-not_kept", "[data-pile-panel]"]) {
  test(`Ctrl+Enter outside the Answer box does nothing, held or not: ${place}`, async ({ page }) => {
    await boot(page, { answerPile: 3 });
    await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
    await expect(page.locator("#pile-text-not_kept")).toBeVisible();
    if (place === "#pile-search-input") {
      await page.locator("#pile-settings").getByRole("button", { name: "Back to the list" }).click();
    }
    await openAnswerPile(page);
    await page.getByRole("button", { name: "Start with the first" }).click();
    await readWhole(page);
    await expect(page.getByRole("button", { name: "Approve this answer" })).toBeEnabled();
    await letterBox(page).scrollIntoViewIfNeeded();
    await page.locator(place).evaluate((el) => (el as HTMLElement).focus({ preventScroll: true }));
    await page.keyboard.down("Control");
    for (let i = 0; i < 40; i += 1) {
      await page.keyboard.down("Enter");
      await page.waitForTimeout(20);
    }
    await page.keyboard.up("Enter");
    await page.keyboard.up("Control");
    expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
    expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
  });
}

test("a key that is still down after an approval does nothing, also when the browser does not say repeat", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeEnabled();
  await letterBox(page).focus();
  const down = () =>
    page.evaluate(() =>
      document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true })),
    );
  await down();
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  await down();
  await page.waitForTimeout(100);
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
  await page.evaluate(() => document.activeElement!.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", bubbles: true })));
  await down();
  await expect(answerBox(page)).toContainText("This request is answered and closed.");
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(1);
});

test("typed text never disappears: no kind fits, or a new letter is approved", async ({ page }) => {
  await boot(page);
  await dateChecked(page);
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await letterBox(page).fill("My typed words.");
  await setPile(page, `Object.assign(pile.db.items.find((item) => item.id === "${IDS.R3}"), { marks: [], status: "searching" });`);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await box.getByRole("button", { name: "Reload request" }).click();
  await expect(box.getByRole("button", { name: "Write my own answer" })).toBeVisible();
  const earlier = page.getByLabel("Your earlier text (not saved)");
  await expect(earlier).toHaveValue("My typed words.");
  await expect(box.getByRole("button", { name: "Use my earlier text" })).toBeDisabled();
  await openRequest(page, IDS.R2);
  await openRequest(page, IDS.R3);
  await expect(earlier).toHaveValue("My typed words.");

  // An earlier text that is still on the screen stays after an approval.
  await openRequest(page, IDS.R2);
  await letterBox(page).fill("Words for Blake.");
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R2}").requester = "Blake Newname";`);
  await box.getByRole("button", { name: "Save this acknowledgement" }).click();
  await box.getByRole("button", { name: "Reload request" }).click();
  await expect(earlier).toHaveValue("Words for Blake.");
  await box.getByRole("button", { name: "Save this acknowledgement" }).click();
  await expect(box).toContainText("The acknowledgement is saved in the local list of notices.");
  await expect(earlier).toHaveValue("Words for Blake.");
});

for (const ending of ["good", "bad"]) {
  test(`a late ${ending} answer after sign-out says nothing to the next person`, async ({ page }) => {
    await boot(page);
    await openRequest(page, IDS.R3);
    await readWhole(page);
    await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeEnabled();
    await setPile(page, `pile.flags.delayNext["save-request-answer"] = [700]; pile.flags.conflictOnce["save-request-answer"] = ${ending === "bad"};`);
    await readWhole(page);
    await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
    await page.getByRole("button", { name: "Sign Out" }).evaluate((el) => (el as HTMLElement).click());
    await expect(page.locator("[data-pile-panel]")).toHaveCount(0);
    await openRecords(page);
    await expect(page.locator('[data-pile-open-request="' + IDS.R3 + '"]')).toBeVisible();
    await page.waitForTimeout(1000);
    await expect(page.locator("[data-pile-view]")).not.toContainText("The answer for");
    await expect(page.locator("[data-pile-live]")).not.toContainText("REQ-2027-0003");
  });
}

test("the not-saved message about a request goes away when that request is saved", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  const approve = answerBox(page).getByRole("button", { name: "Approve this answer" });
  await readWhole(page);
  await expect(approve).toBeEnabled();
  await setPile(page, 'pile.flags.delayNext["save-request-answer"] = [300]; pile.flags.conflictOnce["save-request-answer"] = true;');
  await approve.click();
  await openRequest(page, IDS.R2);
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText("The answer for REQ-2027-0003 was not saved.");
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await approve.click();
  await expect(answerBox(page)).toContainText("Approved. Copy the letter");
  await expect(panel).not.toContainText("was not saved");
});

test("the run says what is true for each request, and keeps the message before it", async ({ page }) => {
  await boot(page, { answerPile: 4 });
  await approveOther(page, memberId(2), APPROVED);
  await openAnswerPile(page);
  const live = page.locator("[data-pile-live]");
  await page.getByRole("button", { name: "Start with the first" }).click();
  await expect(live).toContainText("The letter for REQ-2027-1001 is ready. Read it, then approve it.");
  await letterBox(page).fill("Half a letter.");
  await page.getByRole("button", { name: "Skip" }).click();
  await expect(live).toContainText("The letter for REQ-2027-1001 is not saved.");
  await expect(live).toContainText("The letter for REQ-2027-1002 is already approved.");
  await expect(live).not.toContainText("then approve it");
  await page.getByRole("button", { name: "Skip" }).click();
  await expect(live).toHaveText("The letter for REQ-2027-1003 is ready. Read it, then approve it.");
  await readWhole(page);
  await page.getByRole("button", { name: "Approve this answer" }).click();
  await page.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(live).toContainText("REQ-2027-1003 is answered and closed.");
  await expect(live).toContainText("The letter for REQ-2027-1004 is ready.");
});

test("the run says when a request has no letter to approve", async ({ page }) => {
  await boot(page, { answerPile: 2 });
  await openAnswerPile(page);
  await expect(page.getByRole("button", { name: "Start with the first" })).toBeEnabled();
  await setPile(page, `Object.assign(pile.db.items.find((item) => item.id === "${memberId(1)}"), { marks: [], status: "searching" });`);
  await page.getByRole("button", { name: "Start with the first" }).click();
  const live = page.locator("[data-pile-live]");
  await expect(live).toContainText("There is no letter to approve for REQ-2027-1001.");
  await expect(live).not.toContainText("is ready");
});

test("the words of the request stand above the letter, long ones with Show all", async ({ page }) => {
  await boot(page, { answerPile: 2 });
  const long = Array.from({ length: 40 }, (_, n) => `Line ${n + 1} of the request.`).join("\n");
  await setPile(page, `pile.db.details["${memberId(1)}"].full_text = ${JSON.stringify(long)};`);
  const above = async () => {
    const text = (await page.locator(".pile-fulltext").boundingBox())!;
    const box = (await answerBox(page).boundingBox())!;
    expect(text.y + text.height).toBeLessThanOrEqual(box.y);
  };
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await above();
  await expect(page.getByRole("button", { name: /^Show all/ })).toHaveCount(0);
  await openAnswerPile(page);
  await page.getByRole("button", { name: "Start with the first" }).click();
  await expect(letterBox(page)).toHaveValue(/Member 1/);
  await above();
  const words = page.locator(".pile-fulltext");
  await expect(words).toContainText("Line 1 of the request.");
  await expect(words).not.toContainText("Line 40 of the request.");
  const all = page.getByRole("button", { name: "Show all of the request" });
  await expect(all).toHaveAttribute("aria-expanded", "false");
  await all.click();
  await expect(words).toContainText("Line 40 of the request.");
  const less = page.getByRole("button", { name: "Show less of the request" });
  await expect(less).toBeFocused();
  await expect(less).toHaveAttribute("aria-expanded", "true");
  await above();
});

test("a whole standard letter shows without scrolling inside its box", async ({ page }) => {
  await boot(page);
  await dateChecked(page);
  // The longest standard letter: released copies, one on each line.
  await setPile(page, `pile.db.answers["${IDS.R2}"] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: Array.from({ length: 12 }, (_, n) => ({ title: "Released memo about the draft budget of the parks department, part " + (n + 1), file_name: "memo-" + (n + 1) + ".pdf", status: "release copy", sha256: "c".repeat(64) })) };`);
  const whole = (selector: string) =>
    page.locator(selector).evaluate((el: HTMLTextAreaElement) => el.scrollHeight - el.clientHeight);
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/please answer this letter\.\n\nRecords office$/);
  expect(await whole("#pile-answer-text")).toBeLessThanOrEqual(0);
  await readWhole(page);
  await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  expect(await whole("#pile-answer-text")).toBeLessThanOrEqual(0);
  await openRequest(page, IDS.R2);
  await expect(letterBox(page)).toHaveValue(/part 12, memo-12\.pdf\n\nRecords office$/);
  expect(await whole("#pile-answer-text")).toBeLessThanOrEqual(0);
});

test("Ctrl+Enter waits until the end of a letter that is longer than the screen was in view", async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 620 });
  await boot(page);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeEnabled();
  await letterBox(page).fill(Array.from({ length: 45 }, (_, n) => `Line ${n + 1}.`).join("\n"));
  await readWhole(page);
  await letterBox(page).focus();
  await letterBox(page).evaluate((box: HTMLTextAreaElement) => {
    box.setSelectionRange(0, 0);
    box.scrollIntoView({ block: "start" });
  });
  for (let i = 0; i < 2; i += 1) await page.keyboard.press("Control+Enter");
  await expect(page.locator("[data-pile-live]")).toContainText("Read it to the end, then press Ctrl and Enter again.");
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
  await letterBox(page).evaluate((box) => box.scrollIntoView({ block: "end" }));
  await page.keyboard.press("Control+Enter");
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeVisible();
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(1);
});

for (const [what, shape] of [
  ["a letter of more than 60 lines", { height: 2200, lines: 90, css: "" }],
  ["a box that the clerk made small", { height: 1000, lines: 20, css: "height: 90px; min-height: 0; field-sizing: fixed" }],
] as const) {
  test(`Ctrl+Enter counts only when the text is at its end inside the box: ${what}`, async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: shape.height });
    await boot(page);
    await openRequest(page, IDS.R3);
    await readWhole(page);
    await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeEnabled();
    await letterBox(page).fill(Array.from({ length: shape.lines }, (_, n) => `Line ${n + 1}.`).join("\n"));
    // The whole box is in view, but its last lines are not.
    const showStart = () =>
      letterBox(page).evaluate((box: HTMLTextAreaElement, css) => {
        box.style.cssText = css;
        box.focus({ preventScroll: true });
        box.setSelectionRange(0, 0);
        box.scrollIntoView({ block: "end" });
        box.scrollTop = 0;
        const rect = box.getBoundingClientRect();
        return rect.bottom <= innerHeight + 1 && box.scrollHeight > box.clientHeight + 1;
      }, shape.css);
    const atEnd = () =>
      letterBox(page).evaluate((box) => box.scrollTop + box.clientHeight >= box.scrollHeight - 1);
    for (const [button, operation] of [
      ["Approve this answer", "save-request-answer"],
      ["Mark answered and close", "finish-records-request"],
    ]) {
      if (operation === "save-request-answer") await readWhole(page);
      await expect(answerBox(page).getByRole("button", { name: button })).toBeEnabled();
      expect(await showStart()).toBe(true);
      await page.keyboard.press("Control+Enter");
      await page.waitForTimeout(150);
      expect(await pileCalls(page, operation)).toHaveLength(0);
      await expect(page.locator("[data-pile-live]")).toContainText("then press Ctrl and Enter again.");
      expect(await atEnd()).toBe(true);
      await page.keyboard.press("Control+Enter");
      await expect.poll(async () => (await pileCalls(page, operation)).length).toBe(1);
    }
    await expect(answerBox(page)).toContainText("This request is answered and closed.");
  });
}

test("words about a text that is thrown away are not said again", async ({ page }) => {
  await boot(page, { answerPile: 3 });
  await openAnswerPile(page);
  const live = page.locator("[data-pile-live]");
  await page.getByRole("button", { name: "Start with the first" }).click();
  await readWhole(page);
  await expect(page.getByRole("button", { name: "Approve this answer" })).toBeEnabled();
  await letterBox(page).fill("Half a letter.");
  await setPile(page, 'pile.flags.delayNext["get-request-answer"] = [800];');
  await page.getByRole("button", { name: "Skip" }).click();
  await expect(live).toContainText("The letter for REQ-2027-1001 is not saved.");
  await page.locator("[data-pile-panel]").getByRole("button", { name: "Throw away the letter for REQ-2027-1001" }).click();
  await expect(live).toHaveText("The letter for REQ-2027-1002 is ready. Read it, then approve it.");

  // Words that were said when the panel closed do not come back with the next message.
  await letterBox(page).fill("Half a letter.");
  await page.keyboard.press("Escape");
  await expect(live).toContainText("The letter for REQ-2027-1002 is not saved.");
  await setPile(page, 'pile.flags.failOnce["get-request-answer"] = true;');
  await openRequest(page, IDS.R3);
  await expect(answerBox(page).getByRole("button", { name: "Try again" })).toBeVisible();
  await expect(live).not.toContainText("is not saved");
});

test("Change the letter stays open while the request is read again", async ({ page }) => {
  await boot(page);
  await approveOther(page, IDS.R3, APPROVED);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await box.getByRole("button", { name: "Change the letter" }).click();
  await expect(box).toContainText("The approved letter counts until you approve the new one.");
  await expect(box).not.toContainText("This text is not approved.");
  await page.getByRole("tab", { name: "Work on one request" }).evaluate((el) => (el as HTMLElement).click());
  await expect(page.getByRole("heading", { name: "Request Intake" })).toBeVisible();
  const reads = (await pileCalls(page, "get-request-answer")).length;
  await page.getByRole("tab", { name: "Request pile" }).click();
  await expect.poll(async () => (await pileCalls(page, "get-request-answer")).length).toBeGreaterThan(reads);
  await readWhole(page);
  await expect(box.getByRole("button", { name: "Approve this answer" })).toBeEnabled();
  await expect(letterBox(page)).toBeEditable();
  await letterBox(page).fill("Changed.");
  await expect(box).toContainText("The approved letter counts until you approve the new one.");
});

for (const [what, operation] of [["close", "finish-records-request"], ["pile text", "save-pile-answer"]]) {
  for (const bad of [false, true]) {
    test(`a late ${bad ? "bad" : "good"} answer of a ${what} after sign-out says nothing to the next person`, async ({ page }) => {
      await boot(page, { answerPile: 2 });
      const live = page.locator("[data-pile-live]");
      let press = page.getByRole("button", { name: "Mark answered and close" });
      if (what === "close") {
        await approveOther(page, IDS.R3, APPROVED);
        await openRequest(page, IDS.R3);
      } else {
        await openAnswerPile(page);
        press = page.getByRole("button", { name: "Use this text for this pile" });
      }
      await expect(press).toBeEnabled();
      await setPile(page, `pile.flags.delayNext["${operation}"] = [700]; pile.flags.conflictOnce["${operation}"] = ${bad};`);
      await press.click();
      await page.getByRole("button", { name: "Sign Out" }).evaluate((el) => (el as HTMLElement).click());
      await expect(page.locator("[data-pile-panel]")).toHaveCount(0);
      await openRecords(page);
      await expect(page.locator(`[data-pile-open-request="${IDS.R3}"]`)).toBeVisible();
      const said = await live.textContent();
      await page.waitForTimeout(1000);
      await expect(live).toHaveText(said || "");
      await expect(page.locator("[data-pile-view]")).not.toContainText(/could not confirm|was not saved|answered and closed|text for the pile/i);
    });
  }
}

// ---- received date and reasons ----

const GUESSED = "The received date is a guess, and nobody has checked it. Confirm or correct the received date first.";
const receivedBox = (page: Page) => page.locator("section[aria-labelledby='pile-received-heading']");

test("a guessed received date: each reason in full, then one press confirms it and the letter comes", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R2);
  const box = answerBox(page);
  await expect(box).toContainText(`Why: ${GUESSED}`);
  await expect(box.locator(".pile-answer-why-not")).toContainText(`Acknowledgement: ${GUESSED}`);
  await expect(box.locator('[data-answer-action="save"]')).toHaveCount(0);
  const received = receivedBox(page);
  await expect(received).toContainText("Received date guessed");
  await received.getByRole("button", { name: "The date is right" }).click();
  await expect(received).toContainText("Checked by Dana Lee");
  expect(await pileCalls(page, "set-pile-received-date")).toEqual([{ id: IDS.R2, received_on: null, version: 1 }]);
  await expect(letterBox(page)).toHaveValue(/We received your records request on/);
  await expect(page.locator("[data-pile-panel]")).toContainText("The received date is saved as checked by a person.");
  await expect(page.locator("[data-pile-panel]")).toContainText("Counted again from 2027-09-01.");
  await expect(received.getByRole("button", { name: "The date is right" })).toHaveCount(0);
  await expect(page.locator(`tr[data-pile-row="${IDS.R2}"]`)).not.toContainText("Received date guessed");
  // The button that had the focus is gone. The focus stays in this place.
  await expect(page.locator("#pile-received-heading")).toBeFocused();
});

test("a date that is confirmed while the answer still loads: the old reason does not stay", async ({ page }) => {
  await boot(page);
  await setPile(page, `
    const core = window.__TAURI__?.core ?? window.__TAURI_INTERNALS__;
    const before = core.invoke;
    let first = true;
    // The first answer is made before the date is checked, and comes after it.
    core.invoke = async (command, args) => {
      const answer = await before(command, args);
      if (first && args?.request?.operation === "get-request-answer") {
        first = false;
        await new Promise((go) => setTimeout(go, 900));
      }
      return answer;
    };`);
  await openRequest(page, IDS.R2);
  await receivedBox(page).getByRole("button", { name: "The date is right" }).click();
  await expect(receivedBox(page)).toContainText("Checked by Dana Lee");
  await expect(letterBox(page)).toHaveValue(/We received your records request on/);
  await expect(answerBox(page)).not.toContainText(GUESSED);
});

test("another received date: the due date of a person stays and the screen says so, typed text stays", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.answerTexts[3].body = "Dear {name}, no date here.";
    Object.assign(pile.db.items.find((item) => item.id === "${IDS.R2}"), { due_reviewed: true });`);
  await openRequest(page, IDS.R2);
  await expect(letterBox(page)).toHaveValue(/no date here/);
  await letterBox(page).fill("My own words.");
  const received = receivedBox(page);
  await received.getByRole("button", { name: "Use another date" }).click();
  await expect(page.locator("[data-pile-panel]")).toContainText("Choose a date first.");
  await received.getByLabel("Another date: received date", { exact: true }).fill("2027-08-30");
  await received.getByRole("button", { name: "Use another date" }).click();
  const panel = page.locator("[data-pile-panel]");
  await expect(panel).toContainText(
    "Saved your received date for this request. A person set or checked the due date, so it did not change. Check that it still fits the received date.",
  );
  await expect(page.locator("[data-pile-live]")).toContainText("it did not change");
  expect(await pileCalls(page, "set-pile-received-date")).toEqual([{ id: IDS.R2, received_on: "2027-08-30", version: 1 }]);
  await expect(panel.locator(".pile-meta")).toContainText("Aug 30, 2027");
  await expect.poll(async () => (await pileCalls(page, "get-request-answer")).length).toBeGreaterThan(1);
  // The date is a fact behind each letter. So the letter is new, and the text of the clerk stays below it.
  await expect(page.getByLabel("Your earlier text (not saved)")).toHaveValue("My own words.");
  await expect(letterBox(page)).toHaveValue(/no date here/);
  // The words about the letter come after the words about the date, and wipe nothing out.
  await expect(page.locator("[data-pile-live]")).toContainText(
    /so it did not change\..*Your earlier text is below it\. It is not saved\./,
  );
  // The date can still be corrected, with the new version.
  await received.getByLabel("Another date: received date", { exact: true }).fill("2027-08-29");
  await received.getByRole("button", { name: "Use another date" }).click();
  await expect.poll(async () => (await pileCalls(page, "set-pile-received-date")).length).toBe(2);
  expect((await pileCalls(page, "set-pile-received-date"))[1]).toMatchObject({ received_on: "2027-08-29", version: 2 });
});

test("a received date that someone else changed first, a closed request, and a date in the future", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R2);
  const panel = page.locator("[data-pile-panel]");
  const received = receivedBox(page);
  const input = received.getByLabel("Another date: received date", { exact: true });
  const use = received.getByRole("button", { name: "Use another date" });
  await input.fill("2027-08-30");
  await setPile(page, 'pile.flags.conflictOnce["set-pile-received-date"] = true;');
  await use.click();
  await expect(panel).toContainText("This request was changed by someone else. Your date is kept.");
  await panel.getByRole("button", { name: "Reload request" }).click();
  await expect(panel).toContainText("Request reloaded. Your typing is kept.");
  await expect(input).toHaveValue("2027-08-30");
  await input.fill("2027-12-30");
  await use.click();
  await expect(panel).toContainText("The received date cannot be in the future.");
  await expect(input).toHaveValue("2027-12-30");
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R2}").status = "closed";`);
  await input.fill("2027-08-30");
  await use.click();
  await expect(panel).toContainText("This request is already answered or closed.");
});

test("a new received date takes the approval back, and the letter needs a new reading", async ({ page }) => {
  await boot(page);
  await setPile(page, `Object.assign(pile.db.items.find((item) => item.id === "${IDS.R3}"), { received_guessed: true });
    pile.db.answerTexts[1].body = "Dear {name}, the town does not keep {records}.";`);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  await receivedBox(page).getByLabel("Another date: received date", { exact: true }).fill("2027-08-30");
  await receivedBox(page).getByRole("button", { name: "Use another date" }).click();
  await readWhole(page);
  await expect(box.getByRole("button", { name: "Approve this answer" })).toBeEnabled();
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);
});

test("reasons stand in full where the clerk needs them, also in the pile", async ({ page }) => {
  await boot(page, { answerPile: 4 });
  await setPile(page, `
    const find = (n) => pile.db.items.find((item) => item.id.endsWith("00000000000" + n) && item.id.startsWith("5555"));
    find(1).received_guessed = true;
    pile.db.answers[find(2).id] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [], partOnly: true };
    find(3).marks.push({ ...pile.db.items.find((item) => item.id === "${IDS.R2}").marks[0], id: "77777777-7777-4777-8777-777777777771" });
    pile.db.answers[find(4).id] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [{ title: "Plan", file_name: "plan.pdf", status: "release copy", sha256: "a" }], noCopy: true };`);
  await openAnswerPile(page);
  const list = page.locator(".pile-answer-members");
  await expect(list.getByRole("listitem").filter({ hasText: "REQ-2027-1001" })).toContainText(GUESSED);
  await openRequest(page, memberId(2));
  const box = answerBox(page);
  const why = box.locator(".pile-answer-why-not");
  await expect(why).toContainText("We do not keep this: Only part of this request is about records you do not keep. Answer the other part too.");
  await openRequest(page, memberId(4));
  await expect(why).toContainText("Released copies: Not every document has a release copy yet. Attach the missing copies first.");
  await openRequest(page, memberId(3));
  await expect(why).toContainText("We do not keep this: A file of this request has no text that Townlight can read. Open the file, read it, and press: I read the file.");
  // After the clerk read the file the letter comes by itself.
  await page.getByRole("button", { name: "I read the file" }).click();
  await expect(why).not.toContainText("has no text that Townlight can read");
  await box.getByLabel("Kind of answer").selectOption("not_kept");
  await expect(letterBox(page)).toHaveValue(/does not keep police body camera video/);
});

const surface = (page: Page, name: string) =>
  page.getByRole("tablist", { name: "Surface" }).getByRole("tab", { name, exact: true });
/** Is a text anywhere on the screen, also in a box? */
const onScreen = (page: Page, text: string) =>
  page.evaluate(
    (words) =>
      document.body.innerText.includes(words) ||
      Array.from(document.querySelectorAll("textarea, input")).some((el) => (el as HTMLInputElement).value.includes(words)),
    text,
  );

for (const way of ["Resident/Public", "Sign Out"]) {
  for (const what of ["typed text", "earlier text", "text of another request"]) {
    test(`${what} that is not saved: ${way} asks first, and after leaving it is gone`, async ({ page }) => {
      await boot(page);
      const asked: string[] = [];
      let answer = false;
      page.on("dialog", (dialog) => {
        asked.push(dialog.message());
        void (answer ? dialog.accept() : dialog.dismiss());
      });
      const go = () => (way === "Sign Out" ? page.getByRole("button", { name: way }) : surface(page, way)).evaluate((el) => (el as HTMLElement).click());
      await openRequest(page, IDS.R3);
      await expect(letterBox(page)).toHaveValue(/Casey Muster/);
      await letterBox(page).fill("Secret words.");
      const earlier = page.getByLabel("Your earlier text (not saved)");
      if (what === "earlier text") {
        await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").due_on = "2027-09-09";`);
        await setPile(page, `pile.flags.conflictOnce["save-request-answer"] = true;`);
        await readWhole(page);
        await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
        await answerBox(page).getByRole("button", { name: "Reload request" }).click();
        await expect(earlier).toHaveValue("Secret words.");
      }
      if (what === "text of another request") {
        await openRequest(page, IDS.R2);
        await expect(page.locator("[data-pile-view]")).toContainText("Not saved.");
      }

      // "Stay" keeps everything.
      await go();
      await expect.poll(() => asked.length).toBe(1);
      expect(asked[0]).toContain("REQ-2027-0003");
      await expect(surface(page, "Staff")).toHaveAttribute("aria-selected", "true");
      if (what === "typed text") await expect(letterBox(page)).toHaveValue("Secret words.");
      if (what === "earlier text") await expect(earlier).toHaveValue("Secret words.");
      if (what === "text of another request") await expect(page.locator("[data-pile-view]")).toContainText("Not saved.");

      // "Leave" takes it away for good.
      answer = true;
      await go();
      await expect.poll(() => asked.length).toBe(2);
      await expect(page.locator("[data-pile-panel]")).toHaveCount(0);
      expect(await onScreen(page, "Secret words.")).toBe(false);
      if (way !== "Sign Out") await surface(page, "Staff").click();
      await openRecords(page);
      await openRequest(page, IDS.R3);
      await expect(letterBox(page)).toHaveValue(/Casey Muster/);
      expect(await onScreen(page, "Secret words.")).toBe(false);
      await expect(page.locator("[data-pile-view]")).not.toContainText("Not saved.");
      expect(asked).toHaveLength(2);
    });
  }
}

test("another page of Staff keeps a letter that is not saved, and asks only on the way out", async ({ page }) => {
  await boot(page);
  const asked: string[] = [];
  page.on("dialog", (dialog) => {
    asked.push(dialog.message());
    void dialog.dismiss();
  });
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toBeEditable();
  await letterBox(page).fill("My own words.");
  // IT/Admin throws nothing away: no question, and the text and the settings are there after it.
  await page.locator('[data-pile-action="toggle-settings"]').evaluate((el) => (el as HTMLElement).click());
  const closed = page.getByLabel(/Closed days/).first();
  await closed.fill("2027-12-24 | Made-up day");
  await surface(page, "IT/Admin").evaluate((el) => (el as HTMLElement).click());
  await surface(page, "Staff").evaluate((el) => (el as HTMLElement).click());
  expect(asked).toHaveLength(0);
  await expect(letterBox(page)).toHaveValue("My own words.");
  await expect(closed).toHaveValue("2027-12-24 | Made-up day");
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /System Health/ }).evaluate((el) => (el as HTMLElement).click());
  await expect(page.locator("[data-pile-view]")).toHaveCount(0);
  expect(asked).toHaveLength(0);
  // On the other page the text is not on the screen, but it would be lost. So it asks there too.
  await surface(page, "Resident/Public").click();
  await expect.poll(() => asked.length).toBe(1);
  await expect(surface(page, "Staff")).toHaveAttribute("aria-selected", "true");
  await openRecords(page);
  await expect(letterBox(page)).toHaveValue("My own words.");
});

// ---- the approval names the request words that were on the screen ----

const NEW_WORDS = "Please send all police body camera video from 2025. Send the school records too.";
const setWords = (page: Page, words: string) =>
  setPile(page, `pile.db.details["${IDS.R3}"].full_text = ${JSON.stringify(words)};`);
const approveButton = (page: Page) => answerBox(page).getByRole("button", { name: "Approve this answer" });

test("a new letter waits for the words of the request: no tick and no approval before both are on the screen", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await expect(approveButton(page)).toBeEnabled();
  await setWords(page, NEW_WORDS);
  await setPile(page, 'pile.flags.delayNext["get-pile-request"] = [900];');
  await answerBox(page).getByLabel("Kind of answer").selectOption("acknowledgement");
  await expect.poll(async () => (await pileCalls(page, "get-request-answer")).length).toBe(2);
  await page.waitForTimeout(400);
  await expect(page.locator("#pile-fulltext")).not.toContainText("school records");
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeDisabled();
  await expect(page.locator("#pile-fulltext")).toContainText("school records");
  await answerBox(page).getByLabel("Kind of answer").selectOption("not_kept");
  await expect(wholeTick(page)).not.toBeChecked();
  await readWhole(page);
  await approveButton(page).click();
  await expect(answerBox(page)).toContainText("Approved. Copy the letter");
  const [saved] = await pileCalls(page, "save-request-answer");
  const shown = await page.evaluate(async (words) => {
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(words));
    return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
  }, NEW_WORDS);
  expect(saved.words_sha256).toBe(shown);
});

test("the words of the request changed behind the screen: nothing is approved, and a reload shows the new words", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await setWords(page, NEW_WORDS);
  await approveButton(page).click();
  await expect(answerBox(page).getByRole("alert")).toContainText("The words of the request changed. Reload the request and read it again.");
  await expect(page.locator("#pile-fulltext")).not.toContainText("school records");
  await answerBox(page).getByRole("button", { name: "Reload request" }).click();
  await expect(page.locator("#pile-fulltext")).toContainText("school records");
  await expect(wholeTick(page)).not.toBeChecked();
  await expect(approveButton(page)).toBeDisabled();
  await readWhole(page);
  await approveButton(page).click();
  await expect(answerBox(page)).toContainText("Approved. Copy the letter");
});

for (const op of ["get-pile-request", "get-request-answer"]) {
  test(`${op} fails after a change: the box says so, and tick and approval stay off until a reload`, async ({ page }) => {
    await boot(page);
    await openRequest(page, IDS.R3);
    await readWhole(page);
    await setPile(page, `pile.flags.failOnce["${op}"] = true;`);
    // Come back from the other tab: the request and the answer are read again.
    await page.getByRole("tab", { name: "Work on one request" }).evaluate((el) => (el as HTMLElement).click());
    await page.getByRole("tab", { name: "Request pile" }).evaluate((el) => (el as HTMLElement).click());
    await expect(answerBox(page).getByRole("alert")).toContainText("The service is offline for this test.");
    await expect(page.locator("#pile-fulltext")).toContainText("police body camera video");
    await page.waitForTimeout(150);
    await expect(wholeTick(page)).not.toBeChecked();
    await expect(wholeTick(page)).toBeDisabled();
    await expect(approveButton(page)).toBeDisabled();
    await letterBox(page).focus();
    await letterBox(page).evaluate((el) => el.scrollIntoView({ block: "end" }));
    await page.keyboard.press("Control+Enter");
    expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
    await answerBox(page).getByRole("button", { name: "Reload request" }).click();
    await expect(answerBox(page).getByRole("alert")).toHaveCount(0);
    await readWhole(page);
    await approveButton(page).click();
    await expect(answerBox(page)).toContainText("Approved. Copy the letter");
  });
}

test("new words that arrive after the approval take the tick of a changed letter away", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await setPile(page, 'pile.flags.delayNext["get-pile-request"] = [1500];');
  await approveButton(page).click();
  await expect(answerBox(page)).toContainText("Approved. Copy the letter");
  await setWords(page, NEW_WORDS);
  // The clerk opens the letter again while the details are still on their way.
  await answerBox(page).locator('[data-answer-action="change"]').click();
  await expect(wholeTick(page)).toBeEnabled();
  await wholeTick(page).check();
  await expect(page.locator("#pile-fulltext")).not.toContainText("school records");
  await expect(page.locator("#pile-fulltext")).toContainText("school records");
  await expect(wholeTick(page)).not.toBeChecked();
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeDisabled();
});

test("Reload request also reads the answer: a request that is closed now offers no approval", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await setPile(page, `pile.flags.conflictOnce["set-pile-due-date"] = true;
    pile.db.approveOther("${IDS.R3}", "Letter of another clerk.");
    pile.db.answers["${IDS.R3}"].done = ["export", "package", "fulfil", "close"];
    pile.db.items.find((item) => item.id === "${IDS.R3}").status = "closed";`);
  const panel = page.locator("[data-pile-panel]");
  await panel.getByLabel("Another date", { exact: true }).fill("2027-09-10");
  await panel.getByRole("button", { name: "Use another date", exact: true }).click();
  await panel.locator("[data-pile-panel-notice]").getByRole("button", { name: "Reload request" }).click();
  await expect(panel).toContainText("Request reloaded.");
  await expect(answerBox(page)).toContainText("This request is answered and closed.");
  await expect(approveButton(page)).toHaveCount(0);
  await expect(wholeTick(page)).toHaveCount(0);
});

test("a request that was answered in another place offers no approval", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").status = "fulfilled";`);
  await openRequest(page, IDS.R3);
  await expect(answerBox(page)).toContainText("This request is already answered or closed. No letter can be approved.");
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toHaveCount(0);
  await expect(wholeTick(page)).toHaveCount(0);
  await expect(answerBox(page)).not.toContainText("then mark the request answered");
});

test("a letter that was opened again, and the request is answered now: a reload leads back to the closing", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await approveButton(page).click();
  await expect(answerBox(page)).toContainText("Approved. Copy the letter");
  await answerBox(page).locator('[data-answer-action="change"]').click();
  await letterBox(page).fill("My other words.");
  await setPile(page, `pile.db.answers["${IDS.R3}"].done = ["export", "package", "fulfil"];
    pile.db.items.find((item) => item.id === "${IDS.R3}").status = "fulfilled";`);
  await page.getByRole("tab", { name: "Work on one request" }).evaluate((el) => (el as HTMLElement).click());
  await page.getByRole("tab", { name: "Request pile" }).evaluate((el) => (el as HTMLElement).click());
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toHaveCount(0);
  await expect(page.getByLabel("Your earlier text (not saved)")).toHaveValue("My other words.");
  await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
  await expect(answerBox(page)).toContainText("This request is answered and closed.");
});

test("a change of a mark takes the tick away at once", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").marks.push(
    { id: "77777777-7777-4777-8777-777777777775", kind: "too_vague", reason: "No dates.", evidence: {}, state: "pending" });`);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await expect(wholeTick(page)).toBeChecked();
  await setPile(page, 'pile.flags.delayNext["list-pile-requests"] = [900];');
  await page.locator('[data-pile-mark="77777777-7777-4777-8777-777777777775"]').getByRole("button", { name: "No, it is fine" }).click();
  await expect(page.locator("[data-pile-live]")).toContainText("Mark dismissed.");
  await expect(wholeTick(page)).not.toBeChecked({ timeout: 400 });
  await expect(approveButton(page)).toBeDisabled();
});

test("after the text of a pile is saved, its requests are read again", async ({ page }) => {
  await boot(page, { answerPile: 3 });
  await openAnswerPile(page);
  const pile = page.locator("[data-pile-wording]");
  await expect(pile).toContainText("0 of 3 answered.");
  await approveOther(page, memberId(1), "Letter of another clerk.");
  await pile.getByRole("button", { name: "Use this text for this pile" }).click();
  await expect(pile).toContainText("The text is saved for this pile. No request is approved.");
  await expect(pile.getByRole("listitem").filter({ hasText: "REQ-2027-1001" })).toContainText("Approved, not closed");
  // The text is saved, but the list cannot be read.
  await setPile(page, 'pile.flags.failOnce["list-pile-answers"] = true;');
  await pile.getByLabel("Text with fields").fill("Another text for {name}.");
  await pile.getByRole("button", { name: "Use this text for this pile" }).click();
  await expect(pile).toContainText("The text is saved for this pile. No request is approved. The service is offline for this test.");
});

for (const [code, text] of [
  ["not-finished", "Townlight did a step, but the request does not show it. Reload the request and look at it before you go on."],
  ["export-incomplete", "The export file was not written. Could not finish writing the Records export. The disk is full. Correct this, then try again."],
]) {
  test(`${code}: the box shows the real reason and does not ask for another press`, async ({ page }) => {
    await boot(page);
    await openRequest(page, IDS.R3);
    await readWhole(page);
    await approveButton(page).click();
    await setPile(page, `Object.assign(pile.flags, { failStep: "fulfil", failCode: "${code}", failText: "${text}", failUnknown: ${code === "export-incomplete"} });`);
    await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
    await expect(answerBox(page).getByRole("alert")).toContainText(text);
    await expect(answerBox(page)).not.toContainText("Press the button again.");
  });
}

test("a pile that another clerk decided: neutral words", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.piles["${IDS.P1}"].state = "confirmed";
    for (const item of pile.db.items) for (const own of item.piles || []) if (own.id === "${IDS.P1}") own.state = "confirmed";`);
  await openRequest(page, IDS.R1);
  const panel = page.locator("[data-pile-panel]");
  await expect(panel.locator(`[data-pile-open-pile="${IDS.P1}"]`)).toContainText("kept together");
  await expect(panel.locator(`[data-pile-open-pile="${IDS.P1}"]`)).not.toContainText(/you kept/i);
  await panel.locator(`[data-pile-open-pile="${IDS.P1}"]`).click();
  await expect(panel).toContainText("These requests belong together. A person decided this.");
  await expect(panel).not.toContainText("You said");
});

for (const status of ["fulfilled", "closed"]) {
  test(`a request that is ${status} has no buttons for its dates`, async ({ page }) => {
    await boot(page);
    await openRequest(page, IDS.R3);
    const due = page.locator("section[aria-labelledby='pile-due-heading']");
    await expect(due.getByRole("button")).toHaveCount(2);
    await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").status = "${status}";`);
    await openRequest(page, IDS.R2);
    await openRequest(page, IDS.R3);
    await expect(due).toContainText("Due date");
    for (const box of [due, receivedBox(page)]) {
      await expect(box.getByRole("button")).toHaveCount(0);
      await expect(box.locator("input")).toHaveCount(0);
    }
  });
}

const BEFORE: string[] = REAL_ANSWERS.missingCopy.before_close;
const beforeBox = (page: Page) => answerBox(page).locator(".pile-answer-before");
const setBefore = (page: Page, id: string, list: string[]) =>
  setPile(page, `(pile.db.answers["${id}"] ||= { draft: "", approved: null, kind: null, letters: [], done: [], copies: [] }).beforeClose = ${JSON.stringify(list)};`);

test("what is missing before the close stands above the approval and above the close, and turns the close off", async ({ page }) => {
  await boot(page);
  await setBefore(page, IDS.R3, BEFORE);
  await setPile(page, `const base = pile.db.work.records_requests[0];
    pile.db.work.records_requests = [base, { ...base, id: "${IDS.R3}", request_id: "${IDS.R3}", requester: "Casey Muster", public_tracking_number: "REQ-2027-0003" }];`);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  const close = box.getByRole("button", { name: "Mark answered and close" });
  const above = (name: string) =>
    box.getByRole("button", { name }).evaluate(
      (el) => Boolean(el.compareDocumentPosition(document.getElementById("pile-answer-before")!) & Node.DOCUMENT_POSITION_PRECEDING),
    );
  await expect(beforeBox(page)).toContainText("Do this before you close the request:");
  await expect(beforeBox(page).getByRole("listitem")).toHaveText(BEFORE);
  // It does not stop the approval.
  await readWhole(page);
  expect(await above("Approve this answer")).toBe(true);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box).toContainText("Approved. Copy the letter");
  await expect(beforeBox(page).getByRole("listitem")).toHaveText(BEFORE);
  expect(await above("Mark answered and close")).toBe(true);
  // Wait until the letter is painted: the button must stay off after that.
  await page.waitForTimeout(150);
  await expect(close).toBeDisabled();
  // Also after the box is drawn again.
  await box.getByRole("button", { name: "Copy the letter" }).click();
  await expect(box).toContainText(/The letter is copied|could not copy the letter/);
  await expect(close).toBeDisabled();
  await expect(close).toHaveAccessibleDescription(/Do this before you close the request:.*Attach a redacted copy/);
  await letterBox(page).focus();
  await letterBox(page).evaluate((el) => el.scrollIntoView({ block: "end" }));
  await page.keyboard.press("Control+Enter");
  await expect(page.locator("[data-pile-live]")).toContainText("Do this before you close the request:");
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);

  // The button opens the other tab with this request. After the work the list is gone.
  await beforeBox(page).getByRole("button", { name: "Work on one request" }).click();
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".workflow-record").filter({ hasText: "Casey Muster" })).toContainText("Selected for actions");
  await setBefore(page, IDS.R3, []);
  await page.getByRole("tab", { name: "Request pile" }).click();
  await expect(close).toBeEnabled();
  await expect(beforeBox(page)).toHaveCount(0);
  await close.click();
  await expect(box).toContainText("This request is answered and closed.");
});

test("an error that a second press cannot help: the sentence of the service, the new list, and no press again", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  // A refusal with an empty list.
  await setPile(page, 'pile.flags.failStep = "fulfil"; pile.flags.failCode = "invalid-input";');
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box.getByRole("alert")).toContainText("Records could not do this step.");
  await expect(box).toContainText("The response is exported. The request is not closed yet.");
  await expect(box).not.toContainText("Press the button again.");
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  await setBefore(page, IDS.R3, BEFORE);
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box.getByRole("alert")).toContainText(BEFORE[0]);
  await expect(box).not.toContainText("Press the button again.");
  await expect(beforeBox(page).getByRole("listitem")).toHaveText(BEFORE);
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toBeDisabled();
});

test("marks of another clerk: neutral words, and Reload request reads the marks too", async ({ page }) => {
  await boot(page);
  await setPile(page, `const find = (id) => pile.db.items.find((item) => item.id === id);
    find("${IDS.R1}").marks[0].state = "confirmed";`);
  await openRequest(page, IDS.R1);
  const card = page.locator(`[data-pile-mark="${IDS.M1}"]`);
  await expect(card).toContainText("Confirmed");
  await expect(card).not.toContainText("You ");

  await openRequest(page, IDS.R3);
  const mark = page.locator('[data-pile-mark="77777777-7777-4777-8777-777777777774"]');
  await readWhole(page);
  await setPile(page, `pile.flags.conflictOnce["save-request-answer"] = true;
    pile.db.items.find((item) => item.id === "${IDS.R3}").marks.push(
      { id: "77777777-7777-4777-8777-777777777774", kind: "too_vague", reason: "No dates.", evidence: {}, state: "confirmed" });`);
  await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
  await expect(answerBox(page).getByRole("alert")).toBeVisible();
  await expect(mark).toHaveCount(0);
  await answerBox(page).getByRole("button", { name: "Reload request" }).click();
  await expect(mark).toContainText("Confirmed");
  await expect(mark).not.toContainText("You ");
});

test("a request with a date that was not guessed: the date can be corrected while it is open", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").received_at = "2042-08-31T14:30:00";`);
  await openRequest(page, IDS.R3);
  const received = receivedBox(page);
  await expect(received).toContainText("Aug 31, 2042");
  await expect(received).not.toContainText("guessed");
  await expect(received.getByRole("button", { name: "The date is right" })).toHaveCount(0);
  await received.getByLabel("Another date: received date", { exact: true }).fill("2027-08-30");
  await received.getByRole("button", { name: "Use another date" }).click();
  await expect(received).toContainText("Checked by Dana Lee");
  await expect(received).toContainText("Aug 30, 2027");
  expect(await pileCalls(page, "set-pile-received-date")).toMatchObject([{ id: IDS.R3, received_on: "2027-08-30" }]);

  // A closed request has no control for the date, and asks for nothing more.
  await readWhole(page);
  await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
  await expect(answerBox(page)).toContainText("Send the letter yourself, then mark the request answered.");
  await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
  await expect(answerBox(page)).toContainText("This request is answered and closed.");
  await expect(answerBox(page)).not.toContainText("then mark the request answered");
  await expect(received).toContainText("Checked by Dana Lee");
  await expect(received.getByRole("button")).toHaveCount(0);
});

test("a file that a person must read: one button, also after an old Yes, and only it opens the letter", async ({ page }) => {
  await boot(page);
  for (const state of ["pending", "confirmed"]) {
    await setPile(page, `
      const find = (id) => pile.db.items.find((item) => item.id === id);
      find("${IDS.R3}").marks = find("${IDS.R3}").marks.filter((mark) => mark.kind !== "needs_reading");
      find("${IDS.R3}").marks.push({ ...find("${IDS.R2}").marks[0], id: "77777777-7777-4777-8777-777777777772", state: "${state}" });`);
    await openRequest(page, IDS.R3);
    const card = page.locator('[data-pile-mark="77777777-7777-4777-8777-777777777772"]');
    const box = answerBox(page);
    const why = box.locator(".pile-answer-why-not");
    await expect(why).toContainText(
      "We do not keep this: A file of this request has no text that Townlight can read. Open the file, read it, and press: I read the file.",
    );
    await expect(card.getByRole("button")).toHaveText(["I read the file"]);
    await card.getByRole("button", { name: "I read the file" }).click();
    // The decided mark stays on the screen with its name.
    await expect(card).toContainText("A person must read this");
    await expect(card).toContainText("You read the file.");
    await expect(card.getByRole("button")).toHaveCount(0);
    await expect(page.locator("[data-pile-live]")).toContainText("You read the file.");
    await expect(why).not.toContainText("has no text that Townlight can read");
    await expect(letterBox(page)).toHaveValue(/does not keep police body camera video/);
    await expect(page.locator(`tr[data-pile-row="${IDS.R3}"]`)).not.toContainText("A person must read this");
    await page.keyboard.press("Escape");
  }
  const id = "77777777-7777-4777-8777-777777777772";
  expect(await pileCalls(page, "decide-pile-mark")).toEqual([{ id, decision: "dismiss" }, { id, decision: "dismiss" }]);
  // The other marks keep their two buttons.
  await openRequest(page, IDS.R1);
  await expect(page.locator(`[data-pile-mark="${IDS.M1}"]`).getByRole("button")).toHaveText(["Yes", "No, it is fine"]);
});

test("we do not keep this: approve only after the tick, and each change takes the tick away", async ({ page }) => {
  await boot(page);
  await setPile(page, `
    const item = pile.db.items.find((entry) => entry.id === "${IDS.R3}");
    item.marks.push({ id: "77777777-7777-4777-8777-777777777773", kind: "too_vague", reason: "No dates.", evidence: {}, state: "pending" });`);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  const tick = wholeTick(page);
  const approve = box.locator('[data-answer-action="save"]');
  const WHY = "The approve button works after you read the whole request and tick this box.";
  const off = async () => {
    await expect(tick).toBeEnabled();
    await expect(tick).not.toBeChecked();
    await expect(approve).toBeDisabled();
    await expect(approve).toHaveAccessibleDescription(new RegExp(WHY));
    await expect(tick).toHaveAccessibleDescription(WHY);
  };
  await expect(letterBox(page)).toHaveValue(/does not keep/);
  await off();
  await expect(box).not.toContainText("Check this first.");
  // The keys do nothing without the tick, and say why.
  await letterBox(page).focus();
  for (let i = 0; i < 3; i += 1) await page.keyboard.press("Control+Enter");
  await expect(page.locator("[data-pile-live]")).toContainText("Read the whole request. Then tick: It asks for nothing else.");
  await expect(tick).toBeFocused();
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);

  // The keyboard sets the tick, and the focus stays on it.
  await page.keyboard.press("Space");
  await expect(tick).toBeChecked();
  await expect(tick).toBeFocused();
  await expect(approve).toBeEnabled();
  await expect(box).not.toContainText(WHY);

  // The text changes.
  await letterBox(page).focus();
  await page.keyboard.press("Control+End");
  await page.keyboard.type("!");
  await off();
  await expect(letterBox(page)).toBeFocused();
  await expect(page.locator("[data-pile-live]")).toContainText("The tick is cleared, because the letter changed.");
  // The kind changes.
  await tick.check();
  await box.getByLabel("Kind of answer").selectOption("acknowledgement");
  await expect(letterBox(page)).toHaveValue(/We received your records request/);
  await expect(tick).toHaveCount(0);
  await expect(approve).toBeEnabled();
  await box.getByLabel("Kind of answer").selectOption("not_kept");
  await expect(letterBox(page)).toHaveValue(/does not keep/);
  await off();
  // The marks change.
  await tick.check();
  await page.locator('[data-pile-mark="77777777-7777-4777-8777-777777777773"]').getByRole("button", { name: "No, it is fine" }).click();
  await off();
  // Another request, and back.
  await tick.check();
  await openRequest(page, IDS.R1);
  await openRequest(page, IDS.R3);
  await off();

  await tick.check();
  await approve.click();
  await expect(box).toContainText("Approved");
  await expect(tick).toHaveCount(0);
  expect(await pileCalls(page, "save-request-answer")).toMatchObject([{ kind: "not_kept", asks_nothing_else: true }]);
  // A new approval needs a new tick.
  await box.getByRole("button", { name: "Change the letter" }).click();
  await off();
});

test("a letter that still has the old received date is refused, and the box says it", async ({ page }) => {
  await boot(page);
  await dateChecked(page);
  await setPile(page, `pile.db.items.find((entry) => entry.id === "${IDS.R3}").received_guessed = true;`);
  await openRequest(page, IDS.R3);
  await receivedBox(page).getByLabel("Another date: received date", { exact: true }).fill("2027-08-30");
  await receivedBox(page).getByRole("button", { name: "Use another date" }).click();
  await expect(receivedBox(page)).toContainText("Checked by Dana Lee");
  const box = answerBox(page);
  await expect(wholeTick(page)).toBeEnabled();
  await letterBox(page).fill("Your request came on August 31, 2027. We do not keep it.");
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  const words = "The letter still has the old received date, August 31, 2027. The received date is now August 30, 2027. Correct the letter.";
  await expect(box.getByRole("alert")).toContainText(words);
  await expect(page.locator("[data-pile-live]")).toContainText(words);
  await expect(letterBox(page)).toHaveValue("Your request came on August 31, 2027. We do not keep it.");
  // The clerk corrects the letter, reads again and approves.
  await letterBox(page).fill("Your request came on August 30, 2027. We do not keep it.");
  await expect(wholeTick(page)).not.toBeChecked();
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box).toContainText("Approved. Copy the letter");
});

test("the words that may ask for more stand above the tick, as plain text", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.answers["${IDS.R3}"] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [],
    moreWords: ["email", "photos", "<img src=x onerror=window.hacked=1>"] };`);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  // Townlight does not pick this kind. The clerk can.
  await expect(box.getByLabel("Kind of answer")).toHaveValue("acknowledgement");
  await expect(box).not.toContainText("Check this first.");
  await box.getByLabel("Kind of answer").selectOption("not_kept");
  const words = "Check this first. The request also has these words: email, photos, <img src=x onerror=window.hacked=1>.";
  await expect(box).toContainText(words);
  await expect(box.locator("img")).toHaveCount(0);
  await expect(wholeTick(page)).not.toBeChecked();
  await expect(wholeTick(page)).toHaveAccessibleDescription(new RegExp("^Check this first\\. The request also has these words: email, photos"));
  const above = await box.getByText("Check this first.").evaluate((el, id) =>
    Boolean(el.compareDocumentPosition(document.getElementById(id)!) & Node.DOCUMENT_POSITION_FOLLOWING), "pile-answer-whole");
  expect(above).toBe(true);
  await wholeTick(page).check();
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box).toContainText("Approved");
});

test("why stands right above the close button: a new message warns, new words need a new approval", async ({ page }) => {
  await boot(page);
  await approveOther(page, IDS.R3, APPROVED);
  const message = "The requester sent a message after the letter was approved. Read it before you close the request.";
  await setPile(page, `pile.db.answerExtra = { "${IDS.R3}": { why: "Robin Clerk confirmed that the town does not keep it. ${message}" } };`);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  const close = box.getByRole("button", { name: "Mark answered and close" });
  await expect(close).toBeEnabled();
  await expect(box.getByText(message)).toHaveCount(1);
  expect(await close.evaluate((el) => el.closest(".pile-answer-actions")!.previousElementSibling!.textContent)).toContain(message);
  await expect(close).toHaveAccessibleDescription(new RegExp(message));

  const words = "The words of the request changed after the letter was approved. Read and approve the letter again.";
  await setPile(page, `pile.db.answerExtra["${IDS.R3}"] = { next_step: "approve", why: "Robin Clerk confirmed it. ${words}" };`);
  await openRequest(page, IDS.R1);
  await openRequest(page, IDS.R3);
  await expect(box).toContainText(words);
  await expect(close).toHaveCount(0);
  await expect(wholeTick(page)).not.toBeChecked();
  await expect(box.getByRole("button", { name: "Approve this answer" })).toBeDisabled();

  // The message alone blocks nothing.
  await setPile(page, `pile.db.answerExtra = {};`);
  await openRequest(page, IDS.R1);
  await openRequest(page, IDS.R3);
  await close.click();
  await expect(box).toContainText("This request is answered and closed.");
});

test("a pile member that may ask for more: the reason in the list, another kind offered, the clerk can choose it", async ({ page }) => {
  await boot(page, { answerPile: 3 });
  await setPile(page, `pile.db.pileAnswers["${PILE}"] = { kind: "not_kept", body: "Pile text for {name}. No {records}.", version: 1 };
    pile.db.answers["${memberId(2)}"] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [], moreWords: ["payroll records"] };`);
  await openAnswerPile(page);
  const member = page.locator(".pile-answer-members").getByRole("listitem").filter({ hasText: "REQ-2027-1002" });
  await expect(member).toContainText("Needs a look");
  await expect(member).toContainText("The request may ask for more than the records on your list. Read the whole request, then choose the letter.");
  await member.getByRole("button", { name: /REQ-2027-1002/ }).click();
  const box = answerBox(page);
  await expect(box).toContainText("The request may ask for more than the records on your list. Read the whole request, then choose the letter.");
  await expect(box.getByLabel("Kind of answer")).toHaveValue("acknowledgement");
  await box.getByLabel("Kind of answer").selectOption("not_kept");
  // A member that needs a look opens by itself, so the letter comes from the standard text.
  await expect(letterBox(page)).toHaveValue(/does not keep police body camera video/);
  expect((await pileCalls(page, "get-request-answer")).at(-1)).toMatchObject({ id: memberId(2), kind: "not_kept", pile_id: null });
  await expect(box).toContainText("The request also has these words: payroll records.");
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await expect(box).toContainText("Approved. Copy the letter");
});

test("a copy that changes during the close: read again, then every step again", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.db.answers["${IDS.R3}"] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [{ title: "Plan", file_name: "plan.pdf", status: "release copy", sha256: "a" }] };
    pile.flags.copyAfterStep = "package";`);
  await openRequest(page, IDS.R3);
  const box = answerBox(page);
  await expect(letterBox(page)).toHaveValue(/We release these copies/);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box.getByRole("alert")).toContainText("This answer is not approved now. Read and approve the letter again.");
  await expect(box.getByRole("alert")).not.toContainText("Press the button again.");
  await expect(box.getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);
  await readWhole(page);
  await box.getByRole("button", { name: "Approve this answer" }).click();
  await box.getByRole("button", { name: "Mark answered and close" }).click();
  await expect(box).toContainText("This request is answered and closed.");
  expect(await page.evaluate(() => (window as any).__pile.db.steps)).toEqual(
    ["export", "package", "export", "package", "fulfil", "close"].map((step) => `REQ-2027-0003:${step}`),
  );
});

test("answer screens: names, zoom to 200 percent, no side scroll, and pictures", async ({ browser, baseURL }) => {
  test.setTimeout(180_000);
  // 200 percent of a 1400 by 1000 window is a page of 700 by 500.
  for (const [name, viewport, scale] of [
    ["100", { width: 1400, height: 1000 }, 1],
    ["200", { width: 700, height: 500 }, 2],
  ] as const) {
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await installMock(page, { answerPile: 3 });
    await page.goto(baseURL || "http://127.0.0.1:5174");
    await openRecords(page);
    const check = async (shot: string, region: string) => {
      await page.locator(region).evaluate((el) => el.scrollIntoView({ block: "start" }));
      const wide = await page.evaluate(() =>
        [document.documentElement, ...document.querySelectorAll("[data-pile-panel], [data-pile-texts]")].filter(
          (el) => el.scrollWidth > el.clientWidth + 1,
        ).length,
      );
      expect(wide, `${shot} ${name}: something is wider than its place`).toBe(0);
      const nameless = await page.locator(`${region} :is(button, select, textarea, summary)`).evaluateAll((controls) =>
        controls.filter((el: any) => !(el.getAttribute("aria-label") || el.labels?.[0]?.textContent || el.textContent).trim()).length,
      );
      expect(nameless, `${shot} ${name}: a control has no name`).toBe(0);
      if (process.env.PILE_SHOTS) {
        mkdirSync(SHOTS, { recursive: true });
        await page.screenshot({ path: `${SHOTS}/answer-${shot}-${name}.png` });
      }
    };
    await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R2}").due_reviewed = true;`);
    await openRequest(page, IDS.R2);
    await expect(answerBox(page)).toContainText(`Why: ${GUESSED}`);
    await check("13-received-guessed", "section[aria-labelledby='pile-received-heading']");
    await check("14-reasons", "[data-pile-answer]");
    await receivedBox(page).getByLabel("Another date: received date", { exact: true }).fill("2027-08-30");
    await receivedBox(page).getByRole("button", { name: "Use another date" }).click();
    await expect(receivedBox(page)).toContainText("Checked by Dana Lee");
    await expect(answerBox(page).getByRole("button", { name: "Save this acknowledgement" })).toBeEnabled();
    await check("15-received-checked", "[data-pile-panel-notice]");
    await letterBox(page).fill("Dear Blake, my own words.");
    await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R2}").requester = "Blake Newname";`);
    await answerBox(page).getByRole("button", { name: "Save this acknowledgement" }).click();
    await expect(answerBox(page).getByRole("alert")).toBeVisible();
    await check("8-changed", "[data-pile-answer] [role='alert']");
    await answerBox(page).getByRole("button", { name: "Reload request" }).click();
    await expect(page.getByLabel("Your earlier text (not saved)")).toBeVisible();
    await check("9-earlier-text", "[data-pile-answer] .pile-answer-kept");
    await answerBox(page).getByRole("button", { name: "Remove my earlier text" }).click();
    await setBefore(page, IDS.R3, BEFORE);
    await openRequest(page, IDS.R3);
    await expect(beforeBox(page)).toBeVisible();
    await check("27-before-approve", ".pile-answer-before");
    await approveOther(page, IDS.R3, APPROVED);
    await openRequest(page, IDS.R1);
    await openRequest(page, IDS.R3);
    await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeDisabled();
    await check("28-before-close", ".pile-answer-before");
    await setPile(page, `delete pile.db.answers["${IDS.R3}"]; pile.db.items.find((item) => item.id === "${IDS.R3}").status = "received";`);
    await approveOther(page, IDS.R1, APPROVED);
    await setPile(page, `pile.db.answerExtra = { "${IDS.R1}": { why: "Robin Clerk confirmed that the town does not keep police body camera video. The requester sent a message after the letter was approved. Read it before you close the request." } };`);
    await openRequest(page, IDS.R1);
    await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
    await check("25-new-message", "#pile-answer-text");
    await check("26-new-message-close", "#pile-answer-why");
    await openRequest(page, IDS.R3);
    await expect(wholeTick(page)).toBeEnabled();
    await check("22-no-tick", "[data-pile-answer] label[for='pile-answer-text']");
    await setPile(page, `pile.db.answers["${IDS.R3}"] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [], moreWords: ["email", "photos"] };`);
    await openRequest(page, IDS.R1);
    await openRequest(page, IDS.R3);
    await answerBox(page).getByLabel("Kind of answer").selectOption("not_kept");
    await expect(answerBox(page)).toContainText("Check this first.");
    await expect(wholeTick(page)).toBeEnabled();
    await check("23-warning", "[data-pile-answer] label[for='pile-answer-text']");
    await check("24-warning-close", "#pile-answer-more");
    await setPile(page, `delete pile.db.answers["${IDS.R3}"];`);
    await openRequest(page, IDS.R1);
    await openRequest(page, IDS.R3);
    await readWhole(page);
    await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeEnabled();
    await check("1-letter", "[data-pile-answer]");
    await setPile(page, `
      const member = (id) => pile.db.items.find((item) => item.id === id);
      const blank = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [] };
      pile.db.answers["${memberId(1)}"] = { ...blank, partOnly: true };
      pile.db.answers["${memberId(2)}"] = { ...blank, copies: [{ title: "Plan", file_name: "plan.pdf", status: "release copy", sha256: "a" }], noCopy: true };
      member("${memberId(3)}").marks.push({ ...member("${IDS.R2}").marks[0], id: "77777777-7777-4777-8777-777777777771" });`);
    for (const [n, shot, words] of [
      [1, "17-only-part", "Only part of this request"],
      [3, "18-file-not-read", "has no text that Townlight can read"],
      [2, "19-no-release-copy", "Not every document has a release copy yet."],
    ] as const) {
      await openRequest(page, memberId(n));
      await expect(answerBox(page).locator(".pile-answer-why-not")).toContainText(words);
      await check(shot, "[data-pile-answer]");
      if (n !== 3) continue;
      const card = '[data-pile-mark="77777777-7777-4777-8777-777777777771"]';
      await check("20-read-the-file", card);
      await page.locator(card).getByRole("button", { name: "I read the file" }).click();
      await expect(page.locator(card)).toContainText("You read the file.");
      await check("21-file-was-read", card);
    }
    await setPile(page, `for (const n of [1, 2]) delete pile.db.answers[["${memberId(1)}", "${memberId(2)}"][n - 1]];
      pile.db.items.find((item) => item.id === "${memberId(3)}").marks.pop();`);
    await openRequest(page, IDS.R3);
    await letterBox(page).fill("Words that nobody saved yet.");
    await openAnswerPile(page);
    await expect(page.getByRole("button", { name: "Start with the first" })).toBeEnabled();
    await check("2-pile", "[data-pile-wording]");
    await setPile(page, `pile.db.items.find((item) => item.id === "${memberId(3)}").received_guessed = true;`);
    await openRequest(page, IDS.R1);
    await openAnswerPile(page);
    await expect(page.locator(".pile-answer-members")).toContainText(GUESSED);
    await check("16-pile-reasons", ".pile-answer-members");
    await setPile(page, `pile.db.items.find((item) => item.id === "${memberId(3)}").received_guessed = false;`);
    await page.getByRole("button", { name: "Start with the first" }).click();
    await readWhole(page);
    await expect(page.getByRole("button", { name: "Approve this answer" })).toBeEnabled();
    await check("3-run", "[data-pile-unsaved='panel']");
    await readWhole(page);
    await page.getByRole("button", { name: "Approve this answer" }).click();
    await expect(page.getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
    await setPile(page, 'pile.flags.failStep = "close";');
    await page.getByRole("button", { name: "Mark answered and close" }).click();
    await expect(answerBox(page).getByRole("alert")).toBeVisible();
    await check("4-not-closed", "[data-pile-answer]");
    await page.getByRole("button", { name: "Mark answered and close" }).scrollIntoViewIfNeeded();
    if (process.env.PILE_SHOTS) await page.screenshot({ path: `${SHOTS}/answer-5-buttons-${name}.png` });
    await page.keyboard.press("Escape");
    await check("6-not-saved", "[data-pile-unsaved='list']");
    await page.locator("[data-pile-view]").getByRole("button", { name: "Settings", exact: true }).click();
    await expect(page.locator("[data-pile-texts]").getByRole("textbox")).toHaveCount(4);
    await check("7-texts", "[data-pile-texts]");
    await setPile(page, `
      const find = (id) => pile.db.items.find((item) => item.id === id);
      find("${memberId(2)}").marks.push({ ...find("${IDS.R1}").marks[0], state: "confirmed" });
      pile.db.details["${memberId(3)}"].full_text = Array.from({ length: 40 }, (_, n) => "Line " + (n + 1) + " of a long request.").join("\\n");`);
    await approveOther(page, memberId(2), APPROVED);
    await openRequest(page, memberId(2));
    await answerBox(page).getByRole("button", { name: "Change the letter" }).click();
    await answerBox(page).getByLabel("Kind of answer").selectOption("question");
    await expect(answerBox(page)).toContainText("This text is not approved.");
    await expect(answerBox(page).getByRole("button", { name: "Save this question" })).toBeEnabled();
    await check("10-not-approved", "[data-pile-answer]");
    await openRequest(page, memberId(3));
    await readWhole(page);
    await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
    await approveOther(page, memberId(3), "Letter B of another clerk.");
    await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
    await expect(answerBox(page).getByRole("button", { name: "I read the new letter" })).toBeEnabled();
    await check("11-new-letter", "[data-pile-answer]");
    await expect(page.getByRole("button", { name: "Show all of the request" })).toBeVisible();
    await check("12-long-request", "section:has(> #pile-text-heading)");
    await context.close();
  }
});

// ---- released copies --------------------------------------------------------

const reuseBox = (page: Page) => page.locator("[data-pile-reuse]");
const HASH = "ab".repeat(32);
const COPY = "88888888-8888-4888-8888-888888888801";
const COPY2 = "88888888-8888-4888-8888-888888888802";
const offerOf = (change: any = {}) => ({
  copy_id: COPY, title: "Trail plan 2026", file_name: "trail-plan.pdf", size_bytes: 1536, sha256: HASH, status: "release-ready copy",
  number: "REQ-2027-0900", released_on: "2027-08-02", released_by: "Robin Clerk", why: "Same records: trail schedules. Same period: 2026.",
  decisions: [{ decision: "release", basis: "Open record", person: "Robin Clerk", on: "2027-08-02" }],
  decisions_note: "", new_basis: "Same copy as released before", version: 1, attached: false,
  needs_title: false, title_note: "", new_file_name: change.file_name ?? "trail-plan.pdf", ...change,
});
const redactedOffer = (change: any = {}) =>
  offerOf({
    copy_id: COPY2, title: "Trail contract", file_name: "contract.pdf", status: "redacted copy", new_basis: "",
    decisions: [{ decision: "redact", basis: "Bank account blacked out in 2027.", person: "Robin Clerk", on: "2027-08-02" }], ...change,
  });
const copyOf = (change: any = {}) => ({
  copy_id: COPY, title: "Trail plan 2026", file_name: "trail-plan.pdf", size_bytes: 1536, sha256: HASH, status: "release-ready copy",
  audience: null, reason: "", decided_by: "", decided_on: null, version: 0, warning: "", needs_check: false, can_offer: true,
  why_not: null, waiting: "", reused: false, stopped: false, first_number: "", given_to_answers: 0, ...change,
});
const WARNING = "This request may be about the person who asked.";
const TICK = "I checked: this copy is not about the requester or another private person.";
const setOffers = (page: Page, id: string, items: any[], more: any = {}) =>
  setPile(page, `pile.db.offers["${id}"] = ${JSON.stringify({ looked_at: 2, limit_reached: false, why_none: null, items, ...more })};`);
const setCopies = (page: Page, id: string, copies: any[]) => setPile(page, `pile.db.copies["${id}"] = ${JSON.stringify(copies)};`);
/** The request is answered and closed. It has one released copy for each entry. */
const setAnswered = async (page: Page, id: string, copies: any[]) => {
  await setCopies(page, id, copies);
  await setPile(page, `
    pile.db.answers["${id}"] = { draft: "Old letter.", approved: "a", kind: "copies", letters: [], done: ["export", "package", "fulfil", "close"],
      copies: ${JSON.stringify(copies.map(({ title, file_name, status, sha256 }) => ({ id: "x", title, file_name, status, sha256 })))} };
    pile.db.items.find((item) => item.id === "${id}").status = "closed";`);
};
const attachButton = (page: Page, title = "Trail plan 2026") => reuseBox(page).getByRole("button", { name: `Attach this copy: ${title}` });
const audience = (page: Page, label: string, title = "Trail plan 2026") =>
  reuseBox(page).getByRole("button", { name: `${label}: ${title}`, exact: true });
const ANYONE = "Anyone who asks may have this copy";

test("a copy that was released before: seen, attached with one press, then approved and closed in five presses", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf()]);
  let presses = 1;
  await openRequest(page, IDS.R1);
  const box = reuseBox(page);
  await expect(box.getByRole("heading", { name: "These copies were released before" })).toBeVisible();
  for (const words of [
    "trail-plan.pdf · 1.5 KB · Released as is", "Released on Mon, Aug 2, 2027 by Robin Clerk, request REQ-2027-0900.",
    "Same records: trail schedules. Same period: 2026.", HASH, "You decide for each copy.",
    "the law still allows it, it is not about a private person, and no newer version exists",
    "Your press attaches this one copy and saves this decision for this request, in your name: Release: “Same copy as released before”",
    "It approves nothing and closes nothing.", "The requester will read: “Trail plan 2026”, trail-plan.pdf",
  ]) await expect(box).toContainText(words);
  // The exact sentence stands above the button, and the button points to it.
  const button = attachButton(page);
  const record = box.locator('[id^="pile-reuse-record-"]');
  expect((await button.getAttribute("aria-describedby"))!.split(" ")).toContain(await record.getAttribute("id"));
  await expect(record).toContainText("Same copy as released before");
  expect((await record.boundingBox())!.y).toBeLessThan((await button.boundingBox())!.y);
  expect(await pileCalls(page, "attach-released-copy")).toHaveLength(0);

  const reads = (await pileCalls(page, "get-request-answer")).length;
  presses += 1;
  await button.click();
  await expect(box).toContainText("Attached This request has this copy.");
  await expect(button).toHaveCount(0);
  expect(await pileCalls(page, "attach-released-copy")).toEqual([{ id: IDS.R1, copy_id: COPY, sha256: HASH, version: 1, reason: "", title: "" }]);
  // Attaching approves and closes nothing. The answer is read again.
  await expect(letterBox(page)).toHaveValue(/We release these copies:\n\nTrail plan 2026, trail-plan\.pdf/);
  expect((await pileCalls(page, "get-request-answer")).length).toBeGreaterThan(reads);
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
  await expect(page.locator("#pile-answer-heading")).toBeFocused();
  await expect(page.locator("[data-pile-live]")).toContainText("“Trail plan 2026” is attached. Nothing is approved or sent.");

  for (const name of ["Approve this answer", "Copy the letter", "Mark answered and close"]) {
    presses += 1;
    await answerBox(page).getByRole("button", { name }).click();
  }
  await expect(answerBox(page)).toContainText("This request is answered and closed.");
  expect(presses).toBe(5);
  // The copy came from an earlier answer. So nobody is asked again.
  await expect(box.getByRole("heading", { name: "Released copies" })).toBeVisible();
  await expect(box).toContainText("Who may have it is answered there.");
  await expect(box).toContainText("First released for request REQ-2027-0900.");
  await expect(box).not.toContainText("May other people get this copy too?");
});

test("two offers: one press attaches one copy, and there is no button for all", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf(), offerOf({ copy_id: COPY2, title: "Trail map" })]);
  await openRequest(page, IDS.R1);
  await expect(reuseBox(page).getByRole("button", { name: /all/i })).toHaveCount(0);
  await setPile(page, `pile.flags.delayNext["attach-released-copy"] = [300];`);
  await attachButton(page).dblclick();
  await expect(attachButton(page, "Trail map")).toBeDisabled();
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeDisabled();
  await expect(reuseBox(page)).toContainText("Attached This request has this copy.");
  await expect(attachButton(page, "Trail map")).toBeEnabled();
  await expect(page.locator(`#pile-reuse-copy-${COPY}`)).toBeFocused();
  // A held key presses once.
  await attachButton(page, "Trail map").focus();
  await page.keyboard.down("Enter");
  for (let n = 0; n < 5; n += 1) await page.keyboard.down("Enter");
  await page.keyboard.up("Enter");
  await expect(attachButton(page, "Trail map")).toHaveCount(0);
  expect((await pileCalls(page, "attach-released-copy")).map((call: any) => call.copy_id)).toEqual([COPY, COPY2]);
  expect(await pileCalls(page, "save-request-answer")).toHaveLength(0);
});

test("a copy with blacked-out parts: the earlier reason is history, and the clerk writes an own reason", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [redactedOffer()]);
  await openRequest(page, IDS.R1);
  const box = reuseBox(page);
  const field = box.getByLabel("Your reason for the blacked-out parts");
  await expect(box).toContainText("Parts are blacked out");
  await expect(box.getByRole("heading", { name: "What was decided then" })).toBeVisible();
  await expect(box).toContainText("This is history. It is not the decision for this request.");
  await expect(box).toContainText("Redact: Bank account blacked out in 2027.");
  await expect(field).toHaveValue("");
  await expect(box).toContainText("also shows on the public status page of this request");
  const button = attachButton(page, "Trail contract");
  await expect(button).toBeDisabled();
  await field.fill("   ");
  await expect(button).toBeDisabled();
  await field.pressSequentially("Account number.");
  await expect(button).toBeEnabled();
  await expect(field).toBeFocused();
  await field.fill("x".repeat(2001));
  await button.click();
  await expect(box.getByRole("alert")).toContainText("The reason is longer than 2,000 characters.");
  await expect(field).toBeFocused();
  expect(await pileCalls(page, "attach-released-copy")).toHaveLength(0);
  await field.fill("An account number is private today too.");
  await button.click();
  await expect(box).toContainText("Attached");
  expect((await pileCalls(page, "attach-released-copy"))[0]).toMatchObject({ copy_id: COPY2, reason: "An account number is private today too." });
});

test("a title that names the first requester: it is history, and the clerk writes a new one", async ({ page }) => {
  await boot(page);
  const note = "The title of this copy may name the earlier request or the person who asked. Write a new title for it.";
  await setOffers(page, IDS.R1, [redactedOffer({ title: "Contract for Casey Muster", file_name: "muster.pdf", new_file_name: "released-copy.pdf", needs_title: true, title_note: note })]);
  await openRequest(page, IDS.R1);
  const box = reuseBox(page);
  const title = box.getByLabel("New title for this request");
  const reason = box.getByLabel("Your reason for the blacked-out parts");
  const button = attachButton(page, "Contract for Casey Muster");
  await expect(box).toContainText("Title then: Contract for Casey Muster");
  await expect(box).toContainText(note);
  await expect(title).toHaveValue("");
  const out = box.locator(".pile-reuse-out");
  await expect(out).toHaveText("The requester will read: a new title that you still have to write, released-copy.pdf, the note “Same copy as released before”, and your reason.");
  // Both fields are needed. One alone does not turn the button on.
  await reason.fill("Account number.");
  await expect(button).toBeDisabled();
  await title.pressSequentially("Bridge  contract\n2021");
  await expect(title).toBeFocused();
  await expect(out).toHaveText("The requester will read: “Bridge contract 2021”, released-copy.pdf, the note “Same copy as released before”, and your reason.");
  await expect(button).toBeEnabled();
  await reason.fill("");
  await expect(button).toBeDisabled();
  await reason.fill("Account number.");
  expect((await out.boundingBox())!.y).toBeLessThan((await button.boundingBox())!.y);
  // No typed text shows twice as "not saved" while its field is there.
  await expect(box.locator("[data-reuse-left]")).toHaveCount(0);
  await title.fill("Contract for Casey Muster again");
  await button.click();
  await expect(box.getByRole("alert")).toContainText("This title may also name the earlier request");
  await expect(title).toHaveValue("Contract for Casey Muster again");
  await title.fill("x".repeat(301));
  await button.click();
  await expect(box.getByRole("alert")).toContainText("The title is longer than 300 characters.");
  await expect(title).toBeFocused();
  await title.fill("Bridge contract 2021");
  await button.click();
  await expect(box).toContainText("“Bridge contract 2021” is attached.");
  expect((await pileCalls(page, "attach-released-copy")).at(-1)).toMatchObject({ title: "Bridge contract 2021", reason: "Account number." });
  await expect(letterBox(page)).toHaveValue(/Bridge contract 2021, released-copy\.pdf/);
  await expect(letterBox(page)).not.toHaveValue(/Casey Muster/);
});

test("a clerk can give every copy another title, and take it back", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf()]);
  await openRequest(page, IDS.R1);
  const box = reuseBox(page);
  await expect(box.locator("textarea")).toHaveCount(0);
  await audience(page, "Use another title").click();
  const title = box.getByLabel("New title for this request");
  await expect(title).toBeFocused();
  await title.fill("Plan of the trails");
  await expect(box.locator(".pile-reuse-out")).toContainText("“Plan of the trails”");
  await audience(page, "Keep the title").click();
  await expect(box.locator(".pile-reuse-out")).toContainText("“Trail plan 2026”");
  await audience(page, "Use another title").click();
  await expect(title).toHaveValue("");
  await title.fill("Plan of the trails");
  await attachButton(page).click();
  await expect(box).toContainText("Attached");
  expect((await pileCalls(page, "attach-released-copy"))[0]).toMatchObject({ title: "Plan of the trails", reason: "" });
});

test("the earlier decision of a copy that is released as is opens on a press", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf({ decisions: [], decisions_note: "Townlight cannot tell which decision belongs to this copy." })]);
  await openRequest(page, IDS.R1);
  const open = reuseBox(page).locator('[data-reuse-action="history"]');
  await expect(open).toHaveAttribute("aria-expanded", "false");
  await expect(reuseBox(page)).not.toContainText("What was decided then");
  await open.click();
  await expect(open).toHaveAttribute("aria-expanded", "true");
  await expect(open).toBeFocused();
  await expect(reuseBox(page)).toContainText("This is history.");
  await expect(reuseBox(page)).toContainText("Townlight cannot tell which decision belongs to this copy.");
});

test("after closing, Townlight asks who may have the copy, chooses nothing and blocks nothing", async ({ page }) => {
  await boot(page);
  await setCopies(page, IDS.R1, [copyOf()]);
  await setPile(page, `pile.db.answers["${IDS.R1}"] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [{ id: "x", title: "Trail plan 2026", file_name: "trail-plan.pdf", status: "release-ready copy", sha256: "${HASH}" }] };`);
  await openRequest(page, IDS.R1);
  await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeEnabled();
  // Before the answer nobody is asked.
  await expect(reuseBox(page)).toBeHidden();
  await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
  await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
  await expect(answerBox(page)).toContainText("This request is answered and closed.");
  const box = reuseBox(page);
  await expect(box).toContainText("May other people get this copy too?");
  await expect(box).toContainText("Without an answer, Townlight does not offer it.");
  await expect(page.locator(`#pile-reuse-copy-${COPY}`)).toBeFocused();
  await expect(page.locator("[data-pile-live]")).toContainText("May other people get this copy too?");
  await expect(box.locator("input, [aria-pressed], [aria-checked], .pile-btn-primary")).toHaveCount(0);
  await expect(audience(page, "Save a copy")).toHaveCount(0);

  await audience(page, "Decide later").click();
  await expect(box).toContainText("No answer yet");
  expect(await pileCalls(page, "save-copy-audience")).toHaveLength(0);
  await audience(page, "Decide now").click();
  await audience(page, ANYONE).click();
  await expect(box).toContainText("Decided by Dana Lee on Wed, Sep 1, 2027.");
  await expect(page.locator(`#pile-reuse-copy-${COPY}`)).toBeFocused();
  expect(await pileCalls(page, "save-copy-audience")).toEqual([
    { id: IDS.R1, copy_id: COPY, audience: "anyone", reason: "", checked: false, version: 0 },
  ]);
  await audience(page, "Change").click();
  await audience(page, "Only this requester").click();
  await expect(box).toContainText("Townlight does not offer this copy to others.");
  expect((await pileCalls(page, "save-copy-audience"))[1]).toMatchObject({ audience: "requester_only", version: 1 });
});

test("with a warning, Anyone needs the tick of a person, and Only this requester does not", async ({ page }) => {
  await boot(page);
  await setAnswered(page, IDS.R1, [copyOf({ warning: WARNING, needs_check: true })]);
  await openRequest(page, IDS.R1);
  const box = reuseBox(page);
  await expect(box).toContainText(WARNING);
  const tick = box.getByLabel(TICK);
  await expect(tick).not.toBeChecked();
  await expect(audience(page, ANYONE)).toBeDisabled();
  await expect(audience(page, "Only this requester")).toBeEnabled();
  await tick.check();
  await expect(tick).toBeFocused();
  await expect(audience(page, ANYONE)).toBeEnabled();
  await tick.uncheck();
  await expect(audience(page, ANYONE)).toBeDisabled();
  await tick.check();
  // The tick does not go with a reload after a conflict.
  await setPile(page, `pile.flags.conflictOnce["save-copy-audience"] = true;`);
  await audience(page, ANYONE).click();
  await expect(box.getByRole("alert")).toBeVisible();
  await box.getByRole("button", { name: "Reload" }).click();
  await expect(tick).not.toBeChecked();
  await tick.check();
  await audience(page, ANYONE).click();
  await expect(box).toContainText("Saved. Anyone who asks may have this copy.");
  expect((await pileCalls(page, "save-copy-audience")).at(-1)).toMatchObject({ audience: "anyone", checked: true });
});

test("a copy that must not be offered: Anyone is off, with the reason of the service", async ({ page }) => {
  await boot(page);
  const why = "The document of this copy belongs to one department. Townlight does not offer it to others.";
  await setAnswered(page, IDS.R1, [copyOf({ can_offer: false, why_not: why, warning: WARNING, needs_check: true })]);
  await openRequest(page, IDS.R1);
  await expect(reuseBox(page)).toContainText(why);
  await audience(page, "Decide now").click();
  await expect(audience(page, ANYONE)).toBeDisabled();
  await expect(reuseBox(page).getByLabel(TICK)).toHaveCount(0);
  await expect(audience(page, "Only this requester")).toBeEnabled();
});

test("Anyone is saved while another answer with the same file says no: the screen does not say that it is offered", async ({ page }) => {
  await boot(page);
  const held = "For another answer with the same file, a person said no. This copy is offered only after that choice is changed to anyone too.";
  await setAnswered(page, IDS.R1, [copyOf({ held_after: held })]);
  await openRequest(page, IDS.R1);
  await audience(page, ANYONE).click();
  await expect(reuseBox(page)).toContainText(`Saved, but Townlight does not offer this copy yet. ${held}`);
  await expect(reuseBox(page)).toContainText("A person said that anyone may have this copy, but Townlight does not offer it now.");
  await expect(reuseBox(page)).not.toContainText("Saved. Anyone who asks may have this copy.");
  await expect(audience(page, "Save a copy")).toHaveCount(0);
  await openRequest(page, IDS.R3);
  await openRequest(page, IDS.R1);
  await expect(reuseBox(page)).toContainText(held);
});

test("stop a copy: a reason is needed, and the screen says what cannot be taken back", async ({ page }) => {
  await boot(page);
  await setAnswered(page, IDS.R1, [copyOf({ audience: "anyone", version: 3, decided_by: "Robin Clerk", decided_on: "2027-08-02", given_to_answers: 2 })]);
  await openRequest(page, IDS.R1);
  const box = reuseBox(page);
  await audience(page, "Do not offer this copy any more").click();
  await expect(box).toContainText("2 answered requests got this copy again. Townlight cannot take those back.");
  const field = box.getByLabel("Why must this copy not be offered any more?");
  await expect(field).toBeFocused();
  const stop = audience(page, "Do not offer this copy any more");
  await expect(stop).toBeDisabled();
  await field.fill("A name was not blacked out.");
  await stop.click();
  await expect(box).toContainText("Not offered any more");
  await expect(box).toContainText("Reason: A name was not blacked out.");
  await expect(audience(page, "Save a copy")).toHaveCount(0);
  expect(await pileCalls(page, "save-copy-audience")).toEqual([
    { id: IDS.R1, copy_id: COPY, audience: "withdrawn", reason: "A name was not blacked out.", checked: false, version: 3 },
  ]);
  // To offer it again, a person must check it first.
  await audience(page, "Change").click();
  await expect(audience(page, ANYONE)).toBeDisabled();
  await expect(box.getByLabel(TICK)).not.toBeChecked();
});

test("a stopped copy in an open request: the reason and the way out", async ({ page }) => {
  await boot(page);
  const why = "A copy in this answer is no longer offered to others. Attach another copy or start a new request.";
  await setCopies(page, IDS.R1, [copyOf({ reused: true, stopped: true, can_offer: false, why_not: "Who may have it is answered there." })]);
  await setPile(page, `pile.db.answerExtra = { "${IDS.R1}": { kind: null, why: "${why}", before_close: ["${why}"] } };`);
  await openRequest(page, IDS.R1);
  await expect(answerBox(page)).toContainText(why);
  await expect(reuseBox(page)).toContainText("No longer offered to others: Trail plan 2026.");
  await expect(reuseBox(page)).toContainText("attach a newer release copy to the same document");
  await expect(reuseBox(page)).toContainText("start a new request");
  await reuseBox(page).getByRole("button", { name: "Work on one request" }).click();
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
});

test("the way out: a newer copy goes to the document of the opened request, not to one of another request", async ({ page }) => {
  await boot(page);
  await setPile(page, `const base = pile.db.work.records_requests[0];
    const doc = (n) => ({ id: "doc-" + n, attachment_id: "99999999-9999-4999-8999-99999999990" + n, title: "Document " + n, source_path: "made-up", citation: "" });
    pile.db.work.records_requests = [
      { ...base, id: "${IDS.R1}", request_id: "${IDS.R1}", documents: [doc(1)] },
      { ...base, id: "${IDS.R3}", request_id: "${IDS.R3}", documents: [doc(3)] }];`);
  await setCopies(page, IDS.R3, [copyOf({ reused: true, stopped: true, can_offer: false })]);
  const attachNewer = async () => {
    await page.locator('[data-work-field="releaseCopyPath"]').fill("C:\\made-up\\newer.pdf");
    await page.locator('[data-work-field="releaseCopyNote"]').fill("Made-up note");
    await page.locator('[data-work-field="releaseCopyAddedBy"]').fill("Dana Lee");
    await page.locator('button[data-work-action="add-records-release-copy"]').click();
    await page.locator('[data-review-confirm="add-records-release-copy"]').click();
  };
  await openRequest(page, IDS.R1);
  await page.locator("[data-pile-panel]").getByRole("button", { name: "Work on this request" }).click();
  await attachNewer();
  await expect.poll(async () => (await pileCalls(page, "attach-release-copy")).length).toBe(1);
  await page.getByRole("tab", { name: "Request pile" }).click();
  await openRequest(page, IDS.R3);
  await reuseBox(page).getByRole("button", { name: "Work on one request" }).click();
  await attachNewer();
  await expect.poll(async () => (await pileCalls(page, "attach-release-copy")).length).toBe(2);
  expect((await pileCalls(page, "attach-release-copy"))[1]).toMatchObject({ request_id: IDS.R3, attachment_id: "99999999-9999-4999-8999-999999999903" });
});

// ---- the tab "Work on one request": what is typed belongs to one request ----

const DOCUMENT = (n: number) => `99999999-9999-4999-8999-99999999990${n}`;
/** R1 has two documents. The second one is the newest. R3 has one. */
const setWork = (page: Page) =>
  setPile(page, `const base = pile.db.work.records_requests[0];
    const doc = (n) => ({ id: "doc-" + n, attachment_id: "99999999-9999-4999-8999-99999999990" + n, title: "Document " + n, source_path: "made-up", citation: "", created_at_unix_seconds: n });
    pile.db.work.records_requests = [
      { ...base, id: "${IDS.R1}", request_id: "${IDS.R1}", public_tracking_number: "REQ-2027-0001", documents: [doc(1), doc(2)] },
      { ...base, id: "${IDS.R3}", request_id: "${IDS.R3}", public_tracking_number: "REQ-2027-0003", documents: [doc(3)] }];`);
const workField = (page: Page, name: string) => page.locator(`[data-work-field="${name}"]`);
const workReview = (page: Page) => page.locator('[data-guided-review="work"]');
const workValues = (page: Page) =>
  page.evaluate(() => Object.fromEntries(Array.from(document.querySelectorAll<HTMLInputElement>("#records-panel-work [data-work-field]"))
    .map((field) => [field.dataset.workField, field.value])));
const openWork = async (page: Page, id: string) => {
  await page.getByRole("tab", { name: "Request pile" }).click();
  await openRequest(page, id);
  await page.locator("[data-pile-panel]").getByRole("button", { name: "Work on this request" }).click();
  await expect(page.getByRole("tab", { name: "Work on one request" })).toHaveAttribute("aria-selected", "true");
};
const attachRelease = (page: Page) => page.locator('button[data-work-action="add-records-release-copy"]').click();
/** Fields of the form for a new request. They belong to no request that is there already. */
const NEW_REQUEST = ["requester", "requesterContact", "recordsSummary"];

for (const way of ["the request pile", "Work On This", "another part of the app"]) {
  test(`another request, by ${way}: every field for one request is empty again, and an open review is gone`, async ({ page }) => {
    await boot(page);
    await setWork(page);
    const go = async (id: string) => {
      if (way === "the request pile") return openWork(page, id);
      if (way === "Work On This") return page.locator(`[data-select-work-record="recordsRequest"][data-record-id="${id}"]`).click();
      return page.evaluate(async (to) => {
        const url = Array.from(document.querySelectorAll<HTMLScriptElement>('script[type="module"]')).map((script) => script.src).find((src) => src.includes("/main.js"));
        await (await import(url!)).openModuleRecords(to);
      }, id);
    };
    await openWork(page, IDS.R1);
    const clean = await workValues(page);
    // Type into every field.
    for (const name of Object.keys(clean)) {
      const field = workField(page, name);
      if ((await field.evaluate((el) => el.tagName)) === "SELECT") await field.selectOption({ index: await field.evaluate((el) => ((el as HTMLSelectElement).selectedIndex + 1) % (el as HTMLSelectElement).options.length) });
      else if ((await field.getAttribute("type")) === "date") await field.fill("2027-09-09");
      else if ((await field.getAttribute("type")) === "number") await field.fill("9");
      else await field.fill("Words for the first request");
    }
    const typed = await workValues(page);
    for (const name of Object.keys(clean)) expect(typed[name], name).not.toBe(clean[name]);
    await attachRelease(page);
    await expect(workReview(page)).toContainText("Words for the first request");
    await go(IDS.R3);
    await expect(page.locator(".workflow-record", { hasText: "REQ-2027-0003" })).toContainText("Selected for actions");
    await expect(workReview(page)).toHaveCount(0);
    const now = await workValues(page);
    for (const name of Object.keys(clean)) {
      expect(now[name], name).toBe(NEW_REQUEST.includes(name) ? typed[name] : name === "releaseDocumentId" ? "doc-3" : clean[name]);
    }
    expect(await pileCalls(page, "attach-release-copy")).toHaveLength(0);
  });
}

test("the same request again keeps what is typed on the tab Work on one request", async ({ page }) => {
  await boot(page);
  await setWork(page);
  await openWork(page, IDS.R1);
  await workField(page, "releaseCopyPath").fill("C:\\made-up\\one.pdf");
  await workField(page, "releaseDocumentId").selectOption("doc-2");
  await workField(page, "responseDraft").fill("Made-up answer");
  await openWork(page, IDS.R1);
  await expect(workField(page, "releaseCopyPath")).toHaveValue("C:\\made-up\\one.pdf");
  await expect(workField(page, "releaseDocumentId")).toHaveValue("doc-2");
  await expect(workField(page, "responseDraft")).toHaveValue("Made-up answer");
});

test("typing before any request was chosen stays with the request of the screen, also when a newer one comes", async ({ page }) => {
  await boot(page);
  await page.getByRole("tab", { name: "Work on one request" }).click();
  const chosen = page.locator(".workflow-record", { hasText: "Selected for actions" });
  await expect(chosen).toHaveCount(1);
  const number = await page.evaluate(() => (window as any).__pile.db.work.records_requests[0].public_tracking_number);
  await expect(chosen).toContainText(number);
  await workField(page, "releaseCopyPath").fill("C:\\made-up\\one.pdf");
  // Another person adds a request. The next saving brings it to this screen.
  await setPile(page, `const first = pile.db.work.records_requests[0];
    pile.db.work.records_requests.push({ ...first, id: "${IDS.R3}", request_id: "${IDS.R3}", public_tracking_number: "REQ-2027-0999", created_at_unix_seconds: 9999999999, updated_at_unix_seconds: 9999999999 });`);
  await workField(page, "documentTitle").fill("Made-up title");
  await workField(page, "documentSourcePath").fill("C:\\made-up\\two.pdf");
  await page.locator('button[data-work-action="add-records-document"]').click();
  await expect(page.locator(".workflow-record", { hasText: "REQ-2027-0999" })).toHaveCount(1);
  await expect(chosen).toContainText(number);
  await expect(workField(page, "releaseCopyPath")).toHaveValue("C:\\made-up\\one.pdf");
});

test("a new request that is refused changes no request and no field", async ({ page }) => {
  await boot(page);
  await setWork(page);
  await openWork(page, IDS.R1);
  await workField(page, "releaseCopyPath").fill("C:\\made-up\\one.pdf");
  await page.locator('button[data-work-action="create-records-request"]').click();
  await expect(page.locator("#records-panel-work")).toContainText("Refused for this test.");
  await expect(page.locator(".workflow-record", { hasText: "REQ-2027-0001" })).toContainText("Selected for actions");
  await expect(workField(page, "releaseCopyPath")).toHaveValue("C:\\made-up\\one.pdf");
});

test("after a file is attached its fields are empty, and after an error they stay", async ({ page }) => {
  await boot(page);
  await setWork(page);
  await openWork(page, IDS.R1);
  for (const [name, text] of [["releaseCopyPath", "C:\\made-up\\one.pdf"], ["releaseCopyNote", "Made-up note"], ["documentTitle", "Made-up title"], ["documentSourcePath", "C:\\made-up\\two.pdf"], ["documentCitation", "Page 1"]]) {
    await workField(page, name).fill(text);
  }
  await setPile(page, `pile.flags.failOnce["attach-release-copy"] = true;`);
  await attachRelease(page);
  await page.locator('[data-review-confirm="add-records-release-copy"]').click();
  await expect(page.locator("#records-panel-work")).toContainText("The service is offline for this test.");
  await expect(workField(page, "releaseCopyPath")).toHaveValue("C:\\made-up\\one.pdf");
  await attachRelease(page);
  await page.locator('[data-review-confirm="add-records-release-copy"]').click();
  await expect(workField(page, "releaseCopyPath")).toHaveValue("");
  await expect(workField(page, "releaseCopyNote")).toHaveValue("");
  await expect(workField(page, "documentSourcePath")).toHaveValue("C:\\made-up\\two.pdf");
  await page.locator('button[data-work-action="add-records-document"]').click();
  for (const name of ["documentTitle", "documentSourcePath", "documentCitation"]) await expect(workField(page, name)).toHaveValue("");
  expect(await pileCalls(page, "attach-document")).toEqual([{ request_id: IDS.R1, title: "Made-up title", source_path: "C:\\made-up\\two.pdf", citation: "Page 1" }]);
});

test("a chosen file or a saved copy that comes late touches no field of the next request", async ({ page }) => {
  await boot(page);
  await setWork(page);
  await openWork(page, IDS.R1);
  await setPile(page, `pile.flags.pickDelay = 500;`);
  await page.locator('[data-file-path-field="releaseCopyPath"]').click();
  await openWork(page, IDS.R3);
  await page.waitForTimeout(700);
  await expect(workField(page, "releaseCopyPath")).toHaveValue("");
  await expect(page.locator("#records-panel-work")).not.toContainText("File selected");
  await setPile(page, `pile.flags.pickDelay = 0; pile.flags.delayNext["attach-release-copy"] = [600];`);
  await workField(page, "releaseCopyPath").fill("C:\\made-up\\three.pdf");
  await attachRelease(page);
  await page.locator('[data-review-confirm="add-records-release-copy"]').click();
  await openWork(page, IDS.R1);
  await workField(page, "releaseDocumentId").selectOption("doc-2");
  await workField(page, "releaseCopyPath").fill("C:\\made-up\\one.pdf");
  await page.waitForTimeout(800);
  await expect(workField(page, "releaseCopyPath")).toHaveValue("C:\\made-up\\one.pdf");
  await expect(workField(page, "releaseDocumentId")).toHaveValue("doc-2");
  // The late words name the request that they are about.
  const said = page.locator("#records-panel-work .action-result");
  await expect(said).toContainText("REQ-2027-0003: Saved for this test.");
  // Also an error. Words for the request on the screen have no number in front.
  await setPile(page, `pile.flags.delayNext["attach-release-copy"] = [600]; pile.flags.failOnce["attach-release-copy"] = true;`);
  await attachRelease(page);
  await page.locator('[data-review-confirm="add-records-release-copy"]').click();
  await openWork(page, IDS.R3);
  await expect(said).toContainText("REQ-2027-0001: The service is offline for this test.");
  await workField(page, "documentSourcePath").fill("C:\\made-up\\four.pdf");
  await page.locator('button[data-work-action="add-records-document"]').click();
  await expect(said).toContainText("Saved for this test.");
  await expect(said).not.toContainText("REQ-2027");
});

test("the form, the review and the sending of a release copy name the same document and request", async ({ page }) => {
  await boot(page);
  await setWork(page);
  // "Work On This" from the other request, so nobody chose a document.
  await openWork(page, IDS.R3);
  await page.locator(`[data-select-work-record="recordsRequest"][data-record-id="${IDS.R1}"]`).click();
  await expect(workField(page, "releaseDocumentId")).toHaveValue("doc-1");
  await workField(page, "releaseCopyPath").fill("C:\\made-up\\one.pdf");
  await attachRelease(page);
  await expect(workReview(page)).toContainText("Document 1");
  await expect(workReview(page)).not.toContainText("Document 2");
  await expect(workReview(page)).toContainText("REQ-2027-0001");
  await page.locator('[data-review-confirm="add-records-release-copy"]').click();
  await expect.poll(async () => (await pileCalls(page, "attach-release-copy")).length).toBe(1);
  expect((await pileCalls(page, "attach-release-copy"))[0]).toMatchObject({ request_id: IDS.R1, attachment_id: DOCUMENT(1) });
});

test("save a copy: the released copy of the screen, its new file, and an error that says it was not saved", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf()]);
  await openRequest(page, IDS.R1);
  const save = audience(page, "Save a copy to look at");
  await save.click();
  await expect(reuseBox(page)).toContainText("Saved as a new file: C:\\Townlight\\exports\\records\\trail-plan.pdf");
  await expect(save).toBeFocused();
  expect(await pileCalls(page, "save-release-copy")).toEqual([{ copy_id: COPY, file_name: "trail-plan.pdf", sha256: HASH, size_bytes: 1536 }]);
  await reuseBox(page).getByRole("button", { name: "Open the folder" }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__pile.opened)).toEqual([{ request: { folder: "records" } }]);
  await setPile(page, `pile.flags.conflictOnce["save-release-copy"] = true;`);
  await save.click();
  await expect(reuseBox(page).getByRole("alert")).toBeVisible();
  await expect(reuseBox(page)).not.toContainText("Saved as a new file");
  expect(await pileCalls(page, "attach-released-copy")).toHaveLength(0);
});

test("no copy to offer: the reason of the service, nothing at all, the limit, and an error that blocks nothing", async ({ page }) => {
  await boot(page);
  await openRequest(page, IDS.R1);
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeEnabled();
  await expect(reuseBox(page)).toBeHidden();
  const none = "This request may be about the person who asked. Townlight offers no copies of earlier answers for it.";
  await setOffers(page, IDS.R2, [], { looked_at: 0, why_none: none });
  await openRequest(page, IDS.R2);
  await expect(reuseBox(page)).toContainText(none);
  await expect(reuseBox(page).getByRole("button")).toHaveCount(0);
  await setOffers(page, IDS.R3, [], { looked_at: 1000, limit_reached: true });
  await openRequest(page, IDS.R3);
  await expect(reuseBox(page)).toContainText("Townlight looked only at the 1,000 newest answers with a copy for anyone.");
  await setPile(page, `pile.flags.fail["get-released-before"] = "x"; pile.flags.delayNext["get-released-before"] = [600];`);
  await openRequest(page, IDS.R1);
  await expect(letterBox(page)).toHaveValue(/Avery Example/);
  await expect(reuseBox(page)).toContainText("Looking for copies that were released before");
  await expect(reuseBox(page).getByRole("alert")).toContainText("could not look for copies that were released before");
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeEnabled();
  await setPile(page, `pile.flags.fail = {}; pile.db.offers["${IDS.R1}"] = ${JSON.stringify({ looked_at: 1, limit_reached: false, why_none: null, items: [offerOf()] })};`);
  await reuseBox(page).getByRole("button", { name: "Try again" }).click();
  await expect(attachButton(page)).toBeVisible();
  await expect(page.locator("#pile-reuse-heading")).toBeFocused();
});

test("a box that comes late does not take the focus or the text of the letter", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf(), redactedOffer()]);
  await setPile(page, `pile.flags.delayNext["get-released-before"] = [700];`);
  await openRequest(page, IDS.R1);
  await letterBox(page).fill("My own words.");
  const before = (await letterBox(page).boundingBox())!.y;
  await expect(attachButton(page)).toHaveCount(1);
  await expect(letterBox(page)).toBeFocused();
  await expect(letterBox(page)).toHaveValue("My own words.");
  expect(Math.abs((await letterBox(page).boundingBox())!.y - before)).toBeLessThan(4);
  // An attached copy keeps the words that the clerk wrote.
  await attachButton(page).click();
  await expect(reuseBox(page)).toContainText("Attached");
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeEnabled();
  expect(
    (await letterBox(page).inputValue()) === "My own words." ||
      (await page.getByLabel("Your earlier text (not saved)").inputValue()) === "My own words.",
  ).toBe(true);
});

test("a copy after an approved answer or a saved acknowledgement: the letter is read again", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R3, [offerOf()]);
  await approveOther(page, IDS.R3, APPROVED);
  await openRequest(page, IDS.R3);
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  await attachButton(page).click();
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);
  await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeVisible();
  await setOffers(page, IDS.R1, [offerOf()]);
  await openRequest(page, IDS.R1);
  await answerBox(page).getByRole("button", { name: "Save this acknowledgement" }).click();
  await expect(answerBox(page)).toContainText("The acknowledgement is saved");
  await attachButton(page).click();
  await expect(letterBox(page)).toHaveValue(/We release these copies/);
});

test("a conflict or a lost answer while attaching keeps the own reason and offers a reload", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [redactedOffer()]);
  await openRequest(page, IDS.R1);
  const field = reuseBox(page).getByLabel("Your reason for the blacked-out parts");
  await field.fill("Account number.");
  await setPile(page, `pile.flags.conflictOnce["attach-released-copy"] = true;`);
  await attachButton(page, "Trail contract").click();
  await expect(reuseBox(page).getByRole("alert")).toBeVisible();
  await expect(field).toHaveValue("Account number.");
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeEnabled();
  // The offer is gone after the reload. The typed text is not.
  await setOffers(page, IDS.R1, []);
  await reuseBox(page).getByRole("button", { name: "Reload" }).click();
  const left = reuseBox(page).getByLabel("Your text for “Trail contract” (not saved)");
  await expect(left).toHaveValue("Account number.");
  await reuseBox(page).getByRole("button", { name: "Remove this text: Trail contract" }).click();
  await expect(reuseBox(page)).toBeHidden();
});

test("an own reason stays when another request opens, and leaving asks first", async ({ page }) => {
  await boot(page);
  const asked: string[] = [];
  page.on("dialog", (dialog) => {
    asked.push(dialog.message());
    void dialog.dismiss();
  });
  await setOffers(page, IDS.R1, [redactedOffer()]);
  await openRequest(page, IDS.R1);
  await reuseBox(page).getByLabel("Your reason for the blacked-out parts").fill("Account number.");
  await openRequest(page, IDS.R3);
  await expect(page.locator(".pile-unsaved")).toContainText("your reason for “Trail contract” in REQ-2027-0001");
  await page.getByRole("button", { name: "Sign Out" }).evaluate((el) => (el as HTMLElement).click());
  await expect.poll(() => asked.length).toBe(1);
  expect(asked[0]).toContain("your reason for “Trail contract” in REQ-2027-0001");
  await openRequest(page, IDS.R1);
  await expect(reuseBox(page).getByLabel("Your reason for the blacked-out parts")).toHaveValue("Account number.");
});

test("an attached copy that answers late names its own request", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf()]);
  await openRequest(page, IDS.R1);
  await expect(attachButton(page)).toBeEnabled();
  await setPile(page, `pile.flags.delayNext["attach-released-copy"] = [600];`);
  await attachButton(page).click();
  await openRequest(page, IDS.R3);
  await expect(page.locator("[data-pile-view]")).toContainText("“Trail plan 2026” is attached to REQ-2027-0001.");
  await expect(page.locator("#pile-panel-title")).toHaveText("REQ-2027-0003");
  await expect(reuseBox(page)).toBeHidden();
  await openRequest(page, IDS.R1);
  await expect(reuseBox(page)).toContainText("Attached");
});

test("a copy that is attached before the answer has loaded names its own request", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf()]);
  await setPile(page, `pile.flags.delayNext["get-request-answer"] = [900]; pile.flags.delayNext["attach-released-copy"] = [500];`);
  await openRequest(page, IDS.R1);
  await attachButton(page).click();
  await expect(answerBox(page).locator("#pile-answer-text")).toHaveCount(0);
  await openRequest(page, IDS.R2);
  await expect(page.locator("[data-pile-view]")).toContainText("“Trail plan 2026” is attached to REQ-2027-0001.");
  await expect(page.locator("[data-pile-view]")).not.toContainText("“Trail plan 2026” is attached to this request.");
  // The same press on a request that stays open: the letter comes with the copy.
  await setOffers(page, IDS.R3, [offerOf({ copy_id: COPY2 })]);
  await setPile(page, `pile.flags.delayNext["get-request-answer"] = [700];`);
  await openRequest(page, IDS.R3);
  await attachButton(page).click();
  await expect(reuseBox(page)).toContainText("Attached This request has this copy.");
  await expect(letterBox(page)).toHaveValue(/Trail plan 2026, trail-plan\.pdf/);
});

test("a late choice about a copy and a late file name their own request, also without its answer", async ({ page }) => {
  await boot(page);
  await setAnswered(page, IDS.R1, [copyOf(), copyOf({ copy_id: COPY2, title: "Trail contract", audience: "anyone", version: 1 })]);
  await setPile(page, `pile.flags.delayNext["get-request-answer"] = [1500]; pile.flags.delayNext["save-copy-audience"] = [500];`);
  await openRequest(page, IDS.R1);
  await audience(page, "Only this requester").click();
  await openRequest(page, IDS.R3);
  await expect(page.locator("[data-pile-view]")).toContainText("The choice for “Trail plan 2026” in REQ-2027-0001 is saved.");
  await expect(page.locator("#pile-panel-title")).toHaveText("REQ-2027-0003");
  await setPile(page, `pile.flags.delayNext["save-copy-audience"] = [500]; pile.flags.conflictOnce["save-copy-audience"] = true;`);
  await openRequest(page, IDS.R1);
  await audience(page, "Do not offer this copy any more", "Trail contract").click();
  await reuseBox(page).getByLabel("Why must this copy not be offered any more?").fill("A name was not blacked out.");
  await audience(page, "Do not offer this copy any more", "Trail contract").click();
  await openRequest(page, IDS.R3);
  await expect(page.locator("[data-pile-view]")).toContainText("Look at REQ-2027-0001 again. The choice for “Trail contract” is not confirmed.");
  await openRequest(page, IDS.R1);
  await setPile(page, `pile.flags.delayNext["save-release-copy"] = [500];`);
  await audience(page, "Save a copy", "Trail contract").click();
  await openRequest(page, IDS.R3);
  await expect(page.locator("[data-pile-view]")).toContainText("Saved as a new file: C:\\Townlight\\exports\\records\\trail-plan.pdf");
});

for (const lost of [true, false]) {
  test(`attaching ${lost ? "with an unknown result" : "with a conflict"}: the answer is read again and does not stay approved`, async ({ page }) => {
    await boot(page);
    await setOffers(page, IDS.R3, [offerOf()]);
    await approveOther(page, IDS.R3, APPROVED);
    await openRequest(page, IDS.R3);
    await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
    // In a conflict another person has attached the copy, so the approval is gone too.
    await setPile(page, lost ? `pile.flags.loseAttach = true;` : `const saved = pile.db.answers["${IDS.R3}"]; Object.assign(saved, { approved: null, done: [] }); pile.flags.conflictOnce["attach-released-copy"] = true;`);
    await attachButton(page).click();
    await expect(reuseBox(page).getByRole("alert")).toBeVisible();
    await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toHaveCount(0);
    await notApproved(page);
    await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeVisible();
    if (lost) await expect(reuseBox(page)).toContainText("Attached This request has this copy.");
  });
}

test("the copies of an open request cannot be read: the screen says so and offers to try again", async ({ page }) => {
  await boot(page);
  await setCopies(page, IDS.R1, [copyOf({ reused: true, stopped: true, can_offer: false })]);
  await setPile(page, `pile.flags.fail["get-request-copies"] = "The service is offline for this test.";`);
  await openRequest(page, IDS.R1);
  await expect(reuseBox(page)).toContainText("Townlight could not read the copies of this request. The service is offline for this test.");
  await expect(answerBox(page).locator('[data-answer-action="save"]')).toBeEnabled();
  const again = reuseBox(page).getByRole("button", { name: "Try again" });
  await again.click();
  // Still not possible: it does not say that the copies are read.
  await expect.poll(async () => (await pileCalls(page, "get-request-copies")).length).toBe(2);
  await expect(page.locator("[data-pile-live]")).not.toContainText("The copies are read again.");
  await setPile(page, `pile.flags.fail["get-request-copies"] = "";`);
  await again.click();
  await expect(reuseBox(page)).toContainText("No longer offered to others: Trail plan 2026.");
  await expect(again).toHaveCount(0);
});

test("a choice that is saved while the copies are read after the close is no error", async ({ page }) => {
  await boot(page);
  await setCopies(page, IDS.R3, [copyOf()]);
  await approveOther(page, IDS.R3, APPROVED);
  await openRequest(page, IDS.R3);
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  // A date that another person changed gives "Reload request".
  await setPile(page, `pile.flags.conflictOnce["set-pile-due-date"] = true;`);
  const panel = page.locator("[data-pile-panel]");
  await panel.getByLabel("Another date", { exact: true }).fill("2027-09-04");
  await panel.getByRole("button", { name: "Use another date", exact: true }).click();
  await expect(panel.getByRole("button", { name: "Reload request" })).toBeVisible();
  await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
  await setPile(page, `pile.flags.delayNext["finish-records-request"] = [1200];`);
  await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
  // The service closed it already. The screen reads that before the answer of the press comes.
  await setPile(page, `pile.db.items.find((item) => item.id === "${IDS.R3}").status = "closed";
    pile.db.answers["${IDS.R3}"].done = ["export", "package", "fulfil", "close"];`);
  await panel.getByRole("button", { name: "Reload request" }).click();
  await expect(audience(page, "Only this requester")).toBeVisible();
  // The choice comes back after the close, and before the copies that the close reads.
  await setPile(page, `pile.flags.delayNext["save-copy-audience"] = [1500]; pile.flags.delayNext["get-request-copies"] = [2500];`);
  await audience(page, "Only this requester").click();
  await expect(reuseBox(page)).toContainText("Saved. Townlight does not offer this copy to others.", { timeout: 4000 });
  await expect(reuseBox(page).getByRole("alert")).toHaveCount(0);
});

test("a typed title stays in its open field when the clerk comes back, because it will be sent", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf()]);
  await openRequest(page, IDS.R1);
  await audience(page, "Use another title").click();
  const field = reuseBox(page).getByLabel("New title for this request");
  await field.fill("Trail plan, new");
  await openRequest(page, IDS.R3);
  await openRequest(page, IDS.R1);
  await expect(field).toHaveValue("Trail plan, new");
  await expect(reuseBox(page)).not.toContainText("(not saved)");
  await expect(reuseBox(page)).toContainText("The requester will read: “Trail plan, new”");
  // An empty field stays open while the clerk works in it.
  await field.fill("");
  await expect(reuseBox(page)).toContainText("The requester will read: “Trail plan 2026”");
  await field.fill("Trail plan, newer");
  await audience(page, "Keep the title").click();
  await expect(field).toHaveCount(0);
  await expect(reuseBox(page)).toContainText("The requester will read: “Trail plan 2026”");
});

test("the note above the button also names the words that Townlight adds and the requester can read", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf(), redactedOffer()]);
  await openRequest(page, IDS.R1);
  const out = reuseBox(page).locator(".pile-reuse-out");
  await expect(out).toHaveCount(2);
  await expect(out.nth(0)).toHaveText("The requester will read: “Trail plan 2026”, trail-plan.pdf, and the note “Same copy as released before”.");
  await expect(out.nth(1)).toHaveText("The requester will read: “Trail contract”, contract.pdf, the note “Same copy as released before”, and your reason.");
});

test("stop a copy before anybody made a choice", async ({ page }) => {
  await boot(page);
  await setAnswered(page, IDS.R1, [copyOf(), copyOf({ copy_id: COPY2, title: "Trail contract", can_offer: false, why_not: "A newer copy took the place of this copy." })]);
  await openRequest(page, IDS.R1);
  const stop = audience(page, "Do not offer this copy any more");
  await expect(stop).toBeVisible();
  await stop.click();
  const field = reuseBox(page).getByLabel("Why must this copy not be offered any more?");
  await expect(field).toBeFocused();
  await expect(stop).toBeDisabled();
  await audience(page, "Cancel").click();
  await expect(reuseBox(page)).toContainText("May other people get this copy too?");
  await stop.click();
  await field.fill("A name was not blacked out.");
  await stop.click();
  await expect(reuseBox(page)).toContainText("Reason: A name was not blacked out.");
  expect(await pileCalls(page, "save-copy-audience")).toEqual([
    { id: IDS.R1, copy_id: COPY, audience: "withdrawn", reason: "A name was not blacked out.", checked: false, version: 0 },
  ]);
  // Also for a copy that nobody could offer. Its file can be in another answer.
  await expect(audience(page, "Do not offer this copy any more", "Trail contract")).toBeVisible();
});

for (const scrolled of [true, false]) {
test(`copies that come late do not move the buttons of the answer under the pointer, ${scrolled ? "after" : "without"} scrolling`, async ({ page }) => {
  // On a high screen the answer is in view at once. The browser itself keeps no place there.
  await page.setViewportSize({ width: 1280, height: scrolled ? 720 : 2100 });
  await boot(page);
  await setOffers(page, IDS.R3, [offerOf(), redactedOffer()]);
  await setPile(page, `pile.flags.delayNext["get-released-before"] = [900];`);
  await openRequest(page, IDS.R3);
  const main = answerBox(page).locator('[data-answer-action="save"]');
  await expect(main).toBeVisible();
  if (scrolled) await main.evaluate((el) => el.scrollIntoView({ block: "center" }));
  const before = (await main.boundingBox())!;
  await page.mouse.move(before.x + 5, before.y + 5);
  await expect(answerBox(page).locator(":focus")).toHaveCount(0);
  await expect(attachButton(page)).toHaveCount(1);
  expect(Math.abs((await main.boundingBox())!.y - before.y)).toBeLessThan(2);
});
}

test("a late answer about a copy says nothing after sign-out", async ({ page }) => {
  await boot(page);
  await setOffers(page, IDS.R1, [offerOf()]);
  await openRequest(page, IDS.R1);
  await expect(attachButton(page)).toBeEnabled();
  await setPile(page, `pile.flags.delayNext["attach-released-copy"] = [700];`);
  await attachButton(page).click();
  await page.getByRole("button", { name: "Sign Out" }).evaluate((el) => (el as HTMLElement).click());
  await expect(page.locator("[data-pile-panel]")).toHaveCount(0);
  await openRecords(page);
  await page.waitForTimeout(1000);
  await expect(page.locator("[data-pile-view]")).not.toContainText("Trail plan 2026");
  await expect(page.locator("[data-pile-live]")).not.toContainText("Trail plan 2026");
});

test("the filter Answered finds an answered request", async ({ page }) => {
  await boot(page);
  await setAnswered(page, IDS.R1, [copyOf({ audience: "anyone" })]);
  await page.locator("[data-pile-filters]").getByRole("button", { name: "Answered", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("answered");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(1);
  await openRequest(page, IDS.R1);
  await expect(audience(page, "Do not offer this copy any more")).toBeVisible();
});

test("a pile stops at the question about a copy, and goes on after an answer", async ({ page }) => {
  await boot(page, { answerPile: 2 });
  await setCopies(page, memberId(1), [copyOf()]);
  await setPile(page, `for (const id of ["${memberId(1)}", "${memberId(2)}"]) pile.db.answers[id] = { draft: "", approved: null, kind: null, letters: [], done: [], copies: [{ id: "x", title: "Trail plan 2026", file_name: "trail-plan.pdf", status: "release-ready copy", sha256: "${HASH}" }] };
    for (const item of pile.db.items) item.marks = [];
    pile.db.pileAnswers["${PILE}"] = { kind: "copies", body: "Hello {name}. {copies}", version: 1 };`);
  await openAnswerPile(page);
  await page.getByRole("button", { name: "Start with the first" }).click();
  await expect(letterBox(page)).toHaveValue(/Hello Member 1/);
  await answerBox(page).getByRole("button", { name: "Approve this answer" }).click();
  await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
  await expect(reuseBox(page)).toContainText("May other people get this copy too?");
  await expect(page.locator("#pile-panel-title")).toHaveText("REQ-2027-1001");
  await audience(page, ANYONE).click();
  await expect(page.getByRole("button", { name: "Next request" })).toBeFocused();
  await setOffers(page, memberId(2), [offerOf({ number: "REQ-2027-1001" })]);
  await page.keyboard.press("Enter");
  await expect(page.locator("#pile-panel-title")).toHaveText("REQ-2027-1002");
  await expect(attachButton(page)).toBeVisible();
});

test("names, reasons and texts of the service about copies stay text, and nothing says that a copy is safe", async ({ page }) => {
  await boot(page);
  const bad = `"><img src=x onerror=window.__pwned=9><script>window.__pwned=8</script>`;
  await setOffers(page, IDS.R1, [
    offerOf({ title: bad, file_name: bad, new_file_name: bad, needs_title: true, title_note: bad, number: bad, released_by: bad, why: bad, new_basis: bad, sha256: bad, decisions: [{ decision: bad, basis: bad, person: bad, on: "2027-08-02" }] }),
    redactedOffer({ decisions: [], decisions_note: bad }),
  ]);
  await openRequest(page, IDS.R1);
  await reuseBox(page).locator('[data-reuse-action="history"]').click();
  const plain = /\bsafe\b|no private facts\.|free of|cleared|checked by townlight/i;
  expect(await reuseBox(page).innerText()).not.toMatch(plain);
  await expect(reuseBox(page).locator("img, script")).toHaveCount(0);
  await setAnswered(page, IDS.R3, [copyOf({ title: bad, file_name: bad, audience: "anyone", reason: bad, decided_by: bad, warning: bad, why_not: bad })]);
  await openRequest(page, IDS.R3);
  await audience(page, "Change", bad).click();
  await expect(reuseBox(page).locator("img, script")).toHaveCount(0);
  expect(await reuseBox(page).innerText()).not.toMatch(plain);
  expect(await page.evaluate(() => (window as any).__pwned)).toBeUndefined();
});

test("boxes about released copies: names, zoom to 200 percent, no side scroll, and pictures", async ({ browser, baseURL }) => {
  test.setTimeout(120_000);
  for (const [name, viewport, scale] of [
    ["100", { width: 1400, height: 1000 }, 1],
    ["200", { width: 700, height: 500 }, 2],
    ["narrow", { width: 320, height: 640 }, 1],
  ] as const) {
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await installMock(page);
    await page.goto(baseURL || "http://127.0.0.1:5174");
    await openRecords(page);
    const check = async (shot: string, from = "#pile-reuse-heading") => {
      await page.locator(from).first().evaluate((el) => el.scrollIntoView({ block: "start" }));
      const wide = await page.evaluate(() =>
        [...document.querySelectorAll("[data-pile-panel], [data-pile-reuse], [data-pile-reuse] *")].filter(
          (el) => el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).display !== "inline",
        ).length,
      );
      expect(wide, `${shot} ${name}: something is wider than its place`).toBe(0);
      const ids = await page.locator("[data-pile-panel] [id]").evaluateAll((all) => all.map((el) => el.id));
      expect(new Set(ids).size, `${shot} ${name}: an id is there twice`).toBe(ids.length);
      const broken = await page.locator("[data-pile-reuse] [aria-describedby]").evaluateAll((all) =>
        all.flatMap((el) => el.getAttribute("aria-describedby")!.split(" ")).filter((id) => !document.getElementById(id)),
      );
      expect(broken, `${shot} ${name}: a description is missing`).toEqual([]);
      const small = await page.locator("[data-pile-reuse] button").evaluateAll((all) => all.filter((el) => el.getBoundingClientRect().height < 24).length);
      expect(small).toBe(0);
      if (process.env.PILE_SHOTS) {
        mkdirSync(SHOTS, { recursive: true });
        await page.screenshot({ path: `${SHOTS}/reuse-${shot}-${name}.png` });
      }
    };
    await setOffers(page, IDS.R1, [offerOf(), redactedOffer()]);
    await openRequest(page, IDS.R1);
    await expect(attachButton(page)).toBeEnabled();
    await check("1-offer");
    await check("2-offer-button", `#pile-reuse-save-${COPY}`);
    await check("3-redacted", `#pile-reuse-copy-${COPY2}`);
    await reuseBox(page).getByLabel("Your reason for the blacked-out parts").fill("An account number is private.");
    await check("4-redacted-reason", `#pile-reuse-history-${COPY2}`);
    await attachButton(page).click();
    await expect(answerBox(page).getByRole("button", { name: "Approve this answer" })).toBeEnabled();
    await check("5-attached");
    await audience(page, "Save a copy to look at").click();
    await expect(reuseBox(page)).toContainText("Saved as a new file");
    await check("6-saved");
    await setOffers(page, IDS.R3, [offerOf({ title: "Trail plan for Avery Example", new_file_name: "released-copy.pdf", needs_title: true, title_note: "The title of this copy may name the earlier request or the person who asked. Write a new title for it." })]);
    await openRequest(page, IDS.R3);
    await reuseBox(page).getByLabel("New title for this request").fill("Trail plan 2026");
    await check("13-new-title", "[id^='pile-reuse-history-']");
    await setOffers(page, IDS.R3, []);
    await setCopies(page, IDS.R3, [copyOf({ reused: true, stopped: true, can_offer: false })]);
    await openRequest(page, IDS.R2);
    await openRequest(page, IDS.R3);
    await expect(reuseBox(page)).toContainText("No longer offered to others");
    await check("7-stopped");
    await setOffers(page, IDS.R2, [], { why_none: "This request has no text that Townlight can read." });
    await openRequest(page, IDS.R2);
    await expect(reuseBox(page)).toContainText("has no text");
    await check("8-none");
    await setAnswered(page, IDS.R1, [
      copyOf({ warning: WARNING, needs_check: true }),
      copyOf({ copy_id: COPY2, title: "Trail contract", status: "redacted copy", audience: "anyone", version: 1, decided_by: "Robin Clerk", decided_on: "2027-08-02", given_to_answers: 1 }),
    ]);
    await openRequest(page, IDS.R1);
    await expect(reuseBox(page)).toContainText("May other people get this copy too?");
    await check("9-question");
    await check("10-answered-copy", `#pile-reuse-copy-${COPY2}`);
    await audience(page, "Do not offer this copy any more", "Trail contract").click();
    await reuseBox(page).getByLabel("Why must this copy not be offered any more?").fill("A name was not blacked out.");
    await check("11-stop", `#pile-reuse-copy-${COPY2}`);
    await page.locator("[data-pile-panel]").press("Escape");
    await check("12-filters", "[data-pile-filters]");
    await context.close();
  }
});

// ---- the town website -------------------------------------------------------

const siteBox = (page: Page) => page.locator("[data-pile-website]");
const townSite = (page: Page) => page.locator("[data-pile-site]");
const openSettings = (page: Page) => page.locator('[data-pile-action="toggle-settings"]').evaluate((el) => (el as HTMLElement).click());
const HELP_TEXT = "Records office, 555-0100, records@town.example";
const siteCopy = (change: any = {}) => ({
  copy_id: COPY, title: "Road plan 2026", file_name: "road-plan.pdf", size_bytes: 1536, kind: "release-ready copy", can_put: true, why_not: null, note: "", ...change,
});
const OTHER_COPY = siteCopy({ copy_id: COPY2, title: "Road map", file_name: "road-map.pdf", size_bytes: 2048, kind: "redacted copy" });
/** This request came from the town website. */
const setSite = (page: Page, id: string, copies: any[] = [], more: any = {}) =>
  setPile(page, `
    pile.db.details["${id}"] = { ...(pile.db.details["${id}"] || {}), source: { kind: "website" } };
    pile.db.sites["${id}"] = ${JSON.stringify({ sent_at: "2027-08-30T21:05:00-06:00", copies, releases: [], ...more })};`);
/** It is also answered and closed. */
const answeredSite = async (page: Page, id: string, copies: any[] = [siteCopy(), OTHER_COPY], more: any = {}) => {
  await setAnswered(page, id, copies.map((copy) => copyOf({ copy_id: copy.copy_id, title: copy.title, file_name: copy.file_name })));
  await setPile(page, `pile.db.answers["${id}"].draft = "Dear requester,\\n\\nHere is the road plan.\\n\\nRecords office";`);
  await setSite(page, id, copies, more);
};
const release = (n: number, change: any = {}) => ({
  id: `99999999-9999-4999-8999-0000000009${String(n).padStart(2, "0")}`, kind: "file", copy_id: COPY, file_name: "road-plan.pdf", size_bytes: 1536, sha256: HASH,
  state: "on_page", why_stopped: "", put_by: "Dana Lee", put_at: "2027-08-31T09:00:00-06:00", until: "2027-09-30T09:00:00-06:00",
  first_sent_at: null, last_sent_at: null, taken_back_by: "", taken_back_at: null, reason: "", ...change,
});
const LETTER = release(1, { kind: "answer", copy_id: null, file_name: "", size_bytes: 0, sha256: "" });
const putButton = (page: Page) => siteBox(page).locator('[data-site-action="put"]');
const tickOf = (page: Page, name: string) => siteBox(page).getByRole("checkbox", { name, exact: true });

test("town website: a PC without the website says so, gives the reason and offers no switch", async ({ page }) => {
  await boot(page);
  await setPile(page, `Object.assign(pile.db.connection, { connected: false, origin: "", problem: "The key file of the website is not set on this PC." });`);
  await openSettings(page);
  await expect(townSite(page).getByRole("heading", { name: "Town website" })).toBeVisible();
  await expect(townSite(page)).toContainText("This PC is not connected to a town website. Ask your IT person. Everything else in Records works without it.");
  await expect(townSite(page)).toContainText("For your IT person: The key file of the website is not set on this PC.");
  await expect(townSite(page).getByRole("button", { name: /Turn/ })).toHaveCount(0);
  await expect(page.locator("[data-pile-website-line]")).toHaveText("");
});

test("town website: turn on needs the help text, and the screen says what the website really knows", async ({ page }) => {
  await boot(page);
  await openSettings(page);
  const box = townSite(page);
  await expect(box).toContainText("The website last connected on");
  await expect(box).toContainText("0 requests are waiting there.");
  await box.getByRole("button", { name: "Turn on" }).click();
  await expect(box.getByRole("alert")).toContainText("Write first who helps people");
  await expect(box.getByLabel("What people see if they need help")).toBeFocused();
  expect(await pileCalls(page, "save-records-website")).toHaveLength(0);

  await box.getByLabel("What people see if they need help").fill(HELP_TEXT);
  await setPile(page, `pile.flags.delayNext["save-records-website"] = [200];`);
  await box.getByRole("button", { name: "Turn on" }).dblclick();
  await expect(box).toContainText("On, but the website does not know it yet.");
  expect(await pileCalls(page, "save-records-website")).toEqual([{ on: true, contact: HELP_TEXT, version: 0 }]);
  // The pump tells the website. The screen sees it by itself.
  await setPile(page, `pile.db.connection.told_open = true;`);
  await expect(box).toContainText("People can send records requests on the town website.", { timeout: 12_000 });
  const reads = (await pileCalls(page, "get-records-website-connection")).length;
  await page.waitForTimeout(5600);
  expect((await pileCalls(page, "get-records-website-connection")).length, "nothing left to wait for").toBe(reads);

  // Turning off never publishes words that are only half written.
  await box.getByLabel("What people see if they need help").fill("Half wri");
  await box.getByRole("button", { name: "Turn off" }).click();
  await expect(box).toContainText("Off, but the website does not know it yet.");
  expect((await pileCalls(page, "save-records-website")).at(-1)).toEqual({ on: false, contact: HELP_TEXT, version: 1 });
  await expect(box.getByLabel("What people see if they need help")).toHaveValue("Half wri");
  await setPile(page, `pile.db.connection.told_open = false;`);
  await box.getByRole("button", { name: "Look again" }).click();
  await expect(box).toContainText("New requests are closed on the website. People can still open the requests they already sent.");
});

test("town website: a conflict keeps the typing, and a lost connection keeps the off switch", async ({ page }) => {
  await boot(page, { settingsOverride: { website: { on: true, contact: "Old words", version: 4 } } });
  await setPile(page, `pile.db.connection.told_open = true;`);
  await openSettings(page);
  const box = townSite(page);
  const field = box.getByLabel("What people see if they need help");
  await expect(field).toHaveValue("Old words");
  await expect(box.getByRole("button", { name: "Save this text" })).toBeDisabled();
  await field.fill("My new words");
  await setPile(page, `pile.db.settings.website = { on: true, contact: "Words of a colleague", version: 5 };`);
  await box.getByRole("button", { name: "Save this text" }).click();
  await expect(box.getByRole("alert")).toContainText("changed by someone else");
  await expect(field).toHaveValue("My new words");
  await box.getByRole("button", { name: "Reload" }).click();
  await expect(field).toHaveValue("My new words");
  await box.getByRole("button", { name: "Save this text" }).click();
  await expect(box).toContainText("Saved. The website shows this text");
  expect((await pileCalls(page, "save-records-website")).at(-1)).toEqual({ on: true, contact: "My new words", version: 5 });

  await setPile(page, `Object.assign(pile.db.connection, { answers_now: false, unreadable: 1, stuck: 2, waiting: 3, oldest_waiting_at: "2027-08-31T08:00:00-06:00" });`);
  await box.getByRole("button", { name: "Look again" }).click();
  await expect(box).toContainText("It does not answer now.");
  await expect(box).toContainText("3 requests are waiting there, as far as Townlight knows.");
  await expect(box).toContainText("1 message on the website could not be read.");
  await expect(box).toContainText("2 messages from the website failed for more than an hour.");
  await setPile(page, `Object.assign(pile.db.connection, { connected: false, problem: "Made-up reason." });`);
  await box.getByRole("button", { name: "Look again" }).click();
  await expect(box).toContainText("This PC is not connected to a town website.");
  await box.getByRole("button", { name: "Turn off" }).click();
  expect((await pileCalls(page, "save-records-website")).at(-1)).toMatchObject({ on: false });
});

test("the line above the list: new requests, and the ones where the person answered", async ({ page }) => {
  await boot(page);
  await expect(page.locator("[data-pile-website-line]")).toHaveText("");
  await setSite(page, IDS.R2, [], { wrote_back: true });
  await setPile(page, `pile.db.settings.website.on = true; pile.db.newSinceYesterday = 37;`);
  await page.locator("[data-pile-stat='needs_look']").click();
  const line = page.locator("[data-pile-website-line]");
  await expect(line).toContainText("From the website since yesterday: 37 new.");
  const show = line.getByRole("button", { name: "In 1 request the person answered your question." });
  await show.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("[data-pile-list] [data-pile-open-request]")).toHaveCount(1);
  await expect(page.locator(`[data-pile-list] [data-pile-open-request="${IDS.R2}"]`)).toBeVisible();
  expect((await pileCalls(page, "list-pile-requests")).at(-1)).toMatchObject({ view: "answered_you" });
  await expect(show).toBeFocused();
  await expect(show).toHaveAttribute("aria-pressed", "true");
});

test("one website request before its answer: the source, what the requester sees, and nothing to tick", async ({ page }) => {
  await boot(page);
  await setSite(page, IDS.R1);
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await expect(page.locator("[data-pile-panel]")).toContainText("Sent on the town website, Mon, Aug 30, 2027");
  await expect(box.getByRole("heading", { name: "Requester's private page" })).toBeVisible();
  await expect(box).toContainText("your questions and messages word for word. They do not see searches, exemption notes, names of staff or draft text.");
  await expect(box).toContainText("Answer this request first. After that you can put the answer on the private page.");
  await expect(box.getByRole("checkbox")).toHaveCount(0);
  await expect(putButton(page)).toHaveCount(0);
  // Another request has no such box.
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await expect(siteBox(page)).toHaveCount(0);
});

test("put on the page: every box is empty, the button names the exact number, and only the ticked things go", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1, [siteCopy(), OTHER_COPY, siteCopy({ copy_id: "88888888-8888-4888-8888-888888888803", title: "Big film", file_name: "film.mp4", can_put: false, why_not: "This file is over 100 MB. Give it to the requester another way." })]);
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await expect(box.getByRole("checkbox")).toHaveCount(3);
  for (const tick of await box.getByRole("checkbox").all()) await expect(tick).not.toBeChecked();
  await expect(box).toContainText("Here is the road plan.");
  await expect(box).toContainText("Road map · 2.0 KB · redacted copy");
  await expect(box).toContainText("This file is over 100 MB. Give it to the requester another way.");
  await expect(putButton(page)).toHaveText("Put on the page");
  await expect(putButton(page)).toBeDisabled();
  await expect(box).toContainText("Townlight cannot remove what the requester already saved.");

  await tickOf(page, "road-plan.pdf").check();
  await expect(putButton(page)).toHaveText("Put 1 file on the page");
  await tickOf(page, "The answer").check();
  await expect(tickOf(page, "The answer")).toBeFocused();
  await expect(putButton(page)).toHaveText("Put 1 file and the answer on the page");
  await tickOf(page, "road-map.pdf").check();
  await expect(putButton(page)).toHaveText("Put 2 files and the answer on the page");
  await tickOf(page, "road-map.pdf").uncheck();
  await box.getByLabel("The requester can get these things for").selectOption("60");
  await setPile(page, `pile.flags.delayNext["put-on-private-page"] = [300];`);
  await putButton(page).dblclick();
  await expect(box).toContainText("1 file and the answer are on the page. The requester is not told by email. Tell them in your usual way.");
  const calls = await pileCalls(page, "put-on-private-page");
  expect(calls).toHaveLength(1);
  expect(calls[0]).toMatchObject({ id: IDS.R1, answer: true, copy_ids: [COPY], days: 60 });
  await expect(box).toContainText("On the page since Wed, Sep 1, 2027");
  await expect(box).toContainText("Not opened yet.");
  await expect(page.locator("[data-pile-live]")).toContainText("are on the page");
  // What is on the page cannot be ticked again. The other file is still not ticked.
  await expect(box.getByRole("checkbox")).toHaveCount(1);
  await expect(tickOf(page, "road-map.pdf")).not.toBeChecked();
  // Another request and back: every box is empty again.
  await tickOf(page, "road-map.pdf").check();
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await openRequest(page, IDS.R1);
  await expect(tickOf(page, "road-map.pdf")).not.toBeChecked();
  await expect(putButton(page)).toBeDisabled();
});

test("ticks go away when the facts change, after a conflict, and when the result is not sure", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1);
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await tickOf(page, "road-plan.pdf").check();
  await tickOf(page, "road-map.pdf").check();
  // Someone else changed the request: nothing is ticked after it, and nothing went out.
  await setPile(page, `pile.db.sites["${IDS.R1}"].copies[0].file_name = "another.pdf"; pile.db.items.find((item) => item.id === "${IDS.R1}").version += 1;`);
  await putButton(page).click();
  await expect(box.getByRole("alert")).toContainText("Someone else changed this request. Look at it again.");
  await expect(putButton(page)).toBeDisabled();
  await box.getByRole("button", { name: "Look again" }).click();
  await expect(tickOf(page, "another.pdf")).not.toBeChecked();
  await expect(tickOf(page, "road-map.pdf")).not.toBeChecked();

  // The answer of the service is lost: Townlight does not say that it worked, and does not send it again.
  await tickOf(page, "road-map.pdf").check();
  await setPile(page, `pile.flags.losePut = true;`);
  await putButton(page).click();
  await expect(box.getByRole("alert")).toContainText("Townlight could not confirm the result.");
  await box.getByRole("button", { name: "Look again" }).click();
  await expect(box).toContainText("On the page since");
  expect(await pileCalls(page, "put-on-private-page")).toHaveLength(2);

  // The page holds something else than what was ticked: that is not a success.
  await setPile(page, `pile.flags.losePut = false; pile.flags.putOther = true;`);
  await tickOf(page, "The answer").check();
  await putButton(page).click();
  await expect(box.getByRole("alert")).toContainText("Townlight could not confirm the result.");
  await expect(box).not.toContainText("The answer is on the page.");
});

test("a tick is for the file that was on the screen: another file under it needs a new tick", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1);
  await openRequest(page, IDS.R1);
  await tickOf(page, "road-plan.pdf").check();
  await tickOf(page, "road-map.pdf").check();
  await setPile(page, `pile.db.sites["${IDS.R1}"].copies[0].size_bytes = 9999;`);
  // Another box reads the request again.
  await audience(page, "Do not offer this copy any more", "Road map").click();
  await reuseBox(page).getByLabel("Why must this copy not be offered any more?").fill("Made-up reason.");
  await audience(page, "Do not offer this copy any more", "Road map").click();
  await expect(siteBox(page)).toContainText("Something changed, so a tick is cleared. Look again, then tick again.");
  await expect(tickOf(page, "road-plan.pdf")).not.toBeChecked();
});

test("take back a file: a reason, the truth about saved files, the letter that stays, and the copy for everybody", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1, undefined, { releases: [LETTER, release(2, { first_sent_at: "2027-08-31T12:00:00-06:00" })] });
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await expect(box).toContainText("Sent to the requester's page on Tue, Aug 31, 2027");
  await box.getByRole("button", { name: "Take back: road-plan.pdf" }).click();
  const reason = box.getByLabel("Why do you take this back?");
  await expect(reason).toBeFocused();
  await expect(box).toContainText("New downloads stop now. A copy already on the website is closed within 15 minutes. If the requester already saved the file, Townlight cannot remove it.");
  await expect(box.getByRole("button", { name: "Take back now: road-plan.pdf" })).toBeDisabled();
  await reason.fill("Wrong map");
  // Another request opens: the reason is not lost, and it does not show there.
  await openRequest(page, IDS.R3);
  await expect(page.locator("[data-pile-view]")).toContainText("Your reason for taking back “road-plan.pdf” in REQ-2027-0001 is not saved.");
  await openRequest(page, IDS.R1);
  await expect(reason).toHaveValue("Wrong map");
  await box.getByRole("button", { name: "Take back now: road-plan.pdf" }).dblclick();
  await expect(box).toContainText("Taken back on Wed, Sep 1, 2027");
  await expect(box).toContainText("by Dana Lee. Reason: Wrong map");
  expect(await pileCalls(page, "take-back-from-private-page")).toEqual([{ id: IDS.R1, release_id: release(2).id, reason: "Wrong map" }]);
  await expect(page.locator("[data-pile-view]")).not.toContainText("Not saved.");

  // The letter can still name the file.
  await expect(box).toContainText("The answer letter is still on the page. It can still name this file. Read it, and take it back too if it does.");
  await box.getByRole("button", { name: "Take back the answer too" }).click();
  await expect(reason).toBeFocused();
  await expect(box).toContainText("The requester can have read or saved it already. Townlight cannot undo that.");
  await reason.fill("It names the wrong map");
  await box.getByRole("button", { name: "Take back now: The answer" }).click();
  await expect(box).not.toContainText("The answer letter is still on the page.");

  // Wrong for everybody: the existing form opens. Nothing happens by itself.
  await expect(box).toContainText("Is this copy wrong for everybody?");
  await box.getByRole("button", { name: "Do not offer this copy any more: road-plan.pdf" }).click();
  await expect(reuseBox(page).getByLabel("Why must this copy not be offered any more?")).toBeFocused();
  expect(await pileCalls(page, "save-copy-audience")).toHaveLength(0);
});

test("states of the page: over, stopped, and a file that another decision took away", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1, undefined, {
    releases: [
      release(1, { state: "over", file_name: "old.pdf", copy_id: "88888888-8888-4888-8888-888888888809" }),
      release(2, { state: "stopped", why_stopped: "The file on this PC is missing.", copy_id: COPY2, file_name: "road-map.pdf" }),
      release(3),
    ],
  });
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await expect(box).toContainText("The requester cannot get it there any more.");
  await expect(box).toContainText("The file on this PC is missing.");
  await expect(box.getByRole("button", { name: "Take back: road-map.pdf" })).toBeVisible();
  await expect(box.getByRole("button", { name: "Take back: old.pdf" })).toHaveCount(0);
  // Only the answer is left to tick. Both files have their place on the page.
  await expect(box.getByRole("checkbox")).toHaveCount(1);
  await audience(page, "Do not offer this copy any more", "Road plan 2026").click();
  await reuseBox(page).getByLabel("Why must this copy not be offered any more?").fill("A name was not blacked out.");
  await audience(page, "Do not offer this copy any more", "Road plan 2026").click();
  await expect(box).toContainText("Reason: A name was not blacked out.");
});

const TOKEN_WORD = "made-up-token";
/** The secret is nowhere: not on the screen, not in the page, not in the saved places of the browser. */
const linkIsGone = async (page: Page) => {
  expect(await onScreen(page, TOKEN_WORD)).toBe(false);
  expect(
    await page.evaluate(
      (word) =>
        document.documentElement.outerHTML.includes(word) || JSON.stringify({ ...localStorage }).includes(word) || JSON.stringify({ ...sessionStorage }).includes(word) || location.href.includes(word),
      TOKEN_WORD,
    ),
  ).toBe(false);
};

test("a new private link is shown once: copy, print one sheet, hide", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await boot(page);
  await setSite(page, IDS.R1);
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await expect(box).toContainText("Use this when the requester lost the link. Check first that you are talking to the requester. The old link stops working.");
  await setPile(page, `pile.flags.delayNext["make-new-private-link"] = [200];`);
  await box.getByRole("button", { name: "Make a new private link" }).dblclick();
  const field = box.getByLabel("New private link", { exact: true });
  await expect(field).toHaveValue(/^https:\/\/town\.example\/records-requests\/private\/made-up-token-1x+\/$/);
  await expect(field).toBeFocused();
  await expect(field).toHaveAttribute("readonly", "");
  expect(await pileCalls(page, "make-new-private-link")).toHaveLength(1);
  // It is a value of the field. No box of the page holds it as text, and no message says it.
  expect(await page.evaluate((word) => document.documentElement.outerHTML.includes(word), TOKEN_WORD)).toBe(false);
  await expect(page.locator("[data-pile-live]")).not.toContainText(TOKEN_WORD);
  await box.getByRole("button", { name: "Copy", exact: true }).click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(await field.inputValue());
  await expect(box).toContainText("The link is copied.");

  // The print sheet holds the link and nothing else of the screen.
  await page.evaluate(() => { (window as any).print = () => { (window as any).__sheet = Array.from(document.body.children).filter((el) => !el.matches(".pile-site-print")).length ? document.querySelector(".pile-site-print")!.textContent : ""; }; });
  await box.getByRole("button", { name: "Print" }).click();
  const sheet = await page.evaluate(() => (window as any).__sheet);
  expect(sheet).toContain(await field.inputValue());
  expect(sheet).toContain("REQ-2027-0001");
  expect(sheet).not.toContain("Avery");
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".pile-site-print")).toBeVisible();
  await expect(page.locator("[data-pile-view]")).toBeHidden();
  await page.emulateMedia({ media: null });
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
  await expect(page.locator(".pile-site-print")).toHaveCount(0);

  await box.getByRole("button", { name: "I gave it to the requester. Hide it." }).click();
  await expect(field).toHaveCount(0);
  await linkIsGone(page);
  await expect(box).toContainText("The link was last changed on Wed, Sep 1, 2027");
  expect(JSON.stringify(await page.evaluate(() => (window as any).__pile.calls))).not.toContain(TOKEN_WORD);
});

for (const way of ["another request", "a pile", "close the panel", "another tab", "another area", "IT/Admin", "Audit Trail", "Resident/Public", "Sign Out"] as const) {
  for (const when of ["shown", "still on its way"] as const) {
    test(`a new link that is ${when}: ${way} takes it away for good`, async ({ page }) => {
      await boot(page);
      page.on("dialog", (dialog) => void dialog.accept());
      await setSite(page, IDS.R1);
      await openRequest(page, IDS.R1);
      const make = siteBox(page).getByRole("button", { name: "Make a new private link" });
      if (when === "shown") {
        await make.click();
        await expect(siteBox(page).getByLabel("New private link", { exact: true })).toHaveValue(/made-up-token/);
        await siteBox(page).getByRole("button", { name: "Print" }).evaluate((el) => { (window as any).print = () => {}; (el as HTMLElement).click(); });
      } else {
        await setPile(page, `pile.flags.delayNext["make-new-private-link"] = [700];`);
        await make.click();
        await expect.poll(async () => (await pileCalls(page, "make-new-private-link")).length).toBe(1);
      }
      const press = (target: any) => target.evaluate((el: HTMLElement) => el.click());
      if (way === "another request") await openRequest(page, IDS.R3);
      if (way === "close the panel") await page.locator("[data-pile-panel]").press("Escape");
      if (way === "another tab") await press(page.getByRole("tab", { name: "Work on one request" }));
      if (way === "another area") await press(page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /System Health/ }));
      if (way === "a pile") await press(page.locator(`[data-pile-list] [data-pile-open-pile="${IDS.P1}"]`).first());
      if (way === "Resident/Public" || way === "IT/Admin") await press(surface(page, way));
      if (way === "Audit Trail") await press(page.getByRole("button", { name: way }));
      if (way === "Sign Out") await press(page.getByRole("button", { name: way }));
      await linkIsGone(page);
      await page.waitForTimeout(when === "shown" ? 100 : 1000);
      await linkIsGone(page);
      if (way === "Resident/Public" || way === "IT/Admin") await press(surface(page, "Staff"));
      if (!["another request", "a pile", "close the panel"].includes(way)) {
        await openRecords(page);
        const tab = page.getByRole("tab", { name: "Request pile" });
        if (await tab.count()) await tab.click();
      }
      await linkIsGone(page);
      if (when === "still on its way" && !["Sign Out", "Resident/Public"].includes(way)) {
        await expect(page.locator("[data-pile-view]")).toContainText("A new private link for REQ-2027-0001 was made, but you left before it was shown.");
      }
      if (way === "Sign Out") await expect(page.locator("[data-pile-view]")).not.toContainText("A new private link");
      await openRequest(page, IDS.R1);
      await expect(siteBox(page).getByRole("button", { name: "Make a new private link" })).toBeEnabled();
      await linkIsGone(page);
    });
  }
}

test("no address of the website: no new link is made, so the old one still works", async ({ page }) => {
  await boot(page);
  await setSite(page, IDS.R1);
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await expect(box.getByRole("button", { name: "Make a new private link" })).toBeEnabled();
  await setPile(page, `Object.assign(pile.db.connection, { connected: false, origin: "" });`);
  await box.getByRole("button", { name: "Make a new private link" }).click();
  await expect(box.getByRole("alert")).toContainText("The old link still works.");
  expect(await pileCalls(page, "make-new-private-link")).toHaveLength(0);
  // A lost answer: the old link can be gone. The screen says so.
  await setPile(page, `Object.assign(pile.db.connection, { connected: true, origin: "https://town.example" }); pile.flags.loseLink = true;`);
  await openRequest(page, IDS.R3);
  await openRequest(page, IDS.R1);
  await openSettings(page);
  await townSite(page).getByRole("button", { name: "Look again" }).click();
  await expect(box.getByRole("button", { name: "Make a new private link" })).toBeEnabled();
  await box.getByRole("button", { name: "Make a new private link" }).evaluate((el) => (el as HTMLElement).click());
  await expect(box.getByRole("alert")).toContainText("The old link may not work any more. Look again, then make another link.");
});

test("hostile words from the website stay plain text in every website box", async ({ page }) => {
  const evil = `"><img src=x onerror="window.__pwned=1"><script>window.__pwned=1</script>`;
  await boot(page, { settingsOverride: { website: { on: true, contact: evil, version: 1 } } });
  await answeredSite(page, IDS.R1, [siteCopy({ title: evil, file_name: `${evil}.pdf` }), siteCopy({ copy_id: COPY2, can_put: false, why_not: evil, kind: evil })], {
    releases: [release(1, { copy_id: "88888888-8888-4888-8888-888888888809", file_name: evil, state: "stopped", why_stopped: evil, put_by: evil }), release(2, { copy_id: null, file_name: evil, state: "taken_back", taken_back_by: evil, taken_back_at: "2027-08-31T09:00:00-06:00", reason: evil })],
    link_changed_at: "2027-08-31T09:00:00-06:00", link_changed_by: evil,
  });
  await setPile(page, `pile.db.answers["${IDS.R1}"].draft = ${JSON.stringify(evil)};
    pile.db.connection.problem = ${JSON.stringify(evil)}; pile.db.connection.connected = false;`);
  await openSettings(page);
  await expect(townSite(page)).toContainText(evil);
  await expect(townSite(page).getByLabel("What people see if they need help")).toHaveValue(evil);
  await openRequest(page, IDS.R1);
  await expect(siteBox(page).locator("#pile-site-answer-text")).toHaveText(evil);
  await expect(siteBox(page)).toContainText(`by ${evil}`);
  for (const box of [siteBox(page), townSite(page)]) await expect(box.locator("img, script, a")).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__pwned)).toBeUndefined();
});

test("keyboard only: tick, put on the page and take back", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1);
  await openRequest(page, IDS.R1);
  await tickOf(page, "road-plan.pdf").focus();
  await page.keyboard.press("Space");
  await expect(tickOf(page, "road-plan.pdf")).toBeChecked();
  await expect(tickOf(page, "road-plan.pdf")).toBeFocused();
  for (let n = 0; n < 6 && !(await putButton(page).evaluate((el) => el === document.activeElement)); n += 1) await page.keyboard.press("Tab");
  await expect(putButton(page)).toBeFocused();
  // A key that stays down presses once.
  await page.keyboard.down("Enter");
  for (let n = 0; n < 5; n += 1) await page.keyboard.down("Enter");
  await page.keyboard.up("Enter");
  await expect(siteBox(page).getByRole("heading", { name: "road-plan.pdf" })).toBeFocused();
  expect(await pileCalls(page, "put-on-private-page")).toHaveLength(1);
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(siteBox(page).getByLabel("Why do you take this back?")).toBeFocused();
  await page.keyboard.type("Wrong file");
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(siteBox(page)).toContainText("Reason: Wrong file");
  await expect(siteBox(page).getByRole("heading", { name: "road-plan.pdf" })).toBeFocused();
});

test("a slow answer about the private page never shows under another request", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1);
  await openRequest(page, IDS.R1);
  await tickOf(page, "road-plan.pdf").check();
  await setPile(page, `pile.flags.delayNext["put-on-private-page"] = [500];`);
  await putButton(page).click();
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await expect(page.locator("[data-pile-view]")).toContainText("For REQ-2027-0001: 1 file is on the page.");
  await expect(siteBox(page)).toHaveCount(0);
  await expect(page.locator("#pile-panel-title, [data-pile-panel] h2").first()).toContainText("REQ-2027-0003");
});

const SAME = "This is a made-up note about the file.";

/** The names and kinds of the fields in real answers of the Records service and the pump, from a
 *  run of all parts together. No values. When the service changes, take them again. */
const REAL = JSON.parse(readFileSync(new URL("./records-website-answers.json", import.meta.url), "utf8"));

test("the made-up answers of these tests have the same fields as the real ones", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1, [siteCopy()], { releases: [LETTER, release(2)] });
  const ask = (operation: string, more: any = {}) =>
    page.evaluate(([name, rest]) => (window as any).__TAURI_INTERNALS__.invoke("records_domain_request", { request: { operation: name, ...rest } }), [operation, more] as const);
  const detail: any = await ask("get-pile-request", { id: IDS.R1 });
  const link: any = await ask("make-new-private-link", { id: IDS.R1, version: detail.version });
  const made: Record<string, any> = {
    connection: await ask("get-records-website-connection"),
    "list website": ((await ask("list-pile-requests", { view: "due" })) as any).website,
    "request website": detail.website,
    "settings website": ((await ask("get-pile-settings")) as any).website,
    "new link": { ...link, website: "object" },
  };
  const differs: string[] = [];
  const compare = (real: any, mock: any, where: string): void => {
    if (Array.isArray(real)) return void mock.forEach((item: any) => compare(real[0], item, `${where}[]`));
    if (real && typeof real === "object") {
      const names = [...new Set([...Object.keys(real), ...Object.keys(mock || {})])];
      for (const name of names) {
        if (!(name in real) || !mock || !(name in mock)) differs.push(`${where}.${name}`);
        else compare(real[name], mock[name], `${where}.${name}`);
      }
      return;
    }
    const kind = mock === null ? "null" : typeof mock;
    if (where !== "new link.website" && !String(real).split("|").includes(kind)) differs.push(`${where}: ${kind}, not ${real}`);
  };
  for (const [name, real] of Object.entries(REAL)) compare(real, made[name], name);
  expect(differs).toEqual([]);
});

test("the note of the service stands at the tick box and belongs to it", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1, [siteCopy({ note: SAME }), OTHER_COPY]);
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await expect(box.getByText(SAME, { exact: true })).toHaveCount(1);
  await expect(tickOf(page, "road-plan.pdf")).toHaveAccessibleDescription(/1\.5 KB.*This is a made-up note about the file\./);
  await expect(tickOf(page, "road-map.pdf")).not.toHaveAccessibleDescription(/made-up note/);
  // It stops nothing.
  await tickOf(page, "road-plan.pdf").check();
  await expect(putButton(page)).toHaveText("Put 1 file on the page");
  // It also shows for a file that cannot go out, as plain text.
  await setSite(page, IDS.R1, [siteCopy({ note: "<b>note</b>", can_put: false, why_not: "It is withdrawn." })]);
  await openRequest(page, IDS.R3);
  await openRequest(page, IDS.R1);
  await expect(box).toContainText("<b>note</b>");
  await expect(box).toContainText("It is withdrawn.");
});

test("the settings say only what Townlight knows about the website", async ({ page }) => {
  await boot(page, { settingsOverride: { website: { on: false, contact: HELP_TEXT, version: 1 } } });
  await setPile(page, `pile.db.connection.told_open = null;`);
  await openSettings(page);
  const box = townSite(page);
  const state = box.locator("[data-site-state] .pile-ai-status");
  await expect(state).toHaveText("Off here. Townlight does not know yet if the website has closed new requests.");
  // The box looks again by itself until the website heard it.
  await setPile(page, `pile.db.connection.told_open = false;`);
  await expect(state).toContainText("New requests are closed on the website.", { timeout: 9000 });
  await setPile(page, `pile.db.connection.told_open = null;`);
  await box.getByRole("button", { name: "Turn on" }).click();
  await expect(state).toHaveText("On here. Townlight does not know yet if the website takes new requests.");
  await setPile(page, `pile.db.connection.told_open = false;`);
  await box.getByRole("button", { name: "Look again" }).click();
  await expect(state).toHaveText("On, but the website does not know it yet. Townlight tells it when it answers.");
  // Not connected: the same neutral words, because the website can still be open or closed.
  await setPile(page, `Object.assign(pile.db.connection, { connected: false, problem: "No address is set.", told_open: null });`);
  await box.getByRole("button", { name: "Look again" }).click();
  await expect(state).toHaveText("On here. Townlight does not know yet if the website takes new requests.");
  await box.getByRole("button", { name: "Turn off" }).click();
  await expect(state).toHaveText("Off here. Townlight does not know yet if the website has closed new requests.");
});

test("after a restore the website stays off until a person says that the check is done", async ({ page }) => {
  await boot(page, { settingsOverride: { website: { on: true, contact: HELP_TEXT, version: 1 } } });
  await setPile(page, `Object.assign(pile.db.connection, { connected: false, paused: true, origin: "", problem: "Off after a restore.", told_open: null });`);
  await openSettings(page);
  const box = townSite(page);
  await expect(box).toContainText("The website connection is off, because a backup was restored on this PC.");
  await expect(box).toContainText("Take back each answer or file that came back.");
  await expect(box).not.toContainText("This PC is not connected to a town website.");
  expect(await pileCalls(page, "resume-records-website")).toHaveLength(0);
  await box.getByRole("button", { name: "I checked this. Connect the website again" }).click();
  await expect(box).toContainText("Saved. Townlight connects to the website again.");
  await expect(box.locator("[data-site-paused]")).toHaveCount(0);
  expect(await pileCalls(page, "resume-records-website")).toHaveLength(1);
});

test("a connection that cannot be read: the settings say so and claim nothing about the website", async ({ page }) => {
  await boot(page, { settingsOverride: { website: { on: true, contact: HELP_TEXT, version: 1 } } });
  await setPile(page, `pile.flags.fail["get-records-website-connection"] = "unavailable";`);
  await openSettings(page);
  const box = townSite(page);
  await expect(box).toContainText("Townlight could not read the state of the connection.");
  await expect(box.locator("[data-site-state] .pile-ai-status")).toHaveText("On here. Townlight does not know yet if the website takes new requests.");
  await expect(box).not.toContainText("This PC is not connected to a town website.");
  await expect(box.getByRole("button", { name: "Turn off" })).toBeEnabled();
  await setPile(page, `pile.flags.fail = {}; pile.db.connection.told_open = true;`);
  await box.getByRole("button", { name: "Look again" }).click();
  await expect(box).toContainText("On. People can send records requests on the town website.");
});

test("a Records service without the website part shows no website box and breaks nothing", async ({ page }) => {
  await boot(page);
  await setPile(page, `pile.flags.noWebsite = true; delete pile.db.settings.website; pile.flags.fail["get-records-website-connection"] = "not-found";`);
  await page.locator("[data-pile-stat='needs_look']").click();
  await expect(page.locator("[data-pile-website-line]")).toHaveText("");
  await page.locator("[data-pile-filter]").first().click();
  await openSettings(page);
  await expect(townSite(page)).toContainText("Townlight could not read the state of the connection.");
  await expect(townSite(page).getByRole("button", { name: /Turn on|Turn off|Save this text/ })).toHaveCount(0);
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  await expect(siteBox(page)).toHaveCount(0);
});

test("the help text field stays while a clerk writes in it", async ({ page }) => {
  await boot(page);
  await openSettings(page);
  const field = townSite(page).getByLabel("What people see if they need help");
  await field.focus();
  await setPile(page, `Object.assign(pile.db.connection, { connected: false, problem: "No address is set." });`);
  await townSite(page).locator('[data-site-action="connection"]').evaluate((el) => (el as HTMLElement).click());
  await expect(townSite(page)).toContainText("No address is set.");
  await expect(field).toBeFocused();
  await page.keyboard.type("Records office");
  await expect(field).toHaveValue("Records office");
  await townSite(page).locator('[data-site-action="connection"]').click();
  await expect(townSite(page).getByRole("button", { name: "Look again" })).toBeEnabled();
  await expect(field).toHaveValue("Records office");
});

test("a letter that is stopped gets its own true sentence", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1, undefined, {
    releases: [{ ...LETTER, state: "stopped", why_stopped: "The answer changed." }, release(2)],
  });
  await openRequest(page, IDS.R1);
  const box = siteBox(page);
  await box.getByRole("button", { name: "Take back: road-plan.pdf" }).click();
  await box.getByLabel("Why do you take this back?").fill("Wrong map");
  await box.getByRole("button", { name: "Take back now: road-plan.pdf" }).click();
  await expect(box).toContainText("The answer letter does not go out now, but nobody took it back. It can still name this file. Read it, and take it back too if it does.");
  await expect(box).not.toContainText("The answer letter is still on the page.");
  await expect(page.locator("[data-pile-live]")).not.toContainText("still on the page");
  await expect(box.getByRole("button", { name: "Take back the answer too" })).toBeVisible();
});

test("a copy from an earlier request: the box says where to stop it for everybody", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1, undefined, { releases: [release(2, { state: "taken_back", taken_back_by: "Dana Lee", taken_back_at: "2027-08-31T09:00:00-06:00", reason: "Wrong map" })] });
  await setPile(page, `Object.assign(pile.db.copies["${IDS.R1}"][0], { reused: true, first_number: "REQ-2026-0099", can_offer: false, why_not: "This copy was released before, for an earlier request." });`);
  await openRequest(page, IDS.R1);
  await expect(siteBox(page)).toContainText("To stop this copy for everybody, open request REQ-2026-0099.");
  await expect(siteBox(page).getByRole("button", { name: /Do not offer this copy any more/ })).toHaveCount(0);
});

test("a stop for everybody that nobody confirmed also reads the private page again", async ({ page }) => {
  await boot(page);
  await answeredSite(page, IDS.R1, undefined, { releases: [release(3)] });
  await openRequest(page, IDS.R1);
  await expect(siteBox(page)).toContainText("On the page since");
  await audience(page, "Do not offer this copy any more", "Road plan 2026").click();
  await reuseBox(page).getByLabel("Why must this copy not be offered any more?").fill("A name was not blacked out.");
  await setPile(page, `pile.flags.loseAudience = true;`);
  await audience(page, "Do not offer this copy any more", "Road plan 2026").click();
  await expect(siteBox(page)).toContainText("Reason: A name was not blacked out.");
  await expect(siteBox(page)).not.toContainText("On the page since");
});

test("a message that came after the approval stops the first press on close", async ({ page }) => {
  await boot(page);
  await setSite(page, IDS.R3);
  await openRequest(page, IDS.R3);
  await readWhole(page);
  await answerBox(page).locator('[data-answer-action="save"]').click();
  const close = answerBox(page).getByRole("button", { name: "Mark answered and close" });
  await expect(close).toBeEnabled();
  const said = "The requester sent a message after the letter was approved. Read it before you close the request.";
  await setPile(page, `pile.db.lateWhy = ${JSON.stringify(said)};`);
  await close.click();
  await expect(answerBox(page)).toContainText(said);
  await expect(answerBox(page)).toContainText("The request is not closed. Something changed after you opened it. Read “Why” above the button.");
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
  await expect(close).toBeFocused();
  // The clerk read it. Now the press counts.
  await close.click();
  await expect(answerBox(page)).toContainText("This request is answered and closed.");
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(1);
});

/** The requester writes a message. The Records service gives it in the view of one request. */
const writes = (page: Page, id: string, n: number, body: string, more: any = {}) =>
  setPile(page, `((pile.db.messages ||= {})["${id}"] ||= []).push(${JSON.stringify({
    id: `records-message-${n}`, author: "Casey Muster", author_role: "requester", visibility: "requester thread", body, created_at_unix_seconds: 1819900000 + n * 60, ...more,
  })});`);
const NEW_ONE = "The request is not closed. The requester wrote a new message. Read it above the button.";
const approveSite = async (page: Page, id: string) => {
  await openRequest(page, id);
  await readWhole(page);
  await answerBox(page).locator('[data-answer-action="save"]').click();
  const close = answerBox(page).getByRole("button", { name: "Mark answered and close" });
  await expect(close).toBeEnabled();
  return close;
};

test("each new message stops the close once: also a second one, and one from before the approval", async ({ page }) => {
  await boot(page);
  await setSite(page, IDS.R3);
  await writes(page, IDS.R3, 1, "The answer to your question.");
  await writes(page, IDS.R3, 2, "A note of staff.", { author_role: "staff", visibility: "internal" });
  await openRequest(page, IDS.R3);
  await expect(letterBox(page)).toHaveValue(/Casey Muster/);
  // It comes while the letter is on the screen and nobody approved it yet. So `why` stays the same.
  await writes(page, IDS.R3, 3, "Second message <img src=x>");
  await readWhole(page);
  await answerBox(page).locator('[data-answer-action="save"]').click();
  const box = answerBox(page);
  const close = box.getByRole("button", { name: "Mark answered and close" });
  await expect(close).toBeEnabled();
  await expect(box).toContainText("The answer to your question.");
  await expect(box).not.toContainText("A note of staff.");
  await close.click();
  await expect(box).toContainText(NEW_ONE);
  await expect(box).toContainText("Second message <img src=x>");
  await expect(box.locator("img")).toHaveCount(0);
  await expect(box.getByRole("heading", { name: "New message of the requester" })).toBeFocused();
  // Another one comes while the clerk reads this one.
  await writes(page, IDS.R3, 4, "Third message");
  await close.click();
  await expect(box).toContainText("Third message");
  await expect(box).toContainText(NEW_ONE);
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
  await close.click();
  await expect(box).toContainText("This request is answered and closed.");
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(1);
});

test("a clerk who left during the close sees every message on the way back", async ({ page }) => {
  await boot(page);
  await setSite(page, IDS.R3);
  await writes(page, IDS.R3, 1, "Message one");
  const close = await approveSite(page, IDS.R3);
  await writes(page, IDS.R3, 2, "Message two");
  await writes(page, IDS.R3, 3, "Message three");
  await setPile(page, `pile.flags.delay = { "view": 600 };`);
  await close.click();
  await openRequest(page, IDS.R1);
  await expect(page.locator("body")).toContainText("The requester wrote new messages.");
  await setPile(page, `pile.flags.delay = {};`);
  await openRequest(page, IDS.R3);
  await expect(close).toBeEnabled();
  for (const words of ["Message one", "Message two", "Message three"]) await expect(answerBox(page)).toContainText(words);
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
});

test("messages that cannot be read stop the close; a request without the website asks for none", async ({ page }) => {
  await boot(page);
  await setSite(page, IDS.R3);
  await setPile(page, `pile.flags.fail["view"] = true;`);
  const close = await approveSite(page, IDS.R3);
  await expect(answerBox(page)).toContainText("Townlight could not read the messages of the requester.");
  await close.click();
  await expect(answerBox(page)).toContainText("The service is offline");
  expect(await pileCalls(page, "finish-records-request")).toHaveLength(0);
  // They can be read again: what nobody saw is new.
  await setPile(page, `pile.flags.fail = {};`);
  await writes(page, IDS.R3, 1, "Nobody saw this one.");
  await close.click();
  await expect(answerBox(page)).toContainText("Nobody saw this one.");
  await expect(answerBox(page)).toContainText(NEW_ONE);
  await close.click();
  await expect(answerBox(page)).toContainText("This request is answered and closed.");
  const before = (await pileCalls(page, "view")).length;
  await openRequest(page, IDS.R1);
  await expect(letterBox(page)).toHaveValue(/Avery/);
  expect(await pileCalls(page, "view")).toHaveLength(before);
});

test("direction marks in outside text never turn the words of Townlight around", async ({ page }) => {
  const RLO = "\u202E";
  const turn = `Ari${RLO}fdp.exe`;
  const seen = "Arifdp.exe";
  await boot(page);
  await answeredSite(page, IDS.R1, [siteCopy({ title: `Plan${RLO}x`, file_name: turn })], {
    releases: [release(1, { copy_id: "88888888-8888-4888-8888-888888888809", file_name: turn, state: "taken_back", taken_back_by: turn, taken_back_at: "2027-08-31T09:00:00-06:00", reason: turn })],
    link_changed_at: "2027-08-31T09:00:00-06:00", link_changed_by: turn,
  });
  await setPile(page, `const item = pile.db.items.find((entry) => entry.id === "${IDS.R1}");
    Object.assign(item, { requester: ${JSON.stringify(turn)}, contact: ${JSON.stringify(turn)}, text_start: ${JSON.stringify(turn)} });
    pile.db.details["${IDS.R1}"].source = { kind: "mailbox", name: ${JSON.stringify(turn)}, message_id: ${JSON.stringify(turn)}, attachment_names: [${JSON.stringify(turn)}, "\u05D0\u05D1.pdf"] };`);
  await page.locator("[data-pile-filter='answered']").click();
  await openRequest(page, IDS.R1);
  await expect(siteBox(page)).toContainText(`by ${seen}. Reason: ${seen}`);
  await expect(page.locator("[data-pile-list]")).toContainText(seen);
  await expect(page.locator("[data-pile-panel]")).toContainText(`Message ${seen}`);
  // A name in Hebrew keeps its direction inside its own place.
  await expect(page.locator("[data-pile-panel]")).toContainText("\u2068\u05D0\u05D1.pdf\u2069");
  const left = await page.evaluate(() => {
    const own = new Set(["pile-fulltext", "pile-site-answer-text"]);
    return Array.from(document.querySelectorAll("[data-pile-view] *")).filter((el) => {
      const words = Array.from(el.childNodes).filter((node) => node.nodeType === 3).map((node) => node.nodeValue).join("");
      const names = Array.from(el.attributes).filter((entry) => /^(aria-|title|alt)/.test(entry.name)).map((entry) => entry.value).join("");
      return /[\u202A-\u202E\u2066\u2067]/.test(words + names) && !own.has(el.id);
    }).map((el) => el.outerHTML.slice(0, 160));
  });
  expect(left).toEqual([]);
});

test("the clarification field says that a requester of the website reads the note", async ({ page }) => {
  await boot(page);
  await setWork(page);
  await openWork(page, IDS.R1);
  await expect(workField(page, "clarificationNote")).toHaveAccessibleDescription(/the requester will read this, word for word/);
  await expect(page.locator("body")).not.toContainText("Staff-only notes stay in clarification");
});

test("website boxes: names, 200 percent, a narrow window, no side scroll, and pictures", async ({ browser, baseURL }) => {
  test.setTimeout(120_000);
  for (const [name, viewport, scale] of [
    ["100", { width: 1400, height: 1000 }, 1],
    ["200", { width: 700, height: 500 }, 2],
    ["narrow", { width: 400, height: 800 }, 1],
  ] as const) {
    const context = await browser.newContext({ viewport, deviceScaleFactor: scale });
    const page = await context.newPage();
    await installMock(page);
    await page.goto(baseURL || "http://127.0.0.1:5174");
    await openRecords(page);
    const check = async (shot: string, region: string) => {
      await page.locator(region).first().evaluate((el) => el.scrollIntoView({ block: "start" }));
      const wide = await page.locator("[data-pile-panel], [data-pile-site], [data-pile-website], [data-pile-website-line]").evaluateAll((all) =>
        all.filter((el) => el.scrollWidth > el.clientWidth + 1).length,
      );
      expect(wide, `${shot} ${name}: something is wider than its place`).toBe(0);
      const controls = page.locator("[data-pile-site], [data-pile-website]").locator("button, select, textarea, input");
      const faults = await controls.evaluateAll((all) =>
        all.flatMap((el: any) => {
          const label = (el.getAttribute("aria-label") || el.labels?.[0]?.textContent || el.textContent || "").trim();
          const missing = (el.getAttribute("aria-describedby") || "").split(" ").filter((id: string) => id && !document.getElementById(id));
          const place = el.type === "checkbox" ? el.closest("label") : el;
          return [label ? "" : `no name: ${el.outerHTML}`, missing.length ? `no description: ${missing}` : "", place.getBoundingClientRect().height < 24 ? `too small: ${label}` : ""].filter(Boolean);
        }),
      );
      expect(faults, `${shot} ${name}`).toEqual([]);
      const ids = await page.locator("[data-pile-view] [id], [data-pile-panel] [id]").evaluateAll((all) => Array.from(new Set(all)).map((el) => el.id));
      expect(new Set(ids).size, `${shot} ${name}: an id is there twice`).toBe(ids.length);
      if (process.env.PILE_SHOTS) {
        mkdirSync(SHOTS, { recursive: true });
        await page.screenshot({ path: `${SHOTS}/website-${shot}-${name}.png` });
      }
    };
    await setPile(page, `Object.assign(pile.db.connection, { connected: false, problem: "The address of the website is not set on this PC." });`);
    await openSettings(page);
    await expect(townSite(page)).toContainText("not connected");
    await check("1-settings-not-connected", "[data-pile-site]");
    await setPile(page, `Object.assign(pile.db.connection, { connected: true });`);
    await townSite(page).getByRole("button", { name: "Look again" }).click();
    await expect(townSite(page).getByRole("button", { name: "Turn on" })).toBeEnabled();
    await townSite(page).getByLabel("What people see if they need help").fill(HELP_TEXT);
    await check("2-settings-off", "[data-pile-site]");
    await setSite(page, IDS.R2, [], { wrote_back: true });
    await setPile(page, `Object.assign(pile.db.connection, { told_open: true, waiting: 2, oldest_waiting_at: "2027-08-31T08:00:00-06:00", unreadable: 1 }); pile.db.newSinceYesterday = 37;`);
    await townSite(page).getByRole("button", { name: "Turn on" }).click();
    await expect(townSite(page)).toContainText("People can send records requests");
    await expect(townSite(page)).toContainText("2 requests are waiting");
    await check("3-settings-on", "[data-pile-site]");
    await setPile(page, `pile.db.connection.told_open = null;`);
    await townSite(page).getByRole("button", { name: "Look again" }).click();
    await expect(townSite(page)).toContainText("On here. Townlight does not know yet");
    await check("3b-settings-not-known", "[data-pile-site]");
    await openSettings(page);
    await expect(page.locator("[data-pile-website-line]")).toContainText("37 new");
    await check("4-line", "[data-pile-website-line]");
    await page.locator("[data-pile-website-view]").click();
    await expect(page.locator("[data-pile-list] [data-pile-open-request]")).toHaveCount(1);
    await check("4b-answered-you", "[data-pile-website-line]");
    await page.locator('[data-pile-filter="due"]').click();
    await expect(page.locator(`[data-pile-open-request="${IDS.R1}"]`)).toBeVisible();
    await openRequest(page, IDS.R2);
    await expect(siteBox(page)).toContainText("Answer this request first");
    await check("5-source", "[data-pile-panel] :text('Sent on the town website')");
    await check("6-not-answered", "[data-pile-website]");
    await answeredSite(page, IDS.R1, [siteCopy({ note: SAME }), OTHER_COPY]);
    await openRequest(page, IDS.R1);
    await expect(putButton(page)).toBeDisabled();
    await expect(siteBox(page)).toContainText(SAME);
    await check("7-empty", "[data-pile-website]");
    await tickOf(page, "The answer").check();
    await tickOf(page, "road-plan.pdf").check();
    await tickOf(page, "road-map.pdf").check();
    await check("8-ticked", "[data-pile-website] .pile-site-put");
    await check("9-button", "#pile-site-days");
    await putButton(page).click();
    await expect(siteBox(page)).toContainText("2 files and the answer are on the page.");
    await check("10-on-the-page", "#pile-site-list-heading");
    await siteBox(page).getByRole("button", { name: "Take back: road-plan.pdf" }).click();
    await siteBox(page).getByLabel("Why do you take this back?").fill("Wrong map");
    await check("11-take-back", "[data-pile-website] h5:text('road-plan.pdf')");
    await siteBox(page).getByRole("button", { name: "Take back now: road-plan.pdf" }).click();
    await expect(siteBox(page)).toContainText("Is this copy wrong for everybody?");
    await check("12-taken-back", "[data-pile-website] h5:text('road-plan.pdf')");
    await check("13-link", "#pile-site-link-heading");
    await siteBox(page).getByRole("button", { name: "Make a new private link" }).click();
    await expect(siteBox(page).getByLabel("New private link", { exact: true })).toHaveValue(/made-up/);
    await check("14-new-link", "#pile-site-link-heading");
    // The letter is stopped, and the copy came from an earlier request.
    await setPile(page, `Object.assign(pile.db.sites["${IDS.R1}"].releases.find((entry) => entry.kind === "answer"), { state: "stopped", why_stopped: "The answer changed after a person approved it." });
      Object.assign(pile.db.copies["${IDS.R1}"][0], { reused: true, stopped: false, first_number: "REQ-2026-0099" });`);
    await openRequest(page, IDS.R2);
    await openRequest(page, IDS.R1);
    await expect(siteBox(page)).toContainText("The answer letter does not go out now");
    await expect(siteBox(page)).toContainText("open request REQ-2026-0099.");
    await check("15-letter-stopped", "[data-pile-website] h5:text('road-plan.pdf')");
    await setSite(page, IDS.R3);
    await openRequest(page, IDS.R3);
    await readWhole(page);
    await answerBox(page).locator('[data-answer-action="save"]').click();
    await expect(answerBox(page).getByRole("button", { name: "Mark answered and close" })).toBeEnabled();
    await setPile(page, `pile.db.lateWhy = "The requester sent a message after the letter was approved. Read it before you close the request.";`);
    await writes(page, IDS.R3, 1, "One more thing: only the signed plan. ".repeat(8));
    await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
    await expect(answerBox(page)).toContainText(NEW_ONE);
    await check("16-late-message", '[data-answer-action="copy-letter"]');
    await writes(page, IDS.R3, 2, "And the map, please.");
    await answerBox(page).getByRole("button", { name: "Mark answered and close" }).click();
    await expect(answerBox(page)).toContainText("Earlier message of the requester");
    await check("17-second-message", '[data-answer-action="copy-letter"]');
    await setPile(page, `pile.flags.fail["view"] = true;`);
    await openRequest(page, IDS.R1);
    await openRequest(page, IDS.R3);
    await expect(answerBox(page)).toContainText("could not read the messages");
    await check("18-messages-unread", '[data-answer-action="copy-letter"]');
    await setPile(page, `pile.flags.fail = {};`);
    await context.close();
  }
});

// ---- Paged Records routes: lists, on-demand detail, search, audit, fallback ----

test("the Records app reads the paged routes and never asks for the full Records state", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  const calls = await page.evaluate(() =>
    (window as any).__pile.calls.map((call: any) => ({ command: call.command, operation: call.operation })),
  );
  const operations = calls.map((call: any) => call.operation);
  expect(operations).toContain("requests-page");
  expect(operations).toContain("notifications-page");
  expect(operations).toContain("publications-page");
  expect(operations).toContain("audit-page");
  expect(operations).toContain("request-view");
  expect(operations).not.toContain("state");
  expect(Array.from(new Set(calls.map((call: any) => call.command)))).toEqual(["records_domain_request"]);
});

test("the Work on one request list loads requests 50 at a time and shows older ones on request", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    const base = pile.db.work.records_requests[0];
    pile.db.work.records_requests = Array.from({ length: 60 }, (_, index) => {
      const number = String(index + 1).padStart(2, "0");
      return {
        ...base,
        id: `66666666-6666-4666-8666-${String(index + 1).padStart(12, "0")}`,
        request_id: `66666666-6666-4666-8666-${String(index + 1).padStart(12, "0")}`,
        requester: `Requester ${number}`,
        created_at_unix_seconds: 100 + index,
        updated_at_unix_seconds: 100 + index,
      };
    });
  });
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Home/ }).click();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await page.getByRole("tab", { name: "Work on one request" }).click();
  const list = page.locator("#records-panel-work section.workflow-list:not([aria-label])");
  await expect(list.locator(".workflow-record")).toHaveCount(50);
  await expect(list).toContainText("Showing 50 of 60 requests.");
  const older = list.getByRole("button", { name: "Show older requests" });
  await expect(older).toBeVisible();
  await older.click();
  await expect(list.locator(".workflow-record")).toHaveCount(60);
  await expect(list).toContainText("Showing 60 of 60 requests.");
  await expect(list.getByRole("button", { name: "Show older requests" })).toHaveCount(0);
  const pages = await pileCalls(page, "requests-page");
  expect(pages[pages.length - 1]).toEqual({ limit: 50, cursor: "offset_50" });
});

test("request summaries open their full detail only when needed", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.evaluate((ids) => {
    const pile = (window as any).__pile;
    const base = pile.db.work.records_requests[0];
    const doc = (id: string, title: string) => ({
      id,
      attachment_id: `att-${id}`,
      title,
      citation: "Resolution 2027-10",
      status: "released",
      sha256: "a".repeat(64),
    });
    const first = {
      ...base,
      id: ids.R1,
      request_id: ids.R1,
      requester: "First Request",
      created_at_unix_seconds: 1,
      documents: [doc("doc-1", "Road map"), doc("doc-2", "Road plan")],
    };
    const second = {
      ...base,
      id: "77777777-7777-4777-8777-777777777703",
      request_id: "77777777-7777-4777-8777-777777777703",
      requester: "Second Request",
      created_at_unix_seconds: 999,
      documents: [doc("doc-3", "Budget memo")],
    };
    pile.db.work.records_requests = [first, second];
  }, IDS);
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Home/ }).click();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await page.getByRole("tab", { name: "Work on one request" }).click();
  const list = page.locator("#records-panel-work section.workflow-list:not([aria-label])");
  const newer = list.locator(".workflow-record").filter({ hasText: "Second Request" });
  const older = list.locator(".workflow-record").filter({ hasText: "First Request" });
  await expect(newer).toContainText("Request Documents");
  await expect(newer).toContainText("Budget memo");
  await expect(older).toContainText("2 documents -");
  await expect(older).not.toContainText("Request Documents");
  const viewsBefore = (await pileCalls(page, "request-view")).filter((entry: any) => entry.request_id === IDS.R1).length;
  await older.getByRole("button", { name: "Work On This" }).click();
  await expect(older).toContainText("Request Documents");
  await expect(older).toContainText("Road map");
  await expect(older).toContainText("Selected for actions");
  await expect(page.getByLabel("Release document")).toHaveValue("doc-1");
  await expect
    .poll(async () => (await pileCalls(page, "request-view")).filter((entry: any) => entry.request_id === IDS.R1).length)
    .toBe(viewsBefore + 1);
});

test("the notification outbox loads 50 at a time and shows older notifications on request", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.db.work.notification_events = Array.from({ length: 55 }, (_, index) => {
      const number = String(index + 1).padStart(2, "0");
      return {
        id: `notif-${number}`,
        notification_id: `notif-${number}`,
        module_id: "townlight_records",
        record_id: "REQ-2027-0001",
        subject: `Notice ${number}`,
        body: `Body of notice ${number}.`,
        audience: "Requester",
        channel: "email",
        status: "queued",
        created_at_unix_seconds: 100 + index,
        sent_at_unix_seconds: null,
      };
    });
  });
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Home/ }).click();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await page.getByRole("tab", { name: "Work on one request" }).click();
  const outbox = page.locator('#records-panel-work section[aria-label="Records notification outbox"]');
  await expect(outbox.locator(".workflow-record")).toHaveCount(50);
  await expect(outbox).toContainText("Showing 50 of 55 notifications.");
  const older = outbox.getByRole("button", { name: "Show older notifications" });
  await expect(older).toBeVisible();
  await older.click();
  await expect(outbox.locator(".workflow-record")).toHaveCount(55);
  await expect(outbox).toContainText("Showing 55 of 55 notifications.");
  await expect(outbox.getByRole("button", { name: "Show older notifications" })).toHaveCount(0);
  const pages = await pileCalls(page, "notifications-page");
  expect(pages[pages.length - 1]).toEqual({ limit: 50, cursor: "offset_50" });
});

test("the audit drawer loads 50 publications and 50 workflow actions at a time", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.db.work.publication_events = Array.from({ length: 52 }, (_, index) => {
      const number = String(index + 1).padStart(2, "0");
      return {
        id: `pub-${number}`,
        source_module: "townlight_records",
        record_type: "records_request",
        source_record_id: `REQ-${number}`,
        payload_hash: number.repeat(16),
        published_at_unix_seconds: 100 + index,
        retracted_at_unix_seconds: null,
        created_at_unix_seconds: 100 + index,
      };
    });
    pile.db.work.audit_entries = Array.from({ length: 55 }, (_, index) => {
      const number = String(index + 1).padStart(2, "0");
      return {
        id: `aud-${number}`,
        module_id: "townlight_records",
        action: `Action ${number}`,
        summary: `Summary ${number}`,
        created_at_unix_seconds: 100 + index,
        entry_hash: number.repeat(16),
        previous_hash: "0".repeat(16),
      };
    });
  });
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Home/ }).click();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.locator("#audit-toggle").click();
  const drawer = page.locator(".audit-drawer");
  await expect(drawer).toContainText("Showing 50 of 52 publications.");
  await expect(drawer).toContainText("Showing 50 of 55 workflow actions.");
  await drawer.getByRole("button", { name: "Show older publications" }).click();
  await expect(drawer).toContainText("Showing 52 of 52 publications.");
  await expect(drawer.getByRole("button", { name: "Show older publications" })).toHaveCount(0);
  await drawer.getByRole("button", { name: "Show older workflow actions" }).click();
  await expect(drawer).toContainText("Showing 55 of 55 workflow actions.");
  await expect(drawer.getByRole("button", { name: "Show older workflow actions" })).toHaveCount(0);
  const pubPages = await pileCalls(page, "publications-page");
  expect(pubPages[pubPages.length - 1]).toEqual({ limit: 50, cursor: "offset_50" });
  const auditPages = await pileCalls(page, "audit-page");
  expect(auditPages[auditPages.length - 1]).toEqual({ limit: 50, cursor: "offset_50" });
});

test("search loads 25 results at a time from the Records search route and shows more on request", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    const base = pile.db.work.records_requests[0];
    pile.db.work.records_requests = Array.from({ length: 30 }, (_, index) => {
      const number = String(index + 1).padStart(2, "0");
      return {
        ...base,
        id: `88888888-8888-4888-8888-${String(index + 1).padStart(12, "0")}`,
        request_id: `88888888-8888-4888-8888-${String(index + 1).padStart(12, "0")}`,
        requester: `Searcher ${number}`,
        summary: `Trail maintenance plan number ${number}.`,
        created_at_unix_seconds: 100 + index,
        updated_at_unix_seconds: 100 + index,
      };
    });
  });
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Home/ }).click();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Search City Knowledge/ }).click();
  await page.locator('input[data-work-field="searchQuery"]').fill("trail");
  await page.getByRole("button", { name: "Search Local Data" }).click();
  const results = page.locator("section.workflow-list .workflow-record");
  await expect(results).toHaveCount(25);
  await expect(page.locator("main")).toContainText("Showing 25 of 30 matching records.");
  const more = page.getByRole("button", { name: "Show more search results" });
  await expect(more).toBeVisible();
  await more.click();
  await expect(results).toHaveCount(30);
  await expect(page.locator("main")).toContainText("Showing 30 of 30 matching records.");
  await expect(page.getByRole("button", { name: "Show more search results" })).toHaveCount(0);
  expect(await pileCalls(page, "search-records")).toEqual([
    { q: "trail", limit: 25 },
    { q: "trail", limit: 25, cursor: "offset_25" },
  ]);
});

test("a Records answer too large to load says the service may still be running", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.evaluate(() => {
    const pile = (window as any).__pile;
    pile.flags.failOnce["requests-page"] = true;
    pile.flags.failMessage = "Records returned more data than this client can safely load. No partial state was applied.";
  });
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Home/ }).click();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  const alert = page.locator("section.section-band[role='alert']");
  await expect(alert.getByRole("heading", { name: "Records service is unavailable" })).toBeVisible();
  await expect(alert).toContainText("The Records service may still be running.");
  await expect(alert).toContainText("update Townlight");
  await expect(alert).not.toContainText("Use System Health to start or repair");
  await page.evaluate(() => {
    delete (window as any).__pile.flags.failMessage;
  });
  await alert.getByRole("button", { name: "Retry Records" }).click();
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
});

test("a city host without paged Records routes falls back to the legacy Records state", async ({ page }) => {
  await boot(page);
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.evaluate(() => {
    (window as any).__pile.flags.missingPaged = true;
  });
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Home/ }).click();
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();
  await page.getByRole("tab", { name: "Work on one request" }).click();
  const list = page.locator("#records-panel-work section.workflow-list:not([aria-label])");
  await expect(list.locator(".workflow-record").filter({ hasText: "Avery Example" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Records service is unavailable" })).toHaveCount(0);
  expect((await pileCalls(page, "requests-page")).length).toBeGreaterThan(0);
});
