# Ultra / A2A / Pi 第一阶段交付报告

> 后续六项 P1 和摘要回流修复见 [审查补修报告](../ultra-review-fixes/repair-report.md)。下文保留首轮交付事实；对应取消、终态、坏结果和轮询限制以补修报告为准。

日期：2026-11-03（北京时间）。仓库：`C:\xjs\rexak-agent`。本次没有调用 Astra、真实模型或渗透目标。

## 1. 交付结论与 Git

已实现正式 Standard / Ultra 创建选项、模式持久化、原 Runner 的 Ultra 工具装配、真实跨语言 A2A 1.0、独立 Pi 多轮循环、持久委派管理、取消与未知状态核对、基础子任务列表。Worker 明确使用 Mock 模型和 Mock 工具。

当前 HEAD：`a5520782651ecb5dd95a7b7d238091570fe08645`。没有创建本次 Commit，没有推送。全部交付是未提交 Diff 和新增文件；不得用此 HEAD 冒充已提交的 Ultra 实现。完整文件清单见本报告末尾及 `delivery-manifest.json`。没有删除源码文件。开发前 tracked 工作区干净，但存在大量历史实验和报告等 untracked 文件，均保留。

实施基于 AGENTS、architecture、implementation-status、0015–0018、现状审计报告，并实际检查 factory、Runner、ToolDispatch、Session/Run ORM、控制指令、工件、迁移、测试与前端代码。现状审计的历史部署结论没有替代本轮现场验证。

## 2. 实现状态

| 能力 | 实际范围 |
|---|---|
| Standard | 默认；继续使用原 Python create_agent / checkpoint / Memory / Executor；不注册委派工具，不要求 Node 服务 |
| Ultra 选择与持久化 | Session `execution_mode` 有数据库约束；API 严格枚举验证；Run 固定数据库模式快照；旧数据回填 Standard |
| 主 Agent | 原 factory 和 Runner；按模式增加四个工具，没有复制 Python 主循环或 Runner |
| 跨语言 A2A | 官方 Python/JS SDK；1.0 JSON-RPC、Agent Card、Task、Message、Artifact、GetTask、CancelTask、polling |
| Pi | 每次委派独立 Agent、消息上下文、目标和工具；Pi 自带循环，Mock Provider 触发两轮工具调用与最终模型响应 |
| 去重 | 本地稳定 UUIDv5、参数冲突拒绝；远端 PostgreSQL 请求唯一键、独立服务端 Task ID、一次性 claim |
| 取消与恢复 | 持久取消意图、晚到请求墓碑、终态确认；重启任务保留 unknown，不自动重跑 Pi |
| 结果与 UI | 身份/结构/大小检查、CAS 工件、有界低信任摘要；Ultra 面板经本地 API 每 3 秒读取任务投影 |
| Worker 权限 | 仅 Mock 工具；固定回环服务、服务令牌、独立数据库角色；没有 Executor、Shell、浏览器或供应商 Key |
| 未实现 | 真实 Worker Provider、真实 Executor 工具、孙 Agent、Pi checkpoint 恢复、拓扑图、A2A streaming/push、分布式多 Worker 服务、Windows 常驻服务安装 |

上下文引用目前仅验证为同 Session 的可用 Artifact UUID，并传递不透明引用；Worker 不解引用、不读取原件。这是完整的阶段一 Mock 边界，不宣称已实现真实证据阅读。

## 3. 固定依赖与兼容适配

实际环境 Node `v24.13.1`，Worker 要求 Node `>=22.19.0`。Python 控制端仍遵循现有 3.12 基线。

- `a2a-sdk==1.3.0`：`pyproject.toml` / `uv.lock`。
- `@a2a-js/sdk=1.3.0`、`@earendil-works/pi-agent-core=1.5.0`、`@earendil-works/pi-ai=1.5.0`：`worker/package.json` / `package-lock.json`。
- HTTP 服务使用 Express 5.1.0、PostgreSQL 驱动 pg 8.16.3；其余版本在锁文件。
- 使用安装包类型和实现核对实际 API：Python 1.x 为 protobuf 模型，JS 1.x 为 codec / oneof 模型，未混入 0.3 示例。
- `worker/src/server.ts` 显式使用 `AgentCard.toJSON` 修复 Card handler 内部对象序列化差异；协议方法仍由官方 `jsonRpcHandler` / `DefaultRequestHandler` 处理。
- 额外的 `/requests/{id}`、`/requests/{id}/cancel` 是项目受控的去重核对/墓碑扩展，不宣称是 A2A 标准方法；任务提交、读取、Artifact 和任务取消仍走官方 A2A。

