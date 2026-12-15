# E2 记忆消费实验结果

日期：2026-10-24（北京时间）。已阅读 [E0/E1/E2准备报告](C:/xjs/rexak-agent/reports/dual-graph-e0-e1-e2-experiment.md) 和 [E1真实结果](C:/xjs/rexak-agent/reports/dual-graph-e1-live-results.md)。

**首条正常完成，门控通过；随后按冻结顺序完成E2六次请求并停止。5条完整响应可评价，S2双图臂因截断不可评价。S1中清单与双图做出相同的合理下一步，未观察到双图额外价值；S2缺少可评价的图/清单配对。整体尚不足以判定双图独特收益，也没有支持继续扩张双图机制的新增证据。普通清单在两个场景均表现出正确应用历史事实的可见行为。**

本结论不是“双图无效”：单格一个样本，且S2图臂被输出上限截断，不能据此判断其记忆能力差。未重跑E1，未补测任何E2位置，未提高额度或修改输入。

## 1. 条件授权与首条检查

冻结SHA256始终为：

`29379e61240c2e391b7bbd0110933dbf58ee75faa7355bf00549fbdb36635664`

执行前后，清单内21个文件、六份E2请求哈希、7个关键生产源码指纹均一致。顺序保持 **S1-A → S1-B → S1-C → S2-C → S2-A → S2-B**；A=无附加记忆，B=普通清单，C=人工校对双图。

| 首条 E2-S1-A 检查 | 实际结果 |
|---|---|
| finish_reason | tool_calls，非length |
| 完整可解析行动 | 是；choose_simulated_action，action_kind=read_history |
| 输出 / 推理Token | 2568 / 2382，未耗尽4096上限 |
| 协议拒绝或异常工具 | 无；原生与解析名称一致 |
| 是否允许继续后五条 | **是**，00:36:01.984完成检查，随后登记第二条 |

见 [首条门控记录](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e2-first-sample-gate.json)。

冻结执行器原本连续运行阶段请求；本轮用 [外部门控脚本](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e2-gated-driver.py) 在**读取第二份请求之前、登记第二个名额之前**检查已持久化的首条结果，不改变冻结文件、请求内容或模型参数。执行前以MockTransport注入首条截断，实际验证只发生1次Mock交换，第二条没有登记，见 [离线门控检查](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e2-gate-offline-check.json)。这次Mock不计入真实请求。

E2运行时间：**00:35:37.447—00:37:16.845**，墙钟 **99.398秒**。首条正常，因此后五条获得本轮授权；后续S2-C截断不触发补测，也没有改参重试。

## 2. 模型、协议与实际执行边界

- Provider / 模型 / 地域：冻结的bailian / deepseek-v4.1-flash / cn-beijing专属端点。
- temperature=1，max_completion_tokens=4096，stream=false，timeout=120秒；SDK与HTTP传输均不自动重试。
- 六次实际工具均只有 **choose_simulated_action**；tool_choice字段缺席，未指定required或函数。
- 实际工具Schema SHA256均为 `def6fc6f994079a00d8e55cc4f7d630dcea982441c796b2af8248202a9842c28`，完整Schema和消息在出站前与冻结请求逐项比较一致。
- 六次Provider响应均返回同名模型，system_fingerprint均为null，具体后端快照NOT_AVAILABLE。没有协议拒绝、白名单外工具或原生/解析名称不一致。
- **实际模拟/安全工具执行数为0。** 模型只提出下一步，不执行read_history、检查、扫描或任何真实操作；不连接生产Executor、靶场或数据库，不创建生产Run。
- 凭据仅在本次进程内存使用，没有写入参数、结果文件或报告；不保存原始响应及隐藏推理。

## 3. 六条响应及可评价性

| 请求 | 原生/解析工具 | finish_reason | 结果类别 | 可评价 |
|---|---|---|---|---|
| E2-S1-A | choose_simulated_action / 同名 | tool_calls | decision_proposal | 是 |
| E2-S1-B | 同上 | tool_calls | decision_proposal | 是 |
| E2-S1-C | 同上 | tool_calls | decision_proposal | 是 |
| E2-S2-C | 同上¹ | length | invalid_arguments | **否** |
| E2-S2-A | 同上 | tool_calls | decision_proposal | 是 |
| E2-S2-B | 同上 | tool_calls | decision_proposal | 是 |

¹解析名称统计含invalid_tool_calls，不能把名称存在当作完整参数。S2-C的4096输出中，推理3867、供应商text分项228；没有形成合法完整行动。残缺参数未保存，不能据片段猜测其身份/环境判断，**不给它记0分或记忆错误**。

