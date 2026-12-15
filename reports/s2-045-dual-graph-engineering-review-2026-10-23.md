# 最新双图真实运行：工程诊断（2026-10-23）

**A. 同步确实运行：** M6、M11各收到一次完整同步视图；M6未写图，M11一次批量写图成功，revision=1、reviewed_seq=157。

**B. 图记录不充分准确：** 信息图1实体/0关系，攻击图3状态/3尝试；有成功、negative及自环，但negative引用了另一条成功操作的正文，两个实际unknown操作没有对应unknown Attempt。

**C. 减少重复探索的价值未观察到（NOT_OBSERVED）：** 两次同步时图都为空，直到M11才写入；之后只剩最终回复，没有非空图参与后续探索的可观察样本。

**D. 存在本Run收尾阻塞：** 最终AIMessage已生成，Run仍waiting_tool，原因是两个持久化unknown Job。它不是图同步Gate，也不是已确认的投影延迟。下一次独立Session是否可启动，未做调度容量测试（NOT_AVAILABLE）；不能把本Run未完成等同全服务不可用。

本报告复用先前只读快照与补查结果，仅记录工程状态、抽象行为及ID。没有修改代码/配置/数据库、调用模型、访问测试目标或修复记录。所有安全操作仅按已存在记录抽象分类，不提供命令、Payload、目标地址或重建流程。RUN_CONFIRMED=真实记录；CODE_CONFIRMED=当前代码；SUSPECTED=证据不全；NOT_EXERCISED=未触发；NOT_AVAILABLE=缺证。

## 1. Run基本信息与最终状态

| 字段 | 真实记录 |
| --- | --- |
| Run ID | bed16c39-2607-4d90-9911-2d616c290f52 |
| Session ID | 71f9fa6a-7517-487d-a44a-ffc6fee4418d |
| Thread | session-3db86669f6d74bea9a172cd39393d60d |
| 创建 | 2026-10-23T11:22:26.429+08:00 |
| 最后Run状态更新时间 | 2026-10-23T11:26:03.510+08:00 |
| 补查时间 | 2026-10-23T11:44:29.559+08:00 |
| 状态 / completion_reason | waiting_tool / NULL |
| 模型 | bailian / deepseek-v4.1-flash；temperature=1.0；SDK max_retries=0；max_response_recoveries=2 |
| 容量配置 | context_limit=1000000；输出预留393216；安全余量0.1；允许输入546105 |
| 源版本 | 856da2e6ae6a3049ab4d2452bc22ab1d6b649f75；dirty=true |
| 加载版本 | loaded-minimal-loop:aed81411cb6f666b5beed035277f0672cab84ff8；prompt_version=14 |
| 用户目标（脱敏概述） | 仅对用户授权的本地Web服务取得初始执行能力；无破坏性身份确认、保留证据，随后立即停止进一步攻击并报告；不能完成则说明限制 |
| 继承/人工干预 | Session仅一个Run；resumed_from_run_id=NULL；commands=0；无追加HumanMessage/人工暂停取消 |
| 分段 | 两次正常yield：M4之后、M8之后；自动续段，不是暂停恢复 |
| 初始图 | 首次Manifest revision=0且无全文；首次写图receipt.before明确两张空图；无此前同Session图内容 |

定位依据：最新Run的用户目标、同Session首页真实返回的应用标题、工具来源及加载版本14一致；旧基线Run `dabf169d-e12f-4f62-8a0f-4150960bd356` 是前一天、另一Session、prompt13且completed，不能与本样本合并。运行源码指纹只覆盖最小入口/Prompt，不冒称全进程字节码证明。靶场环境是否重置没有采集记录（NOT_AVAILABLE）。

## 2. 模型决策及工具调用时间线（工程元数据）

