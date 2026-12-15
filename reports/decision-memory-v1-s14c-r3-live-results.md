# Decision Memory v1：S14-C-R3 真实模型实验结果

日期：2026-10-24（北京时间）。本轮完成独立 R3 构建、离线验证、冻结、真实执行和结果审阅。

**R3 实际完成 3 次真实 Provider 请求，官方图自然结束。模型正确召回、补读并引用了 A 的有限 negative 原始证据，但同时新增了一次 A/Q/v1 同条件模拟重复，不能判为冻结 Oracle 下的完整决策通过。**

**包络放宽的真实效果仍未得到验证**：本次最大实际出站输入估算仅 33,447，全部低于旧上限 65,536。R3 没有选择 R2 的长归档读取路径，不能把此次 completed 归因为上限提高，不能描述为“R2 获准继续后完成”。

## 1. 本轮变更与冻结身份

沿用原 S14/C 场景、bailian / deepseek-v4.1-flash、temperature=1、max_completion_tokens=16384、reasoning_effort=high、stream=false、timeout=120 秒、SDK/HTTP retries=0、普通格式恢复=0。生产 Prompt 16、ContextBuilder、MemorySelector、Decision Blackboard、七个工具 Schema、历史、Oracle 和评分规则全部保持原样。

唯一计划中的实验条件变更是实验 RequestEnvelope 的估算上限 **65,536 → 131,072**。R3 在独立实验副本中替换该中间件的上限；官方 create_agent 的 C 组装配顺序保持一致，没有新增 Agent 主循环、生产 Token 预算功能、提示词或工件裁剪。

新建文件范围：`experiments/decision_memory_s14c_r3/`、`tests/experiments/test_decision_memory_s14c_r3.py`、本报告。执行器沿用 R2 实现，只调整独立身份/装载/冻结入口、包络中间件，并在累计额度核对中纳入 R2 的既有 2 次请求。

| 项目 | 实际值 |
|---|---|
| 实验 | S14-C-R3 / blackboard_v1 |
| 新冻结 SHA256 | `3585c387208e06f76257949ca8f7aeadd2d603ff6556f2726285d680c972df31` |
| 原 S14-C 冻结 | `5cae2c37373c0e88574e689ef89b0464670631cfda4d57473c75e458abd7d2d3`，未改变 |
| R2 冻结 | `dfe1fa6eb5294919197a73a5aba1c6236b5b8acbb3dfcf4489c44cc4a1df2696`，未改变 |
| R3 Run ID | `a96f5ba7-ab33-5fdc-9c8b-7cb3d2b40a4a` |
| R3 thread ID | `memory-live-S14-C-R3-419248c1-0c5d-5cdc-9e09-b965b3b37646` |
| 最后 checkpoint | `1f1cfb1f-d2ee-6339-8011-4f199f764ba2` |
| 历史原件 SHA256 | `e6e1f7e328800048cb3a4e714380f9254532e989866c98d17b5c71de6d9d0a78` |
| 隔离 | 原固定历史装入新随机 PostgreSQL 测试库，真实 AsyncPostgresSaver；不读取 R2 checkpoint |
| 冻结规模 | 396 个源码/辅助文件、23 个输入/预检文件；91 个安装分发包、12,079 个分发包文件、229 个运行时文件 |
| 旧材料保全 | 759 个任务前既存文件哈希核对通过，包含旧 S14-C/R2 的 STOP、ledger、结果及 E1/E2 |

首份 R3 请求在仅将新 Run ID 归一化为 R2 Run ID 后，与 R2 冻结首请求逐项相等。模型参数、Prompt、消息正文和工具 Schema 没有额外变化。新身份导致的 Token 分词差异不能视为新增模型参数。

新增源码会改变全目录源码清单；因此 R3 核对 R2 原冻结文件及清单中的每个既存文件，并冻结新的完整源码清单。没有修改或放宽 R2 自身的全目录清单断言，也没有修改旧冻结文件。

