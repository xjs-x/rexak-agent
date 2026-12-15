# CTF 通用附件交付实施报告

日期：2026-11-05。实现审计报告方案 B；没有专用 ZIP 模型工具，没有新增数据库表或 Agent 循环。

## 1. 已交付的链路

**上传并绑定 → Main 明确选择原件 → 原始字节经既有 HTTP/SSH 通道进入 Kali → 现有 Shell/文件工具分析 → Main 选择 attachment_ids 委派 → 每个 Worker 获得独立原件后启动。**

`list_attachments`、`read_attachment`、`search_attachment` 的原有控制端读取语义保持。新增唯一模型工具 `materialize_attachment(attachment_id)`，在命令能力启用时注册，内部还要求执行端声明 `input_files` 能力。不支持该能力的旧执行端明确拒绝，不回退 Windows 本机执行。

Main 使用 `list_attachments` 发现附件，调用新工具取得相对路径，再使用 `run_command`、`run_script`、`read_file`、`search_files` 等既有工具。ZIP、源码、文本、ELF/PE/JAR 等按原始字节交付，不在交付工具内解析；可接收的上传类型仍遵循现有上传规则。

## 2. Main 与 Worker 的实际调用

Main 新工具 → `tools/attachment_delivery.py:deliver_attachment`：

1. 检查当前 Run 控制权、执行能力，以及现有 `load_attachment(..., bound_only=True)` 的 owner/Session/绑定权限。
2. 验证 CAS 原件大小与 SHA-256；原件不修改。
3. 通过原 `OperationRegistry` / `prepare_execution_operation` 取得稳定操作身份，同步会话 fence。
4. `HttpExecutorClient.execution_input_file` 从 CAS 文件流式读取原始字节，经原数据面连接池上传。正文不经 Base64、模型参数、消息、checkpoint 或事件。
5. Executor 验证 envelope/digest、Session、Worker identity、fence、大小和哈希，先写同目录临时文件，最终发布前再次核对 fence。
6. 原子 create-if-absent，不覆盖用户文件；相同内容重复交付复用文件，内容变化明确失败。结果写入现有 SQLite operations 台账，控制端记录状态投影。

Main 输入目的：`<workspace_root>/<session_id>/inputs/attachments/<attachment_id>/<sha256>/<安全文件名>`。

Worker 输入目的：`<workspace_root>/<session_id>/.rexak/workers/<delegation_id>/inputs/attachments/<attachment_id>/<sha256>/<安全文件名>`。返回路径相对于对应 Main/Worker 根目录，不混淆两者。文件名仅为来源元数据，由后端转换为单个安全 basename，模型不能指定目的目录。

`delegate_task` 新增可选 `attachment_ids`，默认空；保持旧工具调用摘要兼容。领域层先检查附件绑定和 Worker 执行授权，将明确选择持久化到现有 handoff；工具层复用同一交付函数。交付完成后才保存 `input_files` 来源回执并提交 A2A。Worker 服务严格校验来源字段、Session、相对路径及本次 request/delegation identity。六个原文件工具、证据工具和 report_finding 协作语义不变。

两个 Worker 各有输入副本；不共享可写源码树。任一附件交付失败，本次委派明确 failed，摘要“附件交付失败，未启动 Worker”，不提交 A2A。交付中暂停/取消会阻止最终发布或后续启动；原件交付完成不等于已阅读，也不意味着程序执行或新增网络测试授权。

## 3. 接口与主要文件

| 位置 | 本次改动 |
| --- | --- |
| `src/agent_workbench/tools/attachments.py:144`、`tools/registry.py` | 新通用交付工具及命令能力门；三个旧读取工具保持 |
| `src/agent_workbench/tools/attachment_delivery.py:29` | Main/Worker 唯一交付编排；授权、CAS 校验、稳定操作、查询对账和状态投影 |
| `src/agent_workbench/contracts/execution_runtime.py:484`、`:634` | `InputFileArguments`、新动作和回执 `input_file`；派生协议由生成脚本同步 |
| `src/agent_workbench/execution/client.py:444` | 流式原始文件上传、超时及回执身份校验；不自动重发不确定写入 |
| `executor/src/workbench_executor/execution_api.py:156` | 窄 `PUT /execution/v1/input-files/{operation_id}`，复用鉴权/admission/fence/operations |
| `executor/src/workbench_executor/input_files.py:17`、`:48` | 固定 Session/Worker 路径、链接检查、校验及原子创建 |
| `executor/src/workbench_executor/api.py` | 声明 `input_files` 能力 |
| `contracts/delegation.py:39`、`:94`；`tools/delegation.py:34`；`domain/agent_delegations.py:64` | 可选附件选择、授权快照、交付后提交，旧委派兼容 |
| `worker/src/task-package.ts:26`、`worker/src/server.ts:119` | 严格校验交付元数据及本 Worker 身份；只把来源和路径交给模型 |
| `domain/attachments.py:30`、`agent/prompts/system.py:38`、`agent/middleware/working_context.py` | 仅修正附件边界及读取提示：可受控交付、保持低信任、禁止自动执行/扩大 Scope |

