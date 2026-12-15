# Rexak Agent v1.0 发布准备（批准清理后 / API 验收完成）

后续验收更新（2026-10-30，UTC+08:00）：完整 API + Runner 已通过安全启动验收并保持运行，见[完整 Runner 验收报告](C:/xjs/rexak-agent/reports/v1-runner-startup-acceptance.md)。
以下正文保留清理与 API-only 阶段的历史结论；其中“未启动 Runner”描述的是此前验收时点。

日期：2026-10-30。已依据用户对当前预览的明确批准，执行固定清单清理。
清理边界沿用 [原始预览](C:/xjs/rexak-agent/reports/v1-database-cleanup-preview.md)，该历史预览未改写。
**未启动完整 Runner、未重放任何历史任务、未进行真实模型或靶场实验；未创建 GitHub Release 或推送代码。**

## 1. 实际执行结果

| 项目 | 实际结果 |
|---|---|
| Session | 4832 → **51**，实际删除 **4781**；精确保留名单匹配 |
| Run | 4080 → **53**，实际删除 **4027** |
| 保留边界 | 六个完整 CTF Session + 45 个共享 Store 来源支持 Session；没有继续清理支持会话 |
| 其余保留 Run | 总计 46 completed、4 failed、1 cancelled、2 paused；历史状态未改写 |
| Store | 197 条全部原样保留；未建立第二份可写状态或缓存 |
| 删除范围 | 34 张表，逐表数量见下节；只使用预览中的行主键和精确 thread_id |
| 物理文件 | 未删除 CAS、experiments、reports、Kali 台账或历史研究归档 |
| 约束 | 外键始终启用，54 个业务外键均 validated；Checkpoint/Store 来源完整性检查通过 |
| 日常迁移 | `e82d934a10bc` → **`f19a30b742c1`**；日常增量迁移成功 |
| API | 原桌面启动链以 API-only 启动，8770 正式端口读取验收通过；Runner 未启动 |

执行前和紧邻提交前分别复核：本机无 Runner/API、有效租约 0、Kali active_jobs=0，
26 个有执行资源的会话在远端共 245 个资源全部 exited；清理对象的全库行数与行内容指纹均与冻结预览一致。
预览 SHA256：`54bf88f38302bc9c547df329843759176909660d57b4924a5e1e3079245f5648`。
最终执行 SQL SHA256：`5bb7d76ff7eea201dc2506c765c045d6cd3671df0d5cb37b66598fc7b299667c`。

先在无网络、无外部端口的恢复副本演练。前两次演练因关联置空触发唯一约束、以及检查误将不在清单的无归属 Job 要求为零而回滚；日常库当时未修改。
调整为优先按外键依赖顺序删除，仅解除待删集合内部的必要循环引用，保守保留无归属 Job 后，副本演练通过。
日常库随后执行**与成功演练哈希相同的 SQL**，每批最多 1000 行，外层单一事务和写入锁保证失败全部回滚。
提交前全部 51 表的保留行数与内容指纹一致，提交后独立核验数量与名单一致。
迁移及 API 读取后再与成功清理副本比对：**50 张保留数据表内容完全相同，唯一预期差异是 alembic_version 的迁移版本**。
恢复演练容器已停止，原完整备份未修改。

## 2. 逐表实际删除数量

以下均来自已提交的生产事务日志，并经清理后计数复核；没有扩大到预览以外的对象。

| 表 | 实际删除行数 |
|---|---:|
| `app.artifact_provenance` | 88 |
| `app.artifacts` | 4295 |
| `app.assets` | 233 |
| `app.attachments` | 1 |
| `app.checkpoint_heads` | 22 |
| `app.checkpoint_write_receipts` | 4967 |
| `app.commands` | 764 |
| `app.coverage` | 79 |
| `app.coverage_profiles` | 8 |
| `app.domain_integrations` | 44 |
| `app.events` | 185032 |
| `app.execution_event_receipts` | 764 |
| `app.execution_resources` | 157 |
| `app.execution_wait_sets` | 28 |
| `app.findings` | 574 |
| `app.lead_weakness_links` | 8 |
| `app.leads` | 175 |
| `app.model_calls` | 1074 |
| `app.observations` | 88 |
| `app.parameters` | 12 |
| `app.plan_contracts` | 74 |
| `app.report_versions` | 371 |
| `app.runs` | 4027 |
| `app.service_member_versions` | 10 |
| `app.session_graph_receipts` | 566 |
| `app.session_graphs` | 18 |
| `app.sessions` | 4781 |
| `app.spans` | 1474 |
| `app.tool_jobs` | 2572 |
| `app.tool_operations` | 3064 |
| `app.verifications` | 253 |
| `agent_checkpoint.checkpoints` | 8577 |
| `agent_checkpoint.checkpoint_blobs` | 5926 |
| `agent_checkpoint.checkpoint_writes` | 23490 |

