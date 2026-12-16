# 编写本仓库代码的 Agent 约定

本文件说明“修改本仓库时必须遵守的工程底线”。允许对过重、过时或伤害渗透测试效果的机制做减法与重构。

## 核心原则

**工程可靠性不得以牺牲安全测试 Agent 的实战能力为代价。**
控制面检查、日志与存储边界必须服务于“让模型更专注、更快速、更连续地探测与验证”，禁止为了防小概率边界而给每轮思考和每次工具调用叠加重型拦截、免责话术或繁琐状态机。

## 文档与历史兼容

- `docs/architecture.md` 与 `docs/decisions/` 记录重要架构背景；若旧决策或 `docs/implementation-status.md` 里的历史实现已被证明过重或阻碍效果，**允许在说明原因后简化或移除**，不要求永久保留退役兼容层。
- `docs/implementation-status.md` 仅作历史里程碑与真实状态记录：**没有验证证据的能力不得标为完成**。

## 工程底线

1. **单一 Agent 主循环**
   - Main 使用官方 `create_agent`（不另写第二套模型—工具循环），Worker 使用独立 Pi 运行时。
   - **禁止堆叠过重中间件或提示词说教**：不要把大量内部治理、免责声明或无实战价值的流程塞进系统提示和每轮上下文；保持默认工具集精简高内聚。
2. **数据归属清晰**
   - 图消息归 LangGraph checkpoint；业务记录归 PostgreSQL 业务表；远端实际执行状态归 Executor 台账。
   - 保持数据真源单一，但不禁止为模型提供轻量、低开销的只读上下文视图，也不要每轮反复注入重复或失效的投影块。
3. **事实与猜测分离（约束成果出口，不捆绑探测过程）**
   - 仅在**最终成果/漏洞报告导出**阶段区分 `candidate`（待验证）与 `confirmed`（有原件证据支撑）。
   - 禁止把“防幻觉”写成繁琐的四段式仪式或阻碍命令行/浏览器/HTTP 正常探索的前置门槛。
4. **凭据与执行隔离（但不能遮蔽测试目标本身）**
   - **控制端不得让 Executor 持有模型 API Key 或主数据库凭据**。
   - **不得对测试目标本身的协议信息过度脱敏**：目标网站返回的 `Set-Cookie`、响应头、Token 格式等属于被测对象事实，应允许授权测试 Agent 正常读取分析。
5. **外部副作用幂等，轻量操作免重装**
   - 仅对真实有外部副作用的执行操作维持稳定 `operation_id` 与必要幂等去重（禁止在工具内随机生成操作 ID 导致重放失控）；`unknown` 状态不盲目自动重放写操作。
   - 只读查询、本地读取及普通探索路径保持低开销，不要每次调用都做多重 DB/SSH 往返核对。
6. **编码与外部数据宽容度**
   - **仓库源码**统一 UTF-8 无 BOM（由 `scripts/check_encoding.py` 检查）。
   - **外部响应与命令输出**保留原始字节工件的同时，**必须向模型提供可读文本预览**（允许 lossy/替换字符或常见编码解码提示），禁止因个别非 UTF-8 字节直接拒读或抹掉整段输出。
7. **不吞异常，但单步错误不连坐崩溃**
   - 取消、超时、协议错误、供应商错误需显式区分，禁止 `except Exception: return {}`。
   - **单次工具失败、格式偏差或网络抖动优先转为可恢复的工具错误消息返回给模型继续决策**；禁止因单个工具/RPC 异常直接杀死 Worker 或整批丢弃其它合法工具调用。
8. **超大正文落工件，中小正文直接内联**
   - 真正超大的正文（超过合理内联上限，如 16–32 KiB）落工件并传 `artifact_id` + 预览，不塞进 checkpoint/events。
   - 禁止为了“省字节”把网页正文、普通命令输出或常规 HTTP 响应搞成零正文强制二次读取。
9. **运行边界与对外文案诚实**
   - 仅限制单次操作超时、并发与资源上限，不设盲目的任务总时长/费用硬截断；同时避免用“每几轮强行中断/高频退避空转唤醒”替代正常的连续推理。
   - UI 与外部文档中未实现/未验证的能力必须如实标注，**无需把这类产品说明写进模型系统提示**。

## 代码组织

- `src/agent_workbench/contracts/` 是协议真源；前端类型由 OpenAPI 生成，不手工维护第二份枚举。
- 依赖方向：`agent → tools → execution/domain`；`domain` 不 import `agent`；Executor 不 import 控制端仓储。
- 运行数据写在 `WORKBENCH_DATA_ROOT` 下，不放源码包。

## 部署与验收边界

- 原桌面入口指向 `start-workbench.cmd`，保留该入口可用性；修改前留意本地活动任务，不清理现有凭据与用户数据。
- **按变更范围触发部署核对**（不强制每次日常代码修改都走全套部署验收）：
  - 仅修改控制端源码/提示词/测试时：完成相关单元测试与静态检查即可。
  - 修改了 `executor/`、`worker/`、`web/`、`migrations/`、启动脚本、依赖锁文件，或用户明确要求“验收落地”时：同步完成对应构建/迁移、Kali Executor 哈希与能力核对、以及 `start-workbench.cmd` 启动验证。
- 真实靶场与真实模型效果实验由用户按需触发，部署核对不自动发起外部攻击流量。

## 提交前检查

日常修改运行与改动范围匹配的定向测试 + 静态检查：

```powershell
uv run ruff check src executor/src scripts deploy/tsecbench
uv run pyright
uv run python scripts/check_encoding.py
uv run pytest tests/unit -q
```

涉及核心运行时、数据库迁移、协议变更或准备发布时，再补跑集成与前端/Worker 检查：

```powershell
uv sync --frozen --all-packages --group dev
uv run pytest tests/unit tests/integration -q -m "not real_model"
pnpm --dir web build
npm run build --prefix worker
```
