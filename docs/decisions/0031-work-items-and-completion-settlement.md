# 0031 · Work Item 共享任务市场与完成结算窗口

日期：2026-11-26  
状态：已落地；运行态证据见 `docs/implementation-status.md`

## 决策

在第一阶段 Mission 生命周期之上只增加两类东西：

1. **完成结算窗口**（`Mission.status = completing`）；
2. **持久 Work Item**，以及复用 `AgentDelegation` 作为其执行尝试。

不引入固定 Planner、任务价值评分器、FinishGate、因果图、语义失效级联，
也不允许 Worker 递归创建 Agent 实例。

## 完成结算窗口

`set_mission_state(complete)` 不再立即把 Mission 标为 `completed`，而是：

- `status = completing`、`main_state = completing`；
- 递增 `execution_control_version` 并使旧 Worker 快照失效、请求取消；
- `decision_run_id` / `decision_ref` 记录作出决定的 Run 与 ToolCall。

`completing` **不是开放状态**：新的 Worker 委派、Mission 事件交付、Work Item
创建与工具派发都被拒绝。唯一的例外是**同一个决策 Run 继续完成模型轮次**，
以便结算 ToolCall、生成最终回复并归档一次。

Run 结算时 `settle_completion()` 把 `completing` 落定为 `completed`；
如果进程在两者之间崩溃，Runner 的后台巡检在决策 Run 已终结后补写终态，
不会让 Mission 永久卡在 `completing`。

工具侧的“已关闭 Mission 不再派发新工具”由 `ToolDispatchMiddleware` 单独保证，
因此完成任务的决定与后续外部操作的授权是两件事。

## 空闲语义

`no_work` 只立即唤醒一次；之后按 `IDLE_REVIEW_DELAYS` 退避安排 `review_due`，
最多 `IDLE_REVIEW_LIMIT` 轮。用尽后显式进入 `main_state = needs_user` 并写可见事件。
`review_due` 不算“新证据”，否则回顾本身会不断重置空闲计数。

## Work Item

`app.work_items` 只表达“要做什么”：

- 稳定身份 `id`，归属 `mission_id` / `session_id`；
- 提出者 `origin_delegation_id` 与可选 `source_work_item_id`；
- `(mission_id, idempotency_key)` 唯一 + `request_digest` 检测同键不同参；
- Claim：`claimed_by_delegation_id` + `claim_version` + `claim_expires_at`；
- 可计数授权额度：`max_operations` / `operations_used`（每次真实 Executor 操作
  在同一行锁下扣减）；
- 结果引用 `result_artifact_id` / `result_summary`；
- `attempt_count` / `max_attempts`，`notify_main_on_completion`。

执行尝试复用 `agent_delegations.work_item_id`，不新建第二套执行台账：

- Work Item：做什么；
- Claim：当前由谁负责；
- Execution Attempt：哪一次实例真的尝试执行；
- Operation：哪次工具操作真实发生。

一次尝试使用 **Mission 固定执行锚点** `mission.execution_run_id` 作为 `parent_run_id`，
授权快照在尝试创建时从 Session 与 Mission 重新构造，**不复制**任何旧实例的快照。

## 调度与恢复

- `start_ready_work_items()` 只在 Mission 开放、没有未结算尝试、存在空闲槽位
  （`mission_work_item_slots`）时启动尝试；Main 是否存活不参与判断。
- 明确启动失败（worker 不可达/请求被拒）可以重新安排，受 `max_attempts` 约束；
  提交结果不明进入 `unknown`，不再自动启动，保留原尝试与 Operation 身份。
- 尝试终结时结算 Work Item；`notify_main_on_completion` 才产生 `work_item_result`
  事件唤醒 Main，普通进度不唤醒。
- 同一 ToolCall 的重试沿用同一幂等键；Worker 不需要自己发明幂等标识。

## 非目标

Worker 递归创建 Agent、任务竞价/匹配/评分、通用权限升级、跨 Agent 长期记忆重写、
前端大改。Token 用量仍只能事后汇总：可保证的额度是**槽位**与**操作次数**，
未上报的消耗保持 unknown，不因失联自动释放。
