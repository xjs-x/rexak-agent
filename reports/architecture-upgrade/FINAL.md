# rexak-agent 通用自主多智能体架构升级交付

日期：2026-11-29。正式实施，未 commit/push。本文最终检查数量以 [TESTS.md](C:/xjs/rexak-agent/reports/architecture-upgrade/TESTS.md) 的交付记录为准。

已完成跨 Worker 过程检索、中间观察、定向消息、Main 变化反馈与显式休眠、选择性工具装配、MCP Client/Server、Skill 依赖及必要 Web 适配。**本轮证明这些机制可以形成真实协作；没有证明新版本在一般任务上必然更快、更省 Token 或成功率更高。**

## 基线、范围与续研

| 项目 | 当前 Commit | 工作树与处理方式 |
|---|---|---|
| `C:/xjs/rexak-agent` | `94bd7317210ebeb62276554e7d2cafb268adaee2` | 基于原有大量未提交修改实施；保留历史修改，未切换提交、清理、commit 或 push |
| `D:/baize/BaiZe` | `db6dc2c83e1815012087dfa63168c6718d076e2f` | 全程只读，结束时仍干净；未 clone、pull、更新或移植内容 |

读取了 AGENTS.md、0030/0031、implementation-status、consistency-20261128 及近期协作/inline/context 验收，以及 Astra、Sol、DeepSeek 三份本地报告。以工作树及新测试裁决建议，未机械采用报告交集。初始/当前指纹见 baseline.json、current-manifest.json；HEAD 本身不代表本轮实际代码。

两次续研均使用真实额度恢复时间加约5分钟、COUNT=1、当前会话 heartbeat。第二次计划12:08:24，实际12:08:46接手；检查源码指纹无漂移后继续。任务ID rexak，绑定会话 `01a2233c-57aa-7f20-8c88-bce37dc6ba6b`，提示明确指定本项目工作目录；没有另建工作树。任务已执行并删除，详情 RESUME.json。没有无限重复排程。

## A. 架构变化与工程能力矩阵

```mermaid
flowchart LR
  M[自主 Main] --> W[独立 Pi Worker]
  W --> Q[按需过程查询]
  W --> O[候选观察]
  W --> I[同伴 inbox]
  Q --> E[Operation / Artifact / 可见事件]
  O --> C[原协作日志]
  I --> C
  C --> V[重要 MissionEvent]
  V --> M
  M --> S[官方 END / 休眠]
  X[外部 MCP 能力] --> P[官方 SDK / 原 Operation]
  P --> E
  A[外部 Agent] --> F[MCP Server 领域门面]
  F --> D[现有 Mission / Work Item / 控制服务]
```

| 能力 | 交付判定 | 实际变化、验证边界 |
|---|---|---|
| Main 自主亲自执行、委派 | 已实现，保留 | 真实 Main 写/列文件；真实 Pi/Kali 完成内联及独立工作 |
| Main/Worker 独立生命周期 | 已实现，修正 sleep 接口 | 真实修复后3个 Main Run、2个 Worker、Mission completed |
| Work Item 创建、认领、inline、依赖/取消 | 功能等价，保留核心 | 未重造任务市场；新增 MCP 执行归属和未决结算适配 |
| 跨 Worker 过程与原件检索 | 已实现 | 统一读投影，无新 trace 权威存储；分页、覆盖预算、来源及回读收据 |
| 普通观察、假设、反证、推断 | 已实现 | 候选类型可见；重要性决定 Main 事件，普通观察不强制唤醒 |
| Worker 定向消息 | 已实现 | 实际 inbox consumed；不证明模型必采纳，不自动广播 |
| Main 全局变化反馈 | 已实现 | 请求视图整体替换；真实 C 未证明决策质量优于基线 |
| 工具描述/查询/选择性装配 | 已实现 | Main/原生 Pi 可达、恢复与拒绝检查；总成本收益未证明 |
| 自定义命令/模板/脚本 | 功能等价，部分管理能力 | 复用 Execution Template、Skill Script 和 Executor；未新增通用工具设计器/Worker模板CRUD |
| MCP Client | 已实现的范围见 G | stdio、Streamable HTTP、工具和资源、会话保持、角色快照、原件与 unknown |
| MCP Server | 已实现的范围见 G | HTTP 领域读取/资源及控制；没有第二套调度器 |
| 用户 Skill 库 | 功能等价并扩展 | 原根目录、发布、版本、渐进资源保留；新增可选工具依赖与权限交集 |
| 图、事实关联、长期记忆 | 保留成熟实现 | 不复制 BaiZe 图/经验表；完整回归及图专项，不声称记忆效果提升 |
| 结构化成果、报告、导出、Verification | 保留成熟实现 | 成果/来源仍走既有 Artifact/ReportService/Verification；未加固定 Goal Gate |
| 模型供应商及用量 | 保留并实测 | 使用既有百炼绑定，保存供应商 Token 回执；没有独立账单金额核验 |
| 协作/配置前端 | 已实现适配 | 原任务台与 React 组件；实际浏览器验证 MCP 与目录 |
| 广泛领域效果、规模化性能 | 需要进一步验证 | 本地小样本不能代表复杂真实业务或靶场结果 |

