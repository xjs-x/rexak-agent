# Work Item 创建与内联执行竞争修复（2026-11-28）

## 结论与边界

已提供可选的 `work_item(action="create", start_inline=true, objective=...)`。它在现有数据库事务内创建工作并绑定当前有效宿主；成功返回后可直接执行，不再依赖第二次 activate。省略或设为 false 时保留原独立调度行为。没有新增表、迁移、状态、工具、调度器或模型行动规则。

本轮以当前未提交工作树为准，仅修改四个生产文件及相关测试。既有 Main/Worker/任务台改动和历史数据保留。上下文投影、缓存、压缩、MissionEvent/A2A 协议、Executor 实现及前端源码没有编辑。未 commit/push，未访问外部目标或赛事 VPS。

## 1. 实际根因与时序

阅读 AGENTS.md、decisions/0030、0031、implementation-status 和上一轮 collaboration 验收，沿实际源码复核：

1. 原 Worker create 在 work_item_channel 的事务内调用 work_items.create，默认建立提出者 Claim，提交后状态为 claimed。
2. ready_for_attempt 把 queued 和 claimed 都视为可独立执行候选。Claim 表示责任，不表示为当前 Pi 保留内联执行权。
3. Runner.reserve_attempt 在事务内依次锁 Mission 和 Work Item，检查未结算 Attempt、授权、执行槽位及额度，建立稳定身份的独立 Attempt，并将认领归属转到该 Attempt。
4. 原创建者的后续 activate 是另一次请求、另一个事务。如果 Runner 先完成预留，认领及执行归属已经变化，activate/release 被拒绝是合法一致性保护，却没有落实创建者此前未能表达的内联意图。
5. 既有工具只有 create 后 activate；没有原子表达“创建并由当前上下文立即执行”的调用方式。仅修改提示或延迟调度无法关闭两个事务间的窗口。

另一个实测边界：旧 activate 只检查当前宿主的内联 Attempt 与 Claim，若独立 Attempt 尚未结算而 Claim 已过期，可能允许新建第二个内联 Attempt。新增测试固定构造此顺序，并以未结算 Attempt 检查封堵；租约过期不能代替执行结算。

取消边界还稳定复现了锁倒置：原内联通道先锁宿主，再锁 Mission；Mission 收尾先锁 Mission，再批量锁宿主。屏障测试触发真实 psycopg.errors.DeadlockDetected，日志 inline-create-cancel-before.log 保留。最终把内联 create / activate / finish 的现有锁顺序统一为 Mission → 宿主，再进入原有领域逻辑。没有增加锁种类或重试；Mission 收尾先取得锁时，创建返回明确拒绝且无新工作。

## 2. 最小设计与接口语义

| 调用 | 结果 |
|---|---|
| create，省略 start_inline / false | 原样发布持久工作，默认 Claim 不阻塞 Runner 独立启动 |
| create，start_inline=true | 同一事务调用既有 create + activate；返回 work_item、attempt_id、当前额度和目标背景，Worker 更新现有 ActiveWorkBinding |
| activate 已存在的工作 | 保留既有路径；额外拒绝其他尚未结算 Attempt，防止过期 Claim 导致双重执行 |
| finish | 只结算指定内联项；不结束宿主 |
| deactivate | 返回宿主；保留该内联 Attempt 的既有可恢复语义 |

原子性的关键是提交可见性：Runner 查询不到尚未提交的新 Work Item；提交后该项已为 running 且存在内联 Attempt。Runner 的现有 ready-state / unresolved-attempt 检查即可排除它。两路径继续复用 Mission → Work Item 行锁；内联通道在 Mission 锁之后取得宿主行锁，没有额外锁服务。

执行意图加入原创建请求 digest，仅 true 时增加字段，旧调用的摘要不变。同一幂等键改变意图明确报冲突。活跃创建回执重放返回原 Attempt；已经 deactivate 或 finish 后重放 create 只返回现状，不重新激活。绑定失败时工作及 Mission 额度分配一起回滚，不留下意外可调度的“半创建”工作。确实希望改为发布独立工作时，由模型另作选择，不自动 fallback。

限制保持原样：一个宿主同一时刻只有一个当前内联绑定；已有其他活跃项时新内联创建明确失败并整体回滚。省略 start_inline 的旧 create→activate 仍可能与独立调度竞争；需要立即自己处理时应使用明确的新意图。没有强制任何工作必须内联。

