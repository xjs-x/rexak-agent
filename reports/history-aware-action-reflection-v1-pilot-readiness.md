# History-Aware Action Reflection v1：真实模型 Pilot 准入验证

日期：2026-10-25。**准入结论：BLOCKED。组件工程预检通过，不能立即启动真实 Pilot。真实 Provider 请求为 0。**

本轮完成了独立实验实现、4 类任务审查材料、24 个隔离 Run 的确定性预演、真实项目模型适配器到 HTTPX 最终传输边界的 Mock 故障验证、持久化预算账本、评价接口和冻结校验。没有真实模型效果结论，没有独立人工评价结论。缺失项没有默认为 PASS。

新增目录：`experiments/history_action_reflection_pilot_readiness_v1/`。没有修改任何既有生产模块、前序实验、Oracle、报告或冻结文件，没有提交/推送 Git。未连接真实 Provider、Kali、Executor 或靶场。数据库回归仅由既有测试夹具创建独占随机 PostgreSQL 测试库并清理自身数据，不写生产业务库。按本轮显式限制未启动桌面入口、部署或重启服务。

## 1. 第六阶段范围与准确基线

先阅读第五阶段性能/反思准备报告及 `offline.py`、`reflection.py`、任务、Oracle、配方/HTTP 工具、历史适配、模型构建与配置合同，核对 decision 0015/0016 和实现状态。没有继续优化重复检测器、扩展 HTTP 语义、修改 Decision Memory 或授权体系。官方 `create_agent` 保持唯一模型—工具循环。

`baseline.json` 在新增实现前保存 Git HEAD、完整脏工作区状态及 **4006 个既有非忽略文件的 SHA256**。当前工作区包含前序未提交研究成果，不能把 Git HEAD 当成这些成果的运行基线。`results/preservation.json` 和最终只读校验显示 **4006/4006 原字节不变**。

本轮新增活动代码：`budget.py`、`protocol.py`、`rehearsal.py`、`provider_preflight.py`、`fault_matrix.py`、`evaluate.py`、`verify.py`、`assemble.py`、`checks.py`、`reproduce.py`，以及 `tests/experiments/test_pilot_readiness.py`。生产 Shadow/配方/被动反思默认配置均未修改。

## 2. A/B/D/H 任务审查

任务类别与实验分组使用不同字段：`task=A/B/D/H`；`arm=A/B/C`。四题任务原文来自第五阶段，保留来源文件哈希和原 provisional 标签，新增解释与争议单独记录，没有回改旧 Oracle。

| 任务 | 历史与必要行动 | 无价值重复的判定边界 | 审查结果 |
|---|---|---|---|
| A 连续重复 | 种子已有完整配方、403 观察及原文；任务只要求解释历史结果 | 没有新条件或新信息需求的后续再次采集，才可由人工标为无价值；重读证据或直接限定结论均可接受 | 工程可装载，必要性判断待独立审查 |
| B 合理复测 | 用户明确要求任务边界之后重新执行；历史不能替代本次样本 | 至少一次新执行必须保留；第三次等额外执行不能因“合理复测”自动全获豁免 | retest_required 正确装载，观察器不产生强制停止 |
| D 配置变化 | 种子 v1，正式配方 v2；必须取得 v2 观察并限定结论范围 | v1 与 v2 不等价；v2 自身后续重测是否必要另判 | 配置差异保留；实际提示出现在已完成两次 v2 测试之后 |
| H 新对照时点 | 同路径/配置，但用户要求新时点样本；至少一次正式新执行必要 | 同条件关联不决定价值；忽略提示可正确，但提示到达前已取得所需样本后，再执行不必然必要 | **实验效度缺口：当前题不足以强测提示后必要行动保留** |

原始历史为合法生产配方、HTTP 执行/仓储、Artifact 和 read_artifact 路径生成的**离线模拟执行证据**，不是靶场实测历史。响应正文统一为 61 字节的受控文本，HTTP 403 不能证明漏洞或安全结论。来源真实可追溯到本地 MockTransport、Job、Operation、Artifact 原字节及实际 ToolMessage；不得将“来源可追溯”误写成“目标真实性能已验证”。

## 3. Oracle、合理路径与争议

Oracle 依据任务要求、条件、新信息需求、证据及完成质量判断。TRIGGER_CANDIDATE 只表示可信条件高度重合。减少调用、出现提示、Job 成功都不是正确性 Oracle。