## B. BaiZe 借鉴成果

| 参考机制与真实位置 | 本轮吸收 | 未采用或适配原因 |
|---|---|---|
| `D:/baize/BaiZe/agent/tools.go:1895` get_worker_trace、`:2004` search_all_worker_traces、`:2053` list_worker_traces | 目标索引→短命中→按步骤/原件下钻；让 Worker 自主发现同伴工作 | rexak 已有 Operation/Artifact/可见事件，不复制其执行过程存储 |
| `D:/baize/BaiZe/agent/assembly.go:42` AugmentTools、DeferredInfo | 工具目录、按需揭示、角色能力装配与生命周期清理 | 适配官方 create_agent/Pi，不引入其 Agent 主循环 |
| `D:/baize/BaiZe/server/mcp_server.go`、mcp_server_tools.go、mcphttp/client.go | MCP 对外门面复用既有领域，外部能力按标准连接 | 使用官方 Python SDK，支持标准 stdio/Streamable HTTP 和资源；不复制手写 JSON-RPC |
| BaiZe Skill/平台工具及探索状态组织 | 依赖诊断、来源关联、变化摘要 | rexak SkillService 已等价；不导入内容，不复制 Planner、探索调度器或全图注入 |

参考仅用于个人本地技术研究；没有复制 BaiZe 源码、Skill 内容或整套前端。未来实际直接复用时再按原许可证处理，本轮不开展许可/上游身份专项。

## C. 跨 Worker 过程检索

调用链：Main 的 list_worker_traces/search_worker_traces/get_worker_trace，或 Worker 的 query_worker_traces(action=list/search/get) → 同一 `domain/worker_traces.py` → 现有数据读取 → 摘要/来源 → read_artifact/read_evidence 回读原件。

- 索引包括目标、状态、时间、Delegation、Work Item、Operation。步骤读取涵盖可见事件、工具台账、输出工件、长正文归档及观察/消息。
- 失败、unknown、模型输出和候选观察保留各自状态，不把摘要当 verified。第一层不广播全部历史，详情按需读取。
- keyset 游标绑定任务/过滤条件；每页最多20项、最多5个具体步骤引用，响应/扫描预算有明确 coverage、truncated、skipped_sources。空页仍有游标时可续查；这不是无限全文搜索引擎。
- 同 Mission/Session 授权、历史 Run 回退、HMAC/当前执行身份复用原证据通道。旧委派不自动回填新权限。Worker 真正读取原件后才产生可引用读取收据。
- 原生 Pi 检索到同伴未上报的 `CANCELLED_WEDNESDAY` 长输出并读取原件；真实模型 B 组也实际查询同伴过程。最终原件仍以 Artifact 哈希及 source_operation_id 为准。

## D. Agent 协作与工作接力

publish_observation 提供 observation/hypothesis/refutation/inference，不提供“模型自述直接确认”的入口。普通记录留在现有协作日志供检索；important 变更进入 MissionEvent。证据引用继续校验“实际读过或产生过”。

send_worker_message 使用同任务有效身份，目标需仍可接收；来源身份写入 payload，复用原消息序列、持久投递、inbox 和消费回执。未新增 Broker。消息只携带有关摘要和引用，不能扩大权限或接管目标工作。真实消息在 `ultra_worker.messages` 为 consumed，接收 Worker 的可见历史包含同一 message_id；控制侧当时 queued 是尚待对账的投影，不当作丢失或采纳证明。

