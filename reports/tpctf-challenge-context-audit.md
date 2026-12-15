# TPCTF 多题目上下文隔离与成果复用审计

2026-11-19。结论：**推荐 C 的最小版本：每题固定一个 Session，后续轮次回到该 Session；赛事侧只维护轻量定位索引。B 不隔离模型历史，A 的压缩也不能保证语义隔离。** 当前已具备题内持久化和受控检索基础，缺少结构化比赛/题目关联、跨轮次成果目录和自动轮转接续入口；不需要重构 Main 或新增记忆系统。

范围：阅读本地 AGENTS.md、实现状态及直接相关源码；仅新增本报告，没有修改代码、配置、Prompt 或部署。用户补充真实测试已结束后，仅对 VPS 既有记录执行只读 SQL、读取最终可见回复；没有恢复任务、调用模型、执行 Kali 操作或改写生产数据。没有检查供应商隐藏推理。

## 1. Session / Run / Checkpoint 的真实关系

| 对象 | 实际边界与证据 |
|---|---|
| Session | `persistence/repositories.py::SessionRepository.create` 生成并长期保留 thread_id；`persistence/tables.py::SessionRow` 保存 owner/project、范围和 thread。每个 Session 默认不同线程，同一 owner/project 不会自动合并线程。 |
| Run | `runtime/commands.py::submit_message`：无活动 Run 才创建新 Run；有活动 Run 则追加命令。paused/waiting/recovering 仍属于活动阶段，发消息不保证产生新 Run。已 completed 的 Run 不能直接 resume，须在原 Session 新建阶段。`api/routes.py::post_message/resume_run` 有 owner、模式及未决操作检查。 |
| Checkpoint | `runtime/runner.py::_segment_input/_run_segments` 始终使用 **Session.thread_id**，Run ID 是执行身份，不是消息分区。END 后新 Run 用 next_input_state 增量进入图；`messages=[]` 是不追加消息，**不是清空历史**。`agent/state.py::next_input_state` 还传入 previous_plan，未重置 work_summary、历史约束等全部状态。旧线程仍有待执行节点且归属旧 Run 时拒绝直接接入新阶段。 |
| WorkingContext | `agent/middleware/working_context.py` 每轮重新装配；`agent/working_context.py::assemble_basic_context` 按 Session 查询，待处理 Job 也按 Session 聚合，不以 challenge_id 分区。启用双图时减少旧领域目录，但仍注入该 Session 的图上下文；新 Run 不会获得一份全新题目工作区。 |
| 双图 | `domain/session_graph.py::read_graph/update_graph`、`SessionGraphRow` 以 Session 为唯一归属，独立业务 JSONB，不是每 Run 一份，也不是 LangGraph Checkpoint 内的另一个消息线程。P1 `graph_overview/graph_query/read_shared_graph` 仍读当前 Session；分页与预算不会建立题目隔离。 |

**同一 Session 新 Run 继承历史；不同 Session 在正常创建路径下隔离线程和 Session 领域记录。** “完全隔离”只适用于这些逻辑读写边界：同 owner 的管理 API 可查看多个 Session，模型配置/Skill 库/底层 CAS/Executor 是共享设施，不代表模型能任意跨 Session 读取。默认随机 thread 不碰撞；本轮未把管理员手工重绑 thread 视为安全隔离保证。

## 2. 历史、图、Artifact 与 Worker

