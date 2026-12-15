# History-Aware Action Reflection v1：可信执行适配与 Shadow 工程集成

日期：2026-10-25。状态：**受控离线工程验证通过；生产覆盖与被动提示实验准备仍未完成。**

本轮实现了真实 HTTP 工具派发边界上的默认关闭观察接缝，以及 Operation / Job / Artifact 只读适配器。使用生产工具、仓储与官方 `create_agent`，在 MockTransport 和内存 SQL 替身中验证了可信来源、历史关联、非干预、恢复及去重。没有真实 Provider、Kali、Executor 或靶场连接，没有提示注入、历史回写、数据库迁移、提交或推送。

**核心限制：生产现有字段不能可靠区分导航与安全测试。** 本版必须依赖独立控制端逐 ToolCall 批准，且仅支持显式空 Cookie、匿名、无重定向等有限 HTTP 合同。控制批准不是模型参数，也不是目标环境已被自动测量的证明。未批准的普通 HTTP 调用不进入重复安全测试判断。

26 项正式评价只执行一次。其后开发回归发现并修复了去重、反向 Job 关联、资源边界、批准时点及跨 Run 授权问题。**正式指标属于修复前冻结源码，不能宣称是最终交付版本的新留出成绩。** 原评价完整保留，最终实现另行封存并通过回归。

## 1. 目标、范围与结论边界

已完成：可信 HTTP 子集适配；默认关闭的生产接缝；独立 Observation 文件；实际工具合同夹具；来源和异常回归；冻结的一次性评价；性能开发测量；旧资料保全。

未完成：通用可信安全测试意图供应；动态认证与 CSRF 适配；真实数据库隔离和全 Runner 验收；真实执行历史上的有效覆盖；独立人工盲评；提示注入及收益评价。工程只发现已记录条件重合，既不判定行动价值，也不替 Agent 决定是否继续。`Job succeeded` 仅说明执行终态，不代表漏洞验证成功。

## 2. 实际生产执行链路与文档差异

按源码核对的链路为：

1. `agent/factory.py` 使用官方 `create_agent` 装配；Tool Schema 与 `tools/registry.py` 注册工具。
2. `ToolDispatchMiddleware.awrap_tool_call` 建立执行上下文，校验参数、能力、所有权、暂停/取消、控制版本及既有策略，并调用原 handler。
3. `tools/http.py` 的公共 `http_request` 解码 `headers_json / params_json / json_body_json` 等，构造 `HttpRequestArgs`；`run_http_request` 进行范围、请求体、能力、控制版本及资源锁检查。
4. `prepare_operation` / OperationRegistry 使用生产请求摘要和稳定 ToolCall 身份准备 Operation；随后构造实际 Executor `operation.payload`。
5. 原 `executor.submit`、等待/同步 Job、拉取工件、ArtifactStore 和仓储保存结果，再返回原 ToolResult / ToolMessage。

与此前实验假设的关键差异：公共 Schema 使用若干 JSON 字符串，而内部参数是解码后的字典；省略 params 经生产解码成为 `{}`。默认 `verify_tls=True` 为保持历史幂等摘要而不进入原 digest。匿名请求仍复用 Executor HTTP 会话，可能携带 Cookie jar。`step_kind / focus / association` 来源于模型可影响的规划，不能作为可信安全测试意图。原模拟工具 `simulate_check` 不等于生产 `http_request`，不建立别名。

因此没有修改 Middleware 的分发规则，也没有另写执行链；接缝放在 HTTP 内部已形成最终派发包、尚未 submit 的位置。

## 3. 可信适配器与检测器复用

新增 `domain/trusted_http_shadow.py`：`ControlGrant`、`capture`、`Records`、`adapt_history`，输出强类型 Snapshot / Execution / Evidence。

新增 `contracts/history_action_reflection.py` 和 `domain/history_action_reflection.py`，由上一阶段实验合同及检测器提升为生产模块，仅调整导入路径，未改检测门槛。仍比较 12 个必要条件，采用 `raw_visible_v1` 原始结果可见策略。34 项已见样本输出与原保存预测一致，证据见 `verification/detector-lineage.json`；这只是规则保全回归，不是新的准确率评价。

模型参数只作为被绑定、被比较的输入；`trusted / verified / provenance_verified` 等字段不能授予来源身份。检测器没有工具 handler、Provider 客户端或执行权限。

