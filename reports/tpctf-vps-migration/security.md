# 安全审计

| 发现 | 实证 | 后续验收 |
| --- | --- | --- |
| root 密码登录开启 | 两次交互登录成功，`sshd -T` 显示 `PermitRootLogin yes`、`PasswordAuthentication yes` | 密码已经出现在对话和截图中。请通过赛事方批准流程尽快轮换，保留他们的访问和审计能力。独立账号与公钥如获允许，应先在第二会话验证并保留控制台回退 |
| SSH 指纹已核对 | 已有 `known_hosts` 的 ED25519 匹配，详细指纹见 [VPS 实测](vps-inspection.md) | 主机若重装或指纹变动，先从赛事方独立渠道取得新指纹，核验后更新 |
| SSH 对 IPv4/IPv6 全接口监听，UFW inactive | `ss -lntup`、`ufw status`、iptables 默认策略；客户端实际验证 IPv4 22 | 管理员核对云安全组和 nft 规则明细。避免因调整 SSH、防火墙或账号影响组委会访问 |
| Docker socket 由 root 与 docker 组控制 | `srw-rw---- root:docker` | Docker 组和 socket 等同高权限。应用、日志采集等不需要时无需加入该组或挂载 socket |
| Docker 存储和隔离初步可见 | `overlay2`、cgroup v2、AppArmor、内建 seccomp；Docker 无容器 | 实际部署逐容器核对 user、privileged、capability、挂载、端口和资源约束。现有安全选项只是 daemon 能力报告 |
| 开发数据库凭据不可直接沿用 | `compose.yaml:18–20` 明确使用本地默认值，固定名称卷与本机 55432 | 使用独立角色和密码，通过回环或私有网络访问。外部不能直达 5432 / 55432 |
| 管理 API 的会话为回环设计 | `api/auth.py:67–74` cookie 采用 HttpOnly、SameSite strict、`secure=False`。应用存在默认 secret 和访问令牌检测 | 使用私有管理通道，使用新环境密钥并验证默认值不可用。公开入口需经批准并单独验证 TLS、Secure cookie、Origin 和访问控制 |
| 备份、模型和 MCP 可能包含凭据或敏感数据 | 密钥材料、偏好、业务表与工件分开保管，源码日志处理器会输出错误堆栈 | 验证严格目录权限与 umask，备份加密。只分享经过筛查的日志和哈希清单。避免完整 `.env`、`docker inspect`、展开的 Compose 配置、请求头和模型调试输出 |
| VPS 时间同步失败 | chrony active 但 stratum 0，未同步 | 协调受支持的时钟源，核对时间偏差和审计时间线 |

Docker 默认 `json-file` 不等于保证轮转。对未来批准并新增的通用容器使用逐容器轮转，例如 `max-size: "10m"` 与 `max-file: "3"`，并验证容器实际配置。宿主 systemd 日志也需配置独立保留上限。 [Docker 日志驱动文档](https://docs.docker.com/engine/logging/drivers/json-file/)

本轮无 SSH、防火墙、账号、Docker 或系统服务配置变更。对外暴露范围以云侧规则和组委会确认结果为准。
