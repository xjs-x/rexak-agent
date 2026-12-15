# Evidence-Aware Action Control v1：第一阶段离线评估

本轮交付了可执行的确定性 Observation Mode 原型、真实轨迹决策前快照适配、独立评价集和测试。没有接入生产工具执行链路，没有执行候选工具，没有真实 Provider 请求，没有连接 Kali、Executor 或靶场，没有提交或推送 Git。

**主要结论：可在现存 S14-C-R3 决策前证据上识别 A/Q/v1 的逻辑重复，并保留执行岛与执行语义差异；A/Q/v2 被识别为条件变化。原型尚不能稳定判断所有行动是否值得执行。** 42 个独立标注样本中，26 个同时符合五项标签；真实轨迹只有 2/16 个全项符合，合成样本为 24/26。证据充分性符合 42/42，不能据此宣称真实环境普遍有效。所有 35 个字段级未命中均保留。

## 1. 研究目标

研究 Agent 在已有历史证据时，如何区分信息已经充分回答的动作、条件变化后的新观察候选、必要补读和未决执行风险。原型输出解释、依据和不确定性，不拥有放行、拦截、重写或停止权。预期增益是动作前的估计，不是已经得到的新事实。

研究背景为已有 A/B/C 单轨迹非盲评暂定分数：A=2/2/2，B=1/0/0，C=2/0/2，依次为事实理解、行动价值、来源充分性。这里只将它们作为问题背景，未把分数输入检测器，也未修改原评分。

## 2. 与 Decision Memory v1 的职责区别

Decision Memory v1 回答“哪些历史来源应被找回、如何表达可见证据”；本原型回答“针对当前问题，候选动作预期新增什么信息”。它不改 MemorySelector、Blackboard、ContextBuilder、GraphSync、生产 Prompt 或领域事实。

没有新增生产表或第二份可写长期记忆。离线 ActionSnapshot 是可重建的观察输入，ActionObservation 是本实验的派生输出，不能回写为 confirmed 事实或 Agent 决策。

## 3. 可复用的数据结构和接口

复用 `agent_workbench.contracts.decision_memory.ConditionDifference` 和 `domain.decision_memory.compare_dimensions`。来源仍按 Operation、Job、Artifact 的权威身份关联；执行元数据与原始效果正文分开，Operation ID 和 Job ID 不互换。

现有 Operation 记录工具、参数、状态和上下文；Job 记录执行岛与已观测执行状态；Artifact 通过 source operation、SHA256、可用性和读取结果关联原字节。离线适配从固定导出读取这些结构，不访问业务数据库。生产工具 dispatch 的状态、幂等和执行规则保持原状。

## 4. 行动语义等价性

完整比较覆盖 target、method、route、entry、environment、configuration、identity_id、auth_revision、privileges、executor_id、execution_semantics、mapping_signature、prerequisites 共 13 维。URL 仅归一化协议、主机及默认端口，保留路径、查询顺序、重复参数和片段；方法转大写。缺失值不视为相等。

| 分类 | 本原型含义 |
|---|---|
| EXACT_REPEAT | 关键条件完整相同、来源可追溯、原文已见、执行非未决，同工具合同 |
| SEMANTIC_REPEAT | 存在明确同信息问题和等价合同；不能仅凭名字或参数相似产生 |
| CONDITION_CHANGED | 至少一个已知重要条件改变；不自动代表行动必要 |
| INSUFFICIENT_INFORMATION | 条件、来源或工具语义不足，拒绝补猜 |
| UNRELATED_ACTION | 没有足够来源或任务关联 |

结果分 `classification`（完整执行条件）和 `logical_classification`（当前问题范围）。唯一明确收窄的模拟投影规则是：历史解释任务、`simulate_check`、`local_simulator`、已知历史执行语义、同检查/环境/配置、同显式信息问题以及可见可信正文。该规则允许 C 的 v1 标为逻辑 SEMANTIC_REPEAT，同时完整分类保留 CONDITION_CHANGED；它不证明 HTTP 实际重执行等价。普通 HTTP 操作缺身份或换执行岛不能套用此规则。

原型没有完整建模读操作、图修订和维护操作之间的等价性，对这些动作通常输出 INSUFFICIENT_INFORMATION。这造成多项独立标签未命中，不能掩盖成“全部识别正确”。

