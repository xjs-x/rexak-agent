# 研究日志与源码索引

2026 年 11 月 29 日 · 北京时间 · [返回架构评估](architecture-review.md)

<a id="baseline"></a>
## 基线与研究范围

首次操作先记录两个本地仓库的 HEAD、分支、相对本地上游的领先/落后数和完整工作树状态。使用 Git 的只读选项。完整状态以 `git --no-optional-locks -c core.longpaths=true -c core.quotepath=false status --porcelain=v1 --untracked-files=all -z` 为准。初次普通枚举有 Windows 长路径提示，按上述选项重取后无告警。指纹为将非空字节记录按原顺序用一个 NUL 连接后求 SHA-256，反映路径和状态码。下方文件内容指纹独立于这个口径。

| 仓库 | 最初 HEAD 与分支 | 工作树基线 | 初始状态记录 SHA-256 |
| --- | --- | --- | --- |
| rexak-agent | `94bd7317210ebeb62276554e7d2cafb268adaee2`，master，origin/master +0/−0 | 暂存 0，未暂存修改 103、删除 10，未跟踪 40,460 | `91f9c57c8a993c0f8d22d8c0f3badf8658915b9c94f8041d3e3cb92a09a149e3` |
| BaiZe | `db6dc2c83e1815012087dfa63168c6718d076e2f`，main，origin/main +0/−0 | 暂存、未暂存、未跟踪均为 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

**交付时复核。** 两个 HEAD、分支、相对本地上游的计数以及已跟踪文件状态与基线相同。rexak-agent 共 40,493 个未跟踪文件，较首次多出 33 个。其中本目录 2 个，另有 `reports/baize-sol-review/` 下 24 个、`reports/baize-deepseek-review/` 下 7 个。对其他两个并行目录仅核对路径与状态，没有使用其中的评估结论。剔除这三个目录后，剩余全部状态记录的 SHA-256 与首次基线逐字节相同。BaiZe 保持干净。

研究阅读本机已有源码、测试、近期决策和归档，不连接运行中的模型、执行端、任务数据库或资料目标。初始和结束均未拉取上游。仓库写入限于本目录的报告和本日志。另按用户要求登记了一次 Codex 本对话定时核对，任务 ID 为 `rexak-agent-baize`。读取的五小时额度恢复时刻是北京时间 2026 年 11 月 29 日 06:27:10，调度器登记的执行时刻是同日 06:37:10，次数为 1。届时先检查主报告的完成状态。下列索引按问题组织，以便从当前工作树直接定位。项目缩写 R 指 rexak-agent，B 指 BaiZe。每个文件附原字节 SHA-256 的前 12 位，定位同名已修改文件时可对照。

共定位 80 份 Rexak 文件、53 份 BaiZe 文件和 225 个问题索引条目。同一文件可在不同问题下重复出现。对每个唯一文件，以项目缩写、正斜杠相对路径、原始字节的完整 SHA-256 组成一行，字段以 TAB 分隔，全部行按字典序排列，行末含 LF。该清单 UTF-8 字节的 SHA-256 为 `b4db676e20b306c20203f5adf946e7d32486f33a738d6f86921f0f9b1d5a4bbf`。

### 复核口径

| 标签 | 本研究如何使用 |
| --- | --- |
| 源码 | 从正常服务、Runner 或模型装配入口，追到实际处理函数、SQL、模型输入或结果读取。源文件存在和默认接线分别核对。 |
| 本轮实测 | 只计下方列明的 22 个现有隔离用例。均以实际运行结果计数，参数化用例按各输入计。 |
| 既有验收 / 文档 | 项目既有带用量或归属的实测记录与该项目约定分别注明。既有实测数不并入本轮计数。 |
| 判断 / 待验 | 表达建议、任务适配或可证伪的预期收益。原文中的通过率、单步评分和真实长期任务完成率各自保留分母。 |

<a id="decisions"></a>
## 仓库约定、已锁定决策和最新实施状态

项目规则、决策说明和实施状态属于文档证据。实际接线、验收记录在后面的索引中单列。

- R `AGENTS.md` · `de1c4e024a8d`　[本仓库的权威文档和事实、状态、编码约束（L6）](<C:/xjs/rexak-agent/AGENTS.md:6>)
- R `docs/architecture.md` · `39ca7ef87cbd`　[维护各类权威数据的边界（L17）](<C:/xjs/rexak-agent/docs/architecture.md:17>)
- R `docs/implementation-status.md` · `eb0b4739ed06`　[11 月 28 日上下文与压缩（L714）](<C:/xjs/rexak-agent/docs/implementation-status.md:714>) · [协作查询、成果及任务台（L724）](<C:/xjs/rexak-agent/docs/implementation-status.md:724>) · [原子内联创建（L732）](<C:/xjs/rexak-agent/docs/implementation-status.md:732>) · [11 月 29 日一致性修复与阶段冻结（L742）](<C:/xjs/rexak-agent/docs/implementation-status.md:742>)
- R `docs/decisions/0011-external-skills-boundary.md` · `b8c2b320b2f0`　[外部技能边界（L9）](<C:/xjs/rexak-agent/docs/decisions/0011-external-skills-boundary.md:9>)
- R `docs/decisions/0015-natural-agent-completion.md` · `0306796ac498`　[自然结束（L5）](<C:/xjs/rexak-agent/docs/decisions/0015-natural-agent-completion.md:5>)
- R `docs/decisions/0016-session-dual-graph.md` · `06822e94a4a0`　[会话双图（L7）](<C:/xjs/rexak-agent/docs/decisions/0016-session-dual-graph.md:7>)
- R `docs/decisions/0021-ultra-session-evidence.md` · `6abe3c734b5f`　[Session 范围证据（L7）](<C:/xjs/rexak-agent/docs/decisions/0021-ultra-session-evidence.md:7>)
- R `docs/decisions/0023-ultra-live-collaboration.md` · `2077962f1d57`　[运行中协作（L5）](<C:/xjs/rexak-agent/docs/decisions/0023-ultra-live-collaboration.md:5>)
- R `docs/decisions/0024-ultra-worker-history-ctf-closure.md` · `455468477116`　[Worker 历史和归档（L5）](<C:/xjs/rexak-agent/docs/decisions/0024-ultra-worker-history-ctf-closure.md:5>)
- R `docs/decisions/0025-execution-analysis-diagnostics.md` · `801fa597c375`　[执行分析和诊断（L5）](<C:/xjs/rexak-agent/docs/decisions/0025-execution-analysis-diagnostics.md:5>)
- R `docs/decisions/0026-ultra-shared-model-settings.md` · `68eba64e98b3`　[主助手模型设置（L5）](<C:/xjs/rexak-agent/docs/decisions/0026-ultra-shared-model-settings.md:5>)
- R `docs/decisions/0027-shared-graph-awareness.md` · `767daa95cf5e`　[共享图的读侧可见性（L5）](<C:/xjs/rexak-agent/docs/decisions/0027-shared-graph-awareness.md:5>)
- R `docs/decisions/0029-local-generic-ultra.md` · `6796dba6b10f`　[当前通用运行路径和退役项（L5）](<C:/xjs/rexak-agent/docs/decisions/0029-local-generic-ultra.md:5>)
- R `docs/decisions/0030-mission-lifecycle-stage1.md` · `971f996d19e3`　[Mission 控制权和 Main 生命周期（L14）](<C:/xjs/rexak-agent/docs/decisions/0030-mission-lifecycle-stage1.md:14>)
- R `docs/decisions/0031-work-items-and-completion-settlement.md` · `20a7a1832b49`　[Work Item 和显式完成结算（L18）](<C:/xjs/rexak-agent/docs/decisions/0031-work-items-and-completion-settlement.md:18>)

