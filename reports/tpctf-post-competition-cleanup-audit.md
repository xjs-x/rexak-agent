> 历史审计快照：本文件描述清理前状态。2026-11-23 用户已取消赛事 VPS 的全部检查、备份和维护要求；相关待办作废，不是本地清理的阻断项。当前实现与验证以 `reports/tpctf-post-competition-cleanup-implementation.md` 为准。

# TPCTF 赛后功能清理审计

审计日期：2026-11-23（北京时间）。目标仓库：`C:\xjs\rexak-agent`。本轮只读代码/配置/历史与可达服务，仅生成本报告及架构交接报告；没有修改源码、配置、历史数据或服务，也没有执行实际清理。行号对应当前工作树，后续修改后应按符号重新定位。

## 1. 核心结论

恢复通用 Agent 不需要回退架构。建议去掉 CTFy Main 工具、平台客户端和附件适配、实例库存/关闭、continuous_competition、比赛 UI/API、VPN 自动交接和赛事技能/网关导入入口；保留统一 Ultra、A2A、Kali Docker/Pwn 工具、双图、记忆、附件交付、模型设置和通用稳定性补丁。

最重要的拆分点有四处：Runner 的生命周期与通用恢复；CommandGuard 的比赛消息补投与执行事件可靠投递；ResponseRecovery 的赛事 generation 与原质量恢复；Kali/Linux 部署中的比赛 VPN 和通用基础设施。禁止整文件回退 Runner、模型调用层或整个 deploy/linux 目录。

普通 Run 的当前行为应作为最小清理基线：官方自然 END；通用传输重连仍工作；空/损坏响应局部恢复耗尽后 failed 并保留 checkpoint。现有 30/60/120 秒持久化响应恢复只对显式持续比赛 Run 生效，不能描述为普通任务已有的自动恢复。如果希望将它推广为通用能力，应另作明确设计与回归，不借“删除赛事”隐式改变普通任务生命周期。

## 2. 基线、历史与验证范围

| 项目 | 证据 / 结论 |
|---|---|
| Git | master，HEAD `94bd7317210ebeb62276554e7d2cafb268adaee2`，11 月 19 日提交 |
| 脏工作树 | 35 个已跟踪文件修改，未见 staged；1127 行增加 / 117 行删除 |
| 未跟踪 | 可枚举 38,390 个；部分解题依赖目录权限拒绝，不能宣称全量读取 |
| 未跟踪且运行依赖 | continuous.py、ctfy_cleanup.py、ctfy_inventory.py、ctfy_attachments.py、deploy/linux 及专项测试等 |
| 四份指定报告 | continuous-run-fix、instance-context-consistency-fix、instance-capacity-fix、final-stability-fix 全部存在并已读取 |
| 后续补充 | `tpctf-p0-fixes.md`、`tpctf-run-210f8c-wait-status-fix.md` 等揭示通用修复和 11 月 20 日前端/API 增量 |
| 当前本机运行 | 8770 与 18770 健康端点连接拒绝；未取得已加载版本 |
| Python / Docker | 项目 Python trampoline permission denied；Docker 配置访问被拒且默认 pipe 不存在；本轮未运行回归或构建 |
| VPS | 现有私钥不可读、严格主机校验失败，未连接；当前进程/配置/容器/VPN/数据与源码一致性全部未验证 |

历史可可靠区分到以下粒度：11 月 5 日 `ad0d15a7` 已有 Ultra，11 月 7 日 `21237789` 已有缓存/用量修复，11 月 11 日 `008d0fd1` 已有重连/执行唤醒。11 月 13 日 `318a10a4` 同时提交 CTFy、Docker Kali 和统一 Ultra；11 月 19 日 `94bd7317` 混合模型配置、双图/Skills 与 CTFy VPN。新增四个未跟踪生产模块的交付时间由 11 月 19 日报告支持，逐行首次来源不在 Git 中，标记“来源待确认”。功能归类由实际调用关系决定，不由日期决定。

本轮扫描 src、worker/src/test、web/src、executor/src、tests、migrations、scripts、deploy、配置清单与相关文档；对命中项检查调用方及关键实现，另检查不含赛事词的通用修复差异。未逐字审计数万实验/解题依赖文件，未读出秘密文件内容，未执行平台发现或网络攻击。以下“完整清单”限于可访问的产品源码/配置引用面；VPS 与历史数据里的动态安装项另列待核对，不能宣称已穷尽在线环境。

## 3. 真实依赖关系与比赛功能

```mermaid
flowchart TB
  CREATE["前端 / SessionCreate / messages"] --> CFG["Run config_snapshot"]
  CFG --> CONT["continuous.py / 命令唤醒"]
  RUN["Runner END 与异常分类"] --> CONT
  RUN --> RECON["后台实例关闭核对"]
  REG["ToolSelection.ctfy_mcp"] --> WRAP["3 个 Main CTFy 工具"]
  WRAP --> MCP["CtfyMcpClient"]
  CONT --> MCP
  RECON --> MCP
  WRAP --> INV["库存 / 关闭 / 原 Operation 台账"]
  INV --> WC["WorkingContext 库存视图"]
  WRAP --> ATT["CTFy 附件适配"]
  ATT --> CORE["通用 CAS / Attachment / Kali 交付"]
  WRAP --> VPN["VPN 交接 / 宿主 broker"]
  VPN --> OVER["Kali VPN overlay 与入口"]
```

### 3.1 CTFy MCP 的边界

`execution/ctfy_mcp.py:96 CtfyMcpClient` 是基于 httpx 的有限 Streamable HTTP 实现，协议版本 `2025-03-26`，支持 initialize/initialized、JSON 或 SSE、MCP session 及有限分页目录。每次使用通过上下文管理器起停，不是独立常驻 MCP sidecar。响应/字节/总超时有界，严格 UTF-8，不自动重放写请求，不跟随携带认证的重定向；令牌由 CTFY_TOKEN 或独立凭据文件注入。

`validate_url/:81` 固定约束 HTTPS `/api/v1/mcp/`；`instance_state/:301` 又带 CTFy 精确实例 REST 查询，因此整个类不是已经存在的通用 MCP 底座。JSON-RPC/SSE 解码、错误白名单、目录分页等思路可复用，但目前没有其他平台调用方、通用 registry 或官方 MCP SDK 依赖。最小清理应删除此独占客户端，不为“可能复用”新建一套未验证 MCP 框架。

