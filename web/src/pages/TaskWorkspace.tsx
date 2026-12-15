import { useEffect, useState } from "react";
import type { ConversationEntry, FindingItem, PlanRead, RunItem, Snapshot } from "../api/client";
import { useTaskResources } from "./taskReads";
import { mainActivity, readable, type Status, type WorkCard } from "./taskPresentation";
import { WorkerTraceSearch } from "./WorkerTraceSearch";

export type TaskTab = "overview" | "team" | "conversation" | "results";
const tabs: Array<[TaskTab, string]> = [
  ["overview", "总览"], ["team", "任务台"], ["conversation", "对话"], ["results", "成果"],
];

export const confirmed = (finding: FindingItem) => finding.status === "confirmed" && !!finding.verification_id;

export function TaskStatus({ status }: { status: Status }) {
  return <span className={`task-status ${status.tone ?? ""}`}><span aria-hidden="true" />{status.label}</span>;
}

export function TaskHeader({ title, project, status, tab, onTab }: {
  title: string; project?: string; status?: Status; tab: TaskTab; onTab: (tab: TaskTab) => void;
}) {
  return <header className="task-heading">
    <div className="task-frame">
      {project && <div className="task-project">{project}</div>}
      <div className="task-title-row"><h1>{title || "未命名任务"}</h1>{status && <TaskStatus status={status} />}</div>
      <nav className="task-tabs" aria-label="任务页面">
        {tabs.map(([key, label]) => <button key={key} aria-current={tab === key ? "page" : undefined} onClick={() => onTab(key)}>{label}</button>)}
      </nav>
    </div>
  </header>;
}

type ProgressProps = {
  snapshot: Snapshot;
  run: RunItem | null;
  plan: PlanRead | null;
  cards: WorkCard[];
  teamLoading: boolean;
  teamStale: boolean;
  limited: boolean;
  total?: number;
  onLoadMore?: () => void;
};

const isPending = (card: WorkCard) => ["待分配", "已分配", "执行中"].includes(card.status.label);
const isDone = (card: WorkCard) => card.status.label === "已完成";

export function TaskOverview({ snapshot, run, plan, cards, teamLoading, teamStale, limited, total, conversation, findings, onTeam, onResults, onRuns }: ProgressProps & {
  conversation: ConversationEntry[];
  findings: FindingItem[];
  onTeam: (id?: string) => void;
  onResults: (id?: string) => void;
  onRuns: () => void;
}) {
  const objective = readable(snapshot.mission?.objective || run?.objective || conversation.find(entry => entry.role === "user")?.preview);
  const working = new Set(cards.filter(card => card.started && card.owner).map(card => card.owner)).size;
  const progress = [
    [cards.filter(isDone).length, "项已完成"],
    [cards.filter(card => card.started).length, "项执行中"],
    [cards.filter(card => isPending(card) && !card.started).length, "项等待处理"],
  ] as const;
  const issues = cards.filter(card => card.status.tone === "problem" || card.needsAttention);
  const reliable = findings.filter(confirmed).slice(0, 3);
  const recent = [...cards].filter(card => card.status.tone !== "problem")
    .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt)).slice(0, 3);
  const focus = readable(plan?.current_focus?.intent || plan?.steps.find(step => step.status === "in_progress")?.description);
  const needsUser = ["waiting_user", "needs_user"].includes(snapshot.mission?.main_state ?? "") || run?.status === "waiting_user";
  const main = mainActivity(snapshot, run, cards.some(isPending));
  return <div className="task-scroll">
    <div className="task-frame task-content">
      <section className="task-card task-goal">
        <h2>任务目标</h2><p>{objective || "此任务暂无可显示的目标。"}</p>
      </section>
      <div className="task-grid task-overview-grid">
        <section className="task-card">
          <h2>当前进度</h2>
          <div className="task-current"><strong>主智能体</strong><span>{main}</span>{focus && run?.status === "running" && <p>{focus}</p>}</div>
          {working > 0 && <p>{working} 位协作助手正在工作</p>}
          {progress.some(([count]) => count > 0) && <ul className="task-progress">{progress.filter(([count]) => count > 0).map(([count, label]) => <li key={label}><strong>{count}</strong> {label}</li>)}</ul>}
          {teamLoading ? <p className="task-muted" role="status">正在读取协作进展…</p>
            : teamStale ? <p className="task-muted" role="status">部分协作进展暂未更新。</p>
            : !cards.length && <p className="task-muted">暂无协作任务。</p>}
          {limited && <p className="task-muted">进度按已载入的 {cards.length} 项统计{total ? `（共 ${total} 项）` : ""}。</p>}
          {!!cards.length && <button className="task-link" onClick={() => onTeam()}>查看协作进展 <span aria-hidden="true">→</span></button>}
        </section>
        <section className="task-card">
          <h2>最近进展</h2>
          {recent.length ? <ul className="task-list">{recent.map(card => <li key={card.id}>
            <button className="task-link" onClick={() => onTeam(card.id)}>{card.title}</button><span>{card.status.label}</span>
          </li>)}</ul> : <p className="task-muted">暂无协作动态。</p>}
        </section>
        <section className="task-card">
          <h2>可靠成果</h2>
          {reliable.length ? <ul className="task-list">
            {reliable.map(finding => <li key={finding.id}><button className="task-link" onClick={() => onResults(finding.id)}>{readable(finding.title) || "已确认的发现"}</button></li>)}
          </ul> : <p className="task-muted">已确认的成果会出现在这里。</p>}
          <button className="task-link" onClick={() => onResults()}>查看成果 <span aria-hidden="true">→</span></button>
        </section>
        {(issues.length > 0 || needsUser || ["failed", "recovering"].includes(run?.status ?? "")) && <section className="task-card">
          <h2>需要关注</h2>
          {needsUser && <p>主智能体正在等待你的补充。可以在对话中回复。</p>}
          {issues.slice(0, 3).map(card => <p key={card.id}><button className="task-link" onClick={() => onTeam(card.id)}>{card.title}</button> · {card.activity || "需要查看进展"}</p>)}
          <button className="task-link" onClick={onRuns}>查看高级运行记录 <span aria-hidden="true">→</span></button>
        </section>}
      </div>
    </div>
  </div>;
}

