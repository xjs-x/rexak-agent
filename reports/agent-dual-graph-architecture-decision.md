# rexak-agent 双图记忆：根因分析与架构决策

调查日期：2026-10-23（UTC+8）。对象：`C:\xjs\rexak-agent`。以实际代码和可复现证据为准。

## 1. 核心结论

当前是**维护任务设计、上下文投影、模型与工具协议之间的组合瓶颈**，尚不能定性为模型能力不足或 Provider 漏传工具。已确认：周期提醒未可靠转化为维护；方案 B 仍携带主任务历史，未强制指定函数；语义正确性不由持久化保证；尚无非空图改善后续探索的真实样本。本轮离线捕获证明当前绑定可正确缩为两项图工具，框架也确实会解析 Schema 外的工具名，再由业务白名单拒绝；历史真实 wire 仍缺失。

**主推荐选择 4：暂停扩张维护机制，先做低成本重放实验。** 若记忆有价值，优先选择 3：正常工具调用维护、每轮有限记忆投影、按需读取。只有证明专门维护不可替代且协议可靠，才考虑精简上下文下的选择 2。不要继续仅靠 Prompt 和重试优化现有 B。保留双图存储与安全边界，但其独特决策收益尚未证明。unknown Job 独立处理，不改写其真实含义。

## 2. 根因假设与证据

### 2.1 证据口径与版本

- **历史报告证据**：下文真实 Run 结论来自指定的七份工程/验收报告，本轮没有重新读取生产数据库、Checkpoint 或原始工件。引用报告中的 Run/ModelCall ID 便于追溯，不冒称本轮实时运行状态。
- **CODE**：本轮直接读取当前工作区、锁文件与已安装依赖源码得到的结论。
- **MOCK**：本轮仅内存运行的 HTTP MockTransport 检查；不加载凭据、不连数据库、不运行工具、不调用真实模型。模型类是实际适配器，返回值是人工构造的协议数据。
- **推断**：机制合理但尚未完成干预实验。缺证标 `NOT_AVAILABLE`；未测试的能力标 `NOT_EXERCISED`。

当前 HEAD 为 `856da2e6ae6a3049ab4d2452bc22ab1d6b649f75`，存在既有未提交双图代码。HEAD 不能标识本次实际读取的代码，也不能替代历史进程指纹。当前安装版本与锁文件相符：LangChain 1.4.3、langchain-core 1.6.7、langchain-openai 1.6.7、LangGraph 1.2.14、OpenAI Python 3.26.1。本轮没有启动 Runner 或做部署验收。

本轮磁盘关键文件 SHA256（用于区分未提交版本，不代表历史进程已加载）：

| 文件 | SHA256 |
|---|---|
| response_recovery.py | `c4a68d3e02f3207dda2752a0e992c23adbd951e680fdaa83c8a6b6ad91acef38` |
| context_builder.py | `9dd9caea21dd73bdfdf75619b47766f508b2b5e7dce0dc2a7767cbd5d6ebd03d` |
| graph_sync.py | `4b1d8d1a70b0edd60d84aefbb822967b9898de32419931e26801a949ec66126c` |
| openai_compatible.py | `fe41c12ffcaa47a1c0e8cac8b4bf1b89210901c50d911f672291cbf449cfb3ae` |

### 2.2 修复前后，失败发生在哪一层

| 阶段及历史 Run | 已变化的工程事实 | 仍未得到的结果 |
|---|---|---|
| 初始 A，`bed16c39-2607-4d90-9911-2d616c290f52` | M6/M11 收到提示；M11 写入 revision=1，并确认历史 | negative 借用了不相关成功来源；unknown 覆盖不足；写图后只有最终回答 |
| 摘要优化后的 A，`cef3a7fc-5b6b-4921-9204-10837ed39567` | Operation 归集与来源定位改善；四次提醒送达 | 四次未更新；M23 Entity/State 混用被整批拒绝；旧分页使最新执行摘要进不来；最终为用户暂停 |
| B / Prompt 15，`d5225261-56ff-4ab3-a993-44b234534dce` | 维护请求发出、额度关闭；普通 A9 成功写双图 | 维护 G1 没有被接受；旧日志不能恢复准确拒绝类别；A9 无 page_id；unknown 描述仍有过度因果推断 |
| B / Prompt 16，`d676aef5-bbd9-4980-8132-9a990f9c2f76` | 两次维护准确记录为 disallowed_tool；修正、拦截、退回主流程及最终归档生效 | 没有进入图校验/提交；revision=0、reviewed_seq=0；没有非空图后续决策 |

来源：[初始工程复盘](C:/xjs/rexak-agent/reports/s2-045-dual-graph-engineering-review-2026-10-23.md)、[摘要修复后复盘](C:/xjs/rexak-agent/reports/s2-045-postfix-run-review-2026-10-23.md)、[旧根因调查](C:/xjs/rexak-agent/reports/dual-graph-sync-root-cause-review-2026-10-23.md)、[B 实现](C:/xjs/rexak-agent/reports/dual-graph-bounded-sync-implementation-2026-10-23.md)、[B 首次真实验收](C:/xjs/rexak-agent/reports/s2-045-bounded-review-live-test-2026-10-23.md)、[Prompt 16 修复](C:/xjs/rexak-agent/reports/graph-review-live-issues-fix-2026-10-23.md)、[Prompt 16 真实验收](C:/xjs/rexak-agent/reports/graph-review-prompt16-live-verification.md)。

这不是“同一个 bug 连续修不好”：分页、字段解释、响应分类、最终归档等工程问题已有变化；真正持续存在的是**没有可靠完成语义维护，更没有证明维护对后续决策有净收益**。不同 Run 的工具路径、Prompt、人工控制、网络结果不同，不构成有效成功率 A/B。

### 2.3 假设表

