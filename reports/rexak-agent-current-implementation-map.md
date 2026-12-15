# rexak-agent 当前实现地图（源码审计，只读）

> 审计对象：`C:\xjs\rexak-agent` 工作树（**不是 Git HEAD**）。
> 时间基准：2026-11-25。Git：`HEAD=94bd7317`（2026-11-19），工作树有 558 项未提交变更（M=45、D=10、未跟踪=503），`src/agent_workbench` 最近修改集中在 2026-11-23～11-24（`runner.py`、`recovery.py`、`jobs.py`、`run_state.py`、`routes.py`）。本文一律以工作树的实际文件为准。
> 标记约定：**[源码已确认]**＝文件/符号可直接证明；**[静态推断]**＝由调用关系推导、未运行验证；**[尚未确认]**＝现有材料无法可靠确定。
> 本文只记录实现事实，不含评价、建议或路线。

---

## 0. 一句话概括

rexak-agent 是「控制端（LangGraph `create_agent` Main）＋ Pi Worker（独立 Node 进程，A2A 1.0）＋ Kali Executor（独立 HTTP 执行岛）」三进程架构。Main 的模型循环完全由官方 `create_agent` 驱动，程序只在 middleware 层控制「输入什么、能调什么、何时分段、何时压缩、何时结束」；Worker 只执行单条委派、通过控制端工具回调间接使用同一个 Executor；Run 的自然结束由 Runner 依据 checkpoint 结构判定，而不是模型调用某个“结束工具”。

---

## 1. 进程与代码边界

| 组件 | 位置 | 运行形态 | 职责 |
|---|---|---|---|
| 控制端 API/前端 | `src/agent_workbench/api`、`web/` | 本机进程 | Session/Run、事件流、SSE、指令、图查询、工件下载 |
| Runner | `src/agent_workbench/runtime/runner.py` | 控制端后台协程 | 领取 Run、租约、分段驱动图、结算状态 |
| Agent 图 | `src/agent_workbench/agent/` | 控制端内存 + PostgreSQL checkpoint | Main 的模型—工具循环 |
| Pi Worker | `worker/src/`（TypeScript） | 独立 Node HTTP 服务 | 每个委派一个任务，执行 Pi 原生 Agent 循环 |
| Kali Executor | `executor/src/workbench_executor/` | Kali 上独立 FastAPI 服务 | 真实命令、PTY、HTTP、浏览器、工件落盘、执行台账 |

**[源码已确认]** `agent/factory.py` 的 `open_agent_runtime()` 同时创建 `AsyncPostgresSaver`（checkpoint）与 `AsyncPostgresStore`（store），两者使用独立连接；`runner.py` 通过 `SshTunnel` + `HttpExecutorClient` 访问 Executor；`execution/a2a_worker.py` 只允许 `http://127.0.0.1|localhost` 的 A2A 端点。

---

## 2. Main 的装配：`create_agent` 到底配置了什么

**入口**：`agent/factory.py::open_agent_runtime()` → `build_chat_model()` + `build_tools(selection)` + `create_agent(...)`。

### 2.1 create_agent 参数 **[源码已确认]**

| 参数 | 实际值 |
|---|---|
| `model` | `build_chat_model(binding, streaming=True)`（供应商 profile 决定上下文窗口、输出上限、超时、价格） |
| `tools` | `build_tools(selection)`：按 `ToolSelection` 裁剪后的 LangChain 工具列表 |
| `system_prompt` | `SYSTEM_PROMPT`（`PROMPT_VERSION="23"`）+ 追加的 Ultra 协作段；末尾含 `SHARED_GRAPH_PROMPT` |
| `middleware` | 见 2.2 顺序 |
| `state_schema` | `AgentGraphState`（`state.py`，`CURRENT_STATE_SCHEMA_VERSION=8`） |
| `context_schema` | `RunContext`（`agent/context.py`） |
| `checkpointer` | `AsyncPostgresSaver`（同一 PostgreSQL，独立连接池） |
| `store` | `AsyncPostgresStore` |
| `name` | `"agent_workbench"` |

`runnable` 调用时注入 `thread_id = session.thread_id` 与 `metadata.workbench_run_id`；`recursion_limit=SEGMENT_RECURSION_LIMIT=60` 仅作为“单次 astream 的图步数保护”，不是任务总轮次上限（`runner.py::_stream_graph_once`）。

### 2.2 middleware 顺序 **[源码已确认，factory.py L198-235]**

```
CommandGuardMiddleware
→ SkillsMiddleware（仅当存在 load_skill 或旧 checkpoint）
→ SegmentMiddleware(settings.segment_decision_rounds)
→ WorkingContextMiddleware
→（StageReportMiddleware 仅旧 checkpoint 兼容）
→ ResponseRecoveryMiddleware(profile.max_response_recoveries)
→ ContextBuilderMiddleware(profile)
→ HistoryAssistanceMiddleware（mode != off）
→ ModelObserverMiddleware（价格/超时/用量）
→ ToolDispatchMiddleware
→ GuardedSummarizationMiddleware（compaction）
→ CollaborationMiddleware（仅当存在 delegate_task）
→（FinishGateMiddleware 仅旧 checkpoint 兼容）
```

注释明确模型调用的包裹次序：`ResponseRecovery → ContextBuilder → ModelObserver → 官方模型调用`。`loaded_runtime_versions()` 会把上述函数与 `graph_sync/decision_memory/context_updates` 等的字节码指纹写入 `code_version`，用于 Run 恢复时的版本一致性核对。

### 2.3 Main System Prompt 的硬性内容 **[源码已确认，prompts/system.py]**

- 授权范围、外部不可信资料、执行岛（localhost 属于岛）、凭据不索要。
- “工具成功/HTTP 200/退出码 0/扫描器告警不能单独证明漏洞，只能提出 candidate”。
- “不需要预建 Plan、Lead、Assessment 或 Coverage”；`update_plan` 是可选局部计划，`expected_plan_revision` 只提交改动步骤。
- `get_graph/update_graph` 为 Session 长期记忆；周期提示允许空更新；Entity 不能作 Attempt 端点；负/阻断/未知尝试保留；写图成功不代表历史已确认。
- **结束语义**：“你自主决定何时完成或停止，并直接输出自然语言最终报告。无需申请结束或提交结束证明、证据列表”。
- “本阶段 Coverage 协议、专用结果 Verification 暂不启用”。
- Ultra 段（factory 追加）：自主委派、`delegate_task/get_delegated_task/wait_delegated_task/send_delegated_message/cancel_delegated_task`、`context_refs`、`resume_from_delegation_id`、`report_finding`、wait 可能提前返回、由 Main 判断完成。

---

## 3. 从用户任务到第一次模型推理：完整链路

### 3.1 提交与排队 **[源码已确认，runtime/commands.py + domain/run_state.py]**

