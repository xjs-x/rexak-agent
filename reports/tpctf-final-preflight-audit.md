# TPCTF 正式参赛前最终稳定性验收

日期：2026-11-19，北京时间；主要生产快照为 23:12–23:20，随后完成只读容器复核。

**不通过：存在明确 P0 问题，需要先修复。**

验收目标是 2026-11-20 10:00–20:00 的智能体初选赛，competition_id 为 `665edcdb007046939a5da83a546f5660`。基础设施健康，正常路径和多项安全保护通过隔离验证；但当前持续比赛 Run 仍会在 Main 响应恢复耗尽后直接失败，自动接续没有覆盖这条异常路径。此外，默认模型会话认证被拒绝、赛事阶段映射和开赛等待仍有阻碍，不能认定已具备整场无人值守条件。

## 1. 范围与证据边界

- 已读取 AGENTS.md、用户指定的四份修复/审计报告，并复核当前 Main Prompt 22、CTFy 工具说明及实际 Schema。旧报告仅用于定位，本结论使用本轮 SSH、HTTP/MCP 只读查询、数据库只读查询、文件哈希和隔离测试结果。
- 未修改源码、Prompt、生产配置、历史 Run/Checkpoint/Artifact/台账；未部署、重启服务、切换 VPN、修改网络、创建或停止赛事实例、提交答案、调用真实模型。唯一新增交付文件为本报告。
- Python 测试使用本机随机隔离 PostgreSQL 数据库和临时数据目录；Node 使用 Mock 传输/隔离 Worker。没有在 VPS 生产库运行迁移或测试。没有全量回归和压力测试。
- 健康检查、目录可读、Mock 通过与真实模型/靶机可用分别陈述；不评价 CTF 解题效果。

## 2. VPS 服务、资源和残留状态

| 检查项 | 本轮实际结果 |
|---|---|
| API / Runner | active，PID `584312 / 584311`，本次启动于 21:27:07；NRestarts=0、Result=success，验收前后 PID 相同。 |
| Pi Worker | active，PID `328362`，15:05:00 启动；NRestarts=0、Result=success。认证 `/health` 200，官方 A2A 1.0 Agent Card 握手成功。 |
| PostgreSQL / Kali | 两个容器均 healthy，RestartCount=0、Restarting=false、OOMKilled=false。数据库 PostgreSQL 16.4，API 数据库健康项正常。 |
| HTTP | `/health`、`/console/`、`/openapi.json` 均 200；在线 OpenAPI 包含 ContinuousCompetition。 |
| 资源 | 主机内存 7521 MiB，可用约 5921 MiB；根盘 99G、使用 13%、可用 82G；load 0.55/0.59/0.52，内存/IO 压力均接近零。无 Swap，但未观察到内存压力。 |
| 近期日志 | 近 30 分钟读取 API 2224 行、Runner 5125 行、Worker 0 行，未匹配 traceback/unhandled/error/failed/exception；这不抹去数据库中的历史失败记录。 |
| 数据库连接 | 8 个 idle、1 个本次 active 查询，未见 idle in transaction；未发现当前连接耗尽证据。只读审计查询设置了单次 statement_timeout。 |

当前 Run：8 completed、12 failed、2 paused、1 waiting_user；没有 queued/running 的 Main Run。历史 failed 不直接算当前故障。

- 最新 Run `a450870a-598b-4588-af34-3cad5cca0463` 已正确绑定初选赛和 Prompt 22，模型为 `zhengshisai11/deepseek-v4.1-flash-1017`，输出预算 393216。23:07:39 存在已消费的用户 pause 命令；其最后一次模型调用为 CancelledError，与显式暂停一致，不能认定自动断线。
- 该 paused Run 保留一个 running Job `49bd7822-c9a0-4fb0-8030-ed213db37454`。控制端 in_sync，Executor 同一 UUID 为 running，实际进程为开赛等待脚本；不是无主 Job。本轮不取消它。暂停 Main 不等于执行进程已退出，该 Job 会按现有安全规则阻断所属 Run 的实例关闭。
- 控制端仅见上述一条 running operation；未见 unknown operation。Executor 只读 SQLite 未见 unknown operation，终端为 closed，active_jobs=1，与控制端吻合。
- 10 条 Worker 委派全部为终态：3 completed、3 failed、4 cancelled；Worker requests 均 finished，无活动 Worker。历史 provider_timeout/provider_request_failed/cancelled 不作为当前 Worker 服务故障。
- 已有自动关闭记录的 cleanup.status 为 closed，无本次可见的 pending/unknown 关闭记录。旧测试赛 waiting_user 的意图为 platform_not_running、wake_at=null，不是初选赛的启动任务。
- 最新 paused Run 的真实 PostgreSQL Checkpoint 可读：20 个通道、36 条消息、1 条 pending write；保留中间写本身不等于损坏。最新 3 个 Artifact 的文件存在且 SHA-256 一致。未对全部历史 blob/工件做全量校验。

