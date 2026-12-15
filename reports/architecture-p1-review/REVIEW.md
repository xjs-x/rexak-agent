# rexak-agent 架构升级后 P1 正确性专项审查

2026 年 11 月 29 日，北京时间。评估对象为当前 Windows 工作树。

**发现 4 项 P1，未发现 P0。建议冻结 Work Item 基础机制、Worker 收件箱和工具装配。通用架构整体暂缓冻结。** 四项分别涉及 Main 休眠决定、取消结算、内联反证的可检索性、MCP 连接的回收。它们都能在本机隔离环境复现。修复范围集中在既有调度、读查询和资源释放路径，可以保留自主 Main、独立 Worker 和可选 Work Item。

| 优先级 | 已观测的结果 | 影响 |
| --- | --- | --- |
| P1-01 | 事件在 sleep 提交后到达，旧 Run 的模型调用从 1 次变为 2 次 | Main 已决定让出，旧 Run 仍消费了给下一阶段的信息 |
| P1-02 | 同一条 MCP Operation 仍为 `unknown`，Run 却返回“已确认取消”，Mission 已为 `cancelled` | 用户拿到错误的终态确认 |
| P1-03 | 同一条内联反证按 Mission 命中 1 条，按正确 Work Item 或 Attempt 命中 0 条，均无下一页 | 接手者按工作身份复核时会漏掉已持久化的反证 |
| P1-04 | 新 Run 建立独立 MCP 会话后，旧 Run 的 stdio 连接跨过回收周期仍可应答。Mission 终结后，已关闭的连接对象继续留在池里 | 同一长期任务可积累存活的外部会话，常驻服务还会跨任务保留对象 |

## 审查基线与证据口径

| 仓库 | 本地分支与 HEAD | 写报告前的工作树 |
| --- | --- | --- |
| rexak-agent | `master` · `94bd7317210ebeb62276554e7d2cafb268adaee2` | 暂存 0，未暂存修改 124、删除 10，未跟踪 41,329 条 |
| BaiZe | `main` · `db6dc2c83e1815012087dfa63168c6718d076e2f` | 干净 |

两仓库相对本地已记录的 upstream 均为 0 ahead、0 behind。Rexak 最新交付清单逐文件核对 SHA-256，94/94 与当前字节一致。清单覆盖本轮交付文件，工作树状态指纹覆盖 Git 列出的路径及其状态。收尾时，剔除本报告目录的两份文件，工作树状态指纹与开工时一致，94 份交付文件哈希再次匹配。BaiZe 仍为干净工作树。[变更清单](<C:/xjs/rexak-agent/reports/architecture-upgrade/FILES.md>) · [文件哈希](<C:/xjs/rexak-agent/reports/architecture-upgrade/current-manifest.json>)

已核对仓库约定、实施状态、Mission 生命周期、Work Item 结算、最新协作与显式休眠决策，以及上轮锁序和取消验收。交付报告用于定位承诺与既有证据，以下缺陷以工作树源码和本轮实验认定。[仓库约定](<C:/xjs/rexak-agent/AGENTS.md>) · [实施状态](<C:/xjs/rexak-agent/docs/implementation-status.md>) · [Mission 决策](<C:/xjs/rexak-agent/docs/decisions/0030-mission-lifecycle-stage1.md>) · [Work Item 决策](<C:/xjs/rexak-agent/docs/decisions/0031-work-items-and-completion-settlement.md>) · [本轮架构决策](<C:/xjs/rexak-agent/docs/decisions/0032-collaboration-capabilities-and-explicit-sleep.md>) · [一致性验收](<C:/xjs/rexak-agent/reports/consistency-20261128/acceptance.md>)

**本轮复测。** Python 既有测试分三组通过 23、8、3 项，共 34 项。直接运行 Worker TypeScript 源测试通过 7 项，其中持久收件箱用例连接随机 PostgreSQL 库，全部执行。另做下述定序实验。Python 使用仓库虚拟环境、禁用字节码和 pytest 缓存，隔离库及工件根目录沿用现有 fixture。跨语言委派用例启动回环 Node Worker，使用现有构建产物和模拟模型。休眠实验使用官方图、脚本模型及实际模型回调计数。测试选择器和实测字段保存在同目录记录中。[隔离夹具](<C:/xjs/rexak-agent/tests/conftest.py:45>) · [本轮验证记录](<C:/xjs/rexak-agent/reports/architecture-p1-review/verification.json>)

