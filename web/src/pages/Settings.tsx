import type { Snapshot } from "../api/client";
import type { PageId } from "../shell/AppShell";
import { CapabilitySettings } from "./CapabilitySettings";

export function SettingsPage({
  session,
  attachmentsEnabled,
  skillCount,
  onNavigate,
  onOpenModels,
}: {
  session: Snapshot["session"] | null;
  attachmentsEnabled: boolean;
  skillCount: number | null;
  onNavigate: (page: PageId) => void;
  onOpenModels: () => void;
}) {
  const scope = session?.scope;
  return (
    <div className="rx-content">
      <div className="rx-page-head">
        <div>
          <div className="rx-page-title">身份、范围与设置</div>
          <div className="rx-page-sub">对话范围通过指令管理；下方可配置 MCP 服务并查看授权工具目录。</div>
        </div>
      </div>
      <div className="rx-grid rx-cols-2">
        <div className="rx-card">
          <div className="rx-card-head"><div className="rx-card-title">当前对话范围</div></div>
          {!session ? (
            <div className="rx-empty">选择对话后显示其范围快照。</div>
          ) : (
            <div className="rx-card-body">
              <dl className="rx-dl">
                <dt>对话</dt><dd>{session.title}</dd>
                <dt>执行模式</dt><dd className="rx-mono">{session.execution_mode ?? "—"}</dd>
                <dt>范围模式</dt><dd className="rx-mono">{scope?.mode ?? "—"}</dd>
                <dt>范围修订</dt><dd className="rx-num">{scope?.revision ?? "—"}</dd>
                <dt>规则数</dt><dd className="rx-num">{scope?.rules?.length ?? 0}</dd>
              </dl>
              {(scope?.rules?.length ?? 0) > 0 && (
                <div className="rx-table-wrap" style={{ marginTop: 12 }}>
                  <table className="rx-table">
                    <thead><tr><th>类型</th><th>值</th></tr></thead>
                    <tbody>
                      {(scope?.rules ?? []).map((rule, index) => {
                        const row = rule as unknown as Record<string, unknown>;
                        return (
                          <tr key={index}>
                            <td><span className="rx-tag">{String(row.kind ?? row.type ?? "rule")}</span></td>
                            <td className="rx-mono" style={{ wordBreak: "break-all" }}>{String(row.value ?? row.pattern ?? JSON.stringify(row))}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
              <div className="rx-hint">控制端仅做预检；最终放行由执行岛策略判定。目标映射与元数据拒绝清单随范围快照保存。</div>
            </div>
          )}
        </div>
        <div>
          <div className="rx-card" style={{ marginBottom: 12 }}>
            <div className="rx-card-head"><div className="rx-card-title">系统入口</div></div>
            <div className="rx-card-body rx-toolbar" style={{ gap: 8 }}>
              <button className="rx-btn" onClick={onOpenModels}>模型配置</button>
              <button className="rx-btn" onClick={() => onNavigate("skills")}>Skill 库{skillCount !== null ? `（${skillCount}）` : ""}</button>
              <button className="rx-btn" onClick={() => onNavigate("executor")}>执行岛</button>
              <a className="rx-btn" href="/observer.html" target="_blank" rel="noreferrer">只读诊断 /observer</a>
            </div>
          </div>
          <div className="rx-card">
            <div className="rx-card-head"><div className="rx-card-title">运行环境</div></div>
            <div className="rx-card-body">
              <dl className="rx-dl">
                <dt>附件上传</dt><dd>{attachmentsEnabled ? "已启用" : "未启用"}</dd>
                <dt>界面</dt><dd>浅色（ARTEX 风格外壳）</dd>
                <dt>凭据</dt><dd>服务端注入，不进入对话与日志</dd>
                <dt>执行端通用命令</dt><dd>按任务授权与 Executor 实时能力预检</dd>
              </dl>
            </div>
          </div>
        </div>
      </div>
      <CapabilitySettings />
    </div>
  );
}
