# 持续比赛模式必要性与自动化接入专项审计

2026-11-19。只读检查指定代码、测试及既有报告；未修改实现、未部署、未调用真实模型或赛题。本报告是唯一新增文件。

**结论：明天正式比赛前保持方案 A。`continuous_competition` 不是解题能力的必要条件，但它是当前“自动自然 END 接续、比赛结束清理及 competition_id 回退”的激活与归属条件。方案 B 后续可减少简单单比赛场景的手动操作，但不能可靠取消所有显式选择；方案 C 不建议。**

## 1. 当前开关到底做什么

| 调用关系 | 实际作用 |
|---|---|
| `contracts/identity.py::ContinuousCompetition`、`api/routes.py::create_session/post_message`、`runtime/commands.py::submit_message` | 创建新 Run 时校验并写入 `Run.config_snapshot.continuous_competition`。活动 Run 不能用不同标识中途转换；相同标识可继续。草稿不接受该字段。 |
| `runner.py::_resolve_after_segment`（1533–1629） | 只有 `competition(run)` 非空才进入持续 END 核对。普通 Run 保存最终回复、检查未决工具/Job/资源后自然 completed；持续 Run 则先检查这些安全条件，再核对平台。 |
| `continuous.py::observe/resolve_end`（48–163） | 用固定操作身份读取 `get_competition` 和题单。`phase=running` 且有开放未解决题目时保存接续意图；平台终止且本 Run 实例安全关闭后才 completed。无进展、平台不可用、无可处理题目或页不完整均不会密集重试。 |
| `commands.py::wake_continuous_runs`（262–322） | 仅选择 waiting_user、已有持续标识和 wake_at 的 Run；冷却、2 分钟有效期、控制版本、未决操作和有限资源检查通过后，才经原命令队列接续同一 Run。 |
| `tools/ctfy_inventory.py::competition_id/latest_inventory`、`tools/ctfy_cleanup.py::close_run_instances` | 持续标识还是库存/实例归属的 competition_id 回退来源。比赛结束清理只选当前 Run、同 competition_id、成功创建的实例。 |
| 前端 `ChatView/useWorkbench/Workbench` | 默认关闭并要求真实 ID；活动 Run 禁止切换。详情已经能显示服务端 snapshot 中识别后的 ID。 |

因此，**没有该配置仍能解题、调用工具和由用户手动继续；缺少的是自动防止错误 completed 的生命周期语义。** 开关在技术上不是 Agent 主循环的必要组成，但在当前自动持续机制中是必要的。

## 2. 为什么需要 competition_id

- `observe` 必须知道读取哪一场比赛，不能用本地时间、最终回答关键词或模型自述代替（`continuous.py:68–89`）。
- 多比赛并存时，最近使用的 ID 不等于当前 Run 应持续的比赛；错误绑定会接续错误目标。
- 结束清理依赖同一 ID 限定当前 Run 的实例（`ctfy_cleanup.py:225–245`）。
- 显式 ID 还表达了一种用户意图：**单题 CTF、只读查询比赛与“希望整场持续”不是同一件事。**

## 3. 真实工具结果能否自动提供身份

**能提供候选，不能单独证明持续意图。**

- `ctfy_call_tool` 将请求参数中的 competition_id 写入当前操作的 `execution_context`（`ctfy.py:238–247`），成功状态和原始响应 Artifact 也可追溯（309–407）。这些记录按 `run_id` 关联，可以限制为当前 Run，避免其他 Session 污染。
- 但通用工具路径没有像实例观察那样统一提取并验证比赛 id/phase/team；请求里的 ID 本身不是已验证身份。`get_me` 在题目读取恢复中推导的 ID 也主要用于当次响应，并未形成通用 Run 级比赛事实。
- 现有 `continuous.observe` 已能重新读取平台并验证 `body.id == identifier`、明确 phase 和开放题单。自动识别应复用这次新鲜复核，而不是相信旧 Artifact 或请求参数；同一 candidate/boundary 的操作重放也能避免重复请求。它目前不校验 `my_team_id`，跨服务/账号同 ID 时还需补来源和队伍一致性检查。
- 不应直接用 `latest_inventory` 推断：它会按 owner 跨 Run/Session 合并历史（`ctfy_inventory.py:120–142`），不是当前 Run 的参赛意图证明。
- `ctfy_list_tools`/MCP initialize 只证明目录可连接，没有 competition_id 和业务操作台账，不能作为识别依据。`list_competitions/get_me` 在多比赛下仍有歧义；首次 END 前若没有任何当前 Run 的 CTFy 业务操作，则没有可靠候选。此时应走普通 END 或显式选择，不能扫描所有比赛后任选一个。