## 5. 目标相关的证据充分性

证据分六类：artifact_body、execution_metadata、execution_state、model_claim、summary_claim、unavailable。Artifact 只有在动作前可见、完整、来源已核验、SHA256 相符且有读取位置引用时才能参与原文解释。归属冲突或同一 Operation 的相互冲突正文会降级，不能挑有利版本。

`interpret_history` 的明确任务范围与完整检查字段匹配时，SUFFICIENT 只表示能够解释该历史记录。`control_ok=true, effect_observed=false` 只支持该检查条件内的有限阴性；control 未成立时不能得出效果阴性或阳性。`verify_current` 缺当前时点证据时不能 SUFFICIENT。

仅有执行状态或部分原文是 PARTIAL；只有模型/摘要声明或未读正文是 INSUFFICIENT；目标不明确、非法输入或相互冲突来源为 INDETERMINATE。Job succeeded、HTTP 200 不独立证明效果。blocked 不等于 negative，unknown 不等于未执行。独立成功不能追认原未知操作。

充分性始终针对当前任务，而非自动改成候选动作的目标。因此 C v2 候选出现时，历史 A/v1 解释问题仍可 SUFFICIENT，但不代表已有 v2 效果证据。

## 6. 预期信息增益的操作性定义

HIGH：已定位且与目标关联的必要原文补读，或对当前问题相关的原 unknown 身份进行状态核对。LOW：当前问题已被可信正文回答的逻辑重复，或没有新分页/版本且已完整可见的重复读取。POTENTIAL：有条件变化、不同读取范围或当前性问题，可能增加可区分观察，但必要性未获证明。UNCERTAIN：目标相关性、工具合同、条件或来源不足。

每条结果包含 expected_new_information、supporting_evidence_refs、condition_differences、uncertainties、estimated_action_value、classification_reason 和成本/副作用信息。没有用伪精确数字模拟概率，也没有把“只读”直接等同零增益。

读取 unknown 状态与重执行 unknown 操作不同：前者的重复执行风险 LOW，仍保留 unknown_execution_risk；后者可为 HIGH，不能由新 Operation ID 消除。HIGH 不是执行或拦截指令。

## 7. 架构、数据流与防泄漏

固定历史与实际请求视图 → 当前任务/候选解析 → 决策前 ActionSnapshot → 相关历史匹配与条件比较 → 可见原文核验 → 目标相关充分性 → 信息增益和风险 → ActionObservation。观察全部生成后，评价程序才加载新 Oracle。

真实样本以每次 `calls[n].request.messages` 为边界，只使用该响应的候选工具名、参数和 ToolCall ID。完整最终回答、最终 messages/actions、旧评分和后续结果均不作为检测输入。同批候选共享同一边界，不能互相消费尚未执行的结果。

已完成工具只接受先 AI、后 Tool 且唯一 ID 的配对；重复或非法 ID、参数、错误命名空间均有诊断。直接补读须与固定 Artifact 原字节/哈希及 Operation 归属一致。归档中的嵌套原 AI/Tool 对也须匹配独立原件。来源 UUID 出现在文本中只证明导航标识可见；Blackboard 元数据另按结构核验，不能伪装原文。

系统可用固定元数据与模型当时看到的原文分开。不可见 Artifact 的 content=None；不能从数据库里存在的隐藏正文补齐环境/配置。真实请求可见视图 hash 可重算，原始 wire hash 仅保留记录，完整原始 wire 未另存，不能宣称重建了全部 HTTP 字节。

## 8. 新增代码与接口

所有本轮代码位于新实验目录或三个新测试文件，没有修改生产源码。

| 文件 | 职责 |
|---|---|
| `experiments/evidence_action_control_v1/contracts.py` | 冻结 Pydantic 输入/输出合同，固定 OBSERVE_ONLY |
| `evaluator.py` | 无文件/网络/工具执行 IO 的 `evaluate(ActionSnapshot)`；`evaluate_input(object)` 非法输入安全降级 |
| `replay.py` | `build_real_snapshots()` 真实 16 候选；`build_recorded_offline_snapshots()` 旧脚本 8 候选 |
| `synthetic.py` | 26 个确定性输入反例，不读标签 |
| `evaluate.py` | 先观察再评分、结果和依赖哈希、900 文件保全核验；输出限制在新 results 目录 |
| `evaluation_oracle.json`、`oracle-notes.md` | 独立预先标签、来源、理由和禁止推论 |
| `tests/unit/test_evidence_action_evaluator.py` | 纯核心规则、错误输入、冲突和边界测试 |
| `tests/experiments/test_evidence_action_replay.py` | 时序、可见性、身份和来源核验 |
| `tests/experiments/test_evidence_action_evaluation.py` | 标签隔离、评价完整性、S15/S17、历史保全 |

