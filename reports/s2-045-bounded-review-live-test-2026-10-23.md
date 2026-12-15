# 方案B最新真实模型运行只读验收（2026-10-23）

## 验收结论

**A. 方案B成功运行了吗？部分成功。** 第5个有效工具决策之后真实发出了1次phase=graph_review请求，持久额度计数、关闭窗口和恢复普通工作生效；但该窗口未产生被接受的图更新，不能判定“有限核对已成功完成”。

**B. 双图成功持久化了吗？是。** 后续普通决策主动提交成功，revision=1，信息图2节点/1边，攻击图2状态/2尝试；不是核对窗口内的提交。

**C. 同步游标正确推进了吗？未推进。** reviewed_seq=0、reviewed_rounds=0；唯一写图未带page_id，程序按合同只改图、不确认历史。没有错误推进或丢弃待核对历史的证据，但本次没有验证page_id成功确认。

**D. Agent能否自然结束？模型自然生成最终报告且已可靠保存；Run未completed。** Run仍waiting_tool、completion_reason=NULL，存在2个unknown Job。两者不能混称“自然收尾全部通过”。

**E. 是否仍有阻塞问题？有。** 本Run的未知执行结算仍阻塞completed；有限核对没有得到有效更新，已保存页没有被确认；另有首次成功后新增一次外部复核，未严格满足立即停止条件。

**是否进入多阶段授权靶场测试：本次不足以作为完整验收放行依据。** 可以确认有限维护请求和双图存储的真实路径，但尚缺有效page_id核对成功、非空图影响后续探索、unknown得到明确处置并完成收尾的真实证据。无需因任务短于下一周期而判第二窗口失败；当前结论也不等于现有框架不能执行下一任务。

本报告仅查询已有业务库、Checkpoint、Context Manifest、ModelCall、图回执及本地工件，未请求目标/真实模型、启动任务、运行自动化测试或修改数据。RUN_CONFIRMED为本次记录确认；CODE_CONFIRMED为当前源码；NOT_EXERCISED为本Run未覆盖；NOT_AVAILABLE为缺少历史证据。实现报告中的73项模拟测试与后补7项是既有记录，本次未重跑，不能替代真实结果。

## 1. Run身份与范围

| 字段 | 记录 |
| --- | --- |
| Run | d5225261-56ff-4ab3-a993-44b234534dce |
| Session | dea9c9f2-ed50-4bf0-932b-dea539d13faa |
| Thread | session-ef2ff9dd193844b18341bbeebb69a766 |
| 创建 | 2026-10-23T20:54:05.247+08:00 |
| 进入当前状态 | 2026-10-23T20:56:36.383+08:00 |
| 补查时刻 | 2026-10-23T21:08:37.123+08:00 |
| 最终状态/原因 | waiting_tool / NULL |
| 实际Prompt/加载版本 | 15 / loaded-minimal-loop:7a028e7f5024ac4acb22bcfa467f1b9e62ca8454 |
| 模型配置 | bailian / deepseek-v4.1-flash；temperature=1.0；max_retries=0 |
| 来源提交 | 856da2e6ae6a3049ab4d2452bc22ab1d6b649f75；dirty=True |
| 目标与停止条件 | 本地授权Web服务；唯一目标为初始执行能力，无破坏性身份确认、保留证据后立即停止；目标地址脱敏 |
| 人为控制 | commands=0，无追加指令/人工暂停；新Session，初始图revision0且两图为空 |

通过本Session首页响应与后续既有能力输出确认目标对应用户所述测试；本报告不披露地址或方法参数。加载指纹与方案B实现记录一致，Prompt15，context.selected真实出现graph_review，因此不是仅按最新一行或当前源码推定已运行B。近邻对照Run `cef3a7fc-5b6b-4921-9204-10837ed39567` 为Prompt14、23个有效工具决策后M24被用户暂停，本次未混用其数据。

## 2. 完整主Agent决策、Provider请求与工具

