# 服务、端口与自启动

2026-11-19，以下为整机重启后实测。

| 组件 | 服务 | 状态 | 入口 |
| --- | --- | --- | --- |
| PostgreSQL 16.4 | rexak-tpctf-postgres | healthy | 宿主 127.0.0.1:55432 |
| Web/API | rexak-api.service | active，用户 rexak | 127.0.0.1:8770，/console/ |
| Main Runner | rexak-runner.service | active，用户 rexak | 无独立 HTTP 端口 |
| Pi Worker | rexak-worker.service | active，用户 rexak | 127.0.0.1:8795，Bearer，A2A 1.0 |
| Kali | workbench-kali | healthy，Executor 用户 kali | 宿主 127.0.0.1:2222；HTTP 8791 仅容器回环 |
| 编排 | rexak-infrastructure.service | active/exited，enabled | 等待 PostgreSQL/Kali 健康 |
| Windows 管理通道 | ssh.exe | 重启后已重建/验证 | 127.0.0.1:18770 转发 VPS 8770 |

四个 systemd 单元均 enabled。boot ID 从 `9e3cd1bd-4999-4b39-8163-8e910e7adb07` 变为 `9c84f694-63bf-4217-b169-de9fd5edc4cf`，实际发生系统重启，随后服务自动恢复，API/控制台 HTTP 200。应用 NRestarts 均为 0，不依赖交互 root 终端。

VPS 非回环 TCP 监听只有 SSH 22。公网 8770、8795、55432、2222 从 Windows 不可达，ss 也确认仅回环绑定。数据库、Kali 数据和 host keys 分别持久于 rexak-tpctf-postgres-data、rexak-tpctf-kali-data、rexak-tpctf-kali-hostkeys。

API/Worker/Runner 分别使用 journal 单元；容器日志各 10m × 3，Executor 卷内文件日志另有 logrotate。

```bash
systemctl status rexak-infrastructure rexak-api rexak-worker rexak-runner
journalctl -u rexak-api -n 100 --no-pager
journalctl -u rexak-worker -n 100 --no-pager
journalctl -u rexak-runner -n 100 --no-pager
cd /opt/rexak-agent
docker compose -f deploy/linux/compose.yaml ps
```

[完整重启证据](execution-20261118T164931Z/remote/post-reboot.json)、[端口检查](execution-20261118T164931Z/public-port-check.json)。
