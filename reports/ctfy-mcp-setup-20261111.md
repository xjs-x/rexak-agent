# CTFy MCP 配置与验证记录

日期：2026-11-11。状态：**真实 MCP 连通通过；Python/运行部署验收未完成**。

## 已有真实证据

用户在已登录平台创建一次性令牌，并授权用于 rexak-agent 接入。仅向用户指定的
`https://ctfy.tsinghua.edu.cn/api/v1/mcp/` 发送 Bearer 认证；令牌值未写入源码或报告。
独立 Node HTTP 预检完成以下真实请求：initialize、notifications/initialized、tools/list、
get_competition 和 list_instances。没有启动题目、调用模型、提交 Flag、发送站内消息或报名。

服务器名 ctfy，serverInfo.version=3.4.6，协议 2025-03-26，发现 96 个工具。
比赛 ID `c0d8b4e3dd3b42c095d63d7dfa66431f`，is_registered=true，my_team_name=xak，
my_review_status=approved，play_open=false。list_instances 返回结构化 result 列表；
本次只读取第一小页，不把它宣称为全部实例数量。

本机 `.env` 已配置 MCP 地址、智能体赛道 ID、启用开关和独立凭据文件路径。
Windows DPAPI 因当前受限账户上下文不可用；设置自定义 ACL 也未成功。
失败尝试产生的凭据文件已删除。实际凭据置于用户临时目录的独立文件中，沿用该目录
既有权限，不在仓库内；清理临时目录或迁往 VPS 后需重新配置。

## 源码交付

新增控制端 Streamable HTTP 客户端，支持 JSON/SSE、会话头、工具目录分页、有界响应和总请求超时，
不自动重试工具调用。不引入新依赖或第二套 Agent 循环。
新增 Main 的 ctfy_list_tools / ctfy_call_tool，开放 18 个解题控制面工具；其余平台能力未开放。
实例赛道核对、既有 OperationRegistry、回执复用、unknown、原 ArtifactStore 均有接入代码。
执行端与 Worker 协议、源码和数据库 schema 未改。

新增 Python 只读检查脚本，首轮编写 8 个参数展开后的客户端/范围测试用例；续验补充了边界回归。
所有这些 Python 测试尚未执行，不能记为通过。源码定向 Ruff 检查通过。

## 验证阻碍

- 项目 venv Python 和原解释器均被 Windows 拒绝启动；uv 查询 Python 同样被拒绝。
  无法运行 Python 只读检查、pytest、原编码脚本、依赖同步或原桌面入口的实际加载验收。
- Pyright Node 入口因现有 editable .pth 文件读取 EPERM 失败，未得到类型检查结论。
- 本机 127.0.0.1:8770 /health 连接被拒绝，不能声称 Main 已加载新工具。
- 原生 OpenSSH 拒绝现有私钥的文件权限，未通过认证；没有更改用户密钥 ACL 或放松 SSH 校验。
  因此 Kali 身份、能力和 27 个安装文件的哈希未能核对。执行端源码未改，没有更新或重启 Kali。
- 前端 build 到 tsc 阶段失败，现有 node_modules 缺少 @testing-library/react 和 vitest，
  并产生相关测试类型错误。前端源码未修改，没有宣称构建成功。

不通过复制解释器、切换账户、重设用户权限或借远端执行来规避当前权限限制。
没有重启用户服务、恢复历史 Run 或修改历史任务、凭据、运行数据及暂停状态。

## 待验收

由原正常 Windows 用户启动工作台后，运行 Python 只读检查和新增测试，核对 Main 的工具 manifest
出现两个 CTFy 入口。真实模型/靶场试验仍由用户启动，本次不调用付费模型。
比赛端到端接入还需另行绑定题目 Scope、导入附件、检查 Kali VPN/TCP/TLS-SNI，
以及平台暂停和长排队后的自动调度，不作为本次已完成能力。

## 续验实际执行（同日）

已重新读取 AGENTS.md、接入说明、当前修改、操作登记/回执骨架、Runner 与 Agent 工厂装配链、
桌面启动脚本及相关部署决策；保留现有 Ultra Main → Pi Worker → Kali Executor 架构。
没有清理实验文件，没有提交、推送、修改历史任务或恢复 Run。

