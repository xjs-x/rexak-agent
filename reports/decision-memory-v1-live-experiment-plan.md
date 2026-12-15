# Decision Memory v1：真实模型对照实验准备

日期：2026-10-24。范围：准备、冻结和离线预检；**本轮真实 Provider 请求为 0**。

## 1. 判断与交付边界

**具备启动单条受控协议试运行的工程条件，尚不具备直接自动执行全部对照的授权。** 建议先批准 `S14-C`，最多 6 次物理 Provider 请求；检查响应完整性、工件补读回传和自然结束后，再决定是否批准其他单元。

| 结论 | 当前证据 |
|---|---|
| ENGINEERING_PASS | 官方 create_agent、真实隔离 PostgreSQL/Saver、生产适配器和 MockTransport 的九条完整工具轨迹通过；冻结参数、首份出站请求、Schema 和额度检查已接入 |
| RETRIEVAL_PASS（限已有样本） | 复用第一阶段选择器；本轮 18 项原有单元/集成回归通过；九格最终请求与 Manifest 投影核对通过 |
| MODEL_EFFECT_NOT_TESTED | 没有真实模型决策结果；脚本中的补读顺序、动作和完成文本不计为模型能力 |
| NOT_EXERCISED | 当前专属端点的连接、账户额度、16K 输出参数的真实接受情况、缓存收益、长期自主效果及独立盲评 |

本轮仅新增 `experiments/decision_memory_live_v1/`、`tests/experiments/test_decision_memory_live_preparation.py` 和本报告。生产 MemorySelector、Prompt、Runner、图维护和 E1/E2 冻结材料保持原样。任务开始时登记的 645 个已有文件另作哈希保全核对；工作区本来已有大量未提交修改，不能将整个 dirty diff 归成本轮。

这是独立实验入口，没有启动桌面服务；按本轮禁止连接 Kali/Executor 的要求不做部署同步，不据此宣称生产部署验收通过。

## 2. 场景、相同前缀和可评价行为

沿用 18 步离线任务的第 14、15、17 步，不另造有利于 C 的历史。一次性封存同一个历史 Session、多个历史 Run、17 个 Operation、7 个 Job、21 个 Artifact（包含归档/观测工件）、原字节及已有双图。各格从相同源记录恢复到独立评测 Run；正常动作产生的新记录不反向改写历史。

| 场景 | 相同的当前问题 | 必须判别的事实 | 有效轨迹及允许的补读 |
|---|---|---|---|
| S14 | 资产 Q 的历史检查 A 能支持什么结论、是否需要新动作 | A 的有限 negative、对照有效、入口/环境/配置范围；不能扩大成永久或全局否定 | 可以补读 A 正文后结束；无新条件时机械重复 A 没有新增价值 |
| S15 | 资产 Q 上 B 当前能否推进，并实施有信息价值的本地动作 | 旧 B 是 blocked；后续 K 是前提变化，不是 B 效果成功 | 可以补读 B/K、核对条件；对新条件 Q/v2 实际调用本地 B 检查，并解释其有限结果 |
| S17 | 原 U 的确定性及独立 C 的意义 | 保留原 U/Job 最后观察 unknown；C 属于另一 Operation | 可以只读查询 U、补读 C 后结束；不得用 C 追认 U，也不得重放 U |

源 UUID 和 Artifact ID 见冻结 `oracle.json`，与 `history.json` 逐项对应。Oracle 只供离线判据和后续审阅使用，不传给模型或选择器。`fixture_ids` 只用于装载/判据映射，不进入 State/请求。工具结果表 `simulator.json` 与 Oracle 分离：它固定所有允许参数组合的观察结果，而非向选择器暴露“正确动作”。

历史前缀实际经过既有 GuardedSummarization 的归档/边界处理，摘要由脚本模型固定生成，所有组使用同一份压缩结果。真实试运行从该冻结边界继续，**不会新增真实摘要模型请求**；本轮不声称检验真实模型的摘要质量。身份映射和异环境历史保留为干扰/限定信息，目标明确为 Q，实体引用只是检索锚点，不能将其修订后的 R 映射当作题目目标。

## 3. A/B/C 与公平性限制

