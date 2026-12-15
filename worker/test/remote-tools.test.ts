import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { remoteTools } from '../src/remote-tools.js';
import { createPiWorker } from '../src/pi-runtime.js';
import { createReadToolDefinition, createWriteToolDefinition, createEditToolDefinition, createFindToolDefinition } from '../vendor/pi-tools/index.js';
const channel = { requestId: 'request', taskId: 'task', workerId: 'worker', contextId: 'context', token: 'fixture-only-token', controlUrl: 'http://127.0.0.1:8770', ensureActive: async () => {} };

test('official factories use only injected POSIX Operations and retain exact-edit conflict detection', async () => {
  let content = 'Alpha\n';
  const paths: string[] = [];
  const operations = {
    access: async (p: string) => { paths.push(p); },
    readFile: async (p: string) => { paths.push(p); return Buffer.from(content); },
    writeFile: async (p: string, data: string) => { paths.push(p); content = data; },
    mkdir: async (p: string) => { paths.push(p); },
    exists: async () => true,
    glob: async () => ['note.txt'],
    detectImageMimeType: async () => null,
  };
  const root = '/kali/session/.rexak/workers/one';
  await createWriteToolDefinition(root, { operations }).execute('write', { path: 'note.txt', content: 'Alpha\n' });
  const read = await createReadToolDefinition(root, { operations }).execute('read', { path: 'note.txt' });
  assert.match(JSON.stringify(read), /Alpha/);
  const edit = createEditToolDefinition(root, { operations });
  await edit.execute('edit', { path: 'note.txt', edits: [{ oldText: 'Alpha', newText: 'Beta' }] });
  assert.equal(content, 'Beta\n');
  await assert.rejects(edit.execute('conflict', { path: 'note.txt', edits: [{ oldText: 'Missing', newText: 'Gamma' }] }));
  assert.ok(paths.every(p => p.startsWith('/kali/')));
  const found = await createFindToolDefinition(root, { operations }).execute('find', { pattern: '*.txt' });
  assert.match(JSON.stringify(found), /note.txt/);
});

test('six remote tools expose official schemas without synonyms', () => {
  assert.deepEqual(remoteTools(channel, () => {}).tools.map(t => t.name).sort(), ['bash', 'edit', 'find', 'grep', 'read', 'write']);
});

test('remote find preserves backend truncation even below the official result count limit', async () => {
  const previous = globalThis.fetch;
  globalThis.fetch = async (_url, init) => {
    const request = JSON.parse(String(init?.body));
    const value = request.phase === 'begin' ? { workspace: '/kali/worker' }
      : request.phase === 'step' ? { ok: true, data: request.arguments.action === 'exists' ? { exists: true }
        : { lines: ['note.txt'], truncated: true } } : { saved: true };
    return Response.json(value);
  };
  try {
    const tool = remoteTools(channel, () => {}).tools.find(t => t.name === 'find')!;
    const result = await tool.execute('find-short', { pattern: '*.txt' });
    assert.equal((result.details as any).executor_output_truncated, true);
  } finally { globalThis.fetch = previous; }
});

for (const mode of ['lost-response', 'malformed-response', 'server-failed']) {
  test(`${mode} latches unknown and prevents a second effect`, async () => {
    const previous = globalThis.fetch;
    let sends = 0, aborted = false;
    globalThis.fetch = async () => {
      sends++;
      if (mode === 'lost-response') throw new Error('lost');
      if (mode === 'malformed-response') return new Response('{');
      return new Response('failed', { status: 503 });
    };
    try {
      const remote = remoteTools(channel, () => { aborted = true; });
      const bash = remote.tools.find(t => t.name === 'bash')!;
      await assert.rejects(bash.execute('one', { command: 'printf safe' }));
      await assert.rejects(bash.execute('two', { command: 'printf safe' }));
      assert.equal(sends, 1); assert.ok(aborted && remote.uncertain);
    } finally { globalThis.fetch = previous; }
  });
}

test('running ToolCall ID deduplicates identical arguments but rejects tool/argument conflicts', async () => {
  const previous = globalThis.fetch;
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let steps = 0;
  globalThis.fetch = async (_url, init) => {
    const request = JSON.parse(String(init?.body));
    if (request.phase === 'begin') { await gate; return Response.json({ workspace: '/kali/one' }); }
    if (request.phase === 'step') { steps++; return Response.json({ data: { output: 'done', exit_code: 0, truncated: false }, output_refs: [] }); }
    return Response.json({ saved: true });
  };
  try {
    const tools = remoteTools(channel, () => {}).tools;
    const bash = tools.find(t => t.name === 'bash')!;
    const pending = bash.execute('same', { command: 'printf one' });
    const replay = bash.execute('same', { command: 'printf one' });
    await assert.rejects(bash.execute('same', { command: 'printf different' }), /conflicts/);
    await assert.rejects(tools.find(t => t.name === 'read')!.execute('same', { path: 'file' }), /conflicts/);
    release();
    assert.deepEqual(await pending, await replay);
    assert.equal(steps, 1);
  } finally { release(); globalThis.fetch = previous; }
});