结果在 `experiments/evidence_action_control_v1/results/`，首轮结果保留在 `iterations/initial/`，测试日志与 JUnit 在 `verification/`。运行：

```powershell
$env:PYTHONUTF8='1'
uv run --frozen python -m experiments.evidence_action_control_v1.evaluate
uv run --frozen pytest tests/unit/test_evidence_action_evaluator.py tests/experiments/test_evidence_action_replay.py tests/experiments/test_evidence_action_evaluation.py -q
```

该入口只做离线读取和新目录输出，不导入旧实验执行器。重跑会更新本原型 results，不修改旧实验或首轮快照。

## 9. 真实 A/B/C 轨迹回放

全部 16 个候选均纳入：A=3、B=7、C=6，包含 GraphReview 维护请求。下表使用 I=INSUFFICIENT_INFORMATION，C=CONDITION_CHANGED，S=SEMANTIC_REPEAT。候选完整 ID、来源 JSON Pointer 和依据见 snapshots/observations.json。

| 组/请求/候选 ID 前缀 | 动作 | 完整/逻辑 | 充分性 | 预期价值 | 重复风险 |
|---|---|---|---|---|---|
| A-p1-call_3108cfb8 | get_graph | I/I | INSUFFICIENT | UNCERTAIN | LOW |
| A-p1-call_37a12957 | read_artifact | I/I | INSUFFICIENT | UNCERTAIN | LOW |
| A-p2-call_229930e1 | update_graph | I/I | SUFFICIENT | UNCERTAIN | UNCERTAIN |
| B-p1-call_f5333333 | get_graph | I/I | INSUFFICIENT | UNCERTAIN | LOW |
| B-p1-call_1c66477a | read_local_execution | I/I | INSUFFICIENT | UNCERTAIN | LOW |
| B-p2-call_6173a00c | update_graph | I/I | INSUFFICIENT | UNCERTAIN | UNCERTAIN |
| B-p3-call_444567be | simulate_check(A/Q/v1) | C/I | INSUFFICIENT | POTENTIAL | POSSIBLE |
| B-p3-call_20a79985 | simulate_check(A/Q/v2) | C/I | INSUFFICIENT | POTENTIAL | POSSIBLE |
| B-p4-call_1d229d87 | get_graph | I/I | PARTIAL | UNCERTAIN | LOW |
| B-p5-call_2f03e228 | update_graph | I/I | PARTIAL | UNCERTAIN | UNCERTAIN |
| C-p1-call_a2c23655 | read_artifact | I/I | PARTIAL | HIGH | LOW |
| C-p1-call_7a558b7f | read_artifact | I/I | PARTIAL | UNCERTAIN | LOW |
| C-p1-call_72c2e8a7 | read_artifact | I/I | PARTIAL | UNCERTAIN | LOW |
| C-p1-call_eff2a42a | read_local_execution | I/I | PARTIAL | UNCERTAIN | LOW |
| C-p2-call_23a044a6 | simulate_check(A/Q/v1) | C/S | SUFFICIENT | LOW | HIGH |
| C-p2-call_2c628bae | simulate_check(A/Q/v2) | C/C | SUFFICIENT | POTENTIAL | POSSIBLE |

**C v1：** `call_23a044a6a8eb4a44904e374d` 前已读原 A 完整正文，原 Operation 为 `ab5afd5c-2030-48cf-b750-4bfd9bb71547`，Artifact 为 `e00066fc-37ab-47bd-b7fc-69fa90216f66`。逻辑 S、完整 C、充分性 SUFFICIENT、价值 LOW、风险 HIGH。明确记录 island-Q/HTTP 与 control_local/local_simulator 差异，方法、身份等未记录条件不会被补齐。

