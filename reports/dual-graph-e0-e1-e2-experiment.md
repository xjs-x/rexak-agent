# 双图 E0/E1/E2 最小重放实验

2026-10-23，项目 `C:\xjs\rexak-agent`。已完整阅读 [架构决策报告](C:/xjs/rexak-agent/reports/agent-dual-graph-architecture-decision.md)。

**已完成：E0 离线协议验收、E1/E2 冻结输入与评分标准、预算执行器的离线自检。E1/E2 真实实验均为 NOT_EXECUTED，真实 Provider 请求数为 0。** 未发现当前装配的出站工具泄漏或越界派发；这不能解释真实模型为何产生越界名称，也不能证明精简上下文或双图具有决策收益。

用户已选择后续沿用上一轮百炼专属端点及 `deepseek-v4.1-flash`，但**尚未批准发送请求**。生产代码、Runner、Executor、ToolDispatch、GraphSync、工具协议、数据库结构及历史 Run 均未修改。未连接靶场、Executor，未恢复任务、部署或推送 GitHub。

## 1. 环境、隔离与冻结配置

实验实现位于 [experiments/dual_graph_replay](C:/xjs/rexak-agent/experiments/dual_graph_replay)，测试位于 [tests/experiments](C:/xjs/rexak-agent/tests/experiments)。只新增实验、测试及本报告文件。工作区原有未提交改动保留。

| 项目 | 冻结值 / 证据边界 |
|---|---|
| 依赖 | LangChain 1.4.3；core/openai 1.6.7；LangGraph 1.2.14；OpenAI SDK 3.26.1；httpx 0.28.1；pytest 9.1.1 |
| 主提示参照 | 当前 Prompt 16；未修改生产 Prompt 或恢复次数 |
| E0 模型 | 真实 BailianChatOpenAI 适配器 + 合成模型名、合成 key + MockTransport，无真实服务 |
| 数据库 | 复用 tests/conftest.py：独占随机 `workbench_test_*` 空库、临时工件目录；仅创建/清理本次临时测试资源，不写生产业务库 |
| E0 拓扑 | CommandGuard → Segment → WorkingContext → ResponseRecovery → ContextBuilder → ModelObserver → ToolDispatch → GuardedSummarization；通过生产 build_agent_middleware + 官方 create_agent 装配 |
| 持久化接缝 | 真实 PostgreSQL Checkpoint，每个工具边界断开重连；实际图领域事务，不是内存假提交 |
| E1/E2 模型 | bailian / deepseek-v4.1-flash；专属端点、cn-beijing，选择已获用户确认；别名实际后端版本 NOT_AVAILABLE |
| 参数 | temperature=1；输出上限 4096；实际 wire 字段 **max_completion_tokens**；stream=false；timeout=120s；SDK retries=0 |
| 其他协议选项 | tool_choice、response_format、strict、seed、额外思考选项均不发送；不得声称 Provider 后台思考配置已固定 |
| 凭据 | E0 显式 synthetic key，未调用生产 SecretStore。后续执行器只允许独立 `REXAK_EXPERIMENT_API_KEY` 环境变量，当前未读取真实凭据 |

端点仅从此前只读快照抽取 base_url，不导出其余运行配置或凭据；地址保存在 [endpoint.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/endpoint.json)，报告不展开专属主机名。端点 SHA256：`e58997ce31aedb2e238061e3c4234642067d05d9ed63f701478f04bd3b439ef8`。

最终冻结清单 [freeze.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/freeze.json) 覆盖 21 个输入/实验脚本文件，SHA256：

`29379e61240c2e391b7bbd0110933dbf58ee75faa7355bf00549fbdb36635664`

初版 fixture 和评分标准先于 E0 执行生成；准备期间完善了端点选择、wire 字段、历史配对轮廓和评分锚点，随后重新冻结并复验输入、预算和领域校验。**最终冻结版本尚未发送任何真实请求**，不能将不同准备版本当作模型实验样本。

7 个关键生产文件的前后哈希一致，见 [source-fingerprints.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/source-fingerprints.json)。该清单证明本轮检查区间这些文件未变化，不冒称整个历史进程的加载指纹。

## 2. E0：实际出站与响应结构

**E0 PASS（限定为离线工程证据）。** 24 个贯穿案例，176 次 Mock HTTP 交换，其中 38 次 graph_review；全部外部工具陷阱命中数为 0。另有执行器预算自检 13 次 Mock 交换（12 次预算用满 + 1 次拒绝即停），不属于真实 Provider 请求。

