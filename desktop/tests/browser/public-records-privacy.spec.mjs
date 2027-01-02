// The walk-up records screen shows one request, and only after its request
// number and contact match. The mock server here shares too much on purpose, as
// older Records servers did, so these tests prove that the app is safe by itself.
import { expect, test } from "@playwright/test";

const OTHERS = [
  { n: 1, status: "fulfilled" },
  { n: 2, status: "closed" },
  { n: 3, status: "received" }
];
const PRIVATE_TEXT = [
  ...OTHERS.flatMap(({ n }) => [`Fictional neighbor ${n}`, `Neighbor words ${n}`, `REQ-010${n}`, `neighbor${n}@example.invalid`]),
  "Neighbor notice", "Neighbor audit note", "Neighbor payload", "Neighbor review"
];
const VISITOR = {
  name: "Fictional visitor", contact: "visitor@example.invalid", words: "Visitor sidewalk records",
  number: "REQ-0004", thread: "Visitor thread text"
};
const NO_MATCH = "No local request matched that request number and submitted contact.";

async function open(page, { signedIn = false, shared = false } = {}) {
  await page.addInitScript(({ signedIn, shared, others, visitor, noMatch }) => {
    const ids = ["townlight_core", "townlight_records", "townlight_notice", "townlight_access"];
    const request = (n, requester, contact, summary, status, number, messages = []) => ({
      id: `records-${n}`, request_id: `00000000-0000-4000-8000-00000000000${n}`, public_tracking_number: number,
      requester, requester_contact: contact, summary, status, submitted_via: "Resident/Public local intake",
      deadline: "Pending clerk deadline review", deadline_basis: "", assigned_to: "", citations: [], clarification_notes: [],
      search_notes: [], search_sessions: [], exemption_reviews: [], exemption_decisions: [], fee_line_items: [], fee_estimate: "",
      fee_waiver_reason: "", response_draft: "", approval_notes: [], documents: [], release_packages: [], exports: [], timeline: [],
      messages, created_at_unix_seconds: n, fulfilled_at_unix_seconds: status === "received" ? null : 9,
      public_status_events: [{ id: `status-${n}`, label: "Status", summary: `Status of ${number}`, status, created_at_unix_seconds: n }]
    });
    const neighbors = others.map(({ n, status }) => request(n, `Fictional neighbor ${n}`, `neighbor${n}@example.invalid`,
      `Neighbor words ${n}`, status, `REQ-010${n}`));
    const own = (status) => request(4, visitor.name, "", visitor.words, status, visitor.number, [{
      id: "message-1", author: visitor.name, author_role: "requester", body: visitor.thread,
      visibility: "requester thread", created_at_unix_seconds: 5 }]);
    const work = (requests) => ({
      records_requests: requests,
      notification_events: [{ id: "n1", notification_id: "n1", module_id: "townlight_records", record_id: "records-1",
        audience: "records staff", channel: "local", subject: "Neighbor notice", body: "Fictional neighbor 1 wrote", status: "queued",
        created_at_unix_seconds: 1, sent_at_unix_seconds: null }],
      publication_events: [{ id: "p1", source_module: "townlight_records", source_record_id: "records-1", record_type: "records-response",
        public_payload: "Neighbor payload", payload_hash: "a".repeat(64), published_at_unix_seconds: 1, retracted_at_unix_seconds: null, retracted_by: "" }],
      audit_entries: [{ id: "a1", module_id: "townlight_records", action: "note", summary: "Neighbor audit note",
        created_at_unix_seconds: 1, previous_hash: "", entry_hash: "b".repeat(64) }]
    });
    const appState = {
      product_name: "Townlight", status_label: "Synthetic", local_only: true, shared_staff: shared, domain_authority: "python-records",
      modules: ids.map((id) => ({ id, display_name: id, role: "synthetic", version: "1", required: id === "townlight_core", selectable: true,
        installed: true, enabled: true, contract_ready: true, blocked_reason: null, dependencies: [], proof_required: [],
        backup_restore_hooks: [], route_count: 1, service_count: 1, permission_count: 1, task_count: 1, model_required: false })),
      module_profiles: [],
      module_selection: { profile_id: "records-beta", profile_label: "Records", installed_module_ids: ids, enabled_module_ids: ids,
        disabled_module_ids: [], last_updated_unix_seconds: 1 },
      first_run: { finished: true, status: "Ready", steps: [], locations: {} },
      access: { configured: true, signed_in: signedIn, role: signedIn ? "local-admin" : null,
        operator_email: signedIn ? "synthetic-admin@example.invalid" : null },
      health: [], users: [], city_work: null
    };
    window.__calls = [];
    window.__status = "fulfilled";
    window.__hold = null;
    window.__staffHold = null;
    window.__publicHold = null;
    window.__TAURI_INTERNALS__ = {
      invoke: async (command, args = {}) => {
        const operation = args.request?.operation;
        window.__calls.push(`${command}:${operation ?? ""}`);
        if (command === "get_app_state") return structuredClone(appState);
        if (command === "auth_action" && args.action === "sign-out") {
          Object.assign(appState.access, { signed_in: false, role: null, operator_email: null });
          return { accepted: true, status: "Signed out", message: "Signed out.", next_action: "Sign in." };
        }
        if (command === "access_domain_request") {
          return { reviews: [{ review_id: "r1", title: "Neighbor review", body: "Neighbor words 1", status: "passes", findings: [], language: "en", has_alt_text: true }], drafts: [], audit_events: [] };
        }
        if (command === "records_domain_request" && ["requests-page", "notifications-page", "publications-page", "audit-page", "request-view"].includes(operation)) {
          if (window.__staffHold) await window.__staffHold;
          if (window.__staffOutage) throw new Error("Synthetic staff outage");
          const all = [...neighbors, own("fulfilled")];
          const page = (items) => ({ items: structuredClone(items), next_cursor: null, total: items.length });
          if (operation === "requests-page") return page(all);
          if (operation === "notifications-page") return page(work(all).notification_events);
          if (operation === "publications-page") return page(work(all).publication_events);
          if (operation === "audit-page") return page(work(all).audit_entries);
          const found = all.find((item) => item.id === args.request.request_id || item.request_id === args.request.request_id);
          if (!found) throw { code: "not-found", message: "The Records request or operation was not found. Refresh before continuing." };
          return structuredClone(found);
        }
        if ((command === "suite_domain_request" || command === "records_domain_request") && operation === "state") {
          if (window.__staffHold) await window.__staffHold;
          if (window.__staffOutage) throw new Error("Synthetic staff outage");
          return { ...work([...neighbors, own("fulfilled")]), access: { reviews: [{ review_id: "r1", title: "Neighbor review",
            body: "Neighbor words 1", status: "passes", findings: [], language: "en", has_alt_text: true }], audit_events: [] } };
        }
        if (command === "records_public_request") {
          if (shared) throw new Error("Synthetic denied");
          const payload = args.request.payload ?? {};
          if (operation === "state") {
            if (window.__publicHold) await window.__publicHold;
            return work(neighbors);
          }
          if (window.__hold) await window.__hold;
          if (operation === "submit") {
            return { accepted: true, message: `Public records request ${visitor.number} received.`, state: work([own("received"), ...neighbors]) };
          }
          const accepted = payload.trackingNumber.trim().toUpperCase() === visitor.number
            && payload.requesterContact.trim().toLowerCase() === visitor.contact;
          if (operation === "message" && accepted && window.__status !== "received") {
            throw { code: "invalid-input", message: window.__status === "closed"
              ? "This records request is closed. Create a new request for new records work."
              : "This records request has already been fulfilled. Close it or create a new request." };
          }
          return { accepted, message: accepted ? "Status found" : noMatch,
            state: work(accepted ? [...neighbors, own(window.__status)] : neighbors) };
        }
        throw new Error(`Synthetic mock has no ${command}`);
      }
    };
  }, { signedIn, shared, others: OTHERS, visitor: VISITOR, noMatch: NO_MATCH });
  await page.goto("/");
}