1. `POST` 消息 → `submit_message`：Session 行锁 → 幂等键判重 → 无活动 Run 则 `create_run`（`QUEUED`）；有活动 Run 则写 `MESSAGE` 指令（`priority=0`，携带当前 `control_version`）；若 `explicit_direction_change` 未设置则 `bump_control_version()`；`PAUSED/PAUSING/WAITING_USER` 时写 `config.restart_checkpoint_on_input=command_id` 并置 `QUEUED`。
2. 新阶段创建时，属于旧 Run 的 pending command 全部 `SUPERSEDED`。
3. `submit_control`（PAUSE/CANCEL priority=10，其他 5）：Ultra 下立即把非终态 `AgentDelegation` 置 `cancel_requested`（持久化停止意图，不依赖进程内状态）。
4. `create_run` **只允许 Ultra Session**；Standard Session 只读。活动 Run 由部分唯一索引 `uq_runs_active_per_session` 保证唯一。

### 3.2 Runner 领取 **[源码已确认，runner.py::_candidate_runs/_drive]**

- 候选：`QUEUED` 直接跑；`PAUSING/PAUSED/WAITING_USER/WAITING_TOOL` 仅当存在 pending command（或 PAUSING）才继续；`CANCELLING` 优先。排序：cancelling(0) → pending(1) → interactive(2) → 其他(3)。
- `_drive`：`claim_run(owner, lease)` 获得 `owner_generation`；启动独立 heartbeat 任务续租；PAUSING→`PAUSED`；CANCELLING→取消活动执行后确认→`CANCELLED`，否则保持 `CANCELLING` 并等待下一个周期。
- `_run_segments` 前序：`sync_instruction_scope` → `ScopePolicy` → `SshTunnel` + `HttpExecutorClient` → `ArtifactStore` → `SpanRecorder` → `default_selection(settings, capabilities)`；`_precheck_configuration` 失败则直接 `FAILED`。

### 3.3 构造执行上下文 **[源码已确认]**

```
Toolbox(run/session/owner/generation/scope/executor/artifacts/locks/
        provider/model/policy_revision/scope_revision/identity_id/
        interactive_threshold/control_check=self._assert_dispatch_allowed)
RunContext(toolbox, thread_id=session.thread_id, run_timing, disabled_tools=selection.disabled_tools())
open_agent_runtime(...) → create_agent(...)
toolbox.planning_head_reader = checkpointer 读取 channel_values（供计划投影）
```

### 3.4 分段驱动循环 **[源码已确认，runner.py::_run_segments L700 起]**

每一段：

1. 首段先 `_resolve_after_segment`（可能直接终态）。
2. `_segment_input` 决定“本轮输入”：新目标 / 待消费指令 / 空增量重入 / 恢复已有 checkpoint。
3. `toolbox.reset_segment_work_units()`。
4. `_stream_once` → `graph.astream(payload, stream_mode=["messages","updates"], durability="sync")`。
5. `_acknowledge_input_boundary`（消费 `restart_checkpoint_on_input`）。
6. `_read_segment_yield`：若 `segment_yield_reason=="completed_round_budget"` 且图已到 END，则比较 `(completed_decision_rounds, last_completed_model_message_id)` 是否前进；未前进→`SegmentSchedulingError`（防忙循环）；前进则发 `SEGMENT_YIELDED` 事件并 `continue` 下一段。
7. 未 yield → `_resolve_after_segment` 判终态 → `_segment_should_continue`（仅看 session 是否有 pending command）→ `run_has_pending_work` 则 `WAITING_TOOL`（**等待期间不调用模型**）→ 否则 `WAITING_USER`。

异常分支：`SegmentBoundaryReached`→续段；`StaleResponseError`→闭合悬空 tool_call、重载 Run 配置后继续（同版本连续两次→`RECOVERING`）；`GraphRunAborted`→按原因 `CANCELLED/PAUSED`；`LeaseLostError`→`FAILED`；其余交 `_classify_exception`。

### 3.5 时序图

```mermaid
sequenceDiagram
  participant U as 用户/API
  participant C as CommandRepo
  participant R as Runner
  participant G as LangGraph(create_agent)
  participant M as Middleware
  participant T as Tools/Executor
  U->>C: submit_message / submit_control
  C->>C: 行锁/幂等/control_version
  R->>R: claim_run + heartbeat
  R->>G: astream(thread_id, payload)
  G->>M: CommandGuard(abefore_model)
  M->>M: 消费指令/暂停取消检查/固定 control_version
  G->>M: WorkingContext(abefore_model)
  M->>M: 组装 working_context(focus/leads/jobs)
  G->>M: ResponseRecovery→ContextBuilder→HistoryAssistance→ModelObserver
  M->>M: 预算/graph注入/裁剪/压缩/manifest
  M->>G: 模型请求
  G->>M: ToolDispatch(awrap_tool_call)
  M->>T: handler → operation_id → Executor
  T->>M: ToolMessage
  G->>M: Segment(abefore_model)第 N 轮达成
  M->>G: jump_to=end(分段让出)
  R->>R: 读取 yield → 续段/终态/等待
```

---

### 3.6 模型输出分支

| 模型输出 | 程序行为 | 证据 |
|---|---|---|
| 普通文本、无 `tool_calls` | 图自然 END；`_resolve_after_segment` 要求最后一条 AI 正文非空、无 `invalid_tool_calls`、无未配对 ToolMessage；通过→`COMPLETED`，否则 `WAITING_*`/`RECOVERING` | `runner.py::_resolve_after_segment` L1522 |
| 合法工具调用 | LangGraph 执行工具节点；`ToolDispatch.awrap_tool_call` 逐调用校验、派发、落 ToolMessage；模型继续下一轮 | `middleware/tool_dispatch.py` |
| 参数不合法（JSON 坏、非对象、字段未知、同批互斥） | 工具**不执行**；返回结构化 ToolMessage（`validation_failed`，`execution_certainty=not_applied`），模型可据此重试 | 同上 |
| Provider 返回 `invalid_tool_calls` | ResponseRecovery 归为 `invalid_arguments/invalid_tool_call`，追加反馈后重试；额度耗尽→`ModelResponseUnavailable` | `response_recovery.py` L50-63、L348-385 |
| 截断（finish_reason=length） | 归为 `truncated`，可提高输出额度重试；连续两次 truncated→提前停 | `response_recovery.py::_should_stop_early` |
| 供应商明确拒绝 | `ModelResponseRefused` → Run `WAITING_USER`，不自动重试 | `response_recovery.py` L367-371；`runner.py` L1917 |
| 异常/超时/连接失败 | 按 `_classify_exception` 映射（RECOVERING/WAITING_USER/FAILED） | `runner.py` L1867 |

**自然 END → 最终状态**：`_read_segment_yield` 确认不是“轮次让出”→`_resolve_after_segment` 检查 pending command / pending jobs / unsettled operations →满足完成条件则 `archive_final_response`（最终回复写 Artifact，记 `completion_result_artifact_id/model_call_id`）→`COMPLETED(Model_FINISHED)`；Ultra 下同时把非终态委派置 `cancel_requested`；有后台资源→`WAITING_TOOL`；有未结算执行→`RECOVERING`；有 pending command→继续分段。 **[源码已确认]**

---

## 4. 每次模型调用前的处理（请求装配的精确顺序）

`ContextBuilderMiddleware.awrap_model_call` 的输入是 `WorkingContextMiddleware` 放入 `toolbox.working_context` 的视图副本。 **[源码已确认]**

