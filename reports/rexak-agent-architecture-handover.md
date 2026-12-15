> 历史审计快照：本文件描述清理前状态。2026-11-23 用户已取消赛事 VPS 的全部检查、备份和维护要求；相关待办作废，不是本地清理的阻断项。当前实现与验证以 `reports/tpctf-post-competition-cleanup-implementation.md` 为准。

# rexak-agent 当前架构交接审计

审计日期：2026-11-23（北京时间）。仓库：`C:\xjs\rexak-agent`。本报告描述审计时磁盘源码，不把历史设计、测试报告或 Git HEAD 等同于当前运行进程。与本报告配套的是 `reports/tpctf-post-competition-cleanup-audit.md`。

## 1. 结论与证据边界

当前产品是统一 Ultra 的自主安全测试工作台：Windows / Linux 控制端通过官方 LangChain `create_agent` 驱动 Main，按需经 A2A 委派 TypeScript Pi Worker；Main 与 Worker 的目标工具执行最终落到独立 Kali Executor。PostgreSQL 保存业务记录和 LangGraph Checkpoint，CAS 保存长正文与文件。双图、历史证据召回、可选计划、附件、模型配置、执行幂等和取消对账均为通用能力。

CTFy 是附加在这套架构上的 Main 专用平台控制面，不是 Agent 的基本执行循环。持续比赛是在官方 END 和模型响应耗尽处增加的显式生命周期策略，依赖平台状态与原命令队列，不是另一个解题 Agent。删除赛事能力应切除这些分支，不能回退整批比赛期间提交。

本轮实际读取 AGENTS、README、架构和决策文档、依赖清单、Git 历史/差异、核心实现与引用，并读取四份指定修复报告。四份文件全部存在。其他赛前审计、P0 修复、11 月 20 日等待状态修复和 VPS 部署资料作为补充历史证据；其结论有时间边界。本轮没有运行模型、靶场、迁移、构建、测试、恢复命令或部署操作，只创建两份报告。

### 1.1 Git 与版本基线

| 项目 | 本轮观察 |
|---|---|
| 分支 / HEAD | `master` / `94bd7317210ebeb62276554e7d2cafb268adaee2` |
| 最近提交 | 2026-11-19 `feat: integrate custom model settings and workspace updates` |
| 工作区 | 35 个已跟踪文件修改，未发现已暂存修改；diff 统计为 1127 行增加、117 行删除 |
| 未跟踪 | `git ls-files --others --exclude-standard` 枚举 38,390 个文件；部分解题依赖目录访问被拒，此数不代表完整磁盘文件数 |
| 未跟踪主要分布 | `_ctf` 25,792；`reports` 4,849；`experiments` 4,810；`burnheart-web` 1,314；`.ctf-crypto1` 1,102；`work` 357；另有源码、测试、部署脚本等 |
| 未跟踪生产文件 | `runtime/continuous.py`、`tools/ctfy_cleanup.py`、`tools/ctfy_inventory.py`、`domain/ctfy_attachments.py` 和整个 `deploy/linux/` 等 |
| 源码版本标识 | Main Prompt `22`；Graph State schema `8`；包声明 `0.1.0`，都不充分标识当前脏工作树 |
| 已加载代码指纹 | `agent/factory.py:59,86` 的 `loaded-runtime-v2` 只覆盖部分入口、提示和历史辅助，不覆盖整个进程 |

历史来源有三层。`ad0d15a7`（11 月 5 日）已引入 Ultra；`21237789`（11 月 7 日）已修缓存/用量；`008d0fd1`（11 月 11 日）已涉及重连和执行唤醒。`318a10a4`（11 月 13 日）将 CTFy、Docker Kali、统一 Ultra 一起提交；`94bd7317` 又将通用模型配置、双图/Skills 与 CTFy VPN 一起提交。未跟踪文件无法依靠 Git 确定首次编写时间：修复报告支持其交付时间，但精确作者、首次修改和逐行来源仍待确认。不能把“比赛期间修改”等同于“赛事专用”。

### 1.2 当前运行态

| 环境 | 本轮结果 | 能得出的结论 |
|---|---|---|
| 本机 API `127.0.0.1:8770/health` | 连接被拒 | 本轮未取得运行中的 API 版本；未启动服务 |
| 本机 VPS 隧道 `127.0.0.1:18770/health` | 连接被拒 | 本轮未取得隧道后的在线状态 |
| 本机 Python | `.venv/Scripts/python.exe` 报 uv trampoline 无法生成子进程，permission denied | 无法通过项目解释器执行检查；不能判定源码故障 |
| 本机 Docker | 用户 Docker 配置访问被拒，默认 Docker pipe 不存在 | 当前受限会话无法核对容器，不能据此断言用户 Docker/Kali 未运行 |
| VPS SSH | 部署私钥不可访问，严格主机校验无法通过 | `/opt/rexak-agent` 的现有文件、进程、容器、VPN、日志和数据库均未验证 |