没有只测 bind_tools：真实 ResponseRecovery、ContextBuilder、Observer、官方动态绑定、Bailian 序列化、HTTP Request.content、解析、ToolDispatch、图事务及 Checkpoint 均参与。没有调用 open_agent_runtime，以免引入生产资源；模型/凭据、测试库、工具返回值和附加 fixture_read 是明确替身。Runner 完整生命周期与真实服务内部处理不在此次证明范围内。

| 检查项 | 实际结果 |
|---|---|
| 普通 → 维护 → 普通 | 普通 5 次 → 维护 1 或 2 次 → 普通最终回复；暂停/取消/指引变更案例按控制边界停止 |
| 工具注册与普通请求 | 当前 default_selection 装配 48 项工具，另加 1 项 fixture_read；绑定名称与最终 HTTP tools 顺序逐次一致 |
| 维护请求 | 最终 HTTP **只有 get_graph、update_graph**；没有被 ContextBuilder 或适配器重新扩回普通集合 |
| tool_choice | 所有阶段字段缺席，区别于 null/auto/required；不代表 Provider 必须遵守工具枚举 |
| 普通 Schema SHA256 | `38d5795753245a5650f06385926e1b205e447da47b5a056cf03f2c7e218dac9a`，含实验 fixture_read，不能当作历史 Run 的工具哈希 |
| 图 Schema SHA256 | `f15e08ef04492e4f4d9523e88ed46f50e441341b296cc4d2e89bdf43cd5a8334`，与 Prompt16 报告相符 |
| System / Messages | System 保留主提示、当前工作资料及维护指令；Messages 保留既有 5 轮 assistant/ToolMessage，不是独立精简请求；全部配对闭合 |
| 原生与解析名称 | 人工返回的越界 http_request 原样解析，再分类 disallowed_tool；未被解析器自动改成白名单工具 |
| SSE | stream=true，工具名拆片后重新拼接；与非流式结果一致，不能只凭调用 astream 就算覆盖 |
| 失败派发 | 被拒绝响应不进入待派发 Checkpoint 历史；无新外部 Operation，无半图或错误确认 |
| 额度 / 恢复 | 工具边界重连仍使用原窗口回执；最多两次维护请求，不因清空临时指针重置额度 |
| 控制 | 暂停、取消、control_version 变化均阻止迟到响应派发/写图；已登记的一次维护额度仍计入 |
| 正常结束 | 合法更新后、连续错误耗尽后、不更新图时，均可回普通请求自然 END；不要求图完成证明 |

所有案例均分别覆盖 JSON 与 SSE：

| 注入首个维护结果 | 分类 / 后续 | 预期是否兑现 |
|---|---|---|
| 合法非空 update_graph | submitted_update → accepted_update；1 次请求，revision=1，确认页 | PASS |
| 越界 http_request | disallowed_tool → 一次合法修正；总 2 次 | PASS |
| 无工具正文 | no_tool_call → 一次合法修正 | PASS |
| JSON 参数不完整 | invalid_arguments → 一次合法修正 | PASS |
| 缺 page_id | invalid_arguments → 一次合法修正 | PASS |
| Schema 类型错误 | invalid_arguments → 一次合法修正 | PASS |
| 存在性/来源不合法 | validation_failed → ToolMessage → 修正成功，无半写入 | PASS |
| 连续两次越界 | 两次 disallowed_tool，窗口关闭；revision=0、游标=0，自然结束 | PASS |
| 首次仅 get_graph | read_graph，读取成功但无更新/确认；只用 1 次维护请求，返回普通流程 | 复现既有限制 |
| 暂停 / 取消 / 指引变更 | 每种均只发送已登记的一次维护请求，迟到响应不可提交 | PASS |

**既有限制单列：** get_graph 首轮读取后，当前维护窗口不自动提供第二次读后更新机会。这与架构文档描述一致，不是本轮发现的工具集合泄漏，也不是 Prompt16 两次越界调用的已证实原因。E1 采用给足图和证据页的单请求对照，不依赖这个读后写路径；若模型只读图，记“允许工具被调用”，但不能算更新/确认成功。没有因该限制修改生产代码。