**历史交付。** 核对交付日志，Python 为 1452 passed、3 skipped、6 deselected，Worker 为 65 passed、13 skipped，Web 为 84 passed。历史真实模型休眠实验先记录到 1 个 Run、53 个休眠采样、24 次 Main 调用。修复后的样例有 3 个 Run、58 个休眠采样、13 次 Main 调用，两个 Worker 完成。它证明正常路径确实可以跨 Run 唤醒。本轮没有重跑全量套件、Web、真实模型或 Kali，也没有恢复历史 Mission。[交付报告](<C:/xjs/rexak-agent/reports/architecture-upgrade/FINAL.md>) · [测试索引](<C:/xjs/rexak-agent/reports/architecture-upgrade/TESTS.md>) · [计划](<C:/xjs/rexak-agent/reports/architecture-upgrade/PLAN.md>) · [决策记录](<C:/xjs/rexak-agent/reports/architecture-upgrade/DECISIONS.md>) · [实验汇总](<C:/xjs/rexak-agent/reports/architecture-upgrade/EXPERIMENTS.json>) · [历史休眠样例](<C:/xjs/rexak-agent/reports/architecture-upgrade/live-sleep-fixed/live-results.json>)

## P1-01　Worker 事件能撤掉尚未结算的 Main 休眠决定

**触发条件和调用链。** Main 的 `set_mission_state(sleep)` 已提交 `decision_run_id`、`decision_ref` 和 `main_state=sleeping`，发起决定的 Run 仍为 running。后台 `dispatch_due_missions` 此时看见就绪的 Worker 事件和活动 Run，把事件领给该 Run，并把 Mission 改回 running。`MissionSleepMiddleware.committed_sleep` 要求 `main_state` 仍为 sleeping，Runner 在图结束后的 `_resolve_after_segment` 也使用同一谓词。这个窗口存在于正常调度和工具回合之间。[写入决定](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:202>) · [调度器认领与改写](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:574>) · [中间件及跳转](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/mission_sleep.py:26>) · [Runner 解释官方 END](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1691>)

**隔离复现。** 起一个含活跃 Worker 的测试 Mission，在官方 `create_agent` 中执行真实休眠工具。用进程内屏障固定两个事务的先后次序，调用真实事件登记和调度函数。另用官方 Checkpoint 固定事件到达图 END 之后的次序。屏障只控制时机。

| 顺序 | 已观测结果 |
| --- | --- |
| 无竞争，工具回执后检查 | 旧 Run 只调用模型 1 次，最后消息为 ToolMessage，图到达 END。Runner 判 `completed/model_finished` |
| sleep 提交 → Worker 事件登记及调度 → 官方 before_model | 调度返回旧 Run，Mission 从 sleeping 变为 running。旧 Run 调用模型 2 次，最后是 AIMessage，同一事件已出现在旧 Checkpoint |
| 图已 END → 事件调度 → Runner 解释 END | 旧 Run 仍只有 1 次模型调用。同一图快照在调度前可结算，调度后 `_resolve_after_segment` 返回 `(None, None)`。本实验止于该返回值 |
| 相同 END，另有未决叶子 Operation | 未决时返回 `recovering`，叶子有明确成功结果后返回 `completed/model_finished` |

**影响。** Worker 正常报告即可让旧 Main 继续工作，违背已提交的显式让出。第一种交错中事件实际送达了旧 Run。第二种交错中，即使图已经停止，Runner 仍可能失去识别此次正常让出的依据。既有无竞争休眠测试和历史真实样例都没有固定这两个窗口。[既有休眠测试](<C:/xjs/rexak-agent/tests/integration/test_mission_sleep_boundary.py:25>) · [事件注入](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/collaboration.py:34>)

**最小修复与回归。** 在现有 Mission 调度事务中，识别当前执行者已经提交、尚待这个 Run 结算的 sleep。普通 Worker 事件继续留在现有 MissionEvent，旧 Run 完成官方 END 后由新 Run 认领。保留用户补充指令、取消、未完成工具和执行核对的既有优先级。回归固定上表两个窗口，再投递两条并发事件，断言旧 Run 模型调用恒为 1、新 Run 恰好一个、事件各入新 Checkpoint 一次。对照覆盖新用户指令、旧 Run 决定、未决 Job/Operation 及休眠期间取消。[正常创建后继 Run](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:610>) · [控制指令先于休眠检查](<C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:202>) · [未决执行的原结算路径](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1733>)

## P1-02　Main 的 MCP 调用结果未明，取消流程仍发布已确认终态