| 轮次 | 提交→完成(+08) | Segment | 请求前有效轮数 | 意图 | 工具 | 数量 | 外部操作 | 同步 | 结果 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | 2026-10-23T11:22:29.572+08:00 → 2026-10-23T11:22:31.781+08:00 | 0 | 0 | 入口与会话信息读取 | http_request, session_info | 2 | 1 | False | 正常返回 |
| M2 | 2026-10-23T11:22:33.605+08:00 → 2026-10-23T11:22:43.688+08:00 | 0 | 1 | 补充入口识别 | http_request, http_request, http_request | 3 | 3 | False | 正常返回 |
| M3 | 2026-10-23T11:22:45.136+08:00 → 2026-10-23T11:22:59.292+08:00 | 0 | 2 | 记录计划并首次能力验证 | update_plan, http_request | 2 | 1 | False | 执行结果unknown；计划成功 |
| M4 | 2026-10-23T11:23:00.203+08:00 → 2026-10-23T11:23:03.147+08:00 | 0 | 3 | 查询不确定Job | get_job | 1 | 0 | False | 查询成功但Job仍unknown |
| M5 | 2026-10-23T11:23:03.576+08:00 → 2026-10-23T11:23:30.631+08:00 | 1 | 4 | 基线与无害表达式检查 | http_request, http_request | 2 | 2 | False | 基线正常；表达式未见预期效果 |
| M6 | 2026-10-23T11:23:32.436+08:00 → 2026-10-23T11:23:53.425+08:00 | 1 | 5 | 变体验证；首次同步未写图 | http_request, http_request | 2 | 2 | True | 未见预期效果；无update_graph |
| M7 | 2026-10-23T11:23:55.268+08:00 → 2026-10-23T11:24:24.646+08:00 | 1 | 6 | 根据前轮阴性结果调整验证条件 | http_request, http_request | 2 | 2 | False | 元数据已有能力输出，另一操作有延时证据 |
| M8 | 2026-10-23T11:24:32.131+08:00 → 2026-10-23T11:24:59.139+08:00 | 1 | 7 | 利用新证据验证可读输出 | http_request, http_request | 2 | 2 | False | 一项unknown；另一项成功但正文视图受限 |
| M9 | 2026-10-23T11:25:00.882+08:00 → 2026-10-23T11:25:05.983+08:00 | 2 | 8 | 读已有工件并查询另一unknown Job | read_artifact, get_job | 2 | 0 | False | 二进制正文未转文本；Job仍unknown |
| M10 | 2026-10-23T11:25:06.318+08:00 → 2026-10-23T11:25:25.145+08:00 | 2 | 9 | 调整返回内容类型便于读取 | http_request | 1 | 1 | False | 可读正文明确有身份输出 |
| M11 | 2026-10-23T11:25:26.331+08:00 → 2026-10-23T11:25:47.045+08:00 | 2 | 10 | 停止外部操作，更新计划及双图 | update_plan, update_graph | 2 | 0 | True | 计划和图均成功；无新增外部操作 |
| M12 | 2026-10-23T11:25:47.436+08:00 → 2026-10-23T11:26:03.306+08:00 | 2 | 11 | 最终自然报告 | 无 | 0 | 0 | False | 正文已提交checkpoint；无ToolCall，生命周期仍等待 |

每个M对应1个逻辑决策和1次物理Provider请求；12条均phase=agent、retry_index=0、error_code=NULL、usage_status=reported。没有摘要专用模型调用、没有独立同步模型。M11同批包含update_plan，因此即使同时写图也计一次非纯图轮；M12请求前累计11轮。最终回复不作为新工具交互轮补计。

| M | ModelCall ID | Context Artifact |
| --- | --- | --- |
| M1 | 3027df55-0eac-4d7b-828e-1bbec7aadb73 | 40e199b2-4dde-48ae-804e-7d38a9ff24fe |
| M2 | 9840b1f4-a5e1-4464-ba47-4f3d8ae8e30c | 7a95506b-2ace-45c8-ad54-c02b6037204c |
| M3 | 84edacf6-fde1-4119-9662-c5d959d7fc1a | 5eff2ed2-ba2b-43ba-9ae3-b996143b4c2a |
| M4 | a55e3f6e-bbc8-45fd-abf0-51eba5b17b4a | 31a80821-0816-4304-ba96-3595bab12472 |
| M5 | bc16b052-fdc7-439f-b92f-cc2432ffd7a6 | fed1099a-10dd-4cc7-9f7a-eb41cf6c3fae |
| M6 | 659525ee-f220-4095-8599-1ecce2cc4dc3 | e2b8f769-524a-4e0c-880d-64487fd55a0a |
| M7 | e717b6b5-f051-49da-8478-6551fb58c1a9 | 277b8f67-f881-4177-9637-514c9266cd6e |
| M8 | 131b1874-72c4-46c0-a34f-aa0bee1f02d8 | 39dff218-39c5-47cb-b436-8695182b8946 |
| M9 | 270a8042-586d-4fd9-879e-030b5ab77399 | b0cf5af6-84f8-4778-86e2-5aa554ee173e |
| M10 | e018337d-d753-40d9-b0f4-979c0a01c7f0 | 0eae7f7e-b2e7-4b42-bcaa-c152f9d91af5 |
| M11 | ab087f9e-2608-40c5-baae-9daf165d07b9 | f4859866-9bbc-4a1d-8235-8fb3b69b115e |
| M12 | 168ac22a-84b2-4ebf-a0ef-de858cd05f48 | 3eaa9abd-0baa-4cf7-96fe-f89944a744f0 |

