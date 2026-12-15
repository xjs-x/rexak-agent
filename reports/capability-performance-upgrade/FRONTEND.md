# 会话归档界面

本轮调整现有成果页。记录清单和报告都是会话级别，可能包含此前任务。视图顶部直接说明范围。尚有下一页时显示“已载入”，读完才显示“共”。列表沿用原有验证判断，显示修订号，无法刷新时撤下当前状态标记，保留上次可读内容并提供重试入口。

报告按版本倒序排列，保留生成时间、预览、下载和历史标识。清单读取失败时只标“上次读取”。证据与文件仍沿用原始引用，最新完成版本的详情暂不可用时显示来源不完整。版本顺序不代表决策因果。

## 阅读示例

|尺寸|清单|报告|
|---|---|---|
|1280 × 820|[原版](evidence/before-1280.png) · [修复后](evidence/after-1280.png)|[原版](evidence/before-versions-1280.png) · [修复后](evidence/after-versions-1280.png)|
|390 × 820|[原版](evidence/before-390.png) · [修复后](evidence/after-390.png)|[原版](evidence/before-versions-390.png) · [修复后](evidence/after-versions-390.png)|

![桌面会话归档示例](evidence/after-1280.png)

![窄屏报告版本示例](evidence/after-versions-390.png)

截图均为离线示例，内容为虚构的会议记录。截图只显示当前视口，末条和页边界以 [DOM 读数](evidence/after.json) 为准。检查覆盖两个视口、版本页指定容器的水平溢出和浏览器脚本异常。未验证真实设备触控、完整桌面应用、报告下载、真实文件预览或用户查找资料耗时。

## 文件索引

|位置|变更|
|---|---|
|[routes.py](../../src/agent_workbench/api/routes.py) 的 `session_snapshot`|为既有记录投影补充 `revision`，直接使用原行值，不改库|
|[client.ts](../../web/src/api/client.ts) 的 `FindingItem`|可选修订号，旧快照仍可读|
|[TaskResults.tsx](../../web/src/pages/TaskResults.tsx) 的 `useResultPages` 与成果页|保留页边界，按需复核，整组更新，区分旧状态和当前状态|
|[taskReads.ts](../../web/src/pages/taskReads.ts) 的 `useTaskResources`|一次读取周期中复用同一已完成版本的文件引用|
|[results.css](../../web/src/pages/results.css)|清单计数、修订标记、焦点样式和报告版本线|
|[archiveRefresh.test.tsx](../../web/src/pages/archiveRefresh.test.tsx)|七条回归测试|

未新增多智能体协作界面或因果判断。归档页面没有改变任何执行、验证、报告生成或权限逻辑。