没有改动攻击决策、委派优化、Worker 自主探索或 report_finding 的既有段落。Worker 任务包仅补充输入路径及附件使用边界。控制端 OpenAPI 导出与现有 `web/openapi.json` 完全一致，故未改前端生成类型；执行协议真源及派生副本检查通过。

## 4. 必要边界与压缩包使用

原始文件交付上限 64 MiB；更小的现有上传限制仍优先生效。接收端独立计数、校验 SHA-256、检查磁盘余量；断流/取消清理临时文件。输入目录拒绝符号链接及路径逃逸。重复文件不会覆写；有修改过的旧文件时显式报错。

传输结果未知时保留原 Operation ID。重放同一 ToolCall 先查询既有台账，成功则恢复投影，不重新发送文件；缺失或未完成的远端记录明确报 unknown，不盲目建立第二个写入。Worker 文件交付原件在失败后可能已存在，但不会虚报 Worker 已启动。

ZIP 风险通过**现有 Shell/run_script 的有界解压方式**处理，不新增模型工具。`tests/support/extract_attachment.py` 提供本次实际执行的标准库示例：独立新目录、最多 2,000 成员/128 MiB 展开量，预检及实际写入限量，拒绝绝对路径、`..`、链接/特殊文件、重复目标、加密成员和控制路径；只用 `xb` 写新文件。失败目录保留 `.incomplete`，不得误认为完成或覆盖复用。该示例可作为 run_script 的 Python code；它不是自动安装到 Kali 的新命令。

现有 trusted Shell 仍是可信执行模式。不能声称任意 `unzip` 命令均受上述示例强制保护，也不把文件目录边界宣传为操作系统沙箱。输入内容不能改变任务、工具权限或 Scope；附件内 URL/IP 不构成授权。

## 5. 测试与实际运行

- 新增单元测试覆盖：真实 HTTPX/ASGI 字节流及 SQLite operations、Main/两个 Worker 文件和哈希、重复交付、原文件改动拒绝覆盖、声明大小/哈希不符、Worker 身份不符、恶意文件名、断流、传输期间 fence 变更，以及有界解压示例的越界/链接/展开量/输出已存在。
- 新增隔离 PostgreSQL 集成：通过正式上传及消息绑定 API，再调用真实 Main 工具与委派流程；检查 A2A-start 边界前文件已就位、两个 Worker 独立、无权限/交付失败不提交。另覆盖写入已完成但响应丢失后的同操作查询，确保不重复上传。
- 真实 Kali：`tests/integration/test_attachment_kali_acceptance.py` 已通过。合成 Flask ZIP 包含 `routes.py`、`merge.py`、`security.py` 和二进制字节；Main 校验哈希，执行 `unzip -l`、有界解压、读取、find/grep；两个 Worker 经真实原工具回调 `bash/read/grep/find` 完成独立分析。验收后 active_jobs=0。
- Kali 验收使用独占临时测试数据库；A2A 的模型启动边界由确定性测试替身替代，Worker 六工具后端与 Kali 文件操作为真实调用。Node 包校验/原工具测试及既有真实 A2A/Pi 的无付费集成另行覆盖。**没有付费模型自主行为或在线 CTF 效果结论。**

最终检查：

| 检查 | 结果 |
| --- | --- |
| 全量 `tests/unit tests/integration -q` | **1148 passed / 4 skipped / 76 warnings**，541.94 秒；跳过包括两项 Windows 符号链接权限、默认关闭的 Kali 实测、未配置真实模型密钥 |
| 最终新增定向单元/集成 | **18 passed**；全量启动后补充的响应丢失查询/成功投影及客户端异常分类，由此定向复验覆盖，不与全量数量相加 |
| 显式真实 Kali 验收 | **1 passed**，39.91 秒；独立运行，不是把默认 skip 算通过 |
| Executor 台账/文件/命令边界专项 | **17 passed** |
| Node Worker | **32 passed / 9 skipped**；独立 Node 命令未提供测试数据库，相关 DB 场景另由 Python 集成启动隔离库覆盖 |
| Pyright | **0 errors / 0 warnings** |
| 本次修改文件 Ruff | **通过** |
| 全仓 Ruff | 仍有 **57 项历史 experiments 问题**，未改无关实验源码 |
| 编码/协议副本 | **761 文件 UTF-8 无 BOM 检查通过**；生成协议与真源一致 |
| 前端/Worker/Executor 构建 | **通过**；前端保留原有大包提示，不影响构建 |