const nav = (page, name) => page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name }).click();
const surface = (page, name) => page.getByRole("tab", { name, exact: true }).click();
const heading = (page) => page.getByRole("heading", { name: "Public Records Requests", exact: true });

async function openWalkUp(page, options) {
  await open(page, options);
  await surface(page, "Resident/Public");
  await nav(page, /Records Requests/);
  await expect(heading(page)).toBeVisible();
}

async function lookUp(page, number, contact) {
  await page.getByLabel("Request number").fill(number);
  await page.getByLabel("Submitted contact").fill(contact);
  await page.getByRole("button", { name: "Check Request Status" }).click();
}

// The whole document, also hidden parts, and the live values of the fields.
async function expectNowhere(page, texts) {
  const everything = await page.evaluate(() => document.documentElement.outerHTML
    + [...document.querySelectorAll("input, textarea")].map((field) => field.value).join("\n"));
  for (const text of texts) expect(everything, text).not.toContain(text);
}

async function expectBlankVisit(page) {
  for (const label of ["Your name", "Email or phone", "Records requested", "Request number", "Submitted contact", "Message to records staff"]) {
    await expect(page.getByLabel(label, { exact: true })).toHaveValue("");
  }
  await expect(page.locator("main article.workflow-record")).toHaveCount(0);
  await expectNowhere(page, [...PRIVATE_TEXT, VISITOR.name, VISITOR.words, VISITOR.number, VISITOR.contact, VISITOR.thread]);
}

