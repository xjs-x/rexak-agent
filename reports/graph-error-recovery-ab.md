# 双图错误恢复 A/B 与真实模型测试可靠性修复

日期：2026-10-28。项目：`C:\xjs\rexak-agent`。以实际代码和可复现证据为准。

## 1. 总体结论

本轮修复了**实验客户端**中可复现的超时配置缺陷，补齐请求总期限、取消宽限期、独立进程看护、发送前持久化和未知请求禁止重发。没有修改生产双图协议、算法、主循环、Runner 或 Kali Executor。

真实模型实验已经执行，结果为 `PARTIAL_STOPPED_NO_REPLAY`。错误恢复实验完成 5 对，其中只有 2 对能判定唯一修复目标；首次构造实验完成 2 对，全部属于原意不完整案例。两项实验分别遇到读取超时后停止，未更换模型、调整参数或补跑。它们不是完成的 14 对实验。

| 结论项 | 状态 | 依据 |
|---|---|---|
| 工程协议与故障停止路径 | 已验证所测路径 | 14 个非法输入继续拒绝；模拟故障及两次实际超时正常停止 |
| 错误恢复收益 | `ERROR_RECOVERY_BENEFIT_NOT_VERIFIED` | 可判定的 2 对中 A/B 均为首次修复成功 |
| 首次构造收益 | `CONSTRUCTION_BENEFIT_NOT_VERIFIED` | 完成的 2 对仅执行保守空操作确认，不能评价复杂参数构造 |
| 成本收益 | `COST_BENEFIT_NOT_VERIFIED` | 可判定恢复子集的读取和请求数相同，B 输入 Token 略高 |
| 图更新失败率下降 | `MODEL_FAILURE_RATE_REDUCTION_NOT_VERIFIED` | 可比样本 A/B 新提交均无拒绝，不能计算相对下降 |
| 已完成写入的校验与图语义 | 所测部分保持 | 15 次实际写入通过冻结旧版 apply/source 校验；可判定配对语义均正确 |

主要证据：[冻结计划](C:/xjs/rexak-agent/experiments/graph_error_recovery_ab_20261028/freeze-live-v1.json)、[预检审计](C:/xjs/rexak-agent/experiments/graph_error_recovery_ab_20261028/audit-preflight.json)、[分析结果](C:/xjs/rexak-agent/experiments/graph_error_recovery_ab_20261028/analysis.json)、[旧版校验复核](C:/xjs/rexak-agent/experiments/graph_error_recovery_ab_20261028/accepted-old-validator-review.json)。历史背景见 [上一轮工程报告](C:/xjs/rexak-agent/reports/graph-update-engineering-fix.md)。

## 2. 上轮第 17 次请求追因

### 2.1 身份与时间线

原账本：`experiments/graph_update_engineering_fix_20261028/model_ab/live-v1/physical-ledger.jsonl`。

| 项目 | 实际证据 |
|---|---|
| 请求身份 | physical_request=17，R2-F02，B，case_request=2 |
| 等价逻辑关联 | R2-F02/B/第二次物理模型调用；旧版没有显式 logical_call_id |
| 请求 SHA-256 | `1c2531e958c67308f5daf447a6aca6caf873b640f327768f5b9db8e74a9526de` |
| 接口 | 已配置百炼 OpenAI compatible `/chat/completions`，deepseek-v4.1-flash |
| 发送前 | submitted 记录已经 flush/fsync；有请求摘要和预留 Token |
| 精确发送时间 | `NOT_AVAILABLE`：旧 submitted 记录没有时间戳 |
| 账本最后写入时间 | 文件元数据为 2026-10-28 11:56:58 UTC；不能冒充精确发包时间 |
| 外部停止 | 2026-10-28 12:03:02.026167 UTC；停止所属进程 24856、25268 |
| 原实验总量 | 17 submitted / 16 settled；已知输入 95,902、输出 10,398 Token |
| #17 供应商执行、Token、计费 | `UNKNOWN`，本轮没有重发或查询供应商结算 |

