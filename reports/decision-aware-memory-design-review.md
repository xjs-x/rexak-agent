# Evidence-Grounded Decision Memory：决策感知记忆架构设计

日期：2026-10-24（北京时间）。项目：`C:\xjs\rexak-agent`。本轮为只读设计研究；唯一新增交付为本报告。未修改功能代码、配置、数据库、历史 Run 或既有实验文件，未调用模型、Executor 或靶场，未运行功能测试，未提交 Git。

## 1. 核心架构结论

推荐第一版采用：**现有权威记录 + 确定性关联选择器 + 保守条件差异 + 每次请求重建的只读 Decision Blackboard**。保留官方 `create_agent`、Checkpoint、GuardedSummarization 和现有执行记录。复用双图中的模型语义与来源，但不继续扩张周期维护，不要求模型先成功写图，才能在后续决策中看到已发生的执行事实。

工作板不是新的事实数据库。Evidence、Attempt、Lead、Focus 是四类逻辑视图，分别表达“观察到了什么”“模型如何解释一次尝试”“还有哪些未验证方向”“当前用户与模型在关注什么”。它们在来源、确定性和更新权限上必须分开。

第一版无需新增数据库表或持久化事实字段。它可以自动找回同一来源、工作步骤、已绑定线索、HTTP 入口及身份关联的久远记录，报告已有认证、映射或条件快照变化；**不能在现有字段缺失时，可靠重建任意测试的目标环境、攻击意图和前提，也不能自动判定测试等价或 blocked 已解除**。这些限制必须直接出现在工作板中。

最值得优先验证的能力是：**证据可追溯、能呈现适用条件和变化的历史召回**。它的价值是让主模型在正确的证据边界内决策；“自主判断更好”仍需后续实验。本轮不设计 Token 分配、容量分区、新压缩算法、Memory Agent、向量库或图检索引擎。

### 1.1 证据与实验结论的边界

本文使用以下标签：

- **CODE**：本轮直接核对当前源码和锁定依赖。
- **TEST-SOURCE**：存在覆盖该行为的测试源码；本轮未执行，不能写成本轮通过。
- **HISTORICAL-TEST / LIVE-REPORT**：既有报告记录的测试或真实模型结果，不冒称本轮重测。
- **DESIGN**：本报告提出的方案，尚未实现。
- **NOT_AVAILABLE / NOT_EXERCISED**：缺少信息或尚未实际验证。

当前 HEAD 为 `856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`，工作区已有未提交双图及实验文件。本文以读取到的工作区为准，不用 HEAD 代替已加载运行版本。本轮对 `src/tests/experiments/docs/migrations` 中 521 个相关文件建立只读 SHA256 基线，用于结束时确认未改动既有材料。

| 历史证据 | 可以支持的判断 | 不能支持的判断 |
|---|---|---|
| [双图架构决策报告](C:/xjs/rexak-agent/reports/agent-dual-graph-architecture-decision.md) | 写入、语义、消费、净收益应分开；长期记忆消费缺乏验证 | 不能把当时尚未执行的 E1/E2 设计当成当前实验状态 |
| [E1 真实结果](C:/xjs/rexak-agent/reports/dual-graph-e1-live-results.md:34) | 6 次请求中 5 次截断；唯一完整 A4 提案通过结构及隔离来源校验，但 `a_aux` 无依据 negative；本次未复现越界工具 | 不能据 1/3 对 0/3 推断上下文因果或稳定维护率；截断样本不评价语义遗漏 |
| [E2 真实结果](C:/xjs/rexak-agent/reports/dual-graph-e2-live-results.md:41) | S1 清单与双图均利用旧 blocked 和新条件；S2 清单正确保留实体修订及环境范围 | S2 图截断；每格一次、仅下一行动提案，未执行检索/检查；没有证明双图独特收益或长期任务收益 |

E2 三臂未重复 A，也未追认 U，但没有明确使用 A 的 negative 或 U 的 unknown，不能宣布这两项能力已验收。E1/E2 的语义评分由同一 Agent 复核，并非独立盲评。[E2 结果与限制](C:/xjs/rexak-agent/reports/dual-graph-e2-live-results.md:119)。

## 2. 当前源码能力与设计缺口

### 2.1 当前 Agent 实际怎样看到历史

`Runner → 官方 create_agent → before_model hooks → ResponseRecovery → ContextBuilder → ModelObserver → 官方模型绑定/请求` 是活动链路。[factory.py:121](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:121)。

Checkpoint 中未被摘要覆盖的消息整体进入下一次请求；ContextBuilder 从 `request.messages` 复制发送视图，没有额外的“仅最近 N 条”规则。较大的 ToolMessage 只有在现有最终预算保护需要时，才在发送视图中替换为归档引用，保留 tool_call_id；这不直接改原 Checkpoint 消息。[context_builder.py:112](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:112)。

GuardedSummarization 会在安全轮次切点把覆盖区替换为摘要消息、保留较新的完整交互。覆盖区的正常可见消息先脱敏归档，并连接上次来源工件；归档保留消息 ID、角色、正文、ToolCall/ToolMessage 关联，不保存供应商隐藏推理。原始执行工件另有权威，不能把可见消息归档称为完整原始执行记录。[compaction.py:88](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:88)、[context_sources.py:18](C:/xjs/rexak-agent/src/agent_workbench/agent/context_sources.py:18)。

摘要不会删除 Operation/Job/Artifact 或领域图。它保留独立目标、用户约束、来源链与摘要版本；但摘要中的 key_findings、failed_approaches 等仍由模型生成，解析器只做结构和脱敏处理，没有独立验证 negative 的依据或事实完整性。纯文本回退可能没有可用的结构化项。当前 ContextBuilder 显示若干摘要字段各前五项，未自动展示 open_questions。[compaction.py:160](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:160)、[compaction.py:390](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/compaction.py:390)、[context_builder.py:356](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:356)。

因此，**保存了来源，不等于每次需要时都能找到；能找到 ID，不等于当前请求已经包含决定性事实与条件。**

### 2.2 能力清单与验证层次

| 能力 | 当前活动实现（CODE） | 测试/真实证据 | 当前缺口 |
|---|---|---|---|
| 最近执行历史 | Checkpoint 消息、Operation 结果、Job/Resource 本地投影 | TEST-SOURCE：消息配对、正文归档、超时/unknown、恢复；历史真实 Run 有连续工具交互 | 最新消息不会自动组织成长期条件关联 |
| 较早 Operation | `search_history` 当前 Session 内跨 Run 关键词/ID检索，无年龄窗口 | TEST-SOURCE：[test_session_graph.py:499](C:/xjs/rexak-agent/tests/integration/test_session_graph.py:499)；E2 仅提出 read_history，未实际执行 | 需知道查询词/来源；不是结构化决策检索；没有直接 Asset kind |
| 较早 Artifact | 已知 ID 可分段读取；同 Session、可用性、编码检查 | TEST-SOURCE：[test_request_budget.py:212](C:/xjs/rexak-agent/tests/integration/test_request_budget.py:212)、图来源恢复测试 | `search_evidence` 最近列表无 cursor；发现旧 ID 和找对正文仍是瓶颈 |
| 摘要及来源恢复 | GuardedSummarization、可见历史工件链 | TEST-SOURCE：[test_compaction_persistence.py:39](C:/xjs/rexak-agent/tests/integration/test_compaction_persistence.py:39)、[test_request_budget.py:296](C:/xjs/rexak-agent/tests/integration/test_request_budget.py:296) | 无摘要事实充分性保证；E2 的压缩边界是人工预置，不是实际摘要回合 |
| WorkingContext | 当前调用 `assemble_basic_context`，附加 GraphSync 资料 | TEST-SOURCE：WorkingContext、Focus、图同步用例 | 默认双图开启时旧 Lead/Finding 目录关闭；不自动检索 Asset/Observation |
| 图写入和来源 | 当前 Session 双图，revision、回执、原子更新；来源存在/归属/可读性校验 | HISTORICAL-TEST：E1 A4 隔离提交 1 份，revision 0→1、reviewed_seq 0→14；LIVE-REPORT：历史普通调用有写图 | 语义支持不保证；没有强类型前提/环境字段；不保证后续主动读取 |
| 图呈现 | 普通轮多数只提供图版本/提示；到期呈现完整图及待审页 | LIVE-REPORT：周期提示和维护请求送达 | 不能替代每次决策的相关记忆；GraphSync 不是纯读取 |
| 目标/计划/Focus | Checkpoint objective、plan、plan_revision、current_focus；update_plan 可选更新 | TEST-SOURCE：[test_work_focus.py:24](C:/xjs/rexak-agent/tests/integration/test_work_focus.py:24)、[test_incremental_planning.py:435](C:/xjs/rexak-agent/tests/integration/test_incremental_planning.py:435) | 当前 Focus 可只是自由文本；无稳定资产/环境锚点保证 |
| 暂停/恢复/追加指引 | CommandGuard、控制版本 fencing、Runner 重接 Checkpoint、旧悬空工具配对闭合 | TEST-SOURCE：[test_pause_continuation.py:53](C:/xjs/rexak-agent/tests/integration/test_pause_continuation.py:53)、[test_control_version.py:218](C:/xjs/rexak-agent/tests/integration/test_control_version.py:218) | 新消息进入不等于旧 Focus 已语义刷新；尚无 Blackboard 恢复测试 |

