// SPDX-License-Identifier: Apache-2.0
// Copyright (c) The CivicSuite Authors
type Invoke = (command: string, payload?: Record<string, unknown>) => Promise<any>;

const ADDRESS = "http://127.0.0.1:15480";
const DAY = 24 * 60 * 60;
const LEVELS = [["", "No access"], ["read", "Look"], ["draft", "Look and save drafts"]];

function escape(value: unknown): string {
  return String(value ?? "").replace(/[&<>"']/g, (letter) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[letter] as string);
}

function when(milliseconds: unknown): string {
  return typeof milliseconds === "number" ? new Date(milliseconds).toLocaleString() : "";
}

function problem(error: any): string {
  return typeof error?.message === "string" && error.message.trim()
    ? error.message : "Agent access did not answer. Check System Health, then try again.";
}

const OUTCOMES: Record<string, string> = {
  ok: "Done", refused: "Refused", forbidden_scope: "Not permitted", invalid_input: "Wrong input",
  unknown_tool: "No such tool", tool_error: "Failed", rate_limited: "Too many calls",
  maker_inactive: "Administrator not active", not_ready: "Not ready"
};

/** The administrator's card in Settings: one switch, the keys, and the history. */
export function createAgentAccessView(invoke: Invoke) {
  let root: HTMLElement | null = null;
  let settings: any = null;
  let history: any[] | null = null;
  let secret: { name: string; value: string } | null = null;
  let draft = emptyDraft();
  let message = "";
  let failed = false;
  let busy = false;
  let visit = 0;

  function emptyDraft() {
    return { name: "", days: "90", levels: {} as Record<string, string> };
  }

  const call = (operation: string, extra: Record<string, unknown> = {}) =>
    invoke("agent_access_request", { request: { operation, ...extra } });

  function keyState(key: any): string {
    if (key.revoked_at_unix_ms) return "Stopped";
    if (key.expires_at_unix_ms && key.expires_at_unix_ms <= Date.now()) return "Ended";
    return "Active";
  }

  function keyParts(key: any): string {
    return settings.parts.filter((part: any) => key.scopes.some((scope: string) => scope.startsWith(`${part.id}:`)))
      .map((part: any) => `${part.name} (${key.scopes.includes(`${part.id}:draft`) ? "look and draft" : "look"})`)
      .join(", ");
  }

  function renderSecret(): string {
    if (!secret) return "";
    return `
      <div class="workflow-form" data-agent-secret>
        <h4>Key for ${escape(secret.name)}</h4>
        <p><strong>Copy this key now.</strong> Townlight shows it only one time. Anyone who has it can use this access.</p>
        <label>Agent key <input type="text" readonly data-agent-secret-value value="${escape(secret.value)}" /></label>
        <label>Agent address <input type="text" readonly value="${escape(ADDRESS + settings.endpoint)}" /></label>
        <div class="setup-actions">
          <button type="button" class="primary-action" data-agent-action="copy-key">Copy Key</button>
          <button type="button" class="secondary-action" data-agent-action="copy-setup">Copy Setup for an Agent App</button>
          <button type="button" class="secondary-action" data-agent-action="hide-key">I Saved It</button>
        </div>
      </div>`;
  }

  function renderKeys(): string {
    const keys = [...settings.tokens].sort((a: any, b: any) => b.created_at_unix_ms - a.created_at_unix_ms);
    if (!keys.length) return '<p class="empty-note">There are no agent keys.</p>';
    return `<div class="module-list">${keys.map((key: any) => {
      const now = keyState(key);
      return `
        <article class="module-row" data-agent-key="${escape(key.id)}">
          <div>
            <h3>${escape(key.name)}</h3>
            <p>${escape(keyParts(key))}</p>
            <small>Made by ${escape(key.created_by)}. ${now === "Active" ? `Ends ${escape(when(key.expires_at_unix_ms))}.` : ""}</small>
          </div>
          <div class="module-meta">
            <span class="${now === "Active" ? "status-ok" : "status-warn"}">${now}</span>
            ${now === "Active" ? `<button type="button" class="secondary-action" data-agent-action="stop-key" data-agent-id="${escape(key.id)}" aria-label="Stop the key ${escape(key.name)}" ${busy ? "disabled" : ""}>Stop Key</button>` : ""}
          </div>
        </article>`;
    }).join("")}</div>`;
  }

  function renderForm(): string {
    return `
      <form class="workflow-form" data-agent-form>
        <h4>Make a Key</h4>
        <label>Name of the agent <input type="text" name="name" maxlength="80" required autocomplete="off" value="${escape(draft.name)}" placeholder="Records helper" /></label>
        <label>The key ends after
          <select name="days">${[["7", "7 days"], ["30", "30 days"], ["90", "90 days"], ["365", "1 year"]].map(([value, label]) =>
            `<option value="${value}" ${draft.days === value ? "selected" : ""}>${label}</option>`).join("")}</select>
        </label>
        <fieldset>
          <legend>What the agent may use</legend>
          <p>Choose only the parts that this agent needs. An agent that may look can read private records in that part.</p>
          <div class="setup-actions">
            <button type="button" class="secondary-action" data-agent-action="all-read">Look at All Parts</button>
            <button type="button" class="secondary-action" data-agent-action="all-draft">Look and Draft in All Parts</button>
            <button type="button" class="secondary-action" data-agent-action="all-none">Clear</button>
          </div>
          ${settings.parts.map((part: any) => `
            <label>${escape(part.name)}
              <select data-agent-part="${escape(part.id)}">${LEVELS.filter(([level]) => !level || part.access.includes(level)).map(([level, label]) =>
                `<option value="${level}" ${(draft.levels[part.id] || "") === level ? "selected" : ""}>${label}</option>`).join("")}</select>
            </label>`).join("")}
        </fieldset>
        <button type="submit" class="primary-action" ${busy ? "disabled" : ""}>Make Key</button>
      </form>`;
  }

  function renderHistory(): string {
    if (history === null) {
      return `<button type="button" class="secondary-action" data-agent-action="history" ${busy ? "disabled" : ""}>Show History</button>`;
    }
    const rows = history;
    return `
      <button type="button" class="secondary-action" data-agent-action="history" ${busy ? "disabled" : ""}>Refresh History</button>
      ${rows.length ? `<div class="agent-history" tabindex="0" role="region" aria-label="Agent history"><table>
        <thead><tr><th scope="col">Time</th><th scope="col">Agent</th><th scope="col">Action</th><th scope="col">Result</th></tr></thead>
        <tbody>${rows.map((row: any) => `<tr><td>${escape(when(row.timestamp_unix_ms))}</td><td>${escape(row.token_name || "Unknown")}</td>
          <td>${escape(String(row.path_or_tool).replace(/^mcp:(tool:)?/, ""))}</td><td>${escape(OUTCOMES[row.outcome] || row.outcome)}</td></tr>`).join("")}</tbody>
      </table></div>` : '<p class="empty-note">No agent has used Townlight.</p>'}`;
  }

  function body(): string {
    const status = `<p role="${failed ? "alert" : "status"}" data-agent-message>${escape(message)}</p>`;
    if (!settings) {
      return `${status}${failed ? '<button type="button" class="secondary-action" data-agent-action="reload">Try Again</button>'
        : "<p>Townlight reads the agent settings.</p>"}`;
    }
    const on = settings.policy.delegated_agents_enabled === true;
    return `
      <div class="empty-note">
        <span class="${on ? "status-ok" : "status-warn"}" data-agent-state>${on ? "On" : "Off"}</span>
        <p>${on ? "Agents with an active key can use Townlight on this computer." : "No agent can use Townlight. Saved keys wait until you turn this on."}</p>
        <button type="button" class="${on ? "secondary-action" : "primary-action"}" data-agent-action="switch" ${busy ? "disabled" : ""}>${on ? "Turn Off Agent Access" : "Turn On Agent Access"}</button>
      </div>
      ${status}
      ${renderSecret()}
      <h3>Agent Keys</h3>
      ${renderKeys()}
      ${renderForm()}
      <h3>History</h3>
      ${renderHistory()}`;
  }

  function render(): string {
    return `
      <section class="section-band" data-agent-access aria-labelledby="agent-access-title">
        <div class="section-title">
          <h2 id="agent-access-title">Agent Access</h2>
          <p>An agent is an AI helper, such as Claude. It can look at city work and save drafts. Only people can approve, release, publish, send, pay or delete.</p>
        </div>
        <div data-agent-body>${body()}</div>
      </section>`;
  }

  function refresh(): void {
    const place = root?.isConnected ? root.querySelector<HTMLElement>("[data-agent-body]") : null;
    if (!place) return;
    const active = document.activeElement as HTMLElement | null;
    const focused = active && place.contains(active)
      ? (["data-agent-part", "data-agent-action", "name"].map((name) => active.hasAttribute(name)
        ? `[${name}="${CSS.escape(active.getAttribute(name) as string)}"]` : "").find(Boolean) || "") : "";
    place.innerHTML = body();
    if (focused) place.querySelector<HTMLElement>(focused)?.focus({ preventScroll: true });
  }

  async function run(work: () => Promise<string>): Promise<boolean> {
    if (busy) return false;
    const mine = visit;
    busy = true;
    failed = false;
    refresh();
    try {
      const text = await work();
      if (mine === visit) message = text;
      return mine === visit;
    } catch (error) {
      if (mine === visit) { failed = true; message = problem(error); }
      return false;
    } finally {
      if (mine === visit) { busy = false; refresh(); }
    }
  }

  async function load(): Promise<void> {
    const mine = visit;
    await run(async () => {
      const found = await call("settings");
      if (mine === visit) settings = found;
      return "";
    });
  }

  async function copy(text: string, done: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      failed = false;
      message = done;
    } catch {
      failed = true;
      message = "Townlight could not copy. Select the text and copy it.";
    }
    refresh();
  }

  function setup(value: string): string {
    return JSON.stringify({ mcpServers: { townlight: { type: "http", url: ADDRESS + settings.endpoint,
      headers: { Authorization: `Bearer ${value}` } } } }, null, 2);
  }

  async function act(action: string, id: string): Promise<void> {
    const mine = visit;
    if (action === "reload") return load();
    if (action === "copy-key" && secret) return copy(secret.value, "The key is copied.");
    if (action === "copy-setup" && secret) return copy(setup(secret.value), "The setup is copied. It has the key in it.");
    if (action === "hide-key") { secret = null; message = ""; return refresh(); }
    if (action.startsWith("all-")) {
      const level = action.slice(4);
      draft.levels = Object.fromEntries(settings.parts.map((part: any) =>
        [part.id, level === "none" ? "" : part.access.includes(level) ? level : "read"]));
      return refresh();
    }
    if (action === "switch") {
      const on = settings.policy.delegated_agents_enabled !== true;
      await run(async () => {
        const policy = await call("save-policy", { payload: { delegated_agents_enabled: on } });
        if (mine === visit) settings.policy = policy;
        return on ? "Agent access is on." : "Agent access is off. All agents stopped.";
      });
    } else if (action === "stop-key") {
      await run(async () => {
        const { token } = await call("stop-key", { token_id: id });
        if (mine === visit) settings.tokens = settings.tokens.map((key: any) => key.id === id ? token : key);
        return `The key for ${token.name} is stopped.`;
      });
    } else if (action === "history") {
      await run(async () => {
        const found = await call("history");
        if (mine === visit) history = Array.isArray(found?.entries) ? found.entries : [];
        return "";
      });
    }
  }

  async function makeKey(): Promise<void> {
    const mine = visit;
    const scopes = settings.parts.flatMap((part: any) => {
      const level = draft.levels[part.id];
      return level === "draft" ? [`${part.id}:read`, `${part.id}:draft`] : level ? [`${part.id}:read`] : [];
    });
    if (!scopes.length) {
      failed = true;
      message = "Choose a minimum of one part for this agent.";
      return refresh();
    }
    const made = await run(async () => {
      const found = await call("make-key", {
        payload: { name: draft.name.trim(), scopes, ttl_seconds: Number(draft.days) * DAY } });
      if (mine === visit) {
        settings.tokens = [...settings.tokens, found.token];
        secret = { name: found.token.name, value: found.bearer_token };
        draft = emptyDraft();
      }
      return settings.policy.delegated_agents_enabled ? "The key is ready." : "The key is ready. Turn on agent access to use it.";
    });
    if (made) root?.querySelector<HTMLInputElement>("[data-agent-secret-value]")?.select();
  }

  async function bind(place: ParentNode): Promise<void> {
    const found = place.querySelector<HTMLElement>("[data-agent-access]");
    if (!found || found === root) return;
    root = found;
    found.addEventListener("click", (event) => {
      const button = (event.target as HTMLElement).closest<HTMLButtonElement>("[data-agent-action]");
      if (button && !button.disabled) void act(button.dataset.agentAction as string, button.dataset.agentId || "");
    });
    const remember = (event: Event) => {
      const field = event.target as HTMLInputElement | HTMLSelectElement;
      if (field.dataset.agentPart) draft.levels[field.dataset.agentPart] = field.value;
      else if (field.name === "name") draft.name = field.value;
      else if (field.name === "days") draft.days = field.value;
    };
    found.addEventListener("input", remember);
    found.addEventListener("change", remember);
    found.addEventListener("submit", (event) => { event.preventDefault(); void makeKey(); });
    if (!settings) await load();
  }

  function reset(): void {
    visit += 1;
    root = null; settings = null; history = null; secret = null; message = ""; failed = false; busy = false;
    draft = emptyDraft();
  }

  return { render, bind, reset };
}