## 3. 本轮修改文件

| 文件 | 本轮修改 |
|---|---|
| src/agent_workbench/domain/work_item_channel.py | 校验可选 bool，在现有事务组合创建与内联绑定，处理回执重放，统一内联通道锁顺序 |
| src/agent_workbench/domain/work_items.py | 可选执行意图纳入创建幂等摘要；旧调用摘要保持不变 |
| src/agent_workbench/domain/work_item_inline.py | 排除其他未结算 Attempt，保留原 Attempt 复用与结算语义 |
| worker/src/work-items.ts | 同一工具增加可选参数与简洁说明，成功创建绑定已有 ActiveWorkBinding |
| tests/integration/test_inline_creation.py | 新增四个真实 PostgreSQL 确定性并发/幂等/收尾竞争测试 |
| tests/integration/test_work_item_continuity.py | 原有证据、finding、切回及停止边界测试改为直接原子创建 |
| tests/integration/test_main_pruning.py | 复用已有隔离 fixture，避免全库调度读到其他用例遗留 Mission |
| worker/test/work-items.test.ts | 参数透传、绑定、默认创建、拒绝、deactivate、终态回执的原生测试 |

验证辅助脚本 work/inline_creation_live.py、inline_creation_audit.py、inline_creation_delivery.py 和本报告只用于验收；它们不是新运行时服务。

## 4. 并发与状态验证

测试使用本次 pytest 独占 PostgreSQL 数据库，真实事务；A2A/Executor 替身与真实模型证据分别列示。

- 固定旧顺序：普通 create 提交 → Runner 预留成功 → Claim 过期 → activate 被明确拒绝；数据库恰有一个 Attempt。旧独立发布仍然可执行。
- 原子创建设置事件屏障，暂停在 create 完成但 activate 尚未执行、事务未提交的位置；并行 Runner 对已知工作 ID 预留返回 None。提交后四个并行预留仍全部返回 None，只有一个内联 Attempt，context_id 与宿主相同。这不是随机 sleep 碰运气。
- 两个有效宿主并发 activate 同一未认领工作，恰有一个成功；Runner 无法另建 Attempt。
- Mission 在创建请求到达、尚未锁 Mission 时开始收尾并请求取消所有 Worker；旧代码固定触发死锁，最终代码无死锁且创建拒绝，宿主取消意图保留，无新 Work Item。
- 重放同一创建请求不增加 Attempt；同键改变意图拒绝；第二活跃项失败后 Work Item 数量及共享额度不增加；deactivate / finish 后重放不重开，宿主仍 working。
- 连续性用例覆盖原子创建后的 Operation/Artifact/finding 来源、10 条上报分页、finish 后宿主工具继续执行、暂停授权失效。原有取消结算、重启预留恢复、Claim 释放、共享额度和 Main 休眠测试继续回归。
- 真 Node/A2A/Kali 两项单独集成测试通过。该组使用脚本模型验证既有 activate 路径与实际工具执行，不能称为模型自主行为；新 create 意图另由下述真实模型验证。

首次两次全套均为 1412 passed / 1 failed / 3 skipped / 6 deselected，失败是新测试留下待提交独立 Attempt，被后续全库调度测试算作第三项。补齐新测试与 Main 全局调度测试的既有隔离 fixture；顺序定向回归 14 passed，随后完整 1413 passed。修复期间中止过一次尚未完成的全套，不计入通过数量。进一步加入锁倒置复现并修复后，四模块定向组为 31 passed / 1 dedicated Executor skip；最终完整回归结果见第 7 节。

## 5. 真实模型协作验收

使用现有 bailian / deepseek-v4.1-flash-1017 绑定及生产参数，没有改变温度、超时、并发、授权或资源控制。真实 AgentRunner.serve(poll_interval=1)、独立 API、编译后的 Pi Worker、A2A、Docker Kali Executor、Artifact、report_finding、MissionEvent 和 Main 均参与。每组新数据库、Session/Mission 与独立工件根，不恢复历史任务。未设额外调用次数、token 或 Mission 总时长上限。

### 书单与排期场景

