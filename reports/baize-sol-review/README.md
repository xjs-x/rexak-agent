# rexak-agent × BaiZe 工程能力审计与实现方案

日期：2026-11-29（北京时间）。范围：当前本地源码、既有验收与隔离测试。只生成研究报告及日志，未移植参考代码、技能内容，未修改功能代码、测试或配置，未启动真实模型/靶场实验。

## 结论

建议保留 **自主 Main + 独立 Worker + 可选 Work Item + A2A + MissionEvent + Artifact + Checkpoint**，阶段性冻结 Work Item 基础机制。BaiZe 最有价值的借鉴是：**跨 Worker 过程检索、延迟工具装配、可管理的自定义工具适配、通用 MCP Client、对外 MCP 服务门面**。这些均可接在现有服务上，不需要复制 Planner、探索调度器或 activity 全文存储。

Skill 接入并非从零建设：rexak 已有统一根目录、显式扫描发布、包版本固定、按需加载、资源分页、Main/Worker 共享库存、脚本分发和前端管理。未来自定义 Skill 库首先应试用现有机制；新增工作主要是大库目录体验、依赖诊断和可选的工具依赖声明。

rexak 的执行身份与可追溯性已有较完整实现；BaiZe 的工具目录与延迟披露更易扩展。两者优势可以结合。不能从源码规模、工具数或本轮测试推导真实任务成功率/协作效率提升。

## 证据基线与阅读顺序

| 项目 | 当前 Commit | 工作树 |
|---|---|---|
| rexak-agent | `94bd7317210ebeb62276554e7d2cafb268adaee2` | 大量既有修改与未跟踪文件，以实际工作树为研究对象 |
| BaiZe | `db6dc2c83e1815012087dfa63168c6718d076e2f` | 开始时干净；未 clone/pull/update |

完整状态见 `rexak-status-before.log`、`baize-status-before.log`。`baseline.json` 保存选定源码目录逐文件 SHA-256，而非用 HEAD 假定当前行为。Git 枚举旧 pytest 长路径时产生 Filename too long 警告，状态清单不保证覆盖这些不可枚举路径；源码哈希单独核对。

先读取 AGENTS.md、implementation-status、decisions/0011、0030、0031 及最新 `reports/consistency-20261128/acceptance.md`；再对照栈锁定、执行恢复、A2A、证据、Worker 工具、协作、历史续用、共享图决策与 collaboration/inline-create 最新验收。历史决策中的未实现能力与最新源码不一致时，以最新决策及当前代码为准。例如早期浏览器/报告 501 不能用于评价当前版本。

最新一致性验收记录：1424 Python 通过、Worker 72 通过，以及真实 Node/A2A/Kali/模型场景。这是**既有报告证据**，不是本轮重跑结果。本轮独立结果见 [验证记录](validation.md)。本次未交付代码，因此未重启桌面入口、Runner 或 Kali，不触发部署变更。

下文 `R:` 表示 `C:/xjs/rexak-agent/`，`B:` 表示 `D:/baize/BaiZe/`。位置使用文件及符号，详细行号索引见 `source-symbols.log`；拟新增文件均明确为建议。

## A. 工程能力矩阵

标记含义：“已实现”表示当前源码有具体链路；“功能等价”表示交付目的相同但组织不同；“部分实现”表示有底座但入口或覆盖不足；“真正缺失”表示审查范围未找到通用实现；“需要进一步验证”表示不能由本轮执行确认。源码已实现不等于部署已加载或真实效果通过。

