# TPCTF 赛前最终稳定性缺陷修复

2026-11-19 完成修复、隔离验收和 VPS 部署，2026-11-20 零时完成收尾核对。范围限于 F-01、F-03、相关测试与默认模型选择；保留原有未提交修改，未提交 Git。已阅读 AGENTS.md、最新赛前验收报告及两份持续模式报告。

**结论：F-01 的已确认 P0 已修复并部署；本轮范围内未发现剩余阻碍比赛启动的明确 P0。可以使用当前版本启动正式比赛，但持续故障熔断后仍需人工处理，不能保证外部模型/平台整场可用。** 未执行真实模型推理、真实赛题、Flag 提交或平台实例启停。

## 1. F-01 根因与实际闭环

原 ResponseRecovery 对空响应、截断和损坏响应耗尽恢复次数后抛出 `ModelResponseUnavailable`。Runner 通用异常路径直接提交 failed；已有自然 END 接续只消费 waiting_user 上的持久化意图，因此 failed Run 不会被自动唤醒。另一个必要处理点是原逻辑决策的恢复额度已经耗尽，单纯再次进入原模型节点仍会立即报错。

本次处理：

1. 异常携带稳定的 `logical_call_id`。仅持续比赛 Run 进入响应恢复调度；普通 Run 保持 failed 语义。
2. 在 Session/Run 锁内检查原 Run、owner、owner_generation、control_version、租约；将退避意图和 wake_at 写入已有 Run 配置，随后进入 waiting_user。没有新建 Run、Session、状态表或 Agent 循环。
3. 复用 `wake_continuous_runs` 的原命令队列。到期后再次检查用户控制、未决操作和执行资源，以稳定幂等键投递一次同 Run 接续命令。
4. 实际投递恢复命令时才推进恢复 generation；重试模型节点派生新的逻辑决策身份，保留旧物理调用、用量记录和原工具身份。使用原 PostgreSQL Checkpoint 继续，已完成工具不重派。
5. 连续无工具进展时最多安排三轮自动恢复，分别退避 **30、60、120 秒**；再次耗尽时保存 `response_recovery_circuit_open`，wake_at=null，明确等待人工处理。有效工具进展或显式控制版本变化才重置对应连续失败计数。单次 ResponseRecovery 本身仍受原恢复次数约束。

不完整 Tool Call 仍由现有响应质量检查拒绝，没有把不完整消息当成执行结果。暂停、取消和控制版本竞态在最终状态提交处再次保护；unknown 操作和未退出资源继续阻止自动投递。

**错误区别：** 本次新增自动恢复只处理 `ModelResponseUnavailable`。401/403、权限拒绝及配置错误不进入这条响应恢复循环；已有传输重连策略保持不变。缺失稳定决策身份时安全熔断，不尝试不明身份重放。持续熔断是可解释的人工等待，不能称为已经自动恢复。

## 2. F-03 赛事阶段处理

| 平台状态 | 最终行为 |
|---|---|
| running | 保留自然 END 冷却接续、无工具进展熔断和未决资源检查。 |
| past / ended / finished | 统一作为可信结束阶段；仍调用既有安全收尾，只有实例清理确认完成才允许 completed。stopping/unknown 不算关闭完成。 |
| upcoming | 要求平台返回含时区的 starts_at；持久化等待，每 30–300 秒只读复核平台，不调用模型。进入 running 且存在开放未完成题目后，经原命令队列继续同一 Run。 |
| 未知 phase / 暂时读取异常 | 不当成 running 或 completed；最多安排 30/60/120 秒的有界只读重查，持续失败后保存诊断并等待人工处理。 |
| 缺失或无效开始时间、明确不可重试平台错误 | 无盲目轮询；保存明确等待原因。平台 HTTP 400/401/403/404/405/422 不自动重试。 |

网络查询在数据库事务外执行；投递前重新锁定并核对原意图和控制版本。暂停/取消后即使在途只读查询返回，也不会重新排入 Run。重启后使用持久化意图恢复，重复巡检不重复投递。终止阶段重查使用新只读观察身份，避免复用旧 upcoming 观察。

安全关闭、库存、WorkingContext 和 unknown 幂等规则未修改。旧的 failed Run 或历史 wake_at=null 意图未自动迁移或重放。

## 3. 修改文件与入口

