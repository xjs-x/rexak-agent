# CTFy 实例生命周期能力专项审计

2026-11-19。依据 `AGENTS.md`、容量阻塞审计及容量修复报告，核对本地最新实现。本轮仅新增本报告；未修改代码、配置或运行记录，未连接 VPS、部署、调用真实模型或操作真实实例。旧报告中的平台状态属于历史采样，不代表当前实例清单。

**结论：实例管理应当是普通 Run 与持续比赛 Run 共用的基础能力；当前库存核对、手动安全关闭和整题完成后的自动关闭确实共用，但两项能力都不能标为“完整闭环”。已有持久化与交叉核对，仍有库存更新/召回缺口；容量满时主要是拦截创建，没有自动形成“候选判断—依赖收敛—关闭确认—继续创建”的恢复流程。**

## 八项结论

| 问题 | 当前结论与源码依据 |
|---|---|
| 1. 能否完整识别自己开启过的实例？ | **部分实现。** 创建成功的 UUID、操作和 Session/Run 归属落台账；库存能结合列表与精确 GET。但新建实例未立即并入库存，比赛/题目字段可能缺失，扫描有界，不能保证 Main 始终获得完整当前库存。`tools/ctfy.py:235–241,319–366`；`tools/ctfy_inventory.py:70–168`。 |
| 2. 普通/持续、压缩、恢复后是否有效？ | **底层记录均有效；最新决策视图有条件有效。** 库存来自业务表，不随消息压缩删除；同 Run 恢复会重装已有库存观察，而非自动刷新真实状态。新 Run 只有触发库存查询才跨 Run 重建。`ctfy_inventory.py:43–86`；`agent/middleware/working_context.py:19–27`。 |
| 3. 满额后能否主动安全释放？ | **未完整实现。** 满额直接记录 failed/not_applied 并返回；没有调用关闭、取消依赖或调度原创建请求。`ctfy.py:279–291`。 |
| 4. 缺少什么？ | **程序恢复流程、可靠依赖关系、结构化资源去留决策均缺。** Main 能看到部分占用实例和阻塞信息，但只有通用 `release_policy`，没有可证明安全的候选评估与执行闭环。`ctfy_inventory.py:65–68,168,172–202`。 |
| 5. Run 级检查是否过于保守，能否缩小？ | **对并行题目偏保守，但现在不能直接缩小。** A 已暂弃、B 的 Worker/Job 仍活动，也会使关闭 A deferred；目前无强制、完备的实例访问绑定，不能把“没有关联字段”解释为“没有依赖”。`ctfy_cleanup.py:69–89`；`contracts/delegation.py:41–49`；`domain/agent_delegations.py:123–132`。 |
| 6. 是否需要持续模式？ | **不需要。** 工具暴露由 CTFy 配置/平台目录决定；start/list/stop 和整题完成关闭均无持续模式门槛。持续模式除自然 END 接续外，还增加比赛结束时本 Run 实例批量收尾；这不是通用实例管理的必要条件。`tools/registry.py:157,189,204`；`ctfy.py:279–327,435–450`；`runtime/continuous.py:131–141`。 |
| 7. 最小需改哪里？ | 修正原库存投影及刷新；补充原台账中的容量恢复意图、资源去留和依赖评估；复用原 `close_instance`/后台核对；通过既有任务唤醒机制继续原创建操作。详见下文，不新增模式或管理器。 |
| 8. 会影响哪些机制？ | 工具反馈、Main 可见上下文及后续 start/stop 行为会变化；若支持 A/B 并行下精确释放，还需改变 Worker/Executor 的资源授权与派发校验。不能靠热替换、改旧 Checkpoint 或更换 operation_id 绕过。当前审计不实施。 |

## 能力一：台账、查询与 Main 可见信息

真实链路为：`ctfy_call_tool → prepare_operation → 创建前 inventory/start_blocker → 平台 start_instance → 保存 instance_id/回执 → ToolMessage → 下一轮 WorkingContext/ContextBuilder`。

- **台账层已具备。** `prepare_operation` 记录真实调用参数、Run/Session、请求摘要与稳定操作身份；创建返回顶层有效 `id` 才写入 `result_snapshot.instance_id`，先持久化平台回执，再落原响应工件/VPN 结果。失败响应保存失败不会授权重放平台创建。依据：`tools/remote.py:48–91`、`tools/operation.py:60–75`、`ctfy.py:338–382`。
- **归属元数据并非总是齐全。** challenge_id/competition_id 来自调用参数；`competition_id()` 从持续配置或历史调用推导出的 ID 没有回填本次创建的 execution_context；team_id 主要在核对视图/原响应中，未统一归一。UUID 格式异常会记录诊断，不能生成可精确查询的身份。`ctfy.py:239–241,279–285,338–346`。
- **查询层已具备。** 同一所有者的历史台账与平台列表按 UUID 合并，精确 GET 核对比赛和本队，同题多个 UUID 独立保留。列表空而 GET ready 会产生 `list_missing_live_instance`，不会误释放。starting/ready/stopping 计占用；404 为 absent，明确 stopped 为停止，查询失败为未核实并保留历史观察。**404 无法进一步证明是过期、主动关闭还是其他不存在原因；未识别的状态也不能断言已释放。** `ctfy_inventory.py:78–164`；`execution/ctfy_mcp.py:303–329`。
- **进入 Main 的通路确实存在。** `WorkingContextMiddleware` 从数据库取本 Run 最新观察；`ContextBuilder._copy_working/_compose_context` 保留库存字段并序列化进模型上下文，manifest 也记录该视图。因此不只是后台台账。`working_context.py:22–27`；`context_builder.py:52–54,331,402–434`。

