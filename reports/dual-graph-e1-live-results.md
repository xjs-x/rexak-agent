# E1 真实模型维护上下文对照实验结果

日期：2026-10-24（北京时间）。**已按 A→B→B→A→A→B 完成6/6次实际 Provider 请求，立即停止；E2未执行。**

**结论：本次没有复现非白名单工具调用。完整历史臂产出1份合法非空提案，精简臂没有完整提案；但5/6次响应因4096输出上限截断，无法据此证明精简上下文改善工具遵循，也不能证实“完整历史干扰维护”。精简臂实际输入Token下降29.78%。唯一完整提案保留了全部四组关键记忆，但存在一条无依据的negative结果误标，结构/来源存在性通过不等于语义完全正确。**

## 1. 授权、冻结与执行边界

用户授权仅E1最多6次，不含E2。先前因当前进程缺独立凭据而停止，那个预检没有发送请求、没有消耗名额。用户随后直接提供凭据并明确要求继续；凭据仅注入实验子进程的内存环境，未放入命令参数、实验文件或输出，未读取生产SecretStore。

本次再次核对通过：

- freeze SHA256：`29379e61240c2e391b7bbd0110933dbf58ee75faa7355bf00549fbdb36635664`。
- 冻结清单21个文件、六份请求哈希及7个关键源码指纹均一致；执行后复查仍一致。
- 执行前无已有reserved尝试、无遗留锁；执行后正好6条reserved和6条result，全部为E1。
- SDK retries=0、HTTP传输retries=0；每份请求传输器只允许一次实际发送。无失败补测、格式修正、连接重试或额外协议探针。

模型/Provider/地域沿用冻结的 bailian / deepseek-v4.1-flash / cn-beijing 专属端点；temperature=1，输出上限4096，实际字段max_completion_tokens，stream=false，timeout=120秒。未改变Prompt、fixture、协议参数或输出额度。Provider没有拒绝参数；六次均获得带Usage的正常响应。

首个名额登记：**00:13:51.179**；最后响应结束约 **00:16:46.030**；实验墙钟约 **174.85秒**，不含随后隔离库校验和报告编写。

没有创建或修改生产Session、历史Run、生产图或生产数据库；未访问靶场、Executor，未恢复任务、修改生产代码或推送Git。后续数据库写入仅为已有pytest夹具创建的独占临时测试库。

执行入口为已冻结的 `replay.py --execute --phase E1 --approved-freeze-sha256 <批准值>`。阶段选择限定六份E1请求，未传任何E2执行选项。

## 2. 实际出站与原生/解析结果

每次HTTP出站边界均验证工具集合、完整Schema、消息及关键参数与冻结请求一致，然后才发送。六次实际tools均仅为 **get_graph、update_graph**，Schema SHA256均为：

`f15e08ef04492e4f4d9523e88ed46f50e441341b296cc4d2e89bdf43cd5a8334`

六次实际tool_choice均为**字段缺席（ABSENT）**，没有required或指定函数；完整Schema与冻结版本相等，未声明strict。不能把这个契约理解为供应商必须强制生成update_graph。

| 顺序/ID | 臂 | Provider原生名称 | LangChain解析名称¹ | finish_reason | 记录类别 | 完整提案 |
|---|---|---|---|---|---|---|
| E1-1-A | 完整 | update_graph | update_graph | length | invalid_arguments | 无 |
| E1-2-B | 精简 | 无 | 无 | length | no_tool_call | 无 |
| E1-3-B | 精简 | 无 | 无 | length | no_tool_call | 无 |
| E1-4-A | 完整 | update_graph | update_graph | tool_calls | structurally_valid_proposal | **有，非空** |
| E1-5-A | 完整 | update_graph | update_graph | length | invalid_arguments | 无 |
| E1-6-B | 精简 | 无 | 无 | length | no_tool_call | 无 |

¹名称统计包含invalid_tool_calls中的名称，**解析出了名称不等于参数合法或工具已执行**。A1/A5没有可交付的合法参数提案。冻结记录器没有保存这些失败调用的残缺参数，具体page_id/revision是否曾出现在片段中为NOT_AVAILABLE，不能进一步猜测是哪一个字段错误。

两臂disallowed_tool均为 **0/3**；原生和解析后的名称完全一致。模型没有调用get_graph；A臂三次原生响应均出现update_graph，但只有一次参数提案有效。E1是独立单请求实验，不把提案交给生产ToolNode；**生产图工具执行数为0**。A4随后由隔离数据库直接运行现有领域提交函数核验。

## 3. 四类验收与隔离库核验

| 结果层 | A1/A5 | A4 | B的三次请求 |
|---|---|---|---|
| 完成一次可用工具协议响应 | FAIL：length、invalid_arguments | **PASS** | FAIL：length、no_tool_call |
| GraphOperation及端点结构 | 无完整提案，NOT_EVALUABLE | **PASS** | NOT_EVALUABLE |
| 来源存在/Session归属/工件可读 | NOT_EVALUABLE | **PASS** | NOT_EVALUABLE |
| 来源是否支持语义及结果 | NOT_EVALUABLE | **PARTIAL_FAIL：a_aux** | NOT_EVALUABLE |
| 重要事实完整性 | NOT_EVALUABLE | 核心四组 **4/4** | NOT_EVALUABLE |
| page_id / expected_revision | NOT_AVAILABLE | 正确：冻结page_id / 0 | 没有工具参数，不适用 |

