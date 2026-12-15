import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { components } from "../api/generated/schema";

type Configuration = components["schemas"]["MCPConfigurationRead"];

export function CapabilitySettings() {
  const [config, setConfig] = useState<Configuration | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [connections, setConnections] = useState<Record<string, string>>({});
  const [catalog, setCatalog] = useState<{ tools: Array<Record<string, unknown>>; note: string } | null>(null);
  const [query, setQuery] = useState("");
  useEffect(() => {
    let disposed = false;
    void api.mcpConfiguration().then(value => { if (!disposed) { setConfig(value); setDraft(JSON.stringify(value.configuration, null, 2)); } })
      .catch(e => { if (!disposed) setError(String(e)); });
    return () => { disposed = true; };
  }, []);
  async function save() {
    if (!config) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const parsed = JSON.parse(draft) as components["schemas"]["MCPConfiguration"];
      const result = await api.saveMcpConfiguration(parsed, config.revision);
      setConfig(result); setNotice("配置已保存。Worker 使用创建时的授权快照；已运行任务不会自动获得新增服务。");
    } catch (e) { setError(String(e)); } finally { setBusy(false); }
  }
  async function discover(id: string) {
    setConnections(old => ({ ...old, [id]: "正在连接…" }));
    try {
      const result = await api.discoverMcpServer(id);
      setConnections(old => ({ ...old, [id]: `已连接 · ${Array.isArray(result.tools) ? result.tools.length : 0} 个工具 · ${Array.isArray(result.resources) ? result.resources.length : 0} 项资源` }));
    } catch (e) { setConnections(old => ({ ...old, [id]: `连接失败：${String(e)}` })); }
  }
  const found = catalog?.tools.filter(item => `${item.name} ${item.description}`.toLowerCase().includes(query.toLowerCase())) ?? [];
  return <div className="rx-grid rx-cols-2" style={{ marginTop: 16 }}>
    <section className="rx-card">
      <div className="rx-card-head"><h2 className="rx-card-title">MCP 服务</h2></div>
      <div className="rx-card-body">
        <p>连接用户配置的 stdio 或 HTTP 服务。凭据只填 secret_ref，不写入参数、Skill 或对话。</p>
        {(config?.configuration.servers ?? []).map(server => <div key={server.id} style={{ marginBottom: 12 }}>
          <strong>{server.name}</strong> · {server.transport} · {server.enabled ? "已启用" : "已禁用"}
          <button className="rx-btn" disabled={!server.enabled} onClick={() => void discover(server.id)}>连接并发现</button>
          <p role="status">{connections[server.id] ?? "尚未检查连接"}</p>
        </div>)}
        {config && <details><summary>编辑服务与角色配置</summary>
          <p className="rx-hint">稳定 id 用于命名空间；roles 为 main/worker；stdio 填 command、args，HTTP 填 url。env_refs/header_refs 引用现有密钥存储。</p>
          <textarea aria-label="MCP 配置" rows={16} style={{ width: "100%", fontFamily: "monospace" }} value={draft} onChange={event => setDraft(event.target.value)} />
          <button className="rx-btn" disabled={busy} onClick={() => void save()}>{busy ? "保存中…" : "保存 MCP 配置"}</button>
        </details>}
        {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
        <p className="rx-hint">对外 MCP：{config?.configuration.expose_server ? "已启用" : "未启用"}，地址 {window.location.origin}/mcp/。使用本机访问令牌认证；控制回执表示受理，实际状态仍以任务台账为准。</p>
      </div>
    </section>
    <section className="rx-card">
      <div className="rx-card-head"><h2 className="rx-card-title">工具目录</h2></div>
      <div className="rx-card-body">
        <button className="rx-btn" onClick={() => void api.toolCatalog().then(setCatalog).catch(e => setError(String(e)))}>读取配置目录</button>
        <input aria-label="工具关键词" value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索工具名称或用途" />
        {catalog && <p className="rx-hint">{catalog.note}</p>}
        {found.slice(0, 20).map(item => <details key={String(item.name)}><summary>{String(item.name)} · {item.deferred ? "按需装配" : "常驻"}</summary>
          <p>{String(item.description)}</p><pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(item.parameters, null, 2)}</pre>
        </details>)}
        {found.length > 20 && <p>还有 {found.length - 20} 项，请缩小关键词。</p>}
      </div>
    </section>
  </div>;
}