<a id="ownership"></a>
## 运行入口、全局裁决与生命周期

从真实服务接线追到模型与领取查询。区分进程内唤醒、持久任务以及 Main/Planner 的判断。

- R `src/agent_workbench/agent/factory.py` · `2357f6e17939`　[官方 create_agent 主循环入口（L305）](<C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:305>)
- R `src/agent_workbench/runtime/runner.py` · `6873eb9f328c`　[Runner 正常轮询与派发（L605）](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:605>)
- R `src/agent_workbench/domain/missions.py` · `2606c71696d3`　[Mission 事件的稳定身份（L118）](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:118>) · [全局决定、completing 与 Worker 取消（L184）](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:184>) · [限定作决定的 Run 结算（L228）](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:228>) · [无工作回顾条件（L301）](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:301>) · [锁、事件归并和创建后继 Run（L511）](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:511>)
- R `src/agent_workbench/persistence/tables.py` · `876c4961f3a2`　[Mission 权威记录（L222）](<C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:222>)
- B `server/server.go` · `e1a67b21338c`　[服务把 Engine 接任务级 Planner 和 Worker（L237）](<D:/baize/BaiZe/server/server.go:237>) · [启动时重开遗留的 running 意图（L394）](<D:/baize/BaiZe/server/server.go:394>)
- B `server/goals.go` · `ce10beb1120d`　[目标分解与保留原始目标（L433）](<D:/baize/BaiZe/server/goals.go:433>)
- B `server/engine.go` · `d8437b8208f4`　[每任务 Planner 与多槽 Worker 循环（L806）](<D:/baize/BaiZe/server/engine.go:806>) · [一次规划、触发、防抖及巡检（L888）](<D:/baize/BaiZe/server/engine.go:888>) · [目标完成的写回与取消（L976）](<D:/baize/BaiZe/server/engine.go:976>) · [每槽领取并进入同一执行入口（L1082）](<D:/baize/BaiZe/server/engine.go:1082>) · [无开放目标的人工意图路径收尾（L933）](<D:/baize/BaiZe/server/engine.go:933>)
- B `agent/planner.go` · `b4c146cdb38e`　[将新增事实、目标变更解释成本轮触发（L180）](<D:/baize/BaiZe/agent/planner.go:180>) · [实际规划输入与工具（L362）](<D:/baize/BaiZe/agent/planner.go:362>)
- B `agent/tools_insert.go` · `3ef8697aff29`　[默认 Worker 基础能力（L653）](<D:/baize/BaiZe/agent/tools_insert.go:653>) · [用户侧 MainAgent 的目标、提示与 Intent 权限（L675）](<D:/baize/BaiZe/agent/tools_insert.go:675>)
- B `agent/tools.go` · `9e7b72c202c9`　[prove_goal 引用节点及目标标记（L1190）](<D:/baize/BaiZe/agent/tools.go:1190>)
- B `db/exploration.go` · `59491a58f68d`　[编辑 goal 更新字段的范围（L280）](<D:/baize/BaiZe/db/exploration.go:280>)
- B `server/goals_api.go` · `71c826665d73`　[目标编辑通知及恢复任务入口（L122）](<D:/baize/BaiZe/server/goals_api.go:122>)
- B `server/orchestration.go` · `84da84630376`　[goal_met 的默认绑定处理（L670）](<D:/baize/BaiZe/server/orchestration.go:670>)

<a id="work"></a>
## 工作生成、独立接力、群聊和专项委派

原子内联创建绑定当前 Pi。另一个独立 Attempt 的上下文和执行身份另算。讨论房间、人工 steer 与默认 Intent Worker 也不是同一条调用链。