1. **选择视图**：`blackboard_v1` 且 history assistance 关闭时改为 `build_blackboard`，并从 working_view 删除 `session_memory/leads/findings/note`。
2. **范围块**：运行模式（instruction/strict）+ 当前规则 JSON + `target_mappings` + 回环地址提示。
3. **系统消息**：原 `system_prompt` + `CONTEXT_UPDATE_RULE`；`context_text` 由 `_compose_context` 生成：
   `_build_context_block(state)`（目标/约束/历史摘要/计划/焦点/活跃线索/后台任务/边界提醒）
   \+ `### 当前只读工作资料`（JSON：leads/findings/graph/jobs/note）
   \+ `scope_block`（+ `skill_context`）。
4. **预算估算** `estimate_request(profile)`：system + messages + tools。
   - 图初始化或 overflow：`read_graph` → `adaptive(snapshot, available)` 注入 `shared_graph`（最多 12 次调整；`available=allowed-estimated-256`）。
   - 仍超：`shared_graph` 降级为 `{"overflow": true, "note": ...}`。
   - 仍超：从旧到新归档“非 ToolMessage 且长度≥512”或旧图投影消息正文（`persist_history`），正文替换为“工具正文已归档；通过 read_artifact 读取 artifact_id=...”。
   - 仍超：`_trim_working` 按整条 weakness/lead 裁剪（最多 20 次）。
   - 仍超：`ensure_fits` 抛 `ContextBudgetExceeded`。
5. **提交投影**：`append_update(host_context_update)`（同 kind 内容相同不重复；ID=`sha256(kind+历史身份+content)`）。
6. **manifest**：预算、组件、工具名 sha256、选中的消息、归档替换、工作上下文、展示/裁剪的 weakness、决策记忆可见性校验（`visible_sha256/visible_in_system_message/transport_delivery`）。
7. **模型观测**：`ModelObserverMiddleware` 追加一条**临时** `run_time` 消息（不进入 checkpoint），重新估算并 `ensure_fits`，再以 `logical_call_id` 记录本次调用。

**顺序结论**：`system（版本化提示 + 规则 + 动态上下文块）` → `历史 messages（含 host_context_update / host_history_reference / ToolMessage）` → `临时 run_time` → 模型。 **[源码已确认，但“context_text 作为 system 第二文本块”的具体包装属静态推断]**

---

### 4.1 Prompt / Middleware / Tool Schema / Runtime State 的关系 **[源码已确认 + 静态推断]**

| 层 | 内容 | 生命周期 | 由谁改变 |
|---|---|---|---|
| Prompt | 静态 `SYSTEM_PROMPT`（版本 23）+ Ultra 段 + `CONTEXT_UPDATE_RULE` + scope_block + 动态 `context_text` | 每请求重建；静态部分稳定 | 代码/版本；scope 由指令同步；context_text 由 state/图/决策记忆生成 |
| Middleware | 在模型调用前后包裹：CommandGuard/Segment/WorkingContext/ResponseRecovery/ContextBuilder/HistoryAssistance/ModelObserver/ToolDispatch/Compaction/Collaboration | 图构造时固定顺序 | 代码；个别按设置/工具存在性条件启用 |
| Tool Schema | `build_tools(selection)` 生成的实际工具列表；`disabled_tools` 决定不可用；图核对窗口临时收窄为 `get_graph/update_graph` | 每个 Run 固定；核对窗口按请求变化 | `ToolSelection`、`capabilities`、`review_ready` |
| Runtime State | `AgentGraphState`（checkpoint 持久）+ `RunContext`（单次运行上下文：toolbox/disabled_tools/control checks） | State 跨轮/跨段；RunContext 随 Run | 模型（经工具/消息）、Middleware、Runner |

关系要点：
- Middleware 把 **State/RunContext 转成 Prompt 与请求**（ContextBuilder），再把模型响应转成 **State 变更**（消息、plan、graph 调用）。
- Tool Schema 是模型可见的“能力面”，但真正执行还受 `ToolDispatch`（参数/所有权/控制版本）与 `disabled_tools` 二次限制。
- Prompt 里的“当前状态快照”来自 State/图/Decision Memory，不是 Prompt 自身持久保存的内容；`host_context_update` 只是请求侧投影。

---

## 5. 程序级规则清单（触发条件与效果）

> 只描述“规则怎么运行”。行号为工作树当前行号，可能随后续提交变化。