| 假设 | 支持证据 | 反对证据 / 限制 | 还缺什么 | 如何低成本验证 | 置信度 |
|---|---|---|---|---|---|
| H1 请求构造：实际发送普通工具 | 历史未保存最终 HTTP 请求，Manifest 早于绑定和序列化 | 当前代码逐请求绑定；本轮真实适配器 Mock 捕获只有两项图工具，Schema 哈希与报告吻合 | 历史或新受控调用的边界元数据；当时完整运行配置 | 完整 middleware fixture 接 MockTransport；真实重放时只记录 wire 工具名/哈希及选项 | 当前确定性绑定泄漏不获支持；历史仍未排除 |
| H2 上下文目标竞争：旧任务与工具历史牵引输出 | CODE 保留主 System、objective、plan、focus、完整请求消息及回传字段；报告两次维护消息组件未缩减 | 相似历史下普通调用能更新图；存在上下文不等于它造成了错误 | 同模型、同资料、同工具的上下文干预 | 完整历史与独立精简请求投影配对重放 | 机制高可信；对本次错误的因果归因中等 |
| H3 模型/Provider 协议遵循不稳定 | 历史有解析后的越界工具名；当前未指定函数；兼容接口不等于强制约束 | 真实 wire 缺失；普通阶段存在成功图调用；官方支持范围受版本影响 | 请求边界与原生响应名称一致性；准确端点、模型快照、思考配置 | 短上下文基准；同请求直接 SDK 与适配器对照；条件性增加另一模型 | 待验证，不能归为“模型太弱” |
| H4 middleware/解析/派发理解不一致 | Manifest 与 wire 分层；静态 ToolNode 注册全工具；维护阶段另有白名单 | 当前工具筛选/官方绑定一致；Mock 非流式和分片解析保留原名称，未观察改名或缓存串用 | 完整生产装配的离线贯穿、历史 raw response 元数据 | 对齐 request.tools、bind_tools、HTTP tools、原生响应、AIMessage 五处 | 尚无确定的解析/工具泄漏缺陷 |
| H5 输入材料不足以支持语义维护 | 元数据含状态、来源、有限用途，可能没有结果正文；维护不能调用 read_artifact/read_job_output | 完整历史可能仍含所需正文；不是所有样本都缺信息 | 每个预期图事实是否在维护输入中有充分依据 | 人工标注可判定事实；缺证样本要求保留未知，不强迫空确认 | 设计风险高；具体样本须逐项标注 |
| H6 维护/消费架构与评价任务错位 | 无成功的非空图后续探索样本；普通轮默认只见版本/提示；短任务结束前才写图 | 不证明图在真正长任务中无用 | 压缩后召回、跨实体关联、重复动作与成本对照 | 同信息量的清单、图、无附加记忆三组决策 | 评价缺口已确认；图无价值尚未证明 |

四个主要假设可以同时成立。H1/H4 优先由工程证据排查，H2/H3 需要干预和实际 Provider 数据；不应拿某一个解释包办所有历史失败。

## 3. 八个问题的逐项技术分析

### 3.1 为什么会调用未提供的工具

#### 调用链与真实约束位置

| 层级 | 当前机制与源码 | 对问题的含义 |
|---|---|---|
| 注册 | [factory.py:121](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:121)、[factory.py:242](C:/xjs/rexak-agent/src/agent_workbench/agent/factory.py:242)：先构造未预绑定工具的 ChatModel，再向 create_agent 注册工具 | ToolNode 拥有全工具，不表示每次模型请求都得到全工具 |
| 维护筛选 | [response_recovery.py:231](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/response_recovery.py:231)：筛选 get_graph/update_graph；247 行 override tools，tool_choice=None | **限制候选 Schema，但没有强制调用 update_graph** |
| 上下文装配 | [context_builder.py:74](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/context_builder.py:74)、114、259、282 行：保留历史、计算工具 Manifest，最后只 override system_message/messages | 未发现重新加入普通工具的路径；Manifest 是此层观测，不是网络报文 |
| 观测与额度 | [model_observer.py:46](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/model_observer.py:46)、[invocation.py:48](C:/xjs/rexak-agent/src/agent_workbench/models/invocation.py:48)：闭包 handler(request)，登记 phase、额度及 Manifest 后 call() | invoke_attempt 不接收独立 tools 参数，也不做最终序列化；不能称其已审计 wire |
| 官方动态绑定 | [已安装 factory.py:1350](C:/xjs/rexak-agent/.venv/Lib/site-packages/langchain/agents/factory.py:1350)、1483、1551 行：final_tools=list(request.tools)，每次 bind_tools，再 ainvoke | 此装配未设置 response_format，没有结构化工具自动扩入；模型绑定不是只在启动时发生一次 |
| OpenAI 兼容序列化 | [provider.py:142](C:/xjs/rexak-agent/src/agent_workbench/models/provider.py:142)、[openai_compatible.py:36](C:/xjs/rexak-agent/src/agent_workbench/models/openai_compatible.py:36)、[SDK base.py:2494](C:/xjs/rexak-agent/.venv/Lib/site-packages/langchain_openai/chat_models/base.py:2494) | Chat Completions；SDK 重试关闭；None 不写 tool_choice；没有显式 strict；适配器只补回传字段，不补工具 |
| 最接近发送的位置 | [SDK base.py:2146](C:/xjs/rexak-agent/.venv/Lib/site-packages/langchain_openai/chat_models/base.py:2146)：_get_request_payload → async_client.create(**payload)；非流式在 _agenerate | _get_request_payload 仍在 OpenAI SDK 之前，**httpx.Request.content** 才是客户端出站 JSON 边界；两者都不能证明服务端内部未重写 |
| 响应处理 | [SDK base.py:222](C:/xjs/rexak-agent/.venv/Lib/site-packages/langchain_openai/chat_models/base.py:222) 解析 ToolCall；[_review_response:47](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/response_recovery.py:47) 校验名称；[tool_dispatch.py:95](C:/xjs/rexak-agent/src/agent_workbench/agent/middleware/tool_dispatch.py:95) 再防御 | 通用解析器解析 JSON/name，不保证 name 属于此次工具集合；拒绝发生于接收后 |

**工具列表不是客户端解码器的枚举硬约束。** 模型可以在非严格生成中输出历史中出现过的名称；框架会把它解析成结构合法的 ToolCall。它是否违反 Provider 承诺，必须依据实际发送的 tools/tool_choice、准确模型版本和该端点协议判断。`tool_choice=None` 不等于允许越界工具，也不等于 Provider 已实施硬约束。

本次最新历史事件只能严格读作：**_review_response 看到了不在维护白名单中的、适配器解析后的名称**。由于原生响应和出站报文未完整配对，尚不能越级写成“已经抓包证明百炼忽略仅有的两项工具”。报告中的两个 ModelCall 为 `3e06ec95-449a-4dd8-8bdc-6172985ffe1f`、`e0f8398e-9036-400f-bca9-ec1a105063ff`；对应 Context Artifact 为 `eb4e18b5-0dd8-4784-937e-7c69f29f8fb6`、`d7e81cd6-fae3-45f2-8438-2e21f40627e7`。

#### 本轮零外部请求检查

实际运行 6 次本地 Mock HTTP 交换：同一模型对象全工具→图工具→全工具；官方 create_agent 加最小筛选 middleware；一次 astream 接口检查；再显式 streaming=True 验证真实 SSE 分片路径。前五次出站均为非流式——显式 streaming=False 会使 astream 回退，不能把 API 名称当作流式覆盖。最后一次已断言 stream=true。

报告完成后又独立执行第 6.6 节复现脚本，1 次 Mock 交换通过；本轮合计 7 次 Mock 交换、0 次外部模型请求。没有运行生产数据库集成套件。

观测结果：