**触发条件和调用链。** Main 发出一个无 Executor Job 的 MCP 调用。服务完成动作后断开，`execute_mcp` 持久化 `unknown`。用户请求取消。控制入口先返回已受理，随后 `AgentRunner._drive` 以 `_cancel_active_jobs` 的结果决定是否发布“已确认取消”。该方法核对 Executor Job/Resource 和 Worker。Main 自己发起的无 Job MCP Operation 不属于这两类。在本例中两个分支均返回成功。[MCP 记未决](<C:/xjs/rexak-agent/src/agent_workbench/domain/mcp_client.py:104>) · [控制请求](<C:/xjs/rexak-agent/src/agent_workbench/api/routes.py:939>) · [取消判定](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:788>) · [候选执行对象](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1956>) · [空资源返回](<C:/xjs/rexak-agent/src/agent_workbench/runtime/execution_control.py:31>)

**隔离复现。** 在测试 Ultra Mission 中连接本机官方 SDK stdio 服务。现有 `record_then_exit` 只向临时文件写一行便退出。按同一 ToolCall 重读得到原 Operation，文件仍为 **1 行**。随后以隔离身份调用真实 `control_mission(cancel)` 处理函数并推进真实 `_drive` 取消分支。控制响应为 `cancelling`，接着 Run 返回 `cancelled / 已确认取消`，数据库 Mission 为 `cancelled`，同一 Operation 仍为 `unknown`，无 Job、无 Worker 委派归属。此次取消交错在处理函数层验证。另有独立的回环 HTTP SDK 测试覆盖对外 MCP 门面。[无害断线服务](<C:/xjs/rexak-agent/tests/support/mcp_fixture.py:42>) · [外部控制复用同一入口](<C:/xjs/rexak-agent/src/agent_workbench/api/mcp_server.py:161>) · [对外协议测试](<C:/xjs/rexak-agent/tests/integration/test_mcp_server.py:22>)

**影响。** 远端已发生一次写入，系统尚无法确认结果，用户却收到全部取消已经确认的信号。同一个账本在正常 END 路径会阻止结算，在取消路径被遗漏。Worker 的 MCP 收尾已有对应检查。[正常 END 核对叶子](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1735>) · [Worker MCP 未决核对](<C:/xjs/rexak-agent/src/agent_workbench/domain/agent_delegations.py:387>)

**最小修复与回归。** 在既有取消结算中查询本 Mission 相关 Run 的 Main MCP 叶子 Operation，沿用执行台账对未决状态的定义，再据此决定能否确认终止。保留“已受理”的即时响应和同一操作的幂等回读。断线、重连或收到取消请求都不能充当远端结算证明。回归覆盖断线后的真实单次写入、已确定结果时正常取消、Worker 路径，以及休眠 Mission 通过同一取消函数结算。[无活动 Main 的共享调用点](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:531>) · [已有无 Job 未决查询口径](<C:/xjs/rexak-agent/src/agent_workbench/api/routes.py:967>)

## P1-03　内联观察按真实 Work Item 或 Attempt 查不到

**触发条件和调用链。** 宿主 Worker 以 `start_inline=True` 创建 Work Item，在有效 Attempt 内调用 `publish_observation`。`CollaborationService.report` 用 `find_active` 核验归属，负载包含正确的 Work Item 和执行 Attempt，协作行本身挂在宿主委派下。`query_traces` 先按委派表的 ID、Work Item 列筛选，再连接协作行。负载中的实际归属到结果投影阶段才被读取。Main、Worker 的过程工具共用此查询。[归属校验与写入](<C:/xjs/rexak-agent/src/agent_workbench/domain/collaboration.py:131>) · [查询筛选](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_traces.py:96>) · [协作分支连接](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_traces.py:172>) · [实际归属投影](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_traces.py:198>)

**隔离复现。** 通过正常 Work Item 服务创建内联项，签名发布一条唯一文本的 `refutation`，设置 `notify_main=false`，得到 `persisted / unverified_candidate`。仅 A2A 活跃身份查询使用与现有用例相同的替身。签名、授权、写入、SQL 和分页均走实际实现。四次读取如下。

| 查询 | 同一条反证命中数 | 是否还有下一页 |
| --- | ---: | --- |
| 在 Mission 内搜索唯一文本 | 1 | 否 |
| 同样文本加正确的 work_item_id | 0 | 否 |
| 正确 Attempt ID 加该记录的精确 step_ref | 0 | 否 |
| 宿主委派 ID 加同一 step_ref | 1 | 否 |