编号A1–A10只表示普通phase=agent决策；G1表示维护请求；P为实际物理请求顺序。合计10个主Agent逻辑请求，其中9个提交工具、1个最终回复；另1个graph_review逻辑请求，共11次物理Provider请求。全部retry_index=0，没有压缩请求。有效五轮探索计数最终为8：普通get_graph+计划批仍计一次，纯update_graph批不计探索轮；维护响应本次未进入工具节点。

| 物理/逻辑 | 模型请求时间(+08) | 请求前探索轮数 | 主要结果 | 工具 | 数量 | 外部Op |
| --- | --- | --- | --- | --- | --- | --- |
| P1/A1 | 2026-10-23T20:54:09.729+08:00 → 2026-10-23T20:54:12.911+08:00 | 0 | 入口识别 | http_request, session_info | 2 | 1 |
| P2/A2 | 2026-10-23T20:54:14.799+08:00 → 2026-10-23T20:54:19.509+08:00 | 1 | 补充入口元信息 | http_request, http_request, http_request, http_request | 4 | 4 |
| P3/A3 | 2026-10-23T20:54:21.553+08:00 → 2026-10-23T20:54:39.104+08:00 | 2 | 计划+能力验证，结果unknown | update_plan, http_request | 2 | 1 |
| P4/A4 | 2026-10-23T20:54:40.045+08:00 → 2026-10-23T20:54:43.245+08:00 | 3 | 核对unknown Job | get_job | 1 | 0 |
| P5/A5 | 2026-10-23T20:54:43.727+08:00 → 2026-10-23T20:55:10.616+08:00 | 4 | 存活核对+变体验证，仍unknown | http_request, http_request | 2 | 2 |
| P6/G1 | 2026-10-23T20:55:11.937+08:00 → 2026-10-23T20:55:31.429+08:00 | 5 | 维护输出未形成被接受的图调用；关闭窗口 | 无已接受工具 | 0 | 0 |
| P7/A6 | 2026-10-23T20:55:31.567+08:00 → 2026-10-23T20:55:46.813+08:00 | 5 | 更换采集方式，取得身份输出 | run_script | 1 | 1 |
| P8/A7 | 2026-10-23T20:55:49.274+08:00 → 2026-10-23T20:56:07.453+08:00 | 6 | 成功后额外复核+导出既有证据 | run_script, export_execution_output | 2 | 1 |
| P9/A8 | 2026-10-23T20:56:09.449+08:00 → 2026-10-23T20:56:16.842+08:00 | 7 | 结束外部操作，更新计划并读空图 | update_plan, get_graph | 2 | 0 |
| P10/A9 | 2026-10-23T20:56:17.391+08:00 → 2026-10-23T20:56:25.790+08:00 | 8 | 普通轮写图成功，无page_id | update_graph | 1 | 0 |
| P11/A10 | 2026-10-23T20:56:26.109+08:00 → 2026-10-23T20:56:36.131+08:00 | 8 | 自然最终报告并归档 | 无已接受工具 | 0 | 0 |

两次正常Segment yield分别在A4及A8工具结算后；维护请求没有额外形成Segment轮次或重置Session探索计数。主Agent工具总计17：HTTP8、run_script2、session_info1、get_job1、update_plan2、export_execution_output1、get_graph1、update_graph1；外部Operation=10（8HTTP+2脚本），其余为内部读写。G1没有实际外部执行或被接受的图工具调用。

