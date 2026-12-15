import type { WeaknessDetail } from "../api/client";

const object = (value: unknown): Record<string, unknown> => value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};
const text = (value: unknown) => typeof value === "string" && value ? value : "未记录";
const items = (value: unknown): unknown[] => Array.isArray(value) ? value : [];

const roleNames: Record<string, string> = {
  baseline: "基线", mutation: "变更后观察", control: "对照", proof: "证明材料", supporting: "辅助材料", refutation: "反证",
};

export function FindingContent({ detail, onOpenArtifact }: { detail: WeaknessDetail; onOpenArtifact: (id: string) => void }) {
  const src = object(detail.weakness.applicability?.src);
  const verified = detail.weakness.status === "confirmed" && !!detail.weakness.verification_id;
  const evidence = items(src.evidence).map(object);
  const sources = items(src.sources).map(object);
  const fields = (pairs: [string, string][]) => <dl className="finding-facts">{pairs.map(([label, key]) =>
    typeof src[key] === "string" && src[key] ? <div key={key}><dt>{label}</dt><dd>{text(src[key])}</dd></div> : null)}</dl>;
  const structured = Object.keys(src).length > 0;
  return <section className="finding-reader" aria-label="结构化漏洞详情">
    {structured && <>
      {fields([["受影响资产", "affected_asset"], ["具体入口", "entry"], ["预期行为", "expected_behavior"], ["实际观察", "observed_behavior"],
        [verified ? "证据支持的影响" : "待复核的影响主张", "supported_impact"], ["尚未验证的潜在影响", "potential_impact"],
        ["影响证明范围（研究者判断）", "impact_scope"], ["严重程度", "severity"], ["严重程度依据", "severity_basis"], ["修复建议", "remediation"]])}
      {(["preconditions", "steps", "limitations"] as const).map(key => items(src[key]).length > 0 && <details className="result-note" key={key} open={key === "limitations" || undefined}>
        <summary>{{ preconditions: "前置条件", steps: "复现步骤", limitations: "研究限制" }[key]}</summary>
        <ol>{items(src[key]).map((item, index) => <li key={index}>{text(item)}</li>)}</ol>
      </details>)}
    </>}
    <h4>验证依据</h4>
    {!detail.verifications.length && <p>尚无可供查看的验证记录。</p>}
    {detail.verifications.map(value => {
      const conditions = object(value.tested_conditions);
      return <article className="finding-review" key={value.id}>
        <strong>{({ confirmed: "验证支持", inconclusive: "证据不足", disproved: "复测未支持" } as Record<string, string>)[value.conclusion] ?? value.conclusion}</strong>
        {conditions.mode === "evidence_review" && <p>已核对已有原始证据。</p>}
        {conditions.mode === "independent_retest" && <p>已核对独立复测记录。</p>}
        {typeof conditions.model_interpretation === "string" && <p>研究者解释 · {conditions.model_interpretation}</p>}
        {!!items(conditions.gaps).length && <><h5>未解决问题</h5><ul>{items(conditions.gaps).map((gap, index) => <li key={index}>{text(gap)}</li>)}</ul></>}
        {value.limitations && <p>{value.limitations}</p>}
        <details><summary>验证技术详情</summary><p>{value.conclusion} · {value.method_version} · {value.performed_by}</p></details>
      </article>;
    })}
    <h4>原始证据</h4>
    {!evidence.length && !detail.weakness.evidence_refs?.length && <p>这条发现尚未关联证据文件。</p>}
    {evidence.map((entry, index) => <div className="finding-evidence" key={index}>
      {typeof entry.artifact_id === "string" && entry.artifact_id ? <button className="mini-btn" onClick={() => onOpenArtifact(String(entry.artifact_id))}>
        查看证据 · {roleNames[text(entry.role)] ?? text(entry.role)}</button> : <strong>缺少文件引用</strong>}
      {typeof entry.note === "string" && <p>{entry.note}</p>}
    </div>)}
    {detail.weakness.evidence_refs?.filter(id => !evidence.some(entry => entry.artifact_id === id)).map((id, index) =>
      <button key={id} className="mini-btn" onClick={() => onOpenArtifact(id)}>查看证据 {index + 1}</button>)}
    {structured && <p className="meta">原始请求：未保存完整请求原件。</p>}
    {!!sources.length && <details className="result-note"><summary>查看协作来源技术详情</summary>
      {sources.map((source, index) => <dl key={index} className="finding-facts">{([["协作智能体", "worker_id"], ["候选事件", "event_id"],
        ["任务分工", "delegation_id"], ["工作事项", "work_item_id"], ["执行尝试", "attempt_id"]] as const).map(([label, key]) =>
        <div key={key}><dt>{label}</dt><dd>{text(source[key])}</dd></div>)}</dl>)}
    </details>}
  </section>;
}
