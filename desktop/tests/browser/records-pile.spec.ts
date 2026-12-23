import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";

const SHOTS = "C:/dev/townlight-build/clerk-pile/shots";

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
};

async function installMock(page: Page, options: BootOptions = {}) {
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
          due_explanation: "Received Monday 31 August 2027. Day 1 is Tuesday 1 September 2027.",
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
      };
      if (options.failListOnce) flags.failOnce["list-pile-requests"] = true;
      if (options.failSettingsOnce) flags.failOnce["get-pile-settings"] = true;
      if (options.denyList) flags.deny["list-pile-requests"] = true;
      if (options.denySettings) flags.deny["get-pile-settings"] = true;
      if (options.denyDetail) flags.deny["get-pile-request"] = true;
      if (options.delayList) flags.delay["list-pile-requests"] = options.delayList;
      if (options.delaySettings) flags.delay["get-pile-settings"] = options.delaySettings;

      const state = { calls: [] as any[], db, flags };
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

      const finish = async (req: any) => {
        const op = req.operation;
        if (flags.delay[op]) await new Promise((resolve) => setTimeout(resolve, flags.delay[op]));
        if (flags.deny[op]) throw { code: "access-denied", message: "Denied for this test." };
        if (flags.failOnce[op]) {
          flags.failOnce[op] = false;
          throw new Error(flags.failMessage || flags.fail[op] || "The service is offline for this test.");
        }
        if (flags.fail[op]) throw new Error(flags.failMessage || "The service is offline for this test.");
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
            return buildImport(db.lastImport, 0, 50);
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
              counts,
              today,
              items: clone(filtered.slice(offset, offset + limit)),
            };
          }
          case "get-pile-request": {
            const item = db.items.find((entry: any) => entry.id === req.id);
            if (!item) throw { code: "not-found", message: "The request was not found." };
            return clone({ ...item, ...(db.details[item.id] || {}) });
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
          case "decide-pile-mark": {
            conflict();
            let found: any = null;
            for (const item of db.items) {
              const mark = (item.marks || []).find((entry: any) => entry.id === req.id);
              if (mark) {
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
            if (decision === "confirm") {
              const remove = Array.isArray(req.remove) ? req.remove.map(String) : [];
              pile.members = pile.members.filter((member: any) => !remove.includes(String(member.request.id)));
              pile.state = "confirmed";
              for (const item of db.items) {
                item.piles = (item.piles || []).map((entry: any) =>
                  entry.id === pile.id ? { ...entry, state: "confirmed", size: pile.members.length } : entry,
                );
              }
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
            return clone(db.work);
          }
          if (cmd === "records_domain_request") {
            const request = args?.request || {};
            state.calls.push({ command: cmd, operation: request.operation, request: clone(request) });
            if (request.operation === "state") return clone(db.work);
            return finish(request);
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
  await expect(page.getByRole("button", { name: "Open", exact: true })).toBeVisible();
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
  await expect(stats.getByRole("button", { name: "Open", exact: true })).toContainText("3");
  await expect(stats.getByRole("button", { name: "Overdue", exact: true })).toContainText("1");
  await expect(stats.getByRole("button", { name: "Due this week", exact: true })).toContainText("1");
  await expect(stats.getByRole("button", { name: "Needs a look", exact: true })).toContainText("1");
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

  await stats.getByRole("button", { name: "Overdue", exact: true }).click();
  await expect.poll(async () => (await pileCalls(page, "list-pile-requests")).at(-1)?.view).toBe("overdue");
  await expect(page.locator("tr[data-pile-row]")).toHaveCount(1);
  await expect(list).toContainText("REQ-2027-0001");

  await stats.getByRole("button", { name: "Due this week", exact: true }).click();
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
  await stats.getByRole("button", { name: "Needs a look", exact: true }).click();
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

  await panel.getByLabel("Another date").fill("2027-09-03");
  await panel.getByRole("button", { name: "Use another date" }).click();
  await expect.poll(async () => (await pileCalls(page, "set-pile-due-date")).length).toBe(2);
  dueCalls = await pileCalls(page, "set-pile-due-date");
  expect(dueCalls[1]).toMatchObject({ id: IDS.R1, due_on: "2027-09-03", version: 4 });
  await expect(panel).toContainText("Saved your date for this request.");

  await page.evaluate(() => {
    (window as any).__pile.flags.conflictOnce["set-pile-due-date"] = true;
  });
  await panel.getByLabel("Another date").fill("2027-09-04");
  await panel.getByRole("button", { name: "Use another date" }).click();
  await expect(panel).toContainText("changed by someone else");
  await expect(panel.getByLabel("Another date")).toHaveValue("2027-09-04");
  await panel.getByRole("button", { name: "Reload request" }).click();
  await expect(panel).toContainText("Your typing is kept");
  await expect(panel.getByLabel("Another date")).toHaveValue("2027-09-04");
  await panel.getByRole("button", { name: "Use another date" }).click();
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

  await page.evaluate(() => {
    (window as any).__pile.flags.conflictOnce["decide-pile"] = true;
  });
  await panel.getByRole("checkbox", { name: /REQ-2027-0001/ }).check();
  await panel.getByRole("button", { name: "No, separate" }).click();
  await expect(panel).toContainText("changed by someone else");
  await expect(panel.getByRole("checkbox", { name: /REQ-2027-0001/ })).toBeChecked();
  await panel.getByRole("button", { name: "Reload pile" }).click();
  await expect(panel).toContainText("Your choices are kept");
  await expect(panel.getByRole("checkbox", { name: /REQ-2027-0001/ })).toBeChecked();
  await panel.getByRole("button", { name: "No, separate" }).click();
  await expect.poll(async () => (await pileCalls(page, "decide-pile")).length).toBe(3);
  decideCalls = await pileCalls(page, "decide-pile");
  expect(decideCalls[2]).toMatchObject({
    id: IDS.P1,
    decision: "dismiss",
    remove: [IDS.R1],
    version: 3,
  });
  await expect(page.locator("[data-pile-panel]")).toHaveCount(0);
  await expect(page.locator("[data-pile-banner]")).toContainText("Pile separated. These requests stay in the list.");

  await page.getByRole("button", { name: "Pile of 2" }).first().click();
  await expect(page.locator("[data-pile-panel]")).toContainText("Same subject");
  await expect(page.locator("[data-pile-panel]")).toContainText(
    "The same thing, but a different ask or period.",
  );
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
  await settings.locator(".pile-notice").getByRole("button", { name: "Reload settings" }).click();
  await expect(settings).toContainText("Your typing is kept");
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

  await settings.getByLabel("Mail server host").fill("imap2.example.invalid");
  await settings.getByRole("button", { name: "Save mailbox login" }).click();
  await expect.poll(async () => (await pileCalls(page, "save-pile-mailbox")).length).toBe(2);
  mailboxCalls = await pileCalls(page, "save-pile-mailbox");
  expect(mailboxCalls[1]).toMatchObject({ host: "imap2.example.invalid", password: null });

  await settings.getByRole("button", { name: "Forget login" }).click();
  await expect.poll(async () => (await pileCalls(page, "forget-pile-mailbox")).length).toBe(1);
  await expect(settings).toContainText("No mailbox login is saved.");
});

test("states: loading, empty, error with Try again, partial, no permission", async ({ page }) => {
  await installMock(page, { delayList: 900, delaySettings: 600 });
  await page.goto("/");
  await openRecords(page);
  await expect(page.getByText("Loading…")).toBeVisible();
  await expect(page.getByRole("button", { name: "REQ-2027-0001" })).toBeVisible();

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
  const stateCalls = await shared.evaluate(() =>
    (window as any).__pile.calls.filter((call: any) => call.operation === "state").length,
  );
  expect(stateCalls).toBeGreaterThan(0);
  await sharedContext.close();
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
  await panel.getByLabel("Another date").fill("2027-10-01");
  await panel.getByRole("button", { name: "Use another date" }).click();
  await expect(panel).toContainText("Saved your date for this request.");
  await expect(panel).toContainText("Fri, Oct 1, 2027");
});

test("open the original shows a picture safely and saves other files", async ({ page }) => {
  await boot(page);
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  const panel = page.locator("[data-pile-panel]");
  await panel.getByRole("button", { name: "Open the original" }).click();
  await expect.poll(async () => (await pileCalls(page, "get-pile-request-original")).length).toBe(1);
  await expect(panel).toContainText("original.pdf");
  await expect(panel).toContainText("is not a picture");
  await expect(panel.getByRole("button", { name: "Save the original file" })).toBeVisible();
  await expect(panel.locator("script")).toHaveCount(0);

  await page.keyboard.press("Escape");
  await page.evaluate(() => {
    (window as any).__pile.db.original = {
      file_name: "scan.png",
      media_type: "image/png",
      content_base64: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Z3QAAAABJRU5ErkJggg==",
    };
  });
  await page.getByRole("button", { name: "REQ-2027-0001" }).click();
  await panel.getByRole("button", { name: "Open the original" }).click();
  await expect(panel.locator("img.pile-original-img")).toBeVisible();
  await expect(panel.locator("img.pile-original-img")).toHaveAttribute("src", /^blob:/);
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