`tools/ctfy.py:128 ctfy_list_tools` 查询真实目录/Schema；`:208 ctfy_call_tool` 按目录调用子工具；`:554 ctfy_instance_inventory` 读台账。前两个包装器动态暴露平台能力，不能只删除某几个固定 start/submit 名称就认为清理完毕。READ_TOOLS/:35 加平台 readOnlyHint 用于效果分类，其他操作保守进入原 OperationRegistry。Schema 发现不代表本项目有完整通用 JSON Schema 执行引擎。

平台功能包含比赛/题单、问题/解锁、成绩、答案提交、实例及附件等。`_recover_challenge_read/:70` 是 CTFy 题目查询异常时的比赛题单回退；`_save_response/:171` 保存真实响应工件。下载成功经专用附件适配入通用 Attachment；启动成功可触发 VPN 交接；整题答对可触发安全关闭。CTFy token 不给 Worker/Kali；Worker 没有这三个工具的直接注册。

### 3.2 实例库存、容量、TTL 与关闭

没有独立 ctfy_instances 表。`ctfy_inventory.py` 在 tool_operations 原 JSONB 台账中记录/读取 instance_observation、instance_inventory、ctfy_instance_id、ctfy_competition_id、ctfy_challenge_id 等，由 `inventory/:265` 组合列表、已知 UUID 精确 GET 和历史观察；`latest_inventory/:121` 按 owner 和比赛/实例关联合成只读视图。

`starting/ready/stopping` 都占容量；平台空列表不能删除已知 ready；同题不同实例不合并；未知/矛盾/分页不完整保留不确定。创建前 `start_blocker/:389` 阻止容量满、同题重建、关联 unknown 与历史容量拒绝不变时的反复启动。TTL 是平台参数，不是本地普适任务时限；换 TTL 或 ToolCall 不绕过容量检查。没有通用自动释放候选决策或可靠实例级依赖隔离。

`ctfy_cleanup.py:36 completed_submission` 只认真实 correct=true、challenge_fully_solved=true 和有效 UUID。`:92 close_instance` 统一手工 stop、答完自动关闭与结束阶段收尾；稳定子操作身份避免重复 stop。先精确查，404/stopped 才 closed；202/stopping 是 pending，失联 unknown 后只 GET 核对。`:69 cleanup_blocker` 是 CTFy 关闭的 Run 级安全检查，查询通用 Worker/Job/Operation；删除此函数可以，但被查询的通用结算和取消机制必须保留。

`:225 close_run_instances` 仅在可信比赛结束时收尾本 Run 登记创建的实例；`:248 reconcile_instance_closures` 在 Runner 后台继续核对，包括父 Run 已失败的情况。WorkingContext 从原台账投影，非实时订阅。所有这些都是 CTFy 实例能力，即使普通 Run 也能使用，仍然属于应退出的平台功能，不能因“普通/持续共用”就误划为通用 Executor 资源管理。

### 3.3 持续比赛生命周期与通用恢复

`ContinuousCompetition(competition_id)` 在创建 Run 时显式给出，不从用户文本自动识别；活动 Run 不允许变更比赛身份。Run config_snapshot 保存 continuous_competition、continuous_end、continuous_response_recovery。没有新增数据库列/索引或迁移。

自然 END：Runner 安全检查后调用 `continuous.resolve_end/:173`；running 且有开放未完成题目时保存意图进入 waiting_user，冷却后由 `commands.wake_continuous_runs/:262` 向同一 Run 投递命令，继续原 Checkpoint。连续纯文本无工具进展则熔断。upcoming 使用带时区 starts_at，30–300 秒只查平台；未知阶段/暂时故障做有限 30/60/120 秒查询；past/ended/finished 先核实实例收尾，不能将 stopping 视为结束。

模型响应耗尽：`schedule_response_recovery/:53` 先要求 competition(run) 非空，核对 owner/generation/control/lease，在原配置持久化 30/60/120 秒退避，最多三轮，之后 wake_at=null。实际投递时推进 generation，ResponseRecovery 派生新模型决策身份，旧工具身份不变。它是赛事 opt-in 恢复策略，而不是普通 Run 已有的一般恢复承诺。

必须保留的通用层包括 `models/invocation.py:48` 的连接/可恢复 HTTP 重连及 524、Retry-After、独立物理尝试计费；`response_recovery.py` 的原响应质量检查/局部修复；`runtime/recovery.py:436` 无 Job unknown 操作检查；Runner 后台巡检隔离；最终回答归档、资源结算与控制竞态保护。具体拆分见第 5 节。

### 3.4 Prompt、工具文案和外部指令

Main Prompt 22 `agent/prompts/system.py:67` 只有一条明确 CTFy 容量处置指令，其余题型分析、Web/Pwn/Crypto、动态探索、证据、unknown、附件与通用 CTF 目标应保留。工厂 Ultra 协作段、Pi Worker SYSTEM_PROMPT 和 taskPrompt 没有 TPCTF 平台专用指令，report_finding/独立质疑假设/复用可靠事实是通用规则。

`tools/ctfy.py` 的工具描述、库存 read_more、WorkingContext note、持续命令文本、前端等待文案是额外注入面。`deploy/linux/skills/tpctf-answering/SKILL.md` 是明确赛事技能，包含比赛发现、三实例限制、per_team 附件、WireGuard、submit_answer/多问题/计分规则，应退出默认可加载目录。

未发现产品源码实现固定 35/45 分钟选题轮转或独立跨题 Session 调度器；历史报告也明确其为用户 Prompt 约束。比赛目标、规则或技能版本可能已在历史 Run/Command/Checkpoint 和已安装 Skills 中保存，不能据源码清理将历史消息重写。VPS 当前实际安装的技能、默认选择和绑定尚未验证。

## 4. A/B/C/D 清理清单

分类以当前用途为准：A 是平台独占实现或已废弃赛事入口；B 是通用核心；C 是同文件/协议混合，需要按分支拆分；D 是用途、部署、历史来源或保留价值尚需确认。历史数据和报告不因 A 类代码退出而自动删除。

### 4.1 A：明确赛事专用的实现与入口

