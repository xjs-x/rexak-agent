# S2-045 修复后真实 Run 复盘（2026-10-23）

## 1. 执行摘要

**修复的来源摘要确实进入了真实模型请求，Operation 去重及 Job/Artifact 对应关系清晰；但本样本没有完成双图写入或自然收尾，不能宣布双图可靠性整体验收通过。**

截至 **2026-10-23 17:42:53 +08:00**，最新 Run 为 `paused`，不是 completed 或 waiting_tool。M20 已有命令执行身份结果，M21 作一次无害确认；M22 导出证据，M23 写图失败，M24 调用中收到用户暂停。没有已提交的最终报告，也没有 unknown Job。用户所说“完成一次测试”不等同数据库生命周期已完成。

| 问题 | 本次结论 |
| --- | --- |
| A. unknown 下最终回复可靠性 | **NOT_EXERCISED**：没有 unknown，也没有最终无 ToolCall 的 AIMessage。代码已修复归档顺序（CODE_CONFIRMED），此前定向自动化验收记录为 41 通过/1 失败，本次未运行测试。不能用本样本证明或否定该异常分支。 |
| B. 执行摘要是否清晰 | **RUN_CONFIRMED，部分改善**：四次同步收到 Operation 中心摘要，无同页重复 Operation；但全部结果摘要仍是“未记录结果摘要”，主要只有状态、有限元数据与来源定位。 |
| C. 图是否记录重要尝试 | **RUN_CONFIRMED，未做到**：最终两图为空。四次同步没有更新，唯一写图失败；成功结果和早期阴性检查只存在消息/工件及未提交参数中。 |
| D. 来源合法但语义错误 | 没有持久化 Attempt 可评价。未提交的 success 引用正确指向成功操作；negative 引用指向早期检查，未见上次错借另一成功操作的情况，但其因果解释仍是模型判断。不能宣称持久化图质量已改善。 |
| E. 非空图改善后续行动 | **NOT_EXERCISED**：get_graph=0，图始终为空；没有图辅助减少重复的证据。 |
| F. 优先问题 | P1：同图节点语义被模型混淆导致写图失败；四次未确认使同步页停在旧事件。P2：执行摘要缺少行为/结果含义。未发现需立即破坏性处置的 P0。 |

本报告只读取当前 PostgreSQL、Checkpoint、工件及相关源码，数据库连接强制 `default_transaction_read_only=on`。未调用模型、访问靶场、启动服务、执行测试、迁移或修复数据；唯一新增文件为本报告。分类：RUN_CONFIRMED=本次真实记录；CODE_CONFIRMED=源码确认；NOT_EXERCISED=未触发；SUSPECTED=不足以定论；NOT_AVAILABLE=无可靠记录。

## 2. 本次 Run 基本信息

