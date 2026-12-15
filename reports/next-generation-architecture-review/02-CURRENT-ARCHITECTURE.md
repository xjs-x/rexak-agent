# 02　当前工作树与事实归属

2026-12-13 · [总判断](FINAL.md) · [文件、符号、表字段与索引清单](evidence/inventory.json)

审查对象为 C:/xjs/rexak-agent 的磁盘文件。HEAD 94bd7317210ebeb62276554e7d2cafb268adaee2，开始时 Git 状态 741 条，含修改、删除、未跟踪目录。按目录递归盘点 788 个文件，Python 做 AST 解析，TS/TSX 建符号索引，主调用链、读写边界和相关测试重点人工阅读。未逐行审完全部文件、生成物和外部依赖。清单中 src 263、worker/src 19、web/src 80、executor/src 27、迁移 40、三端测试目录 296，Web 测试计在 web/src。该指纹比单独引用 HEAD 更适合本轮复查。下文省略的 Python 前缀为 `src/agent_workbench/`。行号指此快照。

## 1　运行时关系

```mermaid
flowchart TD
 UI[React App] -->|HTTP / SSE| API[FastAPI]
 API --> DB[(业务表与协作事件)]
 Runner[Runner] --> DB
 Runner --> Main[create_agent / LangGraph]
 Main <--> CP[(Checkpoint / Store)]
 Main --> Domain[领域服务]
 Domain --> DB
 Domain -->|A2A| Node[独立 Node 服务 / Pi 实例]
 Node --> WP[(ultra_worker)]
 Node -->|控制端受限接口| API
 Domain --> Client[Operation / 执行客户端]
 Client --> E[Executor / 本地台账]
 E --> Output[执行输出]
 Output --> Art[Artifact 原件与元数据]
 Art --> V[Verification / ReportVersion]
 V --> DB
```

这是控制与数据关系简图。实际路径有直接领域读取、Worker 回调、异步结果投影，不能把每条连线视作同步网络跳。

|边界|源码落点|关键语义|
|---|---|---|
|入口与服务|start-workbench.cmd，api/app.py:40,90,182 起，web/src/main.tsx:1–14|桌面脚本保留。FastAPI 生命周期、路由与控制台分离。API 接受请求、持久化事实，Runner 推动任务。|
|调度|runtime/runner.py:187,373,419,484,641–712,746,835|普通服务和指定 Run 分支不同。跨会话用 asyncio task，心跳、控制、等待探测与委派巡检独立。step、segment 是调度边界，模型工具循环由官方图持有。|
|装配|agent/factory.py:182–240,244–309|绑定模型和工具。独立连接打开 AsyncPostgresSaver、AsyncPostgresStore，检查历史节点后建图。恢复时按需接旧节点名。|
|图执行|runtime/runner.py:1366,1505–1580,1679,1770,1936,2218|输入分段，astream 明确 sync，检查 active_run_id 与已写 delivery IDs，再确认交付。收尾、归档、未结算叶子检查和取消各有边界。|
|模型|models/provider.py:101,174,221,269，agent/middleware/model_observer.py:44，models/invocation.py:48,148,160,455,498,521|绑定配置、供应商适配、响应归档、用量和 pending_sync 分离。重连尝试与逻辑调用不可混计。Pi 使用 worker/src/model-provider.ts:28,46,67 的独立实现。|
|控制与执行|agent/middleware/tool_dispatch.py:51,96，tools/operation.py:47–86，execution/client.py:34–68|分开记录准入、派发、确定拒绝、传输不确定与真实结果。相同 Run 与调用 ID 比对请求摘要，不同参数冲突。|
|执行岛|executor/src/workbench_executor 下 ledger.py、job_worker.py:212,275、processes.py:202、browser.py:133–139,252、http_sessions.py:125–192|执行台账在岛内 SQLite。进程型作业可启动子进程，浏览器有实例和上下文边界，HTTP 有独立注册表。并非每个领域读取都启动进程。未连接或测试执行岛。|
|协作|execution/a2a_worker.py:71–128，worker/src/server.ts:34,175、executor.ts:16–29,116–132,171–206、store.ts:30–65,96,134,151,177|控制端 HTTP 客户端配置 polling。常驻 Node 服务接受任务，按委派创建 Pi，持久请求、可见进度和可恢复历史分开。|
|接力|domain/work_items.py:144,273,359,455,563，runtime/work_items.py:46,242,283,321,356，domain/work_item_inline.py:125,316,462|工作目标、认领、执行尝试、真实操作分别有身份。同一 Worker 上下文可承载多个工作，内联不等于新建进程。|
|成果|domain/finding_pipeline.py:71,152,327,477，domain/findings.py:127,514–577，domain/reports.py:77,460,597–645,701–810|来源复查、候选修订、验证与不可变发布分开。报告生成与 Mission 完成分开。|
|展示|web/src/App.tsx:62–99,374,419–422,492–499，console/useWorkbench.ts:534–677，pages/taskReads.ts:51–161,177–213|页签为 React 本地状态。API 读模型、SSE、轮询和分页面向不同视图。详见 08。|