**已确认的更新缺口：** start 返回的 `instance_inventory` 是派发前查询结果，成功后的新 UUID 仅另写 `instance_id`，没有合并/重查库存。故紧接的模型调用可同时看到“工具刚创建成功”和“WorkingContext 库存尚无该实例”。如果随后压缩了工具消息，Main 不能仅靠该库存完整召回新实例。直接 get_instance/status、stop 回执及后台 closed 更新也不刷新该库存字段；`abefore_model` 只读已有观察，不进行平台刷新，旧 ready 可长期保留。

下一次 start/list 会触发重新核对；30 秒缓存也会因相关台账的新更新失效，**但缓存失效不等于每轮自动刷新**。同 Run 恢复保证旧证据仍在，不保证当前状态实时正确。来源：`ctfy.py:281,319–327,342,453–456`；`ctfy_inventory.py:58–68,107–113`；`ctfy_cleanup.py:113–118,244–252`。

另有限制：最多读取 129 条候选台账、32 个 UUID/一页列表，超界标记 incomplete；Main 只收到前 8 项，未提供该核对视图的专用分页或完整工件引用。平台列表本身不可信时，无台账 UUID 的实例无法凭空发现。`ctfy_inventory.py:65–68,85,128–130`。

## 能力二：关闭工具可用，但容量恢复未闭环

| 环节 | 已实现程度 |
|---|---|
| 发现容量不足 | 有：已知满额、未核实库存、同题已有实例、未决操作均可阻断创建；明确容量拒绝且库存未变化时继续拦截。 |
| 列出占用与候选 | 有 UUID、题目、来源、状态/时间等观察；没有 `retain/release/needs_review` 的可信决策及逐项依赖证明。按创建时间、切题或网络静默推断可释放不成立。 |
| 优先复用 | 有“已有同题实例需核对”的阻塞；没有自动确认、选用有效实例并完成所需连接准备的流程。 |
| 依赖安全收敛 | 无容量专用流程。已有 `cancel_delegated_task` 等入口，但需要 Main 主动调用并等待权威停止确认，取消请求本身不代表退出。 |
| 关闭实例 | Main 调用 stop_instance 可进入 `close_instance`；不要求实例由当前 Run 创建，平台权限仍由服务端决定。整题判题明确 fully_solved 后有通用自动关闭。 |
| 确认释放 | 有：仅明确 stopped/404 才 closed，stopping 为 pending；关闭回执持久化后至多 6 次短间隔 GET，后续后台只读核对 pending/unknown。父工具 succeeded 可能仅表示 pending 已受理，不能据此外推容量释放。 |
| 继续创建 | 无容量恢复自动接续。需要 Main 再次进入工具路径；不发 stop 或一直 deferred 时，可以无限期停留在容量阻塞。拦截重复平台 POST 不代表已消除模型空转。 |

依据：`ctfy_inventory.py:172–202`；`ctfy.py:279–300,435–450`；`tools/delegation.py:114–121`；`ctfy_cleanup.py:47–61,92–190,216–252`；`runtime/runner.py:474–489`。

**关闭安全边界仍有不足，不能把现状称为完备释放判定：**

- `cleanup_blocker` 查当前整个 Run；`_other_active_user` 按其他非终态 Run 的显式 UUID 记录阻止关闭。后者既可能因旧使用记录而过度阻塞，也不能证明其他 Worker 没有通过文本、文件、共享网络使用该实例。
- 现有委派合同有目标、证据引用、附件、Scope/Policy、工具权限及 generation/control_version；没有受执行层强制的实例访问集合。Executor resource_id/Job/delegation 关系也不等同 CTFy instance_id 的完整使用关系。只加一个模型填的 instance_refs 字段不够。
- 稳定关闭 key 的查询及操作去重按 Run；不是全队/跨 Run 的唯一关闭租约。另一个 Run 终态后，直接 stop 入口没有完整的跨 Run unknown 关闭核对；不能宣称换 Run 仍有全局最多一次保证。`ctfy_cleanup.py:51–61,96–108`；`tools/operation.py`；`tools/runtime.py:34–61` 的锁是内存对象，不是持久化的跨 Run 实例锁。此为静态风险条件，本轮未复现危险操作。
- 后台核对仅处理 pending/unknown，不会自动收敛 Worker、重试 deferred 关闭或派发后续创建。新能力若复用后台入口，必须显式补足这部分，不能只改状态名称。