Work Item 的自主扩展/认领/原子 inline/独立执行保留。提示与工具目录明确：先查相关工作，创建时给清楚目标、背景、来源和交付条件；接手者可沿 trace/Artifact 找到原件。没有自动语义去重器，也没有每个工具调用生成新任务。

普通信息可直接从 Worker 到同伴，Main 保留重要事件和全局决策职责。消息组额外尝试向已结束同伴回信，被409拒绝；没有自动重派、转广播或偷偷改为 Main 消息。

## E. Main 全局变化与休眠修复

mission_changes 投影上次决定、Worker/Work Item 状态计数、近期候选观察及来源。事件每批16条，Checkpoint 已有事件先在 SQL 排除。全局摘要由现有 host_context_update 整体替换，不作为每个事件的第二份持久正文。get_mission_changes 可显式刷新。

真实实验复现并修复了更实质的缺陷：原 Main 两次提交 sleep，DB 显示 sleeping、共53次采样，却仍在同一 Run 调用了24次模型，最后自述“已恢复”。这不是实际休眠，原失败记录保留。

新增 MissionSleepMiddleware 在完整工具批次后匹配当前 Run 的权威决定，用官方 hook 跳 END；Runner 允许明确 sleep 无最终 AI 回答，同时保留控制、pending Job、unknown 和资源检查。新用户消息、未完成工具或别的 Run 的决定不会误触发。不是程序替模型决定何时睡眠。

修复后相同运行时验收：**3个 Main Run，58个 sleeping+活跃 Worker 采样，两个 Worker completed，Mission completed，Main 13次模型调用**。模型恢复时实际回读新旧资料并保存成果。此对照证明休眠语义兑现，不足以推导一般任务的费用收益。

工具成功、Work Item completed、Worker 宿主结束、Finding 交付、Verification、目标满足继续区分；没有把状态计数变成固定 Goal Gate，也未新建需求/证据第二权威模型。

## F. 工具系统

Tool Descriptor 来自实际函数 Schema，含名称、用途、来源/分组、角色、定义摘要、配置级可用性。当前默认 Main 目录79项，其中18项选择性延迟；实际 Executor 能力仍按运行预检和派发检查，目录存在不代表设备在线。Main/Worker 的角色处理器不同，但都从实际授权集合发现，底层执行仍复用原内核。

Main 使用官方 ModelRequest.override(tools=...) 与 loaded_tools Checkpoint；Pi 使用 prepareNextTurnWithContext。只在 prepareRequest 改 tools 晚于 Pi 声明生成，已用原生测试定位并纠正。压缩先重放工具声明增删，防止加载丢失/卸载回流；移除了 Schema 重复预算。

目录采用关键词相关度排序，支持英文用途/名称和空查询浏览；分页边界进入原 Schema。load_names 只确认指定项；load_results 仅在非空查询且没有显式名称时生效，不附带加载干扰工具。加载不执行、不扩权；隐藏处理器不可被跳过发现直接调用。

用户命令/脚本继续走 Executor/Operation。已有 Main Execution Template 注册与运行、Skill Script、通用 Kali 工具可承担用户自定义执行，无需每条命令写新 Python/TS。没有新增完整工具设计器，也没有把 Worker 的基础 bash 伪称为已拥有 Main 的全部模板管理接口。

## G. MCP Client 与 Server

**Client：** 官方 SDK 1.30，初始化、stdio、Streamable HTTP、工具/资源/模板发现及分页；按 capability 支持 resources-only 服务。mcp_client 先发现原始 Schema/hash，再以稳定 server_id、原工具名调用，或读取 URI。它是网关装配，未伪称每个远端工具都注册成单独 LangChain/Pi 函数。

配置保存在用户 data_root/settings/mcp.json，使用修订摘要 CAS；凭据只填 env_refs/header_refs 的 secret_ref。角色控制 main/worker，新 Worker 固定创建时服务配置摘要，后续配置不能自动扩大历史任务权限。Skill 声明不能创建授权。

stdio 会话按 Agent 范围保持。专属任务进入/退出 SDK 的 AnyIO 上下文，配置变化、任务结束或进程退出回收；30秒生命周期检查只释放连接，不调度任务。连续 stdio 内存计数状态、明确断开重连、真实 HTTP 和连接失败均有测试。