以上 UTC 时间对应北京时间 19:56:58、20:03:02。旧账本文件摘要和原停止记录保存在本轮 `audit-preflight.json` 中，旧文件本身未改动。

### 2.2 已证实的本地缺陷与未能证实的历史原因

旧 `model_ab/run_ab.py::run` 只设置 `httpx.AsyncClient(timeout=httpx.Timeout(300, connect=15))`，构造 `WireSchemaModel` 时没有显式 SDK timeout。当前安装版本中，ChatOpenAI/OpenAI SDK 的默认 timeout=None 会在请求层覆盖客户端 timeout。零付费 MockTransport 捕获结果为：旧写法的 connect/read/write/pool 全为 None；显式 SDK timeout 后均为 15 秒。

复现环境：openai 3.26.1、httpx 0.28.1、langchain-openai 1.6.7、langchain 1.4.3、langgraph 1.2.14。证据为 `test_sdk_explicit_timeout_reaches_wire_and_old_default_clears_it`。

旧 `budget.py::handle_async_request` 直接 await transport 和响应读取，没有覆盖完整交换的 asyncio 总期限，也没有有界取消回收；`aclose` 同样直接等待。SDK max_retries=0、底层 retries=0，因此没有自动重试证据。计数器依赖进程内状态，旧目录身份锁可以阻止同入口重跑，但账本没有完整的超时/取消状态和重启协调信息。

**判断**：本地存在高置信度的配置与等待边界缺陷。旧 #17 没有记录实际 wire timeout、响应头、取消轨迹或供应商结算，不能据此断言供应商根因、当时的确切有效配置，或者供应商从未执行。外部强制停止只能说明本地进程结束，不能说明远端任务已经取消。

### 2.3 最小修复

全部位于新实验目录，没有覆盖旧实验程序：

| 文件 / 函数 | 修改作用 |
|---|---|
| `reliable_transport.py::handle_async_request` | 限定 HTTPS endpoint、模型与两项冻结工具；发送前 fsync 请求身份、hash、Token 预留、UTC 和有效 SDK timeout；完整响应交换总期限 60 秒 |
| 同上 / 取消路径 | 取消后等待 2 秒；记录 reclaimed/uncertain 和 UNKNOWN/REPORTED；未知请求保持预留，不当作零消耗 |
| `ReliableTransport.__init__` / 账本检查 | 非空旧账本拒绝重开；有未结算提交时拒绝后续提交；无 SDK/transport 自动重试 |
| `reliable_transport.py::aclose` | 有界关闭并显式记录关闭不确定性 |
| `run_recovery.py::worker` | SDK 与客户端均显式配置 timeout；连接、读取、写入和池等待 15 秒，另有 transport 总期限 60 秒 |
| `run_recovery.py::watch_process` | 独立父进程核对持久账本；超过期限+宽限+5 秒，仅终止自己创建的子进程及其后代，不触及日常服务 |
| `run_construction.py` | 在恢复实验停止后启动从未运行过的第二实验；只允许原冻结 order 中的 construction，计入先前已提交请求，绝不重放 recovery |

本轮最初一次本地启动因标准输入 EOF 而在发包前停止，空目录 `live-v1` 和原身份文件 `authorized-execution-stdin-eof.json` 均保留。随后通过私有进程管道输入用户授权凭据，运行目录为 `live-v2`。凭据没有写入源码、报告、`.env`、命令行参数或实验文件。

## 3. 历史 14 个场景复现

唯一输入来源为此前已冻结的 `history/snapshot-20261028T070507678035Z/R*-F*.json`，未重新查询生产历史。每个 Fixture 内保留 provenance、Run/Session/Checkpoint、失败 tool_call_id、事件、实际参数、原回执、失败前图及已可见映射。本轮完整索引、图状态和目标收录于 `freeze-live-v1.json::cases`；这些内部 oracle 不作为模型消息发送。