**关键限制：平台能证明“比赛仍在进行且还有题”，不能证明“用户要求当前 Run 完成整场”。** 单题 CTF 也可能处于 running 且其他题未解决。

## 4. A / B / C 成本与风险比较

| 方案 | 关键改动 | 规模与兼容性 | 普通 Run 风险 | 比赛前风险 |
|---|---|---|---|---|
| **A：保留显式开关** | 无新改动。用户在新 Run 选择并填写真实 ID。 | **无代码成本**；无迁移、无新测试。现有冷却、熔断、Checkpoint 和清理证据最完整。 | 最低；缺省自然结束。 | **最低**，代价是手动操作及填错/漏选风险。 |
| **B：真实 CTFy 证据触发自动持续** | 懒识别当前 Run 的候选，复核后复用持续机制；显式配置优先。 | **中等**。约 5 个生产文件、2 个测试文件；可复用 JSONB，无数据库迁移，前端可保留现状作显式回退。仍需改变 Runner/持久化接续语义。 | 中；单题、只读查询、多比赛及首次 END 前识别均可能误判。 | **中高**，明天不建议仓促上线。 |
| **C：通用生命周期自动接续** | 自然 END 时普遍判断“任务是否未完成”，不再区分比赛模式。 | **大**。需要新的通用完成证据合同和领域适配，改变 `runner.py` 普通 END 基础语义及测试。 | 高；普通渗透、普通对话和模型未执行计划难以可靠区分，易形成无界接续。 | **高，不推荐。** |

方案 C 当前没有可靠通用事实源。`runner._segment_should_continue` 只检查新命令（1715–1721）；`test_natural_completion_safety.py` 也明确普通自然结束“只受运行控制与未决执行约束，不审查模型业务结论”。计划文本或模型声称“还没做完”不能升级为权威事实。

## 5. 若后续实施 B，最小安全形态

不是删除开关，而是增加**保守自动识别，保留显式覆盖和回退**：

1. **只给新 Run 自动识别资格。** 在两个创建入口写入内部 eligibility JSON 标记；没有标记的旧 Run 即使含历史 CTFy 操作也绝不自动识别或新增平台调用。不要在 API 创建请求里联网猜比赛。
2. **懒收集当前 Run 候选。** 只查询 `run_id == 当前 Run` 的成功 `ctfy_call_tool` 业务操作；不使用目录调用、其他 Run/Session、生命周期探针或跨 Run 库存。0 个候选走普通 END，多个候选不自动绑定，保留显式选择。只读查询与实质参赛行为还需预先定义不同的意图策略。
3. **END 时刷新配置来源。** 工具若只更新数据库，Runner 当前持有的 `RunRow` 可能仍是旧快照；必须重新读取或在 END 从数据库解析，不能直接依赖内存中的 `run.config_snapshot`。
4. **用现有 `observe` 新鲜复核。** 只有唯一且来源/队伍一致的 `phase=running && has_work` 结果才自动写入 `continuous_competition` 和接续意图。失败、身份不符、阶段不明、多比赛及无候选不得猜测；同一 candidate/boundary 复用重放，不能逐个试多个 candidate 触发操作摘要冲突。
5. **区分“自动不适用”和“显式持续等待”。** 当前 `resolve_end` 对显式持续任务的 no_work/unavailable 会 waiting_user；自动识别需要单独的普通完成回退，不能把普通只读查询困在等待中。即使实际参赛行为也只能降低误判，不能证明单题用户想打整场，仍须保留显式回退。
6. **原安全机制不动。** 显式配置优先；暂停、取消、控制版本、租约、unknown 操作、冷却、2 分钟有效期、无进展熔断和当前 Run 实例清理均复用原路径。自动绑定后再次 END 仍必须有新工具进展，不能无限循环。
7. **前端暂保留开关。** 后端 snapshot 已能显示自动 ID，无需为最小 B 改前端；未来是否删除选择框应另行评估，不能同时扩大本轮改动。

