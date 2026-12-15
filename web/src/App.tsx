import { DelegationPanel, WorkerPanel } from "./console/Ultra";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  ApiRequestError,
  type ModelSettings,
  type SessionItem,
  type ToolActivityDetail,
  type ToolActivityItem,
} from "./api/client";
import { ChatView, Composer } from "./console/ChatView";
import {
  ArtifactDialog,
  DeleteProjectDialog,
  DeleteSessionDialog,
  ModelDialog,
  NewProjectDialog,
  RecoveryDialog,
  RenameDialog,
  ReportDialog,
  SkillsDialog,
  ToolDialog,
  WeaknessDialog,
} from "./console/Dialogs";
import { Icon, IconSprite } from "./console/Icon";
import { SessionGraph } from "./console/SessionGraph";
import { TaskDrawer, type DrawerTab } from "./console/TaskDrawer";
import { Workbench } from "./console/Workbench";
import { isFixtureProject } from "./console/labels";
import { useWorkbench } from "./console/useWorkbench";
import { AppShell, PAGE_LABEL, type PageId } from "./shell/AppShell";
import { ShellIcon } from "./shell/icons";
import { SessionList } from "./shell/SessionList";
import { Dashboard } from "./pages/Dashboard";
import { ExecutorPage } from "./pages/Executor";
import { ModelsPage } from "./pages/Models";
import { SettingsPage } from "./pages/Settings";
import { SkillsPage } from "./pages/Skills";
import { TaskHeader, TaskOverview, TaskTeam, type TaskTab } from "./pages/TaskWorkspace";
import { TaskResults } from "./pages/TaskResults";
import { ResultsIndex } from "./pages/ResultsIndex";
import { taskStatus, workCards } from "./pages/taskPresentation";
import { useTaskTeam } from "./pages/taskReads";

type Modal =
  | { kind: "project" }
  | { kind: "rename"; entity: "sessions" | "projects"; id: string; name: string }
  | { kind: "delete"; session: SessionItem }
  | { kind: "delete-project"; project: { id: string; name: string; sessionCount: number } }
  | { kind: "recovery" }
  | { kind: "artifact"; id: string; fromFinding?: string }
  | { kind: "report"; version: number }
  | { kind: "weakness"; id: string }
  | { kind: "tool"; detail: ToolActivityDetail; item: ToolActivityItem }
  | { kind: "model" }
  | { kind: "skills" }
  | null;

const TEMPLATE = "目标：\n范围：仅限我提供的地址\n要求：先给计划和范围，不要直接执行工具。";