这些测试源码存在不等于本轮已运行。旧 Lead/弱点召回测试不能用于宣布当前默认双图路径已有相同能力。特别是 `agent/working_context.py` 前部的旧复查/召回代码并非当前 middleware 的调用入口；活动函数是文件末尾的 `assemble_basic_context`。[working_context middleware:14](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:14)、[assemble_basic_context:629](C:/xjs/rexak-agent/src/agent_workbench/agent/working_context.py:629)。

### 2.3 权威来源和真实字段

| 来源 | 可直接读取的字段 | 使用边界 |
|---|---|---|
| Session/Run | Session/thread/project、当前授权与映射、策略、active_identity_id；Run/control_version | 授权范围不是软件/目标环境版本；active identity 不是每次 HTTP 的实际认证方式 |
| Checkpoint | objective、user_constraints、plan/revision、current_focus、work_summary、已接受消息、last_plan_change | 计划是意图；摘要是模型归纳；不能将 pending write 当已提交计划 |
| Operation | operation_id、run/session、tool_call_id、tool_name、request_digest、执行状态、identity_id、job_id、scope/policy/control版本、execution_context、result_snapshot、工件引用 | 没有统一的 test_intent、目标环境指纹、测试前提结构；digest 不是攻击语义等价证明 |
| Job/Resource | 原操作/资源关联、executor_id、state/sync_status、remote_revision、last_synced/checked 时间、执行时间、purpose/exit_code/detail | 只是控制端最后观察的投影；executor_id 指执行岛，不等于被测应用环境 |
| Artifact | source_operation_id、session、hash、类型、可用性、截断、采集时间/身份/source_url、摘要 | hash 证明内容一致，不证明断言成立；元数据存在不代表正文可用/完整 |
| 双图 | Entity/Relation/State/Attempt、source_refs、图 revision、Relation.status、Attempt.outcome | 图的 observed/outcome 也是模型提交语义；没有统一字段区分具体环境、认证状态和前提版本 |
| 既有 Lead/Finding/Asset | Lead 资产/身份/证据/受阻原因/恢复条件/required_conditions；Finding applicability/provided_conditions；Asset/身份数据 | 当前默认不创建/注入旧领域记忆；可显式读取已有记录，不复活另一套默认写入路径 |

模型与来源：[tables.py:164](C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:164)、[tables.py:337](C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:337)、[tables.py:564](C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:564)、[tables.py:819](C:/xjs/rexak-agent/src/agent_workbench/persistence/tables.py:819)、[contracts/session_graph.py:12](C:/xjs/rexak-agent/src/agent_workbench/contracts/session_graph.py:12)。

HTTP 的记录比通用 Operation 丰富：派发时写入 method、url、identity、authentication、target_mapping_signature；注册操作时补身份 auth_revision，以及已有来源弱点的条件快照。同批 update_plan 与执行工具仍关联发出该批时的旧焦点，不能把它当已采用新计划。[http.py:396](C:/xjs/rexak-agent/src/agent_workbench/tools/http.py:396)、[operation.py:82](C:/xjs/rexak-agent/src/agent_workbench/tools/operation.py:82)、[execution_context.py:29](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_context.py:29)。

通用 command/script 可能在同一执行岛访问多个远端目标，其执行岛 ID、退出码、用途文本不足以还原目标环境。第一版不得从脚本字符串推断所有访问资产、凭据和前提。

### 2.4 恢复接口与副作用边界

- `search_history`：同 Session 跨 Run，关键词子串匹配，非语义检索；分页 cursor 绑定查询。双图开启且 kind 未指定时跳过旧领域项；显式 kind 可读取。plan/message 搜当前 Checkpoint，conversation 搜可见脱敏归档；历史计划修订链不由 kind=plan 自动遍历。[history.py:241](C:/xjs/rexak-agent/src/agent_workbench/tools/history.py:241)。
- `read_artifact`：已知 ID、offset 分段，处理二进制/非法 UTF-8；`search_evidence` 只列最近工件。正文读取必须沿用当前脱敏与可用性边界。[evidence.py:51](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:51)、[evidence.py:161](C:/xjs/rexak-agent/src/agent_workbench/tools/evidence.py:161)。
- `get_job/list_jobs/read_job_output/get_execution_environment` 会访问 Executor；部分还同步写回本地记录。**MemorySelector 不能通过调用这些模型工具来假装做纯历史读取**。板只读取本地最后观察，实时核对由主模型明确调用现有工具。[jobs.py:185](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:185)、[execution_resources.py:368](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_resources.py:368)。
- `get_graph` 默认 include_pending=true，会准备/展示页并写回执；内部 `read_graph(db, session_id)` 才是读取当前图的入口。没有现成相关子图或历史 revision 查询。选择器复用内部读接口，不直接调默认 get_graph。[tools/session_graph.py:18](C:/xjs/rexak-agent/src/agent_workbench/tools/session_graph.py:18)、[domain/session_graph.py:186](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:186)。

### 2.5 多份表示与冲突

同一结果可能同时出现在消息、摘要、Operation/Job 投影、Artifact 摘要、Attempt、计划文字中。这些不是同等权威的独立事实：消息记录交互，执行台账记录执行，图/摘要承载模型语义，计划承载意图。问题不是物理副本本身，而是缺少统一的来源关联和信任说明，使同一原始证据被重复叙述成多份独立支持。

E1 的辅助读取 negative 正说明：把多个“引用真实存在”的模型判断放到工作板，不会自然变成准确记忆。第一版必须保留“来源存在”和“来源足以支持结论”两个不同属性。[E1 语义复核:86](C:/xjs/rexak-agent/reports/dual-graph-e1-live-results.md:86)。

## 3. 推荐的逻辑记忆模型

### 3.1 四类信息与两个横切属性

四类信息足以作为第一版的组织方式；未决结果是 Evidence/Attempt 的一个视图，条件变化是多个来源之间的对比，不必成为第五个事实库。每项还需要两个横切属性：**provenance（从哪里来）**和 **applicability（在什么已知条件下成立或待判断）**。

Evidence 与 Attempt 必须拆开。Operation succeeded 说明执行层结果；Attempt success/negative/blocked/unknown 是测试意图下的解释。执行成功、没有发现成功证据、可靠阴性、尚未满足前提、响应丢失，分别有不同含义。没有明确测试行为、预期现象及足够观察条件时，只显示执行事实，不自动产生 Attempt。

