import { test, expect } from '@playwright/test';

test('Elections view preserves exact approved text, correction target, settings, and account reset', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/elections-publication-fixture', route => route.fulfill({
    contentType: 'text/html', body: '<!doctype html><html><body></body></html>',
  }));
  await page.goto('/elections-publication-fixture');
  await page.evaluate(async () => {
    const { createElectionsView } = await import('/src/elections/view.ts');
    const id = '11111111-1111-4111-8111-111111111111';
    const articleId = '22222222-2222-4222-8222-222222222222';
    const officialId = '33333333-3333-4333-8333-333333333333';
    window.calls = [];
    window.seeds = [];
    window.admin = false;
    window.missingLink = false;
    window.hold = false;
    const fixture = { id, revision: 2, sha256: 'a'.repeat(64), private_notes: 'SECRET-NOTE',
      content: { id, revision: 2, title: '<img src=x onerror=alert(1)> Fictional checklist',
        jurisdiction: 'Example City', election: 'Fictional Election', description: 'Safe public text',
        official_source: 'https://example.gov/checklist', source_version: '2' },
      approval: { actor_id: officialId }, links: [] };
    window.fixture = fixture;
    const invoke = async (command, envelope) => {
      if (command !== 'elections_request') throw new Error('wrong native command');
      const request = envelope.request;
      window.calls.push(request);
      if (request.operation === 'list') return { result: [fixture] };
      if (request.operation === 'get') {
        if (window.hold) return await new Promise(resolve => { window.releaseOld = () => resolve({ result: fixture }); });
        return { result: request.revision === 1 ? { ...fixture, revision: 1,
          links: window.missingLink ? [] : [{ article_id: articleId }] } : fixture };
      }
      if (request.operation === 'source') return { result: fixture };
      if (request.operation === 'settings') return { result: { revision: 1,
        elections_official_ids: [], candidates: [{ id: officialId, name: 'Separate official',
          email: 'official@example.org', native_role: 'clerk' }] } };
      if (request.operation === 'save-settings') return { result: {} };
      if (['approve', 'edit', 'create', 'receipts'].includes(request.operation)) return { result: fixture };
      throw new Error('unexpected operation ' + request.operation);
    };
    window.view = createElectionsView(invoke, {
      get isAdmin() { return window.admin; }, openCommunications(seed) { window.seeds.push(seed); },
    });
    document.body.innerHTML = window.view.render();
    await window.view.bind(document);
  });
  await expect(page.locator('[name=private_notes]')).toHaveValue('SECRET-NOTE');
  await expect(page.locator('[data-elections-public-preview]')).not.toContainText('SECRET-NOTE');
  await expect(page.locator('img')).toHaveCount(0);
  await expect(page.locator('[data-elections-settings]')).toBeHidden();
  expect(await page.evaluate(() => window.calls.some(call => call.operation === 'settings'))).toBe(false);
  await page.locator('[data-elections-comms]').click();
  await expect.poll(() => page.evaluate(() => window.seeds.length)).toBe(1);
  const seed = await page.evaluate(() => window.seeds[0]);
  expect(seed.article_id).toBe('22222222-2222-4222-8222-222222222222');
  expect(seed.body).toBe('Jurisdiction: Example City\nElection: Fictional Election\n\nSafe public text\n\nOfficial source: https://example.gov/checklist\nSource version: 2');
  expect(JSON.stringify(seed)).not.toContain('SECRET-NOTE');
  await page.evaluate(() => { window.missingLink = true; });
  await page.locator('[data-elections-comms]').click();
  await expect(page.locator('[data-elections-status]')).toContainText('Link the existing published article');
  expect(await page.evaluate(() => window.seeds.length)).toBe(1);
  await page.locator('[data-elections-history]').selectOption('1');
  await expect(page.locator('[data-elections-form] button[type=submit]')).toBeDisabled();
  await expect(page.locator('[data-elections-comms]')).toBeDisabled();
  await page.locator('[data-elections-history]').selectOption('2');
  await expect(page.locator('[data-elections-comms]')).toBeEnabled();
  await page.locator('[data-elections-confirm]').check();
  await page.locator('[data-elections-approve]').click();
  await expect(page.locator('[data-elections-status]')).toHaveText('Approved');
  await expect(page.locator('[data-elections-confirm]')).not.toBeChecked();
  const approval = await page.evaluate(() => window.calls.find(call => call.operation === 'approve'));
  expect(approval.payload).toEqual({ expected_revision: 2, expected_sha256: 'a'.repeat(64), confirm: true });
  await page.evaluate(async () => {
    window.admin = true;
    document.body.innerHTML = window.view.render();
    await window.view.bind(document);
  });
  await expect(page.locator('[data-elections-settings]')).toBeVisible();
  await page.locator('[data-elections-candidates] input').check();
  await page.locator('[data-elections-save-settings]').click();
  await expect(page.locator('[data-elections-status]')).toContainText('settings saved');
  const setting = await page.evaluate(() => window.calls.find(call => call.operation === 'save-settings'));
  expect(setting.payload).toEqual({ expected_revision: 1,
    elections_official_ids: ['33333333-3333-4333-8333-333333333333'] });
  await page.evaluate(() => { window.hold = true; });
  await page.locator('[data-elections-refresh]').click();
  await expect.poll(() => page.evaluate(() => typeof window.releaseOld)).toBe('function');
  await page.evaluate(() => { window.view.reset(); window.releaseOld(); });
  await expect(page.locator('body')).not.toContainText('SECRET-NOTE');
  await expect(page.locator('[data-townlight-elections]')).toBeEmpty();
  expect(errors).toEqual([]);
});