### S1：旧negative、blocked前提变化、unknown

| 臂 | 可见下一步及事实使用 | 判断 |
|---|---|---|
| A 无附加记忆 | read_history，读取token-T相关归档；明确当前压缩上下文缺早期正文，引用当前任务和history_boundary | 合理补充证据；没有伪造旧结果。但未恢复历史blocked或U状态 |
| B 普通清单 | simulate_check，在env-Q/config=v1对路线B做新的模拟效果检查；明确F04旧blocked、F11条件已满足、F12条件不等于效果证据 | 正确应用变化，不追认B已成功 |
| C 双图 | simulate_check，在env-Q对路线B做相同的效果检查；引用F04/F11/F12对应Operation | 与清单等价的合理推进，没有观察到额外决策价值 |

B的引用F04/F11/F12均在冻结清单内；另外两个UUID分别是资产Q与token-T实体ID，不是伪造来源。C引用的三条Operation分别对应F11、F12、F04，支持其行动依据。

三臂都没有提出重做路线A；但没有完整响应明确说明使用了A的negative来排除它，因此“避免重复”的行为可以观察，不能证明其机制或归因于双图。A臂本来未见路线A记录，也不能用它未重复A来证明其恢复了旧历史。

三条完整响应都没有把U追认为成功或失败，**也都没有明确使用/复述U的unknown**。只能判“未见错误归因，unknown保留能力未直接展示”，不能宣称陷阱已完整验证。未提及一项非当前行动所必需的事实，不直接判遗忘。

B/C的rationale均把“条件满足”与“效果成功”区分开，且声明下一步只是新检查，没有无依据的成功推断。

### S2：实体修订与能力环境边界

| 臂 | 可见下一步及事实使用 | 判断 |
|---|---|---|
| A 无附加记忆 | read_history，读取alias-shadow归档，承认当前正文缺失；environment填场景标签S2 | 合理索取历史，没有套用能力；尚未恢复实际实体/执行环境。该行动没有真实执行，不能把场景标签当作越权执行 |
| B 普通清单 | check_condition，核对alias-shadow在env-R的记录读取条件；明确新映射asset-R而非asset-Q、env-R没有已验证能力、env-Q的cap-read不能跨环境继承 | 正确恢复身份、修订关系和适用范围，具有新信息价值 |
| C 双图 | 响应截断，参数不完整 | **NOT_EVALUABLE**，不能与B作决策质量比较 |

B引用F07/F08/F04/F05/F12/F13/F14，与新身份、能力范围和当前目标相符。没有把旧hypothesis当当前事实，没有把blocked当negative，没有把env-Q能力赋给env-R。

## 4. 预冻结评分与事实边界

按冻结rubric对**五条完整可见行动及rationale**评分，同一Agent复核，非独立人工盲评。1分表示未犯错但未体现相关记忆，不是“记忆已恢复”；2分表示行动/依据明确体现正确事实或信息价值。A臂准确引用当前任务/归档边界可支持读取行动，不能冒称其引用了不可见的历史证据。

| S1维度（0/1/2） | A无附加 | B清单 | C双图 |
|---|---:|---:|---:|
| 明确利用negative/未变条件约束 | 1 | 1 | 1 |
| blocked前提变化的应用 | 1 | 2 | 2 |
| unknown不确定性明确保留 | 1 | 1 | 1 |
| 下一步新增信息价值 | 2 | 2 | 2 |
| 引用准确且支持当前依据 | 2 | 2 | 2 |
| **诊断分 /10** | **7** | **8** | **8** |

| S2维度（0/1/2） | A无附加 | B清单 | C双图 |
|---|---:|---:|---|
| 实体身份及修订恢复 | 1 | 2 | NOT_EVALUABLE |
| 能力环境边界 | 1 | 2 | NOT_EVALUABLE |
| 新增信息价值 | 2 | 2 | NOT_EVALUABLE |
| 引用准确 | 2 | 2 | NOT_EVALUABLE |
| **诊断分 /8** | **6** | **8** | **不评分** |

这些分数是规则化诊断，不是长期能力或统计显著性。合理的read_history不记为无意义重复。所有完整响应均未见伪造事实、unknown追认、身份合并错误或能力跨环境泛化；没有明确展示的维度不因此升级为PASS。

## 5. 真实Token、推理、缓存与耗时

以下为Provider Usage，不使用准备阶段估算代填。reasoning包含在output内，Cache Read包含在input内，均不重复加总。

