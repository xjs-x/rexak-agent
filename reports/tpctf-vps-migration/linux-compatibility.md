# Windows 至 Linux 兼容性

以下是对当前源码及受版本控制的部署文件的静态检查。部署相关建议限于主机、存储、控制台等通用设施。

| 检查项 | 位置及原因 | 最小处理 |
| --- | --- | --- |
| 桌面入口与进程托管 | `start-workbench.cmd:3–8` 使用 `.venv\Scripts\python.exe`。 `scripts/start_workbench.py:38–64` 已按平台实现锁，`:81–104` 的 PowerShell CIM 检查仅 Windows 分支执行 | 保留 Windows 原入口。Linux 验证各通用进程的拥有者、工作目录、退出及服务监督，由 systemd 对每个服务保持单一实例 |
| 路径与环境文件 | `config/settings.py:38–44,116–124,199–236` 固定从仓库根读取 UTF-8 `.env`，默认数据在仓库旁，涉及 home 展开。 `config/deployment.py:5–21` 已用 POSIX 路径处理远端安装根 | 在 Linux 重新填写绝对路径，代码与持久目录分开，服务用户名及 HOME 固定。筛掉盘符、反斜杠和 Windows 临时目录 |
| 文件权限 | `config/secrets.py:112–126` 先写临时文件，再 chmod 和原子替换。若目录可被其他用户访问，初次写文件存在权限窗口 | 秘密目录先建立 owner-only 权限并以严格 umask 创建文件。服务进程最低权限运行，持久目录由服务账号持有 |
| Windows DPAPI | `config/model_settings.py:167–218,250–262` 和 `config/ultra_worker.py:12–49` 的 DPAPI 数据与当前 Windows 用户绑定。POSIX 本地格式依赖文件权限保护 | 重建 Linux 凭据，分别审核新文件的权限、所有者和备份排除项。模型标签与额度可单独复核，旧引用和 credential slot 不能假定可复用 |
| Python、Node、Pi 与 pnpm | `.python-version` 基线 3.12，`pyproject.toml:9` 排除 3.14。Worker 与 Web 使用不同包管理器及锁文件，详见 [组件盘点](project-inventory.md) | 依赖重建要遵循各自锁文件，选择满足所有版本约束的明确运行时版本。Windows 的 venv、node_modules 和原生二进制需要在 Linux 重建 |
| Docker 挂载 | `compose.yaml:26–38` 使用固定名称 PostgreSQL 卷。 `compose.kali.yaml:17–23` 除持久卷外还有本机配置文件挂载 | 检查卷名与已有对象冲突、绑定源类型与 POSIX uid/gid，并在 Linux 上重建独立文件。勿拷贝 Docker Desktop 的虚拟磁盘 |
| Executor 依赖 | `deploy/kali/Dockerfile:1–31` 已有 OCI 容器，Compose 基础定义没有 KVM 依赖。现有 SSH 服务和持久身份有单独配置 | 无 KVM 不构成基础 OCI 容器的阻塞。安全审计应独立确认权限和网络隔离。特殊设备存在性不能证明应用路径或赛事授权 |
| Artifact、附件和临时文件 | `evidence/artifacts.py:141–205,247–279` 相对键和 SHA-256 校验。 `domain/attachments.py:222–239` 使用数据根临时目录和限额 | 保持相对键和文件名原样，先验权限、大小写、哈希和可用空间。一致性验收需核对数据库行与原件、解析视图和元数据 |
| DB 持久化与恢复 | `compose.yaml:13–38` 默认演示凭据及固定卷名。 `cli.py:211–252` 负责框架表和 Alembic，`runtime/recovery.py:371–419` 负责状态核对 | 单独处理数据库角色和恢复演练。服务重启不能替代证据核对，生产数据不应作为第一次 Linux 演练的输入 |
| MCP 凭据 | `execution/ctfy_mcp.py:33–49` 读取进程环境或设置指定的文件，Windows 示例位置是本机历史路径 | 单独保护新环境凭据，安全审计中只登记来源、访问主体和轮换责任，避免回显正文 |
| 静态前端与会话 | `web/vite.config.ts` 指定 `/console/` 和本机开发代理，`api/app.py:230–254` 仅在构建产物存在时挂载。 `api/auth.py:67–74` 的 cookie 采用回环 HTTP 设计 | VPN 或 SSH 管理通道内使用回环服务。对外入口若将来经批准，需先单独解决 TLS、Secure cookie、Origin 和访问认证 |
| 日志与重复启动 | `scripts/start_workbench.py:158–172,292–381` 输出 launcher 文件日志并监管多个子进程。结构化日志处理器见 `observability/logging.py:25–44` | Linux 通用服务优先使用 journal 或容器逐服务轮转。保留时间、版本、错误和操作身份，记录前进行字段脱敏 |

Worker 现有监听与控制地址固定使用回环（`worker/src/server.ts:163–175`、`scripts/start_ultra_worker.py:73–88`），独立网络命名空间之间的 `127.0.0.1` 各自指向自身。此项是当前仓库不足以直接编排成跨容器栈的源码证据。
