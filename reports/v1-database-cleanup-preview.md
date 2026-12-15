# v1.0 日常数据库清理预览（待确认）

日期：2026-10-30。**本轮只执行状态核查、备份/恢复验证和只读 dry-run；实际删除 0。**
不启动 Runner、不重放操作、不修改 Run/Job 状态；下一阶段必须获得用户对本清单的明确确认。

## 1. 最新状态

- 本机未发现 Runner 或 API 进程；没有通过启动 Runner 探测队列。
- 当前 queued Run：2044；有效 Run 租约：0。
- 非终态 Job：831；uncertain Job：832（两类有重叠）。
- 数据库有 1 条 status=running，但租约已失效且无 Runner/远端活动执行，不能把该标签当成实际在运行；也未修改它。
- Kali 身份/健康/能力一致，active_jobs=0；另外只读查询了 26 个有执行资源的会话，远端 245 个资源均 exited。
- 832 条 uncertain Job 均经原 GET 状态接口只读核对：819 条远端 404、12 条远端 unknown、1 条远端 succeeded。
  404 不是执行失败，unknown 没有转 failed，没有重新提交原命令。原台账语义完整保留在完整备份中。
- 日常迁移 head 仍为 `e82d934a10bc`，未迁移至当前代码所需的 `f19a30b742c1`。

## 2. 完整长期备份与恢复验证

受控备份目录：`C:/xjs/rexak-agent/data/backups/v1-history-preservation/20261030T031416Z`。
目录取消继承授权，仅当前 Windows 用户和 SYSTEM 可访问。包含敏感凭据/测试记录，不提交 Git、不上传。

- PostgreSQL 16.4 标准 `pg_dump` custom 全库文件：`database.dump`，123,122,684 字节。
- SHA256：`6dc1745222591dd2f1a269869af6981f400aa8920a72fcef076e5d3ab6323f4d`。
- `cluster-globals.sql` 保存角色/权限基础；`database-toc.txt` 是标准 pg_restore 目录清单。
- 已在 **无对外端口、network=none** 的独立容器恢复成功：51 张表的行数和完整行内容指纹全部相同，2 个序列值相同。
- 本地 CAS/运行/配置/技能/日志备份 6767 个文件，共 93,468,857 字节；逐文件 SHA256 一致。
- Kali 数据根也已只读归档：6230 个文件，压缩包 84,720,291 字节；tar 全部文件可读，复制出的 SQLite 台账 quick_check=ok。
- Kali 归档 SHA256：`bc97b630bfc1d469314c331d579906d3d63588aae4b8979279642750e9b103cd`。
- `RESTORE.md`、`storage-files.json`、`restore-verification.json` 与 `MANIFEST.json` 位于同一受控目录。
- 原库在备份前后所有表的行内容指纹相同；原本地 CAS 与远端原件未删除或修改。
- **该备份永久保留，不会在清理结束后删除。** 恢复应在独立新库进行，不能直接覆盖日常库或自动启动其旧队列。

## 3. 六条强制保留会话的完整性

| 编号 | Run | Session | 根 Checkpoint 数 | Human/AI/Tool 消息 | 图版本 | 已核工件 |
|---|---|---|---:|---:|---:|---:|
| R1 | `83276b22-37a7-4091-b3f8-d99e90248f48` | `db7d1985-cca3-46f9-a0eb-d77e8570ad07` | 271 | 1/34/41 | 2 | 49 |
| R2 | `efac80a7-ea35-44e0-969a-22308e4aac23` | `010da396-75d1-427e-abbc-a1d02eec5845` | 264 | 1/33/56 | 5 | 101 |
| R3 | `7a449ccf-d58f-4cd7-9459-3b7be72c68b7` | `7e2a66a5-3dec-49c5-a05e-eb363beff916` | 424 | 1/53/64 | 4 | 107 |
| R4 | `be9a89df-84a9-4d66-956c-1a2810891399` | `84ade1ca-ed84-4692-9682-26965271fee9` | 214 | 1/27/32 | 3 | 38 |
| R5 | `21d0e597-dd82-41d6-97cf-33c320723671` | `c6931e0e-19ca-40bb-abb8-6539a6899f46` | 168 | 1/21/22 | 1 | 72 |
| R6 | `2cd8b75e-fe6e-4cc8-b379-07e6576dc222` | `977b1603-9e21-435f-8992-5db038280093` | 317 | 1/40/51 | 5 | 60 |