调用先短事务准入 Operation，再做网络请求；MCP typed content、structuredContent 和非文本块原始 JSON 全量存 Artifact，模型只收有界摘要。Worker inline 调用归属当前 Attempt/Work Item，重放不重复计数，换工作不能复用同一逻辑调用。响应不明保留 unknown，不自动重新执行；已有回执在服务离线时仍可读取。MCP-only Worker 结束也不能掩盖未决外部效果。重复投影复用同一不可变结果工件，不改写原件。

超长远端工具名保持原始SDK路由及来源，只缩短Operation的账本标签以适配既有128字符字段；真实SDK长名称调用专项通过，无需迁移或改动远端名称。

**Server：** FastAPI `/mcp/`，官方 SDK stateless Streamable HTTP，默认关闭，启用后使用本机访问令牌 Bearer 认证及 owner 范围。提供 list/get_missions、list/get_work_items、list_delegations、list_operations、read_artifact、Mission/Artifact 资源模板和 control_mission(pause/cancel/resume)。直接调用既有领域/控制服务，受理不代表取消已结算。

**范围限制：** 未提供 MCP 任务创建/指导工具、旧 SSE、OAuth 获取流程、订阅或 experimental tasks/sampling。角色授权目前以服务为单位，不是任意逐工具权限编辑器。名称 qualified_name 用于描述，实际路由由 server_id+原名确定。外部服务器自有后台任务的完成，不能仅由 MCP 工具返回成功推断。

外部服务内部的 URL、文件和命令语义不由通用 MCP JSON Schema 推断；需要严格目标限制时，应配置具有对应约束的服务。可连接、可追溯不等于已自动覆盖执行岛对每种内部动作的策略。

## H. Skill

保留用户根目录、显式扫描发布、不可变版本、Main/Worker 固定库存、正文按需加载、资源分页、脚本分发和既有 Skill UI。新增 rexak.yaml 的可选 tools 列表；例如 `tools: [mcp_client]` 只揭示已授权网关，不授权任何新 MCP 服务。

加载显示 authorized/missing 工具，Worker 上下文也列出缺失项；卸载撤销 Skill 带来的可见性，独立手动加载不受影响。原版本哈希、访问控制、资源/脚本回归通过。MCP 独立远端名称目前应经 mcp_client 调用，不能把不存在的本地处理器名称声明成自动授权依赖。

大型库继续使用既有名称/描述搜索与资源分页；没有新增完整深目录树/语义索引。未来可直接接入用户技能库，目录易用性与库内容质量仍需用实际库检验。未导入 BaiZe Skill 内容。

## I. 前端与运行入口

任务台新增过程查询、原件回读、观察/反证类型、消息来源、全局变化读取；普通共享记录明确显示“未通知主智能体”，不作为待交付 finding。设置页增加 MCP JSON 配置/角色/传输/连接发现，以及原 Schema 目录。Skill 详情展示可选依赖。沿用 React 组件、API client、OpenAPI 生成类型和设计系统。

原 `Rexak Agent.lnk` 仍指向 start-workbench.cmd。通过该入口在隔离数据库/端口以 no-recover、api-only 启动，真实 Edge 操作 MCP 发现和目录成功，无页面异常；图见 [capabilities-ui.png](C:/xjs/rexak-agent/reports/architecture-upgrade/desktop/capabilities-ui.png)。真实 Runner/模型/Worker 验收另在独立库完成。

最终入口检查 exit0、日常库计数及非终态记录不变，Kali 27个安装文件与本机一致，boot `11-73ff71c9e7a1` 保留；既有 active job 未停止。隔离验收进程已经收尾。没有声称对日常在用进程做了热更新，也没有恢复任何历史 Mission/Run。

## J. 实验与成本

模型为既有 `bailian / deepseek-v4.1-flash-1017`。资料均为本地合成通知，B组 logistics 统一有30秒测试延迟；没有靶场/赛事流量。完整指标见 EXPERIMENTS.json，供应商 Token 均按回执统计，未独立核对货币账单。

