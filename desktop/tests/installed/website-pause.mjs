// SPDX-License-Identifier: Apache-2.0
// Copyright (c) The CivicSuite Authors
// After a restore the city website connection is off until a person turns it on.
import assert from 'node:assert/strict';

export async function connectWebsiteAfterRestore({native, save}) {
  const ask = async operation => {
    const response = await native('records_domain_request', {request: {operation}});
    return response?.result ?? response;
  };
  const before = await ask('get-records-website-connection');
  assert.equal(before.paused, true, 'The website connection must be off after a restore');
  assert.equal(before.connected, false);
  const after = await ask('resume-records-website');
  assert.equal(after.paused, false, 'The website connection must be on after a person turns it on');
  await save('website-connected-after-restore', {passed: true, before, after});
  return after;
}
