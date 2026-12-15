# Rexak Agent 剩余工程问题修复与运行态验收

日期：2026-11-26（Asia/Shanghai）  
仓库：`C:\xjs\rexak-agent`  
本轮未 commit、未 push、未清库、未删除 Checkpoint/Artifact、未访问赛事 VPS 或真实 TSecBench 靶场。

## 结论摘要

- **P0 已修复并完成真实百炼调用。** b-01 的 `Shared model configuration unavailable` 根因是 Worker 模型接口没有把 Mission 行传给共享 guard，Mission 作用域委派被误判为“Mission 已停止”。单 Worker、双并行 Worker 和 Worker 工具链路均通过真实 `bailian / deepseek-v4.1-flash-1017` 完成。
- **P1 已解除 100 条上限。** 服务端改为 `(created_at, id)` 游标分页；新工作台和原生协作助手列表都可“加载更多”，并独立返回当前活跃项。105 个 Work Item、106 个 Delegation 的集成测试通过，前端 100+5 的列表测试通过。
- **P2 已核对启动链路和 Executor。** 在原服务空闲时通过 `start-workbench.cmd` 启动了最新 API、Runner、Node Worker 和前端构建；Kali 容器健康，当前/基线/已安装 Executor 的 27 个 Python 文件三向 SHA-256 完全一致。
- **P0 配置异常 C 仅有分阶段证据，不宣称完成完整 Main 失败事件走查。** 已有 Controller paused-Mission 409、Worker fail-closed/不泄露凭据、真实 Runner 配置异常取消路径测试；未再组织一条完整的“真实 Main 创建 Worker → Worker 配置失败 → Main 收到失败事件”的隔离实跑。
- 本轮保留既有四模块前端，没有新增内部标识符展示；少量改动只涉及任务分页、旧协作助手面板的 ID 文案清理和浏览器测试定位器。

## 1. Worker 故障修复

### 实际根因

b-01 的 Run `d790b338-2180-4091-b277-b81299ca71ac` 的 `config_snapshot.model_binding` 和两个 Delegation 的 `authorization_snapshot` 都完整，模型字段没有丢失；同一 Run 的 Main 完成了 43 次真实模型调用，而两个 Worker 的 Pi 调用均为 0。故障发生在控制器侧的共享模型交付守卫：

- `src/agent_workbench/api/worker_model.py` 原调用为 `guard(parent, run, row, settings)`。
- `guard()` 在 `row.mission_id is not None` 时要求 `mission` 参数；缺省时进入 `Mission 已停止或执行控制版本失效` 的 409 分支。
- Worker 在 A2A 受理后约 0.4 秒请求 `/api/internal/worker-model`，得到 409；Node 侧 fail-closed 后统一显示 `Shared model configuration unavailable`，Pi 模型调用保持 0。

同一调用模式也存在于 `src/agent_workbench/api/worker_skills.py`，会导致 Mission Worker 的技能目录读取同样被误拒，本轮一并修复。

### 修改文件

- `src/agent_workbench/api/worker_model.py`：加载 `MissionRow` 并传 `guard(parent, run, row, settings, mission)`。
- `src/agent_workbench/api/worker_skills.py`：同样加载 Mission 并传入 guard。
- `worker/src/shared-model.ts`：保留 fail-closed，错误信息只增加安全分类（`controller HTTP <status>`、`invalid controller response`、`controller unreachable`），不回显响应体或凭据。
- `worker/test/shared-model.test.ts`：断言 403/无效配置不泄露 fixture Key，且可区分安全错误类别。
- `tests/integration/test_shared_worker_model.py`：新增 active Mission 返回 200、paused Mission 返回 409 的 b-01 回归。

### 为什么能修复两条 Worker

两个 b-01 Worker 都是 Mission 作用域委派。它们都经过同一个 `worker_model` 接口和同一个 `guard`；修复后每个任务都会重新加载当前 Mission，验证 Mission 状态、Mission 控制版本和授权快照，再解析父 Run 的模型绑定。不是针对某个 Worker 或某个模型的特殊分支。