test("nobody sees any request before a lookup", async ({ page }) => {
  await openWalkUp(page);
  await expect(page.getByText("No request is shown.")).toBeVisible();
  await expectBlankVisit(page);
  await page.locator("#audit-toggle").click();
  await expectNowhere(page, PRIVATE_TEXT);
  await page.locator("#audit-toggle").click();
  await nav(page, /Search City Knowledge/);
  await page.getByLabel("Search terms").fill("Neighbor");
  await page.locator("#audit-toggle").click();
  await expect(page.locator("main article.workflow-record")).toHaveCount(0);
  await expectNowhere(page, PRIVATE_TEXT);
});

for (const status of ["fulfilled", "received"]) {
  test(`a verified lookup shows only that request with its messages (${status})`, async ({ page }) => {
    await openWalkUp(page);
    await page.evaluate((value) => { window.__status = value; }, status);
    await lookUp(page, VISITOR.number.toLowerCase(), VISITOR.contact.toUpperCase());
    const cards = page.locator("main article.workflow-record");
    await expect(cards).toHaveCount(1);
    await expect(cards).toContainText(VISITOR.words);
    await expect(cards).toContainText(VISITOR.thread);
    await expect(cards).toContainText(`Status of ${VISITOR.number}`);
    await expectNowhere(page, PRIVATE_TEXT);
  });
}

test("a wrong number and a wrong contact look the same", async ({ page }) => {
  await openWalkUp(page);
  const screens = [];
  for (const [number, contact] of [["REQ-9999", VISITOR.contact], ["REQ-0101", "wrong@example.invalid"], [VISITOR.number, "wrong@example.invalid"]]) {
    await lookUp(page, number, contact);
    await expect(page.getByText(NO_MATCH)).toBeVisible();
    await expect(page.locator("main article.workflow-record")).toHaveCount(0);
    await expectNowhere(page, PRIVATE_TEXT.filter((text) => text !== number));
    screens.push(await page.locator("main").innerText());
  }
  expect(new Set(screens).size).toBe(1);
});

test("Clear this screen, leaving the screen and another surface remove the visit", async ({ page }) => {
  await openWalkUp(page);
  await page.evaluate(() => { window.__status = "received"; });
  const visit = async () => {
    await page.getByLabel("Your name").fill(VISITOR.name);
    await page.getByLabel("Email or phone").fill(VISITOR.contact);
    await page.getByLabel("Records requested").fill(VISITOR.words);
    await page.getByRole("button", { name: "Submit Records Request" }).click();
    await expect(page.getByText(`Public records request ${VISITOR.number} received.`)).toBeVisible();
    await expect(page.getByLabel("Request number")).toHaveValue(VISITOR.number);
    await page.getByRole("button", { name: "Check Request Status" }).click();
    await expect(page.locator("main article.workflow-record")).toHaveCount(1);
    await page.getByLabel("Message to records staff").fill("Unsent visitor message");
  };
  const back = async () => { await nav(page, /Records Requests/); await expect(heading(page)).toBeVisible(); };

  await visit();
  await page.getByRole("button", { name: "Clear this screen" }).click();
  await expectBlankVisit(page);

  await visit();
  await nav(page, /Search City Knowledge/);
  await page.getByLabel("Search terms").fill("Visitor");
  await page.locator("#audit-toggle").click();
  await expect(page.locator("main article.workflow-record")).toHaveCount(0);
  await expectNowhere(page, [VISITOR.words, VISITOR.number, VISITOR.name]);
  await page.locator("#audit-toggle").click();
  await back();
  await expectBlankVisit(page);

  await visit();
  await surface(page, "Staff");
  await surface(page, "Resident/Public");
  await back();
  await expectBlankVisit(page);
});

