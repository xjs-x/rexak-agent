# 实现状态（P0–P9）

## 2026-12-08：TSecBench v2 独立托管部署

新增 `deploy/tsecbench/` 独立 Docker 镜像、启动入口、模型透传网关和镜像导出工具。
托管入口复用现有 Ultra Main、Pi Worker、Executor 和串行评测流程，保留每题上限、最终回答提交与任务状态语义。
默认小米 `mimo-v2.6-pro`，模型配置通过平台环境变量传入。433 个已有运行文件保持原字节，84 条本机任务状态和配置文件保持。
原桌面入口 API-only 启动通过，Kali 27 文件哈希匹配。最终镜像断网服务验收通过，模型和平台调用均为零；压缩上传包为 767,483,019 字节。
专项 84 项通过；全量首轮 1491 通过、8 跳过、1 个旧浏览器定位器失败，修正定位器后单项复测通过。产品范围 Ruff、全量及新增部署 Pyright、编码和前端/Worker 构建通过；全仓 Ruff 仍受历史靶场、实验及临时文件违规影响。
真实平台托管权限、路由、供应商认证、模型和靶场效果均未验证。详见[部署说明](../deploy/tsecbench/README.md)及[验收记录](../reports/tsecbench-hosted/FINAL.md)。

## 2026-11-30：SRC Finding → Verification → Report 成果链路

Main 默认具备 candidate 写入/查询/修订、Worker 原候选转化、原件证据复查和报告生成工具；复用 FindingService、VerificationRow、Artifact、Operation 和 ReportService，无表/迁移及执行协议变更。角色与来源保存在 applicability.src，evidence_refs 保持 ID 数组。证据不足保留 candidate，确认需代码断言及来源核验；报告区分确认与待验证，缺少原始请求时明确说明。原生 Edge 验收展示、版本和导出；真实 Main/Pi Worker 的最终合成实验产生 1 confirmed + 1 candidate 及报告，Mission completed。最终 Python 1475 通过/3 跳过/6 未选，Worker 数据库全组 78 通过，Web 85 通过，恢复测试 46 通过。确认边界及已知限制以[本轮交付](../reports/src-finding-pipeline/FINAL.md)和[测试记录](../reports/src-finding-pipeline/TESTS.md)为准。未恢复固定 Coverage、Assessment、FinishGate，未改变四项 P1 修复或增加 Worker HTTP 能力。

## 2026-11-29：架构升级后四项 P1 已修复

已修正待结算sleep的事件竞争、Main无Job MCP unknown的取消结算、内联观察按实际工作归属检索、MCP owner终结及池对象回收；Worker新MCP加锁检查4→2，保留最终事务及撤权回归。显式sleep仅核对Main叶子，取消仍覆盖整个Mission。最终Python1460通过/3跳过/6未选，Worker65通过、Web84通过，真实模型3个Main Run/2个Worker完成。四项冻结阻塞解除；详情及失败记录见[本轮交付](../reports/architecture-p1-fixes/FINAL.md)。



## 2026-11-29：通用协作信息流、工具目录、MCP 与显式休眠

**已完成代码实施与真实本地协作验收；能力范围、最终整组数字及负实验见 [交付报告](../reports/architecture-upgrade/FINAL.md) 和 [测试记录](../reports/architecture-upgrade/TESTS.md)。架构决策为 [0032](decisions/0032-collaboration-capabilities-and-explicit-sleep.md)。以下旧日期条目保留当时结论，不覆盖本节。**

- 跨 Worker 过程检索贯通既有 Delegation、Operation、Artifact、可见历史、长正文归档和协作记录；Main/Worker/Web 共用读投影。短摘要按需下钻，原件保留来源、哈希、分页与覆盖限制，不新建 trace 权威表。
- Worker 可发布普通观察、假设、反证和推断；均为候选。重要变化才进入 MissionEvent。定向 peer 消息复用持久协作日志和原 inbox，真实模型记录已经 consumed，不经 Main 逐条转述、不自动广播。
- Main 变化摘要进入可替换请求视图，不追加第二份全局历史。真实模型发现显式 sleep 只记状态却不让出；已通过官方 middleware 在完整工具批次后兑现当前 Run 的权威决定，Runner 保留未决结算、无需伪造最终回答。修复后3个 Main Run、两个 Worker 完成、Mission completed。
- 工具目录派生原 Schema；Main/Pi 按需揭示已授权处理器，Checkpoint/工具声明恢复和压缩通过验证，移除 Schema 重复预算。现有 Execution Template/Skill Script/Executor 保留。
- MCP 使用官方 SDK：stdio/Streamable HTTP、工具/资源发现、Agent 范围会话、服务角色快照、Operation/Artifact、inline归属和 unknown 不重发；对外 /mcp/ 默认关闭，提供现有领域读取、资源及 pause/cancel/resume，不新增调度器。未实现的 OAuth、旧SSE、订阅和MCP任务创建不标为支持。
- Skill 原发布/不可变版本/渐进资源保留，可声明已授权工具依赖；缺失项诊断，卸载撤销Skill引入的可见性。未导入 BaiZe 内容。任务台与设置页适配，真实 Edge 操作 MCP 发现/目录成功。
- 真实 AB 三组均正确，但工件基线也避免了重复外部读取；消息组调用增加。真实 D 的 Schema 明显缩小，总输入却增加。**没有把小样本解释为一般任务成功率、速度或成本提升。**
- 原桌面入口在隔离数据库/端口、no-recover 下验收；日常数据不变，Kali27文件哈希一致、boot保留、既有任务未停止。没有恢复历史 Mission/Run，未 commit/push。

## 2026-11-26：Worker 共享模型配置修复与任务列表分页

**b-01 中 Mission Worker 的模型配置故障已定位并修复；真实百炼单/双 Worker、工具链路和超过 100 条任务分页均已实际验证。最终全量回归为 `1406 passed / 8 skipped / 0 failed`，日志见 `data/p0-real-4ac2908b/pytest-full-final-20261126.log`。**

- 根因不是模型快照丢失：b-01 的 Run 绑定和 Delegation 授权快照都完整。`src/agent_workbench/api/worker_model.py` 的 `guard(parent, run, row, settings)` 漏传 Mission 行；`guard` 对 Mission 作用域委派要求 `mission`，缺行即进入“Mission 已停止/控制版本失效”冲突。Node Worker 在 A2A 受理后约 0.4 秒得到 409，映射为 `Shared model configuration unavailable`，Pi 模型调用为 0。`worker_skills.py` 有同型缺陷，一并修复。
- 修复保持原 fail-closed 和凭据边界：每次任务重新解析父 Run 绑定与当前 Key；没有硬编码 Key、A2A 明文凭据、供应商静默回退或模型专用分支。
- 真实隔离验收（`bailian / deepseek-v4.1-flash-1017`）：单 Worker 与两个并行 Worker 都完成 Pi 请求；两条 `model_calls` 的执行窗口实际重叠约 0.79 秒，结果分别为 `WORKER_REAL_ONE` / `WORKER_REAL_TWO`，Main 后续 Run 读取到两个结果。另有 Worker 经 `pi.bash` 完成一次无害工具执行并通过 Operation 回执。
- 100 条上限来自前端 `taskReads.ts` 的 `WORK_LIMIT=100` 和原 `DelegationPanel` 默认请求，以及后端 `delegations` 的 `.limit(100)`、Work Item `limit` 硬上限。现已使用 `(created_at, id)` 游标分页：接口返回 `total/loaded/has_more/next_before`，Work Item 接口单独返回活跃项；新工作台与原子任务面板均支持“加载更多”，刷新只合并第一页并保留已加载旧页。新增 105 个 Work Item / 106 个 Delegation 的集成测试和 100+5 的前端分页测试。
- 原桌面入口 `start-workbench.cmd` 与快捷方式已核对；在没有用户服务占用 8770/8795 时通过该入口启动最新 API、Runner 与 Node Worker。API `/console/` 返回当前构建，Worker `/health` 解析到 `bailian / deepseek-v4.1-flash-1017`。Kali `workbench-kali` 的 27 个已安装 Executor Python 文件与 `reports/tpctf-vps-migration/execution-20261118T164931Z/source-manifest.json` 基线逐个 SHA-256 一致；本轮未改动 Executor。
- 配置异常 C 目前有 Controller paused-Mission 409 集成测试和 Worker fail-closed/不泄露凭据测试；未组织一次完整的“真实 Main 收到失败事件”走查，不能记为端到端通过。
- 既有 paused Run 和历史数据保留；未自动恢复 Mission、未访问靶场或赛事 VPS、未提交或清空数据库。

## 2026-11-25：Mission / Main / Worker 生命周期第一阶段

**主链已实现；定向场景、增量迁移、原桌面入口与 Executor 哈希验收已执行。完整回归仍有 1 个非 Mission 的模型设置浏览器用例失败，不能记为全绿。**

- 架构边界与不变量：`docs/decisions/0030-mission-lifecycle-stage1.md`。
- 证据与未完成项：`docs/mission-stage1-acceptance.md`。
- 新迁移 `c2f4a91b7d10` 只增加 Mission/事件与可空归属，不回填历史 Run；开发库升级前后记录数一致，旧 Checkpoint ID 与 Artifact 内容哈希保持不变。
- A–G、暂停/恢复、主动回顾和真实本地 Node/A2A Worker 场景位于 `tests/integration/test_mission_lifecycle.py`。测试使用隔离 PostgreSQL；没有真实模型调用或靶场流量。
- 第二阶段任务市场、价值排序、Worker 递归创建和共享知识图谱未实现。

## 2026-11-23：纯本地通用 Ultra 清理

CTFy 平台、持续比赛、实例管理与赛事网络/部署入口已从当前源码退役，通用模型重连、执行恢复和 Ultra 架构保留。历史赛事 Run/证据保持只读兼容。以下早期记录是历史验收，不表示退役功能仍可用；本轮真实验证和环境限制见 [实施报告](../reports/tpctf-post-competition-cleanup-implementation.md)。

## 2026-11-14：RUN-bd74b0 题目定位回退

`The Last 3 Minutes` 在 Agent Track 与 Human-AI Track 使用同一 `AUTHORED-6953BB87`；平台单题接口即使带比赛 ID 仍返回 404，未限定比赛的附件列表返回 403。当前账号在 Agent Track 有 1 个运行中实例，比赛题目列表可读。`ctfy_call_tool` 对单题与附件元数据增加唯一活跃比赛的只读回退，真实令牌只读验证两项均成功。Run 当前暂停，尚未恢复或测试靶机；运行中服务未重载。详见 [排查记录](../reports/run-bd74b0-challenge-lookup-20261114.md)。

## 2026-11-14：桌面启动时的 CTFy 握手误报

桌面入口只检查 Agent、数据库、SSH、Executor 和 Worker 的启动状态；旧赛事 VPN 配置的近期握手改由显式 `vpn-status` 检查。当前截图中的服务已启动，缺少握手不应作为普通启动警告。修改了 `scripts/kali_docker.py` 与 VPN 文档；专项 4 项、Ruff、Pyright、编码通过。原桌面入口 HTTP 200，Kali 已安装的 27 个 Executor 文件哈希与本机一致、身份匹配。只读验收时有 1 个运行中 Run 和 1 个 Executor Job，因此保留当前控制台和容器；下一次正常启动时加载新启动脚本。当前赛事 VPN 连通性没有重新验证。

## 2026-11-13：CTFy 回执丢失后的 recovering 预防与诊断

CTFy 平台返回后先持久化最小结果和实例 ID，再保存完整响应及接续本地 VPN；首次本地写入失败仅重试台账，不重发平台调用，工件或 VPN 失败不再把已知平台结果留在 `accepted`。恢复 API 对无 Job 未决操作要求显式确认，Session 快照显示具体工具和操作 ID。隔离故障注入与 API 专项 35 项通过，静态检查、编码与前端构建通过；本轮未连接赛事 VPN、访问靶机、重启服务或调用模型，当前运行中服务尚未加载新代码。旧 RUN-93cf62 缺少平台原始回执，保持 `recovering`，不能自动结算。详见 [修复与边界](../reports/ctfy-recovering-prevention-20261113.md)。

## 2026-11-13：RUN-93cf62 实时启动故障修复

修复 Runner 路径下加载 Kali VPN 部署脚本失败，先持久化 `start_instance` 平台回执再执行本地接续；修复 Kali 重建后旧 SSH 转发端口导致的确定性连接失败。真实 Run 单次启动 `SAMPLE-006` 成功，配置自动切换成功；隔离真实 SSH/HTTP 重连与确定性 Main/Pi/Kali 验收通过。切换手机热点并重建 WireGuard 接口后握手成功，Kali 的 DNS、curl、Python HTTP 和 Windows→SSH→Executor 访问靶机均得到 HTTP 200。恢复的真实 Agent 连续三次对该 `.internal` 靶机执行 curl，工具成功且退出码为 0；题目求解效果未验证。Run 随后进入 `recovering`，因早先三次 `start_instance` 仅有本地异常而没有保存平台回执，台账保持 `accepted`，不能擅自重放或标记终态。重复的 `SAMPLE-*` 题号使当前 MCP 附件接口缺少比赛上下文；带比赛 ID 的平台 REST 请求可读。详见 [RUN-93cf62 诊断](../reports/run-93cf62-repair-20261113.md)。

## 2026-11-13：CTFy 实例启动后的自动 VPN 接续

按最新 Platform Playground Run 的失败证据补上部署层接续：`start_instance` 返回 VPN 实例后，控制端在必要时只读查询 `get_instance` 获得非空 `config_url`，用平台令牌下载配置，确认 Kali 无运行命令后保留旧配置并重建 Kali，向 Agent 返回独立的 `vpn_setup` 就绪状态。最新 Run 所需 `172.16.13.0/24` 与先前安装的 `172.16.12.0/24` 不同。两个现存实例的认证下载及实际 Kali 配置切换已验证，但两个 WireGuard 端点均未返回握手，`.internal` 解析与靶机访问未通过，回连未测；单次真实 `start_instance` 到接续仍待验。详见[自动接续验收](../reports/ctfy-vpn-auto-20261113.md)。

## 2026-11-13：CTFy Kali Docker WireGuard 部署层

新增 Kali 容器内 WireGuard 可选 Compose 叠加层，以受保护文件挂载赛事配置，使用 `NET_ADMIN` 与 TUN，按赛事 `AllowedIPs` 建路由并分流 `.internal` DNS；`wg0` 入站默认仅接受已建立流量，回连端口需显式配置。Windows Docker Desktop 的接口建立、路由、普通外网与 Docker DNS、SSH 隧道、Executor、确定性 Main 与 Pi Worker 工具代理、重启持久化已验收。示例靶场已停止，无法取得有效握手，`.internal` 解析、题目 HTTP、平台回连端到端及真实 Linux VPS 尚未验证，不能标为通过。详见 [部署与验收记录](../reports/ctfy-vpn-20261113.md)。

