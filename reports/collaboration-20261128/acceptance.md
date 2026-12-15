# 自主协作与任务台交付验收

本轮完成进度查询、内联发现证据归属、协作工具说明及任务台修改。正式多智能体验收使用官方 Runner.serve、独立 PostgreSQL、API、真实 Pi Worker 和本地 Kali Executor。Work Item 继续可选，原有上下文投影、缓存及压缩源码保持本轮未编辑状态。

## 当前架构与根因

Mission 承载长期目标，Main Run 承载一次决策阶段。直接 Delegation 可以独立工作。Work Item 保存可交接的目标，Claim 表示责任，关联 Delegation 复用为实际 Attempt，Operation 与 Artifact 保存真实操作及来源。内联执行沿用宿主上下文，同时建立独立的操作归属。

旧查询只有最新一条 finding、最近宿主操作及 A2A 状态。它无法同时说明多条阶段成果、交付回执和当前内联归属。发现存在与宿主结束可以分别发生，候选结果和交付回执也无法直接证明原目标满足。

内联证据缺陷已复现。report_finding 原先固定读取宿主输出集合，后端也只接受宿主 Operation 的输出引用。现在按当前活跃绑定读取输出，并由控制端查找宿主名下的活跃内联 Attempt 后校验。宿主证据读取权限继续由宿主校验。事件仍使用宿主可靠通道，同时保存真实执行来源，来源文件保持原 Artifact 身份。

## 后端与工具修改

- src/agent_workbench/domain/worker_progress.py 和 tools/delegation.py 增加每页最多八条候选发现、时间、逐条交付时间、证据引用、来源身份、完成要求、宿主结果工件、活跃内联工作和分属宿主及内联执行的近期操作。findings_after 和 next_after 支持继续读取，详细工具历史继续使用原分页。原目标满足程度保留 unknown，Main 自主判断。
- contracts/collaboration.py、domain/collaboration.py 和 worker/src/collaboration.ts 增加可选工作归属。控制端校验活跃宿主关系，拒绝把内联输出冒充宿主输出。候选标记始终保留。
- worker/src/remote-tools.ts 和 pi-runtime.ts 让 finding 在调用时取得当前归属的输出集合。宿主最终结果继续只汇总宿主自己的输出。
- worker/src/work-items.ts 校准既有工具说明。创建的最小参数为 action 和 objective，默认认领，后台可能随后独立启动。claim 只认领责任，activate 绑定当前上下文，finish 只结束指定内联项。原目标内的连续工作仍可直接执行。
- contracts/delegation.py、api/delegations.py 增加 Mission 及工作归属和独立于历史分页的活跃委派列表。成果页的内联发现显示对应工作目标与来源。
- domain/work_items.py 的既有尝试投影补充内联激活和宿主关系，供界面准确显示当前归属。

没有新增持久化表、任务状态、规划器、评分器或自动拆分规则。工具权限、幂等、取消结算与证据校验继续沿用原机制。

## 前端任务台

原工作台入口更名为任务台。Main 独立区域显示当前状态，整体目标和最近判断可以展开。协作区域合并直接委派及正式工作，关联尝试只作为工作卡的执行来源，单纯认领不会隐藏宿主。可切换进行中、等待处理、问题、完成及取消记录。展开后可以读取目标、来源、阶段发现、交付时间和证据文件。

同一上下文进入内联项时，该项显示执行，宿主显示等待。deactivate 后恢复宿主展示。直接委派按 Mission 关联，长寿命 Worker 不受最近 Main Run 列表限制。活跃记录独立于历史分页，刷新会更新已载入的旧页，避免旧任务一直停在执行状态。最终计数使用去重后的工作卡。

修改涉及 web/src/App.tsx、api/client.ts、api/generated/schema.d.ts、pages/TaskWorkspace.tsx、pages/taskPresentation.ts、pages/taskReads.ts、shell/shell.css、console/useWorkbench.ts。OpenAPI 类型由实际应用生成。最后一项修复来自浏览器观察，已有轮询成功后恢复连接标记，防止事件流中断后仍持续显示服务不可达。

浏览器实际核对了桌面和 390×844 窄屏。窄屏 document.scrollWidth 等于 390，没有横向溢出。完成项和取消尝试分别保留，普通界面使用任务、助手及用户可读状态。成果页的内联候选发现显示已送达，点击来源文件实际显示 LOCAL_INLINE_EVIDENCE_OK 和 EXIT_CODE=0。截图见 taskboard-desktop.png、taskboard-mobile.png 和 inline-source-preview.png。模型撰写的原始回执仍可能包含技术字段，可通过结果记录查阅。

## 正式真实模型验收

模型为 bailian / deepseek-v4.1-flash-1017，沿用现有绑定与生产参数。正式证据位于 runner-serve/live.json 和 runner-serve/trace-summary.json。Main 使用官方 Runner.serve，包含后台工作调度、Mission 事件、A2A、真实 Pi 与本地 Executor。

| 观察项 | 正式结果 |
|---|---|
| Mission | 自然协作与能力链路两个均 completed |
| Main | 22 次真实请求，均有用量回传 |
| Worker | 38 次登记尝试，37 次有用量回传，1 次取消的消耗未知 |
| Main 工具 | delegate_task 4、get_delegated_task 5、wait_delegated_task 7、list_work_items 3、read_artifact 2、set_mission_state 2，另有本地归档与图资料工具 |
| Worker 工具 | bash 8、read 1、read_evidence 2、graph_overview 1、work_item 15、report_finding 4、write 3、list_evidence 1 |
| 发现交付 | 自然场景 2 条、能力场景 2 条，4 条均有 Main 交付回执，均保留候选信任等级 |
| 自然建项 | 0，两个局部目标均直接完成，符合连续纸面核对的任务边界 |
| 能力建项 | 共 4 项，最终 1 项独立执行完成、1 项内联完成，另外 2 项取消尝试保留 |
| 内联证据 | 两个输出引用的 Operation 真实归属内联 Attempt，均区别于宿主，文件 SHA-256 校验通过 |
| Main 用量 | 已知输入 860,986、输出 18,662、缓存读取 770,304 tokens |
| Worker 用量 | 已知输入 360,559、输出 19,662、缓存读取 310,016 tokens，取消尝试另有未知消耗 |