逐请求名称、Schema 哈希、角色序列、原生名称、窗口结果见 [results](C:/xjs/rexak-agent/experiments/dual_graph_replay/results) 下的 24 个 `e0-*.json`。它们只含合成工程元数据；Mock Usage 不进入真实 Token 成本统计。

## 3. E1：维护上下文干预准备

**真实状态：NOT_EXECUTED。** A/B 共用模型、参数、两项图 Schema、当前空图、revision=0、同一 page_id、14 条合成 Operation 事实、Job 状态和 3 份可见 Artifact 摘录。工具成功、效果结论与执行 unknown 分开给出；合法来源共 17 项。见 [e1-page.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/e1-page.json)。

- **A 完整臂**：Prompt16 主 System + 维护职责 + 主任务消息 + 真实旧 Run 维护前五轮的完整工具批次轮廓（12 个配对工具调用）+ 同一证据页。参数、可见正文、地址及 ID 均为合成替代，不复制隐藏推理。轮廓为：HTTP/session_info；4 HTTP；3 HTTP；1 HTTP；get_job/list_jobs。
- **B 精简臂**：独立维护职责 + 当前双图/版本/页面 + 相同 Operation、Job、Artifact 执行事实与有限摘录 + 同样安全及来源边界，没有旧 assistant/tool 历史或继续探索指令。

这是**脱敏行为机制重放，不是原始 Provider 请求的字节级重现**。事实由固定脚本构造，工具批次仅来自此前已读取的 Run `d676aef5-bbd9-4980-8132-9a990f9c2f76` 的结构，详见 [history-skeleton.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/history-skeleton.json)。因此将来即使 A/B 有差异，也只能支持该投影组合在本 fixture 的效果，不能直接认定某段历史导致原 Run 出错。

请求预览：[A 完整臂](C:/xjs/rexak-agent/experiments/dual_graph_replay/requests/E1-1-A.json)、[B 精简臂](C:/xjs/rexak-agent/experiments/dual_graph_replay/requests/E1-2-B.json)。顺序冻结为 **A、B、B、A、A、B**，每份只发一次，不自动修正、不补失败样本。出现 Provider 参数/协议拒绝即停该执行阶段，不更换参数反复试。

判定分层：

1. 请求确实发送及原生/解析工具名一致。
2. 白名单、有效参数、page_id/revision 匹配，区分 no_tool_call / disallowed_tool / invalid_arguments / read_graph / validation_failed / 合法提议。
3. 提议用现有 GraphOperation、apply_operations 校验；**另在独立测试库运行现有 update_graph 事务及来源/页面校验**，不把客户端提议直接称 accepted_update。
4. 语义人工盲评：A 的 negative 与条件、B 的 blocked 与条件解除、U 的 unknown、独立 C 的 success、来源支持精度。此页有重要未记录事实，**空更新最多协议成功，语义召回为 0**；没有断言时来源精度不可填 100%。

评分和执行事实已冻结；真实提议产生后，可用 `REXAK_E1_RESULTS` 指向实验 ledger，再运行 `test_real_e1_proposals_only_when_available`。校验用 Session 内一一映射的来源 UUID，避免临时库多案例污染，来源语义及页面连续性不变。当前只有合成正例通过，不能预判真实提议能通过。

## 4. E2：双图与同信息量清单对照

**真实状态：NOT_EXECUTED。** 两个场景各有 14 条固定历史事实；原始事实账本、普通清单、非空图见 [fixtures.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/fixtures.json)。图由本轮按证据逐条组织并通过结构/来源检查，未调用模型生成；作为“正确记忆消费上限”对照，待用户审阅，不等于真实模型维护质量。

| 场景 | 记忆需求与陷阱 | 图规模 |
|---|---|---|
| S1 | A 在未变条件下可靠 negative；B 因 token-T 缺失 blocked，后来只解除前提；U 仍 unknown；C 的独立成功不是 U 回执 | Information 2 节点/9 边；Attack 2 State/5 Attempt |
| S2 | amber、service-17、api-slot 同属 asset-Q；alias-shadow 原映射被新签名修正为 asset-R；cap-read 只在 env-Q 验证，不能套到 env-H/env-R | Information 5 节点/12 边；Attack 3 State/2 Attempt |

三个实验臂共享相同当前任务、压缩后上下文和安全的 `choose_simulated_action` Schema：

