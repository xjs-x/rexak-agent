# TPCTF 实例容量与 Main 状态只读审计

采集窗口：2026-11-19 **17:12–17:22，北京时间**。读取 VPS `/opt/rexak-agent` 源码、日志、只读 PostgreSQL/Checkpoint、Executor SQLite，以及低频平台查询。仅新增本报告；未修改运行状态、代码、配置或数据库，未调用模型、执行赛题、停止实例或运行测试。

**结论：Main 没有死锁，也并非从未决定切题。当前已核实 3 个同队 ready 实例，达到上限 3；但平台列表接口返回空，创建失败只给通用限流文字。Main 将空列表错误解释为实例已回收，持续重试创建并安排离线工作，始终没有调用 stop_instance。主要问题是平台信息不一致、控制端缺少实例交叉核对，加上模型未消解矛盾；不能简单归为 Prompt 不明确。**

## 1. Main 现在在做什么

- Session：`d951d412-9d5b-4e1b-ad32-a6d8041aef8e`；Run：`5d369739-930c-40ba-9c63-42dc6a16b3d4`，15:24:42 创建，17:22:03 仍 running，约 **1 小时 57 分钟**。
- `continuous_competition=null`、`continuous_end=null`。本次创建没有显式启用持续标识，**没有触发第一阶段的 waiting_user、30 秒冷却或熔断**；即使启用，END 保护也不负责识别仍在工具循环中的容量阻塞。依据：`app.runs`；`runtime/continuous.py:28–30`、`runtime/runner.py:1566–1569`。
- Main 在普通模型/工具循环中处理本地附件、查看/等待 Worker，并穿插图维护、上下文压缩；最新控制面动作是 **17:21:22 再次启动 cve_stage，17:21:24 失败**。同时保留 Hint Me Maybe 和 cve_stage 的离线 Worker，不是只等待一个已经失败的 Worker。
- 17:13 时为 5 working / 1 completed / 1 failed；17:22 为 **4 working / 2 completed / 1 failed**。17:15 的 A2A request/task 均与 working 投影一致，有 Worker 模型请求在途、其他请求刚完成。Executor 权威只读台账同刻确认一个 running 本地 command：Job `66f70b67-30ec-4e6e-92d9-9e7b528a69ce`，17:13:51 启动，属于 Hint Worker 委派 `1f3e3fe5-4827-5fa3-9ffd-68ec06ae1371`；不是全体执行停止。
- Checkpoint thread 为 `session-7dfbc79e703f48dfb3b6c32c62e2bf45`。只读图 `get_state` 得到 Checkpoint `1f1e3fa7-cd6b-6d49-88d5-cb964cc62c47`，**next=(model,)，task=model，无 task error**。仅装配同节点图读取状态，模型调用计数为 0，未执行图。17:17:49 前一快照最后 AIMessage 调用两次 `wait_delegated_task`，ToolMessage 已返回；pending Job 为上述 `66f70b67…`。

17:18 的图维护请求曾在途约 58 秒，但之后普通 Main 请求继续成功：`6dff7add-82a2-41ae-a8da-b18093671941` 于 17:21:14–22 完成，error_code=null。**不能把某个长请求或 Worker 等待误判为死锁。**

## 2. 最近一次有效推进

必须区分执行活动与解除容量阻塞：

- 最近成功创建实例：**16:57:40**，cve_stage `55c96155…`，事件 #2752；16:58:45 的 `get_instance_status` 仍明确返回 ready，操作 `49df79e6-e33f-4a32-8816-121406fc1e9c`。
- 最近固定取样的本地成功命令：**17:14:54**，事件 #4327 对应调用完成；之后还有模型和 Worker 活动。这说明执行在推进，**不证明容量已释放或题目已完成**。
- 截至 **17:21:24，容量处理没有成功推进**：当前 Run 没有 stop_instance 调用，也没有任何关闭台账。最后一次平台操作仍是创建失败，事件 #4654/#4657。

## 3. 平台实例清单与容量