SSH 检查使用现有部署入口中的目标和密钥位置，保持 `BatchMode`、严格主机校验，没有修改 ACL、known_hosts 或改用不可信连接。没有为绕过限制启动服务。当前“实际运行版本”只能标注未取得，不能写为 HEAD 或“与本机一致”。

历史最新相关记录 `reports/tpctf-run-210f8c-wait-status-fix.md` 记载 11 月 20 日 API/前端更新，API PID 659657，Runner 649990，Worker 328362；`tpctf-final-stability-fix.md` 记载更早的四文件补丁和 110 项专项通过。这些是历史报告，不是 11 月 23 日现场采样，也不是本轮复测结果。

## 2. 代码组织与技术栈

| 目录 | 实际职责 |
|---|---|
| `src/agent_workbench/agent` | create_agent 工厂、图状态、发送上下文、响应恢复、压缩、协作和派发中间件 |
| `runtime` | Runner 接纳/租约/片段/恢复、命令消费、Job/资源事件与赛事接续 |
| `tools` | Main 工具、稳定 Operation、执行适配、附件交付、图、Skills 和委派 |
| `domain` | 图/附件/委派/证据/Scope/报告等业务规则；含 CTFy 附件适配 |
| `contracts` | Pydantic 协议真源；前端和 Executor 部分协议由此生成 |
| `execution` | SSH、Executor HTTP、A2A、CTFy MCP 和 VPN 客户端 |
| `persistence` / `evidence` | PostgreSQL 表、仓储与框架连接 / 内容寻址文件存储 |
| `models` / `config` / `observability` | Provider 与共享绑定、密钥设置、预算、模型物理调用/用量/费用/事件 |
| `worker/src` | 独立 Node Pi Worker、A2A 服务、工具回调、可见轨迹与 Worker 数据库 |
| `executor/src/workbench_executor` | 独立 Kali 服务、SQLite Ledger、HTTP/浏览器/命令/文件/PTY |
| `web/src` | React 控制台、聊天/运行/附件/图谱/Worker/模型与 Skills 设置 |
| `migrations` / `scripts` / `deploy` | 数据库迁移、启动安装验收、Docker 与 Linux systemd 部署 |
| `tsecbench` | 独立评测平台适配，与 CTFy 集成不同，不在默认 TPCTF 删除范围 |

控制端 Python 声明 `>=3.12,<3.14`，uv workspace 包含 Executor。主要依赖 LangChain/LangGraph、PostgreSQL Checkpointer、psycopg、SQLAlchemy、FastAPI、httpx、asyncssh、Pydantic、A2A SDK 1.3.0；附件使用 PDF/Office/Pillow 及 PE/ELF/Capstone 库。Executor 不依赖模型 SDK 或控制端仓储，使用 SQLite/aiosqlite、Playwright、HTTPX、pyte 等。

Worker 清单要求 Node >=22.19，`@a2a-js/sdk=1.3.0`、`@earendil-works/pi-agent-core/pi-ai=1.5.0`，有独立 package-lock。Web 为 React 19.3、TypeScript 5.9.3、Vite 8.3.4、React Flow，pnpm 11.22。这里只确认清单/锁文件存在与声明，未验证当前已安装依赖版本；不以历史构建通过替代当前可执行性。

## 3. 从创建任务到恢复的真实执行链

```mermaid
flowchart TB
  UI["Web 任务与运行控制"] --> API["FastAPI 鉴权、Schema、命令"]
  API --> DB[("PostgreSQL 业务表")]
  DB --> R["Runner 租约与控制围栏"]
  R --> MAIN["官方 create_agent Main"]
  MAIN <--> CP[("LangGraph Checkpoint")]
  MAIN --> DT["delegate_task / A2A"]
  DT --> PI["Pi Worker"]
  MAIN --> TD["ToolDispatch / Operation"]
  PI --> CALLBACK["控制端 Worker 回调"]
  CALLBACK --> TD
  TD --> KALI["SSH 上的 Executor HTTP"]
  KALI --> LEDGER[("SQLite 实际执行台账")]
  KALI --> OUT["执行回执与输出"]
  OUT --> CAS[("Artifact / Attachment")]
  CAS --> MAIN
  PI --> FIND["report_finding / 最终结果"]
  FIND --> MAIN
  MAIN --> END["自然 END、资源核对或恢复"]
  END --> DB
```

