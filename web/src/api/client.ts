import type { components } from "./generated/schema";

export type ExecutionMode = components["schemas"]["ExecutionMode"];
export type DelegationList = components["schemas"]["DelegationList"];

// The existing read endpoint returns an untyped object in OpenAPI.
// Keep the fields used by the presentation layer, with states as wire strings.
export interface TaskWorkItem {
  id: string;
  objective: string;
  background: string | null;
  origin_kind: string;
  origin_delegation_id: string | null;
  source_work_item_id: string | null;
  evidence_refs: string[];
  state: string;
  claimed_by_delegation_id: string | null;
  result_usable: boolean;
  result_artifact_id: string | null;
  result_summary: string | null;
  updated_at: string;
  attempts: Array<{
    delegation_id: string;
    inline_attempt?: boolean;
    inline_active?: boolean;
    host_delegation_id?: string | null;
    context_id: string | null;
    state: string;
    summary: string;
    diagnostic: string | null;
    created_at: string | null;
  }>;
}

export interface TaskWorkItemsPage {
  work_items: TaskWorkItem[];
  active_work_items: TaskWorkItem[];
  total: number;
  loaded: number;
  has_more: boolean;
  next_before: string | null;
}

export type Attachment = components["schemas"]["AttachmentRead"];
export type AttachmentSlice = components["schemas"]["AttachmentSlice"];

export type ProjectCreate = components["schemas"]["ProjectCreate"];
export type SessionCreate = components["schemas"]["SessionCreate"];
export type AgentEvent = components["schemas"]["EventEnvelope"];
export type SkillItem = components["schemas"]["SkillRead"];
export type SkillPage = components["schemas"]["SkillList"];
export type SkillResource = components["schemas"]["SkillResource"];

export interface ProjectItem {
  id: string;
  name: string;
  target_description: string;
  created_at: string;
}

export type SessionItem = components["schemas"]["SessionListItem"];

export type RunItem = components["schemas"]["RunSummaryRead"];

export interface Snapshot {
  session: {
    execution_mode?: ExecutionMode;
    id: string;
    project_id: string | null;
    title: string;
    status: string;
    scope?: components["schemas"]["ScopeSnapshot"];
    policy?: unknown;
  };
  runs: RunItem[];
  mission?: {
    id: string;
    objective: string;
    status: string;
    main_state: string;
    decision_run_id: string | null;
    decision_reason: string | null;
    next_review_at: string | null;
  } | null;
  leads: LeadItem[];
  findings: FindingItem[];
  coverage: {
    total: number;
    by_status: Record<string, number>;
    ratio_definition: string;
  };
  event_cursor: number;
}

export interface FindingItem {
  id: string;
  revision?: number;
  title: string;
  category: string;
  status: string;
  /** `vulnerability / enabling_condition / unclassified`：弱点角色，不是严重等级。 */
  weakness_kind?: string;
  description?: string;
  impact?: string | null;
  evidence_refs?: string[];
  verification_id: string | null;
}

export interface WeaknessCondition {
  key: string;
  statement: string;
  limitations?: string | null;
  evidence_refs?: string[];
}

export interface WeaknessItem {
  id: string;
  title: string;
  category: string;
  status: string;
  weakness_kind: string;
  impact?: string | null;
  condition_keys?: string[];
  /** 是否已做过历史"后续用途判断"；不作为任务结束门槛。 */
  connection_reviewed?: boolean;
  /** 判断依据已过期，需要重新评估。 */
  connection_review_stale?: boolean;
  evidence_refs?: string[];
  verification_id: string | null;
  revision?: number;
}

export interface RelationItem {
  link_id: string;
  lead_id: string;
  weakness_id: string;
  role: string;
  relation_state: string;
  condition_key?: string | null;
  requirement_key?: string | null;
  source_weakness_revision?: number | null;
  revision?: number;
}