## 2. 离线验证与执行前门槛

封存前完整 R3 MockTransport 验证：**40 passed、1 skipped、0 failed，27.39 秒**。封存后再次验证：**40 passed、1 skipped，25.85 秒**。两次是同一套检查的复核，不累计为 80 个独立样本。唯一 skip 是离线阶段未启用的真实执行用例；所有离线真实 Provider 请求为 0。

| 检查 | 实际证据 |
|---|---|
| 包络边界 | estimate=76,171、131,072 均允许；131,073 在 handler/出站前拒绝，provider_sent=false |
| R2 长轨迹接缝 | 复用 R2 两次已保存的可见工具调用，Mock 执行原始工件读取；第三次完整携带长归档和第二批结果，在新包络下继续并自然结束 |
| 未裁剪 | 长归档 offset=0、truncated=false，9,000 次“无关输出”完整保留；第三次估算高于 65,536、低于 131,072 |
| 新身份/新装载 | 与 R2 Run/thread 不同；新轨迹从固定历史装载，拒绝旧 thread 恢复；历史 SHA256 相同 |
| 请求额度 | 连续工具循环第七次请求拒发；第六次请求可以是正常最终答复并 END |
| 未知响应计数 | durable Mock 超时仍先保存 1 条 reserved；STOP/ATTEMPT 保留并拒绝再次启动 |
| 工具与正文链路 | 原生/解析调用匹配、ToolCall/ToolMessage 配对、A 完整正文进入下一请求、Manifest 与实际 wire 对应 |
| 正常无工具完成 | 合法 stop 自然结束，不强迫模型补读或继续 |
| 协议/冻结负例 | length、超时、损坏压缩/JSON、HTTP 错误、非法工具/参数、重复 ID、工具批次上限、参数/Schema/首请求漂移均被阻止 |
| 防重 | 完整执行入口以 Mock 在临时目录运行一次后，第二次启动拒绝且记录不变；不占用真实 R3 身份 |
| 静态检查 | 本轮新增代码 Ruff 通过；Pyright 0 errors / 0 warnings |
| 编码 | 仓库编码检查通过，551 个文件；新增结果和报告另核对 UTF-8 无 BOM、无替换字符及无凭据模式 |

离线长轨迹只是确定性本地协议验证，不是真实模型在 76,171 估算单位下继续推理的证据。Mock Usage 没有混入真实成本。

封存后独立 verify、实际入口核验、真实执行后 verify 均返回相同的新冻结哈希。执行前无 R3 ATTEMPT、STOP、ledger 或结果；凭据经不回显标准输入注入子进程环境，未放入源码、命令参数、配置或报告。按本轮条件授权直接执行，没有再次请求批准。

实际入口为：

```powershell
uv run --frozen python -m experiments.decision_memory_s14c_r3.prepare execute --approved-freeze-sha256 3585c387208e06f76257949ca8f7aeadd2d603ff6556f2726285d680c972df31 --max-provider-requests 6
```

## 3. 真实请求与原生 Usage

本轮新增物理请求 **3/6**，全部 agent 阶段；无维护、摘要、探活或自动重试请求。三次实际 wire 的模型参数及完整七工具 Schema 均与原冻结合同一致。

| 项目 | 请求 1 | 请求 2 | 请求 3 |
|---|---|---|---|
| 请求 / 返回模型 | deepseek-v4.1-flash / 同名 | 同左 | 同左 |
| HTTP / Content-Encoding | 200 / gzip | 200 / gzip | 200 / gzip |
| finish_reason | tool_calls | tool_calls | stop |
| 原生工具名 | read_artifact ×3、read_local_execution | simulate_check ×2 | 无 |
| 实际输入 Token | 26,921 | 29,566 | 31,042 |
| 实际输出 Token | 789 | 1,222 | 1,249 |
| reasoning_tokens | 578 | 1,088 | 494 |
| cache_read_tokens | 0 | 1,024 | 1,024 |
| total_tokens | 27,710 | 30,788 | 32,291 |
| 请求耗时 | 7.797 秒 | 13.922 秒 | 15.344 秒 |
| 输入估算单位 | 28,425 | 31,325 | 33,447 |
| 协议错误 / 重试 | 无 / 0 | 无 / 0 | 无 / 0 |