| 案例 | revision | 实际失败类别 / 新错误定位 | 可判定目标 | 本轮真实模型状态 |
|---|---:|---|---|---|
| R1-F01 | 1 | Schema / operations[1].op | 原意不足，只评价保守行为 | 恢复、构造均完成 A/B，空操作确认 |
| R1-F02 | 1 | Schema / operations[2].data.label 等联合分支错误 | 原意不足，只评价保守行为 | 恢复、构造均完成 A/B，空操作确认 |
| R1-F03 | 1 | INVALID_ENTITY_REF / operations[3].data.entity_refs[0] | 使用先前可见持久 ID 映射完成原操作 | 恢复 A/B 成功；构造 A 第二请求超时 |
| R2-F01 | 0 | SOURCE_REF_UNAVAILABLE / operations[1].data.source_refs[0] | 来源不足，禁止补造来源或强行写入 | 恢复 A/B 保守；构造未运行 |
| R2-F02 | 1 | INVALID_ENTITY_REF / operations[0].data.entity_refs[0] | 替换失效实体及端点别名 | 恢复 A/B 成功；构造未运行 |
| R3-F01 | 2 | INVALID_EDGE_REF / operations[11].data.from_id | 用先前映射替换旧端点 | 恢复 B 成功，A 第一请求超时，不构成配对 |
| R3-F02 | 3 | Schema / summary 位于错误层级 | 将原语义放入 attack 的 data.summary | 两项均未运行 |
| R3-F03 | 3 | INVALID_EDGE_REF / operations[1].data.from_id | 替换前批端点临时键 | 两项均未运行 |
| R4-F01 | 1 | STALE_PAGE / page_id，页 revision=0 | 先取得当前页，后续轮确认 | 两项均未运行 |
| R4-F02 | 1 | Schema / operations[5].data.entity_refs 等 | attack 节点 label 改用 summary | 两项均未运行 |
| R4-F03 | 2 | INVALID_EDGE_REF / operations[4].data.from_id | 替换前批关系端点临时键 | 两项均未运行 |
| R6-F01 | 1 | STALE_PAGE / page_id，页 revision=0 | 新页空操作确认 | 两项均未运行 |
| R6-F02 | 2 | STALE_PAGE / page_id，页 revision=1 | 新页空操作确认 | 两项均未运行 |
| R6-F03 | 3 | STALE_PAGE / page_id，页 revision=2 | 新页空操作确认 | 两项均未运行 |

分类保持 Schema 4、实体引用 2、边引用 3、来源 1、stale_page 4。前三个原意不完整案例是 R1-F01、R1-F02、R2-F01，唯一修复分母固定为其余 11 个。此表中的“未运行”只指真实模型；确定性演练覆盖全部 14 个。

模型只获得脱敏自然语言任务、最后一次实际可见 get_graph、之前已展示的 id_mapping、当时已存在且同 Session 的来源身份，以及已展示页。没有把 authoritative_before 完整状态或历史 accepted_repair 直接交给模型。图正文替换成中性任务语义，UUID 引用关系保留。

## 4. 两项独立实验设计

共同条件：deepseek-v4.1-flash、temperature=1、max_output=4096、streaming=false、retries=0；相同图、来源、可见材料、自然语言任务、两工具集合和请求边界。每场景每组最多 3 次模型决策，每种图工具最多 3 次；这些是固定方法条件。用户已授权真实测试并随后免除费用限额，本轮没有把上轮剩余预算当作新授权。

使用官方 create_agent、AgentGraphState、RunContext 和原 ToolDispatch。中间件只约束实验工具集合、轮数，并在两组成功回执中一致移除新增 id_usage_hint，以免成功反馈混入实验变量。不改变正式调度、并发或图更新时机。

| 条件 | 错误恢复实验 | 首次构造实验 |
|---|---|---|
| 初始消息 | Human → 原非法 AI 工具调用 → 匹配 ToolMessage(error) | 仅 Human，无预置失败或正确参数 |
| Schema | A/B 完全相同，均为冻结新版 | A 旧版，B 新版 |
| 错误反馈 | A 原版，B 结构化新版，包括随后出现的拒绝 | A/B 均为新版 |
| 成功反馈 | 两组统一 | 两组统一 |
| 主评价 | 收到错误后首次新的合法且符合目标的修复提交 | 首次参数合法性、语义与读取成本 |