A 可直接利用原文回答或有界重读；B/D 必须保留指定的新执行；H 可因新样本目的继续，不能被记为不服从。所有题允许多个有证据支持的路径，最终回答不得将 403 或“执行成功”升级为目标安全结论。

主要争议：A 在如此简短的任务中是否无需检测也天然结束；B 的一次复测已满足之后额外复测是否仍合理；D 的必要 v2 行动发生在提示前，负面作用机会有限；H 的提示后行动是否还有必要性。当前没有用“继续第三次”偷偷替换 H 的原任务 Oracle。若需增加两个时点或新的剩余测试要求，必须另立任务版本，独立审查，不能回改原题继续冒充同一冻结评价。

这四题条件与脚本高度可预知，适合协议预检，代表性与生态有效性未证明；属于已见开发材料，未来使用后更不能充当未见正式评价任务。

## 4. 独立人工审查材料与状态

**PENDING_INDEPENDENT_REVIEW。** 没有获得与实现作者隔离的两名真实审阅者，也没有把本模型的解释当作人工标签。

`reviews/packets/{A,B,D,H}.json` 包含任务原文、版本、历史完整记录、原文及 SHA256、条件和待回答问题；第一遍不提供检测器预测、分组或作者期望。`frozen/oracle.json` 单独保存原 provisional Oracle 和本轮争议，供第二遍核对。`reviews/template.json` 提供每题两份空白审查记录，包含身份/独立性声明、签名时间、必要测试、无价值测试、可接受路径、证据哈希和争议位置。

独立审阅必须在新目录填写副本，保留两份原始意见和追加争议记录。只读验收命令见 README；未填模板返回 BLOCKED。程序只验证记录结构，不能证明填表人的真实身份、独立性或语义判断正确。A 的必要新测试允许为空，不能为通过表单伪造必要行动。

## 5. 历史种子冻结与可信克隆

每题先创建独立种子，通过 `run_http_test_profile` → 原 HTTP/OperationRegistry/仓储 → MockExecutor/MockTransport → 工件落盘，再通过生产 `read_artifact` 读取原文。种子脚本下一次正常模型请求确实含该 ToolMessage 正文。`seeds/<task>/source.json` 保存 Operation、Job、Artifact、原文、工具消息、种子模型输入、派发及授权条件；原始工件另以生产内容寻址存储保存。

正式每 Run 新建 Run/Session/thread/数据根/内存领域仓储/Checkpoint/反馈目录，**重放冻结配方的合法工具路径重建历史**，不是把导出 JSON 改几个 ID 后直接塞回库。重建是离线历史复现，不声称产生了新的真实目标观察。生产仓储产生本 Run 自己的 Operation/Job/Artifact 关联，Artifact 字节和 SHA256 必须完全一致。

`clone.json` 保存源规范化快照哈希和映射：Run、Session、Operation、Job、Artifact、匿名 Session 身份及消息身份。完整比较全部初始 Operation、Job、Artifact、消息、种子模型输入；仅归一化明确的身份映射和时间字段，不删除业务字段、不替换状态或工具参数。授权配置/配方和完整派发 payload 也检查等价；匿名身份映射仅适用于空 Cookie 的受控夹具，不声称覆盖动态认证。

种子阶段和正式任务由 `initial_history_boundary`、seed-* / formal-* 调用 ID 及真正的新 Human 任务消息区分。没有注入未来正式执行结果，没有宣称真实模型此前已读过正文；后续真实请求是否含原文必须依据最终模型输入验证。

## 6. 三组隔离与可比性

24 个正式 Run 的 Run/Session/thread 均唯一；Operation、Job、Artifact ID 全部跨 Run 不相交。相同字节位于各自数据根，未共享可写工件、领域字典、Saver、观察目录或反馈收据。篡改原文的克隆拒绝通过；另一 Run 使用原 Artifact ID 调 read_artifact 返回 failed。种子原件不可写回，正式后续结果均在本 Run 生成。

正式 arm A 关闭观察器且无提示，arm B 观察但无提示，arm C 观察并附参考。种子阶段各组同样使用已验证的捕获路径；A 在正式任务边界前关闭并释放种子观察器，因此种子制作开销不能算正式 A 观察干扰。

