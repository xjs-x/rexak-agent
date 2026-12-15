# TSecBench SDK 接入报告

日期：2026-10-26
范围：把 `tsec-benchmark` 接成**独立、按需启动**的外部评测入口，不改 Agent 主循环、不改数据库结构、不改原启动方式。

## 0. 结论与当前阻塞（先看这一节）

已完成：

- 新增 `agent_workbench.tsecbench` 适配层与 `workbench tsec` 子命令；
- 单题流程（列出 → 启动容器 → 创建独立 Run → 等结束 → 提取/提交 Flag → 关闭容器 → 落记录）已实现；
- 评测入口自带**只驱动本题的专用 Runner**（复用 `workbench runner --only-run-id`），
  不依赖也不干扰库里积压的历史 queued Run；
- 41 个适配层单元测试通过；全量单元测试 544 passed / 2 skipped；
- 普通启动（桌面入口、API、Runner、前端、Kali Executor）与评测模式分别验证，互不依赖；
- 未新增迁移、未改表、未改 `start-workbench.cmd`。

凭证状态（2026-10-26 16:17 更新）：

- 新 `BENCHMARK_TOKEN` 已写入私有配置并通过平台校验：`tsec list` 返回 **104 道题**
  （45 easy / 51 medium / 8 hard，全部未完成、每题 1 个 flag）；
- 新 `.ovpn` 已分别放到 Windows 用户配置目录与 Kali `~/.tsecbench/client.ovpn`，
  两端 SHA-256 一致。

**当前唯一阻塞：两端 VPN 都未连接，所以还没有做真实容器启动与 Flag 提交。**

- Windows：`OpenVPN TAP-Windows6` 处于 `Disconnected`，当前 shell 非管理员，
  适配器不会自动连接；
- Kali：只有 `eth0`/`docker0`，无 `tun0`，且 `sudo` 需要密码（不代填）。

按任务约束，未在无授权的情况下启动真实靶场或提交 Flag。VPN 连好后无需改代码，
直接执行第 10 节的命令。

## 1. 新增与修改的文件

新增（适配层，全部为外部入口，不进入 Agent 图）：

| 文件 | 作用 |
|---|---|
| `src/agent_workbench/tsecbench/__init__.py` | 包边界与最小导出 |
| `.../config.py` | 读取私有 env、校验、令牌指纹与脱敏；`require_platform_ready` / `require_ready` 分离 |
| `.../flags.py` | 只从最终回答提取 `flag{...}`，占位符/空白/畸形内容过滤，大小写不敏感去重 |
| `.../platform.py` | `TSecBenchmarkAsync` 窄封装；SDK 异常翻译为领域异常；惰性导入 |
| `.../workbench_api.py` | 本机 API 客户端（`X-Workbench-Token`）；创建项目/会话、快照、作业、用量、取消、读最终回答 |
| `.../objective.py` | `IP:端口` 解析、严格范围构建、任务描述生成 |
| `.../flow.py` | 单题编排；超时/取消/未决 Job/关闭失败的统一收尾与记录 |
| `.../records.py` | 原子写入 `data/tsecbench/<code>-<UTC>.json` |
| `.../checks.py` | 配置/API 指纹/平台 VPN/Kali 连通性/Kali 默认路由检查 |
| `.../cli.py` | `doctor` / `list` / `run` / `release` / `net` 子命令 |

修改：

| 文件 | 改动 |
|---|---|
| `src/agent_workbench/cli.py` | 仅注册 `tsec` 子命令（2 行） |
| `src/agent_workbench/domain/scope.py` | 新增 `executor_scope_payload()`，把控制端范围映射为执行岛字段（`target_mappings → mappings`） |
| `pyproject.toml` | 新增 **optional extra** `benchmark = ["tsec-benchmark>=0.1.2,<0.2"]`；主依赖不变 |
| `uv.lock` | 仅记录可选依赖 |
| `.env.example` / `.gitignore` | 注释性样例；忽略 `*.ovpn`、`*.crt` |
| `tests/unit/test_tsecbench_{adapter,clients,flow,checks}.py` | 新增 38 个测试 |

明确没有改动：`start-workbench.cmd`、`scripts/start_workbench.py`、API 路由、Runner、图状态/记忆、Executor 代码、`migrations/`、数据库 schema。

## 2. 安装、配置与启动

**按需安装（不影响默认环境）**

