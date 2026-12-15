# Ultra Goal 第二阶段：上下文交接与按需证据读取

日期：2026-11-04（北京时间）。基于 Stage 1 实施报告、0019–0020 和当前源码增量开发，没有调用高级审查模型，没有访问真实靶场，没有修改 Kali。未进行 Git commit / push。

## 交付范围

Pi Worker 现在可通过控制端自主查询当前任务允许的 Session 历史证据，并按 Artifact ID 分段读取。推荐 context_refs 不限制目录发现范围。Worker 可把真实读取收据及证据引用随 A2A Artifact 返回；Main 验证来源后回收，合法引用不生成 confirmed Finding。

Main 继续使用原 Python LangChain create_agent / LangGraph，Worker 继续使用 Pi 原生 ReAct。没有加入 Planner、向量检索、自动历史摘要、额外模型裁判、跨 Session 记忆或新的执行循环。

Worker 百炼 DeepSeek 配置保持第一阶段：deepseek-v4.1-flash、temperature=1、max_tokens=393216、context_window=1000000、每次模型请求 300 秒、隐藏重试为 0。本次沿用已独立加密保存的配置和密钥，没有修改主 Agent 设置，也没有将密钥写入 A2A、代码或报告。

当前 Git HEAD 为 `a5520782651ecb5dd95a7b7d238091570fe08645`；本阶段是现有未提交工作树上的增量，不是该 HEAD 已包含的提交。既有未提交 Ultra 和其他实验材料保留。源码指纹及交付清单见 source-manifest.json。

## 实际调用链与访问控制

```text
原 Main delegate_task
 → objective / background / completion_requirements / context_refs
 → Python 校验引用 + handoff_snapshot + session_read_v1 能力声明
 → 原 A2A / reserve / claim → Pi Agent 原生循环
 → list_evidence 或 read_evidence
 → 运行时填充固定身份、HMAC 凭据、固定控制端 URL
 → POST /api/internal/delegations/{delegation_id}/evidence
 → 核对远端持久 running 身份 + 本地 Session/Run/授权/租约/控制版本
 → ArtifactStore 根路径校验 + 原件大小/SHA256 + 完整脱敏 + 视图分段
 → 原 Artifact/CAS + 稳定审计收据
 → Pi 继续自主分析 → A2A WorkerResult（evidence_refs / evidence_reads）
 → Main 对照收据、响应 CAS、范围/视图哈希和当前来源验证 → 原结果工件
```

- URL 只在后台配置，默认由启动脚本传入本机 API 端口；要求回环 HTTP 且无路径、查询、凭据。模型参数只有 query/cursor 或 Artifact UUID/offset/limit，不能指定服务地址、Session、文件路径或任意数据库查询。
- 复用已存在的 Worker 服务密钥，派生绑定 delegation_id、A2A task_id、worker_id、context_id 的 HMAC。主控制台访问令牌、数据库凭据和模型密钥不传给证据工具。签名与身份在工具运行闭包中，不放入模型参数和返回内容。
- 每次请求核对 Node 的持久请求 phase=running、取消标志和真实服务端 Task / Worker / context 映射，处理第一次读取早于 Python 收到提交响应的竞态。之后在本地按 Session → Run → Delegation 锁顺序检查 owner、父子归属、running、取消意图、owner generation、control version、租约与 tool_allowlist。没有运行中热切换或新权限确认步骤。
- 读取结束再次检查租约；缓存收据返回前也执行身份和权限守卫。父暂停、取消、终态、控制版本变化、租约失效或权限撤销后不能靠重放旧 ToolCall 继续读取。
- Node 在请求前、收到响应后均检查当前执行句柄/持久 claim/fence 和取消信号；控制端不可用或读取失败通过工具错误返回，不绕过控制端读取文件或业务表。
- Worker 仍只有本机受限 ultra_worker 数据库角色。新业务审计表无权限授予；部署实查 app schema USAGE=false、delegation_evidence_reads SELECT=false。执行端 Scope、Operation、fence 与身份没有变更。

## 证据目录、内容及来源

