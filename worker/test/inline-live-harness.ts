// 本地真实联调专用 harness：真实 A2A 服务、真实 WorkerStore、真实 Kali remoteTools，
// 模型侧用确定性工具调用序列替代（真实供应商余额不足时不冒充自主决策）。
import { createWorkerServer } from '../src/server.js';
import { createPiWorker, type PiOptions } from '../src/pi-runtime.js';
import { createAssistantMessageEventStream } from '@earendil-works/pi-ai';
import type { AssistantMessage, Model, StreamFn } from '@earendil-works/pi-ai';

const t2 = process.env.REXAK_INLINE_T2_ID ?? '';
const port = Number(process.env.REXAK_WORKER_PORT ?? '0');
const token = process.env.REXAK_WORKER_TOKEN ?? '';
const controlUrl = process.env.REXAK_WORKER_CONTROL_URL ?? 'http://127.0.0.1:8770';

function textOf(message: any): string {
  const content = message?.content;
  if (typeof content === 'string') return content;
  if (!Array.isArray(content)) return '';
  return content.map((part: any) => part?.type === 'text' ? String(part.text ?? '') : '').join('\n');
}

function callText(message: any): string {
  const content = message?.content;
  return Array.isArray(content) ? JSON.stringify(content) : String(content ?? '');
}

const zeroCost = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 };
let counter = 0;

function decide(context: { messages: any[] }): { kind: 'tool'; name: string; arguments: Record<string, unknown> } | { kind: 'final' } {
  const messages = context.messages;
  const calls = messages.filter(m => m.role === 'assistant').map(callText).join('\n');
  const binding = [...messages].reverse().find(m => m.role === 'user' && textOf(m).startsWith('[执行归属提示]'));
  const activeT2 = !!binding && textOf(binding).includes('内联 Work Item');
  const t1Base = calls.includes('T1-BASE-OK');
  const t2Only = calls.includes('T2-ONLY-OK');
  const activated = calls.includes('"action":"activate"');
  const finished = calls.includes('"action":"finish"');
  const t1Final = calls.includes('T1-FINAL-OK');
  if (!t1Base) return { kind: 'tool', name: 'bash', arguments: { action: 'bash', command: "printf 'T1-BASE-OK\\n'", timeout: 5 } };
  if (!activated) return { kind: 'tool', name: 'work_item', arguments: { action: 'activate', work_item_id: t2 } };
  if (activeT2 && !t2Only) return { kind: 'tool', name: 'bash', arguments: { action: 'bash', command: "printf 'T2-ONLY-OK\\n'", timeout: 5 } };
  if (activeT2 && !finished) return { kind: 'tool', name: 'work_item', arguments: { action: 'finish', work_item_id: t2, summary: '内联 T2 已在 Kali 生成 T2-ONLY-OK' } };
  if (!activeT2 && !t1Final) return { kind: 'tool', name: 'bash', arguments: { action: 'bash', command: "printf 'T1-FINAL-OK\\n'", timeout: 5 } };
  return { kind: 'final' };
}

const scriptedTransport = ((model: Model<any>, context: { messages: any[] }) => {
  const stream = createAssistantMessageEventStream();
  counter += 1;
  const step = decide(context);
  const content: any[] = step.kind === 'tool'
    ? [{ type: 'toolCall', id: `inline-live-${counter}`, name: step.name, arguments: step.arguments }]
    : [{ type: 'text', text: 'T1 complete after inline T2 returned; Kali markers T1-BASE-OK T1-FINAL-OK.' }];
  const message: AssistantMessage = {
    role: 'assistant', api: (model as any).api, provider: (model as any).provider, model: (model as any).id,
    content, stopReason: step.kind === 'tool' ? 'toolUse' : 'stop',
    usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: { ...zeroCost } },
    timestamp: Date.now(),
  } as AssistantMessage;
  stream.push({ type: 'done', reason: message.stopReason as any, message });
  return stream;
}) as StreamFn;

const fakeConfig = {
  kind: 'openai-compatible' as const, provider: 'inline-live', model: 'scripted-inline', adapter: 'generic' as const,
  base_url: 'http://127.0.0.1:1/v1', api_key: 'inline-live-key', temperature: 0, max_tokens: 1024,
  context_window: 64000, timeout_ms: 1000,
};

const factory = (objective: string, options: PiOptions = {}) => createPiWorker(objective, {
  ...options, modelConfig: fakeConfig as any, providerTransport: scriptedTransport as any,
});

const runtime = await createWorkerServer({
  databaseUrl: process.env.REXAK_WORKER_DATABASE_URL ?? '',
  token, baseUrl: `http://127.0.0.1:${port}`,
  controlUrl, modelConfig: fakeConfig as any, workerFactory: factory,
});
runtime.app.listen(port, '127.0.0.1', () => {
  console.log(`INLINE_LIVE_WORKER_READY ${port}`);
});
