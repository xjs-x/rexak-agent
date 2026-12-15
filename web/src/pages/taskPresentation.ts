import type { DelegationList, RunItem, Snapshot, TaskWorkItem } from "../api/client";
import { assistantDisplayText } from "../console/assistantDisplay";

export type Status = { label: string; tone?: "active" | "waiting" | "done" | "problem" };

const active = { label: "正在进行", tone: "active" } as const;
const waiting = { label: "正在等待", tone: "waiting" } as const;
const done = { label: "已完成", tone: "done" } as const;
const problem = { label: "遇到问题", tone: "problem" } as const;
const paused = { label: "已暂停" };
const cancelled = { label: "已取消" };
const pausing = { label: "正在暂停", tone: "waiting" } as const;
const stopping = { label: "正在停止", tone: "waiting" } as const;
const runStates: Record<string, Status> = {
  queued: waiting, running: active, waiting_tool: waiting, waiting_user: waiting,
  pausing, paused, cancelling: stopping, cancelled,
  completed: done, failed: problem, recovering: problem,
};

export function taskStatus(snapshot: Snapshot, run: RunItem | null, working: boolean): Status {
  const mission = snapshot.mission;
  if (!mission) return runStates[run?.status ?? ""] ?? { label: "尚未开始" };
  switch (mission.status) {
    case "completed": return done;
    case "completing": return { label: "正在收尾", tone: "active" };
    case "cancelled": return cancelled;
    case "cancelling": return stopping;
    case "paused": return run?.status === "pausing" ? pausing : paused;
    case "active":
      if (run?.status === "pausing") return pausing;
      if (run?.status === "cancelling") return stopping;
      if (run?.status === "recovering" || mission.main_state === "attention_required") return problem;
      return working || run?.status === "running" ? active : waiting;
    default: return { label: "状态待确认" };
  }
}

export function mainActivity(snapshot: Snapshot, run: RunItem | null, workPending: boolean): string {
  const state = snapshot.mission?.status;
  if (state === "completed") return "已结束工作";
  if (state === "cancelled") return "已停止工作";
  if (state === "completing") return "正在整理最终答复";
  if (state === "cancelling" || run?.status === "cancelling") return "正在停止工作";
  if (run?.status === "pausing") return "正在暂停工作";
  if (state === "paused" || run?.status === "paused") return "工作已暂停";
  if (run?.status === "waiting_user" || ["waiting_user", "needs_user"].includes(snapshot.mission?.main_state ?? "")) return "等待你的补充";
  if (run?.status === "waiting_tool") return "等待当前操作的结果";
  if (run?.status === "queued") return "等待开始工作";
  if (run?.status === "running") return "正在推进整体目标";
  if (run?.status === "cancelled") return "已停止本轮工作";
  if (run?.status === "recovering" || run?.status === "failed") return "遇到问题，需要检查运行记录";
  if (snapshot.mission) return workPending ? "等待协作结果" : "等待下一步工作";
  return run?.status === "completed" ? "已结束本轮工作" : "尚未开始工作";
}

type Delegation = DelegationList["tasks"][number];
type Attempt = TaskWorkItem["attempts"][number];
const waitingAssignment = { label: "待分配", tone: "waiting" } as const;
const assigned = { label: "已分配", tone: "waiting" } as const;
const executing = { label: "执行中", tone: "active" } as const;
const workStates: Record<string, Status> = {
  queued: waitingAssignment, claimed: assigned, running: executing, completed: done,
  cancelled, failed: problem, unknown: problem, intent: assigned, submitting: assigned,
  accepted: assigned, working: executing, cancel_requested: stopping, rejected: problem,
};

export type WorkCard = {
  id: string;
  title: string;
  objective: string;
  background?: string | null;
  status: Status;
  owner?: string;
  started: boolean;
  source?: string;
  origin: string;
  activity?: string;
  needsAttention?: boolean;
  result?: string;
  evidence: string[];
  resultArtifact?: string | null;
  diagnosticId?: string;
  updatedAt: string;
};

export function readable(value: string | null | undefined): string {
  return assistantDisplayText(value ?? "")
    .replace(/\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b/gi, "")
    .replace(/\b[0-9a-f]{8}\b/gi, "")
    .replace(/\bWork Item\b/gi, "工作项")
    .replace(/\bDelegation\b/gi, "协作执行")
    .replace(/\bAttempt\b/gi, "执行记录")
    .replace(/\bClaim\b/gi, "负责关系")
    .replace(/\bA2A\b/gi, "协作通道")
    .replace(/\bCheckpoint\b/gi, "运行记录")
    .trim();
}