test("an answer that comes after the visitor left is dropped", async ({ page }) => {
  await openWalkUp(page);
  for (const leave of [
    () => page.getByRole("button", { name: "Clear this screen" }).click(),
    async () => { await nav(page, /Search City Knowledge/); await nav(page, /Records Requests/); }
  ]) {
    await page.evaluate(() => { window.__hold = new Promise((resolve) => { window.__release = resolve; }); });
    await lookUp(page, VISITOR.number, VISITOR.contact);
    await expect.poll(() => page.evaluate(() => window.__calls.at(-1))).toBe("records_public_request:lookup");
    await leave();
    await expect(heading(page)).toBeVisible();
    await page.evaluate(async () => { window.__release(); await window.__hold; await new Promise((resolve) => setTimeout(resolve, 50)); });
    await expectBlankVisit(page);
  }
});

test("staff data is gone from the public surface and comes back for staff", async ({ page }) => {
  await open(page, { signedIn: true });
  await nav(page, /Records Requests/);
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.locator("main")).toContainText("Fictional neighbor 1");
  await expect(page.locator("main")).toContainText("Neighbor notice");

  await surface(page, "Resident/Public");
  await expect(heading(page)).toBeVisible();
  await expectBlankVisit(page);
  await page.locator("#audit-toggle").click();
  await expectNowhere(page, PRIVATE_TEXT);
  await page.locator("#audit-toggle").click();
  for (const area of [/Search City Knowledge/, /Accessibility/, /Records Requests/]) {
    await nav(page, area);
    if (String(area).includes("Search")) await page.getByLabel("Search terms").fill("Neighbor");
    await page.locator("#audit-toggle").click();
    await expectNowhere(page, PRIVATE_TEXT);
    await page.locator("#audit-toggle").click();
  }
  await expect(heading(page)).toBeVisible();
  await lookUp(page, VISITOR.number, VISITOR.contact);
  await expect(page.locator("main article.workflow-record")).toHaveCount(1);
  await expectNowhere(page, PRIVATE_TEXT);

  await surface(page, "Staff");
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.locator("main")).toContainText("Fictional neighbor 1");
  await expect(page.locator("main")).toContainText("Neighbor notice");
});

test("staff see an error, not an empty list, when their data cannot be read again", async ({ page }) => {
  await openWalkUp(page, { signedIn: true });
  await page.evaluate(() => { window.__staffOutage = true; });
  await surface(page, "Staff");
  await expect(page.getByRole("heading", { name: "Records service is unavailable" })).toBeVisible();
  await page.evaluate(() => { window.__staffOutage = false; });
  await page.getByRole("button", { name: "Retry Records" }).click();
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.locator("main")).toContainText("Fictional neighbor 1");
});

const hold = (page, name) => page.evaluate((key) => {
  window[key] = new Promise((resolve) => { window[`${key}Release`] = resolve; });
}, name);
const release = (page, name) => page.evaluate(async (key) => {
  window[`${key}Release`]();
  window[key] = null;
  await new Promise((resolve) => setTimeout(resolve, 50));
}, name);
const staffReads = (page) => page.evaluate(() => window.__calls.filter((call) => call === "records_domain_request:requests-page").length);
const loading = (page) => page.getByRole("heading", { name: "Loading saved records" });

