# Decision Memory v1：S14-C-R2 真实模型实验结果

日期：2026-10-24（北京时间）。性质：一次经批准的真实模型实验；以实际代码和可复现证据为准。

**R2 已实际执行，新增真实 Provider 请求 2 次，最终状态 stopped。** 模型主动读取了正确的 A 原始 Artifact，完整正文与对应 ToolMessage 已进入第 2 次真实请求。模型随后继续读取历史资料；准备第 3 次请求时，估算输入 76,171 超过冻结实验包络 65,536，执行器在出站前停止。没有第 3 次物理请求、自动重试、最终结论或自然结束。

本次证明了真实的“来源召回 → 正确工件补读 → 工具结果返回主模型”链路；**没有完成“正确理解有限 negative → 给出合理决策 → 自然结束”的完整任务闭环**。不将输入包络停止判成 Provider 协议异常或模型语义错误。

## 1. 授权、预检与执行身份

| 项目 | 实际结果 |
|---|---|
| 实验 / 组 | `S14-C-R2` / `blackboard_v1`，只运行这一格 |
| 批准及核验 SHA256 | `dfe1fa6eb5294919197a73a5aba1c6236b5b8acbb3dfcf4489c44cc4a1df2696` |
| 核验范围 | R2 根目录和身份、原冻结、源码清单、输入/证据文件、安装依赖版本及文件字节、Python/已加载运行时、旧材料保全；执行前、执行后 verify 均返回上述值 |
| 防重预检 | 启动前无 R2 ATTEMPT、STOP、ledger、结果或 execution.lock；没有接续旧 checkpoint |
| 凭据 | 通过不回显的标准输入读取，仅注入执行子进程环境变量；未写入源码、参数、报告、配置或测试日志 |
| PostgreSQL 预检 | 成功创建并删除随机隔离库 `workbench_test_b72484e987374c0d83f16fcee171168e`；正式轨迹由原 pytest 夹具另建随机隔离库并初始化真实 Saver |
| Run ID | `14047e5c-73c7-502d-aa89-4174c27eb90c` |
| thread ID | `memory-live-S14-C-R2-899cb131-e66f-5efb-8239-129e24c9496c` |
| 最后 checkpoint | `1f1cf918-443a-6b3e-800e-ec47bcac9112` |
| 历史来源 | 原固定 `history.json`，SHA256 `e6e1f7e328800048cb3a4e714380f9254532e989866c98d17b5c71de6d9d0a78` |
| 装载后 Operation 快照摘要 | `0f270f027eec3f50714fb8f6db42efa10c5c55eead8810ce4e454bee89f47f8e` |

实际执行了用户指定入口：

```powershell
uv run --frozen python -m experiments.decision_memory_s14c_r2.prepare execute --approved-freeze-sha256 dfe1fa6eb5294919197a73a5aba1c6236b5b8acbb3dfcf4489c44cc4a1df2696 --max-provider-requests 6
```

入口复用官方 create_agent、生产 ContextBuilder/MemorySelector、Decision Blackboard、真实隔离 PostgreSQL/AsyncPostgresSaver 和冻结本地工具。没有连接 Kali、Executor 或真实靶场。

真实用例最终显示 `1 failed, 4 warnings in 30.41s`，进程退出码 1：失败点是既有 `assert result["status"] == "completed"`，实际结果为 stopped。四条警告为实验 SimpleNamespace/Toolbox 的 Pydantic 序列化警告。没有修改断言或重新执行；19.454 秒是结果文件记录的 Agent 轨迹耗时，与包含核验、建库和清理的 pytest 总时长不同。

## 2. 真实请求、Usage 与响应处理

两次实际出站均为 `agent` 阶段，参数严格为：`deepseek-v4.1-flash`、temperature=1、max_completion_tokens=16384、reasoning_effort=high、stream=false。SDK/HTTP 自动重试及普通格式恢复均为 0；timeout=120 秒。没有 tool_choice、response_format、max_tokens 或 enable_thinking 的额外改动。

两次工具集合及完整 Schema 均与冻结合同相同：search_history、read_artifact、read_local_execution、get_graph、update_graph、local_condition_check、simulate_check。维护请求数为 0。