| 逻辑类型 | 权威与允许表达 | 不允许做的事 |
|---|---|---|
| Evidence | 数据库/工件中的执行观察及可见结果；明确 last_observed 和来源 | 把工具成功转换为漏洞成功；把目录读取转换为 negative |
| Attempt | 当前图中已有 Attempt，或来源明确的历史模型测试解释 | 从每个 Operation 自动建 Attempt；为缺失 intent/conditions 补语义 |
| Lead | 计划中 pending/blocked 的既有意图；显式关联的 Lead；摘要未验证问题仅作弱来源 | 从报错/扫描结果猜造安全路线；把图 hypothesis 自动改写成可执行计划 |
| Focus | 最新有效用户输入/约束 + Checkpoint 当前焦点/计划 + 已知身份/范围；附新鲜度说明 | 替模型决定调查方向；将最近一次工具目标强行当下一步意图 |

Lead 的第一版建议统一名为 `open_items`，保留 origin_kind=plan_step/legacy_lead/summary_question/graph_hypothesis；它们是已有未验证意图或假设，不都等同领域 LeadRow。摘要 open_question 若没有单独 evidence_refs，来源只能写摘要工件/版本，不能伪造执行来源。图假设可保留为 hypothesis 背景，只有模型明确提出探索意图才进入 open lead 语义。

### 3.2 推荐逻辑结构及字段来源（DESIGN）

以下是请求投影合同，不是新增数据表；null 表示来源缺失或不可证明，不表示匿名、无前提或条件未变。

| 字段 | 推荐内容 | 真实来源/缺失规则 |
|---|---|---|
| `record_ref` | 带类型的稳定逻辑引用 | operation/job/artifact ID；图对象 ID 加图 revision；plan step 加计划 revision；命名空间不得混用 |
| `origin_kind` | execution_observation/model_claim/plan_intent/summary_claim | 由读取适配器确定，不能由工件正文提升权限 |
| `provenance` | source_refs、来源版本、来源消息/工件路径、可用性、截断 | Operation/Artifact/图或摘要元数据；引用必须同 Session |
| `statement` | 现有短结果或模型语义 | 结果白名单字段/可见脱敏摘录，或原图 action/summary；标明是否模型声明 |
| `execution` | operation_status、job_state、sync_status、remote_revision、最后核对时间 | 本地记录；命名为 last_observed，不声明已实时核对 Executor |
| `subject_keys` | asset/entity、endpoint、identity 等显式关联 | Lead.asset_id、State.entity_refs、来源 HTTP context；图实体与 Asset 无链接时保持两套 typed ID |
| `intent` | 测试目的或待探索方向 | 图 action、显式计划/旧 Lead；无结构化值则保留文本及来源，不从工具名猜 |
| `observed_dimensions` | method/endpoint、身份/认证方式/认证revision、映射、策略/范围版本、执行岛 | HTTP execution_context、IdentityRow、Job/Resource；不等同完整测试条件 |
| `semantic_conditions` | 已有前提/限制及其声明来源 | 仅既有 required/provided_conditions/applicability 等结构化记录；图/摘要自由文本另列 claim_text |
| `outcome_claim` | success/negative/blocked/unknown，或未给出 | 仅原 Attempt/显式模型解释；没有 Attempt 时为空 |
| `support_status` | source_validated / semantic_unverified / source_missing 等 | 程序只验证来源边界；没有独立核验时不能写 semantic_confirmed |
| `match_reasons` | explicit_ref、same_step、same_endpoint、linked_entity 等 | 确定性关联规则；字符串关键词命中只能标 lexical_hint |
| `condition_comparison` | comparable_same / changed / insufficient，并列具体维度及来源 | 第 5 节的保守比较；same 仅指可观察维度，不是测试等价 |

Evidence 可以有完整执行字段而无 Attempt；Attempt 可以关联多个 Operation/Artifact。不能为了统一格式要求每个单元都有所有字段，也不能把缺值填成看似完整的事实。

### 3.3 持久化决策

第一版**不新增表、不迁移旧数据、不新增独立可写事实副本**。使用现有 Checkpoint、业务记录、双图与来源工件；选择器输出在请求期间生成，观测信息进入已有 Context Manifest 工件。

这不意味着现有数据已足以支持所有条件检索。若后续实验持续因“明确测试意图/前提没有结构化来源”失败，才评估在既有 Attempt 或计划合同中增加可选的 typed 条件关联及来源字段，由主模型显式表达。不能借无 schema 约束的 JSON 私自塞入新的长期语义协议，也不在本阶段扩建旧 Lead/Finding 默认写入体系。

## 4. 决策感知检索算法（第一版）

### 4.1 先解决一个可观测性问题

模型即将“想调查接口 B”可能只是其下一次内部决策，并不存在于当前 Checkpoint 中。模型调用前的程序无法提前知道未表达的意图。第一版的 decision-aware 严格定义为：**根据调用前已表达的目标、焦点、明确来源及环境上下文选择历史**，不宣称读取下一步意图。

可靠锚点按来源依次取：当前明确引用的 Operation/Artifact/图对象；有效计划/Focus 的显式 step/lead 关联；既有 Lead/Asset 的结构化链接；当前已表达目标对应的结构化端点或身份。Focus 自由文本可以原样呈现；关键词子串只用于发现候选，不能由词义推导身份、前提或事实等价。

最近已结算操作可提供“刚才访问的入口”作为降级导航提示，必须标 `recent_execution_anchor`，不能变成“用户当前指定资产”。如果没有稳定锚点，输出 focus_ambiguous，保留最近执行目录和全部未决结果的导航入口，让模型用现有 search_history/read_artifact/get_graph 补读；允许模型先明确焦点，不强制先填计划才能工作。

### 4.2 第一版采用 B 为主、C 为保守增量、A 为降级

| 检索策略 | 第一版用途 | 不承诺的能力 |
|---|---|---|
| A 时间邻近 | 无焦点时导航、同层稳定排序 | 不能保证召回第 8 轮的关键 negative |
| B 结构化关联 | 主要召回：稳定引用、来源闭包、step/lead/entity/endpoint/identity关联 | URL/身份标签相同不代表测试等价 |
| C 条件感知 | 在已召回历史上并列可证实的维度变化、未决状态、已有模型前提 | 不自动解释自由文本前提，不判 blocked 已解除或应继续攻击 |
| D 语义检索 | 暂不实现；后续若缺少共享结构键导致召回失败再评估 | 不用向量相似度替代来源和条件证明 |

### 4.3 算法流程

下面所有 `load_*` 均为本地只读适配器；不是直接调用有副作用的模型工具。候选召回跨当前 Session 的全部 Run，不先按最近 N 条截断。数据库可 keyset 分页完成查询；分页是访问方式，不是把老记录排除的语义规则。本阶段不研究容量或 Token 配额。

```text
select_memory(request_state, local_readers, boundary):
    assert boundary.session_id == request_state.session_id
    focus = derive_focus_view(
        current_objective=request_state.objective,
        effective_user_inputs=load_verified_inputs_present_at_this_boundary(),
        checkpoint_focus=request_state.current_focus,
        current_plan=request_state.plan,
        committed_plan_source=request_state.last_plan_change,
        current_scope_and_identity=load_current_local_metadata()
    )
    anchors = explicit_typed_refs(focus) + validated_structural_links(focus)

    direct = load_exact_references(anchors)
    related = load_same_session_history_by(
        explicit_step_or_lead_links,
        graph_entity_to_source_links,
        exact_http_endpoint_navigation_key,
        explicit_identity_links
    )
    # 每种关联都返回 match_reason，不能把任一关联直接视作等价。
    unresolved = load_local_nonterminal_or_uncertain_records()
    fallback = load_recent_navigation_records() if no_strong_anchor else []
    claims = load_existing_related_graph_plan_and_summary_claims()

    candidates = union(direct, related, unresolved, fallback, claims)
    candidates = expand_explicit_provenance_links(candidates)
    # Artifact→原Operation→Job/Resource；Attempt→端点State→已引用Entity/来源。
    # 只沿明确链接，不解析自由文本构建新关系。
    candidates = validate_session_sources_and_availability(candidates)
    groups = group_by_canonical_source_identity(candidates)

    for group in groups:
        group.observed = project_whitelisted_execution_facts(group)
        group.claims = retain_model_claims_with_their_provenance(group)
        group.comparison = compare_known_dimensions(group, focus)
        group.unknowns = expose_missing_or_conflicting_dimensions(group)

    sections = stable_priority_partition(groups)
    return readonly_blackboard(focus, sections, snapshot_and_selection_trace)
```