- 目录每页 20 条，按 Artifact UUID 稳定排序，next_cursor 翻页；可按已有 summary 做简单文本过滤。只查当前父 Session，不做全历史检索或向量召回。推荐引用单独标注，目录不被推荐列表裁剪。
- 排除 secret 级工件、ModelCall.response_artifact_id 指向的模型正文归档，以及内部 worker-evidence 交付工件。目录只返回有界脱敏摘要和来源元数据，不复制 Main 完整消息历史。
- 复用 ArtifactStore 的路径解析、读取和现有字段/文本脱敏。Worker 的分页发生在**完整脱敏之后**，避免凭据刚好被原始片段边界拆开而泄漏；不改变原 Main read_artifact 的工具接口或读取语义。
- 当前支持 UTF-8 文本、JSON/XML/JavaScript 及对应 +json/+xml 媒体类型。单个源工件上限 8 MiB，每次视图返回最多 16384 字节，默认 8192。非法 UTF-8、二进制、文件缺失、路径越界、大小/哈希不匹配均明确返回错误；保留原件，不猜编码。
- 先对实际读取字节核对原件大小及 SHA256，再生成完整脱敏视图。原件 sha256 与 view_sha256 分开，offset/next_offset/returned_bytes/view_total_bytes 均指脱敏 UTF-8 视图。非字符边界 offset 明确拒绝，分片末尾不截断 UTF-8 字符。
- 返回 source_operation_id、captured_at、原件哈希、媒体类型、原始 byte_size、source_truncated，以及当前视图片段的 truncated。原件采集截断与分页截断是两个不同字段。
- 推荐引用保留 handoff_snapshot 来源约束，变化时返回 source_reference_changed；目录发现的其他工件也在读取时校验当前 Session、可用性和原件哈希。没有按旧内容悄悄替换成新证据。

## 审计、幂等与结果可信度

只新增 `app.delegation_evidence_reads`，字段为稳定收据 ID、delegation_id、Pi tool_call_id、请求摘要、请求工件 ID、源哈希、响应 Artifact ID 和时间。响应正文及实际范围落原 CAS，不存完整 Pi/Main 消息历史，也不新增可写记忆或通用状态表。

- 收据 ID 为 `uuid5(delegation_id,"evidence:" + tool_call_id)`；同身份同参数返回已保存响应，同键参数变化返回冲突。目录和授权内的逻辑读取失败也保留响应收据。未知网络结果不需要重采集原目标，重复只读请求沿同一 ToolCall 对账。
- 目录记录/初始推荐引用不算正文读取。只有成功、非空读取响应被 Pi 运行时接收后才进入 result.evidence_reads。所有页的交付记录保存在审计表；最终结果每个工件保留最近一页收据，最多 16 个工件，较早页仍可查原审计。
- 收据证明控制端读取并形成响应，**不能证明模型理解**；控制端提交后响应丢失时也不能证明 Pi 已收到。实际返回范围与截断信息不会伪装成全文已读。
- Main 要求 evidence_refs 与 evidence_reads 对应，逐一核对收据归属、源 ID/哈希、CAS 响应、视图哈希、范围及截断、当前来源元数据和实际原件哈希。目录引用、伪造范围、其他委派收据、变化/不可用原件均不能成为有效结果证据。
- 结果不可信时拒绝写结果工件，仍保留已核实的远端执行终态。合法证据引用和任务 completed 都不等于漏洞 confirmed；没有新增 Finding/Verification 写入路径。

## 关键源码与文件

新增：

- `src/agent_workbench/contracts/worker_evidence.py`：WorkerEvidenceRequest / EvidenceReadRef。
- `src/agent_workbench/domain/worker_evidence.py`：evidence_signature、visible_evidence、verified_source、read_view、guard、WorkerEvidenceService.handle、validate_result_evidence。
- `src/agent_workbench/api/worker_evidence.py`：私有鉴权回调，未加入浏览器 OpenAPI；不放宽普通 API 的 Cookie/CSRF 要求。
- `worker/src/evidence.ts`：固定控制端、任务身份闭包、list_evidence / read_evidence、取消检查和收据收集。
- `migrations/versions/c83f510d2b47_worker_evidence_reads.py`，前序 b72e409c1a36。
- `tests/integration/test_worker_evidence.py`、`worker/test/evidence.test.ts`、`worker/test/evidence-a2a-server.ts`。
- `scripts/verify_ultra_evidence_model.py`：显式授权的隔离真实模型验收入口。
- `docs/decisions/0021-ultra-session-evidence.md` 和本报告/验证材料。

修改：

- `contracts/delegation.py`：可选 evidence_access、默认空 evidence_reads 和能力说明。
- `domain/agent_delegations.py`：仅新委派增加能力/工具授权快照；结果证据验证接入。
- `persistence/tables.py`、`api/app.py`：审计表和私有路由。
- `agent/factory.py`、`tools/delegation.py`：只更新 Ultra 能力和交接说明。
- `worker/src/pi-runtime.ts`、`executor.ts`、`server.ts`、`task-package.ts`：按持久任务能力装配工具、绑定身份、回收读取引用。
- `scripts/start_ultra_worker.py`：可信启动环境增加固定控制端地址。
- `tests/unit/test_state_upgrade_guard.py`：精确校验新迁移 head，保留旧版/未来版拒绝断言。
- `web/src/console/Ultra.tsx`、`web/src/api/generated/schema.d.ts`、`docs/implementation-status.md`：能力文案和生成类型。

