import { useMemo, useState } from "react";
import type { SessionItem } from "../api/client";
import { ShellIcon } from "./icons";

interface ProjectGroupLike {
  id: string;
  name: string;
  sessions: SessionItem[];
}

function shortDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return `${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")} ${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
}

export function SessionList({
  projects,
  standalone,
  sessionId,
  selectedStatus,
  onSelectSession,
  onNewChat,
  onNewProject,
  onRenameSession,
  onRenameProject,
  onDeleteSession,
  onRefreshProject,
  onLoadProject,
  onDeleteProject,
  onCollapse,
  isProjectLoaded,
}: {
  projects: ProjectGroupLike[];
  standalone: SessionItem[];
  sessionId: string;
  selectedStatus?: string;
  onSelectSession: (id: string) => void;
  onNewChat: (projectId?: string | null) => void;
  onNewProject: () => void;
  onRenameSession: (session: SessionItem) => void;
  onRenameProject: (project: ProjectGroupLike) => void;
  onDeleteSession: (session: SessionItem) => void;
  onDeleteProject: (project: ProjectGroupLike) => void;
  onCollapse: () => void;
  onRefreshProject: (projectId: string) => void;
  onLoadProject: (projectId: string) => void;
  isProjectLoaded: (projectId: string) => boolean;
}) {
  const [query, setQuery] = useState("");
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const needle = query.trim().toLowerCase();
  const visibleProjects = useMemo(
    () =>
      projects
        .map((project) => ({
          ...project,
          sessions: needle
            ? project.sessions.filter((session) => session.title.toLowerCase().includes(needle))
            : project.sessions,
        }))
        .filter((project) => !needle || project.sessions.length > 0 || project.name.toLowerCase().includes(needle)),
    [projects, needle],
  );
  const visibleStandalone = useMemo(
    () => (needle ? standalone.filter((session) => session.title.toLowerCase().includes(needle)) : standalone),
    [standalone, needle],
  );
  const total = projects.reduce((sum, project) => sum + project.sessions.length, 0) + standalone.length;

  const renderSession = (session: SessionItem) => (
    <div key={session.id} className="rx-session-wrap">
      <button
        className={`rx-session-item${session.id === sessionId ? " active" : ""}`}
        onClick={() => onSelectSession(session.id)}
        title={session.title}
      >
        <span className="rx-session-title">
          <span className="t">{session.title || "未命名对话"}</span>
        </span>
        <span className="rx-session-meta">
          <span>{shortDate(session.created_at)}</span>
          {session.id === sessionId && selectedStatus && <span>{selectedStatus}</span>}
        </span>
      </button>
      <span className="ops">
        <button
          className="rx-icon-btn"
          style={{ width: 22, height: 22 }}
          title="重命名"
          onClick={() => onRenameSession(session)}
        >
          <ShellIcon name="more" size={13} />
        </button>
        <button
          className="rx-icon-btn"
          style={{ width: 22, height: 22 }}
          title="删除对话"
          onClick={() => onDeleteSession(session)}
        >
          ×
        </button>
      </span>
    </div>
  );

  return (
    <div className="rx-session-list">
      <div className="rx-session-list-head" style={{ display: "flex", gap: 6, alignItems: "center" }}>
        <button className="rx-btn primary rx-new-chat" style={{ flex: 1 }} onClick={() => onNewChat(null)}>
          <ShellIcon name="plus" size={14} />
          新建对话
        </button>
        <button className="rx-icon-btn" title="收起会话列表" onClick={onCollapse}>
          <ShellIcon name="panel" size={14} />
        </button>
      </div>
      <div className="rx-session-search">
        <input
          className="rx-input sm"
          style={{ width: "100%" }}
          placeholder="搜索任务"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </div>
      <div className="rx-toolbar" style={{ padding: "0 14px 4px", justifyContent: "space-between" }}>
        <span className="rx-muted" style={{ fontSize: 11.5 }}>共 {total} 个</span>
        <button className="rx-btn ghost" style={{ height: 22, fontSize: 11.5 }} onClick={onNewProject}>新建项目</button>
      </div>
      <div className="rx-session-scroll">
        {visibleProjects.map((project) => (
          <div key={project.id}>
            <div className="rx-project-row">
              <button
                className="rx-project-label"
                style={{ flex: 1 }}
                onClick={() => {
                  if (!isProjectLoaded(project.id)) onLoadProject(project.id);
                  setCollapsed((previous) => ({ ...previous, [project.id]: !previous[project.id] }));
                }}
              >
                <ShellIcon name="folder" size={13} />
                <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{project.name}</span>
                <span style={{ marginLeft: "auto", fontSize: 10.5 }}>{project.sessions.length}</span>
              </button>
              <span className="rx-group-ops">
                <button className="rx-icon-btn" style={{ width: 20, height: 20 }} title="在此项目下新建对话" onClick={() => onNewChat(project.id)}>
                  <ShellIcon name="plus" size={12} />
                </button>
                <button className="rx-icon-btn" style={{ width: 20, height: 20 }} title="重命名项目" onClick={() => onRenameProject(project)}>
                  <ShellIcon name="more" size={12} />
                </button>
                <button className="rx-icon-btn" style={{ width: 20, height: 20 }} title="刷新会话列表" onClick={() => onRefreshProject(project.id)}>
                  <ShellIcon name="refresh" size={12} />
                </button>
                <button className="rx-icon-btn" style={{ width: 20, height: 20 }} title="删除项目（含全部对话）" onClick={() => onDeleteProject(project)}>
                  ×
                </button>
              </span>
            </div>
            {!collapsed[project.id] && project.sessions.map(renderSession)}
          </div>
        ))}
        {visibleStandalone.length > 0 && (
          <div>
            <div className="rx-project-label">独立聊天</div>
            {visibleStandalone.map(renderSession)}
          </div>
        )}
        {!visibleProjects.length && !visibleStandalone.length && (
          <div className="rx-empty" style={{ padding: "24px 12px" }}>
            {needle ? "没有匹配的对话。" : "还没有对话，点击上方“新建对话”开始。"}
          </div>
        )}
      </div>
    </div>
  );
}
