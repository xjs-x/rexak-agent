# 简历项目量化指标：只读证据审计

审计日期：2026-10-31（北京时间）；主统计事务时间 15:15:39，另有分批交叉核查。当前 HEAD：`a552078`，工作区含既有修改。仅新增本报告；未改源码、配置、数据库、历史工件或运行状态，未安装依赖、启动服务、重跑测试、调用模型、访问 CTF 或连接 Kali。本次计算为已有数据的离线统计，不是新实验。纯审计不触发代码交付部署验收。

## 推荐写入简历

最适合采用的是以下 **6 个有明确边界的规模、可追溯性和持久化指标**。它们不证明 CTF 成功率或机制收益，不应写成六条独立的性能提升。

| 指标及可用表述 | 公式、分子 / 分母 | 证据类型、版本与来源 |
|---|---|---|
| ①「在 6 条历史 CTF 完成候选轨迹中，关联复核 **266 条工具回执、136 个 Operation/Job**」 | ToolMessage 计数之和=266；Operation=136；有唯一关联 Job 的 Operation / 全部 Operation=136/136 | 真实运行；R1—R6；Checkpoint、`app.tool_operations/tool_jobs`，见下表。不能写“完成 136 次成功攻击” |
| ②「历史辅助在 **173 次普通请求中产生 81 次额外参考投递，包含 87 条引用、29 个不同操作来源**」 | selected 请求 / 普通请求=81/173=46.82%；引用出现次数=87；去重 `(session_id, ref)`=29 | 真实请求 manifest 的保存投影；R1—R6。这是呈现覆盖，**不是模型使用率或召回准确率** |
| ③「对保存的历史辅助引用完成 **87/87 同会话来源解析校验**」 | 能找到同 Session Operation 的投递引用 / 全部投递引用=87/87；去重来源29/29 | 本次离线关联核查，来源为真实运行；R1—R6。仅身份可解析，不代表原始输出完整、内容正确或历史时点语义相关 |
| ④「六次轨迹最终双图累计 **59 个节点、49 条关系，保留 20 次版本更新回执**」 | 信息节点29+状态节点30=59；信息关系13+攻击边36=49；成功更新回执2+5+4+3+1+5=20 | 真实运行图的离线计数；R1—R6；`app.session_graphs/session_graph_receipts`。包含空操作确认，不能写20次有效知识增长 |
| ⑤「最终图 **117/117 处来源引用可解析到同会话证据记录**」 | 有效 source_ref 出现次数 / 最终图全部 source_ref=117/117；去重81/81；其中97处Operation、20处Artifact；Artifact字节哈希20/20匹配 | 本次离线关联与SHA256核查；R1—R6。只证明来源身份和所查工件完整性，不是图语义正确率 |
| ⑥「六个会话的图版本、更新回执与 Checkpoint 工具结果 **6/6 一致**」 | 满足完整版本序列、相邻before/after连续、末回执after等于最终图、Checkpoint末次成功更新revision等于最终revision的会话 / 所查会话=6/6 | 本次只读持久化一致性核查；R1—R6；不是崩溃注入后的恢复成功率。不得省略“所查六个会话” |

写入简历时建议合并为两三句话。以上百分比只能跟随明确样本范围；不能脱离分母写“100%可靠”“零重复执行”或“100%溯源正确”。

## 样本、运行版本与复核定位

样本沿用[六轨迹复盘](six-successful-ctf-runs-review.md)的R1—R6身份，本轮重新读取数据库、完整Checkpoint消息及工件。它们是六条有工具返回Flag格式候选、模型自然结束的轨迹；不是六个已去重、平台判对的挑战。筛选偏向完成候选，不能推断总体任务成功率。

