import { useCallback, useEffect, useState } from "react";
import { api, type ReportItem } from "../api/client";

export function ReportsPage({
  sessionId,
  sessionTitle,
  onOpenReport,
  onToast,
}: {
  sessionId: string;
  sessionTitle: string;
  onOpenReport: (version: number) => void;
  onToast: (message: string) => void;
}) {
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    if (!sessionId) return;
    setLoading(true);
    try {
      const data = await api.reports(sessionId);
      setReports(data.reports);
      setError("");
    } catch (cause) {
      setError(String(cause instanceof Error ? cause.message : cause));
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    setReports([]);
    void refresh();
  }, [refresh]);

  const create = async () => {
    if (!sessionId || busy) return;
    setBusy(true);
    try {
      const report = await api.createReport(sessionId);
      onToast(`报告 v${report.version} 已生成`);
      await refresh();
    } catch (cause) {
      onToast(String(cause instanceof Error ? cause.message : cause));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="rx-content">
      <div className="rx-page-head">
        <div>
          <div className="rx-page-title">报告</div>
          <div className="rx-page-sub">按对话生成版本化报告；引用工件缺失或校验失败时会阻止发布。</div>
        </div>
        <button className="rx-btn primary" disabled={!sessionId || busy} onClick={() => void create()}>生成新版本</button>
      </div>
      <div className="rx-card">
        <div className="rx-card-head">
          <div className="rx-card-title">报告版本{sessionTitle ? <span className="rx-card-sub">{sessionTitle}</span> : null}</div>
          {sessionId ? <button className="rx-btn ghost" style={{ marginLeft: "auto" }} onClick={() => void refresh()}>刷新</button> : null}
        </div>
        {!sessionId ? (
          <div className="rx-empty">先在"对话"中选择一个任务，再查看或生成报告。</div>
        ) : (
          <div className="rx-table-wrap">
            <table className="rx-table">
              <thead><tr><th style={{ width: 90 }}>版本</th><th>状态</th><th>类型</th><th>创建时间</th><th style={{ width: 260 }}>操作</th></tr></thead>
              <tbody>
                {reports.map((report) => (
                  <tr key={report.version}>
                    <td className="rx-mono">v{report.version}</td>
                    <td><span className="rx-tag">{report.status}</span></td>
                    <td className="rx-muted">{report.is_historical ? "历史版本" : "当前版本"}</td>
                    <td className="rx-muted">{report.created_at ? new Date(report.created_at).toLocaleString("zh-CN") : "—"}</td>
                    <td>
                      <button className="rx-btn ghost" onClick={() => onOpenReport(report.version)}>预览</button>
                      <a className="rx-btn ghost" href={api.reportExportUrl(sessionId, report.version, "markdown")} target="_blank" rel="noreferrer">Markdown</a>
                      <a className="rx-btn ghost" href={api.reportExportUrl(sessionId, report.version, "html")} target="_blank" rel="noreferrer">HTML</a>
                    </td>
                  </tr>
                ))}
                {!reports.length && !loading && (
                  <tr><td colSpan={5} className="rx-empty">{error || "该对话还没有报告。"}</td></tr>
                )}
                {loading && <tr><td colSpan={5} className="rx-empty">读取中…</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
