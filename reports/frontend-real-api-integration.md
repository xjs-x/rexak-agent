# Rexak Agent 前端真实 API 接入报告

- 日期：2026-10-26
- 范围：`web/` 控制台前端；只读 API 投影与执行端错误映射
- 设计基准：`C:\Users\HP\AppData\Local\Temp\rexak-ui-mockup\index.html`（静态效果图）

## 1. 静态页面如何迁移到现有 React 工程

没有新增第二套前端，也没有 iframe。静态页的布局、字体、间距、配色、卡片、抽屉和交互被拆成现有 Vite + React + TypeScript 工程中的组件：

- `web/src/console.css`：从静态页迁移的视觉系统，并在末尾补充真实运行所需的菜单、弹层、空状态、错误态和 Markdown 样式。
- `web/src/console/Icon.tsx`：静态页的 SVG 图标 sprite，改为 React 组件；只渲染项目自带图形。
- `web/src/console/labels.ts`：真实状态枚举、工具名、弱点/线索/计划文案、时间和摘要格式化。**不再包含静态页里的 `PLAN_STEPS`、`OPS`、`TRANSCRIPT` 等演示常量。**
- `web/src/console/useWorkbench.ts`：项目/会话、快照、对话、SSE、工具、计划、弱点、线索、用量、控制动作的统一数据层。
- `web/src/console/Sidebar.tsx`、`ChatView.tsx`、`Workbench.tsx`、`TaskDrawer.tsx`、`Dialogs.tsx`、`Markdown.tsx`：按静态页结构拆分的视图组件。
- `web/src/App.tsx`：只负责页面级路由（对话 / 运行台）、抽屉、搜索、弹层和动作编排。
- `web/src/main.tsx`：在 `style.css` 之后加载 `console.css`，让新视觉覆盖旧控制台样式，同时保留抽屉里复用的旧组件样式。

静态页里的 `PROJECTS / SESSIONS / RECENT / TRANSCRIPT / GENERIC / PLAN_STEPS / OPS / RUNLINE` 已全部移除；页面只展示接口返回的数据。唯一保留的“演示”是未实现能力的明确禁用文案（附件上传、技能注入、项目重命名/删除）。

## 2. UI 模块与真实 API 的对应关系

| UI 模块 | 真实接口 / 事件 |
| --- | --- |
| 项目列表 | `GET /api/projects` |
| 项目下会话 | `GET /api/projects/{project_id}/sessions?limit=100&offset=0`（新增只读字段 `latest_run_status`） |
| 新建项目 | `POST /api/projects` |
| 新建会话 + 首个 run | `POST /api/projects/{project_id}/sessions` |
| 删除会话 | `DELETE /api/sessions/{session_id}`（409 时读取 `active_resources`，支持 `terminate_resources=true`） |
| 会话快照 / 运行列表 | `GET /api/sessions/{session_id}/snapshot` |
| 历史消息 | `GET /api/sessions/{session_id}/conversation?limit=30` 与 `.../conversation/{source}/{id}/text` |
| 实时事件 | `GET /api/sessions/{session_id}/events?after={seq}`（SSE，按 `session_seq` 去重续读） |
| 工具操作摘要 | `GET /api/sessions/{session_id}/tool-activity?limit=50&offset=` |
| 工具操作详情 | `GET /api/sessions/{session_id}/tool-activity/{run_id}/{tool_call_id}` |
| 当前计划 | `GET /api/sessions/{session_id}/plan` |
| 弱点 | `GET /api/sessions/{session_id}/weaknesses`、`.../weaknesses/{id}`、`.../findings` |
| 线索 | `GET /api/sessions/{session_id}/leads` |
| 覆盖 | `snapshot.coverage` |
| 用量 | `GET /api/sessions/{session_id}/usage` |
| 模型调用 | `GET /api/sessions/{session_id}/model-calls` |
| 工具操作台账 | `GET /api/sessions/{session_id}/operations` |
| 耗时诊断 | `GET /api/sessions/{session_id}/spans` |
| 后台任务 | `GET /api/sessions/{session_id}/jobs` |
| 执行资源 | `GET /api/sessions/{session_id}/execution/resources`、`.../{resource_id}/output`、`.../close`、`.../terminate-all`、值班接口 |
| 执行环境 | `GET /api/sessions/{session_id}/execution/environment` |
| 报告 | `GET /api/sessions/{session_id}/reports`、`.../reports/{version}`、`.../reports/{version}/export`、`POST .../reports` |
| 证据工件 | `GET /api/artifacts/{artifact_id}` |
| 用户发指令 | `POST /api/sessions/{session_id}/messages`（新任务走 `POST /api/projects/{project_id}/sessions`） |
| 暂停 / 继续 / 取消 | `POST /api/runs/{run_id}/pause`、`.../resume`、`.../cancel` |
| 模型设置 | `GET/PUT /api/settings/models` |
| 价格目录 | `GET/POST /api/settings/prices` |
| 技能库 | `GET /api/skills`、`.../rescan`、`.../import`、`.../versions`、`.../files`、`PATCH /api/skills/{id}` |