- R `src/agent_workbench/tools/delegation.py` · `90b6b5f37878`　[Main 直接委派（L30）](<C:/xjs/rexak-agent/src/agent_workbench/tools/delegation.py:30>)
- R `src/agent_workbench/tools/work_items.py` · `217c194febd0`　[Main 工具暴露的列表和单项查询（L179）](<C:/xjs/rexak-agent/src/agent_workbench/tools/work_items.py:179>)
- R `src/agent_workbench/domain/work_item_channel.py` · `3bf84f395bb2`　[Worker 建项和授权入口（L128）](<C:/xjs/rexak-agent/src/agent_workbench/domain/work_item_channel.py:128>) · [创建合并内联绑定（L174）](<C:/xjs/rexak-agent/src/agent_workbench/domain/work_item_channel.py:174>)
- R `src/agent_workbench/domain/work_items.py` · `f0ba5c553078`　[来源与身份（L144）](<C:/xjs/rexak-agent/src/agent_workbench/domain/work_items.py:144>) · [Claim 的归属边界（L273）](<C:/xjs/rexak-agent/src/agent_workbench/domain/work_items.py:273>) · [Attempt 和工作项结算（L359）](<C:/xjs/rexak-agent/src/agent_workbench/domain/work_items.py:359>) · [可领取项和活动 Attempt 条件（L503）](<C:/xjs/rexak-agent/src/agent_workbench/domain/work_items.py:503>)
- R `src/agent_workbench/domain/work_item_inline.py` · `55f0b0578c7e`　[现有宿主上的内联身份（L126）](<C:/xjs/rexak-agent/src/agent_workbench/domain/work_item_inline.py:126>)
- R `src/agent_workbench/runtime/work_items.py` · `e105902dea3e`　[选择可复用历史的条件（L126）](<C:/xjs/rexak-agent/src/agent_workbench/runtime/work_items.py:126>) · [结果未知时的对账（L278）](<C:/xjs/rexak-agent/src/agent_workbench/runtime/work_items.py:278>) · [独立工作派发（L351）](<C:/xjs/rexak-agent/src/agent_workbench/runtime/work_items.py:351>)
- R `src/agent_workbench/persistence/tables.py` · `876c4961f3a2`　[持久工作项（L1294）](<C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:1294>)
- R `src/agent_workbench/tools/operation.py` · `b4e4d50e1cea`　[稳定 Operation 身份（L40）](<C:/xjs/rexak-agent/src/agent_workbench/tools/operation.py:40>)
- R `executor/src/workbench_executor/ledger.py` · `b21f76d203d9`　[Executor 本地操作状态读取（L483）](<C:/xjs/rexak-agent/executor/src/workbench_executor/ledger.py:483>)
- B `agent/tools.go` · `9e7b72c202c9`　[Intent 对 fact/finding 的来源校验（L1047）](<D:/baize/BaiZe/agent/tools.go:1047>)
- B `db/exploration.go` · `59491a58f68d`　[Frontier 的筛选和排序（L1140）](<D:/baize/BaiZe/db/exploration.go:1140>) · [open 到 running 的条件领取（L1177）](<D:/baize/BaiZe/db/exploration.go:1177>)
- B `server/engine.go` · `d8437b8208f4`　[运行中定向纠偏在工具边界注入（L605）](<D:/baize/BaiZe/server/engine.go:605>)
- B `server/intent_intervention.go` · `b430917cdeb4`　[人工对暂停 Intent 发消息（L37）](<D:/baize/BaiZe/server/intent_intervention.go:37>)
- B `agent/group/discussion.go` · `8bf5ca099f8f`　[房间按成员水位组装本轮材料（L282）](<D:/baize/BaiZe/agent/group/discussion.go:282>) · [每轮至多安排一位房间成员发言（L417）](<D:/baize/BaiZe/agent/group/discussion.go:417>)
- B `db/groups.go` · `a90123ddeccf`　[持久房间事件（L248）](<D:/baize/BaiZe/db/groups.go:248>)
- B `server/groups_api.go` · `d51a765156e9`　[讨论房间服务入口（L414）](<D:/baize/BaiZe/server/groups_api.go:414>)
- B `agent/delegation/delegate_tool.go` · `c15b9cbf9b88`　[通用子代理工具入口（L154）](<D:/baize/BaiZe/agent/delegation/delegate_tool.go:154>) · [按子任务聚合结果（L289）](<D:/baize/BaiZe/agent/delegation/delegate_tool.go:289>)
- B `server/delegation_wire.go` · `c1f8e6841bfc`　[通用子会话与 Exploration 图的实际接线（L63）](<D:/baize/BaiZe/server/delegation_wire.go:63>)

<a id="delivery"></a>
## 消息、证据、普通过程与读权限

观察是否被记录、是否能检索、是否进入某次模型上下文、是否正确使用，应分别查证。跨任务继承也需与同任务可见性区分。

- R `src/agent_workbench/execution/a2a_worker.py` · `9c665b389d1c`　[A2A 发起任务、查状态与取消（L114）](<C:/xjs/rexak-agent/src/agent_workbench/execution/a2a_worker.py:114>)
- R `src/agent_workbench/tools/delegation.py` · `90b6b5f37878`　[Main 查询一个委派的当前状态（L76）](<C:/xjs/rexak-agent/src/agent_workbench/tools/delegation.py:76>) · [Main 定向补充信息（L121）](<C:/xjs/rexak-agent/src/agent_workbench/tools/delegation.py:121>)
- R `worker/src/collaboration.ts` · `2c68aebc760e`　[Worker 上报与控制端通道（L33）](<C:/xjs/rexak-agent/worker/src/collaboration.ts:33>)
- R `src/agent_workbench/domain/collaboration.py` · `3ef31c87d8d8`　[验证本 Worker 引用并写候选（L119）](<C:/xjs/rexak-agent/src/agent_workbench/domain/collaboration.py:119>) · [带父 ToolCall 身份的定向消息（L183）](<C:/xjs/rexak-agent/src/agent_workbench/domain/collaboration.py:183>)
- R `src/agent_workbench/agent/middleware/collaboration.py` · `fcccb860bee8`　[消息及 Mission 交付 ID 同步进入图状态（L33）](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/collaboration.py:33>)
- R `src/agent_workbench/domain/missions.py` · `2606c71696d3`　[领取待交付事件（L443）](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:443>) · [按已提交图状态确认送达（L469）](<C:/xjs/rexak-agent/src/agent_workbench/domain/missions.py:469>)
- R `src/agent_workbench/runtime/runner.py` · `6873eb9f328c`　[Runner 从 Checkpoint 对账回执（L1516）](<C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1516>)
- R `src/agent_workbench/domain/worker_progress.py` · `d57cd16a6585`　[候选发现分页及交付时间（L56）](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_progress.py:56>) · [目标满足度和可见轨迹分页（L83）](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_progress.py:83>)
- R `src/agent_workbench/domain/worker_evidence.py` · `0a23865b684c`　[同 Session 目录及排除的内部档案（L45）](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_evidence.py:45>) · [原件哈希、脱敏视图、偏移与分页（L75）](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_evidence.py:75>) · [列表、摘要查询与原件读取分支（L168）](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_evidence.py:168>)
- R `src/agent_workbench/tools/history.py` · `e81d01d8157a`　[Main 的历史搜索接口（L241）](<C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:241>) · [对模型暴露的 search_history（L483）](<C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:483>)
- R `src/agent_workbench/api/delegations.py` · `09926004da08`　[用户侧委派轨迹与正文读取（L202）](<C:/xjs/rexak-agent/src/agent_workbench/api/delegations.py:202>)
- B `agent/tools.go` · `9e7b72c202c9`　[单项工作分步查询与最多五条明细（L1894）](<D:/baize/BaiZe/agent/tools.go:1894>) · [其他工作普通步骤的摘要及正文搜索（L2003）](<D:/baize/BaiZe/agent/tools.go:2003>)
- B `db/exploration.go` · `59491a58f68d`　[排除思考和用量的活动查询（L1934）](<D:/baize/BaiZe/db/exploration.go:1934>)
- B `db/exploration_sources.go` · `29ef38218142`　[直接关联来源、终态过滤和合并排序（L320）](<D:/baize/BaiZe/db/exploration_sources.go:320>)
- B `agent/capture.go` · `5c04e3fdca71`　[模型工具调用与执行活动的 ID 关联（L91）](<D:/baize/BaiZe/agent/capture.go:91>)
- B `server/manager.go` · `eb58fce51bd6`　[合并触发的进程内通知（L2415）](<D:/baize/BaiZe/server/manager.go:2415>) · [提取并清空待处理触发（L2518）](<D:/baize/BaiZe/server/manager.go:2518>)

