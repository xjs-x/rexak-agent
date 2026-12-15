# TPCTF 赛后专项功能清理实施报告

日期：2026-11-23（北京时间）。范围：Windows 本地 `C:\xjs\rexak-agent`、本地依赖/构建、PostgreSQL 与 Docker Kali。按用户最后补充要求，没有连接、检查或维护赛事 VPS，也不生成其维护计划。没有真实模型、赛事靶机、实例或 Flag 操作。

## 1. 交付结论

本地赛事功能清理及安全的本地验收已完成。CTFy MCP 客户端、平台工具/实例管理、持续比赛生命周期、赛事 VPN/Broker、专用 Skill 和启动入口均已退出当前实现。统一 Ultra、官方 create_agent、Pi/A2A、Kali Executor、双图、证据与通用恢复保留。没有创建替代 MCP 框架或第二套 Agent 循环。

相对清理前的 `20261123-203350` 源码快照：**删除 32 个文件、修改 48 个文件、新增 6 个文件**；其中 Python/TypeScript 生产代码文件删除 12 个、修改 28 个，测试代码删除 11 个、修改 8 个、新增 4 个。其余为配置、部署、文档和生成协议。完整逐文件清单及计数基准见 [source-changes.json](tpctf-cleanup-validation/source-changes.json)。本报告、验证结果文件、历史审计标注、私有 `.env` 和忽略的构建产物不混入上述源码计数。

未发现本次引入的 P0/P1 回归。**全仓 Ruff 尚未通过**，详见第 5 节；不能将产品范围检查通过描述为全部仓库零问题。真实模型/靶场效果不属于本轮证据。

## 2. 实际删除与共享修改

### 删除

- 平台执行/工具：`execution/ctfy_mcp.py`、`execution/ctfy_vpn.py`、`tools/ctfy.py`、`tools/ctfy_inventory.py`、`tools/ctfy_cleanup.py`、`domain/ctfy_attachments.py`、`runtime/continuous.py`。移除 CtfyMcpClient、认证/会话、发现/调用/库存入口、实例容量/TTL/收尾、平台附件转换、continuous END/周期唤醒/持久响应接续。
- 网络/专用部署：`compose.ctfy-vpn.yaml`、`deploy/kali/vpn.py`、Linux `compose.vpn.yaml`、`vpn_broker.py`、`rexak-vpn.socket`、`rexak-vpn@.service`、`configure_gateway.py`、`skills/tpctf-answering/SKILL.md`。删除绑定旧临时环境且要求数据库没有 Run 的 `deploy/linux/backup_drill.py`；通用备份 CLI 与 `scripts/backup_restore_drill.py` 保留。
- 使用入口：`scripts/check_ctfy_mcp.py`、`scripts/open_tpctf_console.ps1`、`open-tpctf-console.cmd`、`docs/ctfy-mcp.md`、`docs/ctfy-vpn.md`。
- 删除 9 个纯赛事 Python 测试文件及 2 个纯赛事前端测试文件；通用断言按第 4 节保留/迁移。

### 共享代码的精准修改

| 范围 | 实际处理与保留边界 |
|---|---|
| ToolSelection / registry / Settings / `.env.example` | 删除赛事配置、分支和注册；保留 ToolDispatch、OperationRegistry、HTTP/A2A、Executor 与附件工具 |
| Runner / commands / CommandGuard | 删除赛事接续、专用命令补投和周期状态处理；保留自然 END、资源结算、控制优先级与 ExecutionDeliveryBatch 投递 |
| ResponseRecovery / invocation / recovery | 删除赛事 generation 和持久续跑；保留有限质量恢复、传输重连、524/Retry-After、逐物理调用记账、后台探针与无 Job unknown 保护 |
| run_state / API | 加最小退役配置拦截，覆盖创建、继续、领取、启动恢复、恢复决策和 Job 唤醒；不增加表或修改历史 Checkpoint |
| Prompt / WorkingContext | 去除实例容量和平台注入；Main Prompt 版本由 22 更新为 23，原文本保存在清理前快照；通用 CTF、安全、证据、Worker、双图语义保留 |
| API / Web | 去除 Session/Message/RunSummary/Snapshot 的赛事创建与状态投影、复选框/输入/专用状态/CSS；保留普通状态、暂停取消继续、模型/Skill/附件草稿 |
| OpenAPI / TypeScript | 实际运行 `scripts/export_openapi.py` 导出当前应用 Schema，再运行 `pnpm --dir web generate:api`，没有将手工编辑生成类型作为交付依据 |
| Kali Docker | 镜像不再安装赛事独占的 wireguard-tools/dnsmasq，不复制 VPN 模块；启动器不加载旧 VPN 文件或 overlay；保留 Web/Pwn、SSH、数据和 Host Key 卷 |
| Linux 模板 | 保留 Compose、systemd、bootstrap、日志轮转、存储探针；新安装显式指定卷名。修正 extends 后 Kali 构建上下文及凭据挂载路径，避免误指向 deploy/linux/data |
| 当前文档 | 更新 README、架构、状态、部署/Kali/Linux 指南与 decision 0029；两份审计报告标为清理前历史快照，不删除历史报告/迁移 |

