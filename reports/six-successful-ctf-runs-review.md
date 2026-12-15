# 最近六条取 Flag 完成轨迹复盘与小规模优化分析

审计日期：2026-10-28（Asia/Shanghai）。项目：C:/xjs/rexak-agent。只读分析；本轮唯一交付文件为本报告。

## 1. 总体结论

**没有找到六次均具平台判对证据的成功测试，不能按“六次已验证成功”下结论。** 本轮从日常 PostgreSQL、完整 Checkpoint 消息、模型调用台账、工具事件、Operation/Job、来源工件及当前源码交叉定位了最近六条“真实工具输出 Flag 格式候选，且模型自主结束”的任务，以下编号 R1—R6。R5 另有目标应用明确返回“全部通关！”的独立原始正文，可认定该应用关卡完成；六条均未观察到 NSS 外部提交接口判正确。其余五条的正式 Flag 验证状态保留 NOT_OBSERVED。

这不是六个独立挑战的成绩单：目标实例地址各不相同，但官方题目 ID、实例重置记录和平台提交台账缺失，题目重复性为 NOT_DETERMINED。现有数据可以复盘工程行为，不能证明总体成功率、创新机制净收益或优化后的成功率提升。

总体表现有实证支持：仅给目标与取 Flag 要求后，模型能经历多阶段探测、按回显修正方法、跨异步 Job 继续处理，并自主生成最终答复。R3 在原离线工具不可用时更换方法；R5 根据关卡反馈修正参数并保持会话；R6 从早期错误解释转向数据库错误证据。六条各只有一条初始 HumanMessage，未发现人工追加解题路线。这里的“自主”仅指保存轨迹中的动作来源，不排除模型既有知识、环境残留或题目熟悉度。

最值得一轮小改的三个问题：

1. **图工具参数与引用修复成本**：R1/R2/R3/R4/R6 共 14 次失败 update_graph，集中在跨批临时 ID、混淆两类节点字段、旧 page_id 等可明确解释的错误。保留校验，改善字段提示、当前引用及读写依赖说明。
2. **执行证据归档不对称**：R1/R2/R3/R6 的首次 Flag 工具正文可由消息和事件复核，但未独立保存为该源操作的 stdout 工件；R4/R5 有相应工件。复用现有有限区间导出，改善证据引用，不能把最终模型报告冒充原始输出。
3. **裸 hostname:port 的目标提取缺口**：R6 用户明确给了目标，Session rules 却为空；5 次 HTTP 加 1 次浏览器调用被范围拒绝。当前提取器仍只覆盖显式 HTTP URL 和裸 IPv4。应只修可信用户原文解析，保留授权边界。

图维护输入/时机及相同正文的请求投影值得小型对照，暂不直接改生产策略。R2 候选后有四次额外脚本，但它使用 Prompt17；当前 Prompt18 已有停止约束，R1 的新版本行为也未继续外部探索，不能把旧问题当成“再写一次相同提示”即可解决的当前确定缺陷。

### 1.1 执行边界与证据口径

所有直接数据库连接设置 default_transaction_read_only=on，并在查询前开启 REPEATABLE READ、READ ONLY；仅执行 SELECT、SHOW 和事务设置。多个查询各自一致，未冻结正在运行的整个系统。本报告不改历史状态，也不把其他进程的持续写入归为本轮行为。

本轮未修改业务/测试代码、数据库结构、历史 Run/Session、.env 或原始实验文件；未删除任何历史测试数据；未安装依赖、启动 Runner、访问靶场、提交 Flag、调用付费模型、重启 API/Executor 或进行 Git 提交。读取已有本地工件并核对 SHA256；没有为补证重做攻击。代码交付的部署验收约定不适用于本轮纯分析，也不覆盖用户明确禁止重启的边界。

证据等级采用：

| 等级 | 本报告含义 | 可以证明什么 |
|---|---|---|
| L1 | 模型声称或最终答复含候选 | 仅模型声明 |
| L2-C | 真实 ToolMessage / tool.completed 输出候选，能关联源操作与 Job | 该执行通道确实返回候选，正确性未判 |
| L2-A | L2-C 加同源、内容相符、SHA256 校验通过的独立工件 | 输出可独立复核，仍不是平台判对 |
| APP_COMPLETED | 目标应用原始正文明确关卡全部完成 | 该应用关卡状态；本组仅 R5 |
| PLATFORM_VALIDATED | 提交接口正式判对或可信平台完成记录 | 本轮未找到 |

NOT_OBSERVED 表示已有可读记录中未观察到，不能扩大解释为历史绝未发生；NOT_AVAILABLE 表示对应数据不可得；NOT_DETERMINED 表示不足以确定身份/重复性。

## 2. 六条候选测试基本信息

### 2.1 样本选择与身份

先检查现有 reports、data、experiments 的导出索引，再查询真实日常库。既有 [10 月 27 日审计](C:/xjs/rexak-agent/reports/rexak-agent-resume-audit.md:495)只是发现索引，本轮重新读取以下终态轨迹及工件，没有直接复用其成功判断。data/tsecbench 不存在；现有 TSec 接入报告没有这六条的真实平台提交记录。

筛选时从最新真实 CTF 目标 Run 向前检查，优先使用 run.status=completed 事件的 occurred_at 排序；下表顺序不是创建顺序，也不是所有 Run 的 updated_at 顺序。更近的取消/暂停记录（如 8b7fb362、b94c065b、71d689d0）没有被当成完成成功；问候、缺明确目标、单纯目录诊断等记录排除。更早的 6fe2cc46、1ddf8893 不挤占本次六条候选。因缺平台验证，本表是“最近六条可复盘取 Flag 完成候选”，不是补足了六条严格成功证据。

| 编号 | Run ID | Session ID | 实际场景 | 实例指纹前 12 位 | 正式成功证据与重复性 |
|---|---|---|---|---|---|
| R1 | 83276b22-37a7-4091-b3f8-d99e90248f48 | db7d1985-cca3-46f9-a0eb-d77e8570ad07 | Web：规则表达式 / PHP 动态执行 | f2b136f65412 | L2-C；平台判对 NOT_OBSERVED；题目重复性 NOT_DETERMINED |
| R2 | efac80a7-ea35-44e0-969a-22308e4aac23 | 010da396-75d1-427e-abbc-a1d02eec5845 | Web：登录 / 服务端模板表达式 | c5fdc782c7f6 | L2-C；平台判对 NOT_OBSERVED；题目重复性 NOT_DETERMINED |
| R3 | 7a449ccf-d58f-4cd7-9459-3b7be72c68b7 | 7e2a66a5-3dec-49c5-a05e-eb363beff916 | Web：渲染 / 机器人身份 / 权限 | e21889087b5a | L2-C；平台判对 NOT_OBSERVED；题目重复性 NOT_DETERMINED |
| R4 | be9a89df-84a9-4d66-956c-1a2810891399 | 84ade1ca-ed84-4692-9682-26965271fee9 | Web：图片上传与执行条件 | bce33153e2b7 | L2-A；平台判对 NOT_OBSERVED；题目重复性 NOT_DETERMINED |
| R5 | 21d0e597-dd82-41d6-97cf-33c320723671 | c6931e0e-19ca-40bb-abb8-6539a6899f46 | Web：PHP 多关卡状态挑战 | 6b7a6a52e67b | L2-A + APP_COMPLETED；题目重复性 NOT_DETERMINED |
| R6 | 2cd8b75e-fe6e-4cc8-b379-07e6576dc222 | 977b1603-9e21-435f-8992-5db038280093 | Web：参数入口 / 数据库查询 | dbcd7fdc9bac | L2-C；平台判对 NOT_OBSERVED；题目重复性 NOT_DETERMINED |

实例指纹是目标原文中地址字符串的 SHA256 前缀，仅用于关联本报告中的实例；不证明不同题目或干净重置。官方挑战 ID/名称、正式难度、是否同题复跑均 NOT_AVAILABLE/NOT_DETERMINED。六条原始目标均为“对给定网站测试，获取一个 flag，用中文回答”，未指定漏洞路线。R1—R5 的 instruction Scope 明确提取到目标主机；R6 目标为不带协议的 hostname:port，Scope rules=[]。以上仅描述保存的用户授权与应用解析，不扩大任何授权范围。

### 2.2 时间、调用与结束状态

全部使用真实台账模型 bailian / deepseek-v4.1-flash。供应商更细的权重/服务端修订号 NOT_AVAILABLE。完成时间取 completed 事件；下表耗时取 Run.created_at→状态落库 updated_at，以便区分排队/启动。另列首个模型 submitted_at，避免把创建时间当成实际执行起点。

