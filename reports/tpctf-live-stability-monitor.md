# TPCTF 真实测试持续稳定性监控

监控对象：`/opt/rexak-agent`（VPS）当前正在运行的真实测试。
监控方式：仅通过既有 SSH 做只读查询（systemd / journal / `docker ps` / 只读 SQL / 只读 Executor 记录）。
**未修改任何程序、配置、Prompt、数据库记录；未重启任何服务；未操作任何 Run、Worker、Job 或靶机；未触发模型请求或工具调用。**

本文件为持续追加记录：正常轮次只记一行；同一根因的异常只更新既有条目，不重复建条目。

---

## 0. 监控能力边界（必须如实说明）

- 本监控依赖当前会话收到的周期性检查。会话结束后**不会**在后台继续运行，不声称"正在后台监控"。
- 基线采集时间：2026-11-19 16:51 CST。
- 赛事文档要点（来自桌面 PDF）：
  - 规则手册文件名 v2.7，正文标注 **v2.5（2026-11-10）**；初选赛 11/15，正式赛 11/21—22。
  - 初选赛：Agent 只能经平台大模型网关调用，用队伍自有 API Key，**不得绕过网关**。
  - 正式赛：统一切换为**主办方智谱模型**，模型资源总量 **1B Token**。
  - 题目实例并发上限：入围赛 1、**初选赛 3**、正式赛 3；超限返回 `429 team_capacity_exceeded`。
  - 交互式题（Web/Pwn）必须经 WireGuard 接入；解题 Agent 无公网，仅授权平台接口/网关/题目入口。

---

## 1. 基线快照（2026-11-19 16:51 CST）

| 项 | 值 |
|---|---|
| 主机 | 4 vCPU / 7.5 GB，load 2.37 / 4.40 / 2.97，内存用 1.57 GB，磁盘 12G/99G（13%） |
| rexak-api / runner / worker | 均 active/running，15:05:00 启动，**NRestarts=0** |
| PostgreSQL | `rexak-tpctf-postgres` healthy，up 15h |
| Kali Executor | `workbench-kali` healthy，up 47m（约 15:59 起，13:55 的旧容器已被替换） |
| `/health` | 200；`code_version=loaded-runtime-v2:22c1055402ff…`（= 11/19 修复版） |
| 源码一致性 | 311 个部署文件与本地 SHA-256 全一致（16:00 前核验） |

活动任务：

| 对象 | ID | 状态 |
|---|---|---|
| Run | `5d369739-930c-40ba-9c63-42dc6a16b3d4` | running，15:24:42 创建，已连续运行 86 分钟 |
| Session | `d951d412-9d5b-4e1b-ad32-a6d8041aef8e` | active（单 Session，未启用每题独立 Session） |
| 委派 | `9fc9f7ee…` | failed / `TASK_STATE_FAILED`（16:27:59→16:28:48） |
| 委派 | `40498923…` | completed（16:29:12→16:50:43） |
| 委派 | `1f3e3fe5…` | working（16:39:44 起，仍在跑） |

累计规模：events 6221、artifacts 1478、checkpoints 2988；本 Run 756 条 `message.delta`、445 条 `tool.completed`、129 条 `tool.accepted`、28 次 `segment.yielded`、5 次 `memory.compacted`。

工具台账：succeeded 235 / failed 20 / cancelled 1，**无 pending/unknown**。

**`continuous_competition` 仍未启用**（全库 0 个 Run 带该标识，见缺陷 D-01）。

---

## 2. 缺陷与观察项

### D-01（P0，已确认，持续）当前 Run 未启用 continuous_competition

- 首次发现：2026-11-19 15:41 CST；最后观察：16:51 CST。
- 现象：Run `5d369739` 的 `config_snapshot` 不含 `continuous_competition`；全库 `config_snapshot::text LIKE '%continuous%'` 计数为 **0**。
- 依据：`runtime/continuous.py:29` 只从 `run.config_snapshot` 读取；API 是唯一入口（`api/routes.py:562`）。
- 影响：本轮 86 分钟未提前结束，是因为 Main 一直在调用工具，**并非**持续机制在保护。一旦出现无工具自然 END，仍会 `completed/model_finished`，与 13:45 那次失败同型。
- 状态：未修复（需授权）；不建议在活动 Run 上改动。
- 最小修复：下一轮 Run 创建时显式传入 `"continuous_competition": {"competition_id": ...}`。

### D-02（P1，已确认，持续）模型网关路径丢包导致连接超时与流失效

- 首次发现：15:25 CST；最后观察：16:28 CST（本 Run 最后一次 `OpenAITimeoutError`）。
- 现象：本 Run 累计 `OpenAITimeoutError` 13 次（agent）、`OpenAIConnectionError` 3 次、`graph_review` 超时 2 次、`ModelRequestTimeout` 2 次。
- 依据：异常链为 `OpenAI←API←ConnectTimeout`，集中在 15.3–15.5 s（TCP SYN 重传上限）；实测网关边缘 `104.21.86.233` 丢包 75%、`172.67.137.154` 丢包 45%，RTT ~300 ms，TLS 握手 0.5–11 s；对照组阿里云直连 4.4 ms/0%。
- 影响：单次 Run 曾累计 1184 s（约 20 分钟）纯等待；会压缩题目有效时间并造成 "看起来卡住"。
- 状态：外部网络原因，未修复；自动重连已吸收，未造成中断。
- 最小修复：边缘择优（需改 `/etc/hosts`）或改用可用直连通道（需合规确认），均需授权。

