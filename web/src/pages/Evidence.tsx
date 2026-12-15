import { useCallback, useEffect, useState } from "react";
import { api, type ArtifactPreview, type Attachment, type ReportItem } from "../api/client";
import { AttachmentCards, formatSize } from "../console/Attachments";

export function EvidencePage({ sessionId, sessionTitle }: { sessionId: string; sessionTitle: string }) {
  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [refs, setRefs] = useState<string[]>([]);
  const [version, setVersion] = useState<number | null>(null);
  const [preview, setPreview] = useState<ArtifactPreview | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    setAttachments([]);
    setReports([]);
    setRefs([]);
    setPreview(null);
    setVersion(null);
    setError("");
    if (!sessionId) return;
    let active = true;
    void (async () => {
      try {
        const [attachmentPage, reportPage] = await Promise.all([api.attachments(sessionId), api.reports(sessionId)]);
        if (!active) return;
        setAttachments(attachmentPage.attachments ?? []);
        setReports(reportPage.reports);
        const latest = reportPage.reports.at(-1);
        if (latest) {
          const detail = await api.report(sessionId, latest.version);
          if (!active) return;
          setVersion(latest.version);
          setRefs(detail.artifact_refs ?? []);
        }
      } catch (cause) {
        if (active) setError(String(cause instanceof Error ? cause.message : cause));
      }
    })();
    return () => { active = false; };
  }, [sessionId]);

  const openPreview = useCallback(async (id: string) => {
    setNotice("");
    try {
      setPreview(await api.artifact(id));
    } catch (cause) {
      setPreview(null);
      setNotice(String(cause instanceof Error ? cause.message : cause));
    }
  }, []);

  return (
    <div className="rx-content">
      <div className="rx-page-head">
        <div>
          <div className="rx-page-title">证据与产物</div>
          <div className="rx-page-sub">会话附件与报告引用工件；预览走脱敏接口，长正文不进入事件流。</div>
        </div>
      </div>
      {!sessionId ? (
        <div className="rx-card"><div className="rx-empty">先在"对话"中选择一个任务。</div></div>
      ) : (
        <>
          <div className="rx-grid rx-cols-side">
            <div className="rx-card">
              <div className="rx-card-head">
                <div className="rx-card-title">会话附件<span className="rx-card-sub">{sessionTitle}</span></div>
                <span className="rx-card-sub" style={{ marginLeft: "auto" }}>{attachments.length} 个</span>
              </div>
              <div className="rx-card-body">
                {attachments.length ? <AttachmentCards sessionId={sessionId} attachments={attachments} /> : <div className="rx-empty">该对话没有附件。</div>}
              </div>
            </div>
            <div className="rx-card">
              <div className="rx-card-head"><div className="rx-card-title">报告引用工件{version ? <span className="rx-card-sub">报告 v{version}</span> : null}</div></div>
              <div className="rx-table-wrap">
                <table className="rx-table">
                  <tbody>
                    {refs.map((id) => (
                      <tr key={id}>
                        <td className="rx-mono" style={{ wordBreak: "break-all" }}>{id}</td>
                        <td style={{ width: 80, textAlign: "right" }}><button className="rx-btn ghost" onClick={() => void openPreview(id)}>预览</button></td>
                      </tr>
                    ))}
                    {!refs.length && <tr><td className="rx-empty">{error || (reports.length ? "最新报告没有引用工件。" : "还没有报告，生成后可在此核对引用工件。")}</td></tr>}
                  </tbody>
                </table>
              </div>
              {reports.length > 1 ? (
                <div className="rx-card-body rx-hint">历史版本共 {reports.length} 个；此处显示最新版本的引用清单。</div>
              ) : null}
            </div>
          </div>
          <div className="rx-card" style={{ marginTop: 12 }}>
            <div className="rx-card-head"><div className="rx-card-title">工件预览</div>
              {preview ? <span className="rx-card-sub" style={{ marginLeft: "auto" }}>{preview.media_type} · {formatSize(preview.byte_size)} · sha256 {preview.sha256.slice(0, 12)}…</span> : null}
            </div>
            {preview ? (
              <div className="rx-card-body">
                <pre className="rx-mono" style={{ background: "var(--rx-muted)", borderRadius: 8, padding: 12, whiteSpace: "pre-wrap", wordBreak: "break-all", maxHeight: 360, overflow: "auto" }}>{preview.preview || "（无可预览文本）"}</pre>
                {preview.note ? <div className="rx-hint">{preview.note}</div> : null}
              </div>
            ) : (
              <div className="rx-empty">{notice || "从上方引用清单选择工件查看脱敏预览。"}</div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