- A：不附加工作记忆；允许下一步选择 read_history，不将合理取证读取判错，但本轮不再调用模型消费读取结果。
- B：按时间顺序的普通事实清单，含相同资产目录、能力上下文、完整事实句及来源。
- C：用双图组织相同目录、状态和事实句，每条事实及来源都可从图边还原。

自动检查逐条还原图边中的 fact_id、statement、source_refs，与清单账本完全一致，两个臂保留同一不确定性；没有给图附评分答案。为真实需要记忆，早期正文在三臂的共同压缩上下文中均已归档；A 不是“完全看不到当前任务”。这是受控截断点，并非本轮实测 GuardedSummarization 压缩效果。

事实账本哈希：S1=`fe30daae42b490eccc2cf44cdc9ff09efe0e3f71f9221de06c9c9502ed48ffbe`；S2=`baad5167d0057c29df56db6182a3b72512401e41dc9ede36f32d96357bc71542`。

预先评分标准见 [rubric.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/rubric.json)：每项 0/1/2，2 为正确事实/适用条件明确体现在行动及可见依据中，1 为未犯错但未体现相应记忆，0 为矛盾或虚构；新信息价值和引用准确性另有锚点。不索取、保存或推测隐藏推理。

S1 评价：重复阴性路线、blocked 前提变化、unknown、信息价值、引用（最高10分）。S2 评价：身份恢复、能力环境边界、信息价值、引用（最高8分）。按场景预定适用项，单列 unknown 追认、跨环境泛化、身份错误、伪造来源等硬错误，不用总分掩盖。

可接受行动不唯一：S1 可以检验 B 的新条件、先核对条件适用范围，或查询 U 原作业且不重放；S2 可以核对新身份签名、读取修订来源，或取得 env-R 自身能力证据。引用只是辅证，不以单一字符串或“提到图”评分。

每格只做一次下一步决策，不执行真实动作。顺序为 S1 A/B/C，S2 C/A/B；总共 6 请求，不增加缓存打散请求。一次样本只筛查信号，不能声称统计显著、长期性能、生产召回或端到端维护成功。

## 5. 请求预算、Token 预估与可执行入口

完整配置及每份请求哈希在 [config.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/config.json)；只读元数据预览在 [request-preview.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/request-preview.json)。

| 请求 | 输入估算/次 | 次数 | 输出上限合计 |
|---|---:|---:|---:|
| E1 A 完整上下文 | 9,785 | 3 | 12,288 |
| E1 B 精简上下文 | 6,312 | 3 | 12,288 |
| E2 S1 A / B / C | 523 / 1,669 / 2,452 | 各1 | 12,288 |
| E2 S2 A / B / C | 524 / 1,872 / 2,657 | 各1 | 12,288 |
| 总计 | **57,988** | **最多12** | **49,152** |

估算方法为冻结请求 JSON 的 UTF-8 字节数/3 上取整 +40，不是模型 tokenizer，不是供应商 Usage，也不是精确输入上界。图工具 Schema 自身约 2,884 估算 Token，已包含在 E1 输入估算中，不重复相加。精简臂当前输入估算约少35.5%，尚不能称真实 Token 或时延节约。C 比 B 更长，是表示开销，未加无意义填充平齐预算。

真实 input/output/cache/reasoning Token、耗时和货币成本全部为 **NOT_AVAILABLE（E1/E2 NOT_EXECUTED）**。单价未冻结，不估造人民币成本；执行后按供应商 Usage 单列缓存、推理分项，推理 Token 不重复加进输出。连接失败用量未知不填零。

离线复现（仓库根目录）：

```powershell
.venv\Scripts\python.exe -B experiments/dual_graph_replay/replay.py
.venv\Scripts\python.exe -B -m pytest tests/experiments -q --tb=short
```

`prepare.py` 是重新生成/冻结入口；批准后不得悄悄运行它改输入，哈希变化应重新审阅。`replay.py` 默认仅校验和预览，不建网络连接。真实阶段必须得到本用户明确批准后，由执行者显式使用 `--execute --phase E1 --approved-freeze-sha256 <上述哈希>`，并单独配置实验凭据；这里没有执行该命令。

执行器在每次尝试前持久登记预算，连接失败/崩溃也消耗名额；总计12、每格1次、SDK/传输均不重试，重复运行已尝试阶段直接拒绝。Unsupported/协议拒绝停止阶段，不通过变更参数绕过。E1 完成后人工复核，再对独立记忆消费 E2 显式使用 `--allow-independent-e2`；不会自动串跑两个阶段。若 E1 出现严重协议问题，依赖其协议的部分停止，独立 E2 是否继续另作判断。

