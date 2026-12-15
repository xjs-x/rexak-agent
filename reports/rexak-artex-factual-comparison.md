# rexak-agent / ARTEX 技术事实对照（不含评价）

> 依据：两个仓库的**当前工作树**源码（rexak `C:\xjs\rexak-agent`，Git HEAD `94bd7317` + 558 项未提交变更；ARTEX `D:\ARTEX`，HEAD `a9d11cb`）。
> 标记：**[确认]** 源码可直接证明；**[推断]** 由调用关系推导、未运行验证；**[未确认]** 现有材料无法可靠确定。
> 本文只做事实并列，不判断优劣、不提出替换/删除/优先级/重构建议。

---

## 0. 总览表

| 维度 | rexak-agent 当前实现 | ARTEX 当前实现 |
|---|---|---|
| Agent 角色与数量 | Main（LangGraph 图）+ 若干 Pi Worker（每个委派一个独立 Node 任务）+ Kali Executor（无模型） | Main Agent + 1 个 Planner（每任务）+ 每任务 Worker 池（默认 3，每意图一个 goroutine）+ 目标分解器；另有 `auto`、`pentest`、`retester`、`reporter` 与自定义 agents |
| 决策控制权 | 模型决定工具/计划/委派/结束；程序决定分段、压缩、图核对窗口、暂停取消、终态落库 | Planner 自主产生意图；Main 可按人工指令直接 `add_intent`；Worker 只执行单条意图、不产生新方向；Engine 决定领取/池/预算/结算；`pentest` 路径由单个对话 agent 自行规划执行 |
| 规划触发方式 | 模型自主调用 `update_plan`（可选）；无程序强制规划 | Planner 事件驱动（worker done/finding/hint/goal/resume/心跳 + debounce）；目标未达成且无 open/running 意图时 prompt 要求至少 1 条 |
| Worker 创建与调度 | 模型 `delegate_task` → A2A 提交 → Pi 任务；无控端并发/深度上限；Worker 不能委派 | Planner `add_intent` 写 frontier → workerLoop CAS `ClaimIntent`；任务级并发槽 + FIFO 队列；每任务 worker 池默认 3 |
| Worker 中途通信 | `send_delegated_message` → `/messages/<mid>` → Pi `agent.steer`，下一回合生效；`report_finding` 在 Main 下次 `abefore_model` 注入 | `steer_work` → steerBox → `PreToolUse` 阻塞当前工具调用并交回模型；paused 意图可 `ExecuteWithMessage` 追加 user turn；Main 对话本身忙碌时 409 |
| 上下文隔离 | 每 Worker 独立 context_id/工作目录；不继承 Main 历史/计划；共享只读图与证据 | 每 Worker 独立 agentcore.Session/工作目录；system 只含意图 + 全局态势；共享 DB 图/资产 |
| 历史证据检索 | `read_artifact/search_evidence/search_history` + Decision Memory 自动挑选（16KiB 预算）+ 图查询 | `node_detail/list_facts(分页)/list_findings/get_worker_trace/search_all_worker_traces/expand_digest/traffic_*`；无自动“决策记忆”注入 |
| 上下文压缩 | 程序强制：0.6×allowed 触发、保留下限 20000、先归档原文再摘要、失败保 checkpoint | SDK MicroCompact/AutoCompact/Reactive（非破坏 boundary）+ 冷节点 digest（后台）+ 可选 noa |
| 图与共享记忆 | 双图（信息图 Entity/Relation；攻击图 AttackState/Attempt）+ 版本化 `update_graph` + 只读核对窗口 | 单一探索图（nodes: goal/intent/fact/finding/hint/digest + edges）+ 资产库；写入即 DB 事务，无 revision 乐观锁 |
| 工具执行 | 控端工具 → OperationRegistry（operation_id 幂等）→ Executor HTTP；Worker 工具回调 HMAC → 同一 Executor | 进程内工具（SDK + 领域 + host）；Bash 直执行；无 operation 台账/幂等层 |
| HTTP 流量管理 | 按请求：原始 req/resp 落 Artifact + 身份 Cookie jar；无统一流量库/全文检索 | 记录型 MITM 代理 → SQLite exchanges + FTS5 + blob + 归档；`traffic_search/get/blob`；finding 证据快照 |
| 长进程与交互终端 | Executor `TerminalRuntime`（forkpty/TIOCSWINSZ，POSIX）；`shell_open/send/read/resize/list/close`；命令 job 分片输出 | SDK Bash 后台任务（TaskOutput/Stop/List/Monitor）；`ShellSessionTools` 按 agent `interactive_shell` 条件追加（迁移默认对 planner/worker/mainagent/auto 开启） |
| Checkpoint 与恢复 | LangGraph `AsyncPostgresSaver`（state v8）+ Run 租约/心跳 + Executor SQLite 台账 reconcile | 无 LangGraph；PG 业务状态 + transcript JSONL Resume；重启 running→open；无工具级台账 |
| 错误处理 | ResponseRecovery（1+2 次、分类反馈）、模型超时、压缩失败、执行 unknown、StaleResponse、租约丢失 | worker model_error 有限重跑、LLM 链仅 quota 轮换、max_tokens 恢复、Reactive 压缩、意图 blocked/exhausted、intercept ask |
| 任务完成判断 | 自然 END + 无 yield/悬空工具/未决 job/未结算 operation → `COMPLETED(MODEL_FINISHED)` | 有 goal 时最后一个 `prove_goal` met → done；无 open goal 的 goalless 分支在 frontier 抽干后 CAS done；Worker 结束只代表本意图 done |

