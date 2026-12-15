**Ultra Goal v1 正式 CTF 前运行预检**

2026-11-04，北京时间。结论：**工程运行预检通过，未发现阻止用户开展小范围真实 CTF 测试的启动故障。** 当前供应商认证、真实模型工具调用和 Main→Worker→Kali 联合推理尚未当场验证；建议由用户先执行下述最小烟测，再进入目标任务。本次模型请求为 0，未访问 CTF、未扫描、未创建 Run 或 Worker，未修改产品源码、模型配置或数据库迁移，未 commit/push。

| 检查 | 本次结果与证据等级 |
| --- | --- |
| PostgreSQL | 实测 16.4 正常；业务迁移与源码 head 同为 e05b731f4d69。app、agent_checkpoint、agent_memory、ultra_worker 就绪；Worker histories/messages/model_calls/requests/tasks 表齐全。 |
| 原桌面入口 | 快捷方式仍指向 C:\\xjs\\rexak-agent\\start-workbench.cmd。实际运行该脚本 --no-browser，**完整启动 API＋Runner，启用正常启动恢复**；未使用 --api-only 或 --no-recover。恢复/重排/任务核对列表均为空。 |
| 日常控制台 | /health、/console/、/openapi.json 及页面 JS/CSS 均为 200。API、Runner 和本次装配图的运行指纹一致。未做浏览器点击交互验收。 |
| Main | 使用当前配置实际进入 open_agent_runtime，经官方 create_agent 成功装配 CompiledStateGraph；五个委派、查询、等待、取消、补充消息工具均注册。未调用图推理，不能据此宣称模型已成功委派。 |
| Pi Worker / A2A | 现有 Node PID 20004，鉴权 health=200、无鉴权=401；runtime=pi、真实百炼模型，非 Mock。官方 Python A2A Client 连接成功，Card 0.4.0 / 协议 1.0；编译文件与最终修复部署指纹一致。Pi core/ai 实装均为 1.5.0。 |
| Worker 工具 | 执行开关开启；既有装配为 read、bash、edit、write、grep、find、list_evidence、read_evidence，加 report_finding。此项为当前配置、源码与部署指纹核对，本次未执行这些工具。 |
| Kali Executor | SSH、鉴权能力查询通过，身份 kali-01；command/worker_tools 可用，24 个安装文件与本机源码一致，active_jobs=0。原进程 boot 未变。Worker 六工具仍经控制端委派接口和原 Executor，不走 Windows Shell；未更新 Kali。 |

详细现场证据：[完整路径](C:/xjs/rexak-agent/reports/ultra-goal-v1-preflight/full-path.json)、[部署检查](C:/xjs/rexak-agent/reports/ultra-goal-v1-preflight/deployment-after.json)、[运行版本](C:/xjs/rexak-agent/reports/ultra-goal-v1-preflight/runtime-version-match.json)。API、Runner、Worker、数据库和 Kali 保持运行，控制台为 http://127.0.0.1:8770/console/；再次打开原桌面入口可进入现有控制台。

**当前模型配置与验证边界**

| 项目 | Main | Worker |
| --- | --- | --- |
| Provider / 模型 | Xiaomi / mimo-v2.6-flash | 百炼 / deepseek-v4.1-flash |
| 接口 | Xiaomi HTTPS OpenAI 兼容接口 | 既有百炼专属 HTTPS OpenAI 兼容接口 |
| 上下文 / 输出上限 | 1,048,576 / 131,072 tokens | 1,000,000 / 393,216 tokens |
| 请求超时 / SDK 隐藏重试 | 300 秒 / 0 | 300 秒 / 0 |
| 凭据 | 存在且本机可解密读取 | 独立快照存在且本机可解密读取 |

