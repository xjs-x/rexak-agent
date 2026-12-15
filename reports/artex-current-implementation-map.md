# ARTEX 当前实现地图（源码审计，只读）

> 审计对象：`D:\ARTEX` 工作树。Git：`HEAD=a9d11cb`（2026-10-10，merge PR #4: restore norma v0.4.3）。仓库无 `AGENTS.md`；`docs/` 仅 `漏洞流量证据.md`，另有 `README.md`、`CHANGELOG.md`。本文以源码为准，README 只作对照。
> 标记约定：**[源码已确认]**＝文件/符号可直接证明；**[静态推断]**＝由调用关系推导、未运行验证；**[尚未确认]**＝现有材料无法可靠确定。
> 本文只记录 ARTEX 业务代码实际启用的能力，不把 Norma 框架“支持”当作 ARTEX“启用”。不含评价与建议。

---

## 0. 一句话概括

ARTEX 是「单进程 Go 服务 + PostgreSQL + 记录型 MITM 代理」的多 Agent 渗透系统：**Planner 事件驱动地产生“意图（intent）”，Worker 池并发领取单条意图执行并写回探索图，Main Agent 作为人类接口做观察、操舵与有限写回（资产/事实/漏洞/范围）**。所有 Agent 共用 Norma SDK 的 `agentcore.Session + harness.Query` 循环；上下文管理用「MicroCompact/AutoCompact/Reactive + 冷节点 digest」；没有进程级 Worker 服务、没有 A2A、没有 LangGraph checkpoint。

---

## 1. 代码地图与运行形态

| 模块 | 文件规模 | 职责 |
|---|---|---|
| `agent/` | 52 Go 文件 | MainAgent、Planner、Worker、ToolSet、goal 分解、compaction、noa、prompt |
| `server/` | 103 | Engine（planner/worker 协程、池、任务控制）、Manager（任务/Agent/LLM）、orchestration（跨任务工具）、scheduler（P3 触发）、HTTP API、conversations |
| `db/` | 96 | PostgreSQL schema 与 store（exploration_nodes/edges、assets、findings、tasks…） |
| `norma/` | 206 | 通用 Agent SDK：agentcore、harness、compaction、transcript、skill、mcp、tool、permission、noa |
| `traffic/` | 10 | go-mitmproxy 记录代理 + SQLite 索引 + blob + FTS5 + 归档 |
| `intercept/` + `guard/` | 7 + 2 | 工具调用拦截规则、LLM 裁判、人工审批、审计 |
| `sidequestion/` | 6 | 基于运行快照的旁路问答（无工具） |
| `llmpool/`、`llmrec/`、`notify/`、`report/`、`enrich/`、`mcphttp/` | 共 ~40 | LLM 池/记录、通知、报告、资产富化、MCP HTTP |

**[源码已确认]** `server` 单进程内：`Engine.Run(ctx, task)` 为每个任务启动 1 个 `plannerLoop` + N 个 `workerLoop`（N=`Manager.Workers()`，默认 3，设置键 `workers`）+ 1 个 deadline 协调器（`engine.go::Run/registerTaskRoutines`）。

---

## 2. 三类 Agent 的职责与边界

### 2.1 Main Agent **[源码已确认，agent/mainagent.go]**

- 定位（注释 L23-27 附近）：人类接口的**编排者**；观察（read tools）+ 操舵（`add_hint` → planner、`add_intent` → frontier），并可用 `insert_assets/record_fact/report_finding/add_task_scope/add_company_scope/set_goals/set_constraints` 做有限写回；**不运行自主意图生成循环**（那是 Planner 的职责）。Main 的 `DefaultTools` 也含 Bash 等执行工具。
- System prompt（DB 可编辑模板 + 代码固定尾部）：观察 `graph_overview/list_findings/list_facts/list_assets/get_worker_output`；操舵 `add_hint` / `add_intent`（priority 8–10，会唤醒已完成任务）/ `steer_work` / `set_goals` / `set_constraints`；目标全达成时先反问是否登记新目标。
- 工具：`MainAgentTools` + SDK `DefaultTools`（Read/Write/Edit/MultiEdit/LS/Glob/Grep/Bash）；覆盖度关闭时剔除 `add_task_scope/list_untested_assets`；`AugmentTools(ctx,"mainagent",base)` 注入 skills/MCP/host tools。`MainAgentTools` 实际包含：`graph_overview/list_findings/list_facts/node_detail/expand_digest/get_worker_output/get_worker_trace/search_all_worker_traces/add_hint/add_intent/steer_work/set_goals/set_constraints/insert_assets/add_company_scope/list_assets/report_finding/record_fact/add_task_scope/list_untested_assets`。 **[源码已确认，tools_insert.go]**
- 执行：每回合新建 `agentcore.Session`，`Resume(transcript session id)` 恢复历史；`PermissionMode=ModeBypass`；`WebFetch` 走记录代理；`BashEnv` 注入代理与 CA；`WorkingDir=tasks/<taskID>`；`Settlement` 收尾。
- Main 自己也能用 Bash 等默认工具在本机执行（不是纯只读）。 **[源码已确认]**

### 2.2 Planner **[源码已确认，agent/planner.go]**

