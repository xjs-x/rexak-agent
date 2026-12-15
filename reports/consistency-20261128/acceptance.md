# Work Item 并发一致性与取消语义修复

实施于 2026-11-28，最终核验与交付于 2026-11-29。以当前未提交工作树为准。

## 结论

审查指出的取消重新入队、旧 finish 回执清错绑定、取消提前终态、宿主撤销窗口及三组锁倒置均有具体成立条件。本轮完成修复。原子创建、默认独立调度、持久身份、证据归属及 Main/Worker 链路回归通过，建议阶段性冻结 Work Item 基础机制。

Python 完整隔离回归 1424 passed、3 skipped、6 deselected。最终专项 16 passed，包括全套收集之后补充的正常释放再调度和非法回调阶段两项。Worker 原生 72 passed、1 skipped。真实 Node/A2A/Kali 两项通过。最终真实模型 Mission 完成。

没有新增持久状态、表、迁移、调度器或重试机制。前端及冻结的上下文、缓存、压缩源码未编辑。历史运行、数据库与未提交工作保留，未 commit/push。

## 问题、复现和修复

| 问题 | 最小复现及修复前后行为 | 实际修改 |
|---|---|---|
| cancelled 被 release 重新入队 | 默认创建并认领，取消后同一认领者 release。原实现只拒绝 running，可将 cancelled 改为 queued。修复后只允许 claimed 释放，取消项 release 返回拒绝，reserve 返回 None。正常 claimed 释放后仍可 reserve | domain/work_items.py 的 release |
| 旧 finish 清除其他绑定 | 同一工具实例执行 finish(A)、原子创建 B、再次 finish(A)。原客户端收到任何成功 finish 都清空绑定。修复后按请求工作 ID 与当前 active.id 匹配才清理。测试继续通过 remoteTools 发出 bash begin，回调仍携带 B | worker/src/work-items.ts |
| 取消提前终态 | 内联 Attempt 存在 pending 叶子 Operation 时，通过 Work Item 入口取消。原实现立即发布 cancelled。修复后复用 unresolved_operations，Attempt 为 cancel_requested，Work Item 保留 running。叶子确认终态后再次结算可发布 cancelled。finish 在取消中或仍有未结算叶子时拒绝 | domain/work_items.py、work_item_inline.py |
| 撤销后的旧创建请求 | 初始工具授权通过后暂停在写事务授权入口，另一事务仅撤销宿主，Mission 保持 active，再恢复普通或内联 create。原写路径仅检查成员身份，可能留下工作。修复后持锁读取新宿主并复用现有 guard，两种创建均拒绝，Work Item 数量为零 | domain/work_item_channel.py |
| 非法回调阶段 | 工作工具回调使用 settle 可以绕过上层非 settle 授权检查。现有 Node 工具固定发送 step。修复后 Work Item 通道明确限定 step | domain/work_item_channel.py |
| finish 与直接取消的终态覆盖 | 新竞争测试曾得到 Attempt=cancelled、Work Item=completed。原因是 cancel 在初次 read 后等待锁，finish 已先提交，cancel 获锁后仍覆盖终态。修复后在锁内复核现有终态并直接返回 | domain/agent_delegations.py |

取消请求继续沿用既有本地请求、远端核对、Operation 结算层次。专项用例通过 Fake Executor 制造 pending 操作，再显式模拟叶子终态后重新结算。该用例验证状态语义，实际 Executor 联调用例另列。取消请求本身不构成工具已实际停止的证明。

## 事务与锁顺序

统一复用现有行锁前缀 Session → Mission，之后进入各业务路径的 Run、宿主、Work Item、Attempt 及 Operation 记录。对同一 Mission 的相关写事务，公共前缀在进入后续锁集合前串行裁决。网络提交和 Executor 等待仍在短事务之外。

| 审查中的倒置 | 旧 SQL 边界复现 | 修复后的实际入口与状态检查 |
|---|---|---|
| Runner Mission → Session，对比 Main Session → Mission | 两连接分别持有首行，事件屏障后请求对方行，真实 PostgreSQL deadlock detected | reserve 使用共享作用域锁，随后预留。与 Main decide(complete) 竞争结束后 Mission 为 completing，若存在 Attempt，它有取消请求，最多一个 Attempt |
| 额度 Work Item → UPDATE Mission，对比内联 Mission → Work Item | UPDATE 同样取得 Mission 行锁，相反行锁顺序构成真实环 | Worker 叶子事务先取得共享作用域，再锁 Run、准备 Operation、扣减。与 activate 竞争后仍是同一 Attempt，工作 running、operations_used=1 |
| finish Work Item → Attempt，对比直接 cancel Attempt → Work Item | 两连接持有 Work Item / Attempt 后交叉请求，触发真实环 | Delegation 结算及取消先取得公共作用域，再锁 Attempt。与 finish 竞争后 Work Item 与 Attempt 同为 completed 或 cancelled |

