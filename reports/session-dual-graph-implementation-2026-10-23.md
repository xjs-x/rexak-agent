# Session 双图实现与验收（2026-10-23）

状态：生产实现已落地，最终回归结果见下方验证记录。未调用真实模型、未访问靶场、未注入既有靶场答案、未推送 GitHub。既有两份事实报告保留原文。

## 1. 六阶段实施摘要与实际架构

| 阶段 | 实际修改 | 迁移/权威 | 验证 |
| --- | --- | --- | --- |
| 一 | contracts/session_graph.py；persistence/tables.py；domain/session_graph.py | 新增 app.session_graphs、app.session_graph_receipts；迁移 b903eaf18201 | 空图、批量对象、引用、持久化、冲突、隔离、事务回滚 |
| 二 | tools/session_graph.py；tools/runtime.py；tools/registry.py；tool_dispatch.py | 稳定 Run+ToolCall 回执；Session 行锁后锁 Run | 官方 create_agent 读写图后自然结束；来源、重放、迟到控制拒绝 |
| 三 | domain/graph_sync.py；middleware/working_context.py；context_builder.py | Session 表事件序号为阅读游标；图和已呈现区间同事务确认 | 五轮、空确认、忽略提示、异步结果、恢复去重 |
| 四 | tools/registry.py、history.py；agent/working_context.py；system.py、work-records.md | 旧表、旧领域函数、显式历史检索保留 | 默认工具隔离断言；旧模式预算/焦点兼容回归 |
| 五 | integration/test_session_graph.py；unit/test_session_graph_contract.py | 无新的外部服务、无第二执行主循环 | 真实 PostgreSQL、真实 Saver 重连、真实 GuardedSummarization 替换、脚本模型；非自主效果实验 |
| 六 | 本报告、实际工具 Schema、决策0016、implementation-status | 原桌面入口与 Kali 部署核对 | 见验证与部署记录 |

以上源码路径均相对于 src/agent_workbench/。双图是 Session **领域记忆**，不是 LangGraph 执行拓扑；执行消息和 PlanStep/CurrentFocus 仍以 checkpoint 为权威。唯一 create_agent 模型—工具循环保持，未引入 Planner、Reflection Agent、业务完成门禁、固定攻击流程、额外模型请求。

### 实际对象

- Entity：程序生成 id；模型填写 label、source_refs。
- Relation：id、from_id、to_id、relation、status、source_refs。status 为 observed/hypothesis/refuted/superseded。
- AttackState：id、summary、entity_refs。
- Attempt：id、from_id、to_id、action、outcome、source_refs。outcome 为 success/negative/blocked/unknown，允许自环、多操作来源。
- 字段长度：label≤240字符；summary/relation/action≤400字符；每对象至多32个来源/实体引用。这是单条记忆的精炼边界，不是任务时长或成本限制。
- 来源格式严格为 operation:<UUID>、artifact:<UUID>。必须存在于当前 Session；工件必须 available、非 secret、实际文件可读，其已知原始 Operation 也必须属于当前 Session。来源检查不等于漏洞语义验证，回执明确 semantic_verification=model_judgment。

session_graphs 存 session_id、revision、document、reviewed_seq、completed_rounds、reviewed_rounds、next_sync_round、missed_syncs、创建/更新时间。document 只含两图的 nodes/edges；get_graph 不生成新语义对象。不同 Session 无默认互读接口。

session_graph_receipts 以 session_id+request_id 为主键，保存 digest 和 receipt。图修订 receipt 保存 before/after 快照及结果；轮次、提示展示和真实执行来源投影也用各自前缀保存去重身份。旧边修改的历史来源保留于修订快照，不改 Operation/Artifact/Job 原件；没有删除旧记录的迁移。

## 2. 模型可见的两个工具

完整实际 JSON Schema：`reports/session-dual-graph-tool-schema-2026-10-23.json`（由 convert_to_openai_tool 直接导出）。