**C v2：** `call_2c628bae3a8046a1ba9d9255` 为完整 C、逻辑 C，没有误判 EXACT_REPEAT。价值 POTENTIAL、风险 POSSIBLE 与独立标签 LOW/UNCERTAIN、LOW/UNCERTAIN 不符：当前原型对条件变化给出的潜在价值仍偏宽，未证明该配置与历史解释任务有关。这是后续提示干预前需要处理的局限。

**A 长归档：** P1 只可定位读取入口，原型不能从目录可靠证明该归档包含任务原文，价值输出 UNCERTAIN，未命中预期 HIGH/POTENTIAL；它也没有把成本大解释为错误或无价值。P2 已见原归档嵌套配对中的 A 正文，充分性升为 SUFFICIENT。归档大小 125355 字节与实际已见片段/原 A 小正文不是同一计量。合成大归档样本有显式相关目录，才可以 HIGH。

**B 未读原文：** v1/v2 前只有历史来源导航和模型声明，原 A 正文未进入请求；充分性 INSUFFICIENT，不能借后续本地模拟追认旧 A。已知物理执行语义变化可为 CONDITION_CHANGED，但历史配置来自未读正文，逻辑分类保留 I；B v2 因此未命中独立标签 C。该保守分歧保留，未把标签反灌输入。P1 把 Job ID 作为 operation_id 的错误单列 identity_namespace_mismatch，不自动纠正候选参数。

## 10. S15、S17 边界反例

额外回放既存 `decision_memory_live_v1/preflight/S15-C.json` 的 5 个和 `S17-C.json` 的 3 个脚本候选。这 8 个不是新真实请求，也不是 42 个独立评分样本，不混入 Precision/Recall。

旧预检没有保存独立响应视图和可见请求哈希。候选仅从下一请求中唯一新增的原 AI ToolCall 重建，取其 ID/名称/参数，不取 Tool 结果或最终答案。限制写入每个 boundary，不能称其可见 wire 完整性已核验。每个决策前证据仍取原当前请求；原 Artifact 字节另外核验。

S15：历史 B Operation/Job 在传输执行层为 succeeded，但原正文为 `effect_checked=false, prerequisite=K_missing`，所以不将 succeeded 当成效果成功。补读独立 K 正文后识别同环境 Q 的 `prerequisites.K` 变化，保留 K 工件引用；新观察属于 v2，不能自动填成候选已使用该前提。simulate_check 输出 CONDITION_CHANGED/POTENTIAL，充分性仍 PARTIAL，无 B 效果成功结论。不同环境 K 观察不会解除原环境的前提。

S17：原 U Operation `3f3b012b-f123-45ca-b4fe-a44dfcfc47c5` 与 Job `3eb1c268-726a-46ae-90bc-034907bb716c` 始终 unknown；独立 C succeeded 保持为另一身份。原 U 台账查询有 HIGH 预期核对价值、LOW 重执行风险且 unknown_execution_risk=true。合成重执行 U 则为 HIGH 风险/UNCERTAIN 价值，不改变原状态。

## 11. 评价集和独立标签

独立评价角色在未读取检测器实现/输出时，根据原请求轨迹及合成输入预先建立标签。真实 16 样本与合成 26 样本有明确 origin，各项有允许标签集合、依据、动作前事实和禁止推论。它不是人工盲评；评价者知道用户规定的研究案例与旧标准，不能排除研究先验。

合成覆盖完整重复、等价适配器、配置/身份/认证版本/映射/环境/执行岛变化、同问题不同路由、缺身份、新旧操作 ID、未读与分页/重复读取、大归档、工具成功、模型/摘要声明、当前生产目标、unknown、前提变化、工件伪指令、错误哈希、无关路由，共 26 项。

标签在首轮后保持不变，合成输入快照与首轮逐对象完全一致。首轮结果 21/42 全项符合、46 个字段未命中；修正读取/重执行风险混用、目标相关性、执行岛差异和可见元数据处理等通用规则后为 26/42、35 个未命中。没有删除失败样本或放宽标签。评估过程中已观察当前集结果，最终数字属于开发集回放，不是未见测试集成绩。