| 文件 / 符号 | 当前作用、调用与测试证据 | 建议动作 / 回归风险 |
|---|---|---|
| `execution/ctfy_mcp.py:66,81,96` load_token/validate_url/CtfyMcpClient | 仅 ctfy 工具、库存/关闭、continuous、VPN、探针及专项测试调用；unit/test_ctfy_mcp | 先解除所有调用后整文件删除；残余 import 会导致普通 Agent 装配失败 |
| `tools/ctfy.py:128,208,554,574` 三工具/CTFY_TOOLS | registry 动态注册；调用库存、关闭、附件、VPN；test_ctfy_mcp、test_ctfy_instance_guidance | 整文件删除；保留 Operation/Artifact 工具层；不只删 start/submit 子名称 |
| `tools/ctfy_inventory.py:44,81,121,265,389` | 比赛身份回退、观察、库存、容量/start 防重；ctfy.py、WorkingContext、cleanup；test_ctfy_inventory、instance_context | 删除文件及 Main 库存注入；历史 result_snapshot 原样保留 |
| `tools/ctfy_cleanup.py:36,69,92,225,248` | 整题答对、手动/结束自动关闭、后台 GET 核对；ctfy.py、continuous、Runner；test_ctfy_cleanup | 先去 Runner 回调再删；不能删除 Worker/执行资源的通用取消与结算 |
| `domain/ctfy_attachments.py:19,53` | 两类平台 download envelope→CAS/Attachment；ctfy.py 唯一生产调用；unit/test_ctfy_attachment_decode | 可直接去适配层；无需替代器；历史 ctfy_mcp 附件仍需通用读取 |
| `execution/ctfy_vpn.py:32,148` | 启动/查询实例后下载官方 WireGuard 配置、调用宿主部署/握手；test_ctfy_vpn | 解除 ctfy.py 调用后删除；运行中的 VPN 配置不在本轮/默认源码删除内 |
| `runtime/continuous.py:27,32,53,93,113,173,242,260` | 冷却、轮询、响应退避、比赛观察/结束；Runner/commands；continuous 两套集成测试 | 按第 5 节先拆共享调用再删整模块；需要处理旧已启用 Run 的恢复边界 |
| `compose.ctfy-vpn.yaml` | Kali NET_ADMIN、tun、配置 mount、VPN healthcheck；kali_docker.py 选 overlay | 下阶段移除引用后删除；单删文件会使旧 VPN 文件触发的启动失败 |
| `deploy/kali/vpn.py:71` | 比赛 WireGuard、split DNS、回调入口保护；镜像 COPY 和 entrypoint import | 先改 Dockerfile/entrypoint 再删；容器需维护窗口重建才能真正退出 VPN |
| `scripts/check_ctfy_mcp.py` | 独立平台只读探针，依赖 CtfyMcpClient | 删除脚本/当前使用说明；通用 health/capability 探针保留 |
| `open-tpctf-console.cmd`、`scripts/open_tpctf_console.ps1` | 固定赛事 VPS SSH 隧道/控制台入口；不被本机 start-workbench 主流程依赖 | 可删除赛事入口，若继续使用 VPS 可单独通用化；不要动原 Rexak Agent 入口或 SSH 私钥 |
| `deploy/linux/configure_gateway.py:31` | 强制 pk_ 平台会话、固定 tpctf-gateway Provider 的一次导入器 | 退出赛事导入命令；通用模型设置已能配置兼容 Provider，无需新实现 |
| `deploy/linux/skills/tpctf-answering/SKILL.md` | TPCTF v2.7 答题/附件/实例/VPN/提交规则；平台技能安装资料有引用 | 删除分发入口前查已安装版本和新任务默认绑定；历史 skill_versions/CAS 不删除 |
| `deploy/linux/compose.vpn.yaml`、`rexak-vpn.socket`、`rexak-vpn@.service`、`vpn_broker.py` | infrastructure 条件加载 overlay；systemd socket 驱动受限 root VPN 操作 | 去依赖后退出模板；在线 unit/interface 的停用须下一阶段维护，不做文件即服务停用的假设 |
| `.env.example:27` CTFy 配置块 | 产品默认配置入口，settings/client 对应；本机 .env 也有相关变量名 | 删除模板项与读取点；真实环境/凭据单独归档处理，不能直接删整个 .env |
| `docs/ctfy-mcp.md`、`docs/ctfy-vpn.md` | 已退役平台功能的当前使用指南；引用脚本/配置/旧工具数量 | 从当前指南入口撤下，可移历史归档；移位后更新相对链接，不伪造历史验收 |

### 4.2 B：必须保留的核心与比赛期间通用改进

