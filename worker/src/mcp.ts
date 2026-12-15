import type { AgentTool } from '@earendil-works/pi-agent-core';
import type { EvidenceChannel } from './evidence.js';
import { collaborationChannel } from './collaboration.js';

export function mcpTool(channel: EvidenceChannel, workItemId?: () => string | undefined): AgentTool {
  const api = collaborationChannel(channel);
  return { name: 'mcp_client', label: 'External MCP capabilities',
    description: 'List task-authorized external MCP servers (empty server_id), discover their original tool schemas/resources, then call a tool with its discovered definition_hash or read_resource by URI. Unknown operations must never be automatically repeated. Original results are Artifacts; read_evidence before citing them.',
    parameters: { type: 'object', properties: { server_id: { type: 'string' }, action: { type: 'string', enum: ['discover', 'call', 'read_resource'] }, tool_name: { type: 'string' }, arguments: { type: 'object', additionalProperties: true }, definition_hash: { type: 'string' }, uri: { type: 'string' }, cursor: { type: 'integer', minimum: 0 } }, additionalProperties: false },
    async execute(id, params, signal) {
      const value = await api.mcp(id, { server_id: '', ...(params as object) }, signal, workItemId?.());
      return { content: [{ type: 'text', text: JSON.stringify(value) }], details: value };
    } };
}