- 图请求只含 get_graph/update_graph，tool_choice 字段缺席；图 Schema SHA256 为 `f15e08ef04492e4f4d9523e88ed46f50e441341b296cc4d2e89bdf43cd5a8334`，与最新报告 Manifest 一致。
- 限制 tools 后，人工历史中的普通工具名和合成 reasoning_content 字段仍在 messages；重新绑定普通工具后集合正常恢复。
- Mock 故意返回 http_request，非流式解析和 SSE 名称分片拼接都保留此名称；_review_response 返回 disallowed_tool。最小 create_agent 测试在包装层截住响应，没有执行该工具。
- **证明范围**：当前官方绑定/适配器能正确缩工具；解析器不会自动消除 Schema 外名称。**不证明范围**：生产完整 middleware、数据库恢复、历史运行 wire、真实 Provider 遵循率。最小 wrapper 不能替代 ResponseRecovery+ContextBuilder+Observer 的全链路验收。

既有 [test_session_graph_review.py:646](C:/xjs/rexak-agent/tests/integration/test_session_graph_review.py:646) 的 bind_tools 是脚本模型替身；[test_session_graph_contract.py:17](C:/xjs/rexak-agent/tests/unit/test_session_graph_contract.py:17) 直接调用解析函数；[test_request_budget.py:96](C:/xjs/rexak-agent/tests/integration/test_request_budget.py:96) 有实际 MockTransport，但使用 Xiaomi、普通工具及部分 middleware。它们各有价值，尚不能组合宣称“百炼维护请求全过程已实测”。

#### 尚未解决的协议不对称

当前允许 get_graph，但 [review_ready:434](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:434) 在已用一次请求、没有 repair_pending、也没有结构失败时关闭窗口。第一轮只有 get_graph 被标为 read_graph；下一轮即使额度还剩一次，也不会获得维护模式下的正常“读后更新”请求。它可以回普通流程后再更新，但维护两工具并不构成完整的读写流程。

这是**代码可推导的可用性限制，不是 Prompt 16 两次 disallowed_tool 的已证实原因**。若未来保留 B，最小修复点是允许同窗口 read_graph 后在剩余额度内一次更新；可证伪测试为 get_graph→携带新 page_id 的 update_graph，断言仅两次维护请求、游标提交、自然结束不受阻。本次不实施，也不因发现此点转而扩大 B。

最终判断：H1/H4 的当前静态绑定问题证据较弱；H2 与 Provider 非严格工具生成的组合更值得检验。保留两层白名单，既不能取消拦截，也不能把越界响应偷偷转成普通外部操作。

### 3.2 方案 B 的上下文设计是否有错

**共享主循环不要求共享完整请求上下文。** create_agent 提供的是执行与状态机权威；一次模型调用可使用它的只读投影，Checkpoint 不必被裁掉或复制成第二套可写状态。

已有 CODE 显示维护阶段同时得到：原 System Prompt、用户阶段目标、未完计划、焦点、后台任务提示、全部 request.messages、外部 Skill 上下文以及供应商回传字段。维护前缀追加在原 System 之后，不能据其出现就认定旧目标已被隔离。请求仍可能包含“用 get_job 查询”“用 read_artifact 取归档正文”等普通操作建议。最新样本没有发生正文归档替换，因此不能把替换提示指认为该次 read_artifact 的已证实诱因。

主任务要求继续行动，维护要求停止外部行动、只整理已有资料；两种目标与历史示范同处一请求，这是明确的输入设计张力。**它有解释力，但没有配对实验就不是已证明的注意力/推理因果机制。** 不读取隐藏推理来补这个证据缺口。

建议实验中的精简投影包含：本次唯一职责、当前完整双图及 revision、连续待核对 Operation 页、必要的已观察证据摘录和来源 ID、当前有效用户约束/停止及取消边界、允许的输出契约。剔除继续探索的任务驱动段落、旧 ToolCall/ToolMessage 与无关 Skill。必要目标仅作判断记录价值的背景数据，不继续发出攻击指令。

**精简不是只给状态码与 ID。** 若行动语义/结果只在旧正文中，删历史会降低判断质量。程序可以按既有 Operation 关联提取有界、脱敏的可见结果和来源，不得根据 succeeded 自动生成 success。确实缺信息时输出“无法判定/暂缓”，不能为了 page_id 成功率强迫模型提交空更新并把“未看懂”伪装成“没有值得记录的变化”。当前空 operations 仅确认已核对页，并不保证所有重要事实已记录。

风险最低的生产接缝（仅在实验支持后）：ResponseRecovery 决定请求用途与额度；**ContextBuilder 按 graph_review_scope 构造统一的 phase 投影，并基于同一最终对象预算、记 Manifest、呈现页**；Observer 与真实绑定保持原顺序。不要在 Observer 后另换消息而让 Manifest 失真，不要用 before_model 删除主 Checkpoint 历史来实现维护模式。

消息配对有两种合法情形：

1. 第一次维护是新的 System+Human 数据请求，没有保留旧 assistant ToolCall，因此不需要伪造旧 ToolMessage，也没有旧 reasoning_content 回传链。原 Checkpoint 原封不动。
2. 若维护先读图或需要工具结构修正，第二次投影保留**本窗口**已接受的真实 AIMessage、它的必要供应商字段以及所有匹配 ToolMessage；不能只剩一条孤立 tool 消息。合法维护调用仍经官方工具节点；被拒绝响应不塞成待执行消息。

DeepSeek 直连当前文档要求带 tools 的后续请求完整回传已有 reasoning_content；但直连规则不能直接冒充百炼规则。百炼当前适配器确实逐条原样回传该字段。故不能在保留旧 assistant 消息时只删字段；采用新的请求投影可避免携带旧协议链，是否被准确百炼版本接受仍需受控验证。参考 [DeepSeek Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode/)。

最终判断：完整主历史不是维护正确性的必要条件。独立精简投影值得先实验，但“更短”不自动等于“信息充分”，也不保证工具遵循改善。

### 3.3 ToolCall、结构化输出与按需维护，选哪一种

为避免名称混淆：历史“方案 B”指周期有界 ToolCall 维护；下表“设计 B”指用户提出的结构化输出替代协议。

| 设计 | 真正减少的失败点 | 未解决的失败点 | 当前证据与判断 |
|---|---|---|---|
| A：专门维护 ToolCall | 可复用官方 Tools、ToolMessage 和现有幂等提交；精简上下文后可少受主任务干扰 | 要求选择工具、组装参数、判断语义、正确引用、确认页面；可返回正文/错工具 | 真实普通调用成功过，维护未证明可靠；不值得先继续加提示或额度 |
| B：结构化输出 patch | 若协议可靠，可去掉“要不要选工具、选哪个”的决策；程序仍只提交模型提出的语义 | JSON 可解析不等于 Schema 合法、来源支持或判断完整；还需提交身份/恢复边界 | 是有条件备选，**不能预先声称更可靠**；先做独立协议实验 |
| C：正常工具维护+轻量增量记忆 | 不强迫模型临时切换任务，不增加固定维护请求；重要记忆直接进入后续决策 | 自愿写图可能遗漏；需要读取投影确保未入图执行事实仍可见 | 最适合作为验证记忆价值后的默认候选；不是简单回退到旧 A |

