"""Generate bounded audit reports from read-only snapshots; exclude file bodies."""
import json
import os
from pathlib import Path

root = Path(__file__).resolve().parent
records = {}
for line in (root / 'vps-records.private.jsonl').read_text(encoding='utf-8-sig').splitlines():
    records.update(json.loads(line))
chain = json.loads((root / 'chain.private.json').read_text(encoding='utf-8-sig'))
worktree = 'C:/Users/HP/.codex/worktrees/ctfy-attachment-handoff/rexak-agent'


def write(name, text):
    (root / name).write_text(text.strip() + '\n', encoding='utf-8')


write('root-cause.md', '''# CTFy 附件交接根因（2026-11-19）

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
''')

lines = ['# 真实 Run 轨迹', '', '所有下表时间为 UTC；北京时间加 8 小时。', '',
    'Run：ddf758eb-49ff-4fca-825a-ca136326c0ed；Session：b22157a2-9100-452f-acc6-17734401c63d。',
    '开始：2026-11-19 02:32:10.605686 UTC（10:32:10 北京时间）。Challenge：AUTHORED-CDB35578。', '',
    '| 时间 UTC | ToolCall ID | 工具 | Operation ID | 状态 | Kali Job ID |', '|---|---|---|---|---|---|']
for row in records['operations']:
    lines.append('| ' + ' | '.join(str(row[k] or '') for k in ['created_at','tool_call_id','tool_name','operation_id','status','job_id']) + ' |')
lines += ['', '关键下载：call_89b92d6d6ec84db7b93150aa / operation 924865c3-4d98-4a9c-ae92-6f6ce84cb676；02:36:26.206969 tool.completed 成功。',
    'Main 随后 read_artifact(offset=0,limit=1200)，并调用 write_file/run_command 重建其他小文件；没有 materialize_attachment 调用。',
    'Worker：0694a77a-e415-5785-bd42-e3a75bc4ed71；A2A Task：bc810664-b45b-446e-9842-cdcc71e446a6；成功委派 ToolCall：call_0eecac5f100a4583868f2f64。',
    'Worker 02:47:51.183364 UTC 已失败：Pi context capacity exceeded (input_bytes=327539, estimated_input=109180, input_budget=98304)。后续 Main 仍继续运行；不是等待死锁判断。',
    '本表为读取时快照，后续真实比赛继续产生记录不属于审计动作。']
write('run-trace.md', '\n'.join(lines))

write('artifact-chain.md', '''# MCP → Artifact 字节链

download_instance_attachment → CtfyMcpClient.call_tool → ctfy_call_tool → _save_response → ArtifactStore.write_bytes → app.artifacts。
MCP 返回 content[text] 与 structuredContent；文件字段 filename/size/encoding/content/note。两份内容经 JSON 解析完全相同。不是二进制 HTTP 文件体，UTF-8 文本被 JSON 转义并重复表达。

Artifact ID：5eeca6bf-57a4-410c-9599-7fdde1c64f88。
相对键：00/007d8982faa1a8351a0c7eb5d4ce026ac3e1921d72f9c7762e9aca500a368341。
JSON：194003 字节，SHA-256 007d8982faa1a8351a0c7eb5d4ce026ac3e1921d72f9c7762e9aca500a368341，实际读取哈希等于 DB，truncated=false。
JSON structuredContent.content 以 UTF-8 编码：77768 字节，SHA-256 adf77ea68dc66a3e4741cde31e8ea378dba7cb2cda8b3bbdd8ea2c46d2127324。平台 size=77768；XML 根为 project，完整解析成功。只做通用 XML 完整性检查，没有分析题目逻辑。

194003 是保存的 MCP 工具响应 JSON 大小，77768 是其中附件内容长度。没有用模型重新输出文件，没有对原数据做换行修正或 unicode_escape 再解码。尚无独立的远端附件校验和可对照。

Main 返回 content_preview 至多 6000 字符及完整 artifact_refs；预览 truncated=true 不表示原 Artifact 截断。read_artifact 与 Worker read_evidence 读取的是脱敏视图，不是文件传输机制。现有响应层还会替换平台 token；本附件两个表示相同且解码长度匹配，但不能把这一响应存档策略当作所有二进制附件的原件保证。

修复保留响应 Artifact，同时将验证后的文件内容写入同一 CAS 并绑定 Session AttachmentRow，返回 attachment_refs；不另建存储。UTF-8 严格编码，base64 严格解码，拒绝未知编码、大小/哈希不一致、截断、路径型文件名。来源 operation 和 response_artifact_id 留在附件 metadata。
''')