本机 Windows 的 2222 落在系统保留端口段 2185–2284，原容器映射实际被拒绝。增加可配置的 `REXAK_KALI_SSH_PORT`，模板默认仍为 2222，本机私有 `.env` 选择 **22222**。原桌面入口和真实 Host Key 不变；新端口使用独立 `known_hosts-22222`，先与原 Host Key 核对，原 `known_hosts` 字节保持不变。没有停止 Windows 网络服务、解除系统保留或放宽主机校验。

构建期间默认 Kali 下载长时间停滞、基础层 HTTPS 镜像因缺少初始证书失败、默认 PyPI 大文件下载中断；最后通过显式 Kali 镜像参数及新增的构建参数 `PYPI_INDEX_URL` 完成重建。Python 默认源仍为 PyPI；本轮使用 HTTPS 清华镜像，固定版本、requirements 哈希、apt 签名和 TLS 校验均保留。

## 3. 历史兼容与数据边界

- 旧 `continuous_competition`、`continuous_end`、`continuous_response_recovery` 只作为**退役识别键**保留，不再有对应执行机制。
- 旧赛事 Run 不自动领取、不因过期租约改为 recovering、不自动 requeue、不被 Job 唤醒；API 恢复/续聊返回明确退役诊断。即使旧 Run 已 completed/failed/cancelled，也禁止在同 Session 新建阶段继续其 Checkpoint；普通新任务使用新 Ultra 聊天。
- 显式暂停/取消的安全结算通路保留；未自动改写历史完成结果、Checkpoint、ToolMessage 或 Operation 回执，没有重放旧 CTFy 调用。
- 新 Session 请求由严格 Schema 拒绝赛事参数；Message 请求显式拒绝退役键，即使值为 null 也不静默接受。
- 历史 `source=ctfy_mcp` 的 Attachment 与 Artifact 仍沿通用 CAS/API 读取；定向测试核对字节、来源和证据预览，没有伪造为 user_upload。历史 Skill/Run/迁移与来源资料保留。
- 日常库 Run 状态总数在维护前后完全一致：completed 174、paused 25、recovering 4、failed 9、cancelled 16。未启动日常 Runner。
- 日常 Kali Ledger 保留 3 条历史 unknown；这不等于有 3 个活跃进程，也不能当作已完成。原验收脚本的“必须空闲”检查因此拒绝在日常 Ledger 上执行，本轮完整工具验收改用**同镜像、独立凭据、空 tmpfs、独立端口的临时容器**，未绕过该检查或改写历史状态。

## 4. 迁移和保留的通用测试