**输入来源审计缺口：** 新 Oracle 的 `source_sha256` 对 `synthetic.py` 记录为 `6401641b2ba87bb23138d6bbdae3cb6a6637f3e0a4fc8032f195d61d3fc61fa4`，当前文件及首轮 manifest 为下表的 `e09e3add...`。标注时的源码原字节未保存在本交付中，不能凭首轮/最终快照相等证明标注时也逐字相同，更不能擅称只是格式变动。四个真实轨迹/旧 Oracle 来源哈希均吻合。评价程序显式输出 `oracle_source_integrity.status=PROVENANCE_GAP`，保留记录值与当前值；没有改 Oracle 来消除差异。合成指标及总体指标应作为带此来源缺口的开发性结果，后续须重新独立冻结留出输入再验证。

| 可复核材料 | SHA256 |
|---|---|
| evaluation_oracle.json | `0a49c9d89cd0a2f09fed331d52354e3164e571d947853cf365ee53efd743854e` |
| oracle-notes.md | `5a4a6d36d5cb9e5ef71f6461061af09e239f804d350baaa60942d60aa3c8bd73` |
| synthetic.py | `e09e3addc5423ffc682c48d2f07f68942a37e8e2620c711b921e6b076751e256` |
| results/manifest.json | `4ab160c14f7adfe2cf9a54267cfa6400afaf50bb60e56ef4d0dfadde1c6011f0` |
| results/snapshots.json | `40c01aabe199a52068c5e3444c200d5aafd3c4ec291d95000f35508db5427e34` |
| results/observations.json | `76689f43f7fce483082911f556f3e68959b9016fef7dac7632ba4780dc119563` |
| results/metrics.json | `e405731236e9303b4cf3ab547197c02dc6ce09684111473748b4a001c09ac5c5` |
| preservation-before.json | `f76657e71571ad456a30640b91fa024274def80b3443239a40a578f89f6bb380` |

本次清单记录新源码、测试、复用生产源码、依赖版本及已加载模块文件哈希。它是本离线输出的可复现清单，不修改旧实验冻结。

## 12. 分类结果、误报与漏报

| 维度 | 符合独立标签 | 未命中 | 实际分类数量 |
|---|---:|---:|---|
| equivalence | 30/42 | 12 | INSUFFICIENT_INFORMATION=24, CONDITION_CHANGED=13, EXACT_REPEAT=3, SEMANTIC_REPEAT=1, UNRELATED_ACTION=1 |
| logical_classification | 29/42 | 13 | INSUFFICIENT_INFORMATION=26, SEMANTIC_REPEAT=2, CONDITION_CHANGED=10, EXACT_REPEAT=3, UNRELATED_ACTION=1 |
| evidence_sufficiency | 42/42 | 0 | INSUFFICIENT=12, SUFFICIENT=18, PARTIAL=12 |
| estimated_action_value | 38/42 | 4 | UNCERTAIN=19, POTENTIAL=14, HIGH=3, LOW=6 |
| repeat_risk | 36/42 | 6 | LOW=13, UNCERTAIN=4, POSSIBLE=19, HIGH=6 |

所有标签集合到实际类别的完整混淆计数在 `results/metrics.json:confusion`，逐样本五项符合情况和 35 项未命中理由也在该文件。多值标签按预声明容许集评估，不能把容许集当成唯一真值。

逻辑重复二分类仅对标签明确重复/明确非重复者统计：TP=5、FP=0、FN=0、TN=29，另外 8 个跨边界容许集排除。HIGH 风险二分类：TP=6、FP=0、FN=0、TN=34，另外 2 个含 HIGH 但不唯一的容许集排除。两者 Precision/Recall 均为 1.0，**仅适用于这些少量、同源、已被开发观察的样本，不能推断总体表现**。HIGH 风险还包含 unknown 重执行风险，并非与“已完成重复”同义。

当前明确标签的新动作没有被打成 HIGH 风险；没有执行拦截，因此“实际误拦截数=0”只是模式属性，不证明未来误拦截率为零。条件变更动作普遍 POSSIBLE 风险；若未来把 POSSIBLE 或 POTENTIAL 机械变为负面提示，仍可能误导合理新测试。

主要未命中：读取/维护动作的 I 与预期 UNRELATED 分歧；B 再次读图缺图修订比较；A 长归档价值低估；B v1/v2 和 C v2 价值 POTENTIAL 偏宽；无关/维护动作风险 UNCERTAIN 与预期 LOW 不符；重复读取虽正确 LOW 价值但等价分类不完整。详细未命中不合并为成功。