write('worker-kali-handoff.md', '''# Worker / Kali 交付与隔离

API PID 202840、Runner PID 202842、Node Worker PID 202886 的真实 cwd 均为 /opt/rexak-agent；前三者宿主 UID/GID=999/982。服务启动于 2026-11-19 10:29:55 CST。API/Runner 分别 python -m agent_workbench.cli api / runner；Worker 父入口 scripts/start_ultra_worker.py，Node 使用 /opt/rexak-agent/worker/dist/server.js。

PostgreSQL：127.0.0.1:55432/rexak_workbench，容器 rexak-tpctf-postgres；只读连接强制 default_transaction_read_only=on。WORKBENCH_DATA_ROOT=/var/lib/rexak-workbench；Artifact=/var/lib/rexak-workbench/artifacts（0700 rexak）；临时目录=/var/lib/rexak-workbench/tmp（0700）。用户上传件也复用此 CAS，不是另一个永久上传目录；业务元数据位于 app.attachments。Run 在本 Session 的附件表查询结果为空。

Kali：workbench-kali / cac6ad0c2828，镜像 rexak-kali-executor:local；Executor PID 38，UID/GID=1000/1000。实际安装路径 /opt/rexak-executor/.venv/lib/python3.13/site-packages/workbench_executor，27 个 Python 文件与本机 Executor 全部 SHA 一致（kali-installed.json）。
Docker 网络 rexak-tpctf_default，容器地址 172.18.0.3；Runner 日志显示通过 SSH direct TCP 到容器 127.0.0.1:8791，经本机转发访问 execution/v1/control，HTTP 200。
持久卷 rexak-tpctf-kali-data → /home/kali/rexak-agent-data；hostkeys 独立卷；authorized_keys、executor.env、WireGuard 配置为只读 bind。没有 /var/lib/rexak-workbench/artifacts 的共享挂载。

真实 Session 工作区 /home/kali/rexak-agent-data/workspaces/b22157a2-9100-452f-acc6-17734401c63d，1000:1000，0755。Artifact 原文件为 999:982、0600。把宿主路径告诉 Worker 无法跨文件系统读取，也不应增加整库挂载。

现有链：attachment_id → load_attachment 检查 Session/owner/bound → CAS 大小与 SHA 校验 → execution_input_file 原字节流 → Executor input-files API → 限定 inputs/attachments/<id>/<sha>/<safe-name> → 校验大小/SHA → 原子不覆盖发布 → 带相对路径回执。Worker 路径另加 .rexak/workers/<delegation_id>。重放复用 operation，现有文件内容冲突明确拒绝。身份和运行授权检查没有放宽。

来源能力：用户上传的已绑定附件支持；普通 Main Artifact、MCP Artifact、Worker 输出 Artifact 均不会自动成为 AttachmentRow；历史同 Session 附件可交付，历史同 Session Artifact 只能读取证据；其他 Session 不可借 Artifact 引用绕过 Session 授权。input_files 是控制端生成的交付回执，不是模型可填写任意宿主路径的参数。

本次 Worker 任务包 input_files=[]、attachment_ids=[]，context_sources 包含 194003 字节 JSON Artifact。02:43:15 的 find 没有 .circ；Worker 02:43:29 / 02:45:58 / 02:47:40 / 02:47:48 分段 read_evidence，02:46:09 list_evidence(query=bomb) 返回空列表但仍提供 recommended_refs。它确实继续执行了 Bash；这不证明收到附件。审计时 docker exec find 整个 Session 目录未找到 bomb.circ。

推荐沿现有 HTTP 流交付，不挂整库，也不向容器发送数据库/模型凭据。不修改已在运行的比赛文件或授权。
''')

errors = ['# 工具失败', '', '| UTC 时间 | ToolCall | 阶段/原因 | 副作用与处理 |', '|---|---|---|---|']
for row in records['events']:
    p = row['payload']
    if row['type'] != 'tool.completed' or p.get('scope') != 'tool_activity' or p.get('status') != 'failed':
        continue
    ident=p['tool_call_id']
    detail={
        'call_a2627489a3794ecf866f26b7': ('ctfy_call_tool(name=ctfy_list_tools)，目录验证失败，平台无这个工具名', '派发前拒绝；随后直接调用 ctfy_list_tools 修正；无平台副作用'),
        'call_7f4293c2e84c4a1bb6b61c9e': ('download_challenge_attachment(README.txt, AUTHORED-CDB35578)，平台 403 token_competition_forbidden', '收到失败响应并存档 68472859-6566-4512-8cc1-4b4e3b26e8cf；改用 list/download_instance_attachment 成功，没有自动重发'),
        'call_9faed334340346d5ab1678a8': ('delegate_task，context_refs 使用 artifact:UUID，UUID() 抛 badly formed hexadecimal UUID string', '委派创建前失败；改成裸 UUID 后成功，未启动重复 Worker'),
    }.get(ident, ('其他失败，见受限原始快照','未据 UI 文案推断'))
    errors.append(f"| {row['occurred_at']} | {ident} | {detail[0]} | {detail[1]} |")