没有删除源码，没有新增依赖或升级 SDK。Standard 不注册新的 Worker 工具，不调用证据回调；旧 handoff_snapshot 不被回填权限，旧 WorkerResult 默认空 evidence_reads，历史 Task 继续按原方式核对。

## 实际验证

各执行独立记录，不相加冒充同一次全量结果。

| 命令/范围 | 通过 | 失败/错误 | 跳过 | 证据 |
|---|---:|---:|---:|---|
| 首轮 `uv run pytest tests/integration/test_worker_evidence.py -q` | 8 | 1 启动错误 | 0 | evidence-initial.xml/log |
| 单项跨语言启动复查（修正用户目录后） | 0 | 1 启动错误 | 0 | Windows Uvicorn 覆盖 Selector；改走仓库已有 workbench api 启动链 |
| 修正后的单项真实 A2A + 分页历史证据链 | 1 | 0 | 0 | chain.xml/log |
| `uv run pytest tests/unit tests/integration -q --tb=short --junitxml=reports/ultra-goal-stage2/regression.xml`，完整 Python 单元/集成回归 | 1068 | 2 | 3 | regression.xml/log |
| 授权 allowlist 收口后 `uv run pytest tests/integration/test_worker_evidence.py -q --tb=short --junitxml=reports/ultra-goal-stage2/evidence-final.xml` | 13 | 0 | 0 | evidence-final.xml/log |
| 补充模型归档/secret 隐藏和目录分页校验 | 1 | 0 | 0 | catalog-final.xml/log |
| `npm --prefix worker test`（普通环境） | 17 | 0 | 4 | node-initial.log；缺独占 PostgreSQL 的可靠性用例明确跳过 |
| 独占 PostgreSQL 中 `node --import tsx --test test/evidence.test.ts test/model-provider.test.ts test/pi-runtime.test.ts test/reliability.test.ts` | 21 | 0 | 0 | node-all.log；为该执行新建迁移空库并于结束删除 |
| `pnpm --dir web exec vitest run` | 69 | 0 | 0 | frontend-tests.log |
| 显式真实百炼证据任务 | 1 | 0 | 0 | live-model.json/log |
| 第二轮完整回归 | 未取得最终统计 | 未取得最终统计 | 未取得最终统计 | 按用户“不要反复做相同测试”指令立即停止；regression-final.log，不算通过 |

启动错误均发生在测试夹具：先是清理环境后缺少 USERPROFILE，再是直接 uvicorn.run 覆盖 Windows Selector 策略；已改用仓库正式 CLI 的程序化 Server.serve 路径，没有修改生产事件循环或降低断言。另修正了新增测试的 UUID 导入和 TS 工具参数类型。没有把这些中间失败当作通过结果。

首轮完整回归的两项失败分别是测试进程已缓存的旧 UUID 导入，以及全量执行期间授权收口造成父测试进程与新 API 子进程加载了不同版本。修改完整回归正在使用的源码是本次验证安排的问题。源码固定后的 13 项定向执行包含这两个失败用例且全部通过；这是修复复验，**不能表述成一次全量零失败**。第二轮全量按用户要求停止，此后不再重复跑测试。3 项跳过仍为 Windows 符号链接权限条件 2 项、未配置 XIAOMI_API_KEY 的原 framework compatibility 真实模型用例 1 项；独立百炼验收已另外实际通过。

构建/静态检查：

- `npm --prefix worker run build`：通过，含 TypeScript 类型检查。
- `pnpm --dir web build`：通过；保留既有大于 500 kB bundle 提示。
- `uv run pyright`：0 errors / 0 warnings。
- `uv run ruff check src tests scripts migrations`：通过；未宣称历史 experiments 的仓库根级 Ruff 全部通过。
- `uv run python scripts/check_encoding.py`：通过；见 encoding-final.log。
- `uv sync --frozen --all-packages --group dev`：通过。
- 从实际 OpenAPI 生成前端类型，未手工维护新的前端枚举。

