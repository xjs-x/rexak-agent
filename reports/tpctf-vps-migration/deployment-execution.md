# 实际部署与交付

2026-11-19，Asia/Shanghai。现有工程已部署到赛事 VPS `59.110.22.46`，构建、启动、无害联调、备份恢复、服务重启及整机重启验收均已实际执行。**基础组件已落地；模型 API 与 NTP 尚有外部阻塞，不能称为正式比赛全部就绪。**

管理界面：[本机 SSH 管理入口](http://127.0.0.1:18770/console/)。Windows 双击新增的 `open-tpctf-console.cmd` 可建立严格主机校验的 SSH 转发并打开页面。原 `start-workbench.cmd` 未修改，没有开放公网管理端口。

| 阶段 | 实际操作与结果 |
| --- | --- |
| SSH | 主机指纹匹配既有记录；新增专用部署键并验证非交互登录，保留原公钥及组委会访问配置 |
| DNS/时间 | 清缓存、重置服务器特性、重启 resolver 后复查；确认现有 DNS 选择性返回 NXDOMAIN；未切换解析器，NTP 未同步 |
| 依赖 | 使用用户确认的清华源和校验后的离线产物；未整体复制 Windows 目录或使用代理绕过 |
| 源码 | 初始白名单 754 文件、约 7.4 MB，逐文件 SHA-256 无差异；测试支持文件和 Linux 新增文件各有单独清单 |
| 运行时 | Python 3.13.18、uv 0.13.0、Node 22.22.1、npm 9.2.0、pnpm 11.22.0；可选 TSecBench 0.1.2 保留 |
| 数据库 | PostgreSQL 16.4、独立比赛库/普通角色；迁移至 ab71c0d28e44，Checkpoint/Store/Worker schema 已初始化 |
| 应用 | 原 API、Runner、Pi Worker 由 systemd 托管，普通服务用户 rexak；Web 由原 API 提供 /console/ |
| Kali | 复用原 OCI 定义；源码、SSH 身份与无害接口验证通过；容器 healthy |
| 模型/MCP | 三个 Provider 的配置/凭据加载通过；模型连接受 DNS/TLS 阻塞；MCP 初始化及 99 项工具发现通过，tools/call 为 0 |
| 数据验收 | Artifact、Checkpoint、Store、台账/工作区经服务和整机重启保留；独立备份恢复及损坏检测通过 |

代码 `/opt/rexak-agent`，数据 `/var/lib/rexak-workbench`，配置 `/etc/rexak-agent`，Python `/opt/rexak-python`。正式库 Run=0、Worker request=0；没有启动真实比赛、扫描、漏洞利用或 Flag 提交。

Windows 原 .env、模型偏好及桌面入口哈希一致；保留 25 个 paused、4 个 recovering Run，没有启动本机恢复流程。默认依赖同步曾移除可选 TSecBench，已按锁恢复 0.1.2。未提交或推送 Git。

证据：[源码校验](execution-20261118T164931Z/remote/source-verification.json)、[重启验收](execution-20261118T164931Z/remote/post-reboot.json)、[测试](validation-results.md)、[剩余问题](remaining-issues.md)。此前同名报告保存在 `execution-20261118T164931Z/previous-reports/`。