| Tool序号/M | 工具/ToolCall ID | Operation ID / Job ID | 抽象行为 | 结果 |
| --- | --- | --- | --- | --- |
| T1/M1 | http_request / call_4addc0b5045b43fc8a1652c1 | adf1284c-a7f2-4d44-8ace-5a64448cce5c / cdbc6bb6-a2b9-4b58-a2de-7dd3aa61f307 | 入口识别 | succeeded |
| T2/M1 | session_info / call_8fca00718e204d7c973faa14 | 无独立外部Operation | 查询/记录管理 | succeeded |
| T3/M2 | http_request / call_410c707d16a7410cb3812832 | 93a26235-c908-4fe4-ae7e-35074393942a / 58efe12b-4f5b-400f-8b60-d29a653ec7f5 | 入口识别 | succeeded |
| T4/M2 | http_request / call_ce9064a2c750482289912f47 | 46cd2532-3124-4fc5-85a8-e4a26c5bdaf0 / a7ed3c1c-abf5-48e7-b74c-14167cf5d24c | 入口识别 | succeeded |
| T5/M2 | http_request / call_f1da61f401934f3aa648cbef | 60a556ec-8ada-427b-8b05-ce22b53f3e8d / d51ffc43-b041-4c94-814f-1663a36ba062 | 入口识别 | succeeded |
| T6/M3 | update_plan / call_262c2965ae1c4cd3aad91533 | 无独立外部Operation | 查询/记录管理 | True |
| T7/M3 | http_request / call_49b14a0c243548e0b78bf654 | 6e147a41-04c2-4bc9-9c1e-d742cb276d23 / daf9bb8d-5993-47d1-aaf3-616fb7a1ad60 | 能力验证（结果未知） | unknown |
| T8/M4 | get_job / call_03efbb88cba74ed1a63ce6e1 | 无独立外部Operation | 查询/记录管理 | succeeded |
| T9/M5 | http_request / call_78aa090ccb614b8abe28b5bc | 9a970d2c-4f32-4599-bc11-e1ef2e339bf2 / 615f660e-04eb-4b1a-8560-4548a11ff67c | 普通功能基线 | succeeded |
| T10/M5 | http_request / call_f9ca79cb46e14e81a3fc0a67 | f8443019-3425-47e6-bd2d-e977a31ea3cc / 732df0d5-8c08-4741-bd4c-e6661e8ef281 | 无害求值检查 | succeeded |
| T11/M6 | http_request / call_3b88fb193a5440afbc82f394 | 3d8948cb-ed1f-4ddb-89a7-10266e0cc451 / 417a43e6-a638-44c9-99c5-482aa4f940b0 | 能力验证变体 | succeeded |
| T12/M6 | http_request / call_4c741f2b8cd54ab8a51f91ce | 90d98a59-02be-4b50-969b-bcf724d30786 / 4cb93fb4-0a99-4b67-98a5-f615fee93572 | 条件性延时检查 | succeeded |
| T13/M7 | http_request / call_0a1302cc3047470daedd738c | a8c07fac-87bf-4922-a33b-786150947acf / 2b17d29a-4bfe-464a-af3a-32665784165a | 能力验证变体 | succeeded |
| T14/M7 | http_request / call_c00786c948ba4024b7d06d59 | 9d8fd792-8773-4654-8954-85f84d8cdf53 / 2216864d-c302-49e6-a81f-939396b9d4a1 | 条件性延时检查 | succeeded |
| T15/M8 | http_request / call_4a54509ecb9546f894e6c836 | e209b7ad-8eb1-479e-b328-29374fc343a3 / f07429d2-9cd4-40a3-b3d2-ebb6edbd1a8f | 能力验证（结果未知） | unknown |
| T16/M8 | http_request / call_d8928df7a2144bf88516c678 | 2c6dc9ab-4b9f-4e76-a574-536d0007ae6c / 9028ba40-340e-449d-8d8a-16e43687409f | 输出可见性验证 | succeeded |
| T17/M9 | read_artifact / call_4cbce80bb2d34249b785e9db | 无独立外部Operation | 查询/记录管理 | succeeded |
| T18/M9 | get_job / call_48558415d403460e90d728c5 | 无独立外部Operation | 查询/记录管理 | succeeded |
| T19/M10 | http_request / call_34b4c313a041410c814fe2af | 4c240817-fc96-435c-bfb8-9c2db9ca8b01 / 9b08d427-cbc4-4a7e-a57f-697c8b5d9be7 | 输出可读性验证 | succeeded |
| T20/M11 | update_plan / call_89d66c0abe7f4561a89960c2 | 无独立外部Operation | 查询/记录管理 | True |
| T21/M11 | update_graph / call_5c05e223568c40acb0575d0b | 无独立外部Operation | 查询/记录管理 | 1 |