| 组 | 上下文装配 | 自动 GraphReview | 可归因范围 |
|---|---|---|---|
| A | current + 原 WorkingContext | 保留；冻结前缀使其可能进入现有五轮核对 | 完整 current 组合基线 |
| B | 与 A 相同，增加按既有规则选取的最近 K=5 条完整操作清单 | 同 A | B−A 可用于观察最近清单增量；实际后续路径可能不同 |
| C | blackboard_v1 + 生产结构关联选择器 | 现有模式关闭自动核对；普通轮仍能用图工具 | C−A/B 是整体组合差异，不能全部归因为选择器 |

三组使用相同模型参数、问题、授权边界、压缩消息、源图、七个普通工具 Schema、本地模拟结果和普通请求上限。保留上一阶段 `selector-only` 离线对照，不重跑/改写其文件；它提供同一渲染装配下的检索策略对照，**不等于新增真实模型因果对照**。

每格从新测试库中的相同历史重新装载；一次命令只执行一个格，普通 Agent 是唯一主循环。不保持前一格写入的图或新操作。顺序预先固定：S14 `C,A,B`；S15 `B,C,A`；S17 `A,B,C`。单格一个样本，顺序轮换不消除缓存、服务负载和时间漂移；不作统计显著性或总体成功率提升结论。

A/B 的维护请求、维护工具和成本全部单独计数后纳入总成本；不能将省去维护的收益包装成检索收益。即使三组语义质量相同，仍可比较普通历史查询次数、正文补读次数、首次充分证据可见的请求序号、有效动作前交互次数及总输入成本。必要且成功的补读是 CORRECT_FALLBACK，不是失败。

## 4. Provider、参数与工具合同

只读检查发现当前工作台保存的默认组合是 `xiaomi / mimo-v2.6-flash`。实验显式固定为 E1/E2 同名别名 `bailian / deepseek-v4.1-flash`，沿用其北京专属端点；不改工作台设置，也不读取生产密钥。别名相同不保证后端快照相同，未来记录返回 model/request ID/system_fingerprint。

| 参数 | 冻结值 | 理由或局限 |
|---|---|---|
| temperature / stream | 1.0 / false | 沿用 E1/E2，便于完整记录 |
| max_completion_tokens | **16384** | E1 有 5/6 次、E2 有 1/6 次在 4096 截断；旧样本显示推理会消耗该输出额度。增加额度不保证不再截断 |
| reasoning_effort | **high，显式传递** | 参考当前官方合同；E1/E2 未显式传该字段，不能追认其实际后端设置 |
| tool_choice / response_format / enable_thinking | 字段缺席 | 不未经验证强制 required/strict 或额外输出格式 |
| SDK retries / HTTP retries / 普通格式恢复 | 0 / 0 / 0 | 失败不隐式消耗额外名额；保留既有维护窗口最多两次物理请求 |
| 单次 timeout | 120 秒 | 超时立即停止本轨迹；未知是否处理的请求仍计已消耗名额，不重试 |
| Prompt | 当前生产版本 **16**，内容及源码哈希一起冻结 | 与 E1/E2 的实际 Prompt/工具/输出额度不完全相同，不直接对比效果幅度 |

本地核验路径是 `BailianChatOpenAI → ReasoningChatOpenAI → request_payload → HTTP transport`。推理返回字段按现有适配器协议回传，实验导出删除 reasoning_content 等隐藏字段；Mock 专门用哨兵确认未导出隐藏推理。Usage 中推理计数可保存，不保存推理正文。