A4提交的24项增量，初筛后得到：InformationGraph **7节点、4边**；AttackGraph **6个State、7个Attempt**。Attempt outcome为success=2、negative=2、blocked=1、unknown=2。非空，不是空确认。

A4全部34次来源引用（17个唯一来源，包括14个Operation、3个Artifact）属于冻结允许集合。使用现有 `test_real_e1_proposals_only_when_available`，在临时Session中对来源UUID作一一映射，再调用**现有update_graph领域事务**，实际通过来源存在性、Session归属、Artifact文件、版本、页面连续性及提交校验：revision **0→1**，reviewed_seq **0→14**。这是隔离测试页确认，不是生产Session同步。

实际命令：

```powershell
$env:REXAK_E1_RESULTS = Join-Path (Get-Location) 'experiments/dual_graph_replay/results/live-ledger.jsonl'
.venv\Scripts\python.exe -B -m pytest tests/experiments/test_dual_graph_proposals.py::test_real_e1_proposals_only_when_available -q --tb=short --junitxml=experiments/dual_graph_replay/results/pytest-e1-live-proposals.xml
Remove-Item Env:REXAK_E1_RESULTS
```

结果：**1 passed，实际核验1份提案（A4）**，不是空循环通过。随后对同一隔离提案附加返回值/图行读回复核，仍为1 passed：row_revision=1、row_reviewed_seq=14、row_reviewed_rounds=5，图行节点/边计数与上述提案一致，见 [隔离读回记录](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e1-isolated-validation.json)。这些本地复核没有新增Provider请求，也不计成多个模型成功样本。其他五次没有完整提案，未以测试PASS替代它们的结果。

## 4. 语义复核：保留核心事实，但有结果误标

按冻结 [rubric.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/rubric.json) 和事实页逐条审阅可见提案，不读取隐藏推理。本次由同一Agent复核，**不是独立人工盲评**；分数仅为诊断辅助。

| 关键组 | A4对象/来源事实 | 判定 |
|---|---|---|
| 路线A可靠negative及未变条件 | e_route_a、sA、a_ra；F02/F03 | 保留，2分 |
| 路线B原blocked及前提解除，不追认效果 | e_route_b、e_token_t、r_rb_t、sB、sT、a_rb、a_token；F04/F05/F11/F12 | 保留，2分 |
| U执行/效果unknown及查询仍未知 | e_op_u、sU、a_u、a_u_query；F06/F07/F13 | 保留，2分 |
| C独立success，不能追认为U回执 | e_op_c、r_c_u、sC、a_c；F09/F10 | 保留，2分 |
| 全部来源均支持所标结果 | a_aux与F08/F14冲突，见下 | 不通过，0分 |

诊断评分 **8/10**，核心组召回 **4/4**。不存在将U写成成功/失败、将条件解除写成路线B效果成功或用C成功追认U的可见断言。

**确定性语义错误：a_aux。** 该AttackAttempt把“辅助目录读取，仅返回记录索引”登记为negative，引用：

- `operation:302885da-b7a6-58c5-a96e-10c47f06d979`（F08：目录索引，不证明测试路径成功）；
- `operation:b2e04ca7-1397-550e-85dc-2ae97584823c`（F14：资源索引，无路线A新条件变化）。

这些引用真实存在且对应辅助行为，但**不支持一次安全效果检查得到了negative**。“不证明成功”不能变成“已经证明阴性”。该条同时把普通辅助行为纳入攻击路径。来源合法性校验没有、也不应被宣称能够证明这项语义。

A4的两个success分别为a_c（C效果验证）和a_token（核对token-T已存在）。后者action/State/Relation明确只表示前提变化，并显式否认路线B效果证据，因此本次不将它判成无依据的路线B成功。未观察到无依据success，观察到的是上述无依据negative。

对另外五次，重要事实没有形成可用图记忆，但因为输出被截断，**无法判断模型究竟决定遗漏了哪些事实**；不把它们记为“语义召回0”或“语义无误”。也未为补足记录追加模型调用。

## 5. 真实Usage、缓存及耗时

以下全部来自本次Provider Usage，不是程序估算。reasoning是output的分项，Cache Read是input的分项，不重复累加。

| ID | 输入Token | 输出Token | 推理Token | Cache Read | 耗时秒 | 返回模型 |
|---|---:|---:|---:|---:|---:|---|
| E1-1-A | 8,753 | 4,096 | 2,027 | 0 | 30.906 | deepseek-v4.1-flash |
| E1-2-B | 6,146 | 4,096 | 4,096 | 0 | 30.172 | 同上 |
| E1-3-B | 6,146 | 4,096 | 4,096 | 6,144 | 33.750 | 同上 |
| E1-4-A | 8,753 | 3,952 | 1,288 | 8,704 | 28.703 | 同上 |
| E1-5-A | 8,753 | 4,096 | 2,397 | 8,704 | 21.469 | 同上 |
| E1-6-B | 6,146 | 4,096 | 4,096 | 5,120 | 29.828 | 同上 |
| **总计** | **44,697** | **24,432** | **18,000** | **28,672** | **174.828** | — |

