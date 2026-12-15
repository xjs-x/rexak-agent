# Ultra Goal Stage 4：关键发现与运行中上下文更新

日期：2026-11-04。已阅读 Stage 1～3 报告、Stage 3 专项修复报告、AGENTS.md、0021～0022 决策及实际调用链。以当前未提交工作树和本目录验收记录为准。

实现了 Worker 主动上报候选发现、Main 推理前自动接收、等待提前返回，以及 Main 向存活 Worker 补充上下文。Main 使用原 LangChain create_agent；Worker 使用原 Pi Agent 原生循环。没有调用 Astra，没有 commit/push，没有开发 Stage 5，没有调用付费模型或真实靶场。

## 版本与验证边界

- Git HEAD：`a5520782651ecb5dd95a7b7d238091570fe08645`。本轮没有提交；前期 Ultra 及其他任务的未提交内容仍保留，不能将整个 git diff 归为 Stage 4。
- SDK 与依赖没有升级：Pi agent-core/pi-ai 1.5.0、A2A JS/Python 1.3.0，协议仍为 A2A 1.0。没有引入 MQ、Planner、新 Agent 循环或 Coding Agent 会话框架。
- 唯一一次完整回归：**1100 通过、0 失败、3 跳过**，468.15 秒。对应 `regression-source-manifest.json`，487 个源文件，汇总 SHA256 `dccde0fdcdbe33ae985a120095c8f631e55415d88118ce926d3bbe6aa3fd2e11`。
- 全量之后仅修改三个源文件：`domain/collaboration.py` 加强父 ToolCall 的跨 Worker 参数冲突保护；`worker/src/server.ts` 更新 Agent Card 版本与实际能力描述；`test_ultra_collaboration.py` 添加两个对应断言。补验 **2 通过**，Worker 再构建通过，真实服务用官方 Python A2A Client 核对 Card 0.3.0。没有再次跑全量。
- 最终源清单为 `final-source-manifest.json`，SHA256 `77bb4dcb37ae96c96bb170a75bd5a2d35138b3f8a08d415e847e381eb5b633a9`。不将全量前后的不同版本合称“最终源码重新全量通过”。

## 实际事件流

### Worker → Main

```text
Pi 自主调用 report_finding(summary, background?, evidence_artifact_ids?)
 → 运行时从实际 evidence_reads / output_refs 收集所选来源
 → 固定回环地址 + collaboration:v1 任务 HMAC
 → 私有 FastAPI /api/internal/delegations/{id}/findings
 → 真实 A2A task/worker/context running 状态核对
 → Session → Run → Delegation 锁内检查身份、租约、控制版本、取消与授权
 → 原 Stage 2 收据 / Stage 3 Operation、Artifact、范围和 CAS 哈希校验
 → PostgreSQL 持久化 unverified_candidate 事件
 → 工具返回 event_id；Pi 继续自己的循环
 → Main 下一次 abefore_model 读取新发现
 → HumanMessage + collaboration_cursor 一起进入原 LangGraph Checkpoint
 → 原 Main 模型继续推理
```

`report_finding` 没有固定轮数策略，也不自动结束 Worker。模型只选择自己实际读过或产生过的 Artifact ID；运行时填充真实收据，Python 再校验。无证据候选可以上报；伪造 ID、其他委派的收据、不可用来源或错误范围不能成为有效引用。来源合法仍不代表结论正确，没有创建 confirmed Finding 的路径。

上报请求序列化最多 48 KiB；summary 最多 1000 字符、background 2000 字符，历史读取及输出引用各最多 8 条。文本通过已有脱敏函数处理；完整工具日志和证据正文继续留在工件中，不上传私有推理历史。

### Main 推理前交付与等待唤醒

`agent/middleware/collaboration.py::CollaborationMiddleware.abefore_model` 只在 Ultra 工具集装配，位于原压缩 Middleware 之后。每批按 Run 内序号读最多 8 个事件，保留 delegation/task/worker/context 身份，以稳定 `worker-finding:<event_id>` HumanMessage ID 写入。内容明确标为不可信候选数据，不能成为系统指令。

交付游标属于 Checkpoint，形如 `{run_id, sequence}`，与消息处于同一图更新。业务表没有提前写 consumed 标志。节点提交前失败会重读同一事件 ID；节点提交后模型失败，恢复时使用原消息。add_messages reducer 按 ID 去重，独立游标避免消息压缩后重复投递。没有覆盖 Plan、Focus、Memory 或既有消息。

Session/Run 锁内分配业务序号并提交，避免并发先分配、后提交造成游标跳过晚提交事件。Main 补充消息也占用 Run 序号，但不影响按 finding 方向读取。

