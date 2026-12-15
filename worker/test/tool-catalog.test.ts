import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Agent } from '@earendil-works/pi-agent-core';
import { createAssistantMessageEventStream, getCurrentTools } from '@earendil-works/pi-ai';
import { compactMessages } from '../src/pi-runtime.js';
import { workerToolCatalog } from '../src/tool-catalog.js';

test('native Pi loads an authorized tool at the next request without a second loop', async () => {
  let executed = 0;
  const cold = { name: 'send_worker_message', label: 'peer', description: 'test peer capability', parameters: { type: 'object', properties: {} },
    async execute() { executed++; return { content: [{ type: 'text' as const, text: 'delivered' }] }; } };
  const catalog = workerToolCatalog([cold], true);
  const visible: string[][] = [];
  let round = 0;
  const model: any = { id: 'test', provider: 'test', api: 'openai-completions', contextWindow: 16000, maxTokens: 1000 };
  const agent = new Agent({ initialState: { model, tools: catalog.visible() },
    prepareNextTurnWithContext: ({ context }) => ({ context: { ...context, tools: catalog.visible() } }),
    streamFn: (_model, context) => {
      visible.push(getCurrentTools(context.messages).map(t => t.name));
      const stream = createAssistantMessageEventStream();
      round++;
      const message: any = { role: 'assistant', api: model.api, provider: model.provider, model: model.id, timestamp: 1,
        content: round === 1 ? [{ type: 'toolCall', id: 'load', name: 'search_tools', arguments: { load_names: [cold.name] } }]
          : round === 2 ? [{ type: 'toolCall', id: 'execute', name: cold.name, arguments: {} }] : [{ type: 'text', text: 'done' }],
        stopReason: round <= 2 ? 'toolUse' : 'stop', usage: { input: 1, output: 1, cacheRead: 0, cacheWrite: 0, totalTokens: 2, cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 } } };
      queueMicrotask(() => { stream.push({ type: 'done', reason: message.stopReason, message }); stream.end(); });
      return stream;
    } });
  await agent.prompt('discover and use a peer capability');
  assert.deepEqual(visible[0], ['search_tools']);
  assert.ok(visible[1].includes(cold.name));
  assert.equal(executed, 1);
});

test('compaction preserves current tool declarations after add and remove deltas', () => {
  const declaration = (name: string) => ({ name, description: name, parameters: { type: 'object' as const, properties: {} } });
  const view: any[] = [{ role: 'system', content: 'base', toolsAdded: [declaration('old')], timestamp: 0 },
    { role: 'user', content: 'task', timestamp: 0 },
    { role: 'system', content: '', toolsAdded: [declaration('new')], toolsRemoved: [{ name: 'old' }], timestamp: 1 },
    ...Array.from({ length: 10 }, (_, i) => ({ role: 'user', content: `${i}: ${'x'.repeat(200)}`, timestamp: i+2 }))];
  const compacted = compactMessages(view, 1300);
  assert.ok(compacted.length < view.length);
  assert.deepEqual(getCurrentTools(compacted).map(t => t.name), ['new']);
});

test('Skill tool dependencies intersect authorized handlers and disappear after unload', () => {
  let dependencies = ['send_worker_message', 'ungranted_tool'];
  const tool: any = { name: 'send_worker_message', parameters: {}, description: 'peer' };
  const catalog = workerToolCatalog([tool], true, () => dependencies);
  assert.ok(catalog.visible().some(t => t.name === tool.name));
  assert.ok(!catalog.visible().some(t => t.name === 'ungranted_tool'));
  dependencies = [];
  assert.ok(!catalog.visible().some(t => t.name === tool.name));
});

test('partial keyword discovery can explicitly reveal an authorized match', async () => {
  const tool: any = { name: 'mcp_client', parameters: {}, description: 'External MCP resources and tool capabilities' };
  const catalog = workerToolCatalog([tool], true);
  const search = catalog.visible().find(t => t.name === 'search_tools')!;
  await search.execute('discover', { query: 'MCP documentation', load_results: true });
  assert.ok(catalog.visible().some(t => t.name === 'mcp_client'));
});