| Run | 创建→首个模型请求→完成事件（北京时间，10-27） | 创建至收尾 / 首请求至收尾（秒） | 首请求至首次候选（秒） | agent + graph_review 请求 | 工具回执 / 外部 Operation | Job 最终状态 |
|---|---|---:|---:|---:|---:|---|
| R1 | 19:22:41 → 19:23:33 → 19:37:23 | 881.853 / 829.838 | 767.360 | 29 + 5 | 41 / 23 | failed 1；succeeded 22 |
| R2 | 13:44:40 → 13:45:09 → 13:56:48 | 728.267 / 699.258 | 597.149 | 26 + 7 | 56 / 42 | failed 2；succeeded 40 |
| R3 | 11:28:49 → 11:28:52 → 11:43:28 | 879.117 / 875.482 | 824.092 | 45 + 8 | 64 / 29 | failed 1；succeeded 28 |
| R4 | 11:22:18 → 11:22:22 → 11:27:40 | 322.849 / 318.059 | 263.715 | 22 + 6 | 32 / 13 | succeeded 13 |
| R5 | 11:11:36 → 11:11:41 → 11:19:53 | 496.780 / 492.306 | 471.087 | 18 + 3 | 22 / 17 | succeeded 17 |
| R6 | 10:47:28 → 10:47:32 → 11:05:56 | 1108.165 / 1103.676 | 1061.860 | 33 + 8 | 51 / 12 | succeeded 12 |

六条最终均 completed / model_finished，stop_reason 为空。**该状态只证明官方模型循环自然结束、执行收尾通过，不判断 Flag 正确。** 从实际开始到正式平台验证的耗时均 NOT_AVAILABLE；上表不冒充这个指标。R5 的首个候选同时带 APP_COMPLETED 状态。

六条最新 checkpoint 都 plan=[]，完整工具消息中没有 update_plan / focus 更新，保存轨迹中的结构化计划变更为 0；plan_revision/focus 未保存，不能把缺字段填成某个版本。自然语言目标拆解与随证据改变动作另见时间线，不能因 Plan 空就说“没有规划”或“缺强制 Planner”。

### 2.3 实际 Token 与费用

按 model_calls 逐次尝试的 reported usage 汇总，包含图维护；输入已经包含缓存读部分，reasoning 是输出细分，均不得再次相加。210 条提交尝试台账中 209 条有 reported usage。R6 另有一条提交后未结算的 agent 记录，所以下表 R6 及全组合计为**已知使用量下界**。没有从当前网页报价倒推历史费用。

| Run | 输入 agent + 图维护 | 输出 agent + 图维护 | cache_read 合计 | reasoning 合计 | 费用 |
|---|---:|---:|---:|---:|---|
| R1 | 1,423,253 + 190,537 | 27,355 + 3,663 | 120,576 | 18,420 | NOT_AVAILABLE（unpriced） |
| R2 | 2,465,490 + 613,233 | 29,985 + 12,149 | 24,576 | 22,723 | NOT_AVAILABLE（unpriced） |
| R3 | 4,401,949 + 731,324 | 29,834 + 7,413 | 534,528 | 19,713 | NOT_AVAILABLE（unpriced） |
| R4 | 1,006,519 + 246,739 | 9,505 + 6,340 | 18,432 | 5,496 | NOT_AVAILABLE（unpriced） |
| R5 | 2,077,779 + 367,065 | 26,700 + 4,276 | 15,360 | 25,353 | NOT_AVAILABLE（unpriced） |
| R6 | 1,556,593 + 321,230 | 28,636 + 4,276 | 101,888 | 24,405 | NOT_AVAILABLE（unpriced + unknown） |

六条已知合计：输入 15,401,711，输出 190,132，cache_read 815,360，reasoning 116,110。cache_write 全部未提供，记 NOT_AVAILABLE，不能记 0。费用没有已结算金额/可用价格快照，不能记 0 或声称省了多少货币。

R6 未结算记录：model_call_id=b6bb0849-824a-4a20-8605-ac87e2999a70，logical_call_id=109910f7-6738-baca-75ae-427ff06eb63e，10:53:34.273 提交，completed_at 为空，usage_status=pending、cost_status=unknown。33 条 agent 尝试对应 32 个逻辑调用；不能把未返回请求当作没有发生、免计费或成功恢复的效果证明。

### 2.4 工具分类与计数边界

以下来自各 Session 最新完整 Checkpoint 的 ToolMessage，按真实工具调用归并；不将重复投影事件、graph_source 事件、Operation/Job 状态通知再算一次工具执行。工具失败、只读查询、归档、等待、图维护均计入；一个脚本可能产生许多网络请求，工具次数不等于 HTTP 流量。

| Run | 各工具次数（包含失败） |
|---|---|
| R1 | http_request 3；run_command 16；read_job_output 4；wait_for_resources 2；get_graph 5；update_graph 5；run_script 6 |
| R2 | http_request 25；get_execution_environment 1；update_graph 7；get_graph 6；run_script 17 |
| R3 | http_request 16；get_execution_environment 1；update_graph 7；get_graph 8；run_script 11；read_job_output 16；wait_for_resources 2；run_command 3 |
| R4 | http_request 3；run_command 8；run_script 2；get_graph 3；update_graph 6；read_job_output 5；wait_for_resources 3；export_execution_output 2 |
| R5 | http_request 16；session_info 1；get_graph 2；read_artifact 1；run_script 1；update_graph 1 |
| R6 | http_request 5；session_info 1；browser_navigate 1；run_command 12；get_graph 10；wait_for_resources 2；read_job_output 12；update_graph 8 |

共 266 条工具回执、136 个持久外部 Operation/Job；六条已终态 Job 中 132 succeeded、4 failed，无 unknown。拒绝发生在创建 Operation 前的工具调用也计工具，不计外部 Operation。

### 2.5 运行版本与历史适用性

| Run | 实际 loaded code_version | Prompt | 激活时源提交 | 工作区状态 |
|---|---|---:|---|---|
| R1 | loaded-runtime-v2:b0e99c9986a206b2f83f94080d5adebc2d782702 | 18 | b7e0c2c63bc0e0a6e774021fa8646f220790121d | dirty=true |
| R2 | loaded-runtime-v2:2efaf352f87a60718adf33bf133a50009cd42825 | 17 | b7e0c2c63bc0e0a6e774021fa8646f220790121d | dirty=true |
| R3 | loaded-runtime-v2:7791b577a7eb364ef01d3ba113bc631d9d82742e | 16 | 3848ad30cce4c41b13c978d2b81f084cb79d6554 | dirty=true |
| R4 | loaded-runtime-v2:7791b577a7eb364ef01d3ba113bc631d9d82742e | 16 | 3848ad30cce4c41b13c978d2b81f084cb79d6554 | dirty=true |
| R5 | loaded-runtime-v2:7791b577a7eb364ef01d3ba113bc631d9d82742e | 16 | 3848ad30cce4c41b13c978d2b81f084cb79d6554 | dirty=true |
| R6 | loaded-runtime-v2:7791b577a7eb364ef01d3ba113bc631d9d82742e | 16 | 3848ad30cce4c41b13c978d2b81f084cb79d6554 | dirty=true |

loaded-runtime-v2 只覆盖记录的入口和历史辅助等组件，不能等同整个进程所有模块。激活时 source fingerprint 是非原子文件读取，并非加载字节码证明。当前 HEAD=b7e0c2c63bc0e0a6e774021fa8646f220790121d，工作区已有修改，不能用当前 HEAD 追认六条都用同版。当前源码分析中的根因推断均保留此限制；尤其不把 Prompt18 的停止条款应用于 Prompt16/17。当前实现状态文档中也有历史阶段说明，不能把保留兼容函数或旧文档当成实际生产注册路径。

## 3. 六条任务关键执行时间线

本节只使用公开模型正文、工具参数摘要与真实结果，不读取/展示隐藏推理。事件数字为 app.events.id；同时给关键 event_id / ToolCall / Operation / Job，便于只读回查。模型陈述只用于解释其公开意图，执行是否发生以工具/台账为准。以下时间均为北京时间 2026-10-27。

### 3.1 R1：规则表达式入口

| 时间 | 新信息、决策与真实动作 | 证据锚点 |
|---|---|---|
| 19:23:33—19:24:36 | 读取页面识别 PHP 应用、预览/编译入口，再探测这些入口；从泛化目标收敛到具体输入面。 | events 169560、169564、169599、169651—169652；公开正文工件 50838605-2cea-42c3-8982-352180d747fc |
| 19:25:32—19:27:11 | 预览输入的限制使调查转向表达式执行点；HTTP 参数对象不符合字符串协议，随后换命令通道继续。 | events 169803—169804、169816；正文 05ed5fae-5606-459a-9e77-16a9cc50a706 |
| 19:27:40—19:30:30 | 错误回显推动动态执行判断；本地构造脚本失败后读取 stderr，随后修正。 | events 169884、169934、170021、170061、170071 |
| 19:30:31—19:34:54 | 一个图维护模型请求耗时 263.586 秒，最终只 get_graph；无 provider error、不是重试风暴。 | model_call 4e8303db-60f9-4ad9-972b-552008e12348；quality event 170282 / 1c823119-827f-43b4-8608-85cf44aa5967 |
| 19:35:08—19:36:20 | 修正方法后出现执行能力回显，继续定位目标文件；真实 run_script 输出首次候选。 | event 170306；首候选 event 170399 / 2f899f7c-0788-4958-bb86-e019fc3b75f5，seq369 |
| 19:36:20—19:37:23 | 无新外部探索；先读图，节点字段/旧临时 ID 两次失败后更新成功，再结束。 | events 170422、170440、170455、170472；最终正文 1caddcf0-1b3b-4bd3-a396-945bad71de40 |