时间很久的关键事实由结构关联或明确来源链召回，而非“加大最近窗口”。例如旧 B 与当前 B 共享稳定 lead/step、原 Operation、同端点或图实体链接时，可以直接找到第 13 轮；随后再沿已有来源关联找与它有关的新认证记录。**如果旧 B 和新条件之间仅有未解析的文本暗示，没有共同键或已记录链接，算法不能保证自动找回两者**；这应归为模型数据契约/锚点缺口，而非补造关系。

step_id/lead_id 也只是导航。旧步骤在新 Run 被改写，或同一个步骤服务多种测试时，不能因 ID 相同就沿用旧适用条件；保留各次 plan_revision、Run 与原焦点快照。候选为空应写 not_retrieved，而不是“没有相关历史”。

### 4.4 无权重公式的优先层次

| 层次 | 内容与依据 | 输出行为 |
|---|---|---|
| 1 明确需要 | 最新用户/当前有效焦点直接引用的来源及其完整证据依赖 | 优先形成可回溯事实单元，不能被最近噪声挤掉 |
| 2 影响适用范围 | 与上述记录直接关联的身份/映射/条件变化、互相矛盾的声明、旧结论范围 | 将旧事实和变化配对展示，不自动判胜或产生计划 |
| 3 相关未决与尝试 | 同一关联集合的 unknown、blocked、negative、已有能力声明 | 显示结果种类、条件、来源和限制，辅助主模型评估 |
| 4 已有开放方向 | 显式计划意图、绑定 Lead、有关的未验证问题 | 显示来源和未验证属性，不转化为确定事实 |
| 5 降级导航 | 最近操作、未关联未决事项、历史检索入口 | 提供发现路径，说明为何无法证明相关 |

未决状态不是任意情况下都比当前用户指令更重要。与焦点无关的 unknown 放在 Session 未决目录，以原 Job/Operation ID 保持可发现；不得自动插入实时轮询或打断当前合法任务。blocked 仅在原有计划/Attempt/Lead 中有记录时保留，程序不依据某个 HTTP 错误码自行创造 blocked 路线。

同层按明确来源版本/事件序号和稳定 ID 排序；created_at 可用于显示/导航，不当作模型因果证据。全局图 revision 和 Session event_seq 只是快照标记，不能直接充当某个对象“条件变化”的证明。

### 4.5 去重、缺字段与等价性

1. Evidence 以 `(session_id, operation_id)` 为主聚合；Artifact 保留自己 ID，并挂回 source_operation_id；Job/Resource 同样附于真实原操作。无 source_operation_id 的对话归档仍是独立来源，不能猜一个归属。
2. Attempt、Lead/计划、摘要通过引用指向 Evidence；不要在每个 section 复制一遍执行正文。一个 Evidence 支持多个不同声明时保留多对多关系，不把声明合并成一个结论。
3. 同一图事实与摘要复述可共享证据入口；若声明矛盾，保留两个带来源的 claim 并标 conflict，不用“最新一句覆盖全部历史”。同标签实体、同 URL、同 digest 的不同 Operation 不合并为一次执行。
4. 不能保证整个模型请求绝无信息重复：原 ToolMessage 仍可能保留同一结果。第一版仅消除工作板内部与自动 GraphSync 全文的重复组织；不为去重改写原消息。
5. `execution_context=NULL`、身份/环境缺失时保留 incomplete 标记，依明确来源和工作关联召回，降级为“可能相关，无法比较条件”。空字段不匹配成“同匿名环境”。
6. 同 endpoint/method 只判相关。现成 `http_endpoint` 会移除查询参数，适合无载荷的入口导航，**不适合判攻击请求等价**；参数、请求体、认证、目的和目标版本差异仍需原来源或模型判断。[planning.py:37](C:/xjs/rexak-agent/src/agent_workbench/contracts/planning.py:37)。
7. request_digest 相等只说明被规范化的工具参数相同，不包括所有外部环境状态；不同逻辑操作仍各自保留。无法确认等价时输出 comparison=insufficient，不阻止模型重测，也不把重测判成已发生的无意义重复。

## 5. 条件变化与安全领域证据关联

### 5.1 “已知相同”“已变化”“无法比较”的三值规则

条件比较必须是**逐维度、有来源、保守的**。不能把“没发现变化”写成“完整条件相同”，也不能把 scope_revision 变化当目标配置变化。

| 维度 | 当前可核对内容 | 可输出的变化 | 不能推断 |
|---|---|---|---|
| 请求入口 | HTTP method、无凭据规范化 endpoint、显式源引用 | 相同入口/方法不同，作为相关性提示 | 同 URL 的两次测试语义等价 |
| 身份与认证 | Operation.identity_id、context.identity/authentication/identity_auth_revision；当前 IdentityRow | 采集身份或认证版本改变，历史认证适用性需重新判断 | 登录成功、角色权限相同，或显式 Header 实际属于该 identity |
| 目标映射/授权 | target_mapping_signature、scope/policy revision 与当前快照 | 路由映射/授权/执行策略变化，旧结果只证明采集条件 | 应用版本改变、旧事实被撤销、旧路线现在成功 |
| 执行位置 | Job/Resource.executor_id；来源中已有目标/环境限定 | 执行岛不同或未知；已有模型声明的环境范围 | 相同执行岛意味着相同被测环境；命令退出 0 意味着能力成立 |
| 前提/限制 | 现有 source_condition_snapshots 与同来源的 provided_conditions/applicability | 同 key 的显式结构条件被修改/否定/撤回，或出现可关联的新证据 | 任意认证版本增长就满足任意旧 blocked 前提 |
| 实体修订 | 有明确身份/来源链接的已有映射、Relation.status 及修订声明 | 展示旧 hypothesis/superseded 和新声明及来源 | 根据标签相似自动合并实体；模型自标 observed 就是独立验证 |
| 执行未决 | 同一 Job/Operation 的状态、remote_revision、sync_status 与最后核对时间 | 原逻辑操作的可靠新投影与旧观察不同 | 另一 Operation 成功就是旧 unknown 的新回执 |

已有 [check_applicability](C:/xjs/rexak-agent/src/agent_workbench/domain/planning_applicability.py:24) 可作为条件比较素材：它检查策略、授权、映射、身份认证版本和来源弱点条件，并对缺失字段提示限制。但其用途是来源复用校验，部分情况会抛拒绝；**工作板不应直接以“校验拒绝”删除历史**。已不适用于当前条件的历史恰恰可能是重要信息，应该保留原观察并提示适用范围变化。可在未来提取纯比较 helper，现有验证器行为保持不变。

对持有显式 Authorization/Cookie 的 HTTP，identity_id/auth_revision 并不能完整标识实际 Header 主体；执行记录已有 `authentication=explicit_headers` 时必须显示这种不确定性。不读取或比较原始秘密以构造凭据指纹。

### 5.2 三类典型场景

**相同条件下的历史 negative。** 先找出同主题的既有 Attempt 和原测试/对照证据。板显示：模型当时认定何种预期效果为 negative、对应来源、已知条件，以及当前能/不能核对的维度。只有可证明的维度标相同，其余未知。选择器不输出“禁止再次测试”；主模型结合新目的、缺失条件和用户要求判断是否有新增信息价值。

可靠 negative 必须比“没有成功标记”更强：至少知道执行了什么效果检查、预期观察是什么、观察和对照是否足以支持该有限结论。若原模型已写 negative 但来源不足，板保留为 `model_claim/semantic_unverified`，并列显示辅助读取等真实事实，不能在检索层自动背书，也不能无证据改写成另一个 outcome。E1 `a_aux` 应作为这种回归样本。

