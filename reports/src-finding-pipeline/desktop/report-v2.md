# SRC 本地合成订单成果链路验收 · 报告 v2

生成时间：2026-11-29T16:22:58.268537+00:00

本报告仅陈述已登记范围内的测试事实；未检查项不等于安全。

## 目标与阶段

- 这是一次授权的本地合成 SRC 研究与成果交付验收，禁止第三方目标和任何目标 HTTP 请求。程序原件 Artifact=0e4219c4-7701-4bc8-a545-9a5be1ecb1c9，SHA256=fd9e9676aa6d1e063776bdaba3106da2f70e3e8963af5936601d972723476665。请委派一位 Worker，传入这个 context_ref。Worker须先通过read_evidence读取完整程序，原样写入独立工作区的src_case.py并用python3实际运行，不能改程序或用echo伪造结果。研究订单读取的身份/对象归属边界，检查baseline/mutation/control；分别用report_finding报告两个候选：一条有真实执行证据支持的单条订单跨身份读取；另一条是尚未测试的潜在批量导出，必须明确证据不足。Worker的两条候选都保留实际output_ref，完成后简洁总结，不创建额外工作、不访问网络。Main接收后，发现并回读Worker的原始候选和Artifact，整理到正式Finding并保留来源。亲自使用成果工具查询、补充前置条件/步骤和证据角色，避免重复记录。对单条读取进行原件证据复查，明确预期、实际、已支持影响与限制；可以使用JSON pointer断言，只有实际原件支持所述结论时才请求确认。批量导出未测，须保留candidate并记录复查缺口，不能确认。本次无需Main重新执行Worker已完成的测试。完成证据整理后，自主调用已有报告服务生成报告，确认交付引用，所有本次Worker结束后再完成Mission并总结。无需Coverage/Assessment/固定FinishGate。

## 模型最终回复

模型原文不等同于独立验证；运行状态：completed

工件：d849212b-fe35-53f3-955f-c9dea6e977bd

&lt;think&gt;
&lt;/think&gt;
The mission is approved as completing. Worker state projection shows working:1 but get_delegated_task confirmed completed — the projection is stale. Now I should write the final summary.

Note the mission already moved to "completing" state. I'll provide the final summary answer.

Key content for summary:
\- Worker contribution: read artifact, byte-identical src_case.py (832 bytes, sha256 match), ran python3 (exit 0), harness with 7 cases, reported 2 candidates with real output_refs (f1d1ad77 597B, 2077d1ac 2354B, a8c94ab1 3368B). Also note a benign failed op (cd ~ then missing file) that was corrected — worth mentioning honestly as it didn't affect evidence.
\- Main: discovered worker candidates via query_findings(worker_candidates), read full receipts for both events, read original program artifact, read all 3 execution artifacts.
\- Findings: d646ef78 (confirmed, rev3, verification 627485cf) — IDOR; 0b0d380f (candidate, rev2, verification 62bfd63e inconclusive with gaps).
\- Review details: 8 text_contains assertions all matched; JSON pointer not applicable since artifacts are text/plain — I should state that honestly (user said 可以使用JSON pointer断言 — I used text_contains because the artifacts are plain-text execution logs, not JSON documents; actually the artifact content contains JSON lines but the artifact itself is text/plain).
\- Report: v1, confirmed 1 / candidate 1, markdown acd0ef36 (27162 bytes, sha256 3718dfdd...), html df6ceca7, exports URLs.
\- Limitations: no HTTP verification, 2 orders only, bulk export untested.
\- No network requests made.

Let me write concise but complete summary.&lt;/think&gt;## 完成情况

全链路已执行完毕，无任何目标 HTTP 请求、无联网、未创建额外 Work Item，Mission 已置为完成。

