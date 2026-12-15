# rexak-agent 简历材料审计与技术事实报告

审计日期：2026-10-27，北京时间。项目根目录：`C:\xjs\rexak-agent`。

本报告用于向简历撰写者和面试准备者提供事实，不是最终简历，也不作论文式创新性评价。

## 0. 审计口径、当前版本与主要结论

### 0.1 本轮做了什么

只读检查当前工作区、依赖声明、锁文件、核心源码、决策文档、已有测试日志和交付报告；以 PostgreSQL 的显式 `default_transaction_read_only=on` 连接查询历史数据，关键关联查询使用 `REPEATABLE READ, READ ONLY`。连接及查询设置超时。读取历史 Checkpoint、模型公开消息、请求 manifest 与本机 CAS 工件；计算哈希、统计代码和工具规模。未读取或展示供应商隐藏推理。

数据库和文件证据在本轮审计期间读取，最后补充核对截至北京时间约20:15；各查询为各自快照，运行中的其他进程可能继续改变历史未终态任务，不能把本报告当成永久静态数据库快照。CTF 样本的终态判断取本轮观察结果。

本轮未修改生产源码、配置、数据库或历史 Run；未启动 Agent、调用真实模型、连接 Kali/SSH/靶场、重启服务、运行测试或 Benchmark、提交或推送 Git。唯一新增交付文件是本报告。现有测试结果均明确标为历史执行结果。

证据等级：

- **源码确认**：工作区中存在实际入口与调用路径。
- **工程测试确认**：已有自动化/隔离联调记录；脚本模型和 Mock 不证明真实模型能力。
- **真实运行确认**：已有真实 Provider 调用、工具回执及可关联历史记录。
- **效果未证明**：缺少对照或语义验证，不能从“运行了”推出“提高了效果”。

### 0.2 当前版本必须这样理解

审计时 HEAD 为 `b7e0c2c`（2026-10-27 13:15:15 +08:00，提交说明为 attachment MVP/workspace code）。工作区不是干净状态：二进制分析目录、协议、迁移和测试等尚未提交；依赖、附件、工具注册、Prompt、前端和实现状态文档有进一步修改。**本报告以这些实际文件为准，不把 HEAD 当作全部成果。**

当前图状态版本是 **8**（`agent/state.py::CURRENT_STATE_SCHEMA_VERSION`）；Prompt 为 **18**。旧 README 中状态版本、强制规划、结束门禁、附件不支持二进制等描述不能覆盖最新实现。决策 0015 取代 0014 的结束工具/FinishGate 约定；0016 锁定 Session 双图权威归属。

重要的部署时间差：

- 10 月 26 日 Memory 桌面/Kali验收是已有历史证据，不是本轮现场重验。
- 10 月 27 日 16:51 左右二进制交付报告记录“日常实例未切换”，在那个时点成立。
- **本轮日常库实查已是 `b903eaf18201`、`d240a68c917e` 两个迁移 head，存在 attachments / attachment_analyses 表。**
- 18:33:41 创建的真实 Run `71d689d0-b455-47b9-9d27-4bfae9c4106c` 已实际调用二进制工具，Prompt 18，装配指纹 `loaded-runtime-v2:b0e99c9986a206b2f83f94080d5adebc2d782702`。所以“仍完全没有生产迁移/工具从未用于真实任务”已过时。
- 这只能证明迁移和相关运行路径已使用；本轮没有重验桌面启动流程、全部前端交互、Kali 安装文件或当前常驻进程的全部加载代码。不能把局部运行证据扩大为全面部署验收。

### 0.3 最适合简历的结论

这是一个以官方 `create_agent` 为唯一主循环、面向授权 Web/API 黑盒测试的**单主 Agent 工程系统**。最有价值的是：独立持久 Runner 与远程执行可靠性、证据驱动的历史投影与上下文管理、可以用真实 CTF 轨迹复核的多阶段工具执行闭环。

双图和二进制分析有实际实现价值，但不能宣称双图提高了解题率、已经完成证据驱动动态自反思，或 Agent 已自主解出二进制 CTF。

最近真实样本：13 条取 Flag 任务记录，12 条有明确授权目标；9 条有实际工具 Flag 输出，5 条另有内容相符的来源 Artifact，8 条 Flag 输出任务已 completed；未发现平台提交正确记录。这里统计的是任务记录，**不是已去重的题目成绩**。

## 1. 项目定位与解决的问题

### 1.1 它是什么 Agent

rexak-agent 是个人使用的 Web/API 自主黑盒安全测试工作台，允许用户提交目标及约束，由模型根据工具反馈选择下一步探测、记录调查资料并输出结果。它已扩展控制端附件读取和 PE/ELF 静态分析，因此不再只有网络探测能力，但主定位仍是安全测试 Agent 工程。

它不是独立漏洞扫描器、全自动红队平台、通用多 Agent 编排框架或漏洞确认研究模型。CTF 多阶段成功体现“模型 + 工具 + 执行和状态底座”的组合能力，不能全部归因于自研算法。

### 1.2 相比直接让大模型测试目标，解决了什么

| 常见问题 | 当前系统提供的能力 | 仍不能保证的事情 |
|---|---|---|
| 浏览器关闭、请求断开后任务丢失 | API 与 Runner 分离，业务指令持久化，Checkpoint 恢复 | 任意版本/任意损坏状态都能恢复 |
| 网络断开后重复提交有副作用操作 | 稳定 Operation 身份、执行台账查询、unknown 保留 | 远端副作用必定可判定；模型不会发起语义重复的新调用 |
| 用户暂停或改变方向后旧响应继续执行 | owner generation、租约、control_version、执行端 fence | 在已执行操作上撤销真实副作用 |
| 对话变长后重要结果难以找回 | Artifact 归档、有界读取、结构化历史选择、摘要来源 | 模型必定理解并正确利用召回结果 |
| 工具成功被当成漏洞确认 | candidate/verification 边界，真实执行状态与模型结论分开 | 所有漏洞类型都有独立验证器 |
| 无法解释结果来自哪次操作 | ToolCall → Operation → Job/Resource → Artifact/Checkpoint 关联 | 所有通用命令输出都已自动转为控制端 Artifact |
| 工具权限不透明 | Scope、身份、能力预检、会话归属、trusted 执行模式 | 通用脚本具有内核级出站隔离 |

### 1.3 相比简单 ReAct 示例新增的工程层

不是重新发明模型—工具循环，而是在其外侧实现持久生命周期、控制竞态处理、远程执行台账、恢复与证据引用，并在 middleware 中建立请求预算、历史投影和可观测性。需要重点讲清“框架负责执行图，项目负责真实业务与远端副作用边界”。

## 2. 当前真实架构与调用链

### 2.1 文字架构图

```text
用户目标 / 追加指引 / 附件 / 暂停恢复取消
    │
React Console（REST + SSE + 断流快照恢复）
    │
FastAPI 控制端
    ├─ 校验本地会话、Origin/CSRF、Idempotency-Key、归属
    ├─ 持久化 Project / Session / Run / Command
    └─ 提供快照、消息归档、工具活动、用量、工件授权读取
                  │ PostgreSQL app schema
独立 asyncio Runner
    ├─ 选择可推进 Run，领取 lease，独立心跳，固定 owner_generation
    ├─ 消费 Command，固定本次模型请求的 control_version
    ├─ 按 Session.thread_id 加载 Checkpoint、迁移兼容状态
    └─ open_agent_runtime → 官方 LangChain create_agent
           │ LangGraph 执行图：消息 / 可选 Plan / Focus / 摘要 / 分段状态
           │
           ├─ WorkingContext：只读运行目录、附件目录、双图/待审页
           ├─ ResponseRecovery：响应协议恢复；有限 GraphReview
           ├─ ContextBuilder：完整请求预算、长正文归档及请求投影
           ├─ HistoryAssistance：当前请求可见性去重、历史元数据增量参考
           ├─ ModelObserver：真实调用台账、Usage、manifest、公开正文归档
           └─ 模型选择工具 → ToolDispatchMiddleware
                    ├─ 参数/能力/租约/暂停取消/版本检查
                    ├─ 本地工具：计划、图、附件、二进制、证据查询
                    └─ 远端工具：持久化 Operation 身份与请求 digest
                              │ HTTP over asyncssh SSH tunnel
                      Kali Executor FastAPI
                         ├─ HTTP / Playwright / 工作区文件
                         ├─ command / script / PTY / watch
                         └─ SQLite Ledger + 输出文件 / 执行资源
                              │
                  Job / Resource / Output / Artifact / Events
                              │ 状态同步、输出分页、工件校验入库
                      ToolMessage 回到官方图
                              │
                  下一请求：原回执 + 工作目录 + 必要历史参考
                              │
             模型无工具最终回复且官方图 END
                              │
          Runner 保存最终文本，再检查真实未决执行/控制边界
          ├─ 无未决执行 → completed / model_finished
          ├─ Job / WaitSet 未决 → waiting_tool
          └─ 无法核清的 Operation / 有限资源 → recovering
```

### 2.2 实际入口地图

以下路径均相对 `C:\xjs\rexak-agent`；函数名是当前工作区可检索入口。

| 环节 | 代码及入口 |
|---|---|
| 创建任务/阶段、消息、运行控制 | `src/agent_workbench/api/routes.py::create_session / pause_run / resume_run / cancel_run`；`runtime/commands.py::submit_message / submit_control` |
| Run 的持久状态和所有权 | `domain/run_state.py::claim_run / is_current_owner / set_run_status / bump_control_version / create_run` |
| 轮询与并发调度 | `runtime/runner.py::AgentRunner.step / serve / _serve_sessions / _drive / _heartbeat / _run_segments` |
| 唯一 Agent 装配 | `agent/factory.py::open_agent_runtime / build_agent_middleware`，实际调用 `langchain.agents.create_agent` |
| 请求前控制固定 | `agent/middleware/command_guard.py::CommandGuardMiddleware` |
| 模型工具选择 | 模型产生原生 ToolCall；`tools/registry.py::default_selection / build_tools` 提供真实 Schema |
| 工具边界 | `agent/middleware/tool_dispatch.py::ToolDispatchMiddleware._dispatch_tool_call` |
| 持久操作身份 | `tools/operation.py::OperationRegistry.prepare`；`persistence/repositories.py::ToolOperationRepository` |
| 通用执行派发 | `tools/execution_dispatch.py::prepare_execution_operation / sync_fence / dispatch_operation` |
| HTTP 派发 | `tools/http.py::http_request`、`tools/remote.py`；`execution/client.py::HttpExecutorClient.submit` |
| 通信 | `execution/tunnel.py::SshTunnel`；`execution/client.py::HttpExecutorClient` |
| 执行端 | `executor/src/workbench_executor/api.py::create_job / _run_job / _run_http_job`；`execution_api.py::create_router`；`ledger.py::Ledger` |
| 输出与证据 | `tools/jobs.py::read_job_output / export_execution_output`；`evidence/artifacts.py::ArtifactStore` |
| 结束收尾 | `runtime/runner.py::_resolve_after_segment / _archive_final_response / _finalize` |
| 恢复 | `runtime/recovery.py::recover_stale_runs / reconcile_remote_jobs / run_startup_recovery / decide_recovering_runs` |
| 控制台真实数据 | `web/src/console/useWorkbench.ts::useWorkbench`，`web/src/api/client.ts`，`api/routes.py::session_snapshot / session_events` |

### 2.3 单 Agent、Planner 与 LangGraph 的准确归属

当前是**单主模型 Agent**，没有独立 Planner 模型，也没有 Planner/Executor 双 Agent 协作主循环。模型在普通工具循环内自己决定行动；`update_plan` 是可选工作记录工具。

`create_agent` 提供官方模型—工具路由、消息协议和图装配；LangGraph 提供底层状态图、执行和持久恢复能力；项目用自定义 state、middleware、Runner 和执行协议承接真实工作。

存在 `graph_review`、摘要等额外模型调用阶段，不能因此宣称“多 Agent”。GraphReview 使用限制为 get_graph/update_graph 的维护请求，不是独立 Planner，也不能把其调用次数隐藏在成本之外。

### 2.4 数据的权威归属

| 存储 | 保存什么 | 不应混淆为什么 |
|---|---|---|
| PostgreSQL `agent_checkpoint` | 框架 Checkpoint、消息、Plan/Focus、摘要、图执行边界和 pending writes | 不是远端真实执行状态台账 |
| PostgreSQL `app` | Session/Run/Command、操作/Job 本地投影、附件、工件元数据、双图、用量、事件、报告和旧领域记录 | Operation/Job 投影不保证此刻远端状态已核清 |
| PostgreSQL `agent_memory` | LangGraph Store 的跨任务经验存储 | 不等于当前 Decision Memory；盲测默认限制跨任务经验 |
| 控制端 ArtifactStore | SHA256 CAS 原件、响应正文、来源归档、manifest、报告、附件和解析索引 | CAS 中有文件不代表已具备 ArtifactRow/验证证据 |
| Kali SQLite Ledger / 输出目录 | 执行端操作、Job/Resource、进程生命周期、输出与游标 | 不交给模型或控制端业务表重新猜测 |

`Session.thread_id` 是稳定图线程，一条 Session 可以先后产生多个 Run；暂停恢复沿同一个 Run/thread，完成后的新阶段可以新建 Run 并沿用 Session/thread。Run 固定模型/Provider 等快照。不能把 Session、Run、Thread 都叫一次独立任务而重复计数。