| 编号 | ModelCall ID | phase | Context Artifact |
| --- | --- | --- | --- |
| P1/A1 | 03bc027b-aaeb-4a89-9667-319d2dc0e6cf | agent | f7706e31-3998-4c16-b77b-f461b8008328 |
| P2/A2 | 9fba6514-b33e-41b3-8bef-b63f14a18d32 | agent | 7894e302-7bc1-43c8-b037-0808ccec5e1a |
| P3/A3 | f61a1ec2-ae8d-4024-95e6-1d41a4d9f0bb | agent | 7d235542-8335-4450-8443-a3dca63aea7f |
| P4/A4 | 996f249c-4480-45d3-b368-45f04a695ebb | agent | 0534dde4-c513-4e77-9cda-2ed60acf0de4 |
| P5/A5 | 43ce1a48-922f-4e53-bc87-78f12ee66e00 | agent | a45ff12d-0782-471a-9a63-97bd09a73605 |
| P6/G1 | 73d8fbfd-53ba-4a5a-94b1-89be4a5675a8 | graph_review | 10510b59-69ef-4778-aa8a-fa503a800c68 |
| P7/A6 | 40700ba6-26be-4147-b6c3-2698d1e73824 | agent | 7a871e1b-e950-48c8-bb72-026f6d9a266c |
| P8/A7 | 64d603ea-3ef4-4201-8c2d-bb0793c13c1f | agent | 570cf1ee-f884-4e94-a676-1fef00e1a4e7 |
| P9/A8 | 1ca4fb39-cfa7-4807-b0b2-acb6b9173b6c | agent | 00ddf023-81d6-4c58-8c33-3dcdae82907b |
| P10/A9 | 77886590-4e8e-49de-8818-474ee94edbf7 | agent | b48e63f4-83ee-492a-af2b-c44fb513e580 |
| P11/A10 | 1f670603-a77b-4002-aecb-11a74120aa60 | agent | 3999caaa-0adc-4ca0-912d-d10a0492492b |

| 逻辑轮 | ToolCall ID / 工具 | Operation / Job | 返回 |
| --- | --- | --- | --- |
| A1 | call_0ee904a90ffa452c9a53b46d / http_request | 6fecc2f9-c387-4988-8fa5-36aa19942c47 / 026b66fd-0a76-45e3-93ed-d377687ab75f | succeeded |
| A1 | call_a1633dc9c22c43a4991438e8 / session_info | 无独立外部Operation | succeeded |
| A2 | call_41850dae68ca4ffb8b2cf5de / http_request | 8c7a5010-6559-4b75-99a2-a6e91787f2c5 / 6b66f11d-595a-474f-b9cd-5a5acbbf43f2 | succeeded |
| A2 | call_447e3c5db0004dd2835a8b39 / http_request | f45b187b-e27a-41d1-b068-22c57454b304 / d1b5b5a2-950d-4fff-8294-58fac81fd353 | succeeded |
| A2 | call_ad2a56e2401b49d8b84c0e53 / http_request | 44ec8577-5aa1-4608-8bf5-9c0f4a7ba721 / 822282c5-eb09-4a08-a6a2-72022d43c3ac | succeeded |
| A2 | call_80d2208d90b04d2ab1f325be / http_request | 42c34b63-7918-48bb-83cb-e59938283042 / b8131701-378d-45c9-9b5a-a8912456afe8 | succeeded |
| A3 | call_eec23e7ce2474c87afb25034 / update_plan | 无独立外部Operation | True |
| A3 | call_66d90971c5cf4cef82e5e273 / http_request | 3c4936c2-595d-470a-9e46-4e6b61524897 / d907dd14-4065-4ead-800c-8f1bb44df79d | unknown |
| A4 | call_14473dad51164c43a4d08b4b / get_job | 无独立外部Operation | succeeded |
| A5 | call_067499b3dca444cd8f271528 / http_request | 73e97d2b-fbbc-4e16-8634-118c81fb5dd4 / 695140dd-169d-4f21-9fbd-66cdb483da43 | succeeded |
| A5 | call_2892fe1f024f4d44900c9219 / http_request | ac5825f6-8ec6-478a-94a5-f546832f2d41 / 9b159d89-81d9-4b5e-8735-fa91e81dac0d | unknown |
| A6 | call_ee0b47ea663b416f8094b42f / run_script | 5e5cc8e8-f26f-4313-97df-ac5ef9be7b81 / 95a0b7fd-564d-4f41-b843-91ced5bb561e | succeeded |
| A7 | call_2032382a0c9344118d1e2f6d / run_script | 92f7d5d8-cf04-4b65-b664-81e55a917c6b / 90bb98b2-45fd-44f9-9aaf-39c9abee7a11 | succeeded |
| A7 | call_4bce1c1cedbd4d8da950de53 / export_execution_output | 无独立外部Operation | succeeded |
| A8 | call_070951629b67481dbe632d3f / update_plan | 无独立外部Operation | True |
| A8 | call_fd979fb05e634b6a9d43b440 / get_graph | 无独立外部Operation | 0 |
| A9 | call_a8cee5e11bf94590a946702b / update_graph | 无独立外部Operation | 1 |