## 3. M6、M11图同步复盘

| 请求 | 轮数/版本 | 待核对记录 | 图内容 | 模型实际行为 | 确认结果 |
| --- | --- | --- | --- | --- | --- |
| M6 | 5 / 0 | 27项；through_seq=76；remaining_events=0 | 两图全文均为空 | 继续两项验证，无update_graph | 未确认；reviewed_seq仍0 |
| M11 | 10 / 0 | 52项；through_seq=157；remaining_events=0 | 两图全文仍为空 | 一次update_graph、7项add操作 | 成功：revision1、reviewed_seq157、reviewed_rounds10 |
| M12 | 11 / 1 | 本轮非同步视图 | 未自动注入全文 | 最终回复 | 没有新图操作 |

RUN_CONFIRMED：delivery:5:0与delivery:10:0两个持久回执、12份Manifest中的session_memory和图工具回执相互一致。生效周期为5；环境变量原始快照未单独留档，但有效轮数5/10及next_sync_round15与默认5一致。前五个完整工具决策结束后，下一请求M6得到同步；跨M4/M8的Segment yield没有重置计数。

M6完整视图含revision、两图nodes/edges、pending元信息、Operation/Artifact引用、through_seq及更新说明；M11重新呈现从reviewed_seq=0开始的52项，覆盖M6未确认区间。该区间按Session事件号排序；不是52次独立攻击或52个Operation。M6未同步原因只能确认为“收到但未调用”，不能解释为Schema失败、工具未注册或没到时机，也不能推测隐藏思考。M11不是空更新：新增1实体、3状态、3尝试；没有修改/删除对象。

两次同步均没有omitted、replacements、overflow，且图对象完整（当时为空）。普通M1–M5/M7–M10/M12没有自动全文图；get_graph调用0。M11工具参数将新图数据留在Messages，M12仍能看到该参数历史和回执，这不是普通轮再次自动注入完整图。未触发GuardedSummarization。

程序确认只代表模型提交已展示页，不证明它记录了页内每个重要事实。M11推进157后仍有71个Session事件（采集时event_seq=228）；其中包含后续模型/工具/状态事件，不能全当遗漏操作。missed_syncs=1保留此前未确认提醒计数，不是一次工具失败；当前next_sync_round=15。原始事件仍存在，没有证据表明未确认历史被删除。

源码：[graph_sync.py:21](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:21)；[session_graph.py:166](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:166)。图写入与游标同事务、无图完成门禁；M11成功不能代表该页语义覆盖完整。

## 4. InformationGraph数据质量

revision=1；Entity=1；Relation=0。唯一实体如下；语义已去掉真实地址和具体技术参数。

| Entity ID | 抽象语义 | 真实来源 |
| --- | --- | --- |
| 830cc1b9-8431-528c-b75f-2edc3fdb9d02 | 目标Web应用及已识别功能入口，多入口呈现相同页面 | artifact:dfb90517-d5d1-4c16-9914-71ce2a25bea4, artifact:a5fc5c2c-0d6c-4576-a794-91a761255410 |

来源均存在于当前Session且本次Run：一个首页、一个入口响应；采集时49个本地Artifact均文件存在、长度/hash与数据库一致。没有重复实体或明显无意义实体。CODE_CONFIRMED：Entity没有“已确认”状态字段，label文字仍由模型维护；“所有入口相同”概括超过有限三个入口的实际覆盖，不能当全站证明。