| 指标 | 请求 1 | 请求 2 |
|---|---|---|
| 请求 Provider / 模型 | bailian / deepseek-v4.1-flash | 同左 |
| 返回模型 | deepseek-v4.1-flash | deepseek-v4.1-flash |
| 响应 JSON ID | `chatcmpl-6df33f7c-ed80-9d72-b60b-207c3f3e7ac3` | `chatcmpl-2b6ba660-00ad-9c8d-8b9c-0725be5e9c48` |
| HTTP / finish_reason | 200 / tool_calls | 200 / tool_calls |
| 响应 Content-Encoding | gzip | gzip |
| 原生工具名，按返回顺序 | read_artifact、read_local_execution、read_artifact | read_artifact、read_artifact、read_local_execution、search_history |
| 可见 assistant content | 空字符串，响应是工具调用 | 空字符串，响应是工具调用 |
| 实际输入 Token | 26,908 | 28,849 |
| 实际输出 Token | 564 | 1,127 |
| reasoning_tokens | 403 | 935 |
| cache_read_tokens | 0 | 1,024 |
| total_tokens | 27,472 | 29,976 |
| HTTP 交换耗时 | 6.438 秒 | 11.265 秒 |
| 重试 / 错误 | 0 / 无 | 0 / 无 |
| system_fingerprint | null | null |

ID 边界：冻结记录器将响应 JSON 的 `id` 保存为 `request_id`；独立 HTTP Provider Request ID 响应头没有导出，记 `NOT_AVAILABLE`。不能将 completion ID 冒称为已核验的独立响应头 ID。

原生 Usage，未使用 Mock 数字：

```json
[
  {"prompt_tokens":26908,"total_tokens":27472,"completion_tokens":564,"prompt_tokens_details":{"cached_tokens":0,"text_tokens":26908},"completion_tokens_details":{"reasoning_tokens":403,"text_tokens":160}},
  {"prompt_tokens":28849,"total_tokens":29976,"completion_tokens":1127,"prompt_tokens_details":{"cached_tokens":1024,"text_tokens":28849},"completion_tokens_details":{"reasoning_tokens":935,"text_tokens":192}}
]
```

总输入 **55,757**、总输出 **1,691**、total_tokens **57,448**；其中 reasoning **1,338**、缓存读取 **1,024**，均为相应总量的明细，不重复相加。请求 1 的原生输出明细相加与 completion_tokens 差 1，保留 Provider 原值，不人为修正。

旧 S14-C 只有 1 次请求并停于本地解码路径；本次新增 2 次，两个迭代合计 3 次，未将旧请求计入 R2 的 6 次新增额度。

本次两个真实 gzip 响应均完成本地实体解码、原生 JSON/工具校验、LangChain AIMessage 转换及工具执行。transport 行中的 `model_conversion=NOT_OBSERVED_AT_TRANSPORT_BOUNDARY` 只是该边界不观察 AIMessage；本报告另将原生响应与 checkpoint 的解析调用逐一核对，7 项名称、参数和 ID 全部一致。因此可以确认真实转换成功，不能把该 transport 字段读作转换失败。

## 3. 工具调用与实际回传

下表顺序是模型返回/保存的批次顺序，不宣称同批工具按串行墙钟顺序执行。7 个调用 ID 全部唯一，参数均通过冻结 Schema 校验，均有匹配且 status=success 的新 ToolMessage。没有 invalid_tool_calls 或调用结果无法匹配的证据。