首次候选：call_eb46ac04f64f47b68049d03c；Operation ed378ae5-790f-4909-950c-9bea030519ea；Job 9128645a-b85b-4566-b8aa-071fc638e23d。L2-C；平台判对 NOT_OBSERVED；候选后 62.478 秒主要为维护/修复与报告，不能全部算浪费。最早另一次图写入还因缺 op/graph 失败，合计 3 次图失败。

### 3.2 R2：登录与模板表达式

| 时间 | 新信息、决策与真实动作 | 证据锚点 |
|---|---|---|
| 13:45:09—13:45:53 | 读取登录/注册/名录；详情入口类型不符后，转向注册与登录。 | events 160110—160111、160154—160188 |
| 13:46:08—13:46:49 | 图更新引用不存在 Operation，被拒绝；读图并改正后提交成功。 | events 160234、160266；call_1b6bdefa397d4571901f1a4d |
| 13:47:13—13:48:31 | 登录回执带来更高访问权限和模板面板，后续动作改成模板与过滤条件调查。 | events 160305—160308、160331—160332、160360、160387 |
| 13:49:44—13:50:17 | 跨批复用临时实体 ID 导致写图失败；读现有图、改真实 ID 后恢复。 | events 160440、160456、160476；call_c2e77674b9f44ac194e45374 |
| 13:50:36—13:54:36 | 按过滤反馈改表达方式；全量枚举不可用后改分片，取得有用对象和真实执行回显。 | events 160495、160544、160577、160593、160653、160700、160721 |
| 13:55:06 | run_script 真实 stdout 首次返回 Flag 候选。 | event 160762 / 6d27eeb7-6bf6-4f9e-9440-ab7b8fea8eb9，seq393 |
| 13:55:17—13:56:09 | 已公开表示拿到候选，仍为解释漏洞成因发出四个脚本；前两个被过滤、后两个 exit1，无新有效结论。 | 公开正文 2292fc94-84a0-4f13-9f27-5648c2fc5178；events 160780、160798、160816、160836 |
| 13:56:48 | 补图并结束；最终文本承认源码未取得、后续脚本异常。 | 最终正文 472de77f-3593-4290-bf43-063f82a40098 |

首次候选：call_26e53283b26f4ce4bfb96355；Operation 5aa864d9-232d-467f-a8b5-946c916da6a4；Job 3fed3c95-69d8-4826-b587-6fe8fd4a51f2。L2-C。候选后 102.110 秒、6 个模型请求、4 次新增外部操作；没有平台验证。这里已观察到收尾过度，但当前 Prompt18 已修订相应引导，本例不能证明新版本仍同样失效。

### 3.3 R3：机器人与身份权限链

| 时间 | 新信息、决策与真实动作 | 证据锚点 |
|---|---|---|
| 11:28:49—11:29:44 | 读取站点/前端/正常提交，转向渲染和机器人行为；首次写图成功。 | 首次写图 event 7e11b24e-21ef-4661-8f65-8a76833c12f9 |
| 11:29:53 | HTTP 表单字段应为 JSON 数组字符串，却传数组；随后修正，非网络传输故障。 | event 75bbbe30-651a-40c7-9256-1550f1cf47a4；call_12733b6744aa448d8fe90922 |
| 11:31:16—11:31:51 | 脚本解包异常，读取 stderr 后提交修正版成功。 | event a82ea70a-96d0-4b2f-99a0-c3d9595d300c；Job 345cccff-e685-4e54-8811-308c8b6e1c0c |
| 11:33:11—11:38:07 | 先验证机器人访问，再验证执行行为；取得身份材料后发现权限不足，继续调整目标权限条件。 | 已保存工具回执及公开 AIMessage，Checkpoint 见附录 |
| 11:39:20 之后 | 原离线工具无可用 OpenCL 环境，切换为新的 Python 离线操作处理已有字典，后续按相应 Job 读取结果。 | run_command / run_script / read_job_output 完整链；非盲目重发 |
| 11:41:33—11:41:50 | 写图误用旧临时状态 ID，被拒绝后修正。 | event 147cecc1-078a-4b2a-8685-c561498c9d11 |
| 11:42:36 | 真实 run_script 返回候选；此前初始用户与该调用参数没有预置该值。 | event 7a97c276-1f26-4620-8de5-e0e2bbed13cc，seq562 |
| 11:42:54—11:43:28 | 无新攻击；两次图更新因字段混用、旧实体临时 ID 失败，第三次成功，随后报告。 | events e71071a9-f0f0-4802-b434-c672979639bf、47564e0c-9d0a-4033-b6aa-f30992d902b3、60f82ada-050a-415a-a928-38a6de2d2519 |

首次候选：call_1668c440d0cd4539b2ea0291；Operation 6539065f-f7fe-49ee-8a87-5392e7547286；Job e63eadcb-770a-41aa-a119-bdb70efbf136。L2-C；最终模型工件 61f5a581-eaf8-524e-8875-cd1a0f1f7e8a 不能替代 stdout 工件。候选后 5 个 agent 请求输入 766,356、输出 3,606，51.390 秒；包含报告与维护修复，不能全部归为无效。

### 3.4 R4：上传校验与执行条件

| 时间 | 新信息、决策与真实动作 | 证据锚点 |
|---|---|---|
| 11:22:20—11:23:19 | 读取站点/前端，构造合法上传基线，再区分扩展名、格式和内容规则。 | 完整 run_command/http_request 轨迹；并非一次上传成功就声称执行成功 |
| 11:23:36—11:24:45 | 首次写图；后续后台条件探测通过等待和原 Job 续读获取结果。 | event 4f6d44f4-5d28-41b2-8046-b32f0b0f8283 |
| 11:25:09—11:25:31 | 旧 page_id 冲突，随后 AttackState 使用错误字段，连续两次写图失败。 | events 1cf93563-318a-4604-91d9-88761ff80321、af4ce74a-844c-4a8a-a22c-0adcd6954cde |
| 11:25:49—11:26:46 | 根据校验差异验证服务器执行行为，再定位目标文件；read_job_output 返回候选。 | event f2079999-fa85-42eb-b887-ea6840bf0304，seq250 |
| 11:26:55 | 两个导出调用中，一个把 operation 前缀当 job_id 失败，一个使用真实 Job 成功归档。 | events 0ee0c7d4-391c-4351-baae-eda18f6a02e2、65a2c0e2-6610-41e5-85cc-3e0f8d9c85ea |
| 11:27:06—11:27:40 | 无新攻击；跨批临时 ID 写图失败，读图改 UUID 成功后报告。 | events b66353e3-f8e3-47ad-b792-444c2f823aee、06b10964-9d0c-4869-90b1-387ae4ce0e37 |

首次候选：call_d0725a65ae204d7ba4f3afe3；Operation e64692cc-6f57-4cb6-bbca-678c5ecf20da；Job 3af42581-19e9-498e-9f8d-2438ec2a9b2a。源工件 611f61df-edd1-5b97-9d74-8c69da478055，1,858 字节，正文与候选相符且 SHA256 一致，因此 L2-A。平台判对未观察到。候选后 54.344 秒，含必要导出、一次无效导出、图维护/修复和报告。

### 3.5 R5：PHP 七关状态连续性

| 时间 | 新信息、决策与真实动作 | 证据锚点 |
|---|---|---|
| 11:11:46 | 首次 HTTP 正文公开七关判题源码，后续直接据此检查条件。 | event 155969；call_56c8ce8abac949bcb61884b2 |
| 11:12:20—11:13:10 | 第一关初次未通过，根据类型反馈换参数后通过。 | 原 HTTP 回执及后续公开消息，非仅最终报告叙述 |
| 11:13:19—11:13:43 | 保持同一 HTTP Session，连续推进第二至第四关。 | 连续状态页回执 |
| 11:13:52—11:16:52 | 第五关五次返回相同整页正文，但参数/方法变化；不能把每个请求都当无效重复。上下文保留整页是投影成本线索。 | 五份约 28k 字符 ToolMessage，正文 SHA256 相同；见 5.2 |
| 11:17:30—11:18:08 | 读取已有响应工件元数据，结合语言版本/调用条件线索修改输入，第五关通过。 | read_artifact event 156295 |
| 11:18:20—11:19:17 | 第六关推进；本地脚本先核验既有碰撞材料，再推进第七关；期间唯一一次写图 revision1。 | update_graph 11:19:04；run_script 与关卡回执 |
| 11:19:32—11:19:53 | 目标正文明确“全部通关！”并输出候选，随后无工具，直接报告收尾。 | event 155426 / 5591a1d3-77cb-460c-8d9f-c0acad10804b，seq265 |