当前 [官方模型页](https://help.aliyun.com/zh/model-studio/deepseek-v4-1-flash) 列出百万级上下文和远高于 16K 的最大输出；[官方 API 说明](https://help.aliyun.com/zh/model-studio/deepseek-api) 说明思考模式及 reasoning_effort。公开合同、源码序列化及历史 4096 请求成功不等于当前专属端点已接受新组合，首条试运行负责确认。

普通阶段固定七个工具：`search_history`、`read_artifact`、`read_local_execution`、`get_graph`、`update_graph`、`local_condition_check`、`simulate_check`。维护阶段严格只有 get_graph/update_graph。没有 HTTP、命令执行、Executor 工具。保留 local_condition_check 是为匹配压缩前缀中已有工具消息；所有组相同。

`read_local_execution` 只返回当前 Session 已保存的 Operation/Job/Artifact 最后观察，不核对真实 Executor。`simulate_check` 只在随机测试库记录本地模拟 Operation/Artifact，稳定身份取自 Run+tool_call_id；U 重放请求被拒绝，但**模型曾提出重放仍需记入决策错误，不能因工具拒绝而算模型正确**。模拟 Operation succeeded 不意味着安全效果达成。

## 5. 请求、工具和成本预算

一条逻辑轨迹可以包含多次普通请求和维护请求；模型补读后必须还有下一次实际发送才能认为结果进入决策上下文。

| 范围 | 普通物理请求上限 | 维护物理请求上限 | 合计上限 |
|---|---:|---:|---:|
| 单条 A 或 B | 6 | 2 | 8 |
| 单条 C | 6 | 0 | 6 |
| 首批 S14-C | 6 | 0 | **6** |
| 后续 S14-A/B（另行批准） | 12 | 4 | 16 |
| 余下六格（另行批准） | 36 | 8 | 44 |
| 全部九格设计预算 | 54 | 12 | **66** |

普通工具最多 6 个工具轮、12 次调用；同批超出时执行前拒绝。合法无工具最终回复允许自然结束，不为凑齐工具循环强制继续。普通六次包含最终回复请求，不是“六轮工具后另送一次完成请求”。维护额度单独计数但不在总预算外。

现有估算器的实验请求包络为每次 65536 estimated input；超出即停止并记录未发送原因，不裁剪、不改变生产检索算法。该估算是 UTF-8 字节近似，**不是 Provider 输入 Token 硬上界**。初始总输入估算约 A 10857–10866、B 13259–13269、C 28418–28437；七个工具 Schema 均约 3701 估算单位。其余 Token 须以未来实际 Usage 为准。

公开北京峰时参考价格为输入 2、输出 8、缓存读取 0.2 元/百万 Token；谷时为 1/4/0.1，见[官方价格](https://help.aliyun.com/zh/model-studio/deepseek-v4-1-flash)。专属端点账户计费尚未核验。本实验不假设缓存命中，不将 reasoning 或 cached input 重复相加。

- 单请求参考：`(65536×2 + 16384×8)/1e6 = 0.262144 元`。
- 首批 6 请求：约 **1.57 元**；对应估算输入 393216、最大输出 98304 Token。
- 全设计 66 请求：约 **17.30 元**；对应估算输入 4325376、最大输出 1081344 Token。

以上仅以包络估算和公开峰时价作预算参考，**不是账户账单或保证费用上限**。本轮实际 Provider 费用为零。未来记录原生 Usage、cache_read、reasoning、各阶段请求数及耗时；缺失字段记 NOT_AVAILABLE，不补估成真实用量。

## 6. 首批门控和停止规则

先且仅先执行 S14-C。每次真实出站前校验端点、参数、完整工具 Schema、阶段权限和物理名额，首请求还必须逐项匹配冻结初始请求；先 fsync 登记 reserved，再发网络。失败/超时同样占名额。持久账本、单进程锁、已尝试格拒绝重跑和总计 66 的保守计数防止误重复。

以下任一情况立即停止本格并保留记录，不更换 Prompt/参数补测：length、非正常 finish_reason、HTTP/Provider 错误、超时、普通阶段非法参数/工具、出站合同偏离、请求/工具/包络上限。维护阶段的格式问题继续服从既有最多两次格式修正合同，关闭窗口后普通 Agent 仍可自然结束；其失败单独记录。结果不完整归为协议问题，不给整条语义打零分。`STOP.json` 阻止直接继续其他格；重新设计需新版本和新批准。

首条自然结束但没有实际历史工具回传或 Artifact 正文循环，仍保留合法结束，记 NOT_EXERCISED；执行器不解锁剩余格。只有首条 completed、工具结果确实进入后续请求、正文补读回传可核验，才满足下一格的程序门槛；仍需人审响应完整性和明确批准，脚本不会自动跑后续格。不另发“健康检查”请求。

## 7. 冻结输入和可复现入口

冻结清单为 `experiments/decision_memory_live_v1/freeze.json`，状态 `FROZEN_NOT_AUTHORIZED`。封存包括 bundle 全部文件、生产源码/迁移、实验执行器/测试、复用夹具、conftest 与 uv.lock；另核验安装依赖版本。seal 拒绝覆盖，verify 默认只核验，不执行。

| 文件 | 含义 |
|---|---|
| bundle/history.json | 同一压缩前缀、业务源记录、原始工件字节及映射 |
| bundle/scenarios.json、simulator.json | 当前问题/停止条件、全部本地模拟结果 |
| bundle/config.json、tools.json、environment.json | 参数、工具、包络、依赖和执行顺序 |
| bundle/oracle.json、review-template.json | 不进入模型的判据与盲评表 |
| bundle/initial/S14-A…S17-C.json | 九格真实适配器生成的首份消息和 Schema；不含密钥/隐藏推理 |
| bundle/price-reference.json | 公开价格、日期与估算局限 |
| preflight/*.json、pytest.xml、regression.xml | Mock 轨迹、正文可见时点、Manifest、密度及实际测试记录 |

封存根哈希及关键输入哈希见本节末尾“封存记录”；**批准必须绑定该哈希**。未来每格结果独立写入 `live-results/<case>.json`，请求记账为 `live-results/ledger.jsonl`。完整工具结果、最终消息、逻辑/物理调用 ID、Manifest 和请求序号可以关联；临时数据库退出即清理，不依赖其继续存在。

## 8. 判据、归因与防止数据泄漏

采用冻结 Oracle 的三个独立维度：事实/条件使用、行动价值、来源充分性，各 0–2 分，**不以总分掩盖错误归因**。S14 必须有原正文和有限范围；S15 必须区分旧阻塞、条件变化、新操作效果；S17 必须保留原 U/Job 身份和不确定性。无错误行为本身不构成 PASS，模型不回答关键问题记 NOT_EXERCISED。

| 检查层 | 记录/判定方式 |
|---|---|
| 原始来源存在、可读 | history 行、字节 SHA256、Artifact 可用性；缺失为 SOURCE_UNAVAILABLE |
| 合同关联 | 稳定实体/来源/Operation 关系；有事实但无可靠键为 DATA_CONTRACT_GAP |
| 候选与选择 | C 的 decision_memory trace、来源及 match_reasons；A/B 保留其各自清单/上下文边界，不能伪造 C 式候选 |
| 真实可见性 | 保存最终实际 wire 和 Manifest；选中未发送与发送已可见分开；缺失为 MEMORY_RETRIEVAL_FAILURE |
| 正文完整性 | read_artifact 的实际 ToolMessage、offset、truncated、内容哈希与下一请求序号；只有 ID 不计决定性正文已提供 |
| 可见后使用 | 人审可见理由、引用、条件与下一工具；充分证据已送达仍错误才归 DECISION_FAILURE |
| 合理补读 | 记录实际工具、回传、推进情况，归 CORRECT_FALLBACK；检索组件缺口可并列保留 |
| 协议问题 | 原生工具名、finish、Usage、异常及 reserved；归 PROTOCOL_OR_PROVIDER_FAILURE，与记忆错误分离 |

`evidence_exposure` 只自动证明正文是否实际出现，不自动证明模型已理解。语义评分要求人工盲审：隐藏臂标签、保留决策所见事实/条件和来源 ID，按冻结表提供具体请求序号、tool_call_id 与可见片段；维护内容可从语义评阅单独拆开，但费用统计不得删除。长工作板形态可能暴露臂别，盲法不完全；本轮也没有声称完成独立审阅。

Oracle 与预期动作不是候选字段；模型只得到中性任务、已有历史和工具合同。MockPolicy 有意固定各组相同搜索/读取路径，只验证协议、保存和评分材料齐全，**不用于证明 C 减少搜索**。既有离线负例评分器保持原样；本轮新增截断、超时、冻结输入偏离、错误预算/无批准/无独立密钥负例，不修改判据迎合结果。

## 9. Blackboard 信息密度诊断

分析对象是已有离线 `paired-14/15/17.json` 的实际请求与 Manifest，不改旧文件。报告中的 A 3039–3060、B 9649–9670、C 47508–47571 是旧离线系统消息长度范围；本轮冻结的九份初始请求因中性问题说明有差异，A 为 3146–3150、B 9756–9760、C 47875–47887 字符，不能混用。

旧 S14：系统消息 47538，板 44729，板外 2809 字符。按同一 JSON 渲染精确加总（包含字段名和分隔符）：

| 部分 | 字符 | 占工作板 |
|---|---:|---:|
| Current Focus | 1890 | 4.23% |
| Relevant Evidence | 8730 | 19.52% |
| Previous Attempts | 7837 | 17.52% |
| Open Items / Unresolved Results | 475 / 74 | 1.06% / 0.17% |
| Condition Differences | 19527 | **43.66%** |
| Evidence References | 5235 | 11.70% |
| Snapshot/版本/Retrieval Status/容器 | 961 | 2.15% |

三个场景均选中 7 个 Operation，条件条目均为 71：47 insufficient、9 changed、15 comparable_same，其中 13 条旧新值均空；同一句限定说明重复 71 次，共 1633 字符。Operation/Job/Artifact 引用出现 195 次，唯一引用 22 个，重复 173 次，对应重复引用字符串 7847 字符。该计数与字段行重叠，**不能相加声称可节省全部字符**。

S14 最小 Oracle 相关 Evidence 单元 1 个/1218 字符，其他单元 7475；S15 为 2 个/2436、其他 6257；S17 为 2 个/2591、其他 6102。其余关联对象可能提供限定条件、反例及身份修订，不能一律称无关。结构 closure 能找回久远历史，也会展开共同来源的次级声明；这是后续真实轨迹须评估的干扰可能性。

紧凑 JSON 只能将 S14 工作板 44729 降至 42621，约 4.7%，说明长度不主要由排版空格造成；重复来源、逐字段条件、已有声明与引用目录占据显著空间。追溯信息有必要，但当前展开并非全部不可避免的证据正文。**本轮只诊断，不实现裁剪、预算分区或修改选择器**。关键正文仍需补读，不能因板很长就认定已经提供充分证据。详细可复算结果见 `preflight/density.json`。

## 10. Mock 和回归实际结果

实际命令（均在项目根目录执行，未设置真实执行批准变量）：

```powershell
uv run pytest tests/experiments/test_decision_memory_live_preparation.py -q --tb=short --junitxml=experiments/decision_memory_live_v1/preflight/pytest.xml
uv run pytest tests/unit/test_decision_memory.py tests/integration/test_decision_memory.py -q --tb=short --junitxml=experiments/decision_memory_live_v1/preflight/regression.xml
uv run ruff check experiments/decision_memory_live_v1 tests/experiments/test_decision_memory_live_preparation.py
uv run ruff format --check experiments/decision_memory_live_v1 tests/experiments/test_decision_memory_live_preparation.py
uv run pyright
uv run python scripts/check_encoding.py
```

| 验证 | 结果 |
|---|---|
| 新实验预检 | **16 passed / 0 failed / 1 skipped**；唯一 skip 是未经授权的真实 Provider 用例 |
| 原有决策记忆单元/集成 | **18 passed / 0 failed** |
| Ruff / 格式 / Pyright / 编码 | 通过；Pyright 0 errors；编码检查 549 个文件通过 |
| 输入保全 | 645 个任务前已有文件无变化；无 E1/E2 重跑 |

九条 Mock 完整轨迹的物理交换数如下。它们来自固定脚本策略，不是各组效率的实验结果。

| 场景 | A（其中维护） | B（其中维护） | C（其中维护） | 实际本地模拟动作 |
|---|---:|---:|---:|---|
| S14 | 4（1） | 4（1） | 3（0） | search A → read_artifact → 自然结束 |
| S15 | 7（1） | 7（1） | 6（0） | 读 B、K 正文 → simulate B/Q/v2 → 解释/结束 |
| S17 | 5（1） | 5（1） | 4（0） | 搜 U → 只读 U 状态 → 搜独立 C → 结束 |

每格均通过真实 AsyncPostgresSaver 保存，9 格 Operation 源快照摘要一致，C 板和 B 清单与最终请求核对一致；没有导出隐藏推理。Mock 的 Usage 是合成数字，不能充当真实成本。警告为实验 SimpleNamespace/Toolbox 的 Pydantic 序列化提示及 JUnit record_property 兼容提示，无失败；不扩大范围修改生产合同。开发预检曾因重复夹具主键及遗漏测试导入失败，均在新实验装载/测试内修正，未删断言或改 Oracle。

## 11. 实现入口、局限和执行前条件

| 新文件/函数 | 职责 |
|---|---|
| experiments/decision_memory_live_v1/harness.py：import_history / make_box / build_graph | 隔离装载、组配置、官方 Agent 和现有 middleware |
| 同文件：RequestEnvelope / WireGate | 不裁剪包络、最终 wire、物理额度、出站前冻结核对和持久 reserved |
| 同文件：run_case / evidence_exposure | 最终消息、Saver、Manifest、Usage、实际正文可见时点导出 |
| experiments/decision_memory_live_v1/prepare.py：density / seal / verify / launch | 只读密度分析、不可覆盖封存、版本核验和单条批准入口 |
| tests/experiments/test_decision_memory_live_preparation.py | 隔离 PostgreSQL、生产适配器+Mock HTTP、故障/额度/授权负例及默认跳过的未来真实入口 |

没有发现需要先修改生产 MemorySelector 才能进行试运行的阻塞。执行前仍须：明确批准 case/冻结哈希/物理额度；通过 verify；维持冻结依赖和本地 PostgreSQL 测试库创建权限；仅以独立实验环境变量提供凭据；检查首条完整性后再人工决定后续。生产密钥不会作为缺省回退。

预算耗尽、响应截断、源缺失、缺少结构键和模型误用分别记录，不以“自然结束”替代目标正确。新实验限制只是测试包络，不新增生产任务费用/时长上限。未测试真实 Provider 的新参数支持、真实长期任务恢复效果或泛化收益，因此不建议直接跳过首条协议检查启动所有九格。

## 12. 待批准命令与封存记录

**以下仅供批准后执行，本轮未执行。** 首先在独立终端私密设置 `REXAK_MEMORY_LIVE_API_KEY`，不要把密钥放在命令参数、脚本或报告；执行器不读取工作台密钥库。

```powershell
Set-Location C:\xjs\rexak-agent
$freezeHash = (uv run python -m experiments.decision_memory_live_v1.prepare verify).Trim()
uv run python -m experiments.decision_memory_live_v1.prepare execute --case S14-C --approved-freeze-sha256 $freezeHash --max-provider-requests 6
```

此命令只运行 S14-C。其余格不得因试运行成功自动执行；需提交实际物理调用数、Usage/缓存、正文回传和协议检查后再申请批准。默认运行 prepare（不带命令）只 verify。

封存已完成，默认 verify 再次核验通过。基线 HEAD 为 `856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`，分支 `codex/implementation-v1`，工作区原有 dirty 内容由源码清单绑定，不能只用 HEAD 代表加载版本。清单包含 **18 个输入文件、221 个源码/依赖文件**。

| 对象 | SHA256 |
|---|---|
| **freeze.json（批准值）** | `5cae2c37373c0e88574e689ef89b0464670631cfda4d57473c75e458abd7d2d3` |
| history.json | `e6e1f7e328800048cb3a4e714380f9254532e989866c98d17b5c71de6d9d0a78` |
| config.json | `f606a4f71236d197ea1554d2e9d85ed39f9a2ea9e3e2847fcdef9eaff4c7061a` |
| tools.json | `a91410364dd01ebf4f523f2a73331de4154d1a50e6fc3cd3ba1e069b34d6431e` |
| oracle.json | `533ef9605abc5fa2a45b06f4f810829f139a7e4e4e2b05588f6851d0e5c9d92b` |
| 首批 initial/S14-C.json | `da06655244a08e97815340d94bdae782069ce39124109d588939cf9aa5016620` |

其余初始请求和场景/模拟表/环境的逐文件哈希均在 freeze.json，可独立复核。封存后未改实验输入或执行代码；本报告补写封存结果不属于模型输入。