export function workTitle(objective: string): string {
  const first = objective.split(/\n|[。！？]/, 1)[0]?.trim() ?? "";
  return first.length > 42 ? `${first.slice(0, 42)}…` : first || "协作任务";
}

export function workCards(items: TaskWorkItem[], delegations: Delegation[], missionId: string | undefined): WorkCard[] {
  const delegationById = new Map(delegations.map(task => [task.id, task]));
  const attempts = new Map<string, Attempt>();
  const labels = new Map<string, string>();
  const label = (id: string) => {
    const key = attempts.get(id)?.context_id || delegationById.get(id)?.context_id || id;
    if (!labels.has(key)) {
      const index = labels.size;
      labels.set(key, `协作助手 ${index < 26 ? String.fromCharCode(65 + index) : index + 1}`);
    }
    return labels.get(key)!;
  };
  for (const item of items) for (const attempt of item.attempts) attempts.set(attempt.delegation_id, attempt);
  // Number the conversation contexts by creation order so card sorting never renames an assistant.
  for (const attempt of [...attempts.values()].sort((a, b) => (a.created_at ?? "").localeCompare(b.created_at ?? "") || a.delegation_id.localeCompare(b.delegation_id))) label(attempt.delegation_id);
  const formal: WorkCard[] = items.map(item => {
      const attempt = item.attempts.at(-1);
      const ownerId = item.claimed_by_delegation_id || (item.state === "queued" ? undefined : attempt?.delegation_id);
      const diagnosticId = item.claimed_by_delegation_id || attempt?.delegation_id;
      const current = diagnosticId ? attempts.get(diagnosticId) : undefined;
      const delegation = diagnosticId ? delegationById.get(diagnosticId) : undefined;
      const phase = delegation?.state ?? current?.state;
      const suspended = current?.inline_attempt && !current.inline_active;
      const started = item.state === "running" && phase === "working" && !suspended;
      const recovering = (item.state === "queued" || item.state === "claimed") && attempt?.state === "failed";
      const status = suspended && item.state === "running" ? waiting : item.state === "running" && !started
        ? (workStates[phase ?? ""] ?? (ownerId ? assigned : undefined)) : workStates[item.state];
      const objective = readable(item.objective);
      const result = readable(item.result_summary);
      const diagnostic = current?.diagnostic || delegation?.diagnostic || attempt?.diagnostic;
      const needsAttention = recovering || status?.tone === "problem";
      const activity = diagnostic && needsAttention
        ? diagnostic.includes("Shared model configuration unavailable") ? "协作助手启动失败，请查看高级运行记录。" : "助手执行遇到问题，请查看高级运行记录。"
        : item.state !== "completed" ? readable(delegation?.summary ?? current?.summary) : undefined;
      return {
        id: item.id, title: workTitle(objective), objective, background: readable(item.background),
        status: status ?? { label: "状态待确认" }, started,
        owner: ownerId ? label(ownerId) : undefined, diagnosticId,
        source: item.source_work_item_id ?? undefined,
        origin: item.origin_kind === "worker" && item.origin_delegation_id
          ? `由${label(item.origin_delegation_id)} 发现` : "由主智能体安排",
        activity, needsAttention, result,
        evidence: item.evidence_refs ?? [], resultArtifact: item.result_artifact_id, updatedAt: item.updated_at,
      };
  });
  
  const direct: WorkCard[] = delegations.filter(task => !task.work_item_id && (!missionId || !attempts.has(task.id)))
    .sort((a, b) => a.created_at.localeCompare(b.created_at)).map(task => {
    const objective = readable(task.objective);
    const summary = readable(task.summary);
    const switched = [...attempts.values()].some(attempt => attempt.inline_active && attempt.host_delegation_id === task.id && attempt.state === "working");
    return {
      id: task.id, title: workTitle(objective), objective, owner: label(task.id),
      status: switched && task.state === "working" ? waiting : workStates[task.state] ?? { label: "状态待确认" }, started: task.state === "working" && !switched,
      origin: "由主智能体安排", result: task.result_artifact_id ? summary : undefined,
      activity: switched ? "助手正在处理另一项相关工作，原委派仍保留。" : task.diagnostic && ["failed", "rejected"].includes(task.state)
        ? "助手执行遇到问题，请查看高级运行记录。" : task.state === "completed" ? undefined : summary,
      evidence: [], resultArtifact: task.result_artifact_id, diagnosticId: task.id,
      updatedAt: task.updated_at,
    };
  });
  return [...formal, ...direct];
}
