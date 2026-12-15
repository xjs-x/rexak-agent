# CTFy 实例上下文一致性修复与验收

2026-11-19。**第一个方向“Main 始终知道自己开启过哪些实例及其最新已知状态”的代码修复、定向验收和 VPS 部署均已完成。** 这里的“始终知道”指每次 Main 请求都从原操作台账重建有界的最新已知观察，不是实时平台订阅。未提交 Git，未调用真实模型、执行赛题、提交答案或创建/停止真实平台实例。

## 接手时已有实现

上一位 Agent 已保留全部脏工作树并完成以下主体修改；本轮没有重置、清理或重写其实现：

- `ctfy.py` 在成功创建、精确查询及失败回执的原操作中写入 `instance_observation`，新增只读 `ctfy_instance_inventory` 分页工具。
- `ctfy_inventory.py` 从原 `tool_operations` 合成只读视图，保留创建来源、确认时间、失败前 `last_confirmed`、同题不同 UUID 和扫描边界。
- `ctfy_cleanup.py` 在手动/后台关闭核对中写入 stopping、stopped、精确 REST 404 与查询失败观察。
- `working_context.py` 每轮将该视图送入现有 ContextBuilder；`context_builder.py` 无须修改。
- 新增官方 `create_agent` + Mock 模型的最终请求测试，覆盖压缩、同 Run 恢复及 PostgreSQL Checkpoint 重连。交接记录为 88 项定向测试通过；本轮首先独立复跑确认 **88 passed in 39.02s**。

## 本轮额外发现和修复

只做实例状态同步及 Main 上下文一致性范围内的局部修正：

1. **不可识别状态覆盖可信事实**：精确 HTTP 200 但 status 未识别/缺失曾被标为 verified，清除旧 ready。现统一归一为 unknown，并保留 `last_confirmed`。
2. **404 时间陈旧**：库存精确 REST 404 现同时更新 `observed_at/confirmed_at`，不会再被介于其间的旧 ready 覆盖。普通 MCP HTTP 404 仍不冒充精确实例 404。
3. **同观察时间的新旧倒置**：相同 `observed_at` 下增加台账 `updated_at + operation_id` 确定性次序，新 stopped 不再被旧 ready 覆盖。
4. **末页误报**：分页末页现在正确返回 `instances_omitted=0`、`next_offset=null`；仅扫描确实不完整或仍有后续项时保留 incomplete。
5. **翻页间更新丢事实**：历史页成员改用不可变 `created_at + operation_id`。最早创建、最近更新的库存快照在首页额外有界合并，其操作 ID 写入不透明游标并在后续页排除，既不丢最新快照也不重复伪造历史页。
6. **缺失题目归属放行同题创建**：精确响应省略 `challenge_id` 时保留已有可信归属；从未有可靠归属则标未核实并阻断 start，不再用 None 绕过同题防重。
7. **stopping 被中断后不再核对**：平台已 stopping、未发送 stop 的本地操作在取消/控制变化后仍保持 pending，`stop_dispatched` 不伪造为 true，后台可继续只读核对。
8. **迟到响应重开 closed**：关闭保存和后台核对均在短事务内锁当前行并保护 closed 终态；网络请求仍在事务外，迟到的 stopping/query_failed 不再覆盖 stopped/absent。

未实现自动关闭、容量自动回收、资源调度器、每题 Session，未修改 Main/Worker Prompt、Run 级关闭安全检查、Worker/A2A/Executor 架构或持续比赛模式。

## 最终验证

### 本地与 VPS

同一组命令在两端通过：

```text
tests/integration/test_ctfy_instance_context.py
tests/integration/test_ctfy_inventory.py
tests/integration/test_ctfy_cleanup.py
tests/integration/test_continuous_competition.py
tests/unit/test_ctfy_mcp.py
```

- Windows 本地：**95 passed in 38.55s**。
- VPS 随机隔离 PostgreSQL：**95 passed in 48.55s**，日志 `isolated-tests.txt`；随机测试库全部清理，无 `workbench_test_%` 残留。
- 相比交接基线新增 7 项回归，覆盖上述状态、时间、分页、同题防重及关闭异常/竞态；其余既有 CTFy 用例无回归。
- 最终 Main 请求测试确认：创建 UUID 立即可见、ready 更新、stopping 不视为释放、stopped/404 替代旧 ready、失败保留可信历史、空列表不覆盖精确查询、同题实例独立、普通/持续一致、压缩及 Checkpoint 恢复不丢事实，装配过程不增加平台 start/stop。
- 修改路径 Ruff 通过；全树 Pyright **0 errors / 0 warnings**；冻结依赖核对、前端 TypeScript 与构建、UTF-8 无 BOM 检查通过。前端只有既存大包体积提示。
- 原 `start-workbench.cmd --api-only --no-recover --no-browser --smoke-seconds 2` 通过；本次启动的本地服务已停止，PostgreSQL/Kali 保留。全仓 `git diff --check` 仅报告无关既存 `docs/implementation-status.md` 末尾空行，本轮未改该文件。