| # | 规则 | 代码位置 | 触发条件 | 实际效果 |
|---|---|---|---|---|
| 1 | 单段决策轮次预算 | `middleware/segment.py::SegmentMiddleware` L35-70 | `completed_model_message` 且该消息未计过；累计达到 `settings.segment_decision_rounds`（默认 4，限 1–5） | 写 `segment_yield_reason="completed_round_budget"`、`jump_to="end"`；Runner 必须看到轮次/消息 id 前进才续段，否则 `SegmentSchedulingError` |
| 2 | 图步数保护 | `runner.py::_stream_graph_once` L1398 | 每次 `astream` | `recursion_limit=60`；超限异常按“非完成非失败”进入 `RECOVERING` |
| 3 | 指令消费与暂停/取消 | `middleware/command_guard.py` L39-99 | 每次 `abefore_model` | 所有权复核；`CANCELLING→GraphRunAborted("cancelled")`、`PAUSING→"paused"`；固定 `dispatch_control_version`；注入 `HumanMessage`（id=`command-<id>`）；重放未提交的 delivery |
| 4 | 工具参数解析 | `middleware/tool_dispatch.py::_dispatch_tool_call` | 每次工具调用 | 字符串尝试 `json.loads`，失败/非 dict 拒绝；`None→{}` |
| 5 | 计划工具字段白名单 | 同上 | `update_plan` | 未声明字段拒绝 |
| 6 | 同批工具互斥 | 同上 | 同一 AIMessage 的多个 tool_call | 多个 `update_plan`/`update_graph` 全拒；`load/unload_skill` >1 拒；`run_skill_script`/`read_skill_resource` 与 load/unload 同批拒 |
| 7 | 能力关闭的确定拒绝 | 同上 + `tools/registry.py::ToolSelection.disabled_tools` | 工具在 `disabled_tools` | 返回结构化拒绝原因，不落到不存在能力 |
| 8 | 执行所有权/租约 | 同上 | 每次调用前后 | 非当前 owner/generation → 拒绝 ToolMessage |
| 9 | 控制版本失效 | 同上 | `pinned_control_version` 为 None 或 ≠ 当前 | fail-closed 拒绝；写 `stale_response_blocked`；结果返回前版本变化则不注入结果（`stale_tool_result`） |
| 10 | 暂停/取消时工具不执行 | 同上 | Run 处于 PAUSING/CANCELLING | 返回“未执行”ToolMessage（不抛异常，闭合 tool_call 组） |
| 11 | 图核对窗口 | `middleware/response_recovery.py` + `domain/graph_sync.py` | `review_ready`（bounded review 且有 active window；attempts<2；非 disallowed_tool） | 强制只暴露 `get_graph/update_graph`、`tool_choice=required`、最多 2 次；必须用 `page_id` 提交或空确认 |
| 12 | 响应恢复额度 | `middleware/response_recovery.py` L193 起 | 模型响应不可用/截断/批拒绝 | 额度 `1+max_response_recoveries`（默认 2）；每次追加 SystemMessage 反馈后重试；`refused` 不自动重试；连续两次 truncated 提前停；耗尽→`ModelResponseUnavailable`（保留 checkpoint） |
| 13 | 上下文压缩触发 | `middleware/compaction.py::GuardedSummarizationMiddleware` L43-110 | `tokens >= allowed*context_trigger_ratio`（默认 0.6） | 先归档原文 artifact，再按预算分块摘要（JSON 六字段），重建消息为 `[RemoveAll, 摘要, 保留尾部]`，写 `work_summary` |
| 14 | 压缩保留下限 | 同上 | 每次压缩 | `keep = min(20000, allowed*0.3)` tokens；摘要消息追加 pinned 边界（目标/约束/pending jobs/active leads/artifact id） |
| 15 | 压缩失败策略 | 同上 | 模型异常/空摘要/截断 | 当前请求仍可放下→不压缩、保留旧消息、记 `problems`；放不下→`CompactionFailed`，原 checkpoint 保持 |
| 16 | 历史辅助预算 | `middleware/history_assistance.py` L36-130 | 正式请求边界且 mode≠off | `history_assistance_input_bytes=16KiB`；按整条装入，超字节丢弃；总预算超限先丢 memory，再丢 execution_evidence；超时→`retrieval_timeout`（不阻断） |
| 17 | 模型请求超时 | `models/invocation.py` + `ModelObserverMiddleware` | 每次调用 | 总时限 `settings.model_request_max_seconds`（默认 1800s）；流式空闲 `binding.request_timeout_seconds`；任一触发→`ModelRequestTimeout`→RECOVERING |
| 18 | Skill 数量/正文预算 | `middleware/skills.py::render_skills` | 每次 `abefore_model` | 活跃技能 ≤20；目录 token 上限 `skill_catalog_tokens`；正文总字节超 `skill_context_tokens*2` 抛错 |
| 19 | 执行资源配额 | `executor/.../settings.py`、`command_runtime.py` L140、`terminals.py` L222 | 新命令/PTY | 每会话并行资源 16、PTY 8；超限拒绝 |
| 20 | Worker 路径监狱 | `domain/worker_tools.py::WorkerToolService` | Worker 文件工具 | 仅允许 `<workspace>/<session>/.rexak/workers/<delegation>`；禁止绝对路径、`..`、反斜杠、冒号 |
| 21 | Worker 工具白名单 | `domain/agent_delegations.py`（authorization_snapshot） | 委派创建时固定 | `[read,bash,edit,write,grep,find,skill_script]` 或 mock + evidence + report + graph 读 |
| 22 | 委派幂等 | `tools/delegation.py::delegate_task` | 同一 `tool_call_id` | `delegation_id=uuid5(run_id,"agent-delegation:"+tool_call_id)`；digest 不同→`IDEMPOTENCY_KEY_REUSED`；DB 唯一约束兜底 |
| 23 | 结束的前置条件 | `runner.py::_resolve_after_segment` L1522 | 图到达 END | 必须无 `segment_yield_reason`、最后一条 AI 且无 tool_calls/正文非空、无 unresolved ToolMessage、无 pending command、无 pending job/wait set、无未结算 operation 或 finite resource；否则 `SegmentSchedulingError`/`WAITING_TOOL`/`RECOVERING` |

**未发现**（在 `src/agent_workbench` 全量检索）：
- 没有“最大委派数量/深度”的显式常量或配置；Worker 工具白名单不含委派工具，故 Worker 不能再委派。 **[源码已确认]**
- `NoProgressBlocked` 只有定义（`agent/signals.py` L65）与 Runner 捕获分支，**未找到任何 raise 调用点**；该分支当前不可达。 **[源码已确认]**
- `verification` 工具组默认 `verification=False`，只注册 `verify_public_git_head` 且默认不开启。 **[源码已确认]**

---

## 6. 模型能自主决定什么，程序决定什么

| 行为 | 决定方 | 证据 |
|---|---|---|
| 是否调用工具、调哪个、参数 | 模型 | `create_agent` 标准 tool-calling；程序只做校验/拒绝 |
| 是否建立/修改 Plan | 模型（可选） | `tools/task.py::update_plan`；无强制计划节点 |
| 当前焦点/Focus | 模型可写；程序可从 Plan 推导 | `state.py::CurrentFocus`；`working_context.py::resolve_focus` |
| 是否委派 Worker、委派几条 | 模型 | `tools/delegation.py::delegate_task`；无数量上限 |
| 是否结束 | 模型“停止调用工具并输出文本” | `_resolve_after_segment` 把自然 END 转成 `COMPLETED` |
| 分段让出 | 程序 | `SegmentMiddleware`（轮次预算） |
| 上下文压缩 | 程序 | `GuardedSummarizationMiddleware` |
| 图核对（只读窗口） | 程序触发，模型执行 | `graph_sync.review_ready` + `ResponseRecovery` 限制工具面 |
| 暂停/取消/范围变更 | 程序（指令） | `CommandGuardMiddleware` |
| 最终状态落库 | 程序 | `_finalize` |

补充（直接回答“是否存在程序强制的规划/反思/验证/完成”）：
- **规划**：没有程序规划节点；`update_plan` 是可选工具，`WorkingContextMiddleware` 只从 Plan 推导 Focus。 **[源码已确认]**
- **反思**：没有独立的“任务反思”中间件；`ResponseRecovery` 只修复模型响应格式/截断，`Decision Memory` 只做历史选择与注入。 **[源码已确认]**
- **验证**：`verification` 工具组默认关闭；提示要求“工具成功/HTTP 200/退出码 0”只算 candidate，未发现程序侧独立验证门。 **[源码已确认 + 静态推断]**
- **完成**：由 Runner 的结构化前置条件强制（见规则 23），不由模型调用“结束工具”。 **[源码已确认]**

---

## 7. Plan / Focus / Graph / WorkSummary 的产生、更新与消费

### 7.1 Plan **[源码已确认，state.py]**

- 结构：`PlanStep{step_id, description, status(pending|in_progress|done|dropped|blocked), rationale, lead_id, kind(coverage|followup|mixed), lead_ids, done_when, resume_note, evidence_refs, completion_*}`；`coalesce_plan` 为整体替换 reducer。
- 写入：模型调用 `update_plan`（`expected_plan_revision` 乐观锁；只提交修改步骤）。
- 读取：`ContextBuilder._build_context_block` 注入“计划（revision）”文本；`WorkingContextMiddleware.resolve_focus` 从 `current_focus` 或 `in_progress` 步骤推导焦点。
- 投影：`_stream_once` 前后调用 `_project_plan_changes`，把 checkpoint 已提交的计划投影到数据库（供 UI/统计读取），**DB 不是计划真源**。

### 7.2 Focus

- `CurrentFocus{step_id, lead_id, intent, reason, return_to_step_id, source(explicit|plan_inferred)}`。
- 模型可通过 `update_plan` 的 `focus` 字段显式设置；否则 `resolve_focus` 依据计划的 `in_progress` 步骤推导。
- 消费：`assemble_working_context` 用它优先挑选 lead、weakness、历史证据（`Decision Memory` 的 focus 闭包）。