创建入口为 `api/routes.py:322 create_session` 和 `:509 post_message`。API 校验本地会话、Origin/CSRF、owner、Scope、模型绑定、附件与幂等键，然后写 Session/Run/Command，不在请求线程内运行 Agent。附件草稿只创建 Session，发送真实消息才建 Run；活动 Run 的模型绑定不能中途替换。

`runtime/commands.py:46 submit_message` 在 Session 锁内复用活动 Run 或建立新阶段。Runner 的 `step/:361`、`serve/:410`、`_serve_sessions/:520` 接纳任务；`domain/run_state.py:116 claim_run` 取得 owner、generation 和 lease。Runner `_run_segments/:711` 连接 Worker、SSH/Executor 并读真实 capabilities，构造 Toolbox 和 RunContext，再进入工厂生成的官方图。

Main 发出工具调用后，`ToolDispatchMiddleware._dispatch_tool_call` 核对工具可用性、参数/Scope、所有权和控制版本。`tools/operation.py:47 prepare` 以 Run/tool_call 身份查询或建立 Operation，校验参数摘要，重放复用已有结果；`execution_dispatch.py` 同步围栏、构造 envelope 并派发。Kali 以 operation_id 和 digest 记录真实执行，长操作产生 Job/ExecutionResource 和输出游标。控制端接收回执、归档输出，将摘要及来源送回图。

需要并行研究时 Main 调用 `delegate_task`。Worker 工具经固定回调回到控制端，沿同一执行安全底座到 Kali；Worker 不能直接取得控制端 Executor 凭据。关键发现通过 `report_finding` 进入协作通道，Main 在后续决策边界接收，Worker 可继续工作。最终 A2A 结果经身份/结构/输出引用校验落 CAS，Main 得到摘要和引用，不直接产生 confirmed Finding。

普通 Run 在官方图无待执行节点、末条为有效无工具 AIMessage 时识别自然 END。Runner `_resolve_after_segment/:1535` 保存最终回答并核对未结算 ToolCall、Job、等待集合、无 Job 的 unknown Operation、有限执行资源。未决则等待或 recovering，不能将文字结束当作资源已退出；终态提交再次检查用户控制和租约。持续比赛另走平台生命周期分支，详见清理报告。

## 4. Main Agent 与 Runner

`agent/factory.py:180 build_agent_middleware`、`:239 open_agent_runtime` 是统一装配入口；`create_agent` 注入 `AgentGraphState`、`RunContext`、PostgreSQL Saver/Store、工具和 Prompt。不存在独立 Python Planner 主循环。

中间件处理命令优先级、片段、WorkingContext、ResponseRecovery、ContextBuilder、历史辅助、ModelObserver、ToolDispatch、压缩和协作。包装关系要求响应恢复包住上下文构造和物理模型调用记录，使每次恢复尝试重新构造视图、独立记账。Skills/StageReport/FinishGate 中部分节点用于旧 checkpoint 兼容，不能看到类名就认定新任务仍强制执行旧完成协议。

`agent/prompts/system.py` Prompt 22 覆盖授权安全测试、附件优先、假设验证、证据真实性、可选计划、双图和自然结束；工厂额外拼接 Ultra 协作说明。`tools/task.py` 只公开可选 `update_plan`，不是强制规划协议。图状态保存 plan/revision/focus，业务读取仅做投影。新任务不强制 Coverage、专用 Verification 或旧 FinishGate。

Runner `_heartbeat/:692` 更新租约，`_segment_input/:1240` 组织增量输入，`_stream_graph_once/:1411` 驱动图流；`_classify_exception/:1894` 分别处理响应耗尽、拒绝、传输、数据库、上下文和片段错误；`_finalize/:2047` 在锁内提交状态。`_probe_waiting_runs/:491` 独立后台巡检，慢执行查询不再同步阻塞其他 Session 的接纳，这项比赛期间修复应保留。

未充分验证与风险：Runner 同时承载执行恢复、委派、赛事接续，分支复杂；同一 Run 仍会被其未决操作保守阻断，没有可证明安全的细粒度步骤依赖隔离。片段轮数/递归上限是调度保护，不是总任务时间上限。旧 checkpoint 节点删除需要兼容判断，不能顺手清理。

## 5. Pi Worker 与 A2A

