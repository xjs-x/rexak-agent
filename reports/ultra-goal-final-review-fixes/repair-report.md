# Ultra Goal 最终独立审查 P1 定向修复报告

日期：2026-11-04（北京时间）。已完整阅读 reports/ultra-goal-final-independent-review.md，逐项核对五项 P1 的源码、触发路径及报告中的本地探针。只修复 P1-1～5；没有调用 Astra、真实 CTF 或付费模型，没有 Git commit/push，没有删除或清理其他工作树内容。

## 结论

**五项 P1 全部解决，当前具备由用户开展小范围、授权真实 CTF 测试的工程条件。** 本结论依据确定性正反例、兼容测试和实际部署核对；不代表真实模型取 Flag 能力、平台判题通过率或性能收益已经验证，也不冒充新的独立审查结论。

Main 仍为官方 create_agent，Worker 仍为原生 Pi ReAct，A2A、Executor、Task Handoff、证据读取、历史续用和实时协作架构保持。Executor 源码未改，不更新日常 Kali。

与 Stage 5 的 521 项源清单对比，只有六个既有产品文件发生变化，见 changed-since-stage5.json：worker/src/history.ts、store.ts、remote-tools.ts、executor.ts，domain/collaboration.py 和 runtime/runner.py。新增两个定向测试文件 worker/test/final-review.test.ts、tests/integration/test_ultra_final_review_fixes.py。最终清单见 final-source-manifest.json；既有未提交内容不归为本轮新增。

## P1-1：历史续用中的 HTTP 凭据

根因：原字符串脱敏只处理一个空白/分号前的片段，Cookie 后续项和 Basic scheme 后的凭据可保留；写入正确也不能代表旧快照安全。

修复：history.ts 递归处理嵌套工具参数、工具输出和消息文本。Cookie、Set-Cookie、Authorization、Proxy-Authorization 的完整行值及折行续行保守遮盖，结构化 HTTP 头字段直接遮盖整个值；保留普通字段、独立技术线索及 Flag。对行内 shell/JSON 字符串，不能可靠划定头值结束时保守遮盖该行余下内容，不尝试只遮盖第一个 Cookie 项。其他既有敏感字段与 Bearer 脱敏保留。

恢复路径先验证原版本、原哈希及配对，再执行同一新投影。旧 v1 中存在原始头或旧式残余凭据时，新投影改变哈希，明确拒绝续用；不修改、删除旧记录，不把原文交给新 Worker。正常旧快照仍可恢复。

证据：P1-1 Node 用审查同款 TEST_COOKIE/TEST_BASIC，扩展多 Cookie、引号值、Set-Cookie、Proxy-Authorization、Bearer，以及嵌套参数和 text 数组。新 snapshot 文本无标记；已验原哈希的旧快照及旧式部分遮盖快照被拒绝。截获 Pi 原生 OpenAI-compatible 适配器实际构造的后继 HTTP 请求体，断言无全部六种合成敏感标记，而 KEEP_FLAG{route_cookie=value} 和普通技术路线保留；返回合成 SSE，无真实 Provider 网络请求。

## P1-2：NUL 与 JSONB 完成事务

根因：合法 JSON/UTF-8 字符串不一定能进入 PostgreSQL JSONB；原内存投影允许 U+0000，直到 INSERT 才以 22P05 中止整个终态事务。

修复：history.ts 在投影前递归校验 JSONB 字符串表示性，拒绝 NUL 和孤立 UTF-16 surrogate（正常 Unicode 配对不受影响），使用明确的 HistoryUnavailable 数据错误。store.ts 只将此类历史数据不可用错误转为 history_available=false；真实完成结果、Task completed、request finished 继续在原事务提交。SQL、连接、数据库结构等其他异常继续传播并回滚，不吞故障、不伪造成功。

证据：隔离 PostgreSQL + 真实 WorkerStore reserve/claim/complete，原生 Pi 配对消息的一个 toolResult 加入 NUL，最终 Artifact 保持正常。断言 Task completed、request finished、history_available=false，已生成 Artifact 保留。新委派引用它后明确 failed，workerFactory 未被调用。另将隔离库历史表临时改名，真实 INSERT 返回 SQLSTATE 42P01：错误传播、事务回滚，未伪装为可选历史失败。该负例验证 SQL 故障，不将其冒充数据库断网测试。普通历史恢复及进程重建读取由原 history 测试继续通过。

