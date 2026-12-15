# 实际验证结果

2026-11-19。

| 检查 | 实测结果 |
| --- | --- |
| SSH | 非交互、严格主机校验、重启后登录通过 |
| Linux Python | 冻结版本及哈希安装、项目/Executor 导入、pip check 通过 |
| Python 主套件 | **1371 passed、1 skipped、3 deselected**；373.256 秒，0 failures/errors |
| Python skip | Windows OpenVPN 命令界面，不冒充 Linux 已验收 |
| 原 Main→实际 Kali | 单独指定无害用例 1 passed；确定性模型、独立临时库 |
| Worker | TypeScript build；61 项 Node 测试：60 pass、1 skip、0 fail |
| Web | 原锁/供应链检查、Linux/Windows build；11 文件、70 项测试通过 |
| 浏览器 | 实际 VPS 控制台与模型页；另有隔离 Chromium 模型设置测试通过 |
| 数据库 | app 48、Checkpoint 4、Store 2、Worker 6 表；头 ab71c0d28e44 |
| 角色 | app 非超级用户/无建库建角色；Worker 仅可使用 ultra_worker |
| CAS/Checkpoint/Store | 合成写读、引用/哈希、服务和整机重启通过 |
| 备份恢复 | 原 backup/verify-backup，新库/目录恢复、损坏检测通过；原库/卷未删除 |
| Kali | 27 个包内文件与 4 个部署文件哈希、严格 SSH/能力/本地无害接口通过 |
| 鉴权 | 未登录读 401、坏 Origin 403、无 CSRF 写 403，正常会话/读/能力 200 |
| 自启动 | 实际 boot ID 改变后全部基础服务自动恢复，台账/身份/工作区一致 |
| 模型 | 未通过：百炼 DNS 失败，小米 TLS 证书域名不匹配；认证/推理未验证 |
| MCP | initialize、tools/list 99 通过；不调用赛事工具 |
| NTP | 未通过：来源解析受阻，仍未同步 |

活动源码 `ruff check src executor scripts tests deploy`、完整 Pyright、新增 Linux 脚本单独 Pyright、编码检查通过。Windows 字面 `ruff check .` 有 458 项，全部在保留的 _ctf、experiments、reports、work 历史/未跟踪文件中；未为通过检查改写历史资料，不把全仓 Ruff 写成通过。

初次传输缺少测试模板/冻结夹具/报告输出目录；已按清单补齐并创建空输出目录。补装 Tk 与校验后的 Linux Chromium；隔离测试使用期望的默认 Executor 身份，生产身份仍为 kali-docker-01。首次 14 项失败和最终通过的日志均保留，未复制旧报告冒充结果。

证据：[主套件 JUnit](execution-20261118T164931Z/remote/rexak-pytest-acceptance.xml)、[Main/Executor](execution-20261118T164931Z/remote/rexak-main-executor-test.xml)、[Worker](execution-20261118T164931Z/remote/rexak-node-tests.log)、[Web](execution-20261118T164931Z/remote/rexak-web-tests.log)、[Kali](execution-20261118T164931Z/remote/kali-acceptance-results.json)、[恢复](execution-20261118T164931Z/remote/backup-drill.json)、[截图](execution-20261118T164931Z/console.jpg)。

这些结果不代表真实模型、靶场、比赛效果或高并发通过。