| 文件 / 符号 | 当前作用、调用与相关测试 | 保留理由 / 修改风险 |
|---|---|---|
| `agent/factory.py:180,239`、state.py、context.py | create_agent、schema 8、RunContext；Runner 装配；test_ultra_mode/response_recovery/working_context | 架构主干；不删旧 checkpoint 兼容节点来完成赛事清理 |
| `tools/delegation.py`、`domain/agent_delegations.py`、execution/a2a_worker.py | Main→Pi、结果/取消/实时发现；ultra_delegations/collaboration/final_review 测试 | 通用协作，不能把 CTF 词当赛事专用 |
| `worker/src/{server,executor,store,task-package,collaboration,evidence,remote-tools}.ts` | A2A、任务保留、基础工具、report_finding 与证据；Worker 测试/ultra_node_suite | 当前没有 CTFy 直接注册，不需要为删平台能力拆除 Worker |
| `worker/src/pi-runtime.ts:113` transformContext | 去掉将 96 KiB 存档阈值误当请求窗口的 min；worker/test/graph.test.ts 新大窗口/超限用例 | 比赛期间通用预算修复；回退会使普通大上下文委派失败 |
| `worker/src/model-provider.ts:67` realStream/诊断、worker/test/model-provider.test.ts | 白名单 HTTP/Request ID/Retry-After/取消等持久化；可查询指标 | 通用错误可观测性，应保留；不是 Python 自动重连 |
| `models/invocation.py:48` invoke_attempt | 通用重连、524>=120s、Retry-After/结构化 hint、逐次计费；test_model_transport_reconnect | 保留全部行为，至多清理“contest gateway”注释；不回退文件 |
| `runtime/recovery.py:436 decide_recovering_runs` | 外连接识别无 Job unknown；test_recovery_order、test_resume_api | 外部控制面或未来工具仍需要；删除后会错误重放副作用 |
| Runner `_probe_waiting_runs` / `_serve_sessions` | 将慢后台探针与其他 Run 接纳隔离；unit/test_runner_probe_isolation | 不含赛事关键词的新增测试也是通用可靠性，必须保留 |
| `tools/operation.py`、execution_dispatch.py、execution_resources.py、remote.py | 幂等、围栏、资源结算/Artifact；execution_identity/fence/provenance/final_controls 等 | CTFy 复用了它们，去平台无需删底座 |
| `executor/src/workbench_executor/**`、execution/client.py、tunnel.py | HTTP/浏览器/命令/脚本/PTY/文件、Ledger、SSH、控制协议 | 生产 Executor 核心未发现赛事直接依赖；保留功能与身份/安装验收 |
| `domain/session_graph.py`、graph_read.py、worker_graph.py、tools/session_graph.py、worker/src/graph*.ts | Main 写双图、Main/Worker 只读共享图、来源/revision/分页；shared_graph_p1、session_graph、Worker graph 测试 | 11 月 18 日通用新增，不能随赛事大提交回滚 |
| WorkingContext/ContextBuilder/compaction/history_assistance/decision_memory 主体 | 同 Session 上下文/摘要/召回/缓存前缀；prompt_cache、prompt_cache_usage、working_context | 只去库存字段；保留通用状态快照和原文来源 |
| domain/attachments.py、tools/attachments.py、attachment_delivery.py、evidence/artifacts.py、binary/** | 普通上传、CAS、静态分析、Main/Worker Kali 交付；attachment_delivery/materialization 等 | 原字节交付、路径语义和历史读取仍有价值 |
| model_settings/provider/shared_worker_model/api/worker_model、费用归一化 | 任意已配置 Provider、父 Run 绑定、缓存/费用/鉴权；model_catalog_settings/shared_worker_model | 删除比赛 Provider 配置不等于删除 Provider 架构或自动替换旧 Run |
| `compose.yaml`、compose.kali.yaml、主启动器、Docker/Pwn 工具链 | 本机 DB、独立 Kali、原桌面入口；test_kali_docker 的通用用例 | 统一 Ultra 和 Docker 是独立产品决策；不恢复 Standard 可执行入口 |
| `tsecbench/**` 与可选 benchmark 依赖 | 另一独立评测适配，不依赖 CTFy | 不在用户本轮明确 TPCTF 范围；若将来全部平台剥离另定范围 |
| migrations/versions 全部既有迁移 | 通用业务表/Ultra 默认/图/附件等；bootstrap 版本核对 | 不删历史迁移或 downgrade；没有专门 continuous 迁移可删除 |

### 4.3 C：必须精确拆分的共享文件与协议

| 文件 / 符号 | 调用关系及证据 | 建议拆分动作 / 风险 |
|---|---|---|
| `tools/registry.py:43,139,200` ToolSelection/default_selection/build_tools | ctfy_mcp 字段→manifest→条件 import CTFY_TOOLS；factory/Runner 依赖 | 去字段、to_manifest 分支和两处配置读取/注册；保留 ultra、能力裁剪、禁用原因与全部通用工具 |
| `config/settings.py:84,204` CTFy 字段与路径 expand | client/tools/registry 和 .env.example | 去四个 ctfy_mcp 配置及 expand 列表项；其余 Settings 不变，清理真实 .env 项另维护 |
| `agent/middleware/working_context.py:22` | 无条件 import 库存并 query；其后附件/图/环境仍通用 | 只去 compact/latest_inventory 及 view.ctfy_instance_inventory；删模块前必须解除该 import |
| `agent/prompts/system.py` CTFy 容量一条 | Main 固定 System；test_ctfy_instance_guidance | 去平台条目、递增 Prompt 版本并记录变更；保持通用探索/CTF/证据/协作原则 |
| `runtime/runner.py:361,474,491` | step/probe→wake_continuous_runs；poll_delegations→reconcile_instance_closures | 去赛事调用/专属错误日志，保留独立后台探针、Job wakeup、委派核对和异常隔离 |
| `runner.py:1535 _resolve_after_segment` | 普通归档与持续平台 END 混合；共享 pending/unsettled/finite 检查 | 恢复单一普通 END 分支：归档、原资源核对、MODEL_FINISHED；不删无 Job unknown 或有限资源检查 |
| `runner.py:1894 _classify_exception` | ModelResponseUnavailable→schedule_response_recovery→赛事等待；其他异常通用 | 去赛事恢复调度；普通响应耗尽行为保持。若另做通用持久恢复，需先建通用策略和测试 |
| `runner.py:2047 _finalize` | 等待提交的 continuous 条件控制保护、completed 通用控制保护 | 去赛事条件，不去 Session/Run 锁、is_current_owner、paused/cancelled/control_version 优先级 |
| `runtime/commands.py:46,262` | submit_message 校验比赛 snapshot/幂等；wake_continuous 独立函数 | 去比赛入参比较/payload 与整个 wake 函数；保留普通 MESSAGE 幂等、控制版本和命令队列 |
| `middleware/command_guard.py:118,213` | _replay_delivery 先补 continuous command，再补 ExecutionDeliveryBatch；消费 source 有三类 | 去比赛补投及 source 枚举项；保留执行事件/资源义务消息和崩溃重投，不回退整个方法 |
| `middleware/response_recovery.py:85,313` | 异常 logical_call_id 通用诊断；读取 continuous_response_recovery.generation 并派生逻辑身份 | 去赛事 generation 读取/哈希分支与专用 RunRow import；原质量恢复/拒绝/每次记账不动；logical_call_id 可保留为通用可观测字段 |
| `contracts/identity.py:129,135` | ContinuousCompetition、SessionCreate 字段、草稿检查 | 去专有类型/字段，后端拒绝新赛事配置；若需兼容旧调用，要明确过渡响应而非静默启用 |
| `contracts/models.py:126,133` | ContinuousWaitRead 与 RunSummaryRead 两字段 | 去新 API 赛事投影；保留 model_response_saved、执行模式、普通 status/usage；历史 JSON 不受 DTO 删除影响 |
| `api/routes.py:401,423,518,562,987` | SessionCreate/messages→Run JSON；snapshot 输出 continuous_* | 去入参、注入、草稿赛事限制和两投影；不要删 Session/Run/消息/附件绑定/模型锁 |
| `web/src/App.tsx`、api/client.ts、Attachments.tsx | send 回调新增 continuous 第六参；client.message 序列化 | 同步去 type/import/可选参数及转发，保留附件草稿/幂等键/skillRefs |
| `web/src/console/{ChatView,useWorkbench,Workbench}.tsx/ts` | checkbox/比赛 ID、modelLocked、创建/附件发送、详情/自动等待 | 去创建入口/传参/展示，StateCard 普通 waiting_user/tool/recovering 继续正确显示 |
| `web/src/console/labels.ts`、console.css | automaticWait/runLabel/canResume 依赖 continuous_wait，CSS .continuous-options | 删除赛事等待映射及专用 CSS；还原普通继续/暂停入口，保留通用状态映射 |
| `web/openapi.json`、web/src/api/generated/schema.d.ts、web/dist | 后端 Schema 导出、类型和运行静态包；openapi/dist 被 gitignore | 由真实后端重新生成并构建，不能只手删 d.ts；旧 dist 仍可在运行中暴露旧入口 |
| `scripts/kali_docker.py:29,32,43,175,279` | 通用 configure/activate + VPN_CONFIG/overlay/导入/锁/切换/status 命令 | 去 VPN 专用常量/函数/CLI 分支/overlay 检测；保留凭据/主机身份/能力/通用启动，避免残余旧文件触发加载 |
| `deploy/kali/{Dockerfile,entrypoint.py,sshd_config}` | COPY/import/start_vpn 与通用 SSH/Executor 起停耦合；管理监听的隔离设置有通用价值 | 移除 VPN COPY/import/start/生命周期；审查包依赖后去仅 VPN 所需包；保留 ripgrep、Pwn/Web、SSH 身份与监听保护 |
| `deploy/linux/{bootstrap,infrastructure,backup_drill,validate_storage}.py` | 通用数据/备份/服务 + CTFy secret/owner/overlay/VPN 文件 | 按读取点删赛事依赖；现存 owner/凭据/卷名不随模板改写。备份必须继续覆盖保留数据 |
| `deploy/linux/compose.yaml` | 通用 DB/Kali，名字及 volumes 为 rexak-tpctf-* | 可先保留显式现存卷名，仅文案去赛事；改卷名必须有迁移映射，否则会新建空库/空工作区 |
| `deploy/linux/rexak-{api,runner,worker,infrastructure}.service` | 通用 service/权限/资源边界，infrastructure 当前条件载入 VPN | 保留主体；与去 VPN 后的 infrastructure 对齐，不能整目录删除使服务依赖失效 |
| `tests/integration/test_attachment_materialization.py` | source 参数覆盖 user_upload/ctfy_mcp；普通 ZIP 与 Worker 交付同用例 | 去平台造附件分支，保留上传/交付/哈希/跨 Session/丢回执检查 |
| `tests/integration/test_resume_api.py:147`、tests/recovery/test_recovery_order.py:274 | 用 ctfy_call_tool 模拟无 Job 未决副作用与独立 Run | 改为通用 synthetic control-plane effect，保留安全断言；不因名称带平台而删测试 |
| `tests/integration/test_continuous_competition.py:309` | test_worker_diagnostic_really_persists_in_isolated_database 不依赖赛事业务 | 先移至 Worker/模型专项测试再删其余持续比赛文件；避免丢真正落库的诊断验收 |
| `web/src/{App.test,console/Attachments.test,console/useWorkbench.test}.tsx` | 赛事参数测试与普通模型/附件/草稿测试同文件 | 只去专用断言/fixture 字段，保留普通发送路径；test fixture 应同步 API 类型 |
| `tests/unit/test_kali_docker.py` | configure/activate 凭据保留和 host identity + VPN 导入/切换 | 前两类保留，VPN 用例删除或随新部署方式替换，不能整文件删 |
| README、docs/architecture/deployment-quickstart/team-setup/kali-docker、implementation-status、decision 0028 | 当前架构说明与历史验收/赛事关联混合 | 更新当前入口、保留历史事实标注；0028 的 524 通用决策需在现行说明延续，不能把历史报告重写成从未实现 |

### 4.4 D：需要确认或仅作归档的数据/配置

| 对象 | 现有证据 / 调用方 | 建议与风险 |
|---|---|---|
| `/opt/rexak-agent` 在线部署和 systemd override/timer/cron | 本轮 SSH 未通过；本地模板不是现场清单 | 待可信只读复核，不依据历史 PID 停服务；本地没看到 timer 模板不代表远端没有定时任务 |
| `.env`、CTFy 凭据、WireGuard profile 与历史 retained profile | 本机只枚举变量名；平台客户端/overlay 读取；VPS 文件不可见 | 先受控备份，再停用相关配置引用；删除/撤销凭据和私钥需另定范围，报告不输出值 |
| 模型设置中的 tpctf-gateway/zhengshisai11 等 | 导入器及报告证明曾配置，当前默认/有效期未验证 | 可取消比赛默认选择但保留通用 Provider；不删旧 Run 绑定所需记录或 Key 引用；新默认由用户明确 |
| 实际安装 tpctf-answering 及安装/版本/CAS/Run refs | 源码有分发文件，历史资料有安装记录；当前生产安装状态未读 | 先解除新任务默认/推荐，再决定归档安装；历史 Skill 版本作为来源保留 |
| `reports/tpctf-*`、ctfy-*、tpctf-vps-migration/**、decision 0028 | 审计/验收/故障/比赛证据；当前文档链接可能指向它们 | 推荐只归档并调整当前指南入口，默认不删除；不是运行依赖，也不是可随意丢弃的证据 |
| `_ctf/`、.ctf-crypto1、burnheart-web、work、ctf-redstone、pwn1-analysis 等 | 大量未跟踪解题材料/第三方依赖，有权限拒绝；未证明被产品 import | 来源/价值逐项确认，不能 git clean 或按比赛字样批删；可能含唯一解题成果/附件 |
| experiments、local-server、散落脚本/JSON/文本 | 用途与 TPCTF 关联不完全确定，含旧研究 | 排除默认源码功能清理；另做资料整理，不输出潜在秘密内容 |
| 历史 Run/Checkpoint/Artifact/成绩/提交/Job/Operation | 持久化审计和恢复链，部分与代码/配置身份关联 | 单独数据保留政策；默认原样保留，不把运行数据当源码垃圾 |
| 三个 Alembic head 与在线 schema | 静态解析为 ab71c0d28e44、b903eaf18201、d240a68c917e；installed 未读 | 保留现有迁移图；上线前只读核对全部 head，不顺手 merge/downgrade |

## 5. 最需要谨慎的共享逻辑

### 5.1 不应因删 continuous.py 丢失的稳定性

Runner `_resolve_after_segment` 里普通 Run 的最终回复保存、unresolved_tool_messages、未决 Job/WaitSet、无 Job Operation、有限命令/脚本核对均保留。删除 `competition/resolve_end` 导入和分支后，仍须在通用完成提交处复核 control_version/owner_generation。`_finalize` 的 COMPLETED 保护与暂停取消优先级独立于赛事。

`_classify_exception` 对 ModelResponseUnavailable 的赛事调度可去掉；保留 ModelResponseRefused、供应商内容拒绝、ModelRequestTimeout、APIConnectionError、数据库和上下文错误分流。通用 `models/invocation.py` 的 524 重试和服务器退避提示不动。去 ResponseRecovery 的 continuous generation 前，确认没有仍要运行的旧赛事 Run，否则原耗尽节点可能在重入时立即耗尽；这不是删除源码后可以忽略的数据问题。

### 5.2 消息可靠投递不等于比赛接续

CommandGuard `_replay_delivery` 有两段不同来源：前段读 continuous_end.command_id 补发比赛 HumanMessage；后段由 ExecutionDeliveryBatchRow 重放已经消费但未进入 Checkpoint 的执行通知。只删前段。`source` 集合中 execution_duty/execution_events 仍需要，不能将所有系统来源命令视为赛事遗留。

`runtime/recovery.py` 的 outerjoin 和无 Job unknown 检查来自比赛故障，但适用于任何控制面工具。将测试用例名称/fixture 中的 ctfy 改成合成通用操作即可，不恢复 inner join。

### 5.3 外部附件适配与通用文件链

删除 CTFy envelope decode/import 后，保留 ArtifactStore、AttachmentRow.source、metadata_json、材料化与 input-files 的稳定身份。不要从 schema 移除可接受的历史 source 字符串，也不要批量把 ctfy_mcp 改成 user_upload 伪造来源。现有平台附件保持可读，不产生新的平台下载。

### 5.4 部署配置不能按字符串批量替换

Kali 是通用执行岛；比赛 VPN 是其可选网络层。必须先解除镜像 COPY、entrypoint import/start、compose overlay 和宿主自动检测，再退出相关配置。现存 profile 即使不删，也不得继续触发自动加载。关闭 VPN/重建 Kali 会终止或影响真实任务，必须先查活动 Job/PTY/Worker 和未知操作。

Linux 的 tpctf owner 是权限身份，volume 名是数据身份，SSH hostkey 是信任身份，都不是普通 UI 文案。模板改为通用默认不能重写已存在的 WORKBENCH_OWNER_ID 或自动换卷。通用 root broker 模式可将来复用，但目前只有 CTFy VPN 用途，不需要为保留模式继续运行高权限服务。

## 6. 测试、前端、数据库与依赖专项

| 范围 | 处理方式 |
|---|---|
| 纯平台后端测试 | 删除 unit/test_ctfy_mcp.py、test_ctfy_vpn.py、test_ctfy_attachment_decode.py、test_ctfy_instance_guidance.py；删除 integration/test_ctfy_cleanup.py、test_ctfy_inventory.py、test_ctfy_instance_context.py，在通用断言迁移后删除持续两套测试 |
| 纯赛事前端测试 | `web/src/api/continuous.test.ts` 删除；`ContinuousWait.test.tsx` 的赛事等待部分删除。若保留通用自动恢复展示，另建通用 DTO/fixture 后迁移，而非留下 continuous 类型 |
| 混合测试 | attachment_materialization、resume_api、recovery_order、test_kali_docker、App/Attachments/useWorkbench 测试逐用例拆；Worker 诊断落库从 continuous 文件迁出 |
| 不带赛事词的关键保留测试 | test_runner_probe_isolation、test_model_transport_reconnect、test_response_recovery、test_execution_delivery_recovery、Worker graph/model-provider，不能漏掉 |
| API 同步 | SessionCreate、messages Body、RunSummaryRead 和 snapshot 同步去专用参数；客户端签名、附件发送链、自动等待控件一起改；重新导出 OpenAPI/生成 TS 类型 |
| 数据库迁移 | 最小方案不需 DDL；没有专有列/索引/表可删，JSONB 老键可保留只读。不要删除 c8a7d65f021b Ultra 默认迁移或任何历史 migration |
| 历史恢复策略 | 保留历史浏览；旧 continuous Run 不能在新 Runner 中静默按普通任务执行。建议显式阻止带旧赛事策略的历史 Run 恢复并解释退役；此行为需下一阶段实现和测试，当前尚不存在 |
| 包依赖 | 没有独占 MCP SDK 包可卸；httpx/asyncssh/A2A/Pi/pg 均有通用调用。清理前不改 uv/npm/pnpm 锁文件；镜像包 wireguard-tools/dnsmasq 仅在确认独占后去，iptables/ripgrep 不按一行安装语句整体删 |
| 构建产物 | Worker dist/Web dist/OpenAPI 可能被忽略且当前运行可依赖；必须完整重建/替换，不以 git diff 无变化证明同步 |
| 文档/维护 | 删除当前赛事使用入口，归档验收资料，修正 README 的 Standard/Ultra 和模型绑定旧描述；当前扫描没发现本地赛事 timer 模板，远端 timer/cron/自动化未验证 |

## 7. VPS、网络、凭据与遗留资源

本轮实际尝试读取 `root@59.110.22.46` 的主机时间、systemd 状态、docker ps 和 Git HEAD；SSH 在认证之前失败，命令没有在 VPS 执行。错误为现有部署私钥 `C:\Users\HP\.ssh\rexak_tpctf_2026` 不可访问，且当前会话无法取得已信任主机记录。没有禁用 StrictHostKeyChecking、导入新 hostkey、请求提权或改变权限。

后续只读核对清单必须包含：systemd unit/drop-in/启动时间/PID 与 restart 计数、进程工作目录与已加载版本、API/Worker 鉴权 health/Card、容器 image ID/mount/network/volume/health、已安装 Executor 逐文件哈希与 boot_id、活动 Run/Command/Worker/Job/Operation/资源、CTFy 未确认关闭记录、VPN interface/路由/DNS/握手、timer/cron、日志目录大小/轮转和遗留容器。只输出状态和脱敏统计，不能打印 environment 全量、docker inspect 的全部 Env、wg showconf 或 journal 原文中可能的秘密。

以下是代码/历史资料提供的定位项，不是本轮确认存在的在线配置：

| 变量/配置 | 位置 / 用途 | 后续处置 |
|---|---|---|
| WORKBENCH_CTFY_MCP_ENABLED/URL/TIMEOUT_SECONDS/CREDENTIALS_FILE、CTFY_TOKEN | Settings、.env/.env.example；VPS `/etc/rexak-agent/workbench.env` 与 `/etc/rexak-agent/secrets/ctfy.json` | 解除代码后退役运行变量；token 值不输出，是否撤销单独决定 |
| WORKBENCH_CTFY_VPN_SOCKET | `execution/ctfy_vpn.py`；`/run/rexak-vpn/control.sock`、rexak-vpn.socket | 退役 broker 依赖；实际 unit/override 待查 |
| CTFY_CALLBACK_PORTS | 根 VPN overlay、deploy/kali/vpn.py | 去比赛回调端口配置；保留通用管理接口保护 |
| WireGuard 私有 profile | 本机 `data/kali-docker/ctfy/wg0.conf`；VPS `/var/lib/rexak-workbench/kali-docker/ctfy/`；容器 `/etc/rexak/ctfy-wg.conf` | 配置、retained profile 和私钥受控备份；先停用挂载/路由再按明确范围处理文件 |
| OPENAI_BASE_URL/OPENAI_API_KEY/MODEL_ID 或 OPENAI_MODEL | configure_gateway 输入私有文件；共享 settings/models.json 和模型 secret 文件 | 通用 Provider 保留，比赛默认值/会话有效期待核，不复制或输出密钥 |
| WORKBENCH_DATABASE_URL/SESSION_SECRET/ACCESS_TOKEN/EXECUTOR_TOKEN、ULTRA 服务认证配置 | 本机 .env、独立配置；VPS workbench.env、postgres.env、secrets、Worker 配置 | 属通用运行身份，保留；不能随 CTFy token 一起删除 |
| rexak-tpctf-postgres / rexak-tpctf-* volumes | `deploy/linux/compose.yaml` 声明 | 名称含赛事但很可能持久化全量数据，默认保留不删 |
| `/var/lib/rexak-workbench/validation/tpctf-*`、`/var/log/rexak-agent` | 历史备份/验收/日志定位，报告有引用 | 未现场枚举和计量；不能自动清空或宣称已无活动资源 |

## 8. 最小、安全、完整的实施顺序

### 8.1 先建立可回滚基线（本轮未执行）

在维护窗口前，记录 HEAD/branch/index、完整 tracked diff 和 untracked 清单。仅 Git commit/bundle 不足：当前四个关键生产模块及 deploy/linux 不在 HEAD，build/dist、.env、数据根还被忽略。应对源码、未跟踪运行文件、前端/Worker 当前产物建立独立只读快照及 SHA 清单，确认不可读目录并保留原件，不能把“跳过未读文件”的压缩包当完整备份。

配置/Key/SSH hostkeys/WireGuard 与 DB/CAS/Executor 台账使用受限备份，不放进公开 Git 补丁或报告。数据库备份覆盖 app、agent_checkpoint、agent_memory、ultra_worker 和 Alembic 版本，CAS 备份保持 relative_key/hash；备份 Kali workspace、Ledger 和 hostkey volume。需要一次离线恢复校验，但不能用生产库覆盖演练。后续若建立清理分支，也必须从当前工作树快照出发，不直接从 HEAD 导出丢掉未提交成果。本轮没有执行 commit/reset/clean/checkout 或创建快照文件。

### 8.2 先锁定语义与保留断言

决定最小行为：普通 Run 保持现有自然结束和局部恢复；不新增通用持久重试。将无 Job unknown、后台探针隔离、524/Retry-After、Worker 大上下文与诊断落库列为不可回归项。迁出混合测试中的通用用例，增加“CTFy 配置不存在时普通 Ultra 工厂可装配”和“旧 continuous Run 不被自动恢复”的定向验收。

若用户要通用持久响应重试，则独立抽出与平台无关的恢复意图、generation/投递和等待显示，测试 ordinary Run 和取消/unknown 竞态后，再删赛事依赖。这比最小删除范围更大，不能在没有新行为决定时自动进行。

### 8.3 解除入口与内部依赖

先去 UI/API 的新建持续选项，统一 DTO/client/send/附件草稿传参；再拆 registry、WorkingContext、Prompt、Runner/commands/CommandGuard/ResponseRecovery 的赛事分支。通用 END、恢复、资源/Worker 结算始终保留。随后删除 CTFy tools/client/inventory/cleanup/attachments/VPN、纯平台测试与探针；让导入和工具 manifest 无悬空名称。

不新建空壳兼容 ctfy 工具来保留已退役入口。历史 operation/tool_name/source 作为数据可读；新执行入口拒绝退役策略。若旧 Checkpoint 存有尚未结算 CTFy ToolCall，不跳过、不伪造 ToolMessage 或成功回执，按历史只读/人工处置保留。

### 8.4 处理网络和部署模板

拆 kali_docker.py、Dockerfile、entrypoint 和 Linux infrastructure 的 VPN 部分；移除 overlay、socket/broker 和赛事技能/导入器的分发。保留通用 Linux services、备份、日志、数据路径、volume/owner 身份和原 Windows 入口。更新当前指南与配置模板，历史报告归档策略另定。

### 8.5 重建、回归、维护切换与核对

重导出 OpenAPI/TS 类型，构建 Web 和 Worker，执行第 9 节回归。在可信只读访问恢复并核对活动任务后，才安排部署。API/Runner 因源码改变需加载新进程；前端替换产物；Worker 若代码/测试迁移影响 dist 则重构建并核对运行产物，未改运行代码且哈希一致可保留进程。Kali 的 VPN 入口/镜像变化需镜像/容器更新，活动命令/PTY 期间不能重建；Executor 核心未改且安装哈希一致时不额外覆盖 Python 文件。

切换后核对新进程启动时间晚于文件安装、关键源文件/产物哈希、在线 Schema/工具 manifest、正常状态显示、Worker 身份和 Executor boot_id/capabilities。loaded-runtime-v2 仅部分覆盖，不能独作全量加载证明。原桌面入口应另做 API-only 不恢复历史任务的验收，不自动发起真实模型或靶场实验。

### 8.6 回滚

按可审查的小批次保留：协议/UI、Runtime、平台删除、部署网络四个补丁集合；每批记录新增/删除/修改及产物哈希。回滚恢复该批源码和构建产物并按维护程序加载原版本，不执行 git reset --hard 或 clean，不覆盖他人的新变更。最小方案无 DDL，因此无需生产库 downgrade；发生新业务写入后也不应为回滚源码整库恢复旧备份。VPN 回滚保留旧 profile、卷、hostkey 和路由证据，在无活动执行时恢复原 overlay/镜像。历史状态不得为了验收显示成功而改写。

## 9. 清理后的最小回归与验收集合

以下为下一阶段应运行的检查，本轮未执行，不能标记已通过。确定性测试使用随机隔离 PostgreSQL 和临时数据根，排除 real_model/real_executor，不访问赛事平台。

| 验收组 | 最小保留集合 / 关键断言 |
|---|---|
| 装配/无平台依赖 | unit/test_ultra_mode.py、test_execution_gating.py、test_targeted_runner.py；在没有所有 CTFy 设置/凭据时 Main 可构造，manifest 不含 ctfy_*，Worker 无平台 token |
| 模型可靠性 | integration/test_model_transport_reconnect.py、test_response_recovery.py、test_model_request_timeout.py；524/Retry-After、每物理尝试计费、拒绝不重试、损坏 ToolCall 不执行、普通耗尽语义 |
| 调度恢复/控制 | unit/test_runner_probe_isolation.py、test_runner_concurrency.py；recovery/test_recovery_order.py、integration/test_resume_api.py、test_pause_continuation.py、test_execution_delivery_recovery.py；unknown 无 Job 不放行、独立 Run 不被卡、命令仅重投一次 |
| 执行与结算 | integration/test_execution_final_controls.py、test_execution_result_reliability.py、test_execution_failure_regressions.py 及 recovery/test_job_wakeup.py；自然 END 不误结算资源，取消与过期围栏阻断真实派发 |
| Ultra/Worker | integration/test_ultra_delegations.py、test_ultra_collaboration.py、test_ultra_final_review_fixes.py、test_shared_worker_model.py；Worker graph/model-provider 与迁出的诊断落库测试，保持 report_finding/结果/取消 |
| 图与上下文 | integration/test_shared_graph_p1.py、test_session_graph.py、test_working_context.py、test_prompt_cache_usage.py；unit/test_prompt_cache.py；Main 写/Worker 只读、来源/分页/revision、动态快照不污染固定前缀 |
| 附件/工件 | unit/test_attachment_delivery.py、integration/test_attachment_materialization.py、test_attachments.py；普通上传→CAS→Main/Worker Kali、哈希/丢回执、历史 ctfy_mcp 文件可读 |
| 前端/API | App、Attachments、useWorkbench、Ultra、模型设置与普通 StateCard；新建/附件草稿/续阶段不发赛事字段，普通 waiting_user 可继续，暂停取消/恢复无退役入口；生成类型与后端一致 |
| 部署静态 | test_kali_docker.py 保留凭据/hostkey；Docker/Compose 配置引用无已删除 VPN 文件，镜像入口能启动 Executor，无额外 tun/NET_ADMIN 依赖 |
| 历史兼容 | 旧赛事 Run/Checkpoint/Artifact/技能引用可查看；旧活动赛事 Run 不自动执行，未结算平台操作不伪成功、不重发；无数据迁移 |

提交前仍需按 AGENTS 执行冻结依赖、Ruff、Pyright、UTF-8 无 BOM 和 tests/unit+tests/integration，另跑 recovery、Worker、Web 测试/类型/构建。全仓实验目录的既有 Ruff 问题应记录来源，不能把生产范围通过写成全仓通过。集成套件中真实模型/执行测试必须显式排除或按项目标记跳过，真实靶场效果由用户另行验证。

## 10. 历史数据的独立选项

| 选项 | 默认建议 / 备份要求 | 主要风险 |
|---|---|---|
| 全部保留 | 默认；源码去赛事，Run/Checkpoint/Artifact/提交/成绩/技能来源只读 | 旧任务必须阻止自动恢复；继续占用存储 |
| 归档比赛 Session | 仅按明确 Session/Run ID 导出完整关联、CAS 和校验清单，验证恢复后标记归档 | 图、跨 Run 操作/委派、附件/技能引用不能拆断 |
| 清理日志/缓存 | 先列路径/容量/用途与保留期，确认不含唯一回执/失败诊断 | 将日志误当缓存会丢运行/网络审计依据 |
| 删除历史比赛数据 | 另行明确授权；先完整数据库+CAS+Ledger/卷快照、依赖清单和恢复演练 | 级联删除、Checkpoint 悬空、共享 Artifact/技能丢失、无法复盘成绩 |
| 释放平台资源 / 撤销 Key/VPN | 先只读确认准确实例/凭据用途和活动依赖，再单独操作 | 停实例/断网影响正在执行的任务；撤销共享模型或账号密钥可破坏通用任务 |

历史比赛 Run、Checkpoint、Artifact、成绩与提交记录不在默认删除范围。本报告中的 A 类是功能退役建议，不是对生产数据、私钥、数据库卷或远端资源的删除授权。

## 11. 预计规模、风险与停止点

按当前引用面，清理为中等规模跨层改动：约 45–65 个源码/接口/前端/部署/配置文件需要删除或精准修改，另约 15–20 个专项或混合测试文件需删除/迁移/改断言；重新生成类型和构建产物另计，历史报告归档与远端遗留文件不计入这个估算。实际数量取决于是否保留通用化自动恢复和 Linux VPS 入口，不能将估算当最终删除清单。纯平台模块约两千余行加 VPN/部署适配，风险主要来自耦合而不是删行量。

源码逻辑风险中等，运行部署风险较高：工作树未提交、关键模块未跟踪、ignored 产物、VPS 不可验证，以及 VPN/volume/owner/历史 checkpoint 的身份耦合。只删除工具注册虽然改动小，却不能满足完整清理；直接删除文件或回退比赛提交则会丢通用能力。推荐采用“普通语义保持、平台分支退出、历史只读保留、网络另维护”的最小方案。

本轮到此停止。两份报告已生成，所有建议均尚未实施；等待用户审查最终删除范围。
