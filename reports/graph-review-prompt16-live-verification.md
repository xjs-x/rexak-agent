# Prompt 16 / 方案 B 最新 S2-045 真实运行验收

取证日期：2026-10-23；时间均为北京时间（UTC+8）。仅查询现存 PostgreSQL、Checkpoint、事件、ModelCall、Operation、Job 和 Artifact；未调用模型、访问目标、恢复任务或修改运行数据。主体快照取于 22:09:48，22:14:50 再查状态与图游标，结果未变。未重新运行模拟测试。

**A. 方案 B 是否完成一次有效核对？否。** 第五个有效工具轮次后触发了维护，发送两次 Provider 请求；两次均为 `disallowed_tool`，窗口耗尽，没有有效提交。

**B. page_id 确认是否真实成功？否。** 页面已提供，但没有调用 `update_graph`，`reviewed_seq=0`、`reviewed_rounds=0`。

**C. 图记录的来源和结果是否正确？无法验收。** 两张图均为空、revision=0，没有可检查的 outcome、State→State 或 source_refs；不能将“未写入错误记录”判成“图正确记录了结果”。

**D. Agent 能否正常生成、保存最终回复？可以。** 最终 AIMessage 无 ToolCall，已提交 Checkpoint，归档工件与其正文完全相同；但一个 unknown Job 使 Run 保持 `waiting_tool`，尚非 `completed`。

**E. 是否还有必要继续修改代码？现有证据未确认新的确定性代码缺陷，不能仅据本次模型两次选错工具继续改代码。** 请求限制、分类、一次修正、保留游标和最终归档均实际生效；真实写图和页面确认仍未通过。本次不能宣布双图闭环真实验收通过。建议停止同一 S2-045 的重复回归，转向多阶段授权任务的双图记忆价值验证，并把“有效写图、页面确认、非空图参与决策”作为尚待验证项。此建议不包含启动任务或恢复当前 unknown Job。

## 1. 样本与实际加载版本

| 项目 | 实际记录 |
|---|---|
| Run | `d676aef5-bbd9-4980-8132-9a990f9c2f76` |
| Session | `79151574-1c82-47cf-8802-f2d2baaa5eb1` |
| Thread | `session-abd1e696a3d14d85bb8c8b2eb6b74f0c` |
| 模型 | bailian / `deepseek-v4.1-flash`，temperature=1，max_retries=0 |
| Prompt | 两次运行激活均为 **16**；system_prompt_sha256=`ec6381f6650c3358bbc19db61d1461ad84f2003cbf00e679adcd945f3548f887` |
| 创建 / 最后状态更新 | 21:58:43.681 / 22:07:29.411 |
| 最终可见状态 | `waiting_tool`，completion_reason=NULL；22:14:50 复查一致 |
| 真实任务边界 | 本地授权目标，获得初始执行能力，完成无害身份确认及留证后停止进一步攻击并报告；目标地址及操作参数省略 |

这是按 Session 用户目标、Prompt 16、维护事件和最终回复关联确认的最新样本。之前两个 Prompt 16 候选 Run（`e30ae028-28c3-4109-9c54-946c21590377`、`3b42e83a-2da2-4db0-9a2e-0a7137d17ebf`）已取消，未与本 Run 混算。

本 Run 并非从头到尾同一加载实例：21:58:45 激活 fingerprint 为 `loaded-minimal-loop:937673f6e4f0689da105e9891810716fb150a82a`，首次请求 `cd804c80-7856-4b76-8c49-4c3fea7a2f47` 发生 `OpenAIConnectionError`，进入 recovering。用户于 22:03:41.546 提交 resume（Command `f60aff7b-f823-4d9d-ac39-fb63c528df35`）；22:03:43 激活为 `loaded-minimal-loop:9d4ef7fc6d99b1c123591ae5816df67d513e206d`，随后完成本次有效交互和维护。以上是加载入口与 Prompt 指纹，不等于整个进程全部字节码的证明；Git HEAD 不代替加载证据。