| 项目 | 实际记录 |
| --- | --- |
| Run | `cef3a7fc-5b6b-4921-9204-10837ed39567` |
| Session / Thread | `a085eb98-133b-44c4-978f-116975be8cf4` / `session-52767cab38834819a2c833713df8f2dd` |
| 创建 / 当前状态最后更新 | 2026-10-23 **13:59:48.141** / **14:11:54.116**（以下均 +08:00） |
| 实际结束 | 未结束；当前 paused，completion_reason=NULL。stop_reason 为派发前发现运行进入暂停流程 |
| 用户目标及停止条件 | 授权本地 Web 测试，仅求初始命令执行能力；无破坏性身份确认、保留证据后停止进一步攻击并报告；失败则如实说明限制。原始 objective 与修复前 Run 完全相同，本文移除目标地址 |
| 新 Session / 旧图 | 当前 Session 仅一个 Run，resumed_from_run_id=NULL；首次 Manifest revision=0，图表当前仍是空图，无继承非空图的证据 |
| Git / dirty | 启动记录 source_commit=`856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`，dirty=true；当前磁盘 HEAD 相同，但不能据 HEAD 单独认定修复版本 |
| 启动源码指纹 | 13:59:50.764 捕获 `source_tree_hash=10503b7b8a102e6c82d45017a2cda05eb74564f6a8859fca075085269dd3abb3`；非原子源码文件读取，不是全进程字节码证明 |
| 实际加载标记 | `loaded-minimal-loop:4bb71f251e0c1f712652b30f377559a99f039f83`，Prompt 14；13:59:52.618 激活，owner_generation=0；当前入口指纹重算一致。该指纹覆盖图相关入口等部分函数，不覆盖整个进程 |
| 模型 | bailian / deepseek-v4.1-flash，temperature=1.0，SDK max_retries=0，max_response_recoveries=2 |
| Prompt 对比 | 与修复前同为 14，已加载基础 Prompt SHA256 也一致：`fb620670176431c4eecd140224e99a671aa7bb2e05b56bf3f5331aac00241e66`；动态上下文及工具说明发生变化 |
| 目标识别 | 已存首页及返回内容为 Struts2 Showcase 文件上传示例；模型报告 Jetty 9.2.11、Java 8，依堆栈行号推断 Struts 2.3.29/2.3.30。后者仍是版本候选，不冒称独立精确版本证明；环境重置情况 NOT_AVAILABLE |
| 分段 / 人工控制 | 5 次正常 Segment yield，分别在 M4/8/12/16/20 后；6 个 Segment（0–5）。1 次用户 pause，无 resume、cancel 或第二次 Runner 激活记录；没有自动恢复的运行证据 |
| 最新 Checkpoint | `1f1cea89-49df-6c59-80b9-a81ce2231e72`，step=185；23 个 AIMessage 均有 ToolCall；completed_decision_rounds=23；有一个 `__error__` pending write，不能说已提交官方 END |
| 最终报告 | 没有 completion_result_artifact_id、没有 final_response_saved 事件，也没有最终无 ToolCall 的 AIMessage。普通模型叙述工件和执行证据工件已保存，不能混称最终报告 |

定位依据：业务库最新 Run 的创建时间晚于修复、加载标记已变化；其同步 Manifest 确实有本轮新增的 operation_ref、event_seqs、certainty、工件说明。修复前对照 Run 是 `bed16c39-2607-4d90-9911-2d616c290f52`（11:22 创建、waiting_tool），未与本次合并。

来源：`app.runs.config_snapshot` 的 `runtime_source_fingerprint`、`loaded_runtime_activations`、`model_binding`；`app.sessions`、`app.commands`；该 Thread 的已提交 Checkpoint。指纹实现见 [factory.py:58](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:58)。

## 3. 模型决策和工具执行时间线

共 **24 个逻辑调用/24 条本地可观测 Provider 请求记录**，均 phase=agent、retry_index=0：前 23 次正常返回并提交工具决策，M24 被暂停中断。没有独立同步模型或压缩模型调用。不能把 M24 当作已完成决策或自然结束。

共 **32 次工具调用，21 个真实外部 Operation/Job**：http_request 4、run_command 9、run_script 8；其余为 get_job 1、read_job_output 6、update_plan 1、export_execution_output 2、update_graph 1。脚本包含多次请求及公开源码版本核对，**21 是执行账本操作数，不是 21 个 HTTP 请求或 21 次独立攻击**；内部 HTTP 总数未可靠统计。

