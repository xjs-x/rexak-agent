import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  api,
  type AgentEvent,
  type ExecutionMode,
  type ConversationEntry,
  type RunItem,
  type ToolActivityDetail,
  type ToolActivityItem,
  type UsageSummary,
} from "../api/client";
import { Icon } from "./Icon";
import { ExecutionModeLabel } from "./Ultra";
import { AttachmentCards, PendingAttachments, useAttachments, formatSize, type AttachmentSend } from "./Attachments";
import { MarkdownText } from "./Markdown";
import { isArchivedDraft, visibleAssistantDraft, type AssistantDraft } from "./assistantStream";
import { assistantDisplayText, isInternalAssistantContent } from "./assistantDisplay";
import type { ModelOption } from "./useWorkbench";
import {
  canStop,
  classifyTool,
  durationLabel,
  formatMessageTime,
  modeLabel,
  requestSummary,
  responseOutcomeLabel,
  runLabel,
  shortId,
  splitLines,
  toolStateLabel,
  toolStateTone,
  toolTitle,
} from "./labels";

type TimelineItem =
  | { kind: "message"; entry: ConversationEntry }
  | { kind: "tools"; items: ToolActivityItem[] };

/** 裁掉思考后没有可见正文、也没有更多内容的轮次不占位，避免时间线出现空档。 */
function isInvisibleEntry(entry: ConversationEntry): boolean {
  if (entry.role === "user") return false;
  if (isInternalAssistantContent(entry)) return true;
  if (entry.role === "assistant" && /【host_(context_update|history_reference)/.test(entry.preview)) {
    return !assistantDisplayText(entry.preview).trim();
  }
  return !entry.has_more && !(entry.role === "assistant" ? assistantDisplayText(entry.preview) : entry.preview).trim();
}

function buildTimeline(conversation: ConversationEntry[], tools: ToolActivityItem[]): TimelineItem[] {
  const ordered = [
    ...conversation.map((entry) => ({ kind: "message" as const, at: entry.occurred_at, entry })),
    ...tools.map((item) => ({ kind: "tool" as const, at: item.started_at, item })),
  ].sort((left, right) => Date.parse(left.at) - Date.parse(right.at));
  const timeline: TimelineItem[] = [];
  for (const item of ordered) {
    if (item.kind === "message") {
      if (isInvisibleEntry(item.entry)) continue;
      timeline.push({ kind: "message", entry: item.entry });
      continue;
    }
    const previous = timeline.at(-1);
    if (previous?.kind === "tools" && previous.items[0]?.run_id === item.item.run_id) {
      previous.items.push(item.item);
    } else {
      timeline.push({ kind: "tools", items: [item.item] });
    }
  }
  return timeline;
}