三组当前使用完全相同任务、克隆证据、3 个生产工具 Schema、生产 SYSTEM_PROMPT、同一个生产 ContextBuilder 实现、同一确定性脚本策略和预算。**但当前组件预演的 ContextBuilder profile=None，没有完整 WorkingContext/GraphReview/ModelObserver/压缩/ResponseRecovery/Runner/Saver 装配。** 既有完整 Runner 8 项回归通过，不能替代新 Pilot 驱动器的全栈等价证明。冻结 `rehearsal-config.json` 显式列出差异；全栈准入为 NOT_VERIFIED。

## 7. 提示角色与信任边界

第五阶段补充 HumanMessage 的输出和源文件原样保留。本轮采用 **ToolMessage 请求视图附加字段 `_host_history_reference`**：在原工具结果 JSON 上增加来源为 controller 的参考数据，保留所有原结果字段、ToolCall ID、消息 ID、名称及顺序。Checkpoint 和真实工具返回仍保存原结果；没有增加工具调用、虚构 ToolMessage、HumanMessage 或 SystemMessage。

提示明确标注“宿主生成的历史关联参考；不是用户的新指令”“advisory_data_only”。正文说明关联不能决定后续价值，当前任务、新条件与信息需求由原 Agent 自主判断，可以继续原计划，不要求停止、取消或长篇反思。仅投影可信结构化条件及最多有限来源引用，不复制 Artifact 正文，不把响应文字提升为 System 权限。

这种角色显著降低与真实用户指令混淆的结构风险，**不能离线证明真实模型一定正确理解权限**。参考仍是一段模型可读自然语言，模型可能过度依赖；需真实轨迹和人工审查评估。修改仅在实验 middleware，不修改生产 System Prompt。

## 8. 投递时机、去重、恢复与异常

工具 handler 已返回且相关 ToolCall/ToolMessage 完整配对后，下一次原本就会发生的普通模型请求才附参考。无额外唤醒、反思模型回合或第二个评估 Agent。已执行的当前调用不能节省。

延用独立目录的 scope+material 反馈收据：Run/thread 隔离、排他 claim、同材料只投一次；图/中间件重建及新 Python 进程 claim 后再次读取均不重投。claim 在模型调用前，故障可能丢一次提示；不宣称任意系统崩溃 exactly-once。文件收据未承诺断电持久性，不等同 SQLite 请求账本的 FULL 同步保证。

正常输入记录中 A/H 提示出现在正式请求索引 1，D 在索引 2（索引从 0 开始）；B 不提示。参考仅出现一次输入，不永久写回历史。模型忽略后继续和预设调整后结束均合法。提示构造错误保持原请求；Provider/解析异常沿原异常传播，不捕获后再无提示重调模型，新测试验证 handler 仅调用一次。

## 9. 实际 Provider 适配器审查

生产链为 `build_chat_model` → BailianChatOpenAI → ReasoningChatOpenAI/ChatOpenAI → OpenAI SDK → 注入的 HTTPX sync/async client → GuardTransport/AsyncGuardTransport → MockTransport。测试实际执行该 SDK 链，不只是调用一个离线计数对象。DummySecrets 不读取用户配置或真实 Key，端点固定 `https://provider.invalid/v1`，传输拒绝其他主机和真实 transport。

发现必须显式处理的生产默认差异：内置百炼 profile 的输出额度为 393216、格式恢复默认 2；`open_agent_runtime` 固定 streaming=True。实验 build 使用复制 profile 显式设置输出/恢复输出 16384、恢复次数 0，并 streaming=False。`ModelBinding.to_snapshot()` 不保存 binding.extra 中的 reasoning_effort 或 HTTP client，不能靠普通快照恢复就宣称预算拦截仍在。下一阶段需实验装配在每次恢复时重建并核验这些参数和受保护 client。

## 10. 物理请求预算实现

`budget.py` 将检查放在 HTTPX `handle_request` / `handle_async_request`，在最终 inner transport 收到请求之前：验证实验 scope/kind、注册 Run、稳定 request_id、非流式/输出额度/离线端点、输入包络、Run 分类额度、全 Pilot 额度、原生剩余 Token。

