# Session Shared Graph Awareness：P1 代码交付与隔离验收

日期：2026-11-18，北京时间。工作目录 `C:\xjs\rexak-agent`。本轮没有提交、推送、清理或回滚 Git；没有部署或重启日常控制端、Worker、Runner、Kali 服务，没有调用付费模型或真实目标。开发前的 HEAD、原有修改清单和文件哈希保存在 `baseline.json`。现有 Worker 轨迹、Skill 与 P0 双图前端修改保留。

## 1. 实现文件、核心函数和接口

以下是 P1 增量，不把工作区原有未提交修改算成本轮实现。

| 文件 | 本轮内容 |
| --- | --- |
| `src/agent_workbench/contracts/graph_read.py`（新增） | `GraphQuery`、`GraphRead`、`WorkerGraphRequest`；只读动作、过滤、展开、预算、版本和身份参数 |
| `src/agent_workbench/contracts/graph_prompt.py`（新增） | 用户确认的固定核心提示 `SHARED_GRAPH_PROMPT` |
| `src/agent_workbench/domain/graph_read.py`（新增） | `read_shared`、`records`、`overview`、`query_graph`、`adaptive`、`omitted`；单份快照、确定性索引、BFS、分页与预算 |
| `src/agent_workbench/domain/worker_graph.py`（新增） | `WorkerGraphService.handle`、`graph_signature`；复用既有委派/租约/取消守卫，无业务写入 |
| `src/agent_workbench/api/worker_graph.py`（新增） | `POST /api/internal/delegations/{delegation_id}/graph`；回环访问、HMAC、no-store，排除公开 OpenAPI |
| `src/agent_workbench/api/app.py` | 注册私有只读图路由 |
| `src/agent_workbench/tools/session_graph.py` | 新增 `graph_overview`、`graph_query`、`read_shared_graph` 和 `_read`；原 `GRAPH_TOOLS=[get_graph,update_graph]` 保持，新增 `GRAPH_READ_TOOLS` |
| `src/agent_workbench/tools/registry.py` | 同时注册维护与只读图工具，保留原 Skill 等改动 |
| `src/agent_workbench/tools/runtime.py` | 运行内首次感知标记 `graph_awareness_initialized`，不新增权威存储 |
| `src/agent_workbench/agent/middleware/context_builder.py` | 初始自适应装配、完整 wire 请求复算、超预算收缩、旧大型图投影归档、失败请求不消费初始交接标记；完整维护页不可呈现时清除确认凭据 |
| `src/agent_workbench/agent/prompts/system.py` | Main 固定共享说明；PROMPT_VERSION 20→21，其他原角色正文保留 |
| `src/agent_workbench/domain/graph_sync.py` | 新增只读图工具不计工作轮次、不进入待核对工作事件；原页确认、版本、回执、同步协议保留 |
| `src/agent_workbench/contracts/delegation.py` | 可选 `graph_access=session_graph_read_v1`，旧交接包兼容 |
| `src/agent_workbench/domain/agent_delegations.py` | 仅新委派生成只读图授权快照及 allowlist；重放不升级旧授权 |
| `src/agent_workbench/contracts/worker_evidence.py` | 新增可选 `source_operation_id` 目录过滤 |
| `src/agent_workbench/domain/worker_evidence.py` | 在既有可见性及 Session 边界内过滤来源 Operation 的 Artifact 目录 |
| `worker/src/graph.ts`（新增） | 可信控制通道、三项只读工具、初始读取；使用原生取消信号，初始化单次 1.5 秒超时后明确省略，主动查询仍可用 |
| `worker/src/graph-contract.ts`（新增生成物） | Python 契约与共享固定提示生成的 Pi 参数 Schema/文本，不手工维护第二套枚举 |
| `worker/src/pi-runtime.ts` | 只在授权任务注册图工具；首次 transformContext 动态图投影；原 Agent Loop、Skill 上下文、正常任务及委派原则保留 |
| `worker/src/task-package.ts` | 新授权字段校验，旧任务包兼容；graph_access 仅留在可信交接包，不扩大模型可见任务背景与续用历史 |
| `worker/src/evidence.ts` | list_evidence 的 Operation 来源过滤及准确工具说明；read_evidence 继续接受 Artifact UUID |
| `scripts/generate_graph_contract.py`（新增） | 从 Python 协议生成 Pi 参数 Schema 与固定共享说明 |
| `tests/unit/test_graph_read.py`（新增） | 合成图、统计、查询、环路、游标、预算、实际 Main 上下文、取消/失败恢复与历史确认隔离 |
| `tests/integration/test_shared_graph_p1.py`（新增） | 隔离 PostgreSQL、权限、多 Worker、版本、证据、原生 Main、真实 A2A/Pi/HTTP、性能与输入估算 |
| `tests/integration/test_ultra_goal.py` | 供应商取消测试先实际等待 model_call 开始，再取消；保留终态和未知用量断言，避免把初始化取消误当作供应商取消 |
| `worker/test/graph.test.ts`（新增） | 身份固定、只读工具、错误降级、原生取消、动态内容不污染系统/持久历史 |
| `worker/test/graph-a2a-server.ts`（新增） | 无害假供应商；真实原生工具闭环、跨版本读取、物理请求规模和 HTTP 延迟证据 |
| `docs/decisions/0027-shared-graph-awareness.md`（新增） | P1 决策、预算/一致性/授权/证据及兼容边界 |
| `docs/implementation-status.md` | 追加有实际证据的 P1 状态，不覆盖既有状态记录 |
| `reports/shared-graph-p1/` | 本报告、基线、Schema、Prompt 审计、测试 XML/日志、性能及隔离运行回执；精确哈希见最终 manifest |