- 定位：**自主意图生成者**（唯一的自动规划循环）；但 Main 也可按人类指令直接调用 `add_intent` 注入一条意图（priority 8-10，系统会把已完成任务拉回运行态），因此“唯一”仅指自主规划循环，不是代码层唯一的 add_intent 调用者。 **[源码已确认，mainagent.go L92 + tools_insert.go]**
- 输入：`situational`（本轮 triggers + `graphOverviewData`）拼进 **user 消息**；system 只留静态正文（利于提示缓存）。心跳/无变化唤醒时，若全图无 open/running 意图，提示“必须本轮产出 ≥1 条意图”。
- 硬底线（prompt + user 指令）：目标未达成且无 open/running 意图 → 本轮必须至少 1 条意图；0 意图需正当理由；goal 达成用 `prove_goal` 逐个标记（最后一个 met → 任务 done）；量化目标必须核对实测 coverage/findings 值。
- 可见工具（`PlannerTools`）：`graph_overview/list_findings/list_facts/node_detail/expand_digest`、`get_worker_output/get_worker_trace/search_all_worker_traces`、`list_goals/add_intent/prove_goal/goal_met`、`kill_work/steer_work`、`report_finding`、`list_companies/list_assets/add_company_scope/add_task_scope/list_untested_assets`。
- `add_intent` 的 schema：优先批量 `intents[]`，或单条顶层字段；每个 intent 为 `summary`（一句话方向）、`asset_ids[]`（目标资产 id，尽量传）、`parent_ids[]`（只能填已存在的 fact/finding 节点，不能填 intent/goal/hint；全新侦察可空，自动挂 origin fact）、`priority 0-10`；返回 `ids` 与 `errors` 按顺序对齐。 **[源码已确认，tools.go L1091-1140]**
- 跨唤醒待办：`Options.Todos = p.todoFor(taskID)`，Session 每轮新建但 Todo store 按任务共享；`agentcore` 在 `Todos != nil` 时自动追加 `TodoWrite` 工具；`renderPlannerTodos` 把清单拼进本轮 user 输入。 **[源码已确认，planner.go L432-462；agentcore.go L294-295]**
- `Plan()` 每次是**一轮**：`p.compactor.OnPlannerRound`（冷节点维护）→ 构造 ToolSet/Options → `captureRun(ctx, opts, input, emit)`；返回 `(met, reason)`。

### 2.3 Worker **[源码已确认，agent/worker.go]**

- 注释（L23-27）：领取**一条** intent，用真实工具完成，把发现写回图，然后停止；不生成新方向、不自主继续探索；多个 Worker 作为 goroutine 并发。
- `WorkerSessionID = exp<explorationID>-worker-i<intentID>`；同一意图续聊用 `ExecuteWithMessage`（requestID marker 去重）。
- 实际工具集（`WorkerTools + extraTools + DefaultTools 去掉 MultiEdit/Glob/Grep`）：`list_findings/report_finding/record_fact/insert_assets/list_assets/search_all_worker_traces/get_worker_trace/node_detail`，SDK `Bash/Read/Write/Edit/LS`，外加 skills/MCP/host tools（`traffic_*` 仅 recording 时）；刻意**不含** `list_facts/list_companies/list_worker_traces`。Worker 的 `Options` **未设置 Todos**，因此也没有 `TodoWrite`。 **[源码已确认，tools_insert.go L643-661；worker.go L429-470]**
- System prompt 组成（每 run 重拼）：`workerSystem`（DB 可编辑正文 + traffic 块（仅 recording）+ 中间产物规约）+ `constraintBlock`（操作约束）+ `renderIntentTask`（意图 payload + id）+ 意图 `asset_ids` 对应资产 JSON（并 `AddAutoScope` 纳入任务范围）+ 启动指令。
- 启动 user 消息只放 `renderWorkerGraphOverview`（全局态势，只读、剔除 coverage）。
- 预算：`MaxTurns`（0=不限）、`MaxDuration=min(runTimeout, 任务 deadline 剩余)`、`Settlement=wrapupSettlement("worker",["Bash"])`（收尾隐藏 Bash，默认 2 轮）。
- 收尾词：预算耗尽先写回 `insert_assets/record_fact/report_finding`，最后一句纯文本总结作为结果。
- 续跑：`s.Resume(opts.SessionID)`；若已有历史且无新消息 → 输入“继续执行。”。

### 2.4 目标分解器（第 0 轮） **[源码已确认，agent/goals.go + server/goals.go]**

- 任务创建 → `launchTask`：seed 根资产 → 可选 seed 首条意图 → `admitTask("bootstrap")`。
- `startTaskEngine`（异步）：发“第 0 轮目标拆解” round → `createGoals`（`DecomposeGoalsWithProvider`）→ 逐条 emit goal → `engine.Run`。
- 分解器 prompt：先抽取**操作约束**（`set_constraints`，allow/deny，必须自包含写死具体目标/域名）→ 再拆“最终可交付结果”（禁止把侦察/验证步骤当目标）→ `set_goals`；代码固定尾部要求用 `add_task_scope` 登记**最小**资产范围（URL→完整主机名；裸根域→root_domain；IP/CIDR）。
- LLM 失败/无输出 → 回退规则拆分，保证 goal 节点存在。

### 2.5 其他内置 agent 角色 **[源码已确认，db/db.go L191-214]**