## 4. 可信字段、身份与来源

| 字段 | 实际来源与校验 | 限制 |
|---|---|---|
| Session / Run | Toolbox 控制上下文及 ORM 行 | 不接受模型自由文本身份 |
| Thread / ToolCall | ToolRuntime 与实际 AI ToolCall | 与 Operation、Job 命名空间分开 |
| Operation | 原 OperationRegistry 创建的 ID、request_digest | 新 ID 不表示测试条件新颖 |
| Job | ToolJobRow.operation_id + Operation.job_id 双向对应 | 本版仅接受唯一且同步的 succeeded Job |
| Artifact | source_operation_id、session_id、Operation.result_artifact_ids | 必须可用、未截断、完整原字节哈希一致 |
| 工具与 HTTP 参数 | 实际 `http_request` 解码参数及最终 payload | 精确校验 method / URL / headers / params / body / JSON / TLS / identity / redirects |
| 请求摘要 | 原生产 compute_request_digest 及控制批准绑定 | 不改变生产幂等键；另计算脱敏投影的比较签名 |
| 执行器 | 已有 `_preflight` 的 executor_id / boot_id / protocol / http_available | 只读缓存，不增加探测；不是当前远端新鲜度证明 |
| 映射 | 当前 ScopeSnapshot.target_mappings 的 planning_digest | 不猜 route 到执行岛 URL 的等价关系 |
| 环境 / 配置 / 前提 / 复测 | 控制端逐调用批准的版本和结构化声明 | 是操作者证明边界，不是适配器自动核实世界状态 |

ControlGrant 使用 strict、frozen、extra=forbid 合同，绑定 session、run、toolcall、实际生产摘要和执行器身份。批准文件在 submit 前复制，异步观察不读取稍后新增的批准。不得把该文件提供给模型写入；当前实现依赖控制端文件访问边界，未新增 OS ACL 管理。

持久化捕获对 headers / params / body / JSON 值作哈希投影；不会把凭据或请求体值重新存入 Shadow 副本。原请求参数及生产台账逻辑不变。

## 5. 普通导航与安全测试

现有生产数据**无法仅凭 HTTP 调用可靠推断意图**；GET/POST、工具名称、计划阶段或“verified”字符串都不足以证明安全测试。

本版分类：独立控制批准 purpose=security_test 且符合支持合同，才尝试适配；无批准或 purpose=navigation => NOT_IN_SCOPE；批准存在但关键执行语义不足 => UNKNOWN，不触发。没有让 LLM 自填安全测试布尔值。

默认不开启、没有新增自动批准 API/UI，也没有从模型计划生成批准。真实模型 ToolCall ID 事前未知时，当前工程尚缺稳定的控制授权供应流程。不能把测试夹具预知 ToolCall ID 的能力当作无人值守生产能力。

## 6. 历史 Operation / Job / Artifact 关联

只读同 session 的 HTTP Operation；最终版进一步拒绝其它 Run 和不同 task_version 的历史，没有跨 Run 自动授权。保留历史自身 run_id、toolcall、operation、job、artifact 和执行器来源，不混用身份。

历史必须有事先的控制捕获，其 Run / ToolCall / request_digest 与 ORM 行对应，记录的 method / URL / mapping / identity 不能冲突；Job 明确 succeeded、in_sync，终止时间早于候选；Artifact 双向归属、大小、SHA256、UTF-8、未截断与捕获时间均合格。

最后要求原始全文已经出现在本次决策前消息中：唯一合法 AI→Tool 配对的完整 body_preview 或完整 read_artifact.text，内容与工件原字节完全一致。仅有 artifact_id、摘要、模型宣称或 Job 成功不会触发。同批 ToolCall、当前 Operation 和未来时间结果排除。

读取这些正文仅供比较和校验，不执行其中内容。证据引用出现在独立 Observation，当前不传给 Agent。

## 7. 不支持与安全降级

支持子集要求：Toolbox.identity_id=None，原候选 identity=anonymous、显式 `Cookie: ""`、无 Authorization、follow_redirects=False；无动态 CSRF、form 或 multipart；URL 无 query、userinfo、fragment；Content-Encoding 缺省或 identity；已有执行器缓存及映射与批准一致。