## 3. 六条完整 CTF 的验收

六条 Session 各自原有 Run 和 completed 状态保留；1658 个根 Checkpoint 与最新 Checkpoint ID、
Human/AI/Tool 消息数量和公开消息内容 SHA256 全部一致，原始消息正文未公开复制。
双图 document SHA256、revision 一致；427 个 Artifact 原文件逐一 SHA256 校验通过，缺失和不匹配均为 0。
全表保留指纹比较同时覆盖 Operation、Job、Event、回执、模型调用及来源记录。

在**日常数据库和正式 8770 端口**逐条读取 snapshot、conversation、operations、jobs、graph 均为 200。
浏览器实际打开六条历史会话，分别选择信息图和攻击图，均显示“会话数据”，无演示数据降级。

| 会话 | revision | 信息图 节点/边 | 攻击图 节点/边 | API / 两个前端图页 |
|---|---:|---:|---:|---|
| R1 | 2 | 4 / 0 | 5 / 5 | 200 / 通过 |
| R2 | 5 | 3 / 1 | 4 / 12 | 200 / 通过 |
| R3 | 4 | 11 / 8 | 7 / 6 | 200 / 通过 |
| R4 | 3 | 6 / 2 | 4 / 4 | 200 / 通过 |
| R5 | 1 | 2 / 0 | 7 / 7 | 200 / 通过 |
| R6 | 5 | 3 / 2 | 3 / 2 | 200 / 通过 |

图路径为 `GET /api/sessions/{session_id}/graph`。GET 带本地会话 Cookie 或访问令牌，**无需 X-Workbench-CSRF**。
未认证实际返回 401，不存在的 UUID 实际返回 404；六条图各连续读取两次，返回内容和 revision 相同。
迁移后的 API 读取没有改变保留表内容，未产生图同步确认、事件或执行回执。
上述是历史数据和界面读取验收，不改变 CTF 平台判对、候选事实或真实模型效果结论。

## 4. uncertain 原始审计与 Runner 安全启动检查

原 832 条 uncertain Job 的完整原始行、对应存在的 Operation 以及逐条远端 GET 原始响应已受控归档。
前后远端对账结果一致：819 个 404、12 个 unknown、1 个 succeeded。
404 不解释为执行失败；12 个 unknown 均为历史 HTTP 请求，已有历史 finished_at 且无进程 PID；其副作用结果仍未知。
未改成 failed/succeeded，未重发命令，未删除或改写远端台账，未取消无法核实的远端任务。

按固定清单删除有归属的历史投影后，**仍原样保留 71 条无对应 Operation 的 uncertain Job**。
它们原本就在预览的保守保留集合中，本次没有为了把 uncertain 计数归零而额外删除。
它们没有关联 Run，常规 Runner 启动恢复按 owner 的 Operation/Run 筛选不会恢复这些记录。
日常有归属的非终态 Job、uncertain Job 均为 0。

| 检查 | 实际结果 |
|---|---|
| queued Run | 2044 → **0** |
| running / recovering / cancelling / pausing / waiting_tool / waiting_user | **均为 0** |
| 有效 Run 租约 / Kali active_jobs | **0 / 0** |
| paused Run | 保留 2 条，待消费指令为 0，保持暂停 |
| queued Command | 保留的终态会话有 7 条历史记录；可恢复 Run 的待消费指令为 **0**，未改写历史 |
| execution wait-set | 9 条，全部 satisfied |
| execution delegation / delivery batch | **0 / 0** |
| 保留执行资源 | 87 条，全部 exited；需要活跃刷新匹配的资源为 0 |
| 远端未读执行事件 | 85 条，has_more=false；30 条属于已清理 Session、55 条属于保留 Session；均为历史受理/启动/退出/同步事件 |

远端事件只做 GET 检查，控制端游标仍为 **1465**，未擅自确认、跳过或删除事件。
当前无 waiting_tool、open wait-set 或有效委托；这些历史事件没有自动创建/恢复旧 Run 的入口。
依据：`runtime/runner.py::_candidate_runs` 仅推进 queued、cancelling、pausing 或有 queued Command 的暂停/等待 Run；
`runtime/recovery.py` 只对 running/recovering Run 决定恢复；
`runtime/execution_events.py::_deliver_for_delegation` 要求存在有效委托及未删除 Session 才能创建或入队 Run。
这里是源码与只读状态检查，**没有用实际启动 Runner 试探**，也不把未读事件说成已处理。

**安全启动检查通过：当前未发现会被常规启动自动恢复执行的旧任务。完整 Runner 按用户要求保持关闭，等待最后启动阶段。**
此结论以当前无新指令、新委托或新任务提交的状态为前提；两条暂停会话及永久完整备份不得被自动恢复。

## 5. 永久保全和部署状态

