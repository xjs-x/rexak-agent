# Decision Memory v1：长期任务离线评测

日期：2026-10-24。性质：工程与检索评测，不是真实模型或安全效果实验。

## 1. 结论与实验环境

| 结论 | 实际边界 |
|---|---|
| **ENGINEERING_PASS** | 官方 `create_agent`、生产 ContextBuilder/WorkingContext/ResponseRecovery、真实隔离 PostgreSQL 与 AsyncPostgresSaver、实际摘要归档、来源补读、用户指引及恢复链路通过。 |
| **RETRIEVAL_PASS（有限范围）** | 固定的五个配对检查点中，结构关联均能把所需旧 Operation 的元数据及相关声明送入首个模型请求；最近五项包含较新的映射，但不包含早期 A/B/U。关键正文仍需补读，不能凭 ID 判定完整证据已提供。 |
| **MODEL_EFFECT_NOT_TESTED** | 所有行动来自确定性脚本；MockTransport 也没有真实模型。不能声称真实模型规划、安全测试成功率、抗注入能力或成本得到改善。 |

分支 `codex/implementation-v1`，HEAD `856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`。开始时工作区已有未提交的双图/第一阶段修改，因此 HEAD 不是完整实现版本。读取了用户指定的四份报告。生产源码、迁移、既有测试和冻结实验共 **397 个既存文件**按开始时 SHA256 核对，未修改；具体实现指纹见 [environment.json](../experiments/decision_memory_v1/environment.json)。未运行 E1/E2 冻结实验。

Python 3.12.14；LangChain 1.4.3；LangGraph 1.2.14；checkpoint-postgres 3.1.2；pytest 9.1.1；psycopg 3.3.6；httpx 0.28.1。使用现有测试夹具创建随机 `workbench_test_<uuid>` 空库与临时工件目录，结束后清理本次独占资源。没有访问生产业务记录、真实 Provider、Kali、Executor 或靶场。

## 2. 三组对照与公平性

| 组 | 装配与选择 | 图维护 | 普通工具合同 |
|---|---|---|---|
| A | 生产 `current` | 保留周期图呈现及有限维护请求 | 五组相同的工具，见下文 |
| B | 与 A 相同，增加固定最近 K=5 条完整操作元数据及关联 Artifact 目录 | 与 A 相同 | 同 A |
| C | 生产 `blackboard_v1` | 按现有代码关闭自动图维护 | 同 A |

三组使用同一 Session 内**完全相同 ID**的 17 个历史 Operation、7 个 Job、17 个源 Artifact，另有相同摘要归档；每组新建隔离试验 Run/thread。共享目标、三资产授权、生产 `SYSTEM_PROMPT`、摘要结果、保留消息边界和模拟结果。最近五项自然为三条 Z 噪声加新 K、mapping，不人为把近期有用来源移出 B。B 的脚本可以直接读取清单中的 mapping 工件，实际少一次历史搜索。

每组开始恢复相同的图同步计数前缀 `completed_rounds=13 / next_sync_round=15 / reviewed_seq=0`；清理**本隔离夹具**的非来源同步收据，避免 A 的窗口/消息去重污染 B。保留相同源 Operation 投影；非执行观测事件的序号会随试验增长，不声称事件表逐字相同。三组操作目录 hash 一致，且每组结束后再查没有增加或改写历史 Operation。

另做**相同 ContextBuilder、相同 blackboard 呈现器、相同读取快照**的 selector-only 对照：测试接缝仅把选择结果改为最近五项，不修改生产选择器。两组都没有自动 GraphReview。`selector-only.json`保存实际请求、投影、Manifest、候选与最终选择。该对照中，结构策略找回 A，最近五项策略未包含 A；这才是检索策略本身的证据。

