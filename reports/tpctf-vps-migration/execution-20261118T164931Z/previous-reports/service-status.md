# 服务与端口实测

2026-11-19 00:41:58 至 00:41:59 +08:00，依据 `systemctl`、`ss -lnt`、`docker version`、`docker compose ls` 和 `docker ps -a`。

| 服务 | 实测 |
| --- | --- |
| SSH | TCP 22 监听 IPv4 与 IPv6 通配地址。Windows 经 IPv4 交互登录成功 |
| systemd-resolved | active，回环 TCP 53。四个依赖域名解析失败 |
| Chrony | active，系统未同步 |
| Docker / containerd | 均 active。daemon 29.7.2，Compose 5.5.0，Compose 项目列表为空，Docker 容器数为 0 |
| PostgreSQL / Checkpoint / Worker 数据库结构 | VPS 无 PostgreSQL 容器或已观察到的相关 TCP 监听。未初始化、迁移或执行 SQL |
| Web / API | 未部署，无项目管理 URL |
| Main / Runner | 未启动，Linux 导入和健康未验收 |
| Pi Worker / A2A | 未部署，无 Worker 服务或 A2A 健康证据 |
| Kali OCI / Executor | Docker 主机层可用。项目镜像构建、项目容器和 Executor 健康均未验收 |
| 模型 API / CTFy MCP | 未调用，连通性和认证未知 |

云安全组和 IPv6 公网可达性未验证。本轮未增加监听端口。