| AB 组 | 源/接收 Worker 模型调用 | 输入 Token 合计 | 输出 Token 合计 | 结果 |
|---|---:|---:|---:|---|
| 仅共享工件 | 7 / 15 | 198924 | 9942 | 正确，保留容量/人数未知 |
| 可检索过程 | 9 / 13 | 223125 | 7921 | 正确，实际查询并回读同伴来源 |
| 检索+定向消息 | 11 / 20 | 340442 | 11256 | 正确，消息 consumed；另有一次向结束同伴回信409 |

三组均只读取 amendment 一次、logistics 一次。基线已有共享 Artifact，因此**没有证明减少重复外部调查**。不能只比较接收 Worker 15→13，忽略源 Worker 7→9和总输入增长。保留消息作为可选手段，不设自动广播。

C：两组均用2次模型请求回读新旧通知并识别反证，输入8956→9421，输出870→2038。基线也主动调用 get_mission_changes，不能把结果解释为注入摘要的独立收益。保存消息中自动 host projection 均为0；各有1个显式查询工具回执。旧字段 checkpoint_contains_dynamic_projection 误把显式回执计入，已在汇总中纠正，不删除原始记录。

D：最终静态3次模型请求、输入6476/输出1133；动态5次、输入9854/输出830。首轮 Schema **6110→746字节**，动态峰值1058；总输入增长约52%。证明按需 Schema 可达和缩小，不证明总成本下降。此前分页未写入Schema、全词AND空查、加载回执附整页等失败及修正均保留，未只挑有利样本。

额外真实验收包括 Main 亲自文件操作、并行 Worker、inline/独立 Work Item 成果及显式 sleep 前后对照。最后一项从“DB sleeping但仍同Run工作”修到3个实际Run，证明了具体运行时语义改善。样本小、模型随机且没有统计控制，不推导一般任务完成率。

## K. 测试与证据

最终完整命令、退出结果、跳过原因、失败修复和静态检查由 [TESTS.md](C:/xjs/rexak-agent/reports/architecture-upgrade/TESTS.md) 汇总；日志与失败记录按该文件列明保存，长名称首轮stdout被复测覆盖的限制也明确记录。修复显式sleep、resources-only及超长MCP名称分支后的交付整组为 **1452 passed /3 skipped /6 deselected /0 failed，687.23s**。

Worker 原生65 passed/13环境skip；Web 84 passed、类型及构建通过。SDK专项包括真正 stdio/HTTP、资源/structuredContent、会话状态、断开、unknown写操作不重发、API认证及控制、原生Worker MCP及inline身份；确定性 PostgreSQL 并发用例与真实模型证据分别记录，不相互冒充。

跳过为可选 tsec_benchmark 缺少、Windows符号链接权限及显式真实环境标记；真实模型/Executor验收由上述独立脚本执行，不把 deselect 算通过。保留既有 Vite 大 chunk 警告及测试 SimpleNamespace 的 Pydantic 序列化警告，没有以无关历史风格整改扩展范围。

## L. 文件级交付与复杂度

| 变更位置（均在 `C:/xjs/rexak-agent`） | 接口/责任 | 对应验证 |
|---|---|---|
| contracts/worker_traces.py、domain/worker_traces.py、tools/worker_traces.py、api/worker_traces.py | TraceQuery/Page、统一读投影、Main工具及Web API | test_worker_traces.py，原生Pi与越权/分页/篡改 |
| contracts/collaboration.py、domain/collaboration.py、api/worker_collaboration.py、worker/src/collaboration.ts | 观察、共用消息队列、peer来源/消费 | test_peer_collaboration.py、test_native_capabilities.py、真实AB |
| domain/mission_changes.py、agent/middleware/{collaboration,context_builder,mission_sleep}.py、tools/mission.py、runtime/runner.py | 增量反馈、官方sleep END、既有结算 | test_mission_sleep_boundary.py、生命周期回归、真实3Run |
| tools/catalog.py、agent/middleware/tool_catalog.py、agent/state.py、factory.py、worker/src/{tool-catalog,pi-runtime}.ts | 描述、动态Schema/Checkpoint、压缩声明 | test_tool_catalog.py、原生Pi测试、真实D |
| contracts/mcp.py、integrations/{mcp,mcp_runtime}.py、domain/mcp_client.py、tools/mcp.py、api/{mcp,mcp_server}.py、worker/src/mcp.ts | SDK、会话、调用/服务门面、配置 | test_mcp_client/server/inline、resources-only、原生Worker |
| tools/operation.py、domain/{agent_delegations,worker_tools,work_item_inline}.py、runtime/work_items.py | 单准入、MCP归属/额度、未决结算、不可变结果重用 | test_operation_admission_race.py、inline与取消回归 |
| skills/parser.py、skills/service.py、agent/middleware/skills.py、api/worker_skills.py、worker/src/skills.ts | 可选依赖、授权交集、版本保持 | Skill整组、原生工具可见性/卸载 |
| web/src/pages/{WorkerTraceSearch,CapabilitySettings,TaskWorkspace,Settings}.tsx、SkillLibrary.tsx、api/client.ts、生成类型 | 过程/观察/变化/配置/依赖UI | Vitest、类型、构建、Edge实际操作 |
| scripts/generate_trace_contract.py、work/architecture_acceptance.py、work/architecture_delivery.py、tests/support | 契约生成、隔离真实验收与材料 | 只写独立数据/报告，不接管日常任务 |

