# Rexak Agent v1.0 完整 Runner 安全启动验收

验收记录时间：2026-10-30 20:23:51 +08:00。**通过；API 与完整 Runner 当前保持运行。**

本次仅启动验收，无重构、无清理、无历史状态人工修改、无真实测试任务提交。
正式入口：`C:/xjs/rexak-agent/start-workbench.cmd --no-browser`，未使用 API-only、no-recover 或定向 Run 过滤，默认启动恢复正常启用。
初始 Docker 后台未运行，先启动现有 Docker Desktop 与日常 PostgreSQL，保持 Runner 关闭；数据库就绪并完成只读安全核查后才启动完整服务。

| 项目 | 实际结果 |
|---|---|
| queued / running / recovering / cancelling / pausing Run | 启动前后均 0 |
| waiting_user / waiting_tool Run，有效租约 | 启动前后均 0 |
| 历史 paused Run | 2 条，无待消费指令，原始行和状态不变 |
| 无归属 uncertain Job | 71 条，原始行不变，无关联 Operation/Run，未重新执行 |
| 有归属非终态或 uncertain Job | 0 |
| 活动执行资源 / open wait-set / active 委托 / pending delivery | 全部 0 |
| 启动恢复 | runs_marked_recovering、allowed_to_resume、blocked_pending_user、jobs_reconciled、jobs_unverifiable 均为空 |
| 数据库与 Checkpoint | Runner 数据库连接正常；官方 AsyncPostgresSaver 在只读连接上逐一读出六条最新 Checkpoint，ID 匹配 |
| Executor | kali-01，protocol=1，连接/能力正常；83 条 Job 只读检查、245 个资源均 exited；active_jobs=0 |
| 远端稳定性 | 启动前后 Job 响应和资源身份/状态一致；boot_id=94365-4f9aab0eaa28，未重启 Executor |
| 调度观察 | Runner 就绪后 184.4 秒，共 66 次采样；无旧任务领取/恢复、无租约获取、无重复执行迹象 |
| 历史完整性 | 观察前后全 51 张表的行数与完整行内容指纹相同，末次复核受保护表仍相同 |
| 模型调用 | model_calls 保持 298 行、内容指纹不变，无新增调用；doctor 明确 --skip-model |
| 日志 | Runner/API/doctor/db-init 无 error、warning、Traceback 或持续报错 |
| 前端/API/历史双图 | 六条历史 snapshot、conversation、jobs、operations、graph 均 200；浏览器逐条切换两个图页，均为真实会话数据 |
| 六条图版本 | 2、5、4、3、1、5，重复读取内容相同 |

71 条无归属 uncertain 以及历史 unknown 的未知语义保留，不伪造终态，不重发、不取消远端历史任务。
85 条远端未读历史事件仍未处理，控制端游标仍为 1465；无执行活动时后台执行周期直接返回，没有为这些事件创建或恢复 Run。
没有向 Kali 的任务/命令接口发送执行请求；本轮远端检查均为 GET，通过 SSH 仅建立转发。
正式启动入口自身按既有流程幂等检查 Executor 控制服务，boot_id 未改变，没有发送安全测试命令。

**本次安全启动验收未发现新的发布阻塞。建议保持当前 API + Runner 运行，供用户后续手测。**
控制台：`http://127.0.0.1:8770/console/`。原桌面入口可复用当前 API，不会因此重复启动 Runner。
此结论限于当前空闲启动与历史读取，不代表已验证真实模型/靶场效果或重新通过全部历史研究套件。

完整受控证据目录：`C:/xjs/rexak-agent/data/backups/v1-runner-startup-acceptance/20261030T121158Z`。
包含启动前后快照、官方 Checkpoint 读取结果、83 Job/245 资源对账、66 次观察记录、前端/API 结果、正式启动链输出和本次日志副本。
保留上一次 launcher 日志副本，未改写原完整数据库/CAS/Kali 备份。未修改生产代码或配置，未重复运行大型测试套件。
