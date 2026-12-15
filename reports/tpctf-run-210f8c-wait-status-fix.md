# RUN-210f8c 自动等待显示修复

2026-11-20，北京时间。已完成定位、修改、定向验证及 VPS 部署；未提交 Git。

## 根因与真实运行状态

完整 Run：`210f8cf7-b87a-48c3-976a-8dffedf13c27`，Session：`62a8e6b0-aa52-4acd-8f73-ed830e27c91d`。持续比赛绑定为正式初选赛 `665edcdb007046939a5da83a546f5660`。

本轮读取生产记录发现，截图出现时 Run 已保存 `continuous_end.kind=platform_poll`、`reason=waiting_competition_start`、非空 wake_at，control_version=0。可信平台观察为 upcoming，starts_at=`2026-11-20T02:00:00Z`，即北京时间 10:00。

**后台并未因截图中的“等待输入”卡住。** 00:11:53 原 Runner 自动执行只读平台查询成功，保存 Artifact `1fce1733-9b0b-49ce-a040-60628e3375f7`，poll_generation 从 0 增为 1，下次 wake_at 推进到 00:16:53。没有人工点击继续或修改 Run 来制造这次进展。

实际缺陷在状态可观测性：后端复用 waiting_user 承载持久化自动等待，但 Snapshot 没有输出自动接续意图。StateCard、底部状态条和委派摘要统一按 waiting_user 显示“等待你的输入”，并给出“继续运行”，输入框也提示点击继续。该展示不能区分自动等待与真正需要人工输入，直接造成误判。

部署后再次实测：00:16:54 原 Runner 又自动查询成功，观察 Artifact 为 `bda0558e-5684-491a-bd11-ff3c472314c9`，poll_generation=2，下一次检查为 **00:21:54**。认证 Snapshot 同步返回新时间，证明 API 切换没有切断本 Run 的后台监测。

## 修改

- `contracts/models.py`：新增只读 `ContinuousWaitRead(reason, wake_at)`，加入 `RunSummaryRead.continuous_wait`。数据仍来源于原 Run 投递意图，没有新增状态存储或枚举。
- `api/routes.py`：Snapshot 仅对有持续比赛标记、存在意图且为 waiting_user 的 Run 输出上述两个字段；不输出整个内部意图。paused 等其他状态不宣传自动接续。
- `web/src/console/labels.ts`：以非空且格式有效的 wake_at 识别计划自动等待；显示等待开赛、模型退避、平台重查及普通冷却的不同标题。没有唤醒时间的熔断/人工等待不伪装为自动运行。
- `ChatView.tsx`：自动等待卡显示下一次检查时间、无需点击继续、暂停自动接续入口；同步修正底部状态、委派摘要和输入框提示。
- `Workbench.tsx`：运行台状态同步显示自动等待，计划自动接续时禁用/隐藏误导性的继续入口。
- 通过 OpenAPI 导出重新生成 `web/openapi.json` 与 `web/src/api/generated/schema.d.ts`；新增 `ContinuousWait.test.tsx`，扩展 Snapshot 定向集成测试。

**未修改 Runner、模型恢复、赛事阶段、安全关闭、Checkpoint 或工具执行行为；没有靠持续调用模型或取消安全检查来让界面显示运行。**

## 验证

| 检查 | 本轮结果 |
|---|---|
| 后端 continuous_competition + continuous_stability | **31 passed，25.73 秒**，Mock/Fake + 隔离 PostgreSQL。包括同 Run/Checkpoint 接续、去重、暂停/取消/租约/unknown 保护及 upcoming 自动轮询至 running。 |
| 前端 ContinuousWait + useWorkbench | **6 passed**。验证自动等待不出现继续按钮、有暂停入口；无 wake_at、无效时间、paused 和熔断不能伪装自动运行。 |
| Snapshot | 输出字段与数据库意图对应，只包含 reason/wake_at；paused 时为 null。 |
| 静态检查 | Ruff 通过，Pyright 0 errors；TypeScript/Vite 构建通过，仅保留既有大 chunk 提示；编码检查 860 个源码文件通过。 |
| 原桌面入口 | `start-workbench.cmd --api-only --no-recover --no-browser --smoke-seconds 2` 退出 0，DB/SSH/Executor、Worker/A2A 检查通过，只停止该 smoke 自身服务。 |
| Kali 文件 | 27 个已安装源码文件与既有本机哈希一致，未更新或重启 Kali。 |

