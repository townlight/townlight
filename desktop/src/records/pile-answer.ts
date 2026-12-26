/** The answer boxes of the request pile: one letter, one pile text, the standard texts.
 *  One press approves one request. Nothing here sends anything. */
import {
  isMessageKind,
  BEFORE_CLOSE,
  beforeClose,
  needsWholeTick,
  problemWords,
  renderAnswerBox,
  renderAnswerTexts,
  renderPileAnswerBox,
  renderRunBar,
  renderUnsaved,
  wholeTickHelp,
} from "./pile-answer-render.ts";
import { createReuseDesk } from "./pile-reuse.ts";

type ErrorInfo = { kind: string; message: string; again?: boolean; document?: string };

export type AnswerHost = {
  client: any;
  q: (selector: string) => HTMLElement | null;
  announce: (message: string) => void;
  describeError: (error: unknown) => ErrorInfo;
  openRequest: (id: string) => Promise<void>;
  openPile: (id: string) => Promise<void>;
  /** The request changed: read its details and the list again. */
  requestChanged: (id: string) => void;
  listChanged: () => void;
  /** Reads the details of the open request and shows them. Gives the problem, or null. */
  readDetails: (id: string) => Promise<ErrorInfo | null>;
  /** The number of a request from its details, or "" as long as nobody read them. */
  numberOf: (id: string) => string;
  /** The hash of the request words that are on the screen. */
  wordsHash: (id: string) => string;
  /** The details on the screen say that the request is answered or closed. */
  isAnswered: (id: string) => boolean;
  reloadPile: () => Promise<void>;
  /** The boxes of the town website. They share the drawing, the focus and the unsaved texts. */
  more: () => any;
};

const TEXT_LIMIT = 20000;
const BOXES = "[data-pile-answer], [data-pile-reuse], [data-pile-website], [data-pile-site], [data-pile-run], [data-pile-wording], [data-pile-texts], [data-pile-unsaved]";
const PAGE = 50;
const MAIN_BUTTON = '[data-answer-action="save"], [data-answer-action="finish"], [data-answer-action="read-new"]';
/** Members of a pile that still need a press of a person. */
const WAITING = ["to_approve", "approved"];

/** The states in which an approval counts and the request is not closed yet. */
const APPROVED_STEPS = ["export", "package", "fulfil", "close"];
const KEEPS_IT = "Townlight keeps it until you go to Resident/Public, sign out, or close the app.";
const SENT_ANOTHER = "If you already sent a letter, you sent a different one.";

/** The hash of the service for a text: SHA-256 of the exact text in UTF-8, nothing trimmed or changed
 *  (text_hash in requests/artifacts.py). Without it nothing counts as approved. */