`domain/session_graph.py`、原持久化模型、迁移和 P0 前端源码本轮均未修改。公开 OpenAPI 与现有 `web/openapi.json` 相等，不需要覆盖已有生成类型。

## 2. 功能完成与明确语义

- **graph_overview**：完整计数四种 Relation.status、四种 Attempt.outcome 和有效跨图引用状态数；分类样本只筛 hypothesis/refuted/success/blocked/unknown，按真实持久化 ID 稳定排序。补齐所选边的真实端点及端点状态所引用的 Entity；State 不增加 source_refs。返回 displayed/total/omitted、每类数量与后续查询条件。没有“最重要漏洞”或“最佳路线”评分。
- **graph_query**：information/attack/both、nodes/edges/both、多个 ID、已有文本字段字面关键词、状态/结果、分页；默认一跳，方向和最多四跳可选；支持自环、双向边、平行边、多路径、环路、跨图 entity_refs 及反向引用。未出现在概览中的对象可独立查询，空结果明确返回 0。
- **一致性和响应预算**：每页默认 40、最多 200 个对象，最多 64 个种子；256–8192 估算 Token 响应预算，整对象放入。首对象仍不能容纳时明确 `result_exceeds_budget`，不能返回伪完整对象。游标绑定 Session、查询、开关和 revision；旧版本返回 stale_revision/stale_cursor，不能暗中拼接跨版本结果。可改变页大小及预算，不改变快照身份。
- **自适应读图**：完整序列化图在本次预算内返回 full，否则逐步收缩确定性 overview；仍放不下返回 omitted。极低预算只保留最小协议元信息和入口，不伪装为完整图。Main 用已有完整请求估算并再次计入 JSON 嵌套转义开销；Pi 按自身 context_window 扣除实际 max_tokens 后保留 10% 余量，对包含原生 System/工具声明的完整发送视图按 UTF-8/3 估算，再预留图 JSON 转义和消息框架空间，避免重复扣旧工具额度。旧的非图任务仍用原字节检查。两者没有共用固定的“节点数阈值”。
- **Main 接入**：任务开始时动态感知；固定系统前缀稳定，之后自主调用工具。原 get_graph/update_graph 的输入约束和维护工具集合保持，GraphReview 仍只使用维护工具。新的纯读取不调用 graph_context。
- **Worker 接入**：直接自主读图，通过新委派的显式快照授权和既有控制端通道，不能选择另一个 Session、URL 或凭据。查询前检查远端 running 身份及本地 Session/Run/委派关系、owner、generation/control_version、租约、撤销和取消，按既有锁顺序排序，结束再检查租约。没有图写入动作，也没有给 Kali 增加模型 Key/数据库凭据。
- **证据衔接**：图只返回结构和 source_refs。artifact 引用进入已有 read_artifact/read_evidence；Worker 的 operation 引用先经 list_evidence(source_operation_id=UUID) 获取允许的 Artifact，再读正文。目录为空就保留不可用，不宣称任意 Operation 都可直接读。Main 用 search_history(kind=operation,query=UUID) 查看记录。来源存在不证明技术结论。
- **历史维护兼容**：完整维护页放不下时不保留 page_id，不调用 present_page；overview 不确认历史。pending_page、expected_revision、已呈现页检查、原子 update_graph、提交回执和 GraphReview 按原协议继续。
- **Prompt**：核心说明沿用用户第九节，唯一文字适配是预算不足时明确 omitted。没有新增 Plan、Reflection、Graph Assessment、每轮读图、遍历全图或 Main 中转要求。[实际全文及工具/动态模板审计](prompt-audit.md)。

