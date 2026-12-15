# 访问控制与凭据保护

2026-11-19。

- 严格校验既有 SSH 主机指纹 `SHA256:MFYtWM0c9DEiRCMAw0/iySe7b4sLol/KPjsufxSgOgM`，重启后不变。原本机密钥有加密保护，新增专用 ~/.ssh/rexak_tpctf_2026，以当前用户/System ACL 限制；保留原公钥及组委会访问。
- root 密码只输入 OpenSSH 的关闭回显提示，不写脚本、参数、仓库或报告。已披露的初始密码**未轮换**：组织方允许的轮换流程未提供，保留其管理/审计权限，不擅改共享认证策略。
- API/Worker/PostgreSQL/Kali 管理 SSH 仅回环发布；远程管理依赖 SSH 通道。原回环 Cookie、Origin/CSRF 机制保持，HttpOnly、SameSite=Strict 检查通过；不将该 HTTP 设计宣传为公网 TLS 部署。
- 普通 API/Runner/Worker 用户均为 rexak，无源码写权限、额外特权或 Docker socket。Kali root 引导/SSHD 与普通 Executor 用户按原定义保留，没有 privileged、额外 capability、host PID 或 Docker socket。
- app 角色无超级用户/建库/建角色权限；Worker 独立角色仅可使用 ultra_worker。Node 环境按原启动器筛选，不继承控制库 DSN、模型 Key 或 Executor token。
- env、model-secrets、MCP、Worker 配置、Kali 客户端私钥均为 0600，秘密目录 0700。POSIX 依靠文件权限，不声称等价 DPAPI 磁盘加密。
- 仅需要的模型偏好、三个 Provider 凭据及 MCP token 在内存读取/解密，经已验证 SSH/SFTP 重建 Linux 文件；不复制整个 Windows .env/秘密目录、历史运行数据或运行中的 PostgreSQL 目录。
- 模型 Key、控制库凭据、MCP token 不下发 Executor。凭据与 host keys 在 root-only /var/backups/rexak-agent-credentials/ 独立备份，不混入普通业务备份。
- 清华 HTTPS 校验通过；有效 pip 隔离配置为空，不使用预置 trusted-host。npm/pnpm 锁完整性/供应链检查保留；未使用 sshpass、关闭主机校验、关闭 TLS、任意 DNS、hosts 或代理绕过。
- 无真实比赛、扫描、利用或提交，MCP tools/call=0，无 Git commit/push。

[权限/监听](execution-20261118T164931Z/remote/security.json)、[会话测试](execution-20261118T164931Z/remote/auth.json)、[端口](execution-20261118T164931Z/public-port-check.json)。可选 API token 仅存于受限 C:/Users/HP/.workbench/tpctf-vps/console-token.txt，值不进入报告，普通界面不要求用户输入它。