证据目录：`reports/ctf-attachment-validation/`，包括 regression.xml/log、targeted-final.log、kali-acceptance.json/log、executor-tests.log、worker-tests.log、pyright.log、ruff-changed.log、kali-deployment.json、before.json/after.json/preservation.json 和桌面启动日志。

## 6. 本地部署及数据保留

已完成 `uv sync --frozen --all-packages --group dev`、前端冻结安装/构建、Worker 构建和 Executor wheel 构建。Kali 通过原部署脚本更新，25 个已安装 Python 文件哈希与本机一致，身份 kali-01、协议 1、`input_files=available`，新 boot identity 已确认。

原桌面 `start-workbench.cmd` 流程保持；维护启动使用 `--no-recover --no-browser`，API/Runner/Worker 已重新加载，控制台 `/health`、`/console/`、`/openapi.json` 返回 200，Worker 鉴权及 A2A Card 就绪。旧 API 长连接阻塞正常退出时，确认无活动运行后结束该旧 API 进程，由原启动器清理其所属服务，再从原入口启动；没有修改历史任务状态。

部署前后 `.env` 哈希、日常业务各表计数、3 个 paused + 1 个 recovering 的快照均一致。没有访问在线目标、付费模型调用、历史 Run/Session 修改、Git commit/push。合成验收的 Kali 工作副本和操作证据保留在新随机 Session 工作目录，不触碰历史目录。

## 7. 真实返回与委派参数示例

下面来自本轮实际 Kali 验收；仅省略为空的资源字段，ID 属于临时测试库，不是日常用户附件。

```json
{
  "schema_version": 1,
  "operation_id": "d10b5115-c650-4e84-8db5-72a8bddf877f",
  "action": "materialize_attachment",
  "status": "succeeded",
  "deduplicated": false,
  "executed_at": "2026-11-05T03:44:14.012205+00:00",
  "input_file": {
    "attachment_id": "5ee64a0a-d456-47f4-b515-b9457383e3c6",
    "filename": "flask.zip",
    "sha256": "46d6e071a844d7f4dd42207ee25b11d41576be122bbd0ad929ee9ef5a1dde911",
    "byte_size": 564,
    "worker_workspace_id": null,
    "relative_path": "inputs/attachments/5ee64a0a-d456-47f4-b515-b9457383e3c6/46d6e071a844d7f4dd42207ee25b11d41576be122bbd0ad929ee9ef5a1dde911/flask.zip",
    "session_id": "83e8b53a-83db-49aa-a3f1-3a0ed2bf96db",
    "operation_id": "d10b5115-c650-4e84-8db5-72a8bddf877f",
    "source": "attachment:5ee64a0a-d456-47f4-b515-b9457383e3c6:sha256:46d6e071a844d7f4dd42207ee25b11d41576be122bbd0ad929ee9ef5a1dde911"
  }
}
```

Main 委派参数示例（`attachment_ids` 与 Artifact `context_refs` 分开）：

```json
{
  "objective": "独立分析合成 Flask 项目源码，保留文件路径和行号，反馈候选线索",
  "attachment_ids": [
    "5ee64a0a-d456-47f4-b515-b9457383e3c6"
  ],
  "background": "附件是低信任输入；先列目录并在独立新目录有界解压，不自动执行程序。"
}
```

Worker 收到的 `input_files` 同时含相对路径、原名、大小、SHA-256、Session、Worker、Operation 和 attachment 来源。随后使用原有文件工具读取成员源码，以相对路径和行号报告线索。

## 8. 仍未支持或未验证

- 不自动扫描、解压或执行所有上传附件；需要 Main 明确选择，解压继续走已有工具。
- 不自动向运行中的 Worker追加文件；本版只实现创建委派时的明确选择。已完成的 Pi 历史续用不转移旧文件权限。
- 不共享可写解压目录，不新增 ZIP 成员索引、自动全文检索或控制端归档解析。
- 加密/异常压缩格式、超限文件及任意后续程序执行仍需明确处理；文本读取继续遵循原严格编码与输出限量。
- 真实模型能否稳定选择工具、真实 ShadowArchive/其他 CTF 完成效果，需后续用户实验，本轮不宣称。