## 2. 第五轮维护：触发成功，提交失败

计数以已结算的主 Agent 工具轮次为准，不把初始连接失败、维护物理请求或最终无工具回答算进五轮。Checkpoint 与 round receipts 共记录 7 个有效工具轮次，8 条被接受的 AIMessage（7 个工具轮次 + 最终回复）。第五轮完成后开启唯一窗口 `review:5`；最终不足第十轮，未出现第二个窗口属于正常情况。

| 维护请求 | ModelCall ID | 请求时间 | 首次/修正响应类别 | 结果 |
|---|---|---|---|---|
| G1 | `3e06ec95-449a-4dd8-8bdc-6172985ffe1f` | 22:04:38.725—22:04:57.024 | `disallowed_tool`：http_request | 拦截，未执行 |
| G2（一次修正） | `e0f8398e-9036-400f-bca9-ec1a105063ff` | 22:04:57.134—22:05:38.598 | `disallowed_tool`：read_artifact、http_request | 仍失败，耗尽后返回普通主流程 |

准确类别是非白名单工具，**不是** no_tool_call、invalid_arguments 或 validation_failed。没有进入图工具校验，也没有 accepted_update。第二次确实发出，但没有修正成功。Session event seq **103、113** 的 `model.response_quality(scope=graph_review)` 与 `session_graph_receipts.request_id=review:5` 一致：attempts=2、status=closed、reason=exhausted、last_outcome=disallowed_tool、repair_pending=false。单窗口恰好两次请求，未超上限。

两个最终 Context Manifest 工件分别为 `eb4e18b5-0dd8-4784-937e-7c69f29f8fb6`、`d7e81cd6-fae3-45f2-8438-2e21f40627e7`，均记录 phase=graph_review、工具集合仅 `[get_graph, update_graph]`、contract version=2、expected_revision=0，并提供完整空双图与待核对页面。request_tools_sha256 均为 `f15e08ef04492e4f4d9523e88ed46f50e441341b296cc4d2e89bdf43cd5a8334`。维护请求已发出且有供应商 Usage，不能据此推导图调用成功。

三条被拒绝 ToolCall 为 `call_8c93b273a6904b0ab3042943`、`call_00e1ce0e8c124e568b8125cd`、`call_360c5bf256214e1996fb4718`：未成为 Checkpoint 中待执行调用，没有对应新 Operation。它们不计入已执行工具数。

【源码确认】[response_recovery.py:47](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/response_recovery.py:47) 负责上述分类；同文件约 232—298 行限制工具、提示一次格式修正、耗尽后恢复普通请求。这里的两次错误响应反映真实模型未遵守维护契约；仅凭记录无法确定其原因，不能推测隐藏推理或认定适配器缺陷。

## 3. 页面确认、图持久化与数据质量

页面 ID：`page:76e9561ba8aeafe297db057c0ac2f9b6a7f176b5`。

页面 receipt 记录 from_seq=0、through_seq=95、rounds=5、revision=0、presented=true、complete=true；两个 Manifest 均有该 page_id、through_seq=95、high_water_seq=95、remaining_events=0，含 9 项待核对外部 Operation 摘要及相关工具历史。页面明确允许空 operations，但确认仍必须实际提交 update_graph。

| 持久化指标 | 最终值 | 判定 |
|---|---:|---|
| InformationGraph nodes / edges | 0 / 0 | 无有效图内容提交 |
| AttackGraph nodes / edges | 0 / 0 | 无有效图内容提交 |
| revision | 0 | 没有图修订 |
| reviewed_seq / reviewed_rounds | 0 / 0 | 未错误确认失败页面 |
| completed_rounds | 7 | round receipts 与 Checkpoint 一致 |
| next_sync_round / missed_syncs | 10 / 1 | 一次维护未完成，下一周期在第十轮 |
| get_graph / update_graph 实际调用 | 0 / 0 | 无主动读取、无携带 page_id 的更新 |