/* ---------------- 输入框 ---------------- */
export function Composer({
  executionMode = "ultra",
  attachmentsEnabled = false,
  sessionId = "",
  onPrepareAttachments,
  placeholder,
  disabled,
  busy,
  scopeMode,
  models,
  modelKey,
  modelLocked,
  onModelChange,
  onConfigureModel,
  onScope,
  onSend,
  onStop,
  stopper,
  onToast,
  seed,
}: {
  executionMode?: ExecutionMode;
  attachmentsEnabled?: boolean;
  sessionId?: string;
  onPrepareAttachments?: () => Promise<string>;
  placeholder: string;
  disabled?: boolean;
  busy?: boolean;
  scopeMode: string | null;
  models: ModelOption[];
  modelKey: string;
  modelLocked: boolean;
  onModelChange: (key: string) => void;
  onConfigureModel: () => void;
  onScope: () => void;
  onSend: AttachmentSend;
  onStop?: () => void;
  stopper?: boolean;
  onToast: (message: string) => void;
  seed?: { text: string; nonce: number };
}) {
  const [value, setValue] = useState("");
  const [menu, setMenu] = useState(false);
  const [modelMenu, setModelMenu] = useState(false);
  const [modelMenuPosition, setModelMenuPosition] = useState({ right: 8, bottom: 8, width: 280, maxHeight: 400 });
  const [skillChoices, setSkillChoices] = useState<Awaited<ReturnType<typeof api.skills>>['skills']>([]);
  const [skillIndex, setSkillIndex] = useState(0);
  const [pendingSkill, setPendingSkill] = useState<string | null>(null);
  const [selectedSkill, setSelectedSkill] = useState<string | null>(null);
  const [skillStatus, setSkillStatus] = useState('');
  const textarea = useRef<HTMLTextAreaElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const modelButton = useRef<HTMLButtonElement>(null);
  const queue = useAttachments(sessionId, onPrepareAttachments, attachmentsEnabled, executionMode);
  const submitting = useRef(false);
  const pendingMessage = useRef<{ signature: string; key: string } | null>(null);
  useEffect(() => {
    if (!modelMenu) return;
    const close = () => setModelMenu(false);
    const escape = (event: KeyboardEvent) => { if (event.key === "Escape") close(); };
    window.addEventListener("resize", close);
    window.addEventListener("scroll", close);
    window.addEventListener("keydown", escape);
    return () => {
      window.removeEventListener("resize", close);
      window.removeEventListener("scroll", close);
      window.removeEventListener("keydown", escape);
    };
  }, [modelMenu]);
  const current = models.find((model) => model.key === modelKey) ?? (modelLocked ? undefined : models[0]);
  const separator = modelKey.indexOf("/");
  const pinnedModel = modelLocked && separator >= 0 ? modelKey.slice(separator + 1) : undefined;
  const modelName = current?.model ?? pinnedModel;
  const providerLabel = current?.providerLabel ?? (pinnedModel ? modelKey.slice(0, separator) : undefined);
  const limits = queue.capabilities;
  const slash = /^\/([a-z0-9-]*)$/i.exec(value);
  const skillMatches = slash ? skillChoices.filter(item => {
    const search = (slash[1] ?? '').toLowerCase();
    return item.enabled && (!search || 'skill'.startsWith(search) || item.name.toLowerCase().includes(search));
  }).sort((a, b) => {
    const search = (slash[1] ?? '').toLowerCase();
    return Number(b.name.toLowerCase().startsWith(search)) - Number(a.name.toLowerCase().startsWith(search));
  }).slice(0, 12) : [];

  useEffect(() => {
    if (!slash) return;
    let active = true;
    const load = sessionId ? api.sessionSkillCatalog(sessionId) : api.skills();
    void load.then(page => { if (active) setSkillChoices(page.skills); })
      .catch(cause => { if (active) setSkillStatus(`Skill 目录读取失败：${String(cause)}`); });
    return () => { active = false; };
  }, [sessionId, !!slash]);

  useEffect(() => {
    if (!sessionId || !selectedSkill || skillStatus !== '装配中') return;
    let active = true;
    const deadline = Date.now() + 30000;
    let timer: number;
    const check = async () => {
      try {
        const page = await api.activeSkills(sessionId);
        const selected = (page.active ?? []).find(ref => ref.skill_id === selectedSkill);
        if (active && selected) {
          setSkillStatus(selected.status === 'unavailable' ? String(selected.reason ?? '当前版本不可用') : '已装配');
          return;
        }
      } catch {
        // A temporary transport failure does not establish whether assembly completed.
      }
      if (active && Date.now() < deadline) timer = window.setTimeout(() => void check(), 1500);
    };
    const deadlineTimer = window.setTimeout(() => {
      if (active) setSkillStatus('装配结果暂未确认，可在技能库查看当前 Main');
    }, 30000);
    void check();
    return () => { active = false; window.clearTimeout(timer); window.clearTimeout(deadlineTimer); };
  }, [sessionId, selectedSkill, skillStatus]);

  const chooseSkill = (item: typeof skillChoices[number]) => {
    if (skillStatus === '装配中') return;
    setValue(''); setSelectedSkill(item.skill_id); setSkillIndex(0);
    if (!sessionId) { setPendingSkill(item.skill_id); setSkillStatus('等待创建会话'); return; }
    setSkillStatus('装配中');
    void onSend(`请加载并按需使用 Skill：${item.name}`, [], undefined, crypto.randomUUID(), [item.skill_id])
      .then(ok => { if (!ok) setSkillStatus('装配请求失败'); })
      .catch(cause => setSkillStatus(`装配请求失败：${String(cause)}`));
  };
  const attachTitle = limits
    ? `添加文件 · 普通附件 ≤ ${formatSize(limits.max_bytes)}；真实 PE/ELF ≤ ${formatSize(limits.binary_max_bytes)}。只读静态分析，不执行。`
    : "添加文件";

  useEffect(() => {
    if (!seed?.text) return;
    setValue(seed.text);
    requestAnimationFrame(() => {
      textarea.current?.focus();
      if (textarea.current) {
        textarea.current.style.height = "auto";
        textarea.current.style.height = `${Math.min(textarea.current.scrollHeight, 150)}px`;
      }
    });
  }, [seed?.nonce, seed?.text]);

  const submit = async () => {
    const text = value.trim() || (queue.files.length ? "请分析附件。" : "");
    if (!text || busy || disabled || submitting.current || queue.blocked) return;
    submitting.current = true;
    try {
      const payload = await queue.payload();
      const signature = JSON.stringify([text, payload.ids, payload.session, pendingSkill]);
      if (pendingMessage.current?.signature !== signature)
        pendingMessage.current = { signature, key: crypto.randomUUID() };
      const params = [text, payload.ids, payload.session, pendingMessage.current.key,
        pendingSkill ? [pendingSkill] : undefined] as const;
      const ok = await onSend(...params);
      if (ok) {
        if (pendingSkill) { setSkillStatus('装配中'); setPendingSkill(null); }
        setValue(""); queue.clear(); pendingMessage.current = null;
        if (textarea.current) textarea.current.style.height = "auto";
      }
    } finally { submitting.current = false; }
  };

  const renderModel = (option: ModelOption) => (
    <button
      key={option.key}
      type="button"
      className={`mm-item${option.key === modelKey ? " active" : ""}`}
      disabled={modelLocked || !option.configured}
      onClick={() => {
        onModelChange(option.key);
        setModelMenu(false);
      }}
    >
      <span className="mm-main">
        <span className="mm-name" title={option.model}>{option.displayName || option.model}</span>
        <span className="mm-provider">
          {option.providerLabel}
          {option.isDefault ? " · 默认" : ""}
        </span>
      </span>
      {!option.configured && <span className="mm-warn">未配置 Key</span>}
      {option.key === modelKey && <Icon name="check" size="sm" />}
    </button>
  );

  // 面板对齐模型胶囊：按其实际位置计算，窗口缩放或模型名长短变化都不会跑偏。
  const toggleModelMenu = () => {
    setMenu(false);
    if (modelMenu) {
      setModelMenu(false);
      return;
    }
    const button = modelButton.current;
    if (button) {
      const buttonRect = button.getBoundingClientRect();
      const width = Math.min(420, window.innerWidth - 16);
      setModelMenuPosition({
        right: Math.max(8, Math.min(window.innerWidth - width - 8, window.innerWidth - buttonRect.right)),
        bottom: Math.max(8, window.innerHeight - buttonRect.top + 8),
        width,
        maxHeight: Math.max(0, Math.min(560, buttonRect.top - 16)),
      });
    }
    setModelMenu(true);
  };

  return (
    <form
      className="composer"
      onDragOver={(event) => { event.preventDefault(); }}
      onDrop={(event) => {
        event.preventDefault();
        if (busy || disabled) return;
        try { queue.add(Array.from(event.dataTransfer.files)); } catch (e) { onToast(String(e)); }
      }}
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      {modelMenu && createPortal(
        <div
          className="model-menu"
          role="dialog"
          aria-label="选择模型"
          style={modelMenuPosition}
          onMouseLeave={() => setModelMenu(false)}
        >
          <div className="mm-head">选择模型</div>
          {modelLocked ? (
            <div className="mm-lock">
              <Icon name="lock" size="sm" />
              当前运行阶段固定模型；阶段结束后可切换。
            </div>
          ) : (
            <div className="mm-hint">模型用于新阶段；暂停后继续沿用原模型。</div>
          )}
          <div className="mm-group">全部模型</div>
          {models.map(renderModel)}
          <button
            type="button"
            className="mm-config"
            onClick={() => {
              setModelMenu(false);
              onConfigureModel();
            }}
          >
            配置模型与 Key
          </button>
        </div>, document.body
      )}
      {menu && (
        <div className="attach-menu" role="menu" onMouseLeave={() => setMenu(false)}>
          <button
            type="button"
            className="menu-item"
            role="menuitem"
            disabled={busy || disabled || !attachmentsEnabled}
            onClick={() => {
              setMenu(false);
              fileInput.current?.click();
            }}
          >
            <span className="menu-ico"><Icon name="paperclip" size="sm" /></span>
            <span className="menu-main">
              <span className="menu-title">添加文件</span>
              <span className="menu-sub">
                {attachmentsEnabled
                  ? "从计算机上传 · 只读静态分析，不执行"
                  : "当前后端尚未加载附件版本；服务切换完成后开放上传。"}
              </span>
            </span>
          </button>
        </div>
      )}
      <input type="file" multiple hidden disabled={!attachmentsEnabled || busy || disabled} ref={fileInput} onChange={(event) => {
        try { queue.add(Array.from(event.target.files ?? [])); } catch (e) { onToast(String(e)); }
        event.target.value = "";
      }} />
      <PendingAttachments queue={queue} onError={onToast} disabled={busy || disabled} />
      {slash && skillMatches.length > 0 && <div className="skill-picker" role="listbox" aria-label="选择 Skill">
        {skillMatches.map((item, index) => <button type="button" key={item.skill_id} role="option"
          aria-selected={index === skillIndex} className={index === skillIndex ? 'active' : ''}
          onMouseDown={e => e.preventDefault()} onClick={() => chooseSkill(item)}>
          <strong>/{item.name}</strong><small>{item.description}</small>
        </button>)}
      </div>}
      {skillStatus && <small role="status">Skill {skillStatus}</small>}
      <textarea
        ref={textarea}
        rows={1}
        value={value}
        disabled={disabled || busy}
        placeholder={placeholder}
        aria-label="输入指令"
        onChange={(event) => {
          setValue(event.target.value);
          event.target.style.height = "auto";
          event.target.style.height = `${Math.min(event.target.scrollHeight, 150)}px`;
        }}
        onKeyDown={(event) => {
          if (slash && skillMatches.length && ['ArrowDown', 'ArrowUp', 'Enter', 'Escape'].includes(event.key)) {
            event.preventDefault();
            if (event.key === 'ArrowDown') setSkillIndex(index => (index + 1) % skillMatches.length);
            else if (event.key === 'ArrowUp') setSkillIndex(index => (index + skillMatches.length - 1) % skillMatches.length);
            else if (event.key === 'Enter') {
              const chosen = skillMatches[Math.min(skillIndex, skillMatches.length - 1)];
              if (chosen) chooseSkill(chosen);
            }
            else setValue('');
            return;
          }
          if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            void submit();
          }
        }}
      />
      <div className="composer-bar">
        {!sessionId && <ExecutionModeLabel />}
        <button
          type="button"
          className="attach"
          aria-label="添加文件"
          title={attachTitle}
          onClick={() => {
            setModelMenu(false);
            setMenu((open) => !open);
          }}
        >
          <Icon name="plus" />
        </button>
        <button type="button" className="scope" onClick={onScope} title="查看当前任务范围">
          <Icon name="shield" size="sm" />
          {modeLabel(scopeMode)}
          <Icon name="chev-d" size="sm" />
        </button>
        <span className="spacer" />
        <button
          type="button"
          ref={modelButton}
          className={`model-chip${modelLocked ? " locked" : ""}`}
          onClick={toggleModelMenu}
          title={modelLocked ? "当前运行阶段固定模型" : "切换模型"}
        >
          {modelLocked && <Icon name="lock" size="sm" />}
          <span className="mc-name" title={modelName}>{current?.displayName || modelName || "选择模型"}</span>
          {providerLabel && <span className="mc-provider">{providerLabel}</span>}
          <Icon name="chev-d" size="sm" />
        </button>
        {stopper && !value.trim() && !queue.files.length ? (
          <button
            type="button"
            className="send stop"
            disabled={busy}
            title="暂停当前运行；发送新指令即可继续"
            onClick={onStop}
          >
            <span className="stop-square" />
          </button>
        ) : (
          <button type="submit" className="send" disabled={(!value.trim() && !queue.files.length) || queue.blocked || busy || disabled} title="发送">
            <Icon name="arrow-up" />
          </button>
        )}
      </div>
    </form>
  );
}