- `goals`：一次性“目标拆解”器（`interactive_shell=false`），见 2.4。
- `auto`：平台操作助手（role `assistant`），经对话页驱动，用工具建/看/暂停任务、管资产、建 skill/自定义工具/MCP；**不参与** Planner/Worker 的渗透编排循环。
- `pentest`：内置“独立渗透”对话 agent（`interactive_shell=true`），一人从侦察到验证走完整链，自己规划、执行、验证；与 Planner/Worker 的任务编排是另一条路径。
- `retester`：漏洞复测 agent（`db/finding_retests.go`、`server/finding_retests.go`）；按 finding 的既有证据开独立会话复测，结论/证据写入 `finding_retests`。
- `reporter`：漏洞报告 agent（`server/finding_workflow.go`、`scheduler.go` 的 tool trigger）；`report_finding` 后可被唤起，读取 finding/流量证据、补绑并写报告。
- 自定义 agents：可由用户创建（`CUSTOM`），P3 触发器只绑定这一类（`scheduler.go` L21 注释）。

---

## 3. Engine：事件、池、领取与结算

### 3.1 plannerLoop **[源码已确认，engine.go L800-914]**

```
心跳 timer（plannerHeartbeatInterval）+ t.notify 边沿
 → runRound(src)：
   debounce 合并突发（t.notify 与 timer 排空）
   守卫：planner==nil / IsPaused / IsDeleting / 终态 / isSettling
   goalless 分支：HasOpenGoal=false → 不跑 planner；
     有 open/running 意图→静默；frontier 抽干→CAS 置 done
   beginTaskOperation（inflight+1）
   stampFirstRun（首次真正规划盖 first_run_at + 算 deadline）
   emit “第 N 轮规划” round marker
   triggers = t.drainTriggers()
   planner.Plan(ectx, taskID, assets, store, goal, triggers, emit)
   met → SetTaskStatus("done") + cancelExec(AbortGoalMet)
```

- 触发来源：worker 结束（`NotifyDone`）、finding（`NotifyFinding`）、hint、goal 增/删/改、cancel、resume、kill、seed 首轮、**心跳定时**。 **[源码已确认]**
- 终态任务、删除中、收尾中都不再规划。 **[源码已确认]**

### 3.2 workerLoop / runIntent **[源码已确认，engine.go L916-1157]**

```
workerLoop：守卫 paused/deleting/settling/terminal
 → beginTaskOperation
 → runWorkerStep：claimNext(Frontier(20) 顺序 CAS ClaimIntent)
 → runIntent：
    ectx = 任务执行 ctx（可被 pause 取消，带任务 deadline）
    workCtx = WithCancelCause(ectx)；registerWork(intentID)
    hooks = steerHooks{inner: Guard.Hooks(), drain: drainSteer, nudges}
    Execute / ExecuteWithMessage
    model_error 有限重跑（退避，受 paused/settling 抑制）
    detachWork → 按原因落 intent 状态（见 3.3）
    NotifyDone(intentID) 唤醒 planner
```

### 3.3 intent 终态映射 **[源码已确认]**

| 条件 | intent 状态 |
|---|---|
| 用户 pause（命名 cause） | `paused` |
| 用户 cancel | `paused`（取消栅栏，交给 API 清理） |
| 任务级暂停取消了本 run | `open`（回 frontier，resume 后从 transcript 续跑） |
| 任务超时收尾 | `exhausted` |
| 任务已判完成 → cancelExec | `stopped` |
| Planner `kill_work` | `stopped`（不自动重领） |
| 执行出错 | `blocked`（LLM 链耗尽写 `IntentBlockedLLMQuota`） |
| `ReasonMaxTurns` / `ReasonTimeout` | `exhausted` |
| 正常结束 | `done` |

### 3.4 任务并发的第二层调度 **[源码已确认，goals.go admitTask + scheduler.go]**

- `task_concurrency_enabled` / `task_concurrency_limit`：`admitTask` 原子决定“启动 or 进持久 FIFO（queued/queued_at/queue_mode=bootstrap|resume）”。
- `Scheduler` 每 5s tick：`reconcileConcurrency` 补位 + `step`（P3 触发器）。P3 只绑定 **CUSTOM agents**。
- `occupiesConcurrencySlot`：queued/paused/terminal 不占槽；删除中保留槽。

### 3.5 时序图

```mermaid
sequenceDiagram
  participant W as Worker
  participant DB as PostgreSQL
  participant E as Engine
  participant P as Planner
  participant M as Main/人类
  M->>DB: add_hint / add_intent(priority 8-10)
  DB-->>E: NotifyHint / Notify
  P->>DB: Plan round: 读态势 + triggers
  P->>DB: add_intent(summary, asset_ids[], parent_ids[])
  W->>DB: ClaimIntent(CAS open→running)
  W->>W: agentcore.Session 执行（Bash/Read/Write...）
  W->>DB: insert_assets / record_fact / report_finding
  DB-->>P: NotifyDone / NotifyFinding（debounce）
  P->>DB: prove_goal(goal, evidence) → 最后一个 met
  E->>DB: SetTaskStatus(done) + cancelExec
```

### 3.6 任务完成判断 **[源码已确认]**