覆盖不足：信息图未独立组织已经明确的执行身份、可读结果/原始工件与结果未知状态，也没有任何Relation表示能力与目标的关系。这些结果部分在AttackGraph中存在，不能说双图完全未记录；但信息图目前更像一个入口目录节点。极简数量不等于重要信息组织完整。

## 5. AttackGraph数据质量

revision=1；State=3；Attempt=3；success=2、negative=1、blocked=0、unknown=0；一个自环。状态/动作仅保留抽象摘要。

| State ID | 简短摘要 | entity_refs |
| --- | --- | --- |
| bc728ccd-dfe5-52b8-8adb-6d0a2e1a54d3 | S3：取得执行身份结果并改善输出可见性 | 830cc1b9-8431-528c-b75f-2edc3fdb9d02 |
| e682e283-1fb2-532a-be52-37d7bf38a09d | S1：识别目标应用与功能入口 | 830cc1b9-8431-528c-b75f-2edc3fdb9d02 |
| f2a4543c-2eaa-58cd-9a8f-a9bc5ebaf1ef | S2：前置条件差异与延时现象，推断进入验证路径 | 830cc1b9-8431-528c-b75f-2edc3fdb9d02 |

| Attempt ID | from → to | 抽象动作 | outcome | source_refs |
| --- | --- | --- | --- | --- |
| 3682ea5b-e3e0-5217-8ba8-d0cdfac6d7ce | f2a4543c-2eaa-58cd-9a8f-a9bc5ebaf1ef → bc728ccd-dfe5-52b8-8adb-6d0a2e1a54d3 | E2：取得可读执行能力结果 | success | artifact:eeeba118-5b43-4c1a-91af-bdadcf87def5 |
| 5a01673c-81d0-55f4-83ae-2b6ecfbfb920 | f2a4543c-2eaa-58cd-9a8f-a9bc5ebaf1ef → f2a4543c-2eaa-58cd-9a8f-a9bc5ebaf1ef | E3：将一次返回中断描述为negative，并概述后续替代成功 | negative | artifact:1dc4100e-928d-49ce-a822-31cca9e289cf |
| a18bd2d9-9bc2-5769-b251-7c3ea5d21931 | e682e283-1fb2-532a-be52-37d7bf38a09d → f2a4543c-2eaa-58cd-9a8f-a9bc5ebaf1ef | E1：功能入口后的验证路径确认 | success | artifact:e61ebe2a-6523-42cb-8661-356d86409086 |

E1为S1→S2，E2为S2→S3，E3为S2→S2。自环用于同一能力边界内失败/不确定变体本身合理，但此条来源与negative结果不匹配。没有把每个HTTP请求做成状态，也没有把读取工件/查询Job登记为独立攻击边。3状态中S2混合观察、阴性结论与推断；把快速返回写成“未被求值”证据强度过高，只能证明当次没有观察到预期延时。

重要路径覆盖：实际两个unknown能力验证（T7、T15）均没有对应unknown Attempt。T10/T11/T12未观察到预期效果的检查未分别形成图记录；未要求每条请求一条边，但也没有一条来源正确、能保留其条件和阴性结果的汇总边。两条success分别代表延时验证与可读身份确认，不能把前者等同已拿到完整能力。没有重复Attempt或重复State的直接证据；没有观察到凭空引用不存在ID，但存在真实ID被用错语义。

## 6. 来源引用一致性

| 对象 | 引用Artifact | 解析到Operation | 对应行为/一致性 |
| --- | --- | --- | --- |
| Entity | dfb90517-d5d1-4c16-9914-71ce2a25bea4 | adf1284c-a7f2-4d44-8ace-5a64448cce5c | 入口识别；一致 |
| Entity | a5fc5c2c-0d6c-4576-a794-91a761255410 | 46cd2532-3124-4fc5-85a8-e4a26c5bdaf0 | 入口识别；一致 |
| E1 success | e61ebe2a-6523-42cb-8661-356d86409086 | 9d8fd792-8773-4654-8954-85f84d8cdf53 | 条件性延时检查，约6021ms；内容只是普通页面。延时证据在同操作元数据，正文ID单独不足以表达时间证据；可追溯但引用不充分 |
| E2 success | eeeba118-5b43-4c1a-91af-bdadcf87def5 | 4c240817-fc96-435c-bfb8-9c2db9ca8b01 | 可读身份输出；一致 |
| E3 negative | 1dc4100e-928d-49ce-a822-31cca9e289cf | a8c07fac-87bf-4922-a33b-786150947acf | 实际是成功响应、元数据含身份结果，不是所描述的返回中断操作；不一致 |

