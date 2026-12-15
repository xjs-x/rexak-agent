# Worker 工件执行来源修复（2026-11-08）

## 交付范围

最初交付只修改源码并运行定向测试，未部署或重启。未修改历史工件、Prompt、Agent 循环、A2A、report_finding 或 Executor 源码；未提交、推送、执行历史命令、访问 CTF 或调用模型。保留工作区原有修改。随后用户明确要求同步桌面入口与 Kali，完成情况见末节。

## 文件职责

- `src/agent_workbench/domain/execution_provenance.py`：只读关联、权限边界复核、有限脚本来源引用、有界展示及新增来源字段脱敏。
- `src/agent_workbench/tools/evidence.py`：保留 ToolResult JSON，在 `data` 中增加可选 `execution_provenance`。
- `src/agent_workbench/domain/worker_tools.py`：首次登记子操作时保存脱敏请求 CAS 工件，以稳定 `uuid5(operation_id, "execution-request")` 标识；在原 execution_context 中记录工件 ID、工作目录和是否脱敏。父操作新增实际工作目录。重放不覆盖来源。
- `tests/integration/test_execution_provenance.py`：独立临时 PostgreSQL、CAS 和 Fake Executor 的端到端读取与隔离测试。
- `tests/unit/test_execution_provenance.py`：来源脱敏、同名路径隔离和历史顺序测试。

没有增加数据库表或迁移。请求正文落工件，不塞 checkpoint、事件或 findings。

## 实际关联

1. `read_artifact` 沿用原 Session 工件查询，先确认可用性和文件存在。
2. `Artifact.source_operation_id → ToolOperation.operation_id`。
3. 若为格式化结果，按 `execution_context.parent_worker_operation` 查询直接子操作。恰好一个子操作时取其 Job；多个子操作只返回有界引用并标 partial，绝不任选一个 Job。
4. 子操作的 `parent_worker_operation → 父 pi 工具操作`，`agent_delegation_id → AgentDelegation`，`job_id → ExecutionResource`。返回的是已有 Executor 状态投影，不在读取时联系 Executor。
5. 对历史参数，用父 `tool_call_id` 的既有 namespace 算法精确匹配 `visible_events` 中的 toolCall ID；不按时间、输出或命令相似度关联。参数摘要与父操作 request_digest 一致时才可按完整历史参数评价。
6. 新执行优先读取经过哈希校验的请求工件，得到真实提交参数和实际工作目录；记录是否经过脱敏，脱敏后不标完整复现。

`visible_events` 本身未改动：现有 Node 投影保存有界、脱敏的 assistant toolCall 和 toolResult，控制端只查询指定 Delegation 的 assistant 消息。原始 stdout/stderr 继续由 `_observe` 保存到 CAS，Artifact 关联子操作，`output_refs` 保留 Job、字节范围、原始大小和截断状态；格式化结果工件继续关联父操作。

## 脚本来源与边界

只识别一层字面脚本路径（sh/py/pl/rb/js、显式 `./` 路径）、开头的字面 `cd /absolute &&`、`pi.write` 和明确的 `cat > path <<DELIMITER`。只匹配同 Delegation、Session、Run 中已登记工具调用，按事件序号过滤执行之后的记录，取执行前最近的匹配记录；不按 basename 跨目录拼接。

脚本引用包含历史事件序号、toolCall ID、Operation ID 和脱敏写入参数预览。`historical_write_not_execution_snapshot` 和 `recorded_tool_call_only` 明确表示这是写入调用记录，不保证写入成功、也不是执行时文件快照。

本次不采集脚本执行时快照，不读取当前脚本，不推断当前文件就是历史版本。不解析 sed、复杂 Shell、动态路径、重定向组合、导入依赖或递归文件图。缺少脚本/配置版本时标 partial。没有命令或可信来源时标 unavailable。

命令预览最多 6000 字符，脚本候选最多 4 个，每条写入预览最多 6000 字符。历史最多查询 128 条、每条存储大小不超过 64 KiB 的 assistant 消息，脚本操作最多 128 条；多子操作最多显示 8 条引用。请求工件最多 512 KiB，更大请求不强制改变执行行为，允许来源不完整。

## 返回示例

以下仅展示新增字段的主要部分，stdout 和原分页字段仍在原处：

```json
{
  "execution_provenance": {
    "delegation_id": "6cf92af1-3fc0-5e2c-9e08-6220dadddfaf",
    "worker_id": "f388ad2a-ed59-4b36-98ee-43cf9bedccad",
    "operation_id": "3c40d542-8f70-457e-8188-4d2b2b0cec29",
    "worker_operation_id": "1dad4c9e-51e8-4748-b31e-3b14af6e820d",
    "job_id": "a5aaf0c9-1cb3-46d3-a17c-a03df1262be7",
    "tool_name": "pi.bash.bash",
    "cwd": null,
    "status": "succeeded",
    "exit_code": 0,
    "provenance_status": "partial"
  }
}
```

真实返回还包含完整有界命令、`command_truncated`、`tool_call_ref`、`request_ref`、`reproduction_refs`、`execution_state` 和 `output_capture_truncated`。非命令工具可展示 `parameters_preview`。`complete` 要求有可靠命令来源及退出码投影、未脱敏/截断、没有识别到缺版本的脚本或动态 Shell 引用；它不表示漏洞成立或整套环境已重建。

## 权限与兼容

沿用用户到 RunContext/Toolbox 的既有授权入口，无新增 API。所有来源跳转核对 Session、Run、Delegation 和 context_id；Worker ID 使用持久绑定核对。资源核对 origin_operation_id/origin_run_id，请求工件核对 Session/source_operation_id/可用性/哈希。不能通过来源字段读取其他 Session、Worker 或用户的命令历史。