### 安全边界

- 没有把 API Key 写入源码或 A2A 任务包。
- 没有静默切换供应商；配置不可用时继续 fail-closed。
- 没有绕过原权限和配置系统；继续使用现有 `worker_model`/`shared_worker_model` 机制。
- `worker_skills` 也保留原 Mission 控制版本校验。

## 2. 真实模型联调

隔离环境：

- 数据库：`workbench_p0_4ac2908b`
- 数据根：`C:\xjs\rexak-agent\data\p0-real-4ac2908b`
- API：`127.0.0.1:8771`；Node Worker：`127.0.0.1:8796`
- 模型：`bailian / deepseek-v4.1-flash-1017`
- 真实 Key 仍由本机既有 DPAPI secret 存储解析；没有复制或改写用户凭据。

### 验证 A：单 Worker / 验证 B：双 Worker

创建 Session `76e9c856-6dfc-4f75-a8a8-1076f2f64565`、Run `0abaad34-d662-49c2-8c50-1749cd9539f5`、Mission `04360f44-01d6-4eb6-8d0d-db9e438361dc`。Main 在同一轮发起两个正式 `delegate_task`：

| 委派 | Worker | Context | A2A Task | 状态 | 结果 |
|---|---|---|---|---|---|
| `3eefe2c5-0ec5-580c-8d45-fba548d839a8` | `67ca0a1b-d800-4cf7-9bd4-da106cca54af` | `f87d4090-0aa2-5da0-9515-da7d54e931cd` | `f2bb72f3-5f44-40f0-954b-0d661f29f325` | completed | `WORKER_REAL_ONE`；artifact `5797365b-4dd5-5032-a84a-506fbd667524` |
| `298703c3-da08-5453-98b4-367c5d8d4cab` | `2a912a68-b666-4e16-91c4-7913ffa09c33` | `1bb894a7-734c-5911-b83d-e72e59109359` | `037db0d6-0139-4d76-af1e-94129a310b5a` | completed | `WORKER_REAL_TWO`；artifact `1cbf6744-eadd-5194-965c-357a2a17efa5` |

Node 侧真实 `ultra_worker.model_calls`：

- 委派 `3eefe2c5...`：`bailian / deepseek-v4.1-flash-1017`，input 5485，output 8，14:35:14.948Z 开始，15.895Z 结束，`usage_status=reported`。
- 委派 `298703c3...`：同 provider/model，input 5482，output 8，14:35:14.982Z 开始，15.773Z 结束，`usage_status=reported`。
- 两段执行窗口实际重叠约 0.79 秒，因此**两个都成功**且**已证真实并发**，不是仅分别串行成功。
- 两个 Worker 的 context_id 不同，结果 artifact 和 summary 分别归属，未串到另一个 Worker。

Main 后续 Run `59aae894-c7a3-432c-9d93-20bd27f8834e` 实际调用 `get_delegated_task` 两次，最终在回复中确认 A 输出 `WORKER_REAL_ONE`、B 输出 `WORKER_REAL_TWO`。

### 验证 D：无害工具链路

Run `c404f2bd-a2ba-4830-aca9-aa7e59be593b`，委派 `a3a6d606-a370-5b3c-94d8-6a02c5eab7ff`，Worker `2289fe9d-3978-4e8f-bfc8-e061e59f3ec1`：

- Worker 实际调用 `pi.bash`，Operation `911ab933-c525-4589-92a0-20ebad19df20` 状态 `succeeded`。
- 再经 `pi.bash.bash` 聚合，Operation `37f13a12-...` 状态 `succeeded`。
- 委派最终 `completed`，summary `WORKER_TOOL_OK`。
- 执行工作区：`/home/kali/rexak-agent-data/workspaces/76e9c856-6dfc-4f75-a8a8-1076f2f64565/.rexak/workers/a3a6d606-a370-5b3c-94d8-6a02c5eab7ff`。
- 未连接真实靶场，属于无害本地测试命令。