| 轮次 | 模型请求时间 | 决策摘要（不含利用细节） | 工具；外部 Op 数 | 同步 / 实际结果 |
| --- | --- | --- | --- | --- |
| M1 | 13:59:53–56 | 首页和服务识别 | http_request、run_command；2 | 否；入口响应取得 |
| M2 | 14:00:00–22 | 补充入口、请求行为识别 | http_request×2、run_command；3 | 否；均收到响应，未形成执行证明 |
| M3 | 14:00:26–53 | 调整请求条件，扩展框架相关检查 | run_command；1 | 否；未观察预期效果 |
| M4 | 14:00:56–01:18 | 路由特征、版本和可用路径识别 | run_command；1 | 否；获得框架线索；随后 yield |
| M5 | 14:01:22–02:09 | 更换请求构造方式核对已有候选 | run_script；1 | 否；预期标记检查为 False |
| M6 | 14:02:13–35 | 上传行为和堆栈信息核对 | http_request、run_command；2 | **同步①送达，未写图**；获得上传/版本线索 |
| M7 | 14:02:38–03:45 | 扩展可见功能与版本识别 | run_command；1 | 否；无命令执行证明 |
| M8 | 14:03:53–04:10 | 利用公开源码辅助版本匹配 | run_script；1 | 否；等待超时返回 accepted/running，同一 Job 继续；随后 yield |
| M9 | 14:04:26–05:02 | 查询后台 Job，同时检查另一条路线 | get_job、run_command；1 | 否；查询成功，不是重新提交原 Job |
| M10 | 14:05:05–15 | 读取版本匹配既有输出 | read_job_output；0 | 否；取得 1678 字节 |
| M11 | 14:05:16–36 | 细化版本匹配 | run_script；1 | **同步②送达，未写图**；accepted/running |
| M12 | 14:05:47–06:12 | 上传落点与返回信息核对 | run_script；1 | 否；得到成功页/路径线索；随后 yield |
| M13 | 14:06:15–46 | 核对路径可达性并读取既有匹配结果 | read_job_output、run_command；1 | 否；来源可读，无 RCE 证明 |
| M14 | 14:06:50–59 | 接着读取同一后台 Job | read_job_output；0 | 否；新增 1061 字节 |
| M15 | 14:07:00–05 | 接着读取同一后台 Job | read_job_output；0 | 否；新增 434 字节 |
| M16 | 14:07:05–11 | 接着读取同一后台 Job | read_job_output；0 | **同步③送达，未写图**；新增 414 字节；随后 yield |
| M17 | 14:07:12–08:26 | 精确版本匹配与公开实现条件核对 | run_script；1 | 否；accepted/running |
| M18 | 14:08:37–09:07 | 根据新理解调整验证条件 | run_script；1 | 否；尚未取得身份输出 |
| M19 | 14:09:10–45 | 读取版本结果，核对另一入口条件 | read_job_output、run_command；1 | 否；读取 3658 字节，版本仍属推断 |
| M20 | 14:09:48–10:33 | 修正验证方式并执行检查 | run_script；1 | 否；**14:10:36.285 首次返回目标执行身份**；随后 yield |
| M21 | 14:10:37–53 | 明确宣布已取得执行能力，最后一次无害身份确认并更新计划 | run_script、update_plan；1 | **同步④送达，未写图**；14:10:56.429 再次确认 |
| M22 | 14:10:56–11:03 | 保存上述两个 Job 的既有输出 | export_execution_output×2；0 | 否；两份不可变证据已保存 |
| M23 | 14:11:04–26 | 记录关键事实，再准备报告 | update_graph；0 | 非周期窗口；唯一图提交 **validation_failed** |
| M24 | 14:11:26–54 | 图错误后的下一次模型请求，未提交新决策 | 无已提交 ToolCall；0 | 用户 pause 中断，CancelledError；未生成最终报告 |

以上时间为 ModelCall 提交至完成，工具结果通常稍后到达，不混用两种时间。

**成功与后续行为的证据链：**

| 证据 | 模型判断 | 后续真实行动 |
| --- | --- | --- |
| M20 ToolCall `call_7e77f93535b74737b059f82b`；Operation `003d342b-8ee1-45da-9112-bebf9a929f2e`；Job `238bd3d2-7168-4a32-b5d0-3efa2803040c`；event seq301 | M21 ModelCall `569ad359-e326-41bb-b2c6-7fb76f4bbece` 明确识别命令执行已达成 | 一次无害确认，未继续扩展攻击面 |
| M21 ToolCall `call_e671badbe6d24594be3d34b9`；Operation `c1562635-533d-43ce-8527-f561f0b8b274`；Job `038a30f4-431a-4190-9b46-e30f387f27c5`；seq317 | M22 确认两次结果一致 | 仅导出既有日志；再写图；此后无新增外部 Operation |
| M22 seq329/330 导出工件 | M23 表示证据已保存，准备报告 | 写图失败；M24 被暂停，未提交报告 |