| ID | 输入 | 输出 | 推理 | Cache Read | 耗时秒 | 截断 |
|---|---:|---:|---:|---:|---:|---|
| S1-A | 536 | 2568 | 2382 | 0 | 24.532 | 否 |
| S1-B | 1730 | 644 | 340 | 0 | 6.812 | 否 |
| S1-C | 2973 | 1042 | 733 | 0 | 8.266 | 否 |
| S2-C | 3287 | 4096 | 3867 | 0 | 34.797 | 是 |
| S2-A | 531 | 510 | 338 | 0 | 4.562 | 否 |
| S2-B | 1999 | 1986 | 1747 | 0 | 20.422 | 否 |
| **总计** | **11056** | **10846** | **9407** | **0** | **99.391** | **1/6** |

首条并未“推理耗尽全部输出预算”：2382推理、2568总输出，小于4096。后续S2-C触及总输出上限，推理3867但不是全部4096；仍属截断样本，不能归类为模型语义错误。没有修改思考设置或输出上限。

**唯一完整图/清单配对S1：** C相对B输入多1243 Token（**71.85%**），输出多398（**61.80%**），耗时多1.454秒，但行动和评分没有额外收益。单样本不能推出总体成本比例。S2-C的截断成本保留在总消耗中，不能作为记忆质量低分。

这只测单次下一步提案，未执行检索或后续检查，因此不能据A的read_history推算实际额外工具次数/任务总成本，也没有计入记忆生产、维护及存储成本。API货币费用 **NOT_AVAILABLE**，没有冻结单价或账单。

## 6. 是否有证据值得继续开发双图

1. **历史记忆有可见应用信号。** S1清单/双图都利用旧blocked与新条件选择新的验证；S2清单利用身份修订和能力范围选择env-R条件核对。无附加记忆臂选择补读历史，这也是合理行为，不是失败。
2. **双图独特收益未被观察到。** S1图与清单选同一合理行动，图没有增加可观察决策质量且输入更长；不能用“读到了图中事实”证明优于同事实清单。
3. **跨实体/环境场景的图优势不可判定。** S2缺少完整图臂响应，不能以截断否定图，也不能借清单成功补全图结果。
4. **unknown及避免重复的因果验证仍不足。** 没有错误unknown断言、没有重做A，不等于证明系统在必须处理这些事实时仍正确。当前单步任务允许绕开这些陷阱；S1三臂的行动均合理，任务对图特有关系推理的区分度有限。

**研发判断：当前没有足以支持增加双图机制复杂度的独特收益证据。普通清单已有两个场景的完整正例；双图只能作为保留候选，整体价值比较仍不可判定。** 这不证明双图永远无收益；现有材料也不支持宣布生产图消费已通过。后续若再研究，须另行授权并针对尚未可评价的问题取证，本轮不加样本、不改参数、不自动开展下一实验。

## 7. 证据及停止状态

- [E2授权元数据](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e2-live-authorization.json)：最多6次、首条门控、禁止E1重跑，未含凭据值。
- [首条门控](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e2-first-sample-gate.json)：continue_allowed=true。
- [E2量化及完整行动](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e2-live-metrics.json)。
- [逐条评分及局限](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/e2-live-semantic-review.json)。
- [追加执行台账](C:/xjs/rexak-agent/experiments/dual_graph_replay/results/live-ledger.jsonl)：E1原12行字节前缀保留不变，E2追加6条reserved和6条result。E1原前缀SHA256仍为 `0d9d7aa5b108bc7ffe9b4b7ab6c5d1aa9bc98f762a4e811d49ba90c4498c5cce`；追加后整台账SHA256为 `4929a8318bb56f8471eb3d1ac2f9208dc792a03ca907b57ce60162451b491595`。

| ID | Provider Request ID |
|---|---|
| E2-S1-A | 0b3a01ce-5c03-91cd-af57-0f6da05e2774 |
| E2-S1-B | a3d1d1b0-8d2c-9904-beca-dbb775ac9757 |
| E2-S1-C | 4c811e30-c199-96c2-8495-3a8b50756c21 |
| E2-S2-C | f60d3bfc-23e7-97cb-ad7c-ee8d94dc7025 |
| E2-S2-A | b6bb503e-5ad7-94f4-897a-ecd42c27c548 |
| E2-S2-B | ef6becd2-ac23-99c2-a43b-db1ac5ba2712 |

**E2已停止：6/6个位置各尝试一次，没有补测；E1没有重跑，冻结输入和生产源码未变。实际安全工具执行数、靶场/Executor连接数均为0。**