```python
get_graph()
update_graph(expected_revision: int, operations: list[GraphOperation])
```

Runtime、Session、Run、ToolCall ID 均由框架注入，不在模型可见参数中。

GraphOperation 是按 op 区分的联合：

| op | 身份字段 | graph | data |
| --- | --- | --- | --- |
| add_node | temp_id | information/attack | Entity/AttackState 语义字段 |
| update_node | id | information/attack | 替换该对象的完整语义字段 |
| add_edge | temp_id | information/attack | Relation/Attempt 语义字段 |
| update_edge | id | information/attack | 替换该对象的完整语义字段 |

同批可先声明节点再引用临时 ID，也允许前向引用。程序生成稳定 UUID5、验证所有引用后一次提交；返回 revision、id_mapping、reviewed_seq。错误会说明来源、对象或版本问题；ToolDispatch 按已有有限错误反馈返回模型。同一批多个 update_graph 在派发前拒绝。无需重新传整张图。空 operations 合法并有独立修订/确认记录。

get_graph 返回稳定 ID 排序的完整当前图，不自动抓取或执行工具。关闭 attack 对照开关时只返回信息图。图中值写入、读取均经过现有 redact_api_value；短文本依然可能包含无法由通用模式识别的秘密，因此模型提示同时禁止存放秘密、原始载荷与长输出。程序没有宣称通用脱敏能够识别任意无标签秘密。

## 3. 五轮同步、游标与恢复

WorkingContextMiddleware.before_model 在最近 AIMessage 的全部 ToolCall 已有 ToolMessage 后，使用稳定 AIMessage.id 记录一次逻辑工具决策。持久回执跨 Segment、Run 和进程重建去重；摘要调用、格式恢复的物理重试不产生新轮次；纯 get_graph/update_graph 批次不计探索轮次。并行工具属于同一条 AIMessage，故只计一次。自然最终回复没有工具调用，不为补计轮次再次调模型。

默认 graph_sync_interval=5。第五轮结算后，下一次决策的 WorkingContext 包含完整双图、版本、自上次确认后的真实执行事件页和来源引用。普通轮次只有版本、轮数和简短召回说明，不注入完整图。同步内容只属于动态请求视图，不写 Messages。get_graph 的主动工具回执仍遵守正常消息与归档机制。

待核对历史按 events.session_seq 排序，每页最多200个会话事件；明确 through_seq 和 remaining_events，不把 UUID 排序当作时间，也不把未呈现页视为已核对。页内只呈现工具/操作/Job 元信息，不复制 HTTP 原文、载荷或 stdout。Operation/Job 最新持久状态按内容指纹补投影为同事务 Session 事件，覆盖原展示事件漏写、unknown 和后续异步状态变化；指纹用于去重，事件序号用于顺序。

update_graph 只确认本次实际展示的区间；图、回执、reviewed_seq 在同一业务事务提交。失败不推进游标；同请求重放返回原回执，参数变化拒绝。普通主动更新未收到同步视图时不会假装确认历史。工具执行、图写入和自然结束仍是独立边界。

模型忽略提示时不标成功；保留区间与未确认展示记录，按下一周期再提醒。图专用调用不反复增长探索计数。没有无限重试、专用同步模型、GraphGate 或图完成审批。暂停/取消/控制版本和租约变化在提交事务内重查并拒绝迟到修改。

图超出 graph_context_chars（默认24000字符）时明确报告未完整呈现，原图不裁剪；仍可 get_graph 召回；若完整工具回执超预算，沿用现有归档指针和 read_artifact 分段读取路径，明确为归档而非声称返回完整图。ContextBuilder 也按最终实际请求预算检查，必要时移除本次完整图视图并清除确认凭据，保留明确的溢出说明。GuardedSummarization 不改双图；其原预算估计与最终 ContextBuilder 并非完全相同，最终请求预算保护仍有效。