errors += ['', '以上是读取快照中 tool_activity 的实际失败记录；graph_source 对同一次失败的投影不重复计数。没有 bomb 下载失败、materialize_attachment 拒绝或 FileNotFound 回执。Worker 最终失败另为本地容量检查，不是 MCP HTTP 下载失败。',
    '工具 schema：delegate_task 的 context_refs 文档要求证据 UUID；attachment_ids 是附件 UUID。失败前带 artifact: 的值不是完整主键格式。成功委派改用六个裸 Artifact UUID，但没有 attachment_ids。']
write('tool-errors.md','\n'.join(errors))

write('reproduction.md', '''# 隔离复现

Windows 独立工作树和 pytest 随机 PostgreSQL 测试库/临时 CAS；没有读取生产 DB 作为测试库，没有真实模型请求。测试库由 tests/conftest.py 独立创建并清理。初次测试环境缺少会话签名测试配置，且长参数自动测试 ID 超过 Windows 环境变量长度；已改用合成签名与短测试 ID，最终 66 passed。

test_ctfy_attachment_decode.py 覆盖文本 CRLF/LF、中文特殊 JSON、XML、80KB、1MB base64，并拒绝路径、错误大小/编码/哈希和截断。
test_attachment_materialization.py 的 MCP 参数覆盖 ZIP、80KB XML、中文 JSON、1MB 二进制：MCP 风格结果→真实响应 Artifact→import_download→Session 附件→Main materialize→Worker attachment_ids/input_files→真实 ASGI Executor 输入 API→Worker 独立目录。断言文件字节与源完全相同、同一导入返回同一附件 ID、跨 Session 来源拒绝；两 Worker 独立目录；回执丢失不重复产生副作用；交付失败不启动 A2A。A2A 提交被确定性测试替身接收，未启动模型。

VPS 额外运行 container_reproduction.py：docker run --rm -i --network none --user 1000:1000 --entrypoint /opt/rexak-executor/.venv/bin/python rexak-kali-executor:local -。
这是新容器，无任何比赛卷/宿主挂载。真实已安装 Executor 的 ASGI 路由、SQLite ledger、文件系统均实际运行。没有经过生产 Executor 台账。5 类文件和原 operation 重放均通过原字节比较。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| small.txt | 13 | 6825eec65a7385d7b1e713ccc3ff37df54f90b38aed6edca93bddb734fad0b42 |
| special.json | 20 | d3d42d48ee6b5e3092257e0441d0a19f3bdebae24b0d64bc08de007bea278b2e |
| small.xml | 25 | 61e22ef1b86414001c9f62cacb1728b007f26b0ebf02bd117074454cbc0c3723 |
| large.circ | 80013 | 3d922bc42309c156b4a1afae54cb04c43a21e99bebe94b56f936b6f8d803c541 |
| large.bin | 1048576 | fbbab289f7f94b25736c58be46a994c441fd02552cc6022352e3d86d2fab7c83 |

容器测试验证文件传输的 Linux 端，不声称完整修复版已在生产网络完成端到端验收。完整新适配链在独立 PostgreSQL/ASGI 测试中验证。未把 bomb.circ 原文交给 LLM 或交付到真实比赛目录。
''')

write('fix-plan.md', f'''# 最小修复与部署边界

实现位于独立工作树：{worktree}。未提交 Git，未部署源码到 VPS。

1. 保留 MCP 响应 Artifact；成功下载的 structuredContent 按明确 UTF-8/base64 解码，核对文件名、声明大小、可选 SHA、截断及配额。
2. 写入既有 CAS，创建 source=ctfy_mcp、status=bound 的 Session 附件，保留 response_artifact_id/operation 引用。附件身份由既有 operation UUID 派生，不在传输工具里随机生成操作身份。
3. 工具结果返回 attachment_refs 及 materialize_attachment/attachment_ids 用法；不返回文件正文作传输载体。交付路径、授权、大小/哈希校验及幂等仍由原链负责。
4. 旧 Artifact 不自动改比赛 DB。历史恢复可在比赛停止后经审阅的受控转换完成；本轮不对旧 Run 补行、补文件。
5. 单独修复 Worker 把 HISTORY_LIMIT（存档字节上限）误用为请求 token 上限的问题。请求预算取模型窗口减实际输出额度和安全余量；历史存档限制保留，不改为无限上下文。

无新增跨容器读权限、无新 Executor action、无扩大任务委派、无共享整库挂载。未知格式明确拒绝，原响应可追溯。没有重启 API、Runner、Worker 或比赛 Kali。

用户后续明确授权模型配置更新，因此仅已保存 VPS models.json：默认 tpctf-gateway/deepseek-v4.1-flash-1017；上下文/输入 1000000，输出/请求 393216；Main/Worker 配置函数读回一致。百炼相关现有 provider 目录补齐同名档案，不删除旧模型、凭据或改动在途绑定。
官方参考：https://www.alibabacloud.com/help/en/model-studio/deepseek-api 。1M 是总上下文；393216 是输出上限，不能在同一次请求中同时占满 1M 输入和 384K 输出。当前保留输出后输入预算 606784；10% 余量为 546105。
''')