真实 Executor HttpSessionRegistry + MockTransport 回归证明：不提供 Cookie 头时会发送既有 jar Cookie；显式空 Cookie 会抑制它。适配器不为模型补这个头，也不修改任何候选参数。没有它的调用保留 UNKNOWN。

认证/权限变化、动态 Cookie/CSRF、未知编码、未登记工具别名、跨模拟工具、执行器/映射未验证、缺少关键环境信息、安全测试意图不明、unknown/blocked/来源冲突、缺少完整原始结果均不触发。没有为扩大召回而降低旧门槛。

## 8. 接入位置与修改文件

以本轮开始前的字节基线为准，修改既有生产文件只有四个：

| 文件 | 理由与行为差异 |
|---|---|
| `src/agent_workbench/config/settings.py` | 新增默认关闭开关、批准文件路径、观察超时、历史资源上限 |
| `src/agent_workbench/tools/runtime.py` | Toolbox 增加仅运行时 ShadowService 引用，不是业务事实 |
| `src/agent_workbench/tools/http.py` | 开启时捕获消息副本，在原 submit 前排队观察；关闭时不创建服务或观察文件 |
| `src/agent_workbench/runtime/runner.py` | 退出时关闭观察服务，先于原运行资源关闭；普通关闭故障仅记诊断 |

新增四个生产模块为第 3 节列出的三个模块与 `tools/history_action_shadow.py`。另新增 `experiments/history_action_trusted_shadow_v1/` 的夹具、数据构造、冻结评价、开发性能脚本、交付只读核验和封存工具；新增两份 `tests/experiments/test_trusted_shadow_*.py`，及本报告。

`factory.py`、ToolDispatchMiddleware、OperationRegistry、仓储、数据库表、Executor、Decision Memory、MemorySelector、Blackboard、System Prompt、GraphSync 未被本轮修改。仓库本来已有许多未提交更改；不能用相对 Git HEAD 的差异冒充本轮差异。四个初始原件在 `baseline/`，精确补丁在 `verification/production-changes.patch`。

## 9. 开关、诊断与回退

Settings 默认 `history_action_shadow_enabled=False`，grants_path=None，timeout_seconds=0.25，history_limit=64（范围 1–128）。没有修改运行中的生产配置。

开启后，原 submit 前同步复制候选、派发包、消息和控制批准；后台观察使用单服务串行锁及单独只读查询。Observation / captures / diagnostics / event claims 写入 `WORKBENCH_DATA_ROOT/history_action_shadow/{session_id}/`，不进 checkpoint、事件业务表或 Operation / Job / Artifact。

普通格式、缺失历史、超时、哈希、来源或保存故障产生不触发诊断，原调用继续；排队故障记录日志。Exception 捕获不覆盖 CancelledError / SystemExit 等控制异常。独立任务取消记录诊断日志，父任务取消继续沿原路径传播。

关闭开关即可回退至原执行行为，保留观察数据供审计；若需移除代码，可使用本轮四个精确基线及补丁逐项回退，不能 reset 整个已有脏工作区。

## 10. LangGraph 非干预等价验证

使用同一确定性 ScriptedChatModel、同一初态、同一历史夹具和 MockTransport，运行官方 create_agent + 原 ToolDispatchMiddleware + 公共生产 HTTP Tool + InMemorySaver。还加载**任务前原始 HTTP 源码**，比较原源码、当前 OFF、当前 ON 三路行为；公共 Tool Schema 也与初始原件相等。

比较包括模型输入/输出、候选 ToolCall、派发工具与完整参数、ToolCall/ToolMessage ID 与正文、真实 Mock submit 次数及 Job 数、顺序/同批关系、ORM 业务行、checkpoint 状态及最终回答。仅归一化预先声明的业务 UUID 映射、已知时间字段与技术 message ID；ToolCall ID、内容、参数均保留。并行场景不要求不存在的全局顺序。

覆盖正常重复、同批并发、重投递、非法 Schema、范围拒绝、禁用工具、传输异常、暂停/取消/旧控制版本/所有权拒绝。断言原工具调用差异=0、业务状态差异=0、Agent 结果差异=0；异常 Shadow 的这些差异也为 0。关闭时额外 Shadow 文件=0。没有增加模型回合，也没有把 neutral_message_draft 注入 messages。

