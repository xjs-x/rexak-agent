# Ultra Goal v1 Prompt 优化冻结基线

日期：2026-11-04。**Prompt 优化已完成，实际 CTF 效果尚待验证。**

本报告记录当前工作树源码设计基线，不实现代码锁定。Git HEAD 为 `a5520782651ecb5dd95a7b7d238091570fe08645`；工作树包含既有未提交/新增文件，HEAD 本身不能代表此基线。下列 SHA-256 按文件原始字节计算。

## 本轮确认保留的内容

| 类型 | 文件 | 关键变更 |
| --- | --- | --- |
| Prompt | src/agent_workbench/agent/factory.py | Main Ultra 按具体问题、假设检验、独立证据复盘或可分离探索确定委派粒度；支持停滞时独立复核关键观察及判断。 |
| Prompt | src/agent_workbench/tools/delegation.py | delegate_task 交接具体问题、关键事实、已有观察、未解决问题；区分客观证据与 Main 假设，以 context_refs 交付证据，避免重复已完成测试。工具 Schema 未在本次改动。 |
| Prompt | worker/src/pi-runtime.ts | Pi Worker 按任务价值决定探索深度，保留自主推进有价值方向；独立分析 Main 假设，及时汇报影响决策的重要信息。 |
| Prompt | worker/src/collaboration.ts | report_finding 鼓励及时上报有依据的重要阶段性发现，区分观察与解释；汇报后可继续探索，避免重复汇报和低价值噪声。 |
| Prompt（本次唯一源码改动） | src/agent_workbench/agent/prompts/system.py:27 | 在指定 ToolMessage 指导之后，仅追加用户指定的两条：可检验漏洞假设、区分解释与有效新信息；基线/变异差异、可变状态影响及低区分度反馈下调整验证方式。 |
| HTTP 工程基线，非 Prompt | src/agent_workbench/tools/http.py；executor/src/workbench_executor/http_sessions.py；executor/src/workbench_executor/api.py | 模型可见脱敏响应头、Cookie 关联标签和逐跳信息；空 params 不再清除 URL 查询串；不跟随重定向时返回原跳响应。原始响应及证据链保留。 |

本次没有重新编辑前四项或 HTTP 修复。Main 基础 System Prompt 除两条指定文本外保持原字节；PROMPT_VERSION 仍为原值 18，本次用文件哈希区分基线，没有扩大版本逻辑修改范围。

## 文件 SHA-256

| 文件 | SHA-256 |
| --- | --- |
| src/agent_workbench/agent/prompts/system.py | `18d7510e50c0af564298ccdfd9c89f3f8c0bce65e0ea84d2c0700fa69254ab55` |
| src/agent_workbench/agent/factory.py | `e9958eacb421f68200c624528d2247c88130b7cf257d23e20bd956ccdc6789db` |
| src/agent_workbench/tools/delegation.py | `67a9a114e4221904222a5835d4d85efb818535238c468c323b4daefe904c33e3` |
| worker/src/pi-runtime.ts | `50e1a89ccc6823e46f0fe39f727f193decaf2fd04ef4d0fb730a6aa5c207e6a3` |
| worker/src/collaboration.ts | `41b9290789161be4586dc39d9c7b7fbf24d821dd9b2e1a91f723428fdbe2aa50` |
| src/agent_workbench/tools/http.py | `7d1daa5aa00d4c7fe2bd734ae4b694728b318baceb5489c47a24aeda7f5ea4f2` |
| executor/src/workbench_executor/http_sessions.py | `9163f24b531d0491f866250e8215a2777c98c6220d965cfe4554225b491040a8` |
| executor/src/workbench_executor/api.py | `663b8cab1a343875f6bec65e1e3318dacccbd6d44008e8520374468777b3c3ff` |
| tests/integration/test_http_protocol_feedback.py | `489f45f5853bc014f371894f485665926a4e2f0362280c7e6e5cc59f670249e8` |
| executor/tests/test_structured_http_jobs.py | `f545bb772c8eccd22a0df51ab12a36094cbfd558f57af4ddaaad0ced56eee0b0` |

最后两个文件是 HTTP 定向测试，属于工程验证基线，不是 Prompt。

清单指纹：`d824a8308084fdd96ee2bcdf75bfdeee397d0c6551b624419d09da2b6d92347c`。计算方法：上表十项“相对路径 → SHA-256”映射按键排序，JSON 使用无空白分隔符序列化后取 SHA-256；不包含报告自身。

## 本次静态验收与停止点

- 原文件只插入指定两行；移除插入字节后与修改前逐字节相等。其余九个基线文件修改前后哈希一致。
- 表内 Python 文件 AST 语法解析通过；Main 基础 Prompt 文件 Ruff 通过。
- 仓库 UTF-8 无 BOM 检查通过，754 个文件；表内文件另做严格 UTF-8 解码与无 BOM 核对。
- HTTP 定向测试结果沿用 reports/http-response-feedback/repair-report.md 的此前证据，本次没有重跑，不将它们计为本次验收。
- 本次仅修改基础 Prompt 与新增本报告；未改其他 Prompt、Agent 架构、工具 Schema、执行逻辑、数据库或模型配置。未访问/修改历史 Run、Session 或证据，未运行回归、模型调用或 CTF，未 commit/push。
- 按本次“仅定向静态检查”的边界，没有重启、构建或部署服务。本报告确认源码基线，不宣称当前常驻进程已加载本次基础 Prompt。

冻结完成后停止，不继续自主优化。**Prompt 优化已完成，实际 CTF 效果尚待验证。**

