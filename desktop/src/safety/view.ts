import { auditLookupId } from './audit-id.ts';
import { SAFETY_STYLES } from './safety-styles.ts';

let safetyStylesInstalled = false;

const ensureSafetyStyles = () => {
  if (safetyStylesInstalled) return;
  if (typeof document === 'undefined' || !document.head) return;
  if (document.querySelector('style[data-townlight-safety-styles]')) {
    safetyStylesInstalled = true;
    return;
  }
  const style = document.createElement('style');
  if (!style || typeof style.setAttribute !== 'function' || typeof document.head.appendChild !== 'function') return;
  style.setAttribute('data-townlight-safety-styles', '');
  style.textContent = SAFETY_STYLES;
  document.head.appendChild(style);
  safetyStylesInstalled = true;
};

export function createSafetyView(invoke: any, options: any = {}) {
  let current: any = null;
  let latestRevision = 0;
  let root: HTMLElement | null = null;
  let generation = 0;
  let loadSeq = 0;
  let ac: AbortController | null = null;

  const canWrite = () => options?.canWrite === true;
  const canApprove = () => options?.canApprove === true;
  const isAdmin = () => options?.isAdmin === true;

  const setStatus = (message: string) => {
    const el = root?.querySelector('[data-safety-status]');
    if (el) el.textContent = message;
  };
  const unwrap = (res: any) => (res && res.result !== undefined ? res.result : res);
  const field = (name: string) =>
    root?.querySelector(`[data-safety-form] [name="${name}"]`) as
      | HTMLInputElement
      | HTMLTextAreaElement
      | HTMLSelectElement
      | null;

  const lines = (value: any): string[] =>
    String(value ?? '')
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);

  const parseStatistics = (value: any): any[] | null => {
    const entries: any[] = [];
    for (const line of lines(value)) {
      const comma = line.lastIndexOf(',');
      if (comma < 1) return null;
      const label = line.slice(0, comma).trim();
      const raw = line.slice(comma + 1).trim();
      if (!label || !/^[0-9]+$/.test(raw)) return null;
      entries.push({ label, count: Number(raw) });
    }
    return entries;
  };

  const clearForm = () => {
    const form = root?.querySelector('[data-safety-form]') as HTMLFormElement | null;
    form?.reset();
    if (form) {
      delete form.dataset.currentId;
      delete form.dataset.currentRevision;
    }
    const kind = field('kind');
    if (kind) kind.disabled = false;
    for (const selector of ['[data-safety-confirm]', '[data-safety-publish-confirm]']) {
      const box = root?.querySelector(selector) as HTMLInputElement | null;
      if (box) box.checked = false;
    }
    const preview = root?.querySelector('[data-safety-public-preview]');
    if (preview) preview.textContent = '';
    const history = root?.querySelector('[data-safety-history]') as HTMLSelectElement | null;
    if (history) history.replaceChildren();
  };

  const fillCurrent = () => {
    const form = root?.querySelector('[data-safety-form]') as HTMLFormElement | null;
    if (!form || !current) return;
    const content = current.content ?? {};
    const kind = field('kind');
    if (kind) {
      kind.value = String(current.kind ?? 'public_information');
      kind.disabled = true;
    }
    const topic = field('topic');
    if (topic) topic.value = String(content.topic ?? '');
    const facts = field('facts');
    if (facts) facts.value = Array.isArray(content.facts) ? content.facts.join('\n') : '';
    const staffId = field('staff_id');
    if (staffId) staffId.value = String(content.staff_id ?? '');
    const topics = field('topics');
    if (topics) topics.value = Array.isArray(content.topics) ? content.topics.join('\n') : '';
    const statistics = field('statistics');
    if (statistics) {
      statistics.value = Array.isArray(content.statistics)
        ? content.statistics.map((entry: any) => `${entry.label}, ${entry.count}`).join('\n')
        : '';
    }
    const notes = field('internal_notes');
    if (notes) notes.value = String(content.internal_notes ?? '');
    for (const selector of ['[data-safety-confirm]', '[data-safety-publish-confirm]']) {
      const box = root?.querySelector(selector) as HTMLInputElement | null;
      if (box) box.checked = false;
    }
    form.dataset.currentId = String(current.id ?? '');
    form.dataset.currentRevision = String(current.revision ?? '');
  };

  const renderPublicPreview = () => {
    const preview = root?.querySelector('[data-safety-public-preview]');
    if (!preview) return;
    if (!current) {
      preview.textContent = '';
      return;
    }
    if (current.public) {
      preview.textContent = JSON.stringify(
        {
          ...current.public,
          sha256: current.sha256,
          status: current.status,
          approval: current.approval,
          release: current.release,
        },
        null,
        2,
      );
      return;
    }
    const publicContent = { ...(current.content ?? {}) };
    delete publicContent.internal_notes;
    delete publicContent.staff_id;
    preview.textContent = JSON.stringify(
      {
        ...publicContent,
        revision: current.revision,
        sha256: current.sha256,
        status: current.status,
        approval: current.approval,
        release: current.release,
      },
      null,
      2,
    );
  };

  const syncControls = () => {
    if (!root) return;
    if (!canWrite()) return;
    const stale = !!current && Number(current.revision) !== Number(latestRevision);
    const approveButton = root.querySelector('[data-safety-approve]') as HTMLButtonElement | null;
    if (approveButton) {
      approveButton.hidden = !canApprove();
      approveButton.disabled = !canApprove() || !current || stale;
    }
    const publishButton = root.querySelector('[data-safety-publish]') as HTMLButtonElement | null;
    if (publishButton) {
      publishButton.hidden = !canApprove();
      publishButton.disabled =
        !canApprove() || !current || stale || current.status !== 'approved';
    }
    const retractButton = root.querySelector('[data-safety-retract]') as HTMLButtonElement | null;
    if (retractButton) {
      retractButton.hidden = !canApprove();
      retractButton.disabled =
        !canApprove()
        || !current
        || stale
        || !current.release
        || !!current.release.retracted_at;
    }
    const auditButton = root.querySelector('[data-safety-audit]') as HTMLButtonElement | null;
    if (auditButton) auditButton.disabled = !current || stale;
    const form = root.querySelector('[data-safety-form]') as HTMLFormElement | null;
    if (form) {
      form.querySelectorAll('input, textarea, select').forEach((el) => {
        const input = el as HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
        input.disabled = stale;
      });
      const kind = field('kind');
      if (kind && current) kind.disabled = true;
      const submit = form.querySelector('button[type="submit"]') as HTMLButtonElement | null;
      if (submit) submit.disabled = stale;
    }
  };

  let busy = false;
  const safetyPayload = (): any | null => {
    const kind = String(field('kind')?.value ?? 'public_information');
    const internal_notes = String(field('internal_notes')?.value ?? '');
    if (kind === 'public_information') {
      return {
        kind,
        topic: String(field('topic')?.value ?? ''),
        facts: lines(field('facts')?.value),
        internal_notes,
      };
    }
    if (kind === 'training_record') {
      return {
        kind,
        staff_id: String(field('staff_id')?.value ?? ''),
        topics: lines(field('topics')?.value),
        internal_notes,
      };
    }
    const statistics = parseStatistics(field('statistics')?.value);
    if (statistics === null) {
      setStatus('Use one statistic per line as: label, count');
      return null;
    }
    return { kind, statistics, internal_notes };
  };

  const save = async () => {
    if (busy || !root || !canWrite()) return;
    if (current && Number(current.revision) !== Number(latestRevision)) return;
    const form = root.querySelector('[data-safety-form]') as HTMLFormElement | null;
    if (!form) return;
    const payload = safetyPayload();
    if (!payload) return;
    const g = generation;
    const id = form.dataset.currentId;
    const revision = Number(form.dataset.currentRevision || 0);
    const controls = Array.from(form.querySelectorAll('input, textarea, select, button')) as Array<
      HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement | HTMLButtonElement
    >;
    busy = true;
    controls.forEach((control) => (control.disabled = true));
    try {
      const request = id
        ? { operation: 'edit', id, payload: { ...payload, expected_revision: revision } }
        : { operation: 'create', payload };
      if (id) delete (request.payload as any).kind;
      const res = await invoke('safety_request', { request });
      if (g !== generation) return;
      const saved = unwrap(res);
      const savedId = String(saved?.id ?? saved?.item?.id ?? id ?? '');
      await loadList(savedId);
      if (g !== generation) return;
      setStatus('Saved');
    } catch (error: any) {
      if (g === generation) setStatus(error?.message ? String(error.message) : 'Save failed');
    } finally {
      if (g === generation) {
        controls.forEach((control) => (control.disabled = false));
        busy = false;
        syncControls();
      }
    }
  };

  const approve = async () => {
    if (!root || !current || !canApprove()) return;
    if (Number(current.revision) !== Number(latestRevision)) return;
    const checkbox = root.querySelector('[data-safety-confirm]') as HTMLInputElement | null;
    if (!checkbox?.checked) {
      setStatus('Confirm approval first');
      return;
    }
    const g = generation;
    const id = String(current.id);
    try {
      const res = await invoke('safety_request', {
        request: {
          operation: 'approve',
          id,
          payload: {
            expected_revision: current.revision,
            expected_sha256: current.sha256,
            confirm: true,
          },
        },
      });
      if (g !== generation) return;
      unwrap(res);
      await loadCurrent(id);
      if (g !== generation) return;
      setStatus('Approved');
    } catch (error: any) {
      if (g === generation) setStatus(error?.message ? String(error.message) : 'Approval failed');
    }
  };

  const publish = async () => {
    if (!root || !current || !canApprove()) return;
    if (Number(current.revision) !== Number(latestRevision)) return;
    const checkbox = root.querySelector('[data-safety-publish-confirm]') as HTMLInputElement | null;
    if (!checkbox?.checked) {
      setStatus('Confirm publication first');
      return;
    }
    const g = generation;
    const id = String(current.id);
    try {
      const res = await invoke('safety_request', {
        request: {
          operation: 'publish',
          id,
          payload: {
            expected_revision: current.revision,
            expected_sha256: current.sha256,
            confirm: true,
          },
        },
      });
      if (g !== generation) return;
      unwrap(res);
      await loadCurrent(id);
      if (g !== generation) return;
      setStatus('Published');
    } catch (error: any) {
      if (g === generation) setStatus(error?.message ? String(error.message) : 'Publication failed');
    }
  };

  const retract = async () => {
    if (!root || !current || !canApprove()) return;
    if (Number(current.revision) !== Number(latestRevision)) return;
    const reasonInput = root.querySelector('[data-safety-retract-reason]') as HTMLInputElement | null;
    const reason = String(reasonInput?.value ?? '').trim();
    if (!reason) {
      setStatus('Enter a reason to retract');
      return;
    }
    const g = generation;
    const id = String(current.id);
    try {
      const res = await invoke('safety_request', {
        request: {
          operation: 'retract',
          id,
          payload: { revision: current.revision, reason },
        },
      });
      if (g !== generation) return;
      unwrap(res);
      await loadCurrent(id);
      if (g !== generation) return;
      setStatus('Retracted');
    } catch (error: any) {
      if (g === generation) setStatus(error?.message ? String(error.message) : 'Retraction failed');
    }
  };

  const showAudit = async (id: string) => {
    if (!id) {
      setStatus('Choose an item or enter an item ID');
      return;
    }
    const g = generation;
    try {
      const res = await invoke('safety_request', { request: { operation: 'audit', id } });
      if (g !== generation) return;
      const output = root?.querySelector('[data-safety-audit-output]');
      if (output) output.textContent = JSON.stringify(unwrap(res), null, 2);
    } catch (error: any) {
      if (g === generation) setStatus(error?.message ? String(error.message) : 'Audit trail failed');
    }
  };

  const auditCurrent = async () => {
    const entered = root?.querySelector('[data-safety-audit-id]') as HTMLInputElement | null;
    await showAudit(auditLookupId(entered?.value, current?.id));
  };

  const verifyAudit = async () => {
    const g = generation;
    try {
      const res = await invoke('safety_request', { request: { operation: 'verify' } });
      if (g !== generation) return;
      const output = root?.querySelector('[data-safety-verify-output]');
      if (output) output.textContent = JSON.stringify(unwrap(res), null, 2);
    } catch (error: any) {
      if (g === generation) setStatus(error?.message ? String(error.message) : 'Audit check failed');
    }
  };

  const loadCurrent = async (id: string, revision?: number) => {
    const g = generation;
    const seq = ++loadSeq;
    try {
      const request: any = { operation: 'get', id };
      if (revision) request.revision = revision;
      const res = await invoke('safety_request', { request });
      if (g !== generation || seq !== loadSeq) return;
      current = unwrap(res) ?? null;
      if (!revision) latestRevision = Number(current?.revision ?? 0);
      fillCurrent();
      renderPublicPreview();
      const history = root?.querySelector('[data-safety-history]') as HTMLSelectElement | null;
      if (history) {
        history.replaceChildren();
        for (let rev = 1; rev <= latestRevision; rev += 1) {
          const option = document.createElement('option');
          option.value = String(rev);
          option.textContent = String(rev);
          if (current && Number(current.revision) === rev) option.selected = true;
          history.appendChild(option);
        }
      }
      syncControls();
    } catch (error: any) {
      if (g === generation && seq === loadSeq)
        setStatus(error?.message ? String(error.message) : 'Failed to load item');
    }
  };

  const itemLabel = (item: any): string => {
    const content = item?.content ?? {};
    const title =
      content.topic ??
      content.staff_id ??
      (Array.isArray(content.statistics) && content.statistics.length
        ? content.statistics[0].label
        : item?.id);
    return `${String(item?.kind ?? '')}: ${String(title ?? item?.id)} (${String(item?.status ?? '')})`;
  };

  const loadList = async (preferredId?: string) => {
    const g = generation;
    const seq = ++loadSeq;
    setStatus('Loading…');
    try {
      const res = await invoke('safety_request', { request: { operation: 'list' } });
      if (g !== generation || seq !== loadSeq) return;
      const data = unwrap(res);
      const items = Array.isArray(data) ? data : data?.items ?? [];
      const select = root?.querySelector('[data-safety-list]') as HTMLSelectElement | null;
      if (!select) return;
      select.replaceChildren();
      for (const item of items) {
        const option = document.createElement('option');
        option.value = String(item.id);
        option.textContent = itemLabel(item);
        select.appendChild(option);
      }
      if (!items.length) {
        current = null;
        clearForm();
        syncControls();
        setStatus('No records');
        return;
      }
      const chosen =
        preferredId && items.some((item: any) => String(item.id) === String(preferredId))
          ? String(preferredId)
          : String(items[0].id);
      select.value = chosen;
      setStatus('');
      await loadCurrent(chosen);
      if (g !== generation) return;
      syncControls();
    } catch (error: any) {
      if (g === generation && seq === loadSeq)
        setStatus(error?.message ? String(error.message) : 'Failed to load safety records');
    }
  };

  const render = () => {
    ensureSafetyStyles();
    const status = '<p role="status" data-safety-status></p>';
    if (!canWrite()) {
      return (
        '<section data-townlight-safety><h2>Safety</h2>' +
        '<p>Read-only audit access. Public information, training records and aggregate statistics are reviewed by staff and approvers.</p>' +
        '<label>Item ID <input name="audit_id" data-safety-audit-id type="text" placeholder="00000000-0000-0000-0000-000000000000"></label>' +
        '<button type="button" data-safety-audit>Show audit trail</button>' +
        '<button type="button" data-safety-verify>Check audit chain</button>' +
        '<pre data-safety-audit-output></pre>' +
        '<pre data-safety-verify-output></pre>' +
        status +
        '</section>'
      );
    }
    const approverControls = canApprove()
      ? '<label><input type="checkbox" data-safety-confirm> Approve this exact revision</label>' +
        '<button type="button" data-safety-approve>Approve</button>' +
        '<label><input type="checkbox" data-safety-publish-confirm> Publish this approved revision</label>' +
        '<button type="button" data-safety-publish>Publish</button>' +
        '<label>Retraction reason <input type="text" data-safety-retract-reason></label>' +
        '<button type="button" data-safety-retract>Retract</button>'
      : '';
    return (
      '<section data-townlight-safety><h2>Safety</h2>' +
      '<button data-safety-refresh>Refresh</button>' +
      '<label>Choose item <select data-safety-list></select></label>' +
      '<label>History <select data-safety-history></select></label>' +
      '<form data-safety-form>' +
      '<label>Kind <select name="kind">' +
      '<option value="public_information">Public information</option>' +
      '<option value="training_record">Training record</option>' +
      '<option value="aggregate_statistics">Aggregate statistics</option>' +
      '</select></label>' +
      '<label>Topic (public information) <input name="topic"></label>' +
      '<label>Facts (public information, one per line) <textarea name="facts"></textarea></label>' +
      '<label>Staff ID (training record) <input name="staff_id"></label>' +
      '<label>Topics (training record, one per line) <textarea name="topics"></textarea></label>' +
      '<label>Statistics (aggregate statistics, one per line as label, count) <textarea name="statistics"></textarea></label>' +
      '<label>Internal notes (never public) <textarea name="internal_notes"></textarea></label>' +
      '<button type="button" data-safety-new>New item</button>' +
      '<button type="submit">Save</button>' +
      '</form>' +
      approverControls +
      '<pre data-safety-public-preview></pre>' +
      '<label>Item ID for audit <input type="text" data-safety-audit-id></label>' +
      '<button type="button" data-safety-audit>Show audit trail</button>' +
      '<button type="button" data-safety-verify>Check audit chain</button>' +
      '<pre data-safety-audit-output></pre>' +
      '<pre data-safety-verify-output></pre>' +
      status +
      '</section>'
    );
  };

  const bind = async (parent: ParentNode | HTMLElement = document) => {
    ensureSafetyStyles();
    ac?.abort();
    ac = new AbortController();
    const { signal } = ac;
    const section = (parent as HTMLElement).matches?.('section[data-townlight-safety]')
      ? (parent as HTMLElement)
      : (parent.querySelector('section[data-townlight-safety]') as HTMLElement | null);
    if (!section) return;
    root = section;
    section.querySelector('[data-safety-refresh]')?.addEventListener('click', () => void loadList(), {
      signal,
    });
    section.querySelector('[data-safety-list]')?.addEventListener(
      'change',
      (event) => {
        const id = (event.target as HTMLSelectElement).value;
        if (id) void loadCurrent(id);
      },
      { signal },
    );
    section.querySelector('[data-safety-history]')?.addEventListener(
      'change',
      (event) => {
        if (current)
          void loadCurrent(String(current.id), Number((event.target as HTMLSelectElement).value));
      },
      { signal },
    );
    section.querySelector('[data-safety-new]')?.addEventListener(
      'click',
      () => {
        loadSeq += 1;
        current = null;
        latestRevision = 0;
        clearForm();
        const kind = field('kind');
        if (kind) kind.disabled = false;
        syncControls();
        setStatus('');
      },
      { signal },
    );
    section.querySelector('[data-safety-form]')?.addEventListener(
      'submit',
      (event) => {
        event.preventDefault();
        void save();
      },
      { signal },
    );
    section.querySelector('[data-safety-approve]')?.addEventListener(
      'click',
      () => {
        void approve();
      },
      { signal },
    );
    section.querySelector('[data-safety-publish]')?.addEventListener(
      'click',
      () => {
        void publish();
      },
      { signal },
    );
    section.querySelector('[data-safety-retract]')?.addEventListener(
      'click',
      () => {
        void retract();
      },
      { signal },
    );
    section.querySelector('[data-safety-audit]')?.addEventListener(
      'click',
      () => {
        void auditCurrent();
      },
      { signal },
    );
    section.querySelector('[data-safety-verify]')?.addEventListener(
      'click',
      () => {
        void verifyAudit();
      },
      { signal },
    );
    if (canWrite()) {
      await loadList();
      syncControls();
    }
  };

  const reset = () => {
    generation += 1;
    ac?.abort();
    ac = null;
    current = null;
    latestRevision = 0;
    busy = false;
    root?.replaceChildren();
    root = null;
  };

  return { render, bind, reset, isAdmin };
}