| 机制 | 当前能力 | 对多题连续解答的含义 |
|---|---|---|
| Main 历史检索 | `tools/history.py::search_history/query_history` 只接收 query/kind/cursor/limit/record_id，按当前 Session 过滤。支持字面子串、类型、对象 ID 和归档消息来源。 | **没有结构化 challenge_id 过滤**。搜题号仅能命中确实包含该字串的记录，不能保证覆盖该题全部历史，也不能保证结果都属于该题。 |
| Artifact 检索读取 | Main 是 `tools/evidence.py::search_evidence/read_artifact`：按 Session 过滤，前者按 URL/媒体类型列最近工件，最多 100；不是完整无限分页的 Worker 成果目录。 | 已知同 Session Artifact ID 可在新 Run 继续读；不同 Session 仅知道 UUID 也不能直接读。物理字节 CAS 去重不扩大访问权限。 |
| read_evidence/list_evidence | 是 Worker 的证据通道，`domain/worker_evidence.py` 校验父 Session、Run、委派身份、授权和来源完整性；不是 Main 任意读取其他 Session 的入口。 | 已有受控读取可复用，不能通过修改 session_id 参数或伪造 context_refs 越界。 |
| 附件 | `domain/attachments.py::load_attachment` 要当前 Session、owner 和绑定状态；现有 MCP 适配及物化机制保留原字节。 | 原题 Session 可复用已绑定附件；新 Session 不能直接用旧 attachment_id。换实例的 per_team/per_instance 附件必须重新确认，不能只按文件名判断相同。 |
| 图事实与攻击状态 | 来源校验要求同 Session，但图 Schema/写入口没有按 challenge_id 自动拆图。 | A/B 共用 Session 时允许合法地把两题实体写入同图，焦点、摘要和关系也可能互相影响；这是归属粒度问题，不能认定为权限漏洞。 |
| 压缩 | `agent/middleware/compaction.py` 基于官方 SummarizationMiddleware；保存压缩前可见消息来源 Artifact、摘要版本/引用，失败不提交删除；保留目标、约束及关键来源。`context_builder.py` 再按预算裁剪视图。 | 降低 Token、保留按需追溯，**不提供按题遗忘或主题隔离**。旧题可进入摘要、保留约束、plan 和图；可能丢失摘要未选中的细节，检索也不等于完整无损记忆。 |
| Worker 上下文 | `domain/agent_delegations.py::delegate` 为新委派生成独立 context_id；任务包只带目标、所选背景、证据引用/附件及当前授权。可读父 Session 的证据和共享图。 | 新 Worker 默认不继承 Main 全部消息，但共享多题 Session 的证据/图仍可能带入其他题。独立 Worker 上下文不能替代 Main 的题目隔离。 |
| Worker 跨轮复用 | `resume_from_delegation_id` 允许**同 Session、completed、未取消、具备 context_id** 的历史来源；Worker store/history 还校验完成历史、配对和大小。新委派仍有新身份与权限。 | 同 Session 新 Run 可以显式续用合格的旧 Worker 历史。failed/cancelled/缺失或过大历史不能强行恢复；前次 96 KiB 请求限制修复没有取消历史存档限制。 |
| Main 读取旧 Worker | `DelegationManager._authorize` 要 parent_session_id **且 parent_run_id** 等于当前父身份；collaboration.findings 也按 Run。Worker 结果 Artifact 则归 Session。 | **新 Run 不能直接 get_delegated_task 旧 Run 的委派，旧 finding 也不自动再次推送。** 已有消息、图引用、result_artifact_id 可用时能读摘要/结果；没有引用时，大量工件中的旧成果不保证容易发现。需要补只读成果目录，而非放松控制接口。 |

## 3. 三种方案比较

| 方案 | 好处 | 核心限制 | 代码改动量 |
|---|---|---|---|
| A：全赛单 Session / 长 Run | 当前最容易直接启动；已有消息、图和来源引用都可见 | 跨题消息、摘要、图、待处理资源共享；压缩增加额外调用且不能区分题目；单题未决状态可阻塞整 Run | 零改动可尝试；要做到可靠隔离反而需同时改多处状态/检索投影 |
| B：同 Session 每题新 Run | Run 的操作身份、控制和计量分开 | 仍为同 thread，继承消息/摘要/图及 Session 工件；活跃 Run 未结束时还不能随意创建新阶段。**不解决主要问题** | 创建阶段本身低；若要求真正隔离，需改线程和图等边界，风险高 |
| C：每题固定 Session + 轻量索引 | 天然复用现有线程、图、工件、权限边界；A→B→A 可回到 A 历史 | 现有 Main 没有整套“创建/切换其他 Session 并接着执行”的比赛工具；原 Session recovering 仍需安全处置；旧 Worker 成果目录不足 | 人工在调试期切换可基本零代码；**一次启动自动轮转**需要小型控制层入口和结构化题目关联，不能只靠 Prompt |

推荐 C；**不是每次重试都建一个新 Session，也不是赛事总控再带一份完整解题上下文。** 每题原 Session 自身仍可能压缩和增长，只是增长主要局限于该题。确需安全重置时才创建同题替代 Session，并进行显式小范围移交。

## 4. 最多三项关键验证