---

## 1. Agent 角色与数量

| | rexak-agent | ARTEX |
|---|---|---|
| 角色 | Main（唯一对话入口）、Pi Worker（每条委派一个）、Executor（无模型） | Main Agent、Planner、Worker、目标分解器；另有 `auto` 平台助手、`pentest` 单人渗透、`retester` 复测、`reporter` 报告、自定义 agents |
| 数量 | Worker 数量由模型决定（每次 `delegate_task` 一个）；无显式上限 | 每任务 1 Planner；Worker 池默认 3（`Manager.Workers()`，设置键 `workers`）；每意图一个 run；对话型 agent 每条会话一个 run |
| 生命周期 | Worker 任务由 A2A 管理，可 cancel/settle；Main 跨 Run 持久 | Planner/Worker 随任务 Engine 协程存活；Worker run 结束即 detach |

**证据**
- `src/agent_workbench/agent/factory.py::open_agent_runtime`（Main 单图）。
- `src/agent_workbench/tools/delegation.py::delegate_task`、`execution/a2a_worker.py`（每委派一个 A2A task）。
- `D:\ARTEX\server\engine.go::Run`（1 plannerLoop + N workerLoop）；`server/manager.go::Workers`（默认 3）；`db/db.go` L191-214（goals/planner/mainagent/worker/auto/pentest 内置 agent）。
- `D:\ARTEX\agent\goals.go::DecomposeGoals`（第 0 轮一次性分解器）。

---

## 2. 决策控制权

| 决策 | rexak-agent | ARTEX |
|---|---|---|
| 是否规划 | 模型可选调用 `update_plan`；程序不强制 | 目标未达成且无 open/running 意图时，Planner 本轮必须产出；其余情况 0 意图需理由 |
| 是否委派/派意图 | 模型 `delegate_task` | Planner `add_intent`；Engine `claimNext` 决定谁领 |
| 是否继续深入 | 模型自主（工具循环） | Worker 只能执行领到的意图；深入需新意图 |
| 是否结束 | 模型停止工具调用并输出文本；Runner 判定 | 最后一个 goal `prove_goal` met；无 open goal 时 frontier 抽干；超时终局轮判定 |
| 干预 | 用户指令（pause/cancel/scope/message）；程序分段/压缩/图核对 | 用户 pause/cancel/kill/steer；Guard/intercept 审批；任务 deadline |