test("the staff view opens at once and reads its data one time", async ({ page }) => {
  await openWalkUp(page, { signedIn: true });
  const before = await staffReads(page);
  await hold(page, "__staffHold");
  await surface(page, "Staff");
  await expect(page.getByRole("tab", { name: "Staff", exact: true })).toHaveAttribute("aria-selected", "true");
  await expect(loading(page)).toBeVisible();
  await expect(page.locator("main")).not.toContainText("No local records requests have been created yet.");
  await page.locator("#audit-toggle").click();
  await expect(page.locator(".audit-drawer")).toContainText("Loading");
  await expect(page.locator(".audit-drawer")).not.toContainText("No entries");
  await page.locator("#audit-toggle").click();
  await surface(page, "Staff");
  await surface(page, "IT/Admin");
  await expect(loading(page)).toBeVisible();

  // Back to the public screen and to staff again while the same read still runs.
  await surface(page, "Resident/Public");
  await expect(heading(page)).toBeVisible();
  await expect(loading(page)).toHaveCount(0);
  await surface(page, "Staff");
  await expect(loading(page)).toBeVisible();
  expect(await staffReads(page)).toBe(before + 1);

  // The staff answer comes while the public screen shows.
  await surface(page, "Resident/Public");
  await release(page, "__staffHold");
  await expect(heading(page)).toBeVisible();
  await expectBlankVisit(page);
  await page.locator("#audit-toggle").click();
  await expectNowhere(page, PRIVATE_TEXT);
  await page.locator("#audit-toggle").click();

  await surface(page, "Staff");
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.locator("main")).toContainText("Fictional neighbor 1");
});

test("a failed staff read shows an error, and the retry shows that it runs", async ({ page }) => {
  await openWalkUp(page, { signedIn: true });
  await hold(page, "__staffHold");
  await surface(page, "Staff");
  await expect(loading(page)).toBeVisible();
  await page.evaluate(() => { window.__staffOutage = true; });
  await release(page, "__staffHold");
  await expect(page.getByRole("heading", { name: "Records service is unavailable" })).toBeVisible();
  await page.evaluate(() => { window.__staffOutage = false; });
  await hold(page, "__staffHold");
  const before = await staffReads(page);
  await page.getByRole("button", { name: "Retry Records" }).click();
  await expect(page.getByRole("button", { name: "Loading saved records" })).toBeDisabled();
  await expect.poll(() => staffReads(page)).toBe(before + 1);
  await release(page, "__staffHold");
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.locator("main")).toContainText("Fictional neighbor 1");
});

test("a late public read does not empty the staff list", async ({ page }) => {
  await openWalkUp(page, { signedIn: true });
  await nav(page, /Search City Knowledge/);
  await hold(page, "__publicHold");
  await nav(page, /Records Requests/);
  await expect.poll(() => page.evaluate(() => window.__calls.at(-1))).toBe("records_public_request:state");
  await surface(page, "Staff");
  await release(page, "__publicHold");
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.locator("main")).toContainText("Fictional neighbor 1");
});

test("the staff review says who can look up the request", async ({ page }) => {
  await open(page, { signedIn: true });
  await nav(page, /Records Requests/);
  await page.getByRole("tab", { name: "Work on one request" }).click();
  const review = page.locator('[data-guided-review="work"]');
  // REQ-0004 has no saved contact here. The neighbors have one.
  for (const [number, hasContact] of [["REQ-0004", false], ["REQ-0101", true]]) {
    const card = page.locator("main article.workflow-record").filter({ hasText: number });
    const select = card.getByRole("button", { name: "Work On This" });
    if (await select.count()) await select.click();
    for (const button of ["Approve Response", "Mark Fulfilled", "Close Request"]) {
      await page.getByRole("button", { name: button, exact: true }).first().click();
      await expect(review).toBeVisible();
      if (hasContact) {
        await expect(review).toContainText(/The requester (can|sees)/);
        await expect(review).not.toContainText("no contact is saved");
      } else {
        await expect(review).toContainText("Nobody can look up this request on the Resident/Public screen, because no contact is saved with it.");
        await expect(review).not.toContainText(/The requester (can|sees)/);
      }
    }
  }
});

for (const status of ["fulfilled", "closed"]) {
  test(`a finished request takes no message and says how to ask again (${status})`, async ({ page }) => {
    await openWalkUp(page);
    await page.evaluate((value) => { window.__status = value; }, status);
    const main = page.locator("main");
    // Sent from the form, before the visitor saw the status.
    await page.getByLabel("Request number").fill(VISITOR.number);
    await page.getByLabel("Submitted contact").fill(VISITOR.contact);
    await page.getByLabel("Message to records staff").fill("One more question");
    await page.getByRole("button", { name: "Send Request Message" }).click();
    await expect(main).toContainText("Your message was not sent, because the city has finished this request.");
    await expect(main).toContainText("Submit Public Records Request");
    await expect(main).not.toContainText(/Close it or create|new records work|Refresh the saved state/);
    await expectNowhere(page, PRIVATE_TEXT);

    await page.getByRole("button", { name: "Clear this screen" }).click();
    await expect(page.getByLabel("Message to records staff")).toBeVisible();
    await lookUp(page, VISITOR.number, VISITOR.contact);
    await expect(page.locator("main article.workflow-record")).toContainText("This request is finished.");
    await expect(page.locator("main article.workflow-record")).toContainText("make a new request");
    await expect(page.getByLabel("Message to records staff")).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Send Request Message" })).toHaveCount(0);
  });
}