## 3. 测试与运行证据

测试按类别和源码轮次记录，不将重叠用例相加。

- 冻结依赖：`uv sync --frozen --all-packages --group dev` 通过。
- P1 最新隔离专项：`uv run pytest tests/unit/test_graph_read.py tests/integration/test_shared_graph_p1.py tests/integration/test_ultra_node_suite.py -q`，52 passed / 0 failed / 0 skipped；含 36 个 P1 单测、15 个 P1 隔离集成及 1 个 Node 套件启动器。见 `p1-isolated-final.xml/log`。
- 原图维护、GraphReview、只读 API、WorkingContext/上下文及缓存定向回归：`final-validation.xml/log`，100 passed / 0 failed / 0 skipped；随后维护工具集合分离及初始化取消边界又经原冻结 Schema/供应商/Stage5 场景补验。失败过程和修复记录均保留，没有把先前失败计为通过。
- 隔离 PostgreSQL 下 Worker 全套：`tests/integration/test_ultra_node_suite.py` 启动原生 Node 测试，60 passed / 0 failed / 1 skipped，见 `node-verified-batch-2.log`；此前 `node-isolated.log` 为新增任务背景保护测试前的 59 passed / 1 skipped。跳过是既有主动损坏 schema 的测试。无数据库的 npm test 则为 49 passed / 0 failed / 12 skipped，不能混作数据库全套结果。
- 前端：`npm --prefix web run build` 通过；在 `web` 目录执行 `npx vitest run`，65 passed / 0 failed / 0 skipped，9 个文件。仅构建包体大小警告；P0 前端源码与基线哈希相同。
- 静态：Pyright 0 errors/0 warnings；`uv run ruff check src executor/src tests scripts evals` 通过；`uv run python scripts/check_encoding.py` 通过。全仓 `uv run ruff check .` 报 453 项既有 `_ctf`、`work` 等目录问题（日志保留），未擅自修理无关文件，不能标成全仓 Ruff 通过。
- 最终完整后端回归：183 个单元/集成模块分为三个互不重叠的 61 模块分区，各自创建独立 PostgreSQL 与数据目录，并行执行。456+458+449=1363 passed / 0 failed / 3 skipped / 3 deselected；单元 764 passed、3 skipped，隔离集成 599 passed、0 skipped。最长一批 212.92 秒，单批时间不相加作为墙钟。实际完整命令和路径分区见 regression-batches.json；每批命令为 uv run pytest <该批61个模块> -m "not real_model and not real_executor" -q --junitxml=...，最终证据 regression-verified-batch-1/2/3.xml/log。两项 Windows 符号链接和缺少可选 tsec_benchmark 依赖共 3 跳过；3 项真实模型/执行岛标记按用户范围排除。没有付费模型调用。

