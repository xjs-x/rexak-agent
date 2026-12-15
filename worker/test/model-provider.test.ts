import { test } from 'node:test';
import assert from 'node:assert/strict';
import { stream as nativeStream } from '@earendil-works/pi-ai/api/openai-completions';
import { createPiWorker } from '../src/pi-runtime.js';
import { validateModelConfig, type WorkerModelConfig } from '../src/model-provider.js';
import { validTaskPackage } from '../src/task-package.js';
import { visibleEvent } from '../src/history.js';
import { randomUUID } from 'node:crypto';
import pg from 'pg';
import { WorkerStore } from '../src/store.js';

const config: WorkerModelConfig = { kind: 'openai-compatible', provider: 'bailian', model: 'deepseek-v4.1-flash',
  base_url: 'https://fixture.example/compatible-mode/v1', api_key: 'fixture-secret-never-echo', temperature: 1,
  max_tokens: 393216, context_window: 1000000, timeout_ms: 5000 };
function streamBody(turn: number, usage = true) {
  const delta = turn < 2 ? { role: 'assistant', reasoning_content: 'synthetic-reasoning',
    tool_calls: [{ index: 0, id: `call_${turn}`, type: 'function', function: { name: 'mock_observe', arguments: JSON.stringify({ text: `synthetic-${turn}` }) } }] }
    : { role: 'assistant', content: 'Synthetic observations collected; no target verification.' };
  const chunks = [
    { choices: [{ index: 0, delta, finish_reason: null }] },
    { choices: [{ index: 0, delta: {}, finish_reason: turn < 2 ? 'tool_calls' : 'stop' }] },
    ...(usage ? [{ choices: [], usage: { prompt_tokens: 100, completion_tokens: 20, total_tokens: 120, prompt_tokens_details: { cached_tokens: 30 } } }] : []),
  ];
  return chunks.map(c => 'data: ' + JSON.stringify({ id: `completion-${turn}`, object: 'chat.completion.chunk', created: 1, model: config.model, ...c }) + '\n\n').join('') + 'data: [DONE]\n\n';
}
function fakeTransport(body: (turn: number) => Response | Promise<Response>) {
  const payloads: Record<string, any>[] = [];
  const transport: typeof nativeStream = (model, context, options) => nativeStream(model, context, {
    ...options, fetch: async (_url, init) => {
      payloads.push(JSON.parse(String(init?.body)));
      return body(payloads.length - 1);
    },
  });
  return { transport, payloads };
}
test('native OpenAI-compatible provider performs three turns with mock tools and reported usage', async () => {
  const fake = fakeTransport(turn => new Response(streamBody(turn), { headers: { 'content-type': 'text/event-stream' } }));
  const task = { objective: 'open exploration', context_refs: [], background: 'background-marker',
    completion_requirements: ['record two independent synthetic observations'], context_id: 'd536858e-861b-402a-81ee-58ebda1f33d1', handoff_version: 1 as const, context_sources: [] };
  let starts = 0, finishes = 0;
  const worker = createPiWorker(task.objective, { task, modelConfig: config, providerTransport: fake.transport,
    callHooks: { start: async () => { starts++; }, finish: async () => { finishes++; } } });
  await worker.run();
  assert.equal(worker.observations.length, 2);
  assert.equal(starts, 3); assert.equal(finishes, 3); assert.equal(fake.payloads.length, 3);
  assert.ok(JSON.stringify(fake.payloads[0].messages).includes('background-marker'));
  assert.ok(JSON.stringify(fake.payloads[0].messages).includes('completion_requirements'));
  assert.equal(fake.payloads[1].messages.filter((m: any) => m.role === 'tool').length, 1);
  assert.ok(fake.payloads[1].messages.some((m: any) => m.reasoning_content === 'synthetic-reasoning'));
  assert.equal(fake.payloads[0].temperature, 1); assert.equal(fake.payloads[0].max_tokens, 393216);
  assert.deepEqual(fake.payloads[0].stream_options, { include_usage: true });
  assert.equal(fake.payloads[0].messages[0].role, 'system');
  assert.ok(!JSON.stringify(fake.payloads).includes(config.api_key));
  assert.equal(worker.usage().input_tokens, 300); assert.equal(worker.usage().cache_read_tokens, 90);
  assert.equal(worker.usage().input_token_basis, 'total_including_cache');
  assert.equal(worker.usage().output_tokens, 60); assert.equal(worker.usage().usage_status, 'reported');
});
test('visible model deltas arrive before the completed message and keep one logical transcript', async () => {
  const chunk = (content: string, finish: string | null = null) =>
    'data: ' + JSON.stringify({ id: 'stream-1', object: 'chat.completion.chunk', created: 1, model: config.model,
      choices: [{ index: 0, delta: { role: 'assistant', content }, finish_reason: finish }] }) + '\n\n';
  const fake = fakeTransport(() => new Response(new ReadableStream<Uint8Array>({ start(controller) {
    const encoder = new TextEncoder();
    controller.enqueue(encoder.encode(chunk('visible first ')));
    setTimeout(() => { controller.enqueue(encoder.encode(chunk('visible second') + chunk('', 'stop') + 'data: [DONE]\n\n')); controller.close(); }, 20);
  } }), { headers: { 'content-type': 'text/event-stream' } }));
  const updates: string[] = [];
  const worker = createPiWorker('fixture', { modelConfig: config, providerTransport: fake.transport,
    onVisibleEvent: async event => {
      if (event.type === 'message_update' || event.type === 'message_end') {
        const projection = visibleEvent(event.message);
        if (projection?.role === 'assistant') updates.push(JSON.stringify(projection.message));
      }
    } });
  await worker.run();
  assert.ok(updates.some(value => value.includes('visible first') && !value.includes('visible second')));
  assert.ok(updates.at(-1)?.includes('visible first visible second'));
});
test('missing provider usage stays unknown, never free', async () => {
  const fake = fakeTransport(() => new Response(streamBody(2, false), { headers: { 'content-type': 'text/event-stream' } }));
  const worker = createPiWorker('fixture', { modelConfig: config, providerTransport: fake.transport });
  await worker.run();
  assert.equal(worker.usage().usage_status, 'unknown'); assert.equal(worker.usage().input_tokens, null);
});
test('reported total input does not turn missing cache fields into zero', async () => {
  const body = streamBody(2).replace(',"prompt_tokens_details":{"cached_tokens":30}', '');
  const fake = fakeTransport(() => new Response(body, { headers: { 'content-type': 'text/event-stream' } }));
  const worker = createPiWorker('fixture', { modelConfig: config, providerTransport: fake.transport });
  await worker.run();
  assert.equal(worker.usage().input_tokens, 100);
  assert.equal(worker.usage().cache_read_tokens, null);
  assert.equal(worker.usage().cache_write_tokens, null);
});
test('provider-specific cache read fields share the total-input basis', async () => {
  const body = streamBody(2).replace('"prompt_tokens_details":{"cached_tokens":30}',
    '"input_token_details":{"cache_read":30}');
  const fake = fakeTransport(() => new Response(body, { headers: { 'content-type': 'text/event-stream' } }));
  const worker = createPiWorker('fixture', { modelConfig: config, providerTransport: fake.transport });
  await worker.run();
  assert.equal(worker.usage().input_tokens, 100);
  assert.equal(worker.usage().cache_read_tokens, 30);
});
for (const status of [401, 429]) test(`provider ${status} is sanitized and has no hidden retries`, async () => {
  const reason = status === 401 ? 'provider_authentication_error' : 'provider_rate_limited';
  const fake = fakeTransport(() => new Response(JSON.stringify({ error: { message: status + ' provider rejected request ' + config.api_key } }), { status, headers: { 'content-type': 'application/json' } }));
  const worker = createPiWorker('fixture', { modelConfig: config, providerTransport: fake.transport });
  await assert.rejects(worker.run(), new RegExp(reason));
  assert.equal(fake.payloads.length, 1); assert.equal(worker.metrics[0].usage_status, 'unknown');
  assert.ok(!JSON.stringify(worker.metrics).includes(config.api_key));
  assert.ok(!worker.agent.state.errorMessage?.includes(config.api_key));
});
for (const mode of ['timeout', 'cancel'] as const) test(`${mode} aborts the native in-flight provider`, async () => {
  let calls = 0;
  const worker = createPiWorker('fixture', { modelConfig: { ...config, timeout_ms: mode === 'timeout' ? 30 : 5000 },
    providerTransport: (model, context, options) => nativeStream(model, context, { ...options,
      fetch: async (_url, init) => { calls++; return new Promise<Response>((_resolve, reject) => {
        const abort = () => reject(new DOMException('Aborted', 'AbortError'));
        if (init?.signal?.aborted) abort(); else init?.signal?.addEventListener('abort', abort, { once: true });
      }); },
    }) });
  const pending = worker.run();
  if (mode === 'cancel') setTimeout(() => worker.agent.abort(), 30);
  await assert.rejects(pending);
  assert.equal(calls, 1); assert.equal(worker.observations.length, 0);
  assert.equal(worker.metrics[0].failure_reason, mode === 'timeout' ? 'provider_timeout' : 'provider_cancelled');
  assert.equal(worker.metrics[0].input_tokens, null);
});
test('measurement intent failure prevents provider transport', async () => {
  const fake = fakeTransport(() => { throw new Error('must not call'); });
  const worker = createPiWorker('fixture', { modelConfig: config, providerTransport: fake.transport,
    callHooks: { start: async () => { throw new Error('database unavailable'); } } });
  await assert.rejects(worker.run()); assert.equal(fake.payloads.length, 0);
});
test('measurement settlement failure stops Pi and preserves reported usage', async () => {
  const fake = fakeTransport(() => new Response(streamBody(2), { headers: { 'content-type': 'text/event-stream' } }));
  const worker = createPiWorker('fixture', { modelConfig: config, providerTransport: fake.transport,
    callHooks: { finish: async () => { throw new Error('database unavailable'); } } });
  await assert.rejects(worker.run(), /telemetry_persistence_failed/);
  assert.equal(fake.payloads.length, 1);
  assert.equal(worker.metrics[0].usage_status, 'reported');
  assert.equal(worker.metrics[0].output_tokens, 20);
});
test('invalid model config and forged handoff fields are rejected', () => {
  assert.throws(() => validateModelConfig({ ...config, api_key: '' }));
  assert.throws(() => validateModelConfig({ ...config, base_url: 'http://example.test' }));
  assert.throws(() => validateModelConfig({ ...config, provider: 'not/a/provider' }));
  assert.equal(validateModelConfig({
    ...config, provider: 'office-gateway', adapter: 'generic', base_url: 'http://127.0.0.1:8123/v1',
  }).provider, 'office-gateway');
  assert.ok(validTaskPackage({ objective: 'open exploration', context_refs: [] }));
  assert.ok(!validTaskPackage({ objective: 'x', context_refs: [], api_key: 'forged' }));
  assert.ok(!validTaskPackage({ objective: 'x', context_refs: [], handoff_version: 1, context_id: 'forged', context_sources: [] }));
});
test('truncated model output records incomplete work instead of completion', async () => {
  const fake = fakeTransport(() => new Response(streamBody(2).replace('"finish_reason":"stop"', '"finish_reason":"length"'), { headers: { 'content-type': 'text/event-stream' } }));
  const worker = createPiWorker('fixture', { modelConfig: config, providerTransport: fake.transport });
  await assert.rejects(worker.run(), /incomplete/);
  assert.equal(worker.metrics[0].status, 'failed');
  assert.equal(worker.metrics[0].failure_reason, 'provider_output_incomplete');
});