**证据**
- rexak：`agent/prompts/system.py`（“自主决定何时完成”）；`runtime/runner.py::_resolve_after_segment`。
- ARTEX：`agent/planner.go`（plannerDefaultTmpl 硬底线）；`server/engine.go::plannerLoop`（met→done / goalless 抽干→done）；`server/engine_timeout.go`（超时终局轮）；`agent/tools_insert.go::prove_goal`。

---

## 3. 规划触发方式

| | rexak-agent | ARTEX |
|---|---|---|
| 触发源 | 模型自身判断（无事件驱动规划节点） | worker done / finding / hint / goal 增删改 / cancel / resume / kill / 心跳 timer；debounce 合并 |
| 输入 | 模型上下文中的目标/约束/计划/焦点/态势 | `renderTriggers` + `graphOverviewData` 拼入 user 消息 |
| 输出 | `update_plan`（局部步骤，`expected_plan_revision`） | `add_intent`（批量 ≤4，summary/asset_ids/parent_ids） + `prove_goal/goal_met` |
| 空轮处理 | 无强制；分段预算到点让出 | 目标未达成且无 open/running 意图→prompt 要求至少 1 条；0 意图需理由 |

**证据**
- rexak：`tools/task.py::update_plan`；`agent/middleware/working_context.py`（focus 推导）。
- ARTEX：`server/engine.go::plannerLoop`（timer+notify+debounce）；`agent/planner.go::Plan`（L438-473）；`agent/tools_insert.go::add_intent`。

---

## 4. Worker 创建与调度

| | rexak-agent | ARTEX |
|---|---|---|
| 创建 | `delegate_task` 工具 → `DelegationManager.delegate` → A2A `return_immediately` | `add_intent` 写 node → `Frontier(20)` → `ClaimIntent` CAS `open→running` |
| 调度单位 | 每条委派一个 Node 任务，独立 HTTP 请求 | 每条意图一个 goroutine run，占 worker pool slot |
| 并发限制 | 未发现控制端/Worker 端数量上限；Executor 每会话 16 资源/8 PTY | 每任务 worker 池默认 3；任务级并发槽 + FIFO（`task_concurrency_limit`）；queued/paused/terminal 不占槽，删除中保留槽 |
| 身份 | `delegation_id`（uuid5）+ A2A task_id/context_id | `intentID`（节点 id）+ `explorationID`（exp<id>-worker-i<intentID>） |
| 幂等 | `tool_call_id` → delegation_id；digest 冲突拒绝；提交 `unknown` 不自动重提 | `ClaimIntent` CAS；无请求级幂等 |

**证据**
- rexak：`tools/delegation.py`；`domain/agent_delegations.py::DelegationManager.delegate`；`executor/.../settings.py`（16/8）。
- ARTEX：`server/engine.go::claimNext` L1237；`agent/worker.go::Execute` L349；`server/manager.go::Workers`；`server/goals.go::admitTask`。

---

## 5. Worker 中途通信

| | rexak-agent | ARTEX |
|---|---|---|
| Main→Worker | `send_delegated_message` → `/requests/<id>/messages/<mid>` → Pi `steeringInbox` → `agent.steer`（下一回合） | `steer_work` → `steerBox` → `PreToolUse` drain，**阻塞当前工具调用**并交回模型 |
| Worker→Main | `report_finding`（HMAC + 来源校验）→ collaboration 表 → Main 下次 `abefore_model` 注入（≤8 条/次） | `report_finding` 写 finding 节点 → `NotifyFinding` → planner 下一轮 triggers |
| 生效时点 | Worker 当前工具结束后的下一次模型回合；Main 下一次模型请求前 | Worker 下一次工具调用前；Planner 下一轮（debounce 后） |
| 断线/未知 | A2A `unknown`；消息 `delivery_unknown`；父 Run 结束时 `reconcile_inactive_parents` | 无跨进程消息投递；人工消息仅对 paused intent 以 `workerChatMarker` 注入；意图状态机 + transcript 续跑 |