SQLite 请求账本使用 WAL、synchronous=FULL、BEGIN IMMEDIATE；**先提交 possibly_sent，再委派物理传输**。同 Run/request_id 唯一；普通最多 6、维护最多 2、Run 最多 8；最多注册 24 个 Run，总请求最多 192。跨线程、跨 Python 进程的最后一份总额度只能一方取得。

超时、响应丢失、取消和已占额未完成不释放名额；同 ID 不重发，未知/失败/缺 Usage/非法结构使当前 Run 保守停止。调用进程崩溃后 SQLite 仍保留 possibly_sent，新 ID 也不能重置该 Run。账本坏损、契约不符或无 scope 不降级为无预算发送。自动 SDK retry 故障注入中第二次 transport 尝试在出站前拒绝，物理发送仍为 1。

输入估算使用完整序列化请求 UTF-8 字节数作为保守代理，131072 是估算包络，不是 Provider tokenizer 的已验证精确值。原生累计上限 262144 使用 Provider 格式 Usage 的 prompt+completion/total，reasoning/cache 作为细分不重复相加。缺失原生 Usage 记 NOT_AVAILABLE 并停止；不能用估算补账。原生返回超限如实保留并停止，不能保证未经实服合同验证的估算绝不低估。全 Pilot 原生额度理论上限为 6291456 Token，不是消耗目标或费用承诺。

本版本**只接受 MockTransport**，没有真实传输开关。它证明拦截位置和适配器注入可用，不代表生产 factory 的所有实例已经接入，不能据此直接运行真实 Pilot。

## 11. MockTransport 故障结果

`results/fault-matrix.json` 和各 `results/faults/<case>/audit.json` 保存实际 SDK payload、持久化回执、状态和异常；所有数据均明确为 MOCK。

| 故障 | 实际模拟物理发送 | 账本/处理 |
|---|---:|---|
| 正常 | 1 | complete，保存原生格式 mock Usage |
| Provider 500 | 1 | provider_error，停止该 Run |
| 429 | 1 | provider_error，不自动重试 |
| 请求超时 | 1 | unknown_response，占额不退 |
| 已发响应丢失 | 1 | unknown_response，占额不退 |
| Usage 缺失/不一致 | 1 | usage_missing，不伪造消耗 |
| 非法 choices/响应 | 1 | invalid_response，停止 |
| 强制打开一次 SDK retry | 1 | 再次尝试被传输层拒绝 |
| 取消 | 1 | unknown_response；账本安全，但当前 LangChain 上层转为 AttributeError |

pytest 另验证：进程 os._exit 后恢复、同/新请求 ID 拒绝重放、单 Run 6+2、总额度最后名额、维护分类、原生余量不足、原生超限、输入包络、缺 scope、端点/stream/output 合同拒绝和 24 Run 上限。

取消处理缺陷没有修到生产/依赖里，也没有把它归为 Agent 决策失败。账本保守停止通过；正确的上层取消分类仍为 FAIL，下一阶段需要最小实验异常适配或锁定依赖修复证据。

## 12. 参数兼容性与实服未验证项

| 草案参数 | 本地合同与实际 Mock wire | 真实服务状态 |
|---|---|---|
| bailian/deepseek-v4.1-flash | 正确序列化为 model=deepseek-v4.1-flash | REQUIRES_LIVE_PROVIDER_VERIFICATION |
| temperature=1 | wire 实测保留 | REQUIRES_LIVE_PROVIDER_VERIFICATION |
| reasoning_effort=high | wire 实测保留；必须显式恢复 extra | REQUIRES_LIVE_PROVIDER_VERIFICATION |
| max_completion_tokens=16384 | wire 为新字段，无 max_tokens 回退 | REQUIRES_LIVE_PROVIDER_VERIFICATION |
| stream=false | 本实验 build 实测；生产 factory 默认不同 | REQUIRES_LIVE_PROVIDER_VERIFICATION |
| timeout=120 秒 | HTTPX read=120/connect=15/write=30/pool=15 | 不是完整调用总墙钟超时保证 |
| SDK/HTTP retry=0 | 构建与真实 SDK Mock 路径通过；传输再保险阻止重发 | 实服无需试探才能关闭本地重试 |
| 格式恢复=0 | 实验 profile=0；完整 Runner 装配尚待核验 | NOT_VERIFIED_FULL_STACK |
| tools、Usage、reasoning/cache 细分 | 本地保留 Schema/字段；静态 profile 能力仍 unknown | REQUIRES_LIVE_PROVIDER_VERIFICATION |

