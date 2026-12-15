# 取消操作投影漏结算导致最终回答后卡住

日期：2026-11-10。

## 现场证据

Run 93765372-f5eb-4300-ba59-247dc18fb4a5 已有已提交的最终回答工件，8 个执行资源全部 exited；唯一未结算行是 cancel_job 操作 11477874-4195-48db-a994-1b3b782ff8a6，accepted 且无 Job。对应已提交 checkpoint 的 ToolMessage 包含同一 operation_id 的 cancel_resource succeeded 回执和 process_confirmed_exited=true。不能把此情况误说成原请求仍在运行。

执行端 GET 原取消操作为 404：该无额外效果的取消回执未形成独立可查询记录。404 未作为未执行证据；本次恢复依据已提交 ToolMessage 的真实取消回执，而非模型结论、截图或用户确认。

## 根因及修复

execution_dispatch.dispatch_operation 成功返回时没有统一保存操作终态。命令调用者自己做投影，但 cancel_job 和终端控制调用者没有结算无 Job 的控制操作；资源轮询也无法更新这些孤立操作。Runner 完成门看到 accepted/no-job，于是把已提交 END 的运行变成 recovering。

共享派发层现在按匹配原 operation_id 的实际回执写入操作状态，覆盖取消及终端控制调用者，传输失联记 unknown。最终 END 检查增加旧记录修复：只读取真实 ToolMessage；严格绑定同一 Run、ToolCall、operation_id、cancel_job、成功且确认停止的 cancel_resource/terminal_close 回执。模型文本、不同操作、未知回执不得结算。未知执行仍保持核对门，不自动重放。

## 当前测评恢复

从本 Run 的已提交 checkpoint 恢复唯一漏写的控制投影，通过原恢复排队/Runner END 完成路径收尾。Run completed/model_finished、lease=None；修复期间新增模型调用为 0。原评测适配器随后提交已有最终回答，生成 f1-01-20261110T025358Z.json：completed、settled=true、平台进度1/1、靶场已关闭。没有新解题或打印答案。

## 验证

执行工具、自然完成边界和后台唤醒最终专项 47 passed；含正确取消回执完成、unknown 不完成、错 operation 不完成及模型伪造文本不结算。修改源码类型检查0错误，Ruff和编码通过，前端/Worker构建通过。原桌面入口复用现有控制台，Kali 27 文件哈希及实际实例一致，active_jobs=0；本次执行端源码未变，保留现有进程。完整回归已经定位两项非本次链路失败：test_business_schema_version_rejects_older_and_future_revisions 的旧迁移版本断言（e05b731f4d69 与当前 f2d91a4c8b77 不符）；test_bundle_includes_continuations_but_not_other_session 的 export-run CLI 子进程30秒超时。两项均已单独复现，未修改无关迁移/导出逻辑。完整回归最终1224 passed、2 failed、4 skipped、46 warnings（460.47秒），不能宣称全量通过；运行期间后补回执身份异常的防误判由最终47项专项覆盖，数量不累加。