`wait_delegated_task` 使用当前 Checkpoint 游标，每 250 ms 核对当前 Run 新发现；任何 Worker 的新发现都可以提前结束等待，工具返回 `new_finding_ids`，随后 Middleware 正式交付。等待返回时任务可以仍为 working，不把等待超时当失败。已经开始的模型请求和 Executor 操作不被打断。

Run 暂停或终止后不启动模型、不恢复 Run；已持久化事件保留。当前自动交付范围是对应的父 Run，不做跨 Run 的隐式历史合并。

### Main → 存活 Worker

```text
send_delegated_message(delegation_id, message, context_refs?)
 → Main 原 ToolDispatch / 控制检查
 → 校验当前 Run 归属、存活授权与可共享 Session 引用
 → 先保存 accepted 消息意图
 → 每 Worker 有序发送；固定服务凭据、真实 A2A Task 身份
 → /requests/{request_id}/messages/{message_id} 受控扩展
 → Node 私有 durable inbox 预登记并去重
 → 控制端再次准入校验
 → 同一个 Pi Agent 的 agent.steer(user message)
 → queued
 → 原生 message_end 的可等待监听器再次检查父状态
 → 纳入 Pi 上下文后保存 consumed
```

评估了当前官方 A2A DefaultRequestHandler 与实际 reserve/claim/execute 路径。本服务的 SendMessage 是一次性创建任务入口，不能把运行中补充误当第二次 execute。采用已有认证 `/requests` 通道的轻量扩展，不增加私有 JSON-RPC 方法，不替换官方 A2A 创建、查询、取消和 Artifact 返回协议。Agent Card 的 streaming/pushNotifications 仍为 false，没有假称支持 A2A 推送通知。

Pi 使用原 Agent 实例和上下文，不销毁重建。steer 在原生边界处理，当前有副作用工具继续运行。补充内容为 user 数据，只含建议/线索/引用元数据，不能改变固定工具集合、Scope、Identity、授权快照或 Executor fence。Worker 不直接向其他 Worker 发消息；是否转发由 Main 决定。

## 交付语义、幂等与异常

| 状态 | 实际含义 |
| --- | --- |
| finding persisted | 控制端已持久化候选事件；不等于 Main 已推理 |
| accepted | 控制端已持久化 Main 补充消息；不等于 Worker 收到 |
| queued | Node 已把消息交给当前 Pi 实例的 steering 队列 |
| consumed | 原生 Pi 消息事件确认纳入该实例上下文；不证明模型遵从或结论正确 |
| delivery_unknown | 响应/入队窗口无法可靠确定，保留不确定性 |
| not_delivered | 当前上下文不允许投递，或准入失败 |
| context_lost | 未消费消息对应的内存上下文已结束或丢失，不自动续建 |

- Worker 发现 ID：`uuid5(delegation_id, "finding:" + pi_tool_call_id)`。
- Main 消息 ID：`uuid5(parent_run_id, "delegated-message:" + parent_tool_call_id)`；请求摘要包含目标 delegation_id。重放改正文或改目标 Worker 均拒绝，不能产生第二次投递。
- 发现重复请求返回同一持久事件；同 ID 异参冲突。失去上报响应可以重试同一候选事件，不触发任何 Executor 操作重发。
- Main 先持久化意图；控制端重启后可由下一次 Middleware 或 get_delegated_task 对账。先 GET 查询远端回执，缺失时沿同 ID 发送；Node Inbox 防止重复注入。
- 每 Worker 的补充序号连续，Node 拒绝跳号；控制端独立 advisory lock 串行发送，不在网络等待期间持有父 Session/Run 控制锁。
- Node 先登记 enqueuing 再调用 steer；中间窗口不凭猜测再次注入。重启时未消费记录转为 context_lost。没有实现 Pi 对话恢复，也不把未知窗口标为已消费。
- 父取消/暂停、租约或控制版本变化，在接收、入队准入和 Pi 纳入上下文边界检查。已取消 Worker 不能新上报或接收指令；已存发现作为历史候选保留。
- Worker 终态仍可 GET 对账旧消息回执，不能再 POST 新指令。此处修复了测试发现的“Worker 已消费但控制端一直显示 queued”问题。
- 消息/发现不改变 Stage 3 对未知远端执行、叶资源取消、Operation 幂等及迟到输出的处理。

## 数据与源码位置

迁移：`migrations/versions/d94a620e3c58_worker_collaboration.py`，前序 c83f510d2b47。只新增 `app.delegation_collaboration` 与 `ultra_worker.messages`。受限 Worker 角色只得到新私有 Inbox 的 SELECT/INSERT/UPDATE；实查 app schema USAGE=false。没有让 Worker 查询业务表。