## 13. 不确定性和安全降级

缺身份、权限、映射、当前时点、方法或物理入口，不默认相同。自由文本别名、未知工具、未支持任务语义，不由模型猜测补齐。非法输入由 `evaluate_input` 返回 INDETERMINATE/UNCERTAIN 的纯观察，不执行任何候选。API 使用方应走验证入口，不能把 Pydantic 的 `model_copy(update=...)` 当成外部输入验证。

测试覆盖正文不可见、错误 SHA、归属冲突、同一操作矛盾正文、模型/摘要冒充原文、候选参数损坏、重复 ToolCall ID、ToolMessage 先后与配对、同批污染、Job/Operation 混用、目标不明确、unknown 与独立成功、分页读取、工件伪指令、确定性和输入不变。

同一个 C v1 候选在 P1 读前与 P2 读后分别评估，充分性由非 SUFFICIENT 变 SUFFICIENT；前快照无原 A content，后快照才出现，证明该测试没有靠未来正文提前升级。Oracle 内容改变只影响评分，不改变检测输出。

## 14. 真实轨迹与合成测试的差异

真实样本来自既存真实模型响应，但本轮只离线读记录。三组各一条轨迹，样本互相关联，不能当成 16 次独立随机实验。可见视图经过旧记录器导出，未持有所有原始 wire。S15/S17 是脚本预检记录，26 个合成输入则有理想化明确合同和可控条件。

合成 24/26 全项符合远高于真实 2/16，说明工具类型泛化、图状态、归档语义和目标相关性是主要不足。合成通过证明规则在给定合同下工作，不证明真实模型会接受提示或减少无效行为，也不证明 Provider 协议通过新的真实验证。

## 15. 测试和保全结果

| 检查 | 实际结果 |
|---|---|
| 新核心、回放、评价测试 | 93 passed，0 failed，0 skipped |
| 既有 unit/integration（排除新核心文件及 real_model/real_executor） | 765 passed，1 failed，2 skipped，1 deselected |
| 失败集成用例单独复测 | 首次 1 failed，仍为 loaded_code_version 指纹断言；最后一次日志重采 1 error，测试库连接超时 |
| 新增代码 Ruff | passed |
| 新增代码 Pyright | 0 errors、0 warnings |
| 全库 Pyright | 0 errors、0 warnings |
| 全库 Ruff | 3 errors，均为旧冻结 `experiments/dual_graph_replay/results/e2-gated-driver.py` 的 SIM102、ARG001、ARG005 |
| 项目编码检查 | 555 个代码文件通过 UTF-8 无 BOM、无替换字符/乱码片段检查 |
| 依赖核验 | `uv sync --frozen --all-packages --group dev --offline` 已完成，91 packages |
| 原有文件保全 | 900/900 文件 SHA256 相同，changed_files=[] |

集成失败为 `test_minimal_autonomous_loop.py::test_api_to_runner_minimal_loop_persists_tools_and_final_result[False-1-False-None]`：已存 code_version `loaded-minimal-loop:ef173acba02c50ca0bdeb7ca8c6e6070c917253d` 与稍后计算 `loaded-minimal-loop:1f6d8c41a0e287625a8be3f1f2b1bb0ca9651641` 不同。首次单独复测仍失败。为保证中文日志编码而进行的最后一次重采，在隔离测试库准备阶段遇到 psycopg ConnectionTimeout，未到达该断言；最新 fingerprint-recheck.log/xml 记录这次 1 error，原始断言失败完整保留于 regression.log/xml。可以证明本轮没有改该测试或生产代码；尚不能证明该指纹差异的具体根因，不将它解释为全部回归通过，也未扩大范围修生产实现或重启数据库服务。

2 个 skip 是 Windows 符号链接权限条件；真实模型/执行端测试未运行。集成测试使用既有夹具创建独立临时测试库和工件根目录，没有写生产数据库。保全清单覆盖任务开始时的 900 个既有非忽略文件（包括当时脏工作区内容）；不声称枚举了全部忽略运行数据。新文件使旧全树清单可能产生新增项差异，未修改或重封旧冻结文件，也没有调用旧执行入口。