export interface WeaknessDetail {
  weakness: WeaknessItem & {
    description?: string;
    applicability?: Record<string, unknown>;
    provided_conditions?: WeaknessCondition[];
    connection_review?: { linked_lead_ids?: string[]; no_connection_note?: string | null } | Record<string, unknown>;
    connection_review_stale?: boolean;
  };
  relations: RelationItem[];
  related_leads: Array<{
    id: string;
    hypothesis: string;
    status: string;
    next_action?: string | null;
    required_conditions?: Array<Record<string, unknown>>;
    actionability?: string | null;
    revision?: number;
  }>;
  verifications: Array<{
    id: string;
    conclusion: string;
    method_version: string;
    performed_by: string;
    tested_conditions?: Record<string, unknown>;
    limitations?: string | null;
    created_at: string;
  }>;
  note: string;
}

export interface LeadItem {
  id: string;
  hypothesis: string;
  status: string;
  priority: number;
  merged_into_id?: string | null;
  blocked_reason: string | null;
  next_action?: string | null;
  evidence_refs?: string[];
  /** 当前能否推进；与 status（工作状态）是两个维度。 */
  required_conditions?: Array<Record<string, unknown>>;
  actionability?: string | null;
  actionability_note?: string | null;
}

export interface JobItem {
  job_id: string;
  state: string;
  sync_status: string;
  cancel_requested: boolean;
  cancel_confirmed: boolean;
  last_synced_at: string | null;
}

export interface ReportItem {
  version: number;
  status: string;
  is_historical: boolean;
  created_at: string;
}

export interface ReportRead extends ReportItem {
  run_id: string | null;
  markdown_artifact_id: string | null;
  html_artifact_id: string | null;
  artifact_refs: string[];
  input_data_revision: number | null;
}

export type ModelSettings = components["schemas"]["ModelSettingsRead"];

export type ModelCallItem = components["schemas"]["ModelCallSummary"];
export type OperationItem = components["schemas"]["OperationSummary"];
export type ToolActivityItem = components["schemas"]["ToolActivitySummary"];
export type ToolActivityDetail = components["schemas"]["ToolActivityDetail"];
export type SpanItem = components["schemas"]["SpanSummary"];
export type ConversationEntry = components["schemas"]["ConversationEntry"];
export type ConversationBody = components["schemas"]["ConversationBody"];
export type PriceCatalog = components["schemas"]["PriceCatalog"];
export type PriceUpdate = components["schemas"]["PriceUpdate"];
export type PlanRead = components["schemas"]["PlanRead"];

export type UsageSummary = components["schemas"]["SessionUsageRead"];

export interface EventPage {
  events: AgentEvent[];
  next_before: number | null;
}

export interface ArtifactPreview {
  artifact_id: string;
  media_type: string;
  byte_size: number;
  sha256: string;
  preview: string;
  note: string;
}

export class ApiRequestError extends Error {
  constructor(message: string, public status: number, public details: Record<string, unknown>) { super(message); }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      credentials: "same-origin", cache: "no-store", signal: AbortSignal.timeout(15000), ...init,
    });
  } catch {
    if (init?.signal?.aborted) throw init.signal.reason;
    window.dispatchEvent(new Event("workbench:connection-lost"));
    throw new Error("无法连接本机服务。请启动 Rexak Agent；连接恢复后页面会自动重连，当前输入已保留。");
  }
  if (!response.ok) {
    let message = `请求失败（HTTP ${response.status}）`;
    let details: Record<string, unknown> = {};
    try {
      const body = (await response.json()) as { message?: string; detail?: string | Array<{msg?: string}>; details?: Record<string, unknown> };
      details = body.details ?? {};
      if (body.message) message = body.message;
      else if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail)) message = body.detail.map((item) => item.msg).filter(Boolean).join("；");
    } catch {
      // 非 JSON 错误仍保留 HTTP 状态，避免把返回页当作成功。
    }
    throw new ApiRequestError(message, response.status, details);
  }
  return (await response.json()) as T;
}