六个 Session 各自只有上表这一条 Run，状态均 completed；保留单位为整个 Session，所有命名空间 Checkpoint/blob/write 一并保留。
最新完整消息由原始 Checkpoint blob 解码核对；原始消息内容未公开复制。每条公开消息集合与图结构的 SHA256 已记录于私有清单。
427 个所属 Artifact 文件逐一核对 SHA256，缺失/不匹配均为 0。Operation、Job、Event、来源、模型调用/Token 和图回执均纳入整会话保留。
本轮没有改变历史结论、Flag 验证状态或候选/通关/平台判对口径。
恢复库的全部原始行及 blob 已与原库比对，因此六条会话的完整表记录也在恢复验证范围内。
**API/前端重新打开六条历史会话的验证留待清理获批、维护迁移后执行，本轮没有声称已完成正式切换。**

## 4. 保守保留共享依赖，避免悬空来源

共享/旧命名空间 Store 共 197 条，无法全部认定为某一待删会话独占，故全部原样保留。
其中真实来源引用涉及 **45 个额外 Session**。按“共享或归属不明保守保留”的要求，建议暂缓清理这些支持会话，连同其 Checkpoint/来源一起保留。
所以本次推荐清单是：**保留 6 个必保 Session + 45 个共享来源支持 Session = 51 个 Session；候选清理 4781 个 Session、4027 个 Run。**
这不等于已经达到“日常库仅剩六个 Session”的最终状态。若要进一步缩减，需先解决这些共享 Store 来源的可恢复引用/归档边界，不能直接删掉来源或改写共享记忆。
没有要求重新确定六条必保范围；这里列的是实际依赖引起的保守暂缓项，供本次清理清单审批。

支持会话 ID：

- `0208ae29-7cef-4098-9b12-a4dc99e91f08`
- `10a00ca0-3b65-48ef-b8d3-37432ad77620`
- `298bc7e1-d6b7-4c0c-8f39-a54f9c138648`
- `2d3e24d1-0004-4598-a3e4-0b2b6eede5ed`
- `2ec9a513-1d3b-465c-8bc4-c24feb8227ae`
- `35160182-39b9-44b9-aefb-da6c97ef5b1f`
- `3d618e5f-a05e-4cc6-8206-55c1669ae634`
- `4d0977c6-9c8c-41f7-9443-12ecdd9ed7c2`
- `540e1686-5709-4b2f-9b84-7deea01a30ac`
- `54c49d00-f0d8-42f3-b94c-c2d8f624105c`
- `5fda5322-3cfa-468b-baa8-c1fcfca79291`
- `637de80e-0f74-44ae-902e-848b77a77f74`
- `6e2cb695-0d41-4896-8646-2c0dcf94d822`
- `75c96256-5db8-4bec-b234-669b6cee0cec`
- `7694617a-4961-4b67-b6d3-c8fc58764fb4`
- `7e26e78b-f00f-4d0d-b024-c12cfc8407dd`
- `83c1b623-4ccc-4680-b738-314666f54c30`
- `93f0e5c2-cbf7-40d7-b4f0-f46722bd6a08`
- `96b81e56-1505-44f8-9179-86da558af8e9`
- `990f3097-30cb-4f78-b8bf-57e9079fa656`
- `992e425a-23bd-4857-aefc-a37ba3f65ef2`
- `9e5eecdf-f2a3-4e4e-b101-2e26eaa9e1d7`
- `aa403641-777f-4f50-9aa8-444ce7004b0a`
- `ae96a019-2572-4cb0-9fb4-bb6d6a9d0bff`
- `afa82fca-94d2-4f05-ad61-12af81b80712`
- `aff2eee5-7dd0-4470-b681-d2385a7855fa`
- `ba5dab66-2d80-4f4d-bd0d-320c906a3046`
- `bdbecc55-160a-4d2c-9ee1-fa81d09a97de`
- `c46c19bb-16c7-4251-aa82-1af1ccd37045`
- `c56fb38e-e932-4cf0-b1aa-a05a0de31134`
- `cfd96e2c-71a4-4ccf-b901-6370349b773d`
- `d22d917d-d09e-44c1-90ea-aa1e6f2ccb8f`
- `d54babd2-f794-4e4c-867e-1606e0a0214d`
- `d8e59bdc-dab7-4fe0-aa4a-9f7ed712aa9e`
- `d93ac39f-9baa-4926-9e3e-1ee63c01f665`
- `db7a0df3-07d6-4b52-b829-f6a782bb25f4`
- `e0145fb3-3187-4871-ac4d-7724cb31af12`
- `e1699390-a05b-4d44-9249-3a6cc15a5bab`
- `e2f5ea56-21e2-437a-96dd-65ed84acbf30`
- `e59e9bd6-3963-4796-8233-7427d2b67498`
- `e71a6192-f60f-4a60-94bb-ce82c48f7f97`
- `e9913fcd-2399-4971-a8c5-2e546f098aaa`
- `eef4b510-7494-436d-bf0c-ec06238aae15`
- `f2b9dff2-3d01-43e5-a671-f71ef2107853`
- `fdcec016-6711-4f4a-a758-22ea3a8a0fe5`