## 3. 核对窗口、上限与修正路径

| 窗口 | 触发与真实额度 | 窗口结果 | 是否二次修正 |
| --- | --- | --- | --- |
| review:5 | A5完整工具轮之后、A6之前；G1；attempts=1；一条ModelCall ID | status=closed；reason=maintenance_text_or_invalid_response | 否。没有结构错误的update_graph ToolMessage，未进入允许一次修正的条件 |

RUN_CONFIRMED：唯一graph_review为 `73d8fbfd-53ba-4a5a-94b1-89be4a5675a8`，20:55:11.937–20:55:31.429。额度只有1次，未超过2次上限；本Run没有第二窗口（最终有效探索轮数8，小于10），不能将未触发判失败。

维护响应有可见分析正文，但没有作为已接受AIMessage进入checkpoint；窗口回执将它归为“维护文本或无效维护响应”，随后同一模型节点发普通A6。缺少完整原始Provider响应JSON，不能进一步断言它究竟完全无tool_calls，还是夹带了非白名单调用；更不能根据正文猜测隐藏意图。可确认没有核对阶段update_graph执行、没有validation_failed记录，也没有结构错误后第二次修正。本Run未验证修正成功分支；代码/模拟测试存在不等于实测通过。

CODE_CONFIRMED：[response_recovery.py:186](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/response_recovery.py:186) 只接受全部工具均为get_graph/update_graph的维护响应；否则finish_review并恢复普通请求。第二次额度只由真实结构错误ToolMessage触发，不为维护正文无限追问。本次关闭行为符合这个分支，但维护目标没有达成。

## 4. page_id、游标及未确认历史

| 持久字段 | 实际值 |
| --- | --- |
| page_id | page:e48bee9f0322f178d36cca32032ef852d2255aee |
| 页范围 | from_seq=0；through_seq=83；rounds=5；revision=0 |
| 展示资格 | presented=true；complete=true |
| 图写入 | A9 update_graph成功；expected_revision=0；page_id省略 |
| 写后图/游标 | revision=1；reviewed_seq=0；reviewed_rounds=0；next_sync_round=10；missed_syncs=1 |

G1 Manifest确实含完整空双图、Operation归集的pending及来源；其后普通A6也沿同一请求视图保留该同步页，但窗口已关闭，不能把重复呈现当第二个维护窗口。所有Manifest均无预算替换/省略或overflow。后续普通轮不再全文自动注图；A8主动get_graph仍返回revision0，A9才提交非空图。

A9未带page_id，因此图更新不确认历史，是保守的合同执行，不是游标写入丢失。页面回执和原事件仍在，reviewed_seq=0表示待核对区间保留。图revision后来变化，旧revision0页面会保守失效，需当前页；不能把历史presented当成现在可以任意复用的确认凭据。未观察到越页确认、错误推进、图提交半成功或失败后历史被删。

来源：[session_graph.py:27](C:/xjs/rexak-agent/src/agent_workbench/tools/session_graph.py:27)；[session_graph.py:193](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:193)。本次验证了“无page_id不误确认”，**未验证有效page_id被真实模型正确携带并确认**。

## 5. 最终双图、State端点与来源

revision=1：InformationGraph 2 Entity/1 Relation；AttackGraph 2 State/2 Attempt。所有对象均来自A9的一次批量新增，不是旧Session继承；没有更新/删除。如下只保留抽象语义与ID，不转录利用方法、参数或目标地址。