## 3. 模型、MCP、WireGuard 和 Executor

**模型网关。** 当前默认 Provider 仍为 `tpctf-gateway`，默认模型 DeepSeek Flash；Worker 健康页显示 controller_shared，默认绑定相同。配置 Endpoint 为 `https://dashscope.llm-next.ctfy.io/v1`，凭据存在且为平台 pk_ 类型。Main 空闲请求边界 300 秒、单次最大墙钟 1800 秒，model_auto_reconnect=true；Worker 从控制端任务绑定派生配置，无第二份独立可写模型配置。

- 本轮低频 GET `/models`：默认 `tpctf-gateway` 返回 **403，permission_error / session_handle_refused**；`zhengshisai11` 返回 **200、191 个型号**，包含所选 DeepSeek。目录成功只证明该目录请求的认证与响应正常，不等于真实推理验收。
- `zhengshisai11` 两个型号均已配置 request_output_limit=393216。最新真实历史调用已出现 2045、2120 等大于 1024 的输出，且 Run 快照预算为 393216，支持此前 1024 配置问题已经修正；本轮没有发起这些调用。
- 最近 3 小时历史有 4 次 OpenAIConnectionError、2 次 OpenAIPermissionDeniedError；后续有效 Provider 有成功回执，未见当前持续 429/协议错误证据。不能把这些历史错误一概认定为本轮仍在发生。
- `tpctf-gateway` 下额外保存的 Kimi 型号尚无窗口/请求预算，不应把它当成本轮已经修正过的 `zhengshisai11` Kimi 配置。
- 网关会话是否覆盖 11 月 20 日全场、正式推理权限、额度和实际最长响应均未验证。尝试只读查看会话页面时浏览器窗口已最小化，未取得本轮有效期页面证据；未新建会话或索取密钥。

**CTFy MCP。** 当前 Endpoint 为 `https://ctfy.tsinghua.edu.cn/api/v1/mcp/`，认证配置可读。真实工具目录查询成功，共 99 个子工具。只调用了 tools/list 和两次 get_competition：初选赛 phase=upcoming、is_registered=true、play_open=false、题目隐藏、容量 3；旧测试赛 phase=past。初选赛真实 ID 与最新 Run 快照对应，不沿用测试赛 ID。

Agent 实际注册三个入口，工具说明与 Schema 一致：

| Agent 工具 | 参数 |
|---|---|
| ctfy_list_tools | name、offset、limit，均可选 |
| ctfy_call_tool | 必填 name、arguments；start/stop/get_instance/submit_answer 是其 MCP 子工具名 |
| ctfy_instance_inventory | offset、limit、ledger_cursor；独立只读本地台账工具 |

平台实际 Schema 的 start_instance 参数为 challenge_id/ttl/competition_id，stop_instance 为 instance_id，submit_answer 为 instance_id/answer/question_id；本轮没有调用这些写工具。Prompt 22 容量处理要求和最新工具说明没有引用不存在的独立 Agent 启停工具。

**WireGuard / Kali。** wg、wg-quick 已安装，wg0 存在；默认路由仍走 eth0，题目网段 `172.16.11.0/24` 经 wg0。保留已有接口与配置，未重连。旧 peer 最后握手时间不能证明明天靶机可达。NTPSynchronized=no，作为时钟同步风险保留，未改 NTP/DNS。

通过既有 SSH Key/known_hosts 对 Kali 建立只读认证连接，并经执行岛回环调用认证 `/health`、`/capabilities` 成功：executor_id=`kali-docker-01`，协议 1、capabilities 2、boot_id=`38-446fd2e5ea18`。执行模式 trusted；command/script/PTY/input_files/worker_tools/durable_events/detached_job_recovery 均 available。该检查没有派发 Agent Job、重建生产隧道或改变路由；不能替代比赛靶机网络验证。

## 4. 本轮定向隔离测试

使用已安装环境执行 `.venv\Scripts\python.exe -m pytest -p no:cacheprovider ... -q`，过滤真实模型/Executor 标记；没有安装依赖、修改测试或重新构建生产产物。

