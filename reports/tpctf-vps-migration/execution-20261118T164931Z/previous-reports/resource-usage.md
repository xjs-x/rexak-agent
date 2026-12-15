# 实测资源

VPS 主机采样时间为 2026-11-19 00:41:59 +08:00。来源为 `nproc`、`uptime`、`vmstat 1 2`、`free -h`、`swapon --show`、`df -hT /`、`docker system df`。

| 指标 | 实测 |
| --- | --- |
| CPU | 4 vCPU。1、5、15 分钟负载为 0.13、0.15、0.17。第二个 `vmstat` 样本报告约 99% idle，采样窗口为 1 秒 |
| 内存 | 总量 7.3 GiB，已用 650 MiB，可用 6.7 GiB |
| Swap | 0 B |
| 系统盘 | `/dev/vda3`，ext4，99 GiB，已用 5.0 GiB，可用 89 GiB，使用率 6% |
| Docker | 4 个镜像，共 1.53 GB。容器、卷和 build cache 均为 0 |
| PostgreSQL、API、Web、Worker、Kali | 无实例，未测空载、启动峰值和日志增长 |

这些数据是主机空载附近的瞬时样本。多 Worker 并发与应用容量没有实测结论。未新增 Swap，未修改任何资源限额。