| 入口 | 当前职责与依赖 |
|---|---|
| `tools/delegation.py:30 delegate_task` | objective/background/context_refs、可选完成要求、attachment_ids、显式历史续用；Main 动态委派 |
| `domain/agent_delegations.py:63 delegate` | 本地意图先持久化、父 Run 控制边界、授权/handoff 快照、并发与重复请求保护 |
| `execution/a2a_worker.py` | 服务鉴权、Card、SendMessage/GetTask/CancelTask、按请求身份查询，不盲目重复提交 |
| `worker/src/server.ts:34 createWorkerServer` | A2A 与请求保留/查询/取消入口；回环服务、独立服务令牌 |
| `worker/src/executor.ts:26 execute` | 领取、启动 Pi、输出/可见消息/指标归档、结算后提交终态 |
| `worker/src/pi-runtime.ts:83 createPiWorker` | 原生 `new Agent` + `agent.prompt`；六个基础工具、证据、协作、Skills、只读图工具 |
| `worker/src/collaboration.ts:33 findingTool` | `report_finding`，稳定 ToolCall 去重、来源检查、阶段性候选上报 |
| `domain/agent_delegations.py:237 _project` | 查询远端任务、结果验证、CAS 归档和控制端状态投影 |
| `:324 cancel` / `:397 reconcile_inactive_parents` | 保存取消意图、核对 Pi 与远端执行退出；父暂停/取消/终态后台结算 |

Worker 默认不创建下级 Agent。Main 可以发送补充消息，`collaboration.py` 和 CommandGuard 在边界投递；`wait_delegated_task` 可因发现提前返回，不能把提前返回当作 Worker 完成。

Worker 通过 `worker_tools.py:87 handle` 和 `api/worker_tools.py` 提供 read/bash/edit/write/grep/find，任务目录、Home、临时目录独立；调用映射为 `pi.*` Operation，稳定命名空间见 `namespace/:79`。这是 trusted 目录隔离，不是操作系统沙箱。Skills 脚本也走既有授权通道。

`WorkerStore` 只使用 `ultra_worker` schema，记录 requests/tasks/histories/messages/visible_events/model_calls 等；启动重建不宣称 Pi 栈无损续跑，interrupted/unknown 保留。历史续用只允许同 Session、已完成且完整可读的旧委派，通过新委派身份发起，不把旧运行复活。

风险：真实 Worker 自动恢复/重新委派没有通用闭环；Main 是否合理委派仍由模型决定。Pi 当前有请求预算检查，没有项目自动摘要压缩链；历史存档限制与模型请求窗口已经分开，应保留修复。当前非图分支使用更保守的字节预算，图分支为近似 token 估计，均不能等同厂商 tokenizer。

## 6. Kali Executor 与执行安全

`execution/client.py`、`execution/tunnel.py` 将控制端连接经 SSH 转发到远端 HTTP；执行子协议为 `/execution/v1`。旧 HTTP/浏览器 Job 与新命令/资源协议共同存在，不能只核对一种资源表。

`executor/.../api.py` 组装健康/能力/HTTP/浏览器入口；`execution_api.py:45 create_router` 提供控制围栏同步、输入文件交付、Operation 提交/查询、资源/输出/事件/环境查询。`command_runtime.py`、`processes.py`、`terminals.py`、`watch.py` 管理命令、脚本、进程组、PTY 和监视；`filesystem.py`、`input_files.py`、`worker_files.py` 管理文件。

`ledger.py:444 Ledger` 是 SQLite 实际执行台账，记录 Operation、Job、资源、输出与控制状态。协议检查 run/session/operation/digest、owner generation/control fence；未知回执先查询，不自动重新执行。控制端 `runtime/recovery.py`、`jobs.py`、`execution_events.py` 和 `persistence/execution_projection.py` 对账并维护业务投影，Executor 不导入控制端仓储。

`policy.py:69 NetworkPolicy` 负责目标映射、HTTP/重定向检查及通用命令开放判断。命令/PTY 需要 execution 子协议、trusted 模式和能力预检；不可用时不回退控制端执行。Scope 与指令型授权是应用边界，trusted shell 仍需专用可信执行环境。

比赛后应保留 Docker Kali、Pwn 工具链、执行环境查询、诊断、期望文件核对和输出归档。CTFy VPN 在镜像入口、Compose overlay 和宿主脚本中，Executor Python 核心源码未出现赛事关键字；移除 VPN 仍可能要求重建镜像或重建容器，所以不能把“Executor 源码不改”等同于“无需执行岛部署”。

## 7. Session、Run、Checkpoint 与暂停恢复