for (const contextLimit of [false, true]) test(`diagnostic preserves HTTP metadata without credentials (context=${contextLimit})`, async t => {
  t.mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify({
    error: { type: 'upstream_error', code: contextLimit ? 'context_length_exceeded' : 'gateway_read_failed',
      message: 'echoed sensitive request ' + config.api_key, retry_after: 120,
      authorization: config.api_key, messages: [{ content: 'PRIVATE_REQUEST_BODY' }] },
  }), { status: contextLimit ? 400 : 524,
    headers: { 'content-type': 'application/json', 'x-request-id': 'req-fixture-38', 'retry-after': '120', 'authorization': config.api_key } }));
  const saved: any[] = [];
  const worker = createPiWorker('diagnostic fixture', { modelConfig: config,
    callHooks: { finish: async metric => { saved.push(structuredClone(metric)); } } });
  await assert.rejects(worker.run(), /provider_request_failed/);
  assert.equal(saved.length, 1);
  assert.equal(saved[0].failure_reason, 'provider_request_failed');
  assert.deepEqual(saved[0].diagnostic, { category: contextLimit ? 'context_limit' : 'provider',
    http_status: contextLimit ? 400 : 524, request_id: 'req-fixture-38', retry_after: 120,
    exception_type: 'upstream_error', error_code: contextLimit ? 'context_length_exceeded' : 'gateway_read_failed' });
  assert.ok(!JSON.stringify(saved).includes(config.api_key));
  assert.ok(!JSON.stringify(saved).includes('PRIVATE_REQUEST_BODY'));
  assert.equal(worker.agent.state.errorMessage, 'provider_request_failed');
});

