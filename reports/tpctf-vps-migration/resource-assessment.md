# 容量与观测

远程实测 4 vCPU、7.3 GiB 内存、6.7 GiB available、0 Swap、89 GiB 可用 ext4 磁盘。Docker 有四个镜像共 1.53 GB，采样时无容器。以上是主机空闲基线。各组件实际峰值未测。

| 组件 | 主要资源风险 |
| --- | --- |
| PostgreSQL | 共享缓冲区之外，还要计入连接、排序/哈希操作、autovacuum、WAL 与宿主文件缓存。轻量隔离 SQL 演练可先安排 0.5–1 GiB 的观测预算，观察峰值和 IO 后再定限额。逻辑恢复同时消耗备份空间、数据库写入和 WAL |
| Main / API | Python 依赖、数据库连接池、HTTP 请求和附件解析都有内存占用，解析器另有子进程。轻量管理面可先为 Python 服务预留约 1 GiB 作为初始预算。附件与长时状态的压力由观测决定 |
| Web | 静态文件由已有 API 处理，运行态无需单独 Node 服务。pnpm 和 Vite 构建阶段的临时缓存、CPU、内存应与数据库恢复错开 |
| Pi Worker | Node 堆、HTTP 流、在途消息和数据库连接可同时增长。Pi Worker 的并发交付量与内存需求都没有本机测量 |
| Kali Executor | 桌面或浏览器子进程、包依赖和产物落盘均会造成波动。有无 KVM 不决定 OCI 容器的资源占用。远程当前无实际 Executor 峰值 |

保持足够的主机余量给系统服务、页缓存和突发写负荷，先从隔离单服务样本开始。依次检查 PostgreSQL 空载、合成 SQL、只读管理页面和可恢复备份的峰值。每次只增加一个变量，记录配置版本和采样时间。服务的内存/PID 上限先在隔离环境验证，避免把工作集刚好卡在 OOM 点。没有多 Worker 容量结论。 [Docker 资源限制](https://docs.docker.com/engine/containers/resource_constraints/)

若赛事方允许且演练显示内存偶有尖峰，可考虑 1–2 GiB Swap 作为缓冲。启用前核对磁盘保护和敏感数据处理要求。实际内存压力频繁触发换页时应降载或扩容。磁盘规划同时计算双份数据、临时文件、备份、WAL、镜像和日志，提前约定最低剩余空间。

- 主机记录 CPU/load 与 steal、`MemAvailable`、Swap in/out、`/proc/pressure/{cpu,memory,io}`、空间和 inode、OOM journal、时间同步状态。
- Docker 记录容器重启、健康、memory/CPU、PID、`memory.events`，并检查日志是否有上限。PostgreSQL 记录连接数、锁等待、临时文件、WAL 与备份耗时。
- 业务归档只记录必要的状态标识、版本、失败窗口和受保护的 Artifact 索引。禁止向公共日志输出凭据或原始附件。