| 文件 | 本次修改 |
|---|---|
| `src/agent_workbench/agent/middleware/response_recovery.py` | `ModelResponseUnavailable`、`ResponseRecoveryMiddleware.awrap_model_call`：携带决策身份，按持久化 generation 区分恢复决策。 |
| `src/agent_workbench/runtime/continuous.py` | `schedule_response_recovery`、`poll_intent`、`observe`、`resolve_end`、`WaitingProbe/poll_waiting`：异常恢复意图、阶段映射和有界只读等待。 |
| `src/agent_workbench/runtime/commands.py` | `wake_continuous_runs`：平台轮询、同 Run 命令投递、恢复 generation 及终止阶段重新核对。 |
| `src/agent_workbench/runtime/runner.py` | 异常调用点、`_classify_exception`、`_finalize`：识别可恢复响应耗尽，保留原控制及终态语义。 |
| `tests/integration/test_continuous_stability.py` | 新增真实官方图与 PostgreSQL Checkpoint 下的 Mock 恢复、熔断、控制竞态及阶段定向测试。 |
| `tests/integration/test_continuous_competition.py` | 更新暂时平台失败预期；将既有安全收尾用例同时覆盖 ended/past。 |
| `tests/integration/test_ctfy_inventory.py` | 问题用例使用独立 owner，保留用例需要的同 owner 跨 Session 库存行为。 |
| `tests/integration/test_execution_delivery_recovery.py` | 为旧 SimpleNamespace 夹具补充真实接口所需 run_id。 |

库存用例在共享 owner/competition 下会读入前序用例数据；独立执行通过而组合失败。通知恢复用例是旧夹具缺少 run_id。两项均只修测试隔离/夹具，没有为测试改变正确生产行为。

## 4. 定向验收结果

使用本机隔离 PostgreSQL、Mock 模型和 Fake CTFy；未在 VPS 生产库执行测试或迁移，没有全量回归或压力测试。

最终同批命令：`.venv\Scripts\python.exe -m pytest -p no:cacheprovider`，路径为 `tests/integration/` 下的 `test_continuous_stability.py`、`test_continuous_competition.py`、`test_ctfy_inventory.py`、`test_execution_delivery_recovery.py`、`test_response_recovery.py`、`test_ctfy_instance_context.py`、`test_ctfy_cleanup.py`、`test_model_transport_reconnect.py`，以及 `tests/recovery/test_recovery_order.py`，追加 `-q`。

**110 passed，85.04 秒，0 failed。** 先前独立定向批次也已通过；批次重叠，不累计为额外覆盖。

| 关键要求 | 实际证据 |
|---|---|
| 响应耗尽后继续原 Run/Checkpoint | 官方 create_agent 先执行 fixture 工具 before，再遇空响应耗尽；保存等待后重建 Runner 和数据库 Checkpointer 连接，原消息及摘要保留，工具 after 实际执行。 |
| 不重复副作用、唤醒闭环 | 上述测试 before 只执行一次；命令只生成一条并由 CommandGuard 实际消费，再次巡检不重复投递。 |
| 重启持久性 | 上述测试使用新 Runner、新 PostgreSQL Checkpointer 连接恢复；不是仅断言 waiting_user。 |
| 重复失败熔断 | 三轮到期可投递，第四次 wake_at=null；普通 Run 响应异常和持续 Run 403 均维持失败、不获得自动恢复意图。 |
| 控制与不确定性 | pause、cancel、control_version、过期租约、unknown 操作分别阻断；平台 GET 过程中暂停也不排队。 |
| 截断、工具及恢复保护 | 既有 response_recovery、transport_reconnect、delivery_recovery、recovery_order 定向用例通过，覆盖不完整工具调用及恢复顺序。 |
| 自然 END 与平台阶段 | running 正常接续通过；past 复用安全关闭用例；upcoming 只读等待至 running、未知阶段和暂时异常不误完成且有界熔断。 |
| 两项旧失败 | 独立复核通过，最终 110 项组合再次通过。 |

其他检查：变更路径 Ruff 通过；Pyright 0 errors/0 warnings；`uv sync --frozen --all-packages --group dev --inexact` 完成；编码检查 859 个源码文件通过 UTF-8 无 BOM；前端 TypeScript 检查及 Vite 构建通过，保留已有大 chunk 提示。桌面原 `start-workbench.cmd` 的隔离 API smoke 退出码 0，数据库、SSH/Executor、Worker/A2A 检查通过；只停止 smoke 自身进程。

## 5. 模型配置核对

VPS 原默认入口仍指向旧 Provider。本轮仅把共享模型设置的 default_provider/default_model 调整为 **`zhengshisai11/deepseek-v4.1-flash-1017`**，保留模型条目、凭据和 Kimi 备选配置。文件保持 rexak 所有、0600；备份为 `/var/lib/rexak-workbench/settings/models.before-final-stability-20261119T155152Z.json`。

通过共享绑定解析和已运行 Worker 的认证 `/health` 实际确认：provider/model 均为上述值，Worker `model_source=controller_shared`、`model_configured=true`。解析输出预算 393216、上下文 1000000、空闲请求超时 300000ms。Worker 按父 Run 快照继承绑定的原路径未改，旧 Run 的历史绑定未重写。新建任务使用当前默认选择；这不等于已创建或启动新比赛 Run。