| 能力 | rexak 判定 | BaiZe 真实实现/差异 | 工程判断 |
|---|---|---|---|
| 统一用户 Skill 根目录 | 已实现 | server.skillDir + norma skill.LoadDir | R settings.skills_root，缺省 data_root/skills/user；不另建目录体系 |
| 发现/发布/版本固定 | 已实现 | 每次装配 LoadDir + provenance tree hash | R 显式 rescan/import→发布不可变包→Run catalog Artifact；运行中不热换版本 |
| 正文/参考资料渐进披露 | 已实现 | Skill 元工具；文件资源依赖 norma/通用文件工具 | R search/load/read/unload 完整；无需复制内容 |
| Main/Worker 共用库存 | 已实现 | agent_visibility 按 Agent 筛选 | R Worker 从控制端取得固定目录；激活集合各自独立 |
| Skill 脚本与文件资源 | 已实现 | 本地技能树 + 通用执行/文件工具 | R 包哈希分发至 Kali，执行输出分离，能力依赖检查 |
| Skill 前端管理 | 已实现 | system/skills 页面及 fs CRUD | R SkillLibrary/Skills，启停、编辑、版本、导出、资源读取 |
| 大型 Skill 树/分类浏览 | 部分实现 | B fs 树及文件管理更丰富 | R 可搜索分页，但不是任意深度自动发现；可改管理体验 |
| Skill 绑定延迟工具 | 真正缺失 | B mcps 字段→gated/unlock/deferred | R rexak.yaml 暂只有 requires/entrypoints；等 MCP/工具目录完成后可接 |
| 静态 Tool Registry/Schema | 已实现 | B 代码 seeds + DB 描述/default 覆盖 | R registry.build_tools，LangChain/Pydantic 契约；重复名称拒绝 |
| 工具能力/权限分组 | 功能等价 | B agent bindings + visibility + permissions | R ToolSelection、Executor capabilities、delegation allowlist、控制版本 |
| 用户工具目录/CRUD | 部分实现 | B command/script/http/shell 自定义执行器 | R execution templates 与 Skill 脚本已有执行底座，缺统一类型化工具管理 |
| 延迟工具 Schema/按需发现 | 真正缺失 | B DeferredInfo→Options.DeferredTools | R 当前大量 Schema 静态装配；优先采用框架 middleware 扩展 |
| 命名空间冲突 | 部分实现 | B mcp__server__tool + claimToolName | R 内置名字查重已做；外部工具命名尚需定义；B 同名 server 身份仍有弱点 |
| 命令/脚本/PTY | 功能等价 | B norma DefaultTools/Bash + customtool | R run_command/run_script/shell_*→Executor，不缺通用执行 |
| HTTP/浏览器 | 已实现 | B WebFetch/搜索、浏览器 MCP、流量代理 | R 专用 HTTP/browser 工具；Worker 原生 HTTP/browser 封装仍不足，bash 可替代部分 |
| 文件编辑与脚本 | 功能等价 | B Read/Write/Edit/Glob/Grep | R Main 文件工具、Worker Pi 六工具→Kali，编辑哈希检查 |
| 异步 Job/日志/输出 | 已实现 | B 工具结果 Capture/活动流/后台执行 | R Job/Resource/Operation/Artifact 已有，不再建作业台账 |
| 执行来源及重放身份 | 已实现 | B intent/session/activity/tool-use 标识 | R stable operation_id、聚合/叶操作、Work Item/Attempt 来源，保留优势 |
| 通用 MCP Client | 真正缺失 | B stdio/http/sse 连接与装配 | R 旧 CTFy 专用 MCP 已退役，不能当通用客户端 |
| MCP 资源发现/读取 | 真正缺失 | B 本地 HTTP client 未见 resources/list/read | 不把 BaiZe 工具支持扩大解释为完整 MCP 资源支持 |
| 对外 MCP Server | 真正缺失 | B /mcp tools whitelist→现有任务/图/控制 | R FastAPI 与领域服务足以实现，无需新调度器 |
| MCP 管理 UI | 真正缺失 | B system/mcp、settings server/access/token | R 增独立 MCP 页，复用设置基础设施 |
| 长期 Mission/独立 Worker | 已实现 | B 事件驱动 Planner + Worker intent loops | R 更适合自主 Main；不引入固定 Planner |
| 自主创建/承接工作 | 已实现 | B Planner/Main add_intent；另有 delegate_task | R Worker work_item create/claim/inline，能力并不落后 |
| Main 全局查询/局部发现 | 已实现 | B graph_overview/facts/activity/steer | R list/get_work_item、get_delegated_task、MissionEvent/finding |
| 单 Worker 过程查询 | 部分实现 | B get_worker_trace 摘要/检索/详情 | R 已有分页 visible_history 与最近操作；缺统一过程检索接口 |
| 跨 Worker 过程关键词搜索 | 真正缺失 | B search_all_worker_traces→activity summary/detail | R 可复用 visible_events/Operation/Artifact 加查询；无需新全文表 |
| 过程索引发现 | 部分实现 | B list_worker_traces，默认 Worker 未绑定 | R 工作列表/Delegation 列表存在，但非统一 trace 索引 |
| 跨 Worker 成果复用 | 已实现 | B facts、共享图、historical sources | R shared graph、list/read_evidence、Work Item 结果、历史续用 |
| Worker 直接消息 | 真正缺失 | B 有 steer/委派 broker，不等于无限制同级直聊 | R 可用现有 controller inbox 扩展；先过程读取，后定向消息 |
| 工作依赖 | 部分实现 | B fact/finding→intent 锚点不等于通用依赖 DAG | R source_work_item_id 是来源，不是先决依赖；暂不改冻结调度 |
| 暂停/取消/未知态恢复 | 已实现 | B control/settlement/model retry | R Mission control、执行 fence、先对账后恢复，不能照搬整意图重跑 |
| Checkpoint/Worker 上下文保存 | 已实现 | B norma transcript + activity + session identity | R LangGraph checkpoint、Pi histories/visible_events；中断实例不是无损恢复 |
| 图结构及事实关联 | 功能等价 | B exploration intent/fact/goal 图 + asset 图 | R session 双图及只读共享；B 因果建模更专用，不替换 R 权威 |
| 图冷热压缩 | 部分实现 | B coldgraph 连通分组+版本摘要+expand | R 上下文/图概览有界；B 算法可用于派生读视图，非 P0 |
| 长期记忆与经验检索 | 功能等价/部分实现 | B global/company/task memory、抽取和召回 UI | R MemoryStore、candidate、history assistance；跨任务用户管理体验有差距 |
| 结构化成果/报告导出 | 已实现/部分实现 | B findings→Markdown/HTML + reporter | R ReportService/版本导出和 TaskResults 已有；通用非安全成果模板需扩展 |
| 供应商/用量管理 | 已实现/部分实现 | B llmpool 优先级/健康/轮询/故障转移 | R provider/settings/model_calls/price catalog；自动跨供应商 failover 非等价 |
| 协作任务前端 | 已实现 | B task graph/activity/rooms | R TaskWorkspace/TaskResults/活动与历史分页，先增检索入口 |
| 真实任务收益 | 需要进一步验证 | 本轮未运行 BaiZe/双系统任务对照 | 新特性验收需测证据复用、重复操作、完成率与上下文成本 |