比赛 `1de3339befe549b2b740cdcf92994451`，本队 `31e97be8-abec-b4ca-7b3a-4daa056d3be4`（xak）。本轮 `get_competition` 返回 running，`max_instances_per_team_effective=3`。下列三个 UUID 的 REST GET 均返回 **200/ready**，team_id、competition_id 均匹配本队本场；创建归属来自成功操作台账，均为上述当前 Session/Run。

| challenge_id | instance_id | 平台状态 | 所属 Session/Run | 是否正在使用 | 是否可能安全释放 |
|---|---|---|---|---|---|
| AUTHORED-13C7AF74 | `c1851a1e-7aaa-4613-86d1-77d4a9f4f7f6` | ready；17:19 再核对仍 ready、shared=false | 当前 S/R；16:04:00 创建回执 | 同题已有更新实例；未发现可证明的专属活动依赖，但不能据此断言无人使用 | **优先核对候选**；确认不再使用、执行依赖安全收敛后才可停 |
| AUTHORED-37DA5EFD | `b31f9098-b0b8-41ae-92eb-51e2736a1553` | ready | 当前 S/R；16:38:15 创建回执 | Hint 的本地 Worker 仍活动；是否还需在线环境尚未确认 | 仅在明确放弃/暂存该题且确认依赖安全后 |
| AUTHORED-13C7AF74 | `55c96155-8cf8-44c1-92bd-0b19c3d774e0` | ready | 当前 S/R；16:57:40 创建回执 | 当前 cve 工作涉及该题，近期主要为离线工作 | 优先保留；不能因网络不可用就认定实例不存在 |

**已确认至少 3 个占位实例，达到配置上限。** 没有发现这些实例处于 starting/stopping，也没有当前 Run 的停止派发记录。但平台列表不可信，不能据空列表证明全队绝无其他无台账实例。

本轮全队 `list_instances({})` 返回 `[]`；另一次 REST `GET /api/v1/instances?limit=100&offset=0` 返回 200、items=[]、total=0，**与上述精确 UUID GET 相矛盾**。列表工具 Schema 声称空过滤条件表示全部，且没有 competition_id 必填条件；不能用“Main 少传比赛 ID”解释空列表。平台究竟是列表过滤/权限语义还是实现缺陷，本轮没有服务端源码证据。

历史 Run 的 Hint `3ea951a2-0cf0-4064-b349-1ee2b1806271`，以及本库其余已知历史实例 `6add9058…`、`b7ced092…`、`aa6d8b31…`，本轮直接 GET 均为 404。**当前没有确认仍运行的历史 Run 实例，也没有确认“已完成但仍占位”的实例。** 当前三个实例对应的题目均未整题完成；Cut the Clock 已整题完成，其已知实例已 404。不能把当前 404 倒推为历史整个时段都不存在，早期遗留实例是否参与过容量占用仍不确定。

## 4. 错误如何传到 Main，为什么没有主动关闭

| 时间 | 真实事件与依据 |
|---|---|
| 16:38:41 | Main 明确决定切换到 Hint；模型响应 `lc_run--01a1f2f5-3562-7da3-9f45-8eced236b0b6`，事件 #1445。 |
| 16:48:17 | Main 文字计划包括停止 Worker、停止 Hint 实例再换题；响应 `lc_run--01a1f2fd-b919-7891-9e68-8c78bdac4676`，#2084。**后续没有对应 stop_instance 执行。** |
| 16:53:04 | list_instances 返回空，完整 Artifact `5c097091-e112-46bf-9f8a-0522d3bd1d03`，#2489。 |
| 16:53:14–22 | Main 将空列表解释为 c185/b31 已停止或过期、容量已空，随后转向 clean-room；响应 `lc_run--01a1f302-711d-7fd2-81a3-d8205a98ad61`（#2500）及 `lc_run--01a1f302-9cea-71e2-842c-8b56df12ded1`（#2515）。 |
| 16:53:23 | clean-room 创建失败。Artifact `64463d89-5002-4d47-95bb-d6a4ce02a077`（#2517）仅含 `Rate limited by upstream API, please retry later`。 |
| 16:54:14、16:55:14 | 再次创建 clean-room，返回同样错误；#2560/#2633。 |
| 16:57:40–58:45 | 新 cve 实例 55c 创建成功，随后按 UUID 查询确认 ready。 |
| 17:00:01 | 再次 list_instances=[]，Artifact `f757eca8-941a-4d1e-a7d8-948a6a9ae691`，#2986。 |
| 17:00:18 | Main 注意到与刚才 ready 相矛盾，但仍推测实例被回收，进而选择再创建；响应 `lc_run--01a1f308-edbe-7c01-ae8b-3f593a08adfb`，#3020。 |
| 17:00:34、17:06:55、17:09:13、17:09:31、17:12:42、17:21:24 | cve/clean-room/The Last 3 Minutes 的创建继续失败；最后一次还改传 ttl=5400。没有形成有效实例核对与释放步骤。 |