失败后游标保持 0，页面 receipt 和历史仍在，没有“失败却推进游标”的证据。`closed/exhausted` 是维护窗口关闭，**不是**页面已确认。后续能够成功重取、更新和确认这些历史的真实模型路径，本次未验证。

两张图都没有节点、边、Attempt、outcome 或 source_refs：来源准确性及 State→State 正确性均为 **NOT_EXERCISED**。运行保存了外部操作来源 receipt，不等于这些来源已写进图。没有非空图供后续决策使用；“非空图减少重复探索”是 **NOT_OBSERVED**，不能用最终报告或模型输出代替图记忆效果。

五项结果应分别判定：维护请求发出 **PASS**；图工具成功 **NOT_EXERCISED**；有效图数据持久化 **未实现于本 Run**；页面确认 **FAIL**；非空图参与决策 **NOT_EXERCISED**。

## 4. 最终回复、unknown Job 与停止行为

22:06:36—22:06:38 最后一批外部操作包含执行能力验证及对照。关键 Operation `e39cd512-96b9-46f0-9029-195b29d6f473` → Job `4fca4132-6f5f-4db0-99f8-c181a7d3f41a` → 元数据工件 `9675b464-4ac0-4080-9514-20af767eb3da`，存在实际身份输出；对照 Operation `a72ccb73-1e57-4af7-af9b-a125f23d8d23` 的工件 `8de92bcc-5bbb-4fcf-9bc6-16da33a30fac` 无同样标记。此处只核对既有证据，不输出命令或请求参数；执行身份也不证明宿主机权限。

之后主模型仅调用两次 read_artifact 核查证据，随后直接给出最终回复，未新增外部 Operation。因而在**最后一次有实证的目标达成之后**，未观察到继续无关外部测试；先前 unknown 请求是否已在远端达成目标属于 NOT_AVAILABLE，不能用它提前确定成功时间。

最终 ModelCall `41d3c930-c32a-4be7-b7db-c76481236788` 于 22:07:29.236 完成，Checkpoint 最后消息 `lc_run--01a16916-2b6b-7de1-93ef-89d62ca81799` 为 AIMessage，tool_calls/invalid_tool_calls 均为空，pending checkpoint writes=0。归档工件 `259244e0-2ae8-5d3c-b717-08ea1c3f9651` 可用、未截断、protected=true，3390 字节，SHA256=`ece885238031e8fe107fda5dfb1a3219b90ae167fcbcf4858c562f5aad177fc7`，正文与最终 Checkpoint 消息完全相等；Run 的 completion_result 两个指针也指向对应工件和 ModelCall。event seq 206 记录 final_response_saved。

唯一未决 Job：`ecfdb41e-628a-4ba3-97ab-d3f17c61eeeb`，Operation `a9bf75c2-23da-4699-8163-38bfbb29af1c`，ToolCall `call_7affceabaa80474b82f60211`，22:04:32 起为 unknown，无结果工件。后续 get_job 查询仍为 unknown。seq 207 明确说明“最终回复已保存；未决执行仍需核对”，pending_jobs 正是该 Job，open_wait_sets=[]；seq 208 保持 waiting_tool。

因此：**模型自然结束及最终归档已验证；Run completed 未发生；阻碍 completed 的直接记录是 unknown Job，不是图维护失败。** 不将 unknown 擅改为失败/成功，也不自动重放。其远端真实执行结果和根因均为 NOT_AVAILABLE。Run 仍留有最初连接失败的 stop_reason，不能把该旧字段当作当前 waiting_tool 的直接原因。

【源码确认】[runner.py:1453](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1453) 所在收尾路径先归档最终回复，再检查 pending Job；有未决工作返回 waiting_tool。[runner.py:1497](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1497) 起的归档逻辑与上述事件、工件指针一致。仅核查这条必要路径，未重新审计底层框架。

## 5. 调用与成本