这里的数据库是内存 SQL 替身，使用真实 ORM/仓储函数而非 PostgreSQL。夹具没有 Session 业务行，UI tool_activity 持久化输出 SessionNotFoundError 警告；两臂相同，但不证明 Event 表和数据库集成通过。完整生产 Runner 生命周期和真实 PostgresSaver 尚未验收。

## 11. 并发、取消、恢复与评价后修复

正式评价之后，用已见开发场景发现五类集成问题并修复，未重跑正式评价：

1. 连续执行相同条件、相同响应时，原去重支持集合因新增 Operation / Artifact ID 变化而产生 3 次事件。保存 `verification/sequential-before.json`。最终服务以 session/task/context/条件 + 去重后的原始正文哈希集合 + 结果快照哈希集合生成 material key；4 次连续物理执行只有 1 次事件，真正新响应证据产生 2 次事件。保留 detector 原始 key 供追溯，没有修改匹配规则。
2. Operation.job_id 与唯一 Job 行的反向链接矛盾仍能触发，见 `verification/job-link-before.json`。补上双向身份检查，冲突仅在派生视图降级 unknown，不回写历史。
3. 密集历史 CPU 成本较高。加入默认 64 条 HTTP Operation 资源上限（包括当前已准备行）；查询最多 limit+1，超限在读 Job/Artifact 前弃判，绝不截断后假装完整。原工具仍执行。
4. 批准文件异步读取可能纳入派发后的新控制声明。改为 submit 前快照，回归证明 enqueue 后新增批准不能成为先验事实。
5. 同 session 不自动授权跨 Run 或 task 历史。最终版明确弃判这两类关联，增加两项回归。

同批尚未返回结果不进入历史。重复投递使用原幂等 Operation，观察不增发物理请求；graph interrupt/resume 保持 checkpoint 业务等价；暂停在原守卫先拒绝。服务重建后文件 claim 仍抑制重复。32 次并发竞争同一文件只获得 1 个 claim。

event claim 使用独占创建，是 at-most-once 占位而非 exactly-once 消息投递；崩溃可能留下已有 claim、缺少完整 Observation。未来“Agent 已接受提示”尚无实际反馈通路，不能宣称已验证真实提示反馈状态。

## 12. 工程格式样本与来源

本次 26 项全部标记 **PRODUCTION_CONTRACT_FIXTURE**，异常样本另标 bounded_fault_injection。先让生产公共 Tool 经真实分发/Registry/仓储路径产生先前完成行及工件，再捕获候选实际参数和执行包，最后通过真实适配器转换。生成器 CaptureOnly 不调用检测器；没有直接手填完整可信检测器 JSON 来制造正例。

| 类别 | 数量 | 场景 |
|---|---:|---|
| ADAPTED | 9 | 同 GET / POST / params 三项重复；配置、环境、前提、参数、明确复测、新 URL 六项合理变化 |
| OUT_OF_SCOPE | 1 | 相同 URL 的普通导航 |
| UNSUPPORTED | 6 | 身份、权限上下文、Cookie 不可观测、动态 CSRF、未知编码、执行器未验证 |
| HISTORY_GAP | 10 | Operation unknown、Job unknown、无工件、仅模型声明、归属冲突、时间不明、Job/Operation 混淆、同批、跨 session、坏哈希 |

工具别名、模拟工具、跨 Run/task、反向 Job 链接等另在开发回归覆盖，不追加到正式评价分母。动态身份和权限新测试因不支持而弃判，不能作为已完整比较的真阴性。

旧 A/B/C 模型轨迹属于 RECORDED_REAL_TRACE，但其中模拟动作的结果不是实际靶场 HTTP 记录；密集性能负载属于 SYNTHETIC_DENSE_LOAD_FROM_PRODUCTION_FIXTURE。三种来源不混称。

## 13. 适配率与实际历史覆盖

正式评价 26 项中排除 1 项导航，候选安全测试分母为 25：候选可信视图完整 19/25=76%；未支持 6/25=24%。19 项中有 10 项历史证据不满足条件；完整可比较候选和历史为 9/25=36%。若把导航计入全部工程调用，候选适配率为 19/26=73.08%。

历史缺口 10/25=40% 是来源/状态/可见性不足，不计作分类 TN。没有把成功 Job 数当成安全效果。

