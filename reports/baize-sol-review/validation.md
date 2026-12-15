# 验证记录与证据限制

2026-11-29。所有结果来自当前工作树，不是 HEAD 干净副本。未执行 uv sync、npm install、go mod 更新；使用既有 Python 虚拟环境。测试源码、现有配置与功能代码保持原件。

## 本轮执行

在 PowerShell 中对子进程设置 `PYTHONDONTWRITEBYTECODE=1`、`PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`。以下 pytest 均关闭缓存插件。已先检查 tests/conftest.py：涉及 integration/database 的测试由 session fixture 创建随机名独占 PostgreSQL 数据库，迁移仅作用于该新库，退出删除该随机库；Artifact 根由 TemporaryDirectory 提供。模型设置/secret 路径被自动 fixture 重定向为测试临时路径。未恢复任何日常任务。

```powershell
.venv/Scripts/python.exe -m pytest tests/unit/test_skill_packages.py tests/unit/test_external_skill_assembly.py tests/unit/test_worker_progress.py tests/integration/test_external_skills_boundary.py tests/integration/test_skills.py tests/integration/test_ultra_collaboration.py -q --tb=short -p no:cacheprovider --basetemp=reports/baize-sol-review/pytest-temp
```

**46 passed，2 warnings，65.49 秒。** 原始输出 `rexak-tests.log`。警告为 Skill 官方 Agent 测试夹具中 SimpleNamespace 代替 Toolbox 引起的 Pydantic serializer warning；没有失败，不隐去警告。覆盖包解析/分发边界、外部库存边界、Main 装配、checkpoint 后续读取、进度和协作；不证明本轮发生真实供应商调用或 Kali 工具执行。

```powershell
.venv/Scripts/python.exe -m pytest tests/integration/test_inline_creation.py -q --tb=short -p no:cacheprovider --basetemp=reports/baize-sol-review/consistency-temp
```

**16 passed，22.43 秒。** 原始输出 `work-item-tests.log`。复核现有 Work Item 原子创建、取消和事务竞争专项，为“保留冻结基础机制”的回归证据；没有改测试或重写机制。并发证据以该测试使用的隔离数据库入口为界，不扩大为实际运行吞吐或任务完成率。

```powershell
# 工作目录 D:/baize/BaiZe；不自动下载工具链、不拉依赖、不改 go.mod/go.sum
$env:GOTOOLCHAIN='local'
$env:GOFLAGS='-mod=readonly'
$env:GOPROXY='off'
go test ./mcphttp -count=1 -timeout=45s
```

**未运行测试主体。** `baize-mcp-tests.log`：仓库要求 Go >=1.26.10，本机为 1.26.7。没有把这一环境阻碍计作功能失败，也不计作测试通过。选取的现有 MCP SSE 测试使用 httptest 本地服务，已检查没有日常数据库依赖；编译前即停止。

## 工具 Schema 隔离实验

命令为 stdin Python，仅导入 registry 并构造工具；没有连接数据库、调用工具或执行模型。

```python
from langchain_core.utils.function_calling import convert_to_openai_tool
from agent_workbench.tools.registry import build_tools, ToolSelection
tools = build_tools(ToolSelection(ultra=True, knowledge=True))
schemas = [convert_to_openai_tool(tool) for tool in tools]
# json.dumps(schemas, ensure_ascii=False).encode('utf-8') 的长度
```

`tool-schema-inventory-corrected.log` 保存实际工具名与结果：77 项 / 82,905 字节；skills=False 为 72 项 / 80,685 字节。没有真实 capabilities 过滤，不代表生产每次请求；不将字节换算成供应商 Token 或推算真实加速。

初次实验误用 `args_schema.model_json_schema()`，把注入的 runtime/Database 类型也交给 Pydantic，失败 `PydanticInvalidForJsonSchema`，见 `tool-schema-inventory.log`。改用官方模型工具转换入口后通过。这是**审计测量方法错误**，不是生产工具 Schema 有缺陷。

另有两次探索命令使用了 PowerShell 不支持的 shell 大括号/路径通配形式或推测文件名，已改用实际文件检索；没有文件写入。实际执行模板位置为 tools/execution_resources.py。task-results-browser 目录只有截图，未声称读到其中不存在的 acceptance.md。

## 本轮不宣称的验证

- 未运行完整 Python/Node/Web 回归、全仓 Ruff 或 Pyright；本轮无功能改动，不用重复全量测试代替源码审计。
- 未发真实模型请求、访问目标、连接外部 MCP、创建生产 Mission、恢复历史任务、重启服务或同步 Kali。
- 最新验收报告的模型/Executor 结果属于此前专项，本轮仅阅读其证据与限制。
- BaiZe norma/skill、stdio MCP 和 Agent deferred 工具内部实现由外部依赖提供，参考仓库只核实到调用与适配层；不声称所有框架内部行为均已执行确认。
- 不保证旧 Worker 都有完整 visible_events，或被截断文本都一定能从 Artifact 找回。查询工具必须返回覆盖范围与 unavailable。

## 后续实现的具体测试落点

| 功能 | 现有可扩展测试 | 建议新增测试（未来，本轮未写） |
|---|---|---|
| Worker trace 读投影 | tests/unit/test_worker_progress.py、tests/integration/test_ultra_collaboration.py | tests/integration/test_worker_traces.py：跨 Worker 索引、页内外变化、截断、原件命中、inline 来源、范围拒绝、证据读取收据 |
| 延迟目录 | tests/unit/test_external_skill_assembly.py、官方 framework 兼容测试 | tests/integration/test_tool_catalog.py：真实 create_agent 请求捕获，load 后下一轮 Schema，恢复/禁用/取消，非法隐藏工具调用 |
| Skill 库体验 | tests/unit/test_skill_packages.py、tests/integration/test_skills.py | root-status 无写入、深目录明确导入、依赖 unavailable、Worker 续用时活跃版本边界 |
| MCP Client | execution delivery/recovery 与现有 Operation 测试 | tests/integration/test_mcp_client.py：本地 SDK server、stdio/HTTP、分页、文本/非文本、断线已提交、重复 tool_call、配置重载 |
| 自定义工具 | execution templates、Skill 脚本现有测试 | tests/integration/test_custom_tools.py：版本/argv/JSON stdin、无控制端执行、引用来源、权限交集与同键异参 |
| MCP Server | Mission lifecycle/work_items/API tests | tests/integration/test_mcp_server.py：认证范围、读结果、并发创建幂等、控制 accepted/settled、服务重启后查同一 Mission |

效果实验另做自然任务对照；上述测试即使全绿，也只能证明接口与可靠性条件，不证明协作效率提升。

## 最终保全检查

`preservation.json`：基线中 rexak 637 个文件、BaiZe 450 个文件的 SHA-256 均未变化；BaiZe 最终 Git status 仍为空。该哈希范围为 baseline.json 列出的源码/测试/决策目录，不包括整个运行数据库或所有历史工件，不能外推为日常数据逐字节比较。

`.venv/Scripts/python.exe scripts/check_encoding.py`：**892 个文件通过 UTF-8 无 BOM、无替换字符、无乱码片段检查**，见 encoding.log。两个 Markdown 报告另以 UTF-8 严格读取并检查无 BOM。

测试生成的 pytest-temp 与 consistency-temp 只用于本轮隔离验证。收尾尝试在解析绝对路径并核对直属报告目录后清理它们，自动审批规则拒绝该删除操作，仅返回 `blocked by policy`；没有改用其他删除方式，临时测试素材保留。除这些测试工作目录外，交付为 Markdown 报告、Git/测试/测量日志及 JSON 保全证据。