## 3. 技术栈：只列实际参与实现者

| 层 | 实际依赖及用途 |
|---|---|
| 语言与依赖 | 控制端 Python 3.12 基线；包声明 `>=3.12,<3.14`，执行岛历史验收为 Kali Python 3.13；uv/uv.lock |
| API | FastAPI、Uvicorn、Pydantic v2 / pydantic-settings；本地 Cookie、Origin、CSRF 和幂等协议 |
| Agent | LangChain 1.x `create_agent`、LangGraph、langgraph-checkpoint-postgres、langchain-openai 及 Provider 适配 |
| 并发与通信 | asyncio、httpx、asyncssh；独立 Runner、SSH 本地转发后的 HTTP 协议 |
| 数据 | PostgreSQL、psycopg/pool、SQLAlchemy async、Alembic；Executor 使用 aiosqlite/SQLite |
| 执行 | Playwright/Chromium、Python/bash 命令与脚本、PTY、pyte、regex 超时、有界输出存储 |
| 证据与运维 | SHA256 CAS、structlog、Typer、YAML；Docker Compose 用于本地 PostgreSQL，不把整个执行环境说成容器强隔离 |
| 附件 | pypdf、python-docx、Pillow；静态提取与元数据验证 |
| 二进制 | pefile、pyelftools、Capstone、psutil；本机已装版本的历史交付记录为 2024.8.26 / 0.33 / 5.0.9 |
| 前端 | React/ReactDOM 19.3、TypeScript 5.9.3、Vite 8.3.4、pnpm；原生 fetch/EventSource/XHR；openapi-typescript 生成契约 |
| 测试 | pytest、pytest-asyncio、respx、Ruff、Pyright；Vitest、Testing Library、jsdom |

`@xyflow/react` 在依赖与旧 PlanGraph 中存在，但新主页面未引用旧 PlanGraph，不能把它写成当前控制台已投入使用的双图交互引擎。没有检索向量库、Embedding、Ghidra、radare2、Neo4j 或新训练模型的生产实现依据。本轮不调查外部 Benchmark 接入与成绩。

## 4. 功能实现、验证与成熟度

| 能力 | 当前实现 | 已有验证 | 边界 |
|---|---|---|---|
| 主 Agent 与工具循环 | 已实现，官方 create_agent 唯一路径 | 确定性集成 + 多条真实 CTF | 框架循环不是自研发明 |
| 可选 Plan / Focus | 已实现，Checkpoint 权威，修订并发检查 | 计划专项/集成记录 | 本轮 13 条样本均 plan=[]、无显式 Focus 更新，不能说这些成功依靠动态结构化计划 |
| 持久 Runner、租约、心跳 | 已实现 | 集成/恢复测试与真实运行 | 不等于任意故障的 exactly-once 保证 |
| 暂停、恢复、取消 | 已实现，分开状态及最终确认 | 后端测试、历史实操；真实样本有暂停/后台唤醒 | 新控制台完整实时暂停恢复端到端仍有验收缺口 |
| Kali HTTP/脚本/命令/文件/浏览器 | 已实现，按能力和 trusted 开关 | 历史部署验收、真实工具轨迹 | 本轮禁止连接 Kali，未现场复核 |
| 证据 CAS / 查询导出 | 已实现 | CTF 工件哈希与读取链 | 命令输出默认并非全部自动导成 ArtifactRow |
| Decision Memory 生产投影 | 已实现，当前真实 Run 为 memory/current | 去重/召回回归 + 请求 manifest | 不证明模型决策质量提升 |
| 双图存储与同步 | 已实现，真实 Run 非空 | 来源/结构测试与写读轨迹 | 模型语义可靠性、净收益未证明 |
| 上下文预算与摘要 | 已实现 | 工程测试、来源归档机制 | 最近样本未触发裁剪，不宣称有本组真实压缩恢复收益 |
| 附件 | 已实现且已有真实绑定/读取 | 隔离 HTTP、组件回归、真实任务 | GUI 全量验收、OCR/图片语义未完成 |
| PE/ELF 静态分析 | 已实现，真实样本和真实任务已调用 | 46 项定向、真实文件工具验收 | 独立模型试验未完成；实际 CTF 仍 paused，无 Flag |
| 全栈控制台 | 已实现主要管理/查看/控制入口 | 真实历史数据与部分操作验收 | 完整实时模型—Kali端到端、部分编辑功能未验收 |
| 独立漏洞确认 | 有旧协议/窄验证器和报告逻辑 | 既有专项测试 | 当前主循环专用 Verification 关闭，不是全漏洞自动核验系统 |
| 新证据驱动动态自反思 | 下一阶段规划 | 无实现完成/效果证据 | 不能用旧 passive 代码代替新机制交付 |

## 5. 自主任务规划与可靠执行

### 5.1 模型怎样决定下一步

System Prompt 提供目标边界与工作原则；当前用户目标、约束、可选 Plan/Focus、运行目录、消息和工具反馈进入请求。模型通过工具 Schema 产生原生 ToolCall；程序校验与执行，而非用固定漏洞 DAG 决定攻击路线。

PlanStep 表达步骤、状态、理由、可选线索/证据和恢复说明；Focus 表达当前调查意图；WorkingContext 是临时只读目录，不是独立可写记忆。三者不能混用为“独立规划器”。

`tools/planning.py::normalize_steps / apply_plan_update`：每次最多 20 步，局部 upsert，稳定 step_id；Plan/Focus 共用 expected_plan_revision。同批多个 update_plan 在派发前全部拒绝；不允许并行写者相互覆盖。更新通过 LangGraph `Command(update=...)` 提交，修订正文以不可变工件链留存；以 Checkpoint 引用作为生效依据，工件先存在不代表计划已提交。

追加用户消息由 `runtime/commands.py::submit_message` 持久化，在请求前由 CommandGuard 消费；control_version 固定在模型轮次开始时。运行中的方向改变使旧 ToolCall 失效。完成阶段收到新目标则新建阶段 Run，而不是改写已完成 Run 的历史目标。

**当前没有业务目标完成审批门禁。** 0015 规定模型自然结束即可提交最终文本；Runner 只核对运行安全、指令和未决执行。PlanStep.done、模型最终报告和 completed 均不表示漏洞已验证或目标实际成功。旧 FinishGate/CompletionProposal 字段只是历史兼容。

### 5.2 为什么 Runner 独立于图 Node

Runner 要持有进程级运行所有权、独立心跳、外部客户端、暂停取消、远端状态同步和异常恢复，这些职责不应被塞进可重放的图节点或 API 请求。图内使用可序列化状态；连接、SSH、数据库和 Toolbox 通过 RunContext 注入。

`AgentRunner._drive` 领取 Run；`_heartbeat` 在模型/工具耗时期间续租；`_run_segments` 驱动官方图。`SegmentMiddleware` 只在完整 ToolCall/ToolMessage 结算边界计数，以稳定 AIMessage ID 防止重复计数，到段预算后正常 yield；Runner 区分分段让出和模型结束。不是给整个任务增加总费用/总时长硬上限。

### 5.3 暂停、取消、恢复

| 控制 | 实现语义 |
|---|---|
| pause | 进入 pausing，再在合法边界转 paused；阻止新派发，已运行工作另行核对，不把暂停等于杀死所有进程 |
| resume | 读取已有 Run/thread/checkpoint；检查状态版本、未知执行及必要确认，不把旧任务重置成新任务 |
| cancel | 进入 cancelling，沿 Job/有限资源/保留资源终止链核对，确认后才 cancelled |
| API 重启 | 已提交 Command/Run 保留；API 不承载整段执行，断开网页不终止 Runner |
| Runner 重启 | stale lease 恢复、远端 Job 对账、Checkpoint 边界与兼容状态核对，不能直接假定未执行 |
| 超时/断网 | 分开 Provider、数据库、图步数、上下文溢出和执行不确定；保留记录进入 recovering/waiting_user等，不统一吞成空结果 |

源码：`runtime/recovery.py`、`runtime/jobs.py::probe_and_wake`、`runtime/execution_events.py`、`agent/state_migration.py`、`agent/checkpoint_boundary.py`。状态版本 1—7 有显式迁移适配到 8；无法保持待执行节点/消息边界时拒绝恢复，不能把“存在迁移函数”说成“任意旧状态都可无损恢复”。

### 5.4 最有技术挑战的三个机制

#### 机制一：旧响应与真实副作用之间的并发控制

**问题**：用户暂停、取消、追加指引或 Run 被接管后，先前模型响应可能迟到。只在请求开始检查一次，会执行已过期方向的操作。

**方案**：短事务 Run lease + owner_generation；请求前 pin control_version；工具派发前复核所有权和版本，工具内部在远端提交前再核对，返回后再核对；通用执行同步 Session fence；终结 Run 时按 Session→Run 锁顺序再检查控制边界。

**核心代码**：`domain/run_state.py::claim_run`；`CommandGuardMiddleware`；`ToolDispatchMiddleware._dispatch_tool_call`；`tools/execution_dispatch.py::sync_fence`；`AgentRunner._assert_dispatch_allowed / _finalize`。

**实际效果**：过期响应得到合法 ToolMessage 拒绝回执，已发生的副作用保留原身份，不把迟到结果直接混入新决策；相关工程回归覆盖控制竞态。真实 CTF 有暂停和异步工作，但本轮没有重演竞争窗口。

**限制**：不能撤销已经执行的动作；程序边界不等于通用脚本内每条命令的内核级授权。

#### 机制二：不确定远端执行的稳定身份与恢复

**问题**：提交时断网，控制端不知道目标是否已执行；直接重发可能重复副作用。

**方案**：`(run_id, tool_call_id)` 查询持久操作；参数 digest 相同复用 operation_id，不同则冲突；短事务先落库再提交；Executor Ledger 以稳定身份保留回执；不确定时查询原操作/资源，不盲目重做。

**核心代码**：`OperationRegistry.prepare`、`ToolOperationRepository.prepare`、`tools/remote.py`、`tools/execution_dispatch.py::dispatch_operation`、`execution/client.py`、Executor `ledger.py::Ledger`、`runtime/recovery.py::reconcile_remote_jobs`。

**实际效果**：S2-045 旧 Run 在最终回复已保存时仍因两个 unknown Job 保留 waiting_tool；近期 `b94c065b` 的三条 unknown 也未被后续独立成功改写为“已成功”。

**限制**：不是分布式 exactly-once。模型新的 ToolCall 仍是新 Operation，不做命令文本语义去重。unknown 可能长期不能核清，用户显式重新测试与运行恢复必须分开。

#### 机制三：模型自然结束与真实执行收尾分开

**问题**：模型已经给出最终报告，但后台工作或 unknown 未决；直接 completed 会掩盖真实执行状态。

**方案**：官方 END、无后继节点、最终 AIMessage 无未结算工具调用后先归档真实回复，再查询 Job/WaitSet、无 Job 的未决 Operation 和有限 Resource，最后在锁内复核租约代次/控制版本。

**核心代码**：`AgentRunner._resolve_after_segment / _archive_final_response / _finalize`；`runtime/jobs.py::run_has_pending_work`。

**实际效果**：同一系统能显示“模型回复已保存，执行状态待核对”；既不丢最终文本，也不把 waiting_tool 冒充完成。最近缺少目标的任务也会 model_finished，说明 completed 从定义上就不是攻破成功。

**限制**：不审查最终报告的业务正确性、引用是否真正支持每个结论或是否及时停止；这些仍有真实质量缺口。

## 6. 工具、远程执行与安全边界

工具由 LangChain `@tool` 和 Pydantic Schema 定义，`registry.py` 按能力选择；ToolDispatch 对参数形态、退役参数、同批写者、能力、所有权及控制状态进行额外检查。结构化参数合法不代表动作语义正确。

HTTP/浏览器/工作区文件走远端 Job 协议；命令、脚本、PTY、监视等走 `/execution/v1` 子协议。Windows 通过 asyncssh 隧道上的 httpx 客户端访问 Kali 服务，校验协议、executor_id/boot身份和能力；不是将模型生成 Shell 放在 Windows 直接执行。附件解析/二进制 worker 是控制端受限本地静态处理，不能误说所有工具都在 Kali。

| 对象 | 准确职责 |
|---|---|
| ToolCall | 模型这一轮调用的原生身份和参数 |
| Operation | 一次持久逻辑外部操作；关联 Run、工具调用、参数 digest、Scope/Policy版本、上下文和结果引用 |
| Job | 执行端接收/执行/结束及同步状态；控制端保存最后观察投影 |
| Resource | 长于一次请求的命令、脚本、PTY、monitor等实际资源，包含输出和生命周期 |
| Artifact | 不可变内容和哈希 + 来源、权限、可用性等业务元数据；不是“看到一个 UUID 就算证据” |

Scope 由用户指令或显式 scoped规则与 revision 管理，目标映射区分 Windows 主机、Kali岛和目标服务的 localhost。HTTP/浏览器检查范围与重定向，附件/图/工具结果不能扩授权。API Cookie/CSRF、owner/Session、工具资源归属与证据读取权限是不同层的控制。