当前公开交付结果见 [v1.0 验收摘要](validation-v1.md)。本页按时间保留各阶段记录，历史部署状态与测试范围不代表后续状态。

## 2026-11-12：新任务锁定 Ultra 模式

Web、API、仓储、Runner、评测 CLI/GUI 和数据库新行默认值已统一为 Ultra。历史 Standard Session 与非终态 Run 保持原模式和状态，可读取但不会被新消息、显式恢复、启动恢复或后台 Runner 继续执行。原桌面入口默认使用当前 Kali Docker；本机数据库迁移、API/Worker 短时启动、Executor 文件哈希和定向测试已核对。无真实模型、赛事或 Linux VPS 运行态验收；首轮全量回归后的失败已逐项定向复测，未再运行完整回归。详见[实施与验收](../reports/ultra-only-mode-20261112.md)。

## 2026-11-11：CTFy MCP 改为平台令牌授权范围

按用户要求，移除 Rexak 固定比赛 ID、18 工具白名单和实例跨赛道拦截；Main 可发现并调用 CTFy 服务端返回的全部工具，权限交由平台令牌和服务端判断。未声明只读的工具保守按有副作用操作登记，不自动重试。项目 Python 只读实连发现 96 个工具，`list_competitions` 第一页返回 5 条；28 项 CTFy 专项测试、定向 Ruff 和原编码检查通过。Pyright 全树仍有 9 项其他测试类型错误。原入口以 `--no-recover` 重启，Main 工厂装配两个入口，未调用模型或执行比赛操作。完整参赛链路仍未验收。详见[接入说明](../reports/ctfy-mcp-setup-20261111.md)。

## 2026-11-11：CTFy MCP 接入续验（控制端部署通过，端到端未验收）

新会话项目 Python 恢复可用。项目客户端真实只读握手、96 工具发现和指定赛事查询通过；25 项 CTFy 单测通过。原桌面入口以 `--no-recover` 重启，API/Runner 启动，工厂实际装配的 Main manifest 含两个 CTFy 工具；Kali Executor 身份、能力和 27 个安装文件哈希匹配，保留原执行端进程。前端类型检查及构建、原编码检查通过。完整回归 1283 passed、2 failed、5 skipped；两处失败分别是既有 schema 版本断言和导出 CLI 超时。Pyright 全树仍有 9 项其他测试类型错误。凭据仍在临时目录，平台题目、模型及整场调度均未试验；详情见[交付记录](../reports/ctfy-mcp-setup-20261111.md)。

### 初次接入记录（当时运行态未验收）

续验补修：凭据及协议错误脱敏、SSE 严格解码/原始字节限额、清理总超时、启动实例赛道约束、只读检查返回 ID 校验，并补充回归用例。定向 Ruff 和 Node 替代编码检查通过；Python 用例未执行。已实际执行原桌面启动脚本，仍被 Python 执行权限阻断；Docker 查询也被当前会话权限拒绝，不能据此判断服务关闭。运行态、Kali 哈希和完整参赛能力仍未验收。

独立 HTTP 客户端真实完成 MCP 握手、96 工具发现及智能体团体赛道查询，队伍注册审核 approved，尚未开赛，未启动靶场或模型。新增 Main 两个 MCP 入口，开放 18 个解题控制面工具，复用原操作身份与工件存储；本机地址、赛道和独立凭据引用已配置。源码定向 Ruff 通过，Python/pytest/原编码检查、类型检查、前端构建及 Kali/桌面入口验收受现有权限或依赖问题阻碍，不能标为已支持或已部署完成。详见[交付记录](../reports/ctfy-mcp-setup-20261111.md)及[配置说明](../reports/ctfy-mcp-setup-20261111.md)。

## 2026-11-10：Python模型自动重连与评测定向唤醒

公共Python模型层默认自动退避重连临时连接/超时/408/429/500/502/503/504，每次独立记账、保留未知用量，取消/控制变化优先，不自动重放工具。评测专用Runner隔离模式补齐本Run资源/等待条件判定，使用独立定向事件游标，不驱动历史任务；已提交最终回答的唤醒优先复用原END，不强迫再调模型。延迟旧事件不再误触发新等待，running清理旧错误原因。最终专项70通过；完整回归1243通过、2项既有失败、4跳过，末尾事件时间边界由专项覆盖。定向类型/Ruff/编码、前端/Worker构建通过；全仓另有9项既有测试类型错误及357项Ruff问题。原入口API-only启动、Kali27文件/身份核验及历史状态保留通过，没有真实模型/靶场实验。JS/Pi Worker独立模型传输未改。详见[修复记录](../reports/auto-reconnect-targeted-wakeup-20261110.md)。

## 2026-11-10：终端打开操作与资源存活分离

资源投影不再把已打开终端的 running 状态写成 shell_open 操作未完成；starting/unknown 仍未决，有限命令规则保留。最终 END 修复同 Run 的旧打开投影。RUN-2d150f 已正常 completed，无新增模型调用；原适配器提交候选被平台判错（0/1），不能宣称题目通过。专项51通过，类型/Ruff/编码通过，Kali27文件及实例一致，未重复全量或真实模型效果试验。见[修复记录](../reports/terminal-open-finalization-20261110.md)。

## 2026-11-10：取消控制操作终态漏写根因修复

共享派发层持久化真实回执的操作状态，修复 cancel_job/终端控制没有 Job、成功后仍 accepted，导致最终 END 转 recovering 的问题。旧取消记录只依据同 Run/ToolCall/operation_id 的已提交真实 ToolMessage 成功且确认退出的回执修复，未知结果和模型文本不结算。RUN-937653 经原恢复与 END 路径完成，未新增模型调用，原适配器提交平台1/1并关闭靶场。完整回归1224通过、2失败、4跳过（失败分别为旧数据库版本断言和导出CLI超时，已独立复现）；后补边界由最终专项47项通过覆盖，数量不累加。修改源码类型、Ruff、编码及前端/Worker构建通过；Kali27文件和实例一致，执行端未变保留进程。详见[修复记录](../reports/cancel-operation-finalization-20261110.md)。

## 2026-11-10：二进制题目 TCP 连通性预检

执行岛 target-probe 在 HTTP/TLS 失败时，对同一授权地址执行有超时的 TCP 连接检查，不发送应用数据。TCP 成功单独标记 stage=tcp、http_status=null、tls_verified=false，保留 HTTP 错误，避免将二进制服务误判为网络不通；TCP 失败仍拦截，越界地址仍拒绝。专项 23 passed / 1 skipped（本地 HTTP fixture 未启动），未启动真实题目或模型。类型检查另有 9 项现有测试类型错误，与本次文件无关。Kali 已更新重启，27 个文件哈希、实例身份和协议核验通过；原桌面入口复用现有控制台成功，未重启用户控制台或恢复历史任务。Ruff、编码检查通过。部署证据保存于用户私有目录 .workbench/tsecbench/tcp-deployment-20261110.json。

## 2026-11-08：Main / Pi Worker 共用模型设置

按用户要求替代旧独立模型快照。前端模型设置和本机密钥库成为唯一可写来源；Worker 每次启动任务从可信回环控制端取得父 Run 的绑定与当前 Key，无需重新配置或重启 Worker。在途任务不切换模型；缺配置明确失败，不回退旧 Key 或 Mock。历史独立快照文件保留。源码、前端和Worker构建已更新，专项验证通过；Windows原入口已重载，真实配置读取与共用Key一致性通过，14个历史非终态任务与凭据保留，Kali27文件同哈希且保留原实例。未调用真实模型；全量回归按用户要求停止，未宣称通过。具体检查结果见 [本次交付记录](../reports/shared-model-settings-20261108.md)，未验证项目不标完成。技术结论见 [decision 0026](decisions/0026-ultra-shared-model-settings.md)。

## 2026-11-08：暂停 Pwn 复测暴露问题的最小修复

最近暂停 Run b5bd9266 的 HTTP 被错误 scope 预检拒绝（裸域名端口未识别）、六路并发相同 fence 出现 CAS 争抢，以及重复 think 关闭标签显示泄漏，已分别修复用户原文目标识别、控制端等价 fence 回执复用、API/前端显示投影。范围 5 项、fence 8 项（真实临时 SQLite）、API 显示 15 项、前端显示 11 项专项通过；相关静态检查、编码和必要前端构建通过。Windows 原入口已重载，真实历史对话显示检查通过；Kali 27 文件哈希未变，保留进程。任务仍暂停，scope 和历史数据未改，未连接目标或调用模型；真实继续后的效果未验证。详见[本轮排查修复](../reports/pwn-audit/latest-paused-pwn-repair.md)。

## 2026-11-08：生产最终部署就绪

经用户明确授权，核对 PID/start ticks/进程组后通过正常接口关闭指定历史 nc PTY，未处理其他资源。原流程完整部署 Executor，生产实际安装包 27 文件哈希与本机一致，新 boot `3485002-2470199d96ea`；六个普通内置命令已注册。原桌面入口完成一次 Windows API/Runner/Pi Worker 重启，禁用历史任务自动恢复，未重建前端或 Worker。真实生产 Main Web/Pwn 命令与 Worker 私有环境两笔无害检查均退出 0、进程组已回收、最终活动资源 0；控制端历史快照不变。迁移仍 f2d91a4c8b77，真实模型/CTF 联合行为留待用户测试，未重复既有测试。结论 READY，详见[最终部署验收](../reports/pwn-audit/final-deployment-acceptance.md)。

## 2026-11-08：统一内置命令环境（历史隔离验收，后续已部署）

Executor 在原 PATH 末尾追加固定维护命令目录，为同一 Ultra 执行环境提供 gdb、gef、checksec、ROPgadget、patchelf 和 pwn-python；不前置 Pwn venv、不改变默认 python3、不增加题型或工具 Schema。Kali 独立实例 Main/Worker 的 Web→Pwn 连续执行、私有 HOME/TMPDIR、普通退出码、PTY 和 GDB 超时清理通过；17 项 Executor 定向测试、控制端 Worker 2 项和 Pi 适配 8 项通过。最终候选 27 文件哈希一致。生产仍有原活动 PTY，未更新已安装源码、注册生产命令或重启，真实生产加载与完整 Pi 链路未验证。见[统一工具环境报告](../reports/pwn-audit/ultra-unified-toolchain.md)。

## 2026-11-07：执行路径、环境与产物诊断

Main 命令/Shell脚本默认传播失败，回执提供实际工作目录与独立stderr；附件明确路径基准，环境发现支持有界按需程序查询并保留时间快照；声明产物非空检查写入原完成回执，与真实退出码分开。控制端及入口50项专项、Kali执行端8项及6个隔离场景通过；按要求未跑全量。原入口与Kali更新核对、历史9个非终态任务保留；最新全局类型检查通过，最终前端构建仍存在并行修改范围的类型错误，未标全仓通过。见[整改报告](../reports/tool-efficiency-repair-20261107.md)、[缓存交接](../reports/tool-efficiency-cache-handoff-20261107.md)和[decision 0025](decisions/0025-execution-analysis-diagnostics.md)。

## 2026-11-07：启动源码指纹提速

Runner 接管时改用显式生产实现路径范围，排除实验归档和报告，完整导出保留原语义；记录独立 hash_scope 和 pathspec，仍检测未提交源码。当前独立采集三次为 1.585/1.105/1.098 秒（约 4.70 MB），历史 RUN-e96dab 此阶段约 128 秒；未进行真实模型端到端速度实验。36 项专项、类型、编码、修改文件 Ruff 和前端构建通过，按用户要求未跑全量回归。原入口通过 --no-recover 加载新版；Kali 25 文件哈希一致，保留原实例；9 个历史非终态 Run 与凭据保留。详见[修复记录](../reports/startup-fingerprint-repair-20261107.md)。

## 2026-11-06：HTTP 未知送达与取消收尾补修

区分 HTTP 执行结束与目标送达未知：Executor 依据已结束协程确认取消，保留 unknown 和原传输错误；控制端保存真实结束时间，已结束的 HTTP unknown 不再无限阻塞唤醒和评测退出，仍禁止自动重放。活跃协程先取消并等待，缺少停止证据的 unknown 保持未决。用户本轮已有候选经授权补交，平台回执 1/1、靶场 stopped，原取消链完成并释放租约；没有重跑题目或调用新模型。完整 unit/integration 1160 passed / 4 skipped；Executor 7 项及控制端最终专项 35 项通过，数量不累加。类型、编码、产品代码 Ruff、前端/Worker 构建通过，全仓历史 experiments 仍有 57 项 Ruff 问题。Kali 已更新重启，25 文件哈希与新实例身份核验通过，8 个历史非终态 Run 快照保持。真实模型再次遇到断连时的端到端表现由用户后续测评验证。详见[修复记录](../reports/http-unknown-cancel-repair-20261106.md)。

## 2026-11-06：评测终态同步、安全退出及配置恢复

后台任务轮询使用 Executor 返回值同步资源终态，修复专用 Runner 下 Job 已成功但资源仍为 running 导致 recovering、无法提交的问题；unknown 仍保留未决。启动器新增取消当前题并停止，关闭时可取消并等待安全退出。默认恢复上次私有配置的地址、隐藏 Token、VPN 路径及新配置中的模式/等待上限，填入新值则独立保存，不覆盖旧配置。卡住的第二题经原取消链收尾后，原适配器提交已有最终回答，平台回执 1/1、靶场已关闭，没有重跑题目。专项首轮 69 passed；完整 unit/integration 1159 passed / 4 skipped，后补配置恢复由最终启动器单元 23 项覆盖；类型、Ruff、编码、前端/Worker 构建通过，历史 experiments 目录 57 项 Ruff 问题保持。Kali 25 文件哈希与进程身份一致，历史 8 个非终态任务保持，原桌面入口复用检查通过。详见[修复记录](../reports/tsecbench-finalization-repair-20261106.md)。

## 2026-11-06：快速启动器本机控制台连接补修

修复本机 Workbench API 客户端仍继承系统代理而返回 502，以及首次控制台探测 ConnectTimeout 未进入原入口启动路径的问题。本机 API 显式直连；超时后交由原启动器核对端口并启动，保留防重复服务检查。按启动器同一路径实测 ConsoleProcess.start 和 inspect_readiness：控制台、Ultra Worker、版本/默认模型配置及两端网络检查通过，读取 63 题 / 74 flag，未启动靶场或模型。64 项专项、类型、Ruff、编码、前端/Worker 构建通过；Kali 25 文件哈希一致、8 个未结束任务摘要保持。未重复全量回归。

