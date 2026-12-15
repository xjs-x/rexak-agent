# Ultra Goal Stage 5 实施报告

日期：2026-11-04（北京时间）。基于 Stage 1～4、Stage 3 repair-report、0019～0023 决策和当前源码增量开发。Main 保留官方 LangChain create_agent，Worker 保留原生 pi-agent-core / pi-ai 1.5.0 和独立模型配置，A2A SDK 1.3.0 不升级。没有调用 Astra，没有真实模型调用、真实 CTF 实验、Git commit 或 push。未提交历史工作树保留。

## 交付结论与版本边界

第一版 Ultra 协作闭环已具备运行能力：动态委派、真实 Executor 工具通道、历史证据读取、中途候选发现、运行中补充、已完成 Worker 历史续用、Main 目标判断与取消收尾、基于执行引用的复盘。独立 Linux Executor 完整合成闭环实际通过；这不是供应商模型自主解题率或外部平台判题效果证据。

Git HEAD 仍为 a5520782651ecb5dd95a7b7d238091570fe08645；不是包含本阶段实现的提交。最终文件指纹见 final-source-manifest.json。只运行一次完整回归，结果 1106 passed / 1 failed / 3 skipped；唯一失败已定向修复，不能宣称最终版本重新全量零失败。

## 上下文续用机制

`delegate_task(..., resume_from_delegation_id=None)` 保持可选，Main 自主选择新任务或同 Session 历史。参数进入输入摘要和持久 handoff_snapshot；未提供时不改变旧输入摘要。任务包新增控制端 session_id，不能由模型选择。

控制端 DelegationManager 在原 Session/Run/租约/control_version 守卫内校验来源归属、completed、未取消和 context_id。新委派继续原稳定 UUID5 父 ToolCall 身份流程。Node 再检查来源请求 phase=finished、未取消、A2A completed、Session 相同，并要求真实持久历史。历史缺失、损坏、跨 Session、非终态或容量不可用明确失败，不退回空历史假称成功；恢复失败不启动模型或工具。

新迁移 e05b731f4d69（前序 d94a620e3c58）只增加 ultra_worker.histories，不改 Checkpoint、Session 记忆、图状态或业务权威。WorkerStore.complete 在原终态事务内写入可恢复消息投影与 SHA256。JSONB 不保留对象键序，因此使用规范化 JSON 哈希。读取时重做白名单投影和哈希比对，并检查消息角色、ToolCall ID 与工具名配对、未决调用、完整最终 assistant stop 和版本。

投影保留 user（字符串或原生 text 数组）、assistant text/toolCall、toolResult 文本。Pi 原生状态含 system 基线；明确移除旧 system、工具定义、details、thinking、私有签名和未知供应商字段。凭据形态字符串和结构化字段脱敏。完整原始执行输出仍归 Artifact，本表只保留现有有界工具响应；不读取并复制完整 Artifact 正文。

新 Pi Agent 使用 `initialState.messages` 装入旧消息，然后 `agent.prompt` 提交新任务，使用 Pi 自己的模型/工具循环。Pi 1.5.0 的 continue 要求末尾为 user/toolResult；本场景是已完成任务后的新目标，不重开 A2A Task、不恢复中断操作。来源历史没有改写，新 Delegation、Task、Worker、context、工具闭包、工作区和执行 Operation 身份均独立。Scope、当前身份、权限与 HMAC 由新任务守卫生成，不复制旧运行句柄、取消信号、队列或未决操作。新任务用量不累计旧历史模型轮次。

历史最多 256 消息、96 KiB。超限或不支持内容时，保留任务真实终态，Task metadata 标记 history_available=false；后续续用明确失败，不截断 ToolCall 配对或宣称无损续用。续用任务用 Pi 原生 transformContext 在每次请求前做保守 UTF-8 字节容量检查，预留模型输出和系统/工具空间，过大要求全新委派配合证据引用。没有自动摘要 Agent、共享记忆或任务总费用/时长上限。全新 Worker 沿用原工具循环，不套用新增的续用容量限制。

Stage 4 的 report_finding、wait 提前唤醒、send_delegated_message 和原 Agent.steer 保留。恢复不代替实时线索传递。进程重启后的已完成历史可读；reserved/running 仍按原 interrupted/unknown 处理，不自动恢复或重发。

## Main 目标判断与技术复盘

