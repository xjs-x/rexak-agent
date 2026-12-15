# 当前工程架构

2026-11-23：新任务统一 Ultra。Main 使用官方 LangChain create_agent / LangGraph，按需经 A2A 委派独立 Pi Worker；Main 与 Worker 的目标操作均由 Kali Executor 执行。历史 Standard 和已退役平台运行保留读取，不能恢复旧平台行为。

## 执行与权威归属

Web → FastAPI → 持久化 Command → 独立 Runner → Main。API 不承载模型循环，页面断开不会终止运行。Runner 取得租约、generation 与 control_version，按片段驱动官方图；工具派发和终态提交再次检查围栏。

Main 通过 delegate_task 创建局部委派。Pi 使用原生 Agent 循环，report_finding 即时回传重要候选发现，完成结果经身份与来源校验存工件。Worker 使用固定控制端回调访问 Kali，不持有 Executor 或主库凭据，不创建下级 Worker。

LangGraph Checkpoint 是消息、工作摘要、计划/焦点和执行图状态的权威；业务表保存 Run、Command、Operation、委派和领域记录；Executor SQLite Ledger 保存真实执行状态。不得将控制端投影或模型结论当作另一份执行台账。

ToolDispatch、OperationRegistry 与 execution/v1 保持稳定操作身份、参数摘要和控制围栏。unknown 先对账，不自动重做副作用；无 Job 的未决控制面操作同样阻断所属 Run。Job/资源核对在后台进行，慢查询不占据其他 Session 的接纳流程。

## 上下文、图与文件

WorkingContext 只读汇集原领域记录、附件目录和执行环境。ContextBuilder 按实际模型绑定组织发送视图；固定系统提示与动态 host_context_update 分开，原 ToolMessage 不因每轮状态刷新而改写。Main 有来源可追溯的摘要链，Decision Memory 只召回同 Session 历史证据，收益仍需真实对照验证。

双图唯一文档真源为 app.session_graphs.document。Main 可 get_graph/update_graph；Main 与 Pi 共用 graph_overview、graph_query、read_shared_graph，Pi 只读。revision、page_id、来源与权限检查不能替代独立语义验证。

ArtifactStore 保存原字节和长正文，数据库记录归属、哈希、可读性及来源。普通附件通过材料化/input-files 交付 Main 或 Worker 的 Kali 目录；二进制静态分析与样本执行分开。历史外部附件保持原 source，不改写为用户上传。

## 模型、完成与恢复

前端模型设置是 Main/Worker 共用配置来源；Worker 从可信回环通道取得父 Run 模型绑定和 Key，密钥不进入 A2A Task、日志、工件或 Kali。传输重连和响应质量恢复是不同层；524/Retry-After、逐物理尝试计费、取消优先和用量未知语义保留。

普通 Run 在官方自然 END 后归档回答并核对未决工具、Job、等待集合和有限资源。完成不等于目标达成或 Flag 判对。新图不启用旧 FinishGate/Coverage/专用 Verification，旧节点仅用于 checkpoint 兼容。响应恢复耗尽仍保留 checkpoint 并报告失败，不引入另一套循环或任务总时间/费用硬限额。

## 部署边界

Windows 原 start-workbench.cmd → Python 启动器 → 本地 PostgreSQL、Docker Kali、API、Runner、Pi Worker。普通任务无需赛事平台、MCP、赛事网络或临时服务器。trusted shell 是可信执行授权，不是操作系统网络沙箱。

deploy/linux 保留通用 Compose、systemd、凭据初始化和合成存储验证模板，数据卷必须显式指定。模板存在不表示本轮已在 Linux 启动或验收。实际清理、备份缺口与测试结果见 [实施报告](../reports/tpctf-post-competition-cleanup-implementation.md)，清理前架构审计仅作历史快照。