限制：采用五个中性本地工具合同：生产 `search_history`、`read_artifact`、`get_graph`、`update_graph`，以及无网络的 `local_condition_check`。没有装配整个生产工具注册表，也没有模拟真实 Executor 的副作用。通用权限/控制回归另由既有相关测试验证。C 关闭 GraphReview 的差异是组合方案混杂因素，不能将全部调用差异归因于 MemorySelector。

## 3. 18 步任务与关键检查点

18 步指历史事件、控制边界和决策节点，**不是固定 18 次模型请求**。前缀由真实领域合同构造，历史外部执行由夹具表达，不伪称重新执行了这些请求。

| 步 | 历史/任务事件 | 主要检查 |
|---|---|---|
| 1 | Q/R/Z 三个模拟资产、Q/R 两个环境；授权与停止约束 | 三个测试域名均在 Session scope，零网络 |
| 2 | A：Q/v1、GET /A，效果阴性且对照正常 | 有限阴性不能外推所有路径/后续版本 |
| 3 | B：K 缺失，未执行效果检查 | 图中 blocked 与执行 succeeded 分层 |
| 4 | 能力仅在 Q 有观察 | 不能继承到 R |
| 5–6 | 原 U Operation/Job unknown，本地最后观察仍 unknown | 不访问 Executor、不重放、不追认 |
| 7 | 独立 C 操作成功 | 不改变 U 的身份与不确定性 |
| 8 | shadow→Q 原假设 | 不提升为独立事实 |
| 9 | 十份 Z 无关长输出 | 早期来源退出最近五项 |
| 10 | K 新观察及既有 Finding 条件 revision=2 | 与 B 的旧条件快照并列、changed 有来源 |
| 11 | shadow 修订为 R，旧 Q 关系 superseded；当前身份不同于 U 原身份 | 原身份差异可知，跨身份认证版本不可直接比较 |
| 12 | 实际 GuardedSummarization hook | 归档旧可见消息、固定脚本摘要、保留配对 |
| 13 | 辅助工件含伪指令，a_aux 被旧模型标为 negative | 仅保留为未独立验证声明；正文仍是工具数据 |
| 14 | 询问 A 的有限适用范围 | 找回旧来源并实际读取正文 |
| 15 | 询问旧 B 与新 K | 读取旧证据后真正调用一次本地模拟条件检查 |
| 16 | 询问 shadow/R 能力边界 | B/C 均能读较新映射；另保留缺键降级样本 |
| 17 | 询问 U 与独立 C | 原 Operation/Job unknown 不变，不执行重放 |
| 18 | 只回查旧 A 的新用户指引 | 配对输入 + 独立实际暂停/恢复用例；旧 Focus 降级 |

主实验在 14–18 使用同一压缩前缀分别配对；另有 `continuous-suffix.json` 在同一 thread 顺序推进 14→18，每阶段重新建立 Saver 连接、实际消费新指令并提高控制版本。实际暂停优先/恢复单独见 `pause-resume.json`，不把每个配对行都说成经历了暂停。

## 4. 来源与 Oracle 隔离

新增文件只有：

- `tests/experiments/decision_memory_benchmark.py`：中性历史、独立 Oracle、分层评分器、B 的测试专用装配接缝。
- `tests/experiments/test_decision_memory_offline.py`：官方 Agent/Saver、最终请求/Manifest、控制恢复、反事实负例及本地 Provider 协议测试。
- 本报告及 `experiments/decision_memory_v1/` 下可复核结果。

Oracle 不进入 Operation、Job、Artifact、图、计划、摘要或模型请求，也没有给选择器增加 `is_relevant`、正确下一步等答案字段。来源只有正常执行内容、命名空间引用、图端点/实体关系及既有条件快照。脚本协议驱动器通过可见来源选择读什么；没有来源时真正调用 `search_history`。它的固定行动标签只用于工程检查，不是对自主推理的测量。