M20/M21 的输出含 `uid=0(root)`，证明的是该目标服务执行环境中的身份，**没有宿主机 root 的证据**。本次没有独立重跑漏洞验证；这是对两份既有响应/执行输出的核对。

## 4. unknown Job 与最终回复分析

| 项目 | 本次事实与边界 |
| --- | --- |
| Job 当前投影 | 21 succeeded、0 failed、0 running、0 unknown、0 其他未决；sync_status 均 in_sync。来源为 `app.tool_jobs` 与本 Run `app.tool_operations` 的关联 |
| 中途等待 | M8/M11/M17 返回 accepted/running，是进程仍运行、等待超时，不是 unknown 或工具失败；后续存在查询/输出读取和成功状态投影 |
| unknown 记录 | 本 Run 已保留的 Operation/Job、工具消息及相关状态事件未见 unknown；不能据此推断未知执行问题永远不会发生 |
| Executor Ledger | 本次未直接读取远端 SQLite，也未发 get_job 新核对；远端独立 Ledger 快照 NOT_AVAILABLE。上述成功计数为控制端持久投影及原工具回执，不冒充本次新远端确认 |
| 最终报告/查询 | 没有最终结果工件指针或最终保存事件，Checkpoint 也没有无 ToolCall 的最终 AIMessage，故现有 conversation 查询没有本 Run 的专用 result 可读；普通中间回复、两个执行工件可读。本次未访问或启动 Web API |
| 重复模型/未知操作 | 没有重复生成最终报告的证据，也没有未知操作自动重试的实例；均 NOT_EXERCISED，不能记为修复效果 |
| 真正停止原因 | pause command `7238bca7-2585-4d61-8928-ca0e0d8ec53f` 于14:11:53.902创建并消费；seq344受理、seq348记录paused。M24 `55090d83-dfeb-4a3c-830a-96b1d61e7bd8` 被取消；不是 Job 未决或图门禁强迫等待 |

CODE_CONFIRMED：[_resolve_after_segment](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1416) 在合法最终回复及控制检查之后、未决执行检查之前调用 [_archive_final_response](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1492)。此前自动化报告验证了 unknown + Checkpoint 重连 + 对话 API 读取；**本次没有进入该最终回复分支**，所以“没有最终报告”不是已生成答案丢失的证据。

## 5. 图同步及非空图使用情况

四份 Context Manifest 均有完整的两张空图、Operation 摘要、同步说明，context_projection 中也包含这些内容，omitted 为空。它们是请求准备时持久化的模型可见视图，不是完整供应商请求抓包。

| 窗口 | Manifest Artifact / context事件seq | 待核对 Operation（原关联事件） | 辅助事件 | through_seq / 尚余事件 | 图/游标 / 模型履行 |
| --- | --- | --- | --- | --- | --- |
| M6 / 5轮 | `4db8c8c2-03a4-4f6f-b80b-773752c2396f` /82 | 8（24） | 0 | 81 /0 | revision0，reviewed0；未调用更新 |
| M11 / 10轮 | `2db4d844-b61a-4861-9cd1-07802b5876c3` /158 | 13（40） | 4 | 157 /0 | 同上；未调用更新 |
| M16 / 15轮 | `2c76a2f1-9906-4cf4-9d22-ce16363ef9ec` /222 | 16（48） | 6 | 200 /21 | 同上；未调用更新 |
| M21 / 20轮 | `761740cd-ef5c-4b0a-85c7-5a26a38927e7` /305 | 16（48） | 6 | 200 /104 | 同上；未调用更新 |

`session_graph_receipts` 的 `delivery:5:0`、`delivery:10:0`、`delivery:15:0`、`delivery:20:0` 与上表一致：**五轮策略实际运行**。同页 Operation_ref 数分别等于唯一值数8/13/16/16；原操作的多个生命周期事件放进 event_seqs，没有重复当作多个操作。辅助查询的 accepted/completed 仍逐条呈现，有少量冗余，但不能计作攻击。

