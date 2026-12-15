# CTFy 附件交接根因（2026-11-19）

结论来自 VPS PostgreSQL 只读事务、Artifact 原字节校验、实际 Worker 任务包与历史、Docker 文件系统，以及 VPS 磁盘源码。没有重新下载题目、调用真实模型、执行题目程序或修改比赛数据库。

根因是控制端的 MCP 文件结果到既有 Session 附件体系之间缺少转换。`tools/ctfy.py::_save_response` 只归档完整 JSON；`tools/attachment_delivery.py::deliver_attachment` 经 `domain/attachments.py::load_attachment(bound_only=True)` 只接受附件表主键。Artifact UUID 与 attachment UUID 是不同命名空间。`context_refs` 仅开放证据读取，不触发输入文件传输。

这次 Main 确实有 `materialize_attachment`，但它不能消费收到的 MCP JSON Artifact。不是单纯遗漏工具，也不是 Kali 挂载缺失引起一次已发起传输失败。Main 和 Worker 转向 read_artifact/read_evidence，再用写文件工具重建小文件，正是缺失桥接的表现。

| 验收问题 | 实际结论 |
|---|---|
| 1 bomb.circ 完整下载？ | 已保存的 MCP 结果内含完整 77768 字节 XML，长度与平台声明一致，XML 完整；未重请求远端，未取得独立平台原文件 SHA，不能证明下载前远端字节身份 |
| 2 保存在哪里？ | 宿主 /var/lib/rexak-workbench/artifacts/00/007d8982faa1a8351a0c7eb5d4ce026ac3e1921d72f9c7762e9aca500a368341，存的是 JSON |
| 3 ID 能否定位原字节？ | 能定位完整 MCP JSON；JSON 解码可恢复文件；不是独立的 bomb.circ 文件 Artifact |
| 4 Main 有接口？ | 有附件交付接口，没有 MCP Artifact 转附件入口 |
| 5 input_files 支持 MCP？ | 字节传输层不区分来源；控制端当前只接受已绑定 AttachmentRow，MCP 未创建该行 |
| 6 任务包含 bomb.circ？ | context_refs/context_sources 含响应 Artifact；attachment_ids/input_files 均为空，没有文件交付回执 |
| 7 Kali 有文件？ | 审计时整个本 Session 工作目录 find 未找到 bomb.circ；早期 Worker find 也无结果 |
| 8 为什么经过上下文？ | 可见引用只能读取脱敏文本，缺少程序解码/绑定桥接；Main 明确识别到响应大，委派 Worker 分段读 |
| 9 工具失败相关？ | 403 影响第一次 README 下载，随后实例附件成功；一次错误工具名；一次 artifact: 前缀被 UUID 拒绝。均非 bomb 文件传输接口失败 |
| 10 缺陷归属？ | 控制端 MCP→附件数据适配；另有 Worker 请求预算错误复用存档上限 |
| 11 现成机制？ | 是：既有 CAS、AttachmentRow、materialize_attachment、attachment_ids、execution_input_file 均可复用 |
| 12 新增通用传输？ | 无需新增跨容器接口；需要 MCP 文件解码/授权绑定适配。历史任意 Artifact 不自动变附件 |
| 13 隔离复现？ | Python 66 项通过；新建无网络 Kali 容器 5 类文件原字节/哈希/幂等通过 |
| 14 修复回归？ | 已完成定向回归、类型和编码检查；未做完整全仓回归、真实模型或在途部署 |

假设判定：A 成立（只存文件所在 JSON，数据未丢）；B 不成立（完整引用可见）；C 部分成立（缺适配，已有受控传输）；D 不是主要原因（交付工具已暴露）；E 控制端路径成立（绑定附件而非任意 Artifact）；F 环境隔离成立但不是此次传输失败根因；G 没有发生 bomb 导入拒绝；H 无成功交付证据，文件实际不存在。

版本：VPS /opt/rexak-agent 没有 .git，不能宣称任何实际 Git Commit 或 Git 未提交状态。Windows HEAD 为 94bd7317210ebeb62276554e7d2cafb268adaee2；审计采集的 295 个 VPS Python/Worker 源码及 dist 文件与当时 Windows 文件逐个 SHA-256 一致。该比较不覆盖全部项目文件，也不代表进程内所有代码。Run 的已加载版本为 loaded-runtime-v2:22c1055402ffa4834504fb08dc507c3e726b0155，记录的范围仅入口与 history assistance。Worker dist/server.js SHA 为 183707eb67d2b479a0610d3b7947fcb645d4afa5a0d869912e00c112d4640056；dist/pi-runtime.js 为 3228fba8059a079845cf0be44e7585e9ca48d9db1381a81d2d891225f7fd4175。

可复核源码位置（VPS 同路径相对 /opt/rexak-agent）：

- tools/ctfy.py:160：只保存 MCP JSON；:274 起生成 6000 字符预览和响应 Artifact 引用。
- domain/attachments.py:101：读取 AttachmentRow，校验 Session/owner/bound。
- tools/attachment_delivery.py:29：既有受控交付编排。
- tools/evidence.py:68：read_artifact 返回脱敏文本视图。
- contracts/delegation.py:104：input_files 是 Worker 任务包字段。
- domain/agent_delegations.py:93 起：attachment_ids 的绑定授权；:150 起在 A2A 之前交付。
- tools/delegation.py:30：Main 的 delegate_task schema，context_refs 是 UUID，attachment_ids 单独传递。
- worker/src/task-package.ts:78：输入文件相对路径使用说明。
- executor/src/workbench_executor/input_files.py:18、:39、:48：受限目的路径、SHA 校验、原子不覆盖发布。
- worker/src/pi-runtime.ts:120、history.ts:4：把 96*1024 存档阈值误用于请求预算。

修复源码位于独立工作树，详见 changes.md。源文件哈希及当时真实模型工具名完整清单见 evidence-summary.json。
