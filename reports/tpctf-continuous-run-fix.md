# 持续比赛 Run 自然 END 修复

2026-11-19，北京时间。**代码、隔离测试及 VPS 部署已完成。** 未修改 System Prompt、官方 create_agent 循环、攻击策略、35/45 分钟调度；未创建跨题 Session 调度器，未运行真实模型或赛题、重新执行历史 Run、提交 Git。原有未提交改动保留。

## 修改范围

| 文件 | 修改的入口与作用 |
|---|---|
| `contracts/identity.py`、`api/routes.py` | 新增 `ContinuousCompetition`；创建 Session 首个 Run 或通过 `post_message` 创建新 Run 时显式传入。 |
| `runtime/continuous.py`（新增） | `competition/observe/resolve_end`：在官方 END 边界核对平台、保存接续意图和无进展熔断状态。 |
| `runtime/runner.py` | `_resolve_after_segment` 区分普通结束与持续生命周期；`step/_probe_waiting_runs` 复用现有调度唤醒。 |
| `runtime/commands.py` | `submit_message` 校验标识及幂等请求；`wake_continuous_runs` 在冷却到期后向同一 Run 投递一次合法接续命令。 |
| `agent/middleware/command_guard.py` | `_replay_delivery` 补足命令已消费、Checkpoint 尚未提交时的稳定消息重投；不重放工具。 |
| `tools/ctfy.py`、`tools/ctfy_cleanup.py` | 记录实例创建归属；显式 `stop_instance`、已解自动收尾及比赛确认结束复用同一个关闭台账，增加执行安全检查。 |
| `worker/src/model-provider.ts` | `realStream` 在标准化错误前提取白名单诊断，经现有 `finishModelCall` 写入 `ultra_worker.model_calls.metric`。 |
| 协议生成及测试 | 重新生成 `web/openapi.json`、`web/src/api/generated/schema.d.ts`；构建 `worker/dist/model-provider.js`。新增 `test_continuous_competition.py`，扩充 `test_ctfy_cleanup.py` 和 Worker `model-provider.test.ts`。 |

未新增数据库表或迁移。图和历史仍由原 Checkpoint/WorkingContext、Session 双图及既有证据存储持有；Run 配置只保存生命周期选项和接续投递状态。

## 如何启用、继续和结束

**必须在创建新 Run 时通过 API 显式提供标识**，例如请求体包含：

```json
"continuous_competition": {"competition_id": "1de3339befe549b2b740cdcf92994451"}
```

支持创建 Session 的请求及 `/api/sessions/{session_id}/messages`。标识存入 `Run.config_snapshot.continuous_competition`；不能在活动普通 Run 上悄悄启用或更换比赛，同一幂等键更换标识会冲突。没有该字段的任务维持普通自然结束。**未新增前端选择开关；单纯在聊天文字中写“持续比赛”不会启用。** 历史 Run 不自动补标识。

持续任务无工具 AIMessage 到达 END 后，先沿用原逻辑检查控制版本、所有权、未闭合工具、Job、有限执行资源及 unknown 操作，再使用固定逻辑身份读取 `get_competition` 和题单。真实响应落 Artifact，简要观察结果归原操作台账；不从最终回答关键词、本地时钟或模型自述判断比赛结束。

平台 `phase=running` 且明确存在开放未完成题目时，保存 `continuous_end` 接续意图，Run 进入 `waiting_user`，**不写 completed，不触发父 Run 终态取消 Worker，也不关闭当前实例**。30 秒冷却到期后，经原命令队列将同一 Run 从 waiting_user 排入 queued；官方图使用增量输入继续。未设置 `restart_checkpoint_on_input`，不重建目标或清空工作摘要、历史；测试验证了真实 PostgreSQL Checkpoint 重连后的保留行为及后续实际工具调用。

只有平台明确返回终止阶段（当前适配 `ended/finished`），且本 Run 所属实例均确认关闭，才允许正常 completed。用户暂停、取消及租约变化仍优先走原控制链。单题完整答对或模型显式请求关闭实例，走既有实例管理入口；不会据模型“下一步计划”推定已经执行、已经解题或需要关闭。

## 防空转、重复和危险收尾

- 每个 END 边界有固定操作身份、接续幂等键及消息 ID；不创建新 Run。接续意图、冷却时间、控制版本及命令 ID 持久化，服务重建后继续核对，命令消费与图提交之间的故障也不重放外部操作。
- 相同控制版本下，自动接续后若没有新的 Main 工具台账进展又返回普通文本，则熔断等待。Worker 活动、宿主图维护或生命周期查询不冒充 Main 执行进展。
- 平台不可用、阶段不明、没有可处理题目或题单页不完整时，不调用模型空转，也不伪造结束；保留诊断，等待显式继续。平台观察有效期为 2 分钟，重启后过期意图保留为等待诊断，不用旧状态直接唤醒。
- 唤醒前再次检查未决操作、Job、有限执行及控制版本；paused/cancelling/recovering 均不被自动接续绕过。平台读取有 20 秒单次边界；取消和服务关闭沿用既有控制机制。
- 只有本 Run 台账中明确登记的实例创建归属才纳入比赛结束收尾；不会扫描并销毁历史遗留实例。关闭前检查活动 Worker、未结算执行、其他 Run 对实例的使用；有阻碍则 deferred/blocked 并保存诊断。
- 关闭按实例复用稳定操作身份，兼容既有关闭记录；即使换了父调用，也不能重复发送未知结果的停止请求。派发意图先持久化；stopping 只记 pending，404/stopped 才 closed。后台继续复用原有只读核对，不盲目重复 DELETE。阻碍限定在所属 Run/实例，沿用其他 Run 的独立接纳机制。