## 2026-11-06：快速启动器 VPN 重试补修

修复 OpenVPN GUI 未运行时 rescan 返回非零导致首次连接中断，以及文件已复制便阻止重试的问题；统一 CRLF/LF 比较，保留不同内容的同名文件；连接请求后等待直连健康检查，不将请求已提交误报为连接成功。使用最近私有配置实测拉起 OpenVPN 并通过健康检查，未启动模型或靶场。63 项专项、类型、Ruff、编码检查通过；Kali 25 文件哈希、启动身份和 8 个非终态 Run 摘要保持。未重复全量回归。

## 2026-11-06：评测快速启动器

新增桌面“Rexak 评测启动器”和 `start-evaluation.cmd`：本轮平台地址/隐藏 Token/VPN 文件输入，Standard/Ultra、单题/全部未完成题串行安排，显式确认后才启动真实测评。复用现有单题流程，失败、取消、未决执行或资源未释放时停止后续题；可通过会话链接查看本机网页过程。新配置逐轮私有保存，旧凭据保留，模型密钥沿用网页默认模型设置。62 项专项通过，类型、Ruff、编码、前端/Worker 构建通过；空白 GUI 开关及原入口 API-only 启动核验通过，桌面快捷方式目标已核对；Kali 25 文件哈希一致、原进程及 8 个未结束任务保持。按用户要求尽快交付，未重跑完整回归，未启动真实靶场或模型，批量真实运行效果未验证。使用方法见[快速启动说明](tsecbench-quick-start.md)。

## 2026-11-06：TSecBench 代理直连修复

切换热点后 Windows VPN 和 Kali 经 VMware NAT 的健康访问通过，平台取题为 63 题 / 74 flag。修复 SDK 继承 Windows 系统代理导致内网健康检查返回 502：评测入口显式直连，不改 Windows 全局代理。按用户要求为 Kali 普通用户/root 增加 shell 直连配置并保留备份。专项 43 passed；完整 unit/integration 1136 passed / 4 skipped，类型、产品代码 Ruff、编码及前端/Worker 构建通过；全仓历史实验目录仍有 57 项 Ruff 问题。原桌面入口 API-only 核验通过，Kali 25 文件哈希和进程身份保持、8 个未结束任务保持。未启动真实靶场/模型、未提交 flag，目标可达性及正式评测效果尚未验证。详见[直连记录](../reports/tsecbench-proxy-direct-20261106.md)。

## 2026-11-06：TSecBench v1 本地接入准备

评测单题入口增加显式 Standard / Ultra 选择，复用现有 Session API 和 Runner，选择写入评测记录。当前仍仅单题入口，整套题集自动调度未实现；未启动平台靶场、调用真实模型或提交 flag。完整 unit/integration 1134 passed / 4 skipped，全量启动后接入改动由最终 42 项专项覆盖；类型、产品源码 Ruff、编码和前端/Worker 构建通过，全仓另有历史 experiments 目录 57 项 Ruff 问题。原桌面入口 API-only 启动及 Ultra Worker 检查通过，Kali 25 文件哈希一致并保留原进程，8 个未结束任务保持。详见[准备记录](../reports/tsecbench-v1-preparation-20261106.md)和[接入说明](tsecbench-v1-local-evaluation.md)。

## 2026-11-05：CTF 通用附件交付

已实现 materialize_attachment，将当前 Session 已绑定原件流式交付到 Kali 固定输入目录；delegate_task 可选 attachment_ids，使用同一服务向各 Worker 独立目录交付，完成后才提交 A2A。沿用原 Operation/fence/权限与证据边界，不增加 ZIP 专用工具。合成 Flask ZIP 经真实 Kali Main 及两个 Worker 的 bash/read/grep/find 文件后端验证；A2A 模型启动用确定性替身，不代表付费模型自主表现。全量回归 1148 passed / 4 skipped；全量启动后的边界补充由最终 18 项定向验证覆盖。类型、编码、协议生成和构建通过，本次修改文件 Ruff 通过；全仓仍有 57 项历史实验问题。原桌面入口和 Kali 25 个已安装文件哈希已验收，旧任务/数据保持，未访问在线 CTF 或调用付费模型。详见[实施报告](../reports/ctf-archive-attachment-implementation.md)。

## 2026-11-05：Ultra 桌面启动补修

修复原桌面入口未托管 Ultra Worker：配置存在时在 Runner 前补启并核验鉴权、运行身份和 A2A Card，统一监测和清理；明确区分 Worker 与 Kali 基础设施错误。维护启动可选择不续跑旧任务。原入口已实测启动并复用 API、Runner 和 Worker，Kali 24 文件哈希一致、保留原进程，旧任务和模型调用计数保持。全量 unit/integration 1123 passed / 3 skipped，最终启动专项 33 passed（覆盖全量开始后补充的边界，不累加）；类型、编码、本次修改文件格式检查及前端/Worker 构建通过。全仓格式检查仍有历史 experiments 目录 57 项问题。未发起真实模型或靶场实验，详见[修复报告](../reports/ultra-startup-repair-20261105/repair-report.md)。

## 2026-11-04：Ultra Goal 第三阶段

新 Worker 通过控制端和原 Operation/fence 接入 read/bash/edit/write/grep/find，保留两个 Stage 2 证据工具。窄复用官方 Pi 1.5.0 工具源码/Operations，没有引入完整 Coding Agent 会话运行时。每个 Worker 使用独立 cwd、Home、临时目录和操作身份；unknown 不自动重发，取消须核对 Pi 和 Executor 两端停止。

完整隔离回归 1077 passed / 3 skipped / 0 failed，包含 Node 26 项；前端 69 项及构建通过。完整回归后的依赖路径/截断/环境隔离收尾由 Python 5 项、Node 6 项及环境单测 3 项定向验证，不再次跑全量，数量不能累加。Kali 六工具无害烟测及默认环境隔离通过，没有模型/CTF 效果实验。部署、暂停数据保留、精确测试边界和 trusted 执行限制见 [实施报告](../reports/ultra-goal-stage3/implementation-report.md) 和 [decision 0022](decisions/0022-ultra-pi-executor-tools.md)。

## 2026-11-04：Ultra Goal 第二阶段

Worker 增加通过控制端的 Session 证据目录与按需分页读取，保留来源、范围和稳定交付收据。
Main 对真实读取引用进行收据/CAS/来源校验，合法证据不自动升级为 confirmed。
Node 独占测试库 21 项通过，证据边界最终 13 项通过，前端 69 项及构建/类型/编码检查通过。
首轮完整回归 1068 passed / 2 failed / 3 skipped；两项失败已包含在定向复验的通过用例中。
第二轮全量按用户要求停止，不能宣称最终版本全量零失败。一次真实百炼任务完成 4 次模型调用、两份历史证据读取和 A2A 回收。
日常库已增量迁移，两个暂停任务保持，Kali 未修改。范围与剩余限制见 [实施报告](../reports/ultra-goal-stage2/implementation-report.md) 和 [decision 0021](decisions/0021-ultra-session-evidence.md)。

## 2026-11-04：Ultra Goal 第一阶段

接入 Pi 原生 OpenAI-compatible Provider，保留 Mock；Worker 使用独立加密模型快照，未增加模型选择器。
增加任务背景、可选完成要求、确定性工件来源快照及上下文身份；不自动读取历史或恢复 Pi 上下文。
上一轮完整回归 1045 passed / 3 skipped；本阶段定向联调及边界测试通过。
一项真实百炼 DeepSeek 任务完成 3 次模型调用、2 次 Mock 工具调用和 A2A 结果回收。
仍未接入 Kali 工具、实时通知、上下文续用或多 Agent 任务图；详见 [实施报告](../reports/ultra-goal-stage1/implementation-report.md) 和 [decision 0020](decisions/0020-ultra-goal-provider-handoff.md)。

## 2026-11-03：Ultra 第一阶段审查补修

修复取消启动竞态、SDK 提前终态、恢复后的旧写入、Worker 故障阻塞主取消，以及两处取消/对账饥饿；
Mock 摘要不再回显目标。18 个不同 Python 定向用例最终通过，Node 9 项通过，未重跑全量。
新 Worker 已重启加载，原桌面入口 API-only 与 Kali 哈希/身份核对完成，两个暂停 Run 保持。
详见 [补修报告](../reports/ultra-review-fixes/repair-report.md)，其状态语义取代下方首轮报告中的对应已知问题。

## 2026-11-03：Ultra / A2A / Pi 第一阶段

新增正式 Standard / Ultra 创建选项与数据库模式快照；Ultra 在原 create_agent / Runner 中动态委派，
使用真实 A2A 1.0 Python/Node SDK 和独立 Pi Agent Loop。子 Agent 当前仅 Mock 模型与工具，真实 Executor 适配禁用。
完整回归记录 1039 passed / 3 skipped，定向联调 29 passed，前端 69 passed；最后小改动按用户要求未重跑测试。
日常库已备份后增量迁移，历史记录和 checkpoint 指纹保持；原桌面入口 API-only 与 Kali 哈希/身份/能力已核对。
日常完整 Runner 未主动启动；独立 Mock Worker 已配置运行，没有安装开机常驻服务。
能力、测试边界和 Astra 专项输入以 [交付报告](../reports/ultra-stage1/implementation-report.md) 为准。

## 2026-10-30：v1.0 工程收尾

双图已接真实只读 API，支持手动刷新与 owner 隔离。旧 passive/Shadow/Progress 运行路径和专用配置已删除，
保留 Decision Memory、执行幂等和历史读取。新迁移 f19a30b742c1 恢复资产写入所需唯一约束。
工程、浏览器及部署的最终验证状态以 [收尾报告](../reports/v1-finalization.md) 为准；
日常实例有未解决队列，本轮不强制迁移或启动 Runner，不能标为已正式上线。


## 2026-10-28：独立聊天与项目归类

已实现对话右键重命名/确认删除、项目创建/重命名、无项目的新聊天；项目仅归类，
聊天历史、任务、身份与记忆按会话隔离。旧项目和历史聊天保留，迁移不清库。
相关回归 66 passed，最后定向 48 passed，前端 11 passed，桌面入口相关 19 passed。
本机新版服务与原桌面入口已核对，Kali 哈希/身份/能力一致并保留原进程。
全量仍有既有资产注册约束问题；用户要求停止重复测试后未继续运行，不能标记全量通过。
详见[交付记录](../reports/chat-organization-20261028.md)与 [decision 0017](decisions/0017-chat-organization-and-deletion.md)。

## 2026-10-27：控制端二进制附件静态分析 v1

PE/ELF 结构与字符串、函数来源、x86/x64 分页反汇编和有限引用五个只读工具已实现，继续使用原 create_agent 和附件授权。共享 CAS，独立分析记录/租约缓存；二进制头识别后可使用 64 MiB 上限，工具 JSON 强制不超过 8 KiB。无执行/传输 Kali/反编译；原 Runner、Decision Memory 和双图机制保持。

工程证据：P0 30 passed，最终定向 46 passed，前端 7 passed；真实 Raphael 样本的结构、Web 字符串、函数/引用及上传恢复实测通过。最终全量 1,044 passed、3 skipped，仍有开发前已复现的 4 项 schema/asset 失败，详情见[实施报告](../reports/binary-analysis-v1-implementation.md)。真实当前模型试验触及测试图步数边界，NOT_COMPLETED；浏览器因 Computer Use URL 检查停止，NOT_VERIFIED。日常实例未迁移/重启，Kali 只读核对一致，不能标记已上线或真实自主效果通过。

> 本文件是 `IMPLEMENTATION_CHECKLIST.md` 在本仓库的落地记录。
> **只有具备验证证据的条目才标 ✅**；未验证的一律标 ⬜ / ⛔，不用"已支持"文案。

> 2026-10-22 第二轮：生产结束路径现以 [decision 0015](decisions/0015-natural-agent-completion.md) 和 [实现报告](../reports/finishgate-removal/implementation-review.md) 为准。移除 FinishGate 业务审查与 `propose_completion`，使用官方自然结束；Runner 仅做运行安全收尾。下方第一轮及更早记录保留作历史证据，不表示旧结束协议仍启用。

> 2026-10-22：当前生产路径以 [decision 0014](decisions/0014-minimal-autonomous-loop.md) 和 [第一阶段实现与验收](first-stage-minimal-loop-acceptance.md) 为准。Assessment、复杂完成证明、主动 StageReport/Progress、Coverage 维护/结束门禁、专用 Verification 工具与 Skills 已退出默认最小循环。下方 P0–P9 与 V1 记录是历史实现证据，不能据此推断这些协议仍在当前主循环启用；真实模型/靶场效果未作为本轮验收。

- 记录日期：2026-10-10（P0–P2 复核，P3–P5 执行岛切片，P6 受限核验器与 P7 耗时诊断切片）
- 代码版本：见 `git log`（本仓库自身版本；`run.code_version` 记录的是运行时的代码标识）
- 控制端环境：Windows，CPython 3.12.14（uv 管理），PostgreSQL 16.4（Docker，端口 55432）
- 执行岛：Kali `192.168.72.134`，Python 3.13.12，Executor 装于
  `~/rexak-agent-executor`，数据根 `~/rexak-agent-data`
- 真实模型：小米 `mimo-v2.6-pro` @ `https://api.xiaomimimo.com/v1`

## 状态图例

> 2026-10-13：[V1 六阶段代码](implementation-v1-progress.md) 已接通，包括完整请求预算、压缩观测、主动分段、只读黑板与焦点、历史检索、经验隔离与阶段报告，以及实验准备和离线分析。最终回归、限制和启用步骤以进度页与 [操作说明](experiments/v1-operation-guide.md) 为准；P0–P9 的历史结果不能冒充本轮 V1 效果验收。

| 标记 | 含义 |
|---|---|
| ✅ | 有代码**且**有可复现的验证证据 |
| 🟡 | 有代码，只做了部分验证（说明缺哪一项） |
| ⬜ | 未实现 |
| ⛔ | 明确关闭（有正当理由，且对外可见） |
| 🔵 | 由外部依赖决定，本轮 NOT_RUN |

---

## P0 · 建仓库、锁依赖、验证框架与模型兼容性

依赖：无。目标：排除"选型成立但版本不能配合"的风险。