write('test-results.md', '''# 已执行验证

- Python 最终专项：66 passed（python-tests.log），包含原 MCP、原 Executor 交付、增加的 MCP 解码和独立 PostgreSQL 整链交付测试。
- Worker npm ci 完成；npm run build 通过；npm test：50 passed / 12 skipped（数据库相关 Worker 用例未启用）。新增超过旧 96KiB 的原生 Pi 上下文测试，并验证真实模型预算溢出仍拒绝。
- 修改源码定向 Ruff 通过；定向 Pyright 0 errors / 0 warnings；scripts/check_encoding.py 通过（独立工作树）。
- VPS 新建无网络 Kali 容器 5 类无害文件，原字节、大小、SHA 和原操作重放通过。
- 生产 Kali 已安装 27 个 Python 文件与本机 SHA 一致；没有更新或重启 Executor。
- 生产 Main 模型已为 deepseek-v4.1-flash-1017，后续按用户授权持久化统一默认/参数，并通过 resolve_provider_profile/shared_worker_model 无模型调用读回。

没有完整运行全仓 pytest/Ruff/Pyright，没有真实模型边界 token 实验、没有实际 CTF 复跑、没有生产新文件交付验收。桌面入口未重启验收新版，因为代码仅放独立工作树且用户明确禁止重启/比赛部署；不能标记新版运行态验收完成。
''')

write('changes.md', f'''# 修改清单

代码工作树：{worktree}，与原 Windows 用户改动隔离；没有 Git commit/push。

- src/agent_workbench/domain/ctfy_attachments.py：新增严格文件解码与同 Session 来源绑定，复用 CAS/AttachmentRow。
- src/agent_workbench/tools/ctfy.py：成功下载后调用上述适配，返回 attachment_refs；导入失败保留平台回执、显式报告阶段错误。
- tests/unit/test_ctfy_attachment_decode.py：字节/格式/错误覆盖。
- tests/integration/test_attachment_materialization.py：现有交付回归增加 MCP 文件来源、跨 Session 与重复导入。
- worker/src/pi-runtime.ts：去掉请求预算误用的 HISTORY_LIMIT；保持存档上限不变。
- worker/test/graph.test.ts：1M 模型接受旧阈值以上输入，真正超预算仍失败。
- src/agent_workbench/config/catalog.py：新增固定版本 1017 的内置档案，保留历史模型档案。
- src/agent_workbench/config/settings.py、model_settings.py：新建配置默认选择百炼固定版本；已存在偏好不静默覆盖。

VPS 唯一配置写入：/var/lib/rexak-workbench/settings/models.json（用户追加明确授权），备份 models.before-attachment-audit-20261119T031522Z.json；默认仍使用赛事网关，参数统一为 1000000/393216。没有改数据库、checkpoint 或在途 Worker 绑定。代码未部署，防止改变比赛 Run；Worker 本地旧 cap 仍需在允许维护重启时加载修复。
''')

# Publish only bounded, credential-free evidence and hashes.
summary = {'bomb': chain['bomb'], 'source_hashes': chain['files'], 'cwd': chain['cwd'],
    'main_tool_names': chain['context_manifests'][0]['request_tool_names'],
    'worker_input_files': chain['worker_requests'][0]['payload'].get('input_files'),
    'worker_attachment_ids': chain['worker_requests'][0]['payload'].get('attachment_ids')}
(root / 'evidence-summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
private = Path(os.environ['TEMP']) / 'rexak-ctfy-audit-20261119-private'
private.mkdir(exist_ok=True)
for name in ['vps-records.private.jsonl','chain.private.json']:
    (root / name).replace(private / name)
print('Reports generated; full record snapshots retained outside repository:', private)