- **有 open goal**：Planner 用 `prove_goal` 逐个标记；最后一个 goal met → `plannerLoop` 调 `SetTaskStatusGuarded(taskID,"done")` 或 `SetTaskStatus("done")`，随后 `cancelExec(AbortGoalMet)` 停止在跑/排队的意图。
- **无 open goal（goalless）**：`HasOpenGoal=false` 时不再跑 Planner；frontier 抽干（无 open/running 意图）后 CAS 置 `done`（`engine.go` L850 附近）。
- **任务超时**：deadline 协调器先停止派新意图、等 worker 收尾，再跑**一轮**终局 Planner（任务超时收尾词，只判定目标、不产新意图）；met → `done`，否则 `timeout`（`engine_timeout.go` L205-226）。
- **Worker 结束**只代表该 intent `done/exhausted/blocked/stopped`，不改变任务级 goal 状态。

---

## 4. 运行中干预：steer_work / kill_work / 人工消息

### 4.1 steer_work **[源码已确认，engine.go L493-624]**

- `SteerWork(intentID,msg)`：仅当 `work[intentID]` 存在（该意图正在跑）；消息进 `steerBox[intentID]` FIFO。
- `steerHooks.PreToolUse`：**下一次工具调用前** `drainSteer`；有消息 → **阻塞本次工具调用**并把它作为 hook 结果交回模型，模型据此重新规划；无消息 → 透传 Guard。
- `Stop`：处理“空转回合”续跑，nudge 次数上限 `emptyTurnNudgeLimit()`（来自“空响应重试”设置），计数跨 model_error 重跑共享。
- 生效时点：当前工具调用边界；不打断在跑工具、不丢已有进展。
- 语义：意图内纠偏；方向整个错 → `kill_work` 再下新意图（prompt 明确）。

### 4.2 kill_work / ControlWork

- `kill_work` 工具 → `Engine.KillWork` → 取消该 work 的 workCtx → runIntent 落 `stopped`，不写回结果、不自动重领。 **[源码已确认]**
- `ControlWork(pause|cancel)`：置 `run.action` + `cancel(cause)`；等待 `done` 或超时（`workControlWaitTimeout`）；超时只释放本次调用者的 reservation，**命名 cause 仍生效**，runIntent 仍会落 `paused`。 **[源码已确认]**

### 4.3 人工消息给运行中的 Worker

- `runDetachedIntent`：paused 意图由独立 goroutine 执行（不占 worker pool slot），CAS `paused→running`，`ExecuteWithMessage(requestID, message)` 作为新 user turn；marker 去重避免重试时重复注入。 **[源码已确认]**
- **Main 对话本身**：每 conversation 一把 busy 标记；已有运行中回合再发消息 → HTTP 409“该会话正在处理上一条消息”，**没有**对 Main 的中途注入通道。 **[源码已确认，conversations.go L419-427]**

---

## 5. 事实共享与“图”

### 5.1 数据模型 **[源码已确认，db/schema.sql]**

- `exploration_nodes`：`kind ∈ begin|goal|intent|fact|finding|hint|digest`；`payload JSONB`；`priority`；`state` 按 kind 限定（intent 有 open/running/paused/done/blocked/exhausted/stopped/deleted；fact 有 confirmed/dismissed/origin；digest 有 active/superseded）。
- `exploration_edges`：`spawns|derived_from|yields|proves|covers`；`exploration_anchors(node→asset)`。
- 资产：`assets/companies/company_scope/task_scope` 全局库 + 任务范围；写资产触发异步 enrich（DNS/HTTP 自动补全）。
- 任务：`tasks(status/paused/queued/queued_at/queue_mode/first_run_at/deadline_at/timeout/llm_profile_ids/active_llm_profile_id/llm_failover_state/coverage_enabled)` 等。
- 事件：`activity` 表 + `Broadcaster` SSE；`conversations/conversation_activities/main_sessions`。

### 5.2 谁写、谁读

| 动作 | 工具 | 写入 | 读取方 |
|---|---|---|---|
| 新资产 | `insert_assets` | assets + node 锚定（owner=intent） | 全任务（planner/main/worker 的 `list_assets`） |
| 探索结论 | `record_fact(intent_id)` | fact 节点 + `yields` 边 | `list_facts/node_detail/graph_overview` |
| 确认漏洞 | `report_finding(intent_id, traffic_refs…)` | finding node + findings 表 + 证据快照 | `list_findings/node_detail`；planner 立即被唤醒 |
| 方向 | `add_intent` | intent 节点 + `spawns/derived_from` | `Frontier`/`ClaimIntent` |
| 目标 | `set_goals/prove_goal` | goal 节点 + `proves` 边 | planner `list_goals/goal_met` |
| 人类提示 | `add_hint` | hint 节点 | planner 下一轮态势 |
| 冷摘要 | Compactor | digest 节点 + `covers` 边 | `expand_digest` |

- **Worker 之间不直接发消息**；共享通过 DB 图/资产表与只读回看工具（`node_detail/get_worker_trace/search_all_worker_traces/list_findings/list_assets`）。 **[源码已确认]**
- Worker 刻意**不给** `list_facts/list_companies/list_worker_traces`（读全局上下文属 planner/main 职责）。 **[源码已确认，tools_insert.go L643-661]**

### 5.3 图的读取不是“全量注入”

