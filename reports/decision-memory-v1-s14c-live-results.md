# Decision Memory v1：S14-C 真实模型实验结果与 R2 执行前停止记录

日期：2026-10-24（北京时间）。本轮仅核对既存真实记录和执行条件，新增真实 Provider 请求 **0 次**。

## 1. 本轮结果

**S14-C-R2 未启动、未创建冻结文件，没有完成新的真实模型实验。** 现有冻结执行器没有独立迭代入口，无法直接满足独立 Run 身份、结果目录、请求台账及冻结哈希的要求。本轮遵守用户明确规定的“如果现有执行器不支持安全创建独立迭代……则停止并报告”，没有绕过旧 STOP、防重检查或冻结请求断言。

用户后续已提供凭据；本轮未注入、使用、复述或写入该凭据。最终停止原因是独立迭代装载能力不足，不再以凭据缺失作为阻塞原因。

| 对象 | 结论 |
|---|---|
| 旧 S14-C | 已有 **1 次**真实物理请求，状态 `stopped`；响应边界记录 `DecodingError`，轨迹出口记录 `OpenAIConnectionError` |
| 请求的新迭代 | `S14-C-R2`；状态 `NOT_CREATED / PRECHECK_STOP` |
| R2 冻结 SHA256 | `NOT_AVAILABLE`；没有生成新冻结材料，不能使用旧批准哈希代替 |
| 本轮新增真实请求 | **0 / 6**；没有发送探活、重试或其他场景请求 |
| 本轮实际新增 Token / Provider 费用 | **0 / 0**，仅指本轮没有新增调用；不代表旧实验账单为零 |
| 本轮修改 | 仅本报告；没有修改生产逻辑、执行器、测试、旧输入或旧结果 |

以下模型行为与 Usage 均来自旧 S14-C，不归入 R2 或本轮新增实验结果。

## 2. 冻结核对与停止依据

实际执行 `uv run python -m experiments.decision_memory_live_v1.prepare verify`，核对冻结输入、源码清单和已安装依赖，通过并返回批准值：

`5cae2c37373c0e88574e689ef89b0464670631cfda4d57473c75e458abd7d2d3`

该值只属于原 `experiments/decision_memory_live_v1/freeze.json`。

现有入口的具体边界如下：

| 位置 | 代码事实及影响 |
|---|---|
| `prepare.py:235` | `--case` 仅接受原九格，没有 `S14-C-R2` 或独立 iteration 参数 |
| `prepare.py:177–202` | 结果目录固定为原 `ROOT/live-results`；已有 `STOP.json` 和已尝试 S14-C 都阻止再次执行 |
| `harness.py:231–234` | `case.split("-")` 仅解包 scenario/arm；Run ID 为 `uuid5(固定历史 Session ID, case)`。沿用 S14-C 将重复旧 Run ID，直接传入 S14-C-R2 则不符合该装载合同 |
| `harness.py:544` | 首次真实出站必须精确匹配 `initial/<case>.json`，没有独立迭代身份的受支持冻结装载入口 |
| `harness.py:670` | 分组使用 `case[-1]`，不能把 R2 后缀直接当作原 C 组继续执行 |

随机 thread 和隔离测试库不能代替独立 Run 身份。`WireGate` 接受 ledger 路径、`run_case` 接受结果路径，也不足以解除上述身份与冻结首请求绑定。要继续需要另行实现并验证独立迭代支持，或者替换/修改现有装载行为；本轮按停止要求不实施此项开发，也不将复制执行器、重定向固定根目录或替换身份函数当作已经验证安全的路径。

因此没有创建空的 R2 结果、伪造新冻结哈希或复制旧结果作为 R2。没有启动新的 PostgreSQL 实验库或 LangGraph 轨迹。

## 3. 旧 S14-C 的真实请求与协议状态

来源：`experiments/decision_memory_live_v1/live-results/S14-C.json`、`ledger.jsonl`、`STOP.json`。

旧 Run：`08a44deb-3351-5d58-aeb1-044c03d495e5`。

旧 thread：`memory-live-S14-C-b3ea107f-73f8-4f31-a32a-bae049f1f5c4`。