## 部署与数据保护

部署前没有活动 Main；另一个历史 Run `704f93cb-7b35-4755-aa08-131e5050f8c8` 下仍有 running Job `955239ea-09e3-4250-8cfb-147f2335b8ce`。本轮没有取消该 Job，也未停止负责执行与轮询的 Runner/Worker/Kali。经 API lifespan 确认 API 只管理自身数据库池、并不承载 Agent 执行，维护仅切换 API 及静态前端。

API 从 PID 649989 切换为 **659657**；Runner **649990**、Worker **328362** 保持原 PID。API 停止时等待已有 SSE 连接关闭，维护期间浏览器连接会重连；后台执行和自动轮询不依赖该连接。未修改服务配置来隐藏这段维护连接变化。

备份、四个交付文件 SHA-256 和部署回执位于 `/var/lib/rexak-workbench/validation/tpctf-wait-ui-20261120/`。Run 状态/控制版本/模型/目标、Job 状态、Checkpoint 身份及 Worker request 的部署前后指纹一致。持续意图因 Runner 正常轮询而推进，不作为应冻结的历史数据。

最终前端入口为 `index-BGkJEvy1.js`，SHA-256 `fda14bddff77bdc0eb7e436cb3a4cd1a9fbd62f88086d4e86b19640f3a0310e0`；保留旧静态资产供已有页面使用。已验证新 HTML/JS HTTP 200、自动监测与输入框新文案存在，以及认证 Snapshot 输出等待开赛原因和真实 wake_at。API 数据库健康项正常，Prompt 仍为 22。

## 使用结论

刷新页面后，当前 Run 应显示“自动监测中 · 等待比赛开始”和下一次检查时间，**无需点击继续，也无需新建 Run**。开赛前等待不调用模型；正式平台进入 running 且出现开放未完成题目后，按既有持久化链路继续原 Run。

真实开赛切换尚未发生，不能把 Fake 平台测试称为正式开赛实测；认证错误、unknown 操作或重复故障熔断仍保留人工处理边界，不承诺任何故障条件下都无条件执行。

## 后续：用户暂停旧 Run 后授权新测试

00:19 只读核对发现旧 Run 已 paused、control_version=1，命令台账有 00:18:59 的已消费 pause；用户随后确认是手动停止，并要求创建新测试。本轮未撤销暂停或复活旧 Run。

经用户授权，使用原 API 创建新 Session `b608afbd-62ec-40f7-be62-a12cfe4870ee`、Run `cc57231b-f294-4070-8773-484c5fa33b0b`，显式绑定初选赛及 `zhengshisai11/deepseek-v4.1-flash-1017`。该后续测试实际调用了模型和只读 CTFy；没有改变认证、配置或部署版本，没有创建靶场、执行赛题或提交答案。新目标明确禁止创建等待开赛的脚本/Job，使用系统持久化轮询，开赛后按既有答题配置接续。

已观察新 Main 成功调用 CTFy，随后平台生命周期查询成功，进入 `waiting_competition_start`、poll_failures=0，wake_at 为北京时间 **00:26:09**；认证 Snapshot 正常输出自动等待。没有新建等待开赛 Job，旧 Run 保持暂停。

进一步将既有真实 PostgreSQL Checkpoint 测试参数化为 running/upcoming 两种起始阶段：upcoming 到期查询仍不执行工具、不增加模型请求；Fake 平台改为 running 后只投递一次命令、原图恢复并实际执行一次 fixture 工具，保留原消息与摘要；最后平台 ended 正常结束。连同 past/upcoming/unknown 的定向用例，本批 **5 passed，12.94 秒**，Ruff 与编码检查通过。修改仅为测试，不需要再次部署。该组合测试填补了“开赛判断”和“原图执行”分别覆盖、未在同一个用例连接起来的验证缺口；真实正式开赛仍未发生。