| 权威对象 | 内容与代码 |
|---|---|
| Session | 稳定 thread_id、owner、项目、Scope/policy、执行模式与共享图边界；`tables.py:223` 附近 |
| Run | 某阶段 objective、模型/工具/配置快照、status、control_version、owner/generation/lease、完成归档；`:255` 附近 |
| Command | 用户消息、暂停/取消/继续及系统投递意图，幂等键、消费状态；`:298` 附近 |
| LangGraph Checkpoint | messages、work_summary、plan/revision/focus、active_run_id、派发控制与片段标记；`agent/state.py` schema 8 |
| ToolOperation / ToolJob | 控制端稳定逻辑身份、参数摘要、回执、result_snapshot/execution_context / 执行状态投影 |
| ExecutionResource / WaitSet | 长任务资源、输出游标、等待条件与事件投递，不替代 Executor 台账 |

同一 Session 的多个 Run 复用 thread_id 和 Session 图；新 Run 不自动清空跨题上下文。不同 Session 不隐式共享消息、图或证据权限。项目只是组织归类，不是额外可写共享记忆。

`run_state.py` 定义合法状态转换、claim/release、控制版本和恢复检查；API pause/cancel/resume 先写控制命令并提升相应控制边界。Runner 与 ToolDispatch 在模型、工具和最终提交边界检查过期响应，取消受理与实际进程退出分开。父暂停也要处理 Worker 的执行结算。

`runtime/recovery.py:72 recover_stale_runs` 标记失效持有者，`:127 reconcile_remote_jobs` 先核对 Executor，`:371 run_startup_recovery` 和 `:436 decide_recovering_runs` 再决定是否可排队。当前外连接检查无 Job 的 accepted/running/unknown 操作，避免遗漏控制面副作用；只阻断所属 Run。这项通用修复必须保留。无法核对时保留 recovering/人工确认，不声称恢复成功。

## 8. WorkingContext、历史召回与压缩

`agent/working_context.py:628 assemble_basic_context` 从原业务表组织有界事实，`middleware/working_context.py:14 abefore_model` 加入附件目录、执行环境和 Session 图。CTFy 库存是其中独立插入的赛事字段，清理时只删这一段 import/query/field，保留其余上下文。

`middleware/context_builder.py:48 awrap_model_call` 按真实模型预算组织系统提示、授权/身份、动态状态和图视图；`context_updates.py:19 append_update` 以稳定消息追加新快照，`:35 retain_updates` 留存发送视图来源。动态状态不再不断改写历史 ToolMessage，固定前缀有助于供应商缓存。缓存命中由供应商实际返回，不由本地虚构。

`history_assistance.py` 与 `decision_memory.py:103 build_blackboard` 检索同 Session 执行证据，检查环境/授权/来源、已有可见性和预算；默认 `history_assistance_mode=memory`，可 off，Run 创建时固定。`decision_memory_mode=current` 与研究分支 `blackboard_v1` 并存，不等同跨 Session 自进化。

`compaction.py:43 GuardedSummarizationMiddleware` 在预算触发处摘要，保留来源范围、原文工件和工作摘要版本；摘要失败有显式错误，不得伪造“已压缩”。图维护回合与普通测试回合有独立工具约束。已有工程测试不能证明记忆/双图提升真实解题成功率或成本表现。

## 9. 信息图、攻击状态图与证据权限

唯一图文档是真实业务表 `app.session_graphs.document`，不是 LangGraph 内再存一份可写图，也没有独立图数据库。`contracts/session_graph.py` 约束 Entity/Relation 和 AttackState/Attempt：信息边连接 Entity；攻击边连接 State；State 用 entity_refs 跨图引用信息实体；Attempt 保存 outcome 和真实 source_refs。

Main `tools/session_graph.py` 的 get_graph/update_graph 经 `domain/session_graph.py:286 update_graph` 原子写入，检查 expected revision、writer fence、page_id 与 source 所属 Session。来源可用不代表语义被独立验证。`graph_sync.py` 提供有限历史核对与回执，纯查询不能推进确认游标。

通用 `graph_overview/graph_query/read_shared_graph` 由 `domain/graph_read.py:35,93,175` 实现确定性索引、分页与 revision 检查；Main 和 Worker 共用读取语义。Worker 回调 `domain/worker_graph.py:28 handle` 同时检查 HMAC、远端任务/Worker/context、父 Run、授权快照，只允许读，没有 update_graph。Main 图维护权和 Worker 只读权必须保留。