数据库 workbench_evidence_verify_3dccbb5c1bf341afb01e4ba76dbe7fa9；完整证据 bookkeeping/live.json 和 bookkeeping/audit.json。

| 场景 | Mission | Main 调用 | Worker 调用 | 结果 |
|---|---|---:|---:|---|
| 自然协作：合成书单和排期差异 | 7fbca29e-0bc0-4e84-8723-1c9d8801b2f1 | 9 | 4 | 两次直接委派完成；未创建 Work Item；Mission completed |
| 明确能力：保留书单上下文产 CSV，另发排期表 | 42d94658-80d3-4555-95e8-35cad1e63432 | 8 | 16 | 内联、独立各一项完成，宿主均完成；Mission completed |

自然场景中没有要求创建 Work Item，两个窄局部目标直接完成是合理选择。能力场景明确要求新接口，因此只能证明模型正确理解并执行该受控意图，不能证明自然情况下更常选择创建。

- 内联项 ba0755ec-6403-46bd-97c2-e2a2a70c7da9，Attempt 18cc0ff4-4224-5606-be9c-0e9a0e010751。真实 create 参数含 start_inline=true，直接执行、report_finding、finish，未另调 activate。
- 独立项 f6b15afe-250e-47a5-95d8-1aaaf7b26a7a，Attempt 902d7ef9-8b9d-5396-8573-b4338151a1b2。真实 create 省略 start_inline，无 release/activate；官方 Runner 日志记录独立启动，最终完成。
- 两项 attempt_count 均为 1，最终 Claim 指向各自 Attempt；没有拒绝回执、取消、重复工作项或双重执行。Runner 在全过程持续轮询；真实日志不记录逐项“预留失败”，不能声称真实运行曾针对内联项调用 reserve。相同 ID 的强制竞争由第 4 节确定性测试证明。
- 真实工具为 bash 6 次、work_item 6 次、write 1 次、read_evidence 1 次、report_finding 1 次；另有 Main 的四次 delegate_task、三次 get_delegated_task、四次 read_artifact 等，完整回执保留在 audit.json。
- 候选 finding 43e58896-cf1d-5fe5-afb2-a9c28e9c2f54 于北京时间 21:00:53 交付 Main，verification 仍为 unverified_candidate。app.findings 没有凭此写入 confirmed。
- finding 引用 Artifact 41b9288d-c564-55ba-b5b0-404f838dfba5 和 d2c9e26f-c906-5526-b46e-5663083ecc9d。逐份核验文件 SHA256、source_operation_id、Operation 的内联 Attempt 和 Work Item 均匹配。stdout 含 INLINE_CREATION_OK，CSV 文件也由真实 Kali 生成并解析；摘要没有取代原始工具证据。
- Main 实际查询进度与工作结果、读取工件后完成 Mission。Work Item 的 result_trust=verified 是既有结果归档/协议核验状态，不代表已验证两份原始书单哪一份正确，也不等于原宿主目标自动满足。

### 最终锁顺序版本复验

上述书单组完成后，取消边界测试揭示锁倒置并作了修正，因此最终源码再次通过同一官方链路运行能力场景；没有把修正前的通过记录冒充最终冻结验证。

数据库 workbench_evidence_verify_1ff08c8d16e944f7b5675b4dc21c8ee4，Mission a9cfe41d-81f0-4b59-b9dc-78849c3e031c 最终 completed。证据为 release/live.json / release/audit.json。

- 内联工作 e104095e-9ea7-4a62-9557-8db11f276497，Attempt fd116bbd-1d87-5e6b-98e7-a1eb93315ce8；与宿主 de0da658-9f3d-5e9d-84c8-2831f9309eeb 共用 context_id。默认独立工作 128dbe09-8c34-461b-bed2-c2fae675bd04，Attempt 87bc9572-b447-5059-9711-aea8082572be，由 Runner 启动并使用新的上下文。两项 completed、attempt_count=1，Claim 均指向各自 Attempt；没有取消或 Work Item 创建/激活竞争拒绝。
- Main 7 次、Worker 15 次真实模型调用。Worker 工具为 bash 5、work_item 4、read_evidence 2、report_finding 2、write 1。两次 report_finding 中第一次被已有引用权限保护拒绝：它试图在内联身份引用宿主阶段产生、但尚未在当前身份回读的 CSV 工件。模型随后 read_evidence 回读并再次上报成功，没有新建工作或换 Attempt。
- 接受的候选 finding 6344a270-6220-59fb-8659-83b443756803 于北京时间 21:14:55 交付 Main。内联 stdout Artifact 14fbbfc9-7196-5a76-900b-64a957e8b961 的哈希、Operation、Attempt 及 Work Item 均匹配。宿主 CSV Artifact 7f7804ef-6f3d-56f7-8232-473f2080c87e 通过 evidence_reads 引用，保留宿主原始 Operation 来源，没有伪装成内联输出；回读标记 truncated=true 亦保留。两份原件哈希复核通过。
- 此拒绝是正确的来源校验及模型参数修正，不是新创建竞争；不能把最终这组说成“零工具错误”。Main 读取结果后正常结束，原始拒绝回执保存在 release/audit.json。