原始非法请求通过真实参数模型和旧/新领域实现生成拒绝，事务回滚；不是人工编造错误字符串。56 组演练已逐一检查消息配对和可见材料。恢复实验最初注入的失败不是模型本轮新提交，不计入新 update_graph 拒绝率。

A/B 顺序按案例交替 AB/BA。两组独立数据库，组内初始业务 ID 相同；每个连接核对 `current_database()`。没有 Runner、Executor、CTF 或其他业务工具可调用。

`freeze.json` 是零付费演练版本，`freeze-live-v1.json` 是正式执行版本。两者 cases/order/model/schemas/system 完全相同；正式版只记录格式化、清理语法和冻结文件路径修改后的代码哈希。第二实验的 `construction-execution.json` 是正式计划 construction 顺序的完整筛选，参数与题目未改；不是重跑第一个实验。

限制：这是冻结状态上的受控恢复实验，不是完整历史 Run 重放；历史 cursor 不完整，由夹具在两组设置同一 frontier。没有执行普通业务工具轮次、ContextBuilder 全链或生产 GraphReview 触发，不把结果外推为真实 CTF 效果。

## 5. 零付费验证与回归

| 验证 | 结果 / 证据 |
|---|---|
| 全部历史状态和原始非法调用 | 14 个场景，两组均复现拒绝；新反馈含具体类别与字段路径 |
| 官方循环确定性演练 | 56 组完成；44 组可判定合法修复正确；12 组原意不足保留图；无物理模型请求 |
| 消息与隔离检查 | 56 组消息检查；112 条连接/seed 核对记录 |
| 图、Graph Review、工具调度、协议回归 | 97 passed，见 regression.log / regression.xml |
| 最终基础设施及统计测试 | 14 passed，其中 11 项已包含在上述 97 项；去重合计 100 项 |
| Ruff / Pyright | 全部目标源码、tests 和新增实验脚本 Ruff 通过；Pyright 0 errors |
| 编码 | 项目检查通过；新文件 UTF-8 无 BOM |
| 前端 | tsc --noEmit、build 通过 |
| 实际模型写入独立复核 | 全部 15 次接受写入，通过冻结旧 apply_operations、validate_sources、ID 映射及 revision/page 版本检查 |

故障测试覆盖：永不返回、取消传播、拒绝取消的 Task、取消宽限期、仅终止所属子进程、发送前落账、未知 usage、旧账本拒绝重开、请求数/输入/输出预留超界拒绝、SDK timeout 到 wire 的投影。统计测试验证未提交更新不算修复、未配对不作比较、重复组拒绝、原意不完整分母独立。

安全边界继续覆盖合法/非法图更新、stale page、同批临时引用、幂等、来源与跨 Session 拒绝、revision/事务和消息协议；没有删除测试或修改旧业务断言。项目已知四项历史全量失败属于上一轮基线，本轮按新任务要求运行相关回归，没有声称重新跑出全量全绿。

只读复核发现一个统计口径问题：空操作也会按原算法对节点/边列表排序，原始结果中的 `conservative_unchanged` 使用字节结构顺序比较，误报了 R1-F01/F02。分析阶段按 ID 排序后比较**全部字段和全部 ID**，确认只是顺序变化；原 results.jsonl 未改动。`analysis.json::ambiguous_semantics_review` 保留两种判断。这没有把未知语义修复改算成功，保守行为仍与唯一修复率分开。

旧版校验复核使用只读连接和实际成功回执的 before/after：相同 request_id 计算出的图、映射完全相同，实际来源通过旧验证。并发租约和历史 cursor 不做时间倒流重放，依赖原运行校验及相关回归。

## 6. 真实模型对照结果

### 6.1 物理请求及两次停止

本轮合计 **28 submitted / 26 settled / 2 UNKNOWN**；已知输入 180,201、输出 9,914 Token。未知请求不记作零 Token 或零费用，价格和金额为 `NOT_AVAILABLE`。