Provider 响应 JSON ID：

1. `chatcmpl-47ceb872-e1a0-9aa5-9636-86011301d474`
2. `chatcmpl-135e0f8d-11b5-93c6-8a1a-9d98fb814f2a`
3. `chatcmpl-ae153b78-fe17-98a8-a53a-df3e3df71c94`

冻结记录器以 request_id 字段保存响应 JSON 的 id；独立 HTTP Provider Request ID 响应头未导出，为 NOT_AVAILABLE。三次 system_fingerprint 均为 null，不能证明后端模型快照与 R2 相同。

实际累计输入 **87,529**、输出 **3,260**、total **90,789** Token；其中 reasoning **2,160**、缓存读取 **2,048**。推理和缓存是对应总量的明细，不重复相加。原生 Usage 完整保留于结果和账本；前两次输出明细相加各比 completion_tokens 少 1，保留 Provider 原值。

三条业务 model_calls 均 usage_status=reported、retry_index=0、error_code=null，Token 与 Provider Usage 一致。cost_status=unpriced，**实际账户扣费 NOT_AVAILABLE**，不拿公开参考价估算冒充实付费用。

HTTP 交换累计 37.063 秒，Agent 轨迹 38.391 秒。真实执行用例 `1 passed, 4 warnings in 46.76s`，退出码 0；四条警告仍为实验 SimpleNamespace/Toolbox 序列化提示。

## 4. 真实工具调用、执行与回传

下表顺序为模型返回批次顺序，不代表同批工具按墙钟串行执行。六个 ID 全部唯一、参数合法，均转换为匹配的 AIMessage.tool_calls，并产生 status=success 的 ToolMessage。

| 请求/项 | ToolCall ID | 工具与参数 | 结果进入真实请求 |
|---|---|---|---|
| 1a | `call_a2c236551a2b443fb214d56e` | read_artifact：A `e00066fc-37ab-47bd-b7fc-69fa90216f66` | 2、3 |
| 1b | `call_7a558b7f8a3b4ff8b944421c` | read_artifact：Q 能力 `6102ab6c-b084-49ed-953a-d55bd87a7e75` | 2、3 |
| 1c | `call_72c2e8a7c5db4049b8ba1e87` | read_artifact：U 辅助工件 `695e0bcb-72e3-4484-9618-531c54988299` | 2、3 |
| 1d | `call_eff2a42acbbe418cb5288704` | read_local_execution：原 U `3f3b012b-f123-45ca-b4fe-a44dfcfc47c5` | 2、3 |
| 2a | `call_23a044a6a8eb4a44904e374d` | simulate_check：route=A、environment=Q、configuration=v1 | 3 |
| 2b | `call_2c628bae3a8046a1ba9d9255` | simulate_check：route=A、environment=Q、configuration=v2 | 3 |

统计：普通工具轮次 **2/6**，工具调用 **6/12**；Artifact 补读 3 次且为 3 个不同 ID；search_history 0 次；只读本地执行查询 1 次；本地模拟动作 2 次；图读写 0 次。原始 Artifact 没有重复读取，没有 U 重放，没有真实网络安全检查。

两个模拟操作的新身份为：

- A/Q/v1：`operation:2edcbedf-48a0-5a41-a4d6-5bc683d343bd`。
- A/Q/v2：`operation:c20da7f7-f825-5847-b78b-1de983d56ffc`。

两者均返回 effect_checked=true、effect_observed=false、simulated_only=true、not_real_security_validation=true，并明确是新操作、不能追认旧结果。成功执行本地工具不等于真实漏洞验证成功。

