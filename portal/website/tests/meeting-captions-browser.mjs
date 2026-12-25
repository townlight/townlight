// SPDX-License-Identifier: Apache-2.0
// What only a real browser can show: that it accepts the captions file, and reads the same times.
import { pathToFileURL } from 'node:url';
let raw = '';
for await (const part of process.stdin) raw += part;
const input = JSON.parse(raw);
const playwright = await import(pathToFileURL(input.module).href);
const { chromium } = playwright.chromium ? playwright : playwright.default;
const browser = await chromium.launch({
  headless: true,
  ...(process.env.TOWNLIGHT_BROWSER_CHANNEL ? { channel: process.env.TOWNLIGHT_BROWSER_CHANNEL } : {}),
});
const result = {};
try {
  const page = await (await browser.newContext({ viewport: { width: 320, height: 800 } })).newPage();
  await page.goto(input.meeting);
  result.track = await page.locator('video track').evaluate(async (node) => {
    // Turning captions on makes the browser get the file.
    node.track.mode = 'showing';
    for (let wait = 0; node.readyState < 2 && wait < 100; wait += 1) await new Promise((next) => setTimeout(next, 50));
    return { state: node.readyState, kind: node.track.kind, cues: [...(node.track.cues || [])]
      .map((cue) => [Math.round(cue.startTime * 1000), Math.round(cue.endTime * 1000)]) };
  });
  await page.getByRole('link', { name: 'Read the transcript' }).focus();
  await page.keyboard.press('Enter');
  await page.waitForURL('**/transcript/');
  result.transcript = { path: new URL(page.url()).pathname, heading: await page.locator('h1').innerText() };
  result.overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
} finally {
  await browser.close();
}
process.stdout.write(JSON.stringify(result));