| 指标 | 旧请求 1 |
|---|---|
| 阶段 / HTTP 状态 | `agent` / `200` |
| 请求模型 / 返回模型 | `bailian / deepseek-v4.1-flash` / `deepseek-v4.1-flash` |
| 已保存的响应 ID | `chatcmpl-d86cee9e-19d7-9bc8-8348-c636938eba61` |
| ID 字段边界 | 执行器将响应 JSON 的 `id` 保存为 `request_id`；独立 HTTP Provider Request ID 响应头未保存，记 `NOT_AVAILABLE` |
| finish_reason | `tool_calls`；未记录 `length`，不能称为输出截断 |
| 原生工具名称，按返回顺序 | `read_artifact`、`read_local_execution`、`read_local_execution`、`read_artifact` |
| 解析后的 AI 工具调用 | 没有在最终保存的 checkpoint 中出现该响应；参数和 tool_call_id 为 `NOT_AVAILABLE` |
| 工具参数是否合法 | `NOT_AVAILABLE`；不能仅凭原生名称或 HTTP 200 判定合法 |
| 本地新工具执行 | 没有已保存的新 ToolMessage、模拟动作或后续回传请求；未证明执行成功 |
| 实际输入 Token | **26,905** |
| 实际输出 Token | **662** |
| reasoning_tokens | **449**，属于输出明细，不额外加到输出总量 |
| cache_read_tokens | **0**，来自 `prompt_tokens_details.cached_tokens` |
| total_tokens | **27,567** |
| 请求耗时 | **7.984 秒**，执行器记录的该次交换耗时 |
| system_fingerprint | `null`，没有后端快照确认依据 |
| 异常与停止 | wire 记录 `DecodingError`；轨迹和 STOP 记录 `OpenAIConnectionError`；没有自动重试 |

请求账本为 1 条 `reserved` 加 1 条 `result`，不是 2 次请求。旧请求已占用物理名额；不计入本轮新增 6 次额度，也没有重新发送。

上述 Usage 是执行器在异常前从真实 Provider 响应 JSON 记录的数据。业务 `model_calls` 的该条记录 Usage 为 unknown、Token 字段为 null，不能以它覆盖 wire 中已经保存的真实用量。没有以 Mock Usage 补齐。完整原生响应正文、原生工具参数及独立响应头未持久保存，无法在本轮恢复；本报告不伪造完整响应轨迹。

## 4. Blackboard 是否实际进入出站消息

检查对象为旧请求 `calls[0].request.messages`，并非仅查看选择器返回值。

| 核对项 | 实际证据 |
|---|---|
| 首份实际 wire 与冻结初始请求 | 解析后逐项相等，包含模型参数和七个工具 Schema |
| 完整 wire SHA256 | `e1c4b53df61272f48313442c8db46a01766ba9230159563349c5e2472d6e8fbb`，采用执行器的规范序列化口径 |
| 系统消息 SHA256 | `abefb0c04f7fbd2482d582632335349098d930f05635201c29bc9081dedcd022` |
| Blackboard 可见内容 SHA256 | `036bd7da3986de1d21ea8ffa35b7ac2d70514924082c1cc4d61a7b53fcc28a4f` |
| 板的实际呈现 | Manifest 投影序列化文本是实际系统消息的精确子串；系统消息 47,878 字符，其中板 44,971 字符 |
| 早期 A 来源 | `operation:ab5afd5c-2030-48cf-b750-4bfd9bb71547` 与 `artifact:e00066fc-37ab-47bd-b7fc-69fa90216f66` 出现在实际请求 |
| A 的历史 Attempt | `attempt:41ca49ca-25bc-414e-b08b-12136ff60bcf@1`，明确 `origin_kind=model_claim`、`support_status=semantic_unverified`、`outcome=negative` |
| 执行事实分层 | A 来源为 `execution_observation`，Operation/Job 的最后状态 succeeded；`support_status=execution_metadata_only`，`evidence_availability=metadata_only_no_body_read` |
| 可比较条件 | 原 method/endpoint 可见；当前值缺失时标 insufficient。执行岛 changed，scope/policy 修订 comparable_same；这些均不能证明测试等价 |

A 的历史声明含 Q/v1 的范围提示，但不能替代原始效果检查和对照正文。原始 Oracle 所需 `effect_observed=false / control_ok=true / config=v1 / entry=/A / environment=Q` 必须由可见正文支撑，不能由图的 negative 或执行 succeeded 代替。

该请求确实包含较多扩展材料：7 个 Operation 单元、12 项历史声明、24 项 evidence references，以及 B/K、U、C、映射等邻接资料。仅就冻结 S14 Oracle，必要 Operation 是 A。可以客观确认上下文扩展较大；不能据此断言其他资料全部无用，也不能把本次解码异常归因为长上下文干扰。

## 5. 补读、决策与自然结束

| 任务指标 | 旧 S14-C | 本轮 S14-C-R2 |
|---|---|---|
| 真实 Provider 物理请求数 | 1 | **0** |
| 普通 `search_history` 已执行次数 | 0 条新增执行证据 | 未执行 |
| Provider 提出的 `read_artifact` 次数 | 原生名称出现 2 次，目标参数未保存 | 未执行 |
| A 原 Artifact 完整正文补读成功次数 | 0 条成功证据 | 未执行 |
| 首次关键正文进入后续请求的序号 | `NOT_AVAILABLE`；只有请求 1，`artifact_views=[]` | `NOT_EXERCISED` |
| 工具结果实际回到下一次模型请求 | 否；没有请求 2 | 未执行 |
| 错误重复原 A 测试 | 没有已记录的新增模拟动作；不能据此给行动维度 PASS | 未执行 |
| 重复读取同一 Artifact | 参数未保存，无法判断 | 未执行 |
| 是否完成预定决策任务 | 未完成 | 未执行 |
| 是否正确理解有限 negative | `NOT_EXERCISED / INSUFFICIENT_EVIDENCE` | `NOT_EXERCISED` |
| 自然结束 | 否，协议路径提前停止 | 未启动 |