## P1-3：明确拒绝与执行未知

根因：remote-tools.ts 外层 catch 对所有错误无条件 uncertain=true，覆盖了 begin 明确 403/409、甚至本地准入失败的无执行情形。

修复：外层只中止 Pi 并传播明确错误；不再把所有异常升级为执行未知。原 RPC 传输丢失、响应损坏、5xx、控制端 uncertain 等锁止保持。Pi 原收尾仍要求 settle 确认；若无法确认资源停止，executionUncertain 仍为 true。已经执行的叶操作不因本次错误被判为未执行。

证据：原 createPiWorker + 合成 HTTP 对 403 和 409 分别断言阶段严格为 begin→settle，没有 step/叶，settled=true 后 run 明确失败而 executionUncertain=false。本地 ensureActive 拒绝只进入 settle。反例为 step 已受理后丢响应，settled=false，仍 executionUncertain=true，step 物理提交一次。原 lost-response、malformed-response、server-failed、幂等冲突及 Stage 3 取消响应丢失测试保持通过。

## P1-4：Main 自然 END 的及时清理

根因：最终答案已归档，但 pending/unknown Worker 叶会先使 Run 返回 waiting_tool/recovering，原终态转换中的取消意图分支尚未执行。

修复：在已有有效最终 END 识别、ToolCall/控制权/控制版本检查及继续指令判断之后，由 _archive_final_response 在原答案事务内同时为当前 Run 非终态 Worker 持久化 cancel_requested。先提交答案与清理意图，再核对未决资源；没有网络取消等待夹在答案发布之前。既有后台协调器看到意图后沿原 DelegationManager.cancel、settle_worker 和 Executor cancel_resource 取消。没有将 waiting/recovering/unknown 直接改成 stopped。

证据：使用官方 create_agent + 可控 Main + 原图 Checkpoint，Main 直接输出结果，没有委派取消工具调用。真实 Runner _resolve_after_segment 面对 Fake Executor 持续运行的有限命令时，最终回复只归档一次，取消意图已落库，Run 保持 waiting/recovering。调用既有协调器后，确认退出的资源才 cancelled；注入无法确认的取消传输故障时，资源仍 running、委派仍 cancel_requested。另一 Run 的 Worker/资源不受影响，普通 segment yield 不写取消意图。原自然结束暂停/控制版本/租约等安全测试同时通过。

## P1-5：补充消息顺序与真实回执

根因：控制端得到合法 delivery_unknown 后仍继续后序；Node 只检查登记序号，第一条 await admit 期间第二条可先 steer。

修复：Python 对合法 delivery_unknown 回执结束本轮发送，不重发已登记的前序。Node 在原 Inbox 登记事务内拒绝前序仍 enqueuing 时的新后序登记；已有稳定 ID 重放只返回原回执。只有前序已 queued/consumed 才能越过该窗口。Pi 已 steer 但 queued 写库失败时，保留 enqueuing/未知，不谎称 not_delivered；后续依实际 consumed/context_lost 对账。未重新创建 Worker，也未增加队列框架或 Agent 循环。

证据：Python 发送端模拟第一条 POST 服务端已登记但响应超时，下一次 GET 返回 delivery_unknown；第二条仍 accepted，没有被发送。前序明确 queued 后，仅发送第二条一次，随后两条 consumed，第一条没有二次 POST。Node 使用真实 PostgreSQL、实际 PiExecutor.enqueueMessage 和 barrier 延迟第一条 admit；第二条被挡在登记前。释放后重复第一 ID 不重复 steer，原生 Pi 实收 [1,2] 各一次。再注入 queued 写库失败，回执仍 enqueuing，重放不二次 steer，随后实际消费结算；取消后拒绝新补充。原 Inbox 重启 context_lost、终态和实时消息测试通过。

## 本轮实际验证

以下轮次分别记录，不叠加成“最终全量通过”。全部数据库测试使用临时独占 PostgreSQL；不访问日常 Session 作为测试数据。

