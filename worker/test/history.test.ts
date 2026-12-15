import { test } from 'node:test';
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import pg from 'pg';
import { createPiWorker } from '../src/pi-runtime.js';
import { snapshot, restore, HISTORY_LIMIT } from '../src/history.js';
import { WorkerStore } from '../src/store.js';
import { Artifact, TaskState } from '@a2a-js/sdk';

test('native Pi history retains tool pairing, drops private reasoning and uses fresh bindings', async () => {
  const first = createPiWorker('original'); await first.run();
  const messages: any[] = structuredClone(first.agent.state.messages);
  messages.find(m => m.role === 'assistant').content.push({ type: 'thinking', thinking: 'PRIVATE', thinkingSignature: 'PRIVATE' });
  const saved = snapshot(messages);
  assert.ok(!JSON.stringify(saved).includes('PRIVATE'));
  assert.ok(!saved.messages.some((m: any) => m.role === 'system'));
  const next = createPiWorker('continue', { history: restore(saved, saved.sha256) });
  await next.run();
  assert.equal(next.observations.length, 0); // Actual earlier tool results inform the native next turn.
  assert.equal(next.usage().calls, 1); // Prior model turns are not charged to the new delegation.
  assert.ok(next.agent.state.messages.length > first.agent.state.messages.length);
  assert.notEqual(next.agent.state.tools[0].execute, first.agent.state.tools[0].execute);
  assert.throws(() => restore(saved, '0'.repeat(64)), /checksum/);
  const damaged = structuredClone(messages).filter(m => m.role !== 'toolResult');
  assert.throws(() => snapshot(damaged), /pending tools/);
  assert.throws(() => snapshot([{ role: 'user', content: 'x'.repeat(HISTORY_LIMIT), timestamp: 1 }] as any), /size limit/);
  const credentials = structuredClone(messages);
  credentials.find(m => m.role === 'toolResult').content = [{ type: 'text', text: 'password=fixture-sensitive Bearer fixture-sensitive' }];
  assert.ok(!JSON.stringify(snapshot(credentials)).includes('fixture-sensitive'));
  const overContext = createPiWorker('continue', { history: [
    { role: 'user', content: 'x'.repeat(40000), timestamp: 1 }, ...saved.messages.slice(1),
  ] as any });
  // 旧的超长上下文应被收缩，而不是把整个任务判为容量失败；当前目标仍在锚点中。
  await overContext.run();
  assert.ok(overContext.events.includes('context_compacted'), overContext.events.join(','));
});

test('resumable history survives terminal failure/cancel when a validated prefix exists', { skip: !process.env.REXAK_TEST_DATABASE_URL }, async () => {
  const pool = new pg.Pool({ connectionString: process.env.REXAK_TEST_DATABASE_URL });
  try {
    const store = new WorkerStore(pool);
    const session = randomUUID(), id = randomUUID();
    const payload = { objective: 'history', context_refs: [], session_id: session, context_id: randomUUID() };
    const r = await store.reserve(id, 'history-test', payload);
    assert.ok(await store.claim(r.record.task_id));
    const worker = createPiWorker('history'); await worker.run();
    await store.complete(r.record.task_id, TaskState.TASK_STATE_COMPLETED, Artifact.fromJSON({ artifactId: randomUUID(), parts: [] }), worker.agent.state.messages);
    const restarted = new WorkerStore(pool); await restarted.recoverInterrupted();
    assert.ok((await restarted.history(id, session)).some(m => m.role === 'toolResult'));
    await assert.rejects(restarted.history(id, randomUUID()), /resumable/);
    // 完成后迟到的 cancelRequest 不改变"已有经校验前缀"这一事实。
    await store.cancelRequest(id);
    assert.ok((await restarted.history(id, session)).length > 0);

    // 原执行失败，但已提交可续用前缀：新 Agent 仍可读取。
    const failedId = randomUUID();
    const failed = await store.reserve(failedId, 'history-failed', { ...payload, session_id: session });
    assert.ok(await store.claim(failed.record.task_id));
    await store.complete(failed.record.task_id, TaskState.TASK_STATE_FAILED, Artifact.fromJSON({ artifactId: randomUUID(), parts: [] }), worker.agent.state.messages);
    assert.ok((await restarted.history(failedId, session)).length > 0);

    // 原执行取消，但已提交可续用前缀：同样可读取。
    const cancelledId = randomUUID();
    const cancelled = await store.reserve(cancelledId, 'history-cancelled', { ...payload, session_id: session });
    assert.ok(await store.claim(cancelled.record.task_id));
    await store.cancelRequest(cancelledId);
    await store.complete(cancelled.record.task_id, TaskState.TASK_STATE_CANCELED, Artifact.fromJSON({ artifactId: randomUUID(), parts: [] }), worker.agent.state.messages);
    assert.ok((await restarted.history(cancelledId, session)).length > 0);

    // 从未产生消息（例如 Pi 尚未启动）的取消任务没有可续用前缀。
    const emptyId = randomUUID();
    const empty = await store.reserve(emptyId, 'history-empty', { ...payload, session_id: session });
    assert.ok(await store.claim(empty.record.task_id));
    await store.cancelRequest(emptyId);
    await store.complete(empty.record.task_id, TaskState.TASK_STATE_CANCELED, Artifact.fromJSON({ artifactId: randomUUID(), parts: [] }));
    await assert.rejects(restarted.history(emptyId, session), /resumable/);
  } finally { await pool.end(); }
});
