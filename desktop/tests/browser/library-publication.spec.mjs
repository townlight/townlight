import { test, expect } from '@playwright/test';

test('reset ignores stale async list response', async ({ page }) => {
  await page.route('**/library-fixture', route => route.fulfill({
    status: 200,
    contentType: 'text/html',
    body: '<!doctype html><html><body></body></html>',
  }));
  await page.goto('/library-fixture');
  await page.evaluate(async () => {
    const { createLibraryView } = await import('/src/library/view.ts');
    let resolveList;
    const fakeInvoke = (command, envelope) => {
      const operation = envelope.request.operation;
      if (command === 'library_request' && operation === 'list') return new Promise(resolve => { resolveList = resolve; });
      throw new Error('unexpected operation: ' + operation);
    };
    const view = createLibraryView(fakeInvoke);
    document.body.innerHTML = view.render();
    const pending = view.bind(document);
    view.reset();
    resolveList({ result: [{ id: 'SECRET-OLD', title: 'SECRET-OLD' }] });
    await pending;
  });
  await expect(page.locator('body')).not.toContainText('SECRET-OLD');
  await expect(page.locator('[data-townlight-library]')).toBeEmpty();
});

test('new draft keeps typed fields when the initial list response arrives late', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/library-draft-race-fixture', route => route.fulfill({
    contentType: 'text/html', body: '<!doctype html><html><body></body></html>',
  }));
  await page.goto('/library-draft-race-fixture');
  await page.evaluate(async () => {
    const { createLibraryView } = await import('/src/library/view.ts');
    const id = '11111111-1111-4111-8111-111111111111';
    let holdList = true;
    let saved = null;
    window.calls = [];
    const invoke = async (command, envelope) => {
      if (command !== 'library_request') throw new Error('wrong native command');
      const request = envelope.request;
      window.calls.push(request.operation);
      if (request.operation === 'list') {
        if (holdList) {
          holdList = false;
          return await new Promise(resolve => {
            window.releaseInitialList = () => resolve({ result: [] });
          });
        }
        return { result: saved ? [saved] : [] };
      }
      if (request.operation === 'create') {
        const content = { ...request.payload, id, revision: 1 };
        delete content.private_notes;
        saved = { id, revision: 1, sha256: 'a'.repeat(64), content,
          private_notes: request.payload.private_notes, approval: null, links: [] };
        return { result: saved };
      }
      if (request.operation === 'get') return { result: saved };
      throw new Error('unexpected operation ' + request.operation);
    };
    window.view = createLibraryView(invoke);
    document.body.innerHTML = window.view.render();
    window.pendingBind = window.view.bind(document);
  });
  await page.locator('[data-library-new]').click();
  await page.fill('[data-library-form] [name="title"]', 'Late list program');
  await page.fill('[data-library-form] [name="starts_at"]', '2026-12-01T10:00');
  await page.fill('[data-library-form] [name="location"]', 'Main Hall');
  await page.fill('[data-library-form] [name="description"]', 'Public program text');
  await page.evaluate(async () => { window.releaseInitialList(); await window.pendingBind; });
  await expect(page.locator('[data-library-form] [name="title"]')).toHaveValue('Late list program');
  await expect(page.locator('[data-library-status]')).not.toHaveText('No records');
  await page.locator('[data-library-form] button[type="submit"]').click();
  await expect(page.locator('[data-library-status]')).toHaveText('Saved');
  expect(await page.evaluate(() => window.calls.filter(op => op === 'create').length)).toBe(1);
  expect(errors).toEqual([]);
});

test('stale record load does not overwrite the selected history revision', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/library-stale-load-fixture', route => route.fulfill({
    contentType: 'text/html', body: '<!doctype html><html><body></body></html>',
  }));
  await page.goto('/library-stale-load-fixture');
  await page.evaluate(async () => {
    const { createLibraryView } = await import('/src/library/view.ts');
    const id = '11111111-1111-4111-8111-111111111111';
    const latest = { id, revision: 2, sha256: 'b'.repeat(64), private_notes: 'LATEST',
      content: { id, revision: 2, title: 'Latest title', starts_at: '2026-12-01T10:00:00Z',
        location: 'Main Hall', description: 'Latest text' }, approval: null, links: [] };
    const old = { id, revision: 1, sha256: 'a'.repeat(64), private_notes: 'OLD',
      content: { id, revision: 1, title: 'Old title', starts_at: '2026-12-01T10:00:00Z',
        location: 'Main Hall', description: 'Old text' }, approval: null, links: [] };
    window.holdLatest = false;
    window.releaseLatest = [];
    const invoke = async (command, envelope) => {
      if (command !== 'library_request') throw new Error('wrong native command');
      const request = envelope.request;
      if (request.operation === 'list') return { result: [latest] };
      if (request.operation === 'get') {
        if (request.revision === 1) return { result: old };
        if (window.holdLatest) {
          return await new Promise(resolve => { window.releaseLatest.push(() => resolve({ result: latest })); });
        }
        return { result: latest };
      }
      throw new Error('unexpected operation ' + request.operation);
    };
    window.view = createLibraryView(invoke);
    document.body.innerHTML = window.view.render();
    await window.view.bind(document);
  });
  await expect(page.locator('[data-library-form]')).toHaveAttribute('data-current-revision', '2');
  await page.evaluate(() => { window.holdLatest = true; });
  await page.locator('[data-library-refresh]').click();
  await expect.poll(() => page.evaluate(() => window.releaseLatest.length)).toBe(1);
  await page.locator('[data-library-history]').selectOption('1');
  await expect(page.locator('[data-library-form]')).toHaveAttribute('data-current-revision', '1');
  await page.evaluate(async () => {
    window.releaseLatest.shift()();
    await new Promise(resolve => setTimeout(resolve, 50));
  });
  await expect(page.locator('[data-library-form]')).toHaveAttribute('data-current-revision', '1');
  await expect(page.locator('[data-library-form] [name="title"]')).toHaveValue('Old title');
  expect(errors).toEqual([]);
});
test('first load shows the department stopped message', async ({ page }) => {
  await page.route('**/library-stopped-fixture', route => route.fulfill({
    contentType: 'text/html', body: '<!doctype html><html><body></body></html>',
  }));
  await page.goto('/library-stopped-fixture');
  const message = 'Library is stopped because its database cannot be opened. Your records were not changed. Ask your administrator to read the City workflow services log on the city computer, fix the problem, and restart the services.';
  await page.evaluate(async (message) => {
    const { createLibraryView } = await import('/src/library/view.ts');
    const invoke = async () => {
      throw { code: 'department-store-unavailable', message, outcome_unknown: false };
    };
    window.view = createLibraryView(invoke);
    document.body.innerHTML = window.view.render();
    await window.view.bind(document);
  }, message);
  await expect(page.locator('[data-library-status]')).toHaveText(message);
});
