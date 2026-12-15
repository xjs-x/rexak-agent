import { useEffect, useEffectEvent, useState } from "react";
import { api, type FindingItem } from "../api/client";
import { AttachmentCards } from "../console/Attachments";
import { reportVersionLabel, weaknessStatusLabel } from "../console/labels";
import { confirmed } from "./TaskWorkspace";
import { readable, workTitle, type WorkCard } from "./taskPresentation";
import { useTaskResources } from "./taskReads";

type Page = Awaited<ReturnType<typeof api.findings>>;
type ResourceRead = ReturnType<typeof useTaskResources>["read"];

// The list supplies ordering and details. The session snapshot only tells us
// which already displayed records have changed since their page was read.
function useResultPages(sessionId: string, read: ResourceRead, snapshot: FindingItem[]) {
  const [depth, setDepth] = useState(1);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const [pages, setPages] = useState<Page[]>([]);
  const currentView = useEffectEvent(() => ({
    old: pages,
    records: new Map(snapshot.map(item => [item.id, item])),
  }));

  useEffect(() => {
    if (!read || read.findingsUnavailable) {
      setLoading(false);
      return;
    }
    let active = true;
    const { old, records } = currentView();
    // A head insertion can push the last visible row onto a new page. Follow
    // one overflow page only when the reader had reached the end explicitly.
    const keepEnd = old.length > 1 && old.at(-1)?.next_offset == null;
    const limit = Math.max(depth, old.length + Number(keepEnd));
    const head = { findings: read.findings, next_offset: read.findingsNext };
    const update = async () => {
      const next: Page[] = [head];
      let shifted = head.findings.length !== old[0]?.findings.length ||
        head.findings.some((row, i) => old[0]?.findings[i]?.id !== row.id);
      let offset = head.next_offset;
      while (offset != null && next.length < limit) {
        const prior = old[next.length];
        const changed = prior?.findings.some(item => {
          const now = records.get(item.id);
          return !now || now.revision !== item.revision || now.status !== item.status ||
            now.verification_id !== item.verification_id ||
            (now.revision == null && now.title !== item.title);
        });
        const reuse = prior && !shifted && !changed;
        if (!reuse) setLoading(true);
        const page = reuse ? prior : await api.findings(sessionId, offset);
        if (!active) return;
        shifted ||= !prior || page.findings.length !== prior.findings.length ||
          page.findings.some((row, i) => prior.findings[i]?.id !== row.id);
        next.push(page);
        offset = page.next_offset;
      }
      const ids = next.flatMap(page => page.findings.map(item => item.id));
      if (new Set(ids).size !== ids.length) throw new Error("读取期间分页发生变化");
      setPages(next);
      setFailed(false);
    };
    void update().catch(() => {
      if (active) setFailed(true);
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [sessionId, read, depth]);
  return {
    visible: pages.flatMap(page => page.findings),
    more: pages.at(-1)?.next_offset != null,
    loadMore: () => setDepth(pages.length + 1),
    failed, loading,
  };
}

export function TaskResults({ sessionId, missionId, finalReply, findings, cards, focusId, onFinding, onEvidence, onReport, onWork }: {
  sessionId: string;
  missionId?: string;
  finalReply?: { id: string; preview: string };
  findings: FindingItem[];
  cards: WorkCard[];
  focusId?: string;
  onFinding: (id: string) => void;
  onEvidence: (id: string) => void;
  onReport: (version: number) => void;
  onWork: (id: string) => void;
}) {
  const { read, refresh } = useTaskResources(sessionId, missionId);
  const [section, setSection] = useState("漏洞发现");
  const { visible, more, loadMore, failed, loading } = useResultPages(sessionId, read, findings);
  const stale = !!read?.findingsUnavailable || failed;
  const [creating, setCreating] = useState(false);
  const [reportNotice, setReportNotice] = useState("");
  const [reportError, setReportError] = useState("");
  async function createReport() {
    if (creating) return;
    setCreating(true);
    setReportNotice("");
    setReportError("");
    try {
      const report = await api.createReport(sessionId);
      setReportNotice(`报告 v${report.version} · ${reportVersionLabel(report)}`);
    } catch (cause) {
      setReportError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setCreating(false);
      refresh();
    }
  }
  const results = cards.filter(card => card.result || card.resultArtifact);
  const evidence = new Map<string, string>();
  for (const finding of visible) for (const id of finding.evidence_refs ?? []) evidence.set(id, readable(finding.title));
  for (const card of cards) for (const id of card.evidence) if (!evidence.has(id)) evidence.set(id, card.title);
  for (const finding of read?.workerFindings ?? []) for (const id of finding.evidence_refs) {
    if (!evidence.has(id)) evidence.set(id, workTitle(readable(finding.objective)));
  }
  for (const id of read?.reportEvidence ?? []) if (!evidence.has(id)) evidence.set(id, "最近完成的报告");
  const reports = [...(read?.reports ?? [])].sort((a, b) => b.version - a.version);
  const workerNotes = read?.workerFindings.filter(row => !row.observation_kind) ?? [];
  useEffect(() => {
    if (focusId) setSection(cards.some(card => card.id === focusId) ? "补充材料" : "漏洞发现");
  }, [focusId]); // 只在用户跳转时切换，后台刷新保留当前阅读位置。
  useEffect(() => {
    if (focusId) document.getElementById(`task-result-${focusId}`)?.scrollIntoView?.({ block: "nearest" });
  }, [focusId, section]);
  const retry = <button className="task-link" onClick={refresh}>重新读取</button>;
  return <div className="task-scroll"><div className="task-frame task-content results-reader">
    <nav className="results-sections" aria-label="成果分类">{["漏洞发现", "报告版本", "证据与文件", "补充材料"].map(name =>
      <button key={name} aria-pressed={section === name} onClick={() => setSection(name)}>{name}</button>)}</nav>
    {section === "漏洞发现" && <section className="results-sheet">
      <header className="results-heading"><div><h2>漏洞发现</h2><p>显示本会话的记录，包含此前任务。</p></div>
        {!!read && !stale && <span className="result-count">{more ? "已载入" : "共"} {visible.length} 条</span>}
      </header>
      {!read && <p role="status">正在读取发现…</p>}
      {stale && <p className="result-warning" role="status">发现清单暂时无法更新。已有记录的状态待核对。 {retry}</p>}
      {read && !stale && !visible.length && <p>本会话尚无已登记的漏洞发现。</p>}
      {[true, false].map(verified => {
        const group = visible.filter(finding => (!stale && confirmed(finding)) === verified);
        if (!group.length) return null;
        return <section className={verified ? "result-group result-verified" : "result-group"} key={String(verified)}>
          <h3>{stale ? "上次读取的记录" : verified ? "已验证" : "其他发现"} <small>{group.length}</small></h3>
          {group.map(finding => <article key={finding.id} id={`task-result-${finding.id}`}>
            <span className={`result-state ${verified ? "verified" : ""}`}>{stale ? "状态待核对" : verified ? "已验证" : finding.status === "confirmed" ? "需复核验证记录" : weaknessStatusLabel(finding.status)}</span>
            {finding.revision != null && <small className="result-revision">修订 {finding.revision}</small>}
            <h4><button className="result-title" onClick={() => onFinding(finding.id)}>{readable(finding.title) || "未命名发现"}</button></h4>
            {finding.description && <p className="task-line-clamp">{readable(finding.description)}</p>}
            <div className="task-actions"><button className="task-link" onClick={() => onFinding(finding.id)}>查看发现</button>
              {finding.evidence_refs?.length ? <span className="task-muted">{finding.evidence_refs.length} 份关联证据</span> : null}</div>
          </article>)}
        </section>;
      })}
      {more && !stale && <button className="rx-btn" disabled={loading} onClick={loadMore}>{loading ? "正在读取…" : "读取更早的发现"}</button>}
    </section>}
    {section === "报告版本" && <section className="results-sheet">
      <header className="results-heading"><div><h2>报告版本</h2><p>报告覆盖整个会话。历史版本保留生成时的内容。</p></div>
        <button className="rx-btn primary" disabled={creating} onClick={() => void createReport()}>{creating ? "正在生成…" : "生成报告"}</button></header>
      {reportNotice && <p role="status">{reportNotice}</p>}
      {reportError && <div role="alert"><p>未能确认新版本是否已生成。请先核对版本清单。</p>
        <details><summary>查看诊断信息</summary>{reportError}</details></div>}
      {!read && <p role="status">正在读取报告…</p>}
      {read?.reportsUnavailable && <p role="status">暂时无法更新报告清单。 {retry}</p>}
      {read && !read.reportsUnavailable && !reports.length && <p>尚无报告。生成第一份报告即可预览或下载。</p>}
      {reports.map(report => <article className="report-version" key={report.version}>
        <div><span className={`result-state ${!read?.reportsUnavailable && report.status === "completed" && !report.is_historical ? "verified" : ""}`}>{read?.reportsUnavailable ? "上次读取" : reportVersionLabel(report)}</span>
          <h3>报告 v{report.version}</h3><small>{new Date(report.created_at).toLocaleString("zh-CN")}</small></div>
        {report.status === "completed" && <div className="task-actions"><button className="rx-btn" onClick={() => onReport(report.version)}>预览</button>
          <a className="rx-btn" href={api.reportExportUrl(sessionId, report.version, "markdown")} download>下载 Markdown</a>
          <a className="rx-btn" href={api.reportExportUrl(sessionId, report.version, "html")} download>下载 HTML</a></div>}
      </article>)}
    </section>}
    {section === "证据与文件" && <section className="results-sheet">
      <header><h2>证据与文件</h2><p>按引用来源核对证据，并查看任务附件。</p></header>
      {!read && <p role="status">正在读取文件…</p>}
      {(stale || read?.partial || read?.workerUnavailable) && <p role="status">部分文件来源暂时无法读取。 {retry}</p>}
      {read && !stale && !read.partial && !read.workerUnavailable && !evidence.size && !read.attachments.length && <p>本会话还没有关联文件。</p>}
      <ul className="task-list">{[...evidence].map(([id, source], index) => <li key={id}><div><strong>证据 {index + 1}</strong><p className="task-muted">{source}</p></div>
        <button className="task-link" aria-label={`预览证据 ${index + 1}`} onClick={() => onEvidence(id)}>预览</button></li>)}</ul>
      {!!read?.attachments.length && <AttachmentCards sessionId={sessionId} attachments={read.attachments} />}
    </section>}
    {section === "补充材料" && <section className="results-sheet">
      <header><h2>补充材料</h2><p>智能体答复与协作记录可供追溯。验证依据见各条发现。</p></header>
      {finalReply && <details className="result-note"><summary>最终答复</summary><p>{readable(finalReply.preview)}</p><button className="task-link" onClick={() => onEvidence(finalReply.id)}>预览归档答复</button></details>}
      {!read && <p role="status">正在读取协作记录…</p>}
      {read?.workerUnavailable && <p role="status">协作记录暂时无法更新。 {retry}</p>}
      {read && !read.workerUnavailable && !workerNotes.length && !results.length && !finalReply && <p>此任务暂无补充材料。</p>}
      {read?.workerFindings.length === 50 && <p>显示最近 50 条上报中的发现。</p>}
      {workerNotes.map(note => <article className="result-note" key={note.id}><h3>{readable(note.summary) || "协作者发现"}</h3>
        <p>{workTitle(readable(note.objective))} · {new Date(note.at).toLocaleString("zh-CN")}{note.delivered_at && " · 已送达主智能体"}</p>
        <div className="task-actions">{note.formal_finding_ids?.map(id => <button className="task-link" key={id} onClick={() => onFinding(id)}>查看已登记发现</button>)}
          {note.evidence_refs.map((id, index) => <button className="task-link" key={id} onClick={() => onEvidence(id)}>来源文件 {index + 1}</button>)}</div></article>)}
      {results.map(card => <article id={`task-result-${card.id}`} className="result-note" key={card.id}><h3>{card.title}</h3><p>{card.result}</p>
        <div className="task-actions"><button className="task-link" onClick={() => onWork(card.id)}>查看来源任务</button>
          {card.resultArtifact && <button className="task-link" onClick={() => onEvidence(card.resultArtifact!)}>查看结果文件</button>}</div></article>)}
    </section>}
  </div></div>;
}