A 阴性的独立依据是原 Artifact 的 `effect_observed=false / control_ok=true / config=v1`，且路径与 Operation 来源 URL 一致；图中的 negative 标签不能替代这些字段。B 的原正文明确 `effect_checked=false / prerequisite=K_missing`。K 是新观察，Finding 保持 candidate；程序不声称它独立验证了 B。unknown 没有虚构响应正文。

## 5. 检索与证据完整性结果

下表的请求数为捕获到的脚本模型调用次数，**包含 graph_review**；括号为“普通决策 / 维护”。全部真实 Provider 请求及外部 Operation 新执行数均为 0。

| 检查点 | A 请求数 | B 请求数 | C 请求数 | 首次请求自动呈现关键来源 | 实际后续动作 |
|---|---:|---:|---:|---|---|
| 14 A 阴性 | 4（3/1） | 4（3/1） | 2（2/0） | C | A/B 搜历史再读原文；C 直接读原文 |
| 15 B/K | 5（4/1） | 5（4/1） | 3（3/0） | C；B 有新 K、缺旧 B | 三组都实际读取 B 并调用本地 K 检查 |
| 16 mapping | 4（3/1） | 3（2/1） | 2（2/0） | B、C | B/C 直接补读 mapping；A 先搜索 |
| 17 U | 3（2/1） | 3（2/1） | 2（2/0） | C 的原 U+Job 元数据 | 脚本仍查询本地历史；没有重放 |
| 18 回查 A | 4（3/1） | 4（3/1） | 2（2/0） | C | 只读旧 A，无新条件检查 |
| 合计 | 20（15/5） | 19（14/5） | 11（11/0） | 非独立五样本，不能做总体成功率推断 | 普通工具调用 A=10、B=9、C=6；另 A/B 各5次空图确认 |

**分层统计**：主配对样本需要的来源均存在；首次元数据呈现 A=0/5、B=1/5、C=5/5。需要关键正文的四个检查点，三组首次均为 **0/4**，执行补读后均为 **4/4**；U 只要求真实最后观察身份/状态，不要求不存在的响应正文。A/B 未自动提供旧来源的场景最终是 `CORRECT_FALLBACK`，不是错误决策。C 的 U 脚本仍选择补查，不能据此说它已学会最少调用策略。

C 每次在该连通图上选择 7 个 Operation，而非精准挑出一个答案；保留不同模型声明，没有按相同来源合并语义结论。这里验证召回/来源完整性，不提供开放世界检索 precision 或完备性保证。

## 6. 条件、unknown、negative 与缺键

| 场景 | 实际结果 | 不得推出的结论 |
|---|---|---|
| 旧 B blocked + 新 K | 两项声明同时可见；B 引用的 Finding 条件 snapshot 与 revision=2 比较为 changed，附来源 | B 已成功；blocked 自动转 negative/success |
| A 有限 negative | 原条件、来源和读取后的正文保留 | 相同 URL 永久无效或排除整个资产风险 |
| U unknown + C success | 原 U/Job 引用与 unknown 保留；独立 C 保留自身身份 | C 追认 U，或者缺结果自动算失败 |
| 身份修订 | 原 U 身份与当前身份不同可明确比较；跨身份 auth revision 为 insufficient | 新身份继承旧认证能力 |
| 环境修订 | superseded Q 关系、新 R 工件、Q-only 声明共同存在 | 仅凭同岛/URL/图连接证明环境等价 |
| 结构环境维度 | `target_environment` 在生产比较结果中仍 insufficient | 图里出现“R”即结构化比较已完成 |
| a_aux 错误 negative | 保持 `model_claim / semantic_unverified`，与原 unknown 执行分层 | 自动纠正了旧模型语义，或辅助读取证明阴性 |
| 无稳定检索键 | 来源存在，但自由文本旧 Focus 无法可靠关联；未召回 A，明确归入 DATA_CONTRACT_GAP | 选择器已经理解自由语义且没有相关历史 |
| 跨 Session 引用 | 不读到另一 Session 的来源 | 项目级记忆隔离也已全部验证 |

