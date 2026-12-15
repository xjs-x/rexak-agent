# 资源实测

2026-11-19。重启后、无正式任务的 10 秒采样。内存为 cgroup current/peak（包含相应文件缓存），不是纯 RSS，不能简单相加推断容量。

| 服务 | 当前 MiB | 本次启动后峰值 MiB |
| --- | ---: | ---: |
| rexak-api | 209.7 | 210.0 |
| rexak-worker | 307.8 | 316.0 |
| rexak-runner | 207.5 | 208.4 |
| rexak-tpctf-postgres | 74.6 | 79.3 |
| workbench-kali | 131.2 | 148.9 |

Web 和 API 同进程。宿主 4 vCPU，物理内存 7.35 GiB，采样最小 available 6.15 GiB；CPU 0.3%–5.3%。无 Swap，当前空闲余量充足，本轮未新增 Swap。

根分区总量 98.06 GiB、已用 10.88 GiB、可用 82.97 GiB。本轮增加运行依赖、OCI 层、离线校验产物、浏览器和备份，原镜像未清理。

PostgreSQL 边界 1 GiB/1.5 CPU，Kali 2 GiB/2 CPU；API、Worker 各 MemoryMax 1536 MiB，Runner 2 GiB。这是单服务资源边界，没有新增任务总时长/费用上限，原动态委派/并发设置保留。**大量 Worker 和长期高负载容量未验收。**

10 秒日志采样 API/Worker/Runner journal 正文增量均为 0，Executor 文件增加 58 字节。容器日志各 10m × 3；Executor 文件 daily/maxsize 10M/rotate 7/compress/copytruncate，logrotate.timer enabled、debug 检查通过，没有强制截断当前日志。journal 保留原系统策略，不修改组委会全局日志配置。

[原始采样](execution-20261118T164931Z/remote/resource-usage.json)、[日志窗口](execution-20261118T164931Z/remote/log-growth.json)。