### D-03（P2，观察）Worker 错误诊断把 TypeError 归类为 network

- 首次发现：16:28 CST。
- 现象：委派 `9fc9f7ee` 失败，summary=`provider_timeout`；`ultra_worker.model_calls#3` 的 `metric.diagnostic` 为 `{"category":"network","exception_type":"TypeError"}`。
- 影响：诊断类别可能误导后续归因（把代码层 TypeError 记为网络问题）。未影响主链路。
- 状态：待复核（读 Worker 分类逻辑，不改动）。

### D-04（P2，已自恢复）网关上游 500 短暂失败

- 首次/最后观察：2026-11-19 17:00:47 CST(仅 1 次)。
- 现象：`graph_review` 调用 `OpenAIAPIError ← InternalServerError`,耗时 4 s,`retry_wait` 事件 seq 3097。
- 结果：17:00:54 重试成功(耗时 9 s),无后续影响;当日全库 `OpenAIAPIError` 仅此 1 次。
- 判断：与 D-02 同属网关侧不稳定,但失败模式不同(上游 5xx 而非链路丢包),故单列。
- 状态：已自恢复,继续观察是否复现。

### D-05（P1，已确认）`download_challenge_attachment` 拒绝 `competition_id` 参数

- 首次/最后观察：2026-11-19 16:56:43 / 17:00:42 CST（2 次，均失败）。
- 现象：工具返回 pydantic 校验错误 `call[download_challenge_attachment] competition_id Unexpected keyword argument`（artifact `a67344ac…`，362 B）。
- 影响：题目级附件下载通道不可用；Main 反复以同一参数重试，浪费轮次。实例级 `download_instance_attachment` 正常（16:58 成功取得 README.md 453 B、challenge.zip 45841 B）。
- 判断：Main 传入的参数与工具 inputSchema 不一致，属参数/契约缺陷,非平台故障。
- 最小修复：核对 `download_challenge_attachment` 的 schema 与 Main 的调用约定（二者取其一：去掉该参数或补进 schema）。

### D-06（P1，已确认）实例启动被上游限流 + VPN 交接失败

- 观察时间：16:53:22、16:54:13、16:55:14、17:00:34、17:06:55 共 5 次 `start_instance` 失败。
- 现象：失败工件内容为 `Rate limited by upstream API, please retry later`（artifact `9dee3037…`,108 B，5 次共享同一摘要）。
- 16:57:03 曾成功启动实例 `55c96155-8cf8-44c1-92bd-0b19c3d774e0`,但 `vpn_setup=failed`(CtfyVpnError);17:00:01 `list_instances` 返回空,实例已不在列表中。
- 影响：远程题 13C7AF74 的 flag2+ 无法推进;Main 转而做离线源码分析并保留 3 个 Worker。
- 判断：限流为平台侧暂时性;VPN 交接失败使实例即使存在也不可用。
- 建议：不下结论为"题目不可用";后续如需修复,先查 `ctfy_vpn` 交接链路(CtfyVpnError 具体原因需读 Worker/控制面日志)。

### 观察项（非缺陷）

- `history_memory_unavailable`（15:37、15:46 各一次）：`history_assistance_retrieval_seconds` 默认仅 0.5 s，数据库实测 5 ms 无慢查询，属可选记忆投影被跳过，不影响正确性。
- 上下文压缩：5 次成功；Main 输入峰值 297,926 tokens，压缩后回落至 6.7 万–15 万，**未出现长度超限错误**。
- `segment.yielded` 均为 `completed_round_budget`（轮次预算正常让出），非异常。
- 16:52:01 有一次 `input_tokens=0 / output_tokens=0` 的 agent 调用（usage 未上报），待下轮确认是否为探测调用。

---

## 3. 轮次记录

| 时间 (CST) | Run | Main/Worker/Executor | 新异常 | 备注 |
|---|---|---|---|---|
| 16:51 | running 86m | 健康 / working 委派 1 个 / Kali healthy | 无 | 建立基线；D-01、D-02 延续 |
| 16:52 | running | 健康；5 次模型调用 0 错误；委派 `1f3e3fe5` working 心跳正常 | 无 | 工具并行突发（12 条 tool.completed/秒）属正常；`segment.yielded`=round budget 正常让出 |

| 16:56 | running 91m | 健康；20 次模型调用 0 错误；委派 `1f3e3fe5` working | 无 | load 0.58；新增 1 次压缩（累计 6）、3 次 round-budget 让出；无 pending |

| 16:59 | running 94m | 健康；16 次调用 0 错误；新增第 2 个并行委派 `bd22bd20` working | 无 | 2 个 pending 属刚 accept 的在飞调用（16:59:00），非阻塞 |

| 17:02 | running 98m | 健康；15 ok / 1 网关 500；2 个并行委派 working | D-04 新增 | 网关 500 后 6 s 重试成功(已自恢复)；2 个在飞操作正常；新增 1 次压缩 |

| 17:05 | running 100m | 健康；14 次调用全 ok；2 委派 working、无 pending | 无 | 新增 1 次压缩(累计 8)；worker request 双 running 与委派状态一致 |

| 17:06 | running 101m | 健康；190 ok / 15 超时 / 3 连接错 / 2 请求超时 / 1 网关 500 | 无新增 | **用户要求停止自动监控**，本轮为最后一次巡检；Run 仍在正常推进 |

监控节奏：每 180 秒一次只读增量巡检（schedule `schedule-a2d3222f`）；每约 10–15 分钟做一次资源汇总。出现 P0 情形立即单独告警。