原永久备份目录：`C:/xjs/rexak-agent/data/backups/v1-history-preservation/20261030T031416Z`。
原备份的 SHA256SUMS 中全部 6791 项再次校验通过，未增加或修改该冻结目录内文件。

- PostgreSQL `database.dump`：123122684 字节，SHA256 `6dc1745222591dd2f1a269869af6981f400aa8920a72fcef076e5d3ab6323f4d`。
- 标准全库恢复已验证 51 表和 2 序列；完整原始旧队列只存在于该备份，不应对恢复库启动 Runner。
- 本地备份 6767 文件、93468857 字节；原 CAS 的 6753 个文件（含元数据）再次逐文件哈希一致。
- Kali 备份 6230 文件；`executor-storage.tar.gz` 为 84720291 字节，SHA256 `bc97b630bfc1d469314c331d579906d3d63588aae4b8979279642750e9b103cd`，原恢复验证 SQLite quick_check=ok。
- 原有 experiments/reports 5434 个文件哈希再次一致；本报告属于用户明确要求更新的当前交付文件。
- `.env` 与受控备份哈希相同；凭据、模型设置和共享 CAS 原件保留。

本次执行的永久审计副本：`C:/xjs/rexak-agent/data/backups/v1-history-cleanup-audit/20261030T034757Z`。
该目录与原完整备份分开，保存原始 uncertain 审计、前后远端对账、最终 SQL/固定计划哈希、成功/回滚日志、
清理后完整性、迁移、API、浏览器和调度检查结果；仅当前 Windows 用户与 SYSTEM 可访问，禁止提交或上传。

桌面 `Rexak Agent.lnk` 仍指向 `C:/xjs/rexak-agent/start-workbench.cmd`，工作目录不变。
本次通过同一入口传入 `--api-only --no-browser --smoke-seconds 900`，已验证日常库正常进入当前控制台。
Kali 安装的 23 个 Python 源文件 SHA256 与本机逐项一致，身份 kali-01、protocol_version=1、能力检查通过，
boot_id 仍为 `94365-4f9aab0eaa28`，无需更新或重启执行端。

验收结束后已停止本轮临时 API，复核本机无 API/Runner 进程；数据库和原 Kali Executor 保留运行。
正常桌面入口仍会启动完整 Runner，因此最后启动阶段前不要把双击入口当作 API-only 使用。

## 6. 本轮验证命令与结果

执行辅助程序均保存在受控数据目录，不作为另一套应用运行逻辑；正式代码/配置本轮未修改。

| 命令或操作 | 结果 |
|---|---|
| `.venv/Scripts/python.exe -B data/tmp/v1-cleanup-execution/execute_approved.py prepare` | 备份全量哈希、对象身份/全库漂移、832 Job 对账和 245 资源检查通过 |
| 同程序 `rehearsal` / `production` | 成功演练后用相同 SQL 提交；34 表删除计数与所有保留内容指纹一致 |
| `.venv/Scripts/python.exe -B data/tmp/v1-cleanup-execution/verify_result.py after-cleanup` / `after-api` | 六条历史、427 工件、备份/CAS/研究档案、保留表数量和恢复条件均通过 |
| `.venv/Scripts/workbench.exe db-init` | 日常增量迁移到 f19a30b742c1，唯一约束恢复，旧 canonical 索引不存在 |
| `.\start-workbench.cmd --api-only --no-browser --smoke-seconds 900` | 原入口 API-only 启动、doctor --skip-model 通过，未启动 Runner |
| `.venv/Scripts/python.exe -B data/tmp/v1-cleanup-execution/check_api.py` | 六条各 5 类读取端点 200；双次图相同；401/404 和静态控制台通过 |
| `.venv/Scripts/python.exe -B data/tmp/v1-cleanup-execution/compare_rehearsal.py` | 50 表完整内容与清理副本相同，仅迁移 head 预期变化 |
| `.venv/Scripts/python.exe -B data/tmp/v1-cleanup-execution/check_remote.py` | 安装源码 23 文件哈希、身份/能力/活动状态与事件只读检查通过 |
| 浏览器逐条实际切换两个图页 | 六条真实历史信息图/攻击图均显示对应版本和数据 |
| `uv run python scripts/check_encoding.py` | 当前源码默认范围编码检查通过；本报告另核对 UTF-8 无 BOM |

当前交付沿用已完成的正式回归证据：1019 passed、3 skipped、0 failed；前端 66 passed，生产 Ruff、Pyright、编码和构建通过。
本轮是经批准的数据维护与 API 验收，没有重复大型架构审查或真实模型实验；未重新运行全套测试。
历史研究的 90 项失败和全仓归档 lint 问题继续公开保留，不宣称所有研究套件或全仓 lint 已全绿。
本轮没有修改生产代码、已有迁移、业务配置或原始清理预览。