内联文件复核记录见 inline-evidence-audit.json。正式 Main 的 read_artifact 没有出现孤儿工件响应，浏览器也读出了同一执行输出。真实调用证明本地协作能力链路可用，模型能把阶段候选与执行完成分别处理。自然场景中的零建项不用于推断宽任务下的分工效果。

### 保留的问题与失败尝试

创建后独立调度与当前 Worker 的下一次 activate/release 确实可能竞争。正式场景保留了归属改变后的拒绝及取消尝试，模型最终取得了新的内联完成结果。没有把被取消的两项计为成功，也没有把创建后后台已接手时被拒绝的 release 解释成成功回执。显式 claim 的并发与释放语义另由 PostgreSQL 集成测试覆盖。

初始两次环境启动读取旧虚拟机地址，在模型调用前失败。随后使用本地 Kali 配置。第一次模型实验父子工件目录不一致，保留为行为与用量观察。修正目录后的第二次实验通过 step 驱动，Main 完成时尚留一个 queued 项，因此不能作为后台调度完整验收。正式样本随后改用 Runner.serve。上述试验均保留数据库、调用与工件。

所有发生过模型调用的试验合计 Main 74 次、Worker 91 次登记尝试。已知 Main 输入 3,380,964、输出 69,228、缓存读取 3,025,536 tokens。已知 Worker 输入 888,833、输出 62,097、缓存读取 754,560 tokens，另有一次取消尝试用量未知。该合计包含夹具有缺陷的早期实验，不能用作正式成功率统计。

本轮没有设置调用次数或任务总时长上限。真实模型能力测试明确提出了内联及独立交付要求，因此它证明能力可用，模型自然选择建项的效果仍需其他任务样本。

## 回归与部署

| 实际检查 | 结果 |
|---|---|
| uv sync --frozen --all-packages --group dev | 完成，移除了锁文件之外的可选 tsec-benchmark 安装 |
| uv run pytest tests/unit tests/integration -m "not real_model and not real_executor" -q --tb=short | 最终冻结回归 1410 passed、3 skipped、6 deselected，627.97 秒 |
| PostgreSQL 定向测试 | worker_progress、work_item_continuity、task_pagination 共 11 passed，包括 10 条发现的分页、跨归属拒绝、100 条之外的活跃工作 |
| Worker 原生数据库测试 | 72 项中 71 passed、1 skipped，跳过的是原有 schema 故障注入用例 |
| Worker TypeScript | tsc 构建通过，最终归属工具定向测试另行通过 |
| Web TypeScript、Vitest、Vite | 类型检查及构建通过，最终 Vitest 14 文件、82 passed |
| 真实 Node/A2A/Kali 内联受控脚本 | 1 passed，覆盖切换及执行身份，模型为脚本替身 |
| Main 休眠后的真实 Executor 工作链路 | 1 passed，模型为替身，和正式真实模型样本分别记录 |
| Ruff src tests migrations、Pyright | 通过，Pyright 0 errors |
| 全仓 Ruff | 26,283 项问题，保留完整日志，不进行无关的历史目录清理 |
| UTF-8 编码检查 | 通过 |
| 原桌面 start-workbench.cmd | 隔离库、API-only、no-recover smoke 成功，数据库、SSH、Executor、A2A 检查通过 |
| Kali 已安装源码 | 27 个 Python 文件与本地哈希全部一致，保留现有启动实例 |

三项 Python 跳过分别为可选 tsec_benchmark 缺失和两项 Windows 符号链接权限测试。六项真实环境测试单列执行，不能将其列入 1410 项。主要日志位于 work/collaboration-python-frozen.log、collaboration-focused-final.log、collaboration-worker-db.log、collaboration-web-final.log、collaboration-real-inline.log、collaboration-real-executor.log。启动与哈希证据见 desktop-launcher.log 和 executor.json。

日常库只读核对仍有 4 条 recovering、26 条 paused Run，本轮没有恢复这些历史任务。隔离进程的启动不等于日常服务已重新加载，原入口的隔离启动检查与正式样本已经覆盖新版本。没有 commit、push、历史任务恢复或外部目标操作。

## 最终判断

A. Main 的查询已能够读取候选上报、交付回执、宿主执行、内联归属和结果入口。是否满足原目标仍由 Main 结合证据裁决。

B. Worker 的建项、默认认领、独立执行、内联执行与重要发现上报已经实测可用。创建与后续切换间的竞争仍属现有接口语义，调用拒绝和取消记录保持可见。

C. 内联输出及 finding 的来源已通过真实模型、真实 Kali、数据库归属和文件哈希核对。

D. 任务台合并直接委派与正式工作，保留 Main 独立区域，分页和活跃项读取已通过定向及前端回归，桌面及窄屏已实际浏览。

E. 正式 Main → Runner.serve → Mission → A2A → Pi → Executor/Artifact → finding → Main 链路通过本地合成材料验收。长期任务质量提升和更宽任务下的自然分工效果仍未由本样本证明。

F. 保持既定架构，新增内容集中于只读投影、已有证据归属及界面展示。没有新增模型行为门槛或第二套任务管理系统。