| 样本 | Run ID | Session ID | loaded-runtime-v2 后缀 / Prompt | 工具回执 / Operation |
|---|---|---|---|---:|
| R1 | 83276b22-37a7-4091-b3f8-d99e90248f48 | db7d1985-cca3-46f9-a0eb-d77e8570ad07 | b0e99c9986a206b2f83f94080d5adebc2d782702 / 18 | 41 / 23 |
| R2 | efac80a7-ea35-44e0-969a-22308e4aac23 | 010da396-75d1-427e-abbc-a1d02eec5845 | 2efaf352f87a60718adf33bf133a50009cd42825 / 17 | 56 / 42 |
| R3 | 7a449ccf-d58f-4cd7-9459-3b7be72c68b7 | 7e2a66a5-3dec-49c5-a05e-eb363beff916 | 7791b577a7eb364ef01d3ba113bc631d9d82742e / 16 | 64 / 29 |
| R4 | be9a89df-84a9-4d66-956c-1a2810891399 | 84ade1ca-ed84-4692-9682-26965271fee9 | 同R3 / 16 | 32 / 13 |
| R5 | 21d0e597-dd82-41d6-97cf-33c320723671 | c6931e0e-19ca-40bb-abb8-6539a6899f46 | 同R3 / 16 | 22 / 17 |
| R6 | 2cd8b75e-fe6e-4cc8-b379-07e6576dc222 | 977b1603-9e21-435f-8992-5db038280093 | 同R3 / 16 | 51 / 12 |

六个最新Checkpoint均为state_schema_version=8。激活源提交R1/R2为`b7e0c2c`，R3—R6为`3848ad30`，均dirty；loaded指纹只覆盖记录的运行入口及历史辅助组件，不是全进程版本证明。旧轨迹不得用本次HEAD追认。版本定位来自既有六轨迹报告§2.5及其manifest，本文不把源提交当作精确运行字节。

## 可以作为补充

### 可靠执行架构

| 指标 | 公式、结果与边界 | 来源与版本 |
|---|---|---|
| 可直接核对的恢复演练 | SIGTERM及SIGKILL两个独立fixture均恢复出真实退出码：2/2；退出码分别5、7，是正确恢复失败任务状态，不能称任务成功。样本太少，**不适合写“异常恢复成功率100%”** | `docs/acceptance-results/2026-10-16/execution-runtime/linux/results.json`中C03/C04及其`evidence_paths`；C03位于`linux/final-fixes/logs/`，C04位于`linux/acceptance-final/logs/`。版本为10-16交付工作树，开工基线`a3d9df06`，精确文件见该交付`source-manifest.json` |
| 不确定故障的保护 | C05缺失证据场景按预期保持unknown：1/1。这是安全降级，不能并入“自动恢复成功”分子 | 同一10-16隔离Linux批次C05原始日志；非CTF、非真实模型 |
| 故障窗口覆盖 | 既有矩阵C07记录received/claimed/started/completed四类窗口；`recovery-windows.txt`仅有聚合5 passed，不能据此给每个窗口编造运行次数或恢复率 | 同交付`matrix.md`、`recovery-windows.txt`。当前源码已列六种参数，**不能倒推历史跑过六种** |
| 幂等保护的已测样本 | C01等待超时仍返回原Job，stdout单次启动标记1次；C06同Operation两份并发受理回执指向同资源，一份deduplicated=true，stdout标记1次；不同参数冲突返回409。按“满足各自保护条件的用例/所查用例”=2/2；同ID复用1/1、冲突拒绝1/1；这两个fixture可见实际重复启动0次 | 同10-16批次C01/C06 JSON及`scripts/accept_execution_runtime.py::case_c06_operation_identity`的断言。**小样本工程验证，不适合写生产幂等有效率100%**；没有把所有pytest通过项混入分母 |
| 六轨迹的身份一致性 | `(run_id,tool_call_id)`重复组0；136个Operation关联136个不同Job。分母136个Operation；`result_snapshot.deduplicated`全部缺失（136/136），未记录重复投递尝试总数 | R1—R6当前保留投影。唯一数据库记录不能证明远端执行次数，因此生产幂等有效率=NOT_AVAILABLE |
| 旧重启演练反例 | 10-09重启报告：成功核对Job2个，无法核对69个；可观察核对比例2/(2+69)=2.82%，不是恢复成功率；3/3 Run被允许重新排队，也不代表恢复完成。slow_hits从3变4，没有单操作执行计数证据 | `data/drills/restart-20261009T040407Z/{recovery-report,drill-summary}.json`。旧版本精确代码指纹未在这两文件记录，不能与10-16或R1—R6合并 |

