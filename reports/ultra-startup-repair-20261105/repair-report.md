# Ultra 启动故障修复

2026-11-05，北京时间。

## 原因与边界

最新 Run `e815ee5d-8f13-41d6-a029-e3b465238020` 在基础设施预检失败，业务库记录为 `ConnectError: All connection attempts failed`，模型调用数为 0。原启动器只管理 API 和 Runner，没有启动 Ultra Worker；现场 Worker 8795 端口未监听，Kali Executor 实测在线。Ultra 先连接 Worker，再启动 Executor，因此不能将此记录解读为靶场测试失败或模型能力问题。

截图的本机服务断连是另一条 UI 状态；排查期间 API 已可达，无法仅凭截图确定当时断连的持续时间和原因。

## 修复

- 原 `start-workbench.cmd` 双击入口保持。存在独立 Worker 配置时，启动器在 Runner 之前启动 Worker，完成鉴权健康检查与官方 A2A Card 校验；健康实例复用，其他服务及鉴权错误明确阻断。
- 共用原 Worker 配置装配，直接托管 Node 子进程，纳入退出清理和运行监测。Worker 环境仍只包含所需独立凭据，不继承主模型、业务库和 Executor 凭据。
- Windows 无监听端口可能返回 ConnectTimeout，现与 ConnectError 一样进入补启流程；Worker 进程启动失败时不会继续启动 Runner。
- 复用已有控制台前检查配置的 Worker，防止 API 在线却掩盖 Worker 缺失。
- 基础设施错误文案区分 Ultra Worker / A2A 和 Kali Executor，保留原错误码兼容性。
- 增加维护选项 `--no-recover`，仅本次维护使用；默认正常双击仍执行原有启动恢复逻辑。

## 部署与保留

原入口已实际启动并保留 API、Runner、真实配置的 Pi Worker。维护使用 `--no-browser --no-recover`，避免自动续跑旧任务；没有发起模型或靶场实验。原 API 因已有长连接在优雅退出时等待，随后停止旧 API，旧启动器完成 Runner 清理，再加载新版本。

API health、console、JS、CSS 均为 200，Worker 健康检查与官方 A2A Client 连接成功，原入口再次运行成功复用服务。Kali 身份为 kali-01，24 个安装 Python 文件哈希与本机一致，active_jobs=0，保留原 boot，不更新或重启 Kali。

维护前后 58 个 Run、56 个 Session、491 条 Main 模型调用、687 条 Operation、1920 条 Artifact 计数一致；Worker 模型调用仍为 75。三个 paused 和一个 recovering Run 的状态、owner、lease 保持，最新 Run 继续保留 failed 记录。未修改现用模型配置、凭据、旧 checkpoint 或测试数据；未 commit/push。证据见 before.json、after.json、executor.json 和启动日志。

## 验证

- 本机 `uv sync --frozen --all-packages --group dev` 通过。
- 前端使用 pnpm frozen lockfile 安装和构建通过；Worker npm ci 和构建通过。
- 最终启动专项测试 33 passed，覆盖缺配置、补启、复用、失败阻断、凭据不泄露、维护不续跑、身份错误以及 Windows 连接超时。
- 本轮修改文件 Ruff 通过；全仓 Ruff 检查发现 57 个已有问题，均位于 experiments 下，未改写历史实验。
- Pyright 0 errors，编码检查通过。
- 全量 unit/integration：1123 passed、3 skipped、54 warnings，耗时 495.58 秒。跳过两项 Windows 符号链接权限测试及一项未配置真实模型的测试。全量运行开始后补充的启动边界由上述最终专项覆盖，不将测试数量叠加。

没有验证真实模型自主效果或目标成功率。用户可在页面恢复连接后，自行选择继续本次失败任务。