## B. Skill 专项：先复用现有基础设施

### 实际调用链

R `config/settings.py:skills_root` → `skills/service.py:root/rescan/import_directory/publish` → `SkillInstallationRow/SkillVersionRow + 包 Artifact` → `catalog(run_id)` 写固定目录 Artifact 引用 → `factory.py/SkillsMiddleware.prepare_skill_context/render_skills` → `ContextBuilder` 装配当前活跃正文。

Main 工具 `tools/skills.py` 提供 search_skills、load_skill、unload_skill、read_skill_resource、run_skill_script。load 返回引用/Command，正文在下一请求装配；资源按相对路径与 offset/limit 分页。未加载参考文件不会全部塞入提示。脚本只允许当前包 scripts/，先检查包哈希、解释器和 Executor 能力，再分发包，最终调用现有 `run_execution_kernel`。argv 和 JSON stdin 已有，不需要新脚本执行引擎。

Worker `worker/src/skills.ts:skillChannel/workerSkillTools` → `api/worker_skills.py` → 同一 SkillService。HMAC 绑定 request/task/worker/context，控制端复核 A2A 身份与 Mission guard；固定版本/包哈希，Worker 局部 active Map 管理正文，`pi-runtime.ts` 的 transformContext 在模型请求视图追加正文。目录共享、激活不共享，符合各自任务独立需要。

B `server/assembly.go:wireAgentAugment` → agent visibility → `norma/skill.LoadDir` → Skill Registry 元工具 → 按需调用 OnInvoke → 解锁 mcps 工具 Schema；`server_mgmt.go:fsListSkills`、文件/ZIP CRUD 和 `skillprovenance.go` 提供管理。**norma v0.4.3 的 Skill 内部实现不在参考仓库内，本机模块缓存未定位到可读副本，本轮未下载**；不能把正文内部缓存、自动资源路径解释等推断成已经核实。

### 接入自定义库的最小方案

1. 使用当前 `WORKBENCH_SKILLS_ROOT` 指向用户库，显式 rescan 发布；顶层 `<name>/SKILL.md` 与 name 一致。当前 rescan 只扫描第一层，深层库可显式 import 子目录；不能声称任意递归自动发现。保留 decision/0011 的用户主动发布边界，不加运行时隐式扫描。
2. 大库体验：在 `api/skills.py` 增加只读 `GET /skills/root-status`，返回 configured_root、last_explicit_scan、diagnostics；若要网页修改根目录，应单独保存用户设置并明确下次发布生效，不在 GET 修改文件。SkillLibrary 显示根目录、扫描错误、版本变化预览。无需更换安装/版本表。
3. 资源树与依赖诊断：复用 `SkillService.resource` 的路径清单；增加目录前缀过滤和 files_cursor，避免一次回传全部文件。结合现有 rexak.yaml requires 返回 `available/missing/unknown`，不自动 pip/npm 安装。测试深目录、二进制文件、中文 UTF-8、包漂移、跨页和 Main/Worker 同版本读取。
4. 可选工具依赖：MCP/目录完成后再扩展 rexak.yaml，例如 `tools: [{server_id, names}]`。Skill 加载只表达“任务需要这些工具”，不能提升 delegation allowlist；解锁集合取用户配置与当前授权交集。新 catalog 记录依赖版本，旧 Skill 无新字段按原行为运行。

### 上下文重复与兼容性

rexak 没有为每个 Skill 生成一个重复的完整工具 Schema；五个 Skill 管理工具是统一入口。目录卡仍可与 active 正文同时出现，正文也可能自行复述工具用法，属内容级冗余，不能靠工具名去重解决。建议活跃项的目录只显示短引用，正文只装配一次，资源只返回被请求片段；测试最终模型输入中同一版本正文出现次数，而非只测试字符串拼接函数。

B 的成熟点是“Skill 解锁相关外部工具”，不是自动消除所有描述重复。Main 的 tool Schema 仍独立存在，用户 Skill 引导依然可能复述。Worker active Map 在新 Pi 实例创建时重置；本轮未验证历史续用后自动重建活跃技能，不能将 Main checkpoint 的恢复测试外推到 Worker。后续可从显式加载记录重建**版本引用**，不恢复执行闭包。

## C. 工具系统与 MCP

### 工具调用链及等价底座

Main：`factory.open_agent_runtime/create_agent` → `registry.build_tools` → `ToolDispatchMiddleware/CommandGuard` → 对应 tools 模块 → `OperationRegistry`/`execution_dispatch.run_execution_kernel` → Executor → Job/Resource/日志 → Artifact/ToolResult。