持续模式的额外批量收尾仅选当前 Run、成功创建且 execution_context.competition_id 匹配的记录；若比赛 ID 仅靠策略推导、没落入该字段，可能遗漏。普通 Run 没有该“比赛结束批量收尾”入口，但仍有通用单实例关闭及整题完成自动关闭。这是**通用生命周期不完整，而非必须再开一种模式**。`ctfy_cleanup.py:193–213`；`runtime/continuous.py:131–141`。

## 最小改造建议（仅设计）

1. **先修库存一致性。** `ctfy_call_tool` 成功创建、精确查询、关闭核对后，按现有操作身份记录归一化的实例事实；补齐已验证的比赛/队伍/题目/来源。`inventory/latest_inventory` 从原创建/查询/关闭记录派生统一视图，不能只读最近一次创建前快照。WorkingContext 每轮重装台账视图，标明 freshness；平台 GET 采用有界失效刷新，不每轮轮询。提供分页或完整视图工件引用。普通/持续共用。
2. **将容量恢复意图纳入原操作台账。** 在现有 `ctfy_call_tool(start_instance)` 分支形成有界的 `核对→复用或等待释放→确认释放→继续派发` 阶段，记录原请求身份、观察指纹、阻塞原因和下一步；重启可重建，不开新 Run、不另造 Agent 循环或库存状态表。Main 决定业务去留，程序负责推进已获授权且可证明安全的恢复动作，而不是反复要求模型临时想到 stop。
3. **分开“业务不要了”与“执行上能停”。** Main 通过原工具入口明确候选的保留/释放意图与原因；切题或计划放弃只是输入，不直接成为安全证明。程序核对本队/比赛、shared、其他使用者、未知副作用与真实退出状态。短期只对明确不再需要、在现有保守检查下已无依赖的实例自动执行；证据不足继续 blocked/deferred，不自动取消无关 B 任务。
4. **要支持 A/B 并行精确回收，再补强制依赖关系。** 复用委派授权快照、执行上下文与 Executor 台账，建立经宿主核实的实例引用和访问限制；覆盖 Worker、Job、长期资源及共享 VPN，不仅登记模型声明。使用原撤销/取消入口阻止新增依赖并等待真实停止，必要时加资源修订号/fence 防止旧 Worker 再访问。缺任何链路时保留 Run 级兜底。这涉及执行授权合同，不能伪装成只改 cleanup 的小修。
5. **收口到原关闭机制。** 修改 `cleanup_blocker/_other_active_user/close_instance/reconcile_instance_closures`，补跨 Run 的实例级关闭协调及原未知回执核对；网络请求不放数据库长事务内。保留稳定身份、先落关闭意图再派发、unknown 只 GET。明确 stopped/404 后重新核对库存和容量、检查控制版本，才允许原创建意图的一次合法派发；无变化/无安全候选则等待，不高频重试。后台对各独立安全意图分别推进，不能因一个未知实例阻塞全部无关工作。

**职责分界：** Main 选择当前目标、复用哪个实例、哪些工作可暂存、是否明确释放；程序保证事实新旧一致、权限/依赖检查、撤销后不再派发、关闭幂等、容量核对与恢复意图持久化。没有 Main/任务层的资源去留依据且无法证明实例不需要时，程序保持阻塞是正确行为，不能保证任意满额都能自动解除。

## 证据与交付边界

已阅读现有 `test_ctfy_inventory.py` 和 `test_ctfy_cleanup.py`；前者使用普通 Run 的 `box_for`，未配置持续模式即可核对/拦截，后者覆盖幂等关闭、unknown 不重发、停止中待核对和其他 Run 使用者阻断。容量修复报告记载 Windows/VPS 分批 77 项核心通过，属于**既有 Mock/隔离证据，本轮未重跑**，不能证明自动容量恢复已经存在。

本轮仅额外执行 **1 个无网络、无数据库的 Mock 上下文渲染检查**：库存 UUID 确实由 `_compose_context` 纳入模型上下文，通过。未调用模型或真实平台。该检查不验证库存时效、依赖完整性或容量恢复。

建议后续最少补验：成功 start 后下一轮即见新 UUID；关闭后旧 ready 被失效；压缩/同 Run 恢复重新装配；普通/持续同样满额恢复；A/B 依赖可证明与不可证明两分支；跨 Run unknown stop/重启不重发；stopping 不释放容量、closed 后只派发一次原创建。当前只读审计不实施这些改造或新运行模式，不改 Checkpoint、Executor、Worker 和既有幂等记录。