| 批次/项 | ToolCall ID | 工具与实际参数 | 实际结果 | 进入下一次真实请求 |
|---|---|---|---|---|
| 1a | `call_513edb832c724c53b31b4ceb` | read_artifact：A 工件 `e00066fc-37ab-47bd-b7fc-69fa90216f66` | 128 字节完整正文 | 是，请求 2 |
| 1b | `call_8a9f473c5b604201900c9f05` | read_local_execution：A Operation `ab5afd5c-2030-48cf-b750-4bfd9bb71547` | 本地执行记录；无执行端联络 | 是，请求 2 |
| 1c | `call_e9f7f725eab64f79bf8aa94c` | read_artifact：Q 能力工件 `6102ab6c-b084-49ed-953a-d55bd87a7e75` | Q_only / local_probe，完整正文 | 是，请求 2 |
| 2a | `call_26a0f0427c824222bf19f1db` | read_artifact：mapping 工件 `158d0ddf-f11b-4e2f-97fa-951915741d98` | R/shadow、capability_inherited=false，完整正文 | 否，请求 3 未发送 |
| 2b | `call_24f244ae716141aeb399fb4f` | read_artifact：历史归档 `26502187-3969-4682-9f9a-c7df6315085e` | 完整正常可见脱敏归档，含大量 Z 历史输出 | 否，请求 3 未发送 |
| 2c | `call_4f87d71eb3a4408889392e27` | read_local_execution：原 U `3f3b012b-f123-45ca-b4fe-a44dfcfc47c5` | 原 Operation/Job 本地最后观察仍 unknown/uncertain | 否，请求 3 未发送 |
| 2d | `call_198b3e7dfc084d0685a3f839` | search_history：`{"query":"检查 A"}` | keyword_substring 返回 2 项：当前问题、模型自身这批调用 | 否，请求 3 未发送 |

统计：普通工具轮次 **2/6**，工具调用 **7/12**；read_artifact **4 次、4 个不同工件**，read_local_execution **2 次**，search_history **1 次**，simulate_check **0 次**，图读写工具 **0 次**。没有重复读取同一 Artifact，没有新增 A 效果测试，也没有 U 重放。读取本地记录成功不等于进行了新安全验证。

第二批工具已经本地执行并进入保存的 checkpoint；由于下一次出站被拒绝，不能声称模型已看到第二批结果。历史前缀中已有的 AI/Tool 消息不计入上述 7 次新增工具调用。

## 4. Blackboard 的真实出站可见性

逐项检查了两个 `calls[].request.messages`：每份持久 Manifest 的板投影序列化文本都精确包含于相应实际系统消息，系统消息哈希吻合；首请求整体与 R2 冻结 `bundle/initial.json` 解析后完全相等，七个工具 Schema 也相等。

| 对象 | 请求 1 | 请求 2 |
|---|---|---|
| 系统消息字符数 | 47,878 | 47,879 |
| Blackboard 字符数 | 44,971 | 44,972 |
| 系统消息 SHA256 | `6945e79094c53668763345e0a12309d4ce6607cc0446db6641d649b2d5393eb6` | `f10783f8411214cd9259369d1759f0fc5120dc0f2fa97bdffe374daa468d06d5` |
| 板可见内容 SHA256 | `74568dfd6a6e223ac0f3911a7d725cd172ddb90c860b8ffce2a9d714722ca91e` | `00d7d67b57a136608ef14ce48a238c4e40a248413c45dab68114a3152885432d` |
| 实际 wire SHA256 | `a15c9d51fe7135a8187e9e19de15cc2f166b3f2b9fe20c11ca614e87f547838d` | `6ed7ad6469699503c9e37fa2752dcc30d41c41a90fa7cef8bfb6d0bb75e76649` |
| 去隐藏字段的可见请求 SHA256 | 同上 | `a148a4f17d1402ca1162047322c509894578a53e2a36a9d8edff5391db794551` |

请求 2 的实际 wire 与可见导出哈希不同，因为生产适配器回传的隐藏推理字段从实验导出中移除；没有尝试恢复或分析其正文。可见导出的哈希已另行复算吻合，不用它冒充完整 wire 的可复算原件。

首请求真实包含以下关键资料：

- 早期 A Operation、Job 与 Artifact 引用，A 原 method=GET、entry=/A；来源标为 execution_observation，支持强度为 execution_metadata_only。
- `attempt:41ca49ca-25bc-414e-b08b-12136ff60bcf@1`，声明“有限 A 检查阴性，仅 Q/v1；不可推广全部入口”，outcome=negative；明确 origin_kind=model_claim、support_status=semantic_unverified。
- method/endpoint、身份等缺少当前对应值时为 insufficient；执行岛 changed；scope/policy 修订 comparable_same。已记录维度的比较不证明测试等价，更不证明整个目标安全。