图状态只增加可选 collaboration_cursor，旧快照缺字段按 0 读取，状态版本仍为 8。旧 handoff_snapshot 不回填 collaboration_access；历史 Worker 无新协作权限。新有执行授权 Worker 为原八工具加 report_finding，共九工具。

新增源文件：

- `src/agent_workbench/contracts/collaboration.py`：有界请求、引用与回执类型。
- `src/agent_workbench/domain/collaboration.py`：report、findings、send、reconcile_messages/reconcile_run、admit_message、来源校验及序号。
- `src/agent_workbench/api/worker_collaboration.py`：私有上报与消息准入路由。
- `src/agent_workbench/agent/middleware/collaboration.py`：Main Checkpoint 交付。
- `worker/src/collaboration.ts`：findingTool、固定通道、steeringInbox 与原生消费监听器。
- 上述迁移、`docs/decisions/0023-ultra-live-collaboration.md`。
- `tests/integration/test_ultra_collaboration.py`、`tests/support/collaboration_api.py`、`worker/test/collaboration.test.ts`、`worker/test/collaboration-a2a-server.ts`。

修改源文件：

- Python：`agent/factory.py`、`agent/state.py`、`api/app.py`、`contracts/delegation.py`、`domain/agent_delegations.py`、`execution/a2a_worker.py`、`persistence/tables.py`、`tools/delegation.py`。
- Node：`server.ts`、`store.ts`、`executor.ts`、`pi-runtime.ts`、`task-package.ts`。
- 测试：`tests/unit/test_state_upgrade_guard.py` 更新迁移 head；`tests/integration/test_ultra_node_suite.py` 将共用数据库的 Node 测试文件串行执行，避免恢复测试误 fence 其他测试文件的活任务，没有降低断言。
- 前端 API 类型与生产资源按原命令生成/构建，没有添加新的前端监控平台。没有删除源码或更改 Executor 源码。

## 实际测试

| 实际命令/范围 | 通过 | 失败 | 跳过 | 证据 |
| --- | ---: | ---: | ---: | --- |
| `uv run pytest tests/unit tests/integration -q --tb=short --junitxml=reports/ultra-goal-stage4/regression.xml` | 1100 | 0 | 3 | 唯一完整回归，regression.xml |
| 上述回归 unit 部分 | 574 | 0 | 2 | XML 按 classname 分类 |
| 上述回归 integration 部分 | 526 | 0 | 1 | 含 Stage 1～3、Standard、Checkpoint、Executor 及新协作链路 |
| 上述回归中的 Node 全套，`node --import tsx --test --test-concurrency=1 test/*.test.ts` | 32 | 0 | 0 | node-all.log；已计入 Python Node 启动器，不能再当独立 Python 用例相加 |
| `pytest ...test_ultra_collaboration.py::test_native_main_and_pi_use_live_messages_before_worker_completion` | 1 | 0 | 0 | main-pi-final.xml，亦在全量中通过 |
| `pytest ...test_ultra_collaboration.py::test_delivery_checkpoint_replay_pause_and_source_rejection` | 1 | 0 | 0 | checkpoint-final.xml，亦在全量中通过 |
| `pytest ...test_ultra_collaboration.py::test_parent_message_call_cannot_change_payload_or_worker` | 2 | 0 | 0 | 全量后补验，idempotency-final.xml |
| `node --import tsx --test test/collaboration.test.ts` 的开发期定向运行 | 1 | 0 | 1 | 当时没有 PG 环境变量；对应数据库用例后在全量 Node 套件执行通过 |
| web：`node node_modules/vitest/vitest.mjs run` | 69 | 0 | 0 | 7 个文件；本轮实际执行 |

全量三个跳过项：Windows 两个符号链接测试缺额外权限；一个 Xiaomi 实际 Provider 测试未配置 XIAOMI_API_KEY。本轮没有付费模型调用，百炼配置只做启动读取及 health 核对。

其他实际检查：

- `uv sync --frozen --all-packages --group dev`：111 个包检查通过。
- `uv run ruff check src executor/src tests scripts`：通过；`uv run ruff check .`：**57 项失败**，均在既有 experiments 冻结/历史材料，未清理无关实验，不声称仓库级 Ruff 全绿。
- `uv run pyright`：0 errors / warnings。
- `uv run python -X utf8 scripts/check_encoding.py`：745 个代码文件 UTF-8 无 BOM 检查通过。
- Worker `npm run build`：TypeScript 编译通过；最终 Card 文案更新后再构建通过。
- web `npm run generate:api`、`npm run build`：通过，保留现有单个 JS 包超过 500 kB 的构建提示。
- `uv run python -X utf8 scripts/generate_executor_contracts.py --check`：协议副本与真源一致。