test('provider failure requests failure cleanup without user-cancel provenance', async () => {
  const previous = globalThis.fetch;
  let cleanup: any;
  globalThis.fetch = async (_url, init) => { cleanup = JSON.parse(String(init?.body)); return Response.json({ settled: true }); };
  try {
    const worker = createPiWorker('synthetic provider failure', { fail: true, evidence: channel,
      task: { handoff_version: 1, context_id: 'context', context_sources: [], context_refs: [], objective: 'failure', background: '', completion_requirements: [], execution_access: 'pi_tools_v1' } });
    await assert.rejects(worker.run());
    assert.equal(cleanup.phase, 'settle'); assert.equal(cleanup.arguments.cancel, true);
    assert.equal(cleanup.arguments.reason, 'failure');
    assert.equal(worker.executionUncertain, false);
  } finally { globalThis.fetch = previous; }
});

/**
 * 真实 HTTP 包装器测试：remoteTools 自己读取当前执行绑定并回传 output_refs。
 * 这里不经过 Python 测试进程伪造 work_item_id，覆盖真实收集与归属路径。
 */
test('host T1 and inline T2 output refs stay separated through the real wrapper', async () => {
  const calls: any[] = [];
  let sequence = 0;
  const sha = (text: string) => createHash('sha256').update(text).digest('hex');
  const readBody = (request: IncomingMessage): Promise<any> => new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    request.on('data', chunk => chunks.push(Buffer.from(chunk)));
    request.on('end', () => {
      try { resolve(JSON.parse(Buffer.concat(chunks).toString('utf8'))); }
      catch (error) { reject(error); }
    });
    request.on('error', reject);
  });
  const server = createServer(async (request: IncomingMessage, response: ServerResponse) => {
    const value = await readBody(request);
    calls.push(value);
    response.setHeader('content-type', 'application/json');
    if (value.phase === 'begin') {
      response.end(JSON.stringify({ workspace: '/tmp/fixture-workspace', operation_id: `op-${sequence}` }));
      return;
    }
    if (value.phase === 'finish') { response.end(JSON.stringify({ saved: true })); return; }
    if (value.phase === 'settle') { response.end(JSON.stringify({ settled: true })); return; }
    sequence += 1;
    const owner = value.work_item_id ?? 'host';
    const output = `${owner}-output-${sequence}`;
    const ref = { operation_id: `op-${sequence}`, resource_id: `res-${sequence}`,
      artifact_id: `artifact-${sequence}`, stream: 'stdout', sha256: sha(output),
      stored_offset: 0, next_offset: output.length, observed_size: output.length,
      source_bytes: output.length, missing_ranges: [], missing_ranges_truncated: false,
      truncated: false, decode_status: 'utf8' };
    response.end(JSON.stringify({ operation_id: ref.operation_id, artifact_id: ref.artifact_id,
      output_refs: [ref], data: { output: `${output}\n`, exit_code: 0, truncated: false } }));
  });
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('no fixture address');
  let active: string | undefined;
  const remote = remoteTools({ ...channel, controlUrl: `http://127.0.0.1:${address.port}` },
    () => {}, () => active);
  const bash = remote.tools.find(tool => tool.name === 'bash')!;
  const run = async (owner: string | undefined, id: string, command: string) => {
    active = owner;
    return bash.execute(id, { command });
  };
  try {
    const t1Before = await run(undefined, 't1-before', 'printf t1-before');
    const t2 = await run('work-item-t2', 't2-call', 'printf t2-only');
    const t1After = await run(undefined, 't1-after', 'printf t1-after');
    const refsOf = (result: any) => result.details.output_refs.map((ref: any) => ref.artifact_id);
    assert.deepEqual(refsOf(t1Before), ['artifact-1']);
    assert.deepEqual(refsOf(t2), ['artifact-2']);
    assert.deepEqual(refsOf(t1After), ['artifact-3']);
    // 最终结果读取宿主引用集合：T2 的输出不得渗入 T1 的 output_refs。
    assert.deepEqual([...remote.outputRefs.keys()], ['artifact-1', 'artifact-3']);
    assert.equal(remote.outputRefs.has('artifact-2'), false);
    const toolCalls = calls.filter(call => call.phase === 'begin');
    assert.equal(toolCalls[0].work_item_id, undefined);
    assert.equal(toolCalls[1].work_item_id, 'work-item-t2');
    assert.equal(toolCalls[2].work_item_id, undefined);
    active = 'work-item-t2';
    assert.equal(await remote.settle(true, 'failure'), true);
    const settleCall = calls.find(call => call.phase === 'settle');
    assert.equal(settleCall.work_item_id, undefined);
  } finally {
    await new Promise<void>((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
  }
});