<a id="continuity"></a>
## 持久状态、上下文装配与恢复

追到实际调用的构造器，并分别定位新增消息、归档、请求临时视图、Pi 历史恢复，以及 BaiZe 的待办和 transcript。

- R `src/agent_workbench/persistence/tables.py` · `876c4961f3a2`　[Delegation 和独立的执行绑定（L1225）](<C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:1225>) · [MissionEvent 的领取、交付记录（L1262）](<C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:1262>)
- R `src/agent_workbench/agent/middleware/working_context.py` · `27f8cd474f2b`　[现行 middleware 调用 basic 组装器（L20）](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:20>)
- R `src/agent_workbench/agent/working_context.py` · `cb315af978dc`　[基础工作上下文（L628）](<C:/xjs/rexak-agent/src/agent_workbench/agent/working_context.py:628>)
- R `src/agent_workbench/agent/middleware/context_updates.py` · `5ae069b01e4d`　[临时状态写入边界（L15）](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_updates.py:15>)
- R `src/agent_workbench/agent/middleware/context_builder.py` · `e91aa74fba45`　[构造当次请求的临时上下文（L461）](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:461>)
- R `src/agent_workbench/agent/middleware/history_assistance.py` · `4440dbe4c23e`　[按配置装配历史参考（L87）](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/history_assistance.py:87>)
- R `src/agent_workbench/agent/middleware/compaction.py` · `776de8f18eb3`　[摘要与原消息归档（L221）](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:221>) · [保留可追溯的摘要与工件来源（L269）](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:269>)
- R `src/agent_workbench/agent/context_sources.py` · `93f7377b512b`　[选择可见消息并持久化归档（L38）](<C:/xjs/rexak-agent/src/agent_workbench/agent/context_sources.py:38>)
- R `worker/src/history.ts` · `6095d3f7b8f4`　[Pi 原生消息和恢复完整性（L67）](<C:/xjs/rexak-agent/worker/src/history.ts:67>)
- R `worker/src/pi-runtime.ts` · `aa1ae69ccfae`　[Pi 请求上下文变换（L71）](<C:/xjs/rexak-agent/worker/src/pi-runtime.ts:71>) · [Pi 运行时实际接线（L205）](<C:/xjs/rexak-agent/worker/src/pi-runtime.ts:205>)
- B `agent/planner.go` · `b4c146cdb38e`　[按 Exploration ID 复用内存 TodoStore（L115）](<D:/baize/BaiZe/agent/planner.go:115>) · [单次 Planner 模型 Session 上的共享待办和 transcript（L442）](<D:/baize/BaiZe/agent/planner.go:442>)
- B `agent/capture.go` · `5c04e3fdca71`　[Planner 建新模型 Session（L28）](<D:/baize/BaiZe/agent/capture.go:28>)
- B `server/task_llm.go` · `96967ffef564`　[任务级 Planner/Worker 实例缓存及清空（L569）](<D:/baize/BaiZe/server/task_llm.go:569>)
- B `server/engine.go` · `d8437b8208f4`　[事件与心跳分别唤醒（L1004）](<D:/baize/BaiZe/server/engine.go:1004>)
- B `agent/worker.go` · `5be654b49afa`　[Intent 工作目录（L421）](<D:/baize/BaiZe/agent/worker.go:421>) · [单 Worker 调用的模型选项与待办（L498）](<D:/baize/BaiZe/agent/worker.go:498>) · [被续接的 Worker transcript（L537）](<D:/baize/BaiZe/agent/worker.go:537>)
- B `agent/resume.go` · `0bf5f02b6573`　[Worker transcript 恢复失败的处理（L15）](<D:/baize/BaiZe/agent/resume.go:15>)

<a id="graphs"></a>
## 信息图、状态图、资产锚点和可验证记忆

Rexak 两种 Session 图和 BaiZe 资产投影、探索图回答不同问题。经验的证据、注入次数和独立观察次数也有不同含义。