| 检查 | 实际结果 |
| --- | --- |
| `.venv\Scripts\python.exe --version` | uv trampoline 启动子解释器被拒绝，os error 5 |
| `uv run pytest …`、原编码命令、`uv sync --frozen --all-packages --group dev` | 使用 uv 绝对路径执行，默认缓存初始化 os error 183，未进入测试/编码检查/同步 |
| 项目 Python 的 `scripts/check_ctfy_mcp.py` | 未运行；已确认解释器拒绝执行，没有重复同一路径或换解释器绕过 |
| 定向 Ruff（6 个 Python 文件） | PASS，补修后再次通过 |
| 全树 `.venv\Scripts\ruff.exe check .` | FAIL，357 项；涉及既有实验/工作文件等，定向文件无违规，未批量修复用户文件 |
| Pyright Node 入口 | 读取 `_editable_impl_agent_workbench.pth` 时 EPERM，未得到类型结论 |
| `git diff --check` | PASS |
| Node 严格 UTF-8/无 BOM/无替换字符及真实令牌排除 | PASS，覆盖 10 个交付文件和 `.env`；不冒充原 Python 编码命令 |
| 桌面 `Rexak Agent.lnk` | 实际读取 TargetPath，仍为 `C:\xjs\rexak-agent\start-workbench.cmd` |
| `start-workbench.cmd --api-only --no-recover --no-browser` | 实际执行，Python trampoline os error 5；未进入数据库、API、Worker 或 Runner 启动 |
| `http://127.0.0.1:8770/health` | 连接被拒绝；活动任务和 Main 实际 manifest 无法核验 |
| `docker ps` | Docker config 及 `docker_engine` 命名管道 Access is denied；不能据此认定 Docker 没启动 |
| Kali SSH（BatchMode、严格主机校验、原私钥） | 已连到 SSH，OpenSSH 因私钥权限过宽拒绝密钥；没有改 ACL、复制密钥、放松主机校验或重启 Kali |
| 本机 Executor 安装候选文件 | 已计算 31 个本地文件哈希（含 pyproject 和部署文件），远端比较、能力、身份及 boot_id 未验证 |
| 前端 `tsc --noEmit -p web/tsconfig.json` | FAIL，缺少 @testing-library/react、vitest 和相关类型；未进入 Vite 构建 |
| 前端依赖同步 | Corepack 默认缓存 mkdir EPERM；改用允许的临时缓存尝试锁定 pnpm 下载，持续无进展后已中止；安装未完成 |

命令可执行文件路径与当前会话 PATH 不同：`uv`/`rg` 未在 PATH，uv 实际使用
`C:\Users\HP\.local\bin\uv.exe`；Ruff 使用仓库 `.venv\Scripts\ruff.exe`。
原生 SSH 的 `~/` 最初被其解析到非配置用户目录；随后明确使用原 HP 用户已有的私钥与 known_hosts，
才得到上表的实际权限错误。没有以其他账户运行命令。

本轮补修：凭据 JSON 必须为含字符串 token 的对象，文件/编码/解析失败统一安全错误；
工具目录输出也排除真实令牌；JSON-RPC 的任意字符串错误码不再回显；
SSE 在行缓冲前累计真实字节并严格解码 UTF-8，保留跨块 CRLF/字符；会话 DELETE 增加总时限。
无论 schema 是否声明，显式跨比赛 ID 均拒绝；start_instance 缺少 competition_id schema 时拒绝派发。
只读检查脚本验证启用状态及实际返回比赛 ID，失败不输出异常链。

补充未运行测试覆盖 Ultra 工具开关、异常凭据、schema 漂移、SSE 边界、请求总超时、取消传播、
协议错误码脱敏、写操作不确定回执和既有无回执操作不重发。
工件保存路径和回执复用已静态审查，但实际 ArtifactStore/数据库故障窗口及持久化回放未完成验证。
重放仍需先进行网络前置发现与实例校验，断网时无法直接读取缓存；此限制保留。

独立 Node 平台预检仅为上一轮历史证据，本轮没有再次借它代替项目 Python 实连。
凭据临时文件确认存在，但持久位置迁移尚未完成；未写入仓库或提交令牌。
机器记录及本地候选哈希见 `reports/ctfy-mcp-validation-20261111.json`。
结论仍为 **运行态验收受阻，不是部署完成，也不代表可以完整自主参赛**。

## 新会话续验（2026-11-11）

项目 `.venv\Scripts\python.exe --version` 已恢复为 Python 3.12.14；`uv python find` 指向项目解释器，`uv sync --frozen --all-packages --group dev` 成功。项目 Python 实际运行 `scripts/check_ctfy_mcp.py` 成功：握手、96 个工具发现、指定比赛查询通过，注册和审核仍为 true/approved，`play_open=false`。本次未调用模型、启动实例或提交答案。

新增 `tests/unit/test_ctfy_mcp.py` 的 25 项测试通过。定向 Ruff、原 `scripts/check_encoding.py`（803 个文件）及 `git diff --check` 通过。Pyright 已可执行；修正新增测试的类型标注后，新增 CTFy 文件不再报错，全树仍有 9 项其他测试文件类型错误。完整单元/集成测试在本轮继续执行，最终结果应以实际命令输出为准。