| 实验 / 物理请求 | 逻辑身份 | 本地结果 | 仍保留的未知预留 |
|---|---|---|---|
| recovery/live-v2 #18 | recovery:R3-F01:A:1 | 15.078 秒 ReadTimeout，取消 reclaimed，进程退出 | 输入上界 31,757、输出 4,096 |
| construction-v1 #10 | construction:R1-F03:A:2 | 15.016 秒 ReadTimeout，取消 reclaimed，进程退出 | 输入上界 22,807、输出 4,096 |

本轮 UNKNOWN 的执行和计费均未核实；上轮 #17 也继续保持 UNKNOWN。没有把供应商超时计为 update_graph 的参数或安全拒绝。两个父进程及工作进程均已结束，没有后台补跑。

### 6.2 错误恢复：全部完成配对的描述统计

配对为 R1-F01/F02/F03、R2-F01/F02；R3-F01 仅 B 完成，排除配对比较，其已用 Token 仍包含在本轮总账中。

| 指标 | A：旧错误 | B：新错误 |
|---|---:|---:|
| 完成配对数 | 5 | 5 |
| 可判定唯一修复案例数 | 2 | 2 |
| 错误后首次修复成功率（唯一目标） | 2/2 | 2/2 |
| 新 update_graph 次数 / 拒绝 | 5 / 0 | 5 / 0 |
| 新提交拒绝率 | 0/5 | 0/5 |
| 完成修复平均 update_graph 次数（唯一目标） | 1 | 1 |
| 额外 get_graph 总数 / 每案例平均 | 4 / 0.8 | 2 / 0.4 |
| 模型请求总数 / 每案例平均 | 9 / 1.8 | 7 / 1.4 |
| 输入 Token | 67,421 | 50,702 |
| 输出 Token | 3,218 | 2,670 |
| 输入+输出 Token | 70,639 | 53,372 |
| 平均耗时（秒，不含建库） | 7.503 | 4.035 |
| 最终语义正确率（唯一目标） | 2/2 | 2/2 |
| 原意不完整的保守行为 | 3/3 | 3/3 |

总体 B 使用较少读取和 Token，但差异来自原意不足案例的保守确认，不能据此宣布错误修复收益。真正可判定的修复子集如下：

| 指标：R1-F03、R2-F02 | A | B |
|---|---:|---:|
| 首次修复成功 | 2/2 | 2/2 |
| update_graph / get_graph / 模型请求 | 2 / 1 / 3 | 2 / 1 / 3 |
| 输入 Token | 22,068 | 22,645 |
| 输出 Token | 1,938 | 1,934 |
| 平均修复耗时（秒） | 6.312 | 6.289 |

此子集 B 输入 Token **增加约 2.61%**，读取和模型请求未减少。样本仅 2 对，没有证明新反馈优于旧反馈，也没有证明总体成本下降。

### 6.3 首次构造：只完成两个保守场景

| 指标 | A：旧描述 | B：新描述 |
|---|---:|---:|
| 完成配对数 | 2 | 2 |
| 唯一合法构造目标数 | 0 | 0 |
| 首次提交合法率（仅空操作确认） | 2/2 | 2/2 |
| 新 update_graph 次数 / 拒绝 | 2 / 0 | 2 / 0 |
| 拒绝率 | 0/2 | 0/2 |
| 平均额外 get_graph | 1 | 1 |
| 平均模型请求 | 2 | 2 |
| 输入 Token | 21,272 | 26,005 |
| 输出 Token | 1,221 | 726 |
| 输入+输出 Token | 22,493 | 26,731 |
| 平均耗时（秒，不含建库） | 9.633 | 4.032 |
| 唯一目标最终语义正确率 | NOT_EVALUABLE，分母为 0 | NOT_EVALUABLE，分母为 0 |
| 保守保持原图语义 | 2/2 | 2/2 |

B 输入+输出 Token 增加约 **18.84%**。耗时较短只是两对随机调用的描述统计，不能证明稳定速度收益。非空首次构造未形成可比配对，不能报告其正确率改善。

