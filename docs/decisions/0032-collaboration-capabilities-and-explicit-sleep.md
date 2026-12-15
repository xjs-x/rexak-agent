# 0032 · 按需协作信息流、能力装配与显式休眠

日期：2026-11-29  
状态：已实施；验收与适用限制见 [交付报告](C:/xjs/rexak-agent/reports/architecture-upgrade/FINAL.md)。

## 决策与权威归属

继续使用自主 Main、独立 Pi Worker、可选 Work Item、A2A、MissionEvent、Artifact 与官方 Checkpoint。不新增任务调度器、Planner、事实审批流程或过程权威表。0030/0031 的执行归属、授权窗口、原子创建、取消结算与锁序保持有效。

1. 跨 Worker 过程从现有 Delegation、visible_events、Operation、Artifact、长正文归档及协作日志读取。检索先返回有界摘要和来源，再按需回读原件；可见历史预览不能冒充原始输出。分页与扫描预算必须在回执中明确。
2. 普通观察、假设、反证和推断复用协作日志，始终保持候选性质。发布者决定是否作为重要事件通知 Main。模型自述不能生成全局 confirmed。
3. 同伴消息复用现有持久消息/inbox，要求同一任务内的有效执行身份和可接收目标。来源是任务数据，不扩展权限；持久化、queued、consumed 和模型采纳分别解释。不自动广播，不经 Main 重新生成每条消息。
4. 全局变化投影进入可替换的 host_context_update，Checkpoint 保留原始事件和既有工具回执，不反复追加全局快照。每批交付最多16条事件，先排除已进 Checkpoint 的事件以避免饥饿。

## 显式 sleep 是调度决定

真实模型验收复现：set_mission_state(sleep) 成功后，数据库显示 sleeping，Main 仍在同一个 Run 继续多次模型调用。原先“记录决定后等待模型自然结束”的接口不足以兑现显式休眠。

现在 MissionSleepMiddleware 只在完整工具批次结束后，核对当前 Run 对应的权威 decision_ref/status/main_state，通过官方 before_model hook 跳到 END。Runner 识别这一明确让出，无需伪造最终 AI 回答，仍执行既有控制检查、未决工具/Job/unknown 核对及 Mission 生命周期结算。Worker 的独立生命期保持不变。

新的用户消息、未完成的 ToolCall、其他 Run 的旧决定都不能被当作本次 sleep 边界。普通自然结束及 complete 的最终回答/结算语义保持原路径。模型决定是否休眠，程序兑现已经作出的决定。

## 工具、Skill 与 MCP

- 工具描述从原始定义派生；Main 使用官方 ModelRequest.override 与 Checkpoint 中 loaded_tools，Pi 使用 prepareNextTurnWithContext 更新原处理器集合。压缩先重放 Pi 的工具声明变更；Schema 只计预算一次。
- 选择性延迟保持基础执行、控制和证据工具常驻。按关键词相关度检索；显式名称加载仅返回指定项，避免附带重复目录。Skill 依赖只取已授权处理器交集，卸载不会撤销另行手动加载的工具。
- MCP 使用官方 SDK。配置由 owner 管理；Worker 固定创建时的服务配置摘要和角色授权。stdio/HTTP 会话按 Agent 范围保持，由专属任务进入、退出 SDK 上下文；生命周期回收不参与任务调度。
- MCP 调用沿 Operation 先准入再执行，原始 typed result 存 Artifact。内联调用使用真实 Attempt/Work Item，重放不重复记数，跨工作复用同一 ToolCall 参数冲突。unknown 不因重连、远端 Worker 结束或 Kali 取消回执而变为成功/已停止。
- HTTP MCP Server 直接复用现有领域读取与控制服务，不在 MCP 请求里建立 Agent 主循环。

## 实验对选择的约束

真实小样本证明了过程回读、定向消费、Main 多 Run 休眠恢复和动态 Schema 可达；没有证明整体协作效率、成功率或总 Token 普遍改善。消息组出现额外调用；延迟工具降低 Schema 大小却增加模型轮次。因此不启用自动群聊、完整上下文广播或全工具强制延迟，不以工具数量作为能力指标。

保留现有 SkillService、Execution Template、图、记忆、报告和执行内核。未复制 BaiZe 源码或 Skill 内容；其成熟机制通过当前技术栈独立适配。
