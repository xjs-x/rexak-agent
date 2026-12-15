import { useEffect, useState } from "react";
import { api } from "../api/client";
import { ExecutionPanel } from "../ExecutionPanel";

export function ExecutorPage({ sessionId, sessionTitle }: { sessionId: string; sessionTitle: string }) {
  const [environment, setEnvironment] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setEnvironment(null);
    setError("");
    if (!sessionId) return;
    let active = true;
    void api.executionEnvironment(sessionId)
      .then((report) => { if (active) setEnvironment(report as unknown as Record<string, unknown>); })
      .catch((cause) => { if (active) setError(String(cause instanceof Error ? cause.message : cause)); });
    return () => { active = false; };
  }, [sessionId]);

  const facts = environment
    ? Object.entries(environment).filter(([, value]) => ["string", "number", "boolean"].includes(typeof value))
    : [];

  return (
    <div className="rx-content">
      <div className="rx-page-head">
        <div>
          <div className="rx-page-title">执行岛</div>
          <div className="rx-page-sub">执行环境身份、资源与值班委托；范围最终判定在执行端完成。</div>
        </div>
      </div>
      {!sessionId ? (
        <div className="rx-card"><div className="rx-empty">先在"对话"中选择一个任务，再核对执行环境。</div></div>
      ) : (
        <>
          <div className="rx-card" style={{ marginBottom: 12 }}>
            <div className="rx-card-head"><div className="rx-card-title">执行环境{sessionTitle ? <span className="rx-card-sub">{sessionTitle}</span> : null}</div></div>
            <div className="rx-card-body">
              {error ? <div className="rx-empty">{error}</div> : (
                <dl className="rx-dl">
                  {facts.map(([key, value]) => (
                    <div key={key} style={{ display: "contents" }}>
                      <dt>{key}</dt><dd className="rx-mono">{String(value)}</dd>
                    </div>
                  ))}
                  {!facts.length && <div className="rx-muted">读取中…</div>}
                </dl>
              )}
            </div>
          </div>
          <div className="rx-card">
            <div className="rx-card-head"><div className="rx-card-title">资源与值班</div></div>
            <div className="rx-card-body"><ExecutionPanel sessionId={sessionId} /></div>
          </div>
          <div className="rx-card" style={{ marginTop: 12 }}>
            <div className="rx-card-head"><div className="rx-card-title">安全边界</div></div>
            <div className="rx-card-body" style={{ fontSize: 12.5, lineHeight: 1.9 }}>
              <div>· 执行端不持有模型 API Key 与数据库凭据</div>
              <div>· 范围拒绝不可经编码、重定向或更换工具绕过；重定向逐跳复检</div>
              <div>· localhost 指执行岛本机，需要显式目标映射</div>
              <div>· 云元数据与控制端管理面默认拒绝</div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