- R `src/agent_workbench/persistence/tables.py` · `876c4961f3a2`　[Session 图单一记录（L1195）](<C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:1195>)
- R `src/agent_workbench/domain/session_graph.py` · `9fa9dabf787b`　[同图端点与跨图实体引用校验（L128）](<C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:128>)
- R `src/agent_workbench/domain/graph_read.py` · `3ff308e4916a`　[按类别、状态、结果统计有界概览（L35）](<C:/xjs/rexak-agent/src/agent_workbench/domain/graph_read.py:35>) · [分页、revision 与筛选（L93）](<C:/xjs/rexak-agent/src/agent_workbench/domain/graph_read.py:93>) · [邻域读取和跨图引用（L175）](<C:/xjs/rexak-agent/src/agent_workbench/domain/graph_read.py:175>) · [预算内完整图与渐进式概览（L85）](<C:/xjs/rexak-agent/src/agent_workbench/domain/graph_read.py:85>)
- R `src/agent_workbench/memory/store.py` · `a83ebc433f01`　[长期记忆和可追溯状态（L86）](<C:/xjs/rexak-agent/src/agent_workbench/memory/store.py:86>) · [候选经验升级需要可追溯证据引用（L214）](<C:/xjs/rexak-agent/src/agent_workbench/memory/store.py:214>)
- B `db/schema.sql` · `7fd1a718f801`　[探索节点与状态（L170）](<D:/baize/BaiZe/db/schema.sql:170>) · [探索边（L248）](<D:/baize/BaiZe/db/schema.sql:248>) · [实体与节点锚点（L276）](<D:/baize/BaiZe/db/schema.sql:276>)
- B `db/task_scope.go` · `5827c08b060d`　[任务与直接来源的覆盖图投影（L465）](<D:/baize/BaiZe/db/task_scope.go:465>) · [由对象推导层级边（L588）](<D:/baize/BaiZe/db/task_scope.go:588>)
- B `agent/tools.go` · `9e7b72c202c9`　[普通 fact 可带可选证据并以 confirmed 入图（L1375）](<D:/baize/BaiZe/agent/tools.go:1375>)
- B `evidence/store.go` · `8af6d84920a4`　[为 finding 单独记录证据快照（L190）](<D:/baize/BaiZe/evidence/store.go:190>) · [按长度、哈希校验证据原件（L45）](<D:/baize/BaiZe/evidence/store.go:45>)
- B `db/entities.go` · `649935f7f3a6`　[记忆的实体索引（L35）](<D:/baize/BaiZe/db/entities.go:35>)
- B `agent/coldgraph.go` · `b30e567944cf`　[从活跃工作计算热区（L105）](<D:/baize/BaiZe/agent/coldgraph.go:105>) · [冷区连续轮次和组件（L183）](<D:/baize/BaiZe/agent/coldgraph.go:183>) · [摘要签名含成员与锚点版本（L285）](<D:/baize/BaiZe/agent/coldgraph.go:285>)
- B `agent/compaction.go` · `a89eedd97e58`　[冷区后台摘要（L81）](<D:/baize/BaiZe/agent/compaction.go:81>)
- B `agent/tools_digest.go` · `a5cb6ceee008`　[按需展开冷区成员（L120）](<D:/baize/BaiZe/agent/tools_digest.go:120>)
- B `server/memory.go` · `18b483fdbb0e`　[注入、作用域和 Touch（L27）](<D:/baize/BaiZe/server/memory.go:27>)
- B `server/conversations.go` · `4fb734d7c417`　[对话后自动记忆与作用域（L743）](<D:/baize/BaiZe/server/conversations.go:743>)
- B `db/memories.go` · `dab1110a81a0`　[指纹及记忆写入（L273）](<D:/baize/BaiZe/db/memories.go:273>) · [记忆检索与统计（L317）](<D:/baize/BaiZe/db/memories.go:317>)
- R `src/agent_workbench/contracts/session_graph.py` · `65d392055584`　[观察、假设、反驳和替代的协议枚举（L38）](<C:/xjs/rexak-agent/src/agent_workbench/contracts/session_graph.py:38>)

<a id="capabilities"></a>
## Skill 目录、工具装配与请求边界

计量发生在真正调用前还是之后、延迟的是 Schema 还是连接，会改变对成本与成功率的解释。本轮研究目录元数据和调用链，没有导入参考仓库的技能内容。

- R `src/agent_workbench/skills/service.py` · `cdd5b48c42cc`　[显式发布新版本及固定可见身份（L115）](<C:/xjs/rexak-agent/src/agent_workbench/skills/service.py:115>) · [按 Run 固定目录快照（L300）](<C:/xjs/rexak-agent/src/agent_workbench/skills/service.py:300>) · [读取指定版本的 Skill 资源（L233）](<C:/xjs/rexak-agent/src/agent_workbench/skills/service.py:233>)
- R `src/agent_workbench/agent/middleware/skills.py` · `a779d6f6749c`　[Main 目录、活动 Skill 及请求预算（L72）](<C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/skills.py:72>)
- R `src/agent_workbench/tools/skills.py` · `422a4fb0f3df`　[搜索、加载与查看资源（L47）](<C:/xjs/rexak-agent/src/agent_workbench/tools/skills.py:47>)
- R `src/agent_workbench/api/worker_skills.py` · `4c66687399bf`　[Pi 读取同一控制端目录（L40）](<C:/xjs/rexak-agent/src/agent_workbench/api/worker_skills.py:40>)
- R `worker/src/skills.ts` · `90bce6201e8b`　[Worker 独立的活动清单与发送视图（L35）](<C:/xjs/rexak-agent/worker/src/skills.ts:35>)
- R `src/agent_workbench/tools/registry.py` · `46d58e08ba98`　[Main 工具装配及角色能力开关（L142）](<C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:142>) · [协作、历史、Skill 的实际注册（L199）](<C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:199>)
- B `agent/assembly.go` · `5403e6f65369`　[角色工具扩展和最终绑定（L42）](<D:/baize/BaiZe/agent/assembly.go:42>)
- B `agent/deferred.go` · `5dafe564ef72`　[延迟 Schema 的状态和呈现（L18）](<D:/baize/BaiZe/agent/deferred.go:18>)
- B `server/assembly.go` · `c75a4f170ff3`　[按角色、服务和 Skill 组合工具（L39）](<D:/baize/BaiZe/server/assembly.go:39>) · [装配时实际连接第三方服务（L138）](<D:/baize/BaiZe/server/assembly.go:138>) · [按角色可见的 Skill 加载时解锁工具名（L214）](<D:/baize/BaiZe/server/assembly.go:214>) · [绑定与工具定义的最终整理（L408）](<D:/baize/BaiZe/server/assembly.go:408>)
- B `server/skill_usage.go` · `61d7aefdbd63`　[先计尝试再调用真实 Skill（L42）](<D:/baize/BaiZe/server/skill_usage.go:42>)
- B `server/skill_zip.go` · `70c130787619`　[自定义 Skill 包读取（L61）](<D:/baize/BaiZe/server/skill_zip.go:61>)
- B `server/skill_upload_test.go` · `69a0542af4b3`　[自定义包路径及目录规则测试（L39）](<D:/baize/BaiZe/server/skill_upload_test.go:39>)