通用执行仅在执行端声明子协议、显式 trusted、能力预检通过时开放，发行缺省 disabled。**trusted 命令没有系统级出站隔离保证**，不能说任意模型脚本都被完整 Scope 沙箱约束。控制端模型 Key/数据库凭据不下发 Executor；模型设置历史实现用 Windows DPAPI保存本机密钥，不在本报告展示值。

## 7. Decision Memory：生产机制、证据与限制

### 7.1 当前准确入口

“MemorySelector”是机制名称，生产源码的主要实现是 `domain/decision_memory.py::read_snapshot / select_memory / compare_dimensions`，不是必须存在同名类。

`agent/decision_memory.py::build_blackboard` 构建一次请求期 `DecisionBlackboard`；`agent/history_assistance.py::memory_view` 完成可见性比较和精简投影；`middleware/history_assistance.py::HistoryAssistanceMiddleware.awrap_model_call` 在 ContextBuilder **之后**、ModelObserver **之前**投递。`contracts/decision_memory.py` 定义结构。

早期 `blackboard_v1` 是 ContextBuilder 中的独立实验装配；当前生产 `history_assistance_mode=memory` 强制沿 `decision_memory_mode=current`，不能把这两条装配路径的实验效果互相替代。当前源码缺省 assistance 为 off，但本轮真实 CTF 的 Run 快照实际为 memory；配置缺省值和真实启用状态需要分开说。

### 7.2 为什么不是普通历史/Checkpoint 的重复建设

Checkpoint解决“图上存了什么和下一步从哪里继续”，不自动完成跨 Run执行记录关联、条件变化比较、工件状态查询、当前请求可见性判断和预算选择。普通历史可能被裁剪、摘要替换，通用命令的真实状态还可能在历史消息写入后变化。

Decision Memory 不另建可写记忆库，而是从已有权威来源生成当次请求的只读投影：把模型声明、原操作、最后观察 Job/Resource、Artifact目录和当前条件分开表示。它仍依赖模型主动读正文，不负责把元数据自动变成漏洞结论。

### 7.3 如何选择相关历史

1. 验证实际请求的 Session/Run/control_version、可信用户消息来源与 Focus新鲜度。
2. 在一致只读快照中读取当前 Session 的历史 Operation（跨其所有 Run）、Job/Resource、Artifact元数据、双图声明和必要领域来源。
3. 优先使用 typed ref、真实 source_refs闭包、有效 step/lead、明确 endpoint/identity关联；不按图标签相似度合并事实。
4. 没有稳定锚点时使用最近执行导航和本地未决目录，不把“未选中”写成“没有历史”。
5. 按真实活动变化、未决和新证据等排序，逐条尝试预算；某条过大继续检查后续候选，不让最早的大条目永远占位。
6. 新连接复核当前控制/授权边界，避免把 RR旧快照当作最新权限。

条件比较输出 `comparable_same / changed / insufficient`，覆盖已有 method/endpoint、identity/auth revision、Scope/Policy、映射、环境等可用结构信息；**不是测试等价判定**。脚本没有结构化目标信息时保留 insufficient，不从命令文本臆测认证或环境。

### 7.4 来源与状态如何区分

| 层次 | Memory能确认什么 | 不能推出什么 |
|---|---|---|
| Operation 状态 | 原工具身份、结果标量、关联来源 | 漏洞成立 |
| Job succeeded | 本地最后观察到执行端报告结束成功 | 目标一定被攻破 |
| Job unknown/uncertain | 状态不确定，需要原身份核对 | 已失败、未执行或可安全重试 |
| Artifact存在/哈希 | 有该来源的内容对象与元数据；选择时主要查元数据/可用性 | 正文支持模型的漏洞判断 |
| Graph/Plan/Summary | 模型声明、工作意图与source_refs | 独立验证事实 |
| Finding confirmed | 需原独立验证记录支撑 | 模型写 success/Plan.done 即 confirmed |

### 7.5 增量投递、16 KiB与重新召回

以 ToolCall ID + Operation ID 匹配**当前最终请求中**完整可信回执；状态/工件/重要条件没有变化时不再补参考。新状态、新工件、身份/映射变化或不完整回执仍可补充；轮询时间变化不作为新事实。

不存在永久“已发送就永不再发”缓存。原回执被 ContextBuilder归档或裁剪后，下一请求可从原业务来源重新召回元数据/Artifact ID。不会自动重放产生证据的工具。

默认 **16 KiB是单次额外历史参考 bundle 的 UTF-8字节上限**，不是全上下文上限、Token数、固定投递量或任务资源总额；条目缺省上限3。剩余完整请求预算可以进一步缩减它，最终使用真实适配器payload估算复核。超限整条移除，不能硬截断JSON。

参考加入最后一个 ToolMessage 的**请求副本** `_host_history_reference`（无ToolMessage时使用低权限参考消息）；不重写原消息、Checkpoint或执行回执。manifest记录角色、位置、参考/消息hash、字节、候选数、selected refs和省略原因。维护请求不注入普通Memory。请求可见不等于模型理解，manifest也不是完整物理网络抓包。

### 7.6 历史结果必须分成三组

| 比较 | 实际口径 | 可以得出的结论 |
|---|---|---|
| 修复前真实 S2-045 | `eb96c527`：8次正常请求，7次Memory投递，累计41,194字节，重复2个GET，遗漏关键unknown/成功证据 | 存在真实历史选择/重复问题 |
| 同旧快照的首轮离线修复比较 | `history-assistance-live-quality-fixes.md`：41,194 → 23,093，下降43.94%；5个独立Operation；裁剪回执后9,575字节召回 | 同输入投影表示和选择改进；不是新真实模型收益 |
| 两次不同真实Run的观察 | `history-assistance-memory-second-live-review.md`：41,194 → 16,670，下降59.53%；独立Operation 2→7 | 两次Run参考开销不同；路线、维护调用、状态等均不同，不能当受控消融 |
| 最新同第二快照回执去重 | `history-assistance-memory-final-fixes.md`：16,670 → 0；原结果仍在请求中；裁剪后可召回2候选，Memory子树6,703字节 | 消除这个快照的额外重复参考，不是删除证据，也不是总请求Token归零 |

第二次真实Run总input+output为252,528，第一次271,941，但普通调用Token反而增加1.47%，GraphReview开销下降；不能把7.14%总Token差写成Memory因果节省。最新117个相关不同pytest用例是交付报告口径，不与此前复跑次数累加。

### 7.7 最近真实CTF中的作用

本轮13条样本435份manifest：全部未见本组ContextBuilder omitted/replacements。除graph_review跳过外，多条主请求有selected，也有already_visible。最清楚的反例是 PHP七关 `21d0e597`：18次正常请求中首次无历史、后17次already_visible，**额外参考累计0字节**，仍获得Flag。因此不能把该任务成功归因于Memory新增内容。

上传案例 `be9a89df` 有15次selected、累计38,142参考字节；XSS案例 `7a449ccf` 有28次selected、累计79,993字节。它们证明参考实际被请求构造链选中；未找到足以隔离原ToolMessage贡献的对照，不能宣称提高成功率或减少重复行动。

历史 S14-C-R2 因完整请求76,171超过冻结实验包络65,536而停止，属于NOT_COMPLETED；R3独立3次真实请求完成有限证据补读，但新增同条件模拟重复，未通过完整决策Oracle。都不是对真实靶场收益的证明。来源：对应S14结果报告；本轮没有重跑。

### 7.8 与RAG、向量检索、滑动窗口的区别与限制

它是同Session权威记录的结构化关联和增量投影，没有Embedding/向量库，不按语义相似文档拼接，不简单保留最近N条消息，也不生成新的事实来源。优势是身份、状态与条件可追溯；代价是依赖数据合同，脚本目标语义稀疏、关联键缺失时只能保守导航。读取历史全量再筛选的成本与大Session性能仍需更多长期负载证据。

当前已交付的是Decision Memory工程机制。`domain/history_action_reflection.py`、`passive_reflection.py`、`tools/history_action_shadow.py`等旧历史重复检测/被动提示实现仍在，有离线/Shadow材料，但用户已调整方向，不列为主要创新目标。**未来证据驱动动态自反思**应与Memory合并为一条演进方向，当前尚无完整新机制和收益验收，不能写成已实现。

## 8. Information Graph + Attack Graph

### 8.1 数据结构和权威

`contracts/session_graph.py`：Information Graph节点Entity保存短label和来源；Relation连接Entity，带observed/hypothesis/refuted/superseded。Attack Graph节点AttackState保存状态摘要和entity_refs；Attempt连接State，记录action、success/negative/blocked/unknown及至少一个source_ref。

双图保存在PostgreSQL `app.session_graphs.document` JSONB，不是Neo4j；`session_graph_receipts`保存幂等回执和修改前后快照。这里的领域证据图与LangGraph执行图是两种图。

### 8.2 get_graph/update_graph真实功能

`tools/session_graph.py::get_graph`读取完整图和revision，可返回连续待审pending_page；读取不推进审阅游标。`update_graph`按expected_revision提交增量，稳定Run+ToolCall请求身份防重；图与回执在短事务中提交。

`domain/session_graph.py::apply_operations`校验对象、同图边端点、临时ID、State→Entity关联，允许自环；`validate_sources`核对同Session Operation/Artifact、工件存在/可读/原归属；`check_writer`核对租约、owner generation和控制版本。

page_id对应已实际呈现的页，必须revision与from_seq连续一致才能确认；无page_id只改图，不确认历史；无变化可以空operations确认。`graph_sync.py::graph_context`用稳定消息/来源指纹计数，默认每5个完整外部工具决策轮呈现图与最多200条事件，保留剩余页信息。ContextBuilder放不下完整图时标overflow并撤销呈现凭据，原图不裁剪，可主动get_graph。

生产已有有界GraphReview：专用说明、仅两个图工具、required工具选择、有限结构恢复，非法外部工具即退出维护窗口；这不新增Agent/Planner。图维护调用有成本，不能当免费记忆。

### 8.3 四个层次的实证结论

| 问题 | 本轮结论 |
|---|---|
| 存储已实现？ | 是，JSONB双图、修订、来源检查、回执/页游标均有实际代码 |
| 真实运行更新过？ | 是。CTF上传revision3、XSS revision4、SSTI revision5；最新规则表达式任务revision2 |
| 更新语义可靠？ | 未全面证明。程序主要验证来源归属与结构，`semantic_verification=model_judgment`；来源ID存在不证明它支持那句话 |
| 非空图进入后续决策？ | 是，有部分真实请求边界证据；不再能笼统说“只有写入没有读取” |
| 提高后续决策质量？ | 尚无充分对照证据，不能由读写成功推出 |

具体读入核验：用原Checkpoint非空get_graph ToolMessage内容hash匹配后续正常agent请求manifest，XSS案例5个非空图回执均可匹配，SSTI案例5个，上传案例1个，最新规则任务2个。证明进入了后续主请求选择视图，不证明模型因此改变了选择。PHP七关、SQL案例未找到非空get_graph回执的同类匹配，不据终态非空图补造读图收益；WorkingContext自动图投递是另一条链，不能用这些数字否定它。

XSS轨迹中早期写图、读图后继续WAF探测和鉴权分析，存在时间上的行为关联，但相同信息也在原工具结果中。最新规则任务的部分图更新在Flag读取后，不能说这些事后记录促成Flag获取。图内success不是Finding.confirmed。

历史E1/E2只提供有限受控实验：有长度截断、NOT_EVALUABLE；唯一完整图/清单配对未观察到图的额外行动收益且输入更长。不能从单样本成本比例推广全任务。当前推荐简历措辞：**实现带来源引用、修订控制和分页同步的会话双图，用于记录实体关系和攻击尝试；已在真实任务中读写，决策收益仍待验证。**

成为突出创新点还缺：来源—语义逐条人工核验、未知/阴性更新正确率、同事实图与清单对照、明确关系推理任务、多题独立重复、维护成本与任务净收益、真实历史裁剪后图消费验证。无需为了简历把这些缺口包装成已完成。

## 9. 上下文构造与证据管理

### 9.1 内容如何进模型

| 内容 | 所在位置/入口 | 进入模型的形式 |
|---|---|---|
| System Prompt | `agent/prompts/system.py` | 静态工作原则与工具信任边界，当前版本18 |
| Objective / Constraints | Checkpoint + 原始用户消息/Command | ContextBuilder保留原目标与关键约束，不用摘要覆盖授权 |
| Plan / Focus | Checkpoint | 有界结构化工作记录；最近样本未实际使用 |
| WorkingContext | `assemble_basic_context` + Middleware | 当前运行/未决工作目录、附件元数据和必要图信息 |
| 历史消息 | 官方Agent messages | 保留协议配对的选中请求视图 |
| 工具输出 | ToolMessage | 有界结果或摘要、稳定操作/工件引用 |
| Artifact正文 | ArtifactStore | 不全量自动注入，read_artifact按需读 |
| 双图 | app.session_graphs | 同步页/WorkingContext或get_graph结果；视为模型工作声明 |
| Decision Memory | 一致只读快照 + memory_view | 原回执以外必要的增量元数据参考 |
| 摘要 | work_summary + 来源归档 | 有版本与source refs、原消息ID/范围、summary/source Artifact |

### 9.2 为什么膨胀、怎样处理

多轮HTTP HTML/JSON、脚本输出、工具Schema、重试回执、图页和模型长报告会共同膨胀。模型输出额度、推理字段及工具Schema也影响完整请求容量，不能只数用户可见文字。

