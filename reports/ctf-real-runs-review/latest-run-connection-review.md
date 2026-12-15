**最新 CTF 的反复“等待恢复”审查**

日期：2026-11-04。仅查询日常数据库、读取源码及已有日志；未恢复任务、重放请求、访问靶场或供应商、修改代码/配置/业务数据。唯一新增文件为本报告。

结论：截图对应的中断由 Main 调用百炼模型时的连接类异常触发。已证实本次发生两次，不能依据现有记录进一步指定为某个网络环节故障。当前还有一条未完成核对的 HTTP 执行投影，需与模型连接错误分开看待。

Run：43555e61-b03d-4e86-b186-660c6d024e3a；Session：4eb35df5-104c-4be9-9f0b-f721d355788c。当前状态 recovering。模型为 bailian / deepseek-v4.1-flash，名称中的 OpenAI 来自 OpenAI 兼容客户端异常类型，不表示实际请求了 OpenAI 服务。

| 北京时间 | 证据与行为 |
| --- | --- |
| 22:58:51 | Run 创建；模型调用从 22:59:57 开始。 |
| 23:06:27.599～23:06:33.993 | model_call_id=fca606eb-411d-422d-9038-68b93709d464，agent 阶段，6.393 秒后 OpenAIConnectionError；未记录首个可见输出，用量 unknown。events seq 409～411。 |
| 23:07:09.968 | 收到用户 resume 指令后重新 running；seq 412～415。之后模型继续成功返回，证明并非同一失败请求一直挂住。 |
| 23:14:13.331～23:14:17.541 | model_call_id=28c63863-0cf8-4404-adc3-0cf18b1de554，agent 阶段，4.210 秒后再次 OpenAIConnectionError；未记录首个可见输出，用量 unknown。seq 686～689，随后 recovering。 |

控制端共 48 次模型调用：agent 38 次（其中 2 次失败）、graph_review 10 次（均成功），合计 46 次成功。这与截图的 48 次模型请求一致；Worker 独立调用不计入此控制端统计。截图“46 次未定价”是计费展示，不能解释为 46 次请求失败，也不能将两次 unknown 用量认定为未收费。

**已排查的范围**

- 本 Run model_binding 的请求超时为 300 秒，SDK 隐藏重试 max_retries=0。provider.py 的 HTTP connect/pool=15 秒、write=30 秒、read=请求超时。两次在 4～7 秒内报连接异常，记录没有 300 秒推理等待超时或上下文超限错误。失败请求估算输入分别约 135,135 与 228,073 tokens，快照 context_limit=1,000,000；这不支持“撞到上下文上限”的判断，但也不单凭估算证明供应商接受了请求。
- 同一配置下已有 46 次成功，且首次恢复后又连续成功，不像固定错误密钥或每次都无法构造请求。没有证据将本次中断归因于新增两条 Prompt、HTTP 响应反馈修复或 CTF 目标返回 403。
- LangChain 把 openai.APIConnectionError 包装成 OpenAIConnectionError，保留 Python cause；models/invocation.py 的异常路径仅保存 type(exc).__name__ 后继续抛出，Runner 的捕获路径分类后结束当前片段，没有把异常链持久化。models/invocation.py:189、runtime/runner.py:919、runtime/runner.py:1875 可核对这一链路。现有模型表、事件和查到的 runner 日志不足以确认具体的 DNS/TLS/代理/连接重置/响应读取或解码原因；不能把“连接类错误”直接定性为百炼服务故障。
- Runner 对这类错误设置 recovering，不自动重发无法确认结算的模型请求；这是截图中“核对后继续”的来源。它会让偶发连接问题显著打断体验，但本次没有观察到程序无限自动重试模型。

**执行状态的独立核对项**

本 Run 的 Operation 表有 116 条 succeeded、1 条 running；1 个 Worker 已 completed。未结清的投影为：

- operation_id=62b382ac-3361-4b94-8d5b-96213267bfec，工具 http_request；更新时间 23:03:01。
- job_id=25759f28-09b6-49c6-9fb7-e80184bf4769；ToolJob 本地 state=received、sync_status=in_sync。

以上只说明本地台账尚有待核对项。本次未联系 Kali 查询该 Job，不能宣称它仍在运行、已经停止或与两次模型异常存在因果关系。继续任务前应使用已有执行资源/Job 核对入口确认它，避免重复提交同一操作。

**最小后续处理建议**

进一步定位应先补充模型错误的脱敏异常链（异常类型、底层 cause 类型/错误码、连接或读取阶段、关联 model_call_id），不记录请求凭据或完整模型输入。现有记录不足以支持单纯扩大 300 秒超时。是否允许特定已确认未送达错误的有界重试，需要在获取底层原因后另作判断；不能对未知结算请求直接自动重放。本次仅审查，未实施这些修改。
