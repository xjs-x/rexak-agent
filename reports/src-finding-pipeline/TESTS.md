# 测试与验收记录

测试时间：2026-11-29 至 2026-11-30（Asia/Shanghai）。均在本仓库；数据库测试由随机隔离 fixture 创建库与临时工件。真实模型和桌面入口另用新建隔离数据库，不恢复历史 Mission。分批结果不相加冒充一次全量。

| 范围 | 实际结果 | 证据 |
|---|---|---|
| uv sync --frozen --all-packages --group dev | Checked 122 packages，无依赖修改 | 工具执行记录 |
| 初轮定向 | 28 通过、2 失败；修正夹具 owner 和旧标题兼容 | targeted-a.log / 原始字节 |
| 旧报告后续兼容 | 31 通过、1 失败；补回图片标记的安全转义 | targeted-b.log |
| 定向 + P1 首次联跑 | 41 通过、2 失败；新测试遗留的 Mission 被全局调度认领，修正测试自身收尾 | targeted-d.log |
| 定向 + 四项 P1 + Catalog + 旧弱点契约 | 43 通过 | targeted-e.log、targeted-final.log |
| 最终边界补强定向 | 28 通过；含 Worker 身份、确认修订过期、长断言与 Markdown 注入 | targeted-seal.log |
| Python 第一轮完整 unit/integration | 1471 通过、3 跳过、6 未选；836.33s | full-python.log |
| Python 最终完整 unit/integration | **1475 通过、3 跳过、6 未选、0 失败；945.80s，exit 0** | full-python-final.log |
| 恢复测试 | 46 通过，72.22s | recovery.log |
| Worker build / npm test | 构建通过；65 通过、13 跳过、0 失败 | worker-build.log、worker-tests.log |
| Worker 原生 PostgreSQL 全组 | 两座独立临时数据库（普通/故障 DDL）补跑：78 通过、0 跳过、0 失败；27.84s；两库已由脚本收尾 | worker-postgres.log、worker-postgres-result.json |
| Web build / Vitest | 构建通过；17 文件、85 测试通过 | web-build.log、web-tests-final.log |
| Pyright | 0 errors / 0 warnings | pyright-seal.log |
| 修改范围 Ruff | All checks passed；初次验收脚本的 import 问题已修正 | ruff-seal.log |
| 编码 | 941 个文件通过 UTF-8 无 BOM、无替换字符与乱码检查 | encoding-seal.log |
| 原桌面入口 | start-workbench.cmd，api-only / no-recover，独立端口及合成库，退出码 0 | desktop/launcher.log、launcher-result.json |
| 原生 Edge 界面 | 查看 confirmed/candidate、结构化详情、Worker/Attempt/事件、证据角色、复核方式、报告正文；点击前端生成 v2，v1 保留历史 | desktop/finding-ui.txt、report-preview-ui.txt、versions-ui.txt |
| 报告导出 | 浏览器导出触发附件；用户已确认导出正常。Markdown/HTML 原件保留在实验目录 | live-001/report-v1.md、report-v1.html |
| Executor 只读验收 | 真实 capabilities 身份为 kali-docker-01；哈希与 boot 最终复查见环境记录 | executor-capabilities.json |

## 真实模型实验

live-001 使用既有百炼 deepseek-v4.1-flash-1017 绑定、官方 Main Runner、真实 Pi/A2A、实际 Kali 命令、PostgreSQL 和 CAS。没有目标 HTTP 请求，程序只处理本地合成订单。

- Worker 完整读取 832 字节原程序，实际写入独立工作区并核对 SHA256；原样运行 Python。原生输出和独立 harness 留下基线、变异和负对照，以及真实 Operation/output_ref。
- Worker 通过 report_finding 上报两条不可变候选；Main 发现、回读原事件和原件，登记并修订两条正式 Finding。
- Main 实际调用：delegate_task 1、query_findings 4、read_artifact 9、record_finding 4、review_finding_evidence 4、generate_report 1。这里 read_artifact 含报告回读，不能全部当作独立测试。
- 单条跨身份读取：confirmed，第 3 版；Verification 627485cf-f463-4d9a-924c-4febfc34e808，8 条原件 text_contains 断言满足，方式明确为已有证据复查。
- 未执行的批量导出：candidate，第 2 版；inconclusive Verification 明确缺少执行证据、证明/对照和 supported_impact，没有错误升级。
- Main 生成报告 v1，Mission completed。两条历史 Worker 来源及全部 84 个 Artifact 重新校验通过；实际 stdout 中程序哈希等于输入原件哈希。
- 初版实验判定 false 是验收器将带标签日志当作完整 JSON 造成；保留 result-initial.json。result.json 的 post_run_evidence_audit 记录按真实原件逐行复核的依据，未改写领域记录。
- 实验没有实际创建 Work Item（来源 work_item_id=null，不编造）；内联 Work Item/Attempt 的归属由真实领域服务集成测试另行证明。
- 最终代码再跑同一合成任务，live-final 直接 passed=true：Mission completed，1 条 confirmed（第 2 版）、1 条 candidate（第 2 版）、报告 v1。88 个 Artifact 和两条 Worker 来源复查通过。Main 实际调用 delegate_task 1、query_findings 6、read_artifact 5、record_finding 4、review_finding_evidence 3、generate_report 1，见 audit.json 与 main-tool-activity.json。

## 限制及未选测试

完整套件以 `-m 'not real_model and not real_executor'` 运行；六个既有真实标记未选，不算通过。真实模型/Executor 小实验另行执行，不能替代全部真实标记场景。三个 skip 是缺少可选 tsec_benchmark、Windows 两项符号链接权限。Worker 默认运行的 13 个 skip 是未设置测试数据库；已使用 REXAK_TEST_DATABASE_URL 与独立 REXAK_TEST_DDL_DATABASE_URL 补跑，全部通过。

Web 首轮新增组件测试遗漏 jsdom 声明，出现 document is not defined；补充后 85 项通过。构建保留既有大 chunk 提示。一次定向命令误写不存在的 integration/test_tool_catalog.py，未运行测试（targeted-c.log），后纠正为 unit/test_tool_catalog.py。

本实验确认成果链路与误确认边界，不代表真实 SRC 成功率、自动语义判定能力或平台接受率提高。模型最终自由文本仍可能出现过程草稿，须以结构化成果、复核记录和报告为准；本轮未扩展模型响应处理架构。

最终代码的 18 个实现/测试文件与 source-manifest.json 冻结指纹一致；全量结束后未再修改功能代码。收尾仅更新报告及状态文档。完整套件的 62 条 Pydantic 测试夹具序列化提示保留，不是测试失败。diff-check.log exit 0，只有既有文件的 CRLF 归一化提示。