精确文件/哈希见 current-manifest.json；这是相对初始脏工作树的增量，不把此前未提交功能算成本轮新写。没有 Executor 协议变更、迁移或新业务表。必要的新增状态只有 Checkpoint loaded_tools、已有JSON中的来源/候选/服务授权字段、用户配置和进程内连接；没有第二份可写记忆。

实际消除的问题包括 Schema 重复计数、复制的消息组装、Operation仓储 created 结果未传播造成竞争者误准入、unknown重复结果工件冲突，以及只记睡眠却不让出。保留必要授权/锁/unknown，不添加多层 fallback、任务总费用/时长硬上限或固定协作流水线。

## M. 剩余问题与最终12问

已修复：过程隔离入口、观察/peer通道、全局变化装配、显式sleep、按需Schema时序/压缩、MCP标准连接/会话/结果/unknown及inline归属。

已验证但不设为强制流程：定向消息、部分工具按需装配。未实施且不采用：自动群聊/广播、全工具强制延迟。当前真实需求不足：自动语义工作去重、固定Goal Gate、复制BaiZe调度/图模型。尚未实现的扩展：MCP OAuth/旧SSE/订阅/任务创建指导、独立自定义工具设计器、完整Skill树与语义检索。它们未通过UI宣称可用。

| 最终问题 | 结论 |
|---|---|
| 1. 核心组织合理吗，改了哪里？ | 合理。调整信息可达性、消息来源、动态能力、外部连接和明确sleep边界，保留执行/调度权威。 |
| 2. 可共享过程而非仅最终成果？ | 可以。包括未上报观察、失败/unknown步骤及原件，真实/原生证据均有。 |
| 3. 可不经Main逐条转发定向协作？ | 可以。真实peer inbox已消费；接收者需仍可接收。 |
| 4. Main可理解全局变化？ | 能取得统一有界变化和证据、实际休眠恢复；质量/效率提升未证明。 |
| 5. 是否减少重复探索和上下文？ | 按需设计避免全历史注入、重复预算已修；本次AB没有证明减少重复外部读取或总Token。 |
| 6. 工具动态装配真正改善使用？ | 自然发现/加载/执行可用，Schema变小；总调用和输入反而增加，不能宣称普遍改善。 |
| 7. MCP双向端到端可用？ | 在G列明范围可用，含真实SDK两种传输、资源、Worker/inline和对外控制；不等同全部可选协议特性。 |
| 8. 可承载用户技能库？ | 可以，原基础设施保留并增加依赖诊断；未导入参考内容。 |
| 9. 删除了冗余吗？ | 消除了重复预算/消息组装与错误重复准入；未无依据大删旧兼容代码，没有新增重复权威状态。 |
| 10. 哪些实验支持优于旧架构？ | 明确sleep语义与Schema体积有直接证据；一般任务成功率、费用和协作效率没有证明。 |
| 11. 是否真正架构建设？ | 是。贯通领域读取、授权身份、官方循环、长期连接、持久结果、恢复与UI，包含真实缺陷修复，而非孤立工具别名。 |
| 12. 可以进入领域专项吗？ | 通用运行时基础具备工程条件；下一阶段用实际领域任务检验质量与收益，不能把本地合成验收当作领域能力已经完成。 |