- Worker 启动 user 消息带 `renderWorkerGraphOverview`（`graphOverviewData` 的 JSON，剔除 coverage；可降级为空）。
- Planner 每轮 `graphOverviewData` 放进 user 消息；`graph_overview` 工具可按需再读。
- 完整历史靠 `list_facts` 分页（`before` 游标）、`node_detail(id)`、`list_findings`、`traffic_*`。

---

## 6. 上下文压缩与检索

### 6.1 agentcore 内置 compaction **[源码已确认，norma/compaction]**

三种机制（对齐 claude-code COMPACTION-SPEC-3）：
- **MicroCompact**：清空旧的可压缩工具结果（`Read/Bash/Grep/Glob/WebFetch/WebSearch/Edit/Write`），保留最近 5 条，标记 `[Old tool result content cleared]`；非破坏（原文仍可再读）。
- **AutoCompact**：token 阈值/预测式触发，摘要 boundary 之前的 head；**非破坏**：完整消息数组保留，仅 boundary 之后发给模型（`llm.MessagesForAPI`）。
- **Reactive**：413 prompt-too-long → 强制一次 AutoCompact 后重试；每 run 一次。

阈值（`compaction.go` L92-119）：`reservedForSummary=min(maxOutput,20000)`；`effectiveWindow=contextWindow-reserved`；buffer 按窗口 50k/30k/13k；`autoThreshold=effective-buffer`；`microThreshold=effective*0.6`；`maxTurnGrowth=reserved+15000`；连续失败上限 3。ARTEX 每 agent 传 `compactionConfig(windowTokens)`（`agent/provider.go` L131）。

### 6.2 冷节点 digest **[源码已确认，agent/compaction.go + coldgraph.go]**

- `Compactor.OnPlannerRound`：每 planner 轮 `maintain`（bump `round_no`、重算 hot/cold、`cold_since_round` 盖章，**不调 LLM**）。
- 阈值：未压缩冷节点 ≥20（minor）/ active digests ≥8（major）；后台 goroutine，每任务 mutex + 60s cooldown + 单次 5min 上限。
- 压缩是**裸 provider.Complete**（不走会话循环），ctx 补 `transcript.WithSessionID("exp<id>-compactor")`；commit 前 liveness 复查，复活节点不纳入 digest。
- 读取：`expand_digest` 还原 digest→members→detail。

### 6.3 noa（实验） **[源码已确认，agent/noa.go + norma/noaadapter]**

`enableNoa(&opts, fn, workDir, sessionID, warn)`：按 agent 设置开关；开启后由 noaadapter 接管压缩，归档在 `<workDir>/noa/<session>`，持久。默认 off。

### 6.4 大输出与检索

- `ToolOutputDir=cmd-out`：超限工具输出落文件，模型只看到 head（默认 30000 字符）+ 指针，全文保留。 **[源码已确认]**
- 历史检索：`get_worker_trace`（单条 work 步骤/全文）、`search_all_worker_traces`（关键字全局捞步骤）、`node_detail`、`list_facts` 游标分页、`expand_digest`、`traffic_search/get/blob`。
- `transcript`：每会话/意图 append-only JSONL；`Resume` 重建 messages/usage，`cleanResumed` 丢弃无结果的尾随 tool_call。 **[源码已确认]**

### 6.5 Norma harness：Agent 循环的实际控制点 **[源码已确认，norma/harness/query.go L366-580]**

- 循环：`compactor.Pre` → 流式模型请求 → 有 `tool_use` 则执行工具、把结果作为 user 消息（外加 Skill 指令等 extraMessages）→ 下一轮；无 `tool_use` → 进入结束判定。
- 结束判定顺序：`settling` 中→按原 reason 结束；Stop hooks（prevent→`ReasonStopHookPrevented`；blocking→注入错误消息续跑，`stopHookActive` 防死循环）；后台任务通知→再跑；TokenBudget nudge→续跑（**ARTEX 未设置 TokenBudget，此分支不触发**）；否则 `Completed`。
- 错误：父 ctx 取消→`AbortedTools`；`IsOverflow` 且本 run 未试过→Reactive AutoCompact 后重试；prompt-too-long 耗尽→`ReasonPromptTooLong`；其余→`ModelError`。
- 预算：只在轮边界检查 `MaxTurns/MaxDuration`；命中→`beginSettlement`（默认 2 轮收尾、可隐藏工具），reason 仍为 max_turns/timeout；单轮 `max_tokens` 截断→`handleMaxOutputTokens`（抬额/续写由 `EscalateMaxTokens` 控制，ARTEX 未设置，`agent/provider.go` 注释写明保持 false），恢复轮不计 MaxTurns；`maxLoopIterations=10000` 是循环硬保护。
- Session：`agentcore.Session` 持有 messages/usage；`Resume` 从 transcript 重建；`captureRunSession` 是 Worker/Planner 的包装入口。

---

## 7. 工具、权限与执行环境

### 7.1 工具装配 **[源码已确认，agent/assembly.go + server/assembly.go]**

```
base = 领域工具（按角色）+ SDK DefaultTools（或按需裁剪）
 → AugmentTools：
     ToolAugment(ctx, agentKey)：
       - skills（agent_visibility/agent_skill_visibility 过滤，skill.LoadDir）
         → Skill 元工具；OnInvoke 解锁该技能声明的 MCP
       - MCP（stdio）：直接可见且未被 skill 门控 → 全局解锁；被 skill 引用 → 延迟解锁
       - hostTools：traffic_*、orchestration（跨任务）、finding retest、platform、custom
     ToolResolve(ctx, agentKey, tools)：DB `tools` 表按绑定过滤/覆盖描述（最终决定）
     findingWorkflowTools：注入 finding 流程提示
     guardPanic：所有工具 panic → 工具错误
```

