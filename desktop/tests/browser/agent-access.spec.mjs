import { test, expect } from "@playwright/test";

const SECRET = "tl_agent_test-only-value";

async function open(page) {
  await page.route("**/agent-fixture", (route) => route.fulfill({
    status: 200, contentType: "text/html",
    body: '<!doctype html><html lang="en"><head><link rel="stylesheet" href="/src/styles.css"></head><body><main></main></body></html>'
  }));
  await page.goto("/agent-fixture");
  await page.evaluate(async (secret) => {
    const { createAgentAccessView } = await import("/src/agents/view.ts");
    const part = (id, name, access) => ({ id, name, access, tools: [] });
    const settings = {
      endpoint: "/api/v1/agent/mcp",
      policy: { delegated_agents_enabled: false },
      parts: [part("records", "Records requests", ["read", "draft"]), part("boards", "Boards", ["read"]),
        part("311", "311 service requests", ["read", "draft"])],
      tokens: [{ id: "old", name: "<img src=x onerror=alert(1)>Old", scopes: ["boards:read"], created_by: "admin@city.example",
        created_at_unix_ms: 1, expires_at_unix_ms: 2, revoked_at_unix_ms: null }]
    };
    window.calls = [];
    window.fail = null;
    const view = createAgentAccessView(async (command, { request }) => {
      if (command !== "agent_access_request") throw new Error(`unexpected ${command}`);
      window.calls.push(request);
      if (window.fail) throw { message: window.fail };
      if (request.operation === "settings") return structuredClone(settings);
      if (request.operation === "save-policy") return request.payload;
      if (request.operation === "history") return { entries: [
        { timestamp_unix_ms: 20, token_name: "Helper", path_or_tool: "mcp:tool:records_draft_reply", outcome: "forbidden_scope" },
        { timestamp_unix_ms: 10, token_name: "Helper", path_or_tool: "mcp:initialize", outcome: "ok" }] };
      const token = { id: "new", name: "Helper", scopes: request.payload?.scopes ?? ["records:read"], created_by: "admin@city.example",
        created_at_unix_ms: Date.now(), expires_at_unix_ms: Date.now() + 1e9, revoked_at_unix_ms: null };
      if (request.operation === "make-key") return { token, bearer_token: secret };
      if (request.operation === "stop-key") return { token: { ...token, revoked_at_unix_ms: Date.now() } };
      throw new Error(`unexpected ${request.operation}`);
    });
    // The app replaces the whole page on each render, so the test does this too.
    window.draw = () => { document.querySelector("main").innerHTML = view.render(); return view.bind(document); };
    window.view = view;
    await window.draw();
  }, SECRET);
}

const button = (page, name) => page.getByRole("button", { name, exact: true });
const calls = (page, operation) => page.evaluate((name) => window.calls.filter((call) => call.operation === name), operation);

test("an administrator turns agent access on and off", async ({ page }) => {
  await open(page);
  await expect(page.locator("[data-agent-state]")).toHaveText("Off");
  await expect(page.locator("[data-agent-access] img")).toHaveCount(0);
  await expect(page.locator('[data-agent-key="old"]')).toContainText("Ended");
  await button(page, "Turn On Agent Access").click();
  await expect(page.locator("[data-agent-state]")).toHaveText("On");
  await expect(page.getByRole("status")).toHaveText("Agent access is on.");
  await button(page, "Turn Off Agent Access").click();
  await expect(page.locator("[data-agent-state]")).toHaveText("Off");
  expect((await calls(page, "save-policy")).map((call) => call.payload)).toEqual(
    [{ delegated_agents_enabled: true }, { delegated_agents_enabled: false }]);
});

test("a key gets only the chosen parts, shows one time, and can be stopped", async ({ page }) => {
  await open(page);
  await page.getByLabel("Name of the agent").fill("Helper");
  await button(page, "Make Key").click();
  await expect(page.getByRole("alert")).toHaveText("Choose a minimum of one part for this agent.");
  expect(await calls(page, "make-key")).toEqual([]);
  await expect(page.getByLabel("Boards").locator("option")).toHaveText(["No access", "Look"]);
  await page.getByLabel("Records requests").selectOption("draft");
  await page.getByLabel("Boards").selectOption("read");
  await page.getByLabel("The key ends after").selectOption("30");
  // Another part of the app draws the page again. The form must stay as it was.
  await page.evaluate(() => window.draw());
  await expect(page.getByLabel("Name of the agent")).toHaveValue("Helper");
  await button(page, "Make Key").click();
  await expect(page.getByLabel("Agent key")).toHaveValue(SECRET);
  expect((await calls(page, "make-key"))[0].payload).toEqual(
    { name: "Helper", scopes: ["records:read", "records:draft", "boards:read"], ttl_seconds: 30 * 86400 });
  await expect(page.getByLabel("Agent address")).toHaveValue("http://127.0.0.1:15480/api/v1/agent/mcp");
  await page.screenshot({ path: "../test-results/agent-access.png", fullPage: true });
  await button(page, "I Saved It").click();
  expect(await page.content()).not.toContain(SECRET);
  await button(page, "Stop the key Helper").click();
  await expect(page.locator('[data-agent-key="new"]')).toContainText("Stopped");
  expect((await calls(page, "stop-key"))[0]).toEqual({ operation: "stop-key", token_id: "new" });
});

test("quick choices fill every part, and history uses plain words", async ({ page }) => {
  await open(page);
  await button(page, "Look and Draft in All Parts").click();
  await expect(page.getByLabel("Records requests")).toHaveValue("draft");
  await expect(page.getByLabel("Boards")).toHaveValue("read");
  await button(page, "Clear").click();
  await expect(page.getByLabel("Records requests")).toHaveValue("");
  await button(page, "Show History").click();
  const rows = page.locator(".agent-history tbody tr");
  await expect(rows).toHaveCount(2);
  await expect(rows.first()).toContainText("records_draft_reply");
  await expect(rows.first()).toContainText("Not permitted");
});

test("a fault shows plain words, and sign-out forgets the key", async ({ page }) => {
  await open(page);
  await page.evaluate(() => { window.fail = "Records is not ready."; });
  await button(page, "Turn On Agent Access").click();
  await expect(page.getByRole("alert")).toHaveText("Records is not ready.");
  await expect(page.locator("[data-agent-state]")).toHaveText("Off");
  await page.evaluate(() => { window.fail = null; });
  await page.getByLabel("Name of the agent").fill("Helper");
  await button(page, "Look at All Parts").click();
  await button(page, "Make Key").click();
  await expect(page.getByLabel("Agent key")).toHaveValue(SECRET);
  await page.evaluate(async () => { window.view.reset(); await window.draw(); });
  expect(await page.content()).not.toContain(SECRET);
  await expect(page.getByLabel("Name of the agent")).toHaveValue("");
});