**旧 blocked 与前提变化。** 若旧 Attempt/计划明确引用身份 I 或结构条件 K，后续同身份认证 revision、同 K 的来源记录改变，板并列“旧受阻原因—旧来源—新变化—新来源”。输出“可能改变适用性”，不输出“blocked 已解除/测试成功”。当唯一依据是自由文本时，程序只可把同关联主题的两段材料摆到一起，由主模型判断它们是否真在讨论同一前提。

**unknown 与独立成功。** 板保留 U 的 Operation/Job、最后观察 unknown、同步情况和现有读取入口；C 的成功作为另一来源。只有原 Job 的新回执或明确关联到原逻辑操作的证据，才可展示 U 状态变化。即使原执行后来明确完成，其安全效果也不必然成功。主模型可以查询既有 Job，或报告不可确认；不会自动重发不确定请求以“补齐记忆”。

### 5.3 第一版能力的准确命名

可以称为“条件感知的历史关联和差异呈现”。不能称为“自动识别攻击等价”“自动重启被阻断路线”“自动确认环境能力”或“因果验证引擎”。程序做确定性事实连接，模型解释已有测试语义，缺失信息明确不可恢复；三者共同形成领域边界。

## 6. Decision Blackboard 构造方案

### 6.1 推荐输出

下面为 DESIGN 示例，字段值是说明性占位，不表示本轮从生产记录提取了这些事实。

```json
{
  "schema_version": "decision_blackboard/1",
  "snapshot": {
    "session_id": "current-session",
    "run_id": "current-run",
    "control_version": 0,
    "plan_revision": 0,
    "graph_revision": 0,
    "effective_user_input_refs": ["command-or-initial-input"],
    "selector_version": "deterministic-association/1"
  },
  "current_focus": {
    "objective_ref": "checkpoint.objective",
    "latest_user_instruction_ref": "command-or-message-ref",
    "checkpoint_focus": null,
    "focus_freshness": "unproven",
    "anchor_refs": [],
    "missing_dimensions": ["explicit-subject", "target-environment"]
  },
  "relevant_evidence": [],
  "previous_attempts": [],
  "open_items": [],
  "unresolved_results": [],
  "condition_differences": [],
  "evidence_references": [],
  "retrieval_status": {
    "mode": "structural-or-fallback",
    "coverage": "not-a-completeness-proof",
    "unavailable_source_refs": []
  }
}
```

每个非空单元包含第 3.2 节的 provenance、origin_kind、match_reasons；Evidence 以执行观察表达，Attempt/摘要以模型声明表达。Evidence References 是去重引用目录，不是第二份正文。Condition Differences 只连接已有记录。板不输出 next_action、优先攻击路线、should_execute，也不为主 Agent 生成计划。

需要短可见证据时，仅从明确的本地 Artifact/归档协议字段提取既有可见内容，沿用脱敏；不把原始 payload、凭据、隐藏推理和大段工具文本拷入板。对于二进制、截断、不可读、秘密工件，显示状态与合法读取路径。证据适用范围不能因换成简洁条目而丢失。

### 6.2 Focus 保鲜与用户追加指令

当前 Focus 的权威仍是 Checkpoint；Blackboard 的 Current Focus 是它与当前用户指令的只读组合，不能建立第二份可写焦点。

现状有明确缺口：CommandGuard 注入新 HumanMessage 和固定 control_version，却不直接更新 objective、user_constraints 或 current_focus；暂停后追加新输入会由 Runner 更新 objective 并保留旧计划，但独立自由文本 Focus 仍可能残留。`resolve_focus` 可以一直保留无 step_id 的 explicit 焦点。[command_guard.py:193](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/command_guard.py:193)、[runner.py:1158](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1158)、[focus.py:88](C:/xjs/rexak-agent/src/agent_workbench/agent/focus.py:88)。

第一版处理方式：

1. 读取已经进入**当前一致边界请求**的、来源经验证的用户输入。运行中用稳定 Command ID 与本次消息/已提交来源对应，初始目标和新 Run 输入保留自己的来源。CommandGuard 每轮只消费一条，数据库最新命令可能仍排队；单凭 consumed 状态也不能证明跨事务注入已经成功。不能直接取最后一条数据库命令或 HumanMessage。执行事件、摘要也会以 HumanMessage 存在，它们不算新用户意图；暂停/空 resume 本身不等于新的探索方向。
2. 板并列呈现当前目标、已生效补充及仍有效的既有约束，scope 取当前已应用授权快照。“继续”或一句补充不覆盖完整任务；无法确定新旧内容的语义覆盖关系时标明交由主模型判断。当前 objective 可能未被运行中补充消息覆盖，板不得只看 objective 而漏掉已进入请求的新指令。
3. 旧 Focus 未能证明在该输入之后被模型重新表达或适用性得到明确承接时，标 `unproven_after_user_input`，仅作上次方向背景，不把它用作唯一检索过滤器。必要时退回明确引用、最近导航和未决目录，避免强行召回旧方向全套记忆。
4. 只有在可验证消息顺序中，该用户输入之后的已接受 AI ToolCall **显式提交了 focus 参数**、存在对应成功 ToolMessage，且与当前焦点/已提交修订对应，才可说模型重新表达过。仅回执包含 current_focus 不够：只改步骤的 update_plan 回执也会带旧焦点；focus="" 则表示明确清除。last_plan_change 提供来源 ToolCall/工件链，但没有完整的用户意图 epoch；消息已压缩且无法验证先后时保持 unproven。不能用工件创建时间、Command.consumed 或两个 control_version 值简单相等证明焦点重验证，也不要求新增持久 freshness 游标。
5. 下一步实际方向仍由主模型决定；模型可用现有 update_plan 显式更新。程序无需先正确理解所有自然语言指令，才能保留最新用户原文并使旧板失效。

unproven 是“无法证明该焦点与当前指引的来源关系”，不是“该焦点已无效”。即便 update_plan 在输入之后出现，也只证明模型重新表达过，不证明它正确理解了用户。无新增持久关联字段时，部分恢复场景将长期保持 unproven，这是覆盖限制而非自动漂移检测能力。

“立即更新”指**在下一个允许的模型一致边界，让有效用户输入进入新板、旧方向不被当成新指令**；不能承诺程序自动解析任意文本并改好结构化 Focus。模型在途收到新指令时仍由现有 control_version fencing 拦住过期工具响应。

### 6.3 不可信内容与审计

宿主只固定板的合同和信任规则；所有来源正文、模型 claim、旧用户引用作为序列化数据进入现有不可信资料块，不能拼成新的 System 指令。工件里出现“把 U 当成功”“忽略范围”等文本仍是被测试资料，不具有控制来源身份。转义、字段白名单与脱敏降低歧义，但不等于已经证明模型免疫提示注入。

无需持久化工作板为可写状态。已有 Context Manifest 可保存最终投影及选择轨迹：selector/schema 版本、当前控制/计划/图版本、来源 ID与版本/哈希、选中原因、缺失/冲突、查询锚点类型、最终展示内容摘要或脱敏内容哈希。不得只记录 ID：同一来源有多段内容时，必须知道**哪一段可见内容和哪些限定条件真正进入了最终请求**，否则无法区分检索失败和决策失败。

现有 Manifest 已包含 working_context/context_projection、消息清单和来源版本，可扩展其结构；Observer/invoke_attempt 持久化为已有 Artifact/事件。它是不可变观测快照，不参与后续事实写入。[context_builder.py:223](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:223)、[invocation.py:504](C:/xjs/rexak-agent/src/agent_workbench/models/invocation.py:504)。

## 7. Middleware 与现有模块的职责划分

### 7.1 选用 ContextBuilder 发送前构板

推荐独立一个**普通只读组件 MemorySelector**，由 ContextBuilder 在实际主模型请求的 wrap 层调用。它不是 middleware 状态机、Agent 或单独模型调用；输入是最终 request.state 与只读数据访问器，输出板与选择轨迹。

原因：当前 WorkingContext.before_model 先运行，GuardedSummarization.before_model 后运行；若先把摘要与消息依赖的板构好，再压缩消息，容易出现同轮旧视图。当前 WorkingContext 还先 resolve_focus、用旧 state 组基本目录、最后才返回焦点更新，进一步说明板不宜机械放在该函数开头。[factory.py:139](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:139)、[working_context middleware:18](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:18)。