**证据**
- rexak：`domain/collaboration.py::CollaborationService.send/record_finding`；`agent/middleware/collaboration.py`；`worker/src/collaboration.ts`（steeringInbox）。
- ARTEX：`server/engine.go::SteerWork` L493、`steerHooks` L531；`agent/tools_insert.go::steer_work/report_finding`；`engine.go::runIntent`（NotifyDone）。

---

## 6. 上下文隔离

| | rexak-agent | ARTEX |
|---|---|---|
| 隔离单位 | 每个委派独立 `context_id`、独立工作目录、独立 A2A 任务 | 每个意图独立 `agentcore.Session`、独立工作目录 |
| 不继承 | Main 对话历史、Main 计划、其他 Worker 上下文 | 父/其他 Worker 的对话历史 |
| 共享 | Session 图（只读）、证据（只读）、Executor 资源命名空间 | 探索图（读写）、资产库、traffic 库、任务范围 |
| 初始化 | 任务包（objective/background/context_refs/completion_requirements）+ 图快照（≤8192）+ 附件 | system（意图 payload + 资产 JSON + 全局态势）+ 启动 user 消息 |

**证据**
- rexak：`domain/agent_delegations.py`（handoff）；`worker/src/task-package.ts`；`worker/src/pi-runtime.ts::transformContext`。
- ARTEX：`agent/worker.go`（workerSystem/renderIntentTask/renderWorkerGraphOverview）。

---

## 7. 历史证据检索

| | rexak-agent | ARTEX |
|---|---|---|
| 自动注入 | Decision Memory 每请求挑选 relevant_evidence/previous_attempts/open_items/condition_differences（16KiB 上限） | Planner 每轮注入 graphOverview + triggers；Worker 启动注入全局态势 |
| 主动检索 | `read_artifact`（原文/分页）、`search_evidence`、`search_history`、`get_graph`、`graph_query` | `list_facts`（游标分页）、`node_detail`、`list_findings`、`expand_digest`、`get_worker_trace`、`search_all_worker_traces`、`traffic_search/get/blob` |
| 原始数据 | Artifact/CAS（工具输出、HTTP 原始字节、压缩原文、Worker 结果） | transcript JSONL、cmd-out 溢出文件、traffic blob、digest 节点 |
| 关联方式 | artifact_id / operation_id / finding source_refs | node payload（detail/evidence/confidence）、edges、finding traffic_refs 快照 |

**证据**
- rexak：`agent/decision_memory.py`；`tools/evidence.py`；`tools/history.py`；`evidence/artifacts.py`。
- ARTEX：`agent/tools_insert.go`（list_facts/node_detail/expand_digest/get_worker_trace）；`traffic/traffic.go`。

---

## 8. 上下文压缩

| | rexak-agent | ARTEX |
|---|---|---|
| 触发 | `tokens ≥ trigger_tokens`，`trigger_tokens=allowed*0.6`，`allowed=max_input_tokens*(1-safety)`；发送前预算 `allowed=(context_limit-output_limit)*(1-safety)` 再与 `max_input_tokens` 取 min | Micro：`effective*0.6`；Auto：`effective-buffer`（50k/30k/13k）或预测式 `maxTurnGrowth`；Reactive：413 一次 |
| 保留 | `keep=min(20000, allowed*0.3)` | Micro 保留最近 5 条工具结果；Auto 摘要 head、boundary 之后保留 |
| 破坏性 | 是：`RemoveMessage(REMOVE_ALL)` + 摘要替换；原文先归档 | 否：完整消息数组保留，仅 boundary 后发给模型 |
| 失败 | 仍可放下→不压缩；放不下→`CompactionFailed`，checkpoint 保持 | 连续失败上限 3；413 只重试一次 |
| 其他 | 历史辅助 16KiB 预筛 | 冷节点 digest（≥20/≥8，后台 5min、cooldown 60s）；noa 实验接管 |