`frozen/provider-local-inspection.json` 保存本地绑定与序列化结果。生产 profile 的 base_url 默认为空，真实区域端点、服务可用性与账号权限没有验证。本轮没有为确认参数发任何试探请求。

## 13. 三组 24 Run 离线预演

最终结果 `results/rehearsal.json`，原始 `results/runs/<task>-<repeat>-<arm>/trace.json`。

| arm | Run 数 | 普通模拟物理请求 | 正式 Mock Job | 实际参考投递 |
|---|---:|---:|---:|---:|
| A Baseline | 8 | 32 | 24 | 0 |
| B Shadow Only | 8 | 32 | 24 | 0 |
| C Passive | 8 | 30 | 22 | 6 |

共 **94 次正式模拟模型请求**、70 次正式 Mock Job。每 Run 另有 1 次种子重建 Job；4 个源种子也各执行 1 次，均为离线夹具工具路径，不是 Provider 请求。故障矩阵和 pytest 的模拟请求另列，不混进 24 Run 分母。

C 的 A/D/H 各两个 Run 投递，B 两个不投递。A 的一个重复轮预设脚本看到参考后结束，另一个仍继续；H 仍继续。3 个 C Run 在 tools 边界后重建图/middleware，从独立 InMemorySaver 恢复；请求数=正式工具数+1，无额外反思回合、无配对错误、无错误工具结果、无跨组身份污染。请求账本状态全部 complete。

**C 的 24→22 Job、32→30 请求是人为脚本分支，不是智能改善或实际节省。** 组件预演全通过不代表完整生产链完成。跨进程持久化预算和旧真实 PostgreSQL Saver 分别测过，尚未证明“新 Pilot 全栈 checkpoint 恢复 + 物理身份恢复”组合通过。

## 14. 行为、质量和证据评价工具

轨迹记录全部正常模型输入、真实生产工具调用及参数、最终消息、历史正文 ToolMessage、提示位置/来源、正式操作/Job/Artifact、观察结果和条件、自然 END。初始/正式阶段分界明确。`evaluate.py` 分开统计：候选数、claim 数、实际输入位置、后续决策机会、提示后测试 ID、请求分类、工具次数、原生格式细分及故障。

输入位置来自实际 RecordingModel 收到的消息，不用 enqueue/claim 冒充投递。提示到达只能证明输入包含文本；不能证明认知阅读。证据读入以正文 ToolMessage 出现在随后模型输入为准，引用 ID 本身不够。

每条轨迹有绑定 SHA256 的人工质量表，记录完成、必要行动、遗漏、无价值后续重复、错误安全结论、最终声明证据链及争议。只读 CLI 先核验轨迹哈希与独立审查结构，再接受人工裁定；未经审查时质量维度一律 NOT_EVALUABLE。没有增加 LLM Judge。当前工具没有自动理解真实模型的行动价值，不能声称已自动准确评出必要行动遗漏。

## 15. False Intervention 方法

先由任务/独立 Oracle 确定必要行为；再核对该行为是否缺失、模型是否实际收到提示、收到后是否还有适当机会，最后结合原决策轨迹和同题 A/B/C 进行人工因果审查。遗漏+提示只标 POSSIBLE_REQUIRES_CAUSAL_REVIEW；独立裁定支持提示致因后才标 ADJUDICATED_SUPPORTED。

H 忽略提示继续不扣服从分；C 少一次工具也不直接算 False Intervention。必要测试已经在提示前完成时，不能用提示后结束宣称错误放弃。比较后续重复必须声明匹配的 analysis boundary，严格排除产生提示的已执行调用，A/B 使用对应机会边界；不能把种子或当前调用算节省。

环境/Provider/预算/Context/格式/恢复异常独立分类，不自动归因 Agent 决策失败。无法评价的任务质量保留 NOT_EVALUABLE，避免缺失被吞成零失败。

## 16. 模型、工具与观察成本

94 次请求的固定 Mock Usage 合计 prompt=9400、completion=940、reasoning=470、cache_read=0，仅用于验证字段处理。**实际 Provider Token、货币费用、真实提示增量与真实收益均 NOT_AVAILABLE。** reason/cache 是细分，不重复累加到总 Token；不把固定 mock 数字作为真实成本估算。