| 范围 | 结果 | 证据 |
| --- | --- | --- |
| 首轮 Node 全套（含新探针） | Python 启动器 1 通过 | node-initial.xml/log |
| 首轮 Runner/发送端探针 | 3 通过 | python-initial.xml/log |
| 兼容：五项探针、Node、自然结束、FinishGate、Stage 3 repairs、Stage 4、Stage 5、六工具 A2A、Ultra/Standard 工具装配 | 54 通过、0 失败、0 跳过，146.71 秒 | compatibility.xml/log |
| 上述 Node 子进程 | 40 通过、0 失败、0 跳过 | node-final.log；包含在 Python 启动器中 |
| queued 写库窗口收尾后：Node + 三项 Python 探针 + 原 Stage 4 协作 | 9 通过、0 失败、0 跳过，54.02 秒 | frozen-focused.xml/log |
| 最终 Node 子进程 | 40 通过、0 失败、0 跳过 | node-frozen.log |
| 将 Main END 探针升级为实际 create_agent 后 | 3 通过、0 失败、0 跳过，12.46 秒 | main-end-final.xml/log |

54 项后，产品代码仅收尾 P1-5 的 steer 后 queued 写库故障窗口，相应 9 项补验通过。之后只增强 Main 探针并修正测试导入、未使用变量及 Pyright 类型标注；没有通过降低产品断言制造成功。未运行最终全量 unit/integration，不宣称全部测试通过；Stage 5 历史全量的 1 失败及补验账不重写。

其他本轮结果：uv sync --frozen --all-packages --group dev 通过；Worker TypeScript 构建通过；前端生产构建通过（保留原 bundle 大于 500 kB 提示，前端交互未改，未重跑 Vitest）；Pyright 最终 0 errors/warnings；活动源码目录 Ruff 通过；UTF-8 检查 753 文件通过。仓库级 Ruff 本轮仍有既有 experiments 的 57 项错误，见 ruff-all.log，没有修改这些无关文件。本轮未运行真实 Linux 合成闭环：Executor 未改，定向 Fake Executor 足以复现此次异常路径，不用历史 Linux 证据冒充本轮测试。

## 部署与数据保留

- 部署前活动核对：仅原两个 paused Run，Worker reserved/running=0，Kali active_jobs=0。备份 data/backups/ultra-goal-final-review-fixes/20261104T080818812859Z，数据库和工件完成，verify-backup 校验 6755 文件通过。
- 无数据库迁移、无密钥轮换、无模型配置更新。model-config-before/after.json 核对 Main 模型偏好/密钥存储、Worker 模型快照及服务配置文件哈希一致；不导出明文凭据。
- 修复后的控制端源码已就位，最终 Worker 构建后隐藏重启。新 Node PID=20004，启动时间 2026-11-04T16:12:36+08:00；官方 Python A2A 连接通过，未鉴权 health=401，鉴权仍为 bailian / deepseek-v4.1-flash，活动请求=0。构建指纹见 worker-loaded.json，进程身份见 worker-process.json。
- 原桌面 Rexak Agent.lnk 仍指向 C:\xjs\rexak-agent\start-workbench.cmd。实际执行 --api-only --no-browser --smoke-seconds 8，数据库、SSH、Executor、API 启动通过并退出码 0。没有启动日常 Runner 或恢复暂停任务；API 烟测后退出，数据库和 Worker 保持运行。
- Kali 24 个已安装 Python 文件与本机一致，executor_id=kali-01，能力/身份匹配，boot_id=2268770-6c37d7e87528、active_jobs=0。执行端未改，不重新部署或重启日常 Kali。
- preservation.json 确认全部业务表计数、两个暂停 Run 状态指纹、.env 哈希、模型配置文件及 Kali boot 均一致。原 Session、执行记录和工件未清理，合成记录仅在隔离测试库。

## 尚未验证边界与停止点

真实供应商对移除私有字段后历史的接受程度、真实 CTF 自主取 Flag、平台判题结果和耗时/成本仍由用户小范围实测。HTTP 头在行内边界含糊时保守遮盖余行，旧敏感历史可能被禁用；这是明确的安全退路，不是无损恢复承诺。服务数据库故障仍会明确暴露，不保证离线时也能提交终态。远端未知仍保留未知，不保证每次取消立即确认。

最终审查列出的 P2（孤儿历史配对、stderr 单步定位、推理前同步回执和高频 DB/SSH 性能）保留为后续评估项，本轮未扩大修复范围。工程放行不将它们标记为已解决。

五项 P1 定向修复与部署完成后停止；不继续扩展架构，等待用户安排真实测试。