| 任务 | 状态 | 证据 / 说明 |
|---|---|---|
| 创建独立 Git 仓库；确定包名、CLI、仓库名 | ✅ | 仓库 `rexak-agent`；包 `agent_workbench` / `workbench_executor`；CLI `workbench` / `workbench-executor`；**不 import `xak`** |
| 根项目 uv workspace，`executor/` 为成员，一个 `uv.lock` | ✅ | `pyproject.toml` `[tool.uv.workspace] members=["executor"]`；`uv.lock` 91 包 |
| 锁 Python / Node / pnpm 版本 | 🟡 | Python ✅（`.python-version`=3.12 → 3.12.14）；前端 `packageManager` 锁 pnpm 11.22.0、`pnpm-lock.yaml` 锁依赖，`engines.node` 仅规定最低版本，尚未锁定 Node 的精确版本 |
| Python dev group、前端 pnpm-lock、Ruff/Pyright/ESLint/TS、Vitest | 🟡 | Python dev group、pnpm-lock、Ruff、Pyright、TypeScript 类型检查 ✅；ESLint、Vitest 尚未配置 |
| `.editorconfig`、UTF-8 无 BOM 检查、`.env.example`、`.gitignore` | ✅ | `scripts/check_encoding.py` 通过（`uv run python scripts/check_encoding.py` → 检查 90+ 文件；单测 `tests/unit/test_encoding.py`） |
| PostgreSQL compose 服务、持久卷、健康检查、最小 `db-init` | ✅ | `compose.yaml`；`uv run workbench db-init` 创建 3 schema + 框架表 + 19 张业务表 |
| `create_agent + AsyncPostgresSaver + AsyncPostgresStore` 最小兼容性测试 | ✅ | `tests/integration/test_framework_compatibility.py`（7 项） |
| 验证自定义 state、消息 reducer、中间件、工具调用、摘要、streaming、interrupt/resume、checkpoint 恢复 | ✅ | 同上。interrupt/resume 见"偏离说明"① |
| 假模型验证正常文本 / 多工具调用 / 工具错误 / 流分片 | ✅ | `tests/support/scripted_model.py`；工具错误行为见 decision 0001 §4.3 |
| 真实小米最小模型探针 | ✅ | `agent_workbench.models.probe` 实测 5/5 PASS（见 decision 0001 §3） |
| 确定统一的框架事件适配层 | ✅ | `contracts/events.py` 的 `EventEnvelope`；Runner 把图更新投影为事件，API/UI **不接触** LangGraph 原始事件字典 |
| 精确版本与结论写入 `docs/decisions/0001-stack-lock.md` | ✅ | 已写 |

**退出条件复核**：真实小米模型调用一个工具并收到结果 ✅；服务重启后同 thread 能读取之前状态 ✅（`test_checkpoint_is_readable_in_same_thread_across_compilations`）；Store 数据跨 thread 可按指定 namespace 查询 ✅。

### 偏离说明①：interrupt/resume

方案 P0 要求"用假模型验证 interrupt/resume"。实测结论：本项目**不使用** `interrupt()`
作为暂停机制。暂停/取消走 `runs.status` + `commands` 表，在模型调用与工具派发前的
一致边界生效（`GraphRunAborted`）。原因：`interrupt()` 恢复时会重跑中断点之前的代码，
无法保证非幂等副作用的唯一性（方案 §17 自己列出的风险）。

已实现并验证的替代语义：
- `run_state.ALLOWED_TRANSITIONS` 状态机（`tests/unit/test_pure_logic.py`）；
- 暂停/取消在一致边界生效、被拦下的 tool_call 仍形成合法终结结果
  （`tests/integration/test_tool_dispatch.py`）；
- 阶段结束后继续输入创建新 run、thread 不变（`tests/recovery/test_recovery.py`）。

---

## P1 · 权威数据、事件协议与最小 Executor

依赖：P0。目标：数据归属、身份和调用契约先稳定。

| 任务 | 状态 | 证据 / 说明 |
|---|---|---|
| contracts：Project / Session / Run / UserCommand / ToolOperation / ToolResult / Job / Artifact / EventEnvelope / ModelCallUsage | ✅ | `src/agent_workbench/contracts/`（enums / identity / tool / events / usage / errors） |
| 首批业务表 | ✅ | 19 张（含 `observations`、`spans`）；Alembic 迁移 `f11850acfff1` |
| Checkpointer/Store 隔离；框架表初始化与 Alembic 分开 | ✅ | 三个 schema：`app` / `agent_checkpoint` / `agent_memory`；`persistence/bootstrap.py` |
| run 状态转换服务与 session 单一活动 run 约束 | ✅ | `domain/run_state.py` + 部分唯一索引 `uq_runs_active_per_session`；测试 `test_only_one_active_run_per_session` |
| 幂等键校验：同键同内容返回原结果；同键不同内容 409 | ✅ | `test_same_idempotency_key_same_content_returns_original`、`..._different_content_conflicts`、并发 `test_concurrent_same_key_only_creates_one` |
| session 事件序号提交有序性、快照 cursor、事件分页补读 | ✅ | `observability/events.py`（`SELECT ... FOR UPDATE` 分配序号）；测试 `test_event_seq_is_contiguous_and_ordered`、`test_cursor_resume_does_not_skip_uncommitted_events` |
| 本地工件临时写入、哈希、原子落盘、引用读取 | ✅ | `evidence/artifacts.py`；测试 `test_artifact_write_is_content_addressed_and_atomic` 等 5 项 |
| Executor `/health`、`/capabilities`、一个真实 HTTP 工具、按 `operation_id` 去重 | ✅ | 岛上 `/health` 与 `/capabilities` 实测；去重测试 `test_reconnect_does_not_create_second_job` |
| 最小 Executor 也在目标执行环境运行 | ✅ | Executor 常驻在 Kali；控制端经 SSH 隧道访问，**没有**先在控制端跑通再迁移 |
| Executor 独立 SQLite 台账；控制端不直接访问其文件 | ✅ | `workbench_executor/ledger.py`；控制端只经 HTTP |
| SSH 隧道复用与最小 `ExecutorClient`；连接失败分类为基础设施故障 | ✅ | `execution/tunnel.py`、`execution/client.py`；`ExecutorConnectionError` vs `ExecutorRejected` 明确区分 |
| 最小范围策略、控制端本地访问认证、执行端管理接口鉴权 | ✅ | `domain/scope.py`（12 项单测）、`api/auth.py`（会话 Cookie + Origin 校验 + CSRF）、Executor Bearer 鉴权（令牌为默认值时**拒绝启动**） |

**P1 验证清单复核**

| 项 | 状态 | 证据 |
|---|---|---|
| 数据库迁移从空库成功；对已有数据升级不清库 | ✅ | 空库建 19 表成功；`db-init` 幂等 |
| 同一用户请求重复提交不产生第二个 run；并发也不双跑 | ✅ | 幂等 + 部分唯一索引测试 |
| 同一工具 operation 重试只产生一个远端操作 | ✅ | ledger 去重 + `test_replayed...`（控制端）/ `test_reconnect_does_not_create_second_job`（执行岛） |
| 快照与事件衔接不漏更新 | ✅ | `snapshot` 返回 `event_cursor`；`session_seq > cursor` 订阅 |
| Executor 无法读取模型 API Key；密钥不出现在错误返回或事件中 | 🟡 | 架构上保证（Executor 不加载控制端配置、`.env` 里没有模型密钥、命令环境走白名单）；**未做**针对性的渗透式验证 |
| 工具异常与远端 404 不得中断恢复流程 | ✅ | `ExecutorRejected` 被显式分类；404 -> `unknown`（不推断为"没发生副作用"）；单 job 意外只影响该 job。`tests/recovery/test_reconcile_failures.py` |

---

## P2 · 第一条真实 Agent 纵向闭环

依赖：P1。目标：任务创建 → 模型 → 执行岛 HTTP → 证据 → 回答 → 继续对话。

| 任务 | 状态 | 证据 / 说明 |
|---|---|---|
| `agent/factory.py` 唯一入口，接入真实模型、HTTP 工具、证据读取、计划更新 | ✅ | `agent/factory.py` + `agent/middleware/*`（6 个中间件） |
| session → thread_id 稳定映射；run/segment 明确区分 | ✅ | `thread_id` 由 SessionRepository 生成且唯一；`run.segment_index` 与 `_run_segments` |
| 独立 Runner 进程：取得 lease、消费 command、驱动图、记录完成/失败 | ✅ | `runtime/runner.py`；`uv run workbench runner` |
| API 只写 command 返回 202；不在 FastAPI 请求或 SSE generator 中驱动 Agent | ✅ | `api/routes.py`（`202`）+ `api/sse.py`（**只读数据库轮询**） |
| basic context_builder：目标、近期消息、计划、证据引用；不做机械条数截断 | ✅ | `agent/middleware/context_builder.py` + `context_manifest` |
| 模型用量从第一条真实请求开始记录；无价格也保存 tokens 与 unpriced | ✅ | 实测 4 次调用入库：`usage_status=reported`、`cost_status=unpriced`，tokens 齐全 |
| 最小 SSE：模型输出、工具状态、run 状态、错误 | ✅ | `api/sse.py` + `contracts/events.py`（19 种事件类型） |
| 用户补充消息排队与消费；未闭合工具消息组不被插入破坏 | ✅ | `runtime/commands.py` + `CommandGuardMiddleware.abefore_model`（一致边界注入） |
| 阶段结束与再次发言：新 run，旧 session/thread 不变 | ✅ | `test_new_run_after_completion_keeps_same_thread` |
| 框架递归/步数异常处理，不冒充 completed | ✅ | `runner._classify_exception` → `RECOVERING` + 明确说明 |
| 最简 UI 或 CLI 观察器完成链路 | ✅ | `workbench runner --once`、`workbench export-run`、`GET /api/sessions/{id}/snapshot`、`/events` |

**P2 验证清单复核**

| 项 | 状态 | 证据 |
|---|---|---|
| 真实小米模型读取本地可控目标，产出带实际证据引用的回答 | ✅ | 端到端冒烟：`run status=completed / completion_reason=goal_answered`；2 个工件（`available`，152 B + 751 B）；1 条 observation 引用两个真实 `artifact_id`；1 条 coverage `info_disclosure/checked_negative` |
| 关闭页面再打开，任务继续且可回放输出 | ✅ | 事件持久化在 `events` 表；SSE 只轮询数据库，UI 断开不阻塞 Runner（架构保证 + `test_committed_events_are_replayable_after_broadcast_loss`） |
| 完成后追问先前观察，能定位原始证据 | ✅ | `read_artifact` 按 `artifact_id` 读脱敏视图；`search_evidence` 检索清单 |
| API 重启不终止 Runner；Runner 重启后恢复或明确 recovering，不重复执行工具 | ✅ | **进程级演练通过**（`scripts/restart_drill.py`，见 decision 0003 §2）：硬杀 Runner 后 lease 过期 -> 核对 -> 明确决定归宿 -> 目标端 `/slow` 只执行 **1** 次 |
| 启动第二个 Runner 不获得同 session 执行权 | ✅ | `test_lease_conflict_blocks_second_runner` |
| **方向变更可靠拦截旧模型响应** | ✅ | `command_guard` 在模型请求前固定 `control_version`；`tool_dispatch` 用固定值与当前值比较，缺失时 fail-closed；`tests/integration/test_control_version.py` 用"模型生成期间真的改库"的真实时序验证（见 decision 0003 §1） |
| **验收命令可原样复现** | ✅ | `uv run pytest tests/unit tests/integration -q` 通过；`uv run workbench doctor` 在 cp936 控制台下也不崩溃（见 decision 0003 §3） |

**P2 验收结论：本轮修复了独立复核指出的两处运行边界缺陷与一处命令可复现性问题，
并补了真实并发测试与进程级演练。** 未完成项见文末"本轮明确未做的清单"。

---

## P3 · 后台命令、进程控制与完整 Executor

| 任务 | 状态 | 说明 |
|---|---|---|
| Executor 常驻，SSH 断开不销毁进程服务 | 🟡 | 现有 `setsid nohup` 链路已验证；新增 `deploy/rexak-executor.service` systemd 模板，尚未在 Kali 安装演练 |
| `start/get/output/cancel` job 接口与远端事件补读 | ✅ | `executor/api.py` 全部实现；`GET /events?after=` 补读 |
| `start_command` 返回 job_id；stdout/stderr 增量保存带 cursor | ✅ | 岛上实机验证：三段输出的慢命令**退出前**即可读到第一段（此时进程仍在运行），游标分段读拼回完整输出逐字节一致；stdout/stderr 不串流。**模型侧仍不可用**：无人值守命令保持关闭，见下条 |
| 任务工作目录与文件 read/write/edit | ✅ | `executor/.../filesystem.py` + `tools/files.py`（4 个工具）。只接受 UUID 形式的 `workspace_id`；三层路径检查挡住 `..`、绝对路径与**软链接逃逸**；覆盖/编辑必须先读后改（内容 sha256 版本）。单测 20 项 + 岛上实机 20 项 |
| 进程组启动、超时、取消升级、子孙回收、PID 身份核对 | ✅ | 岛上实机验证（`scripts/executor_process_check.py`，10 项）：取消产生子进程的命令后，用 `/proc` **独立核对**子进程确实退出；重复取消幂等；超时后进程被真正终止；PID start_ticks 能识别退出，缺 ticks 时不误判存活 |
| 工具资源锁：同文件/同身份写操作串行；独立任务有界并发 | ✅ | `tools/runtime.py` + 单测 `test_file_lock_serializes_shared_state` |
| 网络范围的执行环境级约束及能力预检 | ⛔ | **明确关闭并如实暴露**：`network_isolation=unavailable`，`command_unattended_allowed=false`。即便环境变量写 `enforced`，没有实际网络隔离实现也不会解锁命令；有回归测试 |
| minimal environment allowlist | ✅ | `processes.minimal_environment`（白名单 + 显式屏蔽管理类秘密） |
| `waiting_tool` 事件唤醒，不持续询问模型 | ✅ | `runtime/jobs.py` 唤醒器 + 13 项测试。等待中且无待消费指令的 run **不会**被 `_candidate_runs` 取走（机制性证明不空转）；**`unknown` 不是确定结论**，不据它唤醒；执行岛不可达时保持等待且不注入消息 |
| 暂停与取消不同语义；暂停后活动工具仍在运行时明确展示 | ✅ | `pause.md`/`cancel` 分离；`_cancel_active_jobs` 逐个核对并写 `process_confirmed_exited` |
| 断线/重启核对所有已接收 job；不确定标 unknown，不自动重做 | ✅ | `reconcile_remote_jobs`（有界并发，`JOB_RECONCILE_CONCURRENCY=8`）；单测 `test_executor_restart_marks_unresolved_jobs_unknown`；**进程级演练通过** |
| 远端工件同步、哈希核对、缺失状态与断点重试 | 🟡 | 分块按 offset 续取，将部分文件与哈希元数据持久落盘；中断后从既有 offset 恢复的单测通过，整文件 SHA-256 不符不作为证据。尚未做进程级中断演练 |

