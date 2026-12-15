# TPCTF VPS 异常结束专项审计

审计日期：2026-11-19；下列时间均为北京时间（UTC+08:00，数据库 UTC 时间已加 8 小时）。通过现有 SSH 读取 VPS 日志、强制只读 PostgreSQL 事务、Checkpoint、部署源码及 Executor SQLite 只读连接；另对两个既有实例执行平台 REST GET。仅新增本报告，未修改代码、Prompt、配置、数据库或服务，未调用模型、执行赛题、恢复任务、关闭实例或提交 Git；Mock 测试 0 次。

## 结论

**直接触发停止的是 Main 成功返回了一条没有工具调用的 AIMessage，官方 create_agent 因此到达 END，Runner 将 Run 记为 completed/model_finished。最后文字仍在描述“下一步”，业务任务实际没有完成。不是 Worker 报错被转换成 Main 正常成功，也不是用户取消。**

界面信息混合了两个 Worker：Cut the Clock 已由 Main 解出并获平台确认，Main 随后已切到 Hint Me Maybe；供应商失败发生在后者。旧 Worker 最终取消则是 Run 完成后的自动收尾。供应商底层异常被现有代码覆盖且未留档，**本次无法追溯其具体 HTTP 状态或原始错误正文**，不能认定为此前的 524。

## 关联标识

| 对象 | 完整 ID |
|---|---|
| Run | `bd49525c-3ba7-443a-a5c2-22d01b554135` |
| Session | `1f5f63bd-25b4-4a27-b1c4-869e7d43d185` |
| Checkpoint thread | `session-3b9ef38b58014318a08b6b8174c25ad2` |
| Cut the Clock Worker / A2A | `07602e43-7c3f-4a14-a1d6-d8cf863d6abb` / `fe3ab583-baa0-48ed-9719-6539e767b439` |
| Cut the Clock 委派 | `56ccc151-c308-5a93-90e6-32a56b34c68a` |
| Hint Me Maybe Worker / A2A | `1a2f1017-e85d-4fcf-b821-d79962d504e2` / `bd621dcf-bacd-4815-84a7-fb80a4dd8445` |
| Hint Me Maybe 委派 | `8b282f4e-6e7a-5285-afb5-9fc8c4cae7c9` |
| 失败结果 Artifact（属于 Hint Worker） | `1b16165f-6f70-54c7-ad13-79967ef7cfcf` |

来源：`app.agent_delegations`、`ultra_worker.requests/tasks/model_calls`、`app.artifacts`。源码引用均为 VPS `/opt/rexak-agent/` 下实际文件行号。

## 真实时间线

| 时间 | 已核实事件及依据 |
|---|---|
| 13:45:53.535 | Run 创建；`app.runs.objective` 是整场持续比赛任务。 |
| 13:52:11.314 | 委派 Cut the Clock Worker。 |
| 13:54:16.494 | Main 提交 Cut the Clock，平台 `correct=true, challenge_fully_solved=true`；事件 #656，提交回执 Artifact `76418fa6-b03c-4ae9-8d6a-a0523410c57d`，提交 ID `8ad1ea64-fd2b-449b-8f47-4f94f4b8cdc4`；自动关闭结果 `closed`。 |
| 13:54:48.827—13:55:14.797 | Main 启动下一题 Hint Me Maybe；事件 #709/#710。因此“完成 Cut 后没有继续下一题”与记录不符。 |
| 13:55:09.185 | 旧 Cut Worker 的 bash 收到 `Worker controller rejected begin (500)`；API journal 同秒记录该委派路径的 `TunnelUnavailable: ...127.0.0.1:2222...ConnectionLost`。 |
| 13:55:09.194—09.198 | 旧 Worker 第 18 次模型意图 2ms 内记为 `cancelled/provider_cancelled`，最后可见消息 `stopReason=aborted`；不是 Hint Worker 的供应商失败。 |
| 13:56:13.911 | Main 委派 Hint Worker。 |
| 14:03:13.170 | 最后一次 `get_delegated_task` 查询 Hint Worker，返回 `working`（事件 #1244）。 |
| 14:06:12.930—14.951 | Main 正常执行命令并成功完成，事件 #1381/#1382。 |
| 14:06:28.113—49.713 | Hint Worker 第 38 次模型调用失败，持续 21,599ms，`provider_request_failed`、用量 unknown；前 37 次完成。 |
| 14:06:50.089—51.901 | A2A 记 Hint Worker `TASK_STATE_FAILED`，控制端投影失败及结果 Artifact。没有取消请求。 |
| 14:06:57.983—14:07:29.036 | Main 模型仍正常返回工具调用；随后命令退出 1（#1401/#1402）。 |
| 14:07:30.795—46.650 | Main 再次正常调用模型并修正命令，命令成功（#1419/#1420）；此前工具错误没有直接终止图。 |
| 14:07:49.929—14:08:00.783 | 图维护请求成功，调用 `get_graph`（#1429/#1430），之后返回普通 Main 请求。 |
| 14:08:01.829—07.782 | Main 最后模型调用 `b8c1ff49-251c-4365-abe1-26e9641f8e40` 成功，`finish_reason=stop`，没有合法或非法工具调用。 |
| 14:08:07.872—08.009 | 最终 Checkpoint 落盘、最终回答归档（#1441），Run 状态 `completed/model_finished`（#1442）。 |
| 14:08:10.297—10.440 | Runner journal 出现旧 Cut 委派 `/cancel` HTTP 200；Worker 确认 `pi_and_executor_stop_confirmed`，控制端最终投影 cancelled。**发生在 Main/Run 结束之后。** |