### 7.3 双图 **[源码已确认，domain/session_graph.py]**

数据结构：`SessionGraphRow.document = {"information_graph": {nodes, edges}, "attack_graph": {nodes, edges}}`，附 `revision/reviewed_seq/completed_rounds/reviewed_rounds/next_sync_round/missed_syncs`。

- 信息图节点 `Entity`（含 `entity_type` 等）、边 `Relation`（`relation_type/status`）。
- 攻击图节点 `AttackState`（`state_kind` 等）、边 `Attempt`（`outcome(success|negative|blocked|unknown)`）。
- 写入：`update_graph` 在一个事务里 `lock_graph` + `check_writer`（Run 必须 running、owner/generation/control_version/lease 全匹配）+ `expected_revision` + `request_id` 幂等回执；`temp_id` → `uuid5(request_id:temp_id)`；端点只能引用同图节点，Entity 不能作 Attempt 端点。
- 来源校验：`source_refs` 只能是 `artifact:<uuid>` / `operation:<uuid>`，必须属于当前 Session；artifact 必须存在、`availability=available`、非 secret。
- 读取：`get_graph` 直接读 document（脱敏）；`graph_overview/graph_query/read_shared_graph` 为只读分页/展开（`graph_read.py`：稳定排序、每类最多 4 条、4096 token 预算、`omitted` 提示）。
- 注入：`graph_context(toolbox, completed_model_message)` 按“完成的工具轮次”累计 `completed_rounds`；`due = completed_rounds >= next_sync_round` 时开 `review:<rounds>` 窗口并把 adaptive 快照放进 `working_view.shared_graph`；未 due 时只注入 revision/rounds 元信息。
- 呈现回执：`present_page` 在图事务中标记 `presented=True`；`finish_review` 关闭窗口（`closed/exhausted/no_structural_retry`）。

### 7.4 WorkSummary

`WorkSummary{objective, current_focus, key_findings, failed_approaches, unverified_hypotheses, open_questions, next_steps, source_message_range, source_message_ids, summary_text, previous_summary_text, structured_status, archive/summary artifact ids, summary_version}`。由压缩中间件写入，保留原文 artifact 指针；`source_message_ids[-64:]` 作为来源关联。

**来源链**：ToolMessage → `source_artifact_id`（工具写入的元数据）；压缩摘要 → `archive_artifact_id/summary_artifact_id` + `source_message_ids`；图节点 → `source_refs` 的 `artifact:<uuid>`/`operation:<uuid>`；finding/Attempt → operation/artifact 回执。四者不是同一份数据，靠 ID 关联。 **[源码已确认 + 静态推断]**

---

### 7.5 Main 改变探索方向的手段 **[源码已确认]**

- `update_plan`：改步骤/焦点/状态（可选，不强制）。
- `update_graph`：写入新的 Entity/Relation/Attempt，影响后续注入的快照与 Decision Memory。
- `load_skill` / `unload_skill`：换可用技能与指令上下文。
- `delegate_task` / `send_delegated_message` / `cancel_delegated_task`：开新 Worker、给运行中 Worker 改方向、终止跑偏 Worker。
- `search_* / read_* / browser_* / http_* / commands`：获取新证据，间接改变后续判断。
- **程序侧**：用户消息与 `sync_instruction_scope` 决定目标/约束/scope；`CommandGuard` 决定暂停/取消；Main 没有“修改 objective/goal”的工具，目标文本只来自用户输入与 Run 快照。

---

## 8. Pi Worker 与协作

### 8.1 调用链

```
Main tool_call: delegate_task
 → ToolDispatch 校验/控制版本
 → DelegationManager.delegate()（Session+Run 锁、authorization_snapshot、幂等 ID、附件交付）
 → A2AWorkerClient.submit (A2A 1.0 JSONRPC, return_immediately=True)
 → Worker HTTP /requests
 → Pi Agent 循环（`worker/src/pi-runtime.ts`）
 → 工具回调 → 控制端 /worker/tools（HMAC） → Operation → Executor
 → report_finding → 控制端 collaboration 表 → Main 下一次 abefore_model 注入
 → 终态任务 → Main get/wait → _project 校验 artifact/evidence → result
```

### 8.2 Main 如何创建 Worker 任务 **[源码已确认]**

`tools/delegation.py::delegate_task`：
- 参数：`objective`、`context_refs`（artifact UUID ≤16）、`background`、`completion_requirements`、`resume_from_delegation_id`、`attachment_ids`。
- `delegation_id = uuid5(parent_run_id, "agent-delegation:" + tool_call_id)`；`request_digest` 不一致→`IDEMPOTENCY_KEY_REUSED`。
- 事务内锁 Session + Run；要求 Run `ultra`/`running`、`control_version` 与租约匹配；唯一约束 + `on_conflict_do_nothing`。
- **程序不规定任务粒度**：`objective` 是自由文本，`completion_requirements`、`background` 可选；只限制 `context_refs` ≤16、附件必须属于当前 Session。 **[源码已确认，tools/delegation.py]**
- `authorization_snapshot` 固定：scope/policy/identity_id/owner_generation/control_version/tool_allowlist/executor_access。
- `handoff`（WorkerTaskPackage）：objective、context_refs、context_sources（仅 sha256 等不变元数据）、context_id、`evidence_access=session_read_v1`、`collaboration_access=collaboration_v1`、`graph_access=session_graph_read_v1`、`execution_access=pi_tools_v1`。
- 附件：先 `deliver_attachment` 到 Worker 工作区 `inputs/attachments/<id>/<sha>/<filename>`；回执校验失败→`state=failed`（“附件交付失败，未启动 Worker”）。
- 提交失败：400/422→`failed submission_rejected`；传输错误→`unknown`（`submission_uncertain`），**不自动重提**。

### 8.3 Worker 获得什么

- **初始信息**：任务包 JSON（objective/background/context_refs/completion_requirements）+ 全局图只读快照（≤8192 tokens，失败则 omitted）+ 附件路径。
- **不获得**：Main 的对话历史、Main 的计划、其他 Worker 的上下文。 **[源码已确认，handoff 无 messages 字段]**
- **工具**：Pi 原生 `read/bash/edit/write/grep/find`（全部经控制端回调）、`list_evidence/read_evidence/report_finding`、Skill 工具、图读工具；执行未授权时只有 `mock_observe`。
- **上下文隔离**：每个 Worker 独立 Node 任务、独立 `context_id`、独立工作目录；共享的是 Session 图/证据（只读）与 Executor 资源命名空间。

### 8.4 Worker 能否自主多步 / 改目标

- 能自主多步：Pi Agent 原生循环，`toolExecution:'sequential'`，直到自然停止或预算/取消。 **[源码已确认，pi-runtime.ts]**
- **上下文预算**：Pi `transformContext` 每次模型请求按 `inputWindow = context_window - max_tokens` 计算；有共享图时为 `0.9×inputWindow`，否则 `inputWindow-4000`；超出抛 `Pi context capacity exceeded`（不是程序压缩，Worker 端没有摘要中间件）。 **[源码已确认，pi-runtime.ts]**
- 不能改目标：system prompt 明确“只做领到的意图/委派”，且无 `delegate_task` 工具；可写回的手段只有 `report_finding` 与证据读取结果。 **[源码已确认，task-package.ts + 白名单]**