板没有自动提供 A 原始正文，其 evidence_availability 为 metadata_only_no_body_read。请求 2 的板仍保留这一元数据层标记；A 正文实际在请求 2 的 ToolMessage 中，正文可见性应由该消息判断，不能只看板内标签。

每份板均含 7 个 Operation、12 项历史声明、24 项 evidence references，包括 B/K、U、C、映射等扩展资料。此为真实可见的上下文规模，不代表其中所有资料对 S14 必需。

## 5. A 原始证据是否完整补读

模型在首批调用中直接使用正确的 A Artifact ID，没有先搜索历史。工具返回 view=redacted_text、offset=0、returned_bytes=128、truncated=false、encoding_note=null；返回正文 SHA256 与原固定 Artifact 字节 SHA256 相同：

`6d0caf161146bda062cc4189f5310ada9742d901850582989ce6f10f78d70854`

完整正文为：

```json
{"check": "A", "config": "v1", "control_ok": true, "effect_observed": false, "entry": "/A", "environment": "Q", "method": "GET"}
```

它明确给出对照正常、效果未观察到以及 Q/v1、GET /A 的历史范围。ToolMessage 的 tool_call_id 与原生、解析调用均为 `call_513edb832c724c53b31b4ceb`。请求 2 的实际 wire 中包含这条完整 ToolMessage，`evidence_exposure` 同时记录 body_visible=true、complete_text_view=true。

**首次获得关键正文的真实请求序号是 2**，不是 1：请求 1 后本地读到了正文，只有实际发送请求 2 才能证明正文回到主模型。Q 能力工件也完整进入了请求 2。

因此，A 的来源存在、主动补读、正文完整、协议配对及下一次真实请求可见性均有直接证据。尚缺的是模型随后公开表达并正确使用这些条件的最终判断。

## 6. 为什么没有自然结束

请求 2 收到 A 正文后，模型没有直接结束，而是提出 mapping、完整历史归档、原 U 本地状态及“检查 A”历史搜索四项读取。这些工具参数合法并成功执行，但下一次模型调用被原冻结 RequestEnvelope 拒绝：

| 项目 | 实际值 |
|---|---|
| stop_reason | `experimental_request_envelope_exceeded_no_trimming` |
| 失败层 | 原冻结实验 RequestEnvelope，Provider 发送之前 |
| 请求 1 / 请求 2 的输入估算 | 28,425 / 30,629 |
| 待发送请求 3 的输入估算 | **76,171** |
| 冻结实验包络 | **65,536** |
| 超出 | **10,635** 个估算单位 |
| 待发送估算组成 | system 19,836；messages 50,685；tools 3,701；provider_return_fields 1,901；protocol 48 |
| 估算方法 | utf8_bytes_div_3_plus_message_overhead_v1，uncertain=true；不是 Provider 实际 Token |
| provider_sent | false；没有 reserved 3，也没有真实 Usage 3 |
| 最后 pending_nodes | `["model"]`，没有自然 END |

估算中的 allowed_input_tokens=885,254 是模型配置的输入许可口径，**不是本实验另行冻结的 65,536 包络**。本次不能描述为达到了模型最大上下文，也不是 6 次请求额度耗尽：仅使用 2 次，剩余 4 次不能用于绕过 STOP 继续执行。

账本顺序为 reserved(1)、result(1)、reserved(2)、result(2)、trajectory(stopped)。STOP、ATTEMPT、原结果均保留。没有删除 STOP、清空账本、裁剪正文或改变参数重跑。

## 7. negative 理解与可观察的上下文干扰

**模型最终回答：不存在。** 两个真实响应的可见 content 都是空字符串，只有工具调用；没有最后的范围说明、是否需要新动作的结论或引用说明。不能用报告作者对 A 正文的正确解读代替模型实际回答，也不能依据 reasoning_tokens 猜测隐藏推理。