| 验证 | 实际执行和结果 | 边界 |
|---|---|---|
| 1. 官方图线程消息捕获 | InMemorySaver + 官方 create_agent + Runner._segment_input + Mock 模型。四次实际发送消息分别为 `[A_initial]`；同 Session 新 Run `[A_initial,A_FACT_saved,A_new_Run]`；B 独立线程 `[B_initial]`；回到 A 新 Run `[A_initial,A_FACT_saved,A_new_Run,A_SECOND_saved,A_retry]`。断言通过，B 未进入 A 重试请求。 | 同一场景覆盖新 Run 继承与 A→B→A；未装配完整业务中间件，图/WorkingContext 的归属结论另有源码及验证 2 支持。初次捕获器方法签名错误，修正临时内存脚本后通过；未改项目测试源码。 |
| 2. 图持久化与 Session 隔离 | 本机隔离 PostgreSQL，现有 `test_session_graph.py::test_graph_persistence_replay_conflict_and_isolation` 通过：同题重读保留 revision=1，其他 Session 读空图，重放不重复，非法更新不污染已有图。 | 测试调用领域接口；管理代码可传 Session ID，不等于 Agent 自动具备跨 Session 工具权限。 |
| 3. Worker 工件边界 | 同一隔离测试库，`test_worker_evidence.py::test_session_boundary_changed_missing_binary_and_utf8` 通过：外 Session 工件拒绝且不列出；同 Session 可读；SHA 变化、文件缺失、非法 UTF-8 明确拒绝。两项数据库测试合计 **2 passed**。 | Main 读取与附件隔离另由源码证明，未额外新增测试；没有真实 API Key、模型请求、Kali 执行或全量性能实验。 |

### 最新 VPS 真实测试补充

只读采集对象：Session `1f5f63bd-25b4-4a27-b1c4-869e7d43d185`；Run `bd49525c-3ba7-443a-a5c2-22d01b554135`；thread `session-3b9ef38b58014318a08b6b8174c25ad2`。本 Session 查询到一个 Run，2026-11-19 **13:45:53–14:08:07 +08:00**，约 22 分钟，最终 completed / model_finished。

- 71 次 agent 调用，输入从最少 27,618 到最高 305,324 Token；16 次 graph_review；4 次 compaction，且有 4 条 memory.compacted 事件。四次压缩邻近的 Main 输入分别为 **257,695→54,357、286,597→56,068、305,324→46,728、300,423→54,400**。压缩调用自身输入为 278,039–336,341 Token。说明实际工作中上下文已快速增长并反复压缩；不能把全部 Token 归因于跨题污染，工具声明、固定提示、同题输出也在输入内。
- Session 双图 revision=7，信息图 9 节点、攻击图 2 节点。真实 Worker 两个：`56ccc151-c308-5a93-90e6-32a56b34c68a` cancelled，无结果 Artifact；`8b282f4e-6e7a-5285-afb5-9fc8c4cae7c9` failed，有结果 Artifact `1b16165f-6f70-54c7-ad13-79967ef7cfcf`。failed 不等于没有可读成果，但不符合 completed 历史续用资格；应按显式结果工件和来源读取。
- materialize_attachment 有 18 条 succeeded 操作；这是本次真实受控交付发生的证据，不等于重新验证所有附件的 SHA 或题目正确性。
- 最终可见回复仍描述后续调查步骤；因此 model_finished **不能证明所有题完成或已经实现整场轮转**。没有把该 Run 当作真实 A→B→A 隔离实验，也不复述题目分析或提供解题建议。
- 采集过程一次图 SQL 使用了旧字段名，查询失败后回滚只读事务，按 document 字段重新查询成功；无生产写入。真实运行统计只存入本报告，不另导出原始长日志。

## 5. 最小可落地修改范围（仅建议，本轮未实施）