### 新增的两个最小后端改动

1. `GET /api/projects/{project_id}/sessions` 新增只读字段 `latest_run_status`：每个会话最新 run 的状态。没有 run 时为 `null`，不伪造状态。没有新增表、没有改业务状态机。
2. `GET /api/sessions/{session_id}/execution/environment` 捕获 `ExecutorConnectionError / ExecutorProtocolError / TunnelUnavailable`，返回 `503 executor_unavailable`，不再抛成未处理的 500。前端据此显示“执行端不可达”。

## 3. 已经接通的功能

- **真实项目与会话**：项目分组、会话列表、当前会话高亮、最近会话、搜索、刷新、新建会话、删除会话。
- **会话创建**：空状态输入框发送首条指令后真实创建 session + 首个 run；标题取指令前 30 字；选中 project 由侧栏项目的“新建对话”按钮决定。
- **真实对话**：历史 user/assistant 消息、正文分页加载、响应不完整提示、时间与 run 引用。
- **实时事件**：复用原 SSE 接口，按 `session_seq` 去重；断线后 EventSource 自动重连，watchdog 用 `event_cursor` 判断是否需要重同步；切换会话会关闭上一会话的 EventSource。
- **工具操作**：按 run 内连续调用分组；折叠行显示“编辑了 N 个文件 / 运行了 N 条命令 / 调用了 N 个工具”；展开后逐条读取真实 tool-activity 详情，展示请求摘要、结果、状态、job/operation 引用；输出默认一行，展开四行并可滚动；可打开完整请求/结果。
- **运行状态**：`queued / running / waiting_tool / waiting_user / pausing / paused / cancelling / cancelled / recovering / completed / failed` 全部按真实枚举展示；`waiting_tool + model_response_saved` 显示“模型回复已保存，执行状态待核对”，不显示成功。
- **控制**：暂停、继续、取消调用真实接口；按钮可用性由真实状态决定；取消/暂停后显示“仍需等待执行端确认”；`resume` 遇到 409 `acknowledge_unknown_operations` 会弹出核对确认框，确认后带 `acknowledge_unknown_operations=true` 重试。
- **运行台**：真实 run id、状态、objective、scope、计划版本、模型；计划步骤/当前焦点/进度；最近工具操作；真实待确认请求；弱点/线索/覆盖/用量。
- **任务详情抽屉**：实时活动（真实事件、翻页、单事件脱敏 payload）、执行资源（复用原 `ExecutionPanel`）、费用（usage + model-calls）、诊断（spans + operations）、报告（版本、生成、查看、Markdown/HTML 导出）、设置（范围、执行端、模型配置、价格目录版本）、技能库（复用原 `SkillLibrary`）。
- **搜索**：本地过滤真实项目/会话；`Ctrl/Cmd+K` 打开；回车选中第一条。
- **刷新恢复**：URL 保留 `?session=`；刷新后重新加载该会话；项目会话按需加载。
- **安全渲染**：模型正文用自写的 Markdown → React 节点渲染（标题/列表/表格/引用/代码块/粗体/行内代码），不使用 `dangerouslySetInnerHTML`；工具输出、工件、报告均为 `pre` 纯文本。
- **状态隔离**：加载中、暂无记录、网络失败、后端未实现、执行端不可达分别有独立展示，不统一显示为成功。