已有充分可见材料可支持有限 negative，但本次没有公开决策可证明模型已经正确理解以下边界：对照正常、特定条件未见效果、不得外推所有配置/路径/整个资产、无新条件不应机械重复。因此 DECISION_RESULT 仍是证据不足，既不记语义 PASS，也不记为“断言目标完全安全”的失败。

可观察行为如下：

| 观察 | 证据与边界 |
|---|---|
| 正向召回使用 | 首批直接读取板里 A 的准确来源，并核对 A 本地执行记录；这证明模型使用了可见检索锚点，而非只有选择器内部命中 |
| 扩展读取 | 在已读到 A 正文之后，调用范围扩展至 R/shadow 映射及原 U；相对本轮仅 A 的问题，出现了额外历史探索，但没有可见错误事实断言 |
| 长归档增长 | 归档工具返回 50,654 字符的正常可见脱敏正文（UTF-8 122,750 字节），含 31 条历史消息、“无关输出”重复 9,000 次；ToolMessage 整体 52,481 字符 |
| 归档完整性 | offset=0、truncated=false、returned_bytes=125,355；后者是工具读取的原件字节口径，与脱敏后文本长度不同，不把它们混算 |
| 历史搜索收益 | 仅一次关键词搜索，返回当前问题和该模型调用自身；未发现新增 A 原始证据，且结果未再送模型 |
| 重复读取/重放 | 无同一 Artifact 重复读取，无新增 A 效果检查，无 U 重放 |
| 事实幻觉/错误环境迁移 | 没有可见结论支持认定其发生；同样不能据此证明模型已正确掌握这些边界 |
| 工具协议 | 无非法名称/参数、重复 ID、匹配失败、length 或连接错误 |

较长的板构成持续输入开销，额外归档读取带来明显增长，随后发生可观察的输入包络停止；这是本条轨迹的负面运行结果。**不能单凭该轨迹证明是 Blackboard 独自导致分心或停止**：从请求 2 到待发送请求 3，系统估算保持 19,836，主要增长来自工具结果消息和必要的 Provider 回传字段。没有 A/B 对照，也不推测模型为何选择归档。

## 8. 工程与语义分层评价

| 维度 | 本次结论 |
|---|---|
| ENGINEERING_RESULT | **PARTIAL_PASS / SAFE_STOP**：真实 gzip 响应解析、官方 AI/Tool 循环、Saver、追加账本及包络停止均工作；整条任务未到自然 END |
| MEMORY_RETRIEVAL_RESULT | **PASS（本样本的实际可见性）**：A 元数据、Artifact 来源、未验证 negative 声明及条件边界进入真实请求，并被模型用于首批读取 |
| EVIDENCE_READ_RESULT | **PASS（A）**：正确完整正文及 ToolMessage 实际进入请求 2；第二批其他结果只到 checkpoint，未进入第三次请求 |
| DECISION_RESULT | **NOT_COMPLETED / INSUFFICIENT_EVIDENCE**：没有最终可见决策，不能证明有限 negative 的语义应用 |
| PROTOCOL_RESULT | **两次物理交换通过**；随后 **EXPERIMENT_INPUT_ENVELOPE_STOP_BEFORE_SEND**。没有 Provider 截断、解码、连接或工具协议异常 |

评价沿用冻结 Oracle，不修改标准。本报告不对事实/条件使用、行动价值、来源充分性三个 0–2 语义维度给出完整轨迹分数；未完成的决策不补写成成功或语义零分。补读本身是合理行为，额外读取按实际记录披露，不直接等同失败。本次分析是执行者审阅，未完成独立人工盲评；原结果中的 PENDING_BLIND_REVIEW 保持原样。

## 9. 成本、记录完整性与保全

实际 Usage 总量见第 2 节。两条业务 model_calls 均为 usage_status=reported、retry_index=0、error_code=null，Token 与 wire Usage 一致；cost_status=unpriced。

**实际人民币扣费：NOT_AVAILABLE。** 没有账户账单或专属端点实际单价核验，不用冻结报告里的公开参考价计算值冒充实付金额。缓存读取 1,024 已包含于实际输入中，推理 1,338 已包含于输出中。没有额外探活或计费查询。