真实运行态隔离验收使用独立 PostgreSQL、独立控制端端口、官方 A2A SDK 和原生 Pi，假供应商只拦截 fixture URL；执行图查询及无害文本证据读取，无真实攻击目标。`runtime-recap.json` 记录：初始 overview；Worker 主动关键词找到 unlisted entity；沿 entity_refs 找 AttackState，再展开 Attempt 并 read_evidence；Main 用真实 update_graph 从 revision 7 更新到 8；Worker 重新 overview 读到 8。所有图读前后 document、revision、reviewed_seq、completed_rounds、next_sync_round、missed_syncs 与图回执数量不变，只有 Main 的显式更新修改图。

Main 的官方 create_agent 假模型闭环另验证了初始 overview、Entity 查询、跨图状态及 Attempt 查询；多轮固定 System 相同。不同委派身份并发读取返回同份快照；跨 Session ID、旧授权、已完成委派、过期租约、取消、暂停、权限缺失、控制版本变化均有拒绝测试。图读取失败降级及正在读图时的原生取消经过 Pi 测试。

## 4. 性能、上下文与工具成本

精确数据来自 `performance.json` 与 `runtime-recap.json`，性能表采用最终完整回归中最后一次实际测量。数据集只有通用合成实体、关系和状态转换；“对象总数”是两个图的 nodes+edges 总和。

| 合成对象总数 | 完整图字节 / 图 Token 估算 | 概览字节 / 图 Token 估算 | 完整请求输入估算 full → overview | DB+序列化中位延迟 read / overview / query（ms） |
| --- | --- | --- | --- | --- |
| 32 | 3862 / 1288 | 5266 / 1756 | 10438 → 10999 | 4.471 / 4.339 / 5.461 |
| 1600 | 172830 / 57610 | 9248 / 3083 | 75646 → 12563 | 35.798 / 37.412 / 34.79 |
| 8000 | 868030 / 289344 | 9258 / 3086 | 343646 → 12566 | 161.058 / 163.545 / 160.044 |

原生 Pi 实际发送的六个物理请求体字节数：23949, 13947, 14995, 16698, 17982, 28974。按同一 UTF-8/3 方法估算整个请求体输入量：7983, 4649, 4999, 5566, 5994, 9658；不使用假供应商回传的固定 usage 作为实测 Token。

真实本机 HTTP 只读图通道耗时（含身份核对与数据库访问，ms）：155.326, 66.913, 61.229, 63.435, 80.704；所有返回 HTTP 200。

Token 均为项目既有 UTF-8 字节估算，完整请求还包含固定系统提示、工具 Schema、用户消息、框架开销和 JSON 转义。不是供应商 tokenizer、账单或模型效果证据。小图的概览元数据可能比完整图更大，因此自动选择 full。

查询数量和超限规则见第 2 节。性能测量为本机隔离数据库读取并序列化响应，五次中位数；另有真实本机 HTTP 图通道五次延迟。并行运行其他回归会影响延迟，不声称生产吞吐或压力测试结果。

原生 Pi 验收共 6 次假模型请求：3 次 graph_query、1 次 graph_overview、1 次 read_evidence，随后最终回答，即 4 次自主图工具、1 次证据工具，比单次直接回答多 5 次模型请求。初始图交接没有额外模型调用。这个数量由合成模型脚本决定，不能当作真实模型必需轮数或收益结论。

## 5. 兼容性、数据保留和部署边界

