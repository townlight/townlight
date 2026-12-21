// Shared timeout for installed-UI waits that wait for a local server round
// trip (save, approve, publish, link receipt). Playwright's default is 30 s,
// which a slow or busy hosted Windows runner can exceed; observer.js already
// waits up to 120 s for a settled UI operation.
export const SERVER_ROUND_TRIP_TIMEOUT_MS = 120_000;