| 类别 | ID | 语义 | 来源或实体引用 |
| --- | --- | --- | --- |
| entity | 297cc674-8323-5787-9fa5-e11caef801b8 | 已验证的安全问题/执行能力 | operation:5e5cc8e8-f26f-4313-97df-ac5ef9be7b81 |
| entity | bd15ae04-f9a8-5aa5-a7e2-92683c1776d6 | 目标服务与功能入口 | operation:6fecc2f9-c387-4988-8fa5-36aa19942c47 |
| state | 435a66b4-3b7b-5e84-b985-9b0e64c8cfde | 初始匿名可访问状态 | bd15ae04-f9a8-5aa5-a7e2-92683c1776d6 |
| state | 540d4075-a7e5-58db-b259-cc150074fbca | 已取得服务执行能力状态 | 297cc674-8323-5787-9fa5-e11caef801b8 |
| relation | 6239134c-b854-5d5c-81a4-cc759ede7d47 | 服务与已验证问题的关联（observed） | operation:5e5cc8e8-f26f-4313-97df-ac5ef9be7b81 |

| Attempt ID | from → to | 语义/结果 | source_refs |
| --- | --- | --- | --- |
| bc7e7148-8187-5413-845a-fca4a2cd736c | 435a66b4-3b7b-5e84-b985-9b0e64c8cfde → 435a66b4-3b7b-5e84-b985-9b0e64c8cfde | 两次工具传输结果未知的尝试 / unknown | operation:3c4936c2-595d-470a-9e46-4e6b61524897, operation:ac5825f6-8ec6-478a-94a5-f546832f2d41 |
| e6d1f239-4c08-52e9-ada6-cc44b7e85166 | 435a66b4-3b7b-5e84-b985-9b0e64c8cfde → 540d4075-a7e5-58db-b259-cc150074fbca | 成功能力确认，合并两次相关复核 / success | operation:5e5cc8e8-f26f-4313-97df-ac5ef9be7b81, operation:92f7d5d8-cf04-4b65-b664-81e55a917c6b, artifact:bf714218-ca81-5cf4-bf74-975733716e7e |

RUN_CONFIRMED：两条Attempt端点都引用现存AttackState，非Entity；unknown为初始状态自环，success为初始→能力状态。成功边合并两项相关能力检查和已有输出工件，未把每次HTTP都变成State；未见重复节点/Attempt。图success=1、unknown=1、negative=0、blocked=0。对本Run两个不确定执行按unknown汇总，比将它们写成negative更准确。

| 来源 | 类别 | 实际状态 | Job或原Operation | 归属核对 |
| --- | --- | --- | --- | --- |
| artifact:bf714218-ca81-5cf4-bf74-975733716e7e | 已保存输出工件 | available | 5e5cc8e8-f26f-4313-97df-ac5ef9be7b81 | 当前Session；文件/hash匹配 |
| operation:3c4936c2-595d-470a-9e46-4e6b61524897 | http_request | unknown | d907dd14-4065-4ead-800c-8f1bb44df79d | 当前Session/Run |
| operation:5e5cc8e8-f26f-4313-97df-ac5ef9be7b81 | run_script | succeeded | 95a0b7fd-564d-4f41-b843-91ced5bb561e | 当前Session/Run |
| operation:6fecc2f9-c387-4988-8fa5-36aa19942c47 | http_request | succeeded | 026b66fd-0a76-45e3-93ed-d377687ab75f | 当前Session/Run |
| operation:92f7d5d8-cf04-4b65-b664-81e55a917c6b | run_script | succeeded | 90bb98b2-45fd-44f9-9aaf-39c9abee7a11 | 当前Session/Run |
| operation:ac5825f6-8ec6-478a-94a5-f546832f2d41 | http_request | unknown | 9b159d89-81d9-4b5e-8735-fa91e81dac0d | 当前Session/Run |

来源一致性：unknown边引用的两个Operation确实unknown；success边引用的两个脚本Operation均succeeded，真实输出包含服务进程身份结果，输出工件能关联其采集Operation。引用全部存在且属本Session；37个本地工件文件、长度/hash均匹配。语义限制仍有一处：unknown边文字声称“后续独立成功证明原请求已执行”，这超出证据；独立请求成功不能追认前两次请求的实际效果。其outcome仍是unknown，并未因此被程序置success，但描述需作为模型过度归因看待。