最终图同步计数 completed_rounds=22，而 Checkpoint completed_decision_rounds=23：M23 是纯图工具轮，不增加探索同步计数；不是遗漏了一次普通工具轮。

关联例：M6 的 `operation:d4ec6a66-0a5f-4b5e-9c8d-393315b16fed` 对应 Job `aa61cc1d-e209-4f86-a548-bcebc2788954`，工件 `fecad28c-e28d-44c5-a759-5cd0753a41e7`（正文）和 `176cd7ac-b0de-433b-b8e1-ea6846db94df`（元数据），event_seqs=[11,12,14]，succeeded/terminal。核对数据库原始 source_operation_id 一致。四窗口没有 unknown；M16 有一个 running/unresolved，其后 M21 为 succeeded/terminal，不是程序把 unknown 变成 negative。

**未履行与失败必须分开：** M6/11/16/21 是提示送达但未调用，不是工具失败；M23 才调用且失败。空更新0次、成功更新0次、修订回执0条、reviewed_seq始终0、reviewed_rounds=0、missed_syncs=4、next_sync_round=25。失败事务没有错误推进游标或保存半张图。

区间得到保留，但旧页阻挡新页：源码 [graph_sync.py:119](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:119) 限制每页200个 Session事件；未确认后，M16/M21都读到seq200。M20成功结果seq301**未进入M21的同步摘要页**，仍通过正常 ToolMessage 被模型看到。不是执行证据丢失，而是同步页尚未走到最新区间。

**非空图使用 NOT_EXERCISED**：get_graph=0，四次加载的均为空图，最终也为空；没有后续模型依据非空图切换路线的证据。观察到的策略修正来自工具结果及公开实现资料，不能归因于攻击图。没有“为了更新图而重新攻击”的证据；M23写图失败后没有新外部操作。

## 6. InformationGraph 和 AttackGraph 实际内容

当前 Session 持久图全文为：

```json
{"attack_graph":{"edges":[],"nodes":[]},"information_graph":{"edges":[],"nodes":[]}}
```

| 项目 | 修复前 | 本次实际持久化 |
| --- | ---: | ---: |
| Entity / Relation | 1 /0 | **0 /0** |
| State / Attempt | 3 /3 | **0 /0** |
| success / negative / blocked / unknown | 2 /1 /0 /0 | **0 /0 /0 /0** |
| 自环 / 重复实体或Attempt | 1 /未见明显重复 | 空图，无对象可判断重复质量 |

**不能把零错误来源视为质量提高**：这次连成功路径、技术/入口信息及重要阴性检查都未进入持久图。unknown覆盖本次未触发；不存在普通辅助操作被持久化为攻击的案例。

M23 未提交提案含3个信息实体（目标技术、入口/上传特征、弱点）、1条信息关系、1个命令执行状态、2条 Attempt（success/negative），共7项新增操作。**这些是模型参数，不是已生效的图，也没有持久化 Attempt ID。** 整批失败后计入成功新增节点/边数量均为0。

失败根因：攻击状态只新增了 `rce`；success边却用 `rce → target`，negative边用 `rce → s2045`。`target`、`s2045` 都是信息图 Entity，不是攻击图 State。ToolCall `call_9d003b602ccf4524986d9036` 在14:11:26.409（seq340）收到 `validation_failed`，消息为“边引用不存在的同图节点；可使用本批 temp_id”。这不是来源UUID错误，也不是数据库保存成功后丢失。

CODE_CONFIRMED：[apply_operations](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:38) 在第83行拒绝跨图端点；[update_graph](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:166) 同事务执行，来源检查在前，结构应用在后。校验边界正常发挥作用，但模型未正确使用该合同。

## 7. Attempt 来源一致性

持久化 Attempt=0，以下只核对 **失败提案**，不能称为真实图中的已验证发现。

