# Mission 第一阶段实施与验收记录

日期：2026-11-25  
范围：长期 Mission 独立于单次 Main Run；Main 休眠、Worker 持续执行、持久事件唤醒、主动回顾、重启恢复、显式完成和用户取消。

## 已交付

- 新增 `MissionRow`、`MissionEventRow` 与增量迁移 `c2f4a91b7d10`；Run/Delegation 使用可空 Mission 归属，历史数据不回填。
- 新增 Mission 领域服务、Main `set_mission_state` 工具和 `POST /api/missions/{mission_id}/control`。
- Main 自然 END 只结束当前 Run；开放 Mission 可休眠，存活 Worker 不因父 Run completed 被取消。
- Worker 发现/终态、主动回顾、无工作和用户恢复使用持久事件；并发唤醒受 Session 锁与活动 Run 唯一索引约束。
- 事件经稳定消息 ID 和 `mission_delivery_ids` 进入 LangGraph Checkpoint；Runner 只根据已提交 Checkpoint 确认交付。
- Mission 使用固定执行锚点和长期执行控制代次；旧空 Mission 路径继续使用原 Run fence。
- 同 Mission 后续 Main Run 可读取历史 Worker；完成、暂停、取消和停止意图使旧 Worker 授权失效。
- 无活动 Main Run 时，Mission 控制不改写旧 Run 状态；Worker/Executor 双侧确认后完成结算。
- 相同无工作状态只登记一次 `no_work`；新证据可改变空闲签名。未实现第二阶段任务市场。

架构决策见 `docs/decisions/0030-mission-lifecycle-stage1.md`。

## 自动化证据

### Mission 定向与真实本地 Worker

`tests/integration/test_mission_lifecycle.py` 共 11 条，覆盖：

- A：Main 休眠不取消 Worker，长期代次变化会拒绝旧授权；
- B：重要发现持久化、后续 Main Run 唤醒及原始 Delegation/Context 来源读取；
- C：8 路并发事件调度只创建一个后续 Main Run，事件不丢失；
- D：进程恢复保留 Worker、A2A Task 和固定 Operation；图提交前稳定重放，图提交后由 Runner 补交付回执，不重复外部操作；
- E：Main 显式 complete 经真实自然 END 解析和最终回复归档进入完成及 Worker 停止结算；
- F：用户取消休眠 Mission，保留历史 Run/Worker 记录；
- G：无工作只给予一次回顾机会，不无限唤醒；
- 额外覆盖：无活动 Run 的暂停/恢复、公开 HTTP 控制与 Idempotency-Key、普通模式 Mission 控制、主动回顾到期去重；
- 真实本地 Node/A2A Worker 在 Main 已 completed/sleeping 后完成，结果 Artifact ID 进入 Mission 事件并唤醒新 Run。

最终定向组合命令真实结果为 `19 passed`；Mission 文件的 11 条也全部包含在最终全套回归的通过项中。这些测试使用随机隔离 PostgreSQL 和临时 Artifact 根目录。真实进程范围是本地 Node/A2A Worker 与控制端领域/Runner 链路，不是外部模型效果或真实靶场实验。

### 全套回归

最终命令：

```powershell
$env:PATH = 'C:\Program Files\Git\cmd;' + $env:PATH
uv run pytest tests/unit tests/integration -q
```

真实结果：`1367 passed, 1 failed, 6 skipped, 52 warnings in 788.64s`。

唯一失败：

- `tests/integration/test_model_catalog_settings.py::test_model_settings_browser`
- Playwright 等待精确按钮名“模型设置”超时；Mission 改动未修改该按钮或模型设置流程。本项保持未通过，未为追求全绿而改写无关 UI/断言。

跳过项包括缺少可选 `tsec_benchmark`、Windows 符号链接权限、显式 Kali 验收、未配置真实模型 Key 和专用 Docker Executor 条件测试。跳过不计为通过。

回归过程中实际修复了 Mission 引入的旧 Toolbox fence 兼容、普通 Run 取消误映射暂停、显式完成归档、旧 schema 诊断导出、普通模式 Mission 控制和共享库测试隔离问题。

### 静态、编码与前端

- `uv sync --frozen --all-packages --group dev`：通过，111 个包已同步。
- `uv run ruff check src tests migrations`：通过。
- `uv run pyright`：`0 errors, 0 warnings, 0 informations`。
- `uv run python scripts/check_encoding.py`：通过；新增文档后再次执行。
- Web TypeScript、Vite 构建：通过；Vitest `73 passed`。
- Worker TypeScript 构建：通过。

仓库级 `uv run ruff check .` 也实际执行过，但当前工作树包含本任务之外的第三方/实验目录，产生大量既存 Ruff/F401 等问题；因此仅把上述项目源码、测试和迁移范围记为通过，不把全目录 Ruff 记为成功。

## 开发库升级与旧数据保留

升级前已完成备份：

`C:\xjs\rexak-agent\backups\20261125T151920305933Z`

- PostgreSQL dump 成功，Artifact 目录复制成功。
- `workbench verify-backup` 真实通过，校验 `31235` 个文件。
- 开发库从 `ab71c0d28e44` 增量升级到 `c2f4a91b7d10`，没有清空或重建数据库。

升级前后记录数一致：

| 记录 | 升级前 | 升级后 |
| --- | ---: | ---: |
| Session | 201 | 201 |
| Run | 232 | 232 |
| Artifact | 14711 | 14711 |
| ToolOperation | 5456 | 5456 |
| AgentDelegation | 36 | 36 |

抽样旧 Run 的目标“你好”和 completed 状态保持不变，`mission_id=NULL`；全库历史 Run 没有猜测性 Mission 回填。诊断导出可读取该 Run。

同一 Run 的 Checkpoint ID 升级前后均为 `1f1e8770-d5ae-6f79-8008-2e72658ed25c`，channel values 可读。抽样 Artifact `70970c4f-1ca7-5e32-822c-6b6736989a30` 的 SHA-256 和内容验证保持一致。

## 原桌面与 Executor 验收

- 原 `start-workbench.cmd --check-only --no-browser` 真实通过：数据库、SSH、Executor 检查通过。
- 原入口以 `--no-recover --no-browser` 启动新 API、Runner 和 Ultra Worker；OpenAPI 已包含 `/api/missions/{mission_id}/control`，`/health` 数据库检查正常。
- 本次新 API/Runner 进程已核对；没有沿用旧 Runner 冒充代码已加载。
- Docker Executor 身份 `kali-docker-01`、协议 1、命令与浏览器能力正常；本机与已安装 Executor 的全部 Python 源文件哈希一致，因此未同步、未重启 Executor。
- 验收时有 1 个既存 Executor 活动 Job，予以保留。开发库仍有 25 个 paused Run 和 4 个 recovering Run；使用 `--no-recover` 后旧状态计数未变，没有自动重放历史未知操作。
- 启动工具链需要本机 PATH 包含 Windows PowerShell、Docker、Git 和 Node；本次缺失 PATH 导致的 `FileNotFoundError` 已通过补齐启动环境解决，未修改项目凭据或安全边界。

## 明确未完成 / 非目标

- 全套回归仍有上述 1 个模型设置浏览器失败，不能宣称全绿。
- 没有发起真实模型效果实验、真实靶场流量或赛事 VPS 操作。
- 没有自动提交或推送 Git，没有 reset/clean 用户工作树。
- 第二阶段任务市场、价值排序、递归 Worker 和共享知识图谱未实现。