两次命中的记录都含正确 Work Item 和 Attempt。普通观察可以出现在 Main 的最近五条变化摘要中，`notify_main=false` 不产生重要事件。接手者按已知工作身份追查时收到明确的空页，翻页无法补回。问题在读侧归属筛选，原始记录及信任级别完整。[公开工具的参数语义](<C:/xjs/rexak-agent/src/agent_workbench/tools/worker_traces.py:32>) · [近期观察投影](<C:/xjs/rexak-agent/src/agent_workbench/domain/mission_changes.py:20>)

**最小修复与回归。** 协作查询分支先用宿主确定已授权的 Session/Mission，再按发布时核验的 Work Item/执行 Attempt 筛选。保留按宿主查回和历史行的读取语义，页排序继续使用同一 `step_ref`。只改投影查询即可。用同一宿主的两个内联工作、一个历史宿主记录和另一个 Mission 作配对。断言各自工作都能查回自己的记录，精确引用可下钻，跨工作不串项、跨 Mission 不命中、一次分页中同一记录只出现一次。

## P1-04　MCP 连接池保留已结束 Run 的会话与对象

**触发条件和调用链。** 常驻 Runner 中，Main 连接按 Run 身份分别建池。Mission 内的 Main Run 结束后，`ManagedClient.live` 只取所属 Mission 的 active 状态，因此旧连接仍被视为存活。新 Run 用自己的键再开一个连接。Mission 最终结束后后台任务可以退出 SDK 上下文，但池不会移除已结束实例的键。持有者继续强引用 actor 及 ready future 中的 SDK 会话。生产常驻 Runner 和 API 在服务退出时才统一清池。[持有者和存活判定](<C:/xjs/rexak-agent/src/agent_workbench/integrations/mcp_runtime.py:24>) · [周期检查](<C:/xjs/rexak-agent/src/agent_workbench/integrations/mcp_runtime.py:55>) · [池键与清理](<C:/xjs/rexak-agent/src/agent_workbench/integrations/mcp_runtime.py:83>) · [常驻 Runner 退出](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:727>) · [API 退出](<C:/xjs/rexak-agent/src/agent_workbench/api/app.py:66>)

**隔离复现一。** Main 打开本机 stdio 服务，提交 sleep，真实 Runner 收尾使旧 Run 为 completed。Worker 事件经调度产生新的 running Run。新 Run 连同一服务，两个连接代次不同。新连接打开 **32 秒**后，跨过实现的 30 秒检查，两项任务仍活着。对旧持有者的 SDK 会话发出无副作用的 `list_tools`，旧服务返回了工具列表。这证明旧传输仍然存活。复验直接探测连接存活性，没有让已结束的 Main 转发业务调用。

**隔离复现二。** 在同一进程为 4 个独立 Mission 分别建立 stdio 连接，通过现有 `decide(complete)` 和 `settle_completion` 完成各 Mission。等到 4 个持有任务全部退出，执行 GC，池内仍为 **4 个键、4 个可解引用的 actor**。执行服务级 `close_clients` 再 GC，两项计数均为 **0**。此阶段已经没有运行的持有任务。两次实验分别验证活连接占用和关闭后对象保留，实际内存增长量未测。HTTP 与 stdio 共用池和存活判断，本轮回收实测使用 stdio。

**影响、最小修复与回归。** 每次跨 Run 唤醒且再次使用 MCP，都可能在仍开放的 Mission 内增加一个旧执行者用不到的外部会话。修正现有 `live` 对所有者的判断，使 Main 终态 Run 释放其专属会话，独立 Worker 继续按自身委派与 Mission 生存。持有任务退出时仅移除仍指向该实例的键，保留替代它的新代次。使用同一文档服务跨两次睡眠，断言旧连接在回收周期后关闭、新 Run 与活跃 Worker 可用，再执行多批完成任务断言池大小回落。沿用当前复用与回收机制即可。

## 其余已核对的执行路径