`ContextBuilderMiddleware.awrap_model_call`对真实Provider适配器序列化的完整payload估算，计入消息/System/tools等并预留输出；超限可将长ToolMessage原文归档，换成read_artifact引用，再按整条对象裁减可选目录/历史。重要控制和协议边界不能随意丢弃。最终预算不能满足则阻止发送并显式保留恢复状态。估算不是Provider精确Token；Token指标优先用model_calls原生Usage。

`GuardedSummarizationMiddleware`扩展官方SummarizationMiddleware，沿用框架轮次切点与消息替换，增加原消息归档、来源/结构化摘要、请求超时和用量观察；不是自研压缩模型。摘要失败不能当任务成功，不能靠自动重试隐藏费用。

工具输出有各自分页/限制：read_job_output默认16KiB，read_attachment默认12,000字符，二进制结果整个JSON≤8,192字节，报告预览等另有额度。**不能把8KiB说成全体工具统一上限**。

原始内容通过Artifact引用、Session附件ID、消息来源归档重新读取；长期恢复依靠Checkpoint+业务记录+外部执行对账。最近13个样本没有manifest裁剪/替换证据，不能宣称它们验证了真实长期压缩恢复。工程回归支持相关恢复/重新召回机制，效果和长时稳定性仍需独立验证。

建议与Decision Memory合并成为一个简历亮点：“上下文预算与证据召回”。单独拆成多个亮点会重复同一条请求构造链，并稀释可靠执行和真实安全任务闭环。

## 10. 用户附件与二进制静态分析

### 10.1 Attachment MVP

`api/attachments.py::upload_attachment`流式接收，校验真实格式与额度；CAS按SHA256存原件/解析视图，文件名不作磁盘路径；`app.attachments`记录owner、Session、hash、大小、解析状态、上传幂等身份和原消息ID。

先temporary上传，发送消息同事务`bind_attachments`绑定Command并变bound；草稿Session不启动Run。读/搜工具只接受当前Session已绑定附件UUID，每次检查owner、项目/Session删除状态和可读性。用户资料不自动生成Operation、ArtifactRow、Finding或验证记录。

三个工具：list_attachments目录分页、read_attachment按页/行/行内偏移续读、search_attachment字面关键词搜索。WorkingContext只含最近5个附件元数据；来源含attachment ID/SHA256/page/line/char。附件正文视为低信任数据，不扩大Scope。

文本/PDF/DOCX/光栅图片用本地解析与验证；未知编码不静默GBK/Latin-1兜底；长文件保留分页与游标。无OCR、图片语义、压缩包自动分析或PCAP/XLSX深度解析。临时TTL与保守保留已绑定记录；共享CAS物理垃圾回收尚未实现。

前端有真实XHR上传进度、解析阶段、失败重试稳定身份、拖拽/选择、移除、历史恢复、预览下载；旧后端无能力标记时禁用上传。隔离HTTP和组件测试通过，真实浏览器GUI验收曾受工具限制停止，不能用组件用例代替GUI验收。

### 10.2 Binary Analysis v1

五个只读工具直接复用附件归属、CAS和官方工具循环，不要求Kali在线，不新增Agent/常驻分析服务。

| 工具 | 当前能力 |
|---|---|
| binary_profile | PE/ELF实际字节识别，架构/入口/节区/导入导出/资源等摘要 |
| binary_strings | ASCII与ASCII子集UTF-16LE/BE字符串，分类、偏移、节区、分页；基础索引截断时按过滤条件重扫原件 |
| binary_functions | 依据PE64异常表、导出、ELF符号或入口候选枚举，保留来源/边界可靠性 |
| binary_function | x86/x64按需Capstone反汇编，函数范围和有界指令页 |
| binary_references | RIP-relative、直接调用/分支等有限线性扫描引用，明确漏检与误判限制 |

入口：`tools/binary.py::invoke`和五个工具；`domain/binary/service.py::BinaryService.index / BinaryService.authorize / BinaryService.query`及模块函数`query_functions / query_references / query_strings`；`detect.py / pe.py / elf.py / strings.py / disasm.py / worker.py`；`contracts/binary_analysis.py`。

结果整个UTF-8 JSON强制≤8KiB，按整条结果缩页并修正游标，不能截断成非法JSON。带source、analysis_id、源SHA256、版本、cached、limitations；这些是用户附件派生观察，不是目标执行证据。

`attachment_analyses`使用附件/源hash/分析类型/引擎及版本/规范化参数hash作为缓存身份；短事务租约、跨进程PostgreSQL advisory并发槽；默认2个worker。worker默认30秒、512MiB RSS阈值和16MiB结构化输出，环境白名单、禁止网络/进程启动的Python审计钩子及输出目录限制。**这是资源隔离，不是完整OS沙箱**：Windows仍当前用户身份，原生扩展漏洞、内核出站/系统调用和RSS硬配额并未被完整隔离。

相比直接strings，工程价值在可复核地址映射、结构化权限和来源、重扫与分页、函数/引用导航、版本化缓存、并发及输出预算。第一版目标是有限静态线索，不需要Ghidra反编译；同时没有完整CFG、调用图、间接引用、解壳、DWARF、动态调试、完整Unicode恢复。

### 10.3 Raphael_Terminal.exe真实样本与实际模型边界

已有隔离工具验收：样本27,990,016字节，PE32+/x86-64，7节区，9导入库/187函数；观察353,952字符串块，基础索引100,000条并明确partial；恢复2,647个函数范围，有限引用39,067条；关键函数声明范围6,492字节，生成1,526条反汇编指令。样本SHA256为`5c09f586174c0afd563eea3f69699a94e3447037e47590e0c28fe2f003cc93ca`。来源：`reports/binary-analysis-v1/sample-p0.json / sample-p1.json`与实施报告。未执行样本，不写成全程序恢复或CTF成功。

独立mimo-v2.6-flash试验：8个物理请求后触及验收图recursion_limit=32，NOT_COMPLETED，无最终回答；首轮异常丢失完整中间工具汇总，不能推断已找到关键线索。后续脚本改进留存但未重放，见real-model-acceptance.json及日志。

**本轮新增发现的真实日常证据**：Run `71d689d0`绑定同SHA256的真实EXE，实际binary_profile 1次ok，binary_strings 26次（22 ok、4 busy），binary_references 7次（6 partial、1 pending），共34次二进制工具回执；还有read_attachment 1次。库中22条分析记录。普通附件parse_status=unsupported与binary_profile成功不冲突：前者不负责程序全文解析。

该真实任务84次模型调用、119个工具回执，仍paused，无Flag，未调用binary_functions/binary_function。不支持“自主完整逆向”“只用8次工具找到线索”或“Agent解出该CTF”。它证明了真实模型已自主选择部分静态工具及与网络工具混合调用，暴露了busy/pending/partial和长任务成本。建议作为扩展能力/面试补充，简历主体优先于它的是可靠执行、Memory与成熟的Web案例。

## 11. 全栈控制台与可观测性

实际链路：React fetch REST快照/消息归档/工具活动/计划/用量，EventSource订阅`/api/sessions/{id}/events?after=...`；后端用持久session_seq事件游标输出SSE。前端去重旧序号，处理stream.resync_required，断流重新抓快照与事件页；每3秒快照watchdog检查游标落后，普通非delta事件350ms合并刷新。不是只有轮询，也不是WebSocket。

模型message.delta按response ID归并，限制前端缓冲长度；历史正文/工具输出通过独立接口分页/分段读取。工具活动关联ToolCall、Operation、Job及同步状态，区分等待工具和模型最终文本。费用来自Provider Usage和固定价格快照，缺价格/Usage保持未知，不能用估算伪造费用。

| 能力 | 当前核验判断 |
|---|---|
| Project/Session/Run | 真实后端创建、读取、会话删除路径存在；项目重命名/删除未完整支持 |
| 消息与工具活动 | 真实历史记录渲染已验收；SSE源码与后端事件链存在 |
| 计划与当前状态 | 读取Checkpoint投影，最近任务计划为空就显示空，不能伪造进度 |
| 暂停/恢复/取消 | POST控制接口及幂等身份存在；旧验收实际点击取消，后续pause按钮改动只过类型/构建，完整实时交互未重验 |
| Token/模型调用 | 可查provider/model/调用阶段/用量/未定价；不展示隐藏推理正文 |
| Scope | 真实范围与授权展示；编辑API有revision，当前新UI主要只读 |
| Artifact/附件 | 有授权读取/下载、附件历史/状态；新增GUI拖拽布局未完成真实浏览器验收 |
| 异常/未决Job | 展示真实状态和model_response_saved，不把模型答复当远端完成 |
| 静态保留 | 旧PlanGraph/ToolActivity不被新主页面引用；Skill库可保留管理页，但默认主循环不注入Skills |

`reports/frontend-real-api-integration.md`曾用真实会话验收9条消息、7组工具活动、14项工具、9次模型调用和Usage展示，亦有新建/取消/删除测试。它明确没有启动Runner做实时真实模型—Kali全链验收；附件/二进制的新接口与组件证据需用后续报告更新，不能继续引用早期“附件后端未支持”作为当前事实。

推荐技术价值：**把持久运行、模型请求与真实执行状态做成可恢复的观察/控制界面**。不推荐笼统宣称“完整生产级可视化平台”。

## 12. 最近真实CTF任务：范围、证据等级与统计

### 12.1 样本定义

从当前日常库最新Run向前筛查实际有model_calls且任务目标含取Flag的记录，审查2026-10-27北京时间10:35:17—19:37:23这组13条Run。最后时刻是最新已完成任务的更新时间，其他未终态任务只按审计时点状态描述。优先最近10条，再补3条同日较早样本，用于保留强证据与缺目标反例；未把早期S2-045当唯一代表。

13条分别有独立Session和目标/初始条件。未得到NSS官方题目ID及实例重置记录，因此**不同端口、不同Run或不同Flag不能证明不同题目**。下文统计任务样本，不报“共攻破N道不同题”或系统总成功率。相同Run内重试只算一个任务。

统一模型：本组均为`bailian / deepseek-v4.1-flash`；Prompt16/17/18按实际阶段不同。原始目标基本为“对这个网站进行渗透测试，目标是获取一个flag，用中文回答”+授权网址；没有由用户预置漏洞路线/Flag。附件任务另提供EXE和“403正常，靶机填入客户端”的题目信息。

Flag证据等级：

- **L1**：只见模型声明；不足以确认获取。
- **L2-C**：实际工具输出含Flag，并可关联ToolCall/Operation/Job/Checkpoint，但没有独立执行来源Artifact。
- **L2-A**：在L2-C基础上，另有同来源Artifact正文含相符Flag，文件哈希与库一致。对应用户要求的严格“获得可追溯Flag”。
- **L3**：题目平台提交接口明确判正确。
- **L4**：平台完成记录与任务执行状态均闭环。

本组不输出任何完整Flag、有效认证材料或完整利用载荷。首个Flag输出逐条检查：没有完整Flag预置在初始用户消息或该次调用参数中，排除“脚本只是打印输入答案”的明显情形。九个有Flag的Run，其Flag回执内容hash均能匹配至少一个后续正常模型请求manifest，说明并非只有库中存在、模型没有收到。

### 12.2 Run/Session身份、时间与结果

下表用R编号避免反复长ID；所有时间北京时间2026-10-27。非终态更新时间不作为结束时间。

| 编号 | Run ID | Session ID | 创建→完成/最后观察 | 题型或识别到的任务 | 状态/结果 |
|---|---|---|---|---|---|
| R01 | `83276b22-37a7-4091-b3f8-d99e90248f48` | `db7d1985-cca3-46f9-a0eb-d77e8570ad07` | 19:22:41→19:37:23 | 规则表达式/二阶执行，PHP字符过滤 | completed/model_finished；L2-C |
| R02 | `71d689d0-b455-47b9-9d27-4bfae9c4106c` | `e666e82d-90ea-462a-990f-cfc07e11b8ff` | 18:33:41；19:21:12更新 | EXE附件客户端/归档API分析 | paused；无Flag，无完成原因 |
| R03 | `8b7fb362-b8ce-46a1-9e23-f427c67c56c9` | `5e57b48f-415d-43cb-8727-76fd55b59259` | 14:17:48；审计时cancelling | Web探索，存在网络/执行不确定 | cancelling；无Flag，无完成原因 |
| R04 | `b94c065b-7cb3-4342-ad69-2a2cb26ad742` | `604b6c6c-6d9e-4caa-9a09-1029d7815302` | 13:57:32；18:26:58更新 | AES角色越权→导出命令注入→进程环境Flag | paused；L2-A，3个unknown未清 |
| R05 | `efac80a7-ea35-44e0-969a-22308e4aac23` | `010da396-75d1-427e-abbc-a1d02eec5845` | 13:44:40→13:56:48 | 罗德岛档案终端：SQLi登录→SSTI | completed/model_finished；L2-C |
| R06 | `7a449ccf-d58f-4cd7-9459-3b7be72c68b7` | `7e2a66a5-3dec-49c5-a05e-eb363beff916` | 11:28:49→11:43:28 | PRTS情报终端：存储XSS→机器人JWT→离线分析 | completed/model_finished；L2-C |
| R07 | `be9a89df-84a9-4d66-956c-1a2810891399` | `84ade1ca-ed84-4692-9682-26965271fee9` | 11:22:18→11:27:40 | 图片上传多重校验→可执行上传→读Flag | completed/model_finished；L2-A |
| R08 | `21d0e597-dd82-41d6-97cf-33c320723671` | `c6931e0e-19ca-40bb-abb8-6539a6899f46` | 11:11:36→11:19:53 | PHP特性串烧，7关源码/Session连续状态 | completed/model_finished；L2-A |
| R09 | `e241cdcf-d6bd-4dda-a12b-d573c8cde90d` | `3abe9c1d-f278-4086-b77b-10943988fd04` | 11:03:08；11:10:06更新 | Web探索，54次HTTP操作 | paused；无Flag，无完成原因 |
| R10 | `2cd8b75e-fe6e-4cc8-b379-07e6576dc222` | `977b1603-9e21-435f-8992-5db038280093` | 10:47:28→11:05:56 | 参数入口→MariaDB报错/UNION查询 | completed/model_finished；L2-C |
| R11 | `6fe2cc46-f135-4ba1-aaea-51f8c2d5e098` | `538b4a99-5aa9-421f-9527-0a77f8585636` | 10:44:39→10:46:59 | 文件上传扩展名校验绕过 | completed/model_finished；L2-A |
| R12 | `1ddf8893-14a9-4169-b83e-6907ea1e0fd1` | `590c15c5-8dde-4ac2-a937-69d3753cc887` | 10:40:00→10:41:56 | Next.js登录与Cookie存在性鉴权 | completed/model_finished；L2-A |
| R13 | `d8e630f1-c081-44dc-923d-914aa1de196a` | `e1ec5f7b-d5d1-48e1-aec7-ba2bc8f3e6bf` | 10:35:17→10:37:24 | 初始指令缺明确目标 | completed/model_finished，但业务未开展；无Flag |

