# 部署准备顺序

当前处于只读审计结束阶段。实际发现 DNS 失败和时钟未同步，应先由赛事方确认批准的解析器、依赖源和 NTP。以下命令是主机、构建产物和 PostgreSQL 的实施准备，用于留档及隔离演练。自主攻防服务部署、执行端接入、赛事 MCP 接入和全链路比赛切换未提供。

| 顺序 | 环境与前置条件 | 操作与通过标准 | 失败后的处理 |
| --- | --- | --- | --- |
| 1. 主机准备 | Windows 当前用户。已有可信主机密钥，密码交互输入 | 按下方命令登录。验证命令返回身份和系统信息 | 指纹不匹配时停止，从赛事方独立核验。默认密钥不被接受时只使用已批准的认证 |
| 2. 基础依赖 | VPS 任意目录。赛事方提供允许的依赖源 | 只读核对 daemon、DNS、TLS、时钟。记录各运行时版本、所需镜像和包仓锁定版本 | DNS 未通或时钟失步先报组委会，保留错误和时间戳。可由管理员评估批准的离线镜像或缓存 |
| 3. 代码及配置盘点 | Windows 仓库根目录 | `git rev-parse HEAD`、`git status --porcelain=v1 --untracked-files=no`、`git ls-files`；隔离演练只接收审计确认的通用组件与锁文件，核对清单与 SHA-256 | 版本或摘要不匹配则停止，保留 Windows 原工作树 |
| 4. Linux 适配 | 隔离实例，普通用户。先审阅 [兼容性问题](linux-compatibility.md) | 划定只读代码目录、专用持久目录、独立秘密目录。验证不含盘符，核对权限及归属 | 放弃该隔离实例的配置，保留原始文件 |
| 5. 镜像及静态构建 | 经批准的隔离 Linux 工作区，确认 Node 与锁定的 pnpm 兼容 | 基础 DB 镜像由管理员复核 PostgreSQL 16 补丁版本及来源。前端可单独编译，确认产物只含静态文件和相对访问路径。以下附构建检查 | 不在赛事 VPS 上临时更改镜像源。依赖不符时在隔离环境修正 |
| 6. DB 初始化或恢复 | 独立空测试库、最小权限角色、专用卷、已批准的归档 | 审阅 Compose 开发默认值，并按 [数据迁移](data-migration.md) 演练 PostgreSQL 逻辑恢复与哈希校验。验收版本、连接、schema 和引用一致 | 恢复失败就停留在隔离库并保留证据。源 PostgreSQL 和现有 Docker 卷保持不动 |
| 7. 凭据准备 | 赛事方授权、仅限管理与存储设施 | 新 DB 和会话密钥各自管理。模型、MCP 凭据保留在其授权渠道，隔离演练使用占位数据 | 凭据误入日志或聊天，按所有方批准方式轮换 |
| 8. 服务启动 | 另行获准的隔离环境，DNS、时间、备份和资源预算已签核 | 依次验证 PostgreSQL 实际 SQL、再验证无自动任务入口的私有管理面。日志和监听地址纳入验收 | 停止新服务，检查配置、权限、依赖及日志。保留目标测试库供排查 |
| 9. 前后端验证 | 测试构建、私有管理通道、合成资料 | 按 [验收计划](validation-plan.md) 观察健康、静态资源、会话与访问边界 | 取消切换，修复路径/Origin 配置，关闭有风险的入口 |
| 10–11. 自主链路联调 | 用于比赛攻防的 Main / Worker / Executor | 本报告未提供接入、运行或验收步骤 | 保持离线 |
| 12. 数据持久化 | 隔离测试环境、合成 DB 与合成工件 | 进行备份、隔离恢复、重新读取并核对哈希。历史 Checkpoint 用于离线核对 | 核对源对象和停写窗口，保留原始备份 |
| 13. 重启恢复 | 另行授权及赛事方维护窗口，公开入口保持关闭 | 记录重启前后 boot ID、服务状态、DB 读取与数据快照一致性。重启命令由管理方执行 | 实例不健康时保留日志，用赛事方控制台恢复；Windows 原入口仍作回退 |
| 14–15. 切换与回退 | 仅限批准的基础设施。切换前确认备份与数据访问责任 | 只有健康、权限、隔离与备份演练均通过才切换私有管理入口。回退时冻结新写入并重新指向旧环境，VPS 变更另存档 | 保持单写入权威。禁止将 VPS 卷或未经核验的逻辑备份覆盖旧库 |

### Windows PowerShell

```powershell
ssh -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -p 22 root@59.110.22.46
Set-Location C:\xjs\rexak-agent
git rev-parse HEAD
docker compose -f compose.yaml config --services
uv run --no-sync alembic heads
```

### VPS 主机复核

```bash
date --iso-8601=seconds
timedatectl status
chronyc tracking
sudo systemctl is-active docker containerd
sudo docker version
sudo docker compose ls --all
df -hT /
free -h
getent ahostsv4 archive.ubuntu.com
curl -4 -sSI --max-time 10 https://archive.ubuntu.com/ubuntu/
```

### 隔离 Linux 工作区静态构建

已确认工作区只含批准的静态管理前端源码和锁文件，Node 与 pnpm 已通过批准的软件渠道安装，且所需 registry 可达。命令在该工作区的 `web/` 中执行。

```bash
node --version
pnpm --version
pnpm install --frozen-lockfile
pnpm build
test -s dist/index.html
```

已有 `compose.yaml`、`workbench db-init`、静态构建配置及 Windows 快捷入口是复用或核对的对象，无需重写应用主循环。这轮未传输代码、未运行构建、未启动服务。