| 范围 | 本轮判断与对应证据 |
| --- | --- |
| A · 身份、分页、原件 | Trace 限制在同 Session、同 Mission，缺少 Mission 时限同 Run。读取者须有当前身份和快照授权，同范围允许读取已结束 Worker 的历史，旧委派不会自动获得新工具。Operation 以实际执行委派和 Session 连接，Artifact 以 source_operation_id 连接。游标绑定作用域、查询和时间/步骤排序，预算跳过项可见。可见事件是有界预览。工件摘要中的命中也不能充当读原件收据。只有实际非空 read 才生成带读者、原件哈希、视图哈希及区间的引用。定向测试覆盖分页、历史缺表、失效来源、跨 Worker 原件与收据。P1-03 限于内联协作行的读取。 [作用域与游标](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_traces.py:49>) · [读取授权](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_evidence.py:151>) · [收据与来源核验](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_evidence.py:209>) · [复测用例](<C:/xjs/rexak-agent/tests/integration/test_worker_traces.py:58>) |
| B · 消息与观察 | 定向消息校验发送者、接收者、执行上下文和范围。持久收件箱按稳定 ID、序号、摘要去重，重试沿用回执。Pi 的 `message_end` 匹配实际注入的消息对象并完成准入后才记 consumed，覆盖工具运行中排队、重复、冲突、取消、上下文丢失。此回执证明进入 Pi 上下文，模型是否采纳需另有证据。消息寻址到宿主上下文，独立新 Worker 不继承旧队列。同一宿主的内联切换也不赋予消息新的工作授权。观察和反证始终作为候选，通知 Main 的重要事件按 Checkpoint 身份去重。P1-01 会改变其实际送达的 Run。 [发送与寻址](<C:/xjs/rexak-agent/src/agent_workbench/domain/collaboration.py:227>) · [原生入队](<C:/xjs/rexak-agent/worker/src/executor.ts:210>) · [消费回执](<C:/xjs/rexak-agent/worker/src/collaboration.ts:99>) · [持久收件箱实测](<C:/xjs/rexak-agent/worker/test/collaboration.test.ts:39>) |
| C · 新旧 Run、等待、取消 | 无竞争时 sleep 能停止真实图回合，保留独立 Worker。多个并发事件在旧 Run 已结束时只创建一个新 Run。暂停再恢复、睡眠取消、重启后的事件游标及 Operation 重放均有本轮定向测试。代码校验当前 Run、decision_ref 和完整工具回合，新用户指令由前置 CommandGuard 处理。Runner 对有 Job 的等待和无 Job 的未知叶子分别采用 waiting_tool、recovering。本轮对 unknown 的 END 结果另做了实测。P1-01、P1-02 是此处两个不同的失效入口。 [完整工具批次](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/segment.py:20>) · [事件回执](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:477>) · [并发与重启测试](<C:/xjs/rexak-agent/tests/integration/test_mission_lifecycle.py:212>) |
| D · 动态工具 | Main 从 Checkpoint 的 loaded_tools 与当前 Skill 工具集合构造声明，实际调度也核对可见性，并继续使用原处理器授权。显式手工加载是累积语义。卸载 Skill 只撤去它对工具可见性的贡献，另行显式加载的工具仍可见。Pi 每次请求前用任务当前集合同时更新声明与处理器，压缩处理声明增删，历史移交按新任务权限重建。官方 Main 恢复、未加载处理器拒绝、Pi 下一轮时序、Skill 卸载与压缩用例均通过。MCP 在调用前检查外部定义摘要，变更需重新发现。本轮未发现权限或恢复类 P1。 [Main 中间件](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/tool_catalog.py:23>) · [Checkpoint 字段](<C:/xjs/rexak-agent/src/agent_workbench/agent/state.py:200>) · [Pi 更新点](<C:/xjs/rexak-agent/worker/src/pi-runtime.ts:223>) · [Main 恢复测试](<C:/xjs/rexak-agent/tests/unit/test_tool_catalog.py:48>) · [Pi 源测试](<C:/xjs/rexak-agent/worker/test/tool-catalog.test.ts>) |
| E · MCP Client / Server | 正常准入先落 Operation，内联绑定到实际 Attempt 和 Work Item，相同调用复用，切换后相同调用 ID 加不同工作参数被拒。正常回复完整 typed result 按 Operation 入 Artifact，模型看到有界脱敏视图。失去回执标 unknown，未自动重复副作用。受控 stdio 和回环 HTTP 均经实际 SDK。对外 MCP 显式启用、使用现有 owner 凭据选择可访问 Session，原件也经过可见性过滤。控制走原领域入口。本地部署下该凭据代表 owner，本轮未查到它越过另一个 owner 的数据边界。取消结算和会话释放见 P1-02、P1-04。 [准入与原件](<C:/xjs/rexak-agent/src/agent_workbench/domain/mcp_client.py:79>) · [内联身份与重放](<C:/xjs/rexak-agent/tests/integration/test_mcp_inline.py:34>) · [门面认证](<C:/xjs/rexak-agent/src/agent_workbench/api/mcp_server.py:35>) · [原件过滤](<C:/xjs/rexak-agent/src/agent_workbench/api/mcp_server.py:135>) |
| F · 既有机制 | 脚本 Main 通过官方图委派并收集本机 Worker 结果，Runner 的自执行工具路径另在 sleep 与 MCP 夹具核对。定向回归覆盖原子内联创建不可抢占、独立 Attempt、三组共享锁序、未决叶子阻止 Work Item 取消终态，以及压缩/重开后的视图与事件游标。现有 Work Item 基础结算、锁序、Checkpoint 归属可冻结。 [委派入口实测](<C:/xjs/rexak-agent/tests/integration/test_ultra_delegations.py:427>) · [原子创建](<C:/xjs/rexak-agent/tests/integration/test_inline_creation.py:47>) · [锁序](<C:/xjs/rexak-agent/tests/integration/test_inline_creation.py:251>) · [上下文重开](<C:/xjs/rexak-agent/tests/integration/test_context_continuity.py:175>) |