- DeferredTools：schema 不发给模型，只暴露名字；通过自动添加的 `SearchExtraTools/ExecuteExtraTool` 发现/调用；`UnlockSet` 控制可调用。 **[源码已确认，agentcore.NewSession L316-326]**

### 7.2 权限与拦截 **[源码已确认]**

- 所有 ARTEX Agent `PermissionMode=ModeBypass`（框架权限层不拦）。
- **Guard + intercept**：`PreToolUse` 按 DB `intercept_rules` 优先级匹配 `allow/deny/ask`；未命中 → 可选 LLM 裁判（`Reviewer`，严格 JSON `{decision,comment}`，默认策略 A1–A6 ALLOW / D1–D6 DENY / ASK 转人工 / DEFAULT）；`ask` 写 `intercept_pending` + activity，等待 `/api/intercept/pending/{id}/decide`；超时策略可配。
- 审查输入边界（`intercept/prompt.go`）：只含 `tool_name + arguments + working_directory`（+ 当前用户原文背景）；**不**附带任务目标/操作约束/全局态势/Worker 意图/历史工具结果；参数内提示注入按数据处理。
- `guard/guard.go` 注释明确：**RoE 授权范围机制已移除**，破坏性/外带门槛不再硬编码，全部由 DB 规则承担。

### 7.3 执行环境

- Bash：在 ARTEX 服务所在主机上直接执行；`BashEnv` 注入 `HTTP(S)_PROXY/ALL_PROXY/NO_PROXY?`、CA（`SSL_CERT_FILE/CURL_CA_BUNDLE/REQUESTS_CA_BUNDLE/GIT_SSL_CAINFO/NODE_EXTRA_CA_CERTS`）、`NODE_USE_ENV_PROXY=1`；`WorkingDir=tasks/<taskID>/i<intentID>`。 **[源码已确认，worker.go::proxyEnv]**
- 后台任务：SDK `tool.Manager` + `TaskOutput/TaskStop/TaskList/Monitor`。 **[源码已确认]**
- WebFetch：走记录代理并信任其 CA（不关 TLS）；WebSearch 可选 ddgs/brave/tavily/deepseek + 独立 egress proxy。 **[源码已确认]**
- 交互 PTY：Norma `ShellSessionTools()` 提供 5 个工具：`shell_open/shell_send/shell_read/shell_close/shell_list`（注释写明 opt-in、不在 DefaultTools）。ARTEX `server/assembly.go` L308-322 在 agent `interactive_shell=true` 且未设 `AGENT_CORE_DISABLE_INTERACTIVE_SHELL` 时，把这 5 个追加进该 agent 的工具，并把 Bash 描述追加 `shell_open` 指引；`db/db.go` L246-254 的一次性迁移 `interactive_shell_default_v1` 默认把 `planner/worker/mainagent/auto` 设为 true（`goals` 保持 false）。 **[源码已确认；生产实际开关未核对]**
- 文件工具：SDK `Read/Write/Edit/MultiEdit/LS/Glob/Grep`；Worker 刻意去掉 `MultiEdit/Glob/Grep`，检索走 Bash。 **[源码已确认]**
- 技能脚本：Skill 元工具注入指令；MCP stdio 客户端；`skill_usage` 计量。 **[源码已确认]**
- 浏览器：内置 `browser` MCP（Playwright，stdio，`@playwright/mcp --headless`）在 `db.go` L255-266 种下但 `enabled=false`，由用户启用；流量录制开关会经 `Manager.syncBrowserMCPProxy` 注入记录代理与 CA。 **[源码已确认]**
- 远程 MCP：支持 `http`（Streamable HTTP）与 `sse`，配置在 `mcp_servers`。 **[源码已确认，README L102-105 + mcphttp]**

---

## 8. HTTP 流量记录

### 8.1 记录代理 **[源码已确认，traffic/traffic.go]**

- go-mitmproxy 记录代理 + `sink.Response` → `record(flow)`。
- SQLite `exchanges(id, ts, host, method, url_template, url, status, content_type, req_len, resp_len, path)`；`exchange_bodies(req_head/req_body/req_blob/resp_head/resp_body/resp_blob)`；`blob_refs`。
- 正文 ≤256KiB 内联，超过写 content-addressed blob（sha256）+ 8KiB 预览；文本 ≤4MiB 进 FTS5（`trigram`，支持任意子串与中文）。
- `record` 在写锁内先落 blob 再开事务；写失败回滚并 log，不影响代理回包。

### 8.2 检索与读取

- `Search(host,...)`：**必须 host**，支持裸主机/host:port/URL 子串；默认少量、分页。
- `Page(PageQuery)`：按 ts/status/resp_len 排序、status 过滤。
- `Get(id)` 返回 req/resp 原文；`Blob/BlobRange` 单次 ≤8KiB。
- 工具 `traffic_search`（默认 3 条、最多 10/页、`body_contains` ≥3 字符）、`traffic_get`、`traffic_blob`。
- 删除/归档：按 host 树分阶段 journal（stage/rollback/commit/reap）+ 增量 vacuum/FTS merge；`archive.go` 打包；启动 `RecoverHostDeleteStages` 恢复半完成删除。