仅扩展 Ultra system prompt，不影响 Standard 工具集或主循环。Main 优先依据实际成功证据或平台结果；缺少平台判题时做轻量判断并披露不确定性，没有 Flag 格式正则、固定失败轮数、专门验证 Agent 或状态机。疑似 Flag 仍是候选，可用于继续推进，不能自动成为 confirmed Finding。

目标达成后 Main 使用 cancel_delegated_task 停止不需要的 Worker；原取消机制处理 Executor 资源，cancel_requested/unknown 不视为已停止。正常最终输出使用已有模型回复和证据系统。原 Runner 在等待执行确定性前保存最终回复；真实未知资源仍可使 Run 保持 waiting/recovering，不为显示 completed 而伪造退出。

最终提示要求列出目标结果、决定性实际路线、Main/Worker 分工、重要命令与观察、Operation/Artifact 引用及未确认判断/执行状态。没有第二套报告生成系统。

## 完整合成 CTF 验收

`tests/integration/test_ultra_stage5.py` 用原 create_agent、协作 Middleware 和委派工具；Node 使用官方 A2A、原生 Pi Agent、真实 OpenAI-compatible SSE 适配器和六工具远端适配。模型物理响应可控，没有真实 Provider 消费。

- Main 动态创建两个独立 Worker，两个分支通过 bash、read_evidence、report_finding 推进；Main 在 Worker 未结束时收到候选，发送 stage4-main-clue，由原生 steer 纳入后续模型请求。
- 第一 Worker 完成后，Main 以其真实 delegation_id 创建第三个委派；新 Worker 的物理模型请求必须包含历史工具结果和已消费补充，否则合成 Provider 直接失败。不是只凭 context_id 或 API 成功判断恢复。
- Linux 版本实际执行 `printf synthetic-goal-result:recovered-clue`，以及 `sleep 2; printf stage4-wait`，通过生产同款控制端工具 API、Operation/fence 和独立 Linux Executor 的真实命令进程。模型把真实历史结果与 Main 线索组合为合成目标结果。
- Main 从候选事件真实 output_refs 输出 Operation/Artifact/资源/哈希引用，取消另一分支；最终 Linux 回执为 cancelled、unconfirmed_stop=null。测试核对三套身份不同、原任务仍 completed、新任务 completed、原历史含配对工具结果且无 thinking。

最终结果：`synthetic-goal-result: recovered-clue; historical-tool-output=true; prior-supplement=true`。完整 Main 复盘和测试附加的脱敏源历史见 linux-ctf-recap.json；其中 source_transcript 是验收程序从真实持久记录导出的附加证据，不冒充 Main 新执行步骤。临时数据库和本机测试目录随后清理，导出引用及有界文本保留；它们不是日常库可查询 ID。

真实 Linux 使用既有 fixture_executor 创建独立目录、端口、数据、凭据及 Executor 进程，不改日常 Kali。复用已验收且与当前执行端源码一致的 wheel；结束时校验 PID 身份并停止专用进程，Linux fixture 文件保留。linux-fixture.txt 记录最终 PID/目录及 exit=0。

## 实际验证结果

| 范围 | 结果 | 证据 |
| --- | --- | --- |
| 唯一完整 Python unit + integration 回归 | 1106 通过、1 失败、3 跳过，464.22 秒 | regression.xml/log |
| 完整回归中的 Node 套件 | 34 通过、0 失败、0 跳过 | node-all.log；已含在 Python 启动器，不累加 |
| Stage 5 全部定向用例 + Node 启动器 | 6 通过 | final-focused.xml/log |
| 六工具/A2A 两场景 + Node 启动器补验 | 3 通过 | compatibility-final.xml/log |
| 最后冻结源码的 Node 启动器 + 完整合成闭环 | 2 通过 | frozen-focused.xml/log |
| 最终 Main 引用版的独立 Linux 完整合成闭环 | 1 通过，35.68 秒 | linux-ctf.xml、linux-ctf-final.log、linux-ctf-recap.json |
| 前端 | 69 通过，7 文件 | frontend-tests.log |

唯一完整回归失败为 test_all_eight_tools_over_a2a_with_parallel_workers[eight-tools]：保守容量检查错误应用于全新 Worker，使旧六工具流程在完成前失败。已把新增检查限定于历史续用，未降低原断言，六工具两场景定向通过。冻结后仅补验受影响链路，没有重复全量。完整回归启动后还收尾了历史凭据脱敏、合成复盘证据字段和新任务 Mock 用量计算；final-focused/frozen-focused 与 Linux 最终场景覆盖这些相应边界。不能将不同源码轮次合称最终全量通过。