风险：图是模型维护的工作资料，结构合法不保证漏洞判断正确；大图依赖预算/分页；旧页面游标过期须刷新。11 月 18 日共享图报告记录合成工程验收，不构成真实 CTF 效果证明。

## 10. Artifact、Attachment 与跨环境文件

`evidence/artifacts.py:73 ArtifactStore` 按内容哈希保存原字节、元数据和脱敏读取视图，路径限定在数据根。ArtifactRow 记录归属、hash/size/key、可读性与来源；API 和模型按 owner/Session 校验读取。长工具输出、模型最终回答和 Worker 可见正文均可落工件，checkpoint/events 只保留摘要和引用。

附件上传经 `api/attachments.py:82 upload_attachment` 和 `domain/attachments.py` 校验文件名、配额、Session、哈希；受限解析与 PE/ELF 静态分析分别在 `attachment_parser.py` 和 `domain/binary/`。静态分析不执行上传程序，也不等同完整反编译。临时附件、bound 附件及解析状态分别管理。

`tools/attachment_delivery.py:29 deliver_attachment` 以稳定身份将原字节交付 Kali 输入文件接口；Main 用 materialize_attachment，Worker 经 attachment_ids/handoff 得到路径、path_base 和 execution_context。交付重放核对原哈希/回执，不重复传输未知操作。

CTFy 下载额外经过 `domain/ctfy_attachments.py:19 decode_file/:53 import_download`：严格 UTF-8/base64、长度/可选 SHA 校验、写 CAS/AttachmentRow、保留 response_artifact_id。此文件只有平台工具调用，属于适配器；删除它不应删除通用 Attachment 或 materialize/Worker 交付。已有 `source=ctfy_mcp` 的历史附件仍应能读取。

## 11. PostgreSQL 与主要数据表

业务 ORM 见 `persistence/tables.py`，主要表组如下。

| 表组 | 作用 |
|---|---|
| projects / sessions / runs / commands / identities | 组织、阶段、用户控制、身份与授权 |
| tool_operations / tool_jobs | 逻辑操作身份、回执与 Job 投影 |
| execution_resources / execution_wait_sets / execution_delegations | 执行资源、等待与授权委托 |
| execution_event_receipts / cursors / delivery_batches | 事件接收、游标和可靠增量投递 |
| execution_templates / execution_template_versions | 可复用的执行模板 |
| artifacts / attachments / attachment_analyses / report_versions | 文件、分析和报告版本 |
| model_calls / price_catalog_versions / events / spans | 物理模型调用、价格快照、事件与可观测性 |
| session_graphs / session_graph_receipts | 双图真源、版本与同步页回执 |
| agent_delegations / delegation_collaboration / delegation_evidence_reads | Main→Worker 委派、消息/发现、来源读取记录 |
| assets / leads / findings / verifications / coverage / observations 等 | 历史及部分领域记录；存在表不意味着新任务默认启用旧协议 |

框架 checkpoint 和 memory 使用独立 schema/连接；Worker 使用 ultra_worker；Executor SQLite 独立。`persistence/bootstrap.py:34 assert_business_schema_current` 只读核对迁移版本，不在 API/Runner 启动时隐式改表。

静态解析当前迁移的 revision/down_revision 得到三个 head：`ab71c0d28e44`、`b903eaf18201`、`d240a68c917e`；这是代码迁移图，未连接数据库确认 installed revisions。框架初始化另由 db-init 处理。持续比赛没有独立表、列或迁移：主要内容在 runs.config_snapshot JSONB、tool_operations 的 JSONB 及既有事件/工件。移除功能不要求默认改库或删除历史 JSON。

## 12. API、前端与工具来源

FastAPI `api/app.py:86 create_app` 统一挂鉴权、异常、路由、SSE 和静态控制台；lifespan 管数据库等资源，不承载 Main 图执行。`routes.py` 提供项目/Session/消息/控制/计划/snapshot/事件；attachments、execution、delegations、worker_*、model_settings、skills 为独立模块。API 类型由 OpenAPI 生成，`web/src/api/generated/schema.d.ts` 是生成物，不能手工维护第二套协议。

`web/src/console/useWorkbench.ts` 管创建、草稿发送、消息幂等、订阅与控制；ChatView、Workbench、Ultra、Attachments、SessionGraph 分别显示对话、任务详情、委派、附件和图。前端允许统一 Ultra 新任务，历史 Standard 仅可查看，后端 `routes.py:541`、`run_state.py:311,349` 也拒绝旧 Standard 恢复。README/architecture 中“Ultra 可选 / Standard 可运行”等段落已经落后于真实代码，应后续修订。