真实链路测试明确断言了：Worker 在任务结束前 report；Main 模型实际看到候选消息并改变下一步调用；wait 提前返回时 Worker 尚在 working；Main 发新线索后，后续物理 OpenAI-compatible 请求包含该 supplement，Worker 输出据此生成；消息响应丢失后通过 GET 对账且实际发送只有一次；最终 consumed 回执来自原生 Pi 事件。不是只检查 API 成功。

另覆盖两 Worker 并发的顺序/归属、取消一个而另一正常完成、无证据候选、错误服务凭据、伪造来源、异参重复、终态拒绝、暂停不恢复、真实 PostgreSQL Checkpoint 在模型异常/关闭连接/重建图后只保留一次候选。Node 覆盖当前工具未结束时 steer 不提前消费、Inbox 重复/冲突/跳号/取消、queued/consumed 不回退与上下文丢失。

开发期失败没有隐藏：focused.xml 曾 2 失败/1 通过（Main 测试模型签名、合成 Provider 对 text 数组处理错误）；concurrent-debug.xml 曾 1 失败用于定位 Provider 夹具；focused-final.xml 曾 1 失败/2 通过，暴露并修复终态回执对账问题。idempotency-initial.xml 曾 2 失败，实际冲突已拒绝但测试误将小写错误码写成大写，改为比较 ErrorCode 枚举后两项通过。最终验收以全量和所列定向补验为准。

## 部署与状态保留

1. 部署前只读探针：原两个任务均 paused，Worker 无 reserved/running，Kali active_jobs=0。
2. 备份：`data/backups/ultra-goal-stage4/20261104T063319723362Z`。数据库导出、工件复制及 `workbench verify-backup` 完成，6755 文件校验通过。
3. 日常数据库已从 c83f510d2b47 增量升级至 d94a620e3c58。migration.json 核对受限角色权限；未改变原模型/服务密钥。
4. 本机 Worker 在确认无活动请求后更新启动。新 Node PID 31752，创建时间 2026-11-04T14:43:34+08:00；官方 Python A2A Client 成功连接 Card 0.3.0，未认证 health 返回 401；health 仍为 bailian / deepseek-v4.1-flash。compiled SHA、接口、进程见 worker-loaded.json / worker-process.json。
5. 原桌面 Rexak Agent.lnk 仍指向本仓库 start-workbench.cmd，实际运行 `--api-only --no-browser --smoke-seconds 8`，数据库/SSH/Executor/控制台启动通过并正常退出，退出码 0。没有启动日常 Runner 或恢复暂停任务。API 在验收后退出，Worker 与数据库仍运行，原双击入口可正常启动。
6. Kali 实装 24 个 Python 文件哈希与本机一致，identity/capability 核对通过，boot_id 仍为 `2268770-6c37d7e87528`、active_jobs=0。执行端代码没有变化，因此保留原 Kali 进程，没有重新部署或执行靶场任务。
7. preservation.json：原业务表共同记录计数一致、两个暂停任务指纹一致、.env 哈希一致、Kali boot 未变；仅新增的协作业务表为空。测试数据均在隔离数据库与临时工件目录，日常库没有新增合成委派。

## 剩余限制与后续接口

- 当前是安全边界上的及时交付：Main 下一次推理前或 wait 轮询边界获取发现。不会抢占已开始的模型请求或执行操作，也不会在 Main 结束后自动唤醒 Run。
- consumed 证明 Pi 纳入上下文，不是模型理解、服从或验证事实。若纳入后、下一次物理模型请求前进程退出，不得据此宣称模型已经使用。
- Pi 完整历史仍不持久化。Node 崩溃后未消费消息为 context_lost，执行未知仍沿 Stage 3 处理，不能无损恢复；极小的 enqueuing 窗口保持 delivery_unknown，直到有可靠终态/重启对账，不盲目再次注入。
- 新 Inbox 的重启失效规则用真实数据库恢复函数验证；没有在日常运行库杀死有活任务的 Worker。生产部署验收只在无活任务时重启。
- Stage 3 的工作目录隔离不是 OS 沙箱；Scope、权限、Operation 与 fence 没有放宽。没有新增 Kali 工具、直接 Node shell/fs、SSH 旁路或浏览器资源共享。
- 保留 context_id、event_id、message_id、来源引用和独立交付回执，供后续明确设计续用接口；本轮没有 Worker 历史续用、跨任务恢复、Flag 自动验证/复盘、递归委派、Worker 直连通信或新任务 DAG。

完成 Stage 4 后停止，等待用户复核。