async function textHash(text: string): Promise<string> {
  if (!globalThis.crypto?.subtle) return "";
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** A text box gives back "\n" for every line end, so compare in that form. */
const plain = (value: unknown): string => String(value ?? "").replace(/\r\n?/g, "\n");
const joinKept = (...texts: string[]): string =>
  texts.filter((text, index) => text && texts.indexOf(text) === index).join("\n\n");

export function createAnswerDesk(host: AnswerHost) {
  const { client, q, announce, describeError } = host;
  let letter: any = null;
  let wording: any = null;
  let run: any = null;
  let texts: any = blankTexts();
  let unsaved = new Map<string, any>();
  let away: any = null;
  /** One object for each signed-in person. An answer that comes after a change of person says nothing. */
  let session = {};
  /** The approved letter that this person had on the screen, by request: its hash. */
  let read = new Map<string, string>();
  /** Words said a moment ago that the next words must not wipe out. */
  let carry: { message: string; place: string }[] = [];
  /** Keys that are down now. A key counts once, until it is released. */
  const down = new Set<string>();
  const again = new WeakSet<Event>();
  /** The boxes about released copies, above the letter. */
  const reuse = createReuseDesk({
    client,
    q,
    announce,
    describeError,
    draw,
    tell: (message, place = "") => (place || letter?.loading ? say(message, place) : announce(message)),
    isAnswered: (id) =>
      host.isAnswered(id) || (letter?.id === id && ["close", "done"].includes(letter.data?.next_step)),
    numberOf: (id) => host.numberOf(id) || "this request",
    session: () => session,
    running: () => Boolean(run),
    lock: (id) => {
      if (letter?.id !== id || letter.busy) return false;
      letter.busy = "attach";
      return true;
    },
    unlock: (id, said, reread) => {
      if (letter?.id !== id || letter.busy !== "attach") return;
      letter.busy = "";
      // Nobody knows if the copy is attached. The answer can be another one now.
      if (!said && reread) void refresh(id);
      if (!said) return;
      // A new copy is a new fact. The service chooses the letter again, unless the clerk wrote one.
      letter.sent = "";
      if (!edited(letter)) Object.assign(letter, { kind: "", picked: false, standard: false });
      void refresh(id, said);
      host.listChanged();
    },
    reread: (id) => refresh(id),
    copyStopped: (id) => host.more().copyStopped(id),
    tellAway,
  });

  /** The carried words that are still true. Words about a text that is gone are left out. */
  function carried(): string[] {
    carry = carry.filter((entry) => !entry.place || unsaved.has(entry.place) || reuse.has(entry.place) || host.more().has(entry.place));
    return carry.map((entry) => entry.message);
  }

  /** Says something that more words follow at once. `place` is the unsaved text that it is about. */
  function say(message: string, place = ""): void {
    carry.push({ message, place });
    announce(carried().join(" "));
  }

  /** Says the words after the ones of a moment ago. */
  function sayLast(message: string): void {
    const all = [...carried(), message].filter(Boolean).join(" ");
    carry = [];
    if (message) announce(all);
  }

  function blankTexts(): any {
    return { items: null, fields: [], loading: false, error: null, busy: "", drafts: {}, kept: {}, notices: {} };
  }

  // ---- drawing ----------------------------------------------------------

  /** Where the person is typing or standing inside these boxes. */
  function hold(): any {
    const active = document.activeElement as HTMLElement | null;
    if (!active?.closest?.(BOXES)) return null;
    const box = active as HTMLTextAreaElement;
    const isText = active.tagName === "TEXTAREA";
    const { answerAction, answerMember, key, kind } = active.dataset;
    let selector = active.id ? `#${CSS.escape(active.id)}` : "";
    if (!selector && answerAction) {
      selector = `[data-answer-action="${answerAction}"]`;
      if (key) selector += `[data-key="${CSS.escape(key)}"]`;
      if (kind) selector += `[data-kind="${CSS.escape(kind)}"]`;
    } else if (!selector && answerMember) {
      selector = `[data-answer-member="${CSS.escape(answerMember)}"]`;
    }
    return {
      selector,
      start: isText ? box.selectionStart : 0,
      end: isText ? box.selectionEnd : 0,
      scroll: isText ? box.scrollTop : 0,
      isText,
      heading: active.closest("[data-pile-texts]")
        ? "#pile-texts-heading"
        : active.closest("[data-pile-wording]")
          ? "#pile-wording-heading"
          : active.closest("[data-pile-reuse]")
            ? "#pile-reuse-heading"
            : active.closest("[data-pile-website]")
              ? "#pile-site-page-heading"
              : active.closest("[data-pile-site]")
                ? "#pile-site-heading"
                : "#pile-answer-heading",
    };
  }

  function release(held: any): void {
    if (!held) return;
    const target = held.selector ? q(held.selector) : null;
    if (target && !(target as HTMLButtonElement).disabled) {
      target.focus({ preventScroll: true });
      if (held.isText) {
        const box = target as HTMLTextAreaElement;
        box.setSelectionRange(held.start, held.end);
        box.scrollTop = held.scroll;
      }
      return;
    }
    (q(held.heading) || q("[data-pile-panel]") || q("#pile-search-input"))?.focus({ preventScroll: true });
  }

  const typing = (): boolean =>
    Boolean((document.activeElement as HTMLElement | null)?.matches?.("textarea.pile-answer-text"));

  function setValue(selector: string, value: string): void {
    const box = q(selector) as HTMLTextAreaElement | null;
    if (box && box.value !== value) box.value = value;
  }

  /** Fills the empty places that the panel leaves for these boxes. */
  function mount(): void {
    const inList = q('[data-pile-unsaved="list"]');
    const inPanel = q('[data-pile-unsaved="panel"]');
    const lines = renderUnsaved(othersUnsaved(), away);
    if (inList) inList.innerHTML = inPanel ? "" : lines;
    if (inPanel) inPanel.innerHTML = lines;
    const runBox = q("[data-pile-run]");
    if (runBox) runBox.innerHTML = renderRunBar(run && { ...run, busy: run.busy || letter?.busy });
    reuse.mount();
    host.more().mount();
    const box = q("[data-pile-answer]");
    if (box && letter) {
      box.innerHTML = renderAnswerBox({ ...letter, approved: approved(), answered: host.isAnswered(letter.id), matches: matches(letter), other: otherApproved(), changing: letter.reopened && matches(letter), unread: unread(), website: host.more().fromWebsite(letter.id) });
      setValue("#pile-answer-text", letter.text);
      setValue("#pile-answer-kept", letter.kept);
      watchShown(letter);
    }
    const pileBox = q("[data-pile-wording]");
    if (pileBox && wording) {
      pileBox.innerHTML = renderPileAnswerBox(wording);
      setValue("#pile-wording-text", wording.text);
      setValue("#pile-wording-kept", wording.kept);
    }
    const textBox = q("[data-pile-texts]");
    if (textBox) {
      textBox.innerHTML = renderAnswerTexts(texts);
      for (const item of texts.items || []) {
        setValue(`#pile-text-${CSS.escape(item.kind)}`, textOf(item));
        setValue(`#pile-text-kept-${CSS.escape(item.kind)}`, texts.kept[item.kind] || "");
      }
    }
  }

  function draw(): void {
    const held = hold();
    mount();
    release(held);
  }

  /** The approve button works only after the browser has painted this letter. */
  function watchShown(mine: any): void {
    if (mine.shown || mine.loading || !mine.data) return;
    const version = mine.version;
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        if (letter !== mine || mine.version !== version || mine.loading || mine.busy || mine.shown) return;
        if (!q("#pile-answer-text")) return;
        mine.shown = true;
        if (approved() && !read.has(mine.id)) read.set(mine.id, mine.hash);
        const main = q(MAIN_BUTTON);
        if (!wholeMissing() && !closeBlocked() && !saveBlocked()) main?.removeAttribute("disabled");
        // The close button lost the focus while it was busy. Give it back for the second press.
        if (mine.focusMain && document.activeElement?.id === "pile-answer-heading") main?.focus({ preventScroll: true });
        mine.focusMain = false;
      }),
    );
  }

  /** Does the letter still wait for "I read the whole request"? */
  const wholeMissing = (): boolean =>
    Boolean(needsWholeTick(letter?.data) && !letter.whole && q('[data-answer-action="save"]'));

  /** Without the words and the answer of now nobody can approve. */
  const saveBlocked = (): boolean =>
    Boolean(
      q('[data-answer-action="save"]') &&
        (letter.problem || !host.wordsHash(letter.id) || host.isAnswered(letter.id)),
    );

  /** Must a person still do something on the other tab before this request can be closed? */
  const closeBlocked = (): boolean =>
    Boolean(beforeClose(letter?.data).length && q('[data-answer-action="finish"]'));

  function sayBefore(): void {
    announce(`${BEFORE_CLOSE} ${beforeClose(letter?.data).join(" ")}`);
  }

  /** The tick belongs to one request, one kind, one text and the marks of now. */
  function setWhole(on: boolean): void {
    if (!letter || letter.whole === on) return;
    letter.whole = on;
    // Change only these places. A new drawing of the box would disturb a person who types.
    const box = q("#pile-answer-whole") as HTMLInputElement | null;
    if (!box) return;
    box.checked = on;
    const help = q("#pile-answer-whole-help");
    if (help) help.textContent = wholeTickHelp(on);
    q('[data-answer-action="save"]')?.toggleAttribute("disabled", !on || !letter.shown || Boolean(letter.busy) || letter.loading || saveBlocked());
  }

  const letterVisible = (): boolean => {
    const box = q("#pile-answer-text");
    if (!box) return false;
    const rect = box.getBoundingClientRect();
    const top = q(".pile-panel-head")?.getBoundingClientRect().bottom ?? 0;
    // The end of the letter must be in view, and a good part of it.
    const seen = rect.bottom - Math.max(rect.top, top);
    return rect.bottom <= window.innerHeight + 1 && seen >= Math.min(rect.height, 80) && textAtEnd(box);
  };

  /** The last line can also be out of sight inside the box: a very long letter, or a box made small. */
  const textAtEnd = (box: HTMLElement): boolean => box.scrollTop + box.clientHeight >= box.scrollHeight - 1;

  // ---- letters nobody saved ---------------------------------------------

  const edited = (item: any): boolean => Boolean(item && item.text !== item.base);
  const key = (type: string, id: string): string => `${type}:${id}`;

  function othersUnsaved(): any[] {
    const here = new Set(
      [letter && key("request", letter.id), wording && key("pile", wording.id)].filter(Boolean),
    );
    return [...Array.from(unsaved.values()).filter((entry) => !here.has(entry.key)), ...reuse.unsaved(), ...host.more().unsaved()];
  }

  /** Before the panel shows something else: keep a text that nobody saved, and say so. */
  function leave(): void {
    if (letter?.data) {
      const place = key("request", letter.id);
      if (edited(letter) || letter.kept) {
        unsaved.set(place, {
          key: place,
          type: "request",
          id: letter.id,
          label: `the letter for ${letter.number}`,
          text: edited(letter) ? letter.text : "",
          kept: letter.kept,
          kind: letter.data.kind,
          standard: letter.standard,
          reopened: letter.reopened,
          pileId: letter.pileId,
          mark: markOf(letter.data),
        });
        say(`The letter for ${letter.number} is not saved. ${KEEPS_IT}`, place);
      } else {
        unsaved.delete(place);
      }
    }
    if (wording?.data) {
      const place = key("pile", wording.id);
      if (edited(wording) || wording.kept) {
        unsaved.set(place, {
          key: place,
          type: "pile",
          id: wording.id,
          label: `the text for the pile ${wording.label}`,
          text: edited(wording) ? wording.text : "",
          kept: wording.kept,
          kind: wording.kind,
          mark: wordingMark(wording.data),
        });
        say(`The text for the pile ${wording.label} is not saved. ${KEEPS_IT}`, place);
      } else {
        unsaved.delete(place);
      }
    }
    reuse.leave(KEEPS_IT);
    host.more().leave(KEEPS_IT);
    letter = null;
    wording = null;
  }

  /** Each text that nobody saved, by name. */
  function unsavedNames(): string[] {
    const names = Array.from(unsaved.values())
      // The box on the screen has taken this text over. It decides below.
      .filter(
        (entry) =>
          !(letter?.data && entry.key === key("request", letter.id)) &&
          !(wording?.data && entry.key === key("pile", wording.id)),
      )
      .map((entry) => entry.label);
    if (edited(letter) || letter?.kept) names.push(`the letter for ${letter.number}`);
    if (edited(wording) || wording?.kept) names.push(`the text for the pile ${wording.label}`);
    if ((texts.items || []).some((item: any) => textOf(item) !== plain(item.body) || texts.kept[item.kind])) {
      names.push("the standard answers");
    }
    names.push(...reuse.names(), ...host.more().names());
    return names;
  }

  /** Asks before a step that throws these texts away. */
  function canLeave(): boolean {
    const names = unsavedNames();
    return (
      !names.length ||
      window.confirm(`Leave text that is not saved? Townlight throws it away: ${names.join(", ")}.`)
    );
  }

  // ---- one letter -------------------------------------------------------

  /** The same mark means the same facts and the same saved answer. */
  const markOf = (data: any): string =>
    [data?.kind, data?.basis_sha256, data?.saved_response_sha256, data?.approved_response_sha256].join("|");

  /** The exact text in the box is the text that was approved. Nothing else may be called approved. */
  const matches = (item: any): boolean =>
    Boolean(item?.hash && !edited(item) && item.hash === item.data?.approved_response_sha256);

  /** The letter on the screen is approved, and the request can be closed with it. */
  const approved = (): boolean =>
    matches(letter) && !letter.reopened && !letter.sent && APPROVED_STEPS.includes(letter.data.next_step);

  /** An approved letter exists, but it is not the text in the box. */
  const otherApproved = (): boolean =>
    Boolean(letter?.data?.approved_response_sha256) &&
    APPROVED_STEPS.includes(letter.data.next_step) &&
    !approved();

  /** Another letter was approved after this person had one on the screen. */
  const unread = (): boolean => approved() && read.has(letter.id) && read.get(letter.id) !== letter.hash;

  function openLetter(id: string, details: Promise<ErrorInfo | null>): void {
    const earlier = unsaved.get(key("request", id));
    letter = {
      id,
      number: "this request",
      contact: "",
      pileId: run?.pileId || earlier?.pileId || null,
      data: null,
      loading: false,
      error: null,
      notice: null,
      // A copy can still be on its way to this request.
      busy: reuse.isAttaching(id) ? "attach" : "",
      text: "",
      base: "",
      /** Hash of the exact text that the service gave. It is valid as long as nobody typed. */
      hash: "",
      kept: "",
      standard: Boolean(earlier?.standard),
      reopened: false,
      sent: "",
      shown: false,
      version: 0,
      load: 0,
      /** What the requester of a website request wrote. Null when nobody could read it. */
      messages: null,
      /** The ids of the messages that came while the clerk had the letter. */
      fresh: [],
      kind: earlier?.kind || "",
      /** "I read the whole request. It asks for nothing else." Never ticked in advance. */
      whole: false,
      /** Why the words of the request or the answer are not the ones of now. */
      problem: null,
      /** The clerk chose this kind. Otherwise the service chooses, also after a change. */
      picked: false,
    };
    reuse.open(id);
    void readLetter(earlier || null, null, details);
  }

  /** Reads the answer. `mine` is a text of the clerk that must not get lost. */
  async function readLetter(
    mine: any = null,
    notice: any = null,
    details?: Promise<ErrorInfo | null>,
  ): Promise<void> {
    const own = letter;
    if (!own) return;
    const load = ++own.load;
    const before = own.data;
    own.loading = true;
    own.whole = false;
    own.error = null;
    own.notice = null;
    draw();
    try {
      // Both are read, always. The clerk approves a letter for the words that are on the screen.
      const [data, problem] = await Promise.all([
        client.getRequestAnswer(own.id, own.kind || null, own.pileId, own.standard),
        details || host.readDetails(own.id),
      ]);
      if (letter !== own || own.load !== load) return;
      own.problem = problem;
      if (data?.request_id !== own.id) throw new Error("");
      const hash = await textHash(String(data.text ?? ""));
      const messages = host.more().fromWebsite(own.id) ? await readMessages(own.id).catch(() => null) : null;
      if (letter !== own || own.load !== load) return;
      const known = own.messages?.map((item: any) => item.id);
      own.fresh = known && messages ? messages.map((item) => item.id).filter((id) => own.fresh.includes(id) || !known.includes(id)) : [];
      own.messages = messages;
      own.loading = false;
      adopt(own, data, hash, mine);
      if (notice) {
        own.notice = own.notice ? { ...own.notice, message: `${notice.message} ${own.notice.message}` } : notice;
      }
      draw();
      sayLast([own.problem && problemWords(own.problem), own.notice?.message, run && !before ? runWords(own) : ""].filter(Boolean).join(" "));
      refreshIfStale(own);
    } catch (error) {
      if (letter !== own || own.load !== load) return;
      own.loading = false;
      const info = describeError(error);
      if (info.kind === "invalid" && (own.kind || (own.pileId && !run))) {
        // The kind or the pile does not fit any more. Say why, and take what fits now.
        own.kind = "";
        own.picked = false;
        if (!run) own.pileId = null;
        void readLetter(mine, before ? { kind: "info", message: info.message, document: info.document } : null);
        return;
      }
      if (before) {
        own.kind = before.kind || "";
        own.problem = info;
      } else {
        own.error = info;
      }
      sayLast(info.message);
      draw();
      refreshIfStale(own);
    }
  }

  /** What the clerk can do now with the request that the run opened. */
  function runWords(own: any): string {
    if (own.data.next_step === "done") return `${own.number} is answered and closed already.`;
    if (unread()) return "";
    if (approved()) return `The letter for ${own.number} is already approved. Mark the request answered after you sent it.`;
    if (!own.data.kind) return `There is no letter to approve for ${own.number}. ${own.data.why || ""}`.trim();
    return isMessageKind(own.data.kind)
      ? `The letter for ${own.number} is ready. Read it, then save it.`
      : `The letter for ${own.number} is ready. Read it, then approve it.`;
  }

  /** Can the clerk change the text in the box and save it? */
  const writable = (own: any): boolean =>
    Boolean(own?.data?.kind && !own.sent && own.data.next_step !== "done" && !approved());

  function adopt(own: any, data: any, hash: string, mine: any): void {
    const typed = edited(own) ? own.text : "";
    const showed = own.data ? own.text : null;
    own.data = data;
    own.kind = data.kind || "";
    own.number = data.number || own.number;
    own.contact = data.contact ?? own.contact;
    own.base = plain(data.text);
    own.text = own.base;
    own.hash = hash;
    own.sent = "";
    own.shown = false;
    own.version += 1;
    own.kept = joinKept(own.kept, mine?.kept || "");
    own.reopened = Boolean(mine?.reopened && mine.mark === markOf(data) && data.next_step !== "done");
    const text = mine ? mine.text : typed;
    let words = "";
    if (text && text !== own.base) {
      if (mine && mine.mark === markOf(data) && writable(own)) {
        own.text = text;
        words = "Your text that was not saved is in the box again.";
      } else {
        own.kept = joinKept(text, own.kept);
        words = data.text
          ? "The letter in the box is new. Your earlier text is below it. It is not saved."
          : "Your earlier text is still here. It is not saved.";
      }
    }
    if (words) own.notice = { kind: "info", message: words };
    // The letter that this person approved, or read as approved, is not the saved one any more.
    const mineBefore = read.get(own.id);
    if (!mineBefore || mineBefore === data.saved_response_sha256) return;
    const saved = own.hash === data.saved_response_sha256;
    const which = !saved
      ? "Another letter was saved for this request."
      : data.next_step === "done"
        ? "This request was closed with another letter. The text in the box is new."
        : showed === own.text
          ? "Another letter was saved for this request. It is in the box."
          : "The text in the box is new.";
    const next = data.next_step === "done" || !saved ? "" : " Read the new letter first.";
    own.notice = { kind: "conflict", message: [`${which} ${SENT_ANOTHER}${next}`, words].filter(Boolean).join(" ") };
  }

  const reloadNotice = (info: ErrorInfo): any => ({
    kind: info.kind === "conflict" ? "conflict" : "error",
    message: info.message,
    document: info.document,
    ...(info.kind === "permission"
      ? {}
      : { actionLabel: "Reload request", actionAttr: 'data-answer-action="reload"' }),
  });

  /** The clerk's own text survives a reload when the facts are the same. */
  const ownText = (): any =>
    letter?.data
      ? {
          text: edited(letter) ? letter.text : "",
          kept: letter.kept,
          reopened: letter.reopened,
          mark: markOf(letter.data),
        }
      : unsaved.get(key("request", letter?.id)) || null;

  function reloadLetter(details?: Promise<ErrorInfo | null>): void {
    if (!letter || letter.busy) return;
    void readLetter(ownText(), null, details);
  }

  /** The details were read without the answer. */
  function detailsRead(id: string, problem: ErrorInfo | null): void {
    if (!letter || letter.id !== id || letter.loading) return;
    // A good read of the details alone does not make an old answer new.
    if (!problem) return;
    letter.problem = problem;
    letter.whole = false;
    announce(problemWords(problem));
    draw();
  }

  /** Reads the answer again. `said` are the words of a moment ago. They stay in front. */
  function refresh(id: string, said = "", details?: Promise<ErrorInfo | null>): Promise<void> {
    // The same change can open or stop the offer of released copies.
    const copies = reuse.read(id);
    if (!letter || letter.id !== id || letter.busy || letter.sent) return copies;
    if (letter.loading) {
      // The answer on its way can be older than the change. Read it once more after that.
      letter.stale = { said };
      return copies;
    }
    if (said) carry = [{ message: said, place: "" }];
    if (!letter.picked && !letter.standard && !edited(letter)) letter.kind = "";
    reloadLetter(details);
    return copies;
  }

  function refreshIfStale(own: any): void {
    const stale = own.stale;
    own.stale = null;
    if (stale) void refresh(own.id, stale.said);
  }

  function changeKind(kind: string): void {
    if (!letter?.data || letter.busy || !kind || kind === letter.kind) return;
    letter.kind = kind;
    letter.picked = true;
    void readLetter();
  }

  function useStandard(standard: boolean): void {
    if (!letter?.data || letter.busy || letter.loading) return;
    letter.standard = standard;
    void readLetter();
  }

  function checkText(text: string): string {
    if (!text.trim()) return "The text is empty. Write a text first.";
    const size = Array.from(text).length;
    return size > TEXT_LIMIT
      ? `The text is too long. It has ${size} characters. The limit is ${TEXT_LIMIT}.`
      : "";
  }

  function sayBlocked(): void {
    announce(
      host.isAnswered(letter.id)
        ? "This request is already answered or closed."
        : letter.problem
          ? problemWords(letter.problem)
          : "The words of the request are not here yet.",
    );
  }

  function askForTick(): void {
    announce("Read the whole request. Then tick: It asks for nothing else.");
    q("#pile-answer-whole")?.focus();
  }

  /** Approves, or saves a message, for the one request on the screen. */
  async function saveLetter(): Promise<void> {
    const own = letter;
    if (!own?.data?.kind || own.busy || own.loading || !own.shown || own.sent || approved()) return;
    if (own.data.next_step === "done") return;
    if (saveBlocked()) {
      sayBlocked();
      return;
    }
    const problem = checkText(own.text);
    if (problem) {
      own.notice = { kind: "error", message: problem };
      draw();
      q("#pile-answer-text")?.focus();
      return;
    }
    if (wholeMissing()) {
      askForTick();
      return;
    }
    const mine = session;
    const kind = own.data.kind;
    const text = own.text;
    own.busy = "save";
    own.notice = null;
    draw();
    try {
      const answer = await client.saveRequestAnswer(own.id, {
        kind,
        text,
        pile_id: own.pileId,
        expected_response_sha256: own.data.saved_response_sha256,
        basis_sha256: own.data.basis_sha256,
        words_sha256: host.wordsHash(own.id),
        asks_nothing_else: needsWholeTick(own.data) && own.whole,
      });
      const message = isMessageKind(kind);
      const hash = await textHash(text);
      if (session !== mine) return;
      own.busy = "";
      // Only the text that was sent can be the approved one. Anything else is not confirmed.
      if (answer?.request_id !== own.id || (!message && answer.approved_response_sha256 !== hash)) {
        throw { outcome_unknown: true };
      }
      if (!message) read.set(own.id, hash);
      if (away?.id === own.id) away = null;
      if (letter !== own) {
        savedAway(key("request", own.id), text);
        tellAway(own, "success", `The answer for ${own.number} is ${message ? "saved" : "approved"}.`);
        return;
      }
      own.data = message ? { ...answer, kind } : answer;
      own.kind = kind === "acknowledgement" ? "" : kind;
      own.text = text;
      own.base = text;
      own.hash = hash;
      own.whole = false;
      if (own.kept === text) own.kept = "";
      own.standard = false;
      own.reopened = false;
      own.sent = message ? kind : "";
      own.shown = false;
      own.version += 1;
      unsaved.delete(key("request", own.id));
      own.notice = {
        kind: "success",
        message: message
          ? "Saved. Copy the letter and send it yourself."
          : "Approved. Copy the letter and send it yourself. Then mark the request answered.",
      };
      if (run) run.moved = message;
      moveOn(own, '[data-answer-action="copy-letter"]');
      host.requestChanged(own.id);
    } catch (error) {
      if (session !== mine) return;
      own.busy = "";
      const info = describeError(error);
      if (letter !== own) {
        tellAway(own, "error", notSaved(`The answer for ${own.number}`, info), info.document);
        return;
      }
      own.notice = reloadNotice(info);
      announce(info.message);
      draw();
    }
  }

  /** Draws the box, says the result, and puts the focus on the next sensible place. */
  function moveOn(own: any, selector: string): void {
    const active = document.activeElement;
    const inside = !active || active === document.body || Boolean(active.closest?.("[data-pile-answer]"));
    mount();
    announce(own.notice?.message || "");
    if (inside) (q(selector) || q("#pile-answer-heading"))?.focus();
  }

  /** A text was saved after the clerk left it. An earlier text next to it stays. */
  function savedAway(place: string, text: string): void {
    const entry = unsaved.get(place);
    if (entry?.text !== text) return;
    if (entry.kept && entry.kept !== text) entry.text = "";
    else unsaved.delete(place);
  }

  const notSaved = (what: string, info: ErrorInfo): string =>
    info.kind === "unknown" ? `${what}: ${info.message}` : `${what} was not saved. ${info.message}`;

  /** An answer came for a request that is not on the screen. Name the request. */
  function tellAway(own: any, kind: string, message: string, document?: string): void {
    away = { id: own.id, kind, message, ...(document ? { document } : {}) };
    announce(message);
    if (letter?.id === own.id && !letter.busy) reloadLetter();
    else draw();
    host.listChanged();
  }

  /** The messages of the requester, oldest first. Never a note of staff. */
  async function readMessages(id: string): Promise<any[]> {
    const view = await client.getRequestView(id);
    if (view?.request_id !== id || !Array.isArray(view.messages)) throw { outcome_unknown: true };
    return view.messages
      .filter((item: any) => item?.author_role === "requester" && item.visibility !== "internal")
      .map((item: any) => ({ id: String(item.id), text: String(item.body ?? ""), at: Number(item.created_at_unix_seconds) || 0 }));
  }

  /** A requester can write on the website at any time. Then the clerk reads it before the close. */
  async function somethingNew(own: any, hash: string, mine: object): Promise<boolean> {
    const [data, messages] = await Promise.all([
      client.getRequestAnswer(own.id, null, own.pileId, false),
      readMessages(own.id),
    ]);
    if (session !== mine) return true;
    if (data?.request_id !== own.id || data.approved_response_sha256 !== hash) throw { outcome_unknown: true };
    const seen = new Set((own.messages || []).map((item: any) => item.id));
    const fresh = messages.filter((item) => !seen.has(item.id)).map((item) => item.id);
    if (!fresh.length && (!data.why || data.why === own.data.why)) {
      own.messages = messages;
      return false;
    }
    own.busy = "";
    const said = fresh.length
      ? `The request is not closed. The requester wrote ${fresh.length === 1 ? "a new message. Read it" : "new messages. Read them"} above the button.`
      : "The request is not closed. Something changed after you opened it. Read “Why” above the button.";
    if (letter !== own) {
      tellAway(own, "warn", `Look at ${own.number} again. ${said}`);
      return true;
    }
    own.data = { ...own.data, why: data.why };
    own.messages = messages;
    own.fresh = fresh;
    own.notice = { kind: "warn", message: said };
    // On the message and not on the button: a second Enter must not close the request unread.
    moveOn(own, fresh.length ? "#pile-answer-messages" : '[data-answer-action="finish"]');
    return true;
  }

  async function finishLetter(): Promise<void> {
    const own = letter;
    if (!own || !approved() || unread() || !own.shown || own.busy || own.loading) return;
    if (closeBlocked()) {
      sayBefore();
      return;
    }
    const mine = session;
    // The hash of the text on the screen, not a hash that came with other text.
    const hash = own.hash;
    own.busy = "finish";
    own.notice = null;
    draw();
    try {
      if (host.more().fromWebsite(own.id) && (await somethingNew(own, hash, mine))) return;
      const data = await client.finishRequest(own.id, hash);
      if (session !== mine) return;
      own.busy = "";
      if (data?.request_id !== own.id || data.next_step !== "done" || data.approved_response_sha256 !== hash) {
        throw { outcome_unknown: true };
      }
      if (away?.id === own.id) away = null;
      if (letter !== own) {
        tellAway(own, "success", `${own.number} is answered and closed.`);
        return;
      }
      closed(own, data);
    } catch (error) {
      if (session !== mine) return;
      own.busy = "";
      const info = describeError(error);
      if (letter !== own) {
        tellAway(own, "error", `Look at ${own.number} again. Townlight could not confirm that it is closed. ${info.message}`, info.document);
        return;
      }
      await afterFailedFinish(own, info);
    }
  }

  function closed(own: any, data: any): void {
    own.data = data;
    own.base = own.text;
    own.notice = { kind: "success", message: "This request is answered and closed." };
    if (run) {
      run.moved = true;
      say(`${own.number} is answered and closed.`);
      host.listChanged();
      void askOrGoOn(own);
      return;
    }
    const copies = reuse.readAfterClose(own.id);
    moveOn(own, "#pile-answer-heading");
    host.requestChanged(own.id);
    void copies.then((open) => {
      if (open && letter === own) reuse.ask(own.notice?.message || "");
    });
  }

  /** The other requests of a pile can get a copy only after a person said that anyone may have it.
   *  So the run waits here when there is such a question. It never waits for a letter without a copy. */
  async function askOrGoOn(own: any): Promise<void> {
    const mine = run;
    if (own.data.copies?.length) {
      const copies = reuse.readAfterClose(own.id);
      draw();
      const open = await copies;
      if (run !== mine || letter !== own || mine.busy) return;
      if (open) {
        carry = [];
        draw();
        host.requestChanged(own.id);
        reuse.ask(`${own.number} is answered and closed.`);
        return;
      }
    }
    void nextMember();
  }

  /** Some steps can be done. Ask the service which one is missing, then say it. */
  async function afterFailedFinish(own: any, info: ErrorInfo): Promise<void> {
    own.loading = true;
    const load = ++own.load;
    let data: any = null;
    let hash = "";
    const details = host.readDetails(own.id);
    try {
      data = await client.getRequestAnswer(own.id, null, own.pileId, false);
      hash = await textHash(String(data?.text ?? ""));
    } catch {
      data = null;
    }
    const problem = await details;
    if (letter !== own || own.load !== load) return;
    void reuse.read(own.id);
    own.loading = false;
    own.problem = problem;
    if (data?.request_id === own.id) {
      const same = data.approved_response_sha256 === own.hash && hash === own.hash;
      if (data.next_step === "done" && same) {
        if (away?.id === own.id) away = null;
        closed(own, data);
        return;
      }
      own.notice = null;
      adopt(own, data, hash, null);
      if (same) own.focusMain = true;
    }
    // With another letter in the box, the notice of adopt says so. Never ask to press again then.
    if (own.notice?.kind !== "conflict") {
      // A second press helps only when the service did not answer. It does not help after a refusal.
      const again = info.again && !beforeClose(own.data).length;
      const press = data && again && approved() ? " The request is not closed yet. Press the button again." : "";
      own.notice = { ...reloadNotice(info), message: `${info.message}${press}` };
    }
    announce(own.notice.message);
    draw();
    host.listChanged();
  }

  async function copy(what: "letter" | "address"): Promise<void> {
    const own = letter;
    if (!own || (what === "letter" && !approved() && !own.sent)) return;
    const value = what === "letter" ? own.text : String(own.contact || "");
    try {
      await navigator.clipboard.writeText(value);
      if (letter !== own) return;
      own.notice = { kind: "success", message: what === "letter" ? "The letter is copied." : "The address is copied." };
      draw();
    } catch {
      if (letter !== own) return;
      own.notice = {
        kind: "error",
        message:
          what === "letter"
            ? "Townlight could not copy the letter. It is marked now. Press Ctrl+C."
            : `Townlight could not copy the address. Copy it by hand: ${value}`,
      };
      draw();
      if (what === "letter") {
        const box = q("#pile-answer-text") as HTMLTextAreaElement | null;
        box?.focus();
        box?.select();
      }
    }
    announce(own.notice.message);
  }

  // ---- going through a pile ---------------------------------------------

  async function openMember(id: string): Promise<void> {
    await host.openRequest(id);
    const active = document.activeElement;
    if (!active || active === document.body || active.closest?.("[data-pile-panel]")) {
      q("#pile-panel-title")?.focus({ preventScroll: true });
    }
  }

  function startRun(id: string): void {
    if (!wording?.data || wording.busy || wording.loading || !id) return;
    const member = (wording.data.members || []).find((item: any) => item?.request_id === id);
    if (member && !WAITING.includes(member.state)) {
      // Nothing to approve with the text of this pile. Open the request by itself.
      void openMember(id);
      return;
    }
    if (edited(wording) || wording.kind !== wording.savedKind) {
      wording.notice = {
        kind: "error",
        message: "The text for this pile is not saved. Press “Use this text for this pile” first.",
      };
      announce(wording.notice.message);
      draw();
      return;
    }
    run = {
      pileId: wording.id,
      passed: new Set<string>(),
      answered: Number(wording.data.counts?.answered) || 0,
      total: wording.total,
      busy: false,
      moved: false,
      notice: null,
    };
    void openMember(id);
  }

  /** The next member that waits for a person. Skipped ones do not come back in this run. */
  async function findNext(mine: any): Promise<string> {
    const free = (id: unknown): boolean => Boolean(id) && !mine.passed.has(String(id));
    for (let offset = 0; ; offset += PAGE) {
      const page = await client.listPileAnswers(mine.pileId, offset, PAGE);
      const members = Array.isArray(page?.members) ? page.members : [];
      mine.answered = Number(page?.counts?.answered) || 0;
      if (offset === 0 && free(page?.next_request_id)) return String(page.next_request_id);
      if (!page?.next_request_id) return "";
      const found = members.find(
        (member: any) => WAITING.includes(member?.state) && free(member.request_id),
      );
      if (found) return String(found.request_id);
      if (members.length < PAGE) return "";
    }
  }

  async function nextMember(): Promise<void> {
    const mine = run;
    if (!mine || mine.busy) return;
    const from = letter;
    if (from) mine.passed.add(String(from.id));
    mine.busy = true;
    mine.notice = null;
    draw();
    try {
      const next = await findNext(mine);
      if (run !== mine || letter !== from) return;
      mine.busy = false;
      mine.moved = false;
      if (next) {
        await openMember(next);
      } else {
        await endRun("No other request in this pile waits for an approval.");
      }
    } catch (error) {
      if (run !== mine || letter !== from) return;
      mine.busy = false;
      mine.moved = true;
      mine.notice = {
        kind: "error",
        message: `The next request could not be opened. ${describeError(error).message} Press “Next request” to try again.`,
        document: describeError(error).document,
      };
      announce(mine.notice.message);
      draw();
    }
  }

  async function endRun(message = ""): Promise<void> {
    const pileId = run?.pileId;
    run = null;
    if (!pileId) return;
    await host.openPile(pileId);
    if (message && wording?.id === pileId) {
      wording.notice = { kind: "info", message };
      sayLast(message);
      draw();
    }
    carry = [];
    q("#pile-panel-title")?.focus({ preventScroll: true });
  }

  // ---- the text of a pile -----------------------------------------------

  const wordingMark = (data: any): string => String(Number(data?.answer?.version) || 0);

  function builtFor(kind: string): string {
    return plain(wording?.standard?.find((item: any) => item.kind === kind)?.body);
  }

  function openWording(pile: any): void {
    const earlier = unsaved.get(key("pile", String(pile.id)));
    const marks = (Array.isArray(pile.members) ? pile.members : []).flatMap(
      (member: any) => member?.request?.marks || [],
    );
    const has = (kind: string) => marks.some((mark: any) => mark?.kind === kind && mark.state !== "dismissed");
    const kind = has("not_kept") ? "not_kept" : has("too_vague") ? "question" : "copies";
    wording = {
      id: String(pile.id),
      label: String(pile.label || "Same request"),
      version: Number(pile.version) || 0,
      data: null,
      loading: false,
      error: null,
      notice: null,
      busy: false,
      kind,
      savedKind: kind,
      text: "",
      base: "",
      kept: "",
      offset: 0,
      total: 0,
      listed: 0,
      fields: [],
      standard: null,
      load: 0,
    };
    void readWording(earlier || null);
  }

  /** `said` is what was just saved. It stays in front of what the reading says. */
  async function readWording(mine: any = null, said: any = null): Promise<void> {
    const own = wording;
    if (!own) return;
    const load = ++own.load;
    own.loading = true;
    own.error = null;
    own.notice = said;
    draw();
    try {
      const [data, standard] = await Promise.all([
        client.listPileAnswers(own.id, own.offset, PAGE),
        own.standard ? null : client.getAnswerTexts(),
      ]);
      if (wording !== own || own.load !== load) return;
      if (!run) carry = [];
      if (standard) {
        own.standard = Array.isArray(standard.texts) ? standard.texts : [];
        own.fields = standard.fields;
      }
      const typed = mine || (edited(own) ? { text: own.text, kept: "", kind: own.kind, mark: wordingMark(own.data) } : null);
      own.loading = false;
      const first = !own.data;
      const newer = first || wordingMark(data) !== wordingMark(own.data);
      own.data = data || {};
      own.total = Number(data?.counts?.total) || 0;
      own.listed = own.total + (Number(data?.counts?.new_members) || 0);
      if (newer) {
        if (own.data.answer) own.kind = own.data.answer.kind;
        own.savedKind = own.kind;
        own.base = own.data.answer ? plain(own.data.answer.body) : builtFor(own.kind);
        own.text = own.base;
        if (typed?.kept) own.kept = joinKept(own.kept, typed.kept);
        if (typed?.text && typed.text !== own.base) {
          if (typed.mark === wordingMark(own.data)) {
            own.kind = typed.kind;
            own.text = typed.text;
            own.notice = { kind: "info", message: "Your text that was not saved is in the box again." };
          } else {
            own.kept = joinKept(typed.text, own.kept);
            own.notice = {
              kind: "info",
              message: "Someone else saved a text for this pile. Your earlier text is below it. It is not saved.",
            };
          }
          announce(own.notice.message);
        }
      }
      draw();
    } catch (error) {
      if (wording !== own || own.load !== load) return;
      own.loading = false;
      const info = describeError(error);
      if (own.data) {
        own.notice = {
          kind: "error",
          message: [said?.message, info.message].filter(Boolean).join(" "),
          document: info.document,
          ...(said ? { actionLabel: "Reload", actionAttr: 'data-answer-action="wording-reload"' } : {}),
        };
      }
      else own.error = info;
      announce(info.message);
      draw();
    }
  }

  function changeWordingKind(kind: string): void {
    if (!wording?.data || wording.busy || wording.loading || !kind || kind === wording.kind) return;
    if (edited(wording)) wording.kept = joinKept(wording.text, wording.kept);
    wording.kind = kind;
    const saved = wording.data.answer;
    wording.base = saved?.kind === kind ? plain(saved.body) : builtFor(kind);
    wording.text = wording.base;
    draw();
  }

  async function saveWording(): Promise<void> {
    const own = wording;
    if (!own?.data || own.busy || own.loading) return;
    const problem = checkText(own.text);
    if (problem) {
      own.notice = { kind: "error", message: problem };
      announce(problem);
      draw();
      return;
    }
    const mine = session;
    const text = own.text;
    const kind = own.kind;
    own.busy = true;
    own.notice = null;
    draw();
    try {
      const answer = await client.savePileAnswer(own.id, {
        kind,
        body: text,
        version: Number(own.data.answer?.version) || 0,
        pile_version: own.version,
      });
      if (session !== mine) return;
      own.busy = false;
      if (away?.id === own.id) away = null;
      if (wording !== own) {
        savedAway(key("pile", own.id), text);
        tellAway(own, "success", `The text for the pile ${own.label} is saved.`);
        return;
      }
      own.data = { ...own.data, answer };
      own.base = plain(answer?.body ?? text);
      own.text = own.base;
      own.savedKind = kind;
      if (own.kept === text) own.kept = "";
      unsaved.delete(key("pile", own.id));
      const said = { kind: "success", message: "The text is saved for this pile. No request is approved." };
      announce(said.message);
      // The requests of the pile can have changed in the meantime.
      void readWording(null, said);
    } catch (error) {
      if (session !== mine) return;
      own.busy = false;
      const info = describeError(error);
      if (wording !== own) {
        tellAway(own, "error", notSaved(`The text for the pile ${own.label}`, info), info.document);
        return;
      }
      own.notice = {
        kind: info.kind === "conflict" ? "conflict" : "error",
        message: info.message,
        document: info.document,
        ...(info.kind === "conflict" || info.kind === "unknown"
          ? { actionLabel: "Reload", actionAttr: 'data-answer-action="wording-reload"' }
          : {}),
      };
      announce(info.message);
      draw();
    }
  }

  async function reloadWording(): Promise<void> {
    const own = wording;
    if (!own || own.busy) return;
    await host.reloadPile();
    if (wording === own) await readWording(own.data ? null : unsaved.get(key("pile", own.id)) || null);
  }

  // ---- the standard texts in Settings -----------------------------------

  const textOf = (item: any): string => texts.drafts[item.kind] ?? plain(item.body);

  async function openTexts(): Promise<void> {
    if (texts.loading || texts.busy) return;
    const own = texts;
    own.loading = true;
    own.error = null;
    own.notices = {};
    try {
      const data = await client.getAnswerTexts();
      if (texts !== own) return;
      takeTexts(data);
    } catch (error) {
      if (texts !== own) return;
      own.error = describeError(error);
      if (own.items) announce(own.error?.message || "");
    }
    own.loading = false;
    draw();
  }

  /** New texts from the service. A text the clerk typed on an older version stays, apart. */
  function takeTexts(data: any): void {
    const old = new Map<string, any>((texts.items || []).map((item: any) => [item.kind, item]));
    texts.items = Array.isArray(data?.texts) ? data.texts : [];
    texts.fields = data?.fields;
    for (const item of texts.items) {
      const draft = texts.drafts[item.kind];
      if (draft === undefined) continue;
      if (draft === plain(item.body)) {
        delete texts.drafts[item.kind];
      } else if (old.has(item.kind) && Number(old.get(item.kind).version) !== Number(item.version)) {
        texts.kept[item.kind] = joinKept(draft, texts.kept[item.kind] || "");
        delete texts.drafts[item.kind];
      }
    }
  }

  async function saveText(kind: string, builtIn: boolean): Promise<void> {
    const own = texts;
    const item = (own.items || []).find((entry: any) => entry.kind === kind);
    if (!item || own.busy) return;
    const text = textOf(item);
    const problem = builtIn ? "" : checkText(text);
    if (problem) {
      own.notices[kind] = { kind: "error", message: problem };
      announce(problem);
      draw();
      return;
    }
    own.busy = kind;
    delete own.notices[kind];
    draw();
    try {
      const data = await client.saveAnswerText(kind, builtIn ? null : text, Number(item.version) || 0);
      if (texts !== own) return;
      own.busy = "";
      if (builtIn) {
        // The town's own text goes away here, so keep it in reach until the clerk removes it.
        own.kept[kind] = joinKept(text, own.kept[kind] || "");
      }
      delete own.drafts[kind];
      takeTexts(data);
      const now = own.items.find((entry: any) => entry.kind === kind);
      if (plain(now?.body) === own.kept[kind]) delete own.kept[kind];
      own.notices[kind] = {
        kind: "success",
        message: builtIn
          ? "The built-in text is used again."
          : "Saved. New letters use this text. Approved letters stay as they are.",
      };
      announce(own.notices[kind].message);
    } catch (error) {
      if (texts !== own) return;
      own.busy = "";
      const info = describeError(error);
      own.notices[kind] = {
        kind: info.kind === "conflict" ? "conflict" : "error",
        message: info.message,
        document: info.document,
        ...(info.kind === "conflict" || info.kind === "unknown"
          ? { actionLabel: "Reload", actionAttr: 'data-answer-action="texts-reload"' }
          : {}),
      };
      announce(info.message);
    }
    draw();
  }

  // ---- events -----------------------------------------------------------

  /** Every press comes here once. A press that repeats by itself never does. */
  function onClick(event: MouseEvent): boolean {
    if (reuse.onClick(event) || host.more().onClick(event)) return true;
    const target = event.target as HTMLElement | null;
    const member = target?.closest<HTMLElement>("[data-answer-member]");
    if (member) {
      if (event.detail <= 1) startRun(member.dataset.answerMember || "");
      return true;
    }
    const pressed = target?.closest<HTMLElement>("[data-answer-action]");
    if (!pressed) return false;
    // The second half of a double click must not press the button that came in its place.
    if (event.detail > 1) return true;
    const kind = pressed.dataset.kind || "";
    switch (pressed.dataset.answerAction) {
      case "save":
        void saveLetter();
        break;
      case "finish":
        void finishLetter();
        break;
      case "reload":
        if (letter) void reuse.read(letter.id);
        reloadLetter();
        host.listChanged();
        break;
      case "again":
        if (letter && !letter.busy) void readLetter();
        break;
      case "standard":
        useStandard(true);
        break;
      case "saved-draft":
        useStandard(false);
        break;
      case "change":
        if (approved() && !letter.busy) {
          letter.reopened = true;
          letter.whole = false;
          letter.notice = null;
          letter.shown = false;
          draw();
          q("#pile-answer-text")?.focus();
        }
        break;
      case "read-new":
        if (unread() && letter.shown && !letter.busy && !letter.loading) {
          read.set(letter.id, letter.hash);
          letter.notice = null;
          draw();
          q('[data-answer-action="copy-letter"]')?.focus();
        }
        break;
      case "keep-approved":
        if (letter && !letter.busy) {
          letter.standard = false;
          letter.kind = "";
          letter.picked = false;
          void readLetter();
        }
        break;
      case "use-kept":
        useKept(letter?.kept && !letter.busy ? letter : wording);
        break;
      case "drop-kept":
        dropKept(letter?.kept ? letter : wording);
        break;
      case "copy-letter":
        void copy("letter");
        break;
      case "copy-address":
        void copy("address");
        break;
      case "skip":
        if (letter?.busy) announce("Townlight is still working on this request. Wait a moment.");
        else void nextMember();
        break;
      case "stop":
        void endRun();
        break;
      case "run-start":
        startRun(String(wording?.data?.next_request_id || ""));
        break;
      case "wording-save":
        void saveWording();
        break;
      case "wording-reload":
        void reloadWording();
        break;
      case "members-prev":
      case "members-next":
        if (wording && !wording.loading) {
          const step = pressed.dataset.answerAction === "members-next" ? PAGE : -PAGE;
          wording.offset = Math.max(0, wording.offset + step);
          void readWording();
        }
        break;
      case "texts-reload":
        void openTexts();
        break;
      case "text-save":
        void saveText(kind, false);
        break;
      case "text-built-in":
        void saveText(kind, true);
        break;
      case "text-use-kept": {
        const item = (texts.items || []).find((entry: any) => entry.kind === kind);
        if (item) {
          const now = textOf(item);
          texts.drafts[kind] = texts.kept[kind];
          texts.kept[kind] = now === plain(item.body) ? "" : now;
          draw();
          q(`#pile-text-${CSS.escape(kind)}`)?.focus();
        }
        break;
      }
      case "text-drop-kept":
        delete texts.kept[kind];
        draw();
        break;
      case "unsaved-open": {
        const entry = unsaved.get(pressed.dataset.key || "") || reuse.find(pressed.dataset.key || "") || host.more().find(pressed.dataset.key || "");
        if (entry) {
          run = null;
          void (entry.type === "pile" ? host.openPile(entry.id) : host.openRequest(entry.id));
        }
        break;
      }
      case "unsaved-drop":
        unsaved.delete(pressed.dataset.key || "");
        reuse.drop(pressed.dataset.key || "");
        host.more().drop(pressed.dataset.key || "");
        announce("The text is thrown away.");
        draw();
        break;
      default:
        break;
    }
    return true;
  }

  function useKept(item: any): void {
    // Never put a text into a box that cannot be changed or that is not there.
    if (!item?.kept || (item === letter && !writable(item))) return;
    const now = edited(item) ? item.text : "";
    item.text = item.kept;
    item.kept = now;
    if (item === letter) letter.whole = false;
    item.notice = null;
    item.shown = false;
    item.version = (item.version || 0) + (item === letter ? 1 : 0);
    draw();
    q(item === letter ? "#pile-answer-text" : "#pile-wording-text")?.focus();
  }

  function dropKept(item: any): void {
    if (!item) return;
    item.kept = "";
    unsaved.delete(key(item === letter ? "request" : "pile", item.id));
    draw();
    announce("Your earlier text is removed.");
  }

  function onInput(event: Event): boolean {
    if (reuse.onInput(event) || host.more().onInput(event)) return true;
    const box = event.target as HTMLTextAreaElement;
    if (box.id === "pile-answer-text") {
      if (letter) letter.text = box.value;
      if (letter?.whole) {
        setWhole(false);
        announce("The tick is cleared, because the letter changed.");
      }
      return true;
    }
    if (box.id === "pile-wording-text") {
      if (wording) wording.text = box.value;
      return true;
    }
    if (box.dataset.answerTextKind) {
      texts.drafts[box.dataset.answerTextKind] = box.value;
      return true;
    }
    return false;
  }

  function onChange(event: Event): boolean {
    if (reuse.onChange(event) || host.more().onChange(event)) return true;
    const field = event.target as HTMLSelectElement;
    if (field.id === "pile-answer-whole") setWhole((event.target as HTMLInputElement).checked);
    else if (field.id === "pile-answer-kind") changeKind(field.value);
    else if (field.id === "pile-wording-kind") changeWordingKind(field.value);
    else return false;
    return true;
  }

  function onKeydown(event: KeyboardEvent): boolean {
    const target = event.target as HTMLElement;
    // A held key sends the same press again and again. Only the first one counts, until it is released.
    if (
      again.has(event) &&
      target.closest?.(`[data-pile-panel], ${BOXES}`) &&
      (event.ctrlKey || target.closest("button, summary"))
    ) {
      event.preventDefault();
      return true;
    }
    if (event.key !== "Enter" || !event.ctrlKey || event.shiftKey || event.altKey) return false;
    if (!letter?.data || !target.closest?.("[data-pile-answer]")) return false;
    event.preventDefault();
    const main = q('[data-answer-action="save"], [data-answer-action="finish"]') as HTMLButtonElement | null;
    if (!main) {
      if (unread()) announce("Read the new letter. Then use the button “I read the new letter”.");
      return true;
    }
    if (!letterVisible()) {
      const box = q("#pile-answer-text");
      if (!box) return true;
      const head = q(".pile-panel-head")?.getBoundingClientRect().bottom ?? 0;
      // A box that is higher than the screen: show its start, and the clerk scrolls to its end.
      const fits =
        box.offsetHeight <= window.innerHeight - head - 24 ||
        box.getBoundingClientRect().bottom <= window.innerHeight + 1;
      box.scrollIntoView({ block: fits ? "end" : "start" });
      box.scrollTop = fits ? box.scrollHeight : 0;
      announce(
        fits
          ? "Here is the letter. Read it, then press Ctrl and Enter again."
          : "This letter is longer than the screen. Read it to the end, then press Ctrl and Enter again.",
      );
      return true;
    }
    if (main.disabled && letter.shown && !letter.busy && !letter.loading && saveBlocked()) sayBlocked();
    else if (main.disabled && letter.shown && !letter.busy && !letter.loading && wholeMissing()) askForTick();
    else if (main.disabled && letter.shown && !letter.busy && !letter.loading && closeBlocked()) sayBefore();
    else if (!main.disabled) main.click();
    return true;
  }

  // Watch the keys everywhere, so that a key pressed in another field also counts as down.
  globalThis.window?.addEventListener(
    "keydown",
    (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      if (event.repeat || down.has(event.key)) again.add(event);
      down.add(event.key);
    },
    true,
  );
  globalThis.window?.addEventListener("keyup", (event) => down.delete(event.key), true);
  // Another window can take the key up away.
  globalThis.window?.addEventListener("blur", () => down.clear());

  globalThis.window?.addEventListener("beforeunload", (event) => {
    if (!unsavedNames().length) return;
    event.preventDefault();
    event.returnValue = "";
  });

  return {
    hold,
    release,
    typing,
    mount,
    draw,
    say,
    tellAway,
    session: () => session,
    canStop: reuse.canStop,
    openStop: reuse.openStop,
    stopAt: reuse.stopAt,
    leave,
    openLetter,
    showPile: (pile: any) => {
      if (wording?.id === String(pile.id)) wording.version = Number(pile.version) || 0;
      else openWording(pile);
    },
    openTexts,
    onClick,
    onInput,
    onChange,
    onKeydown,
    running: () => Boolean(run),
    stopRun: () => {
      run = null;
    },
    clearAway: () => {
      away = null;
      // The panel is closed. Nothing follows the words that were just said.
      carry = [];
    },
    /** The facts of the open request changed, or the clerk came back to it. */
    refresh,
    canLeave,
    detailsRead,
    clearTick: () => setWhole(false),
    reset: () => {
      session = {};
      read = new Map();
      carry = [];
      letter = null;
      wording = null;
      run = null;
      away = null;
      unsaved = new Map();
      reuse.reset();
      host.more().reset();
      texts = blankTexts();
    },
  };
}
