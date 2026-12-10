import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { createUleFixtureConfig } from './ule-fixture-config.mjs';
import { signInUleActor } from './ule-actors.mjs';
import { verifyUleRecovery } from './ule-recovery.mjs';
import { downloadRecordsAttachment } from './community-workflows.mjs';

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

export async function recoverUleHosted({ getPage, native, save, output }) {
  const config = createUleFixtureConfig();

  const station = (action) =>
    native('station_action', { action, selectedDirectory: null, meetingId: null });

  // Start returns once each service is spawned, not once it answers
  // (desktop/src-tauri/src/supervisor.rs start_services). The supervisor
  // health action is the same readiness signal first-run bootstrap waits on
  // (bootstrap_required_runtime -> wait_for_services_health + health retries).
  const waitForServicesReady = async (stage) => {
    const deadline = Date.now() + 180_000;
    let health;
    for (;;) {
      health = await native('supervisor_action', { action: 'health', serviceId: null });
      if (health?.accepted === true) break;
      if (Date.now() >= deadline) {
        assert.fail(
          `${stage}: local runtime services did not pass the supervisor health check within 180 seconds: ` +
          JSON.stringify(health)
        );
      }
      await new Promise(resolve => setTimeout(resolve, 1000));
    }
    if (save) await save(`ule-${stage}-health`, health);
    return health;
  };

  const page = await getPage();
  await signInUleActor(page, config.actors.administrator);

  const start = await native('supervisor_action', { action: 'start', serviceId: null });
  assert.equal(start.accepted, true);
  await waitForServicesReady('after-desktop-and-services-restart');

  const expected = JSON.parse(
    await readFile(join(output, 'ule-recovery.json'), 'utf8')
  );

  await verifyUleRecovery({
    native,
    expected,
    downloadRecordsAttachment,
    save,
    stage: 'after-desktop-and-services-restart'
  });

  const stationStatus = await station('status');
  if (save) await save('ule-station-status-before-recovery', stationStatus);
  if (!stationStatus.ready) {
    await station('setup');
    const statusAfterSetup = await station('status');
    assert.equal(statusAfterSetup.ready, true);
  }

  const backup = await native('supervisor_action', { action: 'backup', serviceId: null });
  assert.equal(backup.accepted, true);

  const restore = await native('supervisor_action', { action: 'restore', serviceId: null });
  assert.equal(restore.action, 'restore');
  if (!restore.accepted) {
    assert.equal(restore.status, 'Restore needs service start');
  }

  const restarted = await native('supervisor_action', { action: 'start', serviceId: null });
  assert.equal(restarted.accepted, true);
  await waitForServicesReady('after-backup-restore');

  const pageAfterRestore = await getPage();
  await signInUleActor(pageAfterRestore, config.actors.administrator);

  await verifyUleRecovery({
    native,
    expected,
    downloadRecordsAttachment,
    save,
    stage: 'after-backup-restore'
  });

  await save('backup-restore', {
    passed: true,
    restore,
    services_restarted: true,
    records_read_back: true
  });

  // Strict exit runs check the runtime's /health spine record. Read it here,
  // while the restored services are verified ready: the supervisor stop below
  // ends the runtime, so the harness cannot read /health after this test.
  if (process.env.TOWNLIGHT_SPINE_STRICT === '1' && save) {
    await save('spine-health', await readRuntimeSpineHealth());
  }

  const stationStatusBeforeStop = await station('status');
  if (stationStatusBeforeStop.ready) {
    const stopped = await station('stop');
    assert.equal(stopped.stopped, true);
  }

  const stop = await native('supervisor_action', { action: 'stop', serviceId: null });
  assert.equal(stop.accepted, true);

  await save('ule-recovery-complete', {
    passed: true,
    at: new Date().toISOString()
  });
}