**证据**
- rexak：`agent/middleware/compaction.py` L43-110；`models/context_budget.py`；`runtime/recovery.py::persist_history`。
- ARTEX：`norma/compaction/compaction.go` L92-119；`agent/compaction.go`；`agent/coldgraph.go`；`agent/noa.go`。

---

## 9. 图与共享记忆

| | rexak-agent | ARTEX |
|---|---|---|
| 图数量/类型 | 双图：信息图（Entity/Relation）、攻击图（AttackState/Attempt） | 单探索图：goal/intent/fact/finding/hint/digest + 5 类边 |
| 写入 | `update_graph` 事务：Session 锁 + Run/租约/control_version 校验 + `expected_revision` + request_id 回执 | `insert_assets/record_fact/report_finding/add_intent/prove_goal/add_hint` 直接 DB 写 |
| 版本/幂等 | revision 乐观锁；`request_id` 回执；temp_id→uuid5 | 无 revision；节点/边由 DB 唯一约束与业务逻辑维护 |
| 读取 | `get_graph`、`graph_overview`、`graph_query`（分页/expand/hops≤4）、`read_shared_graph` | `graph_overview`、`list_facts`、`node_detail`、`expand_digest`、`list_findings` |
| 注入 | 程序按轮次/变更注入 adaptive 快照；due 时强制只读核对窗口 | 每次 Planner/Worker 启动拼入态势；无强制核对窗口 |
| 共享范围 | Session 内 Main/Worker 只读；写仅 Main（Worker 无写图工具） | 任务内 Planner/Worker 均可写；跨任务继承只读 |

**证据**
- rexak：`domain/session_graph.py`；`domain/graph_sync.py`；`domain/graph_read.py`；`agent/middleware/response_recovery.py`（review 限制）。
- ARTEX：`db/schema.sql` L170-260；`agent/tools.go`（graphOverview/addIntent/recordFact/reportFinding）；`agent/tools_insert.go`。

---

## 10. 工具执行

| | rexak-agent | ARTEX |
|---|---|---|
| 注册 | `tools/registry.py::build_tools` 按 `ToolSelection` 裁剪 | 领域工具 + SDK DefaultTools + skills/MCP/host；DB `tools` 表最终过滤 |
| 派发 | ToolDispatch（校验/控制版本/所有权）→ `OperationRegistry` → `execution_submit` | SDK 工具直接执行（进程内）；Guard PreToolUse → intercept |
| 身份/幂等 | `(run_id, tool_call_id)` → operation_id；digest 冲突拒绝；传输不确定按 id 核对 | 无 operation_id/回执；Bash 直接跑 |
| 参数校验 | JSON 解析 + update_plan 字段白名单 + schema 由模型 API/工具层校验 | 工具 schema（JSON Schema）校验；intercept 审查参数 |
| 环境 | Kali Executor（HTTP），不回退本机 | ARTEX 服务所在主机（代码内直接执行）；无 Executor 隔离层 |
| 权限 | scope policy（URL 越界拒绝；Executor 二次校验） | PermissionMode=Bypass + DB intercept 规则/LLM 裁判/人工审批；RoE 已移除 |

**证据**
- rexak：`agent/middleware/tool_dispatch.py`；`tools/operation.py`；`tools/execution_dispatch.py`；`domain/scope.py`。
- ARTEX：`agent/assembly.go`；`server/assembly.go`（ToolResolve）；`guard/guard.go` L57-110；`intercept/*`；`norma/permission`。

---

## 11. HTTP 流量管理