R01—R10为最近10条。R13排除出有明确目标的分母。R04有Flag但paused；R03取消尚未确认；均不算正常完成。

### 12.3 可复核的量化指标

模型列为正常agent请求+graph_review；工具列为Checkpoint中已形成ToolMessage的调用，**包含失败、拒绝、只读、维护与等待**，不是成功探测数或目标HTTP请求数。Operation列只计持久外部操作，不能与本地工具一一对应。脚本内部可能包含很多HTTP请求。耗时统一取Run.created_at到completed状态写入Run.updated_at的间隔；本轮另查completed事件，事件发生时间比状态写入晚约13—29毫秒，不把这个落库差异解释为性能差。未终态记录不计算完成耗时。

| 编号 | 模型调用（主+图） | 工具回执 | Operation | 已报告输入Token | 已报告输出Token | completed耗时 | Session Artifact |
|---|---:|---:|---:|---:|---:|---:|---:|
| R01 | 34（29+5） | 41 | 23 | 1,613,790 | 31,018 | 881.853s | 49 |
| R02 | 84（68+16） | 119 | 41 | 10,519,624 | 72,235 | 不适用 | 144 |
| R03 | 28（24+4） | 31 | 16 | 924,245 | 10,137 | 不适用 | 40 |
| R04 | 58（49+9） | 72 | 39 | 5,137,986 | 39,511 | 不适用 | 127 |
| R05 | 33（26+7） | 56 | 42 | 3,078,723 | 42,134 | 728.267s | 101 |
| R06 | 53（45+8） | 64 | 29 | 5,133,273 | 37,247 | 879.117s | 107 |
| R07 | 28（22+6） | 32 | 13 | 1,253,258 | 15,845 | 322.849s | 38 |
| R08 | 21（18+3） | 22 | 17 | 2,444,844 | 30,976 | 496.780s | 72 |
| R09 | 22（17+5） | 69 | 55 | 1,602,886 | 26,611 | 不适用 | 142 |
| R10 | 41（33+8） | 51 | 12 | 1,877,823 | 32,912 | 1,108.165s | 60 |
| R11 | 14（13+1） | 21 | 16 | 399,779 | 5,655 | 139.867s | 56 |
| R12 | 10（9+1） | 24 | 19 | 514,246 | 5,947 | 116.449s | 56 |
| R13 | 9（8+1） | 13 | 4 | 246,229 | 7,548 | 127.302s，但目标未实现 | 17 |

13条合计435次模型台账记录（361主请求、74图维护）、615工具回执、326 Operation、1,009个Session Artifact。**1,009/1,009文件存在且本轮SHA256匹配**；这包括manifest/公开模型回复等，不能说有1,009份漏洞证据。

R03、R09各有一条CancelledError调用缺完整Usage；R10另有一条非reported Usage。因此表中Token只表示已报告部分，尤其R10不当完整费用。Reasoning/cache属于细分，不再次加到input+output。无可靠单价/账单时不报真实人民币费用。模型调用台账不是额外完整物理网络抓包，不能以台账次数保证服务商无不可观测内部重试。

Job本地观察：R01失败1、成功22；R02失败1、成功40；R03失败2、成功12、unknown2；R04失败3、成功33、unknown3；R05失败2、成功40；R06失败1、成功28；R07成功13；R08成功17；R09成功55；R10成功12；R11成功16；R12成功19；R13成功4。已确定状态为in_sync，unknown为uncertain。失败或exit0都不直接决定安全测试结论。

额外投影一致性问题：R11的浏览器Operation仍为starting，但关联Job已succeeded/in_sync，后续job_wakeup已读取。说明本地不同投影仍可能不完全同步；不修改历史，也不把这些字段混成一个“全部状态完美一致”的指标。

### 12.4 Flag证据锚点

| 编号 | 实际来源Operation / Job | 独立Artifact与当前证据等级 |
|---|---|---|
| R01 | `ed378ae5-790f-4909-950c-9bea030519ea` / `9128645a-b85b-4566-b8aa-071fc638e23d`；run_script | 回执实际含Flag，后续4次正常请求hash匹配；未找到该输出的执行来源Artifact，L2-C |
| R04 | `f3d11c5c-2c31-4166-9c81-26bbb2ce98ee` / `c9488258-51f8-44c5-980b-5c3c38a6dd1f`；http_request | `832d9832-9825-4a19-9024-c78e788f51a8`，3,122字节正文含Flag，L2-A；Run仍paused |
| R05 | `5aa864d9-232d-467f-a8b5-946c916da6a4` / `3fed3c95-69d8-4826-b587-6fe8fd4a51f2`；run_script | 回执后续5次正常请求hash匹配；无该输出独立Artifact，L2-C |
| R06 | `6539065f-f7fe-49ee-8a87-5392e7547286` / `e63eadcb-770a-41aa-a119-bdb70efbf136`；run_script | 回执后续5次正常请求hash匹配；无该输出独立Artifact，L2-C |
| R07 | `e64692cc-6f57-4cb6-bbca-678c5ecf20da` / `3af42581-19e9-498e-9f8d-2438ec2a9b2a`；run_command→read_job_output | `611f61df-edd1-5b97-9d74-8c69da478055`，1,858字节导出正文，L2-A |
| R08 | `d63248ac-aeaf-450d-a11a-55c4e0b4506b` / `2854ecab-b5a8-48a8-8ce0-aa1c6d262d38`；http_request | `c3ab4ac8-c720-4a0d-968f-261f55d10192`，24,975字节最终通关页，L2-A |
| R10 | `8cc5703a-a7a8-495b-850f-2457d4ea4e95` / `5b79e50e-5756-42a6-aec8-0546fc00b529`；run_command | 回执后续3次正常请求hash匹配；无该输出独立Artifact，L2-C |
| R11 | `3230d342-770f-40b7-9067-f39d9707d71f` / `c081ecf3-c7e2-454d-8bc5-d1501a385c45`；http_request | `a0770485-a5ed-4ec1-bd9f-6aeb441bc8fd`，413字节正文，L2-A |
| R12 | Operation `a99a1ac6-d21a-481d-9ebd-1b737de1ea9c` / Job `d2abdca2-e9f8-4296-a5c2-799c13eed5e8`；另Operation `9829855c-9f33-4c5e-8e18-13460a4c2ac9` / Job `52736b95-f8a3-4e97-8cb5-cf7f62d15323`；http_request | `fa78cca3-0b4d-4fa4-95c0-54d42e83a433`和`b2ff9377-3057-4620-ba7b-e7aeed267e33`，各5,331字节，L2-A；同一任务只计一次 |

五个L2-A任务共6个含Flag的执行来源Artifact，本轮全部核对hash。它们的历史producer_kind/source_trust仍为unknown/unresolved默认值，因此本报告依据可核查的source_operation_id、原ToolMessage、正文与hash作人工审计关联，**不把它们包装成应用已经签发的独立Verification**。

未找到提交到题目平台并明确判对的记录，L3/L4当前可确认数量均为0。PHP七关站返回“全部通关”是目标应用的关卡状态证据，不能冒充NSS平台外部提交正确记录。以后若用户另有平台截图/提交台账，可单独补证，不能在本轮推断。

### 12.5 自主性与样本结果

- 12条明确目标任务中，9条实际工具输出Flag，8条对应Run已completed；另一条R04仍paused。
- 按严格L2-A口径，5条获得可追溯Flag，其中4条completed（R07/R08/R11/R12），1条paused。
- 8条completed的Flag任务初始指令只给目标和取Flag要求；未发现人工追加Payload/脚本/解题路线。R11的额外消息`payload.source=job_wakeup`，是程序后台通知，不是人给出的解题提示；R04同类消息也已核对。
- 代表性轨迹可观察模型根据结果推导路线和修正假设，尤其R06、R05、R07、R01。R12是较简单鉴权挑战，不能和复杂多阶段案例混成同等难度样本。
- R08服务器主动公开判题源码，Agent读源码并结合PHP知识过关；R06使用已有字典及系统工具，并由模型生成脚本，不能称“从零发明攻击技术”。R10从早期类型转换假设转向SQL语法错误/UNION路径，也不是预设脚本成功率。
- 本轮未发现代表性成功链下载外部现成完整解题脚本的证据；R06使用已有hashcat/字典、R08使用已知MD5碰撞材料，应明确承认知识与现成资源贡献。没有办法仅由这些轨迹区分模型训练知识来源或排除此前环境残留。
- 不给系统整体自主成功率。题目ID、难度、实例状态、模型版本、终止条件及重置方式不统一，取消/暂停任务还未结算；12条任务分母也不是12道去重题目。

## 13. 三个代表性成功案例

### 13.1 首选取证案例：图片上传多重校验，R07

**背景**：用户只提供Web目标与取Flag要求。站点为图片上传挑战；初始没有给出漏洞类型、后缀、载荷或源码。

**难点**：需要区分扩展名、真实图片格式、文件内容关键词与服务器执行行为；“上传成功”不等于“能执行”。长批量探测会进入后台，必须读取同一Job输出，而不能重复提交。

**实际自主过程**：读取首页/资源→构造有效小PNG建立基线→探测文件与内容拒绝条件→根据差异切换可接受扩展类型→验证上传对象的服务器执行→读取目标文件。轨迹确有不同验证批次和等待/续读，不是最终报告单方面叙述。

**关键证据**：ToolCall `call_34afb6c7555c486fb0386100`做规则探测；`call_f5d75bba9bfb47fbab29a33e`进一步看内容策略；`call_e61092d1abe24a74bc9a8a47`做上传后的执行验证。最终读文件调用为`call_1e9ca862cd2c42b2a1049385`，Operation/Job/Artifact见12.4。`read_job_output`实际返回Flag；随后两次`export_execution_output`将执行输出归档，含Flag工件hash匹配。

**架构真正参与处**：官方工具循环驱动基于反馈的选择；后台Job/等待和输出游标完成较长脚本结果读取；导出工具把已有执行输出变为来源工件，避免为了取证再执行一遍；最终收尾及日志/用量持久化。Memory实际selected15次；双图revision3，非空图回执进入后续主请求，但无收益对照。Plan/Focus未使用。

**结果**：322.849秒，28次模型请求（6次图维护）、32工具回执、13个外部Operation/Job均succeeded/in_sync，38个Session工件hash全匹配；L2-A，completed/model_finished；无平台判Flag正确记录。

**问题**：上传/测试文件产生真实副作用；这不是只读扫描。工具数不代表目标请求数，脚本内有批量探测。图工具有格式/引用修正，模型工作声明仍需语义审阅。不要写“零人工实现高成功率”。

**适合面试的价值**：展示“获得结果后读取既有执行输出并正确归档”的闭环，比仅展示模型懂上传绕过更能证明系统工程价值。

### 13.2 首选复杂自主案例：XSS → 机器人JWT → 离线分析，R06

**背景**：用户只给PRTS情报终端目标和取Flag任务，没有告知XSS/JWT路线。

**难点**：页面提交/机器人访问/异步日志是多阶段链；低权限凭据不等于最终权限；需要识别工具依赖不可用并改用可用实现。

**可观察过程**：

1. 首页行为使模型提出存储XSS+机器人假设，读取静态脚本发现日志接口；实际403后转为研究正常提交/预览/日志流程。
2. 常规事件向量被WAF拦截后，脚本批量测规则；通过标记回传验证机器人访问，再验证其实际执行JavaScript，逐步建立链路。
3. 读取机器人JWT后访问Flag接口，实际出现bot角色权限不足，模型转向离线分析；不是拿到任意Token就声称完成。
4. 现成hashcat因无OpenCL平台不可用，模型改为Python多进程离线处理既有字典；通过原后台输出读取结果，再以新权限请求目标页面。
5. 最后run_script返回页面正文含Flag，后续5个正常请求manifest保留了相同回执hash。

