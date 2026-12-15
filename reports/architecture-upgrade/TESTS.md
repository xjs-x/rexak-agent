# 测试记录：最终交付结果

2026-11-29。以下为最终状态；下方历史分批记录保留，不能相加当作一次完整回归。

| 检查/命令 | 最终结果 | 日志 |
|---|---|---|
| `uv sync --frozen --all-packages --group dev` | 122 packages 检查完成，无更新版本 | dependencies-final.log |
| `uv run pytest tests/unit tests/integration -q -m 'not real_model and not real_executor'` | **1452 passed, 3 skipped, 6 deselected, 56 warnings；687.23s** | python-complete-final.log |
| `npm run build` + `npm test`，worker目录 | tsc通过；65 passed /13 skip /0 fail（共78） | worker-delivery-final.log |
| `npm run typecheck` + `npx vitest run`，web目录 | 16 files、84 tests passed | web-delivery-final.log |
| `npm run build`，web目录 | 通过；保留既有>500kB chunk警告 | web-build-delivery.log |
| `uv run pyright` | 0 errors /0 warnings | pyright-complete.log |
| `uv run ruff check <current-manifest中的66个Python文件>` | All checks passed | ruff-complete.log |
| `uv run python scripts/check_encoding.py` | 932文件通过，UTF-8无BOM/替换字符/乱码 | encoding-complete.log |
| `git diff --check -- <本轮范围>` | exit0；仅保留CRLF归一化提示 | diff-check-complete.log |
| OpenAPI导出/Worker trace契约对照 | 两项内容对照均为true，未改写生成文件 | openapi-verified.json、contracts-final.log |
| `uv run python -m work.architecture_delivery` | 原入口exit0，真实Edge MCP/目录通过，0页面错误，日常DB不变、Kali27哈希一致、boot保留 | desktop-delivery-final.log、desktop/delivery.json |

完整单/集成套件使用本次随机PostgreSQL和临时数据目录，不向日常库写测试数据。3个skip为可选tsec_benchmark缺失及两个Windows符号链接权限条件；6个真实环境标记用例未选，不计通过。真实模型与Kali验收另见下表。

| 独立真实验收 | 实际结果 | 证据 |
|---|---|---|
| `uv run python -m work.architecture_acceptance --real-model --output reports/architecture-upgrade/live-r1` | AB三组完成；随后C材料构造缺source_operation_id导致脚本失败，该错误保留并修复；未重跑已完成AB | live-r1/live-results.json、live-r1.log |
| `... --case c --case d --output reports/architecture-upgrade/live-cd-r2` | C两组成功、D静态成功；动态目录分页参数缺Schema边界导致失败，保留 | live-cd-r2.log |
| `... --case d --output reports/architecture-upgrade/live-d-r3/r4/live-d-final` | 针对真实发现的分页、关键词全词AND、冗余回执逐次修正；最终两组成功但动态总输入增加 | live-d-final/live-results.json、EXPERIMENTS.md |
| `uv run python -m work.inline_creation_live --real-model --scenario capability --output reports/architecture-upgrade/full-runtime/acceptance.json` | 真实Main亲自执行、Pi/A2A/真实Kali、inline与独立Work Item均completed | full-runtime/acceptance.json、extra-proof.json |
| `... architecture_acceptance --case sleep --output .../live-sleep` | **失败**：53个sleep采样、仍1个Main Run、24次模型调用；不能以自述冒充休眠 | live-sleep/sleep-tool-proof.json |
| 同命令输出到live-sleep-fixed | **通过**：3个Main Run、58个采样、两个Worker完成、Mission completed、Main13次模型调用 | live-sleep-fixed/live-results.json |

官方SDK/原生专项并不依赖真实模型：mcp-final-r2为24 passed（96.08s），inline-mcp-r1为4 passed（18.06s），resources-only为5 passed（22.92s）、长名SDK最终6 passed（23.19s），sleep-boundary-r2为14 passed（18.25s），graph-regression-final为15 passed（29.03s）。它们均已进入最终完整套件，不能再加到1452上。

## 关键失败及结案

- 第一轮全量1443通过/2失败：运行期间契约变更造成父Python与新TS子进程版本混合，不能作为最终一致版本；之后已冻结并完整重跑。
- 第二轮1443通过/4失败：未知MCP宿主反复投影撞同一结果Artifact主键，并影响后续全库对账；已重用不可变结果，拒绝改写。旧graph脚本供应商直接调用已延迟工具，已先通过目录加载，单独15项和完整套件通过。
- 工具动态装配在Pi prepareRequest阶段更新太晚；改为prepareNextTurnWithContext，原生测试确认下一请求Schema与执行处理器同步；压缩先重放tool deltas，避免丢声明。
- OperationRegistry忽略仓储created导致竞争者误准入，真实双连接竞争用例复现并修复replayed标记。
- 新trace的CAS篡改夹具复用同字节污染其他测试，现源正文加独立UUID；生产读取仍验证SHA并返回明确覆盖限制。
- SDK应用ValueError曾被AnyIO包成ExceptionGroup，连接辅助层先退出SDK任务组再抛原错误；HTTP测试Host按实际端口修正，没有放宽生产SDK的Host限制。
- resources-only服务缺tools capability时不再调用tools/list；使用官方低级SDK服务实测发现与读取。
- 超长MCP名称SDK专项最终6 passed /23.19s（mcp-names-final.log）。首轮5 passed/1 failed /23.30s，调用本身成功，断言误用了不存在的ToolOperationRow.arguments；现验证实际返回、账本长度和完整原名来源。复测覆盖了同名原始stdout文件，因此首轮只有此计数与原因记录，不能称其完整失败日志仍在。
- 首轮桌面浏览器locator命中两个设置按钮；限定banner后通过。只是验收脚本选择器修复。
- 首次sleep专项指定不存在test_agent_factory，0收集，未计通过。随后14项专项与最终全量通过。
- Pydantic测试用SimpleNamespace的序列化警告、Vite既有chunk警告保留；未借机清理无关历史风格。

