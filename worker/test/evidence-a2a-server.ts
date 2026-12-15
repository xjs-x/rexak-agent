/** Synthetic native provider makes decisions from evidence tool results, never from fixtures' secrets. */
import { createWorkerServer } from '../src/server.js';
import type { WorkerModelConfig } from '../src/model-provider.js';
const originalFetch = globalThis.fetch;
let toolSequence = 0;
globalThis.fetch = async (url, init) => {
  if (!String(url).startsWith('https://fixture.example/')) return originalFetch(url, init);
  const body = JSON.parse(String(init?.body));
  const results = body.messages.filter((m: { role: string }) => m.role === 'tool').map((m: { content: string }) => JSON.parse(m.content));
  let name = 'list_evidence', args: Record<string, unknown> = {}, final: string | undefined;
  const last = results.at(-1);
  const traceTask = body.messages.some((m: any) => m.role === 'user' && String(m.content).includes('TRACE_TASK'));
  const taskText = body.messages.filter((m: any) => m.role === 'user').map((m: any) => String(m.content)).join('\n');
  if (taskText.includes('MCP_TASK')) {
    if (!results.length) { name = 'search_tools'; args = { load_names: ['mcp_client'] }; }
    else if (!results.some((r: any) => r.server_id === 'fixture')) { name = 'mcp_client'; args = { action: 'discover', server_id: 'fixture' }; }
    else if (!results.some((r: any) => r.operation_id)) {
      const unknown = taskText.includes('UNKNOWN_MCP');
      const spec = results.find((r: any) => r.server_id === 'fixture').tools.find((t: any) => t.name === (unknown ? 'exit_without_receipt' : 'echo'));
      name = 'mcp_client'; args = { action: 'call', server_id: 'fixture', tool_name: spec.name, definition_hash: spec.definition_hash, arguments: unknown ? {} : { value: 'WORKER_MCP_OK' } };
    } else final = JSON.stringify(results.find((r: any) => r.operation_id));
  } else if (taskText.includes('PEER_TARGET')) {
    if (taskText.includes('Peer Worker observation/question') && taskText.includes('PEER_NOTICE_OK')) final = 'Consumed peer observation PEER_NOTICE_OK';
    else { await new Promise(resolve => setTimeout(resolve, 150)); name = 'query_worker_traces'; args = { action: 'list' }; }
  } else if (taskText.includes('PEER_SOURCE')) {
    if (!results.length) { name = 'search_tools'; args = { load_names: ['send_worker_message'] }; }
    else if (!results.some((r: any) => r.message_id)) { name = 'send_worker_message'; args = { target_delegation_id: taskText.match(/TARGET=([0-9a-f-]{36})/)![1], summary: 'PEER_NOTICE_OK' }; }
    else final = 'Peer message queued';
  } else if (traceTask) {
    name = 'query_worker_traces'; args = { action: 'search', query: 'CANCELLED_WEDNESDAY' };
    if (last?.items) {
      const hit = last.items.find((item: any) => item.artifact_id);
      if (hit) { name = 'read_evidence'; args = { artifact_id: hit.artifact_id, offset: 11000, limit: 8192 }; }
      else if (last.next_cursor) args.cursor = last.next_cursor;
      else final = 'No accessible matching original: ' + JSON.stringify(last);
    } else if (last?.data) final = 'Recovered peer observation: ' + last.data.text.split('\n').find((line: string) => line.includes('CANCELLED_WEDNESDAY'));
  } else if (last?.artifacts) {
    const first = last.artifacts.find((a: { summary: string }) => a.summary === 'chain-start');
    name = 'read_evidence'; args = { artifact_id: first.artifact_id, limit: 64 };
  } else if (last?.data) {
    const data = last.data;
    name = 'read_evidence';
    if (data.truncated) args = { artifact_id: data.artifact_id, offset: data.next_offset, limit: 64 };
    else {
      const text = results.filter((r: any) => r.data?.artifact_id === data.artifact_id).map((r: any) => r.data.text).join('');
      const next = /NEXT=([0-9a-f-]{36})/.exec(text);
      if (next) args = { artifact_id: next[1], limit: 64 };
      else {
        const all = results.filter((r: any) => r.data).map((r: any) => r.data.text).join('');
        final = 'Historical evidence yields code ' + [...all.matchAll(/PART=(\d+)/g)].map(m => m[1]).join('') + '; analysis only.';
      }
    }
  } else if (last) final = 'Evidence unavailable; no confirmation.';
  const delta = final ? { role: 'assistant', content: final }
    : { role: 'assistant', tool_calls: [{ index: 0, id: `evidence_${++toolSequence}`, type: 'function', function: { name, arguments: JSON.stringify(args) } }] };
  const events = [{ choices: [{ index: 0, delta, finish_reason: null }] },
    { choices: [{ index: 0, delta: {}, finish_reason: final ? 'stop' : 'tool_calls' }] },
    { choices: [], usage: { prompt_tokens: 100, completion_tokens: 20, total_tokens: 120 } }];
  return new Response(events.map(c => `data: ${JSON.stringify({ id: 'evidence-model', model: 'fixture', ...c })}\n\n`).join('') + 'data: [DONE]\n\n', { headers: { 'content-type': 'text/event-stream' } });
};
const config: WorkerModelConfig = { kind: 'openai-compatible', provider: 'bailian', model: 'fixture-evidence-model',
  base_url: 'https://fixture.example/compatible-mode/v1', api_key: 'fixture-only-key', temperature: 1,
  max_tokens: 2000, context_window: 16000, timeout_ms: 10000 };
const port = Number(process.env.FIXTURE_PORT);
const runtime = await createWorkerServer({ databaseUrl: process.env.REXAK_WORKER_DATABASE_URL!, token: process.env.REXAK_WORKER_TOKEN!,
  baseUrl: `http://127.0.0.1:${port}`, modelConfig: config, controlUrl: process.env.REXAK_WORKER_CONTROL_URL });
runtime.app.listen(port, '127.0.0.1');