export class ApiClient {
  missionChanges(sessionId: string, runId: string): Promise<components["schemas"]["MissionChanges"]> {
    return this.withSessionRetry(() => request(`/sessions/${sessionId}/runs/${runId}/mission-changes`));
  }
  mcpConfiguration(): Promise<components["schemas"]["MCPConfigurationRead"]> {
    return this.withSessionRetry(() => request("/mcp/configuration"));
  }
  saveMcpConfiguration(configuration: components["schemas"]["MCPConfiguration"], expected_revision: string): Promise<components["schemas"]["MCPConfigurationRead"]> {
    return this.withSessionRetry(() => request("/mcp/configuration", {
      method: "PUT", headers: { "Content-Type": "application/json", "X-Workbench-CSRF": this.csrf },
      body: JSON.stringify({ configuration, expected_revision }),
    }));
  }
  discoverMcpServer(id: string): Promise<Record<string, unknown>> {
    return this.write(`/mcp/servers/${encodeURIComponent(id)}/discover`, {});
  }
  toolCatalog(): Promise<{ tools: Array<Record<string, unknown>>; note: string }> {
    return this.withSessionRetry(() => request("/tools/catalog"));
  }
  workerTraces(sessionId: string, runId: string, query: components["schemas"]["TraceQuery"]): Promise<components["schemas"]["TracePage"]> {
    return this.withSessionRetry(() => request(`/sessions/${sessionId}/runs/${runId}/worker-traces`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(query),
    }));
  }
  workerFindings(sessionId: string, missionId?: string): Promise<components["schemas"]["ReportedFindingRead"][]> {
    const query = missionId ? `?mission_id=${encodeURIComponent(missionId)}` : "";
    return this.withSessionRetry(() => request(`/sessions/${sessionId}/worker-findings${query}`));
  }
  taskWorkItems(missionId: string, limit: number, before?: string | null): Promise<TaskWorkItemsPage> {
    const cursor = before ? `&before=${encodeURIComponent(before)}` : "";
    return this.withSessionRetry(() => request(`/missions/${missionId}/work-items?limit=${limit}${cursor}`));
  }
  delegations(sessionId: string, before?: string | null, limit = 100): Promise<DelegationList> {
    const cursor = before ? `&before=${encodeURIComponent(before)}` : "";
    return this.withSessionRetry(() => request(`/sessions/${sessionId}/delegations?limit=${limit}${cursor}`));
  }
  workerTrajectory(sessionId: string, delegationId: string, cursor: { after?: number; before?: number } = {}): Promise<components["schemas"]["WorkerTrajectoryRead"]> {
    const query = cursor.before !== undefined ? `before=${cursor.before}` : `after=${cursor.after ?? 0}`;
    return this.withSessionRetry(() => request(`/sessions/${sessionId}/delegations/${delegationId}/trajectory?${query}`));
  }
  workerTrajectoryMessage(sessionId: string, delegationId: string, sequence: number): Promise<components["schemas"]["WorkerVisibleEvent"]> {
    return this.withSessionRetry(() => request(`/sessions/${sessionId}/delegations/${delegationId}/trajectory/${sequence}`));
  }
  skills(query = "", offset = 0): Promise<SkillPage> {
    return request(`/skills?query=${encodeURIComponent(query)}&offset=${offset}&limit=50`);
  }
  sessionSkillCatalog(sessionId: string): Promise<SkillPage> {
    return this.withSessionRetry(() => request(`/sessions/${sessionId}/skill-catalog`));
  }
  rescanSkills(): Promise<SkillPage> { return this.write("/skills/rescan"); }
  importSkill(body: {directory?: string; zip_base64?: string}): Promise<SkillItem> {
    return this.write("/skills/import", body);
  }
  createSkill(body: {name: string; description: string; body: string}): Promise<SkillItem> {
    return this.write('/skills/create', body);
  }
  editSkillFiles(id: string, body: components["schemas"]["SkillFilesEdit"]): Promise<SkillItem> {
    return this.withSessionRetry(() => request(`/skills/${id}/files`, { method: 'PUT',
      headers: {'Content-Type': 'application/json', 'X-Workbench-CSRF': this.csrf}, body: JSON.stringify(body) }));
  }
  skillVersions(id: string): Promise<SkillPage> { return request(`/skills/${id}/versions`); }
  skillDetail(id: string): Promise<SkillItem> { return request(`/skills/${id}`); }
  skillResource(id: string, version: string, path = "SKILL.md", offset = 0, filesOffset = 0): Promise<SkillResource> {
    return request(`/skills/${id}/versions/${version}/files?path=${encodeURIComponent(path)}&offset=${offset}&files_offset=${filesOffset}`);
  }
  updateSkill(id: string, body: components["schemas"]["SkillUpdate"]): Promise<SkillPage> {
    return this.withSessionRetry(() => request(`/skills/${id}`, { method: "PATCH",
      headers: {"Content-Type": "application/json", "X-Workbench-CSRF": this.csrf}, body: JSON.stringify(body) }));
  }
  archiveSkill(id: string): Promise<{archived: boolean}> {
    return this.withSessionRetry(() => request(`/skills/${id}`, {method: 'DELETE',
      headers: {'X-Workbench-CSRF': this.csrf}}));
  }
  activeSkills(session: string): Promise<components["schemas"]["SkillSessionRead"]> {
    return request(`/sessions/${session}/skills`);
  }
  private csrf = "";

  async health(): Promise<boolean> {
    const response = await fetch("/health", { cache: "no-store", signal: AbortSignal.timeout(4000) });
    const body = await response.json() as { service?: string; database?: { ok: boolean }; attachments_enabled?: boolean };
    if (!response.ok || body.service !== "agent-workbench-api" || !body.database?.ok) throw new Error("本机服务暂不可用");
    return body.attachments_enabled === true;
  }

  async signIn(): Promise<void> {
    const ticket = await request<{ csrf_token: string }>("/session", { method: "POST" });
    this.csrf = ticket.csrf_token;
  }

  /**
   * 写请求统一入口：会话缺失时先建立，遇 401/403（会话与 Cookie 错位、服务重启、
   * 会话过期）时重新获取会话并重试一次。令牌在重试时重新读取，绝不缓存旧值。
   */
  private async withSessionRetry<T>(send: () => Promise<T>): Promise<T> {
    try {
      if (!this.csrf) await this.signIn();
      return await send();
    } catch (cause) {
      if (!(cause instanceof ApiRequestError) || (cause.status !== 401 && cause.status !== 403)) throw cause;
      await this.signIn();
      return await send();
    }
  }

  private write<T>(path: string, body?: unknown, idempotencyKey?: string): Promise<T> {
    return this.withSessionRetry(() =>
      request<T>(path, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Workbench-CSRF": this.csrf,
          ...(idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {}),
        },
        body: body === undefined ? undefined : JSON.stringify(body),
      }),
    );
  }

  projects(): Promise<{ projects: ProjectItem[] }> {
    return request("/projects");
  }

  createProject(body: ProjectCreate): Promise<ProjectItem> {
    return this.write("/projects", body);
  }

  sessions(projectId: string | null, offset = 0): Promise<{ sessions: SessionItem[]; next_offset: number | null }> {
    return request(`${projectId ? `/projects/${projectId}/sessions` : "/sessions"}?limit=100&offset=${offset}`);
  }

  createSession(projectId: string | null, body: SessionCreate): Promise<{ session: SessionItem; run: RunItem | null }> {
    return this.write(projectId ? `/projects/${projectId}/sessions` : "/sessions", body);
  }

  rename(kind: "sessions" | "projects", id: string, body: components["schemas"]["NameUpdate"]): Promise<unknown> {
    return this.withSessionRetry(() => request(`/${kind}/${id}`, {
      method: "PATCH", headers: { "Content-Type": "application/json", "X-Workbench-CSRF": this.csrf },
      body: JSON.stringify(body),
    }));
  }

  async allSessions(projectId: string | null): Promise<SessionItem[]> {
    const items: SessionItem[] = [];
    let offset: number | null = 0;
    do {
      const page = await this.sessions(projectId, offset);
      items.push(...page.sessions);
      offset = page.next_offset;
    } while (offset !== null);
    return items;
  }

  async uploadAttachment(sessionId: string, file: File, key: string, signal: AbortSignal,
    progress: (value: number) => void): Promise<Attachment> {
    await this.signIn();
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      const abort = () => xhr.abort();
      signal.addEventListener("abort", abort, { once: true });
      xhr.open("POST", `/api/sessions/${sessionId}/attachments?filename=${encodeURIComponent(file.name)}`);
      xhr.withCredentials = true;
      xhr.setRequestHeader("X-Workbench-CSRF", this.csrf);
      xhr.setRequestHeader("Idempotency-Key", key);
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) progress(Math.round(event.loaded / event.total * 100));
      };
      xhr.onloadend = () => signal.removeEventListener("abort", abort);
      xhr.onerror = () => reject(new Error("上传连接中断，请重试"));
      xhr.onabort = () => reject(new Error("上传已取消；未绑定资料按临时附件管理"));
      xhr.onload = () => {
        try {
          const data = JSON.parse(xhr.responseText);
          if (xhr.status >= 200 && xhr.status < 300) resolve(data);
          else reject(new Error(data.message ?? `上传失败 (${xhr.status})`));
        } catch { reject(new Error("上传响应无效")); }
      };
      if (signal.aborted) { reject(new Error("上传已取消")); return; }
      xhr.send(file);
    });
  }

  attachments(sessionId: string): Promise<components["schemas"]["AttachmentPage"]> {
    return request(`/sessions/${sessionId}/attachments`);
  }

  attachmentCapabilities(): Promise<components["schemas"]["AttachmentCapabilities"]> {
    // 上限读的是受会话保护的接口：先建立本地会话，避免首次打开时把 401 当成附件不可用。
    return this.withSessionRetry(() => request("/attachments/capabilities"));
  }

  attachmentAnalyses(sessionId: string, id: string): Promise<components["schemas"]["BinaryAnalysisState"][]> {
    return request(`/sessions/${sessionId}/attachments/${id}/analyses`);
  }

  temporaryAttachments(sessionId: string): Promise<components["schemas"]["AttachmentPage"]> {
    return request(`/sessions/${sessionId}/attachments?include_temporary=true&limit=50`);
  }

  attachmentText(sessionId: string, id: string, cursor: Record<string, number> = {}): Promise<AttachmentSlice> {
    const params = new URLSearchParams(Object.entries(cursor).map(([key, value]) => [key, String(value)]));
    return request(`/sessions/${sessionId}/attachments/${id}/text?${params}`);
  }

  removeAttachment(sessionId: string, id: string): Promise<unknown> {
    return this.withSessionRetry(() => request(`/sessions/${sessionId}/attachments/${id}`, {
      method: "DELETE", headers: { "X-Workbench-CSRF": this.csrf },
    }));
  }

  deleteSession(
    sessionId: string,
    terminateResources = false,
  ): Promise<{
    deleted: boolean;
    cancellation_pending: boolean;
    active_resources?: string[];
    resources_note?: string;
  }> {
    const suffix = terminateResources ? "?terminate_resources=true" : "";
    return this.withSessionRetry(() =>
      request(`/sessions/${sessionId}${suffix}`, {
        method: "DELETE", headers: { "X-Workbench-CSRF": this.csrf },
      }),
    );
  }

  /** 删除项目及其全部对话：复用会话的物理删除，数据库与 checkpoint 一并清理。 */
  deleteProject(
    projectId: string,
    terminateResources = false,
  ): Promise<{ id: string; deleted: boolean; sessions_deleted: number; cancellation_pending: boolean }> {
    const suffix = terminateResources ? "?terminate_resources=true" : "";
    return this.withSessionRetry(() =>
      request(`/projects/${projectId}${suffix}`, {
        method: "DELETE", headers: { "X-Workbench-CSRF": this.csrf },
      }),
    );
  }

  snapshot(sessionId: string): Promise<Snapshot> {
    return request(`/sessions/${sessionId}/snapshot`);
  }

  toolActivities(sessionId: string, offset = 0): Promise<components["schemas"]["ToolActivityPage"]> {
    return request(`/sessions/${sessionId}/tool-activity?limit=50&offset=${offset}`);
  }

  toolActivityDetail(sessionId: string, item: ToolActivityItem): Promise<ToolActivityDetail> {
    return request(`/sessions/${sessionId}/tool-activity/${item.run_id}/${encodeURIComponent(item.tool_call_id)}`);
  }

  plan(sessionId: string): Promise<PlanRead> {
    return request(`/sessions/${sessionId}/plan`);
  }

  eventPage(sessionId: string, before?: number): Promise<EventPage> {
    const query = before ? `?before=${before}&limit=100` : "?limit=100";
    return request(`/sessions/${sessionId}/events/page${query}`);
  }

  conversation(sessionId: string, cursor?: string): Promise<components["schemas"]["ConversationPage"]> {
    return request(`/sessions/${sessionId}/conversation?limit=30${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`);
  }

  conversationBody(sessionId: string, entry: ConversationEntry, offset = 0): Promise<ConversationBody> {
    return request(`/sessions/${sessionId}/conversation/${entry.source}/${entry.id}/text?offset=${offset}&limit=65536`);
  }

  async eventAt(sessionId: string, sequence: number): Promise<AgentEvent> {
    const page = await request<EventPage>(`/sessions/${sessionId}/events/page?before=${sequence + 1}&limit=1`);
    const event = page.events[0];
    if (!event || event.session_seq !== sequence) throw new Error("事件已不可读取，请刷新活动记录");
    return event;
  }

  findings(sessionId: string, offset = 0): Promise<{ findings: FindingItem[]; next_offset?: number | null }> {
    return request(`/sessions/${sessionId}/findings?limit=100&offset=${offset}`);
  }

  /** 弱点列表（与 findings 同一实体，附带弱点角色与用途判断状态）。 */
  weaknesses(sessionId: string): Promise<{ weaknesses: WeaknessItem[] }> {
    return request(`/sessions/${sessionId}/weaknesses?limit=200`);
  }

  /** 按需展开弱点详情与一跳关系（不为首屏加载全图）。 */
  weakness(sessionId: string, weaknessId: string): Promise<WeaknessDetail> {
    return request(`/sessions/${sessionId}/weaknesses/${weaknessId}`);
  }

  relations(sessionId: string, params: { weaknessId?: string; leadId?: string } = {}): Promise<{ relations: RelationItem[]; next_cursor: string | null }> {
    const query = new URLSearchParams({ limit: "100" });
    if (params.weaknessId) query.set("weakness_id", params.weaknessId);
    if (params.leadId) query.set("lead_id", params.leadId);
    return request(`/sessions/${sessionId}/exploration-relations?${query.toString()}`);
  }

  leads(sessionId: string): Promise<{ leads: LeadItem[] }> {
    return request(`/sessions/${sessionId}/leads?limit=100`);
  }

  jobs(sessionId: string): Promise<{ jobs: JobItem[] }> {
    return request(`/sessions/${sessionId}/jobs`);
  }

  // ---- 执行底座：资源 / 值班 / 输出（资源状态与值班状态分开） ----

  executionResources(
    sessionId: string,
    options: { refresh?: boolean; activeOnly?: boolean } = {},
  ): Promise<components["schemas"]["ExecutionResourcesResponse"]> {
    const query = new URLSearchParams({
      refresh: String(options.refresh ?? true),
      active_only: String(options.activeOnly ?? false),
      limit: "100",
    });
    return request(`/sessions/${sessionId}/execution/resources?${query.toString()}`);
  }

  executionResourceOutput(
    sessionId: string,
    resourceId: string,
    params: { view?: "stream" | "screen"; cursor?: string | null; stream?: string } = {},
  ): Promise<components["schemas"]["ResourceOutputResponse"]> {
    const query = new URLSearchParams({
      view: params.view ?? "stream",
      stream: params.stream ?? "stdout",
      limit: "16384",
    });
    if (params.cursor) query.set("cursor", params.cursor);
    return request(
      `/sessions/${sessionId}/execution/resources/${resourceId}/output?${query.toString()}`,
    );
  }

  closeExecutionResource(
    sessionId: string,
    resourceId: string,
  ): Promise<components["schemas"]["ExecutionOperationResponse"]> {
    return this.write(
      `/sessions/${sessionId}/execution/resources/${resourceId}/close`,
      undefined,
      crypto.randomUUID(),
    );
  }

  terminateAllExecutionResources(
    sessionId: string,
  ): Promise<components["schemas"]["TerminateAllResponse"]> {
    return this.write(
      `/sessions/${sessionId}/execution/resources/terminate-all`,
      undefined,
      crypto.randomUUID(),
    );
  }

  createDuty(
    sessionId: string,
    body: components["schemas"]["DutyCreateRequest"],
  ): Promise<components["schemas"]["DutyMutationResponse"]> {
    return this.write(`/sessions/${sessionId}/execution/duties`, body, crypto.randomUUID());
  }

  cancelDuty(
    sessionId: string,
    delegationId: string,
    reason: string,
  ): Promise<components["schemas"]["DutyMutationResponse"]> {
    return this.write(
      `/sessions/${sessionId}/execution/duties/${delegationId}/cancel`,
      { reason },
      crypto.randomUUID(),
    );
  }

  executionEnvironment(sessionId: string): Promise<components["schemas"]["ExecutionEnvironmentReport"]> {
    return request(`/sessions/${sessionId}/execution/environment`);
  }

  usage(sessionId: string): Promise<UsageSummary> {
    return request(`/sessions/${sessionId}/usage`);
  }

  modelCalls(sessionId: string): Promise<components["schemas"]["ModelCallPage"]> {
    return request(`/sessions/${sessionId}/model-calls?limit=100`);
  }

  operations(sessionId: string): Promise<components["schemas"]["OperationPage"]> {
    return request(`/sessions/${sessionId}/operations?limit=100`);
  }

  spans(sessionId: string): Promise<components["schemas"]["SpanPage"]> {
    return request(`/sessions/${sessionId}/spans?limit=100`);
  }

  saveModelProvider(body: components["schemas"]["ProviderWrite"], existing: boolean): Promise<ModelSettings> {
    const path = existing ? `/settings/models/providers/${encodeURIComponent(body.provider_id)}` : "/settings/models/providers";
    return this.withSessionRetry(() => request(path, {
      method: existing ? "PUT" : "POST", headers: { "Content-Type": "application/json", "X-Workbench-CSRF": this.csrf },
      body: JSON.stringify(body),
    }));
  }

  deleteModelProvider(id: string, revision: number): Promise<ModelSettings> {
    return this.withSessionRetry(() => request(`/settings/models/providers/${encodeURIComponent(id)}?revision=${revision}`, {
      method: "DELETE", headers: { "X-Workbench-CSRF": this.csrf },
    }));
  }

  discoverModels(body: components["schemas"]["ModelDiscoveryRequest"], signal: AbortSignal) {
    return this.withSessionRetry(() => request<components["schemas"]["ModelDiscoveryRead"]>("/settings/models/discover", {
      method: "POST", headers: { "Content-Type": "application/json", "X-Workbench-CSRF": this.csrf },
      body: JSON.stringify(body), signal,
    }));
  }

  modelSettings(): Promise<ModelSettings> {
    return request("/settings/models");
  }

  priceCatalog(): Promise<PriceCatalog> {
    return request("/settings/prices");
  }

  updatePrice(body: PriceUpdate): Promise<PriceCatalog> {
    return this.write("/settings/prices", body);
  }

  artifact(artifactId: string): Promise<ArtifactPreview> {
    return request(`/artifacts/${artifactId}?limit=65536`);
  }

  workerOutput(sessionId: string, delegationId: string, artifactId: string, offset = 0): Promise<{
    artifact_id: string; offset: number; content: string; next_offset: number | null;
  }> {
    return request(`/sessions/${sessionId}/delegations/${delegationId}/output/${artifactId}?offset=${offset}`);
  }

  reports(sessionId: string): Promise<{ reports: ReportItem[] }> {
    return request(`/sessions/${sessionId}/reports`);
  }

  report(sessionId: string, version: number): Promise<ReportRead> {
    return request(`/sessions/${sessionId}/reports/${version}`);
  }

  reportExportUrl(sessionId: string, version: number, format: "markdown" | "html" = "markdown"): string {
    return `/api/sessions/${sessionId}/reports/${version}/export?format=${format}`;
  }

  message(sessionId: string, content: string, model?: { provider_id: string; model_name: string }, skillRefs?: string[], attachmentIds?: string[], key: string = crypto.randomUUID()): Promise<{ run_id: string | null }> {
    return this.write(`/sessions/${sessionId}/messages`, { content, ...model, ...(skillRefs?.length ? {skill_refs: skillRefs} : {}), ...(attachmentIds?.length ? {attachment_ids: attachmentIds} : {}) }, key);
  }

  control(runId: string, action: "pause" | "resume" | "cancel", acknowledgeUnknown = false): Promise<unknown> {
    return this.write(`/runs/${runId}/${action}`, acknowledgeUnknown ? { acknowledge_unknown_operations: true } : undefined, crypto.randomUUID());
  }

  createReport(sessionId: string): Promise<ReportItem> {
    return this.write(`/sessions/${sessionId}/reports`);
  }
}

export const api = new ApiClient();