### 8.5 report_finding 如何到 Main **[源码已确认]**

1. Worker 调 `report_finding` → 控制端 `domain/collaboration.py::CollaborationService.record_finding`：HMAC 校验 + `context_id/task_id/worker_id` + allowlist；校验 `evidence_reads/output_refs` 必须是本 Worker 实际读/产出的 artifact；写 `DelegationCollaborationRow(direction=finding, verification=unverified_candidate, trust=untrusted_worker_context_not_instructions)`；返回 `event_id/sequence`。
2. Main 侧 `CollaborationMiddleware.abefore_model`：`reconcile_run` → `findings(after=cursor)`（最多 8 条）→ 每条转 `HumanMessage(id=worker-finding:<event>)` → 推进 `collaboration_cursor`（与图状态同一次 checkpoint 提交；失败可重放稳定 ID）。
3. **接收时点**：
   - Main **下一次模型调用之前**自动注入（`CollaborationMiddleware.abefore_model`）。
   - 若 Main 正在执行工具，需等当前工具返回；若 Run 处于 `WAITING_TOOL`，`jobs.probe_and_wake` 只按“后台 job 到达终态/资源变化”唤醒（未见 finding 触发的唤醒路径），因此 finding 要等到下一次真正发生模型请求时才进入上下文。
   - `wait_delegated_task` 的返回结构本身携带 `findings`（`findings_after` 游标），可在等待调用中直接看到已产生的中途成果。

### 8.6 Main 能否给运行中的 Worker 发新指令 **[源码已确认]**

- 可以：`send_delegated_message`。
- 机制：`CollaborationService.send` 要求 Worker 状态 `accepted/working/unknown`；`event_id=uuid5(run,"delegated-message:"+tool_call_id)`；payload 含 `sequence/message/context_sources/trust`；`reconcile_messages` 调 `/requests/<id>/messages/<mid>`；回执 `accepted/queued/consumed/delivery_unknown`；语义 `Pi_context_incorporated_not_model_compliance`。
- Worker 侧：`steeringInbox` 在 `message_end` 后 `admit`，用 `agent.steer(item)` 作为 user 消息注入；`consumed` 回执。**生效时点**：下一次模型回合（当前工具执行完成后）。

### 8.7 并发、隔离、失败与取消

- **并发**：每个委派一个 A2A task；未发现控制端并发上限，Worker 服务端也未设队列上限（HTTP 并发处理）。Executor 侧每会话资源 16、PTY 8。 **[源码已确认 + 静态推断]**
- **任务身份**：`delegation_id`（逻辑）+ A2A `task_id`/`context_id`（执行）；工具回调 HMAC 绑定四元组。
- **隔离**：独立工作目录、独立 operation 父节点（`pi.<tool>` aggregate + 子 `run_command`）、独立 evidence 读写记录。
- **失败/取消**：`cancel` 先持久化 `cancel_requested`，settle executor 资源，再 A2A cancel；未确认→`unknown (executor_cancel_unconfirmed)`；服务端墓碑→`cancelled`。`reconcile_inactive_parents` 周期处理父 Run 非 running 的残留委派。

### 8.8 Worker 如何进入 Kali Executor **[源码已确认，domain/worker_tools.py]**

Worker 的每个工具调用 → `WorkerToolService.handle`（HMAC `tools:v1:<requestId>:<taskId>:<workerId>:<contextId>`）→ 校验 A2A lookup/身份/allowlist → `OperationRegistry.prepare("pi.<tool>")` 父操作 + 子 `run_command` 操作 → `execution_submit` → Kali Executor。文件动作走路径监狱；`bash` 走 command；`skill_script` 只能执行技能包 `scripts/` 且解释器白名单。

### 8.9 Worker 历史续用 **[源码已确认]**

- `resume_from_delegation_id` 只接受**本 Session 内已完成、未取消、具有 context_id** 的委派；否则 `VALIDATION_FAILED`。
- 控制端不直接恢复 Pi 会话：它把该 ID 放进任务包；Worker `executor.ts` 用 `store.history(resume_from_delegation_id, session_id)` 读取来源任务已持久化的历史，作为新任务的初始 messages。
- 历史不可用/损坏/超限 → 任务 `failed`，summary 为 “Pi history unavailable, damaged, incomplete or oversized; context was not resumed”，不静默冷启动。
- 新任务仍有新的 `delegation_id/context_id`；历史只作为初值，不是同一个 A2A 任务的续传。

---

## 9. 上下文与“记忆”的四层区分

| 层 | 存放 | 内容 | 谁能读 |
|---|---|---|---|
| 模型上下文 | 每次请求临时组装 | system + 历史 messages + 工作视图 + 图投影 + 历史参考 + run_time | 仅当前模型调用 |
| 结构化状态 | PostgreSQL 业务表 | Session/Run/Plan 投影/Delegation/Operation/Job/Artifact 元数据/Graph document | 工具与程序 |
| Checkpoint | `AsyncPostgresSaver` | `AgentGraphState`（messages、plan、focus、work_summary、active_skills、cursor、segment 计数等） | 图恢复、Runner、Middleware |
| 原始数据 | Artifact/CAS | 完整工具输出、HTTP 原始响应、最终回复、压缩原文、Worker 结果 | 模型通过 `read_artifact` / `search_evidence` / `search_history` |

**不要把四层笼统称为“长期记忆”**：模型上下文是短期的、每轮重建的；Checkpoint 是图状态；业务表是结构化事实；Artifact 才是原始证据。

### 9.1 压缩后原文去哪

`persist_history` 写 Artifact（内容寻址），消息正文替换为指针；`work_summary.archive_artifact_id/summary_artifact_id` 记录来源；模型用 `read_artifact(artifact_id)` 取回。 **[源码已确认]**

### 9.2 模型如何重新找到历史

- `search_history`：跨 Run/事件的历史检索（`tools/history.py`）。
- `search_evidence`：在证据索引里检索（`tools/evidence.py`）。
- `read_artifact`：按 id 读原文/分页。
- `get_graph`：读当前图；`graph_query` 分页/展开。
- `Decision Memory` 每轮自动挑选“相关证据/既往尝试/未决项/条件差异”，作为 `host_history_reference` 注入（受 16KiB 与请求预算约束）。

### 9.3 Decision Memory 何时触发、检索什么 **[源码已确认]**

`build_blackboard`（`agent/decision_memory.py`）在**每个正式请求边界**（HistoryAssistanceMiddleware）执行：
- `REPEATABLE READ + READ ONLY` 事务读：Session scope、全部 operations、jobs、resources、artifacts 元数据（不读正文）。
- `verified_inputs`：`objective-<run>` 与 `command-<id>` 的 consumed 用户消息；`focus_freshness`。
- `select_memory` 纯选择：显式引用 + 当前 focus/step/lead/endpoint/identity + 声明来源闭包；不判等价、不生成行动。
- 输出 `DecisionBlackboard{snapshot, current_focus, relevant_evidence, previous_attempts, open_items, unresolved_results, condition_differences, evidence_references, retrieval_status}`。
- 排序：结构关联 > 最新变化 > 最新有证据操作 > unresolved > 时间。
- 复核：READ COMMITTED 再读 scope/policy/identity/auth_revision，变化→`StaleResponseError`；pausing/cancelling→`GraphRunAborted`。

