# Ultra Goal 第三阶段实施报告

日期：2026-11-04。以当前工作树和本目录实际日志为准。

已完成六个 Pi 基础工具的 Executor 接入，保留 Stage 1 Provider 和 Stage 2 证据能力。新建有执行授权的 Worker 向模型提供八个工具：read、bash、edit、write、grep、find、list_evidence、read_evidence。没有引入第二套 Agent 循环、固定角色或递归委派。

Git HEAD：`a5520782651ecb5dd95a7b7d238091570fe08645`。没有执行 commit 或 push；工作树还包含此前阶段及其他任务的未提交内容，本报告不将它们归为本阶段新增。

## 六个工具的复用程度

研究了用户指定的 [Pi 1.5.0 官方工具目录](https://github.com/earendil-works/pi/tree/v1.5.0/packages/coding-agent/src/core/tools)，并下载官方 npm 1.5.0 包核对实际工厂和 Operations。

没有增加完整 `@earendil-works/pi-coding-agent` 依赖。采用 MIT 许可下的窄范围源码复用，增加纯算法依赖 `typebox=1.3.27`、`diff=8.0.4`；pi-agent-core/pi-ai 仍为 1.5.0，A2A JS 仍为 1.3.0。

| 工具 | 复用 | 远端适配 |
| --- | --- | --- |
| read | 官方 Schema、文本读取/行分页/截断/格式化工厂 | 自定义 access/readFile；移除本机路径探测；只接 UTF-8 文本，图像解码禁用 |
| write | 官方 Schema、创建目录/写入工厂及格式化 | 自定义 mkdir/writeFile，经真实有副作用 Operation 写入 Kali |
| edit | 官方 Schema、精确匹配、多处编辑、换行/BOM、diff 和文件修改队列 | 自定义 access/readFile/writeFile；读入 SHA 作为写入 expected_version，冲突拒绝 |
| find | 官方 Schema、结果相对路径/数量限制/截断/格式化工厂 | 自定义 exists/glob；Kali rg --files 提供 glob 结果，禁止本机 fd/文件探测兜底 |
| grep | 官方 Schema、说明、单行及总文本截断 | 该版本原 execute 仍自行启动本机 rg，故换成薄远端 execute；实际 rg 仅在 Kali 启动 |
| bash | 官方 Schema、执行工厂、退出状态与主要输出格式化/截断 | 自定义 exec；输出累积改成有界内存，不在 Node 创建完整输出临时文件；完整日志留在 Executor |

`scripts/vendor_pi_tools.mjs` 从确切 1.5.0 模块生成窄复用文件；`worker/vendor/pi-tools/provenance.json` 保存源与派生 SHA256，目录内保留 MIT LICENSE。POSIX 路径和内存输出两个适配文件为项目代码。没有复制工具 Schema、重写文本编辑算法或引入 Coding Agent 完整会话框架。

## 实际调用链

1. Main 的 Ultra 委派工具 → `DelegationManager.delegate`：持久化任务包、Scope/Identity/工具授权及 execution_access=pi_tools_v1。
2. 原 Python A2A Client → 官方 Node A2A Server → PiExecutor → createPiWorker：每个任务独立 Pi Agent 和消息上下文，模型自行选择工具。
3. `worker/src/remote-tools.ts::remoteTools` 注册六个官方工具适配；另外两个仍来自 Stage 2 evidenceTools。
4. 工具 Operations → 固定回环控制端 `/api/internal/delegations/{id}/tools`。模型不提供服务 URL、密钥、委派身份或工作区身份。
5. `WorkerToolService.handle/_handle` 核对 HMAC、A2A 持久 Task/Worker/context、Session owner、父 Run、租约/generation/control、取消状态和授权快照。
6. OperationRegistry → 原 `run_execution_kernel` → 原 fence/dispatch → `/execution/v1` → Kali CommandRuntime。文件工具调用固定 `python -m workbench_executor.worker_files`，也是普通受监督命令 Job，不是伪装成读取的旁路。
7. Executor 原始输出页哈希校验 → ArtifactStore/CAS → 官方工具格式化结果。Pi 继续原生循环；结束时核对叶资源，再通过 A2A Artifact 返回 WorkerResult，Main 按原 DelegationManager 回收。

核心位置：

- `src/agent_workbench/domain/worker_tools.py`：namespace、WorkerToolService、_observe、settle_worker。
- `src/agent_workbench/contracts/worker_tools.py`：内部请求协议；`api/worker_tools.py`：私有路由。
- `worker/src/remote-tools.ts`：六工具 Operations、polling、未知状态锁止、结果工件化。
- `worker/src/pi-runtime.ts`：八工具注册和 Pi 原生循环；`executor.ts`、`store.ts`：未决执行与取消证明。
- `executor/src/workbench_executor/command_runtime.py::_build_spec`：身份绑定、私有 cwd/环境与固定文件后端。
- `executor/src/workbench_executor/worker_files.py`：受控文件操作、SHA 冲突检查、远端 rg。
- `src/agent_workbench/domain/execution_delegations.py::revocation_payload`：将 Worker 负权限加入既有撤销同步。

## 并发、幂等和状态归属

- 沿用父 Session/Run 的 owner、generation、control version，没有创建第二个 Run 或放宽 fence。Main 可继续执行，多个 Worker 的 Operation/Resource/Artifact 分别归属原父 Run，并有 agent_delegation_id、worker_id、context_id。
- Worker 工作区固定为 Kali Session 目录内 `.rexak/workers/<delegation_id>`。cwd、HOME、TMPDIR/TMP/TEMP 和 XDG 配置/缓存/数据目录分别隔离，默认程序配置与 Cookie 不落入 Main 或其他 Worker 的 Home。文件路径采用实际 Kali POSIX 根，拒绝 Windows 路径和越界。
- 先持久化聚合 ToolCall 意图，再登记每个 Operations step。稳定身份由 delegation_id + Pi ToolCall 派生；同 step 同参数只查询已有 Operation，参数变化拒绝，不能重放未知副作用。
- 网络响应丢失、远端记录缺失、输出损坏等返回 uncertain，Node 停止本任务循环并保留 A2A interrupted/UNSPECIFIED，不转换成失败或已取消。等待 pending 不是失败；超时有已知退出回执时与 unknown 分开处理。
- 取消先持久化取消意图并同步 Worker revision=1 的撤销，再取消本 Worker 的资源；Control sync 与 Executor admission 共用锁。Pi 停止与远端 Operation 停止分别核对，不能用 Loop abort 替代进程退出证明。
- Node 只在当前循环确已返回后写 pi_loop_stopped；后续取消还须确认 Executor 资源停止。普通重启 interrupted 任务没有该证明，不自动恢复或重发 Pi 推理。
- 聚合结果和原始输出落工件，源 Operation 再关联 Worker 身份。Stage 2 的目录、读取审计、脱敏与结果引用校验继续工作。工具输出、模型分析与独立验证保持不同层次，不创建 confirmed Finding。

## 实际验证结果

所有模型响应均使用 Mock 或本地确定性 OpenAI-compatible SSE；没有调用真实供应商模型，没有 CTF/目标网络测试。

| 命令/日志 | 范围 | 通过 | 失败 | 跳过 |
| --- | --- | ---: | ---: | ---: |
| `uv run pytest tests/unit tests/integration -q --junitxml=reports/ultra-goal-stage3/regression.xml` | 一次完整控制端回归，含隔离 PostgreSQL、A2A、Stage 1/2/Standard、Executor/Checkpoint 核心 | 1077 | 0 | 3 |
| 上述 XML 中 unit | 单元测试 | 569 | 0 | 2 |
| 上述 XML 中 integration | 集成测试，含 Node 套件启动器 | 508 | 0 | 1 |
| `test_ultra_node_suite.py` 内 `node --import tsx --test test/*.test.ts`，见 node-all.log | 独占测试库上的完整 Node 套件 | 26 | 0 | 0 |
| `uv run pytest tests/unit/test_worker_file_backend.py tests/integration/test_pi_worker_tools.py::test_timeout_and_unresolved_operation_keep_distinct_outcomes tests/integration/test_pi_worker_tools.py::test_pending_cancel_and_path_boundary tests/integration/test_pi_tools_a2a.py -q` | 完整回归后的安装路径、取消/超时/404 和八工具跨语言补验 | 5 | 0 | 0 |
| `node --import tsx --test test/remote-tools.test.ts`，node-final-focused.log | 最终薄适配与搜索截断补验 | 6 | 0 | 0 |
| `uv run pytest tests/unit/test_worker_file_backend.py -q`，environment-unit.log | 最后默认 Home/临时目录隔离及身份绑定 | 3 | 0 | 0 |
| `node node_modules/vitest/vitest.mjs run`，frontend-tests-final.log | 前端兼容回归 | 69 | 0 | 0 |

不能把重叠的补验数量累加为全量数量。完整 1077 项通过后，最后修改为 rg 专用安装路径、远端 find 截断标记/来源文案和默认环境目录隔离；相应补验通过后没有再次跑全量。完整回归记录 76 条警告，未作为错误隐藏。

首次 Stage 3 定向验收确实失败：控制检查回调签名不匹配、并发夹具父 ToolCall 重复、证据目录分页夹具和官方 find 的纯适配导出遗漏。已修复，相关用例随后及完整回归通过；没有删除测试或降低原断言。日志保留 focused.log、focused-fixed.log、parallel-fixed.log、node-focused.log。

三项跳过是两个 Windows 符号链接权限用例和一个未配置 Xiaomi Key 的真实模型用例；本阶段未执行真实模型效果实验、真实靶场、Linux 全量 PTY/进程监督验收，也未把本次 Fake Executor 当成这些能力的证据。

其他检查：

- `uv sync --frozen --all-packages --group dev` 通过。
- `uv run ruff check src executor/src tests scripts` 通过；`uv run ruff check .` 返回 57 个既有实验/冻结副本问题，未擅自改动这些无关材料。
- `uv run pyright`：0 errors / warnings。
- `uv run python scripts/check_encoding.py` 通过；最终编码日志见 encoding-final.log。
- `uv run python scripts/generate_executor_contracts.py --check` 通过。
- Worker `npm run build`、前端 `npm run build` 和 Executor wheel 构建通过。前端有原有大 chunk 提示。
- 收尾清理前端遗留的“Mock 子 Agent/工具”文案，使用真实 OpenAPI 重新生成类型并再次构建通过；文案整理后没有重复 69 项前端测试，未改交互逻辑。
- 首次前端命令 `npm run test -- --run` 因仓库没有该 script 未执行测试；随后使用实际 Vitest 入口得到上述 69 项结果，没有把失败命令记成通过。

## Kali 与原桌面部署

- 备份目录：`data/backups/ultra-goal-stage3/20261104T013836090236Z`。数据库导出与工件复制完成后会话中断，随后补完同一备份的清单，`verify-backup` 校验 6755 个文件通过；保留了中断记录。
- 增量协议副本已生成。本阶段没有新增业务数据库表或迁移；执行授权和工作区标识使用已有快照/协议可选字段，历史快照不补权限。
- 使用原 `scripts/deploy_executor.py` 更新 Kali；更新前检查无活动 Run 租约、active_jobs=0，保留旧 release、数据和凭据。安装包、24 个已安装 Python 文件哈希、进程 boot_id、身份、协议和 pip check 均核对。
- Kali 原环境没有 rg，系统包安装需要管理员密码，未改动系统包。将 [官方 ripgrep 14.1.1](https://github.com/BurntSushi/ripgrep/releases/tag/14.1.1) 的静态 Linux 二进制安装到 Executor `.venv/bin/rg`，先核对官方归档校验和，再核对远端二进制 SHA；见 ripgrep-installed.json。运行时优先系统 rg，再用 Executor 解释器旁的固定 rg，不从模型接收可执行路径。
- `uv run python scripts/verify_ultra_executor.py --real-executor --output reports/ultra-goal-stage3/kali-smoke.json`：六工具实际远端文件/搜索/printf 流程通过，共 13 个聚合与叶 Operation。先前因缺少 rg 的失败保留在 kali-smoke-fixed.log，未隐藏。
- 最后环境隔离补丁通过 `--environment-only --output reports/ultra-goal-stage3/kali-environment.json` 定向验证 HOME/TMPDIR 确实位于本 Worker 工作区；没有为此重复整个六工具流程。随后静态检查修正局部导入的类型可见性并重新核对发布哈希，运行行为未变。
- 该 Kali 烟测使用独占临时 PostgreSQL和合成身份核对，只验证真实控制端/Operation/fence/Executor；完整官方 Pi 工厂+A2A 组合由上述隔离集成验证。没有宣称执行过“真实模型 + A2A + Kali + 靶场”的联合效果实验。
- Worker 服务已加载新构建；health 显示 Bailian DeepSeek、delegated_kali_and_session_evidence，活动请求为 0。独立角色仍没有 app schema usage 或 tool_operations SELECT；源/构建哈希见 worker-loaded.json。
- 桌面 `Rexak Agent.lnk` 仍指向本仓库 start-workbench.cmd。通过原入口脚本的 API-only/no-browser/8 秒烟测验证数据库、SSH、Executor、API；没有启动完整日常 Runner 或恢复暂停任务。
- 部署前后 `.env` 指纹、全部业务表计数和两个 paused Run 状态摘要一致，见 preservation.json。临时验收数据库已清理；Kali 合成工作区/执行日志保留作操作追溯。

## 变更文件与接口

新增：`contracts/worker_tools.py`、`domain/worker_tools.py`、`api/worker_tools.py`、Executor `worker_files.py`、Worker `remote-tools.ts`、vendor/pi-tools 及许可/来源清单、vendor_pi_tools.mjs、verify_ultra_executor.py、decision 0022、Pi 工具/跨语言/Node 套件/文件后端测试与两个隔离测试辅助模块、tools-a2a-server.ts、remote-tools.test.ts。

修改：`contracts/execution_runtime.py` 及 Executor 生成副本、`contracts/delegation.py`、settings、api/app、domain/agent_delegations、domain/execution_delegations、agent/factory、tools/delegation；Executor api/command_runtime/execution_api；Worker package.json/package-lock、pi-runtime/executor/store/server/task-package；tests/conftest、check_encoding、两个既有 Stage 1/2 验证脚本的显式 Mock 配置；前端 Ultra/Workbench 文案及 OpenAPI 生成物、architecture、implementation-status。没有删除既有源码。60 个交付源码/依赖/文档路径及 SHA256 见 source-manifest.json。

下一阶段可沿 WorkerTaskPackage.execution_access、固定回调、Operation execution_context 和 Artifact source_operation_id 继续扩展；不要把当前 step 身份当成新的任务图或把 Task completed 当成目标验证。

## 剩余限制

1. 复用的是既有 trusted 执行权限，目录/Home 隔离不是不同 Linux 用户或容器沙箱。bash 能以现有 Executor 用户运行程序；Scope/Identity 快照没有变成对任意 Shell 网络流量的强制沙箱。故意使用绝对路径/显式共享外部资源仍需原有授权约束，不承诺防御被攻陷的 Node/Executor 或同用户恶意进程。
2. 不提供无损 Pi 历史恢复。副作用接收不确定时停在 unknown，可能需要人工核对；不能通过换 ToolCall ID 偷偷重做。控制端登记后、远端尚无记录的极端窗口也按未决保留，不将 404 解释为从未执行。
3. read/edit 文件上限 4 MiB，文本要求 UTF-8；图像解码禁用。Shell 输出本次交付只读取每个流前 64 KiB，后续完整内容留在原 Executor 日志；不能把这一前缀工件当成完整输出。搜索远端前缀为 64 KiB，最多 1000 返回行，grep 上下文最多 10 行；与原工具的全量流式本机实现有边界差异。
4. edit 乐观版本检查和 helper 写锁覆盖文件工具之间的并发；bash 或其他可信程序不遵守该写锁。现有文件系统路径检查也不构成对同用户恶意竞态的内核级防护。
5. 目前阶段的工具输出工件可按 Session/Operation 追溯，最终 WorkerResult 仍沿用 Stage 2 的历史证据读取收据；没有把每个 Shell 输出自动转换成已验证漏洞证据或新增证据判断器。
6. 不实现 report_finding 实时事件、运行中追加消息、上下文续用、递归委派、共享黑板、任务 DAG、浏览器资源调度或 Flag 自动收尾。Standard 的主循环和 Executor 原权限边界保留。