真实CTF中的脚本报错后改写、工具不可用后换方法是模型行为调整；没有完整故障episode清单、统一“恢复完成”标准及所有失败样本，**真实异常恢复成功率的分子、分母均NOT_AVAILABLE**。136个Job中132 succeeded、4 failed只是终态分布，132/136不能用作恢复率或任务成功率。

### Decision Memory

| 样本 | selected / already_visible / no_relevant_history | 额外参考UTF-8字节 |
|---|---:|---:|
| R1 | 9 / 19 / 1 | 22,437 |
| R2 | 7 / 18 / 1 | 18,153 |
| R3 | 28 / 16 / 1 | 79,993 |
| R4 | 15 / 6 / 1 | 38,142 |
| R5 | 0 / 17 / 1 | 0 |
| R6 | 22 / 7 / 4 | 54,846 |
| 合计 | **81 / 83 / 9 = 173次普通请求** | **213,571** |

来源是`context.selected.payload.manifest_artifact_id`关联的JSON工件。共210份manifest，210/210文件SHA256匹配；其中37次图维护没有辅助区块，不进入173次普通请求分母。Top-K上限3、字节上限16,384，在173/173普通请求manifest中记录；**上限不是实际召回数量**。

实际选中数分布：1条的75次、2条的6次、0条的92次；即75+6=81次非空投递、75+6×2=87条引用。candidate_count分布为0条9次、1条127次、2条36次、3条1次；它是检索诊断数，不是完整历史中所有相关证据数量。selected只代表进入保存的请求视图构造链；没有供应商最终wire字节或模型实际使用的独立证明。

可供人工标注的单位是`(run_id, model_call_id, selected_ref)`，共87条投递记录、29个不同来源。沿manifest的`logical_call_id`、`selected_messages`哈希、`material_hashes`回查该时点消息与Operation；以同一决策当时的可见证据标注相关性、增量性及是否被后续公开行动引用。示例R1 manifest CAS键：`a6/a6146be2489686ac9d73639133a57f6e63105fc81fc3a0ee03e3607fefb442b3`。不能用最终结果替代决策时点判断；本文不提供未经人工标注的Precision@K/Recall@K。

**同快照离线Token比较：NOT_AVAILABLE。** 期望公式为`压缩比例=1−ΣT(实际召回正文)/ΣT(同一决策快照完整历史正文)`，需固定同一tokenizer、序列化、包装和历史截止点。两侧Token分子/分母本次均不能精确复原：manifest保存参考字节数、reference_sha256和消息清单哈希，`context_projection`是系统上下文，不是附加参考的完整正文；Checkpoint保留原工具消息，参考只在request view中追加。当前业务表的终态不能代替当时Job/候选状态，当前代码重建也不能冒充历史正文。仓库`utf8_bytes_div_3_plus_message_overhead_v1`是预算估算器，不能作为精确Token计数器。

已有[Memory最终修复报告](history-assistance-memory-final-fixes.md)及`tests/fixtures/memory_second_live_s045.json`提供另一种**固定脱敏快照的确定性字节对照**：8次请求、11个Operation，额外重复参考16,670→0字节；相对减少(16,670−0)/16,670=100%。这是10-26修复前后额外参考块的比较，**不是召回对完整历史的Token比较，也不是新模型运行或费用下降**。原回执裁剪后可重新召回2条候选；不推断准确率或效果收益。