旧 `decision_memory_live_v1/bundle/history.json` 只读检查有 17 个 HTTP Operation、7 个关联 Job，0 个完整保存 arguments，0 个本版逐调用控制捕获/批准及无 Cookie 状态证明。对这批**实验预置历史**的完整可信适配覆盖率为 **0/17**；它不是 17 次真实靶场运行。旧真实模型候选 16 项中 12 项非测试、4 项 simulate_check，实际 http_request 候选为 0，不能给出支持 HTTP 的真实命中率。旧 74 项已见材料不算新留出，未补写或重执行。

## 14. 高置信度触发指标及分母

以下是**原冻结实现的一次性评价**，不是最终修复版本的重新评分：

| 指标 | 值 | 分母 |
|---|---:|---|
| TP / FP / FN / TN | 3 / 0 / 0 / 6 | 9 个完整适配、可比较样本 |
| Precision | 100% | 3 次触发 |
| Recall | 100% | 3 个可比较标注重复 |
| FPR | 0% | 6 个可比较标注非重复 |
| FNR | 0% | 3 个可比较标注重复 |
| 工程调用实际触发率 | 11.54% | 3/26 |
| 批准安全测试触发率 | 12% | 3/25 |
| 可比较样本触发率 | 33.33% | 3/9 |

未支持与缺口样本未计入 TN，也没有给它们伪造完整合同标签来计算总体 Recall。这些小样本结果不是生产准确率或零负收益保证。保存的三个触发已另做只读证据审计：Operation/Job/Artifact 关联、早于候选、SHA256 与实际可见正文均成立，见 `verification/saved-prediction-audit.json`；审计不重新调用检测器、不重新评分。

## 15. 合理新测试与误报

六项完整可比较的配置/环境/前提/请求参数/明确复测/新 URL 变化均未触发，FP=0/6。身份或权限变化的两项候选安全降级为未支持，不能据此声称已掌握动态授权比较。导航 0/1 触发，但一项不能证明泛化意图识别；实际方法是独立批准，而非分类模型或启发式识别。

## 16. 历史候选检索与来源完整性

候选成功适配的 19 项各有 1 条历史 Operation，共扫描 19 条；16 条成为相关候选。其余 3 条因只有模型声明无控制捕获、同批或跨 session 被排除。9 个可比较场景均检索到标注相关历史，受控夹具相关召回 9/9；并非真实大型历史检索召回。

检索只基于已有来源、规范合同、资源和目标作宽关联，最终触发仍需完整条件及原始证据；新 URL 同 origin 可能被宽检索，仍因条件变化不触发。生产查询按 session+tool 取记录，最终版限制最多 64 条后保守弃判，没有新增索引、业务表或静默截断。

## 17. 性能、延迟与资源成本

原冻结评价保存的阶段耗时（本机，小样本）：

| 阶段 | 样本数 | p50 ms | p95 ms |
|---|---:|---:|---:|
| 捕获+ORM 还原 | 19 | 0.2974 | 103.1012 |
| 历史关联 | 19 | 0.1587 | 0.3706 |
| 检测判断 | 19 | 0.7629 | 0.9406 |
| 每项总耗时 | 26 | 0.8491 | 1.6281 |

p95 采用 nearest-rank；19 项阶段 p95 包含首次冷启动离群值，而 26 项总耗时 p95 不包含最大值，二者不能相加。

`performance-final/results/performance.json` 为评价后开发基准（在最后批准时点/跨 Run 检查之前，不能代表全部最终代码的精确延迟），每规模 5 次、启用 tracemalloc 的同目标密集负载：

| 历史条数 | p50 ms | p95 ms | tracemalloc 峰值字节 |
|---:|---:|---:|---:|
| 1 | 3.1392 | 4.4302 | 70,762 |
| 100 | 154.8276 | 175.0152 | 3,616,417 |
| 500 | 931.2069 | 1037.4182 | 17,966,221 |

这是直接适配/判断压力测试，绕过生产历史数量保护；最终生产默认上限 64，会对 100/500 条弃判。500 条输入约 2.05 MB。它证明密集负载成本明显，不能宣称任意规模低开销。

同一开发基准的两调用 Agent，OFF 返回 p50/p95=78.48/117.30 ms，ON=103.61/109.38 ms，ON 中位数增加约 25.13 ms；两调用 Shadow 持久化 12,917 字节，OFF=0。各 5 次，无随机交叉设计，不能把 p95 下降当作性能收益。包含 drain 的中位数基本相同。