| | rexak-agent | ARTEX |
|---|---|---|
| 记录方式 | 每次 `http_request`：原始请求/响应字节落 Artifact；`protocol_hops` 摘要 | MITM 记录代理全量落 SQLite（exchanges/bodies/blob） |
| 索引/检索 | 证据索引（`search_evidence`）；**无** HTTP 流量库 | FTS5 trigram + host/URL/status/长度过滤 + 分页 + blob range |
| 会话状态 | 按 `identity_id` 的 httpx Cookie jar（同身份共享、跨身份隔离）；Cookie 仅 HMAC `value_id` | 代理按 host 记录；无身份级 Cookie 会话抽象 |
| 证据绑定 | finding 来源校验 artifact/operation；无流量快照表 | `traffic_refs` + 不可变 `traffic_evidence_snapshots` + `evidence_version` |
| 归档/删除 | 工件随 Session；无流量归档 | 按 host 树 journal 删除/归档；启动恢复半完成删除 |

**证据**
- rexak：`tools/http.py`；`executor/.../http_sessions.py` L107-170；`evidence/artifacts.py`。
- ARTEX：`traffic/traffic.go` L40-134、L436、L766；`db/schema.sql`（findings/traffic_evidence_snapshots）；`agent/tools.go::report_finding`。

---

## 12. 长进程与交互终端

| | rexak-agent | ARTEX |
|---|---|---|
| 后台命令 | Executor job：`POST /jobs`、`GET /jobs/{id}/output`、cancel；控制端 `get_job/read_job_output/cancel_job` | SDK Bash 后台任务：`TaskOutput/TaskStop/TaskList/Monitor` |
| 交互终端 | `shell_open/send/read/resize/list/close` → Executor PTY（forkpty、TIOCSWINSZ、quiet/grace、输出页） | Norma `ShellSessionTools` 提供同族工具；ARTEX 在 `agent.interactive_shell=true` 且未设 `AGENT_CORE_DISABLE_INTERACTIVE_SHELL` 时追加，迁移默认对 planner/worker/mainagent/auto 开启 |
| 长任务观察 | WaitSet + `wait_for_resources`；Run 进入 `WAITING_TOOL` | Worker run `MaxDuration`；任务 deadline；意图 exhausted |
| PTY 平台 | 仅 POSIX；Windows 报 `pty=unavailable` | 仅 POSIX（`pty_unix.go`）；ARTEX 通过 `ShellSessionTools` 条件启用，Windows 路径未接入 |

**证据**
- rexak：`executor/.../terminals.py` L93-302、L1004；`tools/terminals.py`；`runtime/jobs.py`。
- ARTEX：`norma/tool/shell_tools.go` L13-20（opt-in）；`norma/tool/pty_unix.go`；`norma/tool/task*.go`。

---

## 13. Checkpoint 与恢复

| | rexak-agent | ARTEX |
|---|---|---|
| 图状态 | `AsyncPostgresSaver`，thread_id=session.thread_id，state v8 | 无 LangGraph checkpoint；探索图/资产图存 PG 业务表 |
| 对话状态 | checkpoint messages + `AsyncPostgresStore` | transcript JSONL（每 session 文件）+ PG 业务表 |
| 运行状态 | Run 状态机 + owner_generation + 租约/心跳 | tasks/intent 状态 + Engine 协程 + inflight 计数 |
| 重启恢复 | 重新 claim；`finish_interrupted_checkpoint` 补 `interrupted-*` ToolMessage；`reconcile` 执行台账 | `LoadExisting` + `ResetRunningIntents(running→open)` + worker transcript `Resume`；planner 不 Resume |
| 崩溃语义 | `RECOVERING`/`WAITING_USER` 显式；不把中断当失败/阴性 | running→open 重领；无工具级 unknown 判定 |

**证据**
- rexak：`agent/factory.py`（saver/store）；`runtime/runner.py::_segment_input` L1227；`runtime/recovery.py`；`executor/.../command_runtime.py` reconcile。
- ARTEX：`server/server.go` L264-294；`server/manager.go::LoadExisting`；`agent/worker.go` L505-513；`norma/transcript`。

---

## 14. 错误处理