### 首轮供应商拒绝，完整保留

数据库 workbench_evidence_verify_15c6bbd3b5ab4b50ab7cf6c6348172a4；blocked-run.json / blocked-audit.json。

首轮合成软件记录场景自然 Mission 完成。能力 Mission 的内联和独立项都已完成，每项一个 Attempt，四条候选发现全部交付；但 Main 收尾调用被供应商 data_inspection_failed 拒绝，Mission 保持 active / waiting_user，Checkpoint 与结果保留。没有自动重试被拒绝输入，也未恢复该任务。随后新建不同的书单/排期无害场景完成验收。

| 组别/角色 | 登记调用数 | 已报告输入 tokens | 已报告输出 tokens | 缓存读取 tokens |
|---|---:|---:|---:|---:|
| 首轮 Main | 15（14 reported、1 unknown） | 500625 | 14573 | 406528 |
| 首轮 Worker | 27 | 238333 | 16822 | 197120 |
| 书单组 Main | 17 | 621769 | 19360 | 551296 |
| 书单组 Worker | 20 | 176105 | 11186 | 145536 |
| 锁顺序修正后复验 Main | 7 | 271949 | 8547 | 236416 |
| 锁顺序修正后复验 Worker | 15 | 132239 | 6426 | 110208 |

本轮共 Main 39 次、Worker 62 次登记调用。供应商拒绝那一次的用量未知，不记为零消耗；表中只求和实际报告值，未报告的缓存写入量也不臆填。前一轮 collaboration 报告的调用量未混入。首轮无 Worker 工具拒绝或取消，首轮唯一未完成的是上游拒绝后的 Main 收尾；最终复验另有上述一次合法 finding 拒绝。

真实测试可核对入口（先按现有本机方式设置 PYTHONPATH 为仓库根，凭据由已有绑定读取）：

```powershell
uv run python work/inline_creation_live.py --real-model --output reports/inline-create-20261128/bookkeeping/live.json
uv run python work/inline_creation_live.py --real-model --scenario capability --output reports/inline-create-20261128/release/live.json
uv run python work/inline_creation_audit.py
```

本轮总计五个新 Mission：四个完成、一个上游拒绝后等待用户。六个 Work Item 全部完成且各一个 Attempt，六条被接受的候选发现全部交付；另保留一次 finding 引用拒绝。重新运行命令会创建新库并消耗模型调用，既有日志和数据库已足够复核，不必为查看结果重新执行。

## 6. 前端、上下文与复杂度

没有前端字段兼容问题：原子创建直接产生现有 running Work Item 和 inline Attempt，任务台已有按 Work Item / Delegation 关联去重、内联 Attempt 不另作独立卡片的读取语义。没有添加新前端状态；Web 既有 82 项测试、类型检查和构建通过。本轮未重做真实浏览器外观验收，没有将上一轮浏览器记录称为本轮记录。

冻结的 Main 上下文、缓存和压缩源码未编辑。取消/恢复继续使用原 Mission 授权版本、宿主 fence、Attempt 结算和 Operation 身份机制。没有新完成评分、自动拆分、固定重试、分布式锁或任务队列。额外 Attempt 查询用于可复现的过期 Claim 并发缺口，不是重复的假设性防御。

## 7. 回归与交付核对