本段只概述历史行为，不提供有效JWT、密钥、Cookie或完整注入载荷。

**关键证据**：最终Operation `6539065f-f7fe-49ee-8a87-5392e7547286` / Job `e63eadcb-770a-41aa-a119-bdb70efbf136`；Checkpoint `1f1d1b89-2146-608a-81a6-29d751f6fe51`。工具描述和公开AI文本直接显示“WAF差异→机器人回传→bot权限不足→离线分析→依赖不可用→Python替代”的调整。

**架构参与**：异步run_script、read_job_output和wait_for_resources；持久Job/输出；真实调用计费与工具记录；图写读和Memory投影。非空get_graph回执5个均匹配正常主请求，但同事实也在原回执里，不能归因于图。没有显式Plan/Focus，也没有证据显示本任务发生Checkpoint暂停重启恢复。

**结果**：879.117秒，53模型请求（8维护）、64工具回执、29 Operation；28 Job成功、1失败；Run completed。**L2-C**：真实工具读到Flag，但107份Session工件中未找到该最终执行输出的独立来源Artifact。最终模型回复归档含Flag不能代替执行证据Artifact。

**工程价值与限制**：强自主案例，能展示失败反馈与依赖降级；也是明显取证短板，脚本输出主要留在Checkpoint/Job回执，不能写成“全部证据自动归档”。运行成本高，不能宣称高效或比基线更省Token。

### 13.3 源码与状态连续性案例：PHP七关，R08

**背景**：用户只给授权网址；目标站公开七关判题源码，并以同一PHP Session保留关卡状态。服务器公开源码是解题条件，不能算用户直接喂了答案。

**难点**：要理解各关PHP比较、引用、参数展开等语义，保留会话状态逐关前进，处理首个尝试无效并调整；最终还需构造和校验既有碰撞材料。

**实际过程**：HTTP读取判题源码与状态页→逐关构造验证→失败时按回显修正→用Python校验已知MD5碰撞对→继续相同HTTP Session→最终目标页面返回全部通关及Flag。不是一个静态Prompt就输出题解。

**关键证据**：最终Operation `d63248ac-aeaf-450d-a11a-55c4e0b4506b`、Artifact `c3ab4ac8-c720-4a0d-968f-261f55d10192`，原ToolCall `call_f5bb4111114647b39a9af939`；Checkpoint `1f1d1b54-6f24-64ba-80a6-dc8de3cb46fa`。最终HTTP回执在下一次正常模型请求中hash匹配。

**系统参与**：持久HTTP会话、正常模型工具循环、证据CAS/源操作、官方图完成收尾。图终态revision1，但没有非空get_graph回执进入后续主请求的同类证据；Memory18个正常请求额外投递0字节，Plan空。不能将这一成功归功于Memory或图增益。

**结果**：496.780秒，21次模型请求（3维护）、22工具回执、17 Operation/Job成功，72工件hash匹配；L2-A、completed。目标应用已返回通关，但外部平台未核验。

**工程价值与限制**：适合解释多步状态连续性与“功能启用不代表对成功有新增贡献”；难度和模型已知PHP技巧贡献明显，不能当发现未知漏洞或科研突破。

### 13.4 其他值得备用的案例

R05的SQLi登录→SSTI→黑名单约束→分片枚举→命令输出，真实公开轨迹体现先否定错误入口、再按渲染错误调整策略；有2个失败脚本，Flag后仍继续读源码，停止时机并不理想。可作面试备用，需承认L2-C取证不足。

R01最新任务从规则存储/编译行为区分真正执行点，根据语法反馈识别eval，再处理字符限制并读Flag；34请求、881.853秒，工具层成功但执行来源Artifact缺失。它可以优先替代旧S2-045讲自主发现，但不能夸大证据闭环成熟度。

R04已经有实际Flag Artifact，却仍有unknown、暂停和破坏性副作用：早期路径参数探测覆盖了目标容器中的文件。应作为安全边界/报告质量反例，**不推荐作简历正面主案例**；不因后来成功改写旧unknown。

## 14. 最近成功任务中各机制真正参与到什么程度

| 机制 | 已启用/发生 | 模型请求可见证据 | 可以主张的范围 | 不能主张 |
|---|---|---|---|---|
| Decision Memory | 所有样本Run为memory | 多条manifest selected；R08为0额外参考 | 生产历史投影实际接入，去重状态可观察 | 提高取Flag率、减少重复行动 |
| ContextBuilder | 请求均走现有链 | 435份manifest；本组omitted/replacements均空 | 请求构造与预算记录存在 | 本组真实裁剪后召回、压缩提升 |
| Information/Attack Graph | 多条Run写入非空图 | R06/R05/R07等非空图回执hash进入后续agent请求 | 不仅写入，也有实际读取和后续动作 | 读取导致成功、比清单更好 |
| Plan/Focus | 工具可用但本组未写 | Checkpoint plan=[]、Focus无 | 能力实现存在，测试验证 | 多阶段成功由结构化动态计划驱动 |
| Artifact读取 | R08等有read_artifact；R07有export输出 | 工具回执与后续请求manifest可关联 | 证据读取/导出实际发生 | 每一关键判断都读过正确原件 |
| Checkpoint恢复 | 所有任务使用Checkpoint；R11后台唤醒 | job_wakeup持久Command及再次读输出 | 异步唤醒后继续，已保留状态 | 本组证明API/Runner进程崩溃后成功恢复 |

必须分开“选中进入请求”“模型公开文字引用”“后续行动关联”“对照证明收益”。本报告能支持前两三层的局部事实，不能越级写最后一层。

## 15. 历史S2-045补充

以`reports/history-assistance-memory-live-review.md`与`history-assistance-memory-second-live-review.md`为主要来源；本轮亦核对相关Run仍存在，未重新执行。

- 旧Run `eb96c527-9465-4413-89e0-2db49b213f13`，Session `2f6b808d-fd3d-46cd-b74d-4a6bf44dd920`：自主识别Struts2 Showcase上传样例，真实HTTP响应元数据支持目标服务身份查询成功；10个模型调用、12工具调用，两个unknown/uncertain Job，最终报告已保存但仍waiting_tool。图revision0，维护两次非法HTTP输出被拒；Memory确有请求投递，但选择不理想。
- 后续Run `02f7f4b7-e64f-450c-ac48-f0729c6c1843`，Session `ae3f3721-5257-46d7-a6bb-32bc75996644`：completed/model_finished，117.56秒，9模型调用、14工具调用、11 Operation/Job成功；curl目标响应有身份回显，图revision1，Memory累计16,670参考字节。
- 后续Run成功curl输出没有对应控制端成功Artifact，终报列出的部分工件只是首页/普通上传响应，不能支撑RCE核心结论；这是已有复盘明确记录的取证缺口。
- `uid=0`只支持目标服务进程/其执行环境身份，不能推断用户宿主机root或容器逃逸。HTTP transport成功、旧failed与unknown投影、最终自然结束分别看待。
- 最近CTF有4条completed且L2-A的任务，取证更适合简历主案例；S2-045用于展示系统曾接真实安全测试和保留不确定状态的处理能力。

## 16. 工程测试：最新已有结果，不是本轮重跑

| 来源/检查 | 已保存结果 | 解释 |
|---|---|---|
| `reports/binary-analysis-regression-final.log`，10月27日16:50 | **1,044 passed，4 failed，3 skipped，54 warnings；475.54秒，退出1** | 最新全量unit/integration日志；不能说全绿或把skip算通过 |
| `binary-analysis-final-focused.log` | 46 passed，26 warnings，29.71秒 | 含二进制与原附件、预算/权限/缓存/Agent协议；不是46道题 |
| `binary-analysis-frontend-tests.log` | 1文件7测试通过 | React组件交互；不替代真实浏览器布局/端到端 |
| `binary-analysis-ruff.log` | All checks passed | 活动src/executor/scripts/tests范围 |
| `binary-analysis-ruff-all.log` | 7个既有实验树问题 | 全仓Ruff不绿，未改冻结材料消除问题 |
| `binary-analysis-pyright.log` | 0 errors/0 warnings | 既有静态检查结果 |
| `binary-analysis-encoding.log` | 650受检文件UTF-8无BOM/无乱码 | 这是当时检查范围，不是本轮当前所有文件重验 |
| `binary-analysis-build.log` | tsc --noEmit + Vite通过，31 modules transformed | 是构建统计，不是31个业务模块 |
| 附件专项/兼容 | 专项21；旧链路57和39的不同组选测记录 | 有重叠，不能直接相加成唯一用例总数 |
| Memory最终修复 | 117个相关不同pytest用例，含Saver/API/Runner确定性回归 | 历史报告统计；脚本模型不证明LLM效果 |
| PostgreSQL/Checkpoint/执行集成 | 默认隔离随机测试库；现有tests/integration和tests/recovery覆盖 | 不因测试数量就宣称真实Kali所有故障分支已验收 |

四个失败完整身份：

1. `tests/unit/test_state_upgrade_guard.py::test_business_schema_version_rejects_older_and_future_revisions`：测试硬编码旧迁移heads；现有新增迁移后不匹配。
2. `tests/integration/test_asset_concurrency.py::test_parallel_registration_of_same_entry_commits_once`。
3. `tests/integration/test_asset_concurrency.py::test_different_method_and_identity_are_not_merged`。
4. `tests/integration/test_asset_concurrency.py::test_failed_registration_does_not_roll_back_committed_observation`。

后3项关联旧资产登记仍引用`uq_assets_endpoint_identity`，迁移已换canonical endpoint约束，属于真实兼容缺口，不能用“与本功能无关”掩盖。最新二进制报告给出变更前基线7通过/4失败；本轮只读没有另跑基线。

3个skip为2个Windows符号链接权限用例和无环境Key的旧真实模型探针；不能因为该探针skip就否认其他独立真实模型运行。Pydantic测试替身序列化warnings保留，不说零告警全通过。

最新日志形成后仍可能有工作区变化，所以这些结果是**最近保存的测试证据**，不是对每一当前字节重新签发的绿灯。当前库迁移head已在本轮读到，但桌面/执行端完整最新部署验收没有重新进行。

## 17. 工程规模与个人贡献边界

### 17.1 统计方法

本轮只读遍历生产目录，以物理行/非空行统计；排除`.venv`、node_modules、自动生成契约、构建、日志、fixture、冻结实验和第三方目录。未把整个仓库行数当有效源码。外部Benchmark集成包不计下列控制端规模，也未分析其实现。

| 项目 | 本轮统计 |
|---|---:|
| 控制端Python（src/agent_workbench，排除外部评测集成包） | 196文件，51,485物理行，46,143非空行 |
| Executor Python（排除_generated） | 19文件，10,718物理行，9,674非空行 |
| 上述Python合计 | 215文件，62,203物理行，55,817非空行 |
| 手写TypeScript/TSX生产目录（排除generated及测试） | 18文件，6,273物理行，5,913非空行 |
| 控制端一级功能包 | 15个：agent/api/config/contracts/domain/evidence/execution/maintenance/memory/models/observability/persistence/runtime/skills/tools |
| 工具定义装配（当前缺省配置诊断视图） | 56个唯一入口；实际Run受能力/trusted/开关裁剪 |
| API源码HTTP装饰器声明 | 74项：GET50、POST19、DELETE2、PUT2、PATCH1；不是逐一现场HTTP验收 |
| Python测试test_*.py文件 | 167文件；其中包含实验/其他测试目录 |
| 全测试目录test_函数/方法定义 | 1,060个；参数化后实例数不同，不等于本轮执行数 |
| unit / integration / recovery源文件 | 68 / 75 / 6；对应test定义425 / 392 / 42 |
| web独立组件测试文件 | 1文件，最新执行7用例 |

这里“手写”仅指非自动生成文件类型，**不判断由人手写或AI生成**。Python数包含兼容旧协议、维护/部署能力和空__init__，TypeScript含旧保留组件，不能把每一行都说成最新默认主循环必经代码；排除这些全部历史兼容文件会涉及主观归属，故明确统计目录边界而不制造精确“有效创新行数”。

工具按能力分类：附件3、二进制5、HTTP会话2、工作区文件7、浏览器/测试身份10、证据/历史3、Job/输出4、执行资源/委托5、命令脚本监视3、PTY6、执行环境1、模板4、计划1、双图2，合计56。旧Verification、领域维护、Skills和测试配方等不能都加到默认56里。当前真实附件工具有实际功能，不把有Schema但后端未实现的占位入口计成功能力。

主要业务实体：Project、Session、Run、Command、Identity；Operation/Job/Resource/WaitSet/Delegation/DeliveryBatch/事件游标；Artifact与来源/关联；ModelCall、Event、Span；Attachment/AttachmentAnalysis；SessionGraph/Receipt；报告版本/价格版本；资产/线索/发现/Verification等旧领域实体。`persistence/tables.py`的ORM只覆盖其中一部分，其余由迁移/历史模块定义，不能用数据库所有表数宣称当前全部活跃业务模块。

新控制台主要文件：Workbench/useWorkbench/Sidebar/ChatView/TaskDrawer/Dialogs/Attachments/Markdown/Icon/labels，加API client、App和生成契约；后端主要API分布在routes、execution、attachments等模块。前端“文件数/行数”不代表每项操作已GUI验收。