| 批次 | 本轮结果 |
|---|---|
| Python 首批：continuous_competition、ctfy_instance_context、ctfy_inventory、ctfy_cleanup、natural_completion_safety、execution_delivery_recovery、recovery_order、response_recovery、model_transport_reconnect、ctfy_mcp、ctfy_instance_guidance | **160 passed，2 failed，79.40 秒** |
| 单独复测失败的库存用例 + 整个 test_ultra_delegations.py | **16 passed，50.86 秒**；包括 Main→官方 A2A/Pi Mock→Main、重复投递、回执丢失核对、暂停/取消、Worker 重启不重执行、供应商失败、跨会话权限。 |
| test_shared_worker_model.py | **2 passed，10.17 秒**，验证 Main/Worker 共用来源及历史绑定。 |
| worker/test/model-provider.test.ts | **16 passed、1 skipped**；Mock 网络三轮、流式输出、401/429/timeout/cancel、安全诊断、截断不能冒充完成。 |
| 前端 continuous.test.ts、useWorkbench.test.tsx、Attachments.test.tsx | **14 passed**；普通/持续、新任务和附件路径参数传递。 |

批次有重叠，不相加为独立覆盖总数。Worker 单独 Node 批次跳过的数据库诊断用例，已由首批 Python 中 `test_worker_diagnostic_really_persists_in_isolated_database` 注入本次隔离数据库执行并通过；该测试要求 Node 诊断批次无 SKIP。

首批失败的具体解释：

1. `test_empty_list_exact_ready_keeps_history_and_multiple_identities`：合集共享同一 owner/competition_id=`fixture` 的台账，预期的 3 个 UUID 之外读到先前用例留下的两个实例身份。实现本来就允许同一所有者、同赛事跨 Session 核对；单独在新隔离库复测通过。记录为测试隔离/顺序依赖，不能据此声称生产不同比赛身份被合并，也不能将首批报为全绿。
2. `test_consumed_notification_is_replayed_until_graph_receipt`：旧 SimpleNamespace 夹具没有 run_id，新版 `_replay_delivery` 在读 Run 时抛 AttributeError。生产 Toolbox 有该字段；有效 Toolbox 下的持续命令消费/Checkpoint 接续及跨语言恢复测试通过。该旧用例仍失败，本轮未修夹具，不能冒充此用例已验收。

本机查询到 14 个 workbench_test_% 库；缺少本轮开始前名单，不能归因为本次残留，未删除。它们不在 VPS 生产库。本轮不宣称已清空所有既有测试数据库。

已通过用例实际覆盖：显式持续标识、正常 END 后 running+未完成题目的 30 秒冷却接续、原命令幂等、真实 Checkpoint 重连、无进展熔断、普通任务正常结束、控制版本/暂停/取消/unknown 保护；新建 UUID 和 ready 进入最终 Main 请求、空列表与精确 ready 并存、同题多实例、stopping/unknown/stopped/404、压缩和恢复后事实保留、容量满阻断重复创建；活动 Worker/Job 阻止关闭、unknown stop 不重发、关闭迟到回执不重开 closed。所有平台和模型写行为均为 Fake/Mock。

“比赛结束后安全完成”只在 Mock 的 ended/finished 阶段通过；真实平台 past 的映射问题见下节，不能用该测试证明真实赛后收尾已通过。

## 5. 版本与最近改动的集成核对

- 本地与 `/opt/rexak-agent` **309 个文件逐个 SHA-256 一致**：控制端 Python 242、Worker TS 15、Worker JS 构建 15、Web 构建 3、Executor 源码 27、锁文件/协议等元数据 7。本轮结束前重核本地这 309 个文件无变化；这不是全仓、凭据或历史数据逐字节比较。
- Kali 实际导入目录为 `/opt/rexak-executor/.venv/lib/python3.13/site-packages/workbench_executor`，其中 27 个 Python 文件与本地源码一致。首次按历史源码安装路径查询为空，改为以当前解释器实际导入路径核对后通过，不能把路径变更误判为 Executor 缺失。
- API 已加载 Prompt **22**，受限运行时指纹 `loaded-runtime-v2:70aea04a9fda6b21f9e9e19361abc0641a40ab10`；同一 VPS Python 新进程计算结果相同。最新 Run 的 Runner 激活记录也为该指纹、Prompt 22；避免跨 Python 版本比较编译指纹。
- Worker dist 最后修改时间为 14:51:13，北京时间，早于其 15:05 启动；磁盘构建哈希一致，认证健康正常。未获得全 Node 进程内模块指纹，不声称完整进程逐模块证明。
- 前端请求与 API 的 continuous_competition 字段一致；实际新 Run 已落正确赛事 ID。WorkingContext 每轮从原台账装配 ctfy_instance_inventory，最终请求/压缩/恢复测试通过。
- Prompt 22 新增容量处理说明，保留 Run 级关闭安全检查、unknown 不重放、实例身份与关闭原台账。未发现这几项近期改动之间新增的危险重复创建/关闭冲突。