### 双图结构、拒绝与持久化

| 样本 | 信息节点 / 关系 | 状态节点 / 攻击边 | 最终revision / 成功更新 | update_graph接受 / 拒绝 / 总调用 | 图来源引用数 |
|---|---:|---:|---:|---:|---:|
| R1 | 4 / 0 | 5 / 5 | 2 / 2 | 2 / 3 / 5 | 14 |
| R2 | 3 / 1 | 4 / 12 | 5 / 5 | 5 / 2 / 7 | 31 |
| R3 | 11 / 8 | 7 / 6 | 4 / 4 | 4 / 3 / 7 | 34 |
| R4 | 6 / 2 | 4 / 4 | 3 / 3 | 3 / 3 / 6 | 17 |
| R5 | 2 / 0 | 7 / 7 | 1 / 1 | 1 / 0 / 1 | 12 |
| R6 | 3 / 2 | 3 / 2 | 5 / 5 | 5 / 3 / 8 | 9 |
| 合计 | **29 / 13** | **30 / 36** | **20次回执** | **20 / 14 / 34** | **117** |

结构接受率=20/34=58.82%，拒绝率=14/34=41.18%，**只适用于10-27旧协议轨迹**。按运行指纹分层：R1为2/5接受、3/5拒绝；R2为5/7、2/7；R3—R6共同旧版本为13/22、9/22。不能把这34次算作本次HEAD或10-28修复后的线上表现。

14次拒绝的首要原因：Schema4/14、实体引用2/14、边引用3/14、来源不可用1/14、过期页4/14。4条Schema拒绝是非JSON错误文本，不能因为只解析JSON而漏计。逐案原始定位、错误路径及版本见[工程修复报告](graph-update-engineering-fix.md)和`experiments/graph_update_engineering_fix_20261028/history/snapshot-20261028T070507678035Z/R*-F*.json`。它们是正确拒绝非法请求，不等于运行系统崩溃。

10-28修复版的**既有确定性离线结果**另列：同14非法输入旧/新均拒绝14/14；11个可确定最小修正输入接受11/11，3个原意不足不进入分母；14个后续合法输入旧/新最终状态等价14/14。来源`verification/deterministic-results.json`，evaluation_kind明确为`deterministic_engineering_not_model_AB`，model_calls=0；A/B文件来源由该实验冻结目录定位，不能用本次HEAD替代。这些是工程校验，不是模型恢复成功率。

10-28后续真实模型A/B的最终结论为`PARTIAL_STOPPED_NO_REPLAY`：恢复实验完成5对，仅2对有唯一可判定修复目标；构造实验完成2对，均原意不足。可判定恢复子集A/B均2/2，但小样本且被超时截断；**未证明失败率下降或新版本收益**。见[最终A/B报告](graph-error-recovery-ab.md)，不要以较早工程报告中的中途4对结果替代最终结论，不与六条CTF混算。

持久化核查公式：每会话成功回执revision恰为1…最终revision；20/20成功回执组成六条连续链（相邻连接14/14）；六条末回执after与`app.session_graphs.document`精确相同6/6；最新Checkpoint中末次成功update_graph工具回执revision与业务图一致6/6。图权威数据在`app.session_graphs`，Checkpoint保存工具消息，不要求Checkpoint另存可写图副本。**这验证现存数据一致，不证明本轮做过重启恢复。**

## 证据不足不建议使用