- 不新增数据库或迁移，不转换、删除或合并旧图记录；继续原 JSONB 文档、独立 revision 和提交回执。全新空 Session 的只读访问不会创建图行。
- 原 get_graph/update_graph、冻结写入 Schema、来源校验、重放、revision 冲突、pending_page/page_id、未呈现页拒绝和 GraphReview 均有回归；新概览与查询不推进历史确认。
- 原 create_agent 与 Pi Agent Loop 保留，没有 Planner、总结 Agent、专用 LLM、第二份权威记忆或 Worker 共同写图。
- P0 前端源码、桌面 `start-workbench.cmd` 未修改，公开 OpenAPI 没有变化。Skills、Worker 轨迹、候选发现、委派架构和运行控制继续原实现；本轮只在原通道接入读图。
- 只读 Docker 核对：Kali 已安装 27 个 Executor Python 文件与本机一致，0 个差异，见 `entry-executor-inspection.json`。执行端未因 P1 改码，保留现有进程。原桌面入口仍指向既有启动脚本。
- 用户本轮明确禁止生产部署，因此没有通过桌面入口启动日常新服务，也没有替换生产 Worker/控制端进程。构建成功不代表生产进程已加载 P1；实际接入只在隔离服务中验证。

## 6. 限制与未执行项

1. 真实模型、真实目标、真实攻击和生产服务部署均 NOT_RUN；没有效果提升结论，不自动进入 P2。
2. PostgreSQL JSONB 仍需读取当前 Session 的完整文档，再做程序过滤；8000 个对象的读取成本有实际记录。没有新增图数据库或索引缓存，本阶段不声称超大图压力测试通过。
3. 关键词是字面子串；没有语义召回或可靠时间排序。游标是当前 revision 的分页身份，不保留跨 revision 历史快照。
4. 初始化通道暂不可达或超时时，Pi 只明确省略初始正文；后续仍由模型决定是否再查询。最小 omitted/错误协议元信息不等同于零字节响应。
5. Operation 仅能解析到既有授权证据目录，没有任意 Operation 原始终端/HTTP 正文直读能力；缺少可读 Artifact 的来源保持不可读。
6. 图引用和程序校验不独立证明模型写入的技术判断；没有事实审批、合并或自动可信度提升。
7. 只验证了固定 System 与不可变前缀协议；没有测量真实供应商缓存命中率。预算不足时的必要历史归档可能减少相应前缀命中。
8. 全仓 Ruff 的既有无关目录问题保留。完整回归中第三方序列化/record_property 警告与实际失败数分别报告。

参考资料：开发前阅读 AGENTS.md、当前 diff、0016/0021/0024/0026、双图及 Stage5/外部 Skill 交付记录和当前 implementation-status。分类索引参考 [Sliver_Lightweighting 的 room-graph.ts](https://github.com/Blue-And-White/Sliver_Lightweighting/blob/main/packages/host/src/room-graph.ts) 的概览/分页入口思想；未采用其节点类型、时间排序或重要性分类，按 Rexak 现有字段独立实现。


## 7. 修复过程与最终冻结

前两次单进程全量分别出现 6 和 2 个失败，保留原始日志，不计入最终通过。第一轮分批完整验证发现一个 16k 八工具误拒绝。最终修复保留原维护工具集合、清除未呈现页凭据、统一真实序列化预算单位并避免重复扣工具预留；供应商取消测试先建立 model_call 已开始的前提。Skill 发布→Worker 历史续用和八工具场景连续组合验收 17 passed，未清空 Skill 库、未改 Skill 模块、未放宽实际模型窗口。最终重新执行三批全部模块零失败。

最终 Git HEAD 与基线一致，303 个基线源码文件未改动，P0 前端源码全部保持原哈希，没有删除基线文件。精确代码/测试/文档哈希与报告清单见 source-manifest.json；本报告及 docs/implementation-status 的最终追加不改变已验收运行代码。

初次重定向日志含非 UTF-8 字节，原件保留为 regression-original-output.bin，regression.log 提供显式 UTF-8 说明；没有猜测或静默转码，失败详情另有 UTF-8 XML。最终验证日志均为 UTF-8。