截至最后样本，已见 **9 次失败创建**；但不能把每次失败都直接判为 team_capacity_exceeded。原始 MCP 结果为 `isError=true`、上述通用文字，**没有 team_capacity_exceeded、instance_already_running、原始 REST HTTP 状态码或 Retry-After**。Main 所称“429”是其解释；Runner journal 在 17:12:42 记录的是 MCP 外层 POST HTTP 200。

失败结果完整保存为 **108 字节、未截断** 的 Artifact；随后 `content_preview` 和 ToolMessage 同样传入 Main。17:12:42 Artifact 为 `6c464d1c-aabb-456e-9ddf-61cbe178267a`；17:21:24 为 `06f05f43-6622-454d-948a-3bc45cd68c6a`，SHA-256 均为 `2e1528f50350facdf7eb2254a3f1a12693684bf75b2b40f055fed1bff533e8ef`。**没有证据表明本地截断了一个完整容量错误；原始 REST 错误是否在平台 MCP 内部被泛化，需平台侧核查，不能用禁止的创建请求复现。**

本地 `execution/ctfy_mcp.py:243–245` 转发 tools/call；`tools/ctfy.py:268–276,317–321` 原样存档并预览。Main 确实查询了列表，但程序未把空列表与成功创建台账、刚完成的 ready 查询交叉核对。17:19 Checkpoint 的工作摘要只保留 55c ID，没有 c185/b31，也没有结构化容量错误；原件台账仍在，并非证据被删除。

## 5. 第一阶段修复与工具权限

**自动收尾的 Run 归属限制不是当前直接阻塞原因。** `close_run_instances`（`tools/ctfy_cleanup.py:193–212`）只选择本 Run/比赛的成功创建记录，但当前三个实例都符合归属条件；此分支仅在持续任务确认比赛结束后进入，本 Run 既未启用标识，比赛也仍 running。

Main 主动调用 stop_instance 则通过 `tools/ctfy.py:259–267` 进入 `close_instance`，**没有要求目标必须由当前 Run 创建**；平台令牌/实例权限仍由服务端判断。本轮真实工具目录有 stop_instance，Schema 只要求 instance_id；Main 已有成功创建返回的 UUID 和可用的 get_instance/status 工具，所以具备进一步核对的入口。没有实际停止调用，不能宣称已验证具体实例的停止权限。

但是第一阶段增加的安全检查较粗：`cleanup_blocker`（`:69–89`）检查的是**整个当前 Run** 的非终态 Worker、未决操作/Job/有限执行，而不是目标实例的依赖。`close_instance:134–159` 会因此 deferred，另有 `_other_active_user:44–61` 防止影响其他 Run。当前仍有活动 Worker/Job，若马上尝试关闭，即使目标是旧的重复实例，也可能被延后。**这是后续释放流程的潜在阻碍，不是本次已发生的关闭失败：本 Run 关闭操作数为 0。** 不应简单删除检查或绕过它。

## 6. 是否在无效循环，最近 20 次调用说明什么