/* ---------------- 消息正文 ---------------- */
function MessageBody({ sessionId, entry }: { sessionId: string; entry: ConversationEntry }) {
  const [body, setBody] = useState(entry.preview);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const identity = useRef(`${entry.source}:${entry.id}`);
  const outcome = responseOutcomeLabel(entry.response_outcome);

  useEffect(() => {
    identity.current = `${entry.source}:${entry.id}`;
    setBody(entry.preview);
    setNextOffset(null);
    setError("");
    setLoading(false);
  }, [entry.id, entry.preview, entry.source]);

  const load = async (offset = 0) => {
    if (!sessionId || loading) return;
    setLoading(true);
    setError("");
    try {
      const page = await api.conversationBody(sessionId, entry, offset);
      setBody((previous) => (offset && nextOffset !== null ? previous + page.text : page.text));
      setNextOffset(page.next_offset);
    } catch (cause) {
      setError(String(cause instanceof Error ? cause.message : cause));
    } finally {
      setLoading(false);
    }
  };

  if (!entry.available) {
    return <div className="chat-notice">这段正文已不可读取（归档不可用或已清理）。</div>;
  }
  if (entry.role === "user") {
    return (
      <div className="msg user">
        <div className="user-wrap">
          <div className="bubble">
            <AttachmentCards sessionId={sessionId} attachments={entry.attachments ?? []} />
            {body || entry.preview}
            {entry.has_more && (
              <button className="mini-btn" style={{ marginTop: 6 }} disabled={loading} onClick={() => void load(0)}>
                {loading ? "读取中…" : "展开完整指令"}
              </button>
            )}
            {error && <p className="chat-error">{error}</p>}
          </div>
          <div className="msg-time">{formatMessageTime(entry.occurred_at)}</div>
        </div>
      </div>
    );
  }
  const visibleBody = entry.role === "assistant" ? assistantDisplayText(body) : body;
  if (!visibleBody && !entry.has_more) return null;
  return (
    <div className="msg">
      <div className="body">
        {entry.role !== "assistant" && <p className="digest-note">角色：{entry.role}</p>}
        {outcome && <div className="chat-notice" style={{ marginBottom: 10 }}>{outcome}；以下仅为已收到的片段。</div>}
        <MarkdownText text={visibleBody} />
        {entry.has_more && (
          <button className="mini-btn" style={{ marginTop: 10 }} disabled={loading} onClick={() => void load(nextOffset ?? 0)}>
            {loading ? "读取中…" : nextOffset === null ? "展开完整正文" : "继续加载正文"}
          </button>
        )}
        {error && <p className="chat-error">{error}</p>}
      </div>
    </div>
  );
}