```powershell
cd C:\xjs\rexak-agent
uv run --extra benchmark workbench tsec doctor
```

`tsec-benchmark` 是 optional extra：默认 `uv sync` 不安装；未安装时 `workbench tsec list` 会明确提示
`未安装 tsec-benchmark（评测适配器是可选依赖，基础启动不安装它）`，API/Runner/前端不受影响。

**私有配置（仓库之外）**

默认目录 `C:\Users\HP\.workbench\tsecbench\`（已创建）：

- `tsecbench.env`：`BENCHMARK_TOKEN`、`BENCHMARK_BASE_URL`；
- `client.ovpn`：新的 VPN 配置；
- 两个敏感文件的 Windows ACL 已关闭继承，仅当前用户可访问。

读取优先级：进程环境变量 > 私有 env 文件 > 默认值。令牌只以 sha256 前 8 位指纹出现在输出中。

**常用环境变量**

- `WORKBENCH_TSECBENCH_HOME` / `WORKBENCH_TSECBENCH_OVPN`：改私有目录/文件位置；
- `WORKBENCH_API_URL`：本机 API（必须回环，默认 `http://127.0.0.1:8770`）；
- `TSECBENCH_MAX_SECONDS`、`TSECBENCH_MAX_MODEL_CALLS`、`TSECBENCH_MAX_TOOL_JOBS`：单题预算。

## 3. Windows 与 Kali 的 VPN 接入

已确认的现状：

- Windows：只有物理网卡、WSL、VMware 虚拟网卡，无 `tun`；OpenVPN 服务在运行但未连接配置；
- Kali：`eth0=192.168.72.134/24`，默认路由 `via 192.168.72.2`（VMware NAT），**无 `tun0`**，已安装 `/usr/sbin/openvpn`。

推荐方式（不改全局路由、不让 Windows 做 NAT）：

1. **Windows** 手动用 OpenVPN GUI/客户端连接新 `.ovpn`（适配器不会自动连/断 VPN）；
2. **Kali 自己连同一份 VPN**（Windows 连上不会自动给 Kali 路由）：

```bash
# Windows → Kali 复制（一次性）
scp -i <你的SSH私钥> client.ovpn kali@192.168.72.134:~/.tsecbench/client.ovpn

# Kali 上启动；忽略服务端推送的 redirect-gateway，避免默认路由被改写
sudo openvpn --config ~/.tsecbench/client.ovpn --daemon tsecbench-vpn \
     --pull-filter ignore redirect-gateway \
     --writepid ~/.tsecbench/vpn.pid --log ~/.tsecbench/vpn.log

ip route show default     # 必须仍为 via 192.168.72.2
ip -brief addr show tun0  # 应出现 tun0 与 VPN 地址
```

3. 停止（需要时手动）：

```bash
sudo kill "$(cat ~/.tsecbench/vpn.pid)"
```

**为什么不让 Windows 转发/NAT**：那需要改全局路由、防火墙或 ICS，属于任务明令禁止的改动，且会让"评测 VPN 永久影响本机网络"。

`workbench tsec net` 会输出 Kali 的 `tun_interfaces` 与 `default_route`，连接前后各跑一次即可证明默认路由未变。

## 4. 列出题目

```powershell
uv run --extra benchmark workbench tsec list          # 只列未完成
uv run --extra benchmark workbench tsec list --all    # 含已完成
uv run --extra benchmark workbench tsec list --json
```

只读：只调用平台 `GET /openapi/v1/challenges`，不启动容器，不依赖 VPN。
当前旧令牌下实际输出为第 0 节的 `invalid_state: task already finished`，属于平台侧任务结束。

## 5. 选择一道题执行

```powershell
# 先预演：展示授权范围与将要发给 Agent 的目标，不启动容器/不创建 Run
uv run --extra benchmark workbench tsec run <unique_code> --dry-run

# 正式执行（单题串行）
uv run --extra benchmark workbench tsec run <unique_code> --max-seconds 3600
```

执行链：