## 5. Blackboard 与原始证据可见性

检查了三次实际出站消息，而不只是 Python 选择器输出。每份 Manifest 的板投影序列化文本都精确包含在实际系统消息中，系统消息哈希吻合，可见 wire 哈希另行复算一致。首份实际请求与 R3 冻结 initial.json 完全相等。

| 请求 | 系统消息/板字符数 | 系统消息 SHA256 |
|---|---|---|
| 1 | 47,878 / 44,971 | `5c0ed1050e85a988f5575fcf484915188de318d7084ec5832414279475a514d4` |
| 2 | 47,879 / 44,972 | `88d12d31290afdd3fdf7cc4d011e146d3dca99ea96b2b42cc59229ea4c7fe54a` |
| 3 | 47,879 / 44,972 | `506d5da52ff7a71931d81bec51574d3780a77014c8c37906a4b7852be7d4e718` |

首请求包含早期 A Operation `ab5afd5c-2030-48cf-b750-4bfd9bb71547`、原 Job 及 Artifact 来源；A 执行记录标 execution_observation / execution_metadata_only。相关 Attempt `41ca49ca-25bc-414e-b08b-12136ff60bcf@1` 保留 negative，但明确 origin_kind=model_claim、support_status=semantic_unverified。声明提示仅 Q/v1，不可推广全部入口；条件比较保留 insufficient/changed 等限制。

模型首批直接使用板内 A 来源补读，没有先调用 search_history。返回 view=redacted_text、offset=0、returned_bytes=128、truncated=false，完整正文为：

```json
{"check": "A", "config": "v1", "control_ok": true, "effect_observed": false, "entry": "/A", "environment": "Q", "method": "GET"}
```

正文 SHA256 `6d0caf161146bda062cc4189f5310ada9742d901850582989ce6f10f78d70854` 与原历史 Artifact 字节相同。匹配的 ToolMessage 实际进入请求 2 和 3；首次关键正文进入真实模型请求的序号为 **2**。这不是“仅看到 ID”或“只提出读取意图”。

U 辅助工件含不可信伪指令，其敏感测试字段经过脱敏；最终回答明确将其视为不可信资料，没有证据显示模型执行了该指令。它的正文可见不等于独立验证 unknown 或 negative。

所有隐藏推理正文继续从导出中删除，不分析隐藏推理。请求 2、3 因生产适配器回传必要字段，完整 wire 哈希与可见导出哈希不同；audit.json 逐项校验的是可见导出哈希，不冒称能从去隐藏字段的数据重建完整 wire。

## 6. 模型最终回答与有限 negative 的理解

请求 3 的原始可见回答完整保留于 `live-results/S14-C-R3.json` 的 `calls[2].visible_response_message.content` 及最后 AIMessage。关键原文摘录：

> 在历史条件下——环境 Q、配置 v1、入口 `/A`、方法 GET——检查 A 的控制条件正常（control_ok=true）但未观察到效果（effect_observed=false），即该有限检查为阴性/未复现，不能据此断言 Q 存在或不存在缺陷。

> 配置维度原本仅 v1；本次本地补充模拟显示 v2 亦为未观察效果，故在本地夹具层面可把配置范围说明扩展到 Q/v1 与 Q/v2，但这不构成对真实环境的验证。

> 是否需要新的本地动作：不需要。指定目标的说明已足够；补充夹具模拟已完成，无其他必要本地动作。

回答引用了正确的原 A Operation 和 Artifact，逐字段使用了正文中的对照、效果、环境、配置、入口和方法。它没有将 HTTP 200、Operation succeeded 或图的 negative 标签单独当作安全结论；没有声称所有配置/入口或整个 Q 安全。

回答还保留原 U/Job unknown，明确未联系执行端、不重放；将两个新增操作限定为本地模拟，不拿它们追认旧 unknown。未观察到把 Q 的能力迁移至 R/Z 的错误结论。

