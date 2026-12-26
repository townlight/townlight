/** Request pile native adapter. Every call goes through records_domain_request. */
export type PileInvoke = (
  command: string,
  args: { request: Record<string, unknown> },
) => Promise<unknown>;

export type PileFileInput = {
  file_name: string;
  sha256: string;
  content_base64: string;
};

export type PileSettingsInput = {
  rule_id: string | null;
  after_hours_cutoff: string | null;
  count_only_open_weekdays: boolean;
  open_weekdays: number[];
  closed_dates: string[];
  not_kept: { label: string; phrases: string[]; kept_by: string }[];
  version: number;
};

export type PileMailboxInput = {
  host: string;
  port: number;
  username: string;
  folder: string;
  password: string | null;
};

export type RequestAnswerInput = {
  kind: string;
  text: string;
  pile_id: string | null;
  expected_response_sha256: string;
  basis_sha256: string;
  /** Hash of the request words that were on the screen. It came with the details, not with the answer. */
  words_sha256: string;
  /** The clerk read the whole request. The service needs it for "We do not keep this". */
  asks_nothing_else: boolean;
};

export type PileAnswerInput = {
  kind: string;
  body: string;
  version: number;
  pile_version: number;
};

export function createPileClient(invoke: PileInvoke) {
  const call = async (operation: string, extra: Record<string, unknown> = {}) => {
    const response = await invoke("records_domain_request", {
      request: { operation, ...extra },
    });
    if (
      response &&
      typeof response === "object" &&
      Object.keys(response as object).length === 1 &&
      "result" in (response as Record<string, unknown>)
    ) {
      return (response as { result: unknown }).result;
    }
    return response;
  };

  return {
    getSettings: (): Promise<any> => call("get-pile-settings"),
    saveSettings: (payload: PileSettingsInput): Promise<any> =>
      call("save-pile-settings", { ...payload }),
    saveMailbox: (payload: PileMailboxInput): Promise<any> =>
      call("save-pile-mailbox", { ...payload }),
    forgetMailbox: (): Promise<any> => call("forget-pile-mailbox"),
    getLocalAI: (): Promise<any> => call("get-pile-local-ai"),
    setLocalAI: (enabled: boolean): Promise<any> => call("set-pile-local-ai", { enabled }),
    createImport: (files: PileFileInput[], mapping: unknown = null): Promise<any> =>
      call("create-pile-import", { files, mapping }),
    readMailbox: (): Promise<any> => call("create-pile-mailbox-import"),
    getImport: (id: string, offset = 0, limit = 50): Promise<any> =>
      call("get-pile-import", { id, offset, limit }),
    addImport: (id: string, leaveOut: string[]): Promise<any> =>
      call("add-pile-import", { id, leave_out: leaveOut }),
    discardImport: (id: string): Promise<any> => call("discard-pile-import", { id }),
    listRequests: (
      view = "due",
      search = "",
      offset = 0,
      limit = 50,
    ): Promise<any> => {
      const request: Record<string, unknown> = { view, offset, limit };
      if (search) request.search = search;
      return call("list-pile-requests", request);
    },
    getRequest: (id: string): Promise<any> => call("get-pile-request", { id }),
    getOriginal: (id: string): Promise<any> => call("get-pile-request-original", { id }),
    setDueDate: (id: string, dueOn: string | null, version: number): Promise<any> =>
      call("set-pile-due-date", { id, due_on: dueOn, version }),
    /** `null` confirms the received date that the request shows. */
    setReceivedDate: (id: string, receivedOn: string | null, version: number): Promise<any> =>
      call("set-pile-received-date", { id, received_on: receivedOn, version }),
    getPile: (id: string): Promise<any> => call("get-pile", { id }),
    decidePile: (
      id: string,
      decision: "confirm" | "dismiss",
      remove: string[],
      version: number,
    ): Promise<any> => call("decide-pile", { id, decision, remove, version }),
    decideMark: (id: string, decision: "confirm" | "dismiss"): Promise<any> =>
      call("decide-pile-mark", { id, decision }),
    getAnswerTexts: (): Promise<any> => call("get-answer-texts"),
    saveAnswerText: (kind: string, body: string | null, version: number): Promise<any> =>
      call("save-answer-text", { kind, body, version }),
    getRequestAnswer: (
      id: string,
      kind: string | null,
      pileId: string | null,
      standard: boolean,
    ): Promise<any> => call("get-request-answer", { id, kind, pile_id: pileId, standard }),
    saveRequestAnswer: (id: string, answer: RequestAnswerInput): Promise<any> =>
      call("save-request-answer", { id, ...answer }),
    savePileAnswer: (id: string, answer: PileAnswerInput): Promise<any> =>
      call("save-pile-answer", { id, ...answer }),
    listPileAnswers: (id: string, offset = 0, limit = 50): Promise<any> =>
      call("list-pile-answers", { id, offset, limit }),
    finishRequest: (id: string, approvedResponseSha256: string): Promise<any> =>
      call("finish-records-request", { id, approved_response_sha256: approvedResponseSha256 }),
  };
}
