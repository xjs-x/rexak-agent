# TPCTF P0 修复交付

日期：2026-11-19。已按顺序实施四项局部修复；**本机代码与隔离验收完成；用户明确授权后，VPS 已于 13:21:56 安全切换新版。第 1、3 项仍为部分解决，不能宣称整场无人值守已经可用。**

未修改 Main/Worker System Prompt、攻击决策或委派策略；未调整模型供应商、额度及模型配置；未新增攻击工具、调用真实模型、重跑历史赛事任务或提交 Git。保留原工作区改动、生产数据库和 Artifact。

| 项目 | 原因及修改位置 | 修复状态与关键验收 | VPS 部署 | 剩余风险 |
|---|---|---|---|---|
| 1. 未知副作用与重启恢复 | `runtime/recovery.py::decide_recovering_runs` 原先只内连接 Job，遗漏没有 Job 的 MCP 未决操作。改为外连接，识别 accepted/running/unknown 的无 Job 操作，保留状态与操作 ID 证据，仅阻断其所属 Run。 | **部分解决**：修复恢复漏检，未伪造终态或重放操作。先运行恢复专项 3 项通过，覆盖干净 Run 继续、未知 Job 保留、未知 MCP 操作与独立 Run 隔离。新增双 Run 用例证明未知操作仍 unknown、所属 Run recovering，独立 Run queued。受影响恢复模块随后纳入 67 项回归通过。 | **已部署，新进程已启动** | 已有 Executor 回执查询、CTFy 已解实例关闭状态核对继续保留。任意 MCP 未知写操作尚无通用平台结算器；没有可验证的步骤依赖关系，不能安全放行同一 Run 中任意后续副作用。未修改 Checkpoint 来跳过悬空工具，也未把所属 Run 强制 completed。 |
| 2. MCP 附件交接 | 从 `C:/Users/HP/.codex/worktrees/ctfy-attachment-handoff/rexak-agent` 复用 `domain/ctfy_attachments.py` 和已有测试；选择性合入 `tools/ctfy.py`，保留当前自动收尾逻辑。成功下载后严格解码，校验名称/长度/可选 SHA，写 CAS 与同 Session 的 AttachmentRow，再由既有 materialize_attachment/attachment_ids 交付。下载正文不再进入工具 content_preview。 | **本机已修复**。首轮附件定向 12 项通过；新增工具入口成功/导入失败边界 2 项通过，失败仍保留平台 succeeded 回执、不重下载。合成 XML 80,013 字节，经 MCP JSON→Artifact→Attachment→Main/Worker 输入文件传输，保存/读回/传递 SHA 一致；跨 Session 拒绝、重复导入、交付回执丢失只核对不重传均覆盖。另在本机实际 Kali 内以临时 Ledger/目录验证既有交付 API，原字节和幂等通过。 | **已部署，新版 ctfy.py 与附件适配已启用** | 仅自动导入新下载结果，不自动把历史任意 Artifact 变成附件。存储/配额/解码错误会明确报告；失败时没有已交付文件的保证。未执行 AUTHORED-CDB35578。 |
| 3. 长期 running 与等待隔离 | `runtime/runner.py::_serve_sessions` 原先在接纳其他 Run 前同步等待 execution_cycle/probe_and_wake。将原核对块提取为 `_probe_waiting_runs`，作为单个后台任务执行；禁止重叠轮询，异常记录，关闭时取消并等待清理。 | **部分解决**：慢查询不再占住其他会话的 Run 接纳；不新增执行时间上限，不因时长判定 Job 失败。3 个 Mock 用例覆盖正常、查询异常、持续不返回三种情况，独立 Run 均可调度且无重叠/遗留轮询。补充 4 个既有 Job 用例通过：正常 running 保持等待、真实终态唤醒、unknown 不误唤醒、Executor 失联不调用模型。 | **已部署，新进程已启动** | 同一 Run 已明确等待的无响应任务仍可阻塞该 Run；未自动取消正常长任务，也未改模型的任务选择。后台轮询仍依赖现有单次连接/请求超时，慢核对会延迟其他等待任务的状态同步。未新增 Worker 自动重派或固定解题超时。 |
| 4. Pi Worker 上下文预算 | 复用已有 `worker/src/pi-runtime.ts` 修复：去掉请求预算对 `HISTORY_LIMIT=96*1024` 的错误取最小值；保留 `history.ts` 的存档限制。请求窗口仍由当前绑定 context_window 减 max_tokens，再保留既有安全余量。 | **本机已修复并构建**。Pi SDK 为锁定的 pi-agent-core/pi-ai 1.5.0；使用官方 Agent 的 transformContext，不存在本项目自动压缩链路。图上下文测试 5 项通过，其中 327,539 字节历史在合成 1M 窗口下可用，1,800,000 字节真实估算超预算被拒绝。模型传输/历史/共享配置兼容测试 16 项通过、1 项数据库历史测试跳过。 | **已部署，新版 dist 与 Worker 新进程已核对** | 历史错误是项目内部存档阈值误用于请求窗口，不能据此认定模型窗口耗尽。窗口估算仍非厂商精确 tokenizer；真正超窗会明确失败，没有新建压缩或自动恢复功能。没有更改请求 max_tokens，更没有将其设为厂商最大输出值；厂商实际窗口未通过真实模型重新验证。 |

