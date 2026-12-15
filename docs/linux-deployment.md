# 通用 Linux 部署模板

deploy/linux 保留 API、独立 Runner、Pi Worker 与 PostgreSQL/Kali 的 systemd/Compose 配置、fresh-only bootstrap、存储持久化验证和日志轮转。这些模板可以独立复用，不连接任何赛事服务器或平台。当前默认产品环境仍是 Windows 本地；本轮仅验证 Linux 配置静态有效性。

服务使用 rexak 账户、/opt/rexak-agent 源码、/etc/rexak-agent 配置和 /var/lib/rexak-workbench 数据根。workbench.env 保存服务配置，postgres.env 保存独立数据库初始化配置，compose.env 必须明确指定 REXAK_POSTGRES_VOLUME、REXAK_KALI_DATA_VOLUME、REXAK_KALI_HOSTKEYS_VOLUME。bootstrap 仅用于全新环境，遇到现有配置即拒绝覆盖，不修改已有账户或生产数据身份。

已有数据必须填写真实原卷名；不得通过给卷改名来清理名称，也不得使用 down -v。模板中的通用新容器名不会迁移任何既有容器。基础设施入口仅支持 start/stop，不加载 VPN overlay、不授予 TUN 或 NET_ADMIN、不提供高权限 VPN broker。

Kali 构建上下文显式定位仓库根，SSH 公钥与 Executor 配置从数据根的 kali-docker 目录只读挂载，避免 extends 的相对路径指向 deploy/linux/data。rexak-executor.logrotate 使用新安装默认卷 rexak-kali-data；安装时按实际数据卷修改日志路径，不重命名已有卷。bootstrap 之前须由管理员准备服务用户、受限目录及依赖；发现既有配置时不要执行全新初始化。

通用备份与恢复演练入口保留在 scripts/backup_restore_drill.py；调用前按既有文档核对活动任务和备份范围。曾用于临时环境且要求数据库零 Run 的专用演练脚本已退出当前模板。历史数据库、Checkpoint、Store、CAS、Executor 台账、工作区、主机密钥和模型配置均不因源码更新而清空。

本页仅说明保留模板的配置契约，不构成远程部署或维护任务。
