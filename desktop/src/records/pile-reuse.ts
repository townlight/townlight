/** The boxes about released copies: "These copies were released before" on an open request, and
 *  "Released copies" on an answered one. A person decides for one copy at a time. */
import {
  canAttach,
  copyNotice,
  copyTitle,
  isOffered,
  isOpenQuestion,
  isRedacted,
  oneLine,
  outgoing,
  titleOpen,
  QUESTION,
  REASON_LIMIT,
  renderReuse,
  reuseId,
  TITLE_LIMIT,
} from "./pile-reuse-render.ts";

type ErrorInfo = { kind: string; message: string; again?: boolean; document?: string };

export type ReuseHost = {
  client: any;
  q: (selector: string) => HTMLElement | null;
  announce: (message: string) => void;
  /** Says words that more words of the answer box can follow. */
  tell: (message: string, place?: string) => void;
  describeError: (error: unknown) => ErrorInfo;
  /** Draws all boxes and keeps the focus and the typing. */
  draw: () => void;
  isAnswered: (id: string) => boolean;
  numberOf: (id: string) => string;
  /** Another object after a change of the signed-in person. */
  session: () => object;
  running: () => boolean;
  /** Locks the letter of this request while a copy is attached. False: the letter is busy now. */
  lock: (id: string) => boolean;
  /** Opens the letter again. With `said` the request has a new copy, and its answer is read again.
   *  `reread`: it can have a new copy, so the answer is read again too. */
  unlock: (id: string, said: string, reread?: boolean) => void;
  /** Reads the answer of an open request again, and these copies with it. */
  reread: (id: string) => Promise<void>;
  /** A person said that a copy must not go out any more. It also leaves the private pages. */
  copyStopped: (id: string) => void;
  /** An answer came for a request that is not on the screen. */
  tellAway: (request: { id: string; number: string }, kind: string, message: string, document?: string) => void;
};

const SAID: Record<string, string> = {
  anyone: "Saved. Anyone who asks may have this copy.",
  requester_only: "Saved. Townlight does not offer this copy to others.",
  withdrawn: "Saved. Townlight does not offer this copy any more.",
};

const escapeId = (value: string): string => `#${CSS.escape(value)}`;