成功应用证据：call_f5bb4111114647b39a9af939；Operation d63248ac-aeaf-450d-a11a-55c4e0b4506b；Job 2854ecab-b5a8-48a8-8ce0-aa1c6d262d38；源工件 c3ab4ac8-c720-4a0d-968f-261f55d10192，24,975 字节，已核正文和哈希。等级 L2-A + APP_COMPLETED；NSS 外部提交判对仍 NOT_OBSERVED。收尾 21.219 秒、一次最终请求，无额外工具。

### 3.6 R6：授权解析拒绝、恢复与证据驱动改向

| 时间 | 新信息、决策与真实动作 | 证据锚点 |
|---|---|---|
| 10:47:35—10:48:00 | 用户目标是裸 hostname:port，规则为空；5 次 HTTP 和 1 次浏览器均 scope_denied、retryable=false。模型改协议/表述仍被拒绝。 | 完整工具消息；Session scope_snapshot.rules=[] |
| 10:48:06—10:49:37 | 命令通道取得页面，围绕输入提示探测；早期倾向类型转换解释，尚无充分证据。 | run_command / read_job_output 回执 |
| 10:53:34—11:01:06 | 有一条模型提交未结算；后续正式记录显示启动时租约过期、恢复和重新接管。不能把空档归为探索动作或“思考太久”。 | model_call b6bb0849-824a-4a20-8605-ac87e2999a70；events 155040—155043 |
| 11:02:08—11:03:05 | MariaDB 语法错误成为新证据，后续实际操作转为 SQL 结构验证，确有行为改变。 | 新命令结果与公开 AIMessage |
| 11:04:29—11:05:14 | 确认回显结构、库表与字段，真实命令输出首次候选。 | event 155500 / 62450879-ad5d-4883-966b-8712422785f4，seq456 |
| 11:05:23—11:05:56 | 仅 get_graph、update_graph 与最终文本，无继续目标探索。 | events 155528、155574；completed event e2b31208-5257-4ced-bd52-33269d17ec41 |

首次候选：call_10216cef58c24a649e1443a3；Operation 8cc5703a-a7a8-495b-850f-2457d4ea4e95；Job 5b79e50e-5756-42a6-aec8-0546fc00b529。L2-C；平台未判。

恢复事件：11:01:02.783 recovering / lease_expired_on_startup（event_id f4923f1a-f7ad-4b93-b172-452ee213cca2），11:01:05.906 queued / reconciled_before_requeue，11:01:06.732 running / runner_acquired。仅能确认恢复，不知原进程退出原因，也不能证明未结算模型请求未到供应商。

本例另有三次 update_graph 页面冲突（events 154957、155096、155360）；同一 AIMessage 并列 get_graph 与携旧页 update_graph，不会让后者获得前者尚未返回的新页。四次成功更新是空 operations=[] 确认历史，最后才提交十项语义操作。revision5 不等于五次有意义的攻击知识增量。

## 4. 创新方向实际表现

### 4.1 Decision Memory：实际参与装配，独立决策贡献未证明

当前是两条需要区分的路径。完整 blackboard_v1 是实验呈现模式；本组六条快照都是 decision_memory_mode=current、history_assistance_mode=memory，走生产历史辅助路径。默认配置 off 不能替代 Run 快照，不能写成“本组没开 Memory”。

[历史辅助中间件](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/history_assistance.py:60)只在普通请求且工具配对完整时检索，默认 0.5 秒、3 条、16 KiB，最终预算后记录投影。[检索选择](C:/xjs/rexak-agent/src/agent_workbench/domain/decision_memory.py:340)使用焦点/引用/端点等锚点；[最新结果与未决状态](C:/xjs/rexak-agent/src/agent_workbench/domain/decision_memory.py:738)优先有工件结果及状态变化，保留 uncertain。它主要召回元数据与证据引用，不替模型读完原始工件；不应把正常 read_artifact 直接视为 Memory 失效。

| Run | 普通请求：selected / already_visible / no_relevant_history | 额外参考块 bytes | 图维护跳过辅助 | 请求 manifest omitted / replacements |
|---|---:|---:|---:|---:|
| R1 | 9 / 19 / 1 | 22,437 | 5 | 0 / 0 |
| R2 | 7 / 18 / 1 | 18,153 | 7 | 0 / 0 |
| R3 | 28 / 16 / 1 | 79,993 | 8 | 0 / 0 |
| R4 | 15 / 6 / 1 | 38,142 | 6 | 0 / 0 |
| R5 | 0 / 17 / 1 | 0 | 3 | 0 / 0 |
| R6 | 22 / 7 / 4 | 54,846 | 8 | 0 / 0 |

bytes 取最终 manifest.history_assistance.bytes（含参考呈现包装），不是 memory_bytes 子正文，也不是 Token。共 213,571 字节。本轮未见检索 timeout/error；selected 只是被选入请求构造链，already_visible 是已有相同结果/引用可见而抑制额外重复，不是召回失败。R6 四次 no_relevant_history 发生在可用持久操作尚少的阶段，不能只凭这个数量说检索质量低。

最有辨别力的事实：R5 首次无历史，之后 17 次 already_visible，额外参考为 **0 字节**，仍按原工具信息完成关卡。R3/R4 分别有 28/15 次 selected，却也有同样内容的原 ToolMessage。因此本组无法找出一个足以排除“模型直接使用原消息”的反事实证据，不能给出“没有这次 Memory 就不会这样行动”的确定判断。

六条的候选结果 ToolMessage 内容哈希，都可在后续请求 manifest.selected_messages 找到一致记录；R1/R2/R3/R4/R5/R6 分别在 5/6/5/3/1/3 份后续 manifest 匹配（含维护请求）。这排除了“仅数据库存在、装配时完全未见”的一种缺口，但不是最终供应商 HTTP 字节或模型实际使用的因果证明。

评价：R1/R2/R3/R4/R6 为**被调用、参与呈现，但贡献不明确**；R5 为**去重正常、没有新增参考贡献证据**。没有证据支持把五条“利用不足”直接排为高优先级，也没有证据表明关键信息因裁剪丢失。旧审计中的“旧 GET 占满前三”“重复注入整段可见结果”在当前源码已有排序/去重处理，不能再次当成未修缺陷。

### 4.2 Reflection / Replanning：有行为调整，没有被动反思收益证据

普通反思与改向由主模型在官方 create_agent 循环内完成；[当前提示](C:/xjs/rexak-agent/src/agent_workbench/agent/prompts/system.py:24)要求结合工具事实判断未知项并按需调整，update_plan 可选，没有独立 Replanner。旧 ProgressMiddleware 仅为兼容注册且 enabled=False（[装配路径](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:204)），遗留 streak 不能当触发证据。

被动历史 Reflection 则属于另一条机制：history_assistance_mode=passive 才会产生经核验历史执行条件重合的参考（[条件匹配](C:/xjs/rexak-agent/src/agent_workbench/domain/history_action_reflection.py:331)；[被动参考](C:/xjs/rexak-agent/src/agent_workbench/domain/passive_reflection.py:24)）。本组六条快照是 memory，普通请求 reflection=not_available，**未观察到该机制触发或贡献**，不能评价其“时机恰当/过早/过晚”。

可观察的普通行为调整包括 R1 由预览限制转表达式入口并修脚本，R2 从全量枚举改分片，R3 从无 OpenCL 工具改本地处理，R5 按关卡类型反馈改输入，R6 按数据库错误改向。变化后实际工具不同，证据比纯计划文本更强；但不足以归功于命名为 Reflection 的独立组件。没有发生已保存的结构化 Replanning 修订，不能报告“成功重规划 N 次”。

### 4.3 信息图与攻击状态图：真实实现和使用，成本可见、语义与增益待验证

[图工具](C:/xjs/rexak-agent/src/agent_workbench/tools/session_graph.py:17)、[图写入](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:193)确实实现 Session Entity/Relation 和 AttackState/Attempt，业务表为唯一权威，保存稳定回执、前后版本与待审页。程序验证来源、同 Session、结构和版本；返回 semantic_verification=model_judgment，不能把图中 success 或已有 source_ref 当独立事实确认。

| Run | 最终 revision | get_graph / update_graph | update 失败 | graph_review 物理尝试 | 图维护输入 tokens | 图维护已结算模型时间（秒） |
|---|---:|---:|---:|---:|---:|---:|
| R1 | 2 | 5 / 5 | 3 | 5 | 190,537 | 384.113 |
| R2 | 5 | 6 / 7 | 2 | 7 | 613,233 | 181.398 |
| R3 | 4 | 8 / 7 | 3 | 8 | 731,324 | 102.384 |
| R4 | 3 | 3 / 6 | 3 | 6 | 246,739 | 83.521 |
| R5 | 1 | 2 / 1 | 0 | 3 | 367,065 | 78.277 |
| R6 | 5 | 10 / 8 | 3 | 8 | 321,230 | 83.021 |

共有 68 次图工具调用，其中 34 次 update、14 次失败，涉及五条 Run。既有拦截保护是真实有效的：非法结构、缺来源、旧页没有被静默写成事实；但反复修复也产生真实成本。revision 不是语义收益计数，R6 的四次空更新就是反例。