---

## P4 · 浏览器、登录与 HTTP 身份会话

| 任务 | 状态 | 证据 / 限制 |
|---|---|---|
| Playwright 浏览器构建与系统依赖 | ✅ | 本机 Edge 与 Kali Chromium 均已启动并通过浏览器专项测试；Kali 执行岛全套 42 项通过 |
| BrowserContext 管理、导航、snapshot、交互、网络记录、截图、下载 | ✅ | 本机 Edge 与 Kali Chromium 实测；远端 `executor/tests` 42 项通过 |
| 页面/浏览器崩溃单独报告与恢复 | 🟡 | 断开/关闭分别返回 `browser_crashed` / `page_crashed`；下次调用可从状态文件重建，登录仍须探针确认 |
| 每身份 HTTPX AsyncClient / Cookie jar | ✅ | `HttpSessionRegistry` 在 Executor 进程常驻；跨 job 同身份 Cookie 保留，异身份测试 401 |
| 凭据 `secret_ref` 注入、认证状态受限存储、登录探针 | 🟡 | 控制端 `browser_login` 解析 `secret_ref`；执行岛表单登录与探针在本机和 Kali 均实测；SQLite 台账脱敏。控制端到真实模型任务的完整链路未跑 |
| Cookie/LocalStorage/IndexedDB/sessionStorage 恢复支持范围声明 | ✅ | 前三者使用 `storage_state(indexed_db=True)`；sessionStorage 不保证恢复，见 `docs/p3-p5-deployment.md` |
| 浏览器到 HTTP 的受控会话转换 | ✅ | 实机测试浏览器登录后同身份 HTTP 200，其他身份 401；域、路径、Secure 保留 |
| CSRF/短时 token 的获取来源与刷新 | 🟡 | HTTP 工具可指定来源 URL 与隐藏 input，每次写请求在同一身份锁内刷新并注入 form/json/header；本机与 Kali fixture 实测。Cookie/meta/JS 派生 token 尚未覆盖 |
| 控制机本地网站到执行岛的目标映射与 Host/SNI 检查 | 🟡 | 显式 HTTP 映射下浏览器登录和同身份 HTTP 会话已验证；跨主机 HTTPS SNI 不保证，探针明确返回 `unsupported` |
| doctor 从执行端检查 DNS/TLS/HTTP；明确代理继承 | 🟡 | `/target-probe` 与 `doctor --target-url --scope-file` 已在 Kali 对本地 fixture 验证 DNS/HTTP 200；HTTPS 未实测；代理不继承 |
| 范围逐跳验证重定向及第三方资源 | 🟡 | HTTP 重定向逐跳检查、浏览器 context 逐请求阻断子资源与 WebSocket；动态 DNS 地址约束尚需内核级隔离 |

**P4 当前为执行岛可运行切片**；真实模型调用、HTTPS SNI 映射与非隐藏表单型 token 自动刷新尚未完成。

---

## P5 · 任务记忆、压缩恢复与跨任务经验

| 任务 | 状态 | 说明 |
|---|---|---|
| 结构化 `work_summary` 与 `context_manifest` | ✅ | `agent/state.py` + `context_builder.py` |
| 接入官方摘要中间件；领域模板 + 完整性校验 | 🟡 | `GuardedSummarizationMiddleware` 在提交删除前校验并固定目标/约束/挂起 job/未完线索；假模型两次压缩与 PostgreSQL 重开连接测试通过，真实小米长任务未测 |
| 超长工具结果自动落工件，提供摘要与 `read_artifact` | ✅ | 超 `inline_output_limit_bytes` 时工件保留 + 摘要 |
| 上下文容量按模型配置，给输出预留；token 估算与报告用量分开 | ✅ | `input_budget_tokens = context_limit - output_reserve`；manifest 标注 `chars_div_4` 且 `token_estimate_is_exact=false` |
| 压缩前后保留来源范围、摘要版本、回退记录 | ✅ | `memory.compacted` 事件含 `from/to_message_count`、`summary_version`、`problems`；旧 checkpoint 可回退 |
| 摘要失败不删除旧上下文；记录明确错误并保持可恢复 | 🟡 | 失败抛 `CompactionFailed`，Runner 进入 recovering；假模型失败注入证明旧消息未删除，进程级故障未演练 |
| Store 按项目/方法隔离，`candidate`/`verified`、来源、有效期、冲突处理 | ✅ | `memory/store.py`；冲突时**不覆盖**已验证条目，另存候选并保留来源 |
| 阶段收尾提炼经验；运行中按需检索 | 🟡 | 观察现绑定 `source_run_id`；完成 run 后只从本 run 的可用工件观察提炼项目 `candidate`，PostgreSQL 集成测试通过。真实模型端到端未测 |
| 用户原始目标、指令、挂起工具、未验证线索不依赖自然语言摘要 | ✅ | 这些是**结构化状态字段**，不是摘要文本 |
| 新任务不自动继承旧任务账号 Cookie | 🟡 | Executor 身份键包含 session ID；同 session 跨 run 延续，另一 session 不共用；仍需跨进程实测 |

**P5 记忆专项评测：确定性两次压缩和 PostgreSQL 重开连接通过；真实小米长任务、挂起 job 同时压缩与进程重启场景仍未执行。**

---

## P6 · 探索、线索、验证、覆盖与报告

| 任务 | 状态 | 说明 |
|---|---|---|
| assets / leads / findings / verifications / coverage / report_versions 表与 API | 🟡 | 表、领域服务和工具已接入；资产、线索、发现、验证记录、覆盖摘要与报告版本的只读 API 已验证，报告创建/导出 API 已验证；领域记录的写入仍主要经 Agent 工具，未做完整控制台 |
| 可选工作计划，保持版本与理由 | ✅ | `update_plan` 写图状态；旧的线索、观察和候选发现登记工具已从模型工具表及 `task.py` 移除，历史领域记录仍可读取。 |
| 线索优先级考虑影响/证据/可执行性/信息增益 | ✅ | `domain/leads.compute_priority`（四维加权 + 分项可解释） |
| 覆盖记录明确资产/身份/检查类型；未检查/受阻/阴性/阳性分开 | ✅ | `CoverageService`（组合键去重 + `ratio_definition` 说明分母） |
| 独立核验器；模型提出发现不直接 confirmed | 🟡 | `verify_public_git_head` 已接入工具注册表：先校验候选的原始 HTTP 工件，再以隔离身份发起新的 GET；代码核对两个操作、响应格式与文件哈希后才写确认记录，并把结论限定为 Git HEAD 引用可读。集成测试覆盖成功、伪证据、重复操作、文件篡改与报告引用；真实小米任务及执行岛端到端复测尚未做，其他漏洞类型仍保持 candidate |
| `propose_completion` 与 `finish_gate`，不加独立评审模型调用 | ✅ | `runtime/stopping.FinishGate` 不调模型；已确认发现逐个核对独立验证记录与工件哈希 |
| 开放探索收尾做覆盖缺口复查 | ✅ | `FinishGate._coverage_gap`；零登记覆盖不能宣称收敛，重点线索仅设为 deferred 不能绕过检查 |
| 无进展检查去重；区分工具故障/模型重复/有效阴性（已退役，仅历史记录） | ⛔ | `ProgressMiddleware` 按去重证据、入口、线索、覆盖、验证计算签名；连续 3 轮提示换路线，8 轮在模型调用前暂停并保留任务。假模型 + PostgreSQL checkpoint 已验证，真实模型效果待评测 |
| 明确目标与开放探索两种停止口径 | ✅ | `CompletionReason.GOAL_ANSWERED` / `EXPLORATION_CONVERGED` |
| 报告快照、Markdown/HTML 模板、引用校验、版本管理、脱敏导出 | ✅ | `domain/reports.py` 两段短事务发布版本；确认项要求独立验证、同任务工件、未截断且文件哈希通过；旧版本保留、报告和证据受保护；API 集成测试通过 |

---

## P7 · 完整控制台、成本与可观测体验

| 任务 | 状态 |
|---|---|
| 项目列表、任务对话、发现证据、后台任务、成本时间线、配置页面 | 🟡 React 控制台已建并通过 TS/build 与本地浏览器检查；项目/任务创建、消息与运行控制、发现证据、任务、费用、报告、模型设置均有界面。对话归档已接入，真实模型交互验收仍缺 |
| OpenAPI 生成 TS 类型 | ✅ `scripts/export_openapi.py` + `web` 的 `generate:api` 生成契约类型；事件历史页与 SSE 共用 `EventEnvelope` schema；`pnpm build` 通过 |
| SSE 断线续读、去重、游标过期重拉快照、心跳、断线提示 | 🟡 服务端具备续读/resync/心跳；前端按 `session_seq` 去重、断线提示、resync 重拉，且定期核对服务端游标，发现静默漏收会重新订阅。集成演练覆盖断开后补读与游标过期提示；本机 Chromium 主动关闭 SSE 后补读通过。新模型输出在写入事件前保留分片尾部并延迟敏感字段，旧原始分片在浏览器接口隐藏；静态规则之外的任意凭据、跨模型调用边界和真实网络故障仍未验证 |
| 消息/工具日志分块与虚拟列表 | 🟡 事件历史支持前后逐页浏览，浏览旧页时实时流继续接收；每页最多 100 条，固定高度行只渲染可见范围，详情按序号从脱敏接口读取。前端最多保留 200 条实时事件和最近 20k 字符助手输出。用户初始目标与补充指令从业务表分页读取，模型文本在每次物理调用完成后保存为不可变工件并关联模型台账；对话正文按完整脱敏视图分段读取。集成测试覆盖写入、分页、隔离和脱敏；旧模型调用不回填，真实模型长任务界面仍待验收 |
| 区分模型等待、工具执行、远端断线、验证、需要输入 | 🟡 控制端时间线显示模型调用、工具操作和下一次模型请求间隔；图流分片与模型最终消息 ID 精确匹配时写入首个可见输出时间，失配保持未知。Executor 接收/开始/结束时间已投影到 job 并分别显示排队与执行区间，缺项显示未知。结束提议的中间件检查、Runner 复核和报告生成总耗时各有独立 span；报告另有快照采集、证据校验、正文渲染、版本发布四段，成功、校验/发布失败及发布取消均经数据库测试；成功路径另经只读 API 测试。Git HEAD 核验工具新增预检查、复测调用返回、结论写入三段 span，成功、受理后等待及证据不符路径由数据库测试覆盖；复测被受理后的远端排队和执行时间仍以 job 台账为准。首个可见分片不等于供应商首字节，真实小米/Kali 时间线仍待验收 |
| 费用价格配置、Decimal 计算、输入/输出/缓存拆分、未知请求数 | 🟡 服务端价格/Decimal 计算已验证；控制台显示分币种费用、未定价和未知调用、各类 token 与模型调用时间线。价格编辑写入数据库中的不可变目录版本，乐观版本冲突返回 409；首次启动时将版本固定到 run，同一 run 恢复后仍使用该版本，旧 run 可从既有模型调用回填。接口鉴权、版本冲突、恢复口径与数值计算有自动测试；真实小米账单对照仍由用户验收 |
| 最终用量替代流式估计，不累加两次；多币种分开显示 | ✅ `merge_usage_update` 语义 + `summarize_costs` 分币种（单测覆盖） |
| 显示 plan / coverage / lead / finding 状态；React Flow 仅展示关系 | ✅ 控制台显示 coverage/lead/finding 和当前 plan 详情；计划从 LangGraph checkpoint 只读获取，React Flow 只连接计划中明确填写的 `lead_id`，不推断执行依赖。checkpoint 读取、会话隔离和脱敏有集成测试，前端构建通过；真实长任务的视觉验收仍待用户测试 |
| 敏感证据安全预览、下载权限、报告版本选择 | 🟡 前端已接脱敏工件预览与报告版本下载；更细的导出权限尚未设计，原件不经预览接口下载 |
| 设置显示生效范围（下个 run / 当前 run） | ✅ `GET /api/settings/models` 返回 `effective_scope` |

前端当前是 **P7 的基础控制台切片**，不是完整 P7 验收。`/observer` 仍保留为只读诊断页。

---

## P8 · 故障恢复、边界与发布加固

| 任务 | 状态 |
|---|---|
| 模型请求中断、派发前/后崩溃、checkpoint 前崩溃的故障注入 | 🟡 数据库层切点已覆盖（`tests/recovery/`）；进程级杀死 run owner 后，租约未过期不接管、到期后只进入一次 recovering 的演练通过。真实模型调用中断与 checkpoint 切点的进程级演练仍缺 |
| 旧 run owner 迟到响应不再派发，费用仍记录 | ✅ 迟到响应用例已改为**调用真实派发路径** `_assert_dispatch_allowed`；另有「用户改变方向 -> `StaleResponseError`」用例 |
| Executor/control 重启、数据库不可用、磁盘满、工件同步失败 | 🟡 Executor 重启核对 ✅；数据库不可达端口注入证明 Runner 不会虚报 run 失败或产生工具操作，真实数据库停机/恢复演练仍缺；工件正文和元数据发布阶段模拟 `ENOSPC`，均不会假报成功，临时文件清理并可重试；远端工件分块同步中断后可按已存偏移续传。真实磁盘满演练仍缺 |
| interrupt 恢复前重复运行是否含非幂等副作用 | ✅ 不适用 `interrupt()`，走状态机（见 P0 偏离说明①） |
| 密钥脱敏、提示注入资料边界、HTML/终端控制字符安全显示 | ✅ `redact_text` 先处理 Bearer 再按键值打码（曾抓出真实泄漏）；控制字符剥离；注入诱饵已在 fixture 中（`/content/notice`） |
| 范围变更后旧 job / 旧提议行为 | 🟡 方向变更重试只递增一次 `control_version`；显式 `PUT /api/sessions/{id}/scope` 验证修订并原子更新范围与控制版本，下一模型边界刷新工具箱范围。旧模型提议派发前拦截；已开始的工具若在方向变更后返回，其正文不注入当前决策，远端副作用保留待核对。已提交旧 job 继续查询真实状态、不盲目取消，终态唤醒与模型主动读取均标记为历史结果；迁移前旧操作版本标为 `unknown`。查询和取消按 run 限定。真实 Executor 长任务与范围变更并发的端到端演练仍待做 |
| 数据保留、报告引用保护、备份与恢复演练 | 🟡 `workbench backup` 支持本机 pg_dump 或显式指定 PostgreSQL 容器，产出数据库、工件和 SHA-256 文件清单；`verify-backup` 可离线发现文件损坏。`scripts/backup_restore_drill.py` 在两份隔离临时数据库中实测备份、还原、中文记录和工件正文一致，并验证篡改会被拒绝。报告发布时已对引用证据与报告文件设置保护标记；`prune-events` 默认预览，仅显式 `--apply` 批量删除过期 SSE 事件，跳过有活动 run 的任务并保留最新游标锚点；集成测试核对过期游标重拉、报告版本与原件不受影响。工件目录本身未启用自动清理；真实业务库异机还原仍缺 |
| 升级时检查 state/协议/schema 版本 | 🟡 Runner 恢复前校验 checkpoint 的 `state_schema_version`，旧版缺失或不匹配时拒绝执行；checkpoint 读取异常不再当作空历史。API/Runner 启动前只读比对业务库 Alembic revision 与代码迁移图 head，`doctor` 同步报告不匹配；Executor `protocol_version` 不兼容会拒绝连接，`capabilities_version` 仍仅展示。当前只有 state v1，尚无跨版本状态迁移脚本；未来升级 v2 前必须提供显式迁移与隔离还原演练 |
| 导出诊断包 | 🟡 `workbench export-run` v2 已导出真实 Earth run；按 run 分页收集保留事件、模型/操作/job/span/报告/观察与工件完整性，领域知识显式标为当前会话快照；附 SHA-256 清单。按已知规则脱敏，不能保证识别自由文本中的未知凭据；不含完整模型请求、checkpoint 或工件正文 |
| 旧代码迁移来源与许可证清单 | ✅ **未迁移任何旧代码**，因此无来源清单需要整理 |