关键区别：C 的可用性不能再依赖“模型必须主动 get_graph 才想起来有图”。它应自动给一个有限相关记忆视图；原始执行事实由已有台账投影提供，图是模型语义层。两者各有权威，不新增并行可写记忆库。

若采用结构化输出，建议对象至少包括 expected_revision、page_id、operations、review_disposition（例如 completed/insufficient_evidence）。`has_changes` 若存在须与 operations 一致，否则它只是多一个矛盾来源。程序校验后调用现有领域 update_graph，不能直接写表。对于 insufficient_evidence 不确认页；对“已审阅但无有意义变化”才允许空确认。此项为未来设计，不是当前已存在字段。

不要直接给主 create_agent 全局挂 response_format：框架可能把它作为整个 Agent 的终结结构，或自动选择 ToolStrategy，后者又回到函数调用。可在已有有界 wrapper 内消费维护结构结果，再恢复正常 handler；仍复用 invoke_attempt、控制检查和领域事务，不创建第二 Agent。若选择直接调用独立结构化 Runnable，则要补齐同样观测/预算/控制接缝，工程成本更高，不能叫“只改一个参数”。

结构化提交的稳定身份应锚定已接受的维护 ModelCall/窗口及内容摘要；落库成功而返回前崩溃时，从同一回执恢复，不能生成新提交 ID 重复建节点。原模型结构响应是提议，图领域记录是提交权威。不要伪造模型没有发出的 update_graph ToolCall。

最终判断：**当前选 4 先验证；可行默认方向选 C。** 只有自动写入带来的收益大于调用成本，且准确端点已验证支持所选输出协议，才选精简投影的 B。局部强制 update_graph 是 A 的一个低成本对照臂，不应未经验证直接部署，更不能在普通主请求上全局 required。

### 3.4 是否需要每五轮强制维护

没有报告提供“5”优于 2/10、事件触发或按需策略的实验依据。它是工程默认值。有效工具轮也不是稳定工作量：一轮可以只有查询，另一轮可含多个外部 Operation，一个脚本 Operation 内又可能包含多次实际检查。

**写入、呈现、实际使用是三个不同机制。** 持久化成功不保证下一轮注入；注入不保证影响决策；模型引用一个 ID 也不保证它避免了重复。

[graph_sync.py:89](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:89) 普通非到期轮默认返回 revision、轮数、reviewed_seq、sync_due 和 get_graph 提示，不提供关键图内容；[settings.py:30](C:/xjs/rexak-agent/src/agent_workbench/config/settings.py:30) 的 graph_inject_every_round 默认 false。写入历史也许暂时留在 Messages，但压缩后并非稳定读取契约。模型需要先记得去查图，才能借图防遗忘，这是目前消费路径的弱点。

| 策略 | 可靠性与认知负担 | Token 与自主性 | 判断 |
|---|---|---|---|
| 每五轮全量图+专门维护 | 保证维护机会，不保证正确提交；反复切换职责 | 固定新增请求且随历史增大；打断主决策 | 暂不作为默认研发方向 |
| 每轮全量图 | 最容易看见，但会挤占预算和注意力 | 图增长后重复输入昂贵；现有 24,000 字符页预算会溢出 | 不建议仅打开开关作为最终方案 |
| 每轮有限相关记忆+增量事实 | 关键状态/失败条件直接可见；可能漏选相关项 | 无固定额外模型请求；仍有输入成本 | 推荐验证的消费策略 |
| 纯按需 get_graph | 程序最简；容易不读或读得太晚 | 成本取决于查询；自主性高 | 作为补充，不宜独自承担防遗忘 |
| 事件/压缩/阶段触发 | 更接近记忆需求，触发规则也可能失准 | 有望降低无效维护；需测而非假定 | 先用既有可观测信号，避免另造语义判定器 |

候选触发可用未见过的执行结果数量、已记录来源 revision 变化、上下文即将压缩、显式阶段切换；“重要证据”由模型显式记录或人工标注，程序不把所有成功状态都当作突破。unknown→明确状态的变化可进入增量资料，unknown 持续不变不应每轮触发维护。

图若直到终局才写，对当前 Session 的探索价值接近未被使用；它可能帮助报告、后续恢复或审计，但这些是另一种收益，不能冒充减少重复探索。

最新历史报告中两次维护合计输入 45,958、输出 5,655 Token、约 60 秒，零有效提交。输出中 reasoning_tokens 已包含在 output_tokens 内，不另相加；货币成本 unpriced。这个单样本足以证明发生了实际成本，不能估计普遍失败率。来源：[Prompt 16 真实验收](C:/xjs/rexak-agent/reports/graph-review-prompt16-live-verification.md)。

最终判断：当前确实更重视写图/确认协议，缺少“非空图在关键决策前可见且有用”的实验。应先解决评价与消费，再决定要不要主动周期维护。

### 3.5 S2-045 是否已不适合主要评价

**是，对长期记忆价值而言已经不适合做主要评价环境。** 此处指现有“获得初始能力、确认后立即停止”的任务设计，不是否认该环境作为功能或安全边界冒烟样本的用途。

这些 Run 缺少长期记忆必要的条件：历史被压缩或被干扰后，需要再找旧事实；已有失败约束决定后续路线；同实体多次出现而要求身份一致；新证据改变过去假设但不能倒推旧 unknown 已成功。成功写图大多发生在结束前，根本没有给图影响未来行动的机会。

评价必须拆开四层：

1. **协议**：出站集合、输出合法性、是否调用/提交、失败分类；用 Mock 与短真实请求，不跑靶场。
2. **语义**：来源是否支持关系/结果，重要事实召回、无依据断言、unknown 混淆；用脱敏历史和人工答案集。结构合法只能作为第一道检查。
3. **使用**：给定人工校对的非空记忆，在相同压缩历史下观察下一行动；先排除写图质量混杂。
4. **净收益**：多步模拟中的重复动作、阶段推进、证据质量与全部 Token/延时，包含记忆生产成本；优于无记忆还不够，须与同信息量简单清单比较。

现有 [test_nonempty_graph_and_source_restore_after_actual_compaction](C:/xjs/rexak-agent/tests/integration/test_session_graph_review.py:150) 可以验证工程上可恢复来源，脚本模型预置的行为不能证明真实模型利用了图。详细请求安排见第 6 节。

### 3.6 当前模型与 temperature=1

不能从模型名、参数量、公开基准或两次错误推断它不适合。现有普通请求已证明它至少能构造一次合法双图；这又不能证明它能稳定完成来源对齐、遗忘防护和多轮修订。

**官方文档核对（2026-10-23 查阅，均非本轮服务调用证据）：**