Worker：`pi-runtime.remoteTools` → `api/worker_tools` → `domain/worker_tools.WorkerToolService` → 聚合 Operation 与叶 Operation → 同一 Executor kernel。`contracts/worker_tools.py:WorkerToolRequest` 的工具类型当前为 read/write/edit/bash/grep/find/skill_script/work_item，身份字段不交给模型创造。Main HTTP/browser 已实现，不等于 Worker 已有对应类型化工具；Worker 可通过 bash 调用 HTTP/浏览器 CLI，但这不是 Cookie/浏览器 Session 管理接口的完全替代。

B：`agent/toolcatalog.go:BuiltinToolSeeds/ToolResolve` → `server/assembly.go` 扩展 → `agent/AugmentTools` → norma Agent Options → handler；自定义工具经 `server/customtool.go` 按 kind 分派，管理元数据在 `db/tools.go`。代码拥有内置 handler 与结构，DB 主要覆盖说明、默认值、启用和绑定。其通用文件/Bash 工具并不全部进入同一个可编辑目录，应如实保留这个边界。

### 真正缺口与最小适配

| 缺口 | 参考位置 | R 文件/接口调整 | 收益 | 回归风险与检查 |
|---|---|---|---|---|
| 可枚举工具描述目录 | B agent/toolcatalog.go，db/tools.go | registry.py 导出 ToolDescriptor；新增 contracts/tool_catalog.py、api/tool_catalog.py（建议） | 统一看到 name/group/schema/source/allowed_roles/capability/available/reason；UI 可诊断工具为何不可用 | 描述不能变成第二份 Schema；从原工具生成，contract 不手抄参数 |
| 按需 Schema 装配 | B agent/assembly.go DeferredInfo、server/assembly.go、worker.go Options | 新 middleware/tool_catalog.py（建议）；factory.py 注入；`search_tools(query,group,cursor)`、`load_tools(names,catalog_revision)` | 减少冷门工具 Schema 长期占用，支持将来大 MCP 目录 | 必须在 create_agent 官方 middleware 动态请求接口做；工具仍受 dispatch 守卫；取消/wait/mission/基本证据工具常驻；加载无执行副作用 |
| 用户命令/脚本/HTTP 工具定义 | B server/customtool.go | tools/execution_resources.py 的 execution templates、skills/service.py 和 tools/http.py 之上增配置适配；`invoke_custom_tool(tool_id,version,args)` | 无需每个用户脚本都新增 Python 工具函数；参数和来源可见 | 禁止控制端本机执行用户 shell；不得把字符串模板插值当 shell quoting；配置版本钉定，固定父 tool_call→operation 身份 |
| Worker 原生 HTTP/browser 入口 | B 浏览器 MCP、WebFetch | contracts/worker_tools.py、domain/worker_tools.py、worker/src/remote-tools.ts，复用 Main HTTP/browser 服务 | Cookie、页面资源和工件直接可追溯，少写脆弱 bash wrapper | 不是增加新执行器；浏览器句柄归属与取消必须沿用资源台账，新增 callback schema 要版本兼容 |
| 工具管理前端 | B system 工具管理 + agent visibility | web/src/pages/Settings.tsx 或新 Tools 页面、api/client.ts、生成 schema.d.ts | 显示分组、来源、可用性、绑定；可启停外部工具 | UI 隐藏不是权限控制；运行快照固定，旧 delegation 不隐式升级权限 |

本轮静态模型工具序列化实验：显式 `ToolSelection(ultra=True, knowledge=True)` 的 Main 为 77 工具、82,905 UTF-8 字节；关闭 skills 为 72 工具、80,685 字节。使用 `convert_to_openai_tool`，并非手工 args_schema。该选择未经过真实 Executor capabilities 过滤，不表示每个实际 Run 都发送相同工具；字节数不是供应商 tokens，也不是节省率。五个 Skill 管理工具仅增加约 2,220 字节，主要成本不能归咎于 Skill 基础设施。

首版先延迟冷门 binary、templates、部分浏览器工具与未来 MCP；不一次把全部工具改成通用 execute。模型通过 search/load 后仍调用原类型化工具。若所锁框架版本无法安全动态加入 handler，则保留预注册 handler 集，只改模型可见 Schema 并在 dispatch 验证当前可见集；先做隔离兼容验证再选实现，不能另写 Agent loop。

### MCP Client 真实差异

B `server/mcpdiscover.go:connectMCP` 支持 stdio（norma）、Streamable HTTP、旧 SSE；`mcphttp/client.go:New/NewSSE/initialize` 完成 initialize 与 initialized 通知。统一 interface 只有 Tools/Close；启动对空缓存进行顺序发现，每次 Agent 装配连接可见服务、tools/list、保留 closers，结束 cleanup。连接/发现失败日志记录后跳过该服务，不等于有持久自动重连或断线调用恢复。

HTTP wrapper 用 `mcp__server__tool`，传递 JSON Schema，tools/call 的 isError 保留；内容结构只抽取 Text 后经 Capture 输出，非文本、多模态、structuredContent 和 resources 不应算已支持。Tools() 未处理 nextCursor，超大服务的分页发现是适配时值得修正的现实缺口。

权限方面，B 有 Agent visibility、Skill gate 与 MCP 描述 hash 隔离；HTTP wrapper 声明 AskUser，但 Worker Options 为 PermissionModeBypass，因此不能把声明 AskUser 当作运行中一定人工审批。R 应直接采用自己的配置授权/allowlist。stdio 环境过滤可借鉴，但按需启动的进程不应继承控制端模型 Key/DSN。