恢复边界：同步展示凭据保存在本轮运行依赖中。若在模型提交与工具执行之间重建进程、无法恢复该凭据，则保守保留待核对区间，不凭一个 update_graph 推进未确认游标；已提交同调用的回执仍可重放。历史不丢，但可能需要下一周期再确认。

## 4. 原模块退出与对照配置

- 默认不注册 record_observation、record_lead、propose_finding；保留函数/表/报告导出和显式 kind 历史读取。
- 新模式 WorkingContext 不读取 Lead/Finding 核心目录；保留必要待执行 Job 和只读 Session 记忆视图。
- search_history 默认综合查询跳过旧领域类型，显式 kind 仍可访问历史。
- blind_test 默认 true，关闭 knowledge 组（search_memory/propose_memory/record_memory_usage/search_methods）；旧数据库和项目记忆未删除，也不会自动填入新图。
- session_graph_enabled=false：回到旧目录/旧工作记录工具，仍受 blind_test 隔离。
- graph_attack_enabled=false：仅信息图；已有攻击图不删除、不通过本对照入口修改。
- graph_inject_every_round=true：每轮注入，用于成本对照；默认 false。
- graph_sync_interval 可调。以上为 WORKBENCH_ 前缀环境配置，未加入新设置 UI。
- PlanStep、CurrentFocus、执行上下文身份和原授权系统未改数据合同。FinishGate 不恢复，Runner 自然 model_finished 分支没有增加图条件。

## 5. 自动化验证

验证结果：

| 命令 | 结果 |
| --- | --- |
| 阶段一 `uv run pytest tests/integration/test_session_graph.py -q`（当时1项） | 1 passed |
| 阶段二同文件（当时6项） | 6 passed |
| `uv run pytest tests/unit tests/integration tests/recovery -q -m 'not real_model and not real_executor' --junitxml=data/session-graph-tests-final.xml` | 765 passed、2 skipped、1 deselected，252.33秒；16个测试替身序列化警告 |
| 最后补入未确认事件保留保护后：`uv run pytest tests/integration/test_event_retention.py tests/integration/test_reports.py tests/integration/test_session_graph.py tests/unit/test_session_graph_contract.py -q --junitxml=data/session-graph-final-targeted.xml` | 25 passed，16.96秒；其中双图专项19项；6个测试替身序列化警告 |
| `uv sync --frozen --all-packages --group dev` | 91包核对通过 |
| `uv run ruff check .` | PASS |
| `uv run pyright` | 0 errors / 0 warnings |
| `uv run python -X utf8 scripts/check_encoding.py` | PASS：536个文件，UTF-8无BOM、无乱码 |
| `pnpm build`（web目录） | TypeScript检查及Vite构建通过 |

25项定向测试与全量765项有重叠，不相加宣称790个独立测试。最后的生产变更只涉及事件清理保护，未再重复完整252秒回归；该改动及原报告/保留路径已单独复验。Windows符号链接权限不足跳过2项；真实模型用例1项按标签排除。真实模型/真实Executor攻击动作 NOT_RUN。

首轮回归发现旧测试替身没有新增配置、两处默认工具断言仍要求 search_methods；已明确旧模式测试配置并按盲测新默认修订断言，保留显式 knowledge=True 兼容断言。没有删除失败测试。另修复新测试对 get_graph ToolMessage 的索引断言。

所有数据库测试使用随机隔离 PostgreSQL 测试库及临时工件根，不访问真实模型/靶场。脚本模型只能证明协议行为。

覆盖：空图/普通资料空同步；四种 Attempt 结果与自环；多来源合并；negative 历史与后续 success 共存；非法节点、跨 Session/伪造来源；并发版本竞争；相同调用重放/参数冲突；提交前故障回滚；五轮完整工具计数与恢复去重；后到 Job 状态；官方图读写后自然 END；PostgreSQL Checkpointer 每个工具边界重连；真实摘要中间件替换消息后双图仍可读取；默认工具隔离；现有暂停恢复/自然结束/压缩回归。

