// SPDX-License-Identifier: Apache-2.0
// Facts that only a real browser can show: focus, rings, reflow and Tab order.
import { pathToFileURL } from 'node:url';
let raw = '';
for await (const part of process.stdin) raw += part;
const input = JSON.parse(raw);
// Playwright's index.mjs names its parts; its index.js has them in the default export.
const playwright = await import(pathToFileURL(input.module).href);
const { chromium } = playwright.chromium ? playwright : playwright.default;
const browser = await chromium.launch({
  headless: true,
  ...(process.env.TOWNLIGHT_BROWSER_CHANNEL ? { channel: process.env.TOWNLIGHT_BROWSER_CHANNEL } : {}),
});
const result = {};
try {
  const open = async (width, path, cookie) => {
    const context = await browser.newContext({ viewport: { width, height: 800 } });
    if (cookie) await context.addCookies([{ name: 'sessionid', value: cookie, url: input.base_url }]);
    const page = await context.newPage();
    await page.goto(input.base_url + path);
    return page;
  };
  const ring = (page, selector) => page.locator(selector).first().evaluate((node) => {
    const style = getComputedStyle(node);
    return [style.outlineColor, style.outlineStyle, style.outlineWidth].join(' ');
  });

  const phone = await open(320, '/meetings/');
  await phone.getByRole('button', { name: 'Menu', exact: true }).click();
  await phone.locator('#main-nav a').first().focus();
  result.menuStaysOpenInside = await phone.locator('#main-nav').isVisible();
  await phone.locator('#main-nav a').last().focus();
  await phone.keyboard.press('Tab');
  result.menuClosesAfterLastLink = !(await phone.locator('#main-nav').isVisible());
  result.menuButtonSaysClosed = await phone.locator('.menu-toggle').getAttribute('aria-expanded') === 'false';
  await phone.getByRole('button', { name: 'Menu', exact: true }).click();
  result.currentPageMark = await phone.locator('#main-nav a[aria-current]')
    .evaluateAll((all) => all.map((node) => getComputedStyle(node).borderLeftWidth).join());

  const wide = await open(1280, '/meetings/');
  await wide.keyboard.press('Tab');
  await wide.locator('.site-footer a').first().focus();
  result.footerRing = await ring(wide, '.site-footer a:focus');
  result.fieldBorder = await wide.locator('.input-wrap').first()
    .evaluate((node) => getComputedStyle(node).borderTopColor);

  result.tabOrder = {};
  for (const width of [320, 1280]) {
    const meeting = await open(width, input.meeting);
    await meeting.locator('video').focus();
    await meeting.keyboard.press('Shift+Tab');
    await meeting.locator('video').focus();
    if (width === 1280) {
      result.videoRing = await ring(meeting, '.video-frame');
      // The next stop is a control inside the video.
      await meeting.keyboard.press('Tab');
      result.videoControlRing = await ring(meeting, '.video-frame');
    }
    result.tabOrder[width] = await meeting.locator('main').evaluate((main) =>
      [...main.querySelectorAll('.detail-layout :is(video,a,summary)')].map((node) => {
        const box = node.getBoundingClientRect();
        return [node.tagName, Math.round(box.left), Math.round(box.top + scrollY)];
      }));
  }

  const parks = await open(1280, input.parks);
  await parks.locator('[name=starts_at]').first().focus();
  await parks.keyboard.press('Tab');
  result.dateRing = await ring(parks, '[name=starts_at]');

  result.overflow = {};
  for (const path of input.narrow) {
    const page = await open(320, path, input.cookie);
    // Name the parts that reach past the right edge; an empty list means that the page fits.
    result.overflow[path] = await page.evaluate(() => {
      const width = document.documentElement.clientWidth;
      if (document.documentElement.scrollWidth <= width) return [];
      return [...document.querySelectorAll('body *')]
        .filter((node) => node.getBoundingClientRect().right > width + 0.5)
        .map((node) => `${node.tagName}.${node.getAttribute('class')} ${node.textContent.trim().slice(0, 30)}`)
        .slice(0, 6);
    });
  }
} finally {
  await browser.close();
}
process.stdout.write(JSON.stringify(result));