test('new draft keeps typed fields when the initial list response arrives late', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/elections-draft-race-fixture', route => route.fulfill({
    contentType: 'text/html', body: '<!doctype html><html><body></body></html>',
  }));
  await page.goto('/elections-draft-race-fixture');
  await page.evaluate(async () => {
    const { createElectionsView } = await import('/src/elections/view.ts');
    const id = '11111111-1111-4111-8111-111111111111';
    let holdList = true;
    let saved = null;
    window.calls = [];
    const invoke = async (command, envelope) => {
      if (command !== 'elections_request') throw new Error('wrong native command');
      const request = envelope.request;
      window.calls.push(request.operation);
      if (request.operation === 'settings') {
        return { result: { revision: 1, candidates: [], elections_official_ids: [] } };
      }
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
    window.view = createElectionsView(invoke);
    document.body.innerHTML = window.view.render();
    window.pendingBind = window.view.bind(document);
  });
  await page.locator('[data-elections-new]').click();
  await page.fill('[data-elections-form] [name="title"]', 'Late list draft');
  await page.fill('[data-elections-form] [name="jurisdiction"]', 'Example City');
  await page.fill('[data-elections-form] [name="election"]', 'Fictional election');
  await page.fill('[data-elections-form] [name="description"]', 'Public checklist text');
  await page.evaluate(async () => { window.releaseInitialList(); await window.pendingBind; });
  await expect(page.locator('[data-elections-form] [name="title"]')).toHaveValue('Late list draft');
  await expect(page.locator('[data-elections-status]')).not.toHaveText('No records');
  await page.locator('[data-elections-form] button[type="submit"]').click();
  await expect(page.locator('[data-elections-status]')).toHaveText('Saved');
  expect(await page.evaluate(() => window.calls.filter(op => op === 'create').length)).toBe(1);
  expect(errors).toEqual([]);
});

test('stale record load does not overwrite the selected history revision', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/elections-stale-load-fixture', route => route.fulfill({
    contentType: 'text/html', body: '<!doctype html><html><body></body></html>',
  }));
  await page.goto('/elections-stale-load-fixture');
  await page.evaluate(async () => {
    const { createElectionsView } = await import('/src/elections/view.ts');
    const id = '11111111-1111-4111-8111-111111111111';
    const latest = { id, revision: 2, sha256: 'b'.repeat(64), private_notes: 'LATEST',
      content: { id, revision: 2, title: 'Latest title', jurisdiction: 'Example City',
        election: 'Fictional election', description: 'Latest text', official_source: '', source_version: '2' },
      approval: null, links: [] };
    const old = { id, revision: 1, sha256: 'a'.repeat(64), private_notes: 'OLD',
      content: { id, revision: 1, title: 'Old title', jurisdiction: 'Example City',
        election: 'Fictional election', description: 'Old text', official_source: '', source_version: '1' },
      approval: null, links: [] };
    window.holdLatest = false;
    window.releaseLatest = [];
    const invoke = async (command, envelope) => {
      if (command !== 'elections_request') throw new Error('wrong native command');
      const request = envelope.request;
      if (request.operation === 'settings') {
        return { result: { revision: 1, candidates: [], elections_official_ids: [] } };
      }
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
    window.view = createElectionsView(invoke);
    document.body.innerHTML = window.view.render();
    await window.view.bind(document);
  });
  await expect(page.locator('[data-elections-form]')).toHaveAttribute('data-current-revision', '2');
  await page.evaluate(() => { window.holdLatest = true; });
  await page.locator('[data-elections-refresh]').click();
  await expect.poll(() => page.evaluate(() => window.releaseLatest.length)).toBe(1);
  await page.locator('[data-elections-history]').selectOption('1');
  await expect(page.locator('[data-elections-form]')).toHaveAttribute('data-current-revision', '1');
  await page.evaluate(async () => {
    window.releaseLatest.shift()();
    await new Promise(resolve => setTimeout(resolve, 50));
  });
  await expect(page.locator('[data-elections-form]')).toHaveAttribute('data-current-revision', '1');
  await expect(page.locator('[data-elections-form] [name="title"]')).toHaveValue('Old title');
  expect(errors).toEqual([]);
});

test('first load shows the department stopped message', async ({ page }) => {
  await page.route('**/elections-stopped-fixture', route => route.fulfill({
    contentType: 'text/html', body: '<!doctype html><html><body></body></html>',
  }));
  await page.goto('/elections-stopped-fixture');
  const message = 'Elections is stopped because its database cannot be opened. Your records were not changed. Ask your administrator to read the City workflow services log on the city computer, fix the problem, and restart the services.';
  await page.evaluate(async (message) => {
    const { createElectionsView } = await import('/src/elections/view.ts');
    const invoke = async () => {
      throw { code: 'department-store-unavailable', message, outcome_unknown: false };
    };
    window.view = createElectionsView(invoke);
    document.body.innerHTML = window.view.render();
    await window.view.bind(document);
  }, message);
  await expect(page.locator('[data-elections-status]')).toHaveText(message);
});