## Worker 错误诊断

保留现有 `provider_request_failed/provider_timeout/provider_cancelled` 等统一分类及 A2A 结构，增加可查询的 `metric.diagnostic`：HTTP 状态、异常/供应商类型、Request ID、错误码、Retry-After（实际存在时），以及主动取消、超时、fetch 网络异常、供应商错误、明确上下文限制或 unknown 分类。

HTTP 响应和结构化错误在标准化前提取；最多解析 16 KiB 错误体，只持久化白名单字段。**不保存自由格式供应商消息、完整请求/错误正文或整份 headers**，防止上游回显 Prompt 和凭据；API Key 字符串也不能进入标识字段。缺失字段不推断状态码或原因。未增加 Worker 自动重试。历史第 38 次失败的已丢失原文无法补回。

查询入口为原表，例如 `SELECT request_id, sequence, metric->'diagnostic' FROM ultra_worker.model_calls WHERE metric ? 'diagnostic'`。

## 测试与部署证据

- 新增 **17 个 Python 参数化用例**（持续生命周期 16、跨父调用关闭幂等 1），新增 **4 个 Worker JS 用例**。
- Windows 受影响 Python 定向回归 **109 项通过，分批覆盖**：核心 51 项整批通过，相关 Runner/指令/恢复/CTFy 58 项通过。中途一个新夹具缺少状态版本，补齐后定向复测及最终核心整批均通过。
- 核心覆盖：普通任务自然结束、持续 END 后真实 create_agent 工具调用、平台结束、安全实例关闭、连续纯文本、平台不可用/无可执行题目、暂停/取消/recovering、unknown 副作用、冷却幂等、真实 Checkpoint 重连、消费后未提交的消息恢复、控制版本变化、观察过期及显式 API 标识。
- Worker 独立专项 **16 passed、1 个数据库用例先跳过**；随后该数据库用例及另外 3 个新诊断用例在 Windows、VPS 的随机隔离数据库中全部通过，确认诊断真正落库、重读可见，凭据/敏感正文不落记录。
- VPS 部署后同一核心组 **51 passed**。使用已有 PostgreSQL 管理凭据仅为测试创建并清理随机独立库，没有提升生产角色权限或改动生产数据。
- 修改路径 Ruff、全树 Pyright、852 个默认范围文件的编码检查通过；Worker 构建/类型检查、OpenAPI 类型生成、前端构建通过。本机冻结依赖以 `--inexact` 核对并保留原可选包；原 `start-workbench.cmd --api-only --no-recover --no-browser --smoke-seconds 2` 烟测通过。

**VPS 已部署。** 切换前多次确认活动 Run/Worker/未决 Job 为 `[0,0,0]`。最终 API/Runner/Worker 于 **15:05:00** 启动，PID 分别 **328361 / 328363 / 328362**；15:08:43 再验收 `/health`、`/console/` 均 200，在线 OpenAPI 已有显式标识，认证 A2A 握手通过，15 个交付文件 SHA-256 全部一致。首次健康探测漏带 Worker 认证曾触发自动回滚，修正验收请求后完成最终切换。

生产记录在切换前后及隔离测试后指纹一致：**5 个 Run、3 个 Worker request/task、770 个 Artifact、1773 个 Checkpoint**，没有活动 Run。没有修改历史 Run 终态或此前 Hint 实例。Windows/VPS 各 27 个已安装 Executor Python 文件均与本机源码哈希一致；VPS Kali 保留 **13:55:08** 启动的既有容器，身份 `kali-docker-01`、boot_id `38-b2a900037003`、协议 1、执行模式 trusted。

部署文件和原件备份：`/var/lib/rexak-workbench/validation/tpctf-continuous-20261119T145648/{new,backup}`；哈希、切换结果、隔离测试及最终验收记录保存在同一目录。关键交付哈希：

| 文件 | SHA-256 |
|---|---|
| `runtime/continuous.py` | `95de232e515ac1a44302e707aef58bcbcaf49998374087d48e76f5cc5587962c` |
| `runtime/runner.py` | `ebeb35835af2e7207e280d0ca50b6e3609c955c910ed6c3da6c2533413d4d2dd` |
| `worker/dist/model-provider.js` | `9e31cef8156386f27b10674818d652f3cd026ca757bfdc746af9262c07ef5f61` |

## 保留边界

这是一项 END 边界保护，**不是整场无人值守调度保证**。熔断、无可执行任务、平台不可用/快照过期或安全收尾受阻后，需要通过既有控制/继续入口消除阻碍；未增加无限平台轮询、跨题轮转、自动取消全部 Worker 或未知步骤依赖隔离。活动 Worker 阻止关闭时保留等待，不强行销毁实例；关闭仍 pending/unknown 时不虚报整场完成。

本次效果证据来自 Mock 模型、模拟平台和隔离数据库；未验证真实模型能持续遵循整场比赛目标，也未对真实 CTF 成绩作效果结论。此前遗留的 Hint 实例仍需用户另行决定保留或释放。