- Worker 诊断实际入库迁入 `test_worker_diagnostic_persistence.py`，调用真实 Node 测试并明确断言没有因缺少数据库跳过。
- `test_retired_runs.py` / `test_retired_run_policy.py` 覆盖无赛事配置装配、工具 manifest、历史 Run 调度/恢复/直接领取/Job 唤醒、终态 Session 禁续阶段和 API 拒绝。
- `test_attachment_materialization.py` 保留 Main/Worker 文件交付、丢回执幂等、归属边界，并补历史平台来源读取。
- `test_recovery_order.py` 与 resume 测试以 `synthetic_control_effect` 表达通用副作用，保留无 Job unknown 不重放且不阻塞独立 Run 的断言。
- 保留 Runner 后台探针隔离、模型传输重连、有限 ResponseRecovery、checkpoint/资源结算、暂停取消恢复、可靠执行事件重投、A2A/report_finding/Worker 大上下文与模型绑定检查。
- Kali 测试覆盖凭据不覆盖、Host Key 变化拒绝、旧 VPN profile 不影响启动、端口配置合法性以及新端口保留旧 Host Key 固定记录。
- 扩展 Executor 回归发现旧 TLS 测试期待 failed，与 decision 0015 和未改动的生产实现不符。只将断言更新为 unknown/tls_certificate_error；证书校验错误、无成功工件、单次 TLS 选项、跨身份隔离仍全部验证，没有将传输未知改为成功或确定未执行。

## 5. 实际验证结果

各组存在重叠，**数量不相加**。集成测试使用随机专用 PostgreSQL 与临时数据根；真实模型/执行岛标记显式排除。完整日志位于本地忽略目录 `.workbench/cleanup-*.log`，没有把凭据或数据备份放进公开补丁。

| 检查 | 真实结果 |
|---|---|
| `uv sync --frozen --all-packages --group dev` | 通过，锁文件未改 |
| Python unit + integration + recovery 首轮 | 1388 passed / 3 skipped / 3 deselected |
| Python 最终全套 | **1399 passed / 3 skipped / 3 deselected**，737.61 秒；包含普通自然 END、Worker/A2A、恢复/执行/证据等回归 |
| 最后生命周期/兼容专项 | 32 passed；端口及 Linux/Kali 启动增量专项另 9 passed，均不与全套数量累加 |
| Ruff 产品范围 | `src executor/src executor/tests tests scripts deploy` 通过 |
| `uv run ruff check .` | **未通过：26252 项**，主要在 `_ctf`、ctf_firewall_rrrr22、.ctf-crypto1、历史 work/reports/experiments 等非本轮产品目录；未批量修复/删除用户研究资料 |
| Pyright | 528 个文件，0 error / 0 warning |
| UTF-8/BOM | 默认范围 845 文件通过，deploy 8 文件另查通过；最终报告/改动文件另作显式 UTF-8 检查 |
| Pi Worker | npm ci、类型检查、构建通过；完整隔离数据库测试 **66 passed / 0 skipped** |
| Web | 冻结依赖、真实 OpenAPI 导出/类型生成、TS 检查、生产构建通过；**12 文件 / 73 测试通过**；Vite 仅有大 chunk 提示 |
| Executor Windows 扩展套件 | **68 passed / 60 skipped**；跳过为 Linux 专属语义或未启动的本地 fixture，并非通过 |
| Compose | Windows 原组合配置有效；Linux 静态配置通过，测试副本仅去掉本机不存在的 Linux env_file 并解析绝对路径，没有启动 Linux 服务 |
| Docker 镜像 | 当前 Dockerfile 实际构建成功；新本地镜像 `sha256:2c6e76e3afffb950845710712c7f01bc0b683b713dbfa05256556ad1e859ce96` |
| 日常 Kali | 新容器 healthy；27 个已安装 Executor Python 文件逐一与本机 SHA-256 相同；真实身份为 kali-docker-01，Host Key/原 known_hosts 保留 |
| 隔离 Kali 工具验收 | 13 项结果通过：SSH/HTTP、源码哈希、shell/Python、Web/Pwn、GDB 子进程调试、并发目录隔离、上传/读回、HTTP/工件下载、进程取消、PTY、Chromium、Worker 执行通道 |
| 原桌面入口 | `Rexak Agent.lnk` 仍指向本仓库 start-workbench.cmd；实际以 `--api-only --no-recover --no-browser --smoke-seconds 15` 启动 API/控制台及 Worker，数据库/SSH/Executor/A2A 检查通过，再正常退出，无模型/Runner 调度 |

Python 的 3 项跳过：可选 TSecBench SDK 未安装 1 项、Windows 符号链接额外权限 2 项；3 项 real_model/real_executor 测试按要求排除。TSecBench 本身未删除。

Worker 数据库套件初次配置缺少迁移，随后还暴露跨测试并行恢复会互相抢占执行状态；最终使用**两个已迁移的独占临时库、串行测试文件**完成 66 项。未为通过这些测试修改 Worker 生产行为。