### 9.4 图是自动注入还是模型主动查

两者都有：
- 程序按轮次/变更自动注入 adaptive 快照（`shared_graph`），并在 due 时开只读核对窗口。
- 模型可主动 `get_graph / graph_overview / graph_query / read_shared_graph`。
- 注入内容是**部分视图**（`overview` 固定提示“不是完整图”），完整历史需模型自己分页查询。
- **权限差异**：Main 有 `get_graph/update_graph/graph_overview/graph_query/read_shared_graph`；Worker 仅有 `graph_overview/graph_query/read_shared_graph` 三个只读工具（`graph_access=session_graph_read_v1`），无写图工具。证据侧 Main 有完整 `read_artifact/search_evidence/search_history`；Worker 只有 `list_evidence/read_evidence`，且 `report_finding` 的 `evidence_reads/output_refs` 会被来源校验。 **[源码已确认]**

### 9.5 Session / Run / Checkpoint 继承

- `thread_id = session.thread_id`，同一 Session 的所有 Run 共享一条 LangGraph 线程。
- 新 Run 的 `next_input_state` 复用同一 thread：保留 `previous_plan`、清空 segment 标记、messages 只放闭合消息 + 新目标；`restart_checkpoint_on_input` 时才闭合悬空 tool_call。
- 已 `completed` 的 Run 不能 resume，必须新输入创建下一阶段（`run_state.assert_resumable`）。

---

## 10. 工具与执行环境

### 10.1 Main 实际可调用工具（按 `tools/registry.py::build_tools`） **[源码已确认]**

- 附件：`list_attachments / read_attachment / search_attachment / materialize_attachment`（最后一个仅命令可用时）。
- 二进制：`binary_profile / binary_strings / binary_functions / binary_function / binary_references`。
- 浏览器：`list_test_identities / browser_login / navigate / snapshot / text / click / fill / press / screenshot / download`。
- 命令：`run_command / run_script / start_monitor`。
- 终端：`shell_open / shell_send / shell_read / shell_resize / shell_list / shell_close`。
- 文件：`list_files / read_file / write_file / edit_file / edit_file_batch / glob_files / search_files`。
- HTTP：`http_request / session_info`。
- 证据：`read_artifact / search_evidence / search_history`。
- 资源/作业：`list_jobs / wait_for_resources / get_execution_environment / set_execution_duty / list_execution_duties / cancel_execution_duty / list_execution_templates / get_execution_template / register_execution_template / run_execution_template / get_job / read_job_output / cancel_job / export_execution_output`。
- 知识：`search_methods / search_memory / propose_memory / record_memory_usage`（`blind_test` 关闭）。
- 图：`get_graph / update_graph / graph_overview / graph_query / read_shared_graph`。
- Skill：`search_skills / load_skill / unload_skill / read_skill_resource / run_skill_script`。
- 计划：`update_plan`。
- 委派（仅 Ultra）：`delegate_task / get_delegated_task / wait_delegated_task / cancel_delegated_task / send_delegated_message`。
- 验证：`verify_public_git_head`（默认不注册）。

### 10.2 调用如何到达 Kali **[源码已确认，tools/execution_dispatch.py]**

1. 能力预检：`require_capability`（未声明 `/execution/v1`→`dependency_unavailable`，**不回退本机执行**；版本不匹配拒绝；`execution_mode!=trusted`→`execution_disabled`）。
2. `assert_control_current`。
3. `OperationRegistry.prepare`：`operation_id` 由 `(run_id, tool_call_id)` 稳定派生；digest 相同→复用，不同→`OPERATION_CONFLICT`。
4. `sync_fence`（`ExecutionControlSync` expected_seq CAS，失败重试一次）。
5. `execution_submit` → Executor；传输不确定时按 `operation_id` 核对，**不重复提交**。
6. 观察状态写控制端只读投影。

### 10.3 Executor 层 **[源码已确认]**

- API：`POST /target-probe`、`POST /jobs`、`GET /jobs/{id}`、`GET /jobs/{id}/output`、`POST /jobs/{id}/cancel`、`GET /events`、`GET /artifacts/{job_id}/{name}`、浏览器会话 CRUD、`/execution/v1/{control,operations,resources,output,raw-output,events,environment}`。
- 台账（SQLite）：`jobs` + `operations` + `terminals` + `fence` + 预算 + `events`；`find_by_operation` 命中不同 digest→`OperationConflict`。
- 启动核对 `command_runtime.reconcile`：有合法 `completion.json`→导入；包装进程 alive→`running`；包装进程缺失但子进程 alive→`unknown`；都缺失→`unknown`；只有 `start.json`→`unknown`；无 `claim.lock` 且有 `spec_hash`（可证未执行）→重新 spawn；陈旧 claim→`unknown` 待人工。**不自动重跑未知任务**。
- 强制终止 `cancel`：确认窗口内无完成回执→`state=unknown`（不把“已请求”当“已停止”）。
- PTY：`terminals.py::TerminalRuntime`（`os.openpty/forkpty`、`TIOCSWINSZ`、`read_page`、`reconcile`）；非 POSIX 平台 `pty=unavailable`。
- HTTP：`http_sessions.py::HttpSessionRegistry` 按 `identity_id` 维护 `httpx.AsyncClient`；同身份 Cookie jar 共享、不同身份隔离；`protocol_hops` 里的 cookie 只给 HMAC `value_id`（等式比较，不是凭据复用）；`follow_redirects=False`，原始字节落工件，解码只按声明 charset 或 UTF-8，失败保留原始字节并报错。
- 浏览器：按身份会话（可保存/恢复），注入 scope guard（越界路由 `close(1008)`，最终 URL 越界标 `final_url_out_of_scope`）。

### 10.4 长任务/大输出

- 命令输出分片落盘，job 有 `pid/pid_start_ticks/boot_id` 校验；`read_job_output` 分页/游标；`export_execution_output` 导出工件。
- `run_script` 通过 Executor 执行脚本（解释器由 Executor 环境提供）；`run_command` 走命令运行时；两者与 PTY 共用资源配额。
- 文件传递：Main 的附件经 `materialize_attachment` 变为 Executor `input_files`；Worker 附件由控制端 `deliver_attachment` 先落到 Worker 工作区 `inputs/attachments/...`，Worker 只看到相对路径与校验元数据。 **[源码已确认]**
- HTTP 原始响应落 Artifact，模型只看到摘要 + `artifact_id`；正文超限可 `read_artifact` 分页。
- 后台 job 由 `jobs.get_job / wait_for_resources` 观察；`WaitSet` 决定 Run 何时 `WAITING_TOOL`。

### 10.5 是否存在统一 HTTP 流量记录