---

## P9 · 真实效果评测、交接与后续落地

| 任务 | 状态 |
|---|---|
| ≥8 个有独立判据的本地可控场景 | ✅ `evals/scenarios.py` 八个自然目标与 `evals/grader.py` 独立原件判据已接入；合成机制测试通过，不代表模型通过 |
| 真实小米模型重复运行、保存原始轨迹 | 🟡 Earth 自然目标真实任务已有脱敏台账与工件完整性诊断，8 次模型调用、10 次成功 HTTP 操作；仍在 recovering，观察和发现均为 0。重复 trial、完整原始请求/checkpoint 轨迹仍缺，不能认定效果达标 |
| 与旧 B1 配对基线 | 🟡 同协议原始包配对比较已实现；旧 B1 运行适配器与真实配对样本未取得 |
| 每个 trial 重置环境；模型不可见参考答案/fixture 源码/grader | ✅ 独立管理通道、随机凭据、Cookie/审计重置、新项目/会话/身份与私有原件判定；Kali 重置演练通过 |
| 报告正确率、完成、重复操作、人工介入、框架等待、费用 | ✅ 代码与拒绝错误指标口径的测试已实现；未测数据保持未知，重复候选不冒充无效重复率；无真实矩阵结果 |
| 干净环境按 README 部署并跑通 | 🟡 本机按 README 部署并跑通 ✅；**未在**全新机器复现 |
| 交接材料 | ✅ 本文档 + decisions + README + [P9 交接](p9-evaluation.md) 与 [2026-10-10 记录](acceptance-results/2026-10-10/README.md)；真实任务尚无成果报告，不声称已生成 |

---

## 本轮明确"未做"的清单（供后续接手）

1. **真实模型长任务对话归档和首个可见分片验收、其余验证路径的阶段细分、真实 Kali 时间线验收**（P7）。模型正文只从归档版本起保存，旧调用不回填；首分片时间只在消息 ID 可关联时写入。报告总耗时与四个内部阶段、Git HEAD 核验三段已入 span。价格版本编辑、计划详情和只读关系图已实现；服务端断线补读/过期游标及 Chromium 主动断开 SSE 后的补读演练通过。新产生的模型流分片可处理已知敏感字段跨分片，旧原始分片浏览器侧隐藏；未知凭据和真实网络故障演练仍未完成。
2. **HTTPS 跨主机 SNI 映射与真实模型端到端浏览器任务**（P4）。
3. **报告模板的真实任务内容评审与更多核验场景**（P6）——确定性版本链路已通过集成测试。
4. **通用命令的内核级目标出站隔离**（P3）。
5. **真实小米长任务下的记忆与登录链路验收**（P5）。
6. **真实模型下评估无进展阈值与换路线效果**（P6）——Runner 已接入，尚无实测效果数据。
7. **进程级故障注入与恢复演练**（P8）。
8. **真实业务库异机还原与工件生命周期策略**（P8）。隔离数据库及工件的还原演练、文件完整性检查已通过；旧 SSE 事件已有显式保留命令，工件目录未自动清理；未将用户工作库还原到新环境。
9. **真实模型效果与配对基线**（P9）。八个自然目标、目标/身份/项目重置、独立原件判定、重复 trial 调度与离线复核已实现。真实模型八场景各三次与旧 B1 配对包仍未取得；不能将机制测试视为自主测试效果。
10. **systemd 模板在 Kali 上的部署演练**（P3）——模板已加入，机器重启拉起未实测。
11. **通用命令对模型开放**（P3）——进程控制链路已验证，但 `kind=command` 仍然拒绝，
    直到执行环境级出站约束通过验证。

> **2026-10-09 更新**：独立复核指出的三处问题（方向变更拦截、恢复顺序、命令可复现性）
> 已全部修复并有验证证据，详见 `docs/decisions/0003-runtime-boundaries.md`。
> 修复过程中由**真实演练**额外暴露并修掉 4 个缺陷：远端 404 导致核对崩溃、
> 单个 job 异常中断整次核对、核对串行过慢拖垮调度、stale 判定口径与文档不符。

## 复现本文件的验证

```powershell
uv sync --frozen --all-packages --group dev
docker compose up -d postgres
uv run workbench db-init
uv run python scripts/check_encoding.py
uv run ruff check . ; uv run pyright
uv run pytest tests/unit tests/integration tests/recovery executor/tests -q
uv run workbench doctor
```

本轮本机全套（本地 fixture 已启动）：197 passed、23 skipped（无小米凭据；Windows 不跑 Linux 专项）。
Kali 执行岛专项：42 passed、1 个非失败的第三方弃用警告。

只能在 Linux 验证的部分（进程控制、软链接逃逸、工作区文件实机链路）：

```
uv run python scripts/executor_process_check.py   # 同步源码并运行岛上专项；最近一次 42 passed
```

进程级重启演练（需要真实模型与可达执行岛）：

```powershell
$env:XIAOMI_API_KEY = "<本机密钥>"
uv run python scripts/restart_drill.py
```


## 2026-10-10 追加验证

本轮修复单次模型/数据库连接等待边界、定向运行恢复、临时数据库测试隔离及诊断 v2，接入评测轨迹。最终分批回归为单测 100 passed / 2 skipped、数据库集成与恢复 132 passed / 1 skipped；早先卡住及初始化超时的运行不计为通过。详细实测与限制见 [验收记录](acceptance-results/2026-10-10/README.md)。

Earth 自然目标测试尚未完成：10 次成功 HTTP 操作和 25 个哈希一致工件，并未形成观察、覆盖或确认发现；最后模型请求在 300 秒边界后进入恢复。P9 评测机制现已补齐，真实效果仍未通过验收。详见 [P9 交接](p9-evaluation.md)。


