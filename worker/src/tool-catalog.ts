import { createHash } from 'node:crypto';
import type { AgentTool } from '@earendil-works/pi-agent-core';

/** Visibility changes are owned by this Pi task; execution/authority stays with original tools. */
export function workerToolCatalog(tools: AgentTool[], enabled: boolean, skillDependencies: () => string[] = () => []) {
  const cold = (name: string) => /^(graph_|read_shared_graph|search_skills|load_skill|unload_skill|read_skill_resource|run_skill_script|publish_observation|send_worker_message|mcp_)/.test(name);
  const loaded = new Set<string>();
  const catalog: AgentTool = { name: 'search_tools', label: 'Find and load tools',
    description: 'Rank authorized capabilities by keyword relevance (English capability words or tool names; empty query browses). Pass load_names, or explicitly load_results=true for the first 3 matches, to reveal original schemas next request. No execution or permission grant. Discover Skills, graph, observations, peer messaging and MCP here.',
    parameters: { type: 'object', properties: { query: { type: 'string' }, load_names: { type: 'array', items: { type: 'string' }, maxItems: 20 }, load_results: { type: 'boolean' }, cursor: { type: 'integer', minimum: 0 } }, additionalProperties: false },
    async execute(_id, params) {
      const value = params as { query?: string; load_names?: string[]; load_results?: boolean; cursor?: number };
      const known = new Set(tools.map(t => t.name));
      if ((value.load_names ?? []).some(name => !known.has(name))) throw new Error('Requested tool is not authorized/available');
      for (const name of value.load_names ?? []) loaded.add(name);
      const words = (value.query ?? '').toLowerCase().split(/\s+/).filter(Boolean);
      const score = (t: AgentTool) => words.reduce((sum, word) => sum + (t.name.toLowerCase().replaceAll('_', ' ').includes(word) ? 4 : `${t.name} ${t.description}`.toLowerCase().includes(word) ? 1 : 0), 0);
      const found = tools.filter(t => !words.length && value.load_names?.length ? value.load_names.includes(t.name) : !words.length || score(t) > 0).sort((a, b) => score(b) - score(a));
      const offset = value.cursor ?? 0;
      if (value.load_results && words.length && !value.load_names?.length) for (const tool of found.slice(offset, offset+3)) loaded.add(tool.name);
      const result = { tools: found.slice(offset, offset + 10).map(t => ({ name: t.name, description: t.description,
        source: t.name.startsWith('mcp__') ? 'mcp' : 'builtin', roles: ['worker'], available: true,
        definition_hash: createHash('sha256').update(JSON.stringify(t.parameters)).digest('hex'), deferred: cold(t.name) })),
        loaded: [...loaded], total: found.length, next_cursor: offset+10 < found.length ? offset+10 : null,
        ...(!found.length ? { hint: 'Try an English capability keyword or empty query to browse.' } : {}) };
      return { content: [{ type: 'text', text: JSON.stringify(result) }], details: result };
    } };
  return { visible: () => enabled ? [...tools.filter(t => !cold(t.name) || loaded.has(t.name) || skillDependencies().includes(t.name)), catalog] : tools };
}