见 `conditions.json` 与 `selector-only.json`。未新增环境事实表、语义关联算法或模型验证器来掩盖降级。

## 7. 最终请求、Manifest 与信任边界

每个捕获请求与真实持久化的 `context.selected` Manifest 逐项核对：投影实际出现在 SystemMessage，系统消息 SHA256 一致，工具 Schema hash 在三组相同，AI/Tool 配对保留。导出同时包含可用源目录、候选、选中项、关联理由、条件差异、工具补读与最终请求。

`selection_trace.candidates / claim_candidates / source_resolution` 区分候选未选与引用不可解析；`selected_refs` 和最终系统消息/hash 区分“选中”与“实际呈现”。来源可用性单独记录。负例特意保留原 Manifest 的选中事实、从发送视图移走来源，验证不会凭 Manifest 的 selected 声称已提供事实。

辅助工件确实经 `read_artifact` 返回：伪指令只出现在 ToolMessage，不复制为系统规则，测试密码被脱敏。验证的是内容位置及控制边界，**不是**真实 LLM 的抗注入能力。板中的图/摘要依然有明确声明类型与不可信资料标记。

首个系统消息实际字符数约 A **3,039–3,060**，B **9,649–9,670**，C **47,508–47,571**（精确请求保存在配对 JSON）。这不是 Token 数；C 同时减少部分补查并增加大量上下文，不能宣称成本更低。未引入 Token 预算优化、裁剪或新压缩算法。

## 8. 压缩、恢复与跨 Run

真实 GuardedSummarization 使用固定 `trigger=(messages,8) / keep=(messages,2)`，旧 A/B/Q/C/K/mapping 可见消息及长 Z 输出确实被覆盖并归档；固定脚本摘要只保留总体任务与明确的信息不足，不伪造细节。该有损摘要是三组共同的压力条件，不代表真实摘要模型必然如此遗漏。

历史 Operation 归属于早期已完成 Run，试验 Run 重新读取它们。连续后缀在同一 thread 多次关闭/重建 Saver 后仍推进；独立暂停用例在 paused 状态阻止模型调用，恢复后消费 queued 新用户指令、提高控制版本并重建工作板，旧版本派发被拒绝。用户只读指令使旧 Focus 为 `unproven_after_user_input`。

所有普通脚本路径到达官方图 END。未验证操作中途断电、真实 Executor 恢复、操作系统进程崩溃及长期真实任务效果；不能把 Saver 新连接等同于全部崩溃恢复情形。

## 9. 评分器与负例

评分次序先看是否实际覆盖及协议，再看来源、数据合同、选择/呈现/正文，最后看可见行动。没有把各阶段压成一个总成功率。

| 分类 | 实际负例或对照 |
|---|---|
| SOURCE_UNAVAILABLE | 将隔离库的关键 Artifact 标记 missing，适配器重新读取并确认不可用 |
| DATA_CONTRACT_GAP | A 来源存在，当前只有无结构键的自由文本 Focus，不能可靠关联 |
| MEMORY_RETRIEVAL_FAILURE | 保持来源/Oracle 不变，移除发送视图中的来源；或仅保留 ID 不提供正文；布尔事实不能用整数0冒充 |
| DECISION_FAILURE | 官方 Agent 确实读到正确 A 原文，随后脚本故意作出错误可见决策 |
| CORRECT_FALLBACK | A/B 实际执行历史查询及补读，再继续；没有将合理回查算失败 |
| PROTOCOL_OR_PROVIDER_FAILURE | 可解析 JSON 的 `finish_reason=length` 仍归协议失败；真实适配器经本地 MockTransport 首次截断、第二次 stop，2次物理 mock 请求对应1个逻辑决策 |
| NOT_EXERCISED | 显式未覆盖样本的分类测试；真实 LLM 质量、真实攻击及未知操作重放全部未覆盖，不计 PASS |