旧序复现测试执行与旧源码相同的行锁顺序，属于隔离 SQL 事务复现，未把当前业务函数临时改回旧实现。修复后入口测试在第一条事务已持有作用域锁时，通过 SQLAlchemy before_cursor_execute 观察另一入口发出竞争的 Session FOR UPDATE，再放行持锁事务，检查最终记录。两个部分使用确定性事件屏障，均无随机 sleep。

`_locked_delegation` 同时用于现有终态投影、unknown/取消及后台独立提交状态处理，避免其他结算入口继续先锁 Attempt。Worker 叶子派发在公共锁内再次检查宿主和当前内联归属，取消或切走后的旧归属不能继续创建新的叶子操作。

## 文件范围

| 文件 | 修改内容 |
|---|---|
| src/agent_workbench/domain/work_items.py | 共享 Session/Mission 行锁、release 来源状态、取消待结算语义 |
| src/agent_workbench/domain/work_item_channel.py | 写入时复用 guard、限制阶段、所有变更路径复用授权入口，新建分支跳过 find_active |
| src/agent_workbench/domain/work_item_inline.py | 复用公共锁、取消请求停止活跃归属、finish 检查未结算叶子及取消意图 |
| src/agent_workbench/domain/agent_delegations.py | 结算取锁前缀、取消持锁后终态复核 |
| src/agent_workbench/domain/worker_tools.py | 叶子事务取锁顺序、当前宿主及内联归属复核 |
| src/agent_workbench/runtime/work_items.py | 独立预留、提交及结算取锁顺序 |
| worker/src/work-items.ts | finish 仅清理对应绑定 |
| tests/integration/test_inline_creation.py | 顺序状态、撤销屏障、三组旧 SQL 死锁、三组修复后入口竞争、pending 取消及阶段测试 |
| worker/test/work-items.test.ts | 同实例 A/B/旧回执及后续远端请求归属 |

完整工作树还包含前几轮未提交改动。本表列本轮实际触及范围，不能用对 Git HEAD 的总 diff 作为本轮净改动量。最终文件哈希保存在 source-manifest.json。

## 测试与失败记录