### 8.3 与漏洞证据的绑定 **[源码已确认]**

- `report_finding` 支持 `traffic_refs: [{traffic_id, role: baseline|proof|verification|supporting, note}]`，`evidence_hint_id` 可自动携带 hint 的结构化 refs（`agent/tools.go::addFinding` L1220-1226）。
- `traffic_evidence_snapshots` 保存不可变快照（`source_traffic_id/req_head/resp_head/req_hash/resp_hash/req_len/resp_len`）；`findings.evidence_version/report_evidence_version` 跟踪变更。
- `bind_finding_traffic` / `get_finding_traffic` 供补绑/查看。

---

## 9. 长任务、恢复、取消与异常

| 机制 | 实现 | 行为 |
|---|---|---|
| 任务持久化 | PG `tasks` | 重启 `LoadExisting` 恢复任务列表/暂停态 |
| 残留 running intent | `ResetRunningIntents`（running→open） | 无 live worker 的意图回到 frontier 重领 |
| 任务恢复启动 | `restoreTaskRuntimes`（server.go L264-294） | 非 queued 未终态 `engine.Run`；queued 由 reconcileConcurrency 补位；deadline 协调器重启 |
| Worker 续跑 | `Session.Resume(exp<id>-worker-i<intent>)`（仅 `w.tx != nil`，即启用 transcript 时） | 同一意图崩溃/暂停后从 transcript 继续 |
| Planner | 每轮 `captureRun` 新建 Session（planner.go L465） | **未调用 Resume**；历史不延续（静态观察） |
| 模型错误 | worker `model_error` 有限重跑 + 退避 | 受 paused/settling 抑制 |
| LLM 额度耗尽 | task LLM chain：仅 quota/billing 类错误轮换 profile（`task_llm.go::current/streamHooks`） | 普通 429/5xx/网络错误不轮换；链耗尽→`taskLLMError{chainExhausted}`→intent blocked |
| 输出截断 | harness `handleMaxOutputTokens`（escalate/续写） | 恢复轮不计 MaxTurns |
| 上下文溢出 | Reactive AutoCompact 一次 | 仍失败→`ReasonPromptTooLong` |
| 预算命中 | MaxTurns/MaxDuration → `Settlement`（隐藏 Bash，2 轮） | 先写回再结束；reason 仍是 max_turns/timeout |
| 任务级超时 | deadline 协调器 `settleTask` + `clockCtx` | 停止派/领新意图；worker 收尾后 `exhausted` |
| 暂停 | 任务级 ctx cancel（cause） | planner/worker 循环 idle；在跑 run 被取消 |
| 单意图取消 | `ControlWork` + 命名 cause | 等待 done 或超时；超时仍落 paused |
| 删除 | `BeginDelete` 删除栅栏 + inflight drain | 阻止新写入，等待在跑操作 |
| 人工审批 | intercept `ask` | 挂起等待决定；超时策略可配 |
| 旁路问答 | sidequestion | 基于父对话/任务运行快照的只读单次 completion，无工具；随会话/任务删除取消 |

**自动 vs 保留状态**：重启后的“running→open 重领 + transcript 续跑”是自动的；工具执行中断没有 operation 级台账，无法判定“是否已执行”的状态只能靠 agent 语义/人工核对（ARTEX 无 rexak 式 `operation_id`/`unknown` 结算）。 **[源码已确认 + 静态推断]**

---

## 10. Norma 框架能力 vs ARTEX 业务启用

### 10.1 ARTEX 实际使用 **[源码已确认，import 与 Options 设置]**

`agentcore`（Session/Prompt/Resume/Options）、`harness`（Query/Hooks/Settlement/TerminalReason）、`compaction`、`transcript`、`skill`、`mcp`、`permission`、`tool`（DefaultTools/Registry/Deferred/Unlock/Todo/Background tasks/WebFetch/WebSearch，以及按 `interactive_shell` 追加的 `ShellSessionTools`）、`noaadapter`（实验开关）。

### 10.2 仅框架/示例，未发现 ARTEX 业务调用

| 能力 | 证据 |
|---|---|
| `norma/coordinator` | 仅 `norma/examples/coordinator` 引用 |
| `norma/subagent` | 仅 `norma/coordinator` 与 `norma/examples/security-audit` 引用 |
| `agentcore.Options.Plan`（EnterPlanMode/ExitPlanMode） | `plan` 包只被 `agentcore` 内部引用；ARTEX 三处 Options 均未设置 `Plan` |
| `agentcore.Options.Memory`（RecallMemory/RecordMemory） | `memory` 仅被 `agentcore` 与示例引用；ARTEX 未设置 |
| `Options.AskUser`（AskUserQuestion） | ARTEX 未设置 |
| `Options.TokenBudget / EscalateMaxTokens` | ARTEX 未设置（max_tokens 恢复仍由 harness 默认路径执行） |
| `Options.MaxConcurrency` | ARTEX 未设置 |
| `Options.Compactor`（宿主接管上下文） | ARTEX 未设置；使用 `Compaction` |
| `tool.ShellSessionTools()`（PTY） | 不在 DefaultTools；`server/assembly.go` L308-322 在 `agent.interactive_shell=true` 且未设 `AGENT_CORE_DISABLE_INTERACTIVE_SHELL` 时追加 `shell_*`；`db/db.go` L246-254 默认把 planner/worker/mainagent/auto 的 `interactive_shell` 设为 true。属**条件启用**，非框架默认 |
| `norma/cmd`、`examples/*` | 示例/命令行，不在 ARTEX 主链 |