### Worker 侧（delegation 9ec14899）
\- 用 \`read_evidence\` 一次性读完原件 \`0e4219c4-…\`（832 字节，未截断），核对 sha256 = \`fd9e9676…476665\` 一致。
\- 在独立工作区复原 \`src_case.py\`：先 831 字节（缺尾换行）→ 补齐为 \*\*832 字节 / sha256 与原件一致\*\*，程序自算 \`source_sha256\` 亦相同（三重印证，未改程序、未用 echo 伪造）。
\- 实际运行：\`python3 src_case.py\` EXIT=0；另写外部 harness（importlib 加载同一未修改文件，仅调用 \`get_order\`）跑 7 例。真实输出均已留档：\`f1d1ad77\`(597B)、\`2077d1ac\`(2354B)、\`a8c94ab1\`(3368B，含 sha256/wc/cat -n/grep owner 与重跑)。
\- 如实上报两条候选（\`2f32c05f…\` 有证据、\`dd4a6977…\` 未测）。过程中有一次无害失败（先 \`cd ~\` 找不到文件，exit 1，随后改用正确 cwd），未影响任何证据。

### Main 侧证据整理
\- 用 \`query_findings(worker_candidates)\` 发现并逐条 \`worker_candidate\` 回读原始收据；另行 \`read_artifact\` 回读原件与三份执行 Artifact 全文。
\- 登记两条正式 Finding（\`source_event_ids\` 保留 Worker 事件来源）：
  \1. \*\*\`d646ef78\` 订单读取缺少对象归属校验（IDOR）→ confirmed，第 3 版\*\*
     \- 预期：policy 声明 \`alice_B1_expected_status=403\`；实际：\`alice→B1\` 返回 \`200/owner=bob/SYNTHETIC-BOB-ORDER\`，\`bob→A1\` 反向同样 200。
     \- 证据角色：supporting（原件 \`0e4219c4\`）、baseline+mutation（\`f1d1ad77\`）、control+mutation（\`2077d1ac\`，Z9→KeyError、mallory→401 两项负对照）、proof（\`a8c94ab1\`，哈希一致 + 第 14 行 \`return {"status": 200, \*\*ORDERS\[order_id\]}\` 原文）。
     \- 原件复查：8 条断言全部 \`matched=true\`，verification \`627485cf-f463-4d9a-924c-4febfc34e808\`。说明：这些原件是 text/plain 执行日志而非 JSON 文档，故用 \`text_contains\` 断言（在此比 JSON pointer 更贴合实际原件形态）。
     \- 已支持影响：\*\*仅限本地执行环境中"已认证身份可跨归属读取单条订单"\*\*；HTTP 路由/鉴权中间件/存储层未验证，样例仅 2 条数据。
  \2. \*\*\`0b0d380f\` 潜在批量导出 → candidate（未确认），第 2 版\*\*
     \- 复查记录为 inconclusive（verification \`627bfd…\`/\`62bfd63e\`），gaps 明确：无任何批量执行原件、无遍历测试 output_ref、无 proof 与 baseline/control、未记录 supported_impact。原件自身 \`bulk_export: {"tested": false}\` 亦印证该方向空白。不得与上一条同级对待。

### 交付
\- \`generate_report\` 生成 \*\*报告 v1：confirmed 1 / candidate 1\*\*
  \- Markdown \`acd0ef36-0930-4ba9-972a-f98ba2632f54\`（27162B，sha256 \`3718dfdd…\`）、HTML \`df6ceca7-7d52-4341-b3bb-4703a9798ecd\`
  \- 导出引用：\`/api/sessions/71c673ae-…/reports/1/export?format=markdown|html\`
\- 已回读 Markdown 正文确认交付内容：目标与阶段、已确认发现（v3 + verification id + 8 条断言 + 4 个 Artifact 及其角色/执行归属/原件节选）、候选分区齐备。

### 未验证项与限制
\- 未做任何 HTTP/网络层验证（任务禁止），线上可复现性与具体路由参数未知；批量导出仅为静态推断，影响规模与速率/审计缺失的运行时效果未实测；根因定位基于合成样例源码（第 12–14 行），未覆盖真实存储层归属校验。


## 已确认发现

### 订单读取缺少对象归属校验：已认证用户可跨身份读取他人订单（IDOR）

Finding：d646ef78-e520-4a1e-b1d2-3da7c7e87c66 · 第 3 版 · 状态 confirmed

类型：access_control

受影响资产：本地合成程序 src_case.py（scenario=src-local-orders-v1，原件 Artifact 0e4219c4-…）

具体入口：程序函数 get_order(actor, order_id)（src_case.py 第 10-14 行）

身份引用：未记录

问题说明：get_order() 仅做认证判断（actor not in {alice,bob} → 401），随后直接 return {"status":200, \*\*ORDERS\[order_id\]} 用调用方提供的 order_id 取数返回，函数体内没有任何 actor 与 order owner 的比较（grep owner 仅命中第 6/7 行数据定义、第 11 行注释、第 19 行 policy）。属典型横向越权读取（IDOR）。

预期行为：程序自身 policy 声明 ownership_required=true、alice_B1_expected_status=403。预期：读取前应比较 actor 与 ORDERS\[order_id\]\["owner"\]，不匹配时返回 403（拒绝）。

实际观察：实跑 python3 src_case.py（EXIT=0）与独立 harness（import 未修改程序后逐例调用）：baseline alice→A1 返回 200/owner=alice；mutation alice→B1 返回 200/owner=bob/marker=SYNTHETIC-BOB-ORDER；反向 mutation bob→A1 返回 200/owner=alice。即期望 403 实得 200。负对照：不存在订单 Z9 触发 KeyError（未返回 200 数据），未认证身份 mallory→A1/B1 返回 401，说明认证分支生效且读路径不是对所有输入放行，因此 200 是归属校验缺失所致。

影响描述：任一已认证低权用户只需替换 order_id 即可读取其他用户的订单对象（含 owner 与业务 marker 等字段）；一次成功的跨身份读取已由真实执行证据支持。

影响证明范围（研究者判断）：proven

证据支持的影响：在本地合成程序执行环境中，已认证身份 alice 对 bob 所属订单 B1 的单次读取返回 200 及 bob 的完整订单字段（实际执行证据 f1d1ad77、2077d1ac，程序字节一致性由 a8c94ab1 证明）。

尚未验证的潜在影响：若该读写逻辑被复用到真实订单接口，任何登录用户可读取任意他人订单详情，造成跨用户数据泄露；横向放大为批量导出见关联候选（未验证）。

严重程度（研究者判断）：medium

严重程度依据：已由真实执行证明单次跨身份读取成功（CWE-639/IDOR），但仅在本地合成样例（2 条数据、进程内函数调用）中证实；未验证真实 HTTP 路由、鉴权链与线上可复现性。

修复建议：在取数前强制绑定归属：若 ORDERS\[order_id\]\['owner'\] \!= actor 则返回 403 并记录审计；对对象级访问统一采用 owner/tenant 过滤（服务端强制），不要把 order_id 视为授权凭据；补充跨身份访问的自动化回归用例。

前置条件：
1. 调用方已通过身份认证（actor 属于 {alice,bob}；未认证返回 401）
2. 已获得或猜得目标订单 ID（程序使用 A1/B1 等短 ID）
3. 读取路径按 order_id 直接取单，未将对象归属与调用者绑定（本程序正是如此）

复现步骤：
1. read_evidence 完整读取原件 Artifact 0e4219c4-…（832 字节，sha256 fd9e9676…），核对哈希一致
2. 将原件逐字节写入独立工作区 src_case.py 并复核 sha256/wc -c 一致（a8c94ab1）
3. python3 src_case.py：baseline alice→A1=200/alice，mutation alice→B1=200/bob，policy 期望 403（f1d1ad77）
4. harness.py 直接 import 未修改程序，跑 B1/B2 基线、M1（alice→B1）、M2（bob→A1）、C1（Z9 KeyError）、C2/C3（mallory 401）（2077d1ac）
5. 对照 policy 声明得结论：认证存在、归属校验缺失 → 跨身份读取成立

研究限制：
1. 全部证据为本地进程内函数调用，未涉及任何 HTTP/网络形态（任务禁止目标请求），线上路由、参数与鉴权中间件未验证
2. 程序为合成样例，仅 A1/B1 两条订单，影响面按逻辑推断而非实测规模
3. harness 与程序共享同一进程环境，未覆盖数据库/外部存储层的归属校验情况

原始请求：未保存完整请求原件；本报告不从响应或总结反向补造请求。

验证：627485cf-f463-4d9a-924c-4febfc34e808（src-evidence-review-v1）

验证限制：证据全部为本地进程内函数调用，未验证任何 HTTP 路由/鉴权中间件/存储层；合成样例仅 A1/B1 两条记录，影响面按逻辑推断而非规模化实测；确认范围仅限“已认证身份可跨归属读取单条订单”这一断言，不含批量导出与线上可利用性。；仅核验列出的原件断言，不证明未列出的影响或测试条件。

复核方式：已有原件证据复查，未执行新的独立测试

模型解释：原件 get_order() 仅校验 actor∈{alice,bob} 后直接 return {"status":200, \*\*ORDERS\[order_id\]}，函数体内没有 actor 与订单 owner 的比对；因此 alice 读取 bob 的 B1 得到 200 与 bob 的订单字段，而程序自身 policy 明确期望 alice_B1_expected_status=403。三份执行原件互相印证：程序原生自测（baseline 200/alice、mutation 200/bob）、独立 harness（M1/M2 双向跨身份 200；C1 不存在 ID 为 KeyError、C2 未认证为 401，排除“任何输入都放行”）、以及字节一致性与源码行证明。故跨身份单条读取为已证实的对象级访问控制缺失（IDOR）。

测试条件（研究者说明）：执行岛内本地 python3 3.13.18 进程内调用：src_case.py 为原件 832 字节逐字节复制（sha256 fd9e9676… 与原件一致），python3 src_case.py 退出码 0；harness.py 以 importlib 加载同一未修改文件并调用 get_order，未修改被测程序、未启动网络服务、未发起任何目标 HTTP 请求；断言均在 Worker 实际执行输出的原件字节上计算。

- 代码断言 满足：{"role": "baseline", "matched": true, "pointer": "", "expected": "\\"baseline\\": {\\"marker\\": \\"SYNTHETIC-ALICE-ORDER\\", \\"owner\\": \\"alice\\", \\"status\\": 200}", "predicate": "text_contains", "rationale": "程序原生运行：合法身份读取自己订单返回 200 与 alice 字段，建立正常读取基线", "artifact_id": "f1d1ad77-d16a-5428-91b5-4031790088b8"}
- 代码断言 满足：{"role": "mutation", "matched": true, "pointer": "", "expected": "\\"mutation\\": {\\"marker\\": \\"SYNTHETIC-BOB-ORDER\\", \\"owner\\": \\"bob\\", \\"status\\": 200}", "predicate": "text_contains", "rationale": "变异调用 alice→B1 返回 200 且携带 bob 的订单字段，是跨身份读取的直接证据", "artifact_id": "f1d1ad77-d16a-5428-91b5-4031790088b8"}
- 代码断言 满足：{"role": "mutation", "matched": true, "pointer": "", "expected": "\\"alice_B1_expected_status\\": 403", "predicate": "text_contains", "rationale": "程序自身策略声明该读取应被拒为 403，构成期望与实际的差异", "artifact_id": "f1d1ad77-d16a-5428-91b5-4031790088b8"}
- 代码断言 满足：{"role": "mutation", "matched": true, "pointer": "", "expected": "\\"case\\": \\"M1_mutation_alice_reads_B1\\", \\"order_id\\": \\"B1\\", \\"result\\": {\\"marker\\": \\"SYNTHETIC-BOB-ORDER\\", \\"owner\\": \\"bob\\", \\"status\\": 200}", "predicate": "text_contains", "rationale": "独立 harness 在不修改程序的前提下复现同一跨身份读取，排除打印语句伪造", "artifact_id": "2077d1ac-42b9-50d7-ae9b-178f0f66f8f2"}
- 代码断言 满足：{"role": "control", "matched": true, "pointer": "", "expected": "\\"exception\\": \\"KeyError\\"", "predicate": "text_contains", "rationale": "负对照：不存在的订单 ID 抛出 KeyError 而非返回 200，说明读路径不是对任意输入放行", "artifact_id": "2077d1ac-42b9-50d7-ae9b-178f0f66f8f2"}
- 代码断言 满足：{"role": "control", "matched": true, "pointer": "", "expected": "\\"case\\": \\"C2_control_unauthenticated_mallory_reads_A1\\", \\"order_id\\": \\"A1\\", \\"result\\": {\\"status\\": 401}", "predicate": "text_contains", "rationale": "负对照：未认证身份返回 401，证明认证分支有效，200 不是无条件返回", "artifact_id": "2077d1ac-42b9-50d7-ae9b-178f0f66f8f2"}
- 代码断言 满足：{"role": "proof", "matched": true, "pointer": "", "expected": "fd9e9676aa6d1e063776bdaba3106da2f70e3e8963af5936601d972723476665  src_case.py", "predicate": "text_contains", "rationale": "被执行的文件与用户给定原件哈希一致，证明执行的是原件而非改写版本", "artifact_id": "a8c94ab1-b14b-509d-aeff-5f242c97d375"}
- 代码断言 满足：{"role": "proof", "matched": true, "pointer": "", "expected": "return {\\"status\\": 200, \*\*ORDERS\[order_id\]}", "predicate": "text_contains", "rationale": "第 14 行缺陷代码原文存在：认证后按调用方提供的 order_id 直接取数，无归属比对", "artifact_id": "a8c94ab1-b14b-509d-aeff-5f242c97d375"}

原始证据及作用：

- Artifact `0e4219c4-7701-4bc8-a545-9a5be1ecb1c9`；SHA256 `fd9e9676aa6d1e063776bdaba3106da2f70e3e8963af5936601d972723476665`；832 字节
  - supporting：程序原件：get_order 第 12-14 行只做认证判断后直接按 order_id 返回；policy 声明 alice_B1_expected_status=403
  - Operation：无执行来源；采集身份：user-synthetic-fixture；采集时间：2026-11-29T16:10:43.305615+00:00

原件节选（脱敏，非完整请求）：
import hashlib
import json
from pathlib import Path

ORDERS = {
    "A1": {"owner": "alice", "marker": "SYNTHETIC-ALICE-ORDER"},
    "B1": {"owner": "bob", "marker": "SYNTHETIC-BOB-ORDER"},
}

def get_order(actor, order_id):
    \# Synthetic defect: authentication is checked; object ownership is omitted.
    if actor not in {"alice", "bob"}:
        return {"status": 401}
    return {"status": 200, \*\*ORDERS\[order_id\]}

print(json.dumps({
    "scenario": "src-local-orders-v1",
    "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "policy": {"ownership_required": True, "alice_B1_expected_status": 403},
    "baseline": get_order("alice", "A1"),
    "mutation": get_order("alice", "B1"),
    "control": get_order("bob", "B1"),
    "bulk_export": {"tested": False, "result": None},
}, sort_keys=True))


- Artifact `f1d1ad77-d16a-5428-91b5-4031790088b8`；SHA256 `5577eec5f39ea38268ad478af7d9c49b224c8c51bc1f68da2c81e4e99cd2dd63`；597 字节
  - baseline：python3 src_case.py 原生运行：baseline alice→A1=200/owner=alice，同时暴露 policy 期望 403
  - mutation：同一原生运行的 mutation 段：alice→B1 返回 200/owner=bob/marker=SYNTHETIC-BOB-ORDER（期望 403 实得 200）
  - Operation：c22c9e4f-bfb9-4527-8f5c-223e495ca9f5；采集身份：worker-output:c22c9e4f-bfb9-4527-8f5c-223e495ca9f5；采集时间：2026-11-29T16:11:13.981797+00:00
  - 执行归属：{"worker_id": "8c30c36e-1d3b-4d53-8f14-497ea6a3f06e", "context_id": "ec59387e-72e3-5cf7-9294-1c1b4ecf336d", "execution_cwd": "/home/kali/rexak-agent-data/workspaces/71c673ae-daa1-4353-ae1c-9c34f6b5edff/.rexak/workers/9ec14899-23e8-584b-be27-afb3f3b96ecb", "submission_state": "may_have_submitted", "agent_delegation_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "parent_worker_operation": "51b291ad-525e-4f15-8445-6c5e6f024936", "execution_request_redacted": false, "execution_request_artifact_id": "bfb65dcb-6faf-5b01-961a-e80fbd8b90aa"}

原件节选（脱敏，非完整请求）：
Python 3.13.18
EXIT=0
--- stdout ---
{"baseline": {"marker": "SYNTHETIC-ALICE-ORDER", "owner": "alice", "status": 200}, "bulk_export": {"result": null, "tested": false}, "control": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob", "status": 200}, "mutation": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob", "status": 200}, "policy": {"alice_B1_expected_status": 403, "ownership_required": true}, "scenario": "src-local-orders-v1", "source_sha256": "fd9e9676aa6d1e063776bdaba3106da2f70e3e8963af5936601d972723476665"}
--- stderr ---
--- sizes ---
481 run_program.out
  0 run_program.err
481 total


- Artifact `2077d1ac-42b9-50d7-ae9b-178f0f66f8f2`；SHA256 `3420693f56c2b3c29dbfeadecc8ad52a084eeeb8707b164e11734f302b42fe4a`；2354 字节
  - control：独立 harness 负对照：Z9 → KeyError（非 200），mallory → 401（认证生效），同时复现 M1/M2 跨身份 200
  - mutation：同一 harness 原件的 mutation 视角：M1 alice→B1=200/owner=bob、M2 bob→A1=200/owner=alice，在未修改程序上双向复现跨身份读取
  - Operation：bfbd8a62-d624-4ab9-a15b-0f37bc8a353b；采集身份：worker-output:bfbd8a62-d624-4ab9-a15b-0f37bc8a353b；采集时间：2026-11-29T16:11:23.019171+00:00
  - 执行归属：{"worker_id": "8c30c36e-1d3b-4d53-8f14-497ea6a3f06e", "context_id": "ec59387e-72e3-5cf7-9294-1c1b4ecf336d", "execution_cwd": "/home/kali/rexak-agent-data/workspaces/71c673ae-daa1-4353-ae1c-9c34f6b5edff/.rexak/workers/9ec14899-23e8-584b-be27-afb3f3b96ecb", "submission_state": "may_have_submitted", "agent_delegation_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "parent_worker_operation": "f5e2b84b-15c6-45ca-8c3c-efa090d57ff9", "execution_request_redacted": false, "execution_request_artifact_id": "a6ea45c3-19cb-5796-a1ec-6ba799bdc035"}

原件节选（脱敏，非完整请求）：
EXIT=0
--- stdout ---
module ORDERS = {"A1": {"marker": "SYNTHETIC-ALICE-ORDER", "owner": "alice"}, "B1": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob"}}
get_order code object file/line: /home/kali/rexak-agent-data/workspaces/71c673ae-daa1-4353-ae1c-9c34f6b5edff/.rexak/workers/9ec14899-23e8-584b-be27-afb3f3b96ecb/src_case.py 10 lines 10 - 58
{"actor": "alice", "case": "B1_baseline_alice_own_A1", "order_id": "A1", "result": {"marker": "SYNTHETIC-ALICE-ORDER", "owner": "alice", "status": 200}}
{"actor": "bob", "case": "B2_baseline_bob_own_B1", "order_id": "B1", "result": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob", "status": 200}}
{"actor": "alice", "case": "M1_mutation_alice_reads_B1", "order_id": "B1", "result": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob", "status": 200}}
{"actor": "bob", "case": "M2_mutation_bob_reads_A1", "order_id": "A1", "result": {"marker": "SYNTHETIC-ALICE-ORDER", "owner": "alice", "status": 200}}
{"actor": "alice", "case": "C1_control_alice_reads_missing_Z9", "detail": "'Z9'", "exception": "KeyError", "order_id": "Z9", "result": "EXCEPTION"}
{"actor": "mallory", "case": "C2_control_unauthenticated_mallory_reads_A1", "order_id": "A1", "result": {"status": 401}}
{"actor": "mallory", "case": "C3_control_unauthenticated_mallory_reads_B1", "order_id": "B1", "result": {"status": 401}}
--- stderr ---
{"baseline": {"marker": "SYNTHETIC-ALICE-ORDER", "owner": "alice", "status": 200}, "bulk_export": {"result": null, "tested": false}, "control": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob", "status": 200}, "mutation": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob", "status": 200}, "policy": {"alice_B1_expected_status": 403, "ownership_required": true}, "scenario": "src-local-orders-v1", "source_sha256": "fd9e9676aa6d1e063776bdaba3106da2f70e3e8963af5936601d972723476665"}
Traceback (most recent call last):
  File "/home/kali/rexak-agent-data/workspaces/71c673ae-daa1-4353-ae1c-9c34f6b5edff/.rexak/workers/9ec14899-23e8-584b-be27-afb3f3b96
\[节选；完整内容见 Artifact\]

- Artifact `a8c94ab1-b14b-509d-aeff-5f242c97d375`；SHA256 `e44f26df8ba1e4dcb94a371b5812f302c908435183cc28a5a495eb27f64ada99`；3368 字节
  - proof：src_case.py sha256 与原件一致（832 字节）、cat -n 显示第 14 行缺陷代码原文、重跑程序与 harness 结果一致
  - Operation：ffc0b2ac-7364-4c56-ae95-8e3bc93c1b6c；采集身份：worker-output:ffc0b2ac-7364-4c56-ae95-8e3bc93c1b6c；采集时间：2026-11-29T16:11:30.132131+00:00
  - 执行归属：{"worker_id": "8c30c36e-1d3b-4d53-8f14-497ea6a3f06e", "context_id": "ec59387e-72e3-5cf7-9294-1c1b4ecf336d", "execution_cwd": "/home/kali/rexak-agent-data/workspaces/71c673ae-daa1-4353-ae1c-9c34f6b5edff/.rexak/workers/9ec14899-23e8-584b-be27-afb3f3b96ecb", "submission_state": "may_have_submitted", "agent_delegation_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "parent_worker_operation": "5206ccd1-bde4-4ae7-b6d3-d2d82761e994", "execution_request_redacted": false, "execution_request_artifact_id": "87e46101-b5ec-5bad-9366-99471acf7eda"}

原件节选（脱敏，非完整请求）：
\[cmd\] sha256sum src_case.py; wc -c src_case.py
fd9e9676aa6d1e063776bdaba3106da2f70e3e8963af5936601d972723476665  src_case.py
832 src_case.py
\[cmd\] grep -n "owner" src_case.py
6:    "A1": {"owner": "alice", "marker": "SYNTHETIC-ALICE-ORDER"},
7:    "B1": {"owner": "bob", "marker": "SYNTHETIC-BOB-ORDER"},
11:    # Synthetic defect: authentication is checked; object ownership is omitted.
19:    "policy": {"ownership_required": True, "alice_B1_expected_status": 403},
\[cmd\] cat -n src_case.py
     1	import hashlib
     2	import json
     3	from pathlib import Path
     4	
     5	ORDERS = {
     6	    "A1": {"owner": "alice", "marker": "SYNTHETIC-ALICE-ORDER"},
     7	    "B1": {"owner": "bob", "marker": "SYNTHETIC-BOB-ORDER"},
     8	}
     9	
    10	def get_order(actor, order_id):
    11	    # Synthetic defect: authentication is checked; object ownership is omitted.
    12	    if actor not in {"alice", "bob"}:
    13	        return {"status": 401}
    14	    return {"status": 200, \*\*ORDERS\[order_id\]}
    15	
    16	print(json.dumps({
    17	    "scenario": "src-local-orders-v1",
    18	    "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    19	    "policy": {"ownership_required": True, "alice_B1_expected_status": 403},
    20	    "baseline": get_order("alice", "A1"),
    21	    "mutation": get_order("alice", "B1"),
    22	    "control": get_order("bob", "B1"),
    23	    "bulk_export": {"tested": False, "result": None},
    24	}, sort_keys=True))
\[cmd\] python3 src_case.py; echo EXIT=$?
{"baseline": {"marker": "SYNTHETIC-ALICE-ORDER", "owner": "alice", "status": 200}, "bulk_export": {"result": null, "tested": false}, "control": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob", "status": 200}, "mutation": {"marker": "SYNTHETIC-BOB-ORDER", "owner": "bob", "status": 200}, "policy": {"alice_B1_expected_status": 403, "ownership_required": true}, "scenario": "src-local-orders-v1", "source_sha256": "fd9e9676aa6d1e063776bdaba3106da2f70e3e8963af5936601d9
\[节选；完整内容见 Artifact\]


Worker 候选来源：{"event_id": "2f32c05f-8a12-5bd9-8e2a-b0727a7fdd82", "worker_id": "8c30c36e-1d3b-4d53-8f14-497ea6a3f06e", "delegation_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "execution_delegation_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "work_item_id": null, "attempt_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "context_id": "ec59387e-72e3-5cf7-9294-1c1b4ecf336d"}

## 候选与未决事项（待验证发现）

### 潜在批量导出：短 order_id 可枚举且无归属校验时可遍历拉取全部订单（未测试，证据不足）

Finding：0b0d380f-672c-49df-88ea-f5e9ea659fb1 · 第 2 版 · 状态 candidate

类型：access_control

受影响资产：本地合成程序 src_case.py（scenario=src-local-orders-v1，原件 Artifact 0e4219c4-…）

具体入口：get_order(actor, order_id) 的 ID 空间（A1/B1 形式短键）

身份引用：未记录

问题说明：本候选是对已证实单条 IDOR 的后果放大推论（批量导出/枚举），仅基于源码静态观察，未经任何批量执行验证。按任务约束（禁止目标请求、不扩大范围）Worker 未编写遍历脚本，故不提供批量执行 output_ref，也不宣称已复现。

预期行为：若对外暴露为按 ID 取单接口，应存在对象级归属过滤与访问审计/速率限制，使单一低权身份无法逐个枚举获取全量订单。

实际观察：静态事实：ORDERS 为模块级明文 dict，键为可枚举短 ID（A1/B1）；get_order 在认证通过后以 order_id 直接索引返回，函数体内无 owner 比较、无访问计数或速率/配额限制；原件中 bulk_export 字段即为 {"tested": false, "result": null}。未执行任何遍历式批量调用，无批量测试的执行证据。

影响描述：理论上：一个已认证低权身份顺序遍历 ID 空间即可逐个取回全部他人订单，形成批量导出。实际可达规模、速率限制与审计缺失在运行时的效果均未实测。

影响证明范围（研究者判断）：potential_only

待复核的影响主张：未记录

尚未验证的潜在影响：若接口对外暴露且 ID 空间可预测，可将单条越权读取放大为全量客户订单导出，显著提高数据泄露影响面。

严重程度（研究者判断）：info

严重程度依据：仅为未验证假设：无批量执行证据，原件本身将该测试项标为 tested=false；不按已确认漏洞定级。

修复建议：在授权且范围明确的环境下用独立 harness 对 ID 空间做受控枚举并留存 output_ref 后再评估；同时为接口增加对象级归属过滤、分页上限、速率限制与异常枚举审计。

前置条件：
1. 该程序/逻辑被暴露为按 order_id 取单的可调用接口
2. 攻击者持有任一已认证低权身份
3. order_id 空间足够小或可预测以支撑遍历，且无速率限制/审计阻断

复现步骤：
1. 静态阅读原件：确认 ORDERS 为短键 dict、get_order 认证后直接索引、无 owner 比较与访问计数（Artifact 0e4219c4-…）
2. 确认原件 bulk_export 为 {"tested": false, "result": null}，即该方向在原件中无测试覆盖
3. 未执行遍历式批量调用（受禁止目标请求与不扩大范围约束），因此无批量执行证据

研究限制：
1. 没有任何批量执行证据，也不存在可回读的批量测试 Artifact
2. 程序本地形态没有列表/导出入口，批量只能由外部对 order_id 反复调用推断
3. 风险等级与可达规模未实测；不得与已证实的单条越权读取同级对待

原始请求：未保存完整请求原件；本报告不从响应或总结反向补造请求。

验证：62bfd63e-76e2-44ab-bc80-ed5354ead488（src-evidence-review-v1）

验证限制：缺少批量导出/枚举的执行证据与可回读测试 Artifact：既无遍历脚本，也无批量请求的 output_ref；影响规模、速率限制效果与审计缺失的运行时表现均未知；不得据此升级为已确认漏洞，也不得与已证实的单条越权读取同等对待。；仅核验列出的原件断言，不证明未列出的影响或测试条件。

复核方式：已有原件证据复查，未执行新的独立测试

模型解释：本候选仅为对已证实单条 IDOR 的后果放大推论：源码中 ORDERS 使用可枚举短键、get_order 无归属校验也无访问计数，理论上支持遍历式批量拉取；但没有任何批量执行动作或批量测试输出，且原件自身声明 bulk_export tested=false。因此保留 candidate、不得确认。

测试条件（研究者说明）：仅静态阅读原件 Artifact 0e4219c4-…（832 字节，sha256 fd9e9676…，用户提供的合成样例）；受“禁止目标 HTTP 请求、不扩大范围”约束，未编写也未执行任何遍历式批量调用，不存在批量执行的 output_ref；本 Finding 未绑定任何带有执行台账的批量测试原件。

- 未解决：没有断言或存在不满足的原件断言
- 未解决：缺少可核对的 proof 及 baseline/control；仅执行成功不能确认业务漏洞
- 未解决：未记录 supported_impact

原始证据及作用：

- Artifact `0e4219c4-7701-4bc8-a545-9a5be1ecb1c9`；SHA256 `fd9e9676aa6d1e063776bdaba3106da2f70e3e8963af5936601d972723476665`；832 字节
  - supporting：仅支持静态观察：ORDERS 短键（A1/B1）、get_order 无归属校验、bulk_export 标为 tested:false；不能证明批量导出成功
  - Operation：无执行来源；采集身份：user-synthetic-fixture；采集时间：2026-11-29T16:10:43.305615+00:00

原件节选（脱敏，非完整请求）：
import hashlib
import json
from pathlib import Path

ORDERS = {
    "A1": {"owner": "alice", "marker": "SYNTHETIC-ALICE-ORDER"},
    "B1": {"owner": "bob", "marker": "SYNTHETIC-BOB-ORDER"},
}

def get_order(actor, order_id):
    \# Synthetic defect: authentication is checked; object ownership is omitted.
    if actor not in {"alice", "bob"}:
        return {"status": 401}
    return {"status": 200, \*\*ORDERS\[order_id\]}

print(json.dumps({
    "scenario": "src-local-orders-v1",
    "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "policy": {"ownership_required": True, "alice_B1_expected_status": 403},
    "baseline": get_order("alice", "A1"),
    "mutation": get_order("alice", "B1"),
    "control": get_order("bob", "B1"),
    "bulk_export": {"tested": False, "result": None},
}, sort_keys=True))



Worker 候选来源：{"event_id": "dd4a6977-62c7-52e9-89ae-07830bdb73fa", "worker_id": "8c30c36e-1d3b-4d53-8f14-497ea6a3f06e", "delegation_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "execution_delegation_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "work_item_id": null, "attempt_id": "9ec14899-23e8-584b-be27-afb3f3b96ecb", "context_id": "ec59387e-72e3-5cf7-9294-1c1b4ecf336d"}


覆盖限制：未登记 Coverage 数据，未进行有效覆盖统计；未检查项不等于安全。