BaiZe 的有限参照也支持分别核对“来源”和“读取者”。它查询历史时给继承记录保留原任务 ID，对外 MCP 在列举和调用时分别检查 scope。本轮对 Rexak 的结论来自上表中的本地契约和实测，无需引入另一套调度或授权模型。[BaiZe 历史来源](<D:/baize/BaiZe/db/exploration_sources.go:320>) · [BaiZe 外部调用](<D:/baize/BaiZe/server/mcp_server.go:294>)

## 可简化的过度防御性设计

**Worker MCP 重复加锁可以减少。** 在签名正确、同一工作、无竞争的正常入口，对 `CollaborationService.locked` 只计数并继续执行原函数。列出已授权服务加锁 **1 次**，具名发现 **2 次**，首次本地 echo **4 次**，重放 **2 次**。echo 成功，重放返回同一 Operation。具名入口先独立调用 `guard_current`，进入领域函数后在访问网络前又调用一遍。新操作在发现之后先独立开启事务检查，紧接着准入写事务又执行相同 Worker 校验。可把服务列表分支的单次检查留在 API，具名请求保留领域入口的检查，新 Worker Operation 保留与 prepare 同事务的最终校验。Main 没有同事务 Worker 回调，保留其派发前检查。验收观察查锁次数、撤权测试与重放结果即可。这项简化独立于四项 P1，没有测量耗时收益。[API 调用顺序](<C:/xjs/rexak-agent/src/agent_workbench/api/mcp.py:99>) · [领域入口](<C:/xjs/rexak-agent/src/agent_workbench/domain/mcp_client.py:37>) · [写事务核验](<C:/xjs/rexak-agent/src/agent_workbench/domain/mcp_client.py:79>)

工具声明阶段与执行阶段各自检查可见性有实际价值，已有测试证明隐藏处理器可能被点名调用。两处分开检查应保留，计算手工加载工具与当前 Skill 工具并集的逻辑可以共用。没有证据支持删除原件哈希、执行身份、未决状态核对或 Work Item 锁序。[两处集合计算](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/tool_catalog.py:23>) · [隐藏工具调用测试](<C:/xjs/rexak-agent/tests/unit/test_tool_catalog.py:75>)

## 六项最终判断

1. **有实际成立的 P1 及以上问题吗？** 有，4 项 P1，本轮未发现 P0。每项均有可达入口和可观察的失败结果。
2. **Main 休眠恢复保持正确生命周期吗？** 正常时能真正停止并由新 Run 接手。Worker 事件命中让出窗口时，旧 Run 可以追加一次模型调用，或已到 END 仍不能结算。生命周期尚未闭合。
3. **Worker 消息与证据来源可靠吗？** 定向消息身份、入箱、消费回执及原件阅读收据可保留。内联协作记录的来源已正确写入，按其真实工作身份查询会漏项。重要事件的交付 Run 还受 P1-01 影响。
4. **动态工具有权限或恢复不一致吗？** 已审查的 Main 与 Pi 路径未发现 P1。现有动态装配可以冻结。
5. **MCP 未决状态和执行归属正确吗？** 操作层的归属、原件和幂等回读成立。Main 的取消结算漏看未决操作，连接池也没有按终态执行者完整回收。
6. **可以冻结通用架构并进入领域能力建设吗？** 保持自主 Main、独立 Worker、可选 Work Item 的架构选择，冻结已验收的基础机制。整体冻结以四个定向回归通过为条件。建议先修休眠和取消两处控制语义，再修查询和回收。可简化项无需列为冻结条件。
