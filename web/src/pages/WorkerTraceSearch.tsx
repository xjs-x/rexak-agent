import { useRef, useState } from "react";
import { api } from "../api/client";
import type { components } from "../api/generated/schema";

type Page = components["schemas"]["TracePage"];

export function WorkerTraceSearch({ sessionId, runId, onEvidence }: {
  sessionId: string; runId: string; onEvidence: (id: string) => void;
}) {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState<Page | null>(null);
  const [searched, setSearched] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [changes, setChanges] = useState<components["schemas"]["MissionChanges"] | null>(null);
  const serial = useRef(0);
  async function search(cursor?: string | null) {
    const id = ++serial.current;
    const term = cursor ? searched : query.trim();
    setBusy(true); setError("");
    try {
      const result = await api.workerTraces(sessionId, runId, {
        action: term ? "search" : "list", query: term, cursor: cursor ?? null, limit: 10, include_detail: false, search_artifacts: true,
      });
      if (id !== serial.current) return;
      setSearched(term);
      setPage(previous => cursor && previous ? { ...result, items: [...(previous.items ?? []), ...(result.items ?? [])] } : result);
    } catch (e) {
      if (id === serial.current) setError(e instanceof Error ? e.message : "过程查询失败");
    } finally { if (id === serial.current) setBusy(false); }
  }
  return <section className="task-card">
    <h2>协作过程检索</h2>
    <button className="task-link" onClick={() => void api.missionChanges(sessionId, runId).then(setChanges).catch(e => setError(String(e)))}>读取全局变化</button>
    {changes && <div className="task-detail">
      <p>上次决策：{String(changes.previous_decision.reason ?? "尚无决策")} · 待交付重要事件 {changes.pending_important_events}</p>
      <p>Worker：{JSON.stringify(changes.workers_by_state)} · 工作：{JSON.stringify(changes.work_by_state)}</p>
      {(changes.recent_shared_observations ?? []).map(item => <p key={String(item.event_id)}>{String(item.kind)} · {String(item.summary)} · 来源 {String(item.source_delegation_id)}</p>)}
      <small>{changes.note}</small>
    </div>}
    <p className="task-muted">按需查找助手做过的工作和中间观察。过程记录与模型判断不代表已验证事实；原件可单独回读。</p>
    <form onSubmit={event => { event.preventDefault(); void search(); }} className="task-actions">
      <input aria-label="过程关键词" value={query} maxLength={128} onChange={event => setQuery(event.target.value)} placeholder="关键词；留空查看工作索引" />
      <button type="submit" disabled={busy}>{busy ? "查询中…" : "查询过程"}</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {page && <>
      {!page.items?.length && <p>{page.has_more ? "本页未命中，还有来源可继续查找。" : "当前查询未命中可用记录。"}</p>}
      {(page.items ?? []).map((item, index) => <details className="task-detail" key={`${String(item.step_ref ?? item.delegation_id)}:${index}`}>
        <summary>{String(item.summary ?? item.objective ?? "过程记录")}</summary>
        <small>{String(item.at ?? "")} · {String(item.status ?? item.state ?? "")} · {String(item.source ?? "")}</small>
        <p>来源助手：{String(item.delegation_id ?? "未知")}{item.work_item_id ? ` · 工作：${String(item.work_item_id)}` : ""}</p>
        {typeof item.observation_kind === "string" && <p>观察类型：{item.observation_kind} · {String(item.verification)}</p>}
        {typeof item.source_delegation_id === "string" && <p>消息发送者：{item.source_delegation_id} · 接收/执行助手：{String(item.delegation_id)}</p>}
        {item.truncated === true && <p className="task-muted">此视图有截断，原件请按来源读取。</p>}
        {typeof item.artifact_id === "string" && <button className="task-link" onClick={() => onEvidence(item.artifact_id as string)}>读取命中原件</button>}
        {Array.isArray(item.evidence_refs) && item.evidence_refs.filter((ref): ref is string => typeof ref === "string").map(ref => <button key={ref} className="task-link" onClick={() => onEvidence(ref)}>观察/消息依据 · {ref.slice(0, 8)}</button>)}
        {Array.isArray(item.artifact_refs) && item.artifact_refs.map((ref: Record<string, unknown>) => typeof ref.artifact_id === "string" && <button key={ref.artifact_id} className="task-link" onClick={() => onEvidence(ref.artifact_id as string)}>来源文件 · {String(ref.summary ?? ref.artifact_id)}</button>)}
      </details>)}
      {Array.isArray(page.coverage?.skipped_sources) && page.coverage.skipped_sources.length > 0 && <p className="task-muted">部分原件因大小、格式或可用性未搜索，结果不代表完整全文。</p>}
      {page.has_more && <button disabled={busy} className="task-link" onClick={() => void search(page.next_cursor)}>继续查找</button>}
    </>}
  </section>;
}
