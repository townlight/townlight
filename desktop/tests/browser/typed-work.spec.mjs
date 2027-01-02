// Text that a clerk typed must not go away without a question, and must not go to another request.
import { expect, test } from "@playwright/test";

async function open(page) {
  await page.addInitScript(() => {
    const ids = ["townlight_core", "townlight_records"];
    const request = (n) => ({
      id: `records-${n}`, request_id: `00000000-0000-4000-8000-00000000000${n}`, public_tracking_number: `REQ-000${n}`,
      requester: `Fictional person ${n}`, requester_contact: "", summary: `Words ${n}`, status: "received", submitted_via: "Staff intake",
      deadline: "2027-02-01", deadline_basis: "", assigned_to: "", citations: [], clarification_notes: [], search_notes: [],
      search_sessions: [], exemption_reviews: [], exemption_decisions: [], fee_line_items: [], fee_estimate: "", fee_waiver_reason: "",
      response_draft: "", approval_notes: [], documents: [], release_packages: [], exports: [], timeline: [], messages: [],
      created_at_unix_seconds: n, fulfilled_at_unix_seconds: null, public_status_events: []
    });
    const requests = [request(1), request(2)];
    const access = { configured: true, signed_in: true, role: "local-admin", operator_email: "synthetic-admin@example.invalid" };
    window.__applied = [];
    window.__TAURI_INTERNALS__ = {
      invoke: async (command, args = {}) => {
        const operation = args.request?.operation;
        if (command === "get_app_state") {
          return structuredClone({
            product_name: "Townlight", status_label: "Synthetic", local_only: true, shared_staff: false, domain_authority: "python-records",
            modules: ids.map((id) => ({ id, display_name: id, role: "synthetic", version: "1", required: id === "townlight_core", selectable: true,
              installed: true, enabled: true, contract_ready: true, blocked_reason: null, dependencies: [], proof_required: [],
              backup_restore_hooks: [], route_count: 1, service_count: 1, permission_count: 1, task_count: 1, model_required: false })),
            module_profiles: [],
            module_selection: { profile_id: "records-beta", profile_label: "Records", installed_module_ids: ids, enabled_module_ids: ids,
              disabled_module_ids: [], last_updated_unix_seconds: 1 },
            first_run: { finished: true, status: "Ready", steps: [], locations: {} }, access, health: [], users: [], city_work: null
          });
        }
        if (command === "auth_action" && args.action === "sign-out") {
          Object.assign(access, { signed_in: false, role: null, operator_email: null });
          return { accepted: true, status: "Signed out", message: "Signed out.", next_action: "Sign in." };
        }
        if (command === "records_public_request") return { records_requests: [] };
        if (command === "records_domain_request") {
          const page = (items) => ({ items: structuredClone(items), next_cursor: null, total: items.length });
          if (operation === "requests-page") return page(requests);
          if (operation?.endsWith("-page")) return page([]);
          if (operation === "request-view") {
            return structuredClone(requests.find((item) => [item.id, item.request_id].includes(args.request.request_id)));
          }
          if (operation === "create") {
            window.__created = args.request.payload;
            requests.unshift(request(3));
            return { action: "create-records-request", message: "Created", request: structuredClone(requests[0]) };
          }
          if (operation === "apply") window.__applied.push(args.request);
          return { action: args.request.action, message: "Draft saved", request: structuredClone(requests[0]) };
        }
        throw { code: "unavailable", message: `Synthetic mock has no ${command}` };
      }
    };
  });
  await page.goto("/");
  await page.getByRole("navigation", { name: "Primary" }).getByRole("button", { name: /Records Requests/ }).click();
  await page.getByRole("tab", { name: "Work on one request" }).click();
  await expect(page.locator("main")).toContainText("Fictional person 2");
}