官方资料：[Python SDK](https://github.com/a2aproject/a2a-python)、[JS SDK](https://github.com/a2aproject/a2a-js)、[Pi Agent](https://github.com/earendil-works/pi/tree/main/packages/agent)。版本另外通过 PyPI/npm 注册表和实际安装包核查。

## 4. 调用链与源码定位

```text
前端 Composer / ExecutionModeSelect
  → SessionCreate.execution_mode → create_session → SessionRepository.create
  → create_run 从 Session 读取模式 → runs.config_snapshot.execution_mode
  → AgentRunner._run_segments：Ultra Worker 预检 + ToolSelection.ultra
  → open_agent_runtime → 官方 create_agent + 原 ToolDispatch
  → delegate_task（原 ToolCall 身份 / control_version / owner generation）
  → DelegationManager.delegate：先提交 intent/submitting
  → A2AWorkerClient.submit → 官方 Python Client.send_message
  → Node authenticated JSON-RPC → 持久 reserve → DefaultRequestHandler
  → PiExecutor.execute → WorkerStore.claim → 新 Pi Agent.prompt
  → Pi 自带循环 / Mock Provider / mock_observe
  → WorkerStore.complete：原子提交 Artifact + 终态 + phase
  → 官方 A2A GetTask → DelegationManager._project → CAS + 本地状态
  → get/wait_delegated_task：有界摘要 + result_artifact_id
  → /api/sessions/{id}/delegations → Ultra 面板
```

关键入口（行号以交付源码为准）：

- `contracts/delegation.py`：ExecutionMode、委派状态、WorkerResult 和公开投影真源。
- `domain/run_state.py::create_run`：数据库模式固定；row-to-JSON 兼容旧 schema 的离线导出夹具。
- `runtime/runner.py::_run_segments`（约 655 行）、`_poll_delegations`（456）、`_cancel_active_jobs`（约 1676）、`_finalize`（约 1928）。
- `tools/registry.py::build_tools`、`agent/factory.py::open_agent_runtime`：按模式工具/提示装配。
- `tools/delegation.py::delegate_task`（28）、`get_delegated_task`（45）、`wait_delegated_task`（51）、`cancel_delegated_task`（58）、`tool_result`（19）。
- `domain/agent_delegations.py::DelegationManager`（45）、`delegate`（62）、`refresh`（125）、`_project`（147）、`cancel`（213）、`reconcile_inactive_parents`（255）。
- `execution/a2a_worker.py::A2AWorkerClient`（34）：固定地址、Card 校验和官方 SDK。
- `worker/src/server.ts::createWorkerServer`（29）：认证、请求校验、服务端 ID、协议路由、去重入口。
- `worker/src/store.ts::reserve`（35）、`claim`（57）、`complete`（60）、`recoverInterrupted`（88）。
- `worker/src/executor.ts::PiExecutor.execute`（11）、`cancelTask`（59）；`pi-runtime.ts::createPiWorker`（38）。
- `runtime/commands.py::submit_control`（约 193）：暂停/取消事务保存子任务取消意图。
- `api/delegations.py::list_delegations`：只读 owner 验证、脱敏任务列表。
- `config/ultra_worker.py`、`scripts/start_ultra_worker.py`：独立角色、DPAPI 服务凭据和无模型 Key 的 Node 启动环境。
- `web/src/console/Ultra.tsx`、`useWorkbench.ts`、`ChatView.tsx`、`App.tsx`：创建选择、持久模式显示与列表。附件草稿按模式隔离，防止切换后复用旧模式草稿。

## 5. 数据迁移与状态语义

迁移：`migrations/versions/a31c90f04d12_ultra_delegations.py`，前序 `f19a30b742c1`。

- 增加 `app.sessions.execution_mode` 和 CHECK；旧 Session 默认 Standard，旧 Run 配置补 Standard。
- 新增 `app.agent_delegations`，明确父 Session/Run/ToolCall、请求摘要、授权快照、远端 Task/Worker 身份、状态和结果引用。
- 新增独立 `ultra_worker.requests`（稳定请求去重/取消墓碑）和 `ultra_worker.tasks`（官方 Task 快照）。
- 不修改 Executor 台账、Operation ID、Checkpoint、图、Plan 或 Memory 的内容归属。未决委派阻止聊天删除；远端去重台账没有实现自动清理。

本地正常路径：`intent → submitting → accepted/working → completed/failed/cancelled/rejected`。
无法判断请求是否接收或查询失败：`unknown`，保留原 delegation_id；不盲目再次提交。
取消：先保存 `cancel_requested=true`，再提交远端墓碑和官方 CancelTask；只有远端终态或无 Worker 的持久墓碑确认后才成为 cancelled。
等待截止只返回当前状态。完成与取消竞态保留真正赢得远端终态事务的状态，completed 不会被改写为 cancelled。

Task ID 由 Node/SDK 服务端生成，绝不复用 delegation_id。`request_id` 和 `worker_id` 元数据必须匹配，已有映射不能悄悄换 Task。A2A 完成不创建 confirmed Finding。

## 6. 实际测试与命令

以下数量分属不同执行，不相加为唯一测试总数。日志/XML 均位于本目录。

| 命令 / 范围 | 通过 | 失败 | 跳过 | 证据 |
|---|---:|---:|---:|---|
| `uv run pytest tests/unit/test_ultra_mode.py tests/integration/test_chat_organization.py -q`，首轮模式/聊天兼容 | 12 | 0 | 0 | initial-tests.xml/log |
| `uv run pytest tests/integration/test_ultra_delegations.py tests/unit/test_ultra_mode.py -q`，中间跨语言验证 | 18 | 0 | 0 | cross-language-final.xml/log |
| `uv run pytest tests/unit/test_state_upgrade_guard.py tests/integration/test_legacy_bundle.py tests/integration/test_ultra_delegations.py -q`，兼容修复后 | 19 | 0 | 0 | fixes-final.xml/log |
| `uv run pytest tests/integration/test_ultra_delegations.py tests/unit/test_ultra_mode.py tests/unit/test_state_upgrade_guard.py tests/integration/test_legacy_bundle.py -q`，包含纯 SDK Mock、Pi、配置隔离 | 29 | 0 | 0 | ultra-final.xml/log |
| `uv run pytest tests/unit tests/integration -q`，完整回归首轮 | 1034 | 3 | 3 | regression.xml/log；失败均已修复 |
| 同上，完整回归修复后 | 1039 | 0 | 3 | regression-final.xml/log |
| 同上，后续重复回归 | 未完成 | 未得到最终统计 | 未得到最终统计 | regression-delivery.log；用户要求尽快且不重复测试后，中止该轮 |
| `npm --prefix worker test` | 5 | 0 | 0 | node-tests.log |
| `pnpm --dir web exec vitest run`，最终前端 | 69 | 0 | 0 | frontend-tests-final.log（此前 68 项也通过） |
| `npm --prefix worker run typecheck` / `run build` | 完成 | 0 编译错误 | — | node-typecheck.log、node-build-final.log |
| `pnpm --dir web build` | 完成 | 0 编译错误 | — | frontend-build-final.log；保留 bundle 大于 500 kB 提示 |
| `uv run pyright` | 完成 | 0 | — | pyright-final.log |
| `uv sync --frozen --all-packages --group dev` | 完成 | 0 | — | dependencies.log |
| `uv run ruff check src tests scripts evals` | 完成 | 0 | — | ruff-active.log；开发中也实际执行并修复新增检查错误 |
| `uv run ruff check .` | 未通过 | 57 项 | — | ruff-full.log；全部在保留的历史 experiments 材料，不在活动代码修改范围 |
| `uv run python scripts/check_encoding.py` | 679 个文件 | 0 | — | encoding.log；默认范围已增加 worker/src 和 worker/test |

完整回归的 3 个跳过：2 项 Windows 符号链接权限条件；1 项未配置真实模型环境变量的 framework compatibility 用例。真实模型、真实目标、真实 Worker Executor 适配测试没有执行，不能标记通过。

首轮全量 3 个失败分别为迁移 head 断言、旧库导出新增列兼容、主 Agent 联调夹具类型。前两项修复保留了原断言语义和旧库只读导出要求，没有删测试或降低断言；第三项改用真实 Toolbox 依赖结构。

跨语言覆盖：纯官方 SDK Mock 提交/查询/Artifact；Pi 两次工具调用；独立上下文；重复本地请求与真实重复 A2A 请求；参数冲突；响应已送达但丢失；远端进程重启；provider failure；等待超时；取消/完成竞争；父暂停及快速恢复后的持久取消意图；跨 Session 读/取消拒绝；过期 owner/control_version；外会话工件引用；未可信 Artifact；不可用服务与取消墓碑；官方 create_agent 主 Agent 完整委派回收。

**最后变更边界**：用户要求停止重复测试后，没有再启动新测试。最后补充的工具结果去除完整 objective、摘要限制为 512 字符，以及 Node Unicode 按码点截断/校验，没有重新运行测试套件。Node 最终编译已实际完成；上述完整回归和 Node 单测不能冒充这两处最后小变更的重新测试结果。

## 7. 个人部署验收

- 日常库现场为 46 completed、4 failed、1 cancelled、2 paused；未主动恢复暂停任务，也未启动日常 Runner 去调用模型。
- 完成数据库和工件备份：`data/backups/ultra-stage1/20261103T132430844330Z`，`verify-backup` 校验 6,755 个文件。备份目录包含私有运行数据，不放进 Git，也不在报告中复制正文。
- 日常库已实际迁移到 `a31c90f04d12`。`preservation-before.json` / `preservation-after.json` 核对 sessions、runs、commands、artifacts、operations 和三类 checkpoint 表；排除新增模式默认字段后，历史记录全文指纹和数量一致，暂停状态保持。
- 原 `start-workbench.cmd --api-only --no-browser --smoke-seconds 180` 已实际通过数据库、SSH、Executor 检查并进入新版控制台。浏览器确认 Standard 默认、Ultra 可选，截图 `ultra-selector.png`；没有发送任务。
- API-only 烟测结束后，控制端按脚本退出。没有宣称日常完整 Runner 已常驻加载新版；原桌面入口仍指向同一启动脚本。
- Kali 23 个安装 Python 文件与本机哈希一致；身份 `kali-01`、能力核对正常、活动 Job 为 0，保留原进程。证据 `deployment-probe.json/log`。本次没有更改 Executor 代码或 fence。
- 独立 Mock Pi Worker 已配置并启动，创建仅有 Worker schema 读写权限的角色。实查无法 SELECT `app.runs`，角色没有 superuser / createdb / createrole / replication / bypassrls；服务鉴权与 A2A Card 正常。证据 `worker-deployment.json`。角色和令牌内容不写入报告。
- 最后 Worker 编译后检查无活动生产 Pi Task，重启本次自己启动的 Worker 进程加载新版，PID 记录于 `worker-launch-pid.txt`。未安装自动开机常驻服务；需要启动该独立服务时使用 `uv run python scripts/start_ultra_worker.py`。Standard 的桌面流程不依赖它。

## 8. 设计偏差、临时适配和限制

1. 协议-only Mock 用例和 Pi 用例在同一开发轮形成，最终有独立的纯 SDK Mock fixture；没有把流程顺序冒充逐阶段发布或已提交 Commit。
2. 持久请求核对/取消墓碑扩展是避免响应丢失重复执行的项目协议，A2A 本身不保证 message_id 去重。不能移除扩展后仍宣称相同可靠性。
3. Agent Card 官方 codec 适配保留并有注释。未来升级 JS SDK 时应检查 handler 是否已修复，不能同时使用内部对象和线模型。
4. Pi 不保存模型私有消息历史或可恢复 checkpoint；Worker 重启任务 unknown，不承诺无损恢复。上下文引用尚不解引用。
5. 主 Agent 和 Worker 都有各自终态语义。父自然完成/失败/暂停会保存子任务清理意图，远端可能暂时未确认；父 completed 不表示所有子任务已停止。父取消则合并子任务确认后才可完成取消。
6. 不可信 completed Artifact 会保留 remote_state=COMPLETED，但本地置 unknown、拒绝证据；这是保守处理，会导致该记录长期未决并阻止聊天删除，需要后续提供明确人工/协议异常处置方式。
7. 远端请求去重/墓碑台账未实现保留期和删除联动。自动清理前必须保证旧请求不会在去重记录消失后重新产生 Worker。
8. 第一阶段没有分布式 Worker 租约/Executor 子身份协议。PG advisory lock 限制一个服务实例；它不是未来真实 Operation 的执行 fence。暂不开放多进程服务扩容。
9. API 列表最多返回最近 100 个任务；后台每批最多 64 个、并发 4 个按 updated_at 轮询。没有总任务时长/费用上限；大规模任务列表分页和资源调度不属于阶段一。
10. Worker 部署脚本复用现有 DPAPI helper，服务凭据与模型配置分离。未将控制端主库凭据传给 Node。未实现 Windows Service 安装或自动服务重启。

## GPT-6 Astra 专项审查输入

### A. A2A 状态一致性

实际：本地委派、远端请求、A2A Task 分表；远端 `complete` 同事务提交终态、Artifact、phase，`save` 拒绝覆盖已终态 Task；查询异常保留 unknown。SDK 异步事件 drain 不再是终态唯一提交点。

路径：`worker/src/store.ts:60 complete` / `:12 save` / `:88 recoverInterrupted`；`executor.ts:11 execute`；Python `agent_delegations.py:147 _project` / `:125 refresh`。

覆盖：响应丢失、进程重启、provider failure、取消与完成竞争、伪造 Task ID/Artifact、完整跨语言回收。

待审：① DB 连接中断但 Node 进程仍活着时，advisory-lock 连接与 pool 写连接的生命周期是否允许旧运行器迟到提交；② SDK ResultManager 的迟到非终态写入是否在所有路径受终态保护；③ protocol/result rejection 与远端执行终态应否分开建模，避免已停止任务永久 unknown；④ 受控 Card 编码适配是否覆盖所固定 SDK 的全部嵌套字段。没有做任意事务语句间强杀的全面故障矩阵。

### B. 委派幂等

实际：`uuid5(parent_run_id, 'agent-delegation:' + tool_call_id)`；参数摘要冲突拒绝；本地先提交 submitting；Node 按 UUID request/message ID 原子保留 Task/Worker 映射，`phase=reserved AND NOT cancel_requested` 才可 claim 一次。未知请求只 lookup，不自动重发。

路径：Python `agent_delegations.py:62 delegate`、`:125 refresh`；Node `server.ts` SendMessage middleware、`store.ts:35 reserve` / `:57 claim` / `cancelRequest`。

覆盖：重复工具调用、真实并发重复 A2A 请求、不同参数复用、已送达响应丢失、服务重启后重复、晚到请求撞取消墓碑。

待审：① Worker 台账未来 GC/会话删除是否会破坏长期去重；② controller 在 submitting 提交后、实际 HTTP 发送前崩溃时，没有自动重发，可能永久无 Worker，这是明确的安全取舍；③ 并行 ToolCall 的父锁顺序与唯一约束是否充分；④ HTTP 4xx 与已持久保留意图的边界是否应细分 rejected/unknown。显式新 ToolCall 是新委派，不做自然语言语义去重。

### C. Checkpoint 与上下文隔离

实际：主 Agent 使用原 LangGraph thread；每个 Worker 创建独立 Pi Agent/messages。Worker 不写主 checkpoint、Plan、Focus、Memory。只传目标和经归属校验的不透明工件引用；结果经严格 schema 和来源映射入 CAS，不拼接 Worker 完整历史。主 ToolMessage 有界输出。

路径：`pi-runtime.ts:38 createPiWorker`；`agent_delegations.py:62 delegate` / `:147 _project`；`tools/delegation.py:19 tool_result`；原 `factory.py::open_agent_runtime`。

覆盖：两个 Worker 并行上下文隔离、外会话 ref 拒绝、官方 create_agent 回收、原 checkpoint/旧库导出回归。

待审：① objective/summary 仍是低信任文本，必须始终按数据处理；② 后续解引用 Artifact 时的双向授权和大正文工件化；③ 后续 Pi checkpoint 不能借用主 thread 或共享可写状态；④ 最后工具输出预算小改动未按用户要求重测，审查时只需核对该有界序列化，不必重审整个上下文系统。

### D. 取消与暂停传播

实际：控制指令事务写 cancel_requested；Runner 最终父状态提交也记录清理意图；独立后台任务执行远端取消，不阻塞 Standard。先持久墓碑，再官方 CancelTask；Pi abort 后等待 loop 返回。父暂停不恢复旧 Pi，快速暂停/恢复仍保留清理意图。父 Run 取消必须合并子任务确认。

路径：`runtime/commands.py::submit_control`；`runner.py::_poll_delegations` / `_cancel_active_jobs` / `_finalize`；Python `cancel`；Node `executor.ts:59 cancelTask`、`store.ts::cancelRequest/complete`。

覆盖：wait timeout 非失败、取消真实运行 loop、父暂停、快速恢复后仍取消、完成赢得竞争、服务断线取消待确认、取消墓碑阻止晚到请求。

待审：① 父已 completed/paused 与子仍 cancel_requested 的展示语义和运维处置；② 后台轮询服务进程停止时未决任务可能继续运行直到恢复核对；③ Node SIGTERM/数据库故障与 active loop 的协调，未实现专门 supervisor；④ 是否需要记录暂停原因及新委派与旧任务的显式替代关系。当前没有真实 Executor Operation，Pi abort 不提供远端进程终止证明。

### E. Executor 权限边界

实际：Worker 只注册 mock_observe，不持有 Executor client、Shell、Cookie、浏览器、模型 Key 或控制端 DB 权限；授权快照只在本地业务表。控制端委派工具经过原 ToolDispatch，再复核 run 所属、租约代次、control_version、模式、同会话工件。没有修改 Executor fence 或操作身份。

路径：`tools/delegation.py`、`agent_delegations.py:62 delegate`、原 ToolDispatch；`pi-runtime.ts` 工具 allowlist；`scripts/start_ultra_worker.py` 独立角色和环境；`config/ultra_worker.py`；原 `execution_dispatch.py` / Executor 不变。

覆盖：旧 owner、错 control_version、跨 Session 读/取消、错 ref；现场角色无 app 表读取权限，Kali 23 文件哈希一致。

待审：下一阶段必须设计 Worker → 控制端的工具网关、独立执行身份、Scope/Identity/Operation 绑定、权限快照版本和 fence。不能把主 Runner 的身份令牌发给 Node，也不能把“Pi Agent 已取消”映射成远端 Operation stopped。真实工具的共享浏览器/Cookie/终端资源锁、幂等与副作用恢复尚未实现，不能靠放宽 fence 接入。

## 9. 后续启动

Standard：继续双击原 Rexak Agent 入口。

独立 Ultra Mock Worker：首次新环境先 `uv run python scripts/start_ultra_worker.py --configure`，再 `uv run python scripts/start_ultra_worker.py`；依赖须先安装并构建 `worker`。本机此次已配置并启动。Worker 不可用时 Ultra 明确报故障，Standard 不受其可用性影响。

后续真实模型、真实目标效果和真实 Executor Worker 适配不应与本报告的 Mock 工程验收混淆。

## 10. 完整文件清单

### 修改（未提交）

- `docs/architecture.md`
- `docs/implementation-status.md`
- `pyproject.toml`
- `scripts/check_encoding.py`
- `src/agent_workbench/agent/factory.py`
- `src/agent_workbench/api/routes.py`
- `src/agent_workbench/config/settings.py`
- `src/agent_workbench/contracts/identity.py`
- `src/agent_workbench/contracts/models.py`
- `src/agent_workbench/contracts/organization.py`
- `src/agent_workbench/domain/chat_deletion.py`
- `src/agent_workbench/domain/run_state.py`
- `src/agent_workbench/maintenance/diagnostics.py`
- `src/agent_workbench/persistence/repositories.py`
- `src/agent_workbench/persistence/tables.py`
- `src/agent_workbench/runtime/commands.py`
- `src/agent_workbench/runtime/runner.py`
- `src/agent_workbench/tools/registry.py`
- `tests/unit/test_state_upgrade_guard.py`
- `uv.lock`
- `web/src/App.tsx`
- `web/src/api/client.ts`
- `web/src/api/generated/schema.d.ts`
- `web/src/console.css`
- `web/src/console/Attachments.test.tsx`
- `web/src/console/Attachments.tsx`
- `web/src/console/ChatView.tsx`
- `web/src/console/Sidebar.test.tsx`
- `web/src/console/Workbench.tsx`
- `web/src/console/useWorkbench.ts`

### 新增（未提交）

- `docs/decisions/0019-ultra-a2a-pi-stage1.md`
- `migrations/versions/a31c90f04d12_ultra_delegations.py`
- `reports/ultra-stage1/backup-verify.log`
- `reports/ultra-stage1/backup.log`
- `reports/ultra-stage1/cross-language-final.log`
- `reports/ultra-stage1/cross-language-final.xml`
- `reports/ultra-stage1/cross-language.log`
- `reports/ultra-stage1/cross-language.xml`
- `reports/ultra-stage1/delivery-manifest.json`
- `reports/ultra-stage1/dependencies.log`
- `reports/ultra-stage1/deployment-probe.json`
- `reports/ultra-stage1/deployment-probe.log`
- `reports/ultra-stage1/desktop-entry.log`
- `reports/ultra-stage1/encoding.log`
- `reports/ultra-stage1/final-worker-load.json`
- `reports/ultra-stage1/fixes-final.log`
- `reports/ultra-stage1/fixes-final.xml`
- `reports/ultra-stage1/fixes.log`
- `reports/ultra-stage1/fixes.xml`
- `reports/ultra-stage1/frontend-build-final.log`
- `reports/ultra-stage1/frontend-build.log`
- `reports/ultra-stage1/frontend-tests-final.log`
- `reports/ultra-stage1/frontend-tests.log`
- `reports/ultra-stage1/implementation-report.md`
- `reports/ultra-stage1/initial-tests.log`
- `reports/ultra-stage1/initial-tests.xml`
- `reports/ultra-stage1/node-build-final.log`
- `reports/ultra-stage1/node-dependencies.log`
- `reports/ultra-stage1/node-tests.log`
- `reports/ultra-stage1/node-typecheck.log`
- `reports/ultra-stage1/preservation-after.json`
- `reports/ultra-stage1/preservation-before.json`
- `reports/ultra-stage1/preservation_probe.py`
- `reports/ultra-stage1/production-migration.log`
- `reports/ultra-stage1/pyright-final.log`
- `reports/ultra-stage1/pyright-initial.log`
- `reports/ultra-stage1/pyright-second.log`
- `reports/ultra-stage1/pyright-third.log`
- `reports/ultra-stage1/regression-delivery.log`
- `reports/ultra-stage1/regression-final.log`
- `reports/ultra-stage1/regression-final.xml`
- `reports/ultra-stage1/regression.log`
- `reports/ultra-stage1/regression.xml`
- `reports/ultra-stage1/ruff-active.log`
- `reports/ultra-stage1/ruff-full.log`
- `reports/ultra-stage1/ruff-initial.log`
- `reports/ultra-stage1/ultra-final.log`
- `reports/ultra-stage1/ultra-final.xml`
- `reports/ultra-stage1/ultra-selector.png`
- `reports/ultra-stage1/worker-configure.log`
- `reports/ultra-stage1/worker-deployment.json`
- `reports/ultra-stage1/worker-launch-pid.txt`
- `scripts/start_ultra_worker.py`
- `src/agent_workbench/api/delegations.py`
- `src/agent_workbench/config/ultra_worker.py`
- `src/agent_workbench/contracts/delegation.py`
- `src/agent_workbench/domain/agent_delegations.py`
- `src/agent_workbench/execution/a2a_worker.py`
- `src/agent_workbench/tools/delegation.py`
- `tests/integration/test_ultra_delegations.py`
- `tests/unit/test_ultra_mode.py`
- `web/src/console/Ultra.test.tsx`
- `web/src/console/Ultra.tsx`
- `worker/package-lock.json`
- `worker/package.json`
- `worker/src/executor.ts`
- `worker/src/pi-runtime.ts`
- `worker/src/server.ts`
- `worker/src/store.ts`
- `worker/test/mock-a2a-server.ts`
- `worker/test/pi-runtime.test.ts`
- `worker/tsconfig.json`

删除：无。忽略的构建目录 worker/dist、web/dist、node_modules 和私有凭据不是提交内容。
