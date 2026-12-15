# 测试记录

测试均在 C:/xjs/rexak-agent，数据库由tests/conftest.py随机创建，不写日常库。各分批结果不能相加当一次全量。

| 命令/范围 | 实际结果 | 日志 |
|---|---|---|
| uv run pytest tests/integration/test_architecture_p1.py（初始四项） -q | 4 failed，两个sleep交错/unknown取消/旧Run存活 | red.log |
| 同测试的inline用例，临时恢复旧读取筛选后运行，finally恢复修复字节 | 1 failed（正确工作身份漏查） | red-inline.log |
| P1+MCP inline+sleep boundary | 8 passed/30.37s | green-final.log |
| P1+MCP inline+sleep boundary+Operation双连接准入 | 10 passed/39.30s | targeted-final.log |
| 补充Main/Worker叶子归属后同组 | 11 passed/32.95s | targeted-owner.log |
| 最新P1组含后继官方图/Checkpoint | 8 passed/35.16s | checkpoint-final.log |
| uv run pytest tests/unit tests/integration -q -m 'not real_model and not real_executor' | **1460 passed /3 skipped /6 deselected /56 warnings，951.43s，exit0** | full-production.log |
| uv run pyright | 0 errors /0 warnings | pyright-final.log |
| uv run ruff check（FILES.md九个Python文件） | All checks passed | ruff-final.log |
| uv run python scripts/check_encoding.py | 933文件通过 | encoding.log |
| git diff --check（本轮范围） | exit0，仅CRLF归一化提示 | diff-check.log |
| uv sync --frozen --all-packages --group dev | Checked122 packages，无依赖变更 | dependencies.log |
| worker: npm run build；npm test | tsc通过；65 passed/13 skipped/0fail | worker.log、工具输出 |
| web: npm run typecheck；npm run build；npx vitest run | 类型/构建通过，16files/84tests通过；保留既有chunk警告 | web-build.log、web-tests.log |
| 原work.architecture_delivery.main，执行时仅将报告路径定向本目录 | 原start-workbench入口exit0，真实Edge发现/目录成功，0页面错误，日常DB不变；27个Executor文件哈希一致、boot保留 | desktop.log、desktop/delivery.json |

桌面验收为隔离端口/数据库、api-only/no-recover，不恢复历史任务，不声称替其他既有进程热更新。既有Kali活动任务保留。

## 失败及证据限制

- green-r1：抽取共享SQL漏局部import导致3失败，已修复；green-r2为7通过。
- green-r3：控制测试只写submit_control，没有像真实API把Run转cancelling，误入供应商配置分支，1失败/7通过；改真实control_mission处理函数后通过。
- red-inline开始的两次测试准备命令因CRLF字节匹配失败，均未改文件或运行用例；改用统一读取后得到真实1失败，原始源码按字节恢复。
- 编码命令一次误在web工作目录引用根路径，未执行；根目录重跑成功。
- 首轮范围Ruff/类型检查的测试格式、middleware泛型及Optional断言已修正，最终日志覆盖当前通过结果；中间记录ruff-r1、pyright-r1/r2保留。
- 首次全量full.log收集早于补充的归属/替换回归，作为阶段记录；中间full-final.log=1460 passed/943.05s；最终按sleep限定归属后，以full-production.log为准。后继Checkpoint强化断言另以checkpoint-final.log验证，生产代码一致，不相加。
- 真实模型第一轮live-sleep发现Worker MCP被误计为Main END叶子，运行recovering，保留失败；修复身份筛选后再做live-sleep-fixed。恢复/取消该隔离实验不涉及日常Mission；未自动重发MCP副作用。
- 本轮没有以模型调用次数声称效率或成本改善。

## 最终补充结果

- full.log：1458 passed/3 skipped/6 deselected，871.62s，阶段代码；不算最终结果。
- full-final.log：1460 passed/3 skipped/6 deselected，943.05s，阶段代码；不算最终结果。
- full-production.log：1460 passed/3 skipped/6 deselected，951.43s，exit0，最终生产源码。3个skip为可选tsec_benchmark缺失和Windows符号链接权限；6个真实标记未选。56条既有Pydantic夹具序列化警告保留。
- `uv run python -m work.architecture_acceptance --real-model --case sleep --output reports/architecture-p1-fixes/live-sleep`：首次失败，Main recovering，随后仅取消该隔离Mission收尾；1Run、2Worker完成、6次Main调用，原件保留。
- 同命令输出live-sleep-fixed：**passed=true**，Mission completed，3Run、2Worker completed，76个sleep+activeWorker采样，14次Main调用；6分钟内完成。真实MCP和Pi/A2A均实际执行。
- 最终源码九个Python文件与manifest指纹一致。收尾只更新报告及implementation-status文档，未再修改功能代码。