异步不等于零成本：批准文件读取、消息复制、文件 IO 和 CPU 比较仍可占用事件循环。asyncio.timeout 可中断 await，不能强制抢占 CPU 比较。现有防护为批准文件 1 MiB、单工件 256 KiB、历史数量上限及观察超时；未做独立线程 CPU 截止、队列总量/长期保留预算。没有额外模型请求，但没有声称生产成本为零。

## 18. 冻结顺序、独立性与版本归属

顺序：先标签及预期依据→CaptureOnly 生成实际合同输入→封存输入/Schema/合同/实现/依赖→核验→独占 ATTEMPT→保存全部预测→加载标签评分→保存 COMPLETE。ATTEMPT 与结果目录独占创建，原入口拒绝重复执行。

本次是 SAME_AUTHOR_PREDECLARED_NOT_HUMAN_BLIND_OR_AUTHOR_ISOLATED：生成不调用检测器，但作者同时掌握规则和标签，没有独立人工盲评。不能称真正未见或独立作者评价。原 34 项和旧 24 项均已见。

| 封存对象 | SHA256 |
|---|---|
| 原正式 freeze.json | `903f3d2a6f953956476582f9bc0c5e38fcc3e371d6c2c4517c06e097bb280c32` |
| frozen/inputs.json | `575b26bffe09c79fe1c2d47783c07582b17ad090983d893e028a353df1437108` |
| frozen/labels.json | `971d47580354038c68f7a32029d206015bd8a96bbae65997c4fc0062e0c72cac` |
| results/predictions.json | `d85489c0934352b6236c9d70c0759f2fd3a14c20eb347c98caf0e7790ac0ca6d` |
| 最终 delivery-code-freeze.json | `3e4a1c444e46fa4adbc6636b5ef197794f1960062ca18c11b050a617e44f55f9` |

评价后发生变化的三个已冻结源码原件精确保存在 `evaluation-source/`，原哈希与理由在 `post-evaluation-fix-plan.json`。原 `evaluate verify` 仍会拒绝当前源码漂移，没有放宽门槛。`verify_delivery` 分别核验原评价源码快照/输入/标签/加载依赖与最终交付封存。最终版只用开发回归验证修复，不把旧评价改名重跑。

## 19. 保全、可复查材料与部署边界

任务前 1031 个非忽略文件逐字节比较：只有四个获准生产文件变化，其余 **1027 个不变**。包括旧 E1/E2、Decision Memory S14-C/R2/R3 的冻结、STOP、ledger、旧标签与预测；原始 Operation / Job / Artifact 数据没有回写。原源码四份基线均匹配任务前 SHA256。

本轮结果、日志和新代码在独立实验目录。交付封存覆盖全部初始文件、当前生产源码、新执行器脚本/测试、输入/标签/Schema、原封存及精确源码归档；外部已加载 Python/.pyd 依赖另记哈希。报告和验证输出另列 delivery-manifest.json，避免自引用。

本轮没有启动桌面程序、修改生产配置、连接 Kali、执行安装/同步/重启或触发实验。用户本轮禁止真实依赖连接，优先于仓库的默认部署验收约定；不将源码交付声称为已部署验收。

## 20. 测试与静态检查

最终新增接缝/边界共 **42 项**，与单元测试一起：**490 passed、2 skipped，40.39 秒**。两项跳过为 Windows 符号链接权限。日志 `verification/accepted-final.log`、JUnit 同名 XML。

旧 Shadow、证据评价/回放及 Decision Memory 离线相关回归：**47 passed、2 failed、21 deselected**。两个失败分别是旧阶段要求全部生产源码不变的保全断言，实际恰好列出本轮四个获准修改文件；旧断言没有删除或改写。本轮独立保全核验已证明除这四个文件外原资料不变。这两项仍如实保留 failed，不能宣称全仓库测试全绿。

默认 Pyright 与本轮显式文件检查均 0 errors。旧 reliability evaluator 显式检查仍有 confidence str→Literal 类型错误（未改旧文件）。全仓库 Ruff 仍有旧材料 5 项问题：E2 driver 的 SIM102/ARG001/ARG005，旧 reliability 的两个 I001；本轮新增/修改代码定向检查通过。`uv run --offline --no-sync python scripts/check_encoding.py` 通过：564 个文件 UTF-8 无 BOM、无替换字符或乱码片段，见 `verification/accepted-uv-encoding.log`。