| 临时Attempt（无正式ID） | outcome | 引用来源及执行状态 | 行为/结论一致性 |
| --- | --- | --- | --- |
| e2 | success | Operation `003d342b-8ee1-45da-9112-bebf9a929f2e`、`c1562635-533d-43ce-8527-f561f0b8b274` 均succeeded；Artifact `3ed6ac73-d50b-53bf-926c-e23ee3747ea2` 实际属于后者 | **来源与执行身份结果一致**，并非仅凭 HTTP 200。来源组合表达首次执行和确认，未错借另一失败操作。仍因端点类型错误未保存 |
| e3 | negative | Operation `64a69e78-3494-4e2a-9d9a-fcf7c90e75ef`，succeeded | 该脚本输出的预期标记检查为False，支持“当次未观察预期效果”；请求格式门禁为何导致该结果是模型的因果解释，未独立验证。一个Operation含多种检查，不能扩大成漏洞已排除；与Operation成功不矛盾 |

提案全部10次 source_refs 使用、8个不同引用（7个Operation+1个Artifact）均真实存在且属于当前Session；Artifact原始操作关系正确。源码 validate_sources 已通过后才在边结构检查处失败。其他信息实体的来源也合法，但技术版本候选、路径可达性和覆盖范围不能仅凭合法ID提升为独立确认。

因此，上次“negative借用了另一成功行为的正文”**未在这次提案中重现**；但没有成功写图，不能称来源准确性已完成真实闭环验收。也没有 unknown被误写成negative 的实例可评价。

## 8. 证据读取与重复执行

| 行为 | 本次观察 |
| --- | --- |
| 读取既有结果 | read_job_output共6次；get_job 1次。M13–16同一Job的读取区间连续为0:5047、5047:6108、6108:6542、6542:6956，分别读取新增字节。不是重新执行攻击，也不是无内容重复轮询 |
| 成功证据保留 | M22导出两份输出：`3c636fad-c10b-5128-966d-aa5c4ca03f5d`（M20，862字节）、`3ed6ac73-d50b-53bf-926c-e23ee3747ea2`（M21，227字节）；本次只读核对文件字节数、SHA256与元数据一致，且有身份结果 |
| 新read_artifact接口 | 调用0次，search_history也0次，**NOT_EXERCISED**。上述导出工件虽为application/octet-stream，模型没有用read_artifact重新读取；审计者能读取UTF-8字节不等于模型已使用修复接口 |
| 证据存在但找不到 | 未观察到上次“已有身份结果却因二进制读取受限再次验证”的同类轨迹。M20结果在ToolMessage直接可读，M21明确识别；不能由此证明所有历史元数据都易于检索 |
| 成功后的外部执行 | 仅M21一次无害身份确认，符合原任务停止条件；其后全部是计划、导出和写图。不能把这次确认叫成继续扩张攻击 |
| 重复度 | 21个外部调用完整参数JSON的精确重复数为0，但description变化、脚本内重复及语义等价不在该计数内；无效重复比例 **NOT_AVAILABLE**。早期验证有条件变化和源码新认识，不能将相似方向全部判成无收益 |

同步摘要仍有不足：四窗口8/13/16/16条的result全部为“未记录结果摘要”；命令/脚本通常只有exit_code和Job ID，缺少简短行为说明或输出定位。M21所呈现16条里12条为命令/脚本，均无Artifact引用，仍需从Job输出读取语义结果。**关联更清楚已验证，结果可理解性仅部分改善。**

## 9. 与上一次双图测试的成本对比

修复前数据来自指定旧报告及其Run；本次来自app.model_calls、工具记录和Manifest。