Main 工具由 `tools/registry.py:200 build_tools` 按 ToolSelection/capabilities 注册：HTTP、浏览器、文件、证据/历史、Job/执行资源、命令/脚本/监视、PTY、环境/模板、可选计划、双图、Skills、静态附件分析与 Ultra 委派。knowledge 受 blind_test 控制，verification 默认不注册，completion 工具已退役。Worker 使用 Pi 基础工具、证据、协作、Skills 与只读图，不直接注册 CTFy。

当前 MCP 实现只有 CTFy 的有限 Streamable HTTP 客户端，源码未发现独立通用 MCP server registry 或官方 MCP SDK 依赖。它动态发现远端目录，通过三个固定 Main 包装工具调用，平台 Schema 供模型参考/服务端校验；这不代表任意 MCP 服务可接入。协议细节和未来可复用部分见清理报告。A2A、Executor HTTP 和 Skills 均不能误称为 MCP。

## 13. 模型网关、缓存、计费与异常恢复

`models/provider.py:46 ModelBinding` 将 provider/model/endpoint/profile/预算等写入 Run 快照，模型 Key 由受控设置读取，不写 A2A Task 或 Executor。模型配置、发现和目录管理在 `config/model_settings.py`、`model_discovery.py`、`api/model_settings.py`。Windows 有 DPAPI 路径；Linux 使用独立文件与权限，不能宣称全部部署均加密。

Worker 通过 `api/worker_model.py:23` 的回环私有接口获取所属 Main Run 的绑定和 Key，校验独立服务令牌与父委派状态；`worker/src/shared-model.ts`、`config/worker_model.py` 解析共享设置。在途任务维持父快照，新阶段使用新默认。工厂 Ultra 提示仍有“Worker 使用独立配置模型”的旧文字，实际默认共享绑定；这是文案技术债。

Main `models/invocation.py:48 invoke_attempt` 是公共传输重连层，连接异常/可恢复 HTTP 状态重试只重发模型请求，不重跑图或工具。524、最少 120 秒退避、Retry-After/结构化 retry_after 支持是通用修复，应保留；等待检查取消/围栏。每个物理尝试单独入 model_calls，失败用量未知不写 0。

`ResponseRecoveryMiddleware` 负责空响应、截断、损坏工具调用等质量问题，拒绝不完整调用；耗尽抛 ModelResponseUnavailable。普通 Run 当前仍进入 failed；持续比赛额外持久化有限重试。两层恢复不可混为一谈。401/403/明确拒绝不能直接塞进自动重试。Worker 原生 Pi transport 有自己的错误和白名单诊断入 ultra_worker.model_calls，不能假设它继承 Python 524 重连或具备相同自动恢复。

`observability/costs.py` 规范化输入/输出、reasoning/cache read/cache write 等真实字段，价格目录和实际/估算费用分开；API 汇总 Main/Worker 用量。前缀缓存优化靠稳定系统提示和追加历史，不是本地答案缓存；真实命中率需真实调用返回。当前模型权限、余额、会话有效期与实际费用均未现场核对。

## 14. 开发与部署结构

Windows 原入口 `start-workbench.cmd` 仍调用 `.venv` 下 `scripts/start_workbench.py --executor-docker`；`start-workbench-docker.cmd` 转发同一入口。启动器检查/启动基础设施、Worker、API 和独立 Runner；配置及运行数据由 WORKBENCH_DATA_ROOT 管理。`--api-only` 仅查看/烟测，正常入口可能恢复旧队列，本轮没有执行。

根 `compose.yaml` 是 PostgreSQL 16.4-alpine，本机 loopback 55432；`compose.kali.yaml` 提供持久化 Kali 数据/SSH hostkeys、loopback SSH 2222 和健康检查。`scripts/kali_docker.py` 负责配置、凭据保留、主机身份、启动及可选 CTFy VPN overlay。Kali 镜像具备通用 Web/Pwn 工具链，不能因带 VPN 支持就整体删除。

Linux 新增部署在 `/opt/rexak-agent`，systemd 文件位于 `deploy/linux/`：API、Runner、Worker 依赖 rexak-infrastructure；环境文件为 `/etc/rexak-agent/workbench.env`，数据库环境独立，数据 `/var/lib/rexak-workbench`。服务包含权限、可写路径、进程/内存和日志边界，具有通用部署价值。

同目录的 CTFy VPN socket/broker、compose.vpn overlay、tpctf-answering 和固定网关导入器属于赛事相关；主 compose 的项目/容器/volume 使用 tpctf 名称，但其中可能持有全部生产数据。更名可能创建空卷，不能视为简单文字替换。`open-tpctf-console.cmd`/PS1 通过 SSH 18770 转发控制台，不是本机 Rexak Agent 入口。

