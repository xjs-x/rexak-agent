# 归档展示基线

项目当前工作树与 [上轮总报告](../next-generation-architecture-review/FINAL.md) 属同一 HEAD。网页源文件以本轮写入前内容为基准。引用上轮审查中的[实测方法](../next-generation-architecture-review/10-EXPERIMENTS.md)和[分页问题](../next-generation-architecture-review/08-FRONTEND-UX-REVIEW.md)。历史的[运行时修复](../architecture-p1-fixes/FINAL.md)、[成果链路](../src-finding-pipeline/FINAL.md)及[前端验收](../frontend-product-upgrade/FINAL.md)仅用于辨认原有行为。

## 可重复失败

在本地 Chromium 用真实 TaskResults、useTaskResources 和合成数组，第一页 100 条，第二页 1 条。开始时第 101 条具有确认标记。数组前面增加一条，末条改为候选并取消关联的验证 ID，等待 8 秒刷新，再等一次稳定刷新。

旧版首页与历史数组按 ID 拼接。新增条目进入首页后，原 r99 离开首页，缓存尾页仍只有 r100，页面错误显示 101 条。r100 继续标记为已验证。第二次刷新仍然没有修正。报告详情同期被读取 3 次。

[前测数据](evidence/before.json) · [旧窄屏](evidence/before-390.png) · [旧版本页](evidence/before-versions-1280.png)

## 基线限制

模拟接口直接返回合法的列表结构，未向产品数据库写入或撤回任何真实验证。浏览器测量只说明页面能够或不能正确反映输入变化。前测使用修改前工作树，保留原始日志与 JSON，不提供覆盖式回退脚本。前后未换模型、未发生计费，也没有完成需要真实模型的同预算试验。