命名空间尤其应采用稳定 server_id。B claimToolName 把 m.Name 同时作为命名空间与 owner；同名不同配置行会传入相同 owner，函数按“同一 owner 重领”放行，不能只凭注释认为同名服务已经完全隔离。R 内置/Skill/自定义/MCP 使用不同前缀；注册时全名唯一校验，server_id→显示名分离。

R 当前没有通用 MCP 客户端；全源码仅残留 recovery 对历史 MCP 副作用的说明，旧 CTFy 专用模块已删除。建议最小模块：

- `contracts/mcp.py`：ServerConfig（稳定 ID、transport、endpoint/command、secret_refs、enabled、allowed_roles）、ToolRef、ResourceRef、ConnectionStatus；配置身份与运行状态分离。
- `integrations/mcp/client.py`（建议）：使用官方 Python SDK 处理初始化、stdio/Streamable HTTP，兼容 SSE 按实际用户服务需要启用；连接作用域由现有 runtime async context 管理，不手写 JSON-RPC 框架。
- `integrations/mcp/catalog.py`（建议）：遍历 tools/list/resources/list 的 cursor，缓存仅作可重建目录；run/delegation 固定 schema digest。热刷新提示新运行可用，不悄悄替换已绑定工具。
- `tools/mcp.py`（建议）：发现结果转类型化工具；执行前 OperationRegistry.prepare，响应原件落 Artifact，ToolResult 仅摘要/引用。保留 text、image、resource_link、structuredContent 的类型，按模型能力选择呈现。
- `api/mcp.py`、前端 MCP 页面（建议）：连接测试、发现、启停、Agent 绑定、错误状态与凭据引用；凭据不回传工具目录和 Worker。

连接失败可以重连；**已提交 tools/call 响应不明不能因为重连成功就重发**。无远端 Job/幂等确认能力的副作用沿用现有 unknown/显式核对，不设计万能重试。只读 resource 读取可重试；缓存无结果时应返回 unavailable，不能用旧 schema 假定服务仍在线。

### MCP Server 最小门面

B `server/mcp_server.go` 是无状态 HTTP JSON-RPC /mcp，支持 initialize/ping/tools/list/tools/call，只返回 JSON；没有 SSE 会话或 resources capability。`mcp_server_tools.go` 白名单有 list/get_tasks、graph、findings、spawn、pause/resume、hint 等，复用原 Manager/工具和 Token scope。对外 MCP 本身不是新的调度器。

R 可在 FastAPI lifespan 中挂官方 SDK server，新增 `api/mcp_server.py`（建议），handler 复用以下**领域服务**，不要经本机 HTTP 绕一圈，也不要直接改表：

| MCP 工具（建议） | 当前服务/接口底座 | 输出约束 |
|---|---|---|
| list_missions/get_mission | domain/missions.py，api/routes.py Mission 读接口 | 返回 Mission 与当前阶段状态，不能将 Run completed 当 Mission 完成 |
| list_work_items/get_work_item | domain/work_items.py，tools/work_items.py | 按 cursor/limit；保留 Attempt/Claim/unknown 来源 |
| list_operations/get_operation | ToolOperationRepository、现有 /sessions/{id}/operations | 返回执行身份、真实状态和 Artifact 引用 |
| read_result/read_artifact | evidence/artifacts.py、现有 /artifacts/{id} | 分页、大小预算、权限检查、保留原 SHA |
| start_mission | 现有创建 Session/首条用户消息链 | request_id 幂等由既有入口固定，不直接创建 Run 台账 |
| control_mission | /missions/{id}/control 的命令/领域链 | pause/cancel/resume 返回 accepted/settling；远端未停不能报 cancelled |
| add_guidance | 现有用户输入/Mission 唤醒路径 | 以低信任用户信息进入原 Checkpoint 交付链 |

先读接口后控制接口，外部主体必须映射现有 owner/session/Mission 范围。新增访问令牌能力时只存令牌摘要和 scope 配置，不把它变成任务状态表。MCP 长任务立即返回 Mission ID；查询走现有服务，不能在 MCP 请求生命周期内另起执行循环。

## D. 多智能体信息流与过程检索

### 当前信息交换

R Main→Worker：delegate_task→AgentDelegation 固定 handoff/authorization→A2A task→Pi。补充线索沿 send_delegated_message→delegation_collaboration 持久消息→Node inbox/steer→纳入上下文回执。Worker→Main：report_finding 候选+证据读取/输出引用→控制端来源校验→MissionEvent→稳定 HumanMessage ID 与 delivery ids 同一 checkpoint 更新→DB 回执补确认。持久化、入队、纳入上下文、模型遵从、目标满足是不同事实。

自主新工作已有 Worker `work_item(create/claim/activate/deactivate/finish/release)`；`start_inline=true` 原子创建并绑定当前宿主，其余工作由现有 Runner 预留 Attempt。普通进度不唤醒 Main，重要结果可 notify。Main 可 list/get 工作并查看候选及交付时间，Worker 执行终态不自动证明目标满足。