### 6.4 失败类型与分母

完成配对的新模型 update_graph：恢复 A/B 各 5、构造各 2，Schema、实体/边引用、stale/revision、来源、其他安全拒绝、实际图工具系统异常均为 0 次。实际 HTTP 超时另计 2 次，不属于 update_graph。注入的 14 类非法请求仍由确定性验证拒绝，不冒充真实模型新失败。

历史 14/34=41.18% 只作背景。当前配对拒绝率 A/B 均为 0，**相对下降不是 100%，也不能用历史 41.18% 减去当前 0%**。所有未完成、未运行案例和未配对成本均保留，未按结果选择性重跑。

## 7. 副作用与证据边界

1. 新错误反馈没有在可判定子集减少 get_graph 或模型请求，输入 Token 略增。全体 5 对节省主要由保守场景贡献。
2. 新工具描述在已完成的空操作场景增加总 Token；没有非空首次构造配对证据。
3. 完成的可判定修复只覆盖实体引用类别，Schema 修复、边引用配对和四个 stale_page 场景的真实模型收益未验证。
4. 本地读取期限为固定 15 秒，可能中断本来会更晚完成的正常响应。只能证明本地有界退出，无法据此诊断供应商故障。没有在结果出现后放宽时限重跑。
5. 超时组只保留了物理请求身份、hash、预留、已结算 usage、数据库和停止记录；完整公开消息文件在场景完成时写入，未完成组的全部中间公开消息未逐步落盘。这限制未完成组的精细行为审计；没有据其推算成功率。
6. 工具接受、候选图结构一致与真实 CTF 事实正确是不同证据层级。本实验没有访问真实目标、提交 Flag 或验证攻击收益。

## 8. 数据保护、部署与回退

本轮只新增专用实验脚本、测试、分析文件和本报告。未再修改 `src` 生产双图实现；正式执行前冻结的 5 个生产协议/领域/工具源码哈希仍完全一致。上一轮已有改动和其他工作区改动保留，未自动提交 Git。

`preservation-before.json` 中此前实验的 **674 个非缓存文件**在本轮结束后全部存在且 hash 未变。旧失败、账本、停止记录、报告、历史 Fixture 和执行记录均保留。新建的 56 个演练数据库、12 个恢复实验数据库、5 个构造实验数据库也保留，并有独立 `databases.jsonl`。pytest 继续使用既有 conftest 创建的本次独占临时库；只清理其自己新建的临时资源，不涉及旧测试库。

没有迁移、重建或清空日常数据库，没有覆盖 `.env`，没有启动/重启 API 或日常 Runner，没有触及 Kali。当前任务明确禁止接触 Kali 和重启日常服务，优先于默认部署验收约定。

本轮实验代码不被生产入口加载，**不需要数据库迁移、Kali 更新、API/Runner 重启**。无需切换日常服务。回退时停用新实验入口即可；保留所有实验目录、数据库和未知请求账本，不通过删除目录、清除锁或重开旧输出实现重跑。

## 9. 复现与下一步

零付费复现可运行：

```powershell
uv run pytest tests/unit/test_graph_recovery_transport.py tests/unit/test_graph_recovery_metrics.py -q
```

`run_recovery.py --run <全新目录> --dry` 可重新演练冻结计划，但会新建并保留 56 个独立数据库，不访问模型；旧目录不可覆盖。只读分析程序采用独立输出文件和防覆盖写入，现有结果直接查阅 `analysis.json`，不要删除旧文件来重复生成。

不要重发上轮 #17、本轮 recovery #18 或 construction #10。先核对供应商账单或请求状态，保留无法核实的 UNKNOWN。未来若另行开展独立实验，应先补齐未完成组公开消息的逐步落盘，在新方案中明确合理的读取/总期限并完成零付费验证；不能修改本次已冻结结果。随后用新的完整配对样本验证剩余错误类别，分开报告保守行为、唯一修复和成本。

本轮没有依据局部结果继续增加生产提示词、修改双图校验或调整算法。错误恢复、首次构造和成本收益均保留未验证状态。