### 验证 C：配置异常的分阶段证据

已通过：

- Controller active Mission 200、paused Mission 409（`test_shared_worker_model.py`）。
- Worker 共享配置失败时 `PiExecutor` 记录 FAILED、Pi 创建次数为 0、任务 JSON 不包含 fixture Key（`worker/test/reliability.test.ts`）。
- Controller 403/无效响应时 resolver fail-closed，不泄露响应体里的 fixture secret。
- 真实 Runner 配置异常（DPAPI 读取失败）仍取消 Main 活动作业并保留 `OSError` 诊断（`test_worker_credential_error_still_cancels_real_main_job_path`）。

**未完成**一条完整的真实 Main 失败事件走查：没有在新的隔离 Mission 中让真实 Main 创建 Worker、使 Worker 模型绑定失败、再由 Main 读取失败事件。因此 C 不记为端到端通过，不夸大。

### 日志与持久记录

- `data/p0-real-4ac2908b/api.log`
- `data/p0-real-4ac2908b/worker.log`
- `data/p0-real-4ac2908b/runner.log`
- `data/p0-real-4ac2908b/runner2.log`
- `data/p0-real-4ac2908b/runner3.log`
- `data/p0-real-4ac2908b/worker-tests-db2.log`
- 隔离数据库中的 `app.agent_delegations`、`ultra_worker.model_calls`、`app.tool_operations`

## 3. 前端与任务分页

### 100 条上限的真实来源

- 前端 `web/src/pages/taskReads.ts` 的 `WORK_LIMIT = 100`，只请求第一页。
- 后端 `/missions/{mission_id}/work-items` 的 `limit` 最大 100，且无游标。
- 后端 `/sessions/{session_id}/delegations` 直接 `.limit(100)`。
- 旧 `DelegationPanel` 调用 `api.delegations(sessionId)` 默认仍只取 100。

### 现在如何访问超过 100 条

- `domain/work_items.py` 增加 `(created_at, id)` 复合游标、`newest_first` 和总数统计。
- Work Item 接口支持 `limit`（最大 200）与 `before`，返回 `total`、`loaded`、`has_more`、`next_before`，并独立返回 `active_work_items`；活跃项不受历史页截断影响。
- Delegation 接口增加相同分页字段；`DelegationList` 合同同步。
- 新工作台首屏加载最新 100 条，轮询只刷新第一页并合并已加载旧页，按 ID 去重；`loadMore` 同时拉取 Work Item 和 Delegation 的下一页。
- 原生协作助手列表也分页，刷新保留已加载旧页，显示“已显示 N / 共 M”，不再显示原始 Worker/Artifact/A2A ID。
- 未引入第二套任务数据存储；总数与已加载数分开返回。

### 测试与结果

- `tests/integration/test_task_pagination.py`：105 个 Work Item（3 个 active 故意放最早位置）+ 106 个 Delegation；第一页 100、第二页 5/6，无重复，活跃项必含。**2 passed**。
- `web/src/console/DelegationPagination.test.tsx`：100 + 5 条，验证“加载更多”和内部 ID 不泄露。**1 passed**。
- 工作台仍保留四模块、历史默认进总览、任务自动收起、来源/结果跳转、主智能体与协作助手状态、自然语言文案；未重新暴露 Work Item ID、Attempt ID、A2A Task ID、Run ID。

## 4. 本地运行环境