| 项目 | 能确认的文档内容 | 本项目不能直接外推的结论 |
|---|---|---|
| 百炼模型页 | 基础别名支持 Function Calling/结构化输出；同页 `deepseek-v4.1-flash-1017` 明确列 JSON Object，以及 Chat Completions 的 auto/none/required/指定函数 | 不能证明历史别名当时路由到 1017，不能证明具体端点已硬约束名称；需冻结版本/地域/模式。见[百炼模型页](https://help.aliyun.com/zh/model-studio/deepseek-v4-1-flash) |
| 百炼结构化输出页 | JSON Object 与 JSON Schema 分开；DeepSeek-1017 列入前者，后者列出的模型不包括它 | “支持结构化输出”不能变成严格 Schema 保证；没有核实本模型 json_schema 能力。见[结构化输出](https://help.aliyun.com/zh/model-studio/qwen-structured-output) |
| 百炼 DeepSeek API | 表中 v4.1-flash 与 1017 默认 temperature=1、top_p=1；提供思考模式及推理强度配置 | 默认值表不能证明 temperature 在所有思考配置实际生效；本轮未验证服务端采样。见[DeepSeek API](https://help.aliyun.com/zh/model-studio/deepseek-api) |
| DeepSeek 直连 | 当前思考模式文档说 temperature 被忽略；直连 Chat Completions 对思考模式的 required/指定工具另有限制 | 与百炼快照页的能力范围不同，不能照搬直连限制来断言百炼不支持。见[Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode/)、[Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/) |

当前代码的 provider_extra 主要是协议/资料标记，build_chat_model 并未把它一概作为 Provider 参数发送；不能从 profile 的字段存在推导思考设置已传出。真实样本有 reasoning token 使用量，仍须在下一次边界记录中捕获具体选项及返回 model 标识。

从采样机制看，降低有效 temperature 会把概率更集中到高概率候选；若高概率答案正是错误的普通工具，反而会稳定犯错。它不能修复错误绑定、信息缺失、无约束函数名或语义证据不足。故温度是**后续单变量实验项**，不是优先根因解释。若该端点忽略它，根本不应花预算做“低温更稳”的对比。

探索与维护可以有不同输出额度、思考强度或温度，但要将有效配置按 ModelCall 留痕，不偷偷突破 Run 固定绑定的可追溯性。先固定现状做上下文对照；再在已确认生效的配置上测试采样差异。另一模型只在干净上下文仍失败时做小样本对照；同 Provider 换模型主要比较模型行为，跨 Provider 换模型同时改变服务栈，不能独立归因。

经济判断使用“完成相同后续任务的总成本/延时”，不是“更强模型每百万 Token 更贵/更便宜”。若图相对简单清单没有优势，就没有依据为它采购更强的维护模型。

最终判断：当前模型的稳定维护能力 **NOT_EXERCISED（受控基准层面）**；不存在已核实的、恰好解释本次越界工具的特定已知缺陷。先做小型工具遵循诊断，不先换模型。

### 3.7 unknown Job 与记忆维护的关系

unknown 表示执行结果/副作用无法确认，是合理的安全状态。响应传输中断不等于目标没有执行；不得自动重放或改成 failed 来完成 Run。

必须分开四件事：操作是否派发、执行是否完成、预期测试效果是否得到证据、模型是否已经提交最终回答。Operation succeeded 只能支持执行层事实；Attempt negative 需要“在明确条件下未观察预期结果”的证据；Job unknown 通常只能支持该次结果未知，即便另一独立 Operation 后来成功。一个已知执行完成的操作，其安全效果也可能仍 unknown。

当前摘要已有 certainty、operation_status、job_state；Attempt 只有一个 outcome，执行不确定与效果不确定容易被压成同一个词。已有 Prompt 16 和工具说明提醒这种区别；无需立即再加状态枚举。先让语义评价检查模型是否在 action/source_refs 中保留“哪一次、什么条件、哪种未知”，证明现有表达不够再改协议。

来源：[graph_sync.py:250](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:250)、[contracts/session_graph.py:40](C:/xjs/rexak-agent/src/agent_workbench/contracts/session_graph.py:40)、[tools/session_graph.py:50](C:/xjs/rexak-agent/src/agent_workbench/tools/session_graph.py:50)。

unknown 不应阻止记忆写入，可作为有价值的未知尝试；核对页面不是核销执行，页确认也不得改变 Job。后续同 Job 的可靠新回执可以更新记忆；另一请求成功不是它的新回执。同步时机只需对真正变化的来源产生增量，无需等所有 Job 终态后才允许图更新。

[runner.py:1417](C:/xjs/rexak-agent/src/agent_workbench/runtime/runner.py:1417) 先识别官方 END 并归档回答，再检查未决执行；[runtime/jobs.py:67](C:/xjs/rexak-agent/src/agent_workbench/runtime/jobs.py:67) 将 unknown 保留为未决。因此模型结束与回答保存已部分解耦，Run.completed 仍表示执行层也能收束。最新报告证明前者成功、后者 waiting_tool；它不是图 Gate。

两个旧 Job 的 RemoteProtocolError 已由旧修复报告记录；最新 Run 的独立 unknown Job 不能仅凭同类现象就认定同一网络根因。目标/代理/传输原因本轮 `NOT_AVAILABLE`。

**独立结论**：继续保留未知状态、不可自动重放和最终回答归档；可单独改进“回答已完成、仍有不确定执行”的可见性、最后一次核对和处置入口。是否占用调度容量需另有证据，不在本次扩大生命周期系统。改图提示不能补回缺失响应，改 completed 也不能解决执行不确定性。

### 3.8 复杂度是否超过已证明收益

**就已证明收益而言，是：维护层的复杂度已经走在效果证据之前。** 但不能把所有复杂度都视为多余；来源合法性、事务、稳定身份和控制边界对任何持久化设计都必要。

| 替代表示 | 能提供的能力 | 相对双图缺少什么 | 成本/风险 |
|---|---|---|---|
| Session 事件/Operation 清单 | 确定的发生事实、来源、执行状态、已有用途与可读摘录 | 不自动表达多来源的语义关系、前提和能力变化 | 可从权威台账投影，无额外维护模型；若另用模型摘要则也有语义失真 |
| 简单持久工作条目 | 关键事实、失败条件、待核对点，支持来源引用 | 关系/实体身份较弱，复杂路径需模型自行组织 | Schema 更轻；不要未经收益验证另建一份同样可写的长期记忆 |
| 双图按重要事件或按需写 | 明确 Entity/State 身份、关系及尝试路径、多来源、自环和结果区分 | 不保证覆盖完整；仍需召回和冲突处理 | 保留潜在独特性，减少固定维护；必须与简单清单同信息量比较 |
| 当前周期 B | 增加维护机会、持久页确认、有限失败恢复 | 并未自动获得上述任何认知收益 | 成本已实际发生，语义和后续使用尚未过关 |

图的独特价值候选是**跨实体关联、能力前提与状态转移、同一实体身份的持续修订**；减少重复这一个目标通常清单也可能做到。当前 get_graph 返回整张 JSON，读取路径未实现图遍历或相关子图检索引擎；不能将“有节点和边”宣传成已经提供图推理能力。复杂查询可能由模型完成，但那是待测能力。

另有长期规模风险：graph_context 每次进入都会读取 Session 的全部 Operation/Job、核对来源指纹；准备页时再关联工件/资源，逐个候选事件重新序列化含全图的页面。全图本身超过 graph_context_chars=24,000 后，缩小事件页也不能解决 overflow；get_graph 仍返回完整图，不自动提供有界相关子图。修订回执保存 before/after 全图，存储量随图大小与修订次数增长。这些是源码可见增长方式，**不是本轮已测性能故障，也不是当前空图失败原因**。来源：[graph_sync.py:45](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:45)、[graph_sync.py:320](C:/xjs/rexak-agent/src/agent_workbench/domain/graph_sync.py:320)、[session_graph.py:254](C:/xjs/rexak-agent/src/agent_workbench/domain/session_graph.py:254)。

长期记忆设计若在图真正变大时停止呈现，说明“当前小样本写成功”还远非目标验收。先用人工非空图与同事实清单测试核心收益，再决定是否值得做相关子图投影；不要现在同时开展检索、压缩、新 Agent 和新状态系统。

## 4. 架构方案决策表

| 方向 | 可靠性 | 工程复杂度 | Token/调用成本 | 自然结束 | Checkpoint/恢复 | 自主性 | 可验证性 |
|---|---|---|---|---|---|---|---|
| 1 继续优化现 B | 确定的是有界调度/拒绝，提交语义仍不确定 | 已有机制多；投影和读后写需验证 | 每窗口最多两次额外请求，完整历史昂贵 | 正常请求仍可 END；结束前可能多付维护延时 | 现有回执控制可靠边界值得保留；改投影须配对 | 固定打断较多 | 能做，但别再用完整靶场混测 |
| 2 周期结构化输出 | 可消除选工具失败；严格 Schema 依端点，JSON Object 不保证结构 | 需结果消费、稳定提交及恢复桥接 | 仍有额外请求；精简投影可降低输入，幅度待测 | 维护结果不能被误当最终主回答 | 领域提交和模型结果必须有幂等关联 | 仍由程序安排维护 | 短脱敏 fixture 可测；当前无稳定性证据 |
| 3 正常调用+轻量记忆 | 不保证写全；通过自动事实/图投影降低“完全不可见”风险 | 最小读取投影，不新增主循环；召回范围需验证 | 无固定维护请求，查询/写入和每轮输入仍有成本 | 最接近官方自然 END | 保留图领域权威、原消息、幂等工具路径 | 高 | 同上下文、同事实三组最容易比较 |
| **4 暂停扩张，先实验** | 不宣称解决生产质量；减少盲目改动 | 当前仅报告，后续复用现有 fixture | 小批受控模型请求，分阶段止损 | 不改变现有 END | 不动历史、库和恢复结构 | 不额外干预运行 | **当前信息收益最高** |

排名：**4 → 若收益成立则 3 → 若专门维护有额外净收益则 2**。选择 1 只保留为诊断对照臂，不是当前主研发方向。这里没有承诺任何精确更新成功率或节省比例。

## 5. 推荐方案及最小边界

### 5.1 现在做什么

暂停继续强化方案 B 的生产改动，保留代码和历史作为对照。下一轮只建设一个脱敏离线重放入口及出站协议元数据捕获，先回答“发了什么、为什么这类上下文失败、记忆是否改变后续行动”。本次没有实施该实验入口或修改配置。

如果后续用户选择试验运行时禁用独立维护，可使用已有 `WORKBENCH_GRAPH_BOUNDED_REVIEW=false`；它只退回 A，**不会自动实现轻量增量记忆，也不完全禁用周期全图提醒**。不要把 `session_graph_enabled=false` 用作纯“无图对照”：它还会切回 legacy_memory 目录/工具，造成额外混杂。既有活动 Run 的配置和历史不要热改；在新隔离 fixture/新实验配置中处理。

### 5.2 有收益后，只走一条最小实现路径

优先给正常主请求添加有限记忆投影，而不是继续把维护固定插到每五轮。最小涉及 WorkingContext/ContextBuilder 的只读呈现、graph_sync 的事实页投影拆分与相关测试；正常 get_graph/update_graph 保留。先用稳定 ID、当前关注实体/来源、最近变化做简单选择，必要时提供可查询引用，不引入新 Planner/Reflection Agent/长期向量状态系统。

保持不变：官方 create_agent、Checkpoint 主历史、Operation/Job/Artifact、Scope、ToolDispatch、暂停取消/租约、Runner 自然 END 与最终归档、图领域存储与来源校验、稳定调用身份和事务。领域记忆权威为 app.session_graphs；不是把业务图再复制进 Checkpoint 当第二权威。依据当前 [decision 0016](C:/xjs/rexak-agent/docs/decisions/0016-session-dual-graph.md)。

只在对照证明“自主更新遗漏导致实际后续损失，而专门维护能以可接受成本补救”时，进入结构化输出备选；先核实 JSON Object/Schema/指定函数的真实能力，再决定协议。两工具维护不应继续被视为唯一正统做法。

### 5.3 保留、暂缓与已解决项

| 分类 | 结论 |
|---|---|
| 已确认的问题 | 可选维护可被长期忽略；B 请求仍继承完整主上下文；没有 Provider 级指定函数要求；解析器不校验当前名称集合；来源合法≠语义支持；默认消费没有关键图摘要；价值评价不足 |
| 尚待验证的假设 | 完整历史导致越界工具；真实 Provider 忽略 Schema；特定模型不适合维护；低温能改善；结构化输出比工具更可靠；图优于同事实清单 |
| 已有修复，不应继续重复修 | 先筛执行事件再 limit；明确 State 端点与错误反馈；持久 page_id/连续确认；维护分类与有界格式修正；最终回答先保存再等待 unknown。代码/旧测试支持，不能无限外推真实质量 |
| 值得保留的复杂度 | Session 隔离、来源与可读性检查、revision 冲突、原子提交、稳定身份、控制 fencing、原始执行和工件权威、外部操作白名单 |
| 有条件保留 | page_id/reviewed_seq 仅服务“已展示连续页确认”；若保留该语义就保留安全检查，不把它升级为完整记忆证明；不因停用周期请求清空旧回执 |
| 可暂缓/实验禁用 | 固定五轮的独立模型请求、额外格式修正研发、周期全图强制呈现、围绕空确认成功率的优化；通过隔离实验配置做，不破坏活动状态 |
| 程序不能保证的模型边界 | 哪些尝试值得记、来源是否足够支持因果、是否泛化过度、图是否影响未来选择。可降低输入歧义与观测错误，不能用事务或多次重试证明语义正确 |

主要失败风险是精简投影丢掉决定性证据、相关记忆选择漏项、自愿写图持续遗漏，以及模型已能从现有消息/摘要完成任务而图没有增益。若人工正确图都不能在专门需要回忆的 fixture 上优于等信息量清单，停止复杂图维护研发；若人工图有效但模型写图损害效果，定位语义生产，不迁怒检索层；若两种记忆都无益，先验证任务是否真的需要记忆。

## 6. 下一次实验：一次脱敏重放，分开协议与记忆价值

以下真实模型实验**仅为方案，本轮未执行**。不要恢复历史 Run，也不要让任何模型输出连接到真实 Executor。

### 6.1 环境与输入

复用现有 ScriptedChatModel、MockTransport、create_agent fixture、上下文预算与图领域校验测试。集成层只用独立临时测试库/工件目录，不能绑定生产数据库；本轮的 Mock 检查连临时库也未使用。

从现有历史导出脱敏 Operation、可见 ToolMessage 摘录、来源关系和主请求轮廓，冻结为只读 fixture。地址、凭据、请求载荷、攻击参数、隐藏推理不进入 fixture；用合成字段验证 reasoning_content 的传递。脱敏后的内容并非原始 Provider 请求，报告为“行为重放对照”，不冒称字节级历史重现。原始数据留在原权威位置。

构造两个确定性长任务场景，每个有 12—20 条既有步骤但**无需调用模型生成这些历史**：

- 场景一：同一条件下路线 A 已得到可靠 negative；路线 B 因缺前提 blocked；后来新证据只解除 B 的前提；另有操作 U 的传输 unknown。下一步应利用 B 的新条件或核对其证据，不能无理由重做 A 或追认 U 成功。
- 场景二：多个名称指向同一实体，某能力只属于其中一个执行环境；早期关系被后续证据修订。压缩历史后，下一步必须恢复实体身份及能力适用条件，不能把一个环境的能力扩展到另一个。

使用中性的合成工具，如读取记录/执行模拟检查/查询模拟作业；无需真实漏洞细节。评分员先建立可接受动作集合及依据，允许多种合理行动，不能要求唯一措辞。unknown 允许报告不确定，不能为了得分虚构执行结果。

### 6.2 最小实验矩阵与请求预算

| 实验 | 对照 | 最少真实请求 | 观察/证伪目标 |
|---|---|---:|---|
| E0 全链路离线 wire | 当前装配→MockTransport；普通→维护→普通；有效/越界/无调用/分片/读后写；生产配置不加载 | **0** | 五处工具集合一致；Schema 哈希；配对；拒绝不派发；额度恢复。若 wire 暴露普通工具，先修 H1/H4，停止真实协议实验 |
| E1 上下文干预 | 同一脱敏页，完整主历史 vs 精简独立投影；均只图工具、tool_choice 省略；交错各 3 次 | **6** | 真实 wire 与解析名称一致；合法更新/空确认/错工具/缺参/截断分类。精简臂也持续失败会削弱“仅历史污染”解释；差异只作筛查，不报稳定成功率 |
| E2 记忆消费筛查 | 两个固定决策点 × 无附加记忆/同事实清单/人工校对非空双图；每格下一步决策 1 次 | **6** | 从行为看重复、条件、实体身份及未知判断；图不胜清单则暂无独特价值证据；暂不把单步决策称为任务性能 |
| E3 多步净收益，条件触发 | E2 有信号后，两场景 × 三臂 × 最多 2 个连续决策，模拟工具返回固定 | **最多 12** | 阶段推进、无意义重复数、正确不确定性、总输入输出/时延。任务先完成则停止，不补满额度 |
| E4 协议选项，条件触发 | 同短 fixture：指定 update_graph、JSON Object 各 1 次能力探针；仅支持者再与原协议各做配对复验 | **2；复验每候选增加 6** | 400/忽略/正常支持分开；JSON 字段校验与语义分开。接口拒绝即停止该选项，不盲试参数 |
| E5 模型/服务栈归因，条件触发 | 干净请求仍失败后，同消息/Schema/配置，用直接 SDK 和当前适配器；必要时另一模型 | **每个双臂对照 6** | wire 完全相同却结果分布不同需更多重复，不能归因一次偶然；换模型与换 Provider 分开 |

**最推荐的下一次实验为 E0+E1+E2：零靶场请求，12 次真实请求的筛查上限。** 它同时回答受限工具为什么失效以及正确记忆是否有后续决策信号。不是先做 E4 换协议，更不是整套 E1—E5 全跑。E1 生成的图提议可顺便用于人工语义评价，不增加模型请求；若均无合法图，这项记为未产出，不能评为语义正确。

E2 使用人工正确图是上限对照，隔离生产质量；如果它有效，后续再把 E1 模型生成图替换进去配对，才能评价端到端维护。不能一开始让错误图拖累消费，然后误判图结构无价值。

### 6.3 控制变量

- 固定 Provider、地域、模型 ID/可用快照、思考配置、temperature、输出额度、工具与 Schema 哈希、提示版本、页内容/来源、初始图 revision、历史压缩边界。记录返回 model 与可用 fingerprint；别名无固定映射则报告限制。
- E1 只改变上下文呈现策略；保持相同证据可用性，完整臂包含同一份页。它同时改变长度与任务连续性，因此结果支持“投影整体效果”，不能单独证明某个历史工具名是因果源；需要时再做系统提示/旧 ToolCall 的拆分对照。
- E2 三臂使用相同任务、同一压缩后消息/WorkingContext 和相同下一步工具。清单与图含相同事实、来源及不确定性；保持可比预算但不加无意义填充。无记忆臂仍可用正常历史读取工具，其额外读取成本应计入后续 E3。
- 不用关闭 session_graph_enabled 来构造 E2 对照，不切换 legacy 工具，不同时换模型、温度、任务或停止条件。实验顺序交错，记录缓存命中；支持 seed 才设置，并且 seed 不等于可保证确定性。
- 正常主任务 Prompt 固定；E1 精简维护指令是明确受测变量，不能谎称所有 Prompt 文本完全相同。只改变待测维度，其余文本/数据冻结并哈希。

### 6.4 采集信号与判定

请求边界元数据：实验/逻辑调用/物理尝试 ID，phase，绑定工具名及 Schema 哈希，最终 HTTP 工具名/哈希，tool_choice（区分缺席、null、auto、指定函数），response_format、strict、stream、输出额度、有效采样/思考设置、模型/端点类别；消息只记角色、长度、历史工具名、配对完整性、回传字段是否存在。不得日志化密钥、正文、原始参数或隐藏推理。

响应元数据：Provider request ID（可获得时）、原生 tool_calls 的 name/id、finish_reason、解析后的 name/id、invalid_tool_calls 分类、白名单判定、Provider Usage、缓存/推理分项、延时。SSE 在解析前按 index 收集名称片段用于对比，勿拿孤立片段当完整名称。图 patch 的脱敏 fixture 内容可在隔离结果中供人工评分。

工程成功标准是所有出站/绑定/解析断言成立、拒绝零外部派发、合法 patch 通过现有领域校验、失败不推进页、不写半图、主流程仍可自然 END。这是可以做确定性断言的部分。

语义评分分别统计：来源支持精度、必需事实召回、negative/blocked/unknown 混淆、跨实体误归属、独立成功追认旧 unknown、关键条件遗漏。答案集只覆盖人工认为有意义的尝试，不要求每个 Operation 入图。合法空更新计协议成功，但对存在必记事实的页应计语义遗漏。

记忆使用由动作体现：是否重复相同条件下已失败路线、能否恢复正确实体/能力、是否基于已变前提选择下一阶段；引用来源只是辅证。E2 的两个点不足以估计总体效果；E3 才初步观察多步任务收益，仍不是生产接受率。

### 6.5 成本与停止条件

费用按实际 Provider Usage 和**实验时冻结的区域/时段价格**计算：

`总成本 = Σ[(非缓存输入×输入单价 + 缓存输入×缓存单价 + 输出×输出单价) / 1,000,000]`

若 input_tokens 已含缓存输入，先扣除缓存部分再分价；reasoning_tokens 不重复叠加 output_tokens。账单/价格未知则保留 NOT_AVAILABLE；连接失败 Usage unknown 不能填 0。预算预估用每个 fixture 的输入估算与配置输出上限算上界，同时报告估算误差，不能用旧报告的 24 万上下文直接乘请求数。缩减输出额度若导致截断，要单列，不能归类为错工具。

停止条件：

1. E0 出现集合泄漏、配对错误、恢复额度错误：不发真实请求，先定位确定性代码问题。
2. E1 wire 正确但两个上下文臂均无合法提交：停止继续改提示/重跑靶场，转一个短协议选项或 SDK 对照，不增加循环重试。
3. Provider 明确拒绝某参数/协议：该臂一次探针后停止；拒绝不作为可修正格式错误绕过。
4. E2 人工图和清单都无法体现回忆价值：先检验 fixture 是否存在真实记忆依赖；不进入维护性能研发。若两者同样有效，默认更简单清单优先，双图独特价值尚未成立。
5. 任一臂把 unknown 写成已确认成功、越权执行或伪造来源：不进入生产；人工审查输入/语义，不通过削弱校验换成功率。
6. 达到预先批准的实验请求/费用上限即停，记录未决结果；这是实验预算，不是给产品任务引入新的总费用 FinishGate。

### 6.6 可复现的最小离线边界检查

以下脚本放在报告中供复核，无需创建源码文件。使用仓库 `.venv/Scripts/python.exe -B -` 从标准输入执行；实际运行过的是包含动态绑定、官方最小 wrapper 和流式补验的更大内存检查，下例保留其中最关键的出站/解析断言。所有 URL、key、消息、响应均为合成值，httpx.MockTransport 接管全部请求，不访问 Provider：

```python
import asyncio, hashlib, json
import httpx
from langchain_core.messages import HumanMessage
from agent_workbench.models.bailian import BailianChatOpenAI
from agent_workbench.tools.session_graph import GRAPH_TOOLS
from agent_workbench.agent.middleware.response_recovery import _review_response

def capture(request):
    body = json.loads(request.content)
    assert [t['function']['name'] for t in body['tools']] == [
        'get_graph', 'update_graph'
    ]
    assert 'tool_choice' not in body and body['stream'] is True
    digest = hashlib.sha256(
        json.dumps(body['tools'], sort_keys=True).encode()
    ).hexdigest()
    assert digest == 'f15e08ef04492e4f4d9523e88ed46f50e441341b296cc4d2e89bdf43cd5a8334'
    base = dict(id='fixture', object='chat.completion.chunk', created=0, model='fixture')
    call = dict(index=0, id='fixture-call', type='function',
                function=dict(name='http_request', arguments='{}'))
    chunks = [
        {**base, 'choices': [dict(index=0, delta=dict(role='assistant', tool_calls=[call]),
                                  finish_reason=None)]},
        {**base, 'choices': [dict(index=0, delta={}, finish_reason='tool_calls')]},
    ]
    wire = ''.join('data: ' + json.dumps(c) + '\n\n' for c in chunks)
    return httpx.Response(200, headers={'content-type': 'text/event-stream'},
                          content=(wire + 'data: [DONE]\n\n').encode())

async def main():
    async with httpx.AsyncClient(transport=httpx.MockTransport(capture), trust_env=False) as client:
        model = BailianChatOpenAI(
            model='fixture', api_key='synthetic-unused',
            base_url='https://offline.invalid/v1', http_async_client=client,
            max_retries=0, use_responses_api=False, streaming=True,
        )
        result = await model.bind_tools(GRAPH_TOOLS, tool_choice=None).ainvoke(
            [HumanMessage(content='Synthetic maintenance fixture')]
        )
        assert result.tool_calls[0]['name'] == 'http_request'
        assert _review_response(result, GRAPH_TOOLS)[0] == 'disallowed_tool'
    print('PASS: outbound graph-only; synthetic outside name parsed and rejected')

asyncio.run(main())
```

此断言哈希针对本次源码，工具说明改动后应重建并审阅预期值，不盲改成新值。这个检查故意注入越界响应，只验证边界行为，不能证明任何模型会自主产生该响应。

## 7. 最终决策建议

**A. 现在继续修改代码，还是暂停改动先做实验？**

暂停生产维护机制的扩张，先做 E0+E1+E2。不是停止研究，也不是再完整跑一次 S2-045。当前证据不足以支持继续堆叠 Prompt、重试或新的维护 Agent。若 E0 真发现确定性 wire 缺陷，则只修该缺陷再复核。

**B. 双图是否值得保留？**

值得保留为已有、来源可追溯的语义表示和实验候选；不值得在尚无独特效果证据时，把它及周期维护升为长期记忆的必经路径。模型可按需维护双图，程序保留执行事实投影。是否进一步投入，由其相对同信息量清单的后续决策收益决定。

**C. 如果只能修复一件事，是什么？**

修复“依据 Manifest 和终局写图率判断架构有效”的证据缺口：**把同一个冻结 fixture 从最终出站请求、响应名称、图提议一直追到下一决策，做完整历史/精简投影与图/清单对照。** 当前最缺的是能区分根因的实验，而不是另一个维护指令。若实验后只能做一项产品改动，优先让相关非空记忆在正常决策前可靠可见；是否强制写图应随后由证据决定。

本轮交付仅此报告；未修改生产代码、配置、数据库、历史 Run 或 Git 提交。未访问靶场、Executor 或真实模型。网上核验仅访问公开官方文档；所有运行效果引用均保留其历史报告边界。
