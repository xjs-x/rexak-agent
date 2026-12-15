# TPCTF 实例容量阻塞 P0 修复

2026-11-19，北京时间。依据 `AGENTS.md` 和既有容量审计实施局部修复。**本地隔离验收通过，VPS 已部署。** 未调用真实模型、执行赛题、提交答案或创建/停止平台实例；未修改历史 Run，未提交 Git。

## 修改与行为

| 文件 / 函数 | 本轮修改 |
|---|---|
| `src/agent_workbench/tools/ctfy_inventory.py`：`inventory`、`competition_id`、`latest_inventory`、`start_blocker` | 复用原 `tool_operations` 的创建、查询及关闭记录，与列表、逐 UUID GET 交叉核对；没有新库存表或第二套实例管理器。 |
| `src/agent_workbench/tools/ctfy.py`：`ctfy_call_tool` | 启动前核对库存；列表结果附带核对视图；记录真实错误诊断；区分库存只读请求与实际启动派发，避免取消只读核对被记为创建结果 unknown。 |
| `src/agent_workbench/execution/ctfy_mcp.py`：`error_diagnostic`、`CtfyMcpError`、`_request`、`_decode` | 保存实际 HTTP 状态、结构化错误码、Request ID、重试提示及 RPC 错误码；白名单、长度限制、令牌脱敏；不把通用限流文字猜成 429。 |
| `src/agent_workbench/agent/middleware/working_context.py`：`abefore_model` | 将原操作台账中的最新库存观察装配给 Main，保留观察时间和矛盾说明，不新增可写记忆。 |
| `src/agent_workbench/contracts/models.py`：`RunSummaryRead`；`api/routes.py`：Session snapshot | 公开实际 `Run.config_snapshot.continuous_competition`，供创建后核对。复用已有创建 API。 |
| `web/src/console/{ChatView,useWorkbench,Attachments,Workbench}.tsx/ts`、`web/src/api/client.ts`、`web/src/console.css` | 默认关闭的持续比赛选项、真实比赛 ID 校验、普通/附件草稿发送路径传参、活动 Run 禁止切换、任务详情显示落库标记；同步 OpenAPI 类型及构建产物。 |

### 库存与容量阻塞

- 按 **instance_id** 保留独立身份，同题多个实例不合并；保留 competition/team/challenge、创建来源 Run/Session/操作及最近精确确认时间。跨 Session 仅读取同一所有者的台账，平台结果还需核对本队身份。未知归属不伪造。
- 空列表不会抹去已知 UUID；精确查询仍 ready 时记录 `list_missing_live_instance`，并计入占用。404 记录 absent；查询失败保留历史观察、标为本次未核实，不虚构 stopped/closed。列表身份非法、状态无法识别、身份矛盾、扫描不完整均保留 unknown。
- `starting/ready/stopping` 均占容量。已确认满额返回 `known_team_capacity_full`，`start_dispatched=false`；同题已有有效实例返回核对阻塞。更换调用 ID、TTL 不会绕过。
- 平台明确返回 `team_capacity_exceeded` 后，库存指纹与容量上限未变化时，后续创建返回 `platform_capacity_rejection_unchanged_inventory`。平台说满但库存不足时明确记录矛盾，不把计数伪造成满额，也不继续盲目创建。
- 同 Run 未知操作、相关比赛或实例上跨 Run 未决生命周期操作均阻断启动，包括旧关闭台账没有 competition_id、但实例 UUID 可关联的情况。原操作身份及 unknown 语义保留。
- 库存仅执行查询；20 秒总核对边界，至多 32 个 UUID、129 条候选台账和一页列表；超界明确 unknown。未变化观察最多复用 30 秒，持久化的新创建/关闭证据使缓存失效。工具及 WorkingContext 展示至多 8 项，完整有界视图留在原操作记录。

### 释放安全与持续模式