| 命令或实际范围 | 结果 |
|---|---|
| uv run pytest tests/integration/test_inline_creation.py::test_cancelled_work_cannot_be_released -q --tb=short | 修复前 1 failed，明确 release 返回了成功，日志 work/consistency-before.log |
| Node 单工具实例旧 finish 复现 | 修复前 1 failed，active.id 从 inline 被清空。修复后原生套件通过 |
| 初版入口竞争测试 | finish_cancel 发现 Attempt cancelled / Item completed。补上取消持锁终态复核后通过，日志 work/consistency-special.log |
| uv run pytest tests/integration/test_inline_creation.py tests/integration/test_work_item_continuity.py tests/integration/test_work_items.py -q --tb=short | 36 passed、1 dedicated Executor skip，work/consistency-final-focused.log |
| uv run pytest tests/integration/test_inline_creation.py -q --tb=short | 最终 16 passed，29.05 秒，work/consistency-barriers-final.log |
| uv run pytest tests/unit tests/integration -m "not real_model and not real_executor" -q --tb=short | 1424 passed、3 skipped、6 deselected，730.18 秒，work/consistency-release-python.log |
| Worker node --import tsx --test --test-concurrency=1 test/*.test.ts，专用 PostgreSQL | 72 passed、1 skipped，共 73，work/consistency-node.log |
| Worker tsc / tsc --noEmit | 通过 |
| 真 Node/A2A/Kali test_inline_live_node_kali.py + test_work_item_live_loop.py | 2 passed，59.98 秒，work/consistency-executor.log |
| uv run pyright | 0 errors，work/consistency-pyright.log |
| uv run ruff check src tests migrations work/consistency_delivery.py | All checks passed，work/consistency-ruff.log |
| uv run ruff check . | 26283 项既有问题，work/consistency-ruff-all.log |
| uv run python scripts/check_encoding.py | UTF-8 无 BOM 通过，892 文件，work/consistency-encoding.log |
| Web tsc --noEmit、Vitest、Vite build | 82 passed / 14 files，类型与构建通过，保留大 chunk 警告 |

Python 三项跳过为可选 tsec_benchmark 缺失、两项 Windows 符号链接权限。六项真实模型/Executor 用例按标记排除，相关链路单独验收。Worker 跳过项是要求专用 DDL 故障注入数据库的 schema failure 用例。

实施期间有一次未结束的完整回归因继续修复而中止，没有计为通过。初版静态检查发现读取接口参数和 UUID 可空类型问题，均已修正并重新检查。代码编写过程中一次辅助编辑命令因默认终端编码读取失败而在写入前退出，随后以显式 UTF-8 完成。最终编码检查通过。

## 真实协作与证据

使用现有 bailian / deepseek-v4.1-flash-1017 绑定。调用官方 AgentRunner.serve、Mission、A2A、Pi Worker、真实本地 Kali、Artifact、report_finding、MissionEvent 和 Main。两轮均在新隔离数据库和工件根完成，任务素材为书单与排期合成数据。它们是明确要求能力的受控场景，本轮未重新测量自然 Work Item 选择率。

| 批次 | Main 调用 | Main 输入/输出/缓存读取 | Worker 调用 | Worker 输入/输出/缓存读取 |
|---|---:|---|---:|---|
| 第一轮增量版本 | 9 | 353155 / 8285 / 310912 | 18 | 187317 / 8122 / 155520 |
| 最终功能版本 | 15 | 737560 / 11993 / 654592 | 20 | 204292 / 12499 / 172416 |

本轮合计 Main 24 次、Worker 38 次。用量取持久 model_calls 与 Worker metrics，逐条记录在 audit.json 和 final/audit.json。两轮 Mission 都 completed，四项 Work Item 全部 completed 且各一个 Attempt。第一轮在后续边界修正前运行，因此最终功能版本另行执行了第二轮。

最终 Mission 为 775ea5df-fc76-46b0-a3a1-b3c3efd818c3，数据库 workbench_evidence_verify_b6d71d68af6d4cbb83f0f316bccaa9dc。内联项 0c9c235b-dd5e-4cdb-938c-30383af69372，对应 Attempt f27919c4-218a-5006-a315-6d0a48b2e3f1。默认独立项 09a6acc4-728c-4290-9d2d-32cd85374278，对应 Attempt 94b17e0d-48f9-59e4-8972-f7273aac8b44。两者分别沿用宿主上下文、建立独立上下文。

最终模型出现一次 report_finding 引用拒绝，原文为 Finding reference was not read or produced by this Worker。模型继续读取证据并成功上报，拒绝回执保留。最终两条被接受的候选发现均有 Main delivered_at，第一轮另有一条交付。候选信任标记保留。

最终内联 finding ba5d2484-429d-5619-82ee-3f3dfe2b3140 引用的两份输出 173ca581-4874-5507-81c1-b535ac7bddf6、78151154-22cd-59fb-af4a-7e85f96926fd，其原件哈希、source_operation_id、内联 Attempt 和 Work Item 均匹配。evidence_reads 的原件哈希亦复核通过。详细记录见 final/audit.json。

没有 Work Item 创建、激活竞争拒绝、重复 Attempt 或取消回避。模型在正常执行链路完成任务。未用真实模型制造事务死锁，负面并发由 PostgreSQL 屏障测试验证。

## 交付核对与复杂度

原桌面 start-workbench.cmd 以独立空库、data_root、API-only、no-recover smoke 实际进入并退出。数据库、SSH、Executor 和 A2A 检查通过。delivery.json 中日常会话、运行、工件、模型调用数量及非终态运行记录前后相同。

Kali 27 个安装文件与本地哈希一致，executor_id=kali-docker-01、capabilities_version=2，boot_id=11-73ff71c9e7a1 保持。检查时 active_jobs=1，原执行端保留运行。未恢复历史任务。

新增的两个私有辅助入口只复用现有行锁和 guard，分别集中写事务授权与 Delegation 取锁。新建分支已去除无意义 find_active 查询。公共作用域锁会使同一 Session 的相关短写事务串行，这是为消除已确认取锁环而选择的实现范围。网络等待保持在事务之外。没有追加固定模型步骤、自动重试或平行任务记录。

## 最终 A–G

- A：cancelled 不能再被 release 重新入队，正常 claimed 仍可释放并调度。
- B：旧 finish 只清理对应工作，B 的绑定和后续请求归属保留。
- C：有未结算叶子时保留取消请求，真实结算后才发布取消终态。
- D：旧请求在写事务内重新检查宿主，撤销后普通和内联创建均拒绝。
- E：三组旧锁序已在 PostgreSQL SQL 边界复现，修复后的入口屏障测试通过，最终状态和额度一致。
- F：原子创建、独立调度、来源归属及真实 Main/Worker/Executor/finding 链路通过。
- G：建议阶段性冻结。已证实的本轮 P1 问题均有修复和回归证据，后续工作进入真实任务能力评估。

冻结结论针对当前受测路径。真实链路的 finding 引用拒绝、静态检查历史问题、DDL 专用环境跳过及 SQL 复现/受控模型证据边界已在本报告列明。没有尚未完成的本轮 P1 修复项。