未更换认证凭据、创建网关会话、调查历史 403 或产生真实模型调用费用。Kimi 保留为备选，不新增自动模型切换逻辑。

## 6. 安全结束旧 Job 与部署

用户明确授权“直接结束现有的 job，并部署”。Job `49bd7822-c9a0-4fb0-8030-ed213db37454` 属于 paused Run `a450870a-598b-4588-af34-3cad5cca0463`。旧取消入口返回未确认，本轮没有据此判定进程退出；随后使用原执行资源及围栏，通过 execution/v1 的取消协议完成安全取消，操作 ID `c61d4c96-b723-564d-870f-a2252220af6b`。回执为 succeeded、process_confirmed_exited=true、termination_reason=user_cancelled，执行组退出已确认。

Runner 原有核对链随后收敛：该 Job 为 cancelled/in_sync；Executor 活动 Job 为 0。控制端旧 cancel_confirmed 字段仍为 false，未人工改写该字段；进程退出依据是执行协议回执与执行端台账/健康检查，不是这个旧投影布尔值。所属 Run 仍 paused，没有自动恢复比赛任务。

部署冻结前及停止 API/Runner 后二次检查：活动 Main、非终态 Job、unknown/accepted/running 操作、活动 Worker request、非终态委派、未决关闭记录均为 0；执行端活动 Job 和开放 Terminal 均为 0。满足维护窗口后，仅同步四个运行时文件，保留 Worker、PostgreSQL、Kali、VPN 和网络配置。

备份与证据目录：`/var/lib/rexak-workbench/validation/tpctf-final-stability-20261119/`，包含 `backup/`、`deployed.json`、`preservation-before.json`、`preservation-after.json`、`final-health.json`。

| 部署文件 | 本地与 VPS 核对一致的 SHA-256 |
|---|---|
| response_recovery.py | `daec82ab7a8abaaaf3e95fbda4ab6e2d784712a38371cf7195f263bd8f91887a` |
| continuous.py | `8702d4b7235d74819159b18203b8f91992c78b4cd9e99054097d05dc006513bd` |
| commands.py | `8cddaf63a578192c801c22e6508d864e1c93715181fa9d126e31f944634a749f` |
| runner.py | `a4824ac7488b03248ed5404f3b28878a0fd823477bdcbc77f6b61aaaf5dbb639` |

VPS Python 3.13 对交付源码编译检查通过。API/Runner 于 23:55:55 切换为 PID **649989/649990**，新进程启动时间晚于文件安装，active、Result=success、NRestarts=0；API 数据库健康项正常、控制台 HTTP 200。维护停止时旧进程退出码 130 被 systemd 记为 exit-code，日志对应本轮显式停止；新进程没有因此持续重启。

Runner 新启动日志确认通过原 SSH 连接认证 Kali 并读取 capabilities 200；认证 Worker health/Card 均 200。Worker 仍为 PID 328362；Kali/PostgreSQL 容器 healthy。Kali 身份 kali-docker-01、boot_id=38-446fd2e5ea18、协议 1、能力版本 2，认证 health/capabilities 200，27 个已安装源码文件哈希与本机一致，无须更新或重启执行端。

Main Prompt 22、实例库存、安全关闭及两处 WorkingContext 文件在本机/VPS 与验收基线哈希一致。健康页的 loaded-runtime-v2 指纹只覆盖部分入口，不包含本次全部修改，不能单独当成补丁加载证明；交付依据为四文件 SHA、新进程启动和实际健康检查。

## 7. 数据保持与剩余边界

部署冻结后的前后指纹完全一致：Run 状态/目标/模型/配置、Artifact 元数据、Checkpoint 身份与父链、操作身份/状态/摘要、Job 状态、Worker request、委派和模型调用记录。没有通过改库清理残留或伪造历史成功；未全量重算历史 Artifact 正文或 Checkpoint payload 的哈希，因此不把该比较表述为全库逐字节校验。

用户授权取消的 Job 及其核对记录、共享默认模型选择是本轮有意变化，发生在部署保存基线之前；它们不属于“部署前后无意外变化”的零差异范围。既有 8 completed、12 failed、2 paused、1 waiting_user Run 保留，没有新建比赛 Run。

剩余边界：真实模型推理权限/额度、网关会话有效期、正式比赛平台阶段切换与靶机网络没有在本轮真实验证；Mock 与健康检查不能代替这些外部依赖。upcoming 复核间隔最多 300 秒，平台可见开赛后可能延迟一个轮询周期。持续模型故障或平台读取错误触发有界熔断后需要人工继续；已有无进展/实例收尾保护也不会为无人值守而绕过。历史 failed 与无唤醒等待记录不会被本次部署自动救活。

**本轮修复、定向验收和安全部署已完成，停止后续开发。**