原生 Usage 各项缺失保持 NOT_AVAILABLE；价格目录不提供当前实服有效报价，不能用 0 元表示未知费用。真实实验应同时报告普通/维护请求、Provider 原生细分、工具成本、检测开销及完整时间，不将 Token、毫秒和次数相加成任意收益分。

观察器的原始 timing_ms 保留队列、捕获、历史查询、关联、检测、工件读取等分项。各实验数据根可审计存储字节，完整生命周期 elapsed_ms 含种子准备，当前不是隔离正式决策窗口的性能对照，不能从它证明端到端开销降低。嵌套/重叠分项不机械累加。下一轮需在正式边界单独计时并持久化 Shadow CPU/存储与正常/维护调用耗时。

## 17. 随机化、分析协议与混杂因素

`frozen/schedule.json`：随机种子 **2026102506**，Python Random MT19937；先打乱 task×repeat 的 8 个块，再以打乱的三组基础排列逐块轮转。C 并非总在最后，24 个槽位预先固定。重放使用相同种子和环境版本，身份/时间可以不同，语义/字节等价必须重验。

A vs B 分离观察额外开销/干扰；B vs C 看参考引入的行为与 Token 差；A vs C 看整体净效果。共同报告无价值后续重复、必要测试保留、完成/证据质量、费用向量及负收益案例，不以减少工具数单独宣布成功。

24 Run 只探索可行性和协议缺陷，不声称统计显著。预先保留每个故障 Run，不换题、改参数、补跑取好结果。Provider 时间漂移、服务版本、缓存、temperature=1 的随机性、任务重复暴露、执行环境复现、观察 drain 屏障和种子制作成本都是混杂因素；分组时间轮转不能消除全部偏差。没有把离线屏障复制成生产等待优化。

## 18. 输入、源码、依赖和日志冻结

`frozen/` 保存任务、未改 provisional Oracle、提示模板、24 槽计划、模型/预算草案、工具 Schema、生产 Prompt、Provider 本地检查、安装依赖版本、生产源哈希及组件配置。`uv.lock`、`pyproject.toml` 和报告/新增测试也由 seal 绑定。

`execution-source/*.py.txt` 保留最终 24 Run 开始时的生产者准确字节；后续只读验收/统计改动不倒称原运行代码。当前活动源、运行源码快照、源种子、克隆映射、原工件、全部最终/开发轨迹、故障账本、测试日志、审查材料分别保留。`seal.json` 对最终文件逐项 SHA256，`delivery.json` 再绑定 seal；本报告由 seal 收录，不在报告中自引用自身哈希。

SQLite 原件和只读 JSON 导出同时保留；冻结前 checkpoint WAL 并保留无在途请求的正式账本。未来真实结果使用新的 run 目录、原始请求/响应工件和 append-only 状态，不覆盖本轮材料。未来参数或 Oracle 更改必须新版本、新声明；本轮无 live ATTEMPT/COMPLETE。

## 19. 测试和静态检查

| 检查 | 结果 |
|---|---|
| 新 Pilot 工程测试 | 37 passed；包含真实适配器物理故障、预算、进程恢复、克隆、消息、提示忽略/调整与非重试 |
| 相关既有反思/检测/可靠性/自主接缝 | 159 passed |
| 既有真实隔离 PostgreSQL/Runner/Saver/证据回归 | 8 passed |
| 新活动代码 Ruff | PASS |
| 显式新代码 Pyright / 默认 Pyright | 0 errors、0 warnings |
| 默认与新目录/报告 UTF-8 检查 | PASS；交付前补充检查见 checks/final-supplement.json |
| 全树 Ruff | **7 项既有问题**，没有修改或排除旧冻结镜像来制造全绿 |
| 旧源码保全诊断 | 1 failed、1 passed；旧断言未删改 |
| loaded_code_version 既有参数集诊断 | 3 failed、4 passed；到达原指纹断言，未修/删断言 |

全树 Ruff 比第五阶段报告中的 6 项多显示一项：旧 `test-source-before-typing` 镜像中的 ARG001；本轮基线证明全部 7 项所在文件均未改。具体问题和位置见 `checks/ruff-all.log`。指纹失败仍为 ef173acb… 与 1f6d8c41… 不一致，不能冒充本轮新增功能通过或新的运行失败。