export function TaskTeam({ snapshot, run, plan, cards, teamLoading, teamStale, limited, total, onLoadMore, focusId, onSource, onResult, onEvidence, onRuns }: ProgressProps & {
  focusId?: string;
  onSource: (id: string) => void;
  onResult: (id: string) => void;
  onEvidence: (id: string) => void;
  onRuns: (id?: string) => void;
}) {
  const { read } = useTaskResources(snapshot.session.id, snapshot.mission?.id);
  const [filter, setFilter] = useState("全部");
  const [expanded, setExpanded] = useState<string | undefined>(focusId);
  useEffect(() => {
    if (!focusId) return;
    setExpanded(focusId);
    document.getElementById(`task-work-${focusId}`)?.scrollIntoView?.({ block: "nearest" });
  }, [focusId]);
  const focus = readable(plan?.current_focus?.intent || plan?.steps.find(step => step.status === "in_progress")?.description);
  const reason = snapshot.mission?.decision_reason;
  const decision = reason?.startsWith("本轮 Main 自然结束") ? "本轮工作已结束，任务仍保持开放。" : readable(reason);
  const sourceTitles = new Map(cards.map(card => [card.id, card.title]));
  const order = (card: WorkCard) => card.started ? 0 : card.status.tone === "problem" ? 1 : isPending(card) ? 2 : 3;
  const sorted = [...cards].sort((a, b) => order(a) - order(b) || b.updatedAt.localeCompare(a.updatedAt));
  return <div className="task-scroll">
    <div className="task-frame task-content task-team">
      {run && <WorkerTraceSearch key={`${snapshot.session.id}:${run.id}`} sessionId={snapshot.session.id} runId={run.id} onEvidence={onEvidence} />}
      <section className="task-card task-main-card">
        <h2>主智能体</h2>
        <details><summary>整体目标</summary><p>{readable(snapshot.mission?.objective || run?.objective)}</p></details>
        <p><strong>{mainActivity(snapshot, run, cards.some(isPending))}</strong></p>
        {focus && <div className="task-detail"><h3>当前重点</h3><p>{focus}</p></div>}
        {decision && <details className="task-detail"><summary>最近判断</summary><p>{decision}</p></details>}
        <button className="task-link" onClick={() => onRuns()}>高级运行记录 <span aria-hidden="true">→</span></button>
      </section>
      <section className="task-work-list" aria-label="协作任务">
        <h2>协作任务</h2>
        {teamLoading && <p className="task-muted" role="status">正在读取协作任务…</p>}
        {teamStale && <p className="task-muted" role="status">部分协作记录暂未更新，正在重试。</p>}
        {limited && <p className="task-muted">已显示 {cards.length} 项协作任务{total ? `（共 ${total} 项）` : ""}。</p>}
        {onLoadMore && limited && <button className="task-link" onClick={onLoadMore}>加载更多任务 <span aria-hidden="true">↓</span></button>}
        {!teamLoading && !teamStale && !cards.length && <div className="task-card task-muted">暂时没有协作任务。新任务会自动出现在这里。</div>}
        <div className="task-actions" aria-label="筛选任务">
          {["全部", "进行中", "等待处理", "遇到问题", "已完成", "已取消"].map(value => <button key={value} className="task-link" aria-pressed={filter === value} onClick={() => setFilter(value)}>{value}</button>)}
        </div>
        {sorted.filter(card => filter === "全部" || (filter === "进行中" ? card.started : filter === "等待处理" ? isPending(card) && !card.started : filter === "遇到问题" ? card.needsAttention || card.status.tone === "problem" : card.status.label === filter)).map(card => {
          const open = expanded === card.id;
          const findings = read?.workerFindings.filter(finding => (finding.work_item_id || finding.delegation_id) === card.id) ?? [];
          return <article className="task-card task-work-card" key={card.id} id={`task-work-${card.id}`}>
            <button className="task-work-toggle" aria-expanded={open} aria-controls={`task-body-${card.id}`} onClick={() => setExpanded(open ? undefined : card.id)}>
              <span><strong>{card.title}</strong>{card.owner && <small>{card.owner}</small>}</span>
              <TaskStatus status={card.status} /><span className="task-expand" aria-hidden="true">{open ? "−" : "+"}</span>
            </button>
            {!open && findings.length > 0 && <p className="task-line-clamp">已共享 {findings.length} 条观察与发现 · {readable(findings[0]?.summary)}</p>}
            {!open && (card.result || card.activity || card.source) && <p className="task-line-clamp">{card.result ? (card.resultArtifact ? "已保存结果文件，展开查看成果。" : "助手已提交工作总结。") : card.activity || card.origin}</p>}
            {open && <div className="task-work-body" id={`task-body-${card.id}`}>
              <div className="task-detail"><h3>工作目标</h3><p>{card.objective || "暂无目标说明。"}</p>{card.background && <p>{card.background}</p>}</div>
              <div className="task-detail"><h3>任务来源</h3><p>{card.origin}</p>
                {card.source && <p>{sourceTitles.has(card.source)
                  ? <button className="task-link" onClick={() => onSource(card.source!)}>接续「{sourceTitles.get(card.source)}」</button>
                  : "根据之前的协作任务继续工作。"}</p>}
              </div>
              {findings.map(finding => <div className="task-detail" key={finding.id}><h3>{finding.observation_kind ? `中间观察 · ${finding.observation_kind} · 待验证` : "阶段发现 · 待验证"}</h3><p>{readable(finding.summary)}</p><small>{new Date(finding.at).toLocaleString()} · {finding.notify_main === false ? "共享查询可见，未通知主智能体" : finding.delivered_at ? "已交付主智能体" : "交付待确认"}</small><div className="task-actions">{finding.evidence_refs.map((id, index) => <button key={id} className="task-link" onClick={() => onEvidence(id)}>来源文件 {index + 1}</button>)}</div></div>)}
              {card.activity && <div className="task-detail"><h3>最近进展</h3><p>{card.activity}</p></div>}
              <div className="task-detail"><h3>工作成果</h3><p>{card.result || (card.resultArtifact ? "已保存结果文件。" : "暂无可查看的结果。")}</p>
                {(card.result || card.resultArtifact) && <button className="task-link" onClick={() => onResult(card.id)}>查看协作成果</button>}
                {!!card.evidence.length && <div className="task-actions">{card.evidence.map((id, index) => <button key={id} className="task-link" onClick={() => onEvidence(id)}>查看相关证据{card.evidence.length > 1 ? ` ${index + 1}` : ""}</button>)}</div>}
              </div>
              {card.diagnosticId && <button className="task-link" onClick={() => onRuns(card.diagnosticId)}>查看详细运行记录 <span aria-hidden="true">→</span></button>}
            </div>}
          </article>;
        })}
      </section>
    </div>
  </div>;
}