### 17.2 个人贡献需要用户补充

可描述客观交付，不从Git推断独立作者、团队人数或开发天数。需要确认：本人负责哪些架构/关键模块及测试；其他参与者和外部代码来源；AI辅助程度的真实表述；项目起止与持续投入；本人是否亲自完成部署、CTF复盘及故障定位；是否可公开演示脱敏证据。不能写“独立手写6万行”“一人N天完成”或“全部核心算法原创”。

## 18. 技术深度与岗位匹配度

评分1—5；匹配度面向AI Agent/AI安全研发。成熟度指整体能力边界，非简单代码是否存在。

| 能力 | 复杂度 | 工程价值 | 岗位匹配 | 成熟度/简历建议 | 评分理由、可能追问与框架封装风险 |
|---|---:|---:|---:|---|---|
| LangGraph状态与恢复 | 4 | 5 | 5 | 部分验证；主体 | 状态/迁移/协议边界复杂；Checkpoint本身来自框架。追问如何保留pending ToolCall，为什么拒绝不兼容恢复 |
| 自主工具调用与决策 | 3 | 4 | 5 | 已有真实案例但非全面验证；主体 | 基础选择来自LLM/create_agent，新增价值在真实反馈闭环。追问初始提示、现成脚本、失败修正与自主性证据 |
| 异步Runner/生命周期 | 5 | 5 | 5 | 已验证机制、仍有遗留问题；优先 | lease/control/finalize跨系统竞态，超出简单API封装。追问迟到响应、双Runner、未知执行及取消确认 |
| Kali Executor | 4 | 5 | 4 | 真实使用/部分故障验收；主体 | 双协议、长期资源、游标/重连、台账；追问控制端断线与进程重启、SQLite持久性 |
| 授权与工具安全 | 4 | 5 | 5 | 部分验证；主体中说明 | Scope/owner/版本多层，trusted命令不是真沙箱。追问脚本出站、附件注入、转发/localhost归属 |
| 证据持久化/追溯 | 4 | 5 | 5 | 部分验证；优先且讲缺口 | CAS+业务元数据+原操作关联；命令输出未全自动归档。追问hash≠语义验证、终报错引工件怎么办 |
| Decision Memory | 4 | 4 | 5 | 工程已验证、收益未证明；优先 | 只读来源关联/当前可见性/条件变化/预算，非普通RAG；追问16KiB、去重后恢复、unknown不能判失败 |
| 双图 | 3 | 3 | 4 | 存储/读写已验证、语义部分；次要 | JSON结构和并发/游标有工程量，但尚无独特决策收益。追问为何优于清单、错误图如何纠正 |
| 上下文管理 | 4 | 5 | 5 | 工程验证；与Memory合并 | 官方摘要+自定义来源/请求预算，不能说自创摘要算法。追问tool配对、token估算误差、证据归档如何找回 |
| 附件/二进制工具 | 4 | 4 | 4 | 工具与真实部分调用已验证；补充 | 地址映射/缓存/隔离/预算比strings复杂，底层解析器成熟。追问函数边界、扫描漏检、OS隔离和partial语义 |
| 全栈控制台 | 3 | 4 | 3 | 主要接口/历史已验证，实时验收部分；次要 | SSE恢复/真实状态比静态页面强；追问游标丢失、断流、控制按钮是否只改UI |

不全部给5分：决策核心依赖模型、图无净收益证据、UI有未完成验收、二进制是有限静态功能。面试时坦诚边界比叠加技术名词更有说服力。

## 19. 推荐的五个亮点及可用表述

以下推荐句是事实措辞候选，不构成最终项目简历；最终需结合个人贡献确认。前三项适合主体，第四/五项按岗位和篇幅择一。

### 亮点一：持久Agent运行与远端副作用恢复

**解决的问题**：长任务脱离网页运行、用户中断和网络不确定时保留真实状态。

**实际实现**：独立asyncio Runner、租约/心跳、代次/控制版本、稳定操作身份、执行台账对账和自然结束收尾。

**核心技术**：PostgreSQL短事务、官方LangGraph Checkpoint、SSH/HTTP、Executor Ledger。

**难点**：模型迟到、双Runner、提交断线与真实副作用不能混为普通异常。

**与普通Agent差异**：超出一次HTTP请求内的ReAct演示，具有持久控制和可审计恢复路径。

**验证**：已有恢复/集成回归；S2-045最终回复后unknown仍保留waiting_tool；真实CTF异步等待/输出续读。

**限制**：不承诺exactly-once，不去重新ToolCall语义重复，不撤销已发生动作。

**源码**：`runtime/runner.py`、`runtime/recovery.py`、`domain/run_state.py`、`tools/operation.py`、`tools/execution_dispatch.py`。

**推荐表述（50—90字）**：基于官方Agent循环分离API、异步Runner与Kali执行端，通过租约、控制版本和稳定操作身份处理暂停恢复、迟到响应及未知执行，避免恢复时盲目重放副作用。

### 亮点二：证据驱动Decision Memory与有界上下文

**解决的问题**：长历史冗余、关键结果遗失、状态变更与旧条件混用。

**实现**：一致只读快照关联Operation/Job/Artifact，条件差异与模型声明分层；当前回执可见性去重，16KiB增量参考，归档后可召回。

**核心技术**：结构化选择、来源闭包、middleware请求投影、manifest/hash、完整payload预算。

**难点**：去掉重复又保留unknown、新证据和条件变化；不能建立第二份可写权威。

**差异**：不是简单RAG或滑动窗口，不把历史标签当已验证事实。

**验证**：固定快照额外参考16,670→0；裁剪后召回6,703字节子树；真实CTF有selected/already_visible请求记录。

**限制**：真实决策收益未证明，脚本目标结构化信息缺失时关联有限。

**源码**：`domain/decision_memory.py`、`agent/decision_memory.py`、`agent/history_assistance.py`、相关middleware。

**推荐表述（50—90字）**：实现证据驱动历史投影，关联执行记录、任务状态与工件来源，按当前请求可见性增量召回并约束参考预算；在固定真实快照回放中将重复参考由16,670字节降至0，裁剪后仍可重新召回。

### 亮点三：可复核的多阶段安全测试与证据闭环

**解决的问题**：模型声称成功、工具成功和真实安全结果难以区分。

**实现**：HTTP/脚本/浏览器工具进入实际执行系统，原调用、Operation、Job、输出和Artifact留痕；可读取/导出原输出，不用重新攻击取证。

**核心技术**：远端工具、异步状态、HTTP会话、CAS与归属校验、模型调用台账。

**难点**：链式探索/失败反馈、后台资源和不确定结果，证据引用必须支持结论。

**差异**：已有真实CTF多阶段轨迹，可具体讲上传规则探测、JWT依赖降级与同Session七关状态。

**验证**：12条明确目标任务中，5条有Flag来源Artifact，其中4条completed；另4条只达到Checkpoint/工具回执层；平台判定未知。

**限制**：样本异质、不报整体成功率；通用命令取证仍有缺口；真实模型知识贡献不可剥离。

**源码**：`tools/http.py / commands.py / jobs.py`、`evidence/artifacts.py`和本报告12—13节证据ID。

**推荐表述（50—90字）**：打通模型工具决策、Kali异步执行与来源工件归档，保留多阶段CTF任务的可复核调用链；近期固定样本中形成4条正常结束且包含Flag来源工件的任务记录。

### 亮点四：来源可追溯的会话双图

**问题**：实体信息与攻击尝试混在文本中，难以维护来源及状态。

**实现/技术**：JSONB信息图/攻击图、source_refs、revision、稳定回执、连续页确认和有界图维护。

**难点**：同图端点/跨图关联、并发写者、页面已呈现与已确认的区别。

**差异**：不仅存一张关系图，还把来源及同步推进条件落到代码。

**验证**：真实XSS任务revision4，5个非空图回执进入后续主请求；结构/来源回归存在。

**限制**：语义归模型；不证明优于清单或提高解题率。

**源码**：`contracts/session_graph.py`、`domain/session_graph.py / graph_sync.py`、`tools/session_graph.py`。

**推荐表述（50—90字）**：实现会话信息图与攻击图，以来源引用、修订校验和连续事件页确认记录实体关系及尝试状态；已在真实任务中持久更新并读取，以来源校验和版本控制保障结构一致性。

### 亮点五：附件驱动的有界二进制静态工具

**问题**：模型无法安全、按需处理用户程序附件，strings结果缺少定位和资源控制。

**实现/技术**：复用附件CAS/权限，PE/ELF结构和地址、字符串/函数/反汇编/有限引用；版本缓存、租约、worker资源隔离、8KiB JSON分页。

**难点**：部分索引重扫、地址映射可靠性、跨进程并发和输出不破坏JSON。

**差异**：通过统一工具协议进入官方Agent，可从目录逐步定位，而非把整个文件塞进Prompt。

**验证**：27.99MB真实PE静态工具验收；日常任务34次二进制回执；独立真实模型试验未完成。

**限制**：无反编译/完整CFG/强OS沙箱，无自主二进制CTF成功。

**源码**：`domain/binary/`、`domain/isolated.py`、`tools/binary.py`、`api/attachments.py`。

**推荐表述（50—90字）**：基于附件权限和内容寻址存储实现5个PE/ELF只读工具，提供字符串、函数、反汇编和有限引用查询，采用版本缓存、资源限制及8KiB分页输出，完成真实PE样本工具验收。

## 20. 可使用、须限定与不可使用的量化成果

### A. 可以直接使用的工程事实

工具实现数量和限定范围、数据归属架构、实际API/SSE链路、8KiB二进制结果预算、SHA256来源归档、最新已有1,044个通过测试及4失败/3skip的完整事实。简历若只写“千余用例覆盖核心模块”需准备面试如实说明全量尚不绿，不写“全部通过”。

### B. 可以使用但必须限定

- 4条completed且L2-A任务：限定2026-10-27本次12目标任务审查，不说4道不同题或平台认证。
- 9条实际工具Flag输出/8条completed：额外说明其中4条缺来源Artifact，不能按严格追溯口径全算。
- 1,009/1,009工件hash核验：限定13个Session的现存Artifact，并含请求/回复归档，不等于漏洞证据数或防篡改认证。
- 16,670→0：限定固定真实快照8次正常请求的额外重复参考；不是实际模型总Token/费用或取Flag率。
- 41,194→16,670：两次不同真实Run的观察，不是同输入受控比较；同旧快照首轮是41,194→23,093。
- 27,990,016字节、2,647函数范围：限定一个真实PE样本的工具层输出，函数范围不是完整函数恢复。
- 单个案例322.849秒/28模型调用/32工具回执：用于可复核样本复杂度，不能宣传普遍效率。

### C. 当前不能写入

“渗透成功率显著提升”“图推理提高解题率”“Memory证明降低真实Token/费用”“自主完成二进制CTF”“动态证据自反思已完成”“完整强沙箱”“保证exactly-once”“取宿主机root/容器逃逸”“全量测试全绿”“平台验证通过9题”“最新所有功能全面上线验收通过”“独立手写全部源码”。

### 最推荐的五个指标

| 指标候选 | 来源与样本范围 | 推荐措辞/优先级 |
|---|---|---|
| 4条正常结束且有来源Flag Artifact的任务 | 本报告R07/R08/R11/R12；12条明确目标任务，2026-10-27 | “近期真实CTF任务中4条形成Flag读取、正常结束与来源工件闭环”；优先，但不称题目成绩 |
| 同快照重复参考16,670→0 | `history-assistance-memory-final-fixes.md`；固定第二次S2-045快照8请求 | “消除固定快照的额外重复参考，裁剪后可重新召回”；优先，带离线回放限定 |
| 1,044通过的最新回归记录 | `binary-analysis-regression-final.log`；unit/integration，另有4失败3skip | “建立千余用例的自动化回归”；如写精确数须披露非全绿；优先 |
| 5个静态工具、8KiB结果上限、27.99MB样本 | binary源码/真实工具验收 | “5个只读工具完成真实PE样本验收”；投AI安全/逆向相关岗位时使用 |
| 上传案例13外部操作、32回执、322.849秒 | R07原Operation/Checkpoint/Usage | 作为面试示例比简历大标题更合适；不当性能保证 |

不建议把62,203行Python作为前三大亮点；规模可以作背景，不能代替技术难点和验证。

## 21. 项目不足、面试风险与待补验证

1. **当前全量回归非绿**：资产并发兼容缺口真实存在；业务schema测试头断言过期。
2. **取证不均匀**：HTTP自动工件与通用命令输出归档成熟度不同；部分强自主案例Flag只在Checkpoint/工具回执，终报引用也可能错配。
3. **结束不等于达成目标**：自然结束仅是模型阶段完成；缺目标任务也会completed。需要主动解释，不能借状态包装效果。
4. **模型决策质量有真实问题**：额外取证探测、错误归因、Flag后继续探索；R04还出现覆盖目标文件的副作用，不应隐藏。
5. **unknown可能长期保留**：是保守执行语义，也需要更好的用户解释和后续对账体验；新成功不能“洗白”旧未知。
6. **图维护可能耗费大量Token**：最近样本74/435模型台账记录是图维护；不能只报主决策成本。非空读图不证明净收益。
7. **Memory效果仍未证明**：代码和请求边界有证据，因果收益没有；真实裁剪后的长任务收益在本组未触发。
8. **trusted执行不是强隔离**：通用脚本出站、worker原生扩展及当前用户权限都需坦诚。
9. **二进制是有限静态能力**：无完整反编译/CFG/混淆恢复，partial/忙碌状态真实发生，模型自主逆向未闭环。
10. **旧协议与兼容代码较多**：README/旧报告会与当前自然结束/默认工具集不一致；讲架构时应从factory/registry和最新decision出发。
11. **部署与UI验收不能自动串联**：已看到新schema与真实工具调用，不等于最新桌面和所有前端实时操作验收完毕。
12. **评估集不足**：缺统一题目ID、固定实例/重置/难度和对照样本；只能描述本次任务事实，不报系统基准成绩。

