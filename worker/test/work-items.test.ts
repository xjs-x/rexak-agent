import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { remoteTools } from '../src/remote-tools.js';
import { workItemTools, type ActiveWorkBinding } from '../src/work-items.js';

test('atomic create binds its returned identity and legacy create keeps the current binding', async () => {
  const calls: any[] = [];
  let responseValue: any = { ok: true, created: true, work_item: { id: 'inline' }, attempt_id: 'attempt',
    objective: 'local result', background: 'source', evidence_refs: ['evidence'], remaining_operations: 12 };
  const server = createServer(async (request, response) => {
    let body = '';
    for await (const chunk of request) body += chunk;
    calls.push(JSON.parse(body));
    response.end(JSON.stringify(responseValue));
  });
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  try {
    const port = (server.address() as { port: number }).port;
    const active: ActiveWorkBinding = {};
    const tool = workItemTools({ requestId: 'host', taskId: 'task', workerId: 'worker', contextId: 'context',
      token: 'fixture', controlUrl: `http://127.0.0.1:${port}`, ensureActive: async () => {} }, active).tools[0]!;
    await tool.execute('create-inline', { action: 'create', objective: 'local result', start_inline: true });
    assert.deepEqual(active, { id: 'inline', attempt_id: 'attempt', objective: 'local result', background: 'source',
      evidence_refs: ['evidence'], remaining_operations: 12 });
    assert.equal(calls[0].arguments.start_inline, true);
    responseValue = { ok: true, created: true, work_item: { id: 'independent' } };
    await tool.execute('create-independent', { action: 'create', objective: 'separate result' });
    assert.equal(active.id, 'inline');
    assert.equal('start_inline' in calls[1].arguments, false);
    responseValue = { ok: false, message: 'cannot bind' };
    await tool.execute('rejected', { action: 'create', objective: 'conflict', start_inline: true });
    assert.equal(active.id, 'inline');
    responseValue = { ok: true };
    await tool.execute('finish-a', { action: 'finish', work_item_id: 'inline', summary: 'done' });
    assert.equal(active.id, undefined);
    responseValue = { ok: true, work_item: { id: 'b' }, attempt_id: 'attempt-b' };
    await tool.execute('create-b', { action: 'create', objective: 'B', start_inline: true });
    responseValue = { ok: true, already_finished: true };
    await tool.execute('old-finish', { action: 'finish', work_item_id: 'inline', summary: 'done' });
    assert.equal(active.id, 'b');
    assert.equal(active.attempt_id, 'attempt-b');
    responseValue = { cached: { content: [{ type: 'text', text: 'cached' }] } };
    const remote = remoteTools({ requestId: 'host', taskId: 'task', workerId: 'worker', contextId: 'context',
      token: 'fixture', controlUrl: `http://127.0.0.1:${port}`, ensureActive: async () => {} }, () => {}, () => active.id);
    await remote.tools.find(tool => tool.name === 'bash')!.execute('after-replay', { command: 'true' });
    assert.equal(calls.at(-1).work_item_id, 'b');
    responseValue = { ok: true };
    await tool.execute('deactivate', { action: 'deactivate' });
    assert.equal(active.id, undefined);
    responseValue = { ok: true, created: false, work_item: { id: 'inline', state: 'completed' } };
    await tool.execute('replay', { action: 'create', objective: 'local result', start_inline: true });
    assert.equal(active.id, undefined);
  } finally {
    await new Promise<void>(resolve => server.close(() => resolve()));
  }
});