test("a message with a wrong contact does not tell that the request is finished", async ({ page }) => {
  await openWalkUp(page);
  await page.getByLabel("Request number").fill(VISITOR.number);
  await page.getByLabel("Submitted contact").fill("wrong@example.invalid");
  await page.getByLabel("Message to records staff").fill("One more question");
  await page.getByRole("button", { name: "Send Request Message" }).click();
  await expect(page.getByText(NO_MATCH)).toBeVisible();
  await expect(page.locator("main")).not.toContainText("finished");
  await expect(page.getByLabel("Message to records staff")).toBeVisible();
});

test("an open request still takes a message", async ({ page }) => {
  await openWalkUp(page);
  await page.evaluate(() => { window.__status = "received"; });
  await lookUp(page, VISITOR.number, VISITOR.contact);
  await expect(page.locator("main article.workflow-record")).toHaveCount(1);
  await expect(page.locator("main")).not.toContainText("This request is finished.");
  await expect(page.getByLabel("Message to records staff")).toBeVisible();
  await expect(page.getByRole("button", { name: "Send Request Message" })).toBeVisible();
});

test("the clear text does not read like a withdrawal", async ({ page }) => {
  await openWalkUp(page);
  await expect(page.locator("main")).toContainText("Before you leave, choose Clear this screen. It takes your request and everything that you typed off this screen. The city still has your request.");
});

test("sign-out on the public surface removes the visit", async ({ page }) => {
  await openWalkUp(page, { signedIn: true });
  await lookUp(page, VISITOR.number, VISITOR.contact);
  await expect(page.locator("main article.workflow-record")).toHaveCount(1);
  await page.getByRole("button", { name: "Sign Out" }).click();
  await expect(page.getByRole("button", { name: "Sign Out" })).toHaveCount(0);
  await expectBlankVisit(page);
});

test("a city host computer shows no staff list on the public surface", async ({ page }) => {
  await open(page, { signedIn: true, shared: true });
  await nav(page, /Records Requests/);
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.locator("main")).toContainText("Fictional neighbor 1");
  await surface(page, "Resident/Public");
  await expect(heading(page)).toBeVisible();
  await expectBlankVisit(page);
  await nav(page, /Search City Knowledge/);
  await nav(page, /Records Requests/);
  await expect(heading(page)).toBeVisible();
  await expectBlankVisit(page);
  expect(await page.evaluate(() => window.__calls)).not.toContain("records_public_request:state");
});

test("the browser does not offer earlier visitors' entries", async ({ page }) => {
  await openWalkUp(page);
  for (const label of ["Your name", "Email or phone", "Records requested", "Request number", "Submitted contact", "Message to records staff"]) {
    await expect(page.getByLabel(label, { exact: true })).toHaveAttribute("autocomplete", "off");
  }
});

test("a visitor reads words for a visitor, not for staff", async ({ page }) => {
  await openWalkUp(page);
  const answer = page.locator("main .action-result");
  await page.getByLabel("Your name").fill(VISITOR.name);
  await page.getByLabel("Email or phone").fill(VISITOR.contact);
  await page.getByLabel("Records requested").fill(VISITOR.words);
  await page.getByRole("button", { name: "Submit Records Request" }).click();
  await expect(answer).toContainText("Request sent");
  await expect(answer).toContainText("Write down your request number.");
  await lookUp(page, VISITOR.number, VISITOR.contact);
  await expect(answer).toContainText("Request found");
  await lookUp(page, VISITOR.number, "wrong@example.invalid");
  await expect(answer).toContainText("Request not found");
  await expect(answer).not.toContainText("Review the current saved work");
});
