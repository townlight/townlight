// SPDX-License-Identifier: Apache-2.0
// Copyright (c) The CivicSuite Authors
// An agent works with the installed app: off, on, look, draft, and all that it must not do.
import assert from 'node:assert/strict';

export async function installedAgent({native, origin = 'http://127.0.0.1:15480'}) {
  const settings = request => native('agent_access_request', {request});
  const post = (key, method, params = {}) => fetch(`${origin}/api/v1/agent/mcp`, {
    method: 'POST', signal: AbortSignal.timeout(60_000),
    headers: {'Content-Type': 'application/json', ...(key && {Authorization: `Bearer ${key}`})},
    body: JSON.stringify({jsonrpc: '2.0', id: 1, method, params}),
  });
  const tool = async (key, name, args = {}) => {
    const response = await post(key, 'tools/call', {name, arguments: args});
    assert.equal(response.status, 200, `${name}: HTTP ${response.status}`);
    const {result} = await response.json();
    assert(result, `${name}: no result`);
    return {refused: result.isError, text: result.content[0].text};
  };
  const done = async (key, name, args) => {
    const {refused, text} = await tool(key, name, args);
    assert.equal(refused, false, `${name}: ${text}`);
    return JSON.parse(text);
  };

  const before = await settings({operation: 'settings'});
  assert.equal(before.policy.delegated_agents_enabled, false, 'Agent access must be off in a new city');
  assert.equal((await post(null, 'tools/list')).status, 403, 'Off means no answer for agents');

  await settings({operation: 'save-policy', payload: {delegated_agents_enabled: true}});
  let keyId;
  try {
    assert.equal((await post(null, 'tools/list')).status, 401, 'No key, no answer');
    const scopes = before.parts.flatMap(part => part.access.map(access => `${part.id}:${access}`));
    const made = await settings({operation: 'make-key', payload: {name: 'Installed test', scopes, ttl_seconds: 86_400}});
    keyId = made.token.id;
    const key = made.bearer_token;

    const offered = new Set((await (await post(key, 'tools/list')).json()).result.tools.map(item => item.name));
    for (const part of before.parts) {
      assert(part.tools.length > 0, `${part.name} has no agent tool`);
      for (const item of part.tools) assert(offered.has(item.name), `${item.name} is not in the installed app`);
    }

    const meeting = await done(key, 'meetings_create_meeting', {
      title: 'Synthetic agent exercise', scheduled_start: '2027-11-05T18:00:00-07:00',
      location: 'Synthetic room', meeting_type: 'regular',
    });
    assert.equal((await done(key, 'meetings_get', {meeting_id: meeting.id})).title, 'Synthetic agent exercise');
    await done(key, 'records_list_requests');

    const staffPage = await fetch(`${origin}/desktop/v1/meetings/meetings`, {headers: {Authorization: `Bearer ${key}`}});
    assert.equal(staffPage.status, 403, 'An agent key must not open a staff address');
    const narrow = await settings({operation: 'make-key', payload: {name: 'Look only', scopes: ['records:read'], ttl_seconds: 86_400}});
    try {
      assert.equal((await tool(narrow.bearer_token, 'meetings_get', {meeting_id: meeting.id})).refused, true,
        'A key must not open a part that was not chosen');
    } finally {
      await settings({operation: 'stop-key', token_id: narrow.token.id});
    }

    await settings({operation: 'stop-key', token_id: keyId});
    keyId = undefined;
    assert.equal((await post(key, 'tools/list')).status, 401, 'A stopped key must not work');
    return {scenario: 'agent access', parts: before.parts.length, tools: offered.size};
  } finally {
    if (keyId) await settings({operation: 'stop-key', token_id: keyId});
    await settings({operation: 'save-policy', payload: {delegated_agents_enabled: false}});
  }
}