## 5. 逐表影响（尚未执行）

按照 Session → Run/Operation → Job/Artifact/附件/分析等归属计算；verification 等从依赖的 finding/source 推导归属。
不能判定专属归属的基础表、共享表或孤立记录保留。已读取实际外键定义，未来执行必须遵循依赖，不禁用外键。

| 表 | 当前总数 | 预览保留 | 候选删除 |
|---|---:|---:|---:|
| `app.alembic_version` | 1 | 1 | 0 |
| `app.artifact_links` | 0 | 0 | 0 |
| `app.artifact_provenance` | 88 | 0 | 88 |
| `app.artifacts` | 5289 | 994 | 4295 |
| `app.assets` | 248 | 15 | 233 |
| `app.attachment_analyses` | 0 | 0 | 0 |
| `app.attachments` | 1 | 0 | 1 |
| `app.checkpoint_heads` | 23 | 1 | 22 |
| `app.checkpoint_write_receipts` | 4972 | 5 | 4967 |
| `app.commands` | 776 | 12 | 764 |
| `app.coverage` | 93 | 14 | 79 |
| `app.coverage_profiles` | 8 | 0 | 8 |
| `app.domain_integrations` | 44 | 0 | 44 |
| `app.events` | 189222 | 4190 | 185032 |
| `app.execution_delegations` | 0 | 0 | 0 |
| `app.execution_delivery_batches` | 0 | 0 | 0 |
| `app.execution_event_cursors` | 1 | 1 | 0 |
| `app.execution_event_receipts` | 1385 | 621 | 764 |
| `app.execution_resources` | 244 | 87 | 157 |
| `app.execution_template_versions` | 0 | 0 | 0 |
| `app.execution_templates` | 0 | 0 | 0 |
| `app.execution_wait_sets` | 37 | 9 | 28 |
| `app.findings` | 577 | 3 | 574 |
| `app.identities` | 0 | 0 | 0 |
| `app.lead_weakness_links` | 8 | 0 | 8 |
| `app.leads` | 178 | 3 | 175 |
| `app.model_calls` | 1372 | 298 | 1074 |
| `app.observations` | 222 | 134 | 88 |
| `app.parameters` | 12 | 0 | 12 |
| `app.plan_contracts` | 79 | 5 | 74 |
| `app.price_catalog_versions` | 1 | 1 | 0 |
| `app.projects` | 4636 | 4636 | 0 |
| `app.report_versions` | 393 | 22 | 371 |
| `app.request_variants` | 0 | 0 | 0 |
| `app.runs` | 4080 | 53 | 4027 |
| `app.service_member_versions` | 10 | 0 | 10 |
| `app.session_graph_receipts` | 1082 | 516 | 566 |
| `app.session_graphs` | 24 | 6 | 18 |
| `app.sessions` | 4832 | 51 | 4781 |
| `app.skill_installations` | 4 | 4 | 0 |
| `app.skill_versions` | 4 | 4 | 0 |
| `app.spans` | 1586 | 112 | 1474 |
| `app.tool_jobs` | 2897 | 325 | 2572 |
| `app.tool_operations` | 3341 | 277 | 3064 |
| `app.verifications` | 253 | 0 | 253 |
| `agent_checkpoint.checkpoints` | 14338 | 5761 | 8577 |
| `agent_checkpoint.checkpoint_blobs` | 11141 | 5215 | 5926 |
| `agent_checkpoint.checkpoint_writes` | 34747 | 11257 | 23490 |
| `agent_memory.store` | 197 | 197 | 0 |

