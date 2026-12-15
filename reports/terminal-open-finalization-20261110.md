# shell_open 操作与终端资源生命周期混淆修复

RUN-2d150f9b-ad50-4bd5-8925-5137e3da22f8 的最终回答已提交，有限执行资源均 exited；唯一未结算行是 shell_open e367a495-195d-4928-abb2-69effac7e8c1，无 Job、status=running。真实 ToolMessage 返回成功，terminal_open 回执 accepted、终端进程 running、交互 available。资源投影将终端进程状态持续投射给“打开终端”操作，令最终 END 被 no-job running 门阻塞。上次取消漏写修复没有覆盖该分支。

修复 persistence.execution_projection.sync_resource_operation：终端资源与 shell_open 明确区分；已同步的 running/exited/closed 终端证明打开操作完成，后续关闭、退出码不改写历史打开结果。starting/unknown 不据此成功。有限 command/script 生命周期规则保留。Runner 最终 END 前按同一资源投影规则修复旧打开操作，不关闭仍可使用的终端、不重放工具、不根据模型文本认定成功。

原 Run 经原恢复排队及 END 路径 completed/model_finished、lease=None，修复期间新模型调用0。执行端只读核对时该终端实际已 exited。原适配器随后提交既有候选，f2-08-20261110T044347Z.json 显示候选1个，平台 correct=false、duplicate=false、无提交错误、0/1，settled=true，容器已关闭。因此模型报告的候选不等于平台正确答案；本次没有重做题目或改动候选。

自然完成/执行工具/后台唤醒专项51 passed，覆盖运行中/已关闭终端打开操作完成、starting/unknown 仍阻塞；修改源码类型、Ruff及编码通过。未重复完整回归；上轮完整回归1224通过、2失败、4跳过仍作为上轮证据。前端/Worker未改，沿用上轮构建。原桌面入口复用现有控制台；Kali27文件与实际实例身份一致，执行端源码未变，保留进程。历史14个非终态任务快照和.env哈希与本轮前一致。私有验收记录位于 .workbench/tsecbench/terminal-open-acceptance-20261110.json。