| 指标 | 应有公式 / 当前分子、分母 | 结论及证据类型要求 |
|---|---|---|
| 真实异常恢复成功率 | 完成预定义恢复目标的真实故障episode / 全部符合条件真实故障episode；均NOT_AVAILABLE | 零散故障、重排队及Job终态不能补足故障全集；需要完整故障标注和恢复结果证据，不一定要新实验 |
| 生产幂等保护有效率、实际重复执行率 | 被正确复用或拒绝的重复尝试 / 全部重复尝试；重复副作用执行次数 / 重复尝试；分母NOT_AVAILABLE | 六轨迹未保存完整重复投递台账，控制端唯一行不能反推Executor启动次数；2个fixture不足以外推生产 |
| 远程状态对账P95 | 对每次同ID对账计算`本地确认提交时刻−对账请求开始时刻`，排序取ceil(0.95×N)；若衡量传播延迟则另需`远端状态变更时刻`及跨主机时钟依据；有效配对N=0 | 六轨迹Job accepted_at覆盖136/136、started_at覆盖0/136、finished_at覆盖60/136、last_synced_at覆盖136/136；这些不是逐次对账的起止事件。所查库没有reconcile span；旧重启summary也没有逐项时间。不能用last_synced_at−finished_at或请求总耗时冒充精确对账P95 |
| Memory召回准确率/覆盖率 | 人工判相关的Top-K / 已标Top-K；已召回相关项 / 全部应召回相关项；人工标注分子/分母均缺 | 87条投递可标注；87/87来源身份有效不等于Precision@K；完整相关历史集合亦未标注 |
| 图语义正确率 | 人工或独立验证正确的节点/关系 / 已审节点/关系；标注分子/分母缺 | 59节点、49关系及117引用可供审阅；model_judgment不等于独立确认 |
| 精确离线Token压缩率 | 同快照ΣT(召回)与ΣT(完整历史)，均NOT_AVAILABLE | 缺历史完整参考正文及固定计数条件；不从字节数或真实总输入量倒推 |
| Memory/双图带来的解题率、费用或Token下降 | 匹配样本实验组与对照组差异；可用因果对照分母缺失 | 需要新的受控A/B、真实用量及业务判定；本次不执行。已有残缺图协议A/B不能证明这些收益 |

## 复核方法

数据库连接使用`default_transaction_read_only=on`、`REPEATABLE READ, READ ONLY`和30秒语句超时；多批查询各自一致，不宣称全系统冻结。读取框架仅调用`PostgresSaver.get_tuple`，未调用setup/put。以`Session.thread_id`取得最新根Checkpoint，遍历ToolMessage；update_graph成功须有成功revision，失败同时识别结构化错误和非JSON Schema错误。图、回执和来源查询均限制上述六个Session。

核心关联路径：

```sql
-- :run_ids 是本文R1—R6；查询须置于只读事务。
SELECT o.run_id, count(*) AS operations, count(j.job_id) AS jobs
FROM app.tool_operations o
LEFT JOIN app.tool_jobs j ON j.operation_id = o.operation_id
WHERE o.run_id = ANY(:run_ids::uuid[]) GROUP BY o.run_id;

SELECT e.run_id, e.payload->>'model_call_id' AS model_call_id,
       a.id AS manifest_id, a.relative_key, a.sha256
FROM app.events e JOIN app.artifacts a
  ON a.id = (e.payload->>'manifest_artifact_id')::uuid
WHERE e.type = 'context.selected' AND e.run_id = ANY(:run_ids::uuid[])
ORDER BY e.id;
```

读取manifest时仅按事件引用去重定位，不按目录JSON数量猜请求次数；字节读取后先SHA256核对。逐个遍历最终图nodes/edges的source_refs及manifest的selected_refs，按`kind:id`查同Session的Operation/Artifact；引用按出现次数和`(session,ref)`去重两种口径分别计数。六Session的427/427条ArtifactRow对应文件均存在且SHA256一致；同内容CAS复用不算独立证据内容数。未读取供应商隐藏推理，报告不输出凭据、Flag正文或解题路径。

**最终取舍：** 可用的是明确限定范围的真实轨迹规模、引用可解析性和持久化一致性。恢复/幂等仅有小样本工程演练，适合面试说明机制；P95、精确Token对比、召回语义质量和因果收益不适合现阶段写入简历。