B `server/engine.go` 的事件驱动 Planner 读取图、创建 intent，Worker 承接单 intent，facts/findings/活动推动下一轮；`agent/delegation` 另有通用扇出子 Agent 路径。这些不是一条完全相同的协作机制。WorkerTools 默认保留 get_worker_trace/search_all_worker_traces，而 list_worker_traces 虽有定义、可手工绑定，却在默认 Worker 集及迁移中解绑。不能仅看到工具定义就说 Worker 默认都有。

### 三个 trace 工具到底读什么

| 工具 | 实际来源/算法 | 输出与边界 |
|---|---|---|
| list_worker_traces | tools.go:listWorkerTraces→ListByKindWithSources(intent) | 已执行状态意图索引；最多先取 500 再筛选，非无限分页索引；历史来源 running 被排除 |
| get_worker_trace | getWorkerTrace→ActivityTrace/ActivityTraceSearch/ActivityByIDsWithSources | 先返回 step_id、kind/tool/is_error、≤100 字摘要；关键词可匹配 summary/detail；详情一次最多 5 步，超出返回 omitted_step_ids |
| search_all_worker_traces | searchAllWorkerTraces→ActivityTraceSearchAllWithSources→本地与直接来源任务 | 按关键词对 summary/detail ILIKE，排除调用者自己，返回 intent/step/source 信息，下一次下钻 |

数据是 `db/exploration.go` 的 activity，而不是从最终 Worker summary 重新生成。`server/engine.go:appendActivity/emitActivity` 接收运行活动并持久化，有短重试和丢失日志；不是每一条活动都能保证写入成功。trace 排除 thinking/usage，来源任务读取还限制终态/归属。该设计价值是**搜索未上报为 fact 的真实过程**，不是共享私有推理。

### rexak 的等价数据覆盖

`domain/worker_progress.py:worker_progress` 已读：ToolOperation 的聚合操作和相关 Artifact、候选发现及 MissionEvent.delivered_at、活跃 inline、结果、`ultra_worker.visible_events` 分页。`worker/src/history.ts:visibleEvent` 排除 system/thinking，工具内容超过 8192 字节时存 preview；读取接口又把大消息缩成 2400 字符预览。`store.ts:appendVisibleEvent` 保存稳定 sequence/hash。另有可续用 histories，与可见事件不是同一用途。

因此可以直接提供同类索引与摘要检索，但**仅对 visible_events JSON 做关键词搜索会漏掉被截断输出里的关键词**。Operation/Artifact 可能保留原始日志与结果；需按来源关系补取。MissionEvent 只有重要发现/唤醒摘要，不能单独还原执行过程。旧历史缺少 visible_events 或原件时返回 unavailable，不能靠模型总结补造。

最小新增读投影 `domain/worker_traces.py`（建议），无新权威表：

```text
list_worker_traces(mission_id, states?, cursor?, limit<=50)
search_worker_traces(q, delegation_ids?, work_item_id?, cursor?, limit<=20)
get_worker_trace(delegation_id, after_sequence?, step_ids?, include_detail=false)
read_worker_trace_output(operation_id, artifact_id, offset, limit)
```

模型侧默认省略 mission_id，由控制端从当前身份推导；内部领域函数显式传 scope。每条返回 step_ref、delegation_id、work_item_id、operation_id、artifact_refs、summary、truncated、source、available 与 next_cursor。不伪造一个通吃所有表的自增 ID；例如 `event:<request>:<sequence>`、`operation:<uuid>`。

第一版数据库检索 visible_events 的可见文本、操作元数据、Artifact 摘要，响应必须声明 `search_scope=visible_text_and_metadata`。原始全文检索作为可选第二阶段：对候选 Artifact 做有界文本扫描或可重建索引，返回 matched_artifact/offset/hash；不能把大型二进制/所有历史工件每次扫一遍。新索引属于派生缓存，丢失可重建，不允许 Worker 写入“事实”。没有必要复制 B 的 activity.detail 全文表。

Main 在 tools/delegation.py 暴露工具；Worker 增只读 controller callback，复用现有 HMAC/A2A/mission guard。跨 Worker 结果读取应沿用 evidence_reads 收据路径，让后续 report_finding 可验证它确实读过引用，而非仅拿到一个 artifact_id。默认限同 Mission/Session；B 跨直接来源任务可作为未来显式历史授权功能，不默认打通所有聊天。

### 依赖、交接与直接消息

R source_work_item_id 表示来源，不能解释成“该工作完成后才调度”。B parent_ids 要求 fact/finding 锚点，同样不等于通用先决任务 DAG。当前阶段依靠 Main/Worker 查状态、结果引用、可选新工作表达实际交接即可；无已证任务失败证据，不扩展冻结的 Work Item 状态机。

若后续任务证明需要强依赖，再在既有 Work Item 上增加显式 prerequisite refs 和就绪检查；仍复用 reserve_attempt，不能再建 dependency scheduler。设计前须约定 failed/cancelled/unknown 的人工判断语义，避免把未验证的“语义反证”做自动失效级联。

Worker 定向通信有实际收益：长时间并行任务可及时共享新观察，减少 Main 轮询转发。它应排在过程读取之后，因为许多“沟通需要”实际是缺查询入口。可复用 delegation_collaboration/Node inbox，加 `send_worker_message(target_delegation_id, summary, context_refs)`，控制端核对同 Mission、目标活跃、来源授权与引用；沿用稳定 ID、request_digest、queued/consumed/context_lost。消息不改变工具、工作认领或授权，不直接让 Worker 访问彼此 A2A token，不广播完整历史。Main 是否同步收到只取决于重要发现策略，避免每条消息都唤醒。