### 2026-10-27 视觉与模型选择更新

- **模型选择回到输入框**：输入框右下角新增模型 chip，读取 `/api/settings/models` 的 4 个真实 profile（`mimo-v2.6-flash`、`mimo-v2.6-pro`、`mimo-v2.6-pro-ultraspeed`、`deepseek-v4.1-flash`）；分为“默认 / 全部模型”，当前项打勾，未配置 Key 的模型标注并禁用。
- **活动 run 锁定模型**：`queued / running / waiting_tool / waiting_user / paused / recovering` 时模型 chip 显示锁定图标，菜单列出真实锁定说明，4 个模型项全部禁用；`completed / cancelled / failed` 后可为下一阶段切换。
- **选择真实生效**：新建会话和“无活动 run 的追加指令”都会把所选 `provider_id/model_name` 传给后端。实测新建 run 返回 `provider=xiaomi / model=mimo-v2.6-pro`，与界面选择一致；测试会话已删除。
- **对话密度**：用户消息改为右侧浅蓝气泡并显示时间；正文改为 14–15.5px 的 UI sans、1.78 行高（原为 17–19px 衬线）；去掉对话内的大标题，改由顶栏显示标题；每轮第一条 assistant 前显示真实“用时 X”；侧栏、运行台、抽屉同步降密度。
- **输入框两行**：正文输入在上，工具条在下（+ / 范围 / 模型 / 发送或暂停）；模型 chip 在右，范围 chip 在左；不再显示输入框下方的常驻提示。
- **暂停按钮**：`queued / running / waiting_tool` 时发送箭头替换为蓝底白方块，点击调用 `POST /api/runs/{id}/pause`，状态进入 `pausing`，在一致边界落到 `paused`。输入框不重复“恢复”；暂停后直接发送一条新指令会唤醒同一个 run（`restart_checkpoint_on_input`），工作台的继续/取消仍然保留。
- **语音输入**：参考图有麦克风/语音按钮，但当前没有真实语音接口；为避免假按钮，未放置。

## 4. 尚无后端支持 / 明确禁用的功能

| 功能 | 状态 | 原因 |
| --- | --- | --- |
| 附件上传 / 拖拽上传 | 禁用 | 现有 API 只有工件读取，没有上传接口。拖拽只提示“未保存任何文件”，不伪造成功。 |
| 技能随消息注入 | 禁用 | `POST /sessions/{id}/messages` 明确拒绝 `skill_refs`（“第一阶段暂不启用 Skills”）。技能库只用于导入/启停/查看版本。 |
| 项目重命名 / 删除 | 禁用 | 现有 API 只有项目创建和列表，没有重命名/删除接口。菜单项置灰并注明。 |
| 范围编辑 | 只读 | `PUT /sessions/{id}/scope` 存在，但没有实现范围编辑器；界面显示真实 scope，变更需走显式范围接口。等待输入的 `scope_change_requires_explicit_apply` 会显示真实原因，不会偷偷改范围。 |
| 报告 HTML 渲染 | 不渲染 | 只下载 HTML，界面用 Markdown 工件纯文本预览，避免把报告当页面执行。 |
| 执行端在线状态 | 真实探测 | Kali 执行岛当前不可达，接口返回 503，界面显示“不可达”，不是“在线”。 |
| 项目列表数量 | 分页/折叠 | 实际库里有 170+ 个测试/评测夹具项目。默认隐藏 `test- / memory-distill- / eval- / fixture- / drill- / api-smoke` 前缀项目，可一键显示；每个项目默认只展示 5 条会话，其余“还有 N 条”。这是展示收敛，不是隐藏数据。 |
| 语音输入 | 未实现 | 参考图有麦克风/语音按钮，但当前没有语音接口；为避免假按钮，未放置。 |

