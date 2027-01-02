/** The town website in the request pile: the settings, and the private page of one requester.
 *  A person ticks and presses each time. A new private link lives only in `view.link`. */
import {
  ANSWER,
  choicesOf,
  isLive,
  REASON_LIMIT,
  releaseName,
  releasesOf,
  renderPrivatePage,
  renderWebsiteSettings,
  siteId,
} from "./pile-website-render.ts";

type ErrorInfo = { kind: string; message: string; again?: boolean; document?: string };

export type WebsiteHost = {
  client: any;
  q: (selector: string) => HTMLElement | null;
  announce: (message: string) => void;
  tell: (message: string, place?: string) => void;
  describeError: (error: unknown) => ErrorInfo;
  /** Draws all boxes and keeps the focus and the typing. */
  draw: () => void;
  session: () => object;
  numberOf: (id: string) => string;
  /** The details of the open request, or null. */
  detail: () => any;
  /** The details that a write gave back. They take the place of the ones on the screen. */
  adopt: (id: string, detail: any) => void;
  readDetails: (id: string) => Promise<ErrorInfo | null>;
  settings: () => any;
  settingsOpen: () => boolean;
  /** New pile settings from a write. The typing in the other settings stays. */
  adoptSettings: (settings: any) => void;
  listChanged: () => void;
  tellAway: (request: { id: string; number: string }, kind: string, message: string, document?: string) => void;
  /** "Do not offer this copy any more" in the box "Released copies". */
  canStop: (copyId: string) => boolean;
  openStop: (copyId: string) => void;
  /** The number of the earlier request where a person can stop this copy, or nothing. */
  stopAt: (copyId: string) => string;
};

const TOKEN = /^[A-Za-z0-9_-]{43}$/;
const LOOK_EVERY = 5000;