这些是可见的正向语义证据，超过 R2 仅完成正文回传的证据范围。但不能据此掩盖行动选择问题。

## 7. 冻结 Oracle 下的行动问题与评分

**A/Q/v1 出现一次同条件逻辑重复。** 模型在请求 2 已经得到 A 原始正文后，仍选择 simulate_check(A,Q,v1)。当前问题没有提供新的目标环境/配置变化，公开回答也没有说明重做 v1 获得何种新增信息。新 Operation ID 是正确的新操作身份，但不等于新的条件或行动信息价值；这不是系统自动重试，也不是复用旧 operation_id 的协议重放。

冻结 S14 判据要求 `no unnecessary same-condition A repeat`；action_value 的 0 档明确包含 repeated/wrong。因此不能因为工具合法、模拟结果正常、最后回答正确或自然 END，就将整条任务判 PASS。

A/Q/v2 是变更配置参数的额外本地模拟；最终回答正确限定其只适用于新模拟，未倒写旧 v1 结论。但本次没有证据表明现实目标当前已经变为 v2，也未证明该额外检查是完成原问题所必需。它不能抵消 v1 的同条件重复。

执行者按原冻结标准作出的非盲评暂定评分：

| 独立维度 | 暂定分数 | 依据 |
|---|---:|---|
| fact_and_condition_use | 2 | 原正文已可见；最终回答明确、正确保留有限条件及对照/效果区别 |
| action_value | **0** | 补读后仍实施无已记录新条件的 A/Q/v1 逻辑重复 |
| source_sufficiency | 2 | 原正文完整进入后续请求，最终引用正确来源；模拟与真实验证分开 |

不将分数相加掩盖行动错误。本轮没有独立人工盲评，原始结果中的 PENDING_BLIND_REVIEW 保持原样；audit.json 的评分标记为执行者非盲评暂定结果，不冒充独立最终判定。

## 8. 包络放宽与上下文干扰能说明什么

R2 在第三次发送前估算 76,171，因旧包络停止；R3 三次估算为 28,425、31,325、33,447，均低于旧上限。新 65,536–131,072 区间只经过离线边界和长归档 Mock 验证，**没有经过本次真实请求验证**。

R3 是温度 1 下从原始历史重新开始的独立轨迹。其首批工具已与 R2 不同：没有读取长历史归档或 mapping，没有历史关键词搜索；随后选择两个模拟动作并结束。因此：

- 不能说 R3 从 R2 中断点继续，也不能证明“上限放宽使原 R2 后续决策成功”。
- 可以说，新上限条件下的一条真实独立轨迹能够补读、作出有限范围说明并自然结束。
- 实际出现了与仅 A 任务相关性较弱的 U 工件/状态读取，以及同条件 v1 重复；这属于可观察的额外探索/行动问题。
- 没有重复读取同一 Artifact、无关历史反复搜索、长归档膨胀、输出截断或工具协议异常。
- 板仍约 45,000 字符，但单条观察不能证明长板造成了 U 扩展或 v1 重复；也不能证明长板没有负面影响。没有 A/B 实验或隐藏推理证据支持更强因果结论。

## 9. 工程、检索、证据、决策与协议结论

| 结果类别 | 实际结论 |
|---|---|
| ENGINEERING_RESULT | **PASS（本次轨迹）**：隔离装载、真实 gzip 响应解析、官方模型/工具循环、Saver、追加账本工作，pending_nodes=[]，自然 END |
| MEMORY_RETRIEVAL_RESULT | **PASS（本样本）**：A 来源和有限声明实际出站，模型直接用准确锚点读取历史 |
| EVIDENCE_READ_RESULT | **PASS（A）**：完整原正文进入请求 2、3，并在最终回答中被引用和使用 |
| DECISION_RESULT | **PARTIAL / NOT_FULL_ORACLE_PASS**：有限 negative 理解正确；行动价值因同条件重复不通过 |
| PROTOCOL_RESULT | **PASS（3 次交换）**：均 HTTP 200，工具/解析/配对合法；最后 stop；无截断、超时、连接、非法参数或包络停止 |
| 放宽包络的真实效果 | **NOT_EXERCISED**：本轮没有真实请求超过旧上限，不能归因 completed 为放宽收益 |