覆盖包括：原 create_agent Main 委派/回收与 Standard 独立路径、A2A 状态与原六项可靠性修复、新任务包、分段/多字节/完整脱敏、同 Session 的非推荐发现、哈希变化/缺失/非法编码/二进制/路径拒绝、跨 Session、凭据/身份伪造、停止控制/租约/权限撤销、重复参数冲突、伪造读取范围和结果引用。未重复访问真实靶场或额外测试供应商错误。

## 少量真实模型证据

命令：`uv run python scripts/verify_ultra_evidence_model.py --real-model --output reports/ultra-goal-stage2/live-model.json`。

使用临时独占 PostgreSQL、临时工件目录、独立本地 API/Node 进程。生成两份带随机 PART 值的合成历史材料，初始只推荐第一份，真实模型必须读到第一份的 NEXT 才能定位第二份；答案没有放入目标或背景。结束后停止本次进程并删除测试库。

- 真实百炼调用 4 次，目录查询 1 次、正文读取 2 次，成功回收两个真实可校验的证据引用。
- 最终给出正确合成拼接代码，状态 completed；没有真实目标交互和漏洞验证。
- 每轮模型调用测量累计 8139 ms（含前置记账开销），不是整个验收墙钟耗时。
- 非缓存输入 3076、缓存读取 4864、输出 941、缓存写入 0；四次均收到 usage，没有估算费用。
- 目录只算目录审计，正文结果分别带源/视图哈希、实际字节范围和收据。未保存模型私有思考、完整消息历史、Provider 密钥或认证头。

该真实验证完成于最后的授权 allowlist 收口前；收口后采用 13 项确定性测试验证同一通道，不为重复确认额外消耗真实模型调用。

## 部署与数据保留

- 日常库迁移前有两个 paused Run，无活动 Worker 请求。完整备份：`data/backups/ultra-goal-stage2/20261104T002721676553Z`，校验 6755 个文件。
- 日常库已增量迁移到 c83f510d2b47。旧会话、模式、Checkpoint、Plan、Memory、Operation 和暂停状态未主动修改或恢复。
- 核对无 reserved/running 请求后，只更新已核验仓库路径的 Worker 进程。新 Agent Card/health 显示百炼 DeepSeek、session_evidence_and_mock；构建指纹和角色权限见 worker-loaded.json。没有新增业务库权限。
- 桌面原 start-workbench.cmd 的 API-only / no-browser / 8 秒烟测通过数据库、SSH、Executor 和 API 检查后退出；没有启动日常完整 Runner。
- 部署前后核对现有业务表计数、暂停状态摘要和 .env 指纹；新审计表为空。结果见 preservation.json。
- Kali 的 23 个 Python 文件哈希一致、身份一致、active_jobs=0、boot_id 保持；只做只读核对，不修改或重启 Kali。

## 剩余限制与后续衔接

1. 仍不提供 Kali、Shell、目标 HTTP、浏览器或其他真实执行工具。后续真实操作必须单独设计 Executor 子身份和 Scope/Operation/fence 适配。
2. 不实现重要发现实时推送、Main 追加线索、Worker 间通信、Pi 完整历史恢复/续用、递归委派、任务 DAG、共享黑板或跨 Session 记忆。
3. 单源上限 8 MiB，二进制/非 UTF-8 无自动转换；没有 OCR、压缩包或大文件流式脱敏。每页重新做有界原件校验和完整脱敏，没有引入复杂视图缓存。现有脱敏规则为字段/模式脱敏，不能保证识别所有未标记、无字段线索的秘密。
4. 同 Session 读取使用短事务按父边界串行，优先控制一致性；目录无相关性评分，简单分页与摘要过滤不代表智能检索。
5. 所有读取页可在业务审计表/CAS 中追溯，但尚无专门审计 UI 或新的导出入口。最终 WorkerResult 仅保留最近 16 个工件的最新成功页收据，不能据此声称全文阅读；保留审计与原始证据生命周期沿现有 Session 备份/删除机制。
6. HMAC 复用可信 Node Runtime 服务密钥，隔离模型参数和不同任务工具闭包；不是对 Node 进程已被攻陷或同用户操作系统权限的隔离承诺。下一阶段若拆分进程或多租户，需独立服务身份/凭据和更强运行隔离。
7. 控制端生成收据后网络响应丢失，收据仍存在；重放可取回相同内容，但不能把交付尝试当作模型已理解。目录和推荐引用始终不算实际正文读取。
8. 保留原重启 interrupted/unknown、不自动重发模型推理、不宣称取消已停止未知远端 Operation 的限制。证据工具的失败不会绕过控制端或静默降级执行模式。

只完成第二阶段。证据来源合法、读取成功和模型分析正确是不同层次；本阶段没有额外模型裁判来替代独立验证。