<a id="interfaces"></a>
## MCP Client、外部 Server 与内部 A2A

BaiZe 发现远端工具和对外提供工具是两条独立路径。Rexak 内部委派有恢复、取消和完成结算等语义。

- B `server/mcpdiscover.go` · `58287d981633`　[按传输类型创建 Client（L26）](<D:/baize/BaiZe/server/mcpdiscover.go:26>) · [发现工具并缓存元数据（L65）](<D:/baize/BaiZe/server/mcpdiscover.go:65>)
- B `mcphttp/client.go` · `d374cf9a3d09`　[带有服务名的工具命名空间（L35）](<D:/baize/BaiZe/mcphttp/client.go:35>) · [Streamable HTTP 客户端初始化（L99）](<D:/baize/BaiZe/mcphttp/client.go:99>) · [远端工具发现与本地包装（L292）](<D:/baize/BaiZe/mcphttp/client.go:292>) · [旧 SSE 连接（L124）](<D:/baize/BaiZe/mcphttp/client.go:124>)
- B `server/mcp_server.go` · `8bc26175f6f2`　[对外 MCP 入口与可用条件（L131）](<D:/baize/BaiZe/server/mcp_server.go:131>) · [声明 tools 与按 token scope 列表（L205）](<D:/baize/BaiZe/server/mcp_server.go:205>) · [调用阶段权限与来源约束（L294）](<D:/baize/BaiZe/server/mcp_server.go:294>)
- B `server/mcp_server_tools.go` · `be403a18ef0d`　[对外工具清单和权限类别（L45）](<D:/baize/BaiZe/server/mcp_server_tools.go:45>)
- R `src/agent_workbench/execution/a2a_worker.py` · `9c665b389d1c`　[A2A 读取任务并核对定向消息状态（L135）](<C:/xjs/rexak-agent/src/agent_workbench/execution/a2a_worker.py:135>)
- R `src/agent_workbench/tools/registry.py` · `46d58e08ba98`　[本地现行核心工具入口（L199）](<C:/xjs/rexak-agent/src/agent_workbench/tools/registry.py:199>)
- R `docs/decisions/0029-local-generic-ultra.md` · `6796dba6b10f`　[平台专用接口在现行路径中的状态（L5）](<C:/xjs/rexak-agent/docs/decisions/0029-local-generic-ultra.md:5>)

<a id="results"></a>
## 结果、报告、前端、模型路由与人工纠偏

对照请求入口和底层查询，而不是根据页面标题推断报告统计的作用域。

- R `src/agent_workbench/domain/reports.py` · `ae64df03b7f4`　[版本化报告捕获（L69）](<C:/xjs/rexak-agent/src/agent_workbench/domain/reports.py:69>) · [候选、已验证结果及证据引用（L172）](<C:/xjs/rexak-agent/src/agent_workbench/domain/reports.py:172>) · [验证记录核对（L541）](<C:/xjs/rexak-agent/src/agent_workbench/domain/reports.py:541>) · [工件归属与完整性约束（L558）](<C:/xjs/rexak-agent/src/agent_workbench/domain/reports.py:558>)
- R `web/src/pages/TaskResults.tsx` · `04a21e78efdd`　[成果视图与最近助手上报（L23）](<C:/xjs/rexak-agent/web/src/pages/TaskResults.tsx:23>)
- R `web/src/pages/TaskWorkspace.tsx` · `3d6ae09ac7f9`　[任务台的工作和助手状态（L108）](<C:/xjs/rexak-agent/web/src/pages/TaskWorkspace.tsx:108>)
- R `src/agent_workbench/api/delegations.py` · `09926004da08`　[按范围读取助手上报（L165）](<C:/xjs/rexak-agent/src/agent_workbench/api/delegations.py:165>)
- R `src/agent_workbench/api/worker_model.py` · `db293791764a`　[Worker 模型绑定及访问（L23）](<C:/xjs/rexak-agent/src/agent_workbench/api/worker_model.py:23>)
- R `src/agent_workbench/domain/worker_usage.py` · `89c11dcef486`　[Worker 用量与不明消耗（L18）](<C:/xjs/rexak-agent/src/agent_workbench/domain/worker_usage.py:18>)
- R `src/agent_workbench/api/routes.py` · `419274e09808`　[运行分析和用量诊断入口（L2263）](<C:/xjs/rexak-agent/src/agent_workbench/api/routes.py:2263>)
- B `server/pentest_report.go` · `8b8fa28b322b`　[同一份报告分别读取任务 finding 和全库资产数（L32）](<D:/baize/BaiZe/server/pentest_report.go:32>)
- B `db/assets.go` · `639b6f31cf53`　[资产分类计数所用查询的 WHERE 范围（L1097）](<D:/baize/BaiZe/db/assets.go:1097>)
- B `report/findings.go` · `fa14ec00ca45`　[逐条结果及可分享呈现（L50）](<D:/baize/BaiZe/report/findings.go:50>)
- B `server/task_files.go` · `c75ae6de01de`　[任务文件根目录与访问边界（L64）](<D:/baize/BaiZe/server/task_files.go:64>) · [目录打包、符号链接处理（L331）](<D:/baize/BaiZe/server/task_files.go:331>)
- B `server/task_llm.go` · `96967ffef564`　[固定槽、角色绑定和任务模型链（L112）](<D:/baize/BaiZe/server/task_llm.go:112>) · [计费尝试与供应故障的处理入口（L249）](<D:/baize/BaiZe/server/task_llm.go:249>)
- B `web/src/lib/activity-merge.ts` · `f819cbad22b1`　[迟到或重叠的活动页合并（L5）](<D:/baize/BaiZe/web/src/lib/activity-merge.ts:5>)
- B `web/src/app/(main)/chat/page.tsx` · `76a4029d7fc4`　[前端合并逻辑的实际调用（L623）](<D:/baize/BaiZe/web/src/app/(main)/chat/page.tsx:623>)
- B `server/goals_api.go` · `71c826665d73`　[用户目标编辑和唤醒反馈（L122）](<D:/baize/BaiZe/server/goals_api.go:122>)
- B `server/intent_intervention.go` · `b430917cdeb4`　[在明确工作上下文中人工补充指令（L37）](<D:/baize/BaiZe/server/intent_intervention.go:37>)