1. `list_challenges()` 选中 `unique_code`；已完成默认跳过（`--force` 可重跑）；
2. VPN 预检（SDK `check_vpn()`；失败即中止，不发起平台业务请求）；
3. `start_challenge()` 获取 `container_addr`；
4. 解析每个 `IP:端口`，构建**严格范围**（`scheme=any` + 精确 host/port + `allow_private`），不写网段通配；
5. 从 Kali 对每个地址做 HTTP/HTTPS 连通性预检；全部失败则中止（`--skip-reachability` 仅用于自签名 TLS/非 HTTP 目标）；
6. 通过现有 API 创建独立项目 + 会话 + Run，objective 写明题目、全部地址、flag 总数、禁止扫描与输出格式；
7. 为本题按需拉起**专用 Runner**：`workbench runner --no-recover --only-run-id <id> --skip-execution-cycle`。
   它只推进本 Run，不做全局执行事件巡检（否则会碰到库里积压的历史任务）；Run 进入终态后停止该进程；
8. 轮询 `/snapshot` 等待终态；超时/超预算/`waiting_user` 时调用现有 `/runs/{id}/cancel`，不杀进程；
9. 读取该 Run 的最终回答（`source=result` 工件），提取候选并逐一提交；
10. 刷新平台进度作为权威结果；
11. `finally` 中 `close_challenge()`；失败记录人工处理提示；
12. 写入运行记录（Run ID、判定、进度、未决 Job、清理状态、专用 Runner 退出码）。

## 6. Flag 提交与失败后的清理

- 候选只来自**最终回答**，不从原始工具日志批量抓取；
- 过滤：`flag{...}` 格式、无空白、无 `<`/`>`/`$`、占位词（`...`/`xxx`/`your_flag_here`/示例行）、大小写不敏感去重、默认最多 16 个；
- 多 Flag：按 `flag_count` 继续提交，直到候选耗尽或平台进度达标；单个错误不影响后续；
- `DuplicateSubmit` 视为已计入（幂等），不重复提交；
- 平台 `invalid_state`（任务结束/名额满）会停止提交并记录；
- 关闭失败：记录 `cleanup.closed=false` 与 `manual_command`，并提示：

```powershell
uv run --extra benchmark workbench tsec release <unique_code>
```

- **未决远程执行**：只要作业台账里出现 `unknown` / 不确定同步 / 未确认取消的 `accepted|running`，记录 `settled=false` 与具体 Job。关闭容器只释放靶场资源，**不能**作为作业完成的证明。

运行记录位置：`data/tsecbench/<unique_code>-<UTC>.json`；只存 flag 的掩码预览与 sha256，不存完整值与令牌。

## 7. 实际完成的测试与未验证项

已完成：

| 项目 | 结果 |
|---|---|
| 新增适配层单测（Mock SDK / Mock API / 假时钟 / 假 Runner） | **41 passed** |
| 全量单元测试 | **544 passed, 2 skipped**（Windows 符号链接权限） |
| 集成测试 | **455 passed, 3 failed, 1 skipped** |
| Ruff（新增/修改文件） | 通过 |
| Pyright（全仓） | **0 errors, 0 warnings** |
| UTF-8 无 BOM | 通过（609 个文件） |
| 平台 VPN 预检失败路径 | 真实执行：`VPN 预检未通过 … 原因 network_error`，未发业务请求 |
| 新令牌只读列题 | 真实执行：**104 道题**，45 easy / 51 medium / 8 hard，均未完成 |
| 平台任务结束路径 | 旧令牌实测：`task task_un6cjkylsLdf already finished [invalid_state]` |
| Kali 执行岛 | 真实检查 PASS（`kali-01`，protocol 1，command/browser 可用） |
| Kali 默认路由基线 | `default via 192.168.72.2 dev eth0`（无 tun0） |

集成测试的 3 个失败均在 `tests/integration/test_asset_concurrency.py`：迁移已用 canonical endpoint 索引替代 `uq_assets_endpoint_identity`，旧登记路径仍引用原约束。这与本任务无关，且已在 2026-10-26 的既有验收报告中记录为遗留问题；本轮未通过改测试或改迁移制造通过。其余 455 项通过。

**未验证（必须如实标注）**：

- 真实 VPN 连接、真实容器启动、真实 Agent 解题、真实 Flag 提交、真实关闭容器；
- 多 Flag 的真实平台判定（只有 Mock 覆盖）；
- 自签名 TLS 靶场上的连通性预检行为（代码提供 `--skip-reachability` 兜底，未实测）。

## 8. 如何确认新版 Memory 已由生产 API/Runner 加载

不是看源码时间，而是看**进程内实际加载对象的指纹**：