## 关键证据与验证边界

- 合成 XML SHA-256：`3d922bc42309c156b4a1afae54cb04c43a21e99bebe94b56f936b6f8d803c541`，80,013 字节。本机 Kali 测试使用临时 Ledger、随机隔离会话目录和进程内 ASGI；没有网络请求、赛事数据库访问或题目代码执行。复用脚本输出中固定的 `network=none` 不能解释为本次容器被断网：本次在现有 Kali 容器内执行，未改其网络。
- Python 受影响模块回归：`test_recovery_order`、`test_ctfy_cleanup`、`test_ctfy_mcp`、`test_attachment_materialization`、`test_runner_probe_isolation` 合计 **67 passed**。随后 XML 哈希断言与 Job 等待边界定向 **5 passed**；新增 MCP 工具入口正常/失败 **2 passed**。批次有重叠，不累加成独立覆盖总数。
- 修改路径 Ruff 通过；Pyright 全树通过；UTF-8 无 BOM 编码检查通过。Worker 构建/类型检查、Web 构建通过。未变更依赖及锁文件，复用已安装环境，没有为测试下载额外服务或执行全量回归。
- 原 `start-workbench.cmd --api-only --no-recover --no-browser --smoke-seconds 2` 成功，数据库、SSH、Executor、Worker/A2A 检查通过，控制台正常启动；仅烟测进程随后退出，没有启动历史 Runner。
- Windows Kali 与 VPS Kali 各 27 个已安装 Executor Python 文件与本机逐个 SHA-256 相同；VPS Executor 身份 `kali-docker-01`、boot_id `38-65ffa236e0ea`、协议 1。Executor 源码未改，保留现有进程。

## VPS 部署结果

首次部署曾被自动审批以 blocked by policy 拒绝，未执行。用户随后明确授权使用已有凭证上传，本次重试成功。

部署前连续三次核对 active_counts=[0,0,0]：没有非终态 Run、活动 Worker 或未决 Job。先上传六个文件至独立暂存目录，停止接收新任务后再检查，保留原文件备份，完成替换并启动 API/Runner/Worker。没有数据库迁移、数据覆盖、凭据或模型配置修改，也没有启动赛事任务。

- 暂存及备份根目录：`/var/lib/rexak-workbench/validation/tpctf-p0-20261119T132114`，旧文件位于其 `backup/` 子目录；新增附件适配原先不存在。
- API / Runner / Worker 均 active，实际新进程启动时间 **2026-11-19 13:21:56 +08:00**，PID 分别为 **276333 / 276334 / 276332**。
- `/health`、`/console/` 均 HTTP 200；已部署附件解码器对 80,013 字节合成 XML 的字节与 SHA-256 核验通过。未在生产数据库重复进行文件导入实验。
- 六个部署文件的远端 SHA-256 均与本机上传前值一致：

| 文件 | SHA-256 |
|---|---|
| `src/agent_workbench/runtime/recovery.py` | `b6d10ddb0cd4406c86738211beed8eda6be3a5fade536e32127c01f8f9cc7931` |
| `src/agent_workbench/runtime/runner.py` | `0ee22b269e3ed673fbc92ae4ec5be1539b24df49f29b65b31b2aa638b8f0b856` |
| `src/agent_workbench/tools/ctfy.py` | `283e2ac9c44bff29c3291019a93529eaa900c9516c0e987249b007705aef8f22` |
| `src/agent_workbench/domain/ctfy_attachments.py` | `472f0dec34de0aded8ebf07e4fd87753708894b4aea177b2465a66df738de906` |
| `worker/src/pi-runtime.ts` | `fd18c36b464f91798b8d85eabdcdd63ea4ac12ed2dfe1f7c89deca7e9bd39ed8` |
| `worker/dist/pi-runtime.js` | `ea366dac6ce16d726941f9c7c98f9431f65a47d75586e2b1ac0ba4a743cbaf47` |

切换后 Run 仍为 completed=1、failed=2，Worker 仍仅 TASK_STATE_FAILED=1，没有新增任务或修改历史终态。Executor 身份和 boot_id 保持原值，执行端进程未重启。生产数据库、Artifact、配置和凭据均保留；没有 Git 提交。

当前交付不包含赛事定时唤醒，也不宣称同一 Run 已具备未知步骤依赖隔离、长期任务自动换题或 Worker 原地恢复。上述未解决边界如实保留。
