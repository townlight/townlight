/** The answer boxes of the request pile: one letter, one pile text, the standard texts.
 *  One press approves one request. Nothing here sends anything. */
import {
  isMessageKind,
  renderAnswerBox,
  renderAnswerTexts,
  renderPileAnswerBox,
  renderRunBar,
  renderUnsaved,
} from "./pile-answer-render.ts";

type ErrorInfo = { kind: string; message: string };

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
  reloadPile: () => Promise<void>;
};

const TEXT_LIMIT = 20000;
const BOXES = "[data-pile-answer], [data-pile-run], [data-pile-wording], [data-pile-texts], [data-pile-unsaved]";
const PAGE = 50;
/** Members of a pile that still need a press of a person. */
const WAITING = ["to_approve", "approved"];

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
    const box = q("[data-pile-answer]");
    if (box && letter) {
      box.innerHTML = renderAnswerBox({ ...letter, approved: approved() });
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
        q('[data-answer-action="save"]')?.removeAttribute("disabled");
      }),
    );
  }

  const letterVisible = (): boolean => {
    const box = q("#pile-answer-text");
    if (!box) return false;
    const rect = box.getBoundingClientRect();
    const top = q(".pile-panel-head")?.getBoundingClientRect().bottom ?? 0;
    const seen = Math.min(rect.bottom, window.innerHeight) - Math.max(rect.top, top);
    return seen >= Math.min(rect.height, 80);
  };

  // ---- letters nobody saved ---------------------------------------------

  const edited = (item: any): boolean => Boolean(item && item.text !== item.base);
  const key = (type: string, id: string): string => `${type}:${id}`;

  function othersUnsaved(): any[] {
    const here = new Set(
      [letter && key("request", letter.id), wording && key("pile", wording.id)].filter(Boolean),
    );
    return Array.from(unsaved.values()).filter((entry) => !here.has(entry.key));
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
        announce(`The letter for ${letter.number} is not saved. Townlight keeps it until you close the app.`);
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
        announce(`The text for the pile ${wording.label} is not saved. Townlight keeps it until you close the app.`);
      } else {
        unsaved.delete(place);
      }
    }
    letter = null;
    wording = null;
  }

  function anyUnsaved(): boolean {
    return (
      unsaved.size > 0 ||
      edited(letter) ||
      Boolean(letter?.kept) ||
      edited(wording) ||
      Boolean(wording?.kept) ||
      (texts.items || []).some((item: any) => textOf(item) !== plain(item.body) || texts.kept[item.kind])
    );
  }

  // ---- one letter -------------------------------------------------------

  /** The same mark means the same facts and the same saved answer. */
  const markOf = (data: any): string =>
    [data?.kind, data?.basis_sha256, data?.saved_response_sha256, data?.approved_response_sha256].join("|");

  function approved(): boolean {
    const data = letter?.data;
    return Boolean(
      data?.approved_response_sha256 &&
        !letter.reopened &&
        ["export", "package", "fulfil", "close"].includes(data.next_step),
    );
  }

  function openLetter(id: string): void {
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
      busy: "",
      text: "",
      base: "",
      kept: "",
      standard: Boolean(earlier?.standard),
      reopened: false,
      sent: "",
      shown: false,
      version: 0,
      load: 0,
      kind: earlier?.kind || "",
      /** The clerk chose this kind. Otherwise the service chooses, also after a change. */
      picked: false,
    };
    void readLetter(earlier || null);
  }

  /** Reads the answer. `mine` is a text of the clerk that must not get lost. */
  async function readLetter(mine: any = null, notice: any = null): Promise<void> {
    const own = letter;
    if (!own) return;
    const load = ++own.load;
    const before = own.data;
    own.loading = true;
    own.error = null;
    own.notice = null;
    draw();
    try {
      const data = await client.getRequestAnswer(own.id, own.kind || null, own.pileId, own.standard);
      if (letter !== own || own.load !== load) return;
      if (data?.request_id !== own.id) throw new Error("");
      own.loading = false;
      adopt(own, data, mine);
      if (notice && !own.notice) own.notice = notice;
      draw();
      if (own.notice) announce(own.notice.message);
      if (run) announce(`The letter for ${own.number} is ready. Read it, then approve it.`);
    } catch (error) {
      if (letter !== own || own.load !== load) return;
      own.loading = false;
      const info = describeError(error);
      if (info.kind === "invalid" && (own.kind || (own.pileId && !run))) {
        // The kind or the pile does not fit any more. Say why, and take what fits now.
        own.kind = "";
        own.picked = false;
        if (!run) own.pileId = null;
        void readLetter(mine, before ? { kind: "info", message: info.message } : null);
        return;
      }
      if (before) {
        own.kind = before.kind || "";
        own.notice = reloadNotice(info);
        announce(info.message);
      } else {
        own.error = info;
      }
      draw();
    }
  }

  function adopt(own: any, data: any, mine: any): void {
    const typed = edited(own) ? own.text : "";
    own.data = data;
    own.kind = data.kind || "";
    own.number = data.number || own.number;
    own.contact = data.contact ?? own.contact;
    own.base = plain(data.text);
    own.text = own.base;
    own.sent = "";
    own.shown = false;
    own.version += 1;
    own.kept = joinKept(own.kept, mine?.kept || "");
    if (data.next_step === "done") own.reopened = false;
    const text = mine ? mine.text : typed;
    if (!text || text === own.base) return;
    if (mine && mine.mark === markOf(data)) {
      own.text = text;
      own.reopened = Boolean(mine.reopened);
      own.notice = { kind: "info", message: "Your text that was not saved is in the box again." };
      return;
    }
    own.kept = joinKept(text, own.kept);
    own.notice = {
      kind: "info",
      message: "The letter in the box is new. Your earlier text is below it. It is not saved.",
    };
  }

  const reloadNotice = (info: ErrorInfo): any => ({
    kind: info.kind === "conflict" ? "conflict" : "error",
    message: info.message,
    ...(info.kind === "permission"
      ? {}
      : { actionLabel: "Reload the answer", actionAttr: 'data-answer-action="reload"' }),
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

  function reloadLetter(): void {
    if (!letter || letter.busy) return;
    void readLetter(ownText());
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

  /** Approves, or saves a message, for the one request on the screen. */
  async function saveLetter(): Promise<void> {
    const own = letter;
    if (!own?.data?.kind || own.busy || own.loading || !own.shown || own.sent || approved()) return;
    if (own.data.next_step === "done") return;
    const problem = checkText(own.text);
    if (problem) {
      own.notice = { kind: "error", message: problem };
      draw();
      q("#pile-answer-text")?.focus();
      return;
    }
    const kind = own.data.kind;
    const text = own.text;
    own.busy = "save";
    own.notice = null;
    draw();
    try {
      const data = await client.saveRequestAnswer(own.id, {
        kind,
        text,
        pile_id: own.pileId,
        expected_response_sha256: own.data.saved_response_sha256,
        basis_sha256: own.data.basis_sha256,
      });
      own.busy = "";
      if (data?.request_id !== own.id) throw { outcome_unknown: true };
      const message = isMessageKind(kind);
      if (letter !== own) {
        if (unsaved.get(key("request", own.id))?.text === text) unsaved.delete(key("request", own.id));
        tellAway(own, "success", `The answer for ${own.number} is ${message ? "saved" : "approved"}.`);
        return;
      }
      own.data = message ? { ...data, kind } : data;
      own.kind = kind === "acknowledgement" ? "" : kind;
      own.text = message ? text : plain(data.text);
      own.base = own.text;
      own.kept = "";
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
      own.busy = "";
      const info = describeError(error);
      if (letter !== own) {
        tellAway(own, "error", `The answer for ${own.number} was not saved. ${info.message}`);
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

  /** An answer came for a request that is not on the screen. Name the request. */
  function tellAway(own: any, kind: string, message: string): void {
    away = { kind, message };
    announce(message);
    if (letter?.id === own.id && !letter.busy) reloadLetter();
    else draw();
    host.listChanged();
  }

  async function finishLetter(): Promise<void> {
    const own = letter;
    if (!own || !approved() || own.busy || own.loading) return;
    const hash = own.data.approved_response_sha256;
    own.busy = "finish";
    own.notice = null;
    draw();
    try {
      const data = await client.finishRequest(own.id, hash);
      own.busy = "";
      if (data?.request_id !== own.id || data.next_step !== "done") throw { outcome_unknown: true };
      if (letter !== own) {
        tellAway(own, "success", `${own.number} is answered and closed.`);
        return;
      }
      closed(own, data);
    } catch (error) {
      own.busy = "";
      const info = describeError(error);
      if (letter !== own) {
        tellAway(own, "error", `${own.number} is not closed yet. ${info.message}`);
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
      announce(`${own.number} is answered and closed.`);
      host.listChanged();
      void nextMember();
      return;
    }
    moveOn(own, "#pile-answer-heading");
    host.requestChanged(own.id);
  }

  /** Some steps can be done. Ask the service which one is missing, then say it. */
  async function afterFailedFinish(own: any, info: ErrorInfo): Promise<void> {
    own.loading = true;
    const load = ++own.load;
    let data: any = null;
    try {
      data = await client.getRequestAnswer(own.id, null, own.pileId, false);
    } catch {
      data = null;
    }
    if (letter !== own || own.load !== load) return;
    own.loading = false;
    if (data?.request_id === own.id) {
      if (data.next_step === "done") {
        closed(own, data);
        return;
      }
      if (markOf(data) === markOf(own.data)) {
        own.data = data;
      } else {
        adopt(own, data, null);
      }
    }
    const again = data && approved() ? " The request is not closed yet. Press the button again." : "";
    own.notice = {
      ...reloadNotice(info),
      message: `${info.message}${again}`,
    };
    announce(own.notice.message);
    draw();
    // The button lost the focus while it was busy. Give it back for the second press.
    if (document.activeElement?.id === "pile-answer-heading") {
      q('[data-answer-action="finish"]')?.focus({ preventScroll: true });
    }
    host.requestChanged(own.id);
  }

  async function copy(what: "letter" | "address"): Promise<void> {
    const own = letter;
    if (!own) return;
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
      announce(message);
      draw();
    }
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

  async function readWording(mine: any = null): Promise<void> {
    const own = wording;
    if (!own) return;
    const load = ++own.load;
    own.loading = true;
    own.error = null;
    own.notice = null;
    draw();
    try {
      const [data, standard] = await Promise.all([
        client.listPileAnswers(own.id, own.offset, PAGE),
        own.standard ? null : client.getAnswerTexts(),
      ]);
      if (wording !== own || own.load !== load) return;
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
      if (own.data) own.notice = { kind: "error", message: info.message };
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
      own.busy = false;
      if (wording !== own) {
        if (unsaved.get(key("pile", own.id))?.text === text) unsaved.delete(key("pile", own.id));
        tellAway(own, "success", `The text for the pile ${own.label} is saved.`);
        return;
      }
      own.data = { ...own.data, answer };
      own.base = plain(answer?.body ?? text);
      own.text = own.base;
      own.savedKind = kind;
      own.kept = "";
      unsaved.delete(key("pile", own.id));
      own.notice = { kind: "success", message: "The text is saved for this pile. No request is approved." };
      announce(own.notice.message);
      draw();
    } catch (error) {
      own.busy = false;
      const info = describeError(error);
      if (wording !== own) {
        tellAway(own, "error", `The text for the pile ${own.label} was not saved. ${info.message}`);
        return;
      }
      own.notice = {
        kind: info.kind === "conflict" ? "conflict" : "error",
        message: info.message,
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
        reloadLetter();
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
          letter.notice = null;
          letter.shown = false;
          draw();
          q("#pile-answer-text")?.focus();
        }
        break;
      case "keep-approved":
        if (letter && !letter.busy) {
          letter.reopened = false;
          letter.standard = false;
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
        const entry = unsaved.get(pressed.dataset.key || "");
        if (entry) {
          run = null;
          void (entry.type === "pile" ? host.openPile(entry.id) : host.openRequest(entry.id));
        }
        break;
      }
      case "unsaved-drop":
        unsaved.delete(pressed.dataset.key || "");
        announce("The text is thrown away.");
        draw();
        break;
      default:
        break;
    }
    return true;
  }

  function useKept(item: any): void {
    if (!item?.kept) return;
    const now = edited(item) ? item.text : "";
    item.text = item.kept;
    item.kept = now;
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
    const box = event.target as HTMLTextAreaElement;
    if (box.id === "pile-answer-text") {
      if (letter) letter.text = box.value;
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
    const field = event.target as HTMLSelectElement;
    if (field.id === "pile-answer-kind") changeKind(field.value);
    else if (field.id === "pile-wording-kind") changeWordingKind(field.value);
    else return false;
    return true;
  }

  function onKeydown(event: KeyboardEvent): boolean {
    const target = event.target as HTMLElement;
    const press = event.key === "Enter" || event.key === " ";
    // A held key sends the same press again and again. Only the first one counts.
    if (
      press &&
      event.repeat &&
      target.closest?.("[data-pile-panel], [data-pile-texts]") &&
      (event.ctrlKey || target.closest("button, summary"))
    ) {
      event.preventDefault();
      return true;
    }
    if (event.key !== "Enter" || !event.ctrlKey || event.shiftKey || event.altKey) return false;
    if (!letter?.data || !q("[data-pile-answer]")) return false;
    event.preventDefault();
    const main = q('[data-answer-action="save"], [data-answer-action="finish"]') as HTMLButtonElement | null;
    if (!main) return true;
    if (!letterVisible()) {
      q("#pile-answer-text")?.scrollIntoView({ block: "center" });
      announce("Here is the letter. Read it, then press Ctrl and Enter again.");
      return true;
    }
    if (!main.disabled) main.click();
    return true;
  }

  globalThis.window?.addEventListener("beforeunload", (event) => {
    if (!anyUnsaved()) return;
    event.preventDefault();
    event.returnValue = "";
  });

  return {
    hold,
    release,
    typing,
    mount,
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
    },
    /** The facts of the open request changed, or the clerk came back to it. */
    refresh: (id: string) => {
      if (!letter || letter.id !== id || letter.busy || letter.loading || letter.sent) return;
      if (!letter.picked && !letter.standard && !edited(letter)) letter.kind = "";
      reloadLetter();
    },
    reset: () => {
      letter = null;
      wording = null;
      run = null;
      away = null;
      unsaved = new Map();
      texts = blankTexts();
    },
  };
}
