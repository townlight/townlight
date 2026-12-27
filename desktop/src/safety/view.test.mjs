import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { auditLookupId } from "./audit-id.ts";

// Staff precedence: an entered item ID wins, including an unknown one; a blank
// or whitespace-only entry falls back to the currently selected item.
assert.equal(auditLookupId("11111111-1111-1111-1111-111111111111", "current-id"), "11111111-1111-1111-1111-111111111111");
assert.equal(auditLookupId("  entered-id  ", "current-id"), "entered-id");
assert.equal(auditLookupId("unknown-id", "current-id"), "unknown-id");
assert.equal(auditLookupId("", "current-id"), "current-id");
assert.equal(auditLookupId("   ", "current-id"), "current-id");
assert.equal(auditLookupId(undefined, "current-id"), "current-id");
assert.equal(auditLookupId(null, "current-id"), "current-id");

// Auditor (no current item): an entered ID is used; blank stays blank so the
// status line shows "Choose an item or enter an item ID".
assert.equal(auditLookupId("11111111-1111-1111-1111-111111111111", null), "11111111-1111-1111-1111-111111111111");
assert.equal(auditLookupId("  entered-id  ", null), "entered-id");
assert.equal(auditLookupId("unknown-id", null), "unknown-id");
assert.equal(auditLookupId("", null), "");
assert.equal(auditLookupId("   ", null), "");
assert.equal(auditLookupId(undefined, null), "");
assert.equal(auditLookupId(null, undefined), "");

// No current item when staff press Refresh on an empty list still behaves the same.
assert.equal(auditLookupId("", undefined), "");
assert.equal(auditLookupId("  entered-id  ", undefined), "entered-id");

// The view module must load in plain Node (desktop xss-and-state imports it
// through main.js), so it must not use a CSS import or an extensionless TS import.
const view = readFileSync(new URL("./view.ts", import.meta.url), "utf8");
assert.doesNotMatch(view, /import\s+["'][^"']+\.css["']/);
assert.match(view, /from\s+["']\.\/audit-id\.ts["']/);
assert.match(view, /from\s+["']\.\/safety-styles\.ts["']/);

// Wiring checks: view.ts must not short-circuit when there is no current item,
// must pass the entered value before the current item, and must install its
// scoped styles.
assert.match(view, /auditLookupId\(entered\?\.value,\s*current\?\.id\)/);
assert.doesNotMatch(view, /const auditCurrent = async \(\) => \{\s*if \(!current\) return;/);
assert.match(view, /document\.createElement\(['"]style['"]\)/);
assert.match(view, /style\.textContent = SAFETY_STYLES/);

const styles = readFileSync(new URL("./safety-styles.ts", import.meta.url), "utf8");
assert.match(styles, /section\[data-townlight-safety\]/);
assert.match(styles, /white-space:\s*pre-wrap/);
assert.match(styles, /overflow-wrap:\s*anywhere/);
assert.match(styles, /overflow:\s*auto/);
assert.match(styles, /max-width:\s*100%/);

const viewModule = await import("./view.ts");
assert.equal(typeof viewModule.createSafetyView, "function");

console.log("safety audit-id and stylesheet checks passed");