## 5. 修改了哪些文件

### 后端

- `src/agent_workbench/api/routes.py`：会话列表增加 `latest_run_status` 只读投影。
- `src/agent_workbench/api/execution.py`：执行环境接口把执行端连接错误映射为 503，避免未处理 500。

### 前端

- `web/src/App.tsx`：重写为真实数据编排 + 对话/运行台/抽屉/弹层。
- `web/src/api/client.ts`：`SessionItem.latest_run_status`、`ReportRead`、`report()`、`reportExportUrl()`。
- `web/src/main.tsx`：加载 `console.css`。
- `web/src/vite.config.ts`：开发代理增加 `/health`（否则 Vite 下健康检查返回 HTML）。
- `web/index.html`：内联 favicon，避免 404。
- `web/src/SkillLibrary.tsx`：新增可选 `note`，用于说明“当前阶段后端不注入技能”。
- `web/src/console.css`：新增完整视觉系统与真实状态补充样式。
- `web/src/console/Icon.tsx`、`labels.ts`、`Markdown.tsx`、`useWorkbench.ts`、`Sidebar.tsx`、`ChatView.tsx`、`Workbench.tsx`、`TaskDrawer.tsx`、`Dialogs.tsx`：新增组件与数据层。

### 构建产物

- `web/dist/`：`pnpm build` 重新生成，供 `GET /console/` 直接使用。

## 6. 实际测试与构建结果

### 前端构建与类型

```text
pnpm build
$ tsc --noEmit && vite build
✓ 30 modules transformed.
dist/index.html                   0.74 kB
dist/assets/index-DgYAz0rk.css   73.36 kB │ gzip: 15.86 kB
dist/assets/index-DXhZXjWA.js   351.56 kB │ gzip: 105.94 kB
✓ built in 643ms
```

`tsc --noEmit` 无错误。

### 后端回归

```text
uv run pytest tests/integration/test_chat_lifecycle.py tests/integration/test_domain_read_api.py -q
7 passed in 21.30s

uv run pytest tests/integration/test_tool_activity.py tests/integration/test_conversation_archive.py \
  tests/integration/test_instruction_scope.py tests/integration/test_web_model_settings.py -q
17 passed in 28.64s
```

`uv run ruff check src/agent_workbench/api/routes.py src/agent_workbench/api/execution.py` 通过。
`uv run python scripts/check_encoding.py`：619 个文件均为 UTF-8 无 BOM。

### 真实数据冒烟（Playwright，非 mock）

- 已完成会话 `ae3f3721-5257-46d7-a6bb-32bc75996644`：9 条真实消息、7 组工具活动、14 条工具操作、9 次模型调用；运行台显示真实 run、scope `any://10.252.85.178`、计划 v0、工具 14 项；费用抽屉显示输入 244,066 / 输出 8,462 / 缓存 6,144 / 推理 3,861 tokens，9 次未定价。
- 等待输入会话 `d640aaf7-1b72-46d9-b171-01df8ab1452f`：状态“等待你的输入”，状态卡显示真实 `stop_reason`，按钮“继续运行 / 查看活动”。
- 等待工具会话 `2f6b808d-fd3d-46cd-b74d-4a6bf44dd920`：状态“等待工具结果”，状态卡显示“模型回复已保存，执行状态待核对”，不显示完成。
- 新建真实任务 `62e5a58e-5085-43ae-85d7-fd2b06eb9d91`：从项目“界面验收-89ce0347”新建，状态“排队中”，真实用户消息出现；随后通过 UI 删除。
- 控制联调 `685def29-f6a9-406d-96a2-1ca5cdbbf8f5`：运行台点击“取消”，真实调用 `POST /api/runs/{id}/cancel`，状态从“排队中”变为“正在取消”，提示“取消指令已提交；仍需等待执行状态确认”；随后删除。
- 模型选择：空状态选择 `mimo-v2.6-pro` → 在“界面验收-89ce0347”下新建，snapshot 返回 `provider=xiaomi / model=mimo-v2.6-pro`；活动 run 打开模型菜单显示锁定说明且 4 项禁用；测试会话已删除。
- 暂停按钮：新建会话状态“排队中”，输入框右侧出现蓝底白方块（实测背景 `rgb(47, 111, 237)`）；点击后按新实现调用 pause（进入 `pausing`），按钮回到发送箭头；暂停后发送新指令会唤醒同一个 run。改动前实测过 cancel 路径（状态“正在取消”，提示“取消指令已提交；仍需等待执行状态确认”），测试会话已删除；pause 改动后因 API 已停止，只做了 tsc/构建检查，未再做端到端暂停测试。
- 生产路径 `http://127.0.0.1:8770/console/?session=...` 验证真实数据正常加载；浏览器无 JS 异常，控制台只有执行端探测的 503（真实不可达）。
- 侧栏收起/展开、搜索“界面”（2 条结果）、项目会话懒加载、项目悬停操作、会话删除弹层均验证通过。