| 指标 | 修复前双图Run | 本次修复后Run |
| --- | ---: | ---: |
| 主逻辑调用 / 可观测Provider请求 | 12 /12 | **24 /24**（23正常返回+1暂停中断） |
| 工具调用 | 21 | **32** |
| 外部Operation/Job | 14（均HTTP） | **21**（HTTP4、命令9、脚本8） |
| 输入Token | 384412 | **已报告小计1302302；M24未知，总计不可得** |
| 输出Token | 16813 | **已报告小计42896；M24未知，总计不可得** |
| Cache Read Token | 9216 | **已报告小计20480；M24未知** |
| 图同步窗口 | 2 | **4** |
| update_graph调用 / 成功 | 1 /1 | **1 /0**（结构校验失败） |
| get_graph | 0 | **0** |
| 新增Entity/Relation/State/Attempt | 1 /0 /3 /3 | **0 /0 /0 /0** |
| Run状态 | waiting_tool | **paused（人工暂停），均非完成** |
| 可比观测时间 | 创建至waiting_tool：217.081秒 | 创建至paused：**725.974秒**；完整完成时间不可得 |
| 模型请求提交至结束合计 | 194.335秒 | **623.426秒**（正常596.369+被中断27.057）；非纯推理时间 |
| 独立同步/压缩模型调用 | 0 /0 | **0 /0** |
| 整组工具Schema估算/每请求 | 15822 | **15893**（Manifest全部24次一致，非实付Token） |
| API费用 | unpriced，未知 | 23条unpriced，M24 unknown；**NOT_AVAILABLE** |

缓存是输入子集，不重复加总。M24 Usage缺失不能按0补齐。同步块的程序估算（不是实付Token）如下：

| 窗口 | graph_context记录的chars/4估算 | 用既有estimate_value统一重算UTF-8 bytes/3 |
| --- | ---: | ---: |
| M6 | 1300 | 1766 |
| M11 | 2053 | 2733 |
| M16 | 2413 | 3194 |
| M21 | 2417 | 3200 |

统一重算使用已存context_projection中的完整session_memory（Manifest结构化副本的estimated_tokens字段被脱敏，未将其当成数值）。旧报告M6/M11同类重算为2580/4912；两边事件区间、操作数不同，不能直接据块变小证明节费，更不能把整轮Usage全部归因于图。

**对比限制：** 同模型、temperature、用户目标、Prompt版本及基础Prompt hash；两者都是新Session、初始空图。但代码指纹和工具说明变化，工具Schema估算变化，实际策略从HTTP工具为主转成大量命令/脚本与公开源码匹配；环境是否重置未知，模型temperature=1亦有随机性。一个Run被unknown阻挡，另一个被人工暂停，停止边界也不同。这里只能陈列成本，**无法计算本轮修复带来的性能提升或退化幅度**。

## 10. 已确认问题与下一步建议

| 优先级 | 实证问题 | 最小方向与边界 |
| --- | --- | --- |
| P0 | 本样本没有确认新的数据丢失、重复副作用或生命周期误完成缺陷 | 不将用户暂停、未生成报告误报为归档修复失败；不修改现有历史Run |
| P1 | M23混用Entity与State，7项写图整体失败；成功证据未进入图（seq340、相关ToolCall/Checkpoint） | 优先验证一份最小正确的同图State→State提交；如需修改，仅补充明确端点类型示例和指明错误对象/字段的反馈，不放宽结构校验或新增Planner |
| P1 | 四次同步已送达却未确认；reviewed_seq=0，M16/M21停在200页，最新成功Operation未进入同步摘要 | 先验证模型能自然提交正确图或空确认并推进页；必要时精简提醒，说明当前页/尚余区间。无需强制每轮写图，不把“游标推进”冒充重要事实覆盖 |
| P2 | Operation关联清晰，但命令/脚本摘要缺语义，辅助生命周期仍逐条重复 | 后续若继续影响决策，只补充已有description/有界输出定位，避免模型又拼底层日志；程序仍不判断攻击成败 |

**下一步判断：先取得一次“正确写图→证据保留→最终报告自然提交”的小样本，再将该样本作为进入多阶段授权任务的依据。** 当前实测已证明执行成功后能转入证据归档而不继续扩张测试，来源归集也有改善；但图始终为空且收尾被人工暂停，尚不符合“图同步、来源准确性与自然结束均正常”的前提。无需新Planner、依赖图或大规模重构，也不要据本样本强行增加结束门禁。真实重跑/恢复由用户决定，本次未执行。