/* ---------------- 工具活动 ---------------- */
function ActivityGroup({
  sessionId,
  items,
  onOpenTool,
}: {
  sessionId: string;
  items: ToolActivityItem[];
  onOpenTool: (detail: ToolActivityDetail, item: ToolActivityItem) => void;
}) {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [details, setDetails] = useState<Record<string, ToolActivityDetail | "loading" | "error">>({});

  const files = items.filter((item) => classifyTool(item.tool_name) === "edit").length;
  const commands = items.filter((item) => classifyTool(item.tool_name) === "command").length;
  const others = items.length - files - commands;
  const summary = [
    files ? `编辑了 ${files} 个文件` : "",
    commands ? `运行了 ${commands} 条命令` : "",
    others ? `调用了 ${others} 个工具` : "",
  ]
    .filter(Boolean)
    .join(" · ");
  const finished = items.filter((item) => item.finished_at).length;
  const running = items.some((item) =>
    ["preparing", "accepted", "received", "starting", "running"].includes(item.status),
  );
  const elapsed = running
    ? ""
    : durationLabel(items[0]?.started_at, items.at(-1)?.finished_at);
  const timing = running
    ? `进行中 · ${finished}/${items.length}`
    : elapsed
      ? `用时 ${elapsed}`
      : "";

  const openDetail = async (item: ToolActivityItem) => {
    const key = `${item.run_id}:${item.tool_call_id}`;
    const next = expanded === key ? null : key;
    setExpanded(next);
    if (!next) return;
    const current = details[key];
    if (current && current !== "error") return;
    setDetails((previous) => ({ ...previous, [key]: "loading" }));
    try {
      const detail = await api.toolActivityDetail(sessionId, item);
      setDetails((previous) => ({ ...previous, [key]: detail }));
    } catch {
      setDetails((previous) => ({ ...previous, [key]: "error" }));
    }
  };

  return (
    <div className={`activity ${open ? "open" : ""}`}>
      <button className="activity-summary" title={summary} onClick={() => setOpen((current) => !current)}>
        <Icon name="activity" size="sm" />
        <span>执行了 {items.length} 步</span>
        {timing && <span className="activity-time">{timing}</span>}
        <Icon name="chev-d" size="sm" className="chev" />
      </button>
      <div className="op-wrap">
        <div className="op-list timeline">
          {items.map((item) => {
            const key = `${item.run_id}:${item.tool_call_id}`;
            const kind = classifyTool(item.tool_name);
            const detail = details[key];
            const tone = toolStateTone(item.status);
            const isOpen = expanded === key;
            return (
              <div className={`op-item ${isOpen ? "open" : ""}`} key={key}>
                <button className="op-row" onClick={() => void openDetail(item)}>
                  <span className="op-ic">
                    <Icon name={kind === "command" ? "terminal" : kind === "edit" ? "pencil" : "layers"} size="sm" />
                  </span>
                  <span>
                    {kind === "command"
                      ? "已运行命令"
                      : kind === "edit"
                        ? "已编辑文件"
                        : `已执行 ${toolTitle(item.tool_name)}`}
                  </span>
                  {tone !== "done" && <span className={`t-state ${tone}`}>{toolStateLabel(item.status)}</span>}
                  <span className="t-time">{item.finished_at ? durationLabel(item.started_at, item.finished_at) : "进行中"}</span>
                  <Icon name="chev-r" size="sm" className="chev2" />
                </button>
                {isOpen && (
                  <div className="op-detail">
                    {detail === "loading" || detail === undefined ? (
                      <div className="drawer-loading">读取操作详情…</div>
                    ) : detail === "error" ? (
                      <div className="drawer-error">操作详情读取失败。可以稍后重试，或到任务详情 → 实时活动核对。</div>
                    ) : (
                      <>
                        <div className="cmd-line">
                          <span className="p">{kind === "command" ? "$" : "›"}</span>
                          <span className="cmd-text">{requestSummary(detail.request_text, 400) || toolTitle(item.tool_name)}</span>
                          <span className="cmd-meta">
                            {toolStateLabel(item.status)}
                            {item.job_id ? ` · job ${shortId(item.job_id)}` : ""}
                          </span>
                        </div>
                        {detail.result_text && (
                          <OutBlock
                            text={detail.result_text}
                            file={kind === "edit"}
                            onOpen={() => onOpenTool(detail, item)}
                          />
                        )}
                        {detail.note && <p className="op-hint">{detail.note}</p>}
                        <p className="op-hint">
                          {item.operation_id ? `operation ${shortId(item.operation_id)}` : "operation 未记录"}
                          {item.sync_status && item.sync_status !== "in_sync" ? " · 状态同步待核对" : ""}
                        </p>
                      </>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

function OutBlock({ text, file, onOpen }: { text: string; file: boolean; onOpen: () => void }) {
  const [expanded, setExpanded] = useState(false);
  const lines = splitLines(text, 400);
  const canExpand = lines.length > 1;
  return (
    <>
      <div className="out-wrap">
        <pre className={`out ${expanded ? "expanded" : ""}`}>{text}</pre>
      </div>
      <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        {canExpand && (
          <button className="out-toggle" onClick={() => setExpanded((current) => !current)}>
            {expanded ? (file ? "收起改动" : "收起结果") : file ? "展开改动" : `展开结果 · ${lines.length} 行`}
          </button>
        )}
        <button className="out-toggle" onClick={onOpen}>
          查看完整内容
        </button>
      </div>
    </>
  );
}

/* ---------------- 真实状态卡 ---------------- */
function StateCard({
  run,
  inputRequired,
  onControl,
  onAck,
  onOpenDrawer,
  onOpenRuns,
}: {
  run: RunItem;
  inputRequired: AgentEvent | null;
  onControl: (action: "pause" | "resume" | "cancel") => void;
  onAck: () => void;
  onOpenDrawer: (tab: string) => void;
  onOpenRuns: () => void;
}) {
  const payload = (inputRequired?.payload ?? {}) as Record<string, unknown>;

  if (run.status === "waiting_user") {
    const scopeIssue = payload.reason === "scope_change_requires_explicit_apply";
    return (
      <div className="state-card ask">
        <div className="sc-head">
          <span className="sc-ic"><Icon name="alert" size="sm" /></span>
          <div>
            <h4>等待你的输入</h4>
            <p>
              {typeof payload.message === "string" && payload.message ? payload.message : "请补充主智能体继续工作所需的信息。"}
            </p>
          </div>
        </div>
        <div className="sc-actions">
          <button className="mini-btn strong" onClick={() => onControl("resume")}>继续运行</button>
          {scopeIssue && <button className="mini-btn" onClick={() => onOpenDrawer("settings")}>查看当前范围</button>}
          <button className="mini-btn" onClick={() => onOpenDrawer("activity")}>查看活动</button>
        </div>
        <p className="sc-fine">
          {scopeIssue
            ? "范围变更只能通过显式范围接口应用；继续运行不会悄悄改范围。"
            : "也可以直接在下方补充指令；补充指令与“继续运行”是两种不同操作。"}
        </p>
      </div>
    );
  }

  if (run.status === "recovering") {
    return (
      <div className="state-card recover">
        <div className="sc-head">
          <span className="sc-ic"><Icon name="refresh" size="sm" /></span>
          <div>
            <h4>运行已中断，恢复前需要核对远端</h4>
            <p>有操作结果尚未确认。请先核对已有进展。</p>
          </div>
        </div>
        <div className="sc-actions">
          <button className="mini-btn strong" onClick={onAck}>核对后继续</button>
          <button className="mini-btn" onClick={onOpenRuns}>查看高级运行记录</button>
        </div>
        <p className="sc-fine">“没查到”不等于“没有副作用”；确认继续会显式确认未知操作。</p>
      </div>
    );
  }

  if (run.status === "failed") {
    return (
      <div className="state-card fail">
        <div className="sc-head">
          <span className="sc-ic"><Icon name="alert" size="sm" /></span>
          <div>
            <h4>运行失败</h4>
            <p>主智能体遇到问题。详细原因可在运行记录中查看。</p>
          </div>
        </div>
        <div className="sc-actions">
          <button className="mini-btn strong" onClick={() => onControl("resume")}>从断点继续</button>
          <button className="mini-btn" onClick={onOpenRuns}>查看高级运行记录</button>
        </div>
        <p className="sc-fine">继续时会使用已保存的进展。</p>
      </div>
    );
  }

  if (run.status === "paused") {
    return (
      <div className="state-card">
        <div className="sc-head">
          <span className="sc-ic"><Icon name="pause" size="sm" /></span>
          <div>
            <h4>已暂停</h4>
            <p>补充要求后可以继续工作。</p>
          </div>
        </div>
        <div className="sc-actions">
          <button className="mini-btn" onClick={() => onControl("cancel")}>取消本轮</button>
        </div>
      </div>
    );
  }

  return null;
}

/* ---------------- 对话主视图 ---------------- */
export function ChatView({
  attachmentsEnabled,
  onPrepareAttachments,
  sessionId,
  scopeMode,
  hasOpenTask,
  run,
  conversation,
  tools,
  assistantDraft,
  assistantModelCallId,
  lastActivityAt,
  modelPhase,
  inputRequired,
  usage,
  hasMoreMessages,
  hasMoreTools,
  loadingMore,
  busy,
  models,
  modelKey,
  modelLocked,
  onModelChange,
  onConfigureModel,
  onSend,
  onControl,
  onAck,
  onOpenDrawer,
  onOpenTool,
  onLoadOlderMessages,
  onLoadMoreTools,
  onToast,
  workspace,
}: {
  attachmentsEnabled: boolean;
  onPrepareAttachments: () => Promise<string>;
  sessionId: string;
  scopeMode: string | null;
  hasOpenTask: boolean;
  run: RunItem | null;
  conversation: ConversationEntry[];
  tools: ToolActivityItem[];
  assistantDraft: AssistantDraft | null;
  assistantModelCallId?: string;
  lastActivityAt?: string;
  modelPhase: string | null;
  inputRequired: AgentEvent | null;
  usage: UsageSummary | null;
  hasMoreMessages: boolean;
  hasMoreTools: boolean;
  loadingMore: boolean;
  busy: boolean;
  models: ModelOption[];
  modelKey: string;
  modelLocked: boolean;
  onModelChange: (key: string) => void;
  onConfigureModel: () => void;
  onSend: AttachmentSend;
  onControl: (action: "pause" | "resume" | "cancel") => void;
  onAck: () => void;
  onOpenDrawer: (tab: string) => void;
  onOpenTool: (detail: ToolActivityDetail, item: ToolActivityItem) => void;
  onLoadOlderMessages: () => void;
  onLoadMoreTools: () => void;
  onToast: (message: string) => void;
  workspace: { collaborationCount: number; onTeam: () => void; onRuns: () => void };
}) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const stickRef = useRef(true);
  const [showLatest, setShowLatest] = useState(false);
  const [showProcess, setShowProcess] = useState(false);

  const visibleTools = useMemo(() => {
    const runIds = new Set(conversation.map((entry) => entry.run_id).filter((id): id is string => !!id));
    if (run?.id) runIds.add(run.id);
    return tools.filter((item) => runIds.has(item.run_id));
  }, [conversation, run?.id, tools]);

  const timeline = useMemo(() => buildTimeline(conversation, visibleTools), [conversation, visibleTools]);

  // 一轮的“用时”取该轮最后一条消息/工具的时间，而不是第一条 assistant 的时间。
  const turnMeta = useMemo(() => {
    const result = new Map<number, string>();
    for (let index = 0; index < timeline.length; index += 1) {
      const item = timeline[index];
      if (!item || item.kind !== "message" || item.entry.role !== "user") continue;
      const startAt = item.entry.occurred_at;
      let endIndex = timeline.length - 1;
      for (let next = index + 1; next < timeline.length; next += 1) {
        const candidate = timeline[next];
        if (candidate?.kind === "message" && candidate.entry.role === "user") {
          endIndex = next - 1;
          break;
        }
      }
      let lastAt = startAt;
      for (let cursor = index + 1; cursor <= endIndex; cursor += 1) {
        const candidate = timeline[cursor];
        if (!candidate) continue;
        const at = candidate.kind === "message"
          ? candidate.entry.occurred_at
          : candidate.items.at(-1)?.finished_at ?? candidate.items.at(-1)?.started_at;
        if (at && Date.parse(at) > Date.parse(lastAt)) lastAt = at;
      }
      const firstAssistant = timeline.findIndex(
        (candidate, candidateIndex) =>
          candidateIndex > index &&
          candidate?.kind === "message" &&
          candidate.entry.role === "assistant",
      );
      if (firstAssistant !== -1 && firstAssistant <= endIndex) {
        const elapsed = durationLabel(startAt, lastAt);
        if (elapsed) result.set(firstAssistant, elapsed);
      }
    }
    return result;
  }, [timeline]);

  const liveAssistantText = useMemo(
    () => visibleAssistantDraft(assistantDraft),
    [assistantDraft],
  );
  const liveAssistant = assistantDraft && liveAssistantText.trim() && run && assistantDraft.runId === run.id &&
    ["running", "waiting_tool", "pausing", "paused", "cancelling"].includes(run.status) &&
    !isArchivedDraft(assistantDraft, liveAssistantText, conversation, assistantModelCallId);

  useEffect(() => {
    stickRef.current = true;
    setShowLatest(false);
    const element = scrollRef.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [sessionId]);

  useEffect(() => {
    const element = scrollRef.current;
    if (!element || !stickRef.current) return;
    const jump = () => {
      element.scrollTop = element.scrollHeight;
    };
    jump();
    const timer = window.setTimeout(jump, 160);
    return () => window.clearTimeout(timer);
  }, [liveAssistantText, conversation.length, sessionId, visibleTools.length]);

  const runningTools = visibleTools.filter((item) =>
    ["preparing", "accepted", "received", "starting", "running"].includes(item.status),
  ).length;

  const currency = usage ? Object.entries(usage.by_currency)[0] : null;
  const cost = currency ? `${currency[1].known_cost} ${currency[0]}` : null;
  const runLine = (() => {
    if (!run) return { tone: "idle", text: "任务尚未开始运行" };
    switch (run.status) {
      case "queued":
        return { tone: "idle", text: "排队中 · 等待运行器接手" };
      case "running":
        return { tone: "", text: modelPhase ? `${modelPhase} · 可继续补充要求` : "正在执行 · 可继续补充要求" };
      case "waiting_tool":
        return { tone: "warn", text: `等待工具结果${runningTools ? ` · ${runningTools} 项未完成` : ""}` };
      case "waiting_user":
        return { tone: "warn", text: "等待你的输入 · 未派发新操作" };
      case "paused":
        return { tone: "idle", text: "已暂停 · 发送新指令继续" };
      case "recovering":
        return { tone: "warn", text: "运行已中断 · 恢复前需核对远端" };
      case "completed":
        // 状态本身由顶栏胶囊唯一表达，这里只提示下一步动作。
        return { tone: "done", text: hasOpenTask ? "本轮已结束 · 可继续补充要求" : "可发送新指令开始下一阶段" };
      case "failed":
        return { tone: "fail", text: "运行失败 · 查看任务详情" };
      case "cancelled":
        return { tone: "idle", text: "本轮已取消" };
      case "pausing":
        return { tone: "idle", text: "正在暂停 · 等待执行端确认" };
      case "cancelling":
        return { tone: "idle", text: "正在取消 · 等待执行状态确认" };
      default:
        return { tone: "idle", text: runLabel(run.status) };
    }
  })();

  return (
    <section className="view chat-view task-conversation" aria-label="对话"
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        if (event.defaultPrevented) return;
        event.preventDefault();
        if (busy) return;
        const input = event.currentTarget.querySelector<HTMLInputElement>('input[type="file"]');
        if (input) {
          input.files = event.dataTransfer.files;
          input.dispatchEvent(new Event("change", { bubbles: true }));
        }
      }}>
      <div
        className="chat-scroll"
        ref={scrollRef}
        onScroll={(event) => {
          const element = event.currentTarget;
          stickRef.current = element.scrollHeight - element.scrollTop - element.clientHeight < 120;
          setShowLatest(!stickRef.current);
        }}
      >
        <div className="chat-inner">
          {(timeline.some(item => item.kind === "tools") || hasMoreTools) && <div className="task-process-toggle">
            <button className="task-link" aria-expanded={showProcess} onClick={() => setShowProcess(value => !value)}>{showProcess ? "隐藏辅助过程" : "查看辅助过程"}</button>
            {showProcess && <button className="task-link" onClick={workspace.onRuns}>高级运行记录</button>}
          </div>}
          {hasMoreMessages && (
            <button className="load-more" disabled={loadingMore} onClick={onLoadOlderMessages}>
              {loadingMore ? "读取中…" : "查看更早的消息"}
            </button>
          )}
          {showProcess && hasMoreTools && (
            <button className="load-more" disabled={loadingMore} onClick={onLoadMoreTools}>
              {loadingMore ? "读取中…" : "查看更早的工具操作"}
            </button>
          )}

          {timeline.map((item, index) => {
            if (item.kind === "message") {
              return (
                <div key={`${item.entry.source}:${item.entry.id}`}>
                  {showProcess && item.entry.role === "assistant" && turnMeta.get(index) && (
                    <div className="turn-meta">
                      用时 {turnMeta.get(index)}
                      <Icon name="chev-r" size="sm" />
                    </div>
                  )}
                  <MessageBody sessionId={sessionId} entry={item.entry} />
                </div>
              );
            }
            return showProcess ? (
              <ActivityGroup
                key={`${item.items[0]?.run_id}:${item.items[0]?.tool_call_id}`}
                sessionId={sessionId}
                items={item.items}
                onOpenTool={onOpenTool}
              />
            ) : null;
          })}

          {liveAssistant && (
            <div className="msg">
              <div className="body">
                <MarkdownText text={liveAssistantText.slice(-20000)} />
                <div className="msg-meta-line"><span>{run?.status === "running" ? "本轮实时输出" : "已收到的模型输出"}</span></div>
              </div>
            </div>
          )}

          {workspace.collaborationCount > 0 && <div className="task-chat-handoff">
            <span>这项任务已有协作记录。</span>
            <button className="task-link" onClick={workspace.onTeam}>查看协作进展 <span aria-hidden="true">→</span></button>
          </div>}

          {run && (
            <StateCard
              run={run}
              inputRequired={inputRequired}
              onControl={onControl}
              onAck={onAck}
              onOpenDrawer={onOpenDrawer}
              onOpenRuns={workspace.onRuns}
            />
          )}

          {!timeline.some(item => item.kind === "message") && !liveAssistant && (
            <div className="drawer-empty">
              这个任务还没有对话记录。你可以在下方补充要求。
            </div>
          )}
        </div>
      </div>

      {showLatest && <button className="main-latest" onClick={() => {
        stickRef.current = true; setShowLatest(false);
        if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
      }}>查看最新消息</button>}

      <div className="chat-foot">
        <div className="chat-foot-inner">
          {showProcess && <div className={`run-line ${runLine.tone}`}>
            <span className="pulse" />
            <span>{runLine.text}{lastActivityAt && ` · 最近活动 ${formatMessageTime(lastActivityAt)}`}</span>
            {usage && (
              <span className="mono">
                · {usage.call_count} 次模型请求{cost ? ` · ${cost}` : ""}
                {usage.unpriced_calls > 0 ? ` · ${usage.unpriced_calls} 次未定价` : ""}
              </span>
            )}
          </div>}
          <Composer
            attachmentsEnabled={attachmentsEnabled}
            sessionId={sessionId}
            onPrepareAttachments={onPrepareAttachments}
            models={models}
            modelKey={modelKey}
            modelLocked={modelLocked}
            onModelChange={onModelChange}
            onConfigureModel={onConfigureModel}
            placeholder={
              run?.status === "waiting_user"
                ? "补充指令，或点击继续运行"
                : canStop(run?.status)
                  ? "补充指令，或点击右侧暂停本轮"
                  : run?.status === "paused"
                    ? "发送新指令，继续本轮"
                    : hasOpenTask && run?.status === "completed"
                      ? "给主智能体补充要求"
                      : run && ["completed", "cancelled", "failed"].includes(run.status)
                      ? "发送新指令，开始下一阶段"
                      : run
                        ? "补充指令，或等待当前运行结束"
                        : "询问 Rexak"
            }
            busy={busy}
            scopeMode={scopeMode}
            onScope={() => onOpenDrawer("settings")}
            onSend={onSend}
            onStop={() => onControl("pause")}
            stopper={canStop(run?.status)}
            onToast={onToast}
          />
        </div>
      </div>
    </section>
  );
}