| 场景 | rexak-agent | ARTEX |
|---|---|---|
| 模型响应无效/截断 | ResponseRecovery 分类反馈，1+2 次；连续 truncated 提前停；耗尽 `ModelResponseUnavailable`（保留 checkpoint） | harness `max_tokens` 续写/抬额策略（ARTEX 未启用 `EscalateMaxTokens`）；prompt-too-long Reactive 一次；仍失败 `ReasonPromptTooLong` |
| 模型拒绝/内容审核 | `WAITING_USER`，不自动重试 | 无专门路径（LLM 错误→worker blocked 或重跑） |
| 模型超时 | 总时限 `model_request_max_seconds`（默认 1800s）+ 流式空闲 `binding.request_timeout_seconds` → `ModelRequestTimeout` → RECOVERING | 由 LLM/provider 超时与 run MaxDuration 处理 |
| 工具执行不确定 | operation `unknown`；`execution_certainty` 标注；不重复提交 | 无 operation 台账；Bash 中断后只能重跑/人工判断 |
| 执行资源丢失 | Executor `reconcile`：`unknown` 保留，不自动重跑 | 任务重启：intent open 重领 |
| Worker 崩溃 | A2A `unknown` + `reconcile_inactive_parents` | intent 落 blocked/exhausted/stopped/open；transcript 续跑 |
| 取消/暂停 | `control_version` 失效拒绝 + 工具不执行 + 资源逐项核对 | 命名 cause + `ControlWork` 等待 done/超时；任务 ctx cancel |
| 人工介入 | `WAITING_USER`（内容审核/模型拒绝/补充信息） | intercept `ask` 挂起审批；pause/cancel 人工 |

**证据**
- rexak：`agent/middleware/response_recovery.py`；`runtime/runner.py::_classify_exception` L1867；`executor/.../ledger.py`。
- ARTEX：`norma/harness/query.go` L366-580；`server/engine.go::runIntent`；`server/task_llm.go`；`intercept/intercept.go`。

---

## 15. 任务完成判断

| | rexak-agent | ARTEX |
|---|---|---|
| 触发 | 图自然 END 且通过 `_resolve_after_segment` 全部前置条件 | 有 goal：最后一个 `prove_goal` met；无 open goal：frontier 抽干后 CAS done |
| 超时终局 | 无任务总时长上限；模型请求/执行有单次边界 | deadline 协调器跑一轮终局 Planner：met→done，否则 `timeout` |
| 程序强制条件 | 无 yield、最后 AI 无 tool_calls 且正文非空、无 unresolved ToolMessage、无 pending command、无 pending job/wait set、无未结算 operation/finite resource | Planner 调用 `prove_goal/goal_met`；Engine 见 met 即 done；或 goalless 分支的空 frontier 条件 |
| 未完成时 | `WAITING_TOOL`（有后台资源） / `WAITING_USER` / `RECOVERING` | 任务保持 running；worker 继续领意图；timeout 收尾→exhausted |
| 中断语义 | `failed` 明确“不能当阴性安全结论”；`completed` 只表示本阶段正常结束 | 无“failed 不能当阴性”提示；goal 未 met 且非 goalless 时任务不会 done |

**证据**
- rexak：`runtime/runner.py::_resolve_after_segment` L1522、`_finalize` L2011；`domain/run_state.py`。
- ARTEX：`agent/tools_insert.go::prove_goal`；`server/engine.go::plannerLoop`（met→SetTaskStatus）；`server/goals.go`。

---

## 16. 事实边界与未确认项

**双方代码都能直接证明的差异**：上表 15 个维度。

**需要标注的未确认**
- rexak：生产 Executor 是否 `execution_mode=trusted`、是否声明 command/pty；旧 checkpoint 是否加载兼容中间件；`NoProgressBlocked` 是否动态可达。
- ARTEX：生产 `workers`/`task_concurrency_limit` 实际值；`intercept` 是否启用 LLM 裁判；`noa` 是否开启；Planner 不 Resume 是否符合预期（代码无调用，未运行验证）。
- 两者均未在本次审计中调用真实模型或执行真实靶场，因此“压缩效果”“并发表现”“恢复收敛时间”等运行行为不在本文事实范围内。