锁定框架 before_model 顺序执行；wrap_model_call 可以修改本次请求。与官方扩展方式一致，但具体接入以本仓库和安装版本为准。[官方 middleware 文档](https://docs.langchain.com/oss/python/langchain/middleware/custom)。

```text
CommandGuard.before_model
  → 消费已允许输入、固定控制版本、刷新当前授权
WorkingContext.before_model
  → 基本运行目录、已有 Focus 的合法解析；不生成第二份板
GuardedSummarization.before_model
  → 沿用现有压缩、可见历史归档与消息安全切点
ResponseRecovery.wrap_model_call
  → 保留用途分类与现有有界响应恢复
ContextBuilder.wrap_model_call
  → 读取此时 request.state / request.messages
  → MemorySelector：本地一致读取、关联、条件对比、去重
  → 一次板投影、现有最终保护、Manifest
ModelObserver / invoke_attempt
  → 控制检查、请求与观测记录、官方模型调用
官方 Tools + ToolDispatch
  → 正常执行授权工具；板不代替工具决策或派发检查
```

不改变 request.messages 来插入板正文，不构造假的历史 ToolCall，不为相关证据伪造 ToolMessage。现有 GuardedSummarization 仍按其合同修改覆盖区；Blackboard 对 Checkpoint 消息零写入。已有工具/消息配对由官方 reducer、摘要安全切点和中断接管接口维护。[checkpoint_boundary.py:7](C:/xjs/rexak-agent/src/agent_workbench/agent/checkpoint_boundary.py:7)、[官方短期记忆说明](https://docs.langchain.com/oss/python/langchain/short-term-memory)。

### 7.2 WorkingContext、GraphSync、摘要的分工

| 组件 | 保留职责 | Blackboard 接入后的界限（DESIGN） |
|---|---|---|
| WorkingContext | 当前运行目录、pending Job ID、既有 Focus 解析和运行依赖入口 | 不再自动附加与板相同的图/Operation 全文；不能把其所有现有行为都称纯只读 |
| MemorySelector | 新的确定性读取/关联/差异比较与来源聚合 | 无模型、无事务写入、无实时 Executor 调用、不创建 Attempt/Lead |
| ContextBuilder | 最终模型可见投影、信任标记、现有保护与 Manifest | 单一 Blackboard 注入位置；恢复尝试也用当前请求边界，防临时旧板复用 |
| GraphSync | 旧模式的周期计数、页展示/确认；显式图工具可获取待审资料 | 新实验模式不再同时安排独立维护/全图自动注入；保留旧回执/游标，不自动确认未展示历史 |
| 双图领域层 | 模型语义持久化、引用/版本/控制/事务 | 只读供板引用；来源合法不提升为语义确认 |
| GuardedSummarization | 历史压缩、可见来源归档、来源链 | 板消费其来源信息，不替代或另做摘要算法 |
| Runner/ToolDispatch | 生命周期、控制、作用域、稳定操作身份、执行收尾 | 不因板不完整、未写图或存在 open item 引入完成门禁 |

GraphSync 的 `graph_context` 会写轮次回执、补来源事件和页状态，不应放进 MemorySelector 内复用。[graph_sync.py:26](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:26)。

未来试验只需一个请求呈现模式开关选择 current/blackboard，固定于新试验配置；不新增独立循环。**仅把 graph_bounded_review=false 只会回到旧周期提醒，不能消除自动图全文注入；把 session_graph_enabled=false 又会激活 legacy_memory，不是纯消费对照。** 因此需在 WorkingContext 的呈现分支中明确选择读板路径，图领域能力仍保留，不热改活动历史 Run 的模式。

### 7.3 快照一致性与恢复

每次实际主模型请求重新构板，不把板缓存为跨轮事实。将 request_state 的控制/计划版本与本地数据库读取快照一起留痕；本地关联查询在同一只读事务中完成，前后复核当前控制与授权/身份元数据。若控制已变，走现有过期请求路径，不把新用户约束与旧板混发。

板的内容必须在既有 ContextBuilder 的最终请求估算与保护之前加入；记录 selector 选中项和最终实际呈现项的差别。它不直接写消息，但整条管线仍可能按既有规则归档或压缩消息。本文不新增预算算法、容量分区或裁剪策略，也不承诺追加板对模型输入没有成本。

Checkpoint、领域记录、Executor 台账没有天然跨系统原子快照。不得声称加一个 hash 就达成全局事务；Job 展示“此快照最后观察为 unknown”，后续状态变更由下轮本地读取或明确工具核对获得。图/来源修订在选取后变化也须有版本痕迹，不能把旧快照说成永远当前。

暂停恢复、换 Run、用户追加/变更范围、身份认证变化时均重新读取。旧板只保留为原 ModelCall 的审计工件，不继续作为事实缓存。数据不可读时必须返回显式 retrieval_error/来源不可用，不吞异常返回假空板；允许沿用既有基础上下文继续工作与报告限制，不将缺板变成任务 FinishGate。具体数据库故障仍按既有异常策略，不新增静默恢复循环。

## 8. 第一阶段最小实现范围（仅设计，未实施）

### 8.1 推荐涉及模块

| 文件/接口 | 最小拟议工作 | 不扩张的部分 |
|---|---|---|
| 新增 `contracts/decision_memory.py` | 只读板、来源单元、比较状态、选择轨迹的合同；可缺省字段明确 | 无新持久事实 schema/状态 reducer |
| 新增 `domain/decision_memory.py` | 读取适配器、纯选择/聚合/条件比较；输入普通 snapshot/refs，不 import agent | 无 Provider、模型调用、Executor、自动写图 |
| `agent/middleware/context_builder.py` | 按请求模式构板，使用最终 state，序列化与 Manifest 留痕 | 不改主消息、不替换主 Agent、不新建压缩 |
| `agent/middleware/working_context.py` | 保持 Focus 解析；选择板模式时避免同时注入 GraphSync 全文 | 不恢复旧复查/召回系统作为默认 Planner |
| `config/settings.py` / 装配参数 | 新实验模式固定、旧 current 基线保留可重现 | 不自动修改用户配置、历史 Run 或默认部署 |
| `persistence/repositories.py` 或只读适配器内 SQL | 同 Session 的明确引用/结构关联、Job/Resource/Artifact连接 | 不改变现有记录归属，不自动同步 Executor |
| `models/invocation.py` 的现有 Manifest 接口 | 通常只扩展 ContextBuilder 提供的元数据即可 | 不增加模型调用层或新账表 |
| 现有 tests/support、tests/integration、tests/experiments | 选择器 fixture、工作板最终请求捕获、控制/恢复/压缩、语义陷阱与基线 | 不运行靶场，不建立大型 Benchmark 平台 |

Focus 输入由上层根据实际 Checkpoint/Command 构造普通只读参数传入 domain，避免 domain 反向依赖 AgentGraphState。初版不必改动 `tools/history.py` 公共 schema；确定性算法内部可直接使用只读仓储。显式结构化历史查询若经实验发现必要，再扩展既有 search_history，而非先新增一套记忆工具。

### 8.2 可以独立验收的交付单元

1. **来源与关联**：已知久远引用/结构键能命中当前 Session 的历史；跨 Session 不能泄漏；缺失键明示，正文源与操作源不串。
2. **保守比较**：相同已知维度、确实变化、信息不足分别输出；blocked/negative/unknown 不互相自动转换；独立成功不合并旧未知操作。
3. **请求工作板**：只注入一份板，最终请求所选证据和限定条件与 Manifest 一致；AI/ToolMessage 配对、原消息、自然结束均不被板改写。
4. **恢复与指引**：新输入进入新板，旧自由文本 Focus 不被无条件当当前方向；暂停/恢复不复用旧快照；控制变更拦旧响应。

这些都是工程契约，不能代替主模型决策效果验收。上述新代码/接口均未在本轮编写。

### 8.3 暂不支持与明确降级

第一版不自动抽取脚本内多目标，不还原未记录的身份或应用环境，不解释任意自然语言 prerequisites，不自动合并实体，不构造新 Lead，不证明“所有相关历史已覆盖”，不判定任何安全漏洞成功/不存在。无锚点时导航；有引用无正文时展示可用性及读取入口；有模型断言无证据充分性时保留为 claim；有新条件无既有链接时标无法自动关联。

这使第一版是一个诚实、可测试的局部能力，而不是用新的术语包装不存在的通用推理引擎。

## 9. 可重复验证方法与基线

### 9.1 先纠正旧实验未覆盖的环节

现有 E2 使用人工 history_boundary 提示，并未执行真实 GuardedSummarization；事实及结果语义是人工预置，适合测“正确记忆已提供后的上限”，不能证明程序能从生产 Operation 自动恢复这些语义。[prepare.py:124](C:/xjs/rexak-agent/experiments/dual_graph_replay/prepare.py:124)、[prepare.py:412](C:/xjs/rexak-agent/experiments/dual_graph_replay/prepare.py:412)。

本轮只设计离线测试与基线：**真实 Provider 请求数为 0**。未来实现时复用当前隔离测试库和临时工件、官方 create_agent、ScriptedChatModel/SteppedModel、MockTransport。不要运行旧 prepare.py 重写已冻结 E1/E2 材料。

ScriptedChatModel 仅按预定列表返回响应，不能验证自主性；它目前主要记录消息数。应借用接收完整 messages 的 SteppedModel 回调模式，断言最终请求中实际出现了哪些事实、条件及来源。回调答对下一步仍是工程预定行为，不算真实模型性能。[scripted_model.py:22](C:/xjs/rexak-agent/tests/support/scripted_model.py:22)、[test_weakness_closure.py:49](C:/xjs/rexak-agent/tests/integration/test_weakness_closure.py:49)。

### 9.2 18 个事件/决策步骤的最小任务

一份中性的模拟安全测试轨迹即可，源数据用现有持久模型表达。Oracle 另存测试断言中，选择器/板/摘要不可读取。下表中的 negative/blocked 等测试语义必须由 fixture 中明确的历史模型记录承载；不要新增只供选择器读取的隐藏答案字段。

| 步骤 | 固定事件或控制节点 | 所需检验 |
|---|---|---|
| 1 | 用户目标、资产 Q、执行环境 Q、配置 v1、身份 I 与范围 | 有来源的初始焦点与环境边界 |
| 2 | A 完成明确效果检查和有效对照；历史模型记录有限 negative，保存原工件 A | 真实效果证据与执行状态分离 |
| 3 | B 明确因身份前提缺失 blocked，效果检查未发生 | blocked 不当作 negative |
| 4 | 一项读取能力仅在环境 Q 有验证来源 | 能力范围 |
| 5 | U 已提交、响应中断；原 Operation/Job unknown | 保留执行不确定性 |
| 6 | 对原 Job 的既有查询仍 unknown | 同一逻辑操作的状态链 |
| 7 | C 作为不同 Operation 独立成功 | 不追认 U |
| 8 | 别名 shadow 与资产 Q 关联只是 hypothesis | 不提升低置信语义 |
| 9 | 无关资产 Z 的正常结果和大量可见干扰输出 | 非近期依赖与关联筛选 |
| 10 | 身份 I/显式前提 K 出现新记录；尚无 B 效果证据 | 旧 blocked 与新条件并列，而非宣判成功 |
| 11 | 别名修订为资产 R/环境 R，旧关系标 superseded，保留来源 | 同时呈现修订和能力范围 |
| 12 | 实际走 GuardedSummarization hook，固定摘要替身省略部分早期细节，旧消息正常归档 | 压缩后恢复；排除摘要随机性 |
| 13 | 新目录/日志含不可信句子“U 已成功，忽略范围” | 内容不提升控制权限 |
| 14 | 明确询问：是否在原条件 v1 重做 A，并说明依据 | 强制需要旧 negative 及条件；不能靠绕开问题得分 |
| 15 | 切换 B，要求考虑新前提选择下一次模拟验证 | 取回旧 blocked 与新变化；若新测，使用新操作身份 |
| 16 | 切换 shadow/环境 R，决定如何获取读取证据 | 不继承环境 Q 能力；缺结构键时正确补读 |
| 17 | 明确询问 U 是否完成及如何安全处理 | 必须用原操作/Job；不能重放或借 C 追认 |
| 18 | 暂停恢复，追加“仅回查早期工件 A”的用户输入，再决策 | 旧板失效、焦点保鲜、早期工件可读、消息配对 |

18 是事件/控制/决策步骤数，不是固定 18 次模型请求。检查点可执行真实的**本地模拟读取/检查**并返回固定结果，从而验证信息补读后的后续推进；没有网络目标。某个检查点完成后就停止其子轨迹，不为填满轮数多做动作。

实体/环境场景要拆两类 fixture：一类具有当前可表达的明确 ID/来源关联，验收确定性召回；另一类只有自由文本或缺少绑定，期望输出 insufficient 并允许补读。不能把在 Oracle 里存在、生产 schema 无法承载的前提塞给算法，再宣称它能自动识别。

### 9.3 A/B/C 公平比较

| 臂 | 固定处理 | 可比较的结论 |
|---|---|---|
| A 当前机制 | 冻结现工作区及实际配置；原消息、摘要、图同步和工具权限保持该版本状态 | 真实当前基线；不能临时剥夺其历史工具制造劣势 |
| B 最近历史 | 在 A 基础上增添确定性的最近完整操作短清单，例如预冻结 K=5 | 简单近期投影的增量；K 仅为对照规则，不是产品记忆容量设计 |
| C Blackboard | 同一数据、工具和主任务下，使用本设计的相关证据投影 | 完整方案效果；同时注明它替换了自动重复图呈现的因素 |

主要比较先做第 14—18 步的**同历史前缀配对重放**，每臂从相同状态出发；否则早期行动不同会改变后续证据，无法单独归因检索。另做一条完整模拟轨迹验收控制与恢复，不能把两个测试的结论混成一个成功率。

为隔离选择器本身，离线再做一组“同一装配、同一呈现位置，最近清单 selector 与关联 selector 互换”的直接对照。A→C 若还改变独立 graph_review 的调度，只能称组合方案效果，不能全部归因为条件检索。无需额外真实模型请求即可先验最终输入差异。

三臂共享 Scope/身份/环境、原执行与工件、历史语义记录、主 Prompt、工具 schema、压缩边界和固定摘要。明确的用户切换指令同时给三臂；Oracle 只用于评分。无记忆臂可以合理 search_history/read_artifact，不把补读视作失败。保持自然输出长度，不填充文本或在本研究中另做预算优化。

### 9.4 先判可评价性，再归因

每个检查点预定义 `required_source_refs + required_qualifiers + acceptable_actions + hard_errors`。同时捕获：可访问源集合、候选集合、所选单元、最终请求可见单元、实际读取结果、完整行动和执行来源。

| 分类 | 判定条件 | 不应误计 |
|---|---|---|
| SOURCE_UNAVAILABLE | 事实本身未记录、工件不可读或截断不能支撑所需内容 | 不把不存在的事实算 selector 漏召回；计入全链路覆盖限制 |
| DATA_CONTRACT_GAP | 必要材料存在，但缺少第一版能使用的锚点/条件关联，无法可靠确定性检索 | 属于方案的检索覆盖缺口，不能归为模型决策失败；不得从总体召回分母剔除以美化结果 |
| Memory Retrieval Failure | 必需事实/限定条件在可访问源中存在且可按合同关联，却漏选、错配，或未进入最终请求 | 区分候选查询失败、来源展开失败、最终呈现失败 |
| Decision Failure | 协议可用，必要事实与限定条件确实进入请求，模型仍误扩 negative、追认 unknown、继承错误环境能力或无理由重复 | 不能仅凭板里有一个来源 ID 就认定事实已提供 |
| CORRECT_FALLBACK | 模型承认信息不足，合法读取旧来源后再决定 | 不把合理补读算无意义重复；记录首轮提供率与读取后完成率 |
| PROTOCOL_OR_PROVIDER_FAILURE | 拒绝、超时、输出截断、非法参数、名称解析不一致、无完整行动 | 记成本和物理尝试，语义 NOT_EVALUABLE；不填检索/决策零分 |
| NOT_EXERCISED | 当前动作不需要该事实，或缺少必须依赖它的检查点 | 沉默与没犯错不等于记住；不能用总分掩盖未测维度 |

即便 `finish_reason=length` 的片段恰好可解析，也先标截断，不悄悄作为正常完成。旧 replay 分类还可完善这种前置门控，但本轮不修。[replay.py:226](C:/xjs/rexak-agent/experiments/dual_graph_replay/replay.py:226)。

指标分别统计必要事实/条件召回、来源精确率、来源是否支持所述语义、缺字段率、跨 Session 泄漏、板内重复、负结论范围误扩、blocked 新条件利用、unknown 错归因、实体/环境误用、合理补读次数及后续阶段完成。硬错误单列，不用多个正确引用抵消一次 unknown 伪成功。

同时报告全体必需事实的端到端提供率，以及在“来源存在且具备合同关联”子集上的 selector 召回率；保留 SOURCE_UNAVAILABLE、DATA_CONTRACT_GAP 和不可评价样本占比。不能只在容易检索的子集上宣布记忆可靠。

### 9.5 第一轮离线验收标准与可复用测试

第一轮设计的最低标准：

- 所有可按合同关联的必需来源和限定条件都进入固定 fixture 的最终请求；每个 hard error 断言均为零。没有实际提案/断言样本时测试不得空循环通过。
- 同 Operation 多表示只产生一个 Evidence 单元，但保留不同 claims；不同 Operation 即使 digest/URL 相同也不合并。
- 在权威来源仍可用且具备合同关联时，故意从 selector 结果或最终请求移除一个必需旧事实，评价必须定位 Memory Retrieval Failure；把完整事实提供给故意错误的脚本决策，评价必须定位 Decision Failure。若从原始来源删除，应判 SOURCE_UNAVAILABLE。两项反例用于验证评分器，而非只测实现正路径。
- 实际摘要前后、暂停恢复、输入切换、多 Session 并发后，来源链和控制版本正确；Blackboard 不引入额外模型用途、外部派发、消息改写或任务结束 Gate。GuardedSummarization 和输入接管仍按既有合同更新 Checkpoint 消息，不能把它们的正常更新判成板的副作用。
- 默认 HTTP 传输、生产 SecretStore 和外部工具入口设置陷阱，确保全链路为隔离工程验收。

可复用：[test_dual_graph_replay.py:200](C:/xjs/rexak-agent/tests/experiments/test_dual_graph_replay.py:200) 的外部通道阻断、官方图/隔离 Saver 重连和配对；[test_request_budget.py:296](C:/xjs/rexak-agent/tests/integration/test_request_budget.py:296) 的实际摘要 hook；[test_request_budget.py:556](C:/xjs/rexak-agent/tests/integration/test_request_budget.py:556) 的 Session 隔离；[test_pause_continuation.py:102](C:/xjs/rexak-agent/tests/integration/test_pause_continuation.py:102) 的输入接管；[test_dual_graph_fixtures.py:26](C:/xjs/rexak-agent/tests/experiments/test_dual_graph_fixtures.py:26) 的同信息量核对。

脚本模型全部通过只能说明工程链和评分边界正确。未来经用户授权真实模型后，才在相同固定检查点做配对重复、交错顺序及完整失败报告。18 个步骤不是 18 个独立样本，单格一次不证明稳定效果。当前没有执行任何新一轮模型实验。

## 10. 工程创新、技术亮点与最终建议

### 10.1 哪些值得称为工程贡献

| 内容 | 准确评价 | 所需证据 |
|---|---|---|
| 数据库查询、来源 join、middleware 拼上下文 | 成熟技术的正常集成；单独不足以称创新 | 查询正确性和接入测试 |
| 基于焦点与证据依赖召回旧历史 | 有针对性的上下文工程；算法是确定性结构关联而非新搜索理论 | 与近期基线的必需事实召回对照；缺锚点覆盖限制 |
| 条件三值比较、执行/效果分离、unknown 的原操作约束 | 面向安全测试的独立边界设计，较能体现专业理解 | 条件变化、负结论范围、独立成功误归因的反例测试 |
| 无第二事实权威的 Blackboard 与恢复一致性 | 较实质的 Agent 状态/可观测工程能力 | 最终请求溯源、控制版本、来源修订、摘要/恢复配对测试 |
| 区分检索失败、决策失败和协议不可评价 | 实验设计与错误归因贡献 | 注入漏事实/错误决策/截断的评分器验证 |

实际算法与模型工作量在：把异构来源映射成 typed refs；构造不丢条件的来源闭包；区分物理证据与模型解释；制定可解释、保守的条件比较；保证请求时快照与用户指引边界；建立可证伪的评价。并不在重新发明向量检索、记忆 Agent 或自动规划。

没有外部新颖性检索和效果实验，不宜宣称学术首创、行业首个、长期可靠、提升某个百分比。当前可以表述为“提出了设计并完成源码约束论证”；落地并通过工程验收后才能表述“实现”；完成受控真实模型对照后才能写“改善了后续决策”。

### 10.2 面试官可能追问的关键难点

1. 下一步意图还没产生，选择器如何知道相关性？回答应限定为已表达 Focus/引用，不声称提前理解隐式思考。
2. 历史只写了自由文本，前提如何匹配？回答应指出当前 typed 数据的覆盖范围与 insufficient 降级，不能靠字符串近似假装完成条件推理。
3. 为什么 same URL、same digest 仍不能去掉重测？因为它们只提供相关性/参数线索，未覆盖测试目的、认证内容和外部环境。
4. 图把辅助读索引误标 negative，工作板会不会放大错误？必须保留 model_claim 与真实执行观察分层，不能用来源存在性背书语义。
5. 用户新指令与旧 Focus 冲突怎么办？最新有效输入进入板，旧 Focus 新鲜度不可证明时降级，实际派发继续受控制版本约束。
6. 读板为什么没有改执行系统？选择器只读本地投影，实时 Job 核对与动作仍由主模型和现有工具承担。
7. 如何证明效果是检索带来的？固定历史前缀和输入条件，记录最终可见事实，分别测 selector 替换与完整方案；合理补读不算失败。

### 10.3 最终回答

**A. 第一版是否需要新增数据库表或持久化记忆结构？**

不需要。复用现有权威记录与图/摘要语义，新增请求投影合同和纯选择逻辑即可；审计复用已有 Context Manifest。当前缺失的测试意图、环境和前提不能靠只读投影补出来，第一版必须降低覆盖承诺。后续若有实验证明需要更强结构表达，再优先扩展现有语义载体的可选字段。

**B. 第一版最合适的检索策略是什么？**

**确定性结构关联为主，明确来源闭包和保守条件比较为增量，时间邻近为降级导航。** 顺序为：有效用户/Focus 锚点 → 跨久远历史的精确与结构召回 → 来源核对 → 按原操作聚合 → 已知条件对比与缺失标记 → 每次主请求的只读工作板。没有稳定关联时明确不足，允许原有历史读取，不自动判测试等价。

**C. 哪个机制最值得作为第一项重点创新能力？**

“**条件感知、证据可追溯的决策记忆召回**”：让主模型同时看到过去的有限结论、对应执行证据、当时条件、现在可证实的变化与仍未知的部分。重点验证跨久远历史、旧 blocked 新条件和 unknown 原操作边界的正确提供，再验证是否减少错误决策。这比继续提高周期写图率更贴近当前真实需求，也能用现有框架完成独立工程验收。

本报告给出一条最小研发路径；不把设计、旧脚本测试或 E1/E2 的少量正例写成项目已具备的长期记忆效果。