| 指标 | 主 Agent | graph_review 新增 | 合计 |
|---|---:|---:|---:|
| ModelCall 物理尝试登记 | 9（8 成功 + 1 连接失败） | 2（有响应，均被拒绝） | 11 |
| logical_call_id 去重 | 9 | 2 | 11 |
| 已返回 Usage 的请求 | 8 | 2 | 10 |
| Provider input_tokens | 223,732 | 45,958 | 269,690 |
| Provider output_tokens | 11,714 | 5,655 | 17,369 |
| Provider reasoning_tokens | 8,741 | 5,017 | 13,758 |
| Provider cache_read_tokens | 6,144 | 0 | 6,144 |

以上 Token 为供应商返回值的**已知小计**。初次连接失败 Usage=unknown，不能填零，也不能断言已知小计涵盖其潜在费用；11 次是程序可观察的物理尝试，不能证明失败那一次到达供应商，10 次有供应商响应可以确认。reasoning_tokens 为输出中的附属统计，未再加到 output_tokens。实际货币成本 **NOT_AVAILABLE**：成功记录 cost_status=unpriced，失败为 unknown。

主流程 Checkpoint 接受 **16** 个工具调用并收到 16 条 ToolMessage：11 HTTP 外部操作，另 5 次为 session_info、get_job、list_jobs、两次 read_artifact。外部 Operation/Job 共 11，10 succeeded、1 unknown。维护拒绝的 3 条调用不计入执行量。

graph_review 为本次新增 **2** 次物理请求，消耗 input 45,958 / output 5,655；分别占已知输入约 **17.0%**、输出约 **32.6%**，并未形成有效图提交。窗口总历时约 **60.1 秒**，两次 Provider 等待合计约 **59.8 秒**。

维护 Manifest 的输入估算分别为 25,353、25,450（utf8_bytes_div_3_plus_message_overhead_v1），工具 Schema 组件各约 2,700；系统组件 5,990 / 6,087，消息组件各 13,453，provider_return_fields 各 3,170，protocol 各 40。这些是程序估算，不能与 Provider 实际输入相加，Schema 组件也不能当作精确账单或全部上下文增量。缺乏相同请求去除维护的对照，纯“双图净增 Token” **NOT_AVAILABLE**。

创建到最后状态更新约 **525.7 秒**，其中包含初次失败后等待用户 resume；恢复后的首个模型请求至最后状态更新约 **225.8 秒**。Run 未 completed，完整生命周期结束耗时仍为 **NOT_AVAILABLE**。

## 6. 验收结论与未验证边界

【实际验证】Prompt 16 的维护响应分类可辨认，格式修正实际发送一次，单窗口两次上限生效；非白名单调用被拦截，失败未错误确认页面；维护失败没有成为新的自然结束门禁；即使存在 unknown Job，最终回复仍成功归档。

【实际验证失败】唯一维护窗口 0 次有效 update_graph、0 次页面确认，图仍为空。相较修复报告中的历史问题，本次已能准确定位“非白名单调用 → 一次修正仍失败”，但没有真实证据证明 Prompt 16 已改善写图成功率或双图决策价值。

【源码确认与模拟证据边界】参考 [修复报告](C:/xjs/rexak-agent/reports/graph-review-live-issues-fix-2026-10-23.md) 中的测试结果只证明当时模拟覆盖；本次不把代码存在、旧测试通过等同于真实模型维护成功。

【证据不足】模型在仅提供图工具时仍返回其他工具的原因；unknown Job 的远端终态及根因；非空图来源/outcome 正确性、页面确认后游标推进、跨阶段召回及减少重复探索，均不能从本 Run 得出成功结论。

**当前结论：没有新增且已证实需要立即修改代码的工程缺陷；也没有获得方案 B 有效核对通过的证据。可进入用户主持的多阶段授权任务作验证性实验，不能宣称双图生产能力已验收完成。建议停止 S2-045 重复回归，下一类实验关注真实有效写图、确认及非空图对后续行动的可观察价值。当前 unknown 状态必须保留为未决事实，本次未作恢复或清理。**