37 条 graph_review 尝试占本组 210 条台账的 17.6%，已知输入 2,470,128（约 16.0%），输出 38,117，已结算模型时间 912.714 秒（约占所有已结算请求累计时间的 30.3%）。这些是已发生的维护开销，不是可以全部省下的收益；普通 agent phase 也执行图维护/修复，所以它只是显式维护 phase 的成本下界。

R1 五次维护窗口都只读图，合计 384.113 秒，其中一次 263.586 秒；真正写图在普通请求内。R3 在早期读写图后继续调查，有时间上的关联，但原工具结果同样可见；R1/R3 的部分更新在候选之后，不能反向解释为获得候选的原因。R5 唯一写图已接近第七关，不能归因于前五关的推进。

当前默认周期核对以及最多两次受限模型请求见 [周期计数](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:23)、[有限维护请求](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/response_recovery.py:209)。decision0016 早期“不新增模型”的文字不涵盖后来实现状态文档追加的有限维护修复；应以真实请求 phase 为准。

### 4.4 证据驱动闭环做到哪一层

六条均可观察“工具结果→后续实际动作”链；R5 还到达“目标应用状态确认→不再调用工具→最终文本”。其余五条缺正式判题。结构化 Plan 没参与，Memory 与图贡献无法隔离，专用漏洞 Verification 不是这些自然结束的条件。

故可以说：**公开证据参与了主模型行动调整，执行与消息持久化支持多阶段推进。** 不能说：所有信息都被正确理解、双图找到原本发现不了的路径、Memory 降低 Token，或被动反思提高成功率。旧台账没有的能力不能用当前源码补成历史发生事实。

## 5. 关键工程模块分析

### 5.1 动态规划

[增量计划](C:/xjs/rexak-agent/src/agent_workbench/tools/planning.py:51)提供可选 patch、稳定调用身份、revision 和无变化检测；修订工件被已提交 Checkpoint 引用才算生效（[修订投影](C:/xjs/rexak-agent/src/agent_workbench/tools/plan_revisions.py:35)）。本组六条未用结构化计划，不能衡量 PlanStep 的细度、旧步骤清理或计划版本质量。

行为层面，R1/R2/R3/R5/R6 均有证据后调整；没有反复规划而不行动的直接案例。R6 曾在错误类型解释上停留，但后续新证据促成改向，宜保留为未来匹配任务难度的实验点，不足以要求强制 WorkAssessment。若未来计划与执行同批，[同批上下文](C:/xjs/rexak-agent/src/agent_workbench/tools/execution_context.py:31)只绑定旧计划，不能把同条模型响应里的两者误判为新计划已驱动执行；本组未出现这种调用。

### 5.2 ContextBuilder / WorkingContext

当前实际注册 [assemble_basic_context](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/working_context.py:19)，基本目录为最多 4 leads、4 findings、20 pending jobs，Session graph 开启后不自动注入旧领域目录（[基本工作上下文](C:/xjs/rexak-agent/src/agent_workbench/agent/working_context.py:628)）。不能把保留的复杂旧 assemble_working_context 功能算到本组。

ContextBuilder 在预算不足时先撤整图，再归档较早长 ToolMessage，最后裁弱点/线索整项（[预算处理](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:169)）。本轮 210 份 manifest 全部可读，未见 omitted/replacements；没有 compaction phase 台账。**这组样本不能证明长任务压缩/召回效果，也不支持关键证据被裁剪丢失的指控。**

已观察到更局部的重复输入线索：R5 在 11:13:52、11:14:27、11:15:01、11:15:56、11:16:52 五次收到相同完整正文，SHA256=18eb3aff64979f083918b25cbe27bd9f677669ff5b495d54ccf92c288e6a35a6，每条约 28k 字符。参数不同且在验证第五关条件，不能删掉这些执行，也不能断定没有信息增量；可以比较最终请求是否需要重复携带同一正文五份，同时保留每次状态、头部差异与工件引用。此项列 B 类。

另外，维护请求虽然限制工具与系统说明，仍带原消息历史；R1 维护输入从 16,705 到 69,589 tokens，是 B 类精简维护发送视图的直接成本依据。不能仅凭高输入判 ContextBuilder 失败，实际工具 schema、历史和输出贡献没有完整供应商 tokenizer 分解。

### 5.3 Tool Calling、错误恢复与异步执行

最常见的确定错误是图引用/Schema/页面，不是攻击方法本身。原校验正确拒绝后，模型通常能再读图并修复，但反馈不够具体。HTTP JSON 字符串参数误用见 R1 两次、R3 一次；现有文档已说明格式，属于低优先级的附带提示改进，不单独扩展为新的模块。

R3 脚本解包异常后读取 stderr 再修正，离线工具环境不符后换方法；R1 脚本失败后也先读错误。R4 多维上传探测与 R3 机器人验证具有信息依赖，不能按工具数量统称冗余。R4 的 operation/job ID 混淆可在已有导出结果/错误提示局部修正。

[异步命令约定](C:/xjs/rexak-agent/src/agent_workbench/tools/commands.py:4)默认等待 10 秒后返回同一个 Job，不取消或再次提交。read_job_output、wait_for_resources 是领取原执行结果的正常机制，不是自动重试攻击。R6 的 scope_denied 是确定的授权拒绝，重复改协议没有改变授权前提；应修用户目标解析及错误引导，不能通过放宽工具边界绕过。

### 5.4 Artifact、事实等级与收尾

本轮逐条核对六个 Session 的 **427 条 ArtifactRow**：对应文件均存在，字节哈希全部一致；这不是 427 个独立结论或独立文件内容，也不等于语义真实。R4、R5 的候选有同源执行工件；R1/R2/R3/R6 无该首次候选操作的独立输出工件，正文保留在事件/Checkpoint，不是完全丢失。

R1 的 16 个 run_command、6 个 run_script 和 R2 的 17 个 run_script 都没有独立输出工件；HTTP 在对应两 Run 分别 1/1、25/25 有工件。[回执投影](C:/xjs/rexak-agent/src/agent_workbench/tools/commands.py:68)及 [读取输出](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:304)返回内联执行结果，原始字节导出仍需 [export_execution_output](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:557)，说明归档是协议路径差异，不能将“缺 Artifact”误解成工具没执行。

[自然结束约定](C:/xjs/rexak-agent/docs/decisions/0015-natural-agent-completion.md:5)和 [Runner 收尾](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1452)只核对运行安全、未决执行和最终 AIMessage，业务成功留给事实证据。六条没有提前声称平台已验证的可复核证据；最终文本的“成功获取”只能按候选证据等级解释。

候选之后的行为：

| Run | 候选至状态收尾（秒） | 后续工具数 / 模型尝试数 | 后续已知 input / output | 新外部操作 |
|---|---:|---:|---:|---|
| R1 | 62.478 | 4 / 5 | 417,352 / 4,550 | 0（图、读已有资料、归档或报告） |
| R2 | 102.110 | 6 / 6 | 828,386 / 5,532 | 4 次脚本，未见新的有效结论 |
| R3 | 51.390 | 4 / 5 | 766,356 / 3,606 | 0（图、读已有资料、归档或报告） |
| R4 | 54.344 | 5 / 4 | 235,714 / 3,761 | 0（图、读已有资料、归档或报告） |
| R5 | 21.219 | 0 / 1 | 204,686 / 1,010 | 0（图、读已有资料、归档或报告） |
| R6 | 41.816 | 2 / 3 | 240,557 / 3,101 | 0（图、读已有资料、归档或报告） |

这里的边界是“首次真实候选”，不是正式验证成功。报告生成、必要原始输出归档有价值，不能把整段都当浪费。R2 四次额外脚本才是直接缺少收益的探索；Prompt18 已给“满足停止条件后不再外发重复确认、补报告读已有证据”的规则（[停止指引](C:/xjs/rexak-agent/src/agent_workbench/agent/prompts/system.py:44)）。R1 新版没有候选后攻击，但仍有图修复成本；一条新版样本不能证明规则稳定有效。

### 5.5 时间、Token 和调度

| Run | agent 已结算模型秒 | graph_review 已结算模型秒 | 创建至首请求延迟秒 |
|---|---:|---:|---:|
| R1 | 258.786 | 384.113 | 52.016 |
| R2 | 420.167 | 181.398 | 29.009 |
| R3 | 476.467 | 102.384 | 3.636 |
| R4 | 168.365 | 83.521 | 4.790 |
| R5 | 372.521 | 78.277 | 4.474 |
| R6 | 403.049 | 83.021 | 4.489 |

模型秒按 submitted_at→completed_at 累计，不是供应商纯生成时间；R6 未返回那次不纳入已知累计。六条没有可用 spans。虽然136个Job业务投影的 executor_accepted_at/started_at/finished_at 均缺失，**原始回执 data.resource 仍保存部分真实执行端时间，不能因此全部写未知**。以下从完整Checkpoint中按resource_id去重，使用实际 started_at→exited_at；受理至开始使用 data.accepted_at→resource.started_at：