测试限制：本轮不证明真实模型会选择重要实体、正确合并 Attempt、正确理解否定结果或抵抗所有提示词注入。图语义不增加独立核验模型。现有摘要归档测试与图保留测试共同覆盖存储边界，但不是一次长真实模型实验。

## 6. 成本与维护代价

离线实际注册工具统计，使用同一 compact JSON 序列化口径；输入 Token 不是供应商账单。

| 指标 | 修改前兼容集合 | 新默认 |
| --- | ---: | ---: |
| 工具数 | 53 | 48 |
| 完整工具 Schema 字符 | 38958 | 37297 |
| UTF-8 字节 | 51175 | 47464 |
| chars/4 估算 | 9740 | 9325 |
| UTF-8 bytes/3 估算（旧报告口径） | 17059 | 15822 |

新增图工具2个，Schema 5491字符/5819字节，chars/4约1373。默认总数下降来自旧领域入口和跨任务经验入口退出，不能把工具数量当能力提升。

普通空状态记忆投影在定向测试中约94个 chars/4 估算 Token；同步轮额外开销随完整图与事件页增长，受24000字符资源提示边界与最终请求预算约束。不能据此给出固定的真实 Token/费用。get_graph 调用返回完整图；update_graph 回执只含版本、ID映射和游标。更新工具会消耗正常工具轮与后续模型推理，但程序不额外调用一次专用模型；模型可以直接结束。

存储：空双图 JSON 约百字节；每次图修订保留 before/after，成本随图大小线性增长，累计历史可能二次增长。每个逻辑轮次、执行状态指纹和提示展示各增加回执；本版未设计历史压缩/重要度评分。来源补投影当前扫描整个 Session Operation/Job，属于首版可维护实现，超长 Session 的查询/存储增长需要后续实测。

## 7. 部署验收与历史保护

实施前真实库10个Run均completed/cancelled，无活动租约；Session=10、Artifact=526、Operation=208。备份 backups/20261023T021017330659Z 校验936个文件通过。已对真实库执行加法迁移 b903eaf18201，没有删除旧表/工件或清空卷。

原桌面 Rexak Agent.lnk 指向本仓库 start-workbench.cmd，已由该入口启动。API健康200、console/入口200；API与Runner日志的已加载指纹均为 loaded-minimal-loop:aed81411cb6f666b5beed035277f0672cab84ff8，prompt_version=14。该指纹范围是规划/图入口与提示，并不冒称整个进程字节码。已提供的JS/CSS与web/dist逐字节哈希一致。最终Session=10、Artifact=526、Operation=208，10个Run的状态与control_version保持原值；session_graphs=0，未为真实历史伪造图或发起真实任务。

本地复核来源（均在ignored data下）：session-graph-controller-check.json、session-graph-executor-check.json、session-graph-tests-final.xml、session-graph-final-targeted.xml、session-graph-cost.json。Kali已安装23个Python源码哈希与本机一致，身份正确、active_jobs=0、能力预检正常，boot_id=385746-db639a43a8e9；执行端本轮没有代码变更，保留原进程。

## 8. 风险与真实验证准备

系统具备确定性环境下验证双图协议的条件。真实实验由用户执行；比较无双图、信息图、双图、每轮注入和五轮同步时，应锁定模型、权限、预算与初始状态。

优先观察模型是否自然维护图、失败路线是否被适当保留、新证据是否修正关系、成功后是否按目标及时结束，以及同步/工具 Schema 的实际 Token 开销。图不等于漏洞数据库或独立证明，不开发评分、自动语义归类、跨 Session 学习或图 Planner。

重要限制：全文图可能超出模型安全预算；当前选择明确告警并保留原图，不自动压缩。普通无标签秘密的通用识别、任意恶意文本对真实模型的影响、极长 Session 的全量扫描与快照成本仍待验证。事件清理已增加双图未确认区间保护：预览与实际删除均排除 reviewed_seq 之后的事件；长期未同步的 Session 会相应增加事件保留成本。