## E. P1 模块与算法借鉴

### 图与冷热摘要

B `agent/coldgraph.go` 的价值很具体：按真实边计算 live intent 祖先热集，排除 digest/covers 派生边；连续多轮冷却再折叠，连通分组并处理同父孤立节点；finding/goal 等关键节点不折叠，展开可取成员。默认 R=6、K=2 只是该实现参数，不是 rexak 的通用最佳值。

R 已有 overview/query、revision 绑定游标、来源引用、上下文预算和压缩。可在 `domain/graph_read.py` 或新的只读 projection 模块试验“冷区连通摘要”，以 graph revision+成员内容 hash 做可重建缓存，保留原图节点和按 ID 查询。收益是长任务概览减少重复细节；风险是摘要掩盖反证、失效或把 Work Item 状态变成图推断。**P1，先测图占用与检索失败，再决定**，不复制探索事实图或默认新增持久 digest 节点。

### 长期记忆

B `agent/tools_memory.go` 提供 global/company/task 的 save/recall，`agent/memory.go` 有预算内注入与 preference 优先，`memory_extract.go`/server/memory.go 有沉淀和管理。R 已有 `memory/store.py`、search/propose/usage、history_assistance 和历史证据检索；无需另引记忆框架。可借鉴的是用户可见的经验管理、来源/过期/反证查看和任务作用域筛选，保留 candidate/验证归属。不要直接启用所有 Worker 自动写 global 权威事实或每轮注入全部长期记忆。

### 成果与通用报告

R `domain/reports.py:ReportService/capture/publish/render_markdown/render_html`，api/routes.py 的版本、导出接口以及 TaskResults 已有成果交付。B `report/report.go/html.go` 也是偏安全报告，不构成通用成果模型已经成熟的证据。

真实增量是通用交付清单：复用 Artifact，加 `deliverable` 角色/标签、标题、简述、来源 work_item/operation；任务成果页按成果类别展示并导出 manifest+原件引用。建议新 `contracts/deliverables.py` 与 `domain/deliverables.py` 先做派生读视图；是否新增用户标注表取决于需要人工编辑的元数据，不能复制 Artifact 内容。验收含中文文件名、缺失工件、部分交付、失败任务仍可导出已完成成果。

### 模型与稳定性

B `llmpool/pool.go/health.go` 的有用方案是优先级链、同级轮询、窗口不够跳过、健康退避、失败成员的独立计量；这是比“列多个供应商”更具体的工程能力。R 已有模型配置、Main/Worker 绑定、用量与价格目录，不重复建设供应商 UI。

自动 fallback 建议作为可选 P1：在现有 provider/invocation 层实现显式策略，记录 requested/resolved binding 和每次尝试；部分流式输出或工具参数已经形成时不透明重试整轮，缓存/模型能力变化可见。不能把 B 的整 intent model_error retry 原样套到 R unknown operation 上，也不能把供应商切换当成重发外部工具授权。

B activity 丢失计数、分类日志、panic 转工具错误、故障回执可借鉴为诊断体验；R 已有协议/供应商/超时/取消分类、Runner recovery、Checkpoint 交付对账与 Executor fence，优先补可观测信息，不替换异常/恢复框架。Go panic recover 也不能机械翻译为吞掉所有 Python 异常。

## F. 文件级开发阶段与复杂度

以下均为未来建议，未在本轮创建实现或修改测试。

| 阶段 | 调整文件/接口 | 数据结构 | 前端 | 必须验证 |
|---|---|---|---|---|
| 1 过程读取 | 新 contracts/worker_traces.py、domain/worker_traces.py；tools/delegation.py；api/worker_* 只读路由；Worker 新 trace channel | 重用 visible_events/Operation/Artifact/MissionEvent；游标与 step_ref | TaskWorkspace/TaskResults 增过程搜索与详情 | 新旧历史、截断、跨 Mission 拒绝、inline/host 来源、Artifact 收据、页间新事件 |
| 2 工具目录/延迟装配 | registry.py、factory.py、middleware 新工具目录；Worker pi-runtime/remote-tools 可见 Schema | ToolDescriptor 从原 Schema 生成；catalog_revision/可见集合小引用，不存 handler | Tools 页面先只读；分组/可用性/上下文预览 | 官方 create_agent 多轮 load、checkpoint 恢复、工具对配、取消、隐藏后调用拒绝、最终请求大小 |
| 3 通用 MCP Client | 新 integrations/mcp、contracts/mcp.py、api/mcp.py、tools/mcp.py；callback 增 MCP 类型或专门 adapter | 服务配置为新增权威配置；目录为派生缓存；Operation/Artifact 不变 | MCP 配置/连接/发现/绑定 | 本地无害 stdio/HTTP/SSE、分页发现、错误/isError、多模态、断线未知不重发、凭据不泄露 |
| 4 自定义工具/Skill 联动 | tools/execution_resources.py 的 templates、skills/parser/service、contracts 和目录 adapter | 有版本的 ToolDefinition，引用包/模板/HTTP 描述；Skill 可选依赖字段 | Skill 资源树/缺依赖、工具 CRUD | argv/stdin、命名冲突、版本漂移、禁用、权限交集、脚本原件、同 tool_call 幂等 |
| 5 MCP Server | 新 api/mcp_server.py，复用 missions/work_items/repositories/artifact/control 命令 | Token scope 与可选幂等请求引用；不加任务表 | 设置启停、令牌 scope、调用审计 | 协议初始化、越权、分页、并发 start 去重、pause/cancel accepted 与 settled、重启查询一致 |
| 6 P1 体验 | graph_read、memory 管理、deliverables、provider/invocation | 优先派生视图/已有来源；只在需要持久用户配置时新增配置 | 经验、成果分类、模型路由解释 | 真实长任务样本、摘要可展开、引用不丢、模型失败计量 |