1. **给每题固定定位，复用 Session 存储。** `SessionRow` / Session 创建契约增加可选 competition_id、challenge_id 及同题替代来源；关联到 owner，禁止按 challenge_id 跨队伍/比赛合并。同一赛事目录可复用 Project。正常一题一个 Session；确需替代时显式选定当前 Session，不覆盖旧 Session。轮次/本次时间片等保存在 Run.config_snapshot 的明确字段中。
2. **轻量索引只负责定位和展示。** 由 Session 关联、Run 记录、平台提交回执派生题目清单：题号、Session、轮次、最近处理状态、小段题内交接摘要及 Artifact 引用。题目 solved 以平台证据为准，不能从 Run.completed 推导；不要另建可写的第二套完整图、Job 状态或记忆表。交接摘要可用既有不可变 Artifact，索引仅存引用；概括丢失时仍保留原来源。
3. **小型顺序切换入口，不改变 Main 主循环。** 在现有 Session/命令入口及 Runner 控制边界增加“选择已有题目 Session、合法续接/提交下一阶段”的控制端服务；一次仅入队当前题，避免现有多 Session Runner 同时推进所有题。使用稳定幂等键区分赛事/题号/轮次。题内仍用官方 create_agent，Main 原有委派不变。35/45 分钟是用户指定的**可续接时间片**，不是整任务总时长硬上限；到点请求已有安全暂停与控制撤销，保留 Checkpoint/图/工件，不能直接写 completed 或杀死后宣称结算。遇到未决副作用保留该题阻塞，允许其他独立 Session 入队。具体排队/安全边界仍需后续验证，当前没有这套自动轮转保证。
4. **旧题成果优先原地读取。** 回到原 Session 时原 thread、双图和 Artifact 不动；合法活跃 Run 按恢复入口续接，completed 阶段在原 Session 新建 Run。新增同 Session 的只读旧 Worker 成果列表/详情：校验 owner、Session、来源父 Run，返回摘要/result_artifact_id/重要 finding 来源；**不**放宽 get/cancel/send 的 parent_run_id 控制。合格 completed Worker 历史继续复用现有 resume_from_delegation_id；failed/cancelled 优先读已存证据，再新委派。
5. **首版不开放通用跨 Session 读取。** 赛事索引只让控制端找到目标 Session，不把其他题正文注入当前题。若原题线程无法安全续接，才增加显式同 owner、同 competition/challenge 的来源授权移交：选定少量只读 Artifact/摘要，保留来源 Session、Run、SHA 和低信任标记；新 Session 获得本地授权绑定或受控引用，不传任意 UUID 绕过权限。暂不必实现整份 Checkpoint/图迁移；失败路线与方法可引用，旧已确认攻击状态不直接升级成新实例事实。

可能涉及模块：`contracts` 与 `api/routes.py` 的 Session 关联字段、`persistence/tables.py` 及迁移/仓储；`runtime/commands.py` 与 Runner 控制边界的轻量轮转入口；`domain/agent_delegations.py` / `worker_progress.py` 的只读成果目录。首版不改 messages reducer、compaction、双图 Schema、Artifact 字节存储或 Worker SDK。跨 Session 移交是条件性扩展，不是选择 C 的前置要求。

## 6. 主要回归风险与最终回答

| 风险 | 必须保持的边界 |
|---|---|
| 换实例沿用旧状态 | 源码分析、方法与有条件的失败路线可复用；动态 Flag、临时凭据、地址/端口、实例存活、已解锁小问及附件版本必须重新确认。当前每题 Session **没有自动按实例代际失效**；仍可能在同题重试中误用旧状态，需明确标记来源实例和复核条件。 |
| 暂停/新 Run/悬空工具 | 复用原状态机、租约、控制版本和回执，不能用新 Run 掩盖旧未知操作，也不能把带 pending nodes 的线程直接接到不相容阶段。 |
| Worker 生命周期 | Main END 已会写旧非终态 Worker 的取消意图，后台再核对；暂停/撤销也影响旧授权。新阶段不得复用旧控制令牌，旧发现只读，不自动继续旧 Worker。 |
| 资源与并发 | 不同 Session 共享 Kali/VPN；逻辑上下文隔离不代表网络环境隔离。换题前要确认旧资源和授权边界；平台实例容量不等于可安全同时运行的题数。 |
| 跨 Session 权限 | 移交不能放开任意工件、秘密、私有历史或外部题目；同题方法复用不能混用不同比赛、实例或队伍的 Flag/凭据。 |
| 保留与召回 | 不删除旧 Session、图、Checkpoint、Artifact；仍受原有保留策略/可用性影响。摘要和检索可漏信息，引用目录比依赖模型“记得”更可靠。 |

**明确回答：** 应每道题创建独立且可复用的 Session；同一 Session 换 Run 不解决上下文污染；重试旧题回到原 Session 能复用 Checkpoint、图和证据，但不是无损回忆，也不保证未知状态自动恢复。现有持久化、原地续接、压缩归档、证据权限和合格 Worker 历史大部分可直接复用；真正缺少题目结构化定位、一次启动后的安全轮转，以及跨 Run 的旧 Worker 只读成果目录。**C 的原 Session 复用版本改动最小、长期风险最低；若限定绝对零代码，只能在调试期人工选择不同 Session，不能宣称已有整场自动切换。**