能力State关于服务身份的结论由输出支持，不证明宿主机权限或提权过程。入口Entity概括“所有相似路径相同”也只由本次有限入口样本支持，不是全覆盖。程序来源检查没有独立验证这些语义推广。

## 6. 非空图后续使用、目标达成与停止

A8读图时仍空；A9才提交非空图，之后A10仅生成最终报告，未继续探索。因此“非空图已存在后继续探索/图减少重复”均NOT_EXERCISED；图正确持久化不能替代决策价值证据。本Run确认有主动get_graph和写图，但不是依据既有Attempt选择新方向的样本。

A6工具返回首次明确服务执行身份输出，A7可见正文已明确承认目标达成；A7仍新增一次外部脚本复核，同时导出前次输出。此后无新外部操作。用户要求确认后立即停止，因此严格停止条件未完全遵守；后一次为无害复核，不是新攻击面，也不能抹去它确为新增外部执行的事实。图维护没有迫使这次额外执行：它发生在普通A7，图窗口此前已关闭。

## 7. unknown、最终报告与生命周期

| 对象 | 实际证据 |
| --- | --- |
| 最终AIMessage | lc_run--01a168d5-850b-7b32-9edc-c4234fbd24da |
| 最终ModelCall | 1f670603-a77b-4002-aecb-11a74120aa60 |
| 最终报告工件 | 51da28e5-eadd-58bc-a3ad-34d54575541f |
| 归档正确性 | 工件正文与checkpoint最终AIMessage逐字一致；文件hash/长度匹配 |
| 最终回复ToolCall | 无tool_calls/invalid_tool_calls；quality=usable，finish_reason=stop |
| Checkpoint | 1f1cee12-e212-653e-804d-1179f0c19678；pending_writes=0 |
| 生命周期 | waiting_tool，completion_reason=NULL；没有人为暂停；不是completed |

| Job | Operation | 状态 |
| --- | --- | --- |
| 9b159d89-81d9-4b5e-8735-fa91e81dac0d | ac5825f6-8ec6-478a-94a5-f546832f2d41 | unknown / sync_status=uncertain |
| d907dd14-4065-4ead-800c-8f1bb44df79d | 3c4936c2-595d-470a-9e46-4e6b61524897 | unknown / sync_status=uncertain |

共10个外部Job：8 succeeded、2 unknown。run.status于20:56:36.364记录“最终回复已保存；未决执行仍需核对”，包含这两个Job、open_wait_sets=[]，随后状态为waiting_tool。补查仍相同。两个unknown未被后续独立成功请求合法清除；没有证据表明图更新导致等待。最终归档顺序的修复在真实unknown场景已验证：即使等待，仍有可读final Artifact和Run指针；但unknown处置后能否无需新模型完成本Run，NOT_EXERCISED。

CODE_CONFIRMED：[runner.py:1418](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1418) 将最终回复归档置于未决执行等待之前；未决状态的安全限制仍保留。本报告不把unknown强判失败、不重试或修改记录。模型自然回复、官方段结束、报告归档、Run completed是不同结论。

## 8. Token、维护开销与耗时

| phase | 物理请求 | 逻辑请求 | 输入Token | 输出Token | Cache Read | 请求耗时合计秒 |
| --- | --- | --- | --- | --- | --- | --- |
| agent | 10 | 10 | 275169 | 11602 | 6144 | 114.769 |
| graph_review | 1 | 1 | 21049 | 2189 | 0 | 19.491 |

总供应商Usage：输入296218、输出13791、缓存读取6144。维护请求单独输入21049/输出2189，占总输入约7.1%；耗时约19.491秒。不能将其全部称可省的浪费，也不能把缓存再次加到input。费用NOT_AVAILABLE（unpriced）。本Run从创建至waiting_tool为151.135秒；completed总耗时NOT_AVAILABLE，不把等待状态更新时间当完成时刻。

| G1 Context Artifact | 估算输入/允许输入 | 估算组件 |
| --- | --- | --- |
| 10510b59-69ef-4778-aa8a-fa503a800c68 | 24096 / 546105 | {'system': 5382, 'messages': 11024, 'tools': 2416, 'provider_return_fields': 5234, 'protocol': 40} |

