// SPDX-License-Identifier: Apache-2.0
// The bundled runtime's health endpoint (desktop/runtime/windows-local-runtime.json).
const RUNTIME_HEALTH_URL = 'http://127.0.0.1:15480/health';

// Returns the runtime /health payload once it carries a spine record. The
// endpoint answers 503 while degraded but still sends the record, so the
// status code is not judged here: installed-ule-spine.ps1 judges the record.
export async function readRuntimeSpineHealth(url = RUNTIME_HEALTH_URL, timeoutMs = 120_000) {
  const deadline = Date.now() + timeoutMs;
  let lastError = 'no response';
  for (;;) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(5_000) });
      const payload = JSON.parse(await response.text());
      if (payload && payload.spine != null) return payload;
      lastError = 'health payload has no spine field';
    } catch (error) {
      lastError = error.message;
    }
    if (Date.now() >= deadline) {
      throw new Error(`Runtime /health at ${url} did not return a spine record within ${timeoutMs / 1000} seconds: ${lastError}`);
    }
    await new Promise(resolve => setTimeout(resolve, 2000));
  }
}