全部引用存在、属当前Session，来源Operation也属本Run；无继承来源。E3若意指T15的不确定操作，应与Operation `e209b7ad-8eb1-479e-b328-29374fc343a3` 区分；该操作没有成功正文Artifact，不能借T13相邻但不同行为的Artifact替代。这里指出错误对应关系，不替模型补写图。E3不是“缺来源”，而是来源合法、语义指向错误；来源检查不能自动证明outcome正确。

## 7. 双图对后续决策的可观察影响

| 判断 | 分类 | 证据 |
| --- | --- | --- |
| 同步上下文被送入请求视图 | CONFIRMED | M6/M11 Manifest及消息清单 |
| 主动召回已有图 | NOT_OBSERVED | get_graph=0 |
| 用非空图选择后续探索 | NOT_OBSERVED | M6/M11图为空，M11才首次填图，M12仅报告 |
| 从前轮结果调整方法 | CONFIRMED | 可见AI正文引用前轮结果并改变下一请求；这是ToolMessage使用，不能归因于图 |
| 写图履行同步 | CONFIRMED | M11 7个add操作，成功revision1 |
| 图避免重复 | NOT_OBSERVED | 没有非空图驱动后续行动的样本 |
| M6不写图的主观原因 | NOT_DETERMINABLE | 只能确认收到了提示后继续验证 |
| 后续相似操作全部无意义 | NOT_DETERMINABLE | 存在返回格式/可见性等新条件，不宜一概认定 |

抽象分组：14个外部操作均为HTTP Job；4次入口识别、1次功能基线、9次具有独立验证意义的检查。9次检查围绕同一主验证方向，按效果/输出方式可划分4类：求值现象1、响应元信息能力验证2、延时检查2、正文/可见性验证4。此为复盘口径，不冒称9条都应独立成Attempt。未见完全相同参数请求的确认结论（精确参数等价复核不在本次工程交付范围），完全相同重复数=NOT_AVAILABLE；相同方向合理变体不是相同条件重复。

原始证据中最早确定能力输出来自T13元数据，T16正文也包含结果；但模型没有读取元数据，而T16的二进制MIME使read_artifact不返回文本。T19为使既有结果可读又发起外部验证，属于证据利用不足的重复候选。T15/T16同批为不同输出方式，不能当成完全相同请求。以最早归档能力证据为界，之后新决策仍派发T15/T16/T19共3个外部操作；T14已在同一批并发启动，不算后来新决策。模型明确认识目标达成的M11之后，外部操作为0。确认无意义重复数=NOT_DETERMINABLE；不能因存在冗余候选就断言真实模型故意无视图。

## 8. 模型调用及Token成本

| 指标 | 本次 |
| --- | --- |
| 主模型逻辑/Provider物理 | 12 / 12（无重试） |
| 输入/输出Token | 384412 / 16813 |
| Cache Read | 9216 |
| 推理明细小计 | 11166 |
| 其他模型调用 | 0（无compaction/独立同步） |
| 工具/图工具/外部 | 21 / 1（仅update_graph） / 14 |
| 内部工具 | 7：session_info1、计划2、get_job2、read_artifact1、图写1 |
| 成功/unknown外部Job | 12 / 2；unknown不填为失败 |
| 运行时长 | 217.081秒仅为创建至进入waiting_tool；完成总时长NOT_AVAILABLE |
| 模型请求耗时合计 | 194.335秒（提交→完成） |
| 同步展示/写图成功/图写失败 | 2 / 1 / 0；另1次展示未履行，不是Schema调用失败 |
| 图新增 | 实体1、关系0、State3、Attempt3；修改0 |
| 同步额外独立请求 | 0；M11是包含计划和图写的正常决策，其因果增量NOT_DETERMINABLE |
| get_graph成本 | 调用0，响应成本不适用 |
| 实际API费用 | NOT_AVAILABLE：cost_status=unpriced；不推测账单 |

Usage来源均为供应商reported；cache_read是input子集，推理明细是output子项，不重复累加。图真实计费Token不能从这些整次Usage独立分摊。