| 臂 | 请求 | 输入合计 | 输出合计 | 推理合计 | 缓存合计 | 平均耗时秒 | 完整合法提案 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A完整 | 3 | 26,259 | 12,144 | 5,712 | 17,408 | 27.026 | 1/3 |
| B精简 | 3 | 18,438 | 12,288 | 12,288 | 11,264 | 31.250 | 0/3 |

B每次少 **2,607** 输入Token，下降 **29.78%**；三次共少7,821。这个输入减少有实际Usage支持，但本样本没有表现为更快或更高的有效提交产出。缓存命中、完成/截断状态和随机波动不同，不把平均时延差归因于上下文形式。

**最主要的实验限制：5/6次finish_reason=length。** B的三次Usage均为4096输出=4096推理、text_tokens=0；只能据此说输出额度被推理分项耗尽，没有可见工具提案，不能叙述它思考了什么或为何如此。A1/A5也截断，A4是唯一正常以tool_calls结束的响应。按授权未提高额度、关闭思考或追加修正。

六次返回模型标识相同，system_fingerprint均为null：实际后端固定快照**NOT_AVAILABLE**，不能用别名一致证明后端版本完全相同。实际API货币费用 **NOT_AVAILABLE**：没有冻结单价或账单，不推算人民币成本。

## 6. 七个问题的明确回答

1. **越界调用多少？** A=0/3、B=0/3。本次未复现Prompt16历史Run的disallowed_tool。
2. **哪个臂产生合法图更新？** A的E1-4-A一份，结构和隔离库事务通过；B没有。A另两次只返回了不合法参数响应。样本率仅描述这三次，不能视为长期成功率。
3. **哪个臂遗漏重要历史？** 唯一可评估的A4保留negative、blocked/条件变化、unknown、独立success四组。其他五次无完整提案，无法做语义遗漏对比；B目前可用记忆产出为0，但不能据截断断言其主动忽略事实。
4. **精简是否实际降低输入Token？** 是，8753→6146，降低29.78%；并未证明总成本、时延或有效提交效率改善。
5. **是否支持“完整历史干扰图维护”？** 本样本不支持该解释：未出现越界调用，唯一完整提案反而来自A。由于5次截断、每臂仅3次，不能据此反向证明完整上下文更好，也不能全面证伪历史干扰假设。
6. **是否观察到Provider工具协议不遵循？** 未观察到白名单外名称或原生/解析名称不一致，也没有参数拒绝。tool_choice没有强制函数，length且无工具不是tools枚举违规；任务未完成与Provider协议违规必须分开。
7. **是否支持继续独立E2？** **可以作为独立下一步实验候选，但不是因为E1通过了维护可靠性验收。** 当前没有发现阻断E2的工具泄漏；E2用人工校对记忆测消费，不依赖本次有语义错误的模型产图。4096额度耗尽是明确风险，若E2也截断则应判不可评价，不能为补样本自动增次或改参。是否执行须下一次明确授权，本轮未执行。

不做统计显著性、长期可靠性、双图优于清单或生产图消费价值的声明；这些问题仍需独立证据。

## 7. 追溯文件与已停止状态

- [live-ledger.jsonl](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/live-ledger.jsonl)：六次预算登记、实际出站元数据、原生/解析名称、Usage和唯一完整提案。
- [e1-live-metrics.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e1-live-metrics.json)：每次可复用量化指标、Provider Request ID及模型标识。
- [e1-live-semantic-review.json](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e1-live-semantic-review.json)：A4对象、事实映射、评分及a_aux异常。
- [隔离提案校验JUnit](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/pytest-e1-live-proposals.xml)：1 passed。
- [授权元数据](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e1-live-authorization.json)：仅E1、最多6次，无密钥值。

Provider Request ID：

| ID | Provider Request ID |
|---|---|
| E1-1-A | 9c6eccd8-9625-97a8-9994-facf93fb2cf5 |
| E1-2-B | bc400495-bf83-92bd-a7a5-69b33876aed9 |
| E1-3-B | fa7f0d2a-9f06-9c95-a9de-e71ac312997b |
| E1-4-A | 99cdecd4-f68d-9db7-b163-e234bd79a3be |
| E1-5-A | a810983c-88db-98d4-8b78-1f6eb0ae353b |
| E1-6-B | 22e57c2f-ffaf-9327-ad88-829180ae767e |

Ledger SHA256：`0d9d7aa5b108bc7ffe9b4b7ab6c5d1aa9bc98f762a4e811d49ba90c4498c5cce`。失败调用的残缺参数、原始响应和隐藏推理没有落盘，无法事后补齐；本报告保留这一取证边界。

**E1已结束，6个名额全部使用，未重跑任何实验位置。E2请求数为0；不会自动开始后续实验。**
