import {writeFile} from 'node:fs/promises';
import {expect, test} from '@playwright/test';

const MEETING = '11111111-1111-4111-8111-111111111111';
const VTT = 'WEBVTT\n\n00:01.000 --> 00:02.000\nHello\n';

async function mount(page, {refuse = null, publications = []} = {}) {
  await page.route('http://127.0.0.1:5174/', route => route.fulfill({contentType: 'text/html', body: '<!doctype html><html lang="en"><title>Meetings</title><body></body></html>'}));
  await page.goto('/');
  await page.evaluate(async ({meeting, refuse, publications}) => {
    const {bindPublisher, publisherMarkup} = await import('/src/meetings/publisher.js');
    window.__calls = [];
    window.__asked = [];
    window.confirm = text => { window.__asked.push(text); return true; };
    document.body.innerHTML = `<main><h2>Meetings</h2><section data-clerk-workspace></section>${publisherMarkup()}</main>`;
    const invoke = async (command, {request}) => {
      window.__calls.push(request);
      if (request.operation === 'publisher-status') return {configured: true, publications};
      if (request.operation === 'state') return {records_requests: [{id: 'r1', request_id: 'r1', public_tracking_number: 'REC-1', fulfilled_at_unix_seconds: 1}]};
      if (request.operation === 'publisher-recording-choices') return {selections: [{title: 'Council', selection: {meeting_id: meeting, expected_release_sha256: 'a'.repeat(64), approve_publication: false}}]};
      if (request.operation === 'publisher-captions' && refuse) throw refuse;
      return {};
    };
    bindPublisher(document, invoke, {read: async () => ({packets: []})});
    document.querySelector('[data-clerk-workspace]').dispatchEvent(new CustomEvent('clerk-meeting-change', {detail: meeting}));
  }, {meeting: MEETING, refuse, publications});
  await expect(page.getByRole('button', {name: 'Send captions to website'})).toBeEnabled();
}

const file = page => page.getByLabel(/^Captions file for the recording chosen above/);
const box = page => page.getByRole('checkbox', {name: /^I played this recording with these captions/});
const language = page => page.getByLabel('Language of the captions');
const send = page => page.getByRole('button', {name: 'Send captions to website'});
const sent = page => page.evaluate(() => window.__calls.filter(call => call.operation === 'publisher-captions'));

async function chooseRecording(page) {
  await page.getByRole('button', {name: 'Find fulfilled Records requests'}).click();
  await page.getByLabel('Fulfilled Records request').selectOption('r1');
  await expect(page.getByLabel('Eligible recording copy').locator('option')).toHaveCount(2);
  await page.getByLabel('Eligible recording copy').selectOption('0');
}

test('a clerk sends checked captions for one exact recording with the keyboard', async ({page}) => {
  await mount(page);
  await chooseRecording(page);
  await file(page).setInputFiles({name: 'council.vtt', mimeType: 'text/vtt', buffer: Buffer.from(VTT)});
  await language(page).selectOption('es');
  await box(page).focus();
  await page.keyboard.press('Space');
  await page.keyboard.press('Tab');
  await expect(send(page)).toBeFocused();
  await page.keyboard.press('Enter');
  await expect.poll(async () => (await sent(page)).length).toBe(1);
  const [{payload}] = await sent(page);
  expect(Buffer.from(payload.content_base64, 'base64').toString()).toBe(VTT);
  expect(payload.sha256).toMatch(/^[0-9a-f]{64}$/);
  expect(payload.captions_checked).toBe(true);
  expect(payload.language).toBe('es');
  expect(payload.selection).toEqual({meeting_id: MEETING, expected_release_sha256: 'a'.repeat(64), approve_publication: true});
  expect(await page.evaluate(() => window.__asked)).toEqual(['Publish council.vtt as the captions of the recording for Council?']);
  // The next send needs its own file and its own check, and the keyboard keeps its place.
  await expect(box(page)).not.toBeChecked();
  await expect(file(page)).toHaveValue('');
  await expect(send(page)).toBeFocused();
});

test('nothing goes out before a person has chosen and checked', async ({page}) => {
  await mount(page);
  await send(page).click();
  await expect(page.locator('[data-publisher-status]')).toHaveText('Choose the recording that these captions belong to.');
  await chooseRecording(page);
  await send(page).click();
  await expect(file(page)).toBeFocused();
  await expect(file(page)).toHaveAttribute('aria-invalid', 'true');
  await expect(file(page)).toHaveAccessibleDescription(/Choose a captions file\.$/);
  await file(page).setInputFiles({name: 'big.vtt', mimeType: 'text/vtt', buffer: Buffer.alloc(2 * 1024 * 1024 + 1, 'a')});
  await expect(file(page)).not.toHaveAttribute('aria-invalid', 'true');
  await send(page).click();
  await expect(file(page)).toHaveAccessibleDescription(/larger than 2 MB\.$/);
  await file(page).setInputFiles({name: 'council.vtt', mimeType: 'text/vtt', buffer: Buffer.from(VTT)});
  await send(page).click();
  await expect(language(page)).toBeFocused();
  await expect(language(page)).toHaveAccessibleDescription('Choose the language of the captions.');
  await language(page).selectOption('en');
  await expect(language(page)).not.toHaveAttribute('aria-invalid', 'true');
  await send(page).click();
  await expect(box(page)).toBeFocused();
  await expect(box(page)).toHaveAccessibleDescription('Play the recording with these captions. Then tick this box.');
  await box(page).check();
  // Another file, or another recording, needs a new check.
  await file(page).setInputFiles({name: 'other.vtt', mimeType: 'text/vtt', buffer: Buffer.from(VTT)});
  await expect(box(page)).not.toBeChecked();
  await box(page).check();
  await page.getByLabel('Eligible recording copy').selectOption('');
  await expect(box(page)).not.toBeChecked();
  expect(await sent(page)).toEqual([]);
});