本次 P9 工程收尾及最后检查已记录在 [最终交接检查](acceptance-results/2026-10-10/README.md#最终交接检查)。评测代码交付与真实效果验收分开，后者仍未通过。

## 2026-10-11 运行模式调整

个人工作台默认按用户指令自动应用目标，严格范围模式保留为可选项；已补旧任务恢复、运行中目标修订与连接状态检查。行为决策见 [0004](decisions/0004-instruction-mode.md)，验证与边界见 [运行模式验收](acceptance-results/2026-10-11/instruction-mode.md)。此变更不代表真实模型渗透效果通过验收。

暂停续聊及旧客户端空范围兼容已经修复。暂停后可以直接发送新消息或新建聊天，旧 checkpoint 的待执行工具不会在新阶段自动重放。行为见 [0005](decisions/0005-pause-continuation.md)，数据库、官方图和实际浏览器结果见 [暂停续聊验收](acceptance-results/2026-10-11/pause-continuation.md)。

聊天工具活动已加入默认折叠与详情展开，字体已加深。HTTPS 失败工件下载覆盖原错误的问题已修复，新增默认开启、单次可显式关闭的证书校验选项。Kali 已更新，并完成指定目标的 HEAD 复测；详细证据见 [工具进度与 HTTPS 验收](acceptance-results/2026-10-11/tool-progress-https.md)。此次真实测试仅验证工具链，没有重新评测模型渗透效果。

模型请求已改为流式活动续期与独立墙钟保护；补齐小米思考字段保留和工具轮次回传，页面区分等待、思考与生成。纯模型超时支持直接恢复和补充输入，未核实工具任务仍需核对。验证范围、最新真实任务诊断和生效步骤见 [模型超时修复验收](acceptance-results/2026-10-11/model-timeout.md)；未重跑真实模型效果测试。

## 2026-10-14 第二版工程验收

基线 `3cb370e` 的六批实现已经过实际代码复核与补修，覆盖响应恢复额度和实际预算、资产来源、显式焦点、状态迁移、结构化请求、进展信号与阶段报告。工程结果和未验证范围见[第二版工程验收](acceptance-results/2026-10-14/implementation-v2.md)。后续 Kali 部署已完成安装包哈希核对、服务重启、能力检查及本地回显验证，原桌面入口启动链路已验证。真实 S2-045、Tomcat8、Earth 复测由用户执行，工程与部署通过不表示真实测试效果通过。

## 2026-10-14 启动模型选择

原桌面入口加入小米与百炼 `deepseek-v4.1-flash` 选择及本次 Key 输入；修正 API 新任务默认模型与 Runner 实际模型绑定，保留已有 run 的暂停恢复配置。代码回归、前端构建及本机 API 验证通过，本次 Kali SSH 不可达，完整双端启动与真实模型效果未验证。详见[模型选择验收记录](acceptance-results/2026-10-14/bailian-model-selection.md)。

## 2026-10-15 第三版工程与部署验收

用户实现基线 `5da9902` 经逐项复核，补齐完整库存、结束与等待语义、真实弱点关系、条件/证据版本、并发约束、条件变化召回、实际发送游标、多线索派发来源及报告/实验包观测。
官方 `create_agent` 合成闭环、隔离数据库、迁移和恢复回归已验证；系统提示 6、方法资料集 4、状态 schema 4。
本机工作库完成前向约束迁移，Kali 离线重装与服务重启/哈希/能力核对通过，原桌面入口的 API-only 控制台启动通过。
真实 Runner 与靶场效果仍由用户测试；工程通过不表示模型实际测试效果通过。详见[第三版验收记录](acceptance-results/2026-10-14/v3/README.md)。


## 2026-10-15 模型预算与 Web 配置

修正内置模型的上下文/完整输出预算，增加小米三款模型及百炼 Flash 的 Web 设置、Windows 加密 Key 持久化与输入框选择。阶段模型与端点固定，旧阶段恢复时升级错误预算并保留审计。启动器取消终端 Key 交互，缺 Key 的 Runner 等待配置，Windows 自动停止会清理子进程。参数、来源和启用方法见[模型配置说明](model-settings.md)，工程与部署证据见[验收记录](acceptance-results/2026-10-15/model-settings/README.md)。真实模型效果仍待用户复测。


## 2026-10-16 命令执行底座

命令、脚本、PTY、监视、屏幕、批量文件编辑与检索迁入 Python Executor；协议为独立生成的 `/execution/v1`。默认发行 disabled，个人 Kali 显式 trusted；不将工作目录或 accounting_only 声称为系统级隔离。

增加独立包装进程与完成回执、稳定操作身份、分流日志与原始字节快照、会话预算、明确等待、按用途区分待办与保留能力、持续委托和可靠事件交付。资源保留、暂停、取消值班、关闭资源及终止任务分开；PTY 重启后交互丢失明确显示，不自动重建。

实际代码、运行证据、部署与未测边界见[本轮验收](acceptance-results/2026-10-16/execution-runtime/README.md)。真实模型与靶场效果不在本轮验收范围，由用户执行。最新行为以 [decision 0006](decisions/0006-execution-runtime.md) 为准，旧章节的命令禁用结论属于此前版本。

后续补齐 SQLite 台账并发事务、输出游标错误分类、资源/操作/job 终态同步和供应商内容审核拒绝处理。工程回归、双端部署及保留状态核对见[执行链路故障修复](acceptance-results/2026-10-16/execution-runtime/engineering-fixes.md)；真实模型与靶场效果仍未在该修复中复测。

## 2026-10-17 Skill 模块

已实现标准 Skill 包、目录/ZIP 发布、完整内容版本、固定运行目录、五个 Agent 工具、渐进上下文与状态 v5 迁移、Kali 完整包脚本执行、技能库页面及管理 API/CLI。普通操作的指导关联、脚本归因和私有运行包中的固定 Skill 依赖可复盘。旧 `search_methods` 保留。

操作方法及第一版限制见 [Skill 模块说明](skills.md)，回归、实际浏览器、Kali 哈希/能力/无害脚本执行和原桌面 API-only 启动链证据见[Skill 验收记录](acceptance-results/2026-10-17/skills/README.md)。没有启动真实模型或靶场实验，实际测试收益仍待用户验证。

## 2026-10-21 回档后的外部 Skill 边界修复

无任务合同的基线曾带回宿主 methods 自动转换及默认 Skill 装配，本次撤销这两条路径。Skill 仅消费用户显式发布的外部方法；空库存不增加工具、中间件、指导或状态写入，原 methods、计划、证据和结束判定保持独立。历史 builtin 停用并保留只读版本。

全量控制端回归 639 passed、2 skipped、1 deselected，Pyright 无错误或警告，前端、浏览器 fixture 和原桌面 API/Runner 启动链验证通过；当前任务与调用记录保留。规则以 [decision 0011](decisions/0011-external-skills-boundary.md) 为准，详细证据及未验证范围见[本轮记录](acceptance-results/2026-10-21/external-skills-regression.md)。没有执行真实模型或目标实验。

## 2026-10-21 第一轮证据驱动动态规划

已实现旧计划版本上的 Assessment 与新焦点分离、调查型/达成型 Completion 合同、来源和完成状态检查、可靠修订工件链及已提交 checkpoint 的幂等事件投影。WorkingContext、Progress、FinishGate、API、计划视图及报告接入同一合同；状态 schema 升为 6，保留旧消息与待执行节点，历史完成需复查。

官方 `create_agent` 仍为唯一主循环，Runner 保持执行控制边界；未新增独立 Planner、多 Agent、依赖 DAG 或任务数据库。两条脚本模型路径均通过实际工具行动验证前提修复和成功结果后的继续展开，并验证跨进程 checkpoint 恢复及无重复操作。脚本协议验证不能证明真实模型自主规划质量。

本轮控制端回归 706 passed、2 skipped、1 deselected；Ruff、Pyright、编码、生成类型、前端检查和构建通过。后续按用户要求补验原桌面入口，实际启动的新 API/Runner 就绪，新规划 API 字段与构建资源核对通过；Kali 的 23 个已安装源码文件及进程管理脚本与本机哈希一致，无执行端变更，保留原实例。备份校验、业务数据与 checkpoint/Store 保留核对通过，验收后恢复本机服务原先未启动的状态。未使用真实 API Key 或执行真实目标/Executor 操作测试；真实模型效果由用户另行验证。规则见 [decision 0012](decisions/0012-incremental-planning.md)，完整证据与边界见[第一轮工程记录](acceptance-results/2026-10-21/incremental-planning/README.md)。

## 2026-10-21 动态规划闭环 P0/P1 修复

按最新 Tomcat 审计修复跨步骤证据自动复用、逐步骤错误反馈、HTTP 完成范围检查和条件补充导致的失效问题，保留真实操作归属与整体原子计划提交。关键修订接入简短 Assessment，WorkingContext 呈现已有结果及待收尾工作；修订变更范围与已加载版本观测已修正。State 6/旧 Completion 可读，旧完成保留但结束和归档仍须复核，不自动重测。

最终隔离库回归 730 passed、2 skipped、1 deselected；静态检查、编码、生成类型与前端构建通过。原桌面入口已启动新 API/Runner，提示 11 与规划代码指纹一致；Kali 23 个源码文件及控制脚本实际哈希一致。37 张业务/框架表及凭据保持不变，原 Tomcat 任务仍暂停，未新增真实模型或目标操作。P2 真实模型效果回归由用户执行，本轮不能据脚本模型宣称效果改善。

规则见 [0013](decisions/0013-planning-loop-repair.md)，命令、数据保留和边界见 [P0/P1 工程记录](acceptance-results/2026-10-21/planning-repair/README.md)。

## 2026-10-17 新成员部署整理

增加个人配置生成及首次安装入口，移除共享模板中的维护者 IP/固定目录，支持按 SSH 用户解析远端路径、选择兼容 Python/公开包源和创建首次 venv。日常启动入口保留，个人凭据不覆盖。SSH 恢复后，在 Kali 全新独立目录完成首次及重复安装、23 个安装源码哈希和启动器检查，原配置与日常服务启动身份保持，fixture 和测试库已清理。操作见[新成员指南](team-setup.md)，证据与系统前置条件见[本轮记录](acceptance-results/2026-10-17/team-setup/README.md)；不包含虚拟机/系统软件自动安装或真实模型/靶场实验。


## 2026-10-23：Session 双图与周期同步

依据用户第三阶段方案及 decision 0016，实现 Session 信息图/攻击图、get_graph/update_graph、五轮完整工具决策同步、Session事件游标、原子图确认/重放与控制检查。默认移除旧领域记忆工具，盲测默认隔离跨任务经验；旧表/显式历史读取保留。原create_agent和自然结束路径保持。

工程验证：全量765 passed、2 skipped、1 deselected；最后事件保留保护补丁及报告路径定向25 passed（与全量重叠，不相加）。真实 PostgreSQL、官方图、Saver重连、摘要中间件及脚本模型验证协议；不代表真实模型图维护质量。详见 [第三阶段交付报告](../reports/session-dual-graph-implementation-2026-10-23.md)。真实模型和靶场效果 NOT_RUN，由用户验收。

本日后续有限核对修复：默认 B，每五个工作工具决策轮次提供最多两次额外核对请求；持久计数、结构错误修正、分页过滤及 page_id 连续确认、State→State 反馈和首次配置间隔已实现。定向 73 passed，覆盖官方 create_agent、PostgreSQL/Segment 重连、自然结束和暂停取消优先；不作为真实模型效果证明。原桌面仅核对入口链及 API-only 新进程，未启动 Runner；Kali 23 文件哈希一致，保留原实例。见[本轮实施与限制](../reports/dual-graph-bounded-sync-implementation-2026-10-23.md)。


## 2026-11-04：Ultra Goal 第五阶段

新增已完成 Worker 的显式消息历史续用：新委派拥有独立身份，缺失/损坏/跨 Session/超限历史明确拒绝。Stage 4 实时协作保留；Main 提示覆盖目标判断、取消及基于真实证据的复盘。独立 Linux Executor 的合成闭环已执行通过；可控模型测试不代表真实 CTF 达成率。精确源码、回归及部署状态见 [实施报告](../reports/ultra-goal-stage5/implementation-report.md) 和 [decision 0024](decisions/0024-ultra-worker-history-ctf-closure.md)。


## 2026-11-04：Ultra Goal 最终审查五项 P1 修复

已定向修复历史 HTTP 头凭据、NUL 阻断终态、工具明确拒绝误判未知、Main 自然 END 清理时序及补充消息乱序。兼容 54 项、故障窗口补验 9 项、实际 create_agent END 补验 3 项分别通过，未重跑最终全量。部署与数据保留已核对；具备用户开展小范围真实 CTF 测试的工程条件，真实效果未验证。见 [修复报告](../reports/ultra-goal-final-review-fixes/repair-report.md)。

## Worker 轨迹与技能库恢复验收

- 已完成长篇可见消息的 Artifact 归档和按需读取。实时草稿保留有界预览。完整正文归档失败时显示预览和正文不可用状态。隔离 PostgreSQL 验证了重复归档、脱敏、控制端重启后读取和跨会话拒绝。旧内联轨迹仍可读取。
- 技能库拒绝同名新建，版本冲突保留原草稿供对照。内置浏览器在隔离服务中验证了 Esc、键盘焦点、重复创建及双窗口版本竞争。任务详情仅展示当前 Main 的加载状态，全局创建和编辑从技能库进入。
- 导出测试使用临时 Git 仓库校验实际 CLI 的源码指纹。完整本机工作树的哈希仍需读取全部内容，已有大型非忽略文件可能使导出耗时较长。
- 本轮验收使用假模型、隔离数据库和无害文本。没有重启日常控制端或执行岛，没有调用真实模型或目标。任务创建时的软推荐与完整运行联合验收仍未交付。
- Python 单元与隔离集成回归 1312 通过、3 跳过、3 排除。隔离 Worker 测试 57 通过，Web 测试 86 通过。全仓 Pyright 通过。


## 2026-11-18：P1 Session 双图共享感知与渐进检索

已实现 Main/Pi 共用的纯读取 graph_overview、graph_query、read_shared_graph；确定性全局索引、完整统计、稳定分页、revision/游标检查、图边与真实 entity_refs 递进展开。按各自模型预算提供 full/overview/omitted；动态图不改写固定 System。Worker 新委派通过现有身份/控制通道获得只读权限，不具备 update_graph；来源经已有 Artifact 读取，Operation 先解析到授权证据目录。

原 JSONB 权威、get_graph/update_graph、历史同步、page_id、GraphReview 与写入 Schema 保留；概览不确认历史。没有新图数据库、Planner、总结 Agent 或 Worker 写图。P0 前端与原桌面入口源码未改动。

最终对全部 183 个 Python 单元/集成模块做三个不重叠的隔离库分批回归：1363 passed、0 failed、3 skipped、3 deselected（真实模型/执行岛按用户范围排除）；其中单元 764 passed/3 skipped，隔离集成 599 passed。Worker 隔离数据库套件 60 passed/1 skipped；Web 65 passed，构建通过。Pyright、项目源码范围 Ruff、UTF-8 编码检查通过；全仓 Ruff 的既有无关目录问题保留，不能标成全仓通过。

原生 Main 假模型及真实 A2A/Pi/控制端 HTTP 用无害合成图验证了未展示节点查询、跨图关系、证据读取、Main revision 7→8 后 Worker 更新读取及读前后无图写副作用。Kali 已安装 27 个执行端文件与本机哈希一致。按用户本轮指令未部署生产服务、未提交 Git、未进行真实模型或目标实验；不自动进入 P2。

完整文件清单、Prompt 审计、失败修复过程、性能/Token 估算与运行态证据见 [P1 交付报告](../reports/shared-graph-p1/implementation-report.md) 和 [decision 0027](decisions/0027-shared-graph-awareness.md)。
# 2026-11-19：TPCTF 524 与已解实例收尾

Main 模型调用补充 HTTP 524 自动退避；CTFy 仅在平台确认整题全部答对后，以稳定操作身份自动关闭对应实例并核对回收，后台状态核对不依赖后续模型调用。部分问题答对不会关闭，未知停止结果不盲目重发，历史失败状态保留。VPS 已更新 API/Runner 并核对文件哈希及健康；Windows 完整回归 1386 通过、6 跳过，相关专项 65 通过，VPS CTFy/VPN 单测 42 通过，类型/修改路径 Ruff/编码/前端构建及原入口烟测通过。未新增真实模型或靶场实验，JS/Pi 独立模型重连未改。详见 [交付记录](../reports/tpctf-vps-migration/preliminary/cleanup-repair-20261119.md) 与 [decision 0028](decisions/0028-ctfy-solved-instance-cleanup.md)。



## 2026-11-26：第二阶段 Work Item 与完成结算修复

已实现：Mission 完成决定先进入 `completing` 结算窗口（决策 Run 仍能完成模型轮次并归档一次，新工具派发被单独拒绝），
`no_work` 之后按退避安排有限回顾并在用尽后显式进入 `needs_user`，普通/Ultra 模式都装配 Mission 事件交付，
Worker 取消结算统一使用 Mission 长期执行锚点。新增 `app.work_items`（迁移 `b7c21d9e4f30`，只加列/表/索引），
Work Item 与 Claim、执行尝试（复用 `agent_delegations.work_item_id`）、Operation 四层身份分离；
Worker 通过自身工具通道自主创建/认领任务，运行时在 Mission 授权与槽位/操作额度内启动新的 A2A 执行实例。

验证：`tests/integration/test_mission_completion.py`（7）、`test_work_items.py`（9，其中真实 Executor 1 项按需启用）、
`test_work_item_live_loop.py`（1，真实 API + Node/Pi + 真实 Kali Executor）。真实执行链在本地 Docker Kali
（`kali-docker-01`）上执行了 `printf` 与 mock Pi 的 bash 操作，回执来自执行台账，原始输出落为 Artifact，
T2 的 Operation 未记在 T1 名下，`work_item_result` 事件成功唤醒 Main。模型侧为脚本 Main / Pi mock，
不作为真实模型自主效果证明。历史数据库迁移前已备份（`backups/work-items-<ts>/workbench.dump`），
升级后 `runs=232`、`artifacts=14711` 与升级前一致；API 与 Runner 以 `--no-recover` 实际启动并核对 `Runner 已启动`。

## 2026-11-26：三阶段架构收尾核对

当前工作树包含独立 Mission 生命周期、Main 休眠和持久事件唤醒、独立 Work Item，以及在同一 Pi 上下文内顺序切换任务的实现。Main 可按需查询 Work Item、执行尝试和证据，普通完成默认只进入记录，全局空闲回顾仍可唤醒 Main。强制图核对默认关闭，Main 保留直接使用工具和判断全局完成的职责。

- 按源码及现有测试核对了七处修复：父 Worker 的 working 刷新不再触发内联结算，Node 按执行归属汇总输出引用，内联切换及重复收尾保留稳定身份，父停止结算包含内联叶操作，调度与空闲判定区分已登记、可启动和受阻工作，Pi 请求视图收缩保留当前任务及证据引用，终态可校验历史可用于初始化新 Agent。本轮实际重跑了 Worker 上下文收缩 4 项和原生 Pi 历史快照 1 项，覆盖普通长会话、重复收缩、活动任务锚点、工具消息配对及新实例的历史初始化。失败或取消后的历史读回和执行控制按源码与已有测试记录核对。
- tests/integration/test_inline_live_node_kali.py 的验收入口启动隔离 API 与 Node/A2A 测试进程，脚本驱动 Pi 的工具包装器。测试断言父刷新时观察到活跃 T2、两份结果均能归档及 T1/T2 原始输出来源互不混用。交接记录报告本地 Docker Kali 联调 1 passed（45.39 秒），本轮引用历史结果。脚本工具选择与真实模型自主决策分别验收。
- 本轮实际运行：模型设置专项 2 passed、1 failed、0 skipped。test_model_settings_browser 在等待旧的“模型设置”直接入口时超时 30 秒。当前 AppShell 通过设置页导航，测试加载的 JS 与当前源码重建产物一致。保留原用例及失败事实。Web 73 passed，TypeScript 和 Vite 临时目录构建通过。Worker typecheck 通过。Ruff 在 src、tests、migrations 范围通过，Pyright 0 errors、0 warnings，编码检查 880 个文件通过。
- 交接记录中的 Worker 全套为 70 passed、1 skipped，Worker 构建通过。当前七项修复之后的 Python 全套无完整结果，本轮仅运行模型设置专项。第三阶段的 1395 passed、1 failed、8 skipped 属于此前版本，不能用于本轮结案。
- 真实模型自主提出、选择承接方式和完成任务的效果待验。后续本地只读材料实验按用户指定使用百炼 DeepSeek。供应商余额或可用性应以所选绑定的实际请求为准，本轮没有发起真实模型调用。

## 2026-11-26：最终工程复测

三阶段实现及七项修复的源码和历史联调证据见上一节。本轮修复两处测试问题，业务代码保持原状。

- Playwright 模型设置用例改为通过 AppShell 的“身份与范围 / 设置”打开“模型配置”，加载后及刷新后均按现行导航进入同一对话框。保留模型发现、默认模型持久化、密钥隔离、移动宽度和手动编辑等原断言。模型目录集成文件 3 passed，浏览器用例单独复测 1 passed（与前者重叠），模型配置、绑定、供应商拒绝和编码单测定向 30 passed。Python 全量未执行，当前工作树的全量数字和跳过原因待验。
- Worker 上下文收缩及原生 Pi 历史定向 5 passed，TypeScript 类型检查及临时目录构建通过。Worker 完整套件和真实 Node/A2A/Kali 内联测试未在本轮重跑，上一节联调数字仍属历史记录。
- Web 图谱测试在比较选择前后的节点坐标前，等待实际画布节点就绪。保留坐标不变和不重复布局的断言。图谱专项 8 passed。最终完整 Vitest 73 passed，TypeScript 类型检查及 Vite 临时目录构建通过。
- Ruff 在 src、tests、migrations 范围通过，Pyright 0 errors、0 warnings，UTF-8 检查 880 个文件通过。
- 当前源码 API 生命周期通过，健康和 OpenAPI 均返回 HTTP 200。现有 PostgreSQL 连接正常，已安装 Alembic 版本与源码唯一 head 均为 d4a8f1c26b73。Mission 控制 POST 和 Work Item 列表 GET 正常注册。配置指向的现有 API、Worker 服务在独立探测时未能连接，本轮没有通过桌面入口启动完整运行栈。Runner、Worker 和 Executor 的联合启动待验。
- 单次请求使用当前已配置的百炼 deepseek-v4.1-flash-1017，HTTP 200，回复 OK，9 输入、2 输出、合计 11 tokens。该绑定不是当前默认，测试显式选择了它，原模型配置未改动。此结果仅验收真实供应商连接，真实模型自主决策和真实任务效果待验。

## 2026-11-26：测评记录和本地工程基线

- [V1/V2 测评记录模板](tsecbench-evaluation-record-template.md)记录平台成绩、运行行为、用量、证据和失败归因。现有运行诊断、Session 用量、Mission 和 Work Item 台账可提供主要统计。逐次 Claim 历史、内联项专属模型用量、完整收缩次数的覆盖有限，缺值保留为未知。
- 当前 HEAD 为 `94bd7317210ebeb62276554e7d2cafb268adaee2`，分支 `master`，工作树含已跟踪修改及未跟踪实现。核心清单 606 个现存文件，SHA-256 为 `b91c1968bcd9db3aa6a995b43285d2aa5f3a44ac604e3f5c3b6b59accdea054f`。清单取 Git 已跟踪和非忽略未跟踪文件的并集，覆盖 `src`、`worker/src`、`web/src`、`migrations`、`tests`、Python/Worker/Web 包清单及锁文件（`pyproject.toml`、`uv.lock`、`worker/package.json`、`worker/package-lock.json`、`web/package.json`、`web/pnpm-lock.yaml`）、`start-workbench.cmd` 和 `scripts/start_workbench.py`。文件按相对路径排序，每行是“文件 SHA-256、两个空格、路径、LF”，对 UTF-8 清单取总哈希。不含配置密钥、运行数据及构建产物。
- 本地 Python 3.12.14、Node 24.13.1、uv 0.13.0，源码 Prompt 25。源码迁移 head 为 `d4a8f1c26b73`。本轮 PostgreSQL 连接失败，已安装版本未重新核实。Docker Desktop Linux Engine 管道不存在，配置端口没有可见监听。没有启动完整工作台或执行链路。
- 本轮复测 Web 73 passed，TypeScript 和 Vite 构建通过。Worker 定向 5 passed，TypeScript 和构建通过。Ruff、Pyright 通过。含集成测试的 Python 定向组合有 33 个 fixture 初始化错误，原因是 PostgreSQL 无法连接。使用独立临时数据根复测纯单测 30 passed。Python 和 Worker 全套、完整启动、真实本地 Executor 联调均无本轮通过记录。
- 本轮百炼 `deepseek-v4.1-flash-1017` 单次连接返回 HTTP 200 和 OK，9 输入、2 输出、共 11 tokens。绑定指向百炼官方端点，项目使用 `generic` 适配器。该绑定并非当前默认，源码档案的上下文与输出预算分别为 1,000,000 和 393,216；连接检查另用 16 tokens 的输出上限。新会话模型由界面选择，事件唤醒 Run 复制最近 Run 的绑定；独立 Work Item 尝试取 Mission 锚点 Run 的绑定。以上为源码核对，实际 Main/Pi 多智能体模型调用及真实测评效果仍待实测。

### PostgreSQL 恢复后复测

- `workbench-postgres` 已恢复健康。重跑此前停在数据库 fixture 初始化的同一组用例，**33 passed，0 failed，0 skipped**。覆盖模型配置、Worker 模型绑定、供应商错误识别、编码和模型目录集成，其中包括 Playwright 模型设置交互。该数字是定向组合结果。
- 通过当前源码的 API CLI 在独立回环端口启动临时进程。实际 HTTP 请求确认 `/health`、`/console/`、`/openapi.json` 均为 200，数据库健康，Mission 控制和 Work Item 查询路由已注册。数据库已安装迁移与源码 head 一致，均为 `d4a8f1c26b73`。回收本次临时 API 后，既有服务和历史任务无需变更。
- 完整 Python 和 Worker 回归、Runner 与 Worker/Executor 联合运行及真实本地执行链路仍无本次通过记录。

### 剩余验收核对

- Python 全套仅执行收集，成功收集 **1411 项**。收集不执行用例，因此没有本轮通过、失败或跳过统计。上一节 33 项仍是定向结果。
- Worker TypeScript 类型检查及临时目录构建通过。完整 Node 套件未执行，没有本轮测试统计。
- 只读检查显示 PostgreSQL 容器健康，Kali 容器健康且发布了本地 SSH 端口 `22222`。检查时本机 `8770` 和 `8795` 无监听，也未发现现有 Runner 启动进程。容器健康与 SSH 监听不代表已确认 Executor 应用协议或任务执行。没有启动完整运行栈或恢复既有任务。
- 验证自主攻防执行的完整用例及联合执行联调超出本轮可执行范围，未取得联通或真实测评放行结论。未观察到由这些未运行项目产生的源码失败。

## 2026-11-28 用户成果页与历史助手上报

- 成果页读取当前任务最近 50 条持久助手上报。摘要、来源文件和 Main 的交付时间分别取自既有协作记录和 MissionEvent。仅有归档文件的协作回执单独展示，已确认发现沿用验证记录。
- 历史库只读验收中，11 月 27 日较晚的已取消任务返回 3 条候选发现，均有交付回执，均无文件引用。较早的任务返回 0 条。来源文件去重和任务范围过滤由独立 PostgreSQL 测试验证。
- 定向数据库测试 3 项通过，Web 全套 80 项通过，TypeScript、Pyright、修改范围 Ruff 和 Vite 构建通过。Edge 使用固定业务数据验证了桌面和窄屏刷新、来源文件预览以及已完成任务的归档答复。[桌面截图](../reports/task-results-browser-20261128/results-desktop.png) · [窄屏截图](../reports/task-results-browser-20261128/results-narrow.png)。
- 运行栈联合启动与 Kali 部署待验。本轮数据仅支持用户侧成果展示结论。

## 2026-11-28 历史请求用量诊断

- `workbench export-run` 在诊断 JSON 中增加 `context_input`。它按阶段汇总模型台账中的尝试数、逻辑调用数、已知输入总量和峰值，也按阶段汇总留存的请求准备估算。供应商未回传的值为 `null`，准备事件的估算独立列出。导出仍使用原有只读快照。
- 11 月 27 日两次历史运行共校验 169 份请求清单，并与模型台账逐份关联。15:47 任务的 113 次决策请求累计输入 19,362,478，峰值 317,874 tokens。16:17 任务的 52 次决策请求累计输入 7,988,579，峰值 305,934 tokens。另有 3 次和 1 次摘要调用，摘要输入峰值分别为 344,520 和 354,195 tokens。
- 两次决策峰值请求分别携带 31/13 和 31/24 条状态快照/历史参考。两类内容在最终 Checkpoint 的消息正文字符中合计约占 76.5% 和 69.3%。该比例包含有用内容，计算口径为字符数。
- 隔离 Python 定向回归 39 项通过。Pi Worker 的上下文与历史用例在隔离库通过 6 项。真实历史库只读验证了诊断字段、压缩归档和交付回执。上下文缩减和实际模型效果暂无改后验收数据。

## 2026-11-28 请求上下文与压缩连续性修复

- 当前状态和历史参考改为请求尾部的临时视图。旧 Checkpoint 中已保存的宿主投影在请求边界过滤，真实模型、用户、工具及事件消息保持原身份和顺序。新响应只提交模型消息，宿主投影留在请求工件清单。
- 压缩在有效历史视图上计算预算和选择完整轮次，原始被移除消息仍进入不可变归档。摘要首块接续已有工作摘要并获得当前焦点，当前状态重新展示未决问题及完整摘要、历史来源的 Artifact 入口。事件交付 ID 与回执继续使用现有 Checkpoint 语义。
- 固定 60 轮工具消息重放的尾次估算输入为 154,814 → 8,219 tokens，状态/历史参考共 120 → 2 条，新写入 Checkpoint 的宿主投影 120 → 0。以上为离线估算。旧线程首次过滤时会改变相应缓存前缀，后续固定提示、工具声明和真实历史前缀保持稳定，真实供应商用量与缓存收益待测。
- 完整 Python 本地回归 1,411 passed、2 skipped、6 deselected。两项跳过为 Windows 符号链接权限，六项排除为真实模型或真实 Executor 实验。Worker 上下文/历史隔离回归 6 passed。Pyright、有效源码范围 Ruff、编码、Worker TypeScript/构建、Web TypeScript/Vite 构建通过。全仓 Ruff 仍有 26,283 项既有问题。
- 原桌面入口在隔离数据库和凭据目录下实际启动 API 控制台并正常退出。Kali 的 27 个已安装 Python 文件与本机哈希一致，身份及能力核对通过，现有实例保留。前端接口和页面已经兼容此次请求上下文修改。
- [完整修复及验证记录](../reports/context-continuity-20261128/implementation.md)包含历史口径、重放对比、恢复与事件验证、复杂度审查及限制。真实模型摘要质量和真实任务效果仍待用户实测。


## 2026-11-28 自主协作查询与任务台

已增加有界候选发现分页、逐条交付时间、宿主及活跃内联归属，原目标满足程度保留 unknown。修复内联 report_finding 输出引用与后端归属校验。原工作台更名任务台，合并直接委派和持久工作，保留活跃项、历史分页及正确的内联展示。

正式隔离 Runner.serve + bailian/deepseek-v4.1-flash-1017 + 真实 Pi/A2A/Kali 两个 Mission 完成。Main 22 次真实调用，Worker 38 次登记尝试，其中一次取消的用量未知。四条候选发现均交付，独立及内联各完成一项，另两项取消尝试保留。内联两份输出来源及哈希均通过复核。最终 Python 冻结回归 1410 passed、3 skipped、6 deselected；Web 82 passed；Worker 原生隔离数据库 71 passed、1 skipped。全仓 Ruff 历史问题仍未清理。桌面入口隔离 smoke 和 Kali 27 文件哈希一致性检查通过，日常暂停与恢复中任务保持原状态。

详细范围、失败夹具、用量和证据见 [交付验收](../reports/collaboration-20261128/acceptance.md)。上下文投影、缓存及压缩实现本轮未编辑，长期任务质量提升仍待扩大样本验证。

## 2026-11-28 Work Item 原子内联创建

Worker 的既有 work_item 工具新增可选 start_inline=true，在同一事务中创建并绑定当前有效宿主的内联 Attempt。默认创建的独立调度保持原样，旧请求摘要不变；失败共同回滚，重放不会重开已切走或已完成工作。另封堵过期 Claim 下仍有未结算独立 Attempt 的内联接管，并通过真实 PostgreSQL 屏障复现、修复 Mission 收尾与内联通道的宿主/Mission 锁倒置。没有新增表、迁移、状态机或强制模型流程，前端和冻结上下文实现未编辑。

最终隔离 Python 全套 1414 passed、3 skipped、6 deselected；锁顺序修正后定向 31 passed、1 dedicated Executor skip；真实 Node/A2A/Kali 另测 2 passed。Worker 原生隔离 PostgreSQL 72 passed、1 专用 DDL 故障注入跳过；Web 82 passed，类型检查与构建通过。Pyright、有效源码 Ruff、编码检查通过；全仓 Ruff 仍有 26283 项既有问题。

本轮实际 Main 39 次、Worker 62 次真实模型登记调用，使用既有 bailian/deepseek-v4.1-flash-1017 绑定。五个新 Mission 中四个完成；首轮一个在 Worker 完成后因供应商 data_inspection_failed 停留 waiting_user，未重试或恢复。六项持久工作全部完成且各一个 Attempt；六条被接受的候选发现全部交付。最终锁顺序版本另行完整能力链路复验通过，保留一次模型引用宿主工件未回读而被拒绝、随后回读成功的真实记录，不混同自然选择与受控能力测试。

桌面入口最终版本隔离 smoke 通过，日常运行记录保持；Kali 27 文件安装哈希与本机一致，原 boot_id 保持。完整时序、修改范围、失败尝试、调用/Token/缓存统计及可核对证据见 [本轮实施验收](../reports/inline-create-20261128/acceptance.md)。

## 2026-11-29 Work Item 一致性修复与阶段冻结

修复 cancelled 项被 release 重新入队、旧 finish 回执清除另一活跃绑定、内联取消提前终态及宿主撤销后的旧请求写入。Work Item 回调限定现有 step 阶段，写入时复用持锁授权检查。相关路径统一 Session → Mission 取锁前缀，修复三组已复现的锁倒置，并补上直接取消持锁后对已完成 Attempt 的复核。没有新增表、状态、调度器或重试规则。

完整隔离回归 1424 passed、3 skipped、6 deselected。最终 PostgreSQL 专项 16 passed，包括全套收集后补充的正常释放与非法阶段两项。Worker 原生 72 passed、1 专用 DDL 测试跳过，Web 82 passed，真实 Node/A2A/Kali 2 passed。Pyright、有效源码 Ruff、编码、类型检查和构建通过。全仓 Ruff 的 26283 项既有问题保留。

两轮受控真实模型共 Main 24 次、Worker 38 次，两个 Mission 完成，四个持久工作各一次 Attempt 并完成。三条被接受的候选发现全部交付，最终内联输出的哈希及执行来源核验通过。最终版本保留一次模型引用证据被拒绝、随后读取并成功上报的记录。桌面入口隔离验收通过，日常数据记录及 Kali 启动实例保持。

建议阶段性冻结 Work Item 基础机制，进入真实任务能力评估。详细复现、锁序边界、失败记录、用量及测试命令见 [一致性修复交付](../reports/consistency-20261128/acceptance.md)。