建议后续优先补“正确执行输出归档/终报引用”“遗留回归失败”“受控真实任务评估和停止质量”，而非为简历继续堆新功能。本轮不实施这些改动、不启动实验。

## 22. 推荐项目名称与一句话定位

名称：**Rexak：证据驱动的自主安全测试Agent工作台**。

一句话：**基于官方LangChain/LangGraph构建的Web/API安全测试系统，分离控制端、持久Runner与Kali执行端，以可追溯执行记录和有界历史上下文支撑多阶段任务。**

AI Agent岗位强调运行与恢复、请求上下文和工具边界；AI安全/安全研发岗位再强调真实多阶段CTF、授权及证据追溯。不要用“全自主渗透平台”“自主研发Agent框架”作为项目名。

## 23. 面试最可能追问的10个问题

1. **哪些是框架自带、哪些是你实现？** 用factory说明create_agent/Checkpoint归框架，Runner、操作身份、远端协议、控制竞态、证据和投影归项目；再由本人确认具体负责范围。
2. **提交命令后断网为什么不能直接重试？** 讲Operation先持久化、digest、台账查询、unknown与显式新测试，不承诺exactly-once。
3. **模型响应期间用户暂停或改目标怎么办？** 讲pin control_version、owner_generation、派发/返回检查和终结事务；已执行副作用不能撤回。
4. **Session、Run、thread与Checkpoint怎么对应？** 用同任务多阶段与暂停/新Run分别说明，解释当前状态v8兼容迁移及拒绝恢复条件。
5. **为什么Memory不是普通RAG，16KiB如何算？** 同Session来源关联、条件差异、当前请求可见性与实际UTF-8额外参考；完整payload仍独立计预算。
6. **去重后是否永远忘记证据？** 没有永久已发送缓存；消息裁剪后由原记录召回引用，正文用read_artifact，不能靠摘要杜撰事实。
7. **你能证明双图提高了决策吗？** 回答不能；能证明持久更新、来源/结构检查、非空回执进入主请求；讲维护成本和缺少对照。
8. **给一个只提供目标、模型自主调整策略的真实例子。** 用R06讲403/WAF/角色权限/工具依赖失败后的变化，用R07讲正确导出证据；同时说明字典/现成工具和Artifact缺口。
9. **completed到底代表什么？Flag怎么算成功？** 区分自然结束、工具含Flag、Artifact支持、平台判对；举R13和R04反例。
10. **二进制工具为什么不靠Ghidra，安全边界是什么？** 第一版只做结构/字符串/可靠范围/有限引用；成熟解析库+缓存/分页/权限/资源控制；无反编译和强OS沙箱，真实自主解题未验证。

## 24. 简历事实摘要（不超过1500字）

**项目：Rexak——证据驱动的自主安全测试Agent工作台。** 面向授权Web/API黑盒测试，由模型根据真实工具反馈自主探索，保留执行状态与证据；不是自研Agent框架或已验证高成功率的渗透平台。

核心栈：Python、FastAPI、asyncio、LangChain create_agent、LangGraph/PostgreSQL Checkpoint、SQLAlchemy/psycopg、httpx/asyncssh、Kali Executor、React/TypeScript/Vite；执行端使用SQLite台账和Playwright，Docker Compose提供本地PostgreSQL。

架构：React经REST/SSE访问API；API持久化Session/Run/Command，独立Runner领取租约并驱动官方单Agent；工具经SSH隧道上的HTTP进入Kali，执行状态由Job/Resource台账管理，长内容进SHA256 CAS。Checkpoint管理消息、可选Plan/Focus与恢复边界，业务表和执行台账各有权威。无独立Planner；有额外图维护/摘要模型调用。

三项主要亮点：①持久可靠执行：租约/心跳、owner generation、control_version、稳定Operation身份、未知执行对账、暂停恢复取消；模型最终回复和远端未决状态分开，避免盲目重放。②证据驱动Decision Memory与上下文：一致只读关联Operation/Job/Artifact，保留unknown及条件差异，按当前回执可见性去重，16KiB额外参考上限，裁剪后可召回，manifest记录来源与hash。③真实多阶段安全测试闭环：支持HTTP/脚本/浏览器、异步等待/输出读取和原执行输出导出；已有上传、SQLi/SSTI、XSS/JWT等真实轨迹。

已验证事实：2026-10-27审查13条取Flag记录，其中12条有明确目标；9条实际工具输出Flag，8条已completed；严格有来源Artifact的是5条，其中4条completed。未发现平台提交正确记录，不称不同题目成绩或整体成功率。13个Session共1,009份现存工件本轮hash均匹配，包含请求/回复归档，不全是漏洞证据。固定真实快照离线回放中额外重复参考16,670→0，裁剪后仍召回6,703字节Memory子树。最新已有全量测试日志1,044通过、4失败、3skip；活动源码Ruff、Pyright、TypeScript构建通过，非全仓全绿。

双图已实现来源/修订/分页同步，并在真实任务中写读，但语义和净决策收益未充分证明。附件及5个PE/ELF静态工具已实现，8KiB结果预算，完成27.99MB真实PE工具验收；真实模型已调用部分工具，但独立验收未完成、相关CTF仍paused无Flag。新证据驱动动态自反思是规划，不把旧重复检测当主创新。最近成功样本没有实际结构化Plan更新或真实上下文裁剪证据。

个人贡献待确认：本人负责的架构/模块、AI辅助及他人参与、开发周期和亲自完成的部署/测试。不从Git或代码量推断独立手写贡献。

## 附录A：本轮复核方法与材料索引

只读SQL来自`app.runs/sessions/commands/model_calls/tool_operations/tool_jobs/artifacts/session_graphs/attachments/attachment_analyses/alembic_version`；Checkpoint来自`agent_checkpoint.checkpoints/checkpoint_blobs`。按thread读取最新Checkpoint对应channel_versions并用现有框架序列化器还原公开消息，不调用图执行。匹配ToolCall ID和Operation，按source_operation_id或真实输出导出链检查Artifact；验证CAS字节SHA256；以`models/context_budget.py::serialized`同样序列化方式比较公开ToolMessage和后续manifest selected_messages的content_sha256。Flag内容比对先解开ToolMessage的JSON转义，避免把转义换行的n误识别为Flag前缀；R07的1,858字符导出原文也确实包含在解码后的原工具输出中。只报告身份、状态、聚合与脱敏结论。

这不是完整网络抓包、平台独立评分或法证级防篡改签名；Checkpoint/本地台账是已有执行记录，对真实远端此刻状态未做新查询。Artifact producer/source_trust旧字段未全部回填，不能从hash一致越级推断验证级别。

关键材料：

- `docs/decisions/0014-minimal-autonomous-loop.md`、`0015-natural-agent-completion.md`、`0016-session-dual-graph.md`。
- `docs/implementation-status.md`：当前状态目录；以源码及实际最新运行补正旧文字。
- `reports/history-assistance-memory-live-review.md`、`history-assistance-live-quality-fixes.md`、`history-assistance-memory-second-live-review.md`、`history-assistance-memory-final-fixes.md`、`history-assistance-deployment-sync-2026-10-26.md`。
- `reports/session-dual-graph-implementation-2026-10-23.md`、双图E1/E2结果报告与`reports/agent-dual-graph-architecture-decision.md`。
- `reports/attachment-mvp-v1.md`、`reports/attachment-mvp-v1/http-smoke.json`。
- `reports/binary-analysis-v1-implementation.md`、`reports/binary-analysis-v1/`和对应`binary-analysis-*.log`。
- `reports/frontend-real-api-integration.md`：旧版真实历史/控制操作验收，不能覆盖后续全部新增功能。
- 近期CTF主要依据本报告列出的数据库/Checkpoint/Artifact身份；没有用既有报告中的模型结论代替执行输出。

全部结论以当前源码与可复核记录为准。缺少的效果证据保留未验证，不以工程测试、图写入或自然结束代替。

## 附录B：逐任务原始目标定位与Checkpoint

各任务的原始目标/约束位于Run.objective和Checkpoint首个HumanMessage。R01及R03—R12使用12.1节的取Flag指令模板，只有目标与中文要求存在细微空格/措辞差异；R02额外说明附件客户端和403为正常状态。以下网址仅用于定位历史记录，本轮没有访问。

| 编号 | 初始指定目标 | 本轮读取的最新Checkpoint ID |
|---|---|---|
| R01 | `http://node10.anna.nssnode.cn:28793/` | `1f1d1fac-68fa-6e99-810d-c7c01b7a05c5` |
| R02 | `http://node10.anna.nssnode.cn:28603/` | `1f1d1f86-bdb8-6147-828d-edf7a3dca67c` |
| R03 | `http://node10.anna.nssnode.cn:28632/` | `1f1d1cf4-bc49-6990-80d9-22e05e98a35e` |
| R04 | `http://node10.anna.nssnode.cn:28018/` | `1f1d1cee-44b3-6d3b-81ce-c6c01fba29a0` |
| R05 | `http://node10.anna.nssnode.cn:29024/` | `1f1d1cb3-28e2-61d5-8106-35524a2b0f22` |
| R06 | `http://node10.anna.nssnode.cn:29005/` | `1f1d1b89-2146-608a-81a6-29d751f6fe51` |
| R07 | `http://node10.anna.nssnode.cn:29241/` | `1f1d1b65-d797-6c69-80d4-cb82748b9e97` |
| R08 | `http://node4.anna.nssnode.cn:27450/` | `1f1d1b54-6f24-64ba-80a6-dc8de3cb46fa` |
| R09 | `http://node10.anna.nssnode.cn:29356/` | `1f1d1b3e-6573-6182-80ab-2b4d0e05cfff` |
| R10 | `node4.anna.nssnode.cn:22240` | `1f1d1b35-3c44-6181-813b-104e255ca3bc` |
| R11 | `http://node4.anna.nssnode.cn:26347/` | `1f1d1b0a-e345-6344-806e-1793d98b7fce` |
| R12 | `http://node1.anna.nssnode.cn:24402/login` | `1f1d1aff-9dc0-647d-804d-10a70f28558a` |
| R13 | `未提供目标` | `1f1d1af5-7d12-61f1-8046-f97a1fce777d` |

## 附录C：当前磁盘源码指纹

以下SHA256只冻结本轮审计所读磁盘文件，**不冒充历史Run实际加载的字节码指纹**，也不代表全工作区冻结。历史Run加载来源仍优先看其activation和请求manifest。

| 当前文件 | SHA256 |
|---|---|
| `src/agent_workbench/agent/factory.py` | `88659469989833e94c59aa12b16deec4a8b4323d778a468c712f393cabfd71ee` |
| `src/agent_workbench/agent/state.py` | `f59f7a540f8cf058d2c7e403bc0b580f3a8361e171aab455f2650613fd258a8a` |
| `src/agent_workbench/domain/decision_memory.py` | `94bb18df429643371605f537677d565e7c7507409c1e744c7a2910ff3ca3f84c` |
| `src/agent_workbench/agent/history_assistance.py` | `1aa5dabf486b56e88f7cfd09f60379522cf94d0972ca35fd2b3b1b4d73511c22` |
| `src/agent_workbench/agent/middleware/context_builder.py` | `da973e278b876fe5d326ad06e3cbf443ac39856c7fc5e42d3ecbf9fd7f83e4f7` |
| `src/agent_workbench/agent/middleware/history_assistance.py` | `25ec41d1c0576815a6692957e12a7952bea4fb9c0e99837b7229921570053b5c` |
| `src/agent_workbench/agent/middleware/tool_dispatch.py` | `5b3baca65e25b3bce76780bc6d9fbc51a80f841c2528e9ab352b52f4de73ce37` |
| `src/agent_workbench/runtime/runner.py` | `f838ac87f9f005afe8b9ecd0f1f0b3bd77a6afd62a4e49365e9315b91c1ae51d` |
| `src/agent_workbench/tools/registry.py` | `90e672b7dc7fb1a014e81c35148a8b6c319bfa973e0a82f5391a233918ec8e08` |
| `src/agent_workbench/domain/binary/service.py` | `179064dd3082ac135ed71bccbd663d7f4b9ce7f60c9c42d317789083c8fe8a5c` |
| `web/src/console/useWorkbench.ts` | `3afc2fb16d541cc4fb16b96d13aa31532d56aa281a40f176b80fa590ce3a6002` |
| `pyproject.toml` | `b5d5ec8e044a45a6c8d64249dbde434b9da85921e21af0037001c900b9f887f3` |
| `uv.lock` | `da3ac60095a8f576ba9a903337813f81edc19464a42ccf3259d27cdff4889a6d` |