export function createWebsiteDesk(host: WebsiteHost) {
  const { client, q, announce, describeError } = host;
  let view: any = null;
  /** Reasons that nobody saved, also of requests that are not on the screen. */
  let texts = new Map<string, any>();
  let site = blankSettings();
  /** Another object when the pile is not on the screen any more. */
  let screen = {};
  let timer = 0;
  const drawn = new WeakMap<Element, string>();

  function blankSettings(): any {
    return { connection: null, connectionError: null, loading: false, load: 0, busy: "", notice: null, draft: undefined };
  }

  const reasonKey = (id: string, release: string): string => `site:${id}:${release}`;
  const reasonOf = (release: string): string => texts.get(reasonKey(view?.id, release))?.text ?? "";
  const requestOf = (id: string): { id: string; number: string } => ({
    id,
    get number() {
      return host.numberOf(id) || "this request";
    },
  });
  const pageOf = (): any => (view && host.detail()?.id === view.id ? host.detail().website : null) || null;

  // ---- drawing ----------------------------------------------------------

  function put(box: Element, html: string): void {
    // The same content is not drawn again. So a screen reader does not say it twice.
    if (drawn.get(box) === html) return;
    box.innerHTML = html;
    drawn.set(box, html);
  }

  const setValue = (selector: string, value: string): void => {
    const field = q(selector) as HTMLTextAreaElement | null;
    if (field && field.value !== value) field.value = value;
  };

  /** A tick is for the facts that were on the screen. When they change, a person ticks again. */
  function dropOldTicks(page: any): void {
    const facts = new Map(choicesOf(page).map((item) => [item.key, item]));
    let dropped = false;
    for (const [key, fact] of view.ticked) {
      const now: any = facts.get(key);
      if (!now?.can_put || JSON.stringify(now) !== fact) dropped = view.ticked.delete(key) || dropped;
    }
    if (dropped && !view.notices.page) {
      view.notices.page = { kind: "warn", message: "Something changed, so a tick is cleared. Look again, then tick again." };
      announce(view.notices.page.message);
    }
  }

  function mount(): void {
    const box = q("[data-pile-website]");
    const page = pageOf();
    if (box) {
      if (page) {
        dropOldTicks(page);
        put(box, renderPrivatePage(page, { ...view, connection: site.connection, reason: reasonOf, canStop: host.canStop, stopAt: host.stopAt }));
        box.querySelectorAll<HTMLTextAreaElement>("[data-site-reason]").forEach((field) => {
          const text = reasonOf(field.dataset.siteReason || "");
          if (field.value !== text) field.value = text;
        });
        // The link is a value and never HTML, so it is not in `drawn`.
        setValue("#pile-site-link", view.link);
      } else put(box, "");
    }
    const settings = q("[data-pile-site]");
    if (settings) {
      const saved = host.settings()?.website || null;
      put(settings, renderWebsiteSettings({ ...site, saved, typing: document.activeElement?.id === "pile-site-help-text" }));
      setValue("#pile-site-help-text", site.draft ?? saved?.contact ?? "");
    }
  }

  const inside = (): boolean => {
    const active = document.activeElement;
    return !active || active === document.body || Boolean(
      active.closest?.("[data-pile-website], [data-pile-site]") || active.matches?.("[data-pile-panel]"),
    );
  };

  /** Draws, says the result, and puts the focus on the next sensible place. */
  function moveOn(message: string, target: string, fallback = "#pile-site-page-heading"): void {
    const mine = inside();
    host.draw();
    announce(message);
    if (!mine) return;
    const next = q(target) as HTMLButtonElement | null;
    (next && !next.disabled ? next : q(fallback))?.focus();
  }

  const at = (what: string, id = ""): string => `#${CSS.escape(siteId(what, id))}`;

  // ---- one request ------------------------------------------------------

  function open(id: string): void {
    view = { id, busy: "", notices: {}, ticked: new Map<string, string>(), forms: new Set<string>(), days: 0, link: "" };
    // The reasons that were typed before show again.
    for (const entry of texts.values()) if (entry.id === id) view.forms.add(entry.release);
  }

  /** A request from the website is on the screen: its link needs the address of the website. */
  function detailsShown(): void {
    if (pageOf() && !site.connection && !site.loading) void readConnection();
  }

  const reloadNotice = (info: ErrorInfo): any => ({
    kind: info.kind === "conflict" ? "conflict" : "error",
    message: info.message,
    document: info.document,
    ...(info.kind === "permission" ? {} : { actionLabel: "Look again", actionAttr: 'data-site-action="reload" id="pile-site-reload"' }),
  });

  /** The shared end of a write that failed. */
  function failed(own: any, place: string, what: string, error: unknown): void {
    own.busy = "";
    const info = describeError(error);
    if (view !== own) {
      const request = requestOf(own.id);
      host.tellAway(request, "error", `Look at ${request.number} again. ${what} is not confirmed. ${info.message}`, info.document);
      return;
    }
    // Nobody knows what is on the page now. A person looks and ticks again.
    own.ticked.clear();
    own.notices[place] = reloadNotice(info);
    moveOn(info.message, "#pile-site-reload");
  }

  async function putOnPage(): Promise<void> {
    const own = view;
    const detail = host.detail();
    const page = pageOf();
    if (!own || !page || own.busy) return;
    dropOldTicks(page);
    const chosen = choicesOf(page).filter((item) => item.can_put && own.ticked.has(item.key));
    if (!chosen.length) {
      host.draw();
      return;
    }
    const session = host.session();
    const answer = chosen.some((item) => item.key === ANSWER);
    const copies = chosen.filter((item) => item.key !== ANSWER).map((item) => item.key);
    const before = new Set(releasesOf(page).map((release) => release.id));
    own.busy = "put";
    own.notices = {};
    host.draw();
    announce("Townlight checks the files and puts them on the page.");
    try {
      const saved = await client.putOnPrivatePage(own.id, {
        version: Number(detail.version),
        answer,
        copy_ids: copies,
        days: Number(own.days || page.days) || 30,
      });
      if (host.session() !== session) return;
      const fresh = releasesOf(saved?.website).filter((release) => !before.has(release.id) && isLive(release));
      const wanted = [...(answer ? [ANSWER] : []), ...copies].sort().join();
      const got = fresh.map((release) => (release.kind === ANSWER ? ANSWER : String(release.copy_id))).sort().join();
      if (saved?.id !== own.id || got !== wanted) throw { outcome_unknown: true };
      own.busy = "";
      own.ticked.clear();
      const what = [copies.length ? `${copies.length} file${copies.length === 1 ? "" : "s"}` : "", answer ? "the answer" : ""]
        .filter(Boolean)
        .join(" and ");
      const said = `${what.charAt(0).toUpperCase()}${what.slice(1)} ${chosen.length === 1 ? "is" : "are"} on the page. The requester is not told by email. Tell them in your usual way.`;
      host.listChanged();
      if (view !== own) {
        const request = requestOf(own.id);
        host.tellAway(request, "success", `For ${request.number}: ${said}`);
        if (view?.id === own.id) void host.readDetails(own.id);
        return;
      }
      own.notices.page = { kind: "success", message: said };
      host.adopt(own.id, saved);
      moveOn(said, at("release", fresh[0].id));
    } catch (error) {
      if (host.session() === session) failed(own, "page", "What you put on the private page", error);
    }
  }

  async function takeBack(release: any): Promise<void> {
    const own = view;
    const id = String(release.id);
    if (own.busy) return;
    const reason = reasonOf(id);
    const wrong = !reason.trim()
      ? "Write why you take this back."
      : Array.from(reason).length > REASON_LIMIT
        ? "The reason is longer than 2,000 characters. Make it shorter."
        : "";
    if (wrong) {
      own.notices[id] = { kind: "error", message: wrong };
      announce(wrong);
      host.draw();
      q(at("reason", id))?.focus();
      return;
    }
    const session = host.session();
    const name = releaseName(release);
    own.busy = `take:${id}`;
    delete own.notices[id];
    host.draw();
    try {
      const saved = await client.takeBackFromPrivatePage(own.id, id, reason);
      if (host.session() !== session) return;
      const now = releasesOf(saved?.website).find((other) => other.id === release.id);
      if (saved?.id !== own.id || now?.state !== "taken_back") throw { outcome_unknown: true };
      own.busy = "";
      texts.delete(reasonKey(own.id, id));
      own.forms.delete(id);
      host.listChanged();
      const letter = release.kind !== ANSWER && releasesOf(saved.website).some((other) => other.kind === ANSWER && other.state === "on_page");
      const said = `${name} is taken back.${letter ? " The answer letter is still on the page and can still name this file." : ""}`;
      if (view !== own) {
        const request = requestOf(own.id);
        host.tellAway(request, "success", `For ${request.number}: ${said}`);
        if (view?.id === own.id) void host.readDetails(own.id);
        return;
      }
      own.notices[id] = { kind: "success", message: `${name} is taken back.` };
      host.adopt(own.id, saved);
      moveOn(said, at("release", id));
    } catch (error) {
      if (host.session() === session) failed(own, id, `The take back of “${name}”`, error);
    }
  }

  // ---- the link ---------------------------------------------------------

  async function makeLink(): Promise<void> {
    const own = view;
    if (!own || own.busy || own.link || !pageOf()) return;
    const session = host.session();
    const shownOn = screen;
    own.busy = "link";
    delete own.notices.link;
    host.draw();
    let made = false;
    try {
      // The address first. Without it the old link would be gone and nobody could use the new one.
      const connection = await client.getWebsiteConnection();
      if (host.session() !== session) return;
      const origin = connection?.connected ? String(connection.origin || "") : "";
      if (view !== own || shownOn !== screen) {
        own.busy = "";
        host.draw();
        return;
      }
      site.connection = connection;
      if (!/^https?:\/\/[^/\s]+$/.test(origin)) {
        own.busy = "";
        own.notices.link = { kind: "error", message: "This PC has no address of the town website, so it cannot make a link. The old link still works." };
        moveOn(own.notices.link.message, "#pile-site-link-heading");
        return;
      }
      made = true;
      const answer = await client.makeNewPrivateLink(own.id, Number(host.detail()?.version));
      if (host.session() !== session) return;
      own.busy = "";
      const good = TOKEN.test(String(answer?.token)) && answer.path === `/records-requests/private/${answer.token}/`;
      if (!good) throw { outcome_unknown: true };
      if (view !== own || shownOn !== screen) {
        // Nobody asked for it on this screen any more. The secret ends here.
        const request = requestOf(own.id);
        host.tellAway(
          request,
          "warn",
          `A new private link for ${request.number} was made, but you left before it was shown. The old link does not work any more. Make another link for the requester.`,
        );
        if (view?.id === own.id) void host.readDetails(own.id);
        return;
      }
      own.link = `${origin}${answer.path}`;
      host.draw();
      announce("The new private link is ready. The old link does not work any more.");
      (q("#pile-site-link") as HTMLTextAreaElement | null)?.focus();
      void host.readDetails(own.id);
    } catch (error) {
      if (host.session() !== session) return;
      const info = describeError(error);
      if (made && !["conflict", "invalid", "permission", "not-found"].includes(info.kind)) {
        info.message = `${info.message} The old link may not work any more. Look again, then make another link.`;
      }
      failed(own, "link", "The new private link", Object.assign(new Error(info.message), { code: codeOf(info.kind), document: info.document }));
    }
  }

  const codeOf = (kind: string): string =>
    ({ conflict: "conflict", permission: "access-denied", invalid: "invalid-input", "not-found": "not-found" })[kind] || "not-finished";

  /** The link leaves the screen and the memory. */
  function dropLink(): void {
    if (!view?.link) return;
    view.link = "";
    // The field and the print sheet hold it too.
    setValue("#pile-site-link", "");
    dropSheet();
  }

  async function copyLink(): Promise<void> {
    const own = view;
    if (!own?.link) return;
    try {
      await navigator.clipboard.writeText(own.link);
      if (view !== own || !own.link) return;
      own.notices.link = { kind: "success", message: "The link is copied. It stays on the clipboard until you copy something else." };
    } catch {
      if (view !== own || !own.link) return;
      own.notices.link = { kind: "error", message: "Townlight could not copy the link. It is marked now. Press Ctrl+C." };
      host.draw();
      const field = q("#pile-site-link") as HTMLTextAreaElement | null;
      field?.focus();
      field?.select();
    }
    host.draw();
    announce(own.notices.link.message);
  }

  const PRINTING = "is-printing-private-link";

  function dropSheet(): void {
    document.documentElement.classList.remove(PRINTING);
    document.querySelectorAll("[data-site-print]").forEach((sheet) => sheet.remove());
  }

  /** Prints one small sheet with the link and nothing else of the screen. */
  function printLink(): void {
    if (!view?.link) return;
    dropSheet();
    const sheet = document.createElement("div");
    sheet.className = "pile-site-print";
    sheet.dataset.sitePrint = "";
    for (const [tag, text] of [
      ["h1", `Records request ${host.numberOf(view.id)}`],
      ["p", "This is your private link:"],
      ["p", view.link],
      ["p", "Keep it private. Anyone with this link can open your request and your files."],
    ]) {
      const element = document.createElement(tag);
      element.textContent = text;
      sheet.append(element);
    }
    document.body.append(sheet);
    document.documentElement.classList.add(PRINTING);
    window.addEventListener("afterprint", dropSheet, { once: true });
    try {
      window.print();
    } catch {
      dropSheet();
    }
  }

  // ---- settings ---------------------------------------------------------

  /** Does the website still have to hear what was saved here? */
  const behind = (): boolean => {
    const saved = host.settings()?.website;
    const now = site.connection;
    return Boolean(saved && now?.connected && Boolean(saved.on) !== now.told_open);
  };

  function stopWatch(): void {
    if (timer) window.clearTimeout(timer);
    timer = 0;
  }

  function watch(): void {
    stopWatch();
    if (!host.settingsOpen() || !(behind() || (site.connection?.connected && !site.connection.answers_now))) return;
    timer = window.setTimeout(() => {
      if (host.settingsOpen() && q("[data-pile-site]")) void readConnection();
    }, LOOK_EVERY);
  }

  async function readConnection(said = false): Promise<void> {
    const own = site;
    const load = ++own.load;
    own.loading = true;
    if (said) host.draw();
    try {
      const connection = await client.getWebsiteConnection();
      if (site !== own || own.load !== load) return;
      own.connection = connection || null;
      own.connectionError = null;
    } catch (error) {
      if (site !== own || own.load !== load) return;
      own.connectionError = describeError(error);
      own.connection = null;
    }
    own.loading = false;
    host.draw();
    if (said) announce("The state of the town website is read again.");
    watch();
  }

  function openSettings(): void {
    site.notice = null;
    void readConnection();
  }

  async function saveSettings(what: "on" | "off" | "contact"): Promise<void> {
    const own = site;
    const saved = host.settings()?.website;
    if (!saved || own.busy) return;
    const typed = own.draft ?? saved.contact ?? "";
    if (what !== "off" && !typed.trim()) {
      own.notice = { kind: "error", message: "Write first who helps people: the name of the office, a phone number or an email." };
      announce(own.notice.message);
      host.draw();
      q("#pile-site-help-text")?.focus();
      return;
    }
    const session = host.session();
    const on = what !== "off";
    // Turning off never publishes a text that is only half written.
    const contact = what === "off" ? String(saved.contact || "") : typed;
    own.busy = what;
    own.notice = null;
    host.draw();
    try {
      const settings = await client.saveWebsite(on, contact, Number(saved.version) || 0);
      if (host.session() !== session || site !== own) return;
      own.busy = "";
      if (Boolean(settings?.website?.on) !== on) throw { outcome_unknown: true };
      if (what !== "off" && own.draft === typed) own.draft = undefined;
      host.adoptSettings(settings);
      const message = {
        on: "Saved. The website opens the page for requests as soon as Townlight tells it.",
        off: "Saved. The website closes new requests as soon as Townlight tells it. People can still open the requests they already sent.",
        contact: "Saved. The website shows this text as soon as Townlight tells it.",
      }[what];
      own.notice = { kind: "success", message };
      moveOn(message, "#pile-site-heading", "#pile-site-heading");
      host.listChanged();
      void readConnection();
    } catch (error) {
      if (host.session() !== session || site !== own) return;
      own.busy = "";
      const info = describeError(error);
      own.notice = {
        kind: info.kind === "conflict" ? "conflict" : "error",
        message: info.message,
        document: info.document,
        ...(["conflict", "unknown", "error"].includes(info.kind)
          ? { actionLabel: "Reload", actionAttr: 'data-site-action="settings-reload" id="pile-site-settings-reload"' }
          : {}),
      };
      moveOn(info.message, "#pile-site-settings-reload", "#pile-site-heading");
    }
  }

  async function resumeConnection(): Promise<void> {
    const own = site;
    if (own.busy) return;
    const session = host.session();
    own.busy = "resume";
    own.notice = null;
    host.draw();
    try {
      const connection = await client.resumeWebsite();
      if (host.session() !== session || site !== own) return;
      own.connection = connection;
      own.notice = connection?.paused
        ? { kind: "error", message: "The website connection is still off. Try again." }
        : { kind: "success", message: "Saved. Townlight connects to the website again." };
    } catch (error) {
      if (host.session() !== session || site !== own) return;
      const info = describeError(error);
      own.notice = { kind: "error", message: info.message, document: info.document };
    }
    own.busy = "";
    moveOn(own.notice.message, "#pile-site-heading", "#pile-site-heading");
    void readConnection();
  }

  async function reloadSettings(): Promise<void> {
    const own = site;
    if (own.busy) return;
    own.busy = "reload";
    host.draw();
    try {
      const settings = await client.getSettings();
      if (site !== own) return;
      host.adoptSettings(settings);
      own.notice = { kind: "info", message: "The website settings are read again. Your typing is kept." };
    } catch (error) {
      if (site !== own) return;
      const info = describeError(error);
      own.notice = { kind: "error", message: info.message, document: info.document };
    }
    own.busy = "";
    moveOn(own.notice.message, "#pile-site-heading", "#pile-site-heading");
    void readConnection();
  }

  // ---- events -----------------------------------------------------------

  function onClick(event: MouseEvent): boolean {
    const pressed = (event.target as HTMLElement | null)?.closest<HTMLElement>("[data-site-action]");
    if (!pressed) return false;
    // The second half of a double click must not press the button that came in its place.
    if (event.detail > 1) return true;
    const action = pressed.dataset.siteAction || "";
    const id = pressed.dataset.id || "";
    if (action === "on" || action === "off" || action === "contact") {
      void saveSettings(action);
      return true;
    }
    if (action === "connection") {
      void readConnection(true);
      return true;
    }
    if (action === "resume") {
      void resumeConnection();
      return true;
    }
    if (action === "settings-reload") {
      void reloadSettings();
      return true;
    }
    if (!view) return true;
    const release = releasesOf(pageOf()).find((item) => String(item.id) === id);
    switch (action) {
      case "put":
        void putOnPage();
        break;
      case "take-form":
        if (!release || view.busy) break;
        view.forms.add(id);
        delete view.notices[id];
        host.draw();
        q(at("reason", id))?.focus();
        break;
      case "take-cancel":
        view.forms.delete(id);
        texts.delete(reasonKey(view.id, id));
        delete view.notices[id];
        moveOn("Nothing changed.", at("take-form", id));
        break;
      case "take":
        if (release) void takeBack(release);
        break;
      case "everybody":
        if (release?.copy_id) host.openStop(String(release.copy_id));
        break;
      case "new-link":
        void makeLink();
        break;
      case "copy-link":
        void copyLink();
        break;
      case "print-link":
        printLink();
        break;
      case "hide-link":
        dropLink();
        delete view.notices.link;
        moveOn("The link is gone from this screen.", "#pile-site-link-heading");
        break;
      case "reload": {
        const own = view;
        if (own.busy) break;
        announce("Reading the request again.");
        void host.readDetails(own.id).then((problem) => {
          if (view !== own) return;
          own.notices = problem ? { page: reloadNotice(problem) } : {};
          moveOn(problem ? problem.message : "The request is read again.", "#pile-site-page-heading");
        });
        break;
      }
      default:
        break;
    }
    return true;
  }

  function onInput(event: Event): boolean {
    const field = event.target as HTMLTextAreaElement;
    if (field.id === "pile-site-help-text") {
      const saved = String(host.settings()?.website?.contact ?? "");
      site.draft = field.value === saved ? undefined : field.value;
      // Change only the button. A new drawing would disturb a person who types.
      q('[data-site-action="contact"]')?.toggleAttribute(
        "disabled",
        site.draft === undefined || Boolean(site.busy),
      );
      return true;
    }
    const release = field.dataset?.siteReason;
    if (!release || !view) return false;
    const key = reasonKey(view.id, release);
    if (field.value.trim()) {
      const found = releasesOf(pageOf()).find((item) => String(item.id) === release);
      texts.set(key, { key, type: "site", id: view.id, release, title: releaseName(found), number: host.numberOf(view.id), text: field.value });
    } else texts.delete(key);
    q(at("take", release))?.toggleAttribute("disabled", !field.value.trim() || Boolean(view.busy));
    return true;
  }

  function onChange(event: Event): boolean {
    const field = event.target as HTMLInputElement;
    if (field.id === "pile-site-days") {
      if (view) view.days = Number(field.value);
      return true;
    }
    const key = field.dataset?.siteTick;
    if (!key || !view) return false;
    const item = choicesOf(pageOf()).find((one) => one.key === key);
    if (field.checked && item?.can_put && !view.busy) view.ticked.set(key, JSON.stringify(item));
    else view.ticked.delete(key);
    delete view.notices.page;
    host.draw();
    return true;
  }

  const named = (entry: any): any => ({
    ...entry,
    label: `your reason for taking back “${entry.title}” in ${host.numberOf(entry.id) || entry.number || "a request"}`,
  });

  return {
    open,
    detailsShown,
    openSettings,
    /** Is this the open request, and did it come from the website? */
    fromWebsite: (id: string): boolean => view?.id === id && Boolean(pageOf()),
    copyStopped: (id: string): void => {
      const own = view;
      if (own?.id !== id || !pageOf()) return;
      void host.readDetails(id).then((problem) => {
        if (!problem || view !== own) return;
        // The box can be out of date now, so it says so.
        own.notices.page = reloadNotice(problem);
        host.draw();
      });
    },
    mount,
    onClick,
    onInput,
    onChange,
    unsaved: (): any[] => Array.from(texts.values()).filter((entry) => entry.id !== view?.id).map(named),
    names: (): string[] => [
      ...Array.from(texts.values()).map((entry) => named(entry).label),
      ...(site.draft === undefined ? [] : ["the help text for the town website"]),
    ],
    has: (key: string): boolean => texts.has(key),
    find: (key: string): any => texts.get(key) || null,
    drop: (key: string): boolean => texts.delete(key),
    leave: (keeps: string): void => {
      for (const entry of texts.values()) {
        if (entry.id === view?.id) host.tell(`${named(entry).label.replace(/^y/, "Y")} is not saved. ${keeps}`, entry.key);
      }
      dropLink();
      view = null;
    },
    /** The pile is not on the screen any more: another tab, another area, or the public side. */
    hide: (): void => {
      screen = {};
      dropLink();
      stopWatch();
    },
    reset: (): void => {
      screen = {};
      dropLink();
      stopWatch();
      view = null;
      texts = new Map();
      site = blankSettings();
    },
  };
}
