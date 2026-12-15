import { createHmac } from 'node:crypto';
import type { AgentTool } from '@earendil-works/pi-agent-core';
import { validateControlUrl, type EvidenceChannel } from './evidence.js';

/**
 * 最小共享任务市场通道：Worker 可以提出、认领、释放、取消和查询正式 Work Item。
 * 明确内联创建由控制端在同一事务内绑定当前上下文；独立尝试由运行时安排。
 *
 * `active` 同时保存当前执行归属的展示信息：即使较早的 activate 工具结果已被
 * 上下文收缩移除，模型请求仍能重新看到当前任务目标与证据引用。
 */
export interface ActiveWorkBinding {
  id?: string;
  attempt_id?: string;
  objective?: string;
  background?: string;
  evidence_refs?: string[];
  remaining_operations?: number;
}

export function workItemTools(channel: EvidenceChannel, active: ActiveWorkBinding) {
  const base = validateControlUrl(channel.controlUrl);
  const signature = createHmac('sha256', channel.token)
    .update(`tools:v1:${channel.requestId}:${channel.taskId}:${channel.workerId}:${channel.contextId}`)
    .digest('hex');

  async function call(id: string, action: string, args: object = {}, signal?: AbortSignal) {
    await channel.ensureActive();
    // 这是持久工作原语，不是外部副作用；连接失败由模型决定是否重试同一 ToolCall。
    const response = await fetch(`${base}/api/internal/delegations/${channel.requestId}/tools`, {
      method: 'POST', redirect: 'error',
      headers: { Authorization: `Bearer ${signature}`, 'Content-Type': 'application/json' },
      signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(20000)]) : AbortSignal.timeout(20000),
      body: JSON.stringify({
        tool: 'work_item', tool_call_id: id, phase: 'step', arguments: { action, ...args },
        task_id: channel.taskId, worker_id: channel.workerId, context_id: channel.contextId,
      }),
    });
    if (!response.ok) throw new Error(`Work item controller rejected ${action} (${response.status})`);
    const raw = await response.text();
    if (Buffer.byteLength(raw) > 65536) throw new Error('Work item response too large');
    const value = JSON.parse(raw);
    await channel.ensureActive();
    return value;
  }

  const tool: AgentTool = {
    name: 'work_item',
    label: 'Shared work items',
    description:
      '在当前 Mission 的共享任务市场里管理正式工作。' +
      '原目标内的连续工作可以直接继续。有独立交付物、可转交或延期恢复的方向可以 create（必填 objective）。' +
      'create 默认发布给后台独立调度，创建时的认领不保留内联执行权。' +
      '若决定现在自己在当前上下文继续，create 时设置 start_inline=true，创建与内联绑定共同提交，成功后直接执行，不必再 activate。' +
      'claim 只认领责任，不启动执行；claim/release/cancel/get/activate/finish 必填 work_item_id。release 仅释放尚未执行的认领。' +
      'list / get 查看任务状态、执行尝试与结果引用。' +
      'objective 写清要达成的结果，background 写必要背景与已观察证据；' +
      'evidence_refs 只能引用本 Session 已存在的 Artifact UUID。' +
      'activate 让当前活跃 Pi 上下文直接开始执行该任务（同一执行实例、独立结果与操作归属）；' +
      'finish 必填 summary，只结束指定内联任务，不结束宿主委派；deactivate 切回宿主而不结束内联任务。后台已启动或他人已认领的工作可能无法 activate，先 get 确认。' +
      'notify_main_on_completion 只在结果足以影响全局方向时设为 true，普通进度不要唤醒 Main。' +
      'reuse_source_context 表示允许新执行实例读取提出者已完成的历史消息（仍是新实例与新上下文）。',
    parameters: {
      type: 'object',
      properties: {
        action: { type: 'string', enum: ['create', 'claim', 'release', 'cancel', 'list', 'get', 'activate', 'deactivate', 'finish'] },
        start_inline: { type: 'boolean', description: '仅 create：创建并立即绑定当前上下文内联执行；省略或 false 交给后台独立调度。' },
        objective: { type: 'string', minLength: 1, maxLength: 4000 },
        background: { type: 'string', maxLength: 8000 },
        work_item_id: { type: 'string', format: 'uuid' },
        source_work_item_id: { type: 'string', format: 'uuid' },
        evidence_refs: { type: 'array', maxItems: 16, items: { type: 'string', format: 'uuid' } },
        max_operations: { type: 'integer', minimum: 1, maximum: 512 },
        notify_main_on_completion: { type: 'boolean' },
        reuse_source_context: { type: 'boolean' },
        states: { type: 'array', maxItems: 8, items: { type: 'string', maxLength: 24 } },
        summary: { type: 'string', maxLength: 4000 },
      },
      required: ['action'],
      additionalProperties: false,
    },
    async execute(id, params, signal) {
      const value = params as {
        action: string; start_inline?: boolean; objective?: string; background?: string; work_item_id?: string;
        source_work_item_id?: string; evidence_refs?: string[]; max_operations?: number;
        notify_main_on_completion?: boolean; reuse_source_context?: boolean; states?: string[];
        summary?: string;
      };
      const args: Record<string, unknown> = {};
      for (const key of ['start_inline', 'objective', 'background', 'work_item_id', 'source_work_item_id',
        'evidence_refs', 'max_operations', 'notify_main_on_completion', 'reuse_source_context',
        'states', 'summary'] as const) {
        if (value[key] !== undefined) args[key] = value[key];
      }
      const result = await call(id, value.action, args, signal);
      if ((value.action === 'activate' || (value.action === 'create' && result.attempt_id)) && result.ok) {
        active.id = value.action === 'create' ? String(result.work_item.id) : String(args.work_item_id);
        active.attempt_id = typeof result.attempt_id === 'string' ? result.attempt_id : undefined;
        active.objective = typeof result.objective === 'string' ? result.objective : undefined;
        active.background = typeof result.background === 'string' ? result.background : undefined;
        active.evidence_refs = Array.isArray(result.evidence_refs) ? result.evidence_refs : [];
        active.remaining_operations = Number.isFinite(result.remaining_operations) ? Number(result.remaining_operations) : undefined;
      }
      if ((value.action === 'deactivate' || (value.action === 'finish' && active.id === args.work_item_id)) && result.ok) {
        active.id = undefined;
        active.attempt_id = undefined;
        active.objective = undefined;
        active.background = undefined;
        active.evidence_refs = undefined;
        active.remaining_operations = undefined;
      }
      return {
        content: [{ type: 'text' as const, text: JSON.stringify(result) }],
        details: result,
        ...(result.ok === false ? { isError: true } : {}),
      };
    },
  };
  return { tools: [tool], call };
}