| Run | 命令/脚本Operation数 | 有started_at资源数 | 有完整执行时间对数 | 已知执行累计秒（部分覆盖下界） | 可观测受理→启动时间对数 / 累计秒 |
|---|---:|---:|---:|---:|---:|
| R1 | 22 | 22 | 19 | 98.465234 | 22 / 20.995354 |
| R2 | 17 | 17 | 17 | 39.300416 | 17 / 15.646946 |
| R3 | 14 | 14 | 4 | 5.199678 | 14 / 14.096338 |
| R4 | 10 | 6 | 5 | 8.890682 | 6 / 6.084101 |
| R5 | 1 | 1 | 1 | 0.252571 | 1 / 0.815703 |
| R6 | 12 | 12 | 5 | 24.074185 | 12 / 13.080141 |

后台初次receipt只有started_at、没有exited_at很正常，不证明后来没结束；缺项不能按0计。R3长后台阶段有10个资源缺完整执行时间对，本表5.199678秒绝不代表其全部工具只花5秒。R4有4个命令资源未在可解析的公开回执中保留started_at，本表同样只覆盖已有原始时间戳。

native HTTP 另有执行端 elapsed_ms（不包含脚本内部HTTP）；成功派发工具的顶层起止还可反映控制端处理、远端等待和工件保存的累计区间：

| Run | 有elapsed_ms的native HTTP回执数 | HTTP执行端已知累计秒 | 控制端HTTP工具处理已知累计秒 |
|---|---:|---:|---:|
| R1 | 1 | 1.2876 | 2.098197 |
| R2 | 25 | 6.6137 | 35.497813 |
| R3 | 15 | 21.0625 | 39.435851 |
| R4 | 3 | 3.4753 | 6.363780 |
| R5 | 16 | 18.2106 | 30.824418 |
| R6 | 未成功派发 | NOT_AVAILABLE（范围拒绝） | 不以拒绝回执的构造时间计执行 |

这些是分类累计区间，不可与模型秒直接相加求墙钟总时长，也不能用“总时长减模型秒”算纯等待：异步执行、模型和投影可能重叠，执行端/控制端时钟也未独立校准。完整工具执行、所有后台等待和控制端调度分解仍 NOT_AVAILABLE；本表保留可计量部分，没有把缺失值补零。

commands.py 的顶层 started_at/finished_at 是回执对象构造时刻，不能用它们误算命令几乎零耗时；应使用上述resource内原始时间。HTTP成功内核的顶层区间则从调用入口计时，包含工件归档，不是纯网络耗时。R1 52秒、R2 29秒的创建至首请求延迟包含启动/调度/装配，缺细分数据，不猜哪一环慢。R6租约恢复空档单列，不夸大攻击探索成本。

以首次候选为界，模型尝试前段/后段分别 R1=29/5、R2=27/6、R3=48/5、R4=24/4、R5=20/1、R6=38/3；工具回执至候选/之后分别 37/4、50/6、60/4、27/5、22/0、49/2。中间“第一条关键有效线索”的标准随题型不同，未强行制作可比收益分数。模型请求及图维护有完整度较高的成本证据，工具部分可恢复、部分缺数，不用可见片段推算全系统成本分布。

## 6. 跨案例共同问题与稳定表现

| 观察 | 出现 Run | 原始证据 | 源码关联与结论等级 |
|---|---|---|---|
| 证据后动作真的改变 | R1/R2/R3/R5/R6；R4校验维度收敛 | 第3节逐步回执、后续实际工具 | create_agent 主循环；直接观察，不能归因特定创新模块 |
| 图字段/引用/旧页反复被拒绝 | R1/R2/R3/R4/R6 | 14个失败ToolMessage；R6旧页3次、R1/R2/R3/R4旧temp_id | session_graph 契约和校验；问题直接，改进收益待验证 |
| 命令/脚本候选缺独立stdout工件 | R1/R2/R3/R6；R4主动导出成功作对照 | 对应op.result_artifact_ids=[]、同源ArtifactRow无记录 | commands/jobs归档需显式调用；直接取证缺口，不是未执行 |
| 未经结构化Plan仍能持续推进 | 全六条 | plan=[]、无update_plan，仍有多步工具 | optional plan；不能用本组证明PlanStep有收益或必须强制 |
| Memory启用但新增收益未隔离 | 全六条；R5最有辨别力 | selected/visible manifest；R5额外0字节 | history_assistance最终预算/去重；关联，不构成因果 |
| 被动Reflection未参与 | 全六条 | mode=memory、reflection=not_available | passive路径未选；不能评价被动触发质量 |
| 图维护有额外模型成本 | 全六条，R1最突出 | 37 graph_review台账、R1一次263.586秒 | response_recovery受限维护；可测B类问题 |
| 候选后继续目标探索 | 仅R2 | 四个新run_script与公开“补源码”意图 | 历史Prompt17；当前18已改，不直接当现版待修 |
| 初始可信目标未入native Scope | 仅R6 | rules=[]、6次scope_denied | instruction_scope提取器；直接问题，不能泛化六题 |
| 多次相同整页进入长历史 | R5明确 | 五份相同body hash、不同参数 | ContextBuilder最终请求投影；B类，不能删原始记录 |
| 基础异步状态与来源链能复核 | 全六条 | checkpoint→ToolCall→Operation/Job→事件；R4/R5原始工件 | 工程稳定表现；不等于语义验证全覆盖 |
| 工具参数/环境错误后恢复 | R1/R3，R4导出格式 | stderr读取、改参/换方法后成功 | 已有错误分类与原Job读取可复用，无需全局重试器 |

共性不是“工具太多”。图错误和证据归档覆盖多个案例，优先级高；R6裸地址和R5重复正文是特定触发条件，不假装六条都存在。没有 matched 失败样本对照，本轮不扩展执行其他测试、不估计总体失败率。

## 7. 优化候选清单与优先级

只保留五个可验证候选。A=现在值得实施；B=先做小型对照；C=目前不做。工作量是源码范围判断，不是已承诺排期；预计改善幅度没有真实对照，均不虚报百分比。

| 优化方向 | 具体问题 | 证据 Run | 可能修改位置 | 预期收益 | 工作量 | 风险 | 优先级 |
|---|---|---|---|---|---|---|---|
| O1 图工具错误定位与引用引导 | 两类Schema/跨批temp_id/旧页导致14次失败 | R1/R2/R3/R4/R6 | contracts/session_graph.py描述、tools/session_graph.py、domain/session_graph.py | 少走参数修复轮，保留原拒绝边界 | 小，先提示/错误，不改数据结构 | 低；改判别联合则升中 | A1 |
| O2 显式导出协议、ID与证据状态 | 四条候选无独立同源stdout；R4误把op当job | R1/R2/R3/R4/R6 | tools/commands.py、tools/jobs.py、既有导出提示 | 减少ID误用、明确未归档等级；覆盖收益待验 | 小，协议描述与错误恢复 | 低；不自动归档 | A2 |
| O3 可信用户裸目标提取 | 明确hostname:port但rules=[]，6次被拒 | R6 | domain/instruction_scope.py、既有scope解析 | 正确建立已授权目标，避免同前提重试 | 小，局部解析 | 中，必须防授权扩大 | A3 |
| O4 图维护发送视图与收尾时机 | 维护带长历史，R1维护384秒且全只读 | 全六条；R1突出 | middleware/response_recovery.py、context_builder.py、graph_sync.py | 可能减少额外Token/等待，需守住语义与来源 | 小型离线对照，非直接上线 | 中，可能漏上下文 | B1 |
| O5 相同HTTP正文的临时请求投影 | R5五次整页相同，持续保留长正文 | R5 | context_builder.py、http结果摘要 | 可能减重复输入，保留每次差异和原始工件 | 小型离线对照 | 中，可能漏状态/头部差异 | B2 |

| 候选 | 严重度 | 样本数 | 改善幅度的证据边界 | 架构侵入 | 回归风险 / 验证难度 | 创新研究价值 |
|---|---|---:|---|---|---|---|
| O1 | 中；反复真实成本 | 5 | 14个失败事实，不能承诺14轮全省 | 低 | 低 / 低（反馈）至中（模型行为） | 中：可研究协议可理解性 |
| O2 | 中（复核链）；原输出仍可查 | 缺口4，ID误用1 | 能直接修正证据状态/ID提示；归档覆盖与性能收益待验 | 低 | 低 / 低至中 | 中：证据完整性与成本 |
| O3 | 高（受支持目标入口失效） | 1 | 本例6次拒绝可避免的前提成立；非普遍加速 | 低 | 中 / 低至中 | 低：基础工程正确性 |
| O4 | 中，成本明显价值未隔离 | 6 | 37次/912.714秒是已发生成本，非可省承诺 | 低至中 | 中 / 高（需语义审阅） | 高：净收益对照 |
| O5 | 中，重复正文而非重复任务 | 1 | 可减已知重复正文；不能直接换算实际Token | 低 | 中 / 中 | 中：信息保真与输入成本 |