原桌面入口的 `start-workbench.cmd --api-only --no-recover --no-browser --smoke-seconds 3` 实际运行，发现并打开已有控制台，未创建或恢复 Runner。直连本机 `/health` 为 200，现有 API PID 7588，数据库健康。由于入口复用了现有进程，且 health 指纹不包含新 CTFy 模块，**不能证明该进程已加载本轮源码或 Main 实际装配两个工具**。保留现有进程，未影响历史任务。

Kali 原生 SSH 仍因 `C:\Users\HP\.xak\id_ed25519` 对 CodexSandboxUsers 的权限过宽被 OpenSSH 拒绝认证；未修改私钥 ACL，未核对远端身份、能力、安装哈希或重启进程。前端 `tsc --noEmit` 和在 `web` 目录运行的 Vite build 均通过；Corepack 下载本轮未完成，实际使用已有本地依赖。凭据仍在原临时文件，本轮未迁移；不声称持久安全存储。代码审查维持有限 httpx 客户端范围：JSON/SSE、总超时、取消与 unknown 回执已有实现和单测，但已派发请求与回执持久化之间的崩溃窗口、网络前置发现导致离线回放不可用，尚未运行态验证。

用户随后明确确认没有任务在跑，授权关闭现有进程。已按进程树关闭原 API/Runner，再运行原 `start-workbench.cmd --no-recover --no-browser`；启动器报告数据库、SSH、Executor、Ultra Worker 通过，新 API 与 `runner --no-recover` 进程均已启动。项目工厂实际创建一次 AgentRuntime（未调用模型、未创建 Run），其 manifest 的 `ctfy_mcp=true` 且包含 `ctfy_list_tools`、`ctfy_call_tool`。此证据证明当前代码可装配；并非从长期运行的 Runner 内部直接导出 manifest。

复用现有只读部署探针 `scripts/attachment_deployment_probe.py`，证据保存于 `reports/ctfy-mcp-runtime-probe-20261111.json`：本地 `/health`、`/console/`、`/openapi.json` 均为 200；Kali Executor ID 为 `kali-01`，协议版本 1、活动作业 0，身份匹配，已安装 27 个 Python 文件与本机源码哈希逐一相同。Executor 源码本轮未改，因此保留原进程。数据库有 14 个非终态历史 Run（11 paused、3 recovering）；本次 `--no-recover` 未自动恢复它们。原生 OpenSSH 仍因私钥 ACL 拒绝认证，但项目的 asyncssh 启动与只读探针均已完成上述 Kali 核对。

完整 `pytest tests/unit tests/integration -q` 结果为 **1283 passed、2 failed、5 skipped**。失败分别是 `test_state_upgrade_guard.py` 的既有业务 schema 版本固定断言（预期 `e05b731f4d69`，实际 `f2d91a4c8b77`）及 `test_run_bundle.py` 的 CLI 子进程超时；均未涉及本次 CTFy 文件。Pyright 全树 9 项错误位于其他既有测试文件；新增 CTFy 测试的类型问题已修正。新增测试、前端检查、原编码检查的通过结论不等同于真实模型或比赛任务成功。

当前会话可以设置用户目录 ACL 后，已将凭据原样复制到 `C:\Users\HP\.workbench\ctfy\credentials.json`，文件所有者为 HP，ACL 仅含 HP 与 SYSTEM，源/目标 SHA-256 一致。更新本机 `.env` 的 `WORKBENCH_CTFY_MCP_CREDENTIALS_FILE` 路径引用，不写入或回显令牌；原临时文件保留。以新引用再次运行 Python 只读实连通过。随后停止本次启动的 API/Runner，并从原桌面脚本以 `--no-recover --no-browser` 重新启动，使新配置由新进程加载；数据库、SSH、Executor、Ultra Worker 再次检查通过。

## 平台令牌授权范围接入（同日）

用户明确要求不再由 Rexak 固定比赛或限制 MCP 工具，权限由平台令牌自行配置。移除固定 competition_id 设置、18 工具白名单、实例跨赛道前置核对和实例列表过滤；`ctfy_list_tools` 分页展示服务端实际全部目录，`ctfy_call_tool` 仅核对工具是否由服务端发现，原样传递参数。未声明只读的工具保守登记为有副作用，继续复用 OperationRegistry、工件和 unknown 回执，不自动重试。Kali Run Scope 未自动扩大。

项目 Python 只读实连发现 96 个工具，`list_competitions` 第一页返回 5 条。28 项 CTFy 单测、定向 Ruff、原编码检查和 `git diff --check` 通过；Pyright 全树仍有此前 9 项其他测试类型错误。只读探针显示历史非终态 16 个（13 paused、3 recovering）、Kali 活动作业 0，执行端 27 文件哈希匹配。原入口以 `--no-recover --no-browser` 重新启动 API/Runner，项目工厂可装配两个 CTFy 入口。未调用模型、启动题目、提交答案或运行全部 96 种工具；有限 httpx 客户端仍不等于完整官方 MCP SDK 兼容性证明。