## 八个问题

### 1. 本次停止的直接触发原因

Main 最终回答写道：“还剩约 17 分钟……下一步最有价值的是直接查看 checker 的 rodata……一次即可判定。”但没有调用执行工具。它产生了终结形态的回答，**没有明确表达比赛已完成的意图，反而表示尚要继续**。

对应响应 ID 为 `lc_run--01a1f26b-5130-7bc0-bb12-512b12116373`。原模型响应 Artifact `23995fc8-d96e-4785-981a-dccb177f565f` 与最终回答 Artifact `c4fcff69-a77d-5488-a1a1-c5c3e675e21f` 均为 738 字节、未截断，SHA-256 同为 `bb0da32e6c419368f9a57573b53d93b451845dad1e553191d63fa44e4626d12d`。因此不是前端截掉了后续工具或回答。

官方依赖 `langchain/agents/factory.py:1991–2019` 的分支明确规定：最后 AIMessage 无工具调用即返回结束节点。最终 Checkpoint `1f1e3df9-72d0-647d-834e-31f3aa6025c7` 中最后消息正是上述响应，`tool_calls=[]`、`invalid_tool_calls=[]`、无分支 channel、无 pending writes、`pending_job_ids=[]`、`segment_yield_reason=null`。这是实际自然 END，不是正常片段让出后失去续调度。

### 2. provider_request_failed 的真实根因及重试

可锁定到 **Hint Worker 的第 38 次 Pi 模型请求收到 error 终结事件**，模型为 `tpctf-gateway/deepseek-v4.1-flash-1017`。但供应商原始异常已丢失：

- `worker/src/model-provider.ts:52–57` 仅粗分 timeout、cancel、401/403、429，其余统称 `provider_request_failed`；`:113–115` 随即用此码覆盖 `message.errorMessage`。
- `worker/src/history.ts:53–55` 只存 assistant content、stopReason、timestamp，不保存原始错误；对应 `ultra_worker.visible_events` #127 仅有空 content 与 `stopReason=error`。
- `journalctl -u rexak-worker` 在相关时间段没有请求异常日志；失败 Artifact 也只有通用码与 unknown 用量。

**所以无法进一步区分具体 HTTP 4xx/5xx、网关错误、连接/流错误或供应商返回的上下文错误。** 记录没有支持本次是主动取消、输出 length、项目预算拒绝或已知超时分类的证据；也不能以分类结果反推上游绝不可能超时/超窗。第 37 次已报告输入 96,627 tokens，不构成第 38 次上下文超限的证明。

这不是“重试耗尽”：`worker/src/model-provider.ts:82–86` 明确 `maxRetries: 0`，且没有第 39 次调用或 Worker 自动续跑。Main 公共重连位于 `models/invocation.py:70–103`，运行配置 `model_auto_reconnect=true`，包括 524 退避；**该 Python 路径不覆盖独立 JS/Pi 请求**。失败后 `pi-runtime.ts:178–188` 结算执行状态并抛错，`worker/src/executor.ts:171–198` 将其记录为 FAILED。

### 3. 谁取消了 Worker，为什么

须分两步：