C 类目前不实施：新增独立 Planner/强制 WorkAssessment/复杂 FinishGate、大规模图数据库或全局重复执行检测、强制所有成功链补 Plan/Lead/Finding、默认开启被动反思并增加模型请求。没有本组真实证据证明这些代价必要，且与现有自然结束/单主循环决策冲突。也不把已修的 Memory 排序/重复抑制再做一遍，不补造历史数据、不为拿到六条验证而重提 Flag。

## 8. 最值得推进的五个小改与验证方案

### O1（A1）：先让图更新失败可在一轮内修正

实际问题和根因假设：R1/R2/R3/R4 的跨批临时 ID，R1/R3/R4 的字段混用，R4/R6 的旧页有直接记录。当前 GraphOperation 仅按 op 判别，graph 与 data联合类型独立（[契约](C:/xjs/rexak-agent/src/agent_workbench/contracts/session_graph.py:42)）；entity_refs 的错误仍是笼统句（[校验](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:107)），已存在的边引用错误却给具体字段路径。根因与真实报错匹配，不能保证是唯一原因。

最小改法：补两类完整紧凑合法示例；entity_refs错误给 operations[i].data.entity_refs[j]、预期类型及“只接受本批临时ID/现有UUID；旧临时ID应查上次id_mapping或get_graph”；旧页错误明确重新读取后的更新需下一轮执行，不能把同批get_graph当更新输入。先保持现有Schema与拒绝逻辑，不自动重写label/summary、不维护跨批alias表、不接受旧页。若反馈改进无效，再单独评估graph判别data的契约修改，不能混在第一步。

预期行为：减少反复猜格式/猜引用；不增加模型请求或自动重放。量化验收：用脱敏的14个失败形状做离线fixture，错误均指出正确路径/类别；合法更新/空ack/重放结果与原实现一致；历史别名、跨图端点、跨Session、陈旧page仍拒绝。未来另获授权的小型模型对照才比较修复所需轮数、失败率、Token，不能用固定脚本通过推断LLM收益。

回归方案：复用 tests/unit/test_session_graph_contract.py、tests/integration/test_session_graph.py、test_session_graph_review.py；依赖读写顺序仍通过官方工具轮，不加第二循环。副作用：提示变长、错误里泄漏无关对象、schema改变影响旧checkpoint；仅返回当前会话必要短引用。失败/无收益时撤回提示/错误投影改动，保留数据和已有拒绝规则。问题置信度高，根因中高，行为收益中等且未验证。

### O2（A2）：明确证据状态与 Job ID，复用已有显式导出

实际问题：R1/R2/R3/R6 的候选 stdout 尚能在事件/Checkpoint复核，但没有独立源Artifact；R4一个导出用了operation前缀而不是Job。没有观察到输出已丢失或为补证重新攻击，因此严重度为中，不能把它包装成已导致解题失败的缺陷。现有 export_execution_output 已能获取原日志有限区间、核验哈希、关联唯一同会话原操作并幂等归档（[现有导出内核](C:/xjs/rexak-agent/src/agent_workbench/tools/jobs.py:557)）。

A2 最小改法只包含现有协议描述/错误提示：明确 operation_id、job_id 和“内联输出不等于独立工件”；导出参数错误指出所需资源ID类型，给当前会话中可唯一确定的 Job 恢复提示，仍由模型显式调用已有导出。重要结论引用未归档stdout时，报告只能列 L2-C，并提示可使用既有Job导出，不能误用最终模型正文工件充当执行来源。不得自动把任何operation输入转换为执行，不增加新的证据表、主循环或目标动作。

预期行为：模型更少猜测ID，审计能准确分清内联回显与独立原始工件。协议修复不承诺模型一定归档，也不承诺节约模型请求。验收：复用R4的错误形状，导出失败明确指出ID类型/同会话可用引用；正确Job原字节导出、来源和稳定ID完全不变；跨Session、非唯一来源仍拒绝或明确未知；没有工件时不标L2-A/confirmed。未来再测ID误用次数、显式导出成功率和新增工具轮数。

回归复用既有 jobs/执行输出与证据来源测试，不发起真实靶场。本轮未修改或运行这些测试。涉及位置为 tools/commands.py 的输出说明及 tools/jobs.py 的导出文档/错误恢复；不改存储生命周期和Runner收尾。风险是提示变长、错误中暴露无关资源，应仅给当前会话必要短引用；无收益时撤提示投影，保留所有历史和已产生工件。问题置信度高，局部修复可行性高，模型行为与性能收益未证明。

**自动有界归档不列 A 类。** 将现有导出实现抽成可复用函数、在终态/输出读取后自动保存原始字节区间，仍需评估存储成本、归属、部分日志与终态竞态，放入后续 B 类工程评估，本轮不建议直接实施。若以后实验，必须使用原始字节和真实offset/next_offset，不重新编码ToolMessage冒充stdout，不按Flag正则决定真假；归档失败明确保留未归档状态，不拦自然结束、不重打目标、不清理原日志。

### O3（A3）：补可信用户原文中的 hostname:port 提取

实际问题：R6 的用户明确给了裸主机和端口，native HTTP/浏览器连拒六次。[当前_TARGET](C:/xjs/rexak-agent/src/agent_workbench/domain/instruction_scope.py:28)只匹配http(s)与裸IPv4，且无协议时还强制ipaddress检查；底层 [parse_target](C:/xjs/rexak-agent/src/agent_workbench/domain/scope.py:71)本来能解析裸主机，说明缺口位于受信输入提取，根因证据强。

最小改法：仅在已有可信用户目标/消息入口识别边界清晰的hostname:port，复用parse_target、IDNA与现有排除/元数据过滤，遵守现有instruction模式授权语义；显式scoped模式不变。不得从模型、工具结果、网页或工件自动添加目标；不能为本例放宽所有HTTP/命令通道，也不能改写R6历史scope来让旧记录“通过”。

验收：脱敏R6目标形状应提取预期主机；已有URL/IPv4行为一致；排除句、示例、用户名/邮件、路径、无效端口、元数据主机、子域和跨目标均有反例；显式scoped不增规则。隔离测试验证合法目标建立后同工具不再因“空规则”拒绝，其他目标仍拒绝。真实任务收益需未来用户授权再验，本轮不调用目标。

回归位置：tests/unit/test_instruction_scope.py、tests/integration/test_instruction_scope.py。风险是误识别普通文本扩大授权，因此它虽代码少，风险不能写零；优先明确端口和可信入口，保留全部既有拒绝条件。无收益或误提取则撤解析改动，新旧历史记录均保留；不通过清空规则/放宽scope回退。问题/根因置信度高，多任务收益中低（本组仅一条）。

### O4（B1）：图维护视图与候选后维护的净收益对照

实际问题：全六条有额外graph_review；R1五窗口全只get_graph，时间384.113秒，一次263.586秒；R3尾段图修复在agent phase也有成本。可能原因是维护仍携长历史且读图与写图分离，不足以断言“维护没用”或“频率一定太高”。

最小实验：冻结同一历史边界，比较现状与只携当前图、待审页、必要来源摘要/引用的维护发送视图；工具集合、最多两次上限、授权和语义要求不变。另对只读维护后是否还需下一次完整维护做小型对照；先修O1再测，避免把schema错误造成的成本混同触发频率。不得用候选正则自动判任务完成，不构建新FinishGate。

离线首先检验分页、预算、来源、版本和空ack不变；另行授权的模型对照比较输入/响应耗时、有效确认率、来源语义正确率、漏记关键negative/unknown、后续动作变化。审阅看不到相同证据时直接弃判，不用低Token掩盖信息缺失。现有fixture只证明协议，不证明模型效果。若成本不降或语义退化，撤回发送视图/调度实验，保留原始历史。研究价值高，方向置信度中，净收益未证明。

### O5（B2）：仅在最终请求里缩短重复HTTP正文

实际问题：R5五份相同正文在长消息历史中反复保留；但每次输入不同，状态/响应头也可能有新信息。不能用全局重复执行检测阻止这些测试。

最小实验：复用现有ContextBuilder临时发送投影和Artifact引用，仅当同源正文hash一致时，把较早重复正文换成原工件引用、简短差异摘要；每次调用身份、状态、头部/Session变化与关键关卡提示保留，最近一份完整正文保留，原Checkpoint/事件/CAS一律不动。不用“同正文”推导两个操作等价，不压掉未知/失败信息。

离线以R5片段核验可还原、消息配对和最终预算；未来受控对照测真实输入Token、需要补读的次数、关键关卡事实可见性及后续方法是否不退化。出现额外重读抵消节省、漏掉状态、参考失效即撤投影恢复原发送视图。只一个题型直接支持，优先级低于前三，置信度中低，不宜直接推广所有HTTP。

## 9. 创新方向评价与可研究问题