## 历史分批日志

# 测试记录

本轮所有集成测试必须使用 tests/conftest.py 的随机独占 PostgreSQL 和临时数据根；真实模型/Executor 另外明确标记。保留失败日志，不对日常库写测试数据。

## 基线

- 既有 consistency 验收 1424 passed / 3 skipped / 6 deselected 属历史结果，本轮不计。
- 本轮测试待执行；未验证部分不标完成。

## 阶段 1 实际记录

- 基线：inline_creation + external_skill_assembly + worker_progress：20 passed / 17.77s。
- phase1-python-r2：32 passed / 1 failed。新增查询原先复用 visible_evidence 时 SQLAlchemy 自动关联移除了子查询 FROM，现显式 correlate(ArtifactRow) 修复。
- r3/r4：保留失败。三个新 Schema 使 16K 合成 Pi 提早压缩；合成供应商用当前 tool-result 数生成 ID，压缩后复用 ID 导致409，随后丢失较早代码片段。夹具改独立递增 ToolCall ID；Worker 统一单个查询契约后原证据链恢复。不把这项失败说成性能改善。
- r5/r6：33 passed / 1 failed。单独 native trace 测试通过 1 passed /16.27s；整组失败进一步定位为本轮篡改原件测试污染共用 CAS，后续夹具用同字节重建却复用损坏文件。已使测试源正文具有独立 source UUID，最后整组复测日志 phase1-python-final.log（以实际尾行核对，未完成前不能计通过）。
- Worker tsc/build 通过；evidence.test.ts 3 passed；Web tsc 与 Vite build 通过，保留既有大 chunk 警告；Web 新过程搜索 Vitest 1 passed（最初缺 jsdom 注解失败已修复）。
- Pyright 0 errors /0 warnings（phase1-pyright-r2.log）；Ruff 修改范围首次导入排序问题已自动修复（phase1-ruff-r2.log）。编码901文件通过（phase1-encoding.log）。最终编辑后需再核对静态检查。
- 尚未全量回归、真实供应商协作、桌面入口/Kali核对；不得声称完整项目已验收。

## 续研后结果
- phase1-python-final.log：34 passed，34.03s。
- phase23-python.log：26 passed，1 failed，60.69s。失败仅目录测试把供应商Schema（省略title/description）与Pydantic原schema全等比较；官方多轮调用/恢复/隐藏拒绝均通过，断言已修正。
- mcp-protocol-r3.log：3 passed，20.15s。包含真实SDK stdio、原件/资源、写入后退出unknown不重发，以及SDK HTTP对FastAPI认证/领域读取/资源/控制受理。测试使用旧HTTP别名有1条弃用警告；生产连接已用canonical streamable_http_client。
- MCP初版失败保留：bare dict返回无structuredContent，测试服务改typed dict；SDK上下文会把自有ValueError包成ExceptionGroup，现先关闭任务组再原样抛出应用校验错误；HTTP测试无port的Host不在SDK默认allowlist，按真实8770地址修正，不放宽生产Host限制。
- Worker/Web tsc于本轮对应改动后通过；后续新增Skill/metadata字段须最终再检查。完整回归、真实供应商效果对照与部署尚未开始。

## 08:28 当前落点
- 修复显式sleep前完整回归：python-full-final.log=1449 passed,3 skipped,6 deselected,697.34s；r2的4个失败已修复或旧夹具已适配，graph专项15 passed/29.03s。
- 新MissionSleep专项sleep-boundary-r2.log：14 passed/18.25s。sleep-boundary-r1.log为错误指定不存在test_agent_factory导致0收集，不算通过。
- 最新Pyright pyright-after-sleep.log：0 errors；encoding-after-sleep.log：930文件通过；ruff-sleep.log范围通过。
- 修复后整组python-after-sleep-final.log正在后台运行（exec16155）。真实live-sleep-fixed.log后台运行（exec68172），已见首个Main Run结束日志，最终需多Run/Worker继续与passed核对。不要重复成功的AB/CD或full-runtime。
- 新内联MCP inline-mcp-r1.log=4 passed/18.06s；原生未知效果、MCPClient/Server、旧委派mcp-final-r2.log=24 passed/96.08s。
- 桌面delivery.json真实UI无异常，exit0，dailyDB unchanged=true，Executor27 hashes=true、boot_preserved=true。首轮浏览器locator歧义失败记录desktop-delivery.log保留；r2限定banner后通过。