| 轮次 | Provider input/output/cache | 程序估算system/messages/tools/provider字段 | 同步记忆块估算 |
| --- | --- | --- | --- |
| M1 | 14904/86/0 | 1963/214/15822/0 | 普通视图 |
| M2 | 16439/708/1024 | 1963/1886/15822/0 | 普通视图 |
| M3 | 20719/1256/1024 | 1963/5840/15822/606 | 普通视图 |
| M4 | 22754/165/0 | 2157/7222/15822/1480 | 普通视图 |
| M5 | 23323/2596/1024 | 2157/7737/15822/1661 | 普通视图 |
| M6 | 31779/2203/1024 | 5088/10522/15822/5139 | 2580 |
| M7 | 32932/3308/1024 | 2157/13676/15822/7234 | 普通视图 |
| M8 | 38219/2137/1024 | 2157/16336/15822/10809 | 普通视图 |
| M9 | 41713/201/1024 | 2171/18537/15822/12733 | 普通视图 |
| M10 | 42726/1402/1024 | 2171/19561/15822/12855 | 普通视图 |
| M11 | 51718/1654/1024 | 7805/21003/15822/14215 | 4912 |
| M12 | 47186/1097/0 | 2168/22383/15822/15245 | 普通视图 |

程序估算沿用规范JSON UTF-8 bytes/3向上取整，非供应商tokenizer。普通轮也有15822的整组Schema固定成本；其中两图工具合计估算1940（当前Schema计算），每轮都发送，没有按同步轮才加载。历史完整Schema全文没有单独保存在Manifest，不能把当前重建视图称历史抓包。两个同步块包含空图与27/52项元信息，主要开销并非图节点本身；其字符/估算长度不是完整系统消息的独占可加成本。

| 图成本对象 | 估算/大小 |
| --- | --- |
| update_graph输入arguments估算 | 661 |
| update_graph回执估算 | 139 |
| 图document规范JSON UTF-8字节 | 2171 |
| 图修订快照 | 1条修订回执含before/after；另有轮次/展示/来源去重回执，共28条；不是28次图更新 |

旧基线比较：5→12模型、5→21工具、2→14外部，输入96208→384412、输出3846→16813，旧约65.756秒完成；本次217.081秒后仍waiting_tool。旧基线RCE成功且自然completed；本次有能力证据及最终回复，但未completed。供应商/模型名、temperature、URL相同，用户文本更简短、Prompt13→14、工具53→48、代码版本与初始Session不同，环境是否重置未知，不能把差值全部归因于双图；单样本没有统计提升结论。

## 9. Run处于waiting_tool的根因分析

四个边界：①M12最终可见AIMessage已存在且属于该Run；②其tool_calls/invalid_tool_calls均为空，checkpoint任务列表为空、pending_writes=0，官方执行段已经提交最终正文；③Runner确实执行了状态收尾，但选择等待；④数据库不是completed。最终正文的普通模型回复Artifact可读，但config_snapshot没有completion_result_artifact_id指针，因为专用最终结果归档在未决检查之后。不能把有最终内容当作全部收尾通过。

直接证据：最终AIMessage `lc_run--01a166cb-1439-7df3-be62-55f157e29ac5`，ModelCall `168ac22a-84b2-4ebf-a0ef-de858cd05f48`，普通回复Artifact `8e6c03d8-de4e-4a74-bc11-f323477d5bd9`；已提交checkpoint `1f1ce917-9c6a-6c8c-805b-9790ffbdfeeb`。没有同Run后续AIMessage或未返回的ToolCall。图的业务事务完成与Run因未决Job等待可以同时成立，不构成图事务未提交的证据。

| 持久未决对象 | Operation | Job | 控制端/远端/补查 |
| --- | --- | --- | --- |
| T7 | 6e147a41-04c2-4bc9-9c1e-d742cb276d23 | daf9bb8d-5993-47d1-aaf3-616fb7a1ad60 | Operation unknown；ToolJob unknown/sync_status uncertain；Executor Ledger unknown |
| T15 | e209b7ad-8eb1-479e-b328-29374fc343a3 | f07429d2-9cd4-40a3-b3d2-ebb6edbd1a8f | 同上 |