补充框架元数据（全部保留，不删除）：`agent_checkpoint.checkpoint_migrations` 10 行；`agent_memory.store_migrations` 4 行。

`agent_checkpoint` 只候选删除明确待清理 Session 对应的 thread_id；无 Session 对应关系的旧 thread 仍保留，不靠命名猜测删除。
有旧 Progress 节点历史的待清理 thread 共 62 个，不能为了清理而恢复这些节点。
共享 CAS 物理文件全部保留：本轮及本清单均不提议任何 CAS 文件删除。数据库 Artifact 元数据只在独占归属明确且无保留依赖时列入候选；相同 CAS 内容不因此删除。
项目、用户、配置、权限、价格/迁移、技能等基础数据不作整表清空。

候选行关联存储按表/索引占用比例粗估约 **268.6 MiB**，这不是 DELETE 后实际返还磁盘的保证。
DELETE 通常先形成可复用空间；不自动 VACUUM FULL、重建数据库或删除数据卷。备份与全部 CAS 不计为可释放空间。

## 6. 未来删除的安全边界与待核项

- 本轮只读事务 `REPEATABLE READ, READ ONLY`；预览脚本没有 apply/delete 入口。
- 精确候选 Session/Run/thread 和逐表主键清单位于 `data/tmp/v1-cleanup/preview.json`（受控备份也保存一份）。
- 获批后必须复核当前进程、租约、远端资源、候选身份及依赖是否仍与预览一致；有漂移立即停止。
- 当前保留 53 条 Run：46 completed、4 failed、1 cancelled、2 paused；没有 queued Run 或 uncertain Job 留在推荐保留会话中。
- 保留的 2 条 paused 支持 Run 没有待消费指令；7 条 queued command 属于其他已终态历史，不等于 queued Run，不擅自改写历史指令。
- 保留的 wait-set 均 satisfied，无保留 delegation/delivery batch；真正启动 Runner 前仍须重新验证候选扫描、恢复和事件唤醒均不会接管旧工作。
- 待清理 uncertain 的原始审计状态及远端 GET 结果先归档，不标成失败、不重发；获得批准后应使用离线维护和分批事务处理生命周期/删除，不能直接调用会自动执行的 Runner。
- 现有在线 delete_chat 会阻止 queued/未决 Job 删除，不能用无审查循环绕过；执行脚本需要按本清单复核/分批，并保留未决审计。
- 六条 CTF 的共享来源闭包已核对；额外支持会话用于共享 Store 的来源完整性。未知/共享对象不猜测归属。
- 实际清理 0、终止 Run 0、修改 Job 状态 0、重放执行 0、正式库迁移 0。

## 7. 审批与后续发布

**现在暂停不可逆删除，等待用户确认本清理清单。**
确认后才进入安全清理、清理前后六条基线对比、迁移、API-only/前端历史读取、Runner 启动条件验证和发布报告最终收敛。
当前不能宣布队列已清空或日常环境已切换。正式回归沿用本轮收尾版本已有 1019 passed / 3 skipped、前端 66 passed；此次仅做数据维护准备，未重复跑全量，更未运行真实 CTF/付费模型。
归档研究套件 90 失败和归档 Ruff 项作为独立历史兼容事项保留，不冒充全仓全绿。

最终保全校验：原有 experiments/reports 共 5434 个文件 SHA256 未变；日常 51 张表行内容指纹与备份前一致，.env 与受控备份一致。仅新增本轮两份报告。恢复演练容器已停止，长期备份保留。
