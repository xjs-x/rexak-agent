import type { ReactNode } from "react";
import { ShellIcon } from "./icons";

export type PageId =
  | "dashboard"
  | "chat"
  | "runs"
  | "graph"
  | "evidence"
  | "reports"
  | "models"
  | "skills"
  | "executor"
  | "settings";

export const PAGE_LABEL: Record<PageId, string> = {
  dashboard: "工作台",
  chat: "任务",
  runs: "高级运行记录",
  graph: "图谱",
  evidence: "证据与产物",
  reports: "研究成果",
  models: "模型与用量",
  skills: "Skill",
  executor: "执行岛",
  settings: "设置",
};

const NAV: Array<{ label: string; items: Array<{ id: PageId; icon: string }> }> = [
  {
    label: "工作区",
    items: [
      { id: "dashboard", icon: "dashboard" },
      { id: "chat", icon: "message" },
      { id: "reports", icon: "file" },
    ],
  },
  {
    label: "系统",
    items: [
      { id: "models", icon: "brain" },
      { id: "skills", icon: "sparkles" },
      { id: "settings", icon: "shield" },
    ],
  },
  {
    label: "高级诊断",
    items: [{ id: "runs", icon: "terminal" }, { id: "graph", icon: "layers" }, { id: "executor", icon: "server" }],
  },
];

export function AppShell({
  page,
  collapsed,
  sessionCount,
  onNavigate,
  onToggle,
  onSearch,
  onOpenSettings,
  topRight,
  children,
}: {
  page: PageId;
  collapsed: boolean;
  sessionCount?: number;
  onNavigate: (page: PageId) => void;
  onToggle: () => void;
  onSearch: () => void;
  onOpenSettings: () => void;
  topRight?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className={`rx-shell${collapsed ? " collapsed" : ""}`}>
      <aside className="rx-sidebar" id="product-navigation" aria-label="主导航" inert={collapsed}>
        <div className="rx-sidebar-head">
          <button className="rx-brand" onClick={() => onNavigate("dashboard")}>
            <div className="rx-brand-logo">R</div>
            <div>
              <div className="rx-brand-name">Rexak Agent</div>
              <div className="rx-brand-sub">自主安全测试工作台</div>
            </div>
          </button>
        </div>
        <div className="rx-sidebar-body">
          {NAV.map((group) => {
            const buttons = group.items.map((item) => (
                <button
                  key={item.id}
                  className={`rx-nav-item${page === item.id ? " active" : ""}`}
                  onClick={() => onNavigate(item.id)} title={PAGE_LABEL[item.id]} aria-label={PAGE_LABEL[item.id]} aria-current={page === item.id ? "page" : undefined}
                >
                  <ShellIcon name={item.icon} />
                  <span>{PAGE_LABEL[item.id]}</span>
                  {item.id === "chat" && sessionCount ? (
                    <span className="rx-nav-count" aria-hidden="true">{sessionCount}</span>
                  ) : null}
                </button>
            ));
            return group.label === "高级诊断" ? (
              <details className="rx-nav-group nav-diagnostics" key={group.label} open={group.items.some(item => item.id === page) || undefined}>
                <summary>{group.label}</summary>{buttons}
              </details>
            ) : <div className="rx-nav-group" key={group.label}><div className="rx-nav-label">{group.label}</div>{buttons}</div>;
          })}
        </div>
        <div className="rx-sidebar-foot">
          <div className="rx-user-card">
            <div className="rx-avatar">R</div>
            <div>
              <div className="rx-user-name">本地工作台</div>
              <div className="rx-user-sub">控制端 · Windows</div>
            </div>
          </div>
        </div>
      </aside>
      {!collapsed && <button className="nav-dismiss" aria-label="关闭主导航" onClick={onToggle} />}

      <div className="rx-main">
        <header className="rx-topbar">
          <div className="rx-topbar-left">
            <button className="rx-icon-btn" aria-expanded={!collapsed} aria-controls="product-navigation" title={collapsed ? "展开侧栏" : "收起侧栏"} onClick={onToggle}>
              <ShellIcon name="panel" size={16} />
            </button>
            <div className="rx-vsep" />
            <button className="rx-search-trigger" onClick={onSearch}>
              <ShellIcon name="search" size={14} />
              搜索任务、项目
              <span className="rx-kbd">Ctrl K</span>
            </button>
          </div>
          <div className="rx-topbar-right">
            {topRight}
            <button className="rx-icon-btn" title="身份与范围 / 设置" onClick={onOpenSettings}>
              <ShellIcon name="gear" size={15} />
            </button>
            <div className="rx-avatar">R</div>
          </div>
        </header>
        {children}
      </div>
    </div>
  );
}