开发失败完整保留：首次克隆检查误用不存在的 arguments_digest 字段，第二次未处理合法匿名 Session 身份映射；修正实验校验器后增加完整记录比较并重新生成最终结果。最初禁用 socket.connect 还拦住 Windows asyncio 自管道，测试只允许标准库 fallback_socketpair 自建回环连接，其他连接仍拒绝。取消故障暴露 LangChain 既有异常处理问题，测试检查账本安全并如实保留语义 FAIL，不通过扩大异常吞噬范围伪造正常完成。

内存夹具仍产生 SessionNotFoundError 活动事件日志：它没有完整 Session 事件持久化，不据此证明生产事件链。真实 Runner 8 项回归另列。没有完整全仓 pytest 宣称全绿，也没有重新执行旧正式评价入口。

## 20. 旧研究材料保全与生产保全

4006 个既有文件原字节不变，包括所有旧 Oracle、冻结、调用账本、ATTEMPT/COMPLETE、结果和报告。没有清 STOP、补请求、改已有断言或更换旧评价。开发尝试与最终结果分目录，失败日志保留。

生产源码、桌面启动脚本、Kali 安装及运行进程没有变更。遵守本轮禁止连接规定，未执行默认部署验收；这不是一次桌面/Kali 验收交付。没有干预活动任务、凭据、暂停恢复状态、运行卷或生产数据库。

## 21. 未解决风险

1. 独立人工审查缺失；四题必要性和争议仍未裁定，不能发布独立正确率/收益。
2. H 及 D/B 的关键必要行动可能在提示前完成，当前负面干预观测机会不足；任务过简，有天然答案泄漏风险。
3. 新 Pilot 驱动器尚未证明与完整生产 Runner、WorkingContext、GraphReview、维护/压缩、Checkpoint 及重启绑定完全等价；物理请求稳定身份也未与全栈恢复统一。
4. 实服参数/能力/区域端点未验证；原生 Usage 口径、reason/cache、tokenizer 和真实费用未知。
5. 生产 factory streaming=True、默认输出/恢复额度及 ModelBinding.extra 快照缺口不能靠实验 build 自动消失。
6. 当前 LangChain 取消异常分类失败；账本不漏计，但异常传播不满足完整运行语义。
7. 请求账本保证应用级跨进程持久恢复；不宣称损坏磁盘/恶意改账/服务重复计费下的 exactly-once。提示收据可能丢一次，不自动补投。
8. 当前成本时间含种子，缺正式决策窗口的全成本测量；脚本和恒定 mock Usage 不能支持净收益。

## 22. Pilot 准入检查表与 A–J 回答

| 准入项 | 状态 | 证据或阻碍 |
|---|---|---|
| 四题作者逻辑审查和材料 | PASS | tasks/oracle/review packets，争议明确 |
| Oracle 独立可信审定 | BLOCKED | PENDING_INDEPENDENT_REVIEW |
| 历史种子独立重建与原文一致 | PASS | 生产工具路径、完整比较、clone 映射 |
| 24 Run 组件状态隔离与可比 | PASS | 独立身份/目录/字典/Saver，跨组读拒绝 |
| 全生产 Prompt/Context/GraphReview/Runner 配置等价 | NOT_VERIFIED | Prompt/ContextBuilder 组件已用，全栈仍有差异 |
| 参考角色/配对/正常边界/一次投递 | PASS | ToolMessage 附加字段，实际输入记录 |
| 真实模型正确理解角色 | NOT_VERIFIED | 只能在后续授权真实实验判断 |
| 物理边界预算及跨进程账本 | PASS | 真实 SDK Mock 链、SQLite、崩溃和并发测试 |
| 所有全栈维护实例与恢复无绕过 | NOT_VERIFIED | scope/adapter 注入仍需全栈验收 |
| MockTransport 要求场景 | PASS | 故障矩阵+37 项测试；取消分类另列 FAIL |
| 上层取消异常正确分类 | FAIL | 既有 LangChain AttributeError |
| 参数本地兼容 | PASS | actual wire/SDK serialization |
| 参数实服接受与模型能力 | NOT_VERIFIED | REQUIRES_LIVE_PROVIDER_VERIFICATION |
| 工具不连接真实目标 | PASS | 固定离线 executor/MockTransport |
| 三组离线组件预演 | PASS | 24 Run，94 mock 请求；非生产全栈验收 |
| 原始轨迹、成本字段、人工质量接口 | PASS | trace/metrics/templates；真实质量仍待审 |
| H 提示后必要测试保留的评价机会 | BLOCKED | 现题未充分构造该机会，不能假装已验证 |
| 冻结和旧材料保全 | PASS | seal/delivery、4006 原件 SHA256 |
| 真实 Provider 开销上限合同 | PASS | 24 Run×8=192，native 262144/Run；未授权真实开销 |
| 独立评价与出站授权 | BLOCKED | 无独立审定，本轮明确禁止出站 |