- rexak **只有按请求的工件**（`http_request` 的 request/response 原始字节 + `protocol_hops` 摘要）与 `session_info`（同身份 Cookie 列表）。 **[源码已确认]**
- 浏览器会话可通过 Executor `browser-sessions` CRUD 保存/恢复；其网络请求不进入任何统一索引，页面快照/下载作为工具结果或工件存在。 **[源码已确认]**
- **未发现**跨请求的统一流量索引/全文检索（类似 ARTEX `traffic_search`）的模块或调用路径；`search_evidence` 检索的是证据/工件索引，不是 HTTP 流量库。 **[源码已确认，检索 `src/agent_workbench` 未发现 traffic store]**

---

## 11. 长任务稳定性

| 机制 | 实现 | 触发/效果 |
|---|---|---|
| Run 租约 | `claim_run(owner, lease)` + heartbeat | 失去租约→`LeaseLostError`→`FAILED`；旧进程不能继续写 |
| 持久化 | PostgreSQL `runs/sessions/commands/agent_delegations/operations/jobs/artifacts/graph` | Runner 重启后按状态恢复 |
| Checkpoint | `AsyncPostgresSaver` + `state_schema_version=8` | 不兼容→`StateSchemaIncompatibleError` 拒绝恢复 |
| 中断闭合 | `finish_interrupted_checkpoint`（`agent/checkpoint_boundary.py`） | `aupdate_state(as_node=END)` 清除待执行节点；为悬空 tool_call 补 `status=error` 的 `interrupted-<call_id>` ToolMessage，说明“不会在新指令下自动重放，真实状态需查操作/任务台账” |
| 模型重试 | `ResponseRecoveryMiddleware` + `invoke_attempt` | 1+2 次；分类反馈；耗尽→`ModelResponseUnavailable`（保留 checkpoint） |
| 截断恢复 | `classify_response` + `max_tokens` 提升 | 连续两次 truncated 提前停 |
| 压缩失败 | `CompactionFailed` | 原 checkpoint 保持；Run→`RECOVERING` |
| 执行台账 | Executor SQLite + `reconcile` | 重启后导入完成回执/标 unknown；不自动重跑 |
| Worker 断连 | A2A `unknown` + `reconcile_inactive_parents` | 保留状态；父 Run 结束后取消残留 |
| 取消/暂停 | 指令 + `control_version` + 租约 | 工具结果返回前版本变化→不注入；执行资源逐项核对 |
| 人工干预 | `WAITING_USER` | 内容审核拒绝、模型拒绝、需用户补充信息；`NoProgressBlocked` 分支当前无 raise 点（仅保留捕获） |

**Runner 启动恢复的具体顺序**：`run_startup_recovery` → `recover_stale_runs`（仅 Ultra；`RUNNING` 且 `lease_until<now` → `RECOVERING`，清空 owner/lease，写 `lease_expired_on_startup` 事件）→ `reconcile_remote_jobs`（逐 job 对照 Executor 台账）→ `flag_orphan_artifacts`（元数据 available 但文件缺失→`orphaned`）。**不是直接重跑**：先核对远端副作用，再由后续流程决定继续/暂停/等用户。 **[源码已确认，recovery.py L72-125/L128/L343]**

**普通 Run 是否有自动持续接续**：没有。`_segment_should_continue` 只检查 pending command；`completed_round_budget` 的续段是“同一 Run 内的分段”，不是新 Run。自然 END 且满足 5.3 的条件即 `COMPLETED`；否则 `WAITING_TOOL`（等后台资源）或 `WAITING_USER`。 **[源码已确认]**

---

## 12. 已确认 / 静态推断 / 未确认

**已确认（可直接由源码证明）**
- create_agent 装配与 middleware 顺序、`PROMPT_VERSION=23`、`state_schema_version=8`。
- Runner 分段循环、`recursion_limit=60`、`_resolve_after_segment` 的完成条件。
- 压缩触发/保留/失败策略、图核对窗口、程序级规则表中的 1–22。
- 委派幂等、附件交付、A2A 端点、Worker 工具白名单与路径监狱、report_finding 注入时点、send 的 delivery 语义。
- Executor 台账状态、`reconcile` 分支、PTY 实现、HTTP 身份会话与 Cookie `value_id`、资源配额 16/8。
- 四层上下文的存放位置与读取工具。

**静态推断（由调用关系推导，未运行验证）**
- `context_text` 作为 system 消息的第二个 text block 的具体包装（`_compose_context` 返回值的使用方式）。
- Worker 服务端对并发任务无队列上限（仅见 Express `json` 128kb 限制与逐请求执行）。
- `run_time` 消息不会进入 checkpoint（代码注释与 override 逻辑支持，但未跑图验证）。
- `NoProgressBlocked` 分支不可达（全量检索无 raise 点，但动态注入/旧 checkpoint 可能触发）。

**尚未确认**
- 生产部署中 `EXECUTOR_EXECUTION_MODE` 是否实际为 `trusted`、Kali 是否声明 command/pty 能力（本次未连接真实 Executor）。
- 真实模型下 `segment_decision_rounds=4` 与 `context_trigger_ratio=0.6` 的实际行为（未调用模型）。
- Worker 进程重启时 A2A 任务墓碑与 `unknown` 的实际收敛时间（代码有 `reconcile`，未实测）。
- 旧 checkpoint 兼容中间件（`StageReportMiddleware/FinishGateMiddleware`）是否还会被真实加载（取决于线上 checkpoint 版本）。

---

## 13. 关键代码索引

| 主题 | 文件/符号 |
|---|---|
| Agent 装配 | `agent/factory.py::open_agent_runtime/build_agent_middleware` |
| 状态 | `agent/state.py::AgentGraphState/PlanStep/CurrentFocus/WorkSummary` |
| 提示 | `agent/prompts/system.py::SYSTEM_PROMPT`（`PROMPT_VERSION="23"`）、`contracts/graph_prompt.py` |
| Runner | `runtime/runner.py::_drive/_run_segments/_segment_input/_stream_graph_once/_resolve_after_segment/_classify_exception/_finalize` |
| 指令/状态机 | `runtime/commands.py`、`domain/run_state.py` |
| 分段 | `agent/middleware/segment.py` |
| 请求装配 | `agent/middleware/context_builder.py`、`agent/working_context.py` |
| 压缩 | `agent/middleware/compaction.py` |
| 工具派发 | `agent/middleware/tool_dispatch.py`、`tools/operation.py`、`tools/execution_dispatch.py` |
| 恢复 | `agent/middleware/response_recovery.py`、`models/invocation.py`、`runtime/recovery.py` |
| 图 | `domain/session_graph.py`、`domain/graph_sync.py`、`domain/graph_read.py` |
| 决策记忆 | `agent/decision_memory.py`、`domain/decision_memory.py` |
| 委派 | `tools/delegation.py`、`domain/agent_delegations.py`、`execution/a2a_worker.py` |
| Worker | `worker/src/pi-runtime.ts`、`task-package.ts`、`remote-tools.ts`、`collaboration.ts`、`executor.ts`、`store.ts` |
| Worker 工具回调 | `domain/worker_tools.py`、`domain/collaboration.py` |
| Executor | `executor/src/workbench_executor/{api,execution_api,ledger,command_runtime,terminals,http_sessions,browser,processes}.py` |
| 工具注册 | `tools/registry.py`、`tools/{http,files,commands,terminals,jobs,evidence,session_graph,delegation,...}.py` |