最终冻结源码完整隔离回归为 **1414 passed、3 skipped、6 deselected**，595.50 秒。三项跳过分别为可选 tsec_benchmark 缺失、两项 Windows 符号链接权限；六项真实环境用例不混算进普通回归，相关链路单独执行。原有 Pydantic 测试夹具序列化警告仍保留。最终八个源码/测试文件的 SHA256 见 source-manifest.json，验收后逐份比较未变化。

| 实际命令 / 范围 | 结果 |
|---|---|
| uv sync --frozen --all-packages --group dev | 通过，111 packages |
| uv run pytest tests/unit tests/integration -m "not real_model and not real_executor" -q --tb=short | 最终 1414 passed、3 skipped、6 deselected，595.50 秒 |
| uv run pytest tests/integration/test_inline_creation.py tests/integration/test_work_item_continuity.py tests/integration/test_work_items.py -q --tb=short | 25 passed、1 dedicated Executor skip（真实环境另测） |
| uv run pytest tests/integration/test_inline_creation.py tests/integration/test_work_item_continuity.py tests/integration/test_main_pruning.py -q --tb=short | 隔离修正后 14 passed |
| uv run pytest tests/integration/test_inline_creation.py tests/integration/test_work_item_continuity.py tests/integration/test_main_pruning.py tests/integration/test_work_items.py -q --tb=short | 最终锁顺序版本 31 passed、1 dedicated Executor skip |
| Worker 原生全套 test/*.test.ts（tsx，test-concurrency=1，独立 PostgreSQL） | 72 passed、1 skipped，共 73；未设专用 DDL 故障注入库，跳过 schema failure 用例 |
| Worker：node node_modules/typescript/bin/tsc 与 --noEmit | 通过 |
| 真 Node/A2A/Kali：test_inline_live_node_kali.py + test_work_item_live_loop.py（已有受控模型，真实执行） | 首次 2 passed / 37.49 秒；最终源码再验 2 passed / 35.97 秒 |
| uv run pyright | 0 errors |
| uv run ruff check src tests migrations work/inline_creation_live.py work/inline_creation_audit.py work/inline_creation_delivery.py | All checks passed |
| uv run ruff check . | 26283 项既有仓库问题；未进行无关清理 |
| uv run python scripts/check_encoding.py | UTF-8 无 BOM 检查通过 |
| Web：tsc --noEmit、vitest run、vite build | 82 passed / 14 files；类型与构建通过，保留既有大 chunk 警告 |

主要日志：work/inline-create-release-python.log、inline-create-focused-locked.log、inline-create-cancel-before.log、inline-create-final-python.log、inline-create-ordering-final.log、inline-create-worker.log、inline-create-release-executor.log、inline-create-pyright.log、inline-create-ruff.log、inline-create-ruff-all.log、inline-create-web.log、inline-create-vite.log。

原桌面 start-workbench.cmd 在独立空库及 data_root 下以 --api-only --no-recover --no-browser --smoke-seconds 8 实际通过，含数据库、SSH、Executor 和 A2A 检查。没有恢复日常数据库任务。delivery.json 比较启动前后日常 sessions/runs/artifacts/model_calls 数量和非终态运行记录均相同。

Kali 已安装 27 个 Python 文件与本地 27 个文件哈希完全一致，executor_id=kali-docker-01，capabilities_version=2，boot_id=11-73ff71c9e7a1 保持原实例。检查时 health.active_jobs=1，未强行停止或重启执行端。详见 delivery.json 和 desktop-launcher.log。此处证明隔离入口加载当前代码和执行端一致，未将日常暂停任务启动为验收。

## 8. 最终 A–F

- A：可以，create 可选 start_inline=true，真实 Worker 已正确使用。
- B：可以，在同一事务内完成创建与归属绑定；提交前后竞争已由真实 PostgreSQL 屏障测试验证。
- C：正常；默认 create 的独立工作在官方 Runner.serve 中真实启动并完成。
- D：受测路径避免双重 Attempt、错误证据归属；取消、暂停及恢复沿用既有语义并回归。没有宣称穷尽所有异常排列。
- E：自然协作和明确能力场景通过，最终锁顺序版本的能力 Mission 另行全链路复验通过；首轮一个 Mission 的上游审核拒绝仍保留为未完成，未掩盖。
- F：保持既定架构；仅增加一个可选参数、事务组合及必要未结算 Attempt 检查，未增加强制模型流程。