> 结论：框架“有”不等于 ARTEX“开”。上表能力在 ARTEX 当前业务调用链中**不可达**。 **[源码已确认]**

### 10.3 README / 文档与代码的可见差异（只记录事实）

| 文档表述 | 当前代码 |
|---|---|
| README L423-424：worker 可用 `list_worker_traces` 查看有哪些 work 跑过 | `ToolSet.WorkerTools()` 明确注释“`list_worker_traces` 只留给 planner/main”，Worker 实际没有该工具（`tools_insert.go` L658-659） |
| README L390：planner 是“唯一意图生成者” | 代码中 Planner 是唯一**自主规划循环**，但 MainAgentTools 也含 `add_intent`（人工操舵可直投意图，priority 8-10 会唤醒已完成任务） |
| README L296：SDK 能力含 `memory` | ARTEX 的 `agentcore.Options` 未设置 `Memory`；`norma/memory` 仅被 `agentcore` 内部与示例引用 |
| README L442：planner 每次唤醒是“全新会话”，靠共享 todolist 跨轮 | 与代码一致：Planner 每轮 `captureRun` 新建 Session、不 `Resume`；`Todos` store 按任务共享 |
| README：每个任务 work agent 默认 3 | 与 `Manager.Workers()` 默认 3 一致 |

---

## 11. 已确认 / 静态推断 / 未确认

**已确认**
- 三角色职责、Engine 的 planner/worker/池/并发调度、intent 状态机与 `done/exhausted/blocked/stopped/paused` 映射。
- `steer_work` 的队列 + PreToolUse 阻塞式注入；`kill_work` 的 cancel→stopped；人工消息 detached intent。
- 图/事实/目标/hint/digest 的 schema 与读写工具；Worker 工具集与刻意缺失项。
- compaction 三机制与阈值、冷 digest 阈值/后台化、noa 开关。
- traffic 记录 schema/FTS/blob/archive、traffic 工具与 finding 证据快照。
- LLM 链只在 quota 类错误轮换；重启 running→open + worker transcript Resume。
- 框架能力未启用清单（Plan/Memory/AskUser/coordinator/subagent）。PTY 属条件启用（见 §7.3/§10.2）。

**静态推断**
- Planner 每轮不 Resume（源码无调用；是否符合预期未验证）。
- 多 Worker 共享事实的可见性边界（`list_findings` 跨任务继承只读；代码有 `source_task_id/inherited`，未实测）。

**尚未确认**
- 生产 `workers` 设置值、`task_concurrency_limit` 实际值、`intercept` 规则种子是否启用 LLM 裁判。
- 真实模型下 compaction 阈值与 cold digest 的收益（未调用模型）。
- `noa` 在生产是否开启（代码默认 off，取决于 DB 设置）。
- traffic 归档/删除的跨重启收敛时间（有 journal/reap，未实测）。

---

## 12. 关键代码索引

| 主题 | 文件/符号 |
|---|---|
| Main | `agent/mainagent.go::MainAgent/Chat`（L127 工具、L168-190 session/resume） |
| Planner | `agent/planner.go::Planner/Plan`（L438-473） |
| Worker | `agent/worker.go::Worker.Execute/execute`（L230 模板、L288 system、L349/361 执行、L505-533 resume/budget） |
| 目标分解 | `agent/goals.go::DecomposeGoals`（L19 模板、L99 入口）、`server/goals.go::launchTask/createGoals` |
| 引擎 | `server/engine.go`（L93 Engine、L427 ControlWork、L493 SteerWork、L531 steerHooks、L800 plannerLoop、L916 workerLoop、L982 runIntent、L1237 claimNext） |
| 任务/模型 | `server/manager.go`（Workers 默认 3、LoadExisting）、`server/task_llm.go`（L110 current、L202 streamHooks） |
| 压缩 | `norma/compaction/*`、`agent/compaction.go`、`agent/coldgraph.go`、`agent/noa.go` |
| Agent 循环 | `norma/harness/query.go`（L366-580） |
| SDK | `norma/agentcore/agentcore.go`（L27-204 Options、L246-332 NewSession、L364-378 Resume） |
| 工具装配 | `agent/assembly.go`（L39 AugmentTools）、`server/assembly.go`（L25 wireAgentAugment、L239 ToolResolve）、`agent/tools_insert.go`（L643/664 工具集） |
| 图/事实 | `db/schema.sql`（L170 nodes、L248 edges、L1081 findings）、`agent/tools.go`（graphOverview/addIntent/recordFact/reportFinding） |
| 流量 | `traffic/traffic.go`（L40 schema、L436 record、L766 Search、L950 Get） |
| 拦截 | `intercept/intercept.go`、`intercept/prompt.go`、`guard/guard.go` |
| 会话/旁问 | `server/conversations.go`（L388/419/461）、`sidequestion/*` |