export function createReuseDesk(host: ReuseHost) {
  const { client, q, announce, describeError } = host;
  let view: any = null;
  /** Reasons that nobody saved, also of requests that are not on the screen. */
  let texts = new Map<string, any>();
  /** Requests that get a copy at this moment: request id, then copy id. */
  let attaching = new Map<string, string>();
  const drawn = new WeakMap<Element, string>();

  const textKey = (what: string, id: string, copyId: string): string => `reuse:${what}:${id}:${copyId}`;
  const textOf = (what: string, copyId: string): string => texts.get(textKey(what, view?.id, copyId))?.text ?? "";
  const findCopy = (copyId: string): any =>
    (host.isAnswered(view?.id) ? view?.copies : view?.offers?.items)?.find((copy: any) => copy?.copy_id === copyId) || null;

  function blank(id: string): any {
    return {
      id,
      load: 0,
      copies: null,
      copiesError: null,
      offers: null,
      offersError: null,
      busy: "",
      notices: {},
      /** Copies whose question waits: "Decide later". */
      later: new Set<string>(),
      /** The open form of a copy: "choose", "stop" or "title". */
      forms: {},
      /** "I checked: this copy is not about ..." Never ticked in advance. */
      checked: new Set<string>(),
      history: {},
    };
  }

  // ---- drawing ----------------------------------------------------------

  /** Texts of this request whose field is not on the screen. They must not disappear in silence. */
  function leftTexts(answered: boolean): any[] {
    return Array.from(texts.values()).filter((entry) => {
      if (entry.id !== view.id || !entry.text) return false;
      if (answered) return !(entry.what === "stop-reason" && view.forms[entry.copyId] === "stop" && findCopy(entry.copyId));
      const offer = findCopy(entry.copyId);
      if (!offer || offer.attached) return true;
      return entry.what === "title" ? !titleOpen(offer, view.forms, textOf) : !(entry.what === "reason" && isRedacted(offer));
    });
  }

  function mount(): void {
    const box = q("[data-pile-reuse]");
    if (!box) return;
    const answered = Boolean(view && host.isAnswered(view.id));
    const html = view
      ? renderReuse({
          ...view,
          answered,
          left: leftTexts(answered),
          text: textOf,
          attaching: attaching.get(view.id) || "",
          locked: attaching.has(view.id),
        })
      : "";
    // The same content is not drawn again. So a screen reader does not say it twice.
    if (drawn.get(box) !== html) {
      box.innerHTML = html;
      drawn.set(box, html);
    }
    box.querySelectorAll<HTMLTextAreaElement>("[data-reuse-text]").forEach((field) => {
      const text = textOf(field.dataset.reuseText || "", field.dataset.copy || "");
      if (field.value !== text) field.value = text;
    });
    box.querySelectorAll<HTMLTextAreaElement>("[data-reuse-left]").forEach((field) => {
      field.value = texts.get(field.dataset.reuseLeft || "")?.text || "";
    });
  }

  /** Does the clerk see a button of the letter, and is the pointer not on something above it? */
  function letterInView(letter: HTMLElement | null, panel: HTMLElement | null): boolean {
    if (!letter || !panel || (panel.matches(":hover") && !letter.matches(":hover"))) return false;
    const { top, bottom } = panel.getBoundingClientRect();
    return Array.from(letter.querySelectorAll("button")).some((one) => {
      const place = one.getBoundingClientRect();
      return place.height > 0 && place.bottom > Math.max(top, 0) && place.top < Math.min(bottom, window.innerHeight);
    });
  }

  /** This box stands above the letter. The letter must not jump for a person who works in it, and
   *  no button of it may move under the pointer. */
  function drawAbove(): void {
    const letter = q("[data-pile-answer]");
    const panel = q("[data-pile-panel]");
    const holds = Boolean(letter?.contains(document.activeElement)) || letterInView(letter, panel);
    const before = letter?.getBoundingClientRect().top;
    host.draw();
    const now = q("[data-pile-answer]");
    if (holds && before !== undefined && now && panel) panel.scrollTop += now.getBoundingClientRect().top - before;
  }

  const inside = (): boolean => {
    const active = document.activeElement;
    // A second click on a button that is off now puts the focus on the panel itself.
    return !active || active === document.body || Boolean(active.closest?.("[data-pile-reuse]") || active.matches?.("[data-pile-panel]"));
  };

  /** Draws, says the result, and puts the focus on the next sensible place. */
  function moveOn(message: string, target: string): void {
    const mine = inside();
    host.draw();
    announce(message);
    if (mine) (q(target) || q("#pile-reuse-heading") || q("#pile-answer-heading"))?.focus();
  }

  const headingOf = (copyId: string): string => escapeId(reuseId("copy", copyId));

  // ---- reading ----------------------------------------------------------

  function open(id: string): void {
    view = blank(id);
    void read(id);
  }

  /** Reads the copies again. The request never waits for it. */
  async function read(id: string): Promise<void> {
    const own = view;
    if (!own || own.id !== id) return;
    const load = ++own.load;
    const first = !own.copies && !own.offers;
    const answered = host.isAnswered(id);
    const [copies, offers] = await Promise.allSettled([
      client.getRequestCopies(id),
      answered ? Promise.resolve(null) : client.getReleasedBefore(id),
    ]);
    if (view !== own || own.load !== load) return;
    own.copiesError = null;
    own.offersError = null;
    if (copies.status === "fulfilled" && Array.isArray(copies.value?.items)) {
      const old = new Map((own.copies || []).map((copy: any) => [copy.copy_id, JSON.stringify(copy)]));
      own.copies = copies.value.items;
      // A tick is for the facts that were on the screen.
      for (const copy of own.copies) if (old.get(copy.copy_id) !== JSON.stringify(copy)) own.checked.delete(copy.copy_id);
    } else {
      own.copiesError = describeError(copies.status === "rejected" ? copies.reason : new Error(""));
    }
    if (offers.status === "rejected") {
      own.offersError = describeError(offers.reason);
      // An old offer must not stay when nobody knows if it still counts.
      own.offers = null;
    } else if (offers.value) {
      own.offers = offers.value;
    }
    drawAbove();
    const count = host.isAnswered(id) ? 0 : (own.offers?.items || []).filter((offer: any) => !offer.attached).length;
    if (first && count) {
      host.tell(
        count === 1
          ? "1 copy was released before for the same request. It is above the answer."
          : `${count} copies were released before for the same request. They are above the answer.`,
      );
    }
  }

  const questions = (): any[] =>
    view && host.isAnswered(view.id)
      ? (view.copies || []).filter((copy: any) => isOpenQuestion(copy) && !view.later.has(copy.copy_id))
      : [];

  /** After the closing. True when a person can say something about a copy now. */
  async function readAfterClose(id: string): Promise<boolean> {
    // The facts of before the closing do not count any more.
    if (view?.id === id) view.copies = null;
    await read(id);
    return Boolean(view?.id === id && (questions().length || view.copiesError));
  }

  /** Goes to the first question. It blocks nothing. The request is closed already. */
  function ask(said: string): void {
    const [next] = questions();
    announce(next ? `${said} ${QUESTION}` : said);
    const active = document.activeElement;
    if (!inside() && !active?.closest?.("[data-pile-answer]")) return;
    q(next ? headingOf(next.copy_id) : "#pile-reuse-heading")?.focus();
  }

  // ---- writing ----------------------------------------------------------

  /** For words that come later. The number is read then, because it can load after the press. */
  const requestOf = (id: string): { id: string; number: string } => ({
    id,
    get number() {
      return host.numberOf(id);
    },
  });

  /** The version on the screen can be old after an error, so offer to read again. */
  const problem = (info: ErrorInfo, copyId: string): any =>
    copyNotice(
      info.kind === "conflict" ? "conflict" : "error",
      info.message,
      copyId,
      info.kind === "permission" ? "" : "reload",
      "Reload",
      info.document,
    );

  function reasonProblem(reason: string, empty: string): string {
    if (!reason.trim()) return empty;
    return Array.from(reason).length > REASON_LIMIT
      ? "The reason is longer than 2,000 characters. Make it shorter."
      : "";
  }

  function refuse(copy: any, message: string, field: string): void {
    view.notices[copy.copy_id] = { kind: "error", message };
    announce(message);
    host.draw();
    q(escapeId(reuseId(field, copy.copy_id)))?.focus();
  }

  async function decide(copy: any, audience: "anyone" | "requester_only" | "withdrawn"): Promise<void> {
    const own = view;
    const id = copy.copy_id;
    if (own.busy) return;
    const needsTick = audience === "anyone" && Boolean(copy.needs_check);
    if (needsTick && !own.checked.has(id)) {
      announce("Check the copy first. Then tick the box.");
      q(escapeId(reuseId("check", id)))?.focus();
      return;
    }
    const place = textKey("stop-reason", own.id, id);
    const reason = audience === "withdrawn" ? textOf("stop-reason", id) : "";
    const wrong = audience === "withdrawn" ? reasonProblem(reason, "Write why this copy must not be offered any more.") : "";
    if (wrong) {
      refuse(copy, wrong, "stop-reason");
      return;
    }
    const session = host.session();
    const request = requestOf(own.id);
    own.busy = `decide:${id}`;
    delete own.notices[id];
    host.draw();
    try {
      const saved = await client.saveCopyAudience(own.id, {
        copy_id: id,
        audience,
        reason,
        checked: needsTick,
        version: Number(copy.version) || 0,
      });
      if (host.session() !== session) return;
      own.busy = "";
      if (saved?.copy_id !== id || saved.audience !== audience) throw { outcome_unknown: true };
      if (texts.get(place)?.text === reason) texts.delete(place);
      if (view !== own) {
        host.tellAway(request, "success", `The choice for “${copyTitle(copy)}” in ${request.number} is saved.`);
        void read(own.id);
        if (audience === "withdrawn") host.copyStopped(own.id);
        return;
      }
      // The copies can be on their way again, right after the closing.
      own.copies = own.copies && own.copies.map((item: any) => (item.copy_id === id ? saved : item));
      own.checked.delete(id);
      delete own.forms[id];
      // "Anyone" can be saved while Townlight still does not offer the copy. The service says why.
      const held = audience === "anyone" && !isOffered(saved);
      const said = held ? `Saved, but Townlight does not offer this copy yet. ${saved.why_not || saved.waiting || ""}`.trim() : SAID[audience];
      own.notices[id] = { kind: held ? "warn" : "success", message: said };
      const [next] = questions();
      moveOn(
        next ? `${said} Next copy: ${copyTitle(next)}. ${QUESTION}` : said,
        next ? headingOf(next.copy_id) : host.running() ? '[data-answer-action="skip"]' : headingOf(id),
      );
      // One "no" also counts for the same file in another copy.
      void read(own.id);
      if (audience === "withdrawn") host.copyStopped(own.id);
    } catch (error) {
      if (host.session() !== session) return;
      own.busy = "";
      const info = describeError(error);
      // The copy can be stopped all the same. So the private page is read again too.
      if (audience === "withdrawn") host.copyStopped(own.id);
      if (view !== own) {
        host.tellAway(request, "error", `Look at ${request.number} again. The choice for “${copyTitle(copy)}” is not confirmed. ${info.message}`, info.document);
        return;
      }
      own.notices[id] = problem(info, id);
      moveOn(info.message, escapeId(reuseId("reload", id)));
    }
  }

  /** One press attaches one copy. It approves, releases and closes nothing. */
  async function attach(offer: any): Promise<void> {
    const own = view;
    const id = offer.copy_id;
    if (own.busy || attaching.has(own.id) || offer.attached) return;
    const redacted = isRedacted(offer);
    if (!canAttach(offer, textOf)) return;
    const reason = redacted ? textOf("reason", id) : "";
    const wrong = redacted ? reasonProblem(reason, "Write your own reason for the blacked-out parts.") : "";
    if (wrong) {
      refuse(offer, wrong, "reason");
      return;
    }
    const typedTitle = textOf("title", id);
    const newTitle = oneLine(typedTitle);
    if (Array.from(newTitle).length > TITLE_LIMIT) {
      refuse(offer, "The title is longer than 300 characters. Make it shorter.", "title");
      return;
    }
    if (!host.lock(own.id)) {
      announce("Townlight is still working on this request. Wait a moment.");
      return;
    }
    const session = host.session();
    const request = requestOf(own.id);
    const title = newTitle || copyTitle(offer);
    attaching.set(own.id, id);
    delete own.notices[id];
    host.draw();
    announce("Townlight checks the file and attaches the copy.");
    try {
      const answer = await client.attachReleasedCopy(own.id, {
        copy_id: id,
        sha256: offer.sha256,
        version: Number(offer.version) || 0,
        reason,
        title: newTitle,
      });
      if (host.session() !== session) return;
      attaching.delete(own.id);
      if (answer?.attached !== true || answer.sha256 !== offer.sha256) throw { outcome_unknown: true };
      for (const [what, text] of [["reason", reason], ["title", typedTitle]]) {
        const place = textKey(what, own.id, id);
        if (texts.get(place)?.text === text) texts.delete(place);
      }
      const said = `“${title}” is attached. Nothing is approved or sent. Read the answer, then approve it.`;
      if (view?.id !== own.id) {
        host.tellAway(request, "success", `“${title}” is attached to ${request.number}.`);
        return;
      }
      // The clerk can have left and come back. The box on the screen counts.
      const items = view.offers?.items || [];
      if (view.offers) {
        view.offers = { ...view.offers, items: items.map((item: any) => (item.copy_id === id ? { ...item, attached: true } : item)) };
      }
      view.notices[id] = { kind: "success", message: said };
      const more = items.some((item: any) => item.copy_id !== id && !item.attached);
      moveOn(said, more ? headingOf(id) : "#pile-answer-heading");
      host.unlock(own.id, said);
    } catch (error) {
      if (host.session() !== session) return;
      attaching.delete(own.id);
      const info = describeError(error);
      host.unlock(own.id, "", !["invalid", "permission"].includes(info.kind));
      if (view?.id !== own.id) {
        host.tellAway(request, "error", `Look at ${request.number} again. “${title}” is not confirmed as attached. ${info.message}`, info.document);
        return;
      }
      view.notices[id] = problem(info, id);
      moveOn(info.message, escapeId(reuseId("reload", id)));
    }
  }

  async function save(copy: any): Promise<void> {
    const own = view;
    const id = copy.copy_id;
    if (own.busy) return;
    const session = host.session();
    const request = requestOf(own.id);
    own.busy = `save:${id}`;
    delete own.notices[id];
    host.draw();
    announce("Townlight saves the copy.");
    try {
      const file = await client.saveReleaseCopy(copy);
      if (host.session() !== session) return;
      own.busy = "";
      if (!file?.path || file.sha256 !== copy.sha256) throw new Error("");
      const message = `Saved as a new file: ${file.path}`;
      if (view !== own) {
        host.tellAway(request, "success", message);
        return;
      }
      own.notices[id] = copyNotice("success", message, id, "folder", "Open the folder");
      moveOn(message, escapeId(reuseId("save", id)));
    } catch (error) {
      if (host.session() !== session) return;
      own.busy = "";
      const info = describeError(error);
      if (view !== own) {
        host.tellAway(request, "error", `“${copyTitle(copy)}” was not saved to a file. ${info.message}`, info.document);
        return;
      }
      own.notices[id] = problem(info, id);
      moveOn(info.message, escapeId(reuseId("reload", id)));
    }
  }

  async function openFolder(copyId: string): Promise<void> {
    const own = view;
    try {
      await client.openExports();
    } catch {
      if (view !== own) return;
      const message = "Townlight could not open the folder.";
      own.notices[copyId] = { kind: "error", message };
      announce(message);
      host.draw();
    }
  }

  async function reload(): Promise<void> {
    const own = view;
    own.notices = {};
    own.checked = new Set();
    announce("Reading the copies again.");
    // The copy can be attached without a word of the service. So an open request reads its answer too.
    await (host.isAnswered(own.id) ? read(own.id) : host.reread(own.id));
    if (view !== own) return;
    const failed = own.offersError || own.copiesError;
    moveOn(failed ? failed.message : "The copies are read again.", "#pile-reuse-heading");
  }

  // ---- events -----------------------------------------------------------

  function onClick(event: MouseEvent): boolean {
    const pressed = (event.target as HTMLElement | null)?.closest<HTMLElement>("[data-reuse-action]");
    if (!pressed) return false;
    // The second half of a double click must not press the button that came in its place.
    if (!view || event.detail > 1) return true;
    const action = pressed.dataset.reuseAction || "";
    if (action === "reload") {
      if (!view.busy && !attaching.has(view.id)) void reload();
      return true;
    }
    if (action === "drop") {
      texts.delete(pressed.dataset.key || "");
      moveOn("The text is removed.", "#pile-reuse-heading");
      return true;
    }
    const id = pressed.dataset.copy || "";
    if (action === "folder") {
      void openFolder(id);
      return true;
    }
    const copy = findCopy(id);
    if (!copy) return true;
    switch (action) {
      case "attach":
        void attach(copy);
        break;
      case "save":
        void save(copy);
        break;
      case "history":
        view.history[id] = !view.history[id];
        host.draw();
        break;
      case "title-field": {
        const opens = !titleOpen(copy, view.forms, textOf);
        if (opens) view.forms[id] = "title";
        else {
          delete view.forms[id];
          texts.delete(textKey("title", view.id, id));
        }
        host.draw();
        q(escapeId(reuseId(opens ? "title" : "title-field", id)))?.focus();
        break;
      }
      case "anyone":
      case "requester_only":
      case "withdrawn":
        void decide(copy, action);
        break;
      case "later": {
        view.later.add(id);
        view.checked.delete(id);
        const [next] = questions();
        moveOn(
          "No answer is saved. Townlight does not offer this copy to others.",
          next ? headingOf(next.copy_id) : host.running() ? '[data-answer-action="skip"]' : headingOf(id),
        );
        break;
      }
      case "change":
      case "stop":
        view.forms[id] = action === "stop" ? "stop" : "choose";
        view.checked.delete(id);
        delete view.notices[id];
        host.draw();
        q(action === "stop" ? escapeId(reuseId("stop-reason", id)) : headingOf(id))?.focus();
        break;
      case "cancel":
        if (view.forms[id] === "stop") texts.delete(textKey("stop-reason", view.id, id));
        delete view.forms[id];
        view.checked.delete(id);
        delete view.notices[id];
        moveOn("Nothing changed.", headingOf(id));
        break;
      default:
        break;
    }
    return true;
  }

  function onInput(event: Event): boolean {
    const field = event.target as HTMLTextAreaElement;
    const what = field.dataset?.reuseText;
    if (!what || !view) return false;
    const copyId = field.dataset.copy || "";
    const key = textKey(what, view.id, copyId);
    const copy = findCopy(copyId);
    // The field stays open, also while it is empty.
    if (what === "title") view.forms[copyId] = "title";
    if (field.value.trim()) {
      const title = copyTitle(copy);
      texts.set(key, { key, type: "reuse", id: view.id, copyId, what, title, number: host.numberOf(view.id), text: field.value });
    } else {
      texts.delete(key);
    }
    // Change only the button. A new drawing would disturb a person who types.
    const stops = what === "stop-reason";
    const good = stops ? Boolean(field.value.trim()) : Boolean(copy) && canAttach(copy, textOf);
    q(escapeId(reuseId(stops ? "withdrawn" : "attach", copyId)))?.toggleAttribute(
      "disabled",
      !good || Boolean(view.busy) || attaching.has(view.id),
    );
    const out = what === "title" && copy ? q(escapeId(reuseId("out", copyId))) : null;
    if (out) out.textContent = outgoing(copy, field.value);
    return true;
  }

  function onChange(event: Event): boolean {
    const box = event.target as HTMLInputElement;
    const id = box.dataset?.reuseCheck;
    if (!id || !view) return false;
    if (box.checked) view.checked.add(id);
    else view.checked.delete(id);
    host.draw();
    return true;
  }

  /** The number of the request can come after the typing. */
  const named = (entry: any): any => {
    if (entry.id === view?.id) entry.number = host.numberOf(entry.id);
    return { ...entry, label: `your ${entry.what === "title" ? "title" : "reason"} for “${entry.title}” in ${entry.number}` };
  };

  return {
    open,
    read,
    readAfterClose,
    ask,
    mount,
    onClick,
    onInput,
    onChange,
    /** Can a person say "Do not offer this copy any more" now? */
    canStop: (copyId: string): boolean => {
      const copy = view && !view.busy && host.isAnswered(view.id) ? findCopy(copyId) : null;
      return Boolean(copy && !copy.reused && copy.audience !== "withdrawn");
    },
    /** A copy from an earlier request: its number, when the copy is not stopped yet. */
    stopAt: (copyId: string): string => {
      const copy = view && host.isAnswered(view.id) ? findCopy(copyId) : null;
      return copy?.reused && !copy.stopped ? String(copy.first_number || "") : "";
    },
    openStop: (copyId: string): void => {
      if (!view || view.busy || !findCopy(copyId)) return;
      view.forms[copyId] = "stop";
      delete view.notices[copyId];
      host.draw();
      q(escapeId(reuseId("stop-reason", copyId)))?.focus();
    },
    /** Texts that nobody saved. The box on the screen shows its own ones. */
    unsaved: (): any[] => Array.from(texts.values()).filter((entry) => entry.id !== view?.id).map(named),
    names: (): string[] => Array.from(texts.values()).map((entry) => named(entry).label),
    has: (key: string): boolean => texts.has(key),
    find: (key: string): any => texts.get(key) || null,
    drop: (key: string): boolean => texts.delete(key),
    isAttaching: (id: string): boolean => attaching.has(id),
    /** The panel shows something else. The typed reasons stay, and the screen says so. */
    leave: (keeps: string): void => {
      for (const entry of texts.values()) {
        if (entry.id === view?.id) host.tell(`${named(entry).label.replace(/^y/, "Y")} is not saved. ${keeps}`, entry.key);
      }
      view = null;
    },
    reset: (): void => {
      view = null;
      texts = new Map();
      attaching = new Map();
    },
  };
}