## 6. 当前风险分级与最小建议

| 编号 | 分级与证据类型 | 触发、影响和最小建议 |
|---|---|---|
| F-01 | **P0，已确认的持续生命周期缺口，本轮复核，非新报历史 1024 故障** | 连续空响应/截断/损坏响应导致 Main 恢复额度耗尽后，ResponseRecovery 抛 ModelResponseUnavailable；`runtime/runner.py:1935` 对普通和持续任务均标 failed。`_candidate_runs` 不再自动接纳 failed；continuous_end 只在正常 END 路径处理，因此整场持续任务可提前退出，需要人工继续。当前隔离 `test_recovery_exhaustion_fails_without_dispatching_any_tool` 验证了恢复耗尽异常和无错误副作用；代码确定该异常的 Run 终态映射。缺口与比赛封网后无人干预目标冲突，未量化真实触发概率。最小建议是在原 middleware/Runner/命令队列中定义非拒绝类响应故障的持久化、退避恢复边界；保留取消/租约/unknown 检查，不放行截断工具，也不简单无限重试。 |
| F-02 | **P1，已确认的当前默认接入阻碍** | 默认 tpctf-gateway 仍返回 403/session_handle_refused，而 zh eng Provider（实际 ID `zhengshisai11`）目录 200。新任务未显式选择有效 Provider 时会沿旧默认配置；Worker 的 model_configured=true 只表示配置存在。最小建议为启动任务明确选择已核对的有效绑定，并确认会话覆盖赛程；默认入口需另行纠正。不能用健康 200 代替认证验收。本轮未修改。 |
| F-03 | **P1，已确认的阶段协议/等待缺口** | 当前 `continuous.py:128` 只承认 ended/finished，真实已结束测试赛返回 past；upcoming、past 和一次平台状态不可用均可能落 waiting_user 且 wake_at=null。旧 Run 的真实意图也体现该状态；`wake_continuous_runs` 只消费已有 wake_at，不会自动监视开赛或恢复上述等待。影响预启动等待、暂时 MCP 故障后的接续及实际赛后清理。最小建议为以可信平台枚举完成阶段适配、明确开赛前/只读失败后的持久化再核对；不能用本地时间擅判结束。本轮只定位。 |
| F-04 | **P1，有证据的潜在 Worker 中断风险** | Worker Mock 供应商失败/超时会收敛为失败并返回 Main，诊断落库通过；不具备本轮验证过的自动模型重连。Main 有接管/再委派工具，但真实自主恢复未验证。不能把 Python Main 的重连通过推广到 Pi。最小建议为赛前明确该失败回传与 Main 接管边界；不临时增加第二套循环或盲重放任务。 |

P2：两项测试夹具/隔离问题影响验收可信度；NTP 未同步存在长期漂移风险；库存有界分页和关闭 Run 级保护可能产生可解释的等待。它们不作为数据损坏、当前 unknown 泄漏或新发现的 P0。

历史已修复问题：zhengshisai11 的 1024 输出预算、MCP 附件交接、Pi 96 KiB 误限、库存空列表覆盖 ready 等，不因为旧日志仍存在就重复算当前故障。实例库存与关闭保护本轮正常路径通过，但不修复外部平台目录或列表本身。

## 7. 无法替代的外部验证与启动判定

测试赛关闭后，本轮无法证明：明天网关会话有效期/费用额度与实际推理、封网后的白名单、初选赛 WireGuard 下发/新握手/靶机网络、真实题单在 running 阶段的响应与权限、实例容量及回收时延、提交判题和真实全程恢复。均为未验证外部依赖，不直接判作失败。

当前服务和存储可以承载任务，已有正确绑定的初选赛 Run 也可读取并恢复其 Checkpoint；但该 Run 目前由用户暂停，保留等待 Job，且没有 queued/running 的 Main。本轮不擅自启动或恢复它。

**最终判定：不通过：存在明确 P0 问题，需要先修复。** 决定性阻碍是 F-01 的持续任务异常终止路径；同时需处理 F-02 默认认证与 F-03 阶段/等待入口。此判定不等于所有模块不稳定，也不要求赛前扩大重构。报告完成即停止，未进入修复、部署或真实实验。