1. **13:55:09 旧 Cut Pi 循环自动中止。** Controller 500 的实际原因是打开 Executor SSH 隧道失败。`worker/src/remote-tools.ts:25–28` 在 HTTP ≥500 时设置 uncertain 并调用 `abortAgent()`；`pi-runtime.ts:178–182` 进入失败结算，`executor.ts:176–179` 对执行不确定状态记录 interrupted，而非完成。其后保留到 Run 结束才收敛。不能把此处的 `provider_cancelled` 当成模型供应商故障根因。
2. **14:08:07 后 Runner 发起最终取消。** `runtime/runner.py:2101–2113` 在 Ultra Run 完成事务中对非终态委派写入取消意图；后台 `domain/agent_delegations.py:397–423` 发现父 Run completed 后执行 cancel，`:324–363` 核对 Executor 并调用 A2A。`worker/src/executor.ts:241–251` 与 `store.ts:271–285` 根据已有 Pi 停止证明及执行结算写入 `pi_and_executor_stop_confirmed`。

Session 的 `app.commands` 无记录，Main 106 次工具发起记录中没有取消工具；14:08:10 Runner journal 的真实取消请求与上述自动分支吻合。Hint Worker 则始终 `cancel_requested=false`，终态 failed。**无证据指向用户取消，也不是 Main 调用取消工具后决定结束。**

### 4. model_finished 是正常结束还是错误归类

**协议/框架层分类正常，比赛业务层提前停止。** `runtime/runner.py:1528–1610` 只认官方 END、最后非空 AIMessage、无未结算工具/有限执行，再返回 `COMPLETED, MODEL_FINISHED`；函数注释明确“不评估业务目标或证据”。最后 Main 请求 HTTP 200、error_code=null、输入 124,904 tokens、输出 215 tokens。此 Run 的 91 次 Main/压缩/图维护调用均无 error_code。

没有发现请求异常被吞后伪装为成功、无效工具调用被误判结束，或工具失败直接触发 completed。14:07:29 的命令失败后已有修正成功证据。阶段完成提示对应真实 Run completed；Session 仍 active，但不会因此自动继续。

### 5. Main 为什么没有继续下一题

**Cut 完成后确实继续了 Hint；异常是 Hint 中途结束后没有继续当前题/其余比赛。** 实际 `app.runs.objective` 明确写着“不要因为完成一道题目、一次工具调用失败……就认为整场任务已经结束”以及“持续完成整场初赛……不需要用户再次发送指令”，并规定第一轮 35 分钟、后续 45 分钟；不是单题授权或模糊的持续要求。

Main 可见的真实平台快照（13:48:06，Artifact `887d1b40-fb90-4bbc-8dd2-d43a52349f14`）为赛事 `phase=running`，开始 10:00、结束 20:00。13:54:24 的题单 Artifact `dcf46988-0d3d-4837-a557-a1a1ebe8d0fd` 有 5 道开放题，Cut 已解，其余包括 Hint、clean-room、The Last 3 Minutes、cve_stage（团队仅 flag1）未整题完成。最终上下文仍保留整场用户原文和这些待办；没有比赛已结束证据。

没有证据表明 Main **收到失败通知后选择结束**：最后查询 Hint Worker 时仍 working，保留的 Checkpoint 消息没有 `provider_request_failed`，摘要仍沿用 working/等待结果。不能把后台投影失败等同于模型已经消费该信息。

程序方面，`runtime/runner.py:1696–1702` 的继续判断只查询新待消费用户指令，不依据赛事剩余任务唤醒；自然 END 后缺少比赛级持续调度保障。最后图核对后注入了“继续普通工作或自然结束”提示，来源 `agent/middleware/context_builder.py:133–138`；它可能造成收尾语境干扰，但**单次记录不能证明其导致此次回答**，不能作为已确认根因。

### 6. 是否存在未完成或未知操作，能否恢复

14:17 左右只读核对：

