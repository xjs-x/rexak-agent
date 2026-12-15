# 模型自动重连与评测定向等待收尾

日期：2026-11-10。

## 本次新增

- 公共 Python 模型调用层自动处理 APIConnectionError（含 SDK 连接/读取超时）、ModelRequestTimeout，以及 HTTP 408/429/500/502/503/504。每次尝试使用独立 model_call_id 和递增 retry_index，同一逻辑决策保留 logical_call_id；没有自动重跑图或工具。默认启用 WORKBENCH_MODEL_AUTO_RECONNECT，退避初值2秒、最大30秒（带抖动），尊重 Retry-After；没有整个任务重试次数/总时长硬上限。单次请求时间保护保留。暂停/取消/控制版本/租约变化每次请求前及等待期间检查；旧请求的未知用量不记为0，错误链只记录类型，不记录请求正文或凭据。
- SDK 隐藏重试仍关闭。主 Agent、压缩等使用公共 Python invoke_attempt 的调用可使用重连；JS/Pi Worker 的独立模型传输未改，不能宣称全项目所有语言调用均已覆盖。格式损坏/重复标签、认证失败、明确拒绝、数据库故障不是本次网络重连对象。
- 评测专用 Runner 在关闭全局 execution_cycle 时仍运行 targeted_execution_cycle：仅刷新本 Run 的资源和 open/satisfied 等待集合，判定 any/all 后唤醒。只读扫描远端事件时仅落库当前 Run 相关资源/操作事件，独立 targeted:{run_id} 游标，不推进全局游标，不驱动历史任务。每轮事件拉取有界，积压由后续轮次继续。
- 模型最终 END 已保存且派发方向无需重新核实时，任务完成唤醒只重新排队，不再注入一条工具完成 MESSAGE 强迫新模型决策。原 Runner 仍验证真实 checkpoint END、新输入、控制版本、未决工作后才能完成；存在 flag 文本本身不构成结束证据。
- 等待事件按 occurred_at 而非 received_at 与等待集合创建时间比较，避免延迟拉回的旧事件误满足新等待。
- 重新进入 running 时清理旧 stop_reason，网页增加“自动等待重连”状态，避免已恢复仍沿用旧错误原因。

## 复核的既有修复（本轮未重写）

已结束的 HTTP unknown 仍保留送达未知但不伪装成执行仍存活；取消/终端控制回执在共享派发层写状态；旧取消投影只依据同 Run/ToolCall/operation_id 的真实已提交回执恢复；shell_open 与终端资源存活分离。工具 unknown 未完成、未满足等待条件、错误派发版本仍不能直接判完成或重放。

## 验证

最终专项70 passed：连接/超时/429/503恢复、多次重试同逻辑身份且用量未知、401/403/400不重试、显式供应商内容拒绝不因503而重试、取消重试、官方 create_agent 连续4次连接失败后工具仅执行1次、当前Run等待核对顺序、资源/事件/游标历史隔离、最终回复复用、旧事件不唤醒新等待，以及现有响应质量、等待any/all、后台作业唤醒。

完整 unit/integration 1243 passed、2 failed、4 skipped、46 warnings（464.16秒）。两项失败与上轮一致：数据库版本测试仍写旧revision；export-run CLI测试30秒超时。完整开始后补充旧事件时间判定、显式拒绝保护及测试桩类型修正，由最终专项70项覆盖，不重复全量、数量不累加。

本轮修改源码和新增测试定向类型检查0错误，定向Ruff、UTF-8无BOM检查通过。全仓类型检查仍有9项既有测试类型问题；全仓Ruff有357项问题（含既有未跟踪实验材料），不能称全仓静态检查通过。uv sync --frozen --all-packages --group dev --extra benchmark、前端及Worker构建通过。

## 运行与部署边界

维护前业务库无running/queued/waiting_tool/cancelling任务，也无非终态Worker委托，执行端active_jobs=0。控制台经旧启动器的正常停止处理链关闭，再从原start-workbench.cmd以API-only启动，数据库、SSH、Executor、Ultra Worker/A2A就绪；没有启动普通Runner恢复旧任务。Kali27个安装文件哈希、boot身份和协议一致，本次执行端未变，保留进程。维护前后.env哈希与14个历史非终态Run（11 paused、3 recovering）的快照摘要一致。密钥、工件、checkpoint和历史评测记录保留。

本次未发起真实靶场、未调用真实模型，也没有恢复历史Run。确定性替身和数据库回归不构成真实供应商断线效果实验。后续新启动的Runner使用新版代码；不热替换既有Python进程内正在运行的调用。

私有证据：.workbench/tsecbench/auto-reconnect-before-20261110.json、auto-reconnect-after-20261110.json、auto-reconnect-desktop-start.log、auto-reconnect-regression-20261110.log。