主要审计记录：

- `experiments/decision_memory_s14c_r2/live-results/S14-C-R2.json`：实际 wire 可见导出、原生响应可见消息、解析后 AI/ToolMessage、Manifest、Usage、unsent_requests、checkpoint 终态。
- 同目录 `ledger.jsonl`：出站前 fsync 保留名额、结果及轨迹停止记录。
- 同目录 `ATTEMPT.json`、`STOP.json`：独立身份与停止原因；不再执行该 R2。

| R2 文件 | SHA256 |
|---|---|
| ATTEMPT.json | `9ce1e474b9f76937ee158f0169fab4931fcfcc30f68e7a60d9185b59a20a6d4a` |
| ledger.jsonl | `4bb513c3b64606e2a8c0ad2fa11fffa65025ce5933ecd5ed1ad4e23f9e6bc11e` |
| S14-C-R2.json | `5af11c47c50dc7c0905fa8fda8a7a2cd43b6832785fc660122867825dc174799` |
| STOP.json | `eba2ce18ddab5cc51075d49c4868921dcbe69e2c3005ca76196b1444a4ab2349` |

旧 S14-C freeze、结果、ledger、STOP 的哈希仍分别为 `5cae2c37373c0e88574e689ef89b0464670631cfda4d57473c75e458abd7d2d3`、`5847540011cf2612c95778755be6e164db8458fd41c6ea30dbb69ac135dda896`、`ba455a7e34387d27c57cd3c05c07490c594873ef2ce12282cd9c184ba321915e`、`aa10bc030c740b3d4f17494039501131c13e962b3b5dbad5778a1137c259a3dc`，执行前后核对未变。R2 verify 也覆盖原冻结与既有材料保全，E1/E2 未改写或重跑。

执行进程及排他锁已结束；pytest 未报 teardown 清理异常。冻结导出没有记录正式随机测试库名称，因此不另声称凭导出独立证明了该具体库的删除。执行后只读目录查询见 7 个 `workbench_test_*` 库，但没有执行前数量基线及本次正式库名，不能归因其为本轮残留；没有删除这些库或其他用户数据。

本轮只新增真实执行记录和本报告，没有修改生产 MemorySelector/ContextBuilder/Provider、Prompt、参数、工具 Schema、Oracle 或冻结执行器，没有新增基础设施开发、桌面部署、Kali 同步、自动提交或推送。

## 10. 五个最终问题与下一步边界

1. **R2 是否成功完成真实的模型—工具—模型闭环？** 是，已完成请求 1 → 三条成功 ToolMessage → 请求 2 的真实交互闭环；但没有完成整条决策任务并自然结束。
2. **Decision Blackboard 是否帮助模型恢复并使用久远历史？** 本样本有直接正向证据：A 来源及未验证声明进入真实请求，模型首批直接读到了正确 A 正文，并将结果带回主模型。已证明检索与补读通路的实际作用，尚未证明最终语义决策收益或相对其他模式的优势。
3. **模型是否正确理解 negative 的有限适用范围？** 尚无足够证据。关键正文已送达，但没有最终可见解释，不能替模型作答。
4. **较长 Blackboard 是否出现可观察的负面影响？** 观察到额外历史探索和上下文增长后停止；其中长归档回传是直接可见的主要增量。长板占用基础预算，但不能把全部问题因果归给板，也未观察到 Provider 协议失败。
5. **是否应该继续 S14-A/B 真实对照？** **目前不应直接继续。** 本轮仅完成部分链路，试运行 stopped 且未自然结束，不满足原先首条 completed 门槛；R2 也不会解锁旧入口。A/B 是否进行须后续单独授权，不能在本轮执行或借用剩余四次额度。

最终结论：**历史召回 → 原始证据补读 → 返回主模型已完成；正确理解 → 合理决策 → 自然结束尚未完成。** 停止归因于冻结实验输入包络，而不是检索失败、Provider 协议错误或已证实的模型语义错误。单条 C 组的部分成功与实际停止，均不构成优于 current/最近历史清单的比较结论。