覆盖还包括：缺历史、坏哈希、跨 Session、非完成状态拒绝；无模型调用的恢复失败；配对损坏、超长历史、续用上下文容量拒绝；移除私有推理/旧系统基线；新工具执行闭包；WorkerStore 重建并执行恢复函数后仍可读取已完成历史；取消来源拒绝和新旧身份隔离。原 Stage 1～4、Standard、取消/未知执行与真实证据兼容由完整回归及所列补验共同约束。

三个跳过项是两个 Windows 符号链接权限用例和一个未配置 Xiaomi API Key 的真实供应商测试。开发期失败完整保留：最初合成 Main 反复查询触发递归上限；历史实现初版未处理 system/text 数组和 JSONB 键序；首次 Linux API 缺少 Windows USERNAME 导致 SSH 启动失败；初次使用脚本导入路径错误。修复后相应测试通过，未删除断言。最初强制 cancelled 的断言调整为检查真实回执并披露 cancel_requested；最终 Linux 版本实际确认 cancelled。

依赖同步、Worker TypeScript build、Pyright（0 errors/warnings）、UTF-8 检查（751 文件）、协议副本检查、OpenAPI 导出、前端类型生成和生产构建均通过，日志在本目录。前端仍有既有 bundle 大于 500 kB 提示。活动源码范围 Ruff 通过；仓库级 `ruff check .` 仍有既有 experiments 的 57 项错误，未修改无关冻结实验，不声称仓库全部 Ruff 通过。

## 实际部署与数据保留

1. 部署前两 Run 均 paused、无运行 Worker、日常 Kali active_jobs=0。备份 `data/backups/ultra-goal-stage5/20261104T070435139272Z`：数据库与工件完成，verify-backup 校验 6755 文件通过。
2. 日常库迁移到 e05b731f4d69，历史任务不回填虚假消息。Worker 角色只新增 histories SELECT/INSERT，实查 app schema USAGE=false；无业务数据库凭据传入 Worker 模型或 Executor。
3. Worker 最终构建已在无活动请求时重启加载，Card 0.4.0，经官方 Python A2A Client 连接通过；未鉴权 health=401，鉴权 health 保持 bailian / deepseek-v4.1-flash，当前请求 0。进程身份见 worker-process.json，compiled SHA256 和数据库权限见 worker-loaded.json。
4. 桌面 Rexak Agent.lnk 仍指向本仓库 start-workbench.cmd。实际执行原入口 `--api-only --no-browser --smoke-seconds 8`，数据库、SSH、Executor、API 启动后正常退出。未启动日常 Runner 或恢复暂停任务；API 验收结束后退出，数据库与 Worker 保持运行，原双击流程可继续使用。
5. 日常 Kali 24 文件哈希、executor_id=kali-01、身份/能力匹配，boot_id=2268770-6c37d7e87528、active_jobs=0；执行端源码未改，保留原进程。专用 Linux 测试进程与日常实例分离。
6. preservation.json 确认业务表计数、两个 paused 状态指纹、.env 哈希及日常 Kali boot 一致。新测试数据只进入隔离数据库，不写日常 Session；凭据、历史运行数据及暂停状态保留。

## 剩余限制

- 仅明确选择已完成任务的有界消息续用，不承诺中断/未知操作恢复；旧版未存历史任务必须失败。超限需要新任务配合证据引用，没有自动压缩/总结。
- 恢复的是移除私有推理、凭据形态数据和运行基线后的消息，不是原始供应商思考或无损运行快照。脱敏不保证识别任意被模型改写的秘密；服务进程与私有数据库属于既有可信边界。
- 当前历史只支持原工具的文本内容。图像/自定义消息、异常或不完整轮次不可恢复，明确标记不可用；不会静默降级成成功。
- Main 的目标判断/复盘是提示与现有工具能力，没有额外强制 Flag 验证器；真实模型是否正确遵循、外部平台是否接受，需要用户后续真实 CTF 测试。合成模型只证明协作链路和引用边界。
- 目录隔离仍是既有 trusted Executor 授权下的工作区隔离，不是 OS 沙箱。本阶段没有扩大工具权限或安排虚拟机。
- 未确认取消不伪造终态；实际 unknown 仍需原对账。结果可输出，不保证 Run 在存在真实未知资源时立即成为 completed。

本阶段开发停止，等待用户安排最终独立审查。