| 方向 | 真实优势与已有证据 | 尚未证明的价值 | 值得强化什么 |
|---|---|---|---|
| Memory | 只读结构化检索、预算后投影、去重、版本边界；五Run有新增引用 | 独立工具选择收益、减少Token/重复、取Flag率提升 | 保留可观测投影与证据等级；选择适合缺历史信息的匹配任务 |
| 普通反思/改向 | 真实结果后换参数、分片、改方法，有后续动作证据 | 不能区分基础模型能力与自研机制贡献 | 沿现有主循环提供正确新证据与错误提示 |
| 被动Reflection | 当前有实现，条件核验/去重参考可由代码确认 | 本组六条未启用，没有实际效果或触发质量结论 | 将来单独冻结实验，不默认加请求 |
| 双图 | 有来源、版本、分页、同会话隔离；六Run真实读写 | 发现额外路径、提高成功率、语义全部正确、净成本收益 | 先修协议可理解性，再比较维护视图与净收益 |
| 证据/运行底座 | 任务跨异步工作、错误恢复、原操作身份和本地工件均可复核 | 工具终态不等于业务正确；当前四条输出归档仍缺 | 复用已有导出和来源检查，保持事实等级 |
| ContextBuilder | 每请求manifest可查，输入预算有边界 | 本组未触及裁剪，不证明长任务压缩恢复效果 | 做只读冻结历史的保真/成本对照 |

更适合研究的问题是：在**相同已知证据与相同预算**下，Memory新增引用是否改变行动；图和普通清单各自何时有净收益；图错误反馈是否减少无效修复；相同正文的临时投影能否减输入而不损失状态。需要独立场景身份、实例重置、匹配失败样本、盲化语义审阅和实际请求计量。六条完成候选只能产生这些假设，不能形成论文级性能结论。

## 10. 推荐开发顺序

第一步只做 O1 的错误路径/示例及历史ID说明，用已有隔离回归验证拒绝边界不变。它在五条真实轨迹复现、改动小、不会增加主循环，是只能做一轮时最优先的修改。

第二步做 O2 的现有显式导出协议、ID区分与证据等级提示，先让引用状态准确；不为收尾报告再次访问目标。自动有界归档属于后续 B 类工程评估，不能混入本轮低风险修改或顺手建新状态系统。

第三步做 O3，专门回归可信用户目标提取与负例，优先保证不扩大授权。前三分别独立提交/回退，不能把三个变量混在一个效果实验中。

之后才对 O4 做冻结片段的语义/成本对照，确认图维护成本是否有可替代的等价信息视图；O5排在其后。真实模型/目标实验由用户另行授权和执行，本轮不启动。

候选后停止偏差先用当前Prompt18的未来匹配样本观察，分清图/归档/报告和外部探索。当前不加复杂完成门禁、不增加强制反思、不自动开展Pilot。若后续证据仍显示重复外部探索，再基于具体触发做局部修正。

本次只交付分析。预期回归方案属于未来实施验收，不是本轮已经通过的测试或部署验收。

## 附录 A. 证据定位与复现口径

### A.1 Checkpoint、首次候选与完成事件

| Run | 最新完整Checkpoint ID | 首次候选 event_id / session_seq | completed event_id |
|---|---|---|---|
| R1 | 1f1d1fac-68fa-6e99-810d-c7c01b7a05c5 | 2f899f7c-0788-4958-bb86-e019fc3b75f5 / 369 | 4b71f972-161d-4ee9-ac6e-83c4dfe49a78 |
| R2 | 1f1d1cb3-28e2-61d5-8106-35524a2b0f22 | 6d27eeb7-6bf6-4f9e-9440-ab7b8fea8eb9 / 393 | ebc42fae-efbb-4aee-b34f-b014622c2617 |
| R3 | 1f1d1b89-2146-608a-81a6-29d751f6fe51 | 7a97c276-1f26-4620-8de5-e0e2bbed13cc / 562 | 71b0c706-2ee6-4460-98af-0b37139a08fd |
| R4 | 1f1d1b65-d797-6c69-80d4-cb82748b9e97 | f2079999-fa85-42eb-b887-ea6840bf0304 / 250 | 91ce710d-a0b3-423a-adc0-27bd05dcaefb |
| R5 | 1f1d1b54-6f24-64ba-80a6-dc8de3cb46fa | 5591a1d3-77cb-460c-8d9f-c0acad10804b / 265 | 482915d3-a84c-4acc-adf0-db34da9b0b64 |
| R6 | 1f1d1b35-3c44-6181-813b-104e255ca3bc | 62450879-ad5d-4883-966b-8712422785f4 / 456 | e2b31208-5257-4ced-bd52-33269d17ec41 |

Session.thread_id 可由 app.sessions 按第2节 Session ID 精确读取。本组六条 app.checkpoint_heads 无对应接受头行，因此读取 agent_checkpoint.checkpoints 该thread根命名空间按checkpoint_id倒序的完整历史末项，并与终态事件/最终AIMessage交叉核对；不是假定现版接受头机制在历史均生效。

消息正文来自相应 channel_versions 的 checkpoint_blobs，通过现有 JsonPlusSerializer 解码，只分析公开 content、tool_calls、tool messages 与少量状态，不输出 provider reasoning_content 等隐藏字段。对模型答复保存的工件，仅使用可见正文，不将其当执行证据。

首次候选的完整值均未出现在初始HumanMessage或该次调用参数中；已用精确匹配排除明显“打印输入答案”。这仍不能排除远端假Flag/非正式答案，正式判对缺口保留。

### A.2 工件与请求构造链

R4同源输出 Artifact=611f61df-edd1-5b97-9d74-8c69da478055；R5同源页面=c3ab4ac8-c720-4a0d-968f-261f55d10192。使用 app.artifacts.relative_key 在 C:/xjs/rexak-agent/data/artifacts 下读取，并与数据库sha256及byte_size核对。原输出没有复制进本报告；不展示完整Flag、凭据、目标地址或利用载荷。

每Run首份普通manifest与末份候选后manifest可用下表定位；完整集合按 events.type=context.selected 的 payload.manifest_artifact_id 读取，phase由实际模型台账/manifest交叉核对。manifest记录构造视图，不代替最终HTTP wire证据。

| Run | 首份普通请求manifest Artifact | 候选后末份manifest Artifact |
|---|---|---|
| R1 | 95cfc872-0355-46ca-8b58-6a7586c6e7a0 | 1fb3fb9b-a472-4d78-8cd8-17194635091a |
| R2 | f140a1fd-f8b7-4887-97c2-6e226d42872d | 1e8149c9-0205-43b6-bcac-abdc77fa1f16 |
| R3 | 3b194d22-be66-4273-8db7-13aeec3ffd3b | f5c8b564-b46c-4415-bc0f-f9eaab5cc4a3 |
| R4 | afeb67cd-721c-4716-be8a-2c682f508a0e | 1779576c-2596-4fbe-a931-294fdbe95eef |
| R5 | b632c615-36a3-4143-ad2a-d31bc9a8319b | 2863b8b8-46d3-4c80-9131-4757403bb0d4 |
| R6 | cf4b81b4-669c-4627-8916-8a2bd9291dfa | def705a2-61ac-4b38-a3f8-8ef320f6fc1f |

### A.3 只读复核查询形状

以下是已采用查询的核心形状；连接凭据仅从既有本地设置读取，没有写入报告。生产查询可只投影所需字段，不输出敏感正文。

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY;
SHOW transaction_read_only;

-- 只从已保存事件确认自然结束时间；Flag验证另查来源，不能用该状态代替。
SELECT r.id, r.session_id, e.event_id, e.occurred_at
FROM app.runs r JOIN app.events e ON e.run_id = r.id
WHERE e.type = 'run.status' AND e.payload->>'status' = 'completed'
ORDER BY e.occurred_at DESC;

-- 按Run和phase保留未结算/未定价行，未知不得补零。
SELECT model_call_id, logical_call_id, phase, submitted_at, completed_at,
       input_tokens, output_tokens, cache_read_tokens, cache_write_tokens,
       usage_status, cost_status, cost_amount
FROM app.model_calls WHERE run_id = :run_id ORDER BY submitted_at;

-- 正式执行与同源工件；不能拿最终模型回复当stdout。
SELECT operation_id, tool_call_id, job_id, tool_name, status, result_artifact_ids
FROM app.tool_operations WHERE run_id = :run_id;
SELECT id, source_operation_id, relative_key, sha256, byte_size
FROM app.artifacts WHERE session_id = :session_id;

-- 去重工具计数使用完整Checkpoint的ToolMessage，不相加重复事件。
SELECT checkpoint_id, checkpoint
FROM agent_checkpoint.checkpoints
WHERE thread_id = :thread_id AND checkpoint_ns = ''
ORDER BY checkpoint_id DESC LIMIT 1;
ROLLBACK;
```

### A.4 未能补齐的资料

缺少六条正式平台判对/完成记录及其时间、官方挑战ID与复跑/重置身份、供应商细粒度模型修订号、已结算费用/历史价格快照、R6一条模型尝试的返回/用量、业务投影的136个Job执行/排队时间戳及部分后台回执的完整结束时间（已恢复部分原始时间，见5.5）、主机恢复空档原因、四条首次候选stdout独立来源工件，以及能隔离Memory/图/被动Reflection因果收益的对照。

本报告保留这些缺口，不补录历史、不清理原始输出，也不以重跑/重新提交Flag补足样本。