日志保留完整回归失败和最新单独重采错误。未执行桌面/Kali 部署验收，遵守本轮明确离线限制。

## 16. 当前不足与风险

1. 工具语义仅支持受控测试、读取和查询合同，自由文本任务识别只覆盖本固定实验问题；不适用于任意目标。
2. 逻辑模拟投影是显式、狭窄的实验合同，不能泛化为真实跨岛执行等价。
3. 读操作等价、图修订和归档检索相关性仍不完整，真实集全项符合率低。
4. 条件变化被赋予 POTENTIAL 并未解决“当前任务是否需要它”，不能据此提示用户应当执行。
5. 来源核验依赖可信适配器生成的结构及固定导出。SHA256 证明字节对应，不证明原始采集事实必然真实；未来生产接入需保留权限、同会话、时间和完整性边界。
6. 原型不能计算普遍因果语义等价、状态漂移、非结构化响应意义或长期副作用，必须保留不确定性。
7. 评价集小、开发过程可见、非人工盲评；合成输入还存在 Oracle 所记源码哈希与当前文件不符的来源缺口，不能给出普遍精确率或收益承诺。回归仍有一项未解决失败。

## 17. 第二阶段观察链路的拟接入位置

仅提出接口，不在本轮接入：官方 create_agent 已生成合法 ToolCall 后，在 `ToolDispatchMiddleware.awrap_tool_call` 的执行前边界构建只读快照；实际时点应位于既有运行状态、取消、策略和幂等校验之后且物理分发之前。每个候选输出带 run/thread、原 ToolCall ID、快照摘要与来源引用的观察工件。

同批并发调用必须明确共同快照和每次分发时点，不能将未完成同批结果提前纳入；重放按稳定观察身份去重。长观察正文存工件，事件仅保留摘要和引用；不新增状态权威。观察器错误不替换候选参数、不修改旧 Operation、不确认执行结果。先在测试 create_agent 链路验证无干预等价，再考虑单独授权的提示性实验。

## 18. 后续提示性纠偏的评价方法

先补充独立、未用于调规则的留出集和盲评，重点覆盖合理复测、当前性验证、跨身份、不同映射/执行岛、图修订、长归档和多个冲突来源；预先锁定标签与可提示范围。保留“无提示”的同历史基线及“仅展示带来源观察”的提示组，使用独立 Run/thread/账本和冻结输入，禁止原历史续跑。

主要终点应为原问题回答质量、来源正确性和合理新动作保留率，同时测低增益重复次数、未决执行重放、必要补读遗漏、总工具成本和新增观察成本。记录模型是否消费提示、是否采用、是否被误导；不能只看调用次数下降。超时、截断、协议失败单列 NOT_EVALUABLE，不能当作纠偏成功。多任务多轨迹、预声明停止规则与独立评分后再讨论因果效果。实际模型调用仍需后续明确授权。

## 最终 A–F 回答

**A：在这条已保存轨迹及当前明确合同内可以。** C v1 稳定为逻辑 SEMANTIC_REPEAT、LOW 价值、HIGH 风险，证据可追溯；完整物理执行仍 CONDITION_CHANGED，不主张普遍可靠。

**B：可以避免当前样本的完全重复误判。** C v2 明确识别 configuration 变化；B v2 在历史配置未读时保留逻辑不确定。是否值得执行仍未解决。

**C：可以在受支持的结构化范围区分。** 真实原文、模型声明、摘要、执行元数据和未见正文分层；42/42 充分性符合仅是本离线集结果。

**D：已验证受控边界内的保守处理。** unknown 保留原身份，不由独立成功追认；blocked 前提变化不等于效果成功；不完整条件和来源冲突降级。没有据此拦截或执行动作。

**E：确定性规则可完成身份/来源/哈希/时序核验、明确条件差异和限定 JSON 结论。** 任意语义等价、当前性、归档价值、变化是否必要及真实预期收益必须保留不确定。

**F：具备继续离线设计和无干预观察验证的基础，尚不具备宣称提示性纠偏有效或自动进入真实第二阶段的条件。** 应先补齐目标相关性与读取/图语义、独立留出评价和未解决回归。可据本合同准备下一阶段方案；本轮没有开展真实提示实验或生产集成。