本轮未取得任何在线容器、进程加载版本、安装文件哈希、活动 Run/Job、WireGuard 接口/路由/DNS、systemd timer 或日志状态。源代码 manifest 与历史部署一致性不能替代现场检查。

## 15. 交接重点、技术债与后续方向

| 优先事项 | 当前事实 / 建议 |
|---|---|
| 工作树保存 | 运行需要多个未跟踪生产文件；HEAD 不足以恢复，先建立完整可验证快照再清理 |
| 运行态重建 | 先恢复受信任的只读访问，再核对 API/Runner/Worker/Kali、活动任务与逐文件 hash；本轮没有部署结论 |
| 精准去赛事 | 优先移除 CTFy 平台、库存/关闭、持续策略、前端/API 参数；保留通用重连/unknown/后台隔离 |
| 文档一致性 | README/architecture 中 Standard 可运行、独立 Worker 模型等旧说法需对齐真实 Ultra/shared model |
| 可靠性边界 | unknown 结算缺通用外部平台适配；同 Run 细粒度依赖隔离和 Worker 无损恢复未完成 |
| 研究边界 | Decision Memory、双图和委派策略有工程实现，真实成功率/成本收益尚不能以现有资料直接证明 |
| 上下文 | Main 有摘要链，Worker 只做预算检查；历史存档和请求预算不同，保留相关修复 |
| 默认模型 | 比赛网关配置与业务 owner/数据权限分开审查，不能直接删除 Key、修改 owner 或重写旧 Run |
| 部署耦合 | VPN 位于镜像入口及 Compose；先保留卷/hostkey/数据，维护窗口再移除网络权限 |

本轮仅完成只读交接与清理设计。没有确认任何新实现通过测试，没有自动清理历史 Run、Checkpoint、Artifact、提交回执、成绩或生产配置。

## 附录：开始审计时的工作区明细

以下 35 项为开始审计时已有的 tracked 修改，均未由本轮更改。审计中对 848 个可访问源码、测试、配置和文档文件记录 SHA-256 并复核，未发现内容变化或缺失；该指纹范围不包含生产数据库、远端文件和所有 ignored 运行产物，不能称为全项目数据保全证明。审计新增仅为本次两份报告。

```text
docs/implementation-status.md
src/agent_workbench/agent/middleware/command_guard.py
src/agent_workbench/agent/middleware/response_recovery.py
src/agent_workbench/agent/middleware/working_context.py
src/agent_workbench/agent/prompts/system.py
src/agent_workbench/api/routes.py
src/agent_workbench/contracts/identity.py
src/agent_workbench/contracts/models.py
src/agent_workbench/execution/ctfy_mcp.py
src/agent_workbench/execution/ctfy_vpn.py
src/agent_workbench/models/invocation.py
src/agent_workbench/runtime/commands.py
src/agent_workbench/runtime/recovery.py
src/agent_workbench/runtime/runner.py
src/agent_workbench/tools/ctfy.py
tests/integration/test_attachment_materialization.py
tests/integration/test_execution_delivery_recovery.py
tests/integration/test_model_transport_reconnect.py
tests/recovery/test_recovery_order.py
tests/unit/test_ctfy_mcp.py
web/src/App.tsx
web/src/api/client.ts
web/src/api/generated/schema.d.ts
web/src/console.css
web/src/console/Attachments.test.tsx
web/src/console/Attachments.tsx
web/src/console/ChatView.tsx
web/src/console/Workbench.tsx
web/src/console/labels.ts
web/src/console/useWorkbench.test.tsx
web/src/console/useWorkbench.ts
worker/src/model-provider.ts
worker/src/pi-runtime.ts
worker/test/graph.test.ts
worker/test/model-provider.test.ts
```

开始时 src/worker/web/tests/scripts/deploy/migrations 范围还有 32 个未跟踪文件：4 个 CTFy/continuous 生产模块；deploy/linux 的 16 个部署/技能文件；scripts/open_tpctf_console.ps1；8 个后端专项测试（含通用 test_runner_probe_isolation）；3 个 Web 测试。它们的用途与清理分类见配套报告，不能只保存 tracked diff。根目录另有 open-tpctf-console.cmd、临时工具脚本和未确认文本/JSON，默认不删除。完整数万项材料应在下一阶段用安全快照清单保存，本报告不复制其中敏感内容或第三方依赖清单。