const draft = (page) => page.getByLabel("Response draft");
const workOn = async (page, n) => {
  const row = page.locator("article.workflow-record", { hasText: `Fictional person ${n}` });
  if (await row.getByText("Selected for actions").count()) return;
  await row.getByRole("button", { name: "Work On This" }).click();
  await expect(row.getByText("Selected for actions")).toBeVisible();
};
const surface = (page, name) => page.getByRole("tab", { name, exact: true }).click();

test("each request keeps its own typed text", async ({ page }) => {
  await open(page);
  await workOn(page, 1);
  await draft(page).fill("Letter for person 1");
  await page.getByLabel("Source file path or reference").fill("C:/private/one.pdf");
  await workOn(page, 2);
  await expect(draft(page)).toHaveValue("");
  await expect(page.getByLabel("Source file path or reference")).toHaveValue("");
  await draft(page).fill("Letter for person 2");
  await workOn(page, 1);
  await expect(draft(page)).toHaveValue("Letter for person 1");
  await expect(page.getByLabel("Source file path or reference")).toHaveValue("C:/private/one.pdf");
  await workOn(page, 2);
  await expect(draft(page)).toHaveValue("Letter for person 2");
});

test("the public view asks before it removes typed text, and staff memory is empty after it", async ({ page }) => {
  await open(page);
  await workOn(page, 1);
  await draft(page).fill("Letter for person 1");
  const questions = [];
  let answer = false;
  page.on("dialog", async (dialog) => {
    questions.push(dialog.message());
    await (answer ? dialog.accept() : dialog.dismiss());
  });
  await surface(page, "Resident/Public");
  expect(questions).toEqual([expect.stringContaining("You have typed text that is not saved")]);
  await expect(draft(page)).toHaveValue("Letter for person 1");
  await workOn(page, 2);
  answer = true;
  await surface(page, "Resident/Public");
  expect(questions).toHaveLength(2);
  await expect(page.getByRole("heading", { name: "Public Records Requests" })).toBeVisible();
  await surface(page, "Staff");
  await workOn(page, 1);
  await expect(draft(page)).toHaveValue("");
  await surface(page, "Resident/Public");
  expect(questions).toHaveLength(2);
});

test("the public view says that staff are signed in until they sign out", async ({ page }) => {
  await open(page);
  const note = page.getByRole("note").filter({ hasText: "Staff are signed in on this computer." });
  await expect(note).toHaveCount(0);
  await surface(page, "Resident/Public");
  await expect(note).toBeVisible();
  await page.getByRole("button", { name: "Sign Out" }).click();
  await expect(note).toHaveCount(0);
});

test("a new request keeps the contact, and the next request does not get it", async ({ page }) => {
  await open(page);
  const contact = page.getByLabel("Email, phone or address of the requester");
  await page.getByLabel("Requester", { exact: true }).fill("Fictional person 3");
  await contact.fill("person3@example.org");
  await page.getByLabel("Request summary").fill("The pool plan");
  await page.locator('button[data-work-action="create-records-request"]').click();
  await expect.poll(() => page.evaluate(() => window.__created?.requesterContact)).toBe("person3@example.org");
  await expect(contact).toHaveValue("");
});

test("saved text causes no question", async ({ page }) => {
  await open(page);
  let asked = 0;
  page.on("dialog", async (dialog) => { asked += 1; await dialog.accept(); });
  await workOn(page, 1);
  await draft(page).fill("Letter for person 1");
  await page.getByRole("button", { name: "Save Draft" }).click();
  const confirm = page.locator('[data-guided-review="work"] .primary-action');
  await expect(confirm.or(page.getByText("Draft saved")).first()).toBeVisible();
  if (await confirm.count()) await confirm.click();
  await expect(page.getByText("Draft saved")).toBeVisible();
  expect(await page.evaluate(() => window.__applied.length)).toBe(1);
  await surface(page, "Resident/Public");
  await expect(page.getByRole("heading", { name: "Public Records Requests" })).toBeVisible();
  expect(asked).toBe(0);
});
