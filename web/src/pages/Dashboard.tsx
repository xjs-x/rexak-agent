import { useMemo, useState } from "react";
import type { AgentEvent, ModelSettings, SessionItem, UsageSummary } from "../api/client";
import type { PageId } from "../shell/AppShell";

const ACTIVE_RUN = new Set(["running", "waiting_user", "waiting_tool", "paused", "pending", "cancelling", "queued"]);

function shortTime(value: string | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" });
}

export function Dashboard({
  projects,
  standalone,
  recent,
  sessionId,
  sessionTitle,
  usage,
  modelSettings,
  executorState,
  executorId,
  events,
  onOpenSession,
  onNavigate,
  ready,
}: {
  projects: Array<{ id: string; name: string; sessions: SessionItem[] }>;
  standalone: SessionItem[];
  recent: SessionItem[];
  sessionId: string;
  sessionTitle: string;
  usage: UsageSummary | null;
  modelSettings: ModelSettings | null;
  executorState: string;
  executorId: string | null;
  events: AgentEvent[];
  onOpenSession: (id: string) => void;
  onNavigate: (page: PageId) => void;
  ready: boolean;
}) {
  const [guide, setGuide] = useState(() => localStorage.getItem("rexak-results-guide-dismissed") !== "1");
  const toggleGuide = () => {
    localStorage.setItem("rexak-results-guide-dismissed", guide ? "1" : "0");
    setGuide(!guide);
  };
  const allSessions = useMemo(
    () => [...projects.flatMap((project) => project.sessions), ...standalone],
    [projects, standalone],
  );
  const activeCount = allSessions.filter((session) => session.latest_run_status && ACTIVE_RUN.has(session.latest_run_status)).length;
  const projectName = useMemo(() => {
    const map = new Map<string, string>();
    projects.forEach((project) => project.sessions.forEach((session) => map.set(session.id, project.name)));
    return map;
  }, [projects]);
  const latestEvents = events.slice(-8).reverse();
  const currencies = usage ? Object.values(usage.by_currency ?? {}) : [];

  const stats: Array<{ label: string; value: string; foot: string }> = [
    { label: "对话任务", value: String(allSessions.length), foot: `独立聊天 ${standalone.length} · 项目内 ${allSessions.length - standalone.length}` },
    { label: "进行中的 Run", value: String(activeCount), foot: "按各对话最近 Run 状态统计" },
    { label: "项目", value: String(projects.length), foot: "启动时载入最近 8 个项目的会话" },
    {
      label: "执行岛",
      value: executorState === "online" ? "在线" : executorState === "checking" ? "核对中" : executorState === "offline" ? "离线" : "未选择会话",
      foot: executorId ? `实例 ${executorId}` : "选择对话后核对执行环境",
    },
    {
      label: "默认模型",
      value: modelSettings?.default_model || "未配置",
      foot: modelSettings?.default_provider ? `供应商 ${modelSettings.default_provider}` : "在模型与用量页配置",
    },
  ];

  return (
    <div className="rx-content">
      <main className="home-reader">
        <header className="home-intro"><div><h1>研究工作台</h1>
          <p>集中查看研究任务、漏洞发现与证据报告。</p></div>
          <button className="rx-btn primary" onClick={() => onNavigate("reports")}>查看研究成果 <span aria-hidden="true">→</span></button></header>
        <section className="home-section"><h2>最近任务</h2>
          {!ready && <p role="status">正在连接本机服务，任务清单尚未就绪。</p>}
          {ready && !recent.length && <p>还没有可查看的研究任务。有记录后，发现和报告会按任务归档。</p>}
          <div className="results-directory">{recent.slice(0, 8).map(session => <button key={session.id} onClick={() => onOpenSession(session.id)}>
            <span><strong>{session.title || "未命名任务"}</strong><small>{projectName.get(session.id) ?? "独立任务"}</small></span>
            <span className="result-arrow" aria-hidden="true">→</span></button>)}</div>
        </section>
        <section className="home-guide"><div className="results-heading"><h2>成果阅读指南</h2>
          <button className="rx-btn" aria-expanded={guide} onClick={toggleGuide}>{guide ? "收起指南" : "打开指南"}</button></div>
          {guide && <ol><li><strong>选择任务</strong><span>打开研究成果，可按项目和名称查找任务。</span></li>
            <li><strong>核对发现</strong><span>打开一条发现，阅读验证依据，并核对关联文件。</span></li>
            <li><strong>导出报告</strong><span>在报告版本中选择快照，预览或下载 Markdown、HTML 文件。</span></li></ol>}
        </section>
      <details className="home-diagnostics"><summary>用量与运行诊断</summary>
      <div className="rx-grid rx-stats" style={{ marginBottom: 12 }}>
        {stats.map((stat) => (
          <div className="rx-card rx-stat" key={stat.label}>
            <div className="rx-stat-label">{stat.label}</div>
            <div className="rx-stat-value">{stat.value}</div>
            <div className="rx-stat-foot">{stat.foot}</div>
          </div>
        ))}
      </div>

      <div className="rx-grid rx-cols-dash">
        <div className="rx-card">
          <div className="rx-card-head">
            <div className="rx-card-title">当前对话用量{sessionTitle ? <span className="rx-card-sub">{sessionTitle}</span> : null}</div>
            {sessionId ? (
              <button className="rx-btn ghost" style={{ marginLeft: "auto" }} onClick={() => onNavigate("models")}>模型与用量 →</button>
            ) : null}
          </div>
          {!sessionId ? (
            <div className="rx-empty">尚未选择对话。从下方"最近对话"进入一个任务后，这里显示其 Token 与费用。</div>
          ) : !usage ? (
            <div className="rx-empty">正在读取用量…</div>
          ) : (
            <div className="rx-table-wrap">
              <table className="rx-table">
                <thead>
                  <tr><th>币种</th><th>输入</th><th>缓存读</th><th>输出</th><th>已计价费用</th></tr>
                </thead>
                <tbody>
                  {currencies.map((entry) => (
                    <tr key={entry.currency}>
                      <td>{entry.currency}</td>
                      <td className="rx-num">{entry.input_tokens.toLocaleString()}</td>
                      <td className="rx-num">{entry.cache_read_tokens.toLocaleString()}</td>
                      <td className="rx-num">{entry.output_tokens.toLocaleString()}</td>
                      <td className="rx-mono">{entry.known_cost}</td>
                    </tr>
                  ))}
                  {!currencies.length && (
                    <tr><td colSpan={5} className="rx-muted">该对话还没有模型调用记录。</td></tr>
                  )}
                </tbody>
              </table>
              <div className="rx-card-body" style={{ paddingTop: 4 }}>
                <span className="rx-muted" style={{ fontSize: 11.5 }}>
                  调用 {usage.call_count} 次 · 未定价 {usage.unpriced_calls} · 用量未知 {usage.unknown_usage_calls}
                </span>
                {usage.note ? <div className="rx-hint">{usage.note}</div> : null}
              </div>
            </div>
          )}
        </div>

      </div>

      <div className="rx-card" style={{ marginTop: 12 }}>
        <div className="rx-card-head">
          <div className="rx-card-title">当前对话活动</div>
          {sessionId ? <button className="rx-btn ghost" style={{ marginLeft: "auto" }} onClick={() => onNavigate("runs")}>运行台 →</button> : null}
        </div>
        {!sessionId ? (
          <div className="rx-empty">选择对话后显示事件流。</div>
        ) : (
          <div className="rx-timeline">
            {latestEvents.map((event) => (
              <div className="rx-tl-row" key={`${event.session_seq}-${event.type}`}>
                <span className="rx-tl-time">{shortTime((event as { occurred_at?: string }).occurred_at)}</span>
                <div className="rx-tl-main">
                  <span className="rx-tl-tool">{event.type}</span>
                  <div className="rx-tl-text">seq {event.session_seq}{event.run_id ? ` · run ${String(event.run_id).slice(0, 8)}` : ""}</div>
                </div>
              </div>
            ))}
            {!latestEvents.length && <div className="rx-empty">暂无事件。</div>}
          </div>
        )}
      </div>
      </details></main>
    </div>
  );
}