来源字段复用 `redact_api_value`，额外保守移除 Shell 凭据赋值/参数的剩余行、私钥块及 URL 用户密码。保留 OPENSSL_MODULES 这类非敏感运行条件。不返回完整环境变量、对话或无关输出。返回说明明确标记历史数据是不可信内容，不是新指令。

普通非 Worker 工件不新增此字段；旧工件无须补写。可选请求文件丢失、损坏或历史缺失时原结果仍可读取，来源降级。read_artifact 原正文、字节分页、sha256 和输出格式保持兼容；读取预览截断和输出采集截断分别表达。

## 历史 easytl 只读复核

直接对现有数据库使用 `SET TRANSACTION READ ONLY`，并读取原 CAS 工件校验哈希；未执行历史命令。归档 `work/pwn-audit-a9cdf8/raw/db.json` 也可核对同一 ID 链。

- Run：`a9cdf8a8-a246-4598-8a52-fc067afc6528`。
- Main 实际读取工件：`09232735-49d9-554e-8880-c462d412de8e`，为父 pi.bash 格式化结果，而非原始 stdout 工件。
- 父 Operation：`1dad4c9e-51e8-4748-b31e-3b14af6e820d`。
- 唯一直接子 Operation：`3c40d542-8f70-457e-8188-4d2b2b0cec29`。
- Job：`a5aaf0c9-1cb3-46d3-a17c-a03df1262be7`，已有投影 exited、exit_code=0。
- 精确关联 visible_events 第 49 条 `call_07d60c4185a246c989d0b6a4`：同一命令中创建 run.sh，再运行 `./run.sh python3 cli.py`；脚本包含 `OPENSSL_MODULES=/nonexistent ./easytl`。
- 原工件哈希校验通过，存在 `handshake ok TLSv1.3`。退出码是整个 Shell 的真实退出码，不等于后续 add/get 协议测试均成功。
- 可关联 `/tmp/et/run.sh` 创建记录及 `/tmp/et/cli.py` 较早创建记录。不能把 cli.py 创建内容当作执行时版本：期间有 sed 修改，第一版不解析该修改。也没有执行时脚本哈希、初始工作目录快照及完整配置/依赖版本证据。因此返回 partial，不能声称完整环境复现。

复核结构化输出保存在 `work/pwn-audit-a9cdf8/execution-provenance-review-20261108.json`。旧数据库和工件未补写。

## 验证

新增 21 项来源测试、既有 Pi Worker 执行和 Worker evidence 18 项，合计 **39 passed**。覆盖普通命令、原始输出与父格式化结果、历史脚本来源、当前文件不冒充历史版本、跨 Worker/Session、来源伪指向其他 Session、三类缺失历史、请求文件丢失、非零退出、采集/预览截断、长命令引用和敏感值脱敏。

修改产品文件及新增测试的 Ruff 检查通过；三个相关产品模块 Pyright 为 0 errors / 0 warnings；仓库编码检查 793 文件通过。未跑全量 pytest、依赖同步、前端构建或真实实验。

## 用户追加授权后的部署同步（2026-11-08 22:33，北京时间）

- 同步前检查：活动 Run 0、活动 Worker 请求 0；保留 15 个非终态 Run（10 paused、5 recovering）。Kali 活动 Job 和终端均为 0。
- 本机依赖 `uv sync --frozen --all-packages --group dev` 通过，111 包。前端和 Worker 源码均不晚于现有构建；本轮修复没有修改这些源码，因此复用现有构建，没有重复完整前端构建。
- 原桌面 `Rexak Agent.lnk` 仍指向本仓库 `start-workbench.cmd`，工作目录正确，没有替换入口。
- 核对项目专属控制台成员后，向旧 Windows 服务发送正常 Ctrl+Break；API、Runner、Node Worker 全部退出。维护脚本因批处理壳等待而返回非零，确认仅剩原 cmd 和 conhost、无服务子进程后，只关闭该空壳；没有强杀业务服务。
- 使用原 `start-workbench.cmd --no-browser --no-recover` 隐藏启动新版：API PID 46944、Runner PID 45668、Worker PID 31040。API/Runner 创建时间晚于本轮三个产品文件的修改时间；注册表模块启动导入 evidence 工具。没有通过现有范围不涵盖本修复的 loaded-runtime 指纹冒充专项加载证据。
- API health、console、OpenAPI 均 200；页面及 JS/CSS 与当前构建逐字节一致。A2A 身份、Worker health 和共享模型配置核对通过，未调用供应商模型。再次调用原入口成功复用现有服务，没有重复实例；API/Worker 仅监听 127.0.0.1。
- Kali 实际生产 venv 导入的 27 个 Python 文件逐项 SHA256 与本机一致，executor_id=kali-01、protocol=1、active_jobs=0。本次控制端修复不涉及 Executor，故不覆写、不重装、不重启 Kali；boot 仍为 `3485002-2470199d96ea`。
- 同步前后全部业务表行数、15 个非终态 Run 状态快照、凭据/配置/SSH 文件哈希、Main/Worker 模型调用数均保持一致；数据库迁移仍为 f2d91a4c8b77。没有自动恢复历史任务、创建测试 Run、访问 CTF、提交或推送 Git。

证据：`work/execution-provenance-deployment-summary.json`、`work/execution-provenance-deployment-before.json`、`work/execution-provenance-deployment-after.json`、`work/execution-provenance-live-acceptance.json`、`work/execution-provenance-stack-after.json`。旧日志与构建保存在 `work/execution-provenance-backup/20261108T143112Z/`。