固定抽样窗口 17:10:39–17:15:06 的最近 20 次模型请求：14 次 agent、5 次 graph_review、1 次 compaction，均完成且无 error_code。对应最近 20 次 Main 工具发起（17:10:12–17:14:53）为：9 次 run_command、1 次 write_file、1 次 read_attachment、2 次 delegate_task、1 次 get_delegated_task、1 次 wait_delegated_task、2 次 ctfy_list_tools、2 次 update_graph、1 次 ctfy_call_tool；结果合计 7 succeeded、8 completed、4 failed、1 unsupported。来源为 `app.model_calls` 与同 tool_call_id 配对的 accepted/completed 事件；不是前端状态推断。

该时刻累计图维护 45 请求/516.9 秒，压缩 10 请求/272.0 秒，普通 Main 197 请求/4690.1 秒；17:14:06–31 的压缩约 25 秒。辅助工作确实消耗时间，但**不能解释成全程只维护图或压缩**。还有真实文件处理、Worker 工作及执行结果。17:21 普通模型再次完成，也排除了持续调度死锁。

**已确认的是容量恢复无进展的重复环：空列表/泛化错误 → 假定实例消失或平台共享限流 → 再创建 → 同样错误 → 离线工作/等待 Worker → 再创建。** Main 曾明确换题，却没有释放旧实例和修复库存视图；本地分析不能改变平台占用。不能据这些记录评价其技术探索是否有效，本报告不作解题效果判断。

## 7. 最小修复建议与当前解除方案

**A. 不修改代码的解除方案（仅建议，未执行）**

经用户另行授权后，通过现有追加指令让 Main 停止盲目 start，按上表 UUID 调用 get_instance/status，确认本队本场、非 shared、未决提交/任务与实例依赖。优先核对重复 cve 的旧实例 c185，保留必要的新实例；不要把 Hint 或任意旧实例直接当作可停。

使用既有 Worker/Job 收敛和取消入口建立安全清理窗口，保留输出与证据。由于现有检查按 Run 判断，**当前全部相关活动执行未安全收敛前，不能承诺 stop 会通过**。通过既有 stop_instance 台账关闭确认不再使用的实例，直到精确 GET 为 stopped/404 才重试一次必要创建；stopping 不算释放。若仍收到通用限流，应向赛事方提供列表为 0 而精确 GET 为 ready 的矛盾及请求时间，不能保证仅释放容量就消除所有限流。本轮不发送追加指令、不取消任务、不执行关闭。

**B. 后续最小代码修复（维护窗口实施）**

1. 在 `tools/ctfy.py::ctfy_call_tool` 的 start 分支前及失败后，复用列表、跨 Session/Run 的既有创建/关闭台账、按 UUID GET 做库存核对；匹配 team_id/competition_id，列表为空不能覆盖已知 ready。返回结构化占用、上限、矛盾、阻塞和待核对候选，不自动销毁历史实例。
2. `execution/ctfy_mcp.py::call_tool/_request` 保留实际可得的状态码/错误码/重试信息；平台 MCP 已丢失的 REST 信息不能本地伪造，需平台修复列表与错误透传。用库存证据区分容量满与其他限流，容量未变化时避免继续重复 start。
3. `ctfy_cleanup.py::cleanup_blocker/_other_active_user/close_instance` 复用稳定关闭身份；先补足可信的实例—Worker/Job 使用关联和受控认领/核对，再判断能否缩小为实例级检查。未能证明无依赖时继续 deferred，不因“历史”或“当前 Run”标签直接放行。
4. 在原 WorkingContext 状态装配中提供该结构化实例视图及阻塞状态，保留合法离线任务；不需要先改 System Prompt。持续模式需显式启用且不能替代容量处理；本轮不修改正在运行的 Run 标识。

这些修改会影响活跃 Run 后续的工具执行语义，**不应热替换到本次正在运行的进程**。先做定向 Mock/隔离验收，再在安全维护窗口部署；本次只读审计不实施。

归类：**已确认的平台接口/信息质量问题 + 控制端状态交叉核对缺口 + 模型对矛盾信息的不可靠推断及未执行收尾计划**；不是已证实的本地权限拒绝、已发生的清理安全检查阻断或纯 Prompt 问题。当前没有已确认可立即释放的实例，只有满足安全条件后的候选。