test('the same file chosen again after an edit needs a new check', async ({page}, info) => {
  const path = info.outputPath('council.vtt');
  await writeFile(path, VTT);
  await mount(page);
  await chooseRecording(page);
  await file(page).setInputFiles(path);
  await language(page).selectOption('en');
  await box(page).check();
  await writeFile(path, VTT.replace('Hello', 'Hello again'));
  // A browser gives no change event for the same file, so opening the field must already clear the check.
  const opened = page.waitForEvent('filechooser');
  await file(page).click();
  const chooser = await opened;
  await expect(box(page)).not.toBeChecked();
  await expect(file(page)).toHaveValue('');
  await chooser.setFiles(path);
  await send(page).click();
  await expect(box(page)).toBeFocused();
  expect(await sent(page)).toEqual([]);
  await box(page).check();
  await send(page).click();
  await expect.poll(async () => (await sent(page)).length).toBe(1);
  expect(Buffer.from((await sent(page))[0].payload.content_base64, 'base64').toString()).toContain('Hello again');
});

test('a refused file says what is wrong next to the field', async ({page}) => {
  await mount(page, {refuse: {code: 'invalid-input', message: 'Line 3: <b>the caption</b> ends before it starts.'}});
  await chooseRecording(page);
  await file(page).setInputFiles({name: 'council.vtt', mimeType: 'text/vtt', buffer: Buffer.from(VTT)});
  await language(page).selectOption('en');
  await box(page).check();
  await send(page).click();
  await expect(file(page)).toBeFocused();
  await expect(page.locator('#publisher-captions-error')).toHaveText('Line 3: <b>the caption</b> ends before it starts.');
  await expect(page.locator('#publisher-captions-error b')).toHaveCount(0);
});

test('the status names captions, tells of an older website, and captions can be withdrawn', async ({page}) => {
  await mount(page, {publications: [{kind: 'captions', action: 'publish', sequence: 1, state: 'rejected', last_error: 'This city website cannot show captions yet. Ask city IT to update the website. Then send the captions again.'}]});
  await expect(page.locator('[data-publisher-status]')).toHaveText('Captions revision 1: needs staff attention (This city website cannot show captions yet. Ask city IT to update the website. Then send the captions again.)');
  await page.getByLabel('Withdraw item').selectOption('captions');
  await page.getByRole('button', {name: 'Withdraw from website'}).click();
  await expect.poll(() => page.evaluate(() => window.__calls.filter(call => call.operation === 'publisher-withdrawal')))
    .toEqual([{operation: 'publisher-withdrawal', id: MEETING, kind: 'captions'}]);
});

test('a clerk reads the captions as plain text before the send', async ({page}) => {
  await mount(page);
  await chooseRecording(page);
  const preview = page.getByRole('region', {name: 'Read the captions before you send them'});
  await expect(preview).toHaveCount(0);
  const text = 'WEBVTT\r\n\r\nNOTE not shown\r\n\r\n1\r\n00:00:01.000 --> 00:00:02.000 align:start\r\n<v.loud Chair>The <i>meeting</i> &amp; order\r\nsecond row\r\n\r\n00:04.500 --> 00:05.000\r\n<img src=x onerror=alert(1)>Hi &lt;b&gt;\r\n\r\n00:06.000 --> 00:07.000\r\nBye <script src=x\r\n';
  await file(page).setInputFiles({name: 'council.vtt', mimeType: 'text/vtt', buffer: Buffer.from(text)});
  await expect(page.locator('[data-publisher-preview-count]')).toHaveText('council.vtt: 3 captions.');
  const words = page.locator('[data-publisher-preview-text]');
  expect(await words.textContent()).toBe('00:00:01  Chair: The meeting & order second row\n00:04  Hi <b>\n00:06  Bye');
  await expect(words.locator('*')).toHaveCount(0);
  await file(page).setInputFiles({name: 'empty.vtt', mimeType: 'text/vtt', buffer: Buffer.from('hello')});
  await expect(page.locator('[data-publisher-preview-count]')).toHaveText('empty.vtt has no captions that this screen can read.');
});

test('a clerk sends and withdraws a copy with audio description', async ({page}) => {
  await mount(page, {publications: [{kind: 'described', action: 'publish', sequence: 1, state: 'delivered'}]});
  await expect(page.locator('[data-publisher-status]')).toHaveText('Copy with audio description revision 1: confirmed by the website');
  const describe = page.getByRole('button', {name: 'Send as the copy with audio description'});
  await describe.click();
  await expect(page.locator('[data-publisher-status]')).toHaveText('Choose the recording copy that has the audio description.');
  await chooseRecording(page);
  await describe.click();
  const calls = operation => page.evaluate(name => window.__calls.filter(call => call.operation === name), operation);
  await expect.poll(() => calls('publisher-described')).toEqual([{operation: 'publisher-described',
    payload: {meeting_id: MEETING, expected_release_sha256: 'a'.repeat(64), approve_publication: true}}]);
  await page.getByLabel('Withdraw item').selectOption('described');
  await page.getByRole('button', {name: 'Withdraw from website'}).click();
  await expect.poll(() => calls('publisher-withdrawal')).toEqual([{operation: 'publisher-withdrawal', id: MEETING, kind: 'described'}]);
});