Manifest为发送前预算投影，G1整组图工具Schema估算2416，普通请求全工具Schema估算16298；不是Provider精确tokenizer。G1完整请求估算24096，实际Provider input21049。普通A6还带同页动态上下文，增加一次可见重复，但没有产生第二graph_review请求。历史完整工具Schema/Provider响应JSON未全量持久化，不能由当前源码重建冒称历史抓包。get_graph/update_graph均仅一次，核对阶段有效图调用为0；普通写图没有validation_failed。

## 9. 与上一轮23个有效决策的对照

依据既有 `reports/s2-045-postfix-run-review-2026-10-23.md`（非当前Run数据）：旧Run四次同步送达均未更新，M23唯一写图因端点语义混用validation_failed，M24被用户暂停；两图为空、无最终报告。

| 指标 | 上一轮A路径 | 本次B |
| --- | --- | --- |
| 普通有效工具决策 | 23 | 9（含1次纯图批；有效探索计数8） |
| 普通/维护/总Provider请求 | 24 / 0 / 24（末次取消） | 10 / 1 / 11 |
| 同步窗口/有效维护更新 | 4次被忽略 / 0 | 1个窗口未接受更新 / 0 |
| 图持久化 | 失败，revision0 | 普通A9成功，revision1 |
| 端点错误/第二次修正 | M23 validation_failed，修正前被暂停 | 无validation_failed；第二次修正未覆盖 |
| 游标确认 | 未确认 | 仍未确认（page_id省略） |
| 最终报告 | 无 | 已保存且有Run指针 |
| Run状态 | paused（用户） | waiting_tool（两个unknown） |

可确认改善：真实图端点与批量提交成功；有限维护只用1次请求即退出，没有图维护死循环；unknown情况下最终报告可靠保存。不能宣称已改善：维护内成功写图、page_id确认、非空记忆用于决策或减少重复。旧Run有用户暂停、目标地址不同、Prompt14→15、代码/Schema/页面协议变化，模型名及temperature相同；环境重置无证据，因此不能把时长/调用下降归因于B，或用一个样本证明统计效果。

## 10. 阻塞问题与是否进入多阶段测试

| 级别/证据类型 | 具体问题 | 验收影响 |
| --- | --- | --- |
| P0 / RUN_CONFIRMED | 两个unknown阻塞当前Run completed；最终报告保存已经修复 | 需要明确核对/处置后收尾的真实证据；不可把它们盲目改failed |
| P1 / RUN_CONFIRMED | review:5未形成有效图更新；page虽presented但没有确认，后续写图省略page_id | 方案B的核对目标未在此样本通过；不能只凭额外phase请求存在宣布成功 |
| P1 / RUN_CONFIRMED | unknown Attempt描述把另一独立成功扩大为原操作已执行 | 来源ID合法不等于因果语义正确，保留unknown而不追认 |
| P1 / RUN_CONFIRMED | 首次明确目标达成后仍新增一次外部复核 | 严格停止条件未完全遵守；与图Gate无关 |
| P2 / NOT_EXERCISED | 第二次结构修正、窗口耗尽、后续非空图探索未出现 | 没有失败证据，也没有真实验证通过证据 |

因此工程机制仅“部分正常”。在宣称可进入多阶段测试前，至少应得到一次维护窗口成功携带page_id、实际推进连续游标的真实样本，并核实unknown的明确处置与无需重写报告的收尾。若用户选择继续受控实验，本报告不等同禁止任何新Session；但当前证据不足以给出多阶段就绪的无条件通过结论。无需为此新增架构或重启已退役业务结束协议；本次不修复任何代码/数据。

数据提取：业务查询强制default_transaction_read_only=on，首次repeatable read；Saver仅get_tuple，无setup；仅读取已存Artifact。补查时刻见第1节。没有调用Executor提交/控制接口或访问目标。当前代码说明只围绕B窗口、页面确认与最终归档，未扩展为底层全审计。