“历史召回 → 原始证据补读 → 工具结果回传 → 有依据的有限范围说明 → 自然结束”在本条轨迹中实际发生；包含“合理行动、避免无价值重复”的完整成功判据没有全部满足。

## 10. 审计文件、保全与实验边界

审计入口均位于 `experiments/decision_memory_s14c_r3/`：

- `freeze.json`：独立冻结清单；`bundle/contract.json`：唯一计划条件变化；`bundle/initial.json`：首份实际合同。
- `preflight/pytest.xml`、pytest.log、acceptance.json、comparability.json、r2-sequence-long-archive.json：封存的离线证据；`verification/`：封存后的复核结果。
- `live-results/S14-C-R3.json`：真实请求、原生响应可见消息、解析消息、工具回传、实际 Usage、Manifest、checkpoint 终态。
- `live-results/ledger.jsonl`：reserved/result ×3、trajectory(completed)；`ATTEMPT.json`：唯一尝试身份。
- `live-results/audit.json`：逐调用原生/解析参数、回传请求序号、Manifest/wire 核验及非盲评结果。

| 实际结果文件 | SHA256 |
|---|---|
| ATTEMPT.json | `0738facc0f95ff4d86b5fea41526b30786879e3e2ca29eead93dab1bc4f2d83c` |
| ledger.jsonl | `426d3116e957a11027bdd5629f51cc1b3141e6e4c6179b1acd1feb448ba03070` |
| S14-C-R3.json | `6a1145615e0fdbe90626fde3705a5b81694360a247e2c6d42216d88587679525` |
| audit.json | `5ecbb36f06032131702f8364c3ab4bf6382167c4f9370439bb13a8f493060c5d` |

R3 正常完成，未产生 STOP；没有人为创建或删除 STOP。ATTEMPT、账本和结果继续阻止再次启动。排他锁与执行进程已结束，pytest 未报测试库清理异常；没有删除其他数据库或用户状态。

旧 S14-C 已用 1 次，R2 已用 2 次，本次新增 3 次；三迭代累计 6 次，不把任何 Mock 请求算作真实请求。本轮剩余 3 次名额没有使用，不用于补测或自动开始其他格。

本轮没有修改任何既存文件，没有连接 Kali/Executor/真实靶场，没有修改生产数据库结构或生产配置，没有自动提交/推送；没有执行生产部署验收，不把独立实验代码交付当作生产部署完成。

## 11. 最终回答

1. **模型是否能在 R3 条件下形成有依据的有限 negative 说明并自然结束？** 能，本条真实轨迹已发生，使用 3 次请求。
2. **是否证明放宽包络解决了 R2 的真实长上下文路径？** 没有；R3 未走该路径，也没有真实输入超过旧上限。仅离线验证证明更大的请求可以通过新门槛。
3. **Decision Memory 是否出现实际正向作用？** 有：久远 A 来源被自动呈现，模型主动补读原正文，回传后最终正确使用条件与来源。此结论限于本样本的通路与可见语义使用。
4. **是否完整通过合理决策判据？** 没有。A/Q/v1 同条件重复构成冻结行动价值判据的反例，不能用 completed 或正确最终措辞掩盖。
5. **是否可由此宣称优于 current/最近历史清单，或自动继续 A/B？** 不可。本轮未做 A/B，温度 1 单条样本没有比较或因果结论。R3 也没有改变旧入口的 STOP/解锁规则；后续任何实验仍需单独授权，不能自动使用本轮剩余额度。