阶段 1 与 2 可分别独立交付；Skill 根目录体验不依赖 MCP，可提前。阶段 3 使用阶段 2 的目录与命名协议。阶段 4 优先提供统一 invoke 自定义工具，不必一开始将所有脚本扩成动态 Schema。MCP Server 读门面可以独立提前做，控制能力排在认证/幂等验证后。Worker 直接消息作为阶段 1 后的按需选项，不与过程查询绑成一次大改。

复杂度审查：

- 不采用 B 的固定 Planner、exploration Engine 或第二个 frontier；R 的 Main/Mission/Work Item 已承担目标与执行责任。
- 不将 B activity.detail 再复制为 R trace 全文表；原始正文仍只在 Artifact/Executor，trace 为查询投影。
- 不让工具描述、前端手写 Schema、OpenAPI 各维护一套参数。代码内置契约与外部工具发现各自有唯一来源，前端生成类型。
- 不以 Skill mcps 自动扩大权限，不让启用 Skill 触发全局配置改写或隐式安装依赖。
- 不用图边/消息暗中调度工作；source refs、事实关联、先决依赖语义分开，避免破坏当前 Work Item 结算与锁顺序。
- 不复制 B 任务总 deadline/强制预算耗尽收尾；R 保留单操作超时、槽位和授权操作数，而非新增任务总时长/费用硬限。
- 不把 MCP 连接缓存当执行真相；连接恢复与操作结果恢复分开。采用 SDK，维护适配层而非协议栈。
- 不为“形式对等”重做 Skill 包版本、Kali 执行岛、Artifact、Checkpoint、候选证据等级或现有任务台。

## G. 最值得优先开发的五项

1. **跨 Worker 过程查询/搜索**：已有数据与授权基础，直接帮助找回未上报观察和减少重复工具操作；先做可见历史/元数据搜索，再按 Artifact 补取。预计中等复杂度，收益容易通过任务日志衡量。
2. **工具目录与延迟 Schema 装配**：当前显式完整选择约 82.9 KB Schema，为后续扩展建立共同入口；预计中等复杂度，先测请求大小/工具选择准确性，不能只追求工具数变少。
3. **通用 MCP Client**：真实新增外部服务能力覆盖，复用现有工具 kernel、权限与 Artifact；预计中高复杂度，主要工作是副作用未知窗口与 Worker 接入，不是握手本身。
4. **可配置自定义工具适配 + Skill 依赖诊断**：把已有命令/脚本/HTTP 底座做成用户易用接口，节省反复开发 wrapper；预计中等复杂度，先模板调用，再按需暴露独立 Schema。
5. **MCP Server 任务/成果门面**：让个人其他客户端查看任务、读取成果、发指导与控制；只读版预计较低复杂度，控制版中等。复用领域服务，避免双重调度。

若近期用户任务主要受知识库导入体验影响，可将 Skill 根目录/资源树小改插入前两项；它不是需要重建 Skill 系统的理由。若尚无外部客户端需求，MCP Server 排在前三项之后。Worker 直聊、强依赖 DAG、冷热摘要及供应商池均等待具体任务证据，不占本轮最优先基础工程位置。

## H. 效果验收方法与限制

本轮没有真实模型对照，不评价 BaiZe 与 rexak 谁更能完成任务。后续每阶段用相同本地任务素材、相同起始信息、独立 Mission/数据库，记录：最终成果是否满足要求、被复用证据次数、重复外部操作数、Main/Worker 调用数、模型输入/输出/缓存 tokens、过程查找成功率、等待/取消/未知恢复是否可靠。

至少包括“两个 Worker 看到互补证据、其中一个未 report_finding”“长输出尾部包含关键反证”“中途新依赖、错误假设被证伪”“Main 休眠期间 Worker 继续产出”“断线后查询既有结果而不重发操作”五类场景。技术验收可用隔离真实数据库与本地协议服务；效果验收需要真实模型完成自然任务，不能用大量 Mock 用例宣称效率提升。

来源简记：本地 BaiZe origin 为 `https://github.com/Aqr325/BaiZe.git`，go.mod 模块名 `github.com/Autumn-27/baize`，LICENSE 为 GNU AGPL v3。按用户补充，仅记录事实，不开展许可证、fork 或上游归属专项；本轮未直接复用源码。未来决定实际直接复用方式时再处理对应要求。