## 2　数据库与并发边界

ORM 在 persistence/tables.py 中有 40 个直接声明表名的类。此数不含继承字段、LangGraph 内表、独立 schema 和执行岛台账。persistence/db.py:48–65 为异步 SQLAlchemy 池，启用 pre_ping、1800 秒 recycle。Saver 和 Store 独立连接，不能用业务池上限推算全系统连接数。迁移脚本与 ORM 是静态证据，未确认日常库的实际版本、索引使用率和膨胀。

|表与行号|可依赖的数据|读写与增长风险|
|---|---|---|
|missions 222、sessions 259、runs 292、commands 339|长期目标、对话线程、运行批次、指令|最新 Mission 快照会覆盖最近决定。不可当作不可变历史。|
|tool_operations 673、tool_jobs 706、artifacts 738|Run 与 ToolCall 唯一、来源操作、sha256、可用性|控制端有投影，执行结果以岛内台账为准。文件大小与引用行数分别统计。|
|model_calls 768、events 812、spans 870|逻辑调用、尝试、用量、序号与时段|模型输入量按尝试累计。事件的 session_id + session_seq 同时声明唯一约束和普通索引，初始迁移 f11850acfff1:63–66 可查。待核对实库定义和使用后才考虑去重。|
|findings 496、verifications 607、report_versions 898|按会话保存修订、验证记录、版本唯一约束|Finding 没有直接的 mission_id。报告 capture 按 session 取历史，当前任务不能独占所有成果。|
|execution_resources 928 至 execution_delivery_batches 1091|资源、等待集合、委派、收据与游标|资源存活、Operation 终态、事件已送达是不同命题。|
|session_graphs 1195、session_graph_receipts 1212|会话图与回执|信息图和状态图作为领域视图，不替代可验证原件。|
|agent_delegations 1225、mission_events 1262、work_items 1294、delegation_collaboration 1364、delegation_evidence_reads 1380|父调用唯一、事件待送达、任务幂等、协作序号和读取证明|待送达索引覆盖 mission_id/delivered_at/available_at。按时间翻页的排序与现有状态索引不同，需查计划。|
|ultra_worker.*|tasks、requests、model_calls、messages、histories、visible_events|见 migrations/versions 中 a31c90f04d12、b72e409c1a36、d94a620e3c58、e05b731f4d69、f2d91a4c8b77。历史前缀可恢复性与 UI 可读性分开核验。|

## 3　代码与历史材料的裁决

- [实现状态](../../docs/implementation-status.md) 第 12–45、675–782 行和 decisions 0030–0033 给出近两轮边界。旧条目保留时间含义。0033 恢复成果服务，未重新启用旧 FinishGate。当前 state.py:29–57 版本为 8，1–7 有迁移入口。恢复前仍要验证可迁移条件。
- [Worker 修复](../worker-runtime-final-20261126/final-report.md) 记录共享配置和分页验收。[P1 复审](../architecture-p1-review/REVIEW.md) 中四项有[后续修复](../architecture-p1-fixes/FINAL.md)及[回归记录](../architecture-p1-fixes/TESTS.md)，不能当作四个新故障。源码核对到了休眠归属和取消未结项判断。
- [架构交付](../architecture-upgrade/FINAL.md)与[测试](../architecture-upgrade/TESTS.md)、[成果交付](../src-finding-pipeline/FINAL.md)与[测试](../src-finding-pipeline/TESTS.md)、[前端交付](../frontend-product-upgrade/FINAL.md)与[测试](../frontend-product-upgrade/TESTS.md)分别支持其当时的结论。Web 历史 85 与 88 项是不同快照。当前三次跨页实验覆盖了新的交错条件。
- 依赖已比对本机安装，详见 [03](03-LANGUAGE-FRAMEWORK-REVIEW.md)。本轮没有运行服务、做数据库迁移、恢复任务或验证已部署进程。