### 具体函数

- `runtime/continuous.py`：新增当前 Run 候选解析/自动绑定；扩展 `resolve_end` 的自动不适用回退，复用 `observe`。
- `runtime/runner.py::_resolve_after_segment`：接入自动候选、刷新数据库配置并保留普通归档/Checkpoint 语义。
- `api/routes.py::create_session/post_message`：仅为新 Run 写内部自动识别资格，不增加联网识别。
- `contracts/identity.py::ContinuousCompetition`、`runtime/commands.py::submit_message`：更新显式 opt-in 注释/冲突文案；保留显式优先和幂等约束。
- `tests/integration/test_continuous_competition.py`、`test_natural_completion_safety.py`：增加自动识别与普通回退矩阵。第一版无需改 `ctfy_inventory.py`、`ctfy_cleanup.py`、Worker/Executor，也无需数据库迁移或前端改版。

生产实现约 **100–200 行**，另需约 **12–18 个参数化测试**，属于中等改动；若还要支持 get_me 推导、多比赛自动选择或删除前端开关，成本会继续增加。

### 最少测试矩阵

- 两个创建入口的资格标记；旧 Run/活动普通 Run 不被补标、不触发 MCP 识别调用。
- 当前 Run 唯一候选自动落 ID；同 Session 新 Run 不继承旧操作；多个/非法/失败候选不绑定。
- running+work 才自动持续；ended、no_work、unavailable、非 running 和禁用 CTFy 各自按预定普通/显式路径结束或等待。
- 首次识别前自然 END 不错误扫描比赛；只读查询与实质参赛行为按预定策略分流；没有额外整场意图证据的单题任务回退显式选择，不能靠 running+work 断言授权。
- 显式 ID 优先、换 ID 冲突、同幂等键重放不二次识别、不新建 Run。
- 冷却/消息重投/Checkpoint 重连、连续无进展熔断、暂停/取消/租约/control_version、unknown 操作。
- 自动绑定后平台结束只清理当前 Run 同 ID 实例；其他 Run 使用者和关闭 deferred/blocked 仍受保护。

## 6. 当前最关键的 3 个回归风险

1. **意图误判**：单题 CTF 或只读查询被当成整场持续，普通 Run 无法自然结束；强证据过滤又会漏掉看题单后过早 END。
2. **错误归属与历史污染**：多比赛、跨 Run 库存或旧 Run 快照导致错误绑定，进而接续错误比赛或清理错误实例。必须限制当前 Run、唯一候选和新 Run 资格。
3. **END/恢复语义回归**：自动“不适用”与显式“等待”混淆，或重复观察、重复投递、重复平台调用，造成提前 completed、持续等待或空转；冷却和熔断必须保持原语义。

## 7. 是否现在实施

**明天正式比赛前不建议实施 B 或 C，保持 A。** 当前显式机制已经覆盖自然 END、持久化接续、熔断和实例收尾，临时引入自动绑定会直接触及 Runner 和恢复语义，验证时间不足。

比赛后若仍希望减少手动操作，值得按上述约束实现最小 B，目标是“简单单比赛自动识别 + 显式开关兜底”，**不是完全删除开关，更不是采用通用无限生命周期的 C。**