export default function App() {
  const wb = useWorkbench();
  const [view, setView] = useState<PageId>(() => {
    const saved = sessionStorage.getItem("rexak-page");
    if (new URLSearchParams(window.location.search).has("session")) return "chat";
    return saved && saved in PAGE_LABEL && saved !== "evidence" ? (saved as PageId) : "dashboard";
  });
  const [taskTab, setTaskTab] = useState<TaskTab>("overview");
  const [focusId, setFocusId] = useState<string>();
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth > 640);
  const [sessionListOpen, setSessionListOpen] = useState(() => !new URLSearchParams(window.location.search).has("session"));
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerTab, setDrawerTab] = useState<DrawerTab>("activity");
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [modal, setModal] = useState<Modal>(null);
  const [toast, setToast] = useState("");
  const [seed, setSeed] = useState({ text: "", nonce: 0 });
  const [selectedWorker, setSelectedWorker] = useState<string | null>(null);
  const [workerWidth, setWorkerWidth] = useState(() => Number(localStorage.getItem("rexak-worker-width")) || 380);
  const runsRef = useRef<HTMLDivElement>(null);
  const toastTimer = useRef<number | undefined>(undefined);

  useEffect(() => { setSelectedWorker(null); }, [wb.sessionId]);
  useEffect(() => { sessionStorage.setItem("rexak-page", view); }, [view]);

  const snapshot = wb.snapshot?.session.id === wb.sessionId ? wb.snapshot : null;
  const missionId = snapshot?.mission?.id;
  const team = useTaskTeam(wb.sessionId, missionId, !!snapshot);
  const cards = useMemo(() => {
    if (!team.data || !snapshot) return [];
    const runIds = new Set(snapshot.runs.filter(run => (run.mission_id ?? undefined) === missionId).map(run => run.id));
    return workCards(team.data.items, team.data.delegations.filter(task => task.mission_id ? task.mission_id === missionId : runIds.has(task.parent_run_id)), missionId);
  }, [team.data, snapshot, missionId]);
  const status = snapshot ? taskStatus(snapshot, wb.run, cards.some(card => card.started)) : undefined;
  const progress = snapshot ? { snapshot, run: wb.run, plan: wb.plan, cards,
    teamLoading: team.loading, teamStale: team.stale,
    limited: team.hasMore,
    total: team.hasMore ? undefined : cards.length, onLoadMore: team.loadMore } : null;

  const openTaskTab = (tab: TaskTab, id?: string) => {
    setView("chat");
    setTaskTab(tab);
    setFocusId(id);
  };
  const openRuns = (id?: string) => { setSelectedWorker(id ?? null); setView("runs"); };
  const navigate = (page: PageId) => {
    if (window.innerWidth <= 640) setSidebarOpen(false);
    if (page === "evidence") openTaskTab("results");
    else setView(page);
  };

  const showToast = useCallback((message: string) => {
    setToast(message);
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(""), 2800);
  }, []);

  const openDrawer = useCallback((tab: DrawerTab) => {
    setDrawerTab(tab);
    setDrawerOpen(true);
  }, []);

  const closeModal = useCallback(() => {
    if (modal?.kind === "recovery") wb.clearAck();
    setModal(null);
  }, [modal, wb]);

  useEffect(() => {
    if (wb.ackRun) setModal({ kind: "recovery" });
  }, [wb.ackRun]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearchOpen(true);
      }
      if (event.key === "Escape") {
        if (modal?.kind === "skills") return;
        setSearchOpen(false);
        setSessionListOpen(false);
        setDrawerOpen(false);
        setModal(null);
        wb.clearAck();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [modal?.kind, wb.clearAck]);

  useEffect(() => {
    const over = (event: DragEvent) => event.preventDefault();
    const drop = (event: DragEvent) => {
      event.preventDefault();
      showToast("后端尚未提供附件上传接口，未保存任何文件。");
    };
    window.addEventListener("dragover", over);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragover", over);
      window.removeEventListener("drop", drop);
    };
  }, [showToast]);

  const currentProject = wb.projects.find((project) => project.id === (wb.sessionId ? snapshot?.session.project_id : wb.pendingProjectId));
  const projectName = currentProject?.name ?? "独立聊天";
  const pendingProject = wb.projects.find((project) => project.id === wb.pendingProjectId);
  const recentSession = wb.recent.find((session) => {
    const project = wb.projects.find((item) => item.id === session.project_id);
    return project ? !isFixtureProject(project.name) : true;
  });
  const sessionCount = useMemo(
    () => wb.projects.reduce((total, project) => total + project.sessions.length, 0) + wb.standalone.length,
    [wb.projects, wb.standalone],
  );

  const handleSend = async (text: string, attachments?: string[], attachmentSession?: string, messageKey?: string, skillRefs?: string[]) => {
    if (!wb.modelLocked) {
      if (!wb.modelSettings) {
        showToast("正在读取模型配置，请稍候再试。");
        return false;
      }
      const selected = wb.modelOptions.find((model) => model.key === wb.currentModelKey);
      if (!selected) {
        setModal({ kind: "model" });
        showToast("请先选择并配置一个模型。");
        return false;
      }
      if (!selected.configured) {
        setModal({ kind: "model" });
        showToast(`所选模型 ${selected.model} 尚未配置 Key。`);
        return false;
      }
    }
    const ok = await wb.send(text, attachments, attachmentSession, messageKey, skillRefs);
    if (ok) {
      openTaskTab("conversation");
      setSessionListOpen(false);
      setSeed({ text: "", nonce: 0 });
    }
    return ok;
  };

  const openSession = useCallback((id: string) => {
    wb.selectSession(id);
    setView("chat");
    setTaskTab("overview");
    setFocusId(undefined);
    setSessionListOpen(false);
  }, [wb]);

  const handleDeleteProject = async (
    project: { id: string; name: string; sessionCount: number },
    terminate: boolean,
  ) => {
    try {
      const result = await api.deleteProject(project.id, terminate);
      wb.newChat();
      await wb.refreshProjects();
      showToast(`项目「${project.name}」及其下 ${result.sessions_deleted} 个对话已彻底删除`);
      return { ok: true as const };
    } catch (cause) {
      if (cause instanceof ApiRequestError && cause.status === 409) {
        const resources = Array.isArray(cause.details?.active_resources)
          ? (cause.details.active_resources as string[])
          : [];
        return { ok: false as const, blocked: true, message: cause.message, resources };
      }
      return { ok: false as const, message: String(cause instanceof Error ? cause.message : cause) };
    }
  };

  const searchResults = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const pool = [...wb.standalone.map((session) => ({ session, project: "独立聊天" })), ...wb.projects.flatMap((project) =>
      project.sessions.map((session) => ({ session, project: project.name })),
    )];
    const filtered = needle
      ? pool.filter(
          (item) =>
            item.session.title.toLowerCase().includes(needle) ||
            item.project.toLowerCase().includes(needle),
        )
      : pool.sort((left, right) => Date.parse(right.session.created_at) - Date.parse(left.session.created_at));
    return filtered.slice(0, 24);
  }, [query, wb.projects, wb.standalone]);

  const matchingProjects = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return [];
    return wb.projects.filter((project) => project.name.toLowerCase().includes(needle)).slice(0, 6);
  }, [query, wb.projects]);

  const notice = wb.bootError
    ? { tone: "error", text: wb.bootError, close: false, retry: true }
    : wb.connection === "offline"
      ? {
          tone: "error",
          text: "无法连接本机服务。页面保留已加载内容；输入不会自动重发，恢复后可手动继续。",
          close: false,
          retry: true,
        }
      : wb.notice
        ? { tone: "", text: wb.notice, close: true, retry: false }
        : !wb.ready
          ? { tone: "", text: "正在连接本机服务…", close: false, retry: false }
          : null;

  const emptyComposer = (
    <section className="view empty-view">
      <div className="empty-wrap">
        <div className="rx-empty-icon"><ShellIcon name="robot" size={20} /></div>
        {pendingProject && (
          <div className="empty-project">
            <Icon name="folder" size="sm" />
            <span>{pendingProject.name}</span>
          </div>
        )}
        <h2 className="empty-title">今天想聊点什么？</h2>
        <p className="empty-sub">描述目标或指令，我先给计划，再按你授权的范围执行。</p>
        <div className="composer-wrap">
          <Composer
            executionMode={wb.executionMode}
            attachmentsEnabled={wb.attachmentsEnabled}
            sessionId={wb.sessionId}
            onPrepareAttachments={wb.prepareAttachmentSession}
            placeholder="和 Rexak 一起工作"
            disabled={!wb.ready}
            busy={wb.busy}
            scopeMode={null}
            models={wb.modelOptions}
            modelKey={wb.currentModelKey}
            modelLocked={wb.modelLocked}
            onModelChange={wb.setSelectedModelKey}
            onConfigureModel={() => setModal({ kind: "model" })}
            onScope={() => showToast("新任务默认按指令运行；目标从首条指令解析，创建后可在任务详情查看范围。")}
            onSend={handleSend}
            onStop={() => undefined}
            stopper={false}
            onToast={showToast}
            seed={seed}
          />
        </div>
        <div className="starters">
          {recentSession && (
            <button className="starter" onClick={() => openSession(recentSession.id)}>
              <Icon name="link" />
              打开「{recentSession.title}」
            </button>
          )}
          <button className="starter" onClick={() => setSeed({ text: TEMPLATE, nonce: Date.now() })}>
            <Icon name="shield" />
            描述目标与约束，先要一版计划
          </button>
          {recentSession && (
            <button
              className="starter"
              onClick={() => {
                wb.selectSession(recentSession.id);
                setView("runs");
              }}
            >
              <Icon name="activity" />
              查看最近任务的运行记录
            </button>
          )}
        </div>
      </div>
    </section>
  );

  return (
    <div className="rk rx-root">
      <IconSprite />
      <AppShell
        page={view}
        collapsed={!sidebarOpen}
        sessionCount={sessionCount}
        onNavigate={navigate}
        onToggle={() => setSidebarOpen((open) => !open)}
        onSearch={() => setSearchOpen(true)}
        onOpenSettings={() => setView("settings")}
        topRight={<button className="rx-btn task-history-button" aria-expanded={view === "chat" && sessionListOpen} onClick={() => {
          setSessionListOpen(view !== "chat" || !sessionListOpen);
          setView("chat");
        }}>任务列表</button>}
      >
        {notice && (
          <div className={`notice-bar ${notice.tone}`} role="status">
            <Icon name="alert" size="sm" />
            <span>{notice.text}</span>
            {notice.retry && (
              <button
                className="mini-btn"
                style={{ marginLeft: "auto" }}
                onClick={() => {
                  void wb
                    .reconnect()
                    .then(() => showToast("连接已恢复"))
                    .catch((cause) => showToast(String(cause)));
                }}
              >
                重试
              </button>
            )}
            {notice.close && (
              <button className="close" title="关闭" onClick={() => wb.setNotice("")}>×</button>
            )}
          </div>
        )}

        <div className="stage">
          {view === "reports" ? (
            <ResultsIndex projects={wb.projects} ready={wb.ready} onSelect={id => {
              wb.selectSession(id);
              openTaskTab("results");
              setSessionListOpen(false);
            }} />
          ) : view === "dashboard" ? (
            <Dashboard
              ready={wb.ready && !wb.bootError}
              projects={wb.projects}
              standalone={wb.standalone}
              recent={wb.recent}
              sessionId={wb.sessionId}
              sessionTitle={wb.session?.title ?? ""}
              usage={wb.usage}
              modelSettings={wb.modelSettings}
              executorState={wb.executorState}
              executorId={wb.executorId}
              events={wb.events}
              onOpenSession={openSession}
              onNavigate={navigate}
            />
          ) : view === "models" ? (
            <ModelsPage
              settings={wb.modelSettings}
              onSaved={(settings) => {
                wb.onModelsSaved(settings);
                showToast("模型配置已保存");
              }}
              usage={wb.usage}
              sessionTitle={wb.session?.title ?? ""}
            />
          ) : view === "skills" ? (
            <SkillsPage sessionId={wb.sessionId} sessionTitle={wb.session?.title ?? ""} />
          ) : view === "executor" ? (
            <ExecutorPage sessionId={wb.sessionId} sessionTitle={wb.session?.title ?? ""} />
          ) : view === "settings" ? (
            <SettingsPage
              session={wb.session}
              attachmentsEnabled={wb.attachmentsEnabled}
              skillCount={wb.skillCount}
              onNavigate={navigate}
              onOpenModels={() => setModal({ kind: "model" })}
            />
          ) : view === "graph" ? (
            <SessionGraph sessionId={wb.sessionId} />
          ) : view === "runs" ? (
            <div className={`chat-split${selectedWorker ? " with-worker" : ""}`} ref={runsRef}>
              <div className="chat-main-pane"><Workbench
              projectName={projectName}
              snapshot={wb.snapshot}
              run={wb.run}
              plan={wb.plan}
              tools={wb.tools}
              weaknesses={wb.weaknesses}
              leads={wb.leads}
              usage={wb.usage}
              models={wb.modelSettings}
              inputRequired={wb.inputRequired}
              delegations={wb.session?.execution_mode === "ultra" ? (
                <DelegationPanel
                  sessionId={wb.sessionId}
                  onOpen={setSelectedWorker}
                />
              ) : null}
              onControl={(action) => void wb.control(action)}
              onOpenDrawer={(tab) => openDrawer(tab as DrawerTab)}
              onOpenWeakness={(id) => setModal({ kind: "weakness", id })}
              /></div>
              {selectedWorker && wb.sessionId && <>
                <div className="worker-divider" role="separator" aria-label="调整助手运行记录宽度" aria-orientation="vertical"
                  onPointerDown={event => event.currentTarget.setPointerCapture(event.pointerId)}
                  onPointerMove={event => {
                    if (!event.currentTarget.hasPointerCapture(event.pointerId) || !runsRef.current) return;
                    const rect = runsRef.current.getBoundingClientRect();
                    const width = Math.max(320, Math.min(rect.width - 420, rect.right - event.clientX));
                    setWorkerWidth(width);
                    localStorage.setItem("rexak-worker-width", String(width));
                  }} />
                <div className="worker-pane" style={{ width: workerWidth }}><WorkerPanel sessionId={wb.sessionId}
                  delegationId={selectedWorker} onSelect={setSelectedWorker} onClose={() => setSelectedWorker(null)} /></div>
              </>}
            </div>
          ) : (
            <div className="rx-chat-layout task-layout">
              {sessionListOpen && wb.sessionId && <button className="task-history-dismiss" aria-label="收起任务列表" onClick={() => setSessionListOpen(false)} />}
              {sessionListOpen && (
              <div className={wb.sessionId ? "task-history-overlay" : "task-history-panel"}>
              <SessionList
                projects={wb.projects}
                standalone={wb.standalone}
                sessionId={wb.sessionId}
                selectedStatus={status?.label}
                onSelectSession={openSession}
                onNewChat={(projectId) => { wb.newChat(projectId); setSessionListOpen(false); }}
                onNewProject={() => setModal({ kind: "project" })}
                onRenameSession={(session) => setModal({ kind: "rename", entity: "sessions", id: session.id, name: session.title })}
                onRenameProject={(project) => setModal({ kind: "rename", entity: "projects", id: project.id, name: project.name })}
                onDeleteSession={(session) => setModal({ kind: "delete", session })}
                onDeleteProject={(project) => setModal({
                  kind: "delete-project",
                  project: { id: project.id, name: project.name, sessionCount: project.sessions.length },
                })}
                onCollapse={() => setSessionListOpen(false)}
                onRefreshProject={(projectId) => {
                  void wb
                    .refreshProject(projectId)
                    .then(() => showToast("会话列表已刷新"))
                    .catch((cause) => showToast(String(cause)));
                }}
                isProjectLoaded={wb.isProjectLoaded}
                onLoadProject={(projectId) => void wb.ensureProjectSessions(projectId)}
              />
              </div>
              )}
              <div className="rx-chat-center">
                {!wb.sessionId ? emptyComposer : (
                  <>
                    <TaskHeader title={snapshot?.session.title ?? wb.recent.find(item => item.id === wb.sessionId)?.title ?? ""}
                      project={currentProject?.name} status={status} tab={taskTab} onTab={openTaskTab} />
                    {!progress ? <div className="task-frame task-content task-muted" role="status">{wb.connection === "offline" ? "任务暂时无法读取。" : "正在读取任务…"}</div>
                    : taskTab === "overview" ? <TaskOverview {...progress} conversation={wb.conversation} findings={snapshot?.findings ?? []}
                      onTeam={id => openTaskTab("team", id)} onResults={id => openTaskTab("results", id)} onRuns={() => openRuns()} />
                    : taskTab === "team" ? <TaskTeam {...progress} key={wb.sessionId} focusId={focusId} onSource={id => openTaskTab("team", id)}
                      onResult={id => openTaskTab("results", id)} onEvidence={id => setModal({ kind: "artifact", id })} onRuns={openRuns} />
                    : taskTab === "results" ? <TaskResults key={`${wb.sessionId}:${missionId ?? ""}`} sessionId={wb.sessionId} missionId={missionId}
                      finalReply={snapshot?.mission?.status === "completed" && snapshot.mission.decision_run_id ? wb.conversation.find(entry =>
                        entry.source === "result" && entry.available && entry.run_id === snapshot.mission?.decision_run_id) : undefined}
                      findings={snapshot?.findings ?? []} cards={cards} focusId={focusId}
                      onReport={version => setModal({ kind: "report", version })} onEvidence={id => setModal({ kind: "artifact", id })}
                      onFinding={id => setModal({ kind: "weakness", id })} onWork={id => openTaskTab("team", id)} />
                    : <ChatView
                      attachmentsEnabled={wb.attachmentsEnabled}
                      sessionId={wb.sessionId}
                      scopeMode={wb.session?.scope?.mode ?? null}
                      hasOpenTask={snapshot?.mission?.status === "active"}
                      run={wb.run}
                      conversation={wb.conversation}
                      tools={wb.tools}
                      assistantDraft={wb.assistantDraft}
                      assistantModelCallId={wb.assistantModelCallId}
                      lastActivityAt={wb.lastActivityAt}
                      modelPhase={wb.modelPhase}
                      inputRequired={wb.inputRequired}
                      usage={wb.usage}
                      hasMoreMessages={wb.hasMoreMessages}
                      hasMoreTools={wb.hasMoreTools}
                      loadingMore={wb.loadingMore}
                      busy={wb.busy}
                      models={wb.modelOptions}
                      modelKey={wb.currentModelKey}
                      modelLocked={wb.modelLocked}
                      onModelChange={wb.setSelectedModelKey}
                      onConfigureModel={() => setModal({ kind: "model" })}
                      onSend={handleSend}
                      onPrepareAttachments={wb.prepareAttachmentSession}
                      onControl={(action) => void wb.control(action)}
                      onAck={() => setModal({ kind: "recovery" })}
                      onOpenDrawer={(tab) => openDrawer(tab as DrawerTab)}
                      onOpenTool={(detail, item) => setModal({ kind: "tool", detail, item })}
                      onLoadOlderMessages={() => void wb.loadOlderMessages()}
                      onLoadMoreTools={() => void wb.loadMoreTools()}
                      onToast={showToast}
                      workspace={{ collaborationCount: cards.length, onTeam: () => openTaskTab("team"), onRuns: () => openRuns() }}
                    />}
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </AppShell>

      {!wb.sessionId && view === "chat" && !wb.attachmentsEnabled && (
        <button
          className="upload-hint"
          title="附件上传暂不可用：后端尚未提供上传接口"
          onClick={() => showToast("后端尚未提供附件上传接口，暂不可用。")}
        >
          <span className="orb"><Icon name="paperclip" size="sm" /></span>
          附件上传暂不可用
        </button>
      )}

      {searchOpen && (
        <div
          className="search-wrap on"
          onClick={(event) => event.target === event.currentTarget && setSearchOpen(false)}
        >
          <div className="search">
            <div className="search-in">
              <Icon name="search" style={{ color: "#9b9ba3" }} />
              <input
                autoFocus
                value={query}
                placeholder="搜索任务、项目…"
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && searchResults[0]) {
                    openSession(searchResults[0].session.id);
                    setSearchOpen(false);
                  }
                }}
              />
              <span className="esc">ESC</span>
            </div>
            <div className="search-list">
              {searchResults.map((item) => (
                <button
                  className="search-item"
                  key={item.session.id}
                  onClick={() => {
                    openSession(item.session.id);
                    setSearchOpen(false);
                  }}
                >
                  <Icon name="file" size="sm" />
                  <span>{item.session.title}</span>
                  <small>{item.project}</small>
                </button>
              ))}
              {matchingProjects.map((project) => (
                <button
                  className="search-item"
                  key={`p-${project.id}`}
                  onClick={() => {
                    wb.newChat(project.id);
                    setSearchOpen(false);
                    setView("chat");
                  }}
                >
                  <Icon name="folder" size="sm" />
                  <span>在「{project.name}」下新建对话</span>
                  <small>项目</small>
                </button>
              ))}
              {!searchResults.length && !matchingProjects.length && (
                <div className="search-empty">没有匹配的任务或项目。</div>
              )}
            </div>
          </div>
        </div>
      )}

      {drawerOpen && <div className="scrim on" onClick={() => setDrawerOpen(false)} />}
      <TaskDrawer
        open={drawerOpen}
        tab={drawerTab}
        onTab={setDrawerTab}
        onClose={() => setDrawerOpen(false)}
        sessionId={wb.sessionId}
        sessionTitle={wb.session?.title ?? ""}
        snapshot={wb.snapshot}
        modelSettings={wb.modelSettings}
        onModelsSaved={(settings: ModelSettings) => {
          wb.onModelsSaved(settings);
          showToast("模型配置已保存");
        }}
        onOpenReport={(version) => setModal({ kind: "report", version })}
        refreshToken={(wb.snapshot?.event_cursor ?? 0)}
        onToast={showToast}
      />

      {modal?.kind === "project" && (
        <NewProjectDialog
          onClose={() => setModal(null)}
          onCreate={async (name, description) => {
            const project = await wb.createProject(name, description);
            wb.newChat(project.id);
            showToast(`项目「${project.name}」已创建`);
            return true;
          }}
        />
      )}
      {modal?.kind === "rename" && <RenameDialog title={modal.entity === "sessions" ? "重命名对话" : "重命名项目"}
        initialName={modal.name} onClose={() => setModal(null)} onSave={async (name) => {
          await api.rename(modal.entity, modal.id, { name });
          await wb.refreshProjects();
          if (modal.entity === "sessions") {
            const project = wb.projects.find((p) => p.sessions.some((s) => s.id === modal.id));
            await wb.refreshProject(project?.id ?? null);
            if (wb.sessionId === modal.id) await wb.refresh();
          }
          showToast("名称已更新");
        }} />}
      {modal?.kind === "delete" && (
        <DeleteSessionDialog
          target={modal.session}
          onClose={() => setModal(null)}
          onConfirm={async (terminate) => {
            const result = await wb.deleteSession(modal.session, terminate);
            if (result.ok) {
              showToast("对话及其数据库记录已删除。");
            }
            return result;
          }}
        />
      )}
      {modal?.kind === "delete-project" && (
        <DeleteProjectDialog
          project={modal.project}
          onClose={() => setModal(null)}
          onConfirm={async (terminate) => handleDeleteProject(modal.project, terminate)}
        />
      )}
      {modal?.kind === "recovery" && (wb.ackRun ?? wb.run) && (
        <RecoveryDialog
          run={(wb.ackRun ?? wb.run)!}
          onClose={closeModal}
          onConfirm={wb.resumeWithAcknowledgement}
        />
      )}
      {modal?.kind === "artifact" && (
        <ArtifactDialog key={modal.id} artifactId={modal.id} onClose={() => setModal(null)} technical={view !== "chat"}
          onBack={modal.fromFinding ? () => setModal({ kind: "weakness", id: modal.fromFinding! }) : undefined} />
      )}
      {modal?.kind === "report" && wb.sessionId && (
        <ReportDialog sessionId={wb.sessionId} version={modal.version} onClose={() => setModal(null)} />
      )}
      {modal?.kind === "weakness" && wb.sessionId && (
        <WeaknessDialog key={modal.id}
          sessionId={wb.sessionId}
          weaknessId={modal.id}
          technical={view !== "chat"}
          onClose={() => setModal(null)}
          onOpenArtifact={(id) => setModal({ kind: "artifact", id, fromFinding: modal.id })}
        />
      )}
      {modal?.kind === "tool" && (
        <ToolDialog detail={modal.detail} item={modal.item} onClose={() => setModal(null)} />
      )}
      {modal?.kind === "model" && (
        <ModelDialog
          settings={wb.modelSettings}
          onSaved={(settings) => {
            wb.onModelsSaved(settings);
            showToast("模型配置已保存");
          }}
          onClose={() => setModal(null)}
        />
      )}
      {modal?.kind === "skills" && (
        <SkillsDialog
          sessionId={wb.sessionId}
          onClose={() => setModal(null)}
        />
      )}

      <div className={`toast${toast ? " on" : ""}`}>{toast}</div>
    </div>
  );
}