## 6. 快照、保护与恢复方法

均位于被 Git 忽略的本地目录，不提交或公开上传：

1. 清理前源码：`C:\xjs\rexak-agent\.workbench\cleanup-backups\20261123-203350`。原 tracked patch、Git 状态/index、956 个源码文件及 SHA-256 全部复核通过；私有 `.env` 独立保存于 private-config。
2. 本轮续接源码：`C:\xjs\rexak-agent\.workbench\cleanup-backups\20261123-210519-continuation`。862 个源码/构建文件逐项复制并校验，保存续接时 patch、状态、HEAD/index；后续修改的 Executor TLS 测试额外保存原件及哈希。
3. 原本地数据快照：31,232 个已列入 data-manifest 的文件重新逐项校验，**全部匹配**，包含 31,193 个工件目录文件及可读的本地配置/密钥文件。早先因 ACL 不能读取的 `data/kali-docker/ctfy`、`integration-pytest` 未宣称备份成功，保留原地、不修改 ACL、不删除。原零散历史备份仍留原地，不冒充完整新备份。
4. 本轮补充：日常 PostgreSQL 自定义格式 dump **1,135,341,628 字节**（pg_restore --list 可读，379 行归档目录）；Kali 数据卷 tar **28,332,032 字节**；Host Key 卷 tar **3,584 字节**，均记录 SHA-256。未执行向日常库恢复或全量灾难恢复演练。
5. 原镜像保留为 `rexak-kali-executor:pre-cleanup-20261123`。新镜像/容器替换没有换卷、Owner 或 Host Key。

源码回滚时先核对当前文件和新改动，按 source-changes 清单从对应 source 快照恢复拟回滚文件，并按该快照哈希复核；不要整树覆盖后续工作。新增文件须单独确认后处理。恢复相应的原 Web/Worker 构建产物，核对活动工作后再加载进程。不能用 git reset/clean 代替快照恢复。

数据库、CAS、Ledger、私钥和卷归档是受限备份；需要恢复演练时使用新建的隔离库/数据根/卷，禁止覆盖日常数据。源码回滚不要求回滚数据库，也不自动恢复赛事网络。原 Windows 端口保留仍存在，回退启动器前应单独评估端口可用性。

Git 始终为 `master` / `94bd7317210ebeb62276554e7d2cafb268adaee2`，没有 commit、push、reset、clean 或 staging；保存的 index 条目与当前语义一致（Git 自身可能刷新 stat 缓存，不能以 index 文件字节不同判定被暂存）。原有非赛事未提交改动保留，尤其 Worker/模型重连、共享图与执行可靠性工作没有回退。配置差异验证确认保留键的值全部不变，仅删除 3 个旧 CTFy 配置键并增加本机端口选择。

## 7. 剩余引用、运行态与限制

- 有效源码中没有 CTFy 客户端、平台注册/调用、赛事 VPN 自动加载或持续比赛执行分支。生产源码只在 run_state 保留 3 个旧键供拒绝执行；兼容测试含历史 source/配置样本。这些引用是刻意保留的安全识别，不能要求删除到零字符串。
- 历史 reports、决策、旧数据、解题/研究目录和忽略的旧 pyc/快照可能含赛事词；不作为当前入口，不批量删除。当前 `.env` 不再启用平台配置；本地私有旧 VPN 文件即使存在也不会被启动器挂载或加载。
- 已重建 Web/Worker 产物，生成 OpenAPI/TS 类型；不以源码变化或 Git HEAD 代替进程加载证据。
- 完成时 API/Worker 烟测进程已退出，没有启动日常 Runner；日常 PostgreSQL 与 Kali 保持 healthy。临时验收容器已停止并自动移除，其数据使用 tmpfs，没有新增或清除用户数据卷。
- 未验证真实模型或真实靶场效果；Linux 完整部署与 Windows 跳过项不冒充通过。全仓历史 Ruff 问题及原有 unknown 记录继续保留，不属于本轮新增 P0/P1。
- 没有任何赛事 VPS 待办、SSH 修复或后续维护计划。本轮到本地交付停止，未提交/推送 Git。