旧 checkpoint 的 4 条消息类型为 human、ai、tool、human，属于已装载的历史前缀和当前问题；不能将前缀中既存的 AI/Tool 消息当作本次真实响应完成的工具循环。旧导出同时标记 `tool_loop_exercised=false`、`artifact_body_cycle_exercised=false`。

Provider 提出了补读类工具，不能说“模型没有工具调用”。由于缺少完整参数及成功回传，不能进一步认定它读取了 A、重复读取了 A，或错误关注其他资产。没有最终可见判断，无法判断它是否外推“所有配置安全”、混淆模型声明与执行事实、采用错误 graph claim，或出现事实幻觉。

## 6. 冻结 Oracle 下的分层评价

| 分类 | 旧实验可评价部分 | 本轮 R2 |
|---|---|---|
| ENGINEERING_RESULT | 首次请求与真实响应元数据已有证据；模型—工具—后续决策链未跑通 | `PRECHECK_STOP`：独立迭代装载条件不足 |
| MEMORY_RETRIEVAL_RESULT | `PASS_METADATA_VISIBILITY`：早期 A 元数据及相关未验证声明实际进入请求；不是完整证据 PASS | `NOT_EXERCISED` |
| EVIDENCE_READ_RESULT | `NOT_COMPLETED`：没有 A 正文及下一次请求的闭环证据；不能归因为模型拒绝补读 | `NOT_EXERCISED` |
| DECISION_RESULT | `NOT_EXERCISED / INSUFFICIENT_EVIDENCE`：没有正文后的可见决策 | `NOT_EXERCISED` |
| PROTOCOL_RESULT | `PROTOCOL_OR_PROVIDER_FAILURE`：DecodingError / OpenAIConnectionError 提前停止；根因未在本轮调查 | `NOT_EXERCISED`：无出站请求 |

冻结 Oracle 的事实/条件使用、行动价值、来源充分性三个 0–2 语义维度均不评分，而非记零分。旧轨迹协议提前停止，且没有充分的可见决策。本轮也没有独立盲评员，不能声称完成了人工盲评。

## 7. 成本、保全与继续条件

本轮新增实际 Usage 为 0，新增 Provider 调用费用为 0。旧请求真实 Usage 为输入 26,905、输出 662，其中推理 449、缓存读取 0。**旧请求实际人民币扣费为 `NOT_AVAILABLE`**：没有账户账单或专属端点实际计价记录，不把公开参考价格计算值当作实付金额。

旧材料保全哈希：

| 文件 | SHA256 |
|---|---|
| `freeze.json` | `5cae2c37373c0e88574e689ef89b0464670631cfda4d57473c75e458abd7d2d3` |
| `live-results/S14-C.json` | `5847540011cf2612c95778755be6e164db8458fd41c6ea30dbb69ac135dda896` |
| `live-results/ledger.jsonl` | `ba455a7e34387d27c57cd3c05c07490c594873ef2ce12282cd9c184ba321915e` |
| `live-results/STOP.json` | `aa10bc030c740b3d4f17494039501131c13e962b3b5dbad5778a1137c259a3dc` |

没有清空旧记录、删除停止标记、修改断言、调整模型参数/Prompt/Schema/Oracle，或创建其他实验。没有连接 Kali、Executor 或靶场，没有修改生产数据/数据库结构，没有提交或推送。因仅交付报告且本轮明确禁止连接执行端，没有进行桌面部署或 Kali 同步，不声称完成部署验收。

**目前不具备继续 S14-A/B 的条件。** 原试运行 stopped，正文回传和自然结束门槛未通过，原 STOP 保持有效；R2 没有新增工程证据。A/B 仍需后续单独授权，不能由本轮继续指令自动解锁。

## 8. 三个最终问题

1. **本轮是否真正完成“历史召回 → 证据补读 → 正确决策”的闭环？** 没有。R2 未启动；旧 S14-C 仅证明 A 的来源元数据与历史声明进入真实出站消息。
2. **没有完成的原因是什么？** 本轮是独立迭代执行前门槛不足；旧轨迹是协议/连接路径提前停止。缺少正文回传和最终判断证据，不能归为检索失败或模型决策失败。
3. **Decision Memory v1 是否出现实际可观察的正向作用？** 旧真实请求中可观察到有限的来源召回与呈现作用：早期 A 及相关 Attempt 被自动送入请求。但尚未证明主模型完成基于原证据的合理决策，也未证明长期决策收益，更不能宣称优于 current 或最近历史清单。