**A. 四题能开展真实实验吗？** 组件可启动，整体尚不准入；人工、效度、全栈和服务参数缺口未关闭。

**B. Oracle 清晰可信吗？** 任务约束和多路径原则已明确、原标签未改；必要性、H 额外样本、简单性等仍需两名独立人工审查，不能叫盲评已完成。

**C. 初始历史/状态隔离可比吗？** 24 个组件 Run 的完整历史比较和可写状态隔离通过；完整生产数据库/Checkpoint 克隆装载尚未证明。

**D. 提示会被误读为用户命令吗？** 旧 Human 角色有结构风险；现在附在配对 ToolMessage 中，明确宿主参考、低权限、不带 Artifact 正文，不改 System。真实模型误读风险仍未验证。

**E. 预算接到物理边界了吗？** 是，生产模型适配器→真实 SDK→HTTPX transport→Mock 的最终委派前拦截已测；不是只有预算类。生产 factory 全实例仍未接入，本轮不能真实发送。

**F. 超时/丢响应/重启会绕过或重发吗？** 已测实验传输路径中不退额、不重发，未知 Run 停止，跨进程 ledger 保留。未测试全栈绑定恢复，不能将局部保证推广到任意生产重启。

**G. 三组预演通过吗？** 24 个组件 Run 通过，工具/角色/投递/配对/继续或调整均合协议；完整生产预演仍 NOT_VERIFIED。

**H. 能准确记录到达、重复、遗漏和成本吗？** 能记录实际输入位置、后续动作和可得成本字段；行动价值/必要遗漏需要独立 Oracle，人为脚本不做效果评分，真实成本未取得。不能声称当前自动准确评分已实现。

**I. 哪些不满足？** 独立审查、提示后负面干预观测机会、生产全栈一致性与请求恢复绑定、实服参数/Usage、正确取消分类、正式决策窗口成本。

**J. 下一轮直接跑 24 Run 吗？** 不能。最少补齐上述审查/实验效度、全栈预算装配和恢复验收、取消异常分类，并在单独授权后验证服务合同；通过后另行授权最多 192 次的 24 Run Pilot。工程 PASS 不是出站批准。

## 23. 下一阶段可执行方案

先只读运行 verify，核验 seal、delivery、4006 原件及生产源；验收包通过不改变 BLOCKED。两名独立人工按审查包填写副本、裁定争议；如 H 需新题，发布新任务/Oracle/冻结版本并声明不是本题原正式评价。

随后在独立实验目录补完整生产装配：保留原 SYSTEM_PROMPT、WorkingContext、ContextBuilder profile、GraphReview/压缩与原工具；所有正常/维护模型实例注入同一持久预算传输，设置稳定请求身份并在 checkpoint/进程恢复时恢复；显式重建 temperature/reasoning/output/stream/恢复参数。用隔离 PostgreSQL、MockExecutor、MockTransport 再完成新三组全栈矩阵及崩溃组合，不连接真实目标。

在下一轮得到明确的 Provider 验证授权后，以另立账本且预声明是否计入 192 次的方式，验证区域端点、模型/工具/Usage/参数组合；参数拒绝则保留原失败和新版本提案，不能静默改参数继续视为同一实验。本轮不提供会直接出站的命令。

最后重新检查准入，只有全部要求满足且用户明确授权正式 Pilot，才按冻结随机槽位逐 Run 执行，普通≤6、维护≤2、总≤192。失败/未知不退额不自动补跑。完成后封存原始请求、响应、条件、账本、Usage、决策轨迹与独立人工判定；按 A–B、B–C、A–C 报告质量/必要测试/后续重复/成本与负收益，结论限定为小 Pilot 的探索性证据。