## 7. 启动命令

```bash
# 控制端（API + SSE + 静态控制台）
cd C:\xjs\rexak-agent
.\.venv\Scripts\python.exe scripts\start_workbench.py
# 或双击 start-workbench.cmd

# 分开启动
uv run workbench api        # http://127.0.0.1:8770/console/
uv run workbench runner

# 前端开发（代理 /api 与 /health 到 8770）
cd web
pnpm dev                    # http://127.0.0.1:5173/console/
pnpm build                  # 产出 web/dist，由 API 的 /console/ 提供
```

## 8. 后续剩余问题

1. **Kali 执行岛当前不可达**：执行环境接口返回 503，界面显示“不可达”；因此执行资源输出、值班、动态工具执行未做真实远端联调。恢复执行岛后可直接用现有“执行资源”页验证。
2. **未启动 Runner**：为避免 Runner 领取库里已有的其他排队 run（评测/历史任务），本次没有启动 Runner 做实时模型/工具流的端到端验证。SSE、`message.delta`、`tool.*` 路径复用原控制台实现，历史数据渲染已验证；如需验证实时增量，建议在隔离数据库或用 `prepare-trial` 环境启动 Runner。
3. **暂停/继续未对现有用户会话实测**：只实测了取消；暂停/继续与取消共用同一 control 客户端和状态按钮逻辑。为避免改变用户已有 paused/recovering 会话，没有对它们发起暂停/继续。
4. **项目重命名/删除、附件上传、技能注入**：后端没有对应能力，界面保持禁用/只读，不伪造成功。
5. **范围编辑**：当前只读；如需在界面内改范围，需要基于 `PUT /sessions/{id}/scope` 增加 revision/规则编辑器，并沿用“旧提议不再派发、已派发 job 标记历史”的语义。
6. **报告预览**：只预览 Markdown 工件（接口限制 64 KiB）；HTML 仅下载。
7. **历史消息翻页**：更早消息会插入到列表顶部，暂未保留滚动锚点；后续可在 prepend 时记录 `scrollHeight` 差补偿。
8. **`latest_run_status` 类型**：`/projects/{id}/sessions` 的 OpenAPI 响应是普通 dict，未生成强类型；前端 `SessionItem` 已手工补可选字段。后续若把该响应建模为 Pydantic，应重新生成 `schema.d.ts`。
9. **模型价格编辑未迁移**：新抽屉的“设置”显示价格目录版本与条目数、并保留真实价格接口；旧控制台的逐模型价格编辑表单没有搬进新抽屉。需要继续使用时可直接复用原表单组件。
10. **旧组件保留**：`PlanGraph.tsx`、`ToolActivity.tsx` 已不被新页面引用，但仍留在仓库中；后续可以删除或复用到其他视图，避免死代码。