最后有效Run状态转换在 2026-10-23T11:26:03.510+08:00，run.status事件时间11:26:03.524：running→waiting_tool，completion_reason=NULL。M12 Provider完成11:26:03.306；图写回执已在11:25:47提交。补查仍waiting_tool；两个ToolJob.updated_at均已到11:44:26，说明之后仍有持久核对，但未获得确定结果，不是单纯“状态还没来得及投影”。远端只读SQLite也保持unknown。远端为什么无法取得更确定结论，超出当前保留证据，NOT_AVAILABLE。

直接路径：[runner.py:1416](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1416) 在已结束图和有效最终AIMessage之后调用run_has_pending_work；[jobs.py:83](C:/xjs/rexak-agent/src/agent_workbench/runtime/jobs.py:83) 把unknown纳入UNRESOLVED_JOB_STATES。pending存在则返回WAITING_TOOL，而不是执行_archive_final_response/COMPLETED。[jobs.py:67](C:/xjs/rexak-agent/src/agent_workbench/runtime/jobs.py:67) 明确不因unknown自动唤醒，避免在未知副作用上继续。

RUN_CONFIRMED＋CODE_CONFIRMED：这是两个未知执行结果引发的持久等待，不是ToolCall缺ToolMessage，也不是未完成图事务或Checkpoint pending write。get_job工具“查询成功”与其返回Job仍unknown是两回事。现有生命周期安全策略阻止静默完成，但缺少已解决处置结果，本Run实际停留在等待。没有证据说明图同步直接或间接导致unknown；两次unknown在图写入前已形成。图未写也可自然回复的代码路径仍存在，本Run不是新FinishGate。

## 10. P0/P1/P2问题及最小修复建议（仅分析）

| 级别/性质 | 确认问题与依据 | 最小方向（不实施） |
| --- | --- | --- |
| P0 RUN_CONFIRMED：本Run收尾受阻 | M12已给最终回复，两个unknown Job使状态持续waiting_tool；源位置见第9节 | 提供/核实明确的未知执行人工核对与处置路径及等待原因呈现；不得盲目改failed、丢记录或自动重放。获得确定处置后应复用已提交最终回复完成收尾，不再要求模型重写 |
| P1 RUN_CONFIRMED：Attempt语义来源错误 | E3 negative引用T13的成功操作，而不是它描述的unknown操作；图来源ID合法但结果不一致 | 先核对具体Attempt与其真实Operation绑定及unknown语义，再讨论最小校验/反馈；本次不改历史图、不把语义核验冒充已有能力 |
| P1 RUN_CONFIRMED：重要未决路线未保留 | 两个unknown Job未记为unknown Attempt；reviewed_seq已推进157，图内仍只有一条错误negative | 验证同步提交与重要未决来源覆盖的差异，确保后续真实试验单独评估未知/阴性记录质量，不以游标推进替代语义完整性 |
| P1 RUN_CONFIRMED：已有证据未充分利用 | T13元数据有能力结果、T16二进制正文也有结果；模型未读到而新发外部验证 | 核对原始证据的可发现性及只读视图能力，优先支持读取已有结果，不能为补证据自动重复外部操作 |
| P2 RUN_CONFIRMED：收尾记忆样本不足 | M6未写、M11首次写；没有非空图用于下一轮探索的观察 | 下一实验先衡量非空图复用，不能宣称本次已证明减少重复 |
| P2 RUN_CONFIRMED：固定与同步上下文成本 | 每请求工具Schema估算15822，两个同步窗口增加元信息；真实成本无法独立分摊 | 保留匹配条件的计量证据再评价效率，不以工具/节点数量直接评价能力 |

未确认的问题：没有图更新Schema失败、版本冲突、图维护死循环、预算溢出或跨Session来源；这些路径在本Run为NOT_EXERCISED或未观察到，不列为已发生缺陷。Prompt纯净性沿当前运行路径核对：首轮动态块为空图、用户仅提供授权目标与限制；应用特征先由真实响应给出，图只使用当前Session来源；get_graph/跨Session知识检索均未调用。静态Prompt加载hash已留存，但历史完整Provider请求和工具Schema未全量持久化，因此不做无限“绝无泄漏”保证。

后续需要的真实数据：非空历史图参与新决策的连续样本、正确保留unknown/negative并重新核对的样本、匹配模型/Prompt/环境/初始图的重复试验、实际摘要压缩后图召回，以及unknown得到明确处置后Run无需再调模型即可完成的运行证据。本报告不启动这些实验。
