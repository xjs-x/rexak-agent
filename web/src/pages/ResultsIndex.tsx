import { useEffect, useState } from "react";
import { api, type ProjectItem, type SessionItem } from "../api/client";
import { ShellIcon } from "../shell/icons";

export function ResultsIndex({ projects, ready, onSelect }: { projects: ProjectItem[]; ready: boolean; onSelect: (id: string) => void }) {
  const [project, setProject] = useState("");
  const [query, setQuery] = useState("");
  const [epoch, setEpoch] = useState(0);
  const [list, setList] = useState<{ project: string; rows?: SessionItem[]; failed?: boolean }>();
  useEffect(() => {
    let active = true;
    if (!ready) return;
    setList(undefined);
    void api.allSessions(project || null).then(rows => {
      if (active) setList({ project, rows });
    }).catch(() => {
      if (active) setList({ project, failed: true });
    });
    return () => { active = false; };
  }, [project, ready, epoch]);
  const current = list?.project === project ? list : undefined;
  const rows = current?.rows?.filter(row => row.title.toLowerCase().includes(query.trim().toLowerCase()));
  return <main className="results-index">
    <div className="results-index-inner">
      <header><h1>研究成果</h1><p>选择研究任务，查看漏洞发现、核对证据或导出报告。</p></header>
      <div className="results-filters">
        <label>所属项目<select value={project} onChange={event => { setProject(event.target.value); setQuery(""); }}>
          <option value="">独立任务</option>{projects.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></label>
        <label>搜索任务<input type="search" placeholder="输入任务名称" value={query} onChange={event => setQuery(event.target.value)} /></label>
      </div>
      <section aria-label="任务成果目录" className="results-directory">
        {!current && <p role="status">正在读取任务…</p>}
        {current?.failed && <p role="alert">暂时无法读取任务。<button className="rx-btn" onClick={() => setEpoch(epoch + 1)}>重新读取</button></p>}
        {rows && !rows.length && <p role="status">{query ? "没有匹配的任务，请调整搜索词。" : "这里还没有任务。可以切换项目查看其他任务的成果。"}</p>}
        {rows?.map(row => <button key={row.id} onClick={() => onSelect(row.id)}>
          <span className="results-file"><ShellIcon name="file" size={19} /></span>
          <span><strong>{row.title || "未命名任务"}</strong><small>创建于 {new Date(row.created_at).toLocaleDateString("zh-CN")}</small></span>
          <span className="result-arrow" aria-hidden="true">→</span>
        </button>)}
      </section>
    </div>
  </main>;
}