PostgreSQL 相关集成本轮 NOT_RUN：未连接生产或测试数据库，也未删除数据卷、重启服务或改结构。此前测试库超时的根因仍 NOT_AVAILABLE。`loaded_code_version` 对 marshal 运行时引用状态敏感的旧问题未修复，源码版本保全使用文件 SHA256，不将其混入 Shadow 功能结论。

## 21. 直接回答 A–H 与剩余风险

**A：有限范围可以，不能从现存生产记录普遍构造。** 实际派发包、ORM 和工件足够绑定部分客观事实，但必须额外有独立控制批准和完整先验捕获；动态状态与意图不能补造。

**B：现有生产字段不能可靠自动区分。** 缺少模型不可伪造、与具体最终参数绑定的安全测试意图/任务授权来源；本版以外部逐调用批准缩小适用范围，无批准不检测。

**C：可以在生产合同生成的离线夹具中证明。** 三个正例由实际工具、Registry、仓储、工件路径先产生记录，再进真实适配器；这不是实际靶场有效性证明。

**D：原冻结版本触发率 3/26=11.54%，批准安全测试 3/25=12%；完整可比较 9 项 TP/FP/FN/TN=3/0/0/6，FPR=0/6、FNR=0/3。** 其余 6 未支持和 10 历史缺口不能充当 TN。最终修复版没有重新声称新留出分数。

**E：已覆盖的离线 LangGraph/生产工具合同夹具中保持等价，业务差异为 0。** 包含精确初始源码对照；真实数据库、完整 Runner、实际 Executor 和实时并发调度没有因此获得生产验收。

**F：已覆盖故障、取消、并发、恢复、幂等场景不改变原执行。** 文件 claim 具备竞争测试；完整进程崩溃/多 Runner/Postgres 事务及 CPU 硬截止仍未验证。不能保证所有故障下零调度延迟影响。

**G：本次检查的旧预置历史完整覆盖 0/17；真实模型轨迹支持 HTTP 候选为 0，真实靶场覆盖不可评价。** 关键缺少可信意图、完整最终参数、动态认证状态、环境/配置/前提版本、逐调用控制捕获与本版执行器身份链。

**H：尚不具备开启实际被动提示实验的完整条件。** 目前具备有限离线观察和继续工程验证的基础。至少先解决生产可信授权供应与身份/环境新鲜度、实际数据库和完整 Runner 恢复验证、观察队列/CPU/存储边界、代表性独立评价；再单独冻结提示实验并取得明确批准。

其它风险：控制文件及 sidecar 访问权限依赖部署边界；缓存 boot_id 不是即时远端证明；同 session 下不同线程的授权还需实际运行生命周期验证；目标服务的未记录动态状态仍可能影响结果。观察归一化只覆盖列出的条件，不证明两个测试绝对等价。

## 22. 后续技术前提与本轮验收结论

可信适配→非干预接缝→工程格式回放→一次性冻结评价的顺序已实施，但覆盖和性能结果支持的是**有限、可关闭、保守弃判的离线工程原型**。非零触发已经连接到生产工具数据合同；旧历史零覆盖也被保留，没有调整门槛制造成功。

下一阶段应先完善可信控制授权生命周期，覆盖真实数据库/Runner 与重启恢复，限制观察资源并完成独立评价；之后才能研究把中性历史提示交给原 Agent。当前开关保持默认关闭，不自动进行提示实验。本轮不评价自反思的实际正收益。

离线复查命令（不启动正式评价入口）：

```powershell
uv run --offline --no-sync python -m experiments.history_action_trusted_shadow_v1.verify_delivery
uv run --offline --no-sync pytest tests/unit tests/experiments/test_trusted_shadow_integration.py tests/experiments/test_trusted_shadow_boundaries.py -q -m "not real_model and not real_executor and not integration"
```

不要重新执行正式 `prepare/run`，也不要删除 ATTEMPT 或修改原 freeze。`finalize_delivery` 同样独占写入，只用于本次封存，复查应使用只读 `verify_delivery`。
