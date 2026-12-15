**HTTP 响应反馈与查询参数修复**

2026-11-04。仅修改三个产品文件与两个测试文件；没有修改 Prompt、委派、规划、数据库 Schema、请求权限或模型配置。未访问真实靶场、调用付费模型、执行全量回归或 Git commit/push。

**根因与真实记录**

1. Executor 的 HttpSessionRegistry 用 HTTPX 的 multi_items() 采集最终响应头，保留重复 Set-Cookie；api.py 将它们写入 response.meta.json，响应体单独保存。它们是 HTTPX 解码/规范化后的头字段，不是原始网络报文字节。旧实现只保存最终跳响应头，重定向中间跳只有 URL 链。
2. 控制端 tools/http.py 的 _load_job_meta 下载 metadata 后，run_http_request 只选取状态、最终 URL、content_type、redirect_chain 等字段，**没有选入 headers**。json_text 只是将 ToolResult 序列化为 ToolMessage 文本，没有在这里统一隐藏全部响应头。真正丢失发生在 ToolResult 投影阶段，而非 Cookie 被单独脱敏过度。Operation 的精简 result_snapshot 同样没有头，但它不能代替完整 ToolMessage。
3. 只读核对日常数据库与工件，提取 27 条相关记录的非敏感字段，见 historical-evidence.json。ThemeForge 多条 metadata 的 Set-Cookie 名确为 themeforge_sid，摘要却没有响应头。没有复制任何 Cookie 值。
4. 第二次 CTF 的 Operation d8e50615-5113-4d7d-a920-912fc4c50b08，metadata Artifact 74505b5c-bb31-4420-8baf-733e727018b4：url 为 /parser.php?id=22，final_url 为 /parser.php，状态 200，没有 Set-Cookie。工具的 _parse_json_object 在未传 params_json 时返回 {}，随后将 params={} 交给 HTTPX；**空参数对象清掉 URL 自带的查询串**。本地服务复现并验证修复。该路径足以解释报告中 http_request 与 curl 返回不同页面的现象，没有证据把这次差异归为会话问题；未重放真实请求。
5. follow_redirects=false 被映射成 max_redirects=0，但旧循环仍进入重定向分支，最终报次数超限，无法返回原始 302/303/307。这是此次重定向验收直接触及的相关缺陷。

**实际修改与关键差异**

- executor/src/workbench_executor/http_sessions.py：新增 protocol_hops，记录每一跳实际请求方法、URL、响应状态/头，以及实际发送与接收的 Cookie 名和 value_id。value_id 为进程内随机密钥的 HMAC 截断标签，支持同值复用、换值、多个 Cookie 的比较，不输出原值；保留 Path、HttpOnly、SameSite、Expires 等属性。标签仅在同一 Executor 进程内可比，重启后不能横向比较。Cookie 出现或相等不是服务端已认证的证明，不增加登录状态判定。
- 同文件：params={} 按 None 发送，保留 URL 原有查询串、重复参数与转义；显式非空 params 行为不变。max_redirects=0 返回当前重定向响应；正常跟随仍逐跳检查范围，302/303 改方法、307 保留方法及请求体、跨源凭据清理保持原实现。
- executor/src/workbench_executor/api.py：仅将 protocol_hops 加入现有 response.meta.json。原有最终 headers、response.body、hash、Job/Operation/Artifact 来源路径保持。
- src/agent_workbench/tools/http.py：将 response_headers 与 http_hops 投影进现有 ToolResult.data，随原 json_text 直接返回模型。保留重复头和普通技术头；Cookie/Set-Cookie、Authorization/Proxy-Authorization 整值隐藏，其他敏感头名也隐藏，普通值沿用现有 redact_text。Cookie 关系通过独立名称、属性、value_id 表达。重定向 Location 在对应跳的 headers 中，最终 URL/状态继续使用原字段。没有新增对话循环或会话管理系统。
- tests/integration/test_http_protocol_feedback.py：新增本地 HTTP 服务到实际 ToolResult 序列化的定向测试。
- executor/tests/test_structured_http_jobs.py：新增真实 Executor API 提交、台账终态、工件下载及模型反馈投影的测试；同时初始化测试轮询变量，消除该测试文件的类型检查告警。

模型反馈示意：首次请求 request_cookies=[]，response_cookies=[{name: sid, value_id: A, attributes: ...}]；后续同 Cookie 的 request_cookies 中仍为 A，换值变为 B。每跳另有 method、status_code、headers 和 URL，因此能看到“302 设置 Cookie → GET 携带该 Cookie → 200”。无需额外读 metadata 才获知这些事实。原始凭据仍只保留在既有受控原始证据中。

**定向验证**

| 范围 | 结果 |
| --- | --- |
| 新增本地协议测试 + 原 structured_http + HTTP 契约 | 25 通过，10.42 秒 |
| Executor 原重定向、会话 Job、结构化 Job 文件 | 2 通过、4 跳过；跳过项依赖未启动的既有目标 fixture，不计为通过 |
| 新增实际 Executor API 工件链测试 | 1 通过，2.52 秒，artifact-chain.xml |
| 修改文件 Ruff | 通过 |
| 产品文件及两个测试文件定向 Pyright | 0 errors/warnings |
| UTF-8 无 BOM 检查 | 754 文件通过 |

覆盖首次设置两个 Cookie、真实 jar 后续发送、不同显式 Cookie、多值头、响应 Basic/请求 Bearer 不进入新增模型反馈、302/303/307 的 Location/方法/Cookie 传递、不跟随重定向、带重复及转义查询串的 URL，以及原响应体 SHA-256。新增工件测试最初用错下载路由而返回 404，改为既有 /artifacts/{job_id}/{name} 后通过，未改产品路由或断言。没有运行全量回归。尚未用真实模型检验反馈是否缩短探索时间；任意服务端正文回显凭据仍沿用原有正文脱敏能力，不承诺识别任意改写的秘密。

**部署与保留**

部署前核对：三个 Run 均 paused、无可调度 Run、Kali active_jobs=0。数据库与工件备份完成：data/backups/http-response-feedback/20261104T143433054808Z。此次备份未做恢复演练。

已构建并部署 Executor wheel，新发布 /home/kali/rexak-agent-executor/releases/20261104T143730896998Z；24 个已安装文件哈希一致，身份 kali-01，启动实例由 2268770-6c37d7e87528 变为 2545606-24b37a753ef1，active_jobs=0，pip check 通过，见 kali-deployment.json。

原 start-workbench.cmd --no-browser 已重新完整启动 API 与 Runner。首次重启遇旧进程未释放启动锁的 PermissionError；确认无可调度任务后，清理限定 PID 的旧控制进程并重试成功。未修改启动器。Pi Worker 未修改或重启。部署前后全部业务表计数、三个暂停 Run 状态指纹及 .env 哈希一致，见 preservation.json。服务保持运行。

修复到此结束；真实 CTF 效果由用户后续测试。
