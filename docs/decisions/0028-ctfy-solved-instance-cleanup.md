# 0028：CTFy 整题完成后的实例关闭与 524 恢复

2026-11-19，依据用户要求解决模型超时导致的收尾失败，并在答完题后自动关闭当前靶场。继承 0015、0024、0026；不改变官方 create_agent 主循环和自然 END 判定。

- Python 公共模型调用层把 HTTP 524 作为可恢复传输故障，至少等待 120 秒，尊重 HTTP Retry-After 以及结构化响应中的数字 retry_after。每次请求独立记账，同一逻辑模型调用保留 logical_call_id，失败用量保持 unknown；取消、控制版本变化、明确供应商拒绝仍优先，不重跑图或工具。JS/Pi 独立传输不属于此次修改范围。
- submit_answer 的真实平台回执只有在 correct=true、challenge_fully_solved=true，且请求 instance_id 是有效 UUID 时才触发自动关闭。不根据模型文本、Flag 格式或单个小问的正确性关闭实例。没有整题完成标记时保持开放，由 Main 继续核对题目状态。
- 提交回执和最小完成元数据先保存在原 ToolOperation.result_snapshot；随后关闭使用派生自原提交 operation_id 的稳定 ToolCall 身份，通过既有 OperationRegistry 持久化。重放提交工具只读取原回执，不再次提交答案；关闭亦不盲目重放。
- 关闭前查询同一个实例的实际 REST 状态；404 或 stopped 才确认已回收，stopping/202 不等于完成。仅调用 stop_instance 指定的同一 UUID，不扫描或批量关闭队伍实例。其他非终态 Run 的已登记实例引用会阻止自动关闭。
- stop_instance 请求只发送一次。结果未知时保留 unknown，后续通过同实例 GET 查询核对，不把结果不明当作失败或允许重新发送。准备完的操作在发送前即遇进程崩溃，也可能进入保守的待核对状态；不宣称任意网络故障下必然回收。
- 即时查询有单次边界；已发送关闭但尚未确认的记录由 Runner 既有后台巡检继续只读核对，即使父 Run 的模型调用失败或完成也不依赖新的模型请求。定向 Runner 只处理指定 Run，Session owner/未删除过滤保持。后台仅更新原关闭操作的状态回执，不新增任务状态表或模型循环。
- 历史失败 Run 和已提交回执保留，不为显示绿色而将模型故障改写成自然完成。清理成功、答案正确与 Run 是否正常 END 分别记录。已有旧提交不会被全局扫描后批量关闭；历史补核对仅按用户指定 Run/实例进行。

专项验证与部署证据见 reports/tpctf-vps-migration/preliminary/cleanup-repair-20261119.md。