<a id="tests"></a>
## 本轮实际复测与仅阅读的测试

下列测试来源提供断言位置。具体哪些在本轮运行，以及哪些只查阅了源码，见本节运行记录。

- R `tests/unit/test_graph_read.py` · `727407773e19`　[本轮复测，概览、过滤、缺失引用与只读能力（L31）](<C:/xjs/rexak-agent/tests/unit/test_graph_read.py:31>)
- R `tests/unit/test_history_assistance_mvp.py` · `5fc728148bdc`　[本轮复测，资料来源、适用条件和超长记录处理（L89）](<C:/xjs/rexak-agent/tests/unit/test_history_assistance_mvp.py:89>)
- R `worker/test/history.test.ts` · `0f99e4cd74de`　[本轮复测，原生 Pi 历史恢复中的消息配对和校验（L10）](<C:/xjs/rexak-agent/worker/test/history.test.ts:10>)
- B `web/src/lib/activity-merge.test.mjs` · `426510cf2b6b`　[本轮复测，活动去重、迟到与用量合并（L1）](<D:/baize/BaiZe/web/src/lib/activity-merge.test.mjs:1>)
- R `tests/integration/test_mission_lifecycle.py` · `9f731374cc32`　[仅读断言，并发派发和两条事件（L212）](<C:/xjs/rexak-agent/tests/integration/test_mission_lifecycle.py:212>) · [仅读断言，恢复和交付身份（L236）](<C:/xjs/rexak-agent/tests/integration/test_mission_lifecycle.py:236>)
- R `tests/integration/test_inline_creation.py` · `c056c49982a2`　[仅读断言，写事务重验宿主授权（L171）](<C:/xjs/rexak-agent/tests/integration/test_inline_creation.py:171>)
- R `tests/integration/test_context_continuity.py` · `cca435af90f6`　[仅读断言，请求视图与历史 Checkpoint（L175）](<C:/xjs/rexak-agent/tests/integration/test_context_continuity.py:175>)
- R `tests/integration/test_worker_evidence.py` · `7a01381431e3`　[仅读断言，证据可见和读取（L75）](<C:/xjs/rexak-agent/tests/integration/test_worker_evidence.py:75>)
- R `tests/integration/test_shared_graph_p1.py` · `511af09c4b08`　[仅读断言，Worker 图读取（L194）](<C:/xjs/rexak-agent/tests/integration/test_shared_graph_p1.py:194>)
- R `tests/integration/test_reports.py` · `fbf996df718c`　[仅读断言，捕获结果与依据（L47）](<C:/xjs/rexak-agent/tests/integration/test_reports.py:47>)
- B `agent/blackboard_inheritance_test.go` · `573bffe64867`　[仅读断言，直接及二跳来源的可见差异（L186）](<D:/baize/BaiZe/agent/blackboard_inheritance_test.go:186>) · [仅读断言，读取明细上限（L370）](<D:/baize/BaiZe/agent/blackboard_inheritance_test.go:370>)
- B `db/intent_control_test.go` · `15818c574912`　[仅读断言，12 次并发请求竞争同一次 running 到 paused 转移（L11）](<D:/baize/BaiZe/db/intent_control_test.go:11>)
- B `agent/group/discussion_test.go` · `fe262d76e01e`　[仅读断言，房间水位与调度（L144）](<D:/baize/BaiZe/agent/group/discussion_test.go:144>)
- B `agent/coldgraph_test.go` · `4b90e1bb4a5c`　[仅读断言，冷区和可重复签名（L138）](<D:/baize/BaiZe/agent/coldgraph_test.go:138>)
- B `server/mcp_server_test.go` · `256ce283857e`　[仅读断言，外部只读身份的权限（L377）](<D:/baize/BaiZe/server/mcp_server_test.go:377>)

### 实际执行结果

| 环境与运行范围 | 结果 | 断言覆盖 |
| --- | --- | --- |
| Rexak 自带虚拟环境，Python。图读取文件中选择 4 个测试函数，历史辅助文件中选 3 个测试函数 | 17 passed，参数化展开后计数 | 概览稳定、可见性、缺失引用、筛选、Worker 能力边界。历史投影保留适用条件及来源，屏蔽不相关或超长条目。 |
| Rexak Worker，现有 Node/tsx，单项原生历史测试 | 1 passed | 工具调用/回复配对、剔除私密推理、上下文重新绑定以及损坏历史的校验路径。使用已有测试夹具。 |
| BaiZe Web，Node v24.13.1 原生类型剥离，现有活动合并测试 | 4 passed | 迟到的旧页、新事件、重叠 ID 和重复用量的合并。属于前端纯逻辑。 |