Main HTTP connect/write/pool 超时分别为 15/30/15 秒；A2A 请求 10 秒，Worker 工具 RPC 20 秒，单操作默认 120 秒。没有输出密钥。服务间令牌、SSH 认证已实测；**两家模型供应商的密钥有效性、余额及当前网络可达性未发请求验证**。Main 目录的 supports_tools 仍为 unknown，工具装配成功不能替代模型实际调用证明；本次未改配置。Worker 专用数据库角色无 app schema USAGE，历史表 SELECT/INSERT 权限正常。

已有证据已核对原 XML：P1 修复兼容测试 54 通过，最终定向补验分别 9、3 通过；Stage 5 隔离 Linux 合成协作闭环 1 通过，覆盖委派、真实工具通道、中途发现、补充消息、续用和复盘。它们使用可控模型，属于历史工程验证，不是本次付费模型或真实 CTF 成功证据。本次不重复回归，也不宣称最终全量测试全绿。见 [历史测试证据](C:/xjs/rexak-agent/reports/ultra-goal-v1-preflight/historical-test-evidence.json)。

**数据、日志与回退基线**

- 启动前后仍为原两个 paused Run，均无待处理指令；可调度 Run=0，活动 Worker=0。两个暂停记录、51 个 Session、298 条 Main 模型调用、277 条 Operation、994 条 Artifact 的记录指纹一致；全部业务表计数、模型文件及 .env 哈希一致，Worker 模型调用仍为 0。71 条历史 unknown 工具记录保留，未纳入当前用户启动恢复范围；启动核对未改写它们。见 [保留核对](C:/xjs/rexak-agent/reports/ultra-goal-v1-preflight/preservation.json)。
- Main 通过 Run / model_call_id，Worker 通过 request_id / sequence 并关联 worker_id、Task、Delegation 区分；Operation / job_id / Artifact / source_operation_id 及协作回执提供证据关联。数据库字段已核对，合成闭环留有真实执行引用。API、Runner 的本次日志已单独留存；本次没有新推理或执行错误样本。
- 最终修复的 523 个清单文件逐项一致。Git 有 43 项已跟踪修改，未跟踪文件主要为既有 experiments、reports，以及 Ultra 源码、迁移、测试和 worker 目录；完整列表见 [git-status.txt](C:/xjs/rexak-agent/reports/ultra-goal-v1-preflight/git-status.txt) 和 [分类清单](C:/xjs/rexak-agent/reports/ultra-goal-v1-preflight/git-summary.json)，未清理其他工作。
- HEAD 为 a5520782651ecb5dd95a7b7d238091570fe08645，**单独回退到 HEAD 不代表 Ultra v1**。已保存 595 文件的 [冻结源码包](C:/xjs/rexak-agent/reports/ultra-goal-v1-preflight/frozen-source-baseline.zip)、baseline-manifest.json 和 tracked-diff.patch；源码包不含现用凭据、数据库或业务工件。既有数据备份 data/backups/ultra-goal-final-review-fixes/20261104T080818812859Z 保留，其 6755 文件校验属于前次交付证据，本次未重新做恢复演练。

**用户启动的最小真实模型烟测**

本次没有明确付费调用授权，因此未自行运行。新建一个 Ultra Run，保持现有模型配置，输入：

> 仅做合成运行检查。Main 只委派一个 Worker；Worker 仅调用一次 bash，经既有 Kali Executor 执行 printf rexak-preflight-ok，不得扫描、访问外部目标或调用其他执行工具。Worker 用简短文字返回实际输出和 Operation、Artifact 引用。Main 回收结果后立即结束，用简短复盘列出结果和引用，不创建其他 Worker。

检查 Main 确实产生委派、Worker 工具次数为 1、Kali 输出匹配且 Main 收到结果。模型请求可能需要数轮，提示约束不是硬计费上限；观察到额外探索或重复工具调用时立即停止该新 Run。若供应商返回认证或工具协议错误，保留对应模型调用错误，再定向处理；无需重新开发架构。

没有需要本次修复的明确启动阻断项。工程环境已放行，真实模型验收仍由用户首次烟测确认；预检到此停止。