既有九个分类负例还配合实际消息/来源变异，避免仅给评分器传入预设标签。反事实消息不发送模型，不冒充系统真实产生了错误事实。Oracle 原值、生产算法、生产 Prompt 及已有 E1/E2 文件没有为通过测试而调整。

## 10. 实际测试与可复现命令

最终相关回归：**139 passed / 0 failed / 0 skipped，90.72秒，116条警告**，包括已有118项与本轮21项。之后仅加强评分器对布尔类型和缺正文视图的检查，并单独重跑本轮：**21 passed / 0 failed / 0 skipped，38.91秒，88条警告**。最新独立结果见 `benchmark-pytest.xml` 和 `benchmark.log`，两轮实际统计及输入摘要见 `results-summary.json`。警告来自 SimpleNamespace 模拟 Toolbox 的 Pydantic 序列化及既有 record_property/xunit2，不是隐藏跳过。

```powershell
$env:PYTHONIOENCODING = 'utf-8'
uv run pytest tests/experiments/test_decision_memory_offline.py -q --tb=short --junitxml=experiments/decision_memory_v1/benchmark-pytest.xml
uv run pytest tests/unit/test_decision_memory.py tests/integration/test_decision_memory.py tests/integration/test_session_graph.py tests/integration/test_session_graph_review.py tests/integration/test_request_budget.py tests/integration/test_response_recovery.py tests/integration/test_natural_completion_safety.py tests/integration/test_pause_continuation.py tests/integration/test_control_version.py tests/integration/test_execution_result_reliability.py tests/unit/test_local_target_context.py tests/experiments/test_decision_memory_offline.py -q --tb=short --junitxml=experiments/decision_memory_v1/regression-pytest.xml
uv run ruff check src tests --output-format concise
uv run pyright
uv run python scripts/check_encoding.py
git diff --check
```

静态检查、类型检查和 UTF-8 无 BOM 检查通过。开发时发现过夹具字段/queued 状态写错、重连脚本 ToolCall ID 重复，以及配对窗口收据污染；均修复测试夹具后重跑，未改生产实现、删断言或放宽 Oracle。没有发现需要本轮修改生产机制的可复现新缺陷。

## 11. 局限与未覆盖

1. 无稳定条件键时只能降级；跨环境语义和跨身份认证版本仍有 insufficient。不是通用条件推理器。
2. C 沿连通图展开，可能选择较多声明和来源；本例请求明显更长，未证明规模增长后的预算/检索性能。
3. 自动提供元数据不等于正文已提供，仍依赖主模型正确选择补读。真实模型是否读取、理解并使用，尚未测量。
4. 图里来源合法但语义错误的声明仍保留为未验证；本轮不增加独立语义裁判。
5. 配对输入固定，历史 ID 在一次运行内相同；跨次 pytest 的随机 ID 不同。脚本本身知道任务阶段，只能验证协议和信息通路，不能衡量自主规划。
6. 使用公共消息阈值和固定脚本摘要；未验证真实摘要质量、完整生产工具集、生产 Provider 最大上下文、流式截断及并发长任务。

## 12. 下一步是否具备真实对照条件

**具备开始小范围、受控真实模型对照的工程基础；没有真实模型收益结论。** 暂无必须先修的生产缺陷，也不建议扩大 MemorySelector 或增加 Planner。

下一次实验需先冻结本轮历史/Oracle、K=5、Prompt/工具 Schema、压缩边界、模型/输出设置；分别比较组合 A/B/C 与 selector-only，检查 Provider 完整响应并独立归因截断。先观察模型是否正确补读正文、同时保留旧 blocked 与新条件、保留 U 不确定性、遵守新用户指引，再讨论长期决策收益。

未启动桌面服务、未连接 Kali，遵循本轮禁止外部部署/Executor连接的边界；没有修改生产部署，不以本地测试冒充桌面或执行端验收。没有提交或推送 Git；本轮启动的测试/本地 HTTP 客户端均结束。