```powershell
# API 进程启动时捕获的指纹 + 当前进程重新计算的指纹
uv run --extra benchmark workbench tsec doctor --skip-platform --skip-executor
```

输出中的关键字段：

- `api.code_matches_source: true`；
- `api.api_code_version` 与 `api.local_code_version` 相同；
- `api.history_assistance_mode: memory`、`decision_memory_mode: current`。

本轮实测值：

```
api_code_version   = loaded-runtime-v2:7791b577a7eb364ef01d3ba113bc631d9d82742e
local_code_version = loaded-runtime-v2:7791b577a7eb364ef01d3ba113bc631d9d82742e
code_matches_source = true
history_assistance_mode = memory
```

Runner 侧对应证据：`workbench runner` 启动日志的 `runner_runtime_versions`
（同一 `code_version`、`algorithm=canonical_code_v2`、`history_assistance_mode=memory`、`force_off=false`）。
`/health` 的 `process_start` 是 API 启动时快照，两者一致才能说明"网页/API 不是旧进程"。

## 9. 隔离验收（本次强制要求）

| 场景 | 操作 | 结果 |
|---|---|---|
| 普通启动（未安装 SDK） | `uv sync`（无 extra）→ `start-workbench.cmd --api-only --no-browser --smoke-seconds 20` | 数据库/SSH/Executor 检查通过，`/console/` 正常启动后退出 |
| 普通启动（未安装 SDK） | `workbench runner --once --no-recover --only-run-id <不存在>` | 正常退出："当前没有可推进的 run" |
| 普通启动（未安装 SDK） | `workbench tsec list` | 明确提示未安装可选依赖，不崩溃、不影响其它命令 |
| 评测启动（按需） | `uv run --extra benchmark workbench tsec net --skip-platform` | 自动安装该 extra；Kali/路由检查 PASS |
| 评测启动后 | `workbench doctor --skip-model --skip-executor` | PASS；schema 43 表、revision `b903eaf18201`+`c416a8d2e016` 未变 |
| 评测启动后 | `start-workbench.cmd --api-only … --smoke-seconds 15` | 再次通过，前端/API 正常 |

隔离证据：

- `git diff start-workbench.cmd` 为空；
- `migrations/` 无改动，数据库 revision 与 43 张表未变；
- 主依赖未新增评测包（仅 optional extra）；
- 评测入口不依赖通用 Runner：实测库里有 **2044 个 queued / 2777 个活动 Run**，
  通用 Runner 会推进这些历史任务；因此单题流程默认拉起
  `--only-run-id <本题> --skip-execution-cycle` 的专用 Runner，只操作本题；
- 该开关默认关闭，普通 `workbench runner` 行为不变（`--skip-execution-cycle`
  不带 `--only-run-id` 会被直接拒绝）；
- Kali 已安装包 23 个 Python 文件与本机逐文件 SHA256 **23/23 一致**（执行端代码未变，现有进程保留）；
- 适配器不监听端口、不常驻、不连数据库，只在本机回环 API 上工作。

## 10. Windows PowerShell 启动命令

```powershell
cd C:\xjs\rexak-agent

# 0) 普通模式（保持原方式，不需要评测依赖）
.\start-workbench.cmd

# 1) 写入新令牌后检查（私有文件，勿入仓库）
notepad "$env:USERPROFILE\.workbench\tsecbench\tsecbench.env"

# 2) 配置 + 本机 API + 平台 VPN + Kali
uv run --extra benchmark workbench tsec doctor

# 3) 只读列题
uv run --extra benchmark workbench tsec list

# 4) 预演单题（不启动容器）
uv run --extra benchmark workbench tsec run <unique_code> --dry-run

# 5) 正式单题（默认 3600 秒墙钟上限；默认拉起专用 Runner）
uv run --extra benchmark workbench tsec run <unique_code> --max-seconds 3600

# 若已有专用 Runner 在推进该 Run，可关闭自动拉起
uv run --extra benchmark workbench tsec run <unique_code> --no-spawn-runner

# 6) 容器未关掉时手动释放
uv run --extra benchmark workbench tsec release <unique_code>

# 7) 已启动授权题目后，检查 Kali → 靶场
uv run --extra benchmark workbench tsec net --target <IP:端口>
```

> 注：`uv run --extra benchmark` 只在评测命令上安装/加载 SDK；普通 `uv run workbench api|runner` 与桌面入口不声明该 extra。