VPS 首次测试因生产 API 角色无 CREATEDB 而在建库前停止；随后仅在测试子进程内使用 Docker 已有 PostgreSQL 管理身份完成随机库验收，未提升生产角色权限或输出凭据。

## VPS 部署、哈希与健康

部署目录 `/opt/rexak-agent`。20:34 起只读检查及 20:45 冻结后复核均为：活动 Run、排队命令、Worker request、委派、控制端 Job/operation、活动资源、待关闭实例、Executor Job/终端 **0**。Executor 的 733 条 accepted 均关联已结算历史 Job/终端，关联活动资源为 0。

20:46:22 API/Runner 启动并于 20:46:37–39 健康；切换脚本末尾的 Windows 换行问题随后触发备份恢复，形成短暂的磁盘旧版/进程新版不一致。20:47:49 在再次确认无活动任务后重新对齐同一份已验证文件，未增加无谓重启。最终运行进程与磁盘版本一致。

| 文件 | 本地与 VPS SHA-256 |
|---|---|
| `src/agent_workbench/tools/ctfy.py` | `bde524db11d15054560607491fcc1bb8601d7fde1f2b79e9cf810b99771bb778` |
| `src/agent_workbench/tools/ctfy_inventory.py` | `e2196f24bb0b77053cd246fb6de814e35c88a6927132276a0a69be83a40dc4e5` |
| `src/agent_workbench/tools/ctfy_cleanup.py` | `110ae823fe0f5d2027abf1639ab88d5cf3311e559298f089e4e9513786fd09e2` |
| `src/agent_workbench/agent/middleware/working_context.py` | `f9e7f566fe8adbd0582ca1c7fd81d6beac0c523ddce6072bfc083791e2575e60` |
| `tests/integration/test_ctfy_instance_context.py` | `6b66a72f0069719e28694bff7dc3d77a27fdbed61d90fe96d4aeece5b78e5de8` |
| `tests/integration/test_ctfy_cleanup.py` | `b0834dc7eceb4292682d5520a35507ee8794cc48eb0267a128ca18b0857ddc24` |
| `tests/unit/test_ctfy_mcp.py` | `f1025a0ab9efc99b83b19b1b5e05fb8613dc61956f4c90d959086ee925cc20f5` |

- 最终 API PID **567839**、Runner PID **567838**；Worker 保持原 PID **328362**。API/Runner/Worker 均 active。
- API `/health`、数据库和 `/console/` 通过；运行中 WorkingContext 组件哈希为 `81a918ec0be32a36f2a70da7ce93a8409a77e668929569207f4d701cfa91b14e`。Worker 认证 A2A 握手通过。
- PostgreSQL 容器 healthy。VPS Kali 保持原进程，Executor `kali-docker-01`、协议 1、boot_id `38-446fd2e5ea18`、active_jobs=0、command_available=true；本机与 VPS 各 **27 个 Executor Python 文件**均与源码一致，未更新或重启 Executor。
- 本机 Kali 另行验收通过，身份 `kali-docker-01`、boot_id `38-4f6a924be446`、command_available=true。其台账仍有 2026-11-12/18 的历史 unknown 记录，本轮未取消、重放或修改。

### 生产保全

部署前后以下指纹完全一致：Run 状态/config、Worker request、委派、全部工具操作与 Job、Artifact 元数据、Checkpoint 身份、CTFy 实例操作及 Executor jobs/terminals/operations。

- Run **9**，指纹 `c102078b358c37a9cd8ba081c0420db9cb6e459c4426c887ad913e09875f6b43`。
- Artifact **3439**，元数据指纹 `b4da10778710fb8b0017c86e471e853dcd1ff3c5725e35b81c99a0f2f205ac7a`。
- Checkpoint **4540**，身份指纹 `3c99844c527eeecdb4581a8692d7d4ec3b28e7094ef038f5e95f40bdb5f9ef3a`。
- CTFy 实例操作 **58**，指纹 `40c7471fcb087dc2eba438901043b46cdbf85dd8044ea4b00f0649dd3fc86da6`。

Artifact 核对的是数据库身份/哈希/relative_key/byte_size，Checkpoint 核对的是身份、数量和关联关系；未声称对所有工件正文和 checkpoint blob 做逐字节备份。最终活动计数仍为空，未迁移生产库或改变历史 Run 终态。

证据目录：`/var/lib/rexak-workbench/validation/tpctf-context-20261119T2041/`，含 `backup/`、`new/`、`deployed.json`、`activity-*.json`、`preservation-*.json`、`service-health.json`、`isolated-tests.txt`。

## 明确限制

- 这是有界的“最新已知观察”修复，不证明实例此刻仍处于旧 ready；需要实时确认时仍须现有精确查询。无可识别 UUID 的异常创建无法凭空恢复，平台列表缺失的未知实例也无法凭空发现。
- 台账扫描、平台列表和 Main 展示均有界；超出窗口必须依据 incomplete、offset 和历史游标继续读取，历史页不能当成当前全量快照。
- 关闭幂等、父/子操作分工和 Run 级安全检查沿用既有设计；本修复不承诺跨 Run 自动回收、实时订阅或解除所有容量阻塞。真实平台与真实模型效果仍由后续授权测试验证。
