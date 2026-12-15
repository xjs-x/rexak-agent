# 最近一次测试只读核查

2026-11-19，北京时间约 10:58–11:03。仅检查已保存的运行元数据、源码与构建产物哈希、实际加载指纹、图谱 API；未调用模型或题目接口，未执行解题命令，未停止、恢复、重启或干预现有 Agent。未读取或导出供应商隐藏推理正文。

## 固定范围

- Session：b22157a2-9100-452f-acc6-17734401c63d。
- Run：ddf758eb-49ff-4fca-825a-ca136326c0ed。
- 题目：测试赛 AUTHORED-CDB35578。取样时 Run=running。

## 当前版本

772 个选定的源码、锁文件、部署基础文件及 Windows 现存 web/dist、worker/dist 构建产物与 VPS 文件哈希一致，无缺失或差异。这不是对仓库所有未跟踪资料或上游最新提交的声明。

Run 的 prompt_version=21；实际加载 code_version=loaded-runtime-v2:22c1055402ffa4834504fb08dc507c3e726b0155。VPS 使用当前磁盘源码在相同 Python 3.13.18 环境重新生成的关键入口指纹与 Run 记录一致。该指纹范围是 loaded_entrypoints_and_history_assistance_v2_not_entire_process，不代表进程全部模块。

Windows 本机 Python 3.12.14 生成不同字节码指纹（0ab09592...），不能据此断言部署陈旧；跨主机使用源码与构建文件哈希核对，同环境使用实际加载指纹核对。

证据：version-readonly-audit-20261119.json、fresh-vps-runtime-20261119.json、run-readonly-audit-20261119.json。

## Main 与 Worker 实际执行

取样中 Main 已自行获取比赛、题目及实例，启动本题实例并成功调用 7 次 download_instance_attachment。台账中 Main 有 5 次 write_file、9 次 run_command、3 次 run_script，均有 succeeded 回执。工具状态不等于分析结论正确，也不等于 flag 已获得。

第一次 delegate_task 因 context_refs 带 artifact: 前缀而 UUID 校验失败，未派发；Main 自行修正后创建真实委派 0694a77a-e415-5785-bd42-e3a75bc4ed71。Worker 对应 17 个 pi.bash.bash 执行操作，其中 16 个 succeeded、1 个 failed；模型指标显示真实请求已完成，并非 Mock。

Worker 于 10:47:51 左右进入 failed。保存的失败摘要是 Pi context capacity exceeded，input_bytes=327539、estimated_input=109180、input_budget=98304。worker/src/pi-runtime.ts 的完整输入预算被 worker/src/history.ts 的 HISTORY_LIMIT=96*1024 限制；同一上限也用于图谱启用的新任务，不只用于恢复历史。此记录支持宿主容量检查阻塞，不支持认证失败或模型厂商窗口耗尽的结论。Main 读取失败状态后仍继续自行调用执行工具。

取样中没有该 Run 的 submit_answer 调用，不能报告完成答题或提交正确。

界面中的长段英文是模型返回的可见文本，不能用它代替执行证据。截图涉及的工作阶段可由台账概括为附件读取与转入执行环境、委派和等待 Worker；本核查不复述详细推理。正文归档仅收集 AIMessage.content/文本块，前端可隐藏显式 thinking/reasoning 类型及开头的 think 标签；没有标记的普通正文不会被此显示函数识别成隐藏内容。没有原始供应商线路记录，不能断定是上游字段映射还是模型正文输出造成。

证据：run-readonly-audit-20261119.json、graph-worker-audit-20261119.json、worker-manifest-audit-20261119.json。

## 图谱 v0 的原因与最新状态

前端“版本 vN”来自 Session graph document.revision，不是软件版本。最初查询时数据库和 API 都为 revision=0、两图空；界面忠实显示后端空数据。

当时 completed_rounds=45、reviewed_rounds=0、reviewed_seq=0、missed_syncs=9。前 8 个维护窗口没有有效图提交：7 个窗口最后结果为 read_graph，另 1 个窗口解析出 read_artifact 而被标为 disallowed_tool。多数读取窗口随后以 no_structural_retry 关闭；源码 review_ready 对已经使用一次、没有结构修复待处理的窗口会结束维护，因此读取本身不能推进图版本。准备阶段 manifest 显示 get_graph/update_graph 与页面编号，但这不证明真实 HTTP 线路载荷，因此不将异常工具选择单独归咎于模型或适配器。

核查期间 review:45 首次产生 update_graph，并记录 accepted_update/updated。11:01:43 的只读 API 查询返回 HTTP 200、revision=1：

| 图 | 节点 | 边 |
| --- | ---: | ---: |
| information_graph | 4 | 2 |
| attack_graph | 2 | 3 |

这说明图谱曾长时间未有效维护，之后实际生成了内容；不应将用户截图简单归因于前端缓存，也不能因为出现 v1 就宣称维护行为已稳定。界面仍显示旧状态时可使用“刷新图谱”重读已保存数据。

证据：graph-worker-audit-20261119.json、graph-latest-audit-20261119.json。关键源码：web/src/console/SessionGraph.tsx、src/agent_workbench/domain/session_graph.py、src/agent_workbench/domain/graph_sync.py、src/agent_workbench/agent/middleware/response_recovery.py。

## 交付边界

本次确认当前工作区版本已同步、Main/Worker 发生了真实执行；同时确认 Worker 上下文保护触发，以及多次图维护没有提交。没有修改应用代码或配置，没有重启服务、追加解题建议或人工代为提交。现有 Run 保留自主运行。