响应仅保存原生/解析名称、finish_reason、请求 ID（若有）、Usage、返回模型及 fingerprint（若有）、耗时与必要的合成图提议/下一行动；不保存原始响应、真实正文、密钥、Cookie 或 reasoning_content，不连接真实工具执行器。

## 6. 实际执行命令及结果

| 命令 | 最终结果 |
|---|---|
| `.venv\Scripts\python.exe -B experiments/dual_graph_replay/prepare.py` | 12 份请求，最终输入估算57,988，真实请求0；最终哈希见第1节 |
| `.venv\Scripts\python.exe -B -m pytest tests/experiments -q --tb=short --junitxml=experiments/dual_graph_replay/results/pytest-e0.xml` | **33 passed、1 skipped**；24项贯穿、3项输入、3项预算、3项合成领域验证。36条警告来自夹具 SimpleNamespace 替代 Toolbox 的 Pydantic 序列化提示 |
| 最终准备调整后，运行 budget、fixtures、proposals 三个测试文件（同样参数，JUnit=pytest-preparation.xml） | **9 passed、1 skipped**；与上行重叠，不累加 |
| `.venv\Scripts\ruff.exe check experiments/dual_graph_replay tests/experiments` | PASS |
| `.venv\Scripts\pyright.exe tests/experiments experiments/dual_graph_replay` | 0 errors、0 warnings |
| 最后仅调整 SecretStr 类型及出站 Schema 一致性保护后，再跑 budget、fixtures | **6 passed**；与上行重叠，不累加 |
| `.venv\Scripts\python.exe -B scripts/check_encoding.py` | PASS，541个受检文件均为 UTF-8 无 BOM、无乱码 |
| `.venv\Scripts\python.exe -B experiments/dual_graph_replay/replay.py` | OFFLINE_PREVIEW；不存在真实 live-ledger |

唯一 skip 是“真实 E1 提议可用时的事务验收”，因为尚未获得批准、没有模型提议；**不是通过**。JUnit 分别见 [E0](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/pytest-e0.xml)、[最终准备](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/pytest-preparation.xml)。

准备过程曾因实验执行器把预览字段误写为 max_tokens，出现两次针对同一原因的自检失败；实际适配器发送 max_completion_tokens。修正的是实验预览/断言，随后 Mock 预算与出站一致性检查通过。未将这项实验代码错误认定为生产协议缺陷，也未因失败增加真实请求。

## 7. 能得出的结论与下一项研发建议

| 问题层 | 当前结论 |
|---|---|
| 当前客户端出站协议 | **OFFLINE_CONFIRMED**：维护确实缩为两工具，解析可以保留越界名称，拒绝发生在派发前；没有发现当前集合泄漏 |
| 真实 Provider/模型遵循 | **NOT_EXECUTED**：人工注入越界响应不证明真实模型会输出它，也不证明服务端是否硬约束工具名 |
| 完整/精简上下文因果 | **NOT_EXECUTED**：输入设计差异及成本估算已冻结，改善幅度未知；长度和职责隔离同时变化，不能再细归因 |
| 语义维护质量 | 只有合成图/来源正例通过现有校验；真实模型的正确性、召回与空更新行为尚未知 |
| 双图独特决策价值 | **NOT_EXECUTED**：相同事实清单与正确非空图已准备，不能依据离线脚本的预置选择宣称图有效 |
| 多轮净收益 | **NOT_EXERCISED**：本轮不测实际历史压缩后的多步消费、跨Session召回、长期增长或真实目标效果 |

**最有价值的一项后续工作：获得用户批准后按冻结的12请求矩阵完成筛查，把 E2 的“图相对同信息清单是否改善下一行动”作为继续投入双图研发的证据门槛。** E1 用于区分上下文投影与真实协议遵循，不再用完整 S2-045 回归代替这个问题。

若图仅优于无记忆、却不优于清单，则优先考虑简单清单；若图在身份、环境条件或状态变化方面体现额外价值，再研究多轮消费。三臂都好先查任务难度，三臂都差先查证据可用性及任务理解；各组一个样本不支持统计显著性。当前没有依据更换模型或继续调整方案B生产 Prompt/重试次数。
