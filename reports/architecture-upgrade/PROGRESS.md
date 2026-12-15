# 最终研发进度：已交付


2026-11-29 12:48最终核对。正式实施阶段0–6已完成列明范围；最终报告FINAL.md，测试TESTS.md，数据EXPERIMENTS.json/md，文件FILES.md/current-manifest.json，决策0032。

- Python交付整组1452 passed/3 skipped/6 deselected；Worker65通过/13环境skip；Web84通过；Pyright/范围Ruff/编码通过。
- 显式sleep实故障已修：真实3个Main Run、2个Worker独立完成、Mission completed。普通观察/peer inbox消费、过程检索、MCP双向及内联归属均有实际证据。
- 效果边界：AB未证明减少重复外部读取；消息/动态工具可能增加总调用与输入。未宣称一般任务效能普遍提升。
- 原桌面入口真实浏览器通过；日常数据不变，Kali27哈希一致、boot保留、既有任务未停止。未恢复历史任务、未commit/push，BaiZe clean。
- 一次性续研已实际接手并删除，不再有活动续研排程。没有待继续的后台研发步骤；不要按旧记录重跑成功实验。

以下为保留的过程历史，出现的待验收/ACTIVE描述均不代表当前状态。

---

# 研发进度

2026-11-29 北京时间。正式实施，当前周期接近额度上限（工具最后确认99%）。一次性续研 rexak 仍绑定当前会话，07:02:58执行。

## 已实现但仍需阶段最终验收

阶段1：worker_traces 读投影（原目标索引、可见步骤、Operation、输出Artifact、长正文归档，游标与覆盖范围）；Main三工具；Worker一个query_worker_traces统一工具，复用evidence HMAC/权限与read_evidence收据；新授权不回填历史；FastAPI与任务台过程搜索、原件入口；Python生成Worker契约/OpenAPI类型。

实际文件见 phase1-manifest.json；无表/迁移/调度器/Executor修改。最后整组复测 phase1-python-final.log 正在执行或已完成，接手先看尾行。

## 已验证

基线20通过；新领域/权限/回读专项已通过；原生Pi跨Worker检索并回读原件单独1通过。Worker tsc/build与3单测通过，Web类型/构建及1单测通过，Pyright无错误，编码检查通过。完整失败与修复记录见TESTS，不能把分次结果相加当完整回归。

## 未完成

阶段2：低信任观察、同伴定向消息、Main变化反馈。
阶段3：统一工具目录/延迟装配/自定义工具。
阶段4：通用MCP Client/Server。
阶段5：Skill联动与其余Web界面。
阶段6：真实模型A–D对照、完整回归、桌面入口与Kali核验。

未commit/push，参考仓库未修改，日常任务未恢复或停止。整个架构升级尚未交付，不得标记完成。

## 07:03–07:35 实际增量

- 阶段1整组最终34 passed/34.03s，已核对结束日志。
- 阶段2：普通观察/假设/反证发布，重要性决定是否通知Main；peer消息复用collaboration/inbox并保留来源、幂等和消费语义；共享记录纳入trace；Main事件附有界变化投影。专项与原协作/trace组26通过，仅目录测试旧断言失败（已改成模型可见schema断言，非生产失败）。
- 阶段3：Main官方middleware动态Schema及checkpoint小实验通过；Worker原生prepareRequest可见工具集、统一目录与实际Schema预算；工具描述从原定义生成。尚未完整回归所有旧供应商夹具。
- 阶段4：官方SDK mcp1.30加入pyproject/uv.lock；stdio/HTTP客户端工具/资源发现，稳定Server ID、角色/版本授权、Operation/Artifact保真、unknown不重发；对外HTTP MCP读工具/资源与既有控制入口。3项SDK协议专项通过/20.15s（保留测试旧别名弃用警告）。额外纳入Worker内联归属/额度/未决结算，新增改动仍需回归。
- 阶段5：Skill rexak.yaml.tools声明及权限交集；Main/Worker按活跃Skill揭示已有授权工具。设置页MCP配置/发现/角色、工具目录已落代码；Web tsc通过。尚待界面交互和Skill专项。

所有尚待项保留；不标记全项目完成。接下来补协议/角色/资源分页、Skill/目录/前端测试，再全量回归与真实模型A–D、桌面/Kali核对。

## 07:48 验证增量
阶段2–5端到端原生专项15通过/43.69s；Pi同伴消息真实送达消费、Worker MCP真实stdio及来源、HTTP SDK客户端与离线回执、Operation竞争准入。Main变化投影已移入可替换host_context_update，checkpoint仅保留事件。工具装配使用Pi prepareNextTurnWithContext（前述prepareRequest方案已弃用），压缩先重放官方tool deltas；Schema只计预算一次。Web全量84通过，类型与构建通过，Pyright零错误。
新发现并已复现修复：OperationRegistry并发竞争分支忽略repository.created，可能让竞争者误认为新准入；仅调整replayed=not created，专项通过。全Python回归与真实模型实验开始，未宣布整体交付。

## 08:03 验收与调整
完整Python r1：1443通过、2失败、3跳过、6未选/692.30s。两失败是运行中新增capability_access而Python已加载旧契约、子进程读取新TS所致；该轮不作为最终一致版本验收。后续专项35通过/48.32s，Pyright零错误。
真实Main/Pi/Kali capability完整任务已完成，两个Work Item均completed，内联与独立尝试证据保存于full-runtime/acceptance.json。
真实AB三组均正确读取v2并保留容量未知；定向消息组出现额外回信409（接收者已结束），未改善调用数，不能宣称默认消息更高效。C两组均可定位反证，新增投影不进入checkpoint。D静态成功、动态首轮因分页约束未进入Schema而失败；已将边界写入原始Schema并单独复验D，不重复已完成C。
MCP补齐按Agent范围保持官方SDK会话：专属owner task进入/退出AnyIO上下文，配置变更或任务结束释放，生命周期轮询仅回收连接，无任务调度。连续stdio计数状态保持、显式断开重连、unknown不重发专项通过。MCP-only Worker没有Executor时的未知结果也纳入宿主结算，正在原生专项。

## 08:24 关键验收更新
最终整组（显式sleep修复前）python-full-final.log：1449 passed /3 skipped/6 deselected/697.34s。Worker65 passed/13环境skip；Web84通过；Pyright零错误；编码928通过；桌面真实Edge UI验证MCP发现和工具目录，日常DB不变、Kali27哈希一致、boot保留（有1个既有active job未停止）。
真实sleep新增实验失败：Main两次请求sleep、DB显示sleeping共53个采样，但仍在同一Run继续24次模型调用，最后才完成；不能以自述“已走通”冒充休眠。已实施MissionSleepMiddleware：只在完整ToolCall批次结束后，匹配当前Run的权威sleep决定，官方hook跳END。Runner对该明确yield无需伪造最终AI回答，继续沿用未决执行检查和MissionEvent唤醒。正在sleep-boundary-r2与live-sleep-fixed验证，仍需修复后回归。
当前续研：新一次性rexak已create/view/toml确认，绑定同一thread，实际reset12:03:24，计划12:08:24（北京时间），COUNT=1。完成全部交付前保留；若当前周期完成则删除，不留下重复研发排程。详情RESUME.json。