- Run completed/model_finished，Session active，Session 仅此一个 Run；两 Worker request phase 均 finished。Cut cancelled 且有 Pi/Executor 停止证明；Hint failed。
- 本 Run 208 条工具操作：184 succeeded、24 failed；关联 100 条 Job 均为终态（30 succeeded、63 exited、7 failed），无 running/unknown/accepted；99 个 command/script 资源均 exited，无执行等待集合。Executor 权威 SQLite 全库为 146 succeeded、17 failed、2 cancelled，无非终态 Job；容器进程列表未见赛题进程。这里的 Job/资源是不同表，数量不应互相替代。
- Cut 实例 `b7ced092-2de3-482b-85d2-e8589b893403` 14:17:10 REST GET 返回 404，与提交后 closed 回执相符。
- **Hint 实例 `3ea951a2-0cf0-4064-b349-1ee2b1806271` 同时 GET 返回 200/status=ready，仍占用赛事资源。** 本轮未关闭。
- 唯一成功答案是 Cut 的平台确认回执；第一次带错误参数的提交已明确校验失败，第二次成功；Hint 没有提交调用或已确认候选答案，未发现提交结果未知操作。比赛任务及其余题目仍未完成。
- Session 470 个 Artifact 的磁盘大小与 SHA-256 全部匹配，无缺失；其中一个标记 truncated（`44d42080-2fdc-5fb9-b53f-a641d448ebc8`，stdout 65,536 字节片段），Hint 失败结果 `output_refs_truncated=true`、仅列 32 项。**已存证据完整可读，不等于全部原始输出/引用无损保存**；Checkpoint、可见 Worker 历史和附件仍在。失败 Worker 不保证有可直接原地恢复的成功历史快照。

现存 Session/Checkpoint、附件与 ready 实例为接续提供了资料，但原 Run 已终态，不会自己唤醒；需要另行授权后经继续任务入口推进，并先复核平台实例/期限及状态。本轮没有执行恢复，不能宣称已验证无损续跑。若不继续，也需要另行处理 Hint 实例的保留或释放。

### 7. 问题归属

主因是**模型输出了无工具的继续计划 + 程序把自然 END 作为阶段终止、没有为明确持续比赛任务提供续调度保障**。这是实际任务遵循失败和产品生命周期能力缺口；不是单题范围本来就允许结束，也不是仅前端展示混淆。

另有独立问题：Worker 供应商错误诊断信息丢失、JS/Pi 没有应用 Main 的自动重连；旧 Cut Worker 曾遭遇 Executor SSH 连接丢失。二者均不构成“导致 Main 正常退出”的已证实因果链。用户任务的持续要求已经明确，不能只归咎用户 Prompt 不够强。

### 8. 最小修复位置与是否需要改代码

要可靠实现本次明确要求的持续比赛，**有必要改代码，单独增强 Prompt 无法保证**；本轮仅建议，不实施：

1. 首先限定于显式持续任务，在现有 create_agent middleware / `runner.py::_resolve_after_segment`、`_segment_should_continue` 接入可持久化的继续/等待判断：区分模型自然 END 与赛事生命周期结束，依据已保存任务要求、平台状态及未决执行决定继续或等待；防止“还有下一步”的纯文本让比赛永久失去调度。保留官方主循环、稳定操作 ID、未知副作用核对和普通任务自然结束，不建立第二套循环或通用硬性完成门禁。
2. `worker/src/model-provider.ts` 在覆盖错误前保存脱敏的 HTTP 状态、异常类型、request ID、重试提示及因果链；独立保存原始错误证据引用。补充 JS/Pi 对明确可恢复错误的退避策略与取消检查，保留未知用量，不重放工具。现有信息不足以替本次失败指定某个 HTTP 专项修复。
3. 次要局部项：将 `context_builder.py:137` 的图核对完成提示限定为图维护范围；把 Worker 失败/不确定状态以新鲜、明确的上下文提供给 Main。两项可能改善行为，但不能替代持续调度保障。

## 部署与证据边界

API/Runner/Worker PID 为 276333/276334/276332，均从 13:21:56 启动，审计时仍 active；未由本次审计重启。Run 记录代码标识 `loaded-runtime-v2:22c1055402ffa4834504fb08dc507c3e726b0155`，不将其当成全树 Git 证明；VPS 无 `.git`。直接读取的关键部署文件 SHA-256：

- `src/agent_workbench/runtime/runner.py`：`0ee22b269e3ed673fbc92ae4ec5be1539b24df49f29b65b31b2aa638b8f0b856`
- `worker/src/model-provider.ts`：`1b08b69821bacd76214652b4971b128df4a82a88342bf491db7ff042cf5f21ae`
- `worker/dist/model-provider.js`：`0282f6256a584492197080dd13744ff744a7b7c5e896e63c97bee949ce348bfc`

供应商底层根因因留存缺口未能查明；若要继续定位，需要赛事网关侧按模型、14:06:28–49 时间窗查询请求日志。本轮没有调用供应商测试或重新执行任务来填补这个缺口。仓库默认范围 850 个文件及本报告的 UTF-8 无 BOM 编码检查通过。