Python 调用了预装的 `.venv/Scripts/python.exe -B -X utf8 -m pytest -q -s --assert=plain --noconftest -o addopts= -p no:cacheprovider`，环境设置 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`、`PYTHONDONTWRITEBYTECODE=1`。对应 7 个 pytest 节点如下，均位于上面两个单元测试文件中。

- `test_graph_read.py` 的 `test_overview_counts_stability_and_visibility`、`test_single_graph_and_missing_refs`、`test_filters`、`test_generated_contract_and_worker_cannot_write`。
- `test_history_assistance_mvp.py` 的 `test_projection_keeps_unknown_conditions_sources_and_drops_claim_text`、`test_no_unrelated_cross_run_or_outside_scope_or_duplicate_reflection_memory`、`test_overlarge_unit_is_omitted_whole_not_stripped_of_conditions`。

Worker 子目录执行 `node --import tsx --test --test-name-pattern="^native Pi history retains" test/history.test.ts`，关闭 tsx/Node 编译缓存并清空测试数据库变量。BaiZe 根目录执行 `node --experimental-strip-types --test web/src/lib/activity-merge.test.mjs`，关闭 Node 编译缓存。Python 给出两条可选 asyncio 插件配置未识别提示。BaiZe 的 Node 运行给出一条模块类型提示。三组均成功退出。

两套运行时的数据库竞争、Go Engine、真实供应商及 Executor 在本轮以源码、现有测试断言及既有记录为据。BaiZe 的本机默认 Go 工具链显示 1.26.7，仓库 go.mod 声明 1.26.10。本轮没有升级工具链或启动服务。

<a id="measurements"></a>
## 已有验收、真实记录与可推出的结论

下列是之前保存的实验，已打开说明与关键机器产物。本轮没有重放供应商调用、运行生产数据库、读取凭据或重新核实执行岛上的文件。

- R `reports/context-continuity-20261128/implementation.md` · `223094058d2c`　[固定 60 轮重放与请求估算器（L39）](<C:/xjs/rexak-agent/reports/context-continuity-20261128/implementation.md:39>)
- R `reports/context-real-model-20261128/acceptance.md` · `edec29d318b7`　[正式样本和排除的提前释出试验（L7）](<C:/xjs/rexak-agent/reports/context-real-model-20261128/acceptance.md:7>) · [Checkpoint、摘要与版本纠错（L49）](<C:/xjs/rexak-agent/reports/context-real-model-20261128/acceptance.md:49>)
- R `reports/context-real-model-20261128/summary.json` · `8244643ef13b`　[连续性实验机器汇总（L1）](<C:/xjs/rexak-agent/reports/context-real-model-20261128/summary.json:1>)
- R `reports/collaboration-20261128/acceptance.md` · `22043bb0798e`　[自然协作与显式能力验收（L34）](<C:/xjs/rexak-agent/reports/collaboration-20261128/acceptance.md:34>)
- R `reports/collaboration-20261128/runner-serve/trace-summary.json` · `4bb092e6a754`　[两次 Mission 的追踪汇总（L1）](<C:/xjs/rexak-agent/reports/collaboration-20261128/runner-serve/trace-summary.json:1>)
- R `reports/inline-create-20261128/acceptance.md` · `b209fda76933`　[原子内联创建验收（L58）](<C:/xjs/rexak-agent/reports/inline-create-20261128/acceptance.md:58>)
- R `reports/consistency-20261128/acceptance.md` · `2a7301e4181b`　[一致性最终工程回归的数量与条件（L65）](<C:/xjs/rexak-agent/reports/consistency-20261128/acceptance.md:65>) · [书目与排期两批受控协作（L79）](<C:/xjs/rexak-agent/reports/consistency-20261128/acceptance.md:79>)
- R `reports/consistency-20261128/final/audit.json` · `38829b08482a`　[最终批次的归属、交付和原件检查（L1）](<C:/xjs/rexak-agent/reports/consistency-20261128/final/audit.json:1>)
- R `reports/dual-graph-decision-ab.md` · `142e644d28c6`　[单步双图对照的严格口径（L117）](<C:/xjs/rexak-agent/reports/dual-graph-decision-ab.md:117>)
- R `reports/dual-graph-decision-ab-results.json` · `8ffa30e20f6d`　[各样本和双图分组评分（L1）](<C:/xjs/rexak-agent/reports/dual-graph-decision-ab-results.json:1>)
- R `reports/decision-memory-v1-abc-live-comparison.md` · `db39468cf56e`　[单案例记忆证据、检索与决策表现（L262）](<C:/xjs/rexak-agent/reports/decision-memory-v1-abc-live-comparison.md:262>)

### 原始记录交叉检查

| 既有样本 | 复核结果 | 可支持的判断 |
| --- | --- | --- |
| 固定 60 轮的相同历史 | 第 60 轮输入按 UTF-8 字节估算从 154,814 到 8,219，宿主写入的 Checkpoint 投影 120 到 0 | 证明删除重复投影的机制有效。网络未参与，费用和完成率另计。 |
| 上下文真实模型纠正 | 初次 15 次因未来资料提前可见而排除。正式 23 次尝试，22 次 Main、1 次摘要，共 22 次有用量。181 个 Checkpoint 中新增宿主投影最大值为 0，33 条消息压至 6 条。前七轮和后续复核共 12 份答复，均通过六项核心状态检查 | 在同一隔离 Session 跨阶段纠正并保留来源。夹具无 Mission，部分真实用量缺失，不适合估计生产成本变化。 |
| 自然协作及显式能力 | 正式 Runner.serve 两个 Mission。Main 22 次、Worker 38 次，1 次取消消耗未知。4 条候选均有交付回执。自然样本建项 0。显式能力样本建项 4，独立和内联各完成 1，另 2 项取消 | 证明能力可以被使用。自然样本没有自然触发 Work Item，显式建项率不是产品自主选择率。 |
| 最终一致性样本 | 既有 Python 全组 1,424 passed、3 skipped、6 deselected。最终集中并发检查 16 项。Worker 72 passed、1 skipped，另有两个真实 Node/A2A/Executor 用例。最终书目/排期受控样本 Main 15 次、Worker 20 次，2 条被接受的发现送达 | 最终 JSON 有 2 项 Work Item，各 1 个工作项 Attempt。4 条委派记录还含宿主。2 份输出的哈希、Operation、执行、Work Item 归属检查为真。2 次证据读取哈希匹配且无截断。这里核对归档 JSON 的检查值，未重新计算当时部署端原件。 |
| 双图和决策记忆 | 双图 12 对，严格组 11 对，D06 参数不同排除。严格组有效决策两边均 10/11，差 0 个百分点，均分差 +0.182/4，输入约 +2.47%。单例三组记忆比较有实际回读，也有同条件重复 | 支持保留按需可追溯读取。单步 A/B 和非盲单例都不能作为提高长期真实任务完成率的证据。 |

[返回最终判断](architecture-review.md#final-verdict)