现有 Worker 的授权/交接资料、通用命令和共享 VPN 不能可靠证明每个 Worker/Job 仅使用某个实例。因此**没有缩小 `ctfy_cleanup.cleanup_blocker` 的 Run 级检查**：活动 Worker、未决 Job/副作用仍 deferred；跨 Run 使用同 UUID 仍阻断。无依赖时复用 `close_instance` 的稳定身份、单次停止和后续 GET 核对；stopping 保持 pending，unknown 不重复 DELETE。没有自动关闭历史实例，也没有增加第二套关闭机制。

用户在新任务/新阶段明确勾选“持续比赛模式”，填写平台真实 competition_id，实际请求携带 `continuous_competition: {competition_id: "实际ID"}`；普通任务不携带。附件草稿只在发送创建 Run 时启用。任务详情从服务端 snapshot 显示落库标记；活动普通 Run 不能中途转换。未改 `continuous.py`、Runner 主循环、Main/Worker System Prompt。

## 定向验证

- 新增 **11 个 Python 用例**：库存 9、MCP 诊断 2；新增 **3 个前端用例**；扩充已有 API 用例核对 snapshot 与数据库一致，调整既有工具单测的启动前核对 Mock。
- Windows：核心首批 **74 passed**，最终库存边界 **9 passed**（去重核心 **77**）；附件解码补充组 **53 passed**，其中 MCP 40 项与核心重叠，合计 **90 个不同 Python 用例**通过。前端 **13 passed**。
- VPS：同一核心首批 **74 passed**，最终库存 **9 passed**，分批去重 **77 项**通过。均为 Mock 平台/模型、随机隔离 PostgreSQL 数据库，夹具负责创建并清理；未运行历史 Run。
- 覆盖：空列表/精确 ready、同题多实例、历史来源、容量满及换调用身份、平台实际错误与缺失字段、查询失败保留历史、非法状态/身份、历史 unknown 关闭、活动 Worker/Job 拒绝关闭、无依赖幂等关闭及 stopping、持续模式序列化/新任务/附件草稿/API 落库。
- 修改路径 Ruff、全树 Pyright、855 文件编码检查、冻结依赖核对、OpenAPI 生成、前端类型检查与构建通过。原 `start-workbench.cmd --api-only --no-recover --no-browser --smoke-seconds 2` 烟测通过。构建仅有既存大包体积提示。

## VPS 部署与保全

18:18 起只读刷新；18:33 再确认无活动 Run/Worker。切换时先检查，再冻结 API 新任务入口，复核后才停止 Runner。最终切换 **18:43:41–52**，Run、Worker request、委派、控制端 Job、Executor Job/终端的活动计数均为 0。

最终 API/Runner **18:43:43** 启动，PID **518542 / 518543**；Worker 保持 **328362** 原进程。**18:44:31** 验收 `/health`、`/console/` 均 200，在线 API 标记和新前端资源已加载，认证 A2A 握手通过，**24 个交付文件 SHA-256 一致**。

切换前后及隔离测试后，**7 个 Run、10 个 Worker request/task、3360 个 Artifact、4208 个 Checkpoint** 的所选状态/身份记录指纹一致；没有迁移生产库或更改历史终态。Kali 保持 **16:03:53** 启动的既有容器；身份 `kali-docker-01`、boot_id `38-a2340fe8c162`、协议 1、trusted、command_available=true。本机/VPS 各 **27 个 Executor Python 文件**与源码一致，未更新或重启 Executor。

备份、逐文件哈希、验收及隔离测试证据：VPS `/var/lib/rexak-workbench/validation/tpctf-capacity-20261119T1844/{backup,new,manifest.json,deployed.json,acceptance.json,isolated-tests.txt}`；首批 74 项结果保存在相邻 `tpctf-capacity-20261119T1840/isolated-tests.txt`。

## 尚存边界

平台空列表缺陷本身未修复；既无台账 UUID、又不在平台列表中的实例无法凭空发现。平台明确拒绝容量但库存仍缺失时，需要提供精确 UUID/核对库存，不能靠自动重试恢复。实例级依赖隔离仍无可靠证据，清理可能继续保守等待；新逻辑不会自动释放现存三个实例，也不保证模型主动选择释放或切题。旧普通 Run 保持原模式；**明天的新任务需要明确勾选持续比赛并填写正确比赛 ID**。真实平台与模型效果仍由后续授权测试验证。