test('diagnostic distinguishes a fetch exception from an unknown provider failure', async t => {
  t.mock.method(globalThis, 'fetch', async () => { throw new TypeError('network secret ' + config.api_key); });
  const worker = createPiWorker('fixture', { modelConfig: config });
  await assert.rejects(worker.run());
  assert.equal(worker.metrics[0].diagnostic?.category, 'network');
  assert.equal(worker.metrics[0].diagnostic?.exception_type, 'TypeError');
  assert.equal(worker.metrics[0].diagnostic?.http_status, undefined);
  assert.ok(!JSON.stringify(worker.metrics).includes(config.api_key));
});

test('diagnostic survives the existing Worker model_calls JSON record', { skip: !process.env.REXAK_TEST_DATABASE_URL }, async t => {
  t.mock.method(globalThis, 'fetch', async () => new Response(JSON.stringify({ error: { code: 'upstream_failure', type: 'gateway_error' } }),
    { status: 502, headers: { 'content-type': 'application/json', 'x-request-id': 'fixture-persisted' } }));
  const pool = new pg.Pool({ connectionString: process.env.REXAK_TEST_DATABASE_URL });
  try {
    const store = new WorkerStore(pool);
    const reserved = await store.reserve(randomUUID(), 'diagnostic-test', { objective: 'fixture', context_refs: [], context_id: randomUUID() });
    const record = reserved.record;
    assert.ok(await store.claim(record.task_id));
    const worker = createPiWorker('fixture', { modelConfig: config,
      callHooks: { start: (seq, at) => store.beginModelCall(record, String(record.payload.context_id), seq, at, config),
        finish: metric => store.finishModelCall(record.request_id, metric) } });
    await assert.rejects(worker.run(), /provider_request_failed/);
    const restarted = new WorkerStore(pool);
    const row = (await restarted.pool.query('SELECT metric FROM ultra_worker.model_calls WHERE request_id=$1', [record.request_id])).rows[0];
    assert.equal(row.metric.diagnostic.http_status, 502);
    assert.equal(row.metric.diagnostic.request_id, 'fixture-persisted');
    assert.equal(row.metric.failure_reason, 'provider_request_failed');
  } finally { await pool.end(); }
});
