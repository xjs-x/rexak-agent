import { test } from 'node:test';
import assert from 'node:assert/strict';
import { compactMessages, createPiWorker } from '../src/pi-runtime.js';

function conversation(turns: number) {
  const messages: any[] = [{ role: 'user', content: 'TASK-BRIEF: reach the flag', timestamp: 1 }];
  for (let index = 0; index < turns; index += 1) {
    messages.push({
      role: 'assistant', api: 'mock', provider: 'mock', model: 'mock', stopReason: 'toolUse',
      usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
      timestamp: 2 + index * 2,
      content: [{ type: 'toolCall', id: `call-${index}`, name: 'bash', arguments: { command: 'x'.repeat(200) } }],
    });
    messages.push({
      role: 'toolResult', toolCallId: `call-${index}`, toolName: 'bash', isError: false,
      timestamp: 3 + index * 2, content: [{ type: 'text', text: 'y'.repeat(1500) }],
    });
  }
  messages.push({
    role: 'assistant', api: 'mock', provider: 'mock', model: 'mock', stopReason: 'stop',
    usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } },
    timestamp: 9999, content: [{ type: 'text', text: 'done' }],
  });
  return messages;
}

test('compaction keeps the briefing, the newest turns and every tool pairing', () => {
  const messages = conversation(30);
  const compacted = compactMessages(messages as any, 6000);
  assert.ok(compacted.length < messages.length);
  assert.equal((compacted[0] as any).content, 'TASK-BRIEF: reach the flag');
  assert.equal((compacted[1] as any).role, 'user');
  assert.match(String((compacted[1] as any).content), /从本次请求视图移除/);
  assert.equal((compacted.at(-1) as any).stopReason, 'stop');
  const calls = new Set<string>();
  for (const message of compacted as any[]) {
    if (message.role === 'assistant') {
      for (const part of message.content) if (part.type === 'toolCall') calls.add(part.id);
    }
  }
  for (const message of compacted as any[]) {
    if (message.role === 'toolResult') {
      assert.ok(calls.has(message.toolCallId), 'tool result must keep its assistant call');
      calls.delete(message.toolCallId);
    }
  }
  assert.equal(calls.size, 0, 'no assistant tool call may be left without a result');
});

test('a long resumed worker compacts instead of failing the whole task', async () => {
  const history = conversation(60);
  const worker = createPiWorker('continue the long task', { history: history as any });
  const summary = await worker.run();
  assert.ok(worker.events.includes('context_compacted'), worker.events.join(','));
  assert.equal(typeof summary, 'string');
});

test('ordinary long session without resume history still compacts and keeps the current binding', async () => {
  const worker = createPiWorker('ordinary long session objective');
  // 不通过 history 选项：直接把长会话放进 Agent 状态，覆盖"普通长会话"路径。
  worker.agent.state.messages.push(...(conversation(60).slice(1) as any));
  const summary = await worker.run();
  assert.ok(worker.events.includes('context_compacted'), worker.events.join(','));
  assert.equal(typeof summary, 'string');
});

test('compaction always keeps the active inline Work Item anchor across repeated shrinks', () => {
  const anchor: any = {
    role: 'user',
    content: '[执行归属提示]\n当前执行归属：内联 Work Item wi-2。\n当前目标：核对 T1 留下的证据。\n可检索原始证据 ID：artifact-a、artifact-b。',
    timestamp: 0,
  };
  let messages = conversation(30);
  let compacted = compactMessages(messages as any, 6000, anchor);
  assert.equal((compacted[1] as any).content, anchor.content);
  // 连续收缩：后一次收缩仍必须重新注入当前 Work Item 目标。
  messages = [
    ...compacted,
    ...conversation(20).slice(1),
  ] as any;
  compacted = compactMessages(messages as any, 6000, anchor);
  assert.equal((compacted[1] as any).content, anchor.content);
  assert.match(String((compacted[1] as any).content), /内联 Work Item wi-2/);
  assert.match(String((compacted[1] as any).content), /artifact-a/);
});

