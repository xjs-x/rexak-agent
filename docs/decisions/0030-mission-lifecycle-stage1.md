# 0030 · 第一阶段 Mission 生命周期与执行身份

日期：2026-11-25  
状态：已锁定工程边界；运行态验收以实施记录为准

## 决策

长期用户目标使用独立 `Mission` 持久实体。`Session` 继续承载对话、配置和稳定 thread，`Run` 只表示一次 Main 执行阶段。一次 `RunStatus.COMPLETED + MODEL_FINISHED` 只说明该阶段自然结束，不再等同于长期目标完成。

新 Session 的初始目标创建 Mission；开放 Mission 的后续输入和事件唤醒归属同一 Mission。已完成或已取消 Mission 之后的新输入可创建新 Mission。历史 Run/Delegation 不做猜测性回填，`mission_id=NULL` 继续走原 Run 级生命周期。

## 生命周期

- Main 自然文本结束或显式 `sleep`：当前 Run 完成并释放租约，开放 Mission 进入休眠；Worker 不因此取消。
- Main 显式 `continue`：当前阶段继续推进，不制造长期状态终态。
- 只有 Main 显式 `complete` 可以把 Mission 标为 `completed`，随后进入剩余 Worker/Executor 取消结算。
- 用户通过 `POST /missions/{mission_id}/control` 暂停、取消或恢复 Mission。没有活动 Main Run 时，不改写历史 Run 状态；Worker 与 Executor 双侧确认后才完成暂停/取消结算。
- 恢复没有活动 Main Run 的暂停 Mission 时，持久化等待条件事件并创建后续 Run；不伪造已停止 Worker 仍在执行。

Main 只新增 `set_mission_state(sleep|continue|complete)` 决定工具，不引入 FinishGate、固定规划器或程序化目标完成判定。

## 持久事件与 Checkpoint 交付

`MissionEvent` 保存 Worker 重要发现、完成/阻塞、主动回顾到期、无下一步工作和用户恢复等唤醒原因。事件使用稳定 UUID、来源 Delegation、短摘要及 Artifact/上下文引用，不形成第二份可写共享记忆。

协作中间件把事件转换为 `mission-event:<event_uuid>` 稳定 ID 的 `HumanMessage`，消息与 `mission_delivery_ids` 在同一个 LangGraph 图转换中提交。Runner 只根据已提交 Checkpoint 补写数据库交付回执：

- 图提交前崩溃：相同稳定消息可重放；
- 图提交后、业务回执前崩溃：恢复时根据 Checkpoint 补确认；
- 数据库 `persisted` 不表示 Main 已读。

Session 锁与现有“一 Session 最多一个活动 Run”部分唯一索引共同保证并发事件只唤醒一个 Main Run。后续 Run 延续原 thread，并继承最近的模型绑定和配置，不原地复活已结束 Run。

主动回顾是持久唤醒机会，不替 Main 思考。相同无工作证据状态最多产生一次 `no_work` 事件；新 Worker 证据改变 `idle_signature` 后才允许再次回顾，避免永久停滞或无限空转。

## Executor 与 Worker 授权

Mission 固定首个 Run 为 `execution_run_id` 执行锚点，并保存长期 `execution_owner_generation` 与 `execution_control_version`。Mission 下后续 Main Run 和 Worker 的 Executor fence 使用该锚点，避免唤醒后的新 Main Run 把存活 Worker 错判为旧 Run。

每个 Main Run 仍保留自己的 owner、generation、lease 和 Run control version。OperationRegistry、ToolOperation、Artifact 与工具回执继续记录真实 Run、ToolCall 和固定 Operation 身份，恢复不重放外部副作用。

Worker 有两条互斥授权路径：

- 旧空 Mission 委派：仍要求父 Run 活跃、owner/lease/control version 有效；
- Mission 委派：要求 Mission 开放、Delegation 未取消且长期执行代次匹配，不要求 Main 持续持租约。

Mission 完成、暂停、取消和停止意图递增长期控制版本并使旧 Worker 快照失效。同 Mission 后续 Main Run 可读取历史 Worker；跨 Session、跨 Mission 访问仍拒绝。后台巡检不得仅因父 Run completed 取消 Mission Worker。

## 非目标与兼容性

本阶段不实现任务市场、价值排序、Worker 递归创建、共享知识图谱或自动真实靶场实验。Checkpoint、Executor 台账、Operation、Artifact、A2A、租约及控制版本的既有权威归属保持不变。

迁移 `c2f4a91b7d10` 只增加表、列、约束和索引，不清库、不重建历史记录。第二阶段仅可复用 Mission ID、Delegation Mission 归属、持久事件来源/Artifact 引用和稳定执行身份作为最小接入边界。