- 桌面快捷方式 `Rexak Agent.lnk` → `C:\xjs\rexak-agent\start-workbench.cmd`，工作目录 `C:\xjs\rexak-agent`。
- `Rexak 评测启动器.lnk` → `C:\xjs\rexak-agent\start-evaluation.cmd`。
- `start-workbench.cmd` 调用 `.venv\Scripts\python.exe scripts\start_workbench.py --executor-docker`。
- 本轮在 8770/8795 空闲时通过该入口启动：API 监听 8770（PID 32904，22:49:05 启动）、Node Worker 监听 8795（PID 26452，22:49:18 启动）、Runner PID 14704/37976。
- API `/health` 数据库正常；`/console/` 返回当前构建 `assets/index-DvEPustL.js`、`assets/index-CmTRfsFB.css`。
- Worker `/health`（带服务 token）返回 `provider=bailian`、`model=deepseek-v4.1-flash-1017`、`model_configured=true`。
- 用户既有 paused Run `8e2a8d48-5795-485f-8cfc-74bbe79c8ad1` 仍为 paused；没有恢复 Mission。
- Kali 容器 `workbench-kali`：`running / healthy`，Executor `/health` 返回 `executor_id=kali-docker-01`、`protocol_version=1`、`active_jobs=1`、能力版本 2。
- Kali 源码一致性：本地仓库、2026-11-18 基线、容器已安装的 27 个 Python 文件三向 SHA-256 完全一致，无缺失、无多余、无差异。证据见 `reports/worker-runtime-final-20261126/executor-hash-audit.json`。

## 5. 回归结果

### 本轮真实执行

- P0/P1 targeted：`5 passed`（3 shared worker model + 2 pagination）。
- Worker `npm test`（隔离测试库 `workbench_worker_test_20261126`）：`70 pass / 1 skip / 0 fail`；skip 为需要额外权限的 DDL/环境项，不是本轮修改。
- Web `npx tsc --noEmit`：通过。
- Web `npx vitest run`：14 files、`79 passed`。
- Web `npm run build`：成功。
- `ruff check src tests`：`All checks passed`。
- `pyright src tests`：`0 errors, 0 warnings, 0 informations`。
- `scripts/check_encoding.py`：889 个文件通过。
- 全量 Python `pytest tests/unit tests/integration -q` 最终：`1406 passed, 8 skipped, 0 failed`（706.33s，日志 `data/p0-real-4ac2908b/pytest-full-final-20261126.log`）。
- 首跑曾出现 1 个浏览器测试因同名按钮的 strict-mode 定位冲突失败；这不是产品行为失败，已将测试定位器限定到 `.rx-nav-item` 后，完整二次全量通过。没有 skip 生产逻辑测试来制造全绿。

### 未执行/限制

- 未运行真实靶场或 TSecBench 赛事环境。
- 完整 C 走查未执行（原因见上）。
- Docker Executor 的真实操作只在无害 `pi.bash` 链路中运行，未做目标测试。

## 6. 剩余问题与四个直接回答

**A. b-01 的 `Shared model configuration unavailable` 是否已经定位并修复？**  
是。根因是 `worker_model.py`/`worker_skills.py` 未把 Mission 行传给 `guard`，Mission 委派被误判为停止；已修复并用 active/paused Mission 回归锁住。

**B. 现在 Main 创建的 Worker 是否真的能够调用模型并完成工作？**  
是。隔离真实百炼验证中，两个 Worker 都有真实 provider 请求、token usage 和 completed 结果；Main 后续读取到了两个结果；另一个 Worker 通过真实 `pi.bash` 工具链路完成。

**C. 新版前端能否完整浏览超过 100 条的协作任务？**  
是。服务端游标分页、活跃项独立返回、新工作台和原生协作助手面板“加载更多”均已实现；105 个 Work Item/106 个 Delegation 的集成测试和 100+5 前端测试通过。未做超过 100 条的浏览器截图实测，验收依据是 API 集成测试和前端组件测试。

**D. 现有新架构是否具备下一轮真实用户测试的基础运行条件？**  
是，但有一个明确的验证缺口：API、Runner、Node/A2A、Kali 和前端均在线且加载本轮代码，P0/P1 主路径已验证；C 的“真实 Main 收到 Worker 配置失败事件”尚缺一条完整实跑证据，建议下一轮用户测试前补这一条，而不是把它记为已通过。
