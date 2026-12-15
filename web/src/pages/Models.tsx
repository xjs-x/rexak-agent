import { useEffect, useState } from "react";
import { api, type ModelSettings, type PriceCatalog, type UsageSummary } from "../api/client";
import { ModelConfiguration } from "../ModelConfiguration";

export function ModelsPage({
  settings,
  onSaved,
  usage,
  sessionTitle,
}: {
  settings: ModelSettings | null;
  onSaved: (settings: ModelSettings) => void;
  usage: UsageSummary | null;
  sessionTitle: string;
}) {
  const [prices, setPrices] = useState<PriceCatalog | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void api.priceCatalog()
      .then((catalog) => { if (active) setPrices(catalog); })
      .catch((cause) => { if (active) setError(String(cause instanceof Error ? cause.message : cause)); });
    return () => { active = false; };
  }, [settings]);

  return (
    <div className="rx-content">
      <div className="rx-page-head">
        <div>
          <div className="rx-page-title">模型与用量</div>
          <div className="rx-page-sub">Main / Pi Worker 共用默认绑定；价格目录固定到 Run，密钥留在本机密钥库。</div>
        </div>
      </div>
      <div className="rx-grid rx-cols-model" style={{ marginBottom: 12 }}>
        <div className="rx-card">
          <div className="rx-card-head"><div className="rx-card-title">供应商与模型</div></div>
          <div className="rx-card-body">
            <ModelConfiguration settings={settings} onSaved={onSaved} />
          </div>
        </div>
        <div className="rx-card">
          <div className="rx-card-head"><div className="rx-card-title">当前绑定</div></div>
          <div className="rx-card-body">
            <dl className="rx-dl">
              <dt>默认供应商</dt><dd className="rx-mono">{settings?.default_provider || "未配置"}</dd>
              <dt>默认模型</dt><dd className="rx-mono">{settings?.default_model || "未配置"}</dd>
              <dt>配置修订</dt><dd className="rx-num">{settings?.revision ?? "—"}</dd>
              <dt>可用档案</dt><dd className="rx-num">{settings?.profiles?.length ?? 0}</dd>
              <dt>价格目录版本</dt><dd className="rx-mono">{prices?.version ?? "读取中"}</dd>
            </dl>
            <div className="rx-hint">修改默认绑定只影响之后创建的 Run；进行中的 Run 沿用启动时快照。</div>
          </div>
        </div>
      </div>

      <div className="rx-card" style={{ marginBottom: 12 }}>
        <div className="rx-card-head">
          <div className="rx-card-title">当前对话用量{sessionTitle ? <span className="rx-card-sub">{sessionTitle}</span> : null}</div>
        </div>
        {!usage ? (
          <div className="rx-empty">选择对话后显示其调用与费用。</div>
        ) : (
          <div className="rx-table-wrap">
            <table className="rx-table">
              <thead><tr><th>币种</th><th>输入</th><th>缓存读</th><th>缓存写</th><th>输出</th><th>推理</th><th>已计价费用</th><th>计价调用</th></tr></thead>
              <tbody>
                {Object.values(usage.by_currency ?? {}).map((entry) => (
                  <tr key={entry.currency}>
                    <td>{entry.currency}</td>
                    <td className="rx-num">{entry.input_tokens.toLocaleString()}</td>
                    <td className="rx-num">{entry.cache_read_tokens.toLocaleString()}</td>
                    <td className="rx-num">{entry.cache_write_tokens.toLocaleString()}</td>
                    <td className="rx-num">{entry.output_tokens.toLocaleString()}</td>
                    <td className="rx-num">{entry.reasoning_tokens.toLocaleString()}</td>
                    <td className="rx-mono">{entry.known_cost}</td>
                    <td className="rx-num">{entry.priced_calls}</td>
                  </tr>
                ))}
                {!Object.keys(usage.by_currency ?? {}).length && <tr><td colSpan={8} className="rx-empty">暂无模型调用。</td></tr>}
              </tbody>
            </table>
            <div className="rx-card-body rx-hint" style={{ paddingTop: 0 }}>
              调用 {usage.call_count} 次 · 未定价 {usage.unpriced_calls} · 用量未知 {usage.unknown_usage_calls}。{usage.note}
            </div>
          </div>
        )}
      </div>

      <div className="rx-card">
        <div className="rx-card-head"><div className="rx-card-title">价格目录</div><span className="rx-card-sub" style={{ marginLeft: "auto" }}>{prices ? `${prices.prices.length} 条` : ""}</span></div>
        <div className="rx-table-wrap">
          <table className="rx-table">
            <thead><tr><th>供应商</th><th>模型</th><th>币种</th><th>输入 / 1M</th><th>输出 / 1M</th></tr></thead>
            <tbody>
              {(prices?.prices ?? []).slice(0, 40).map((price, index) => {
                const row = price as unknown as Record<string, string | number | null>;
                return (
                  <tr key={`${String(row.provider_id)}-${String(row.model_name)}-${index}`}>
                    <td>{String(row.provider_id ?? "—")}</td>
                    <td className="rx-mono">{String(row.model_name ?? "—")}</td>
                    <td>{String(row.currency ?? "—")}</td>
                    <td className="rx-mono">{String(row.input_per_1m ?? "—")}</td>
                    <td className="rx-mono">{String(row.output_per_1m ?? "—")}</td>
                  </tr>
                );
              })}
              {!prices && <tr><td colSpan={5} className="rx-empty">{error || "读取中…"}</td></tr>}
              {prices && !prices.prices.length && <tr><td colSpan={5} className="rx-empty">价格目录为空，用量将标记为未定价。</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
