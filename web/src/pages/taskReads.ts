import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Attachment, type DelegationList, type FindingItem, type ReportItem, type TaskWorkItem } from "../api/client";

export const WORK_LIMIT = 100;
type TeamData = {
  items: TaskWorkItem[];
  delegations: DelegationList["tasks"];
  workTotal: number;
  workLoaded: number;
  workNext: string | null;
  delegationTotal: number;
  delegationLoaded: number;
  delegationNext: string | null;
};

function mergeById<T extends { id: string }>(old: T[], incoming: T[]): T[] {
  const rows = new Map(old.map(row => [row.id, row]));
  for (const row of incoming) rows.set(row.id, row);
  return [...rows.values()];
}

type DelegationPage = {
  tasks: DelegationList["tasks"];
  total: number;
  loaded: number;
  has_more: boolean;
  next_before: string | null;
};

function mergeFirstPage(old: TeamData | null, items: TaskWorkItem[], active: TaskWorkItem[], work: {
  total: number; loaded: number; has_more: boolean; next_before: string | null;
}, delegations: DelegationPage): TeamData {
  const merged = mergeById(old?.items ?? [], [...active, ...items]);
  const deleg = mergeById(old?.delegations ?? [], delegations.tasks);
  // 刷新只更新第一页；已经按需加载的更早记录保留，游标停在已加载尾部。
  const keepOlder = !!old && old.items.length > items.length;
  return {
    items: merged,
    delegations: deleg,
    workTotal: work.total,
    workLoaded: merged.length,
    workNext: keepOlder ? old?.workNext ?? null : work.next_before,
    delegationTotal: delegations.total,
    delegationLoaded: deleg.length,
    delegationNext: old && old.delegations.length > delegations.tasks.length
      ? old.delegationNext
      : delegations.next_before,
  };
}

export function useTaskTeam(sessionId: string, missionId: string | undefined, enabled: boolean) {
  const key = enabled && sessionId ? `${sessionId}:${missionId ?? "history"}` : "";
  const [read, setRead] = useState<{ key: string; data: TeamData | null; stale: boolean }>();
  const latest = useRef<TeamData | null>(null);
  latest.current = read?.key === key ? read.data : null;
  useEffect(() => {
    if (!key) return;
    let active = true;
    let timer: number | undefined;
    const refresh = async () => {
      const [work, direct] = await Promise.allSettled([
        (async () => {
          if (!missionId) return { work_items: [], active_work_items: [], total: 0, loaded: 0, has_more: false, next_before: null };
          const page = await api.taskWorkItems(missionId, WORK_LIMIT);
          const known = latest.current?.items ?? [];
          let rows = mergeById(page.work_items, page.active_work_items);
          let tail = page;
          while (tail.next_before && known.some(item => !rows.some(row => row.id === item.id))) {
            tail = await api.taskWorkItems(missionId, WORK_LIMIT, tail.next_before);
            rows = mergeById(rows, [...tail.active_work_items, ...tail.work_items]);
          }
          return { ...page, work_items: rows, next_before: tail.next_before, has_more: tail.has_more };
        })(),
        (async () => {
          const page = await api.delegations(sessionId, null, WORK_LIMIT);
          const known = latest.current?.delegations ?? [];
          let rows = mergeById(page.tasks, page.active_tasks ?? []);
          let tail = page;
          while (tail.next_before && known.some(item => !rows.some(row => row.id === item.id))) {
            tail = await api.delegations(sessionId, tail.next_before, WORK_LIMIT);
            rows = mergeById(rows, [...(tail.active_tasks ?? []), ...tail.tasks]);
          }
          return { ...page, tasks: rows, next_before: tail.next_before, has_more: tail.has_more };
        })(),
      ]);
      if (!active) return;
      setRead(previous => {
        const old = previous?.key === key ? previous.data : null;
        const available = missionId ? work.status === "fulfilled" : direct.status === "fulfilled";
        const data = available || old ? {
          items: work.status === "fulfilled" ? old?.items ?? [] : old?.items ?? [],
          delegations: direct.status === "fulfilled" ? old?.delegations ?? [] : old?.delegations ?? [],
          workTotal: old?.workTotal ?? 0,
          workLoaded: old?.workLoaded ?? 0,
          workNext: old?.workNext ?? null,
          delegationTotal: old?.delegationTotal ?? 0,
          delegationLoaded: old?.delegationLoaded ?? 0,
          delegationNext: old?.delegationNext ?? null,
        } : null;
        if (data && work.status === "fulfilled") {
          const page = mergeFirstPage(old, work.value.work_items, work.value.active_work_items, work.value, {
            tasks: direct.status === "fulfilled" ? [...(direct.value.active_tasks ?? []), ...direct.value.tasks] : old?.delegations ?? [],
            total: direct.status === "fulfilled" ? direct.value.total ?? 0 : old?.delegationTotal ?? 0,
            loaded: direct.status === "fulfilled" ? direct.value.loaded ?? 0 : old?.delegationLoaded ?? 0,
            has_more: direct.status === "fulfilled" ? direct.value.has_more ?? false : !!old?.delegationNext,
            next_before: direct.status === "fulfilled" ? direct.value.next_before ?? null : old?.delegationNext ?? null,
          });
          return { key, data: page, stale: direct.status === "rejected" };
        }
        if (data && direct.status === "fulfilled") {
          const oldData = old ?? {
            items: [], delegations: [], workTotal: 0, workLoaded: 0, workNext: null,
            delegationTotal: 0, delegationLoaded: 0, delegationNext: null,
          };
          const merged = mergeById(oldData.delegations, [...(direct.value.active_tasks ?? []), ...direct.value.tasks]);
          const keepOlder = oldData.delegations.length > [...(direct.value.active_tasks ?? []), ...direct.value.tasks].length;
          return { key, data: {
            ...oldData,
            delegations: merged,
            delegationTotal: direct.value.total ?? 0,
            delegationLoaded: merged.length,
            delegationNext: keepOlder ? oldData.delegationNext : direct.value.next_before ?? null,
          }, stale: false };
        }
        return { key, data, stale: !available || direct.status === "rejected" };
      });
      timer = window.setTimeout(refresh, 4000);
    };
    void refresh();
    return () => { active = false; window.clearTimeout(timer); };
  }, [key, missionId, sessionId]);

  const result = read?.key === key ? read : undefined;
  const data = result?.data ?? null;
  const loadMore = useCallback(async () => {
    if (!key || !data) return;
    const [moreWork, moreDeleg] = await Promise.all([
      missionId && data.workNext ? api.taskWorkItems(missionId, WORK_LIMIT, data.workNext) : null,
      data.delegationNext ? api.delegations(sessionId, data.delegationNext, WORK_LIMIT) : null,
    ]);
    setRead(previous => {
      if (!previous || previous.key !== key || !previous.data) return previous;
      return {
        ...previous,
        data: {
          ...previous.data,
          items: moreWork ? mergeById(previous.data.items, [...moreWork.active_work_items, ...moreWork.work_items]) : previous.data.items,
          workTotal: moreWork?.total ?? previous.data.workTotal,
          workLoaded: moreWork ? mergeById(previous.data.items, [...moreWork.active_work_items, ...moreWork.work_items]).length : previous.data.workLoaded,
          workNext: moreWork?.next_before ?? null,
          delegations: moreDeleg ? mergeById(previous.data.delegations, moreDeleg.tasks) : previous.data.delegations,
          delegationTotal: moreDeleg?.total ?? previous.data.delegationTotal,
          delegationLoaded: moreDeleg ? mergeById(previous.data.delegations, moreDeleg.tasks).length : previous.data.delegationLoaded,
          delegationNext: moreDeleg?.next_before ?? null,
        },
      };
    });
  }, [data, key, missionId, sessionId]);
  const hasMore = !!(data?.workNext || data?.delegationNext);
  const total = Math.max(data?.workTotal ?? 0, data?.delegationTotal ?? 0);
  return { data, loading: !!key && !result, stale: result?.stale ?? false, loadMore, hasMore, total };
}

type Resources = {
  workerFindings: Awaited<ReturnType<typeof api.workerFindings>>;
  workerUnavailable: boolean;
  findingsUnavailable: boolean;
  reportsUnavailable: boolean;
  findingsNext?: number | null;
  attachments: Attachment[];
  reports: ReportItem[];
  reportEvidence: string[];
  findings: FindingItem[];
  partial: boolean;
};

export function useTaskResources(sessionId: string, missionId?: string) {
  const [read, setRead] = useState<Resources>();
  const [epoch, setEpoch] = useState(0);
  useEffect(() => {
    let active = true;
    let timer: number | undefined;
    // Published report versions are immutable. Keep only the latest successful
    // reference list for this session, never the report body or a failed read.
    let published: { version: number; refs: string[] } | undefined;
    const load = async () => {
      const [attachments, reports, findings, workerFindings] = await Promise.allSettled([
        api.attachments(sessionId), api.reports(sessionId), api.findings(sessionId), api.workerFindings(sessionId, missionId),
      ]);
      if (!active) return;
      const reportList = reports.status === "fulfilled" ? reports.value.reports : undefined;
      const latest = reportList?.filter(report => report.status === "completed")
        .reduce<ReportItem | undefined>((a, b) => !a || b.version > a.version ? b : a, undefined);
      let reportEvidence: string[] = [];
      let reportFailed = false;
      if (latest) {
        try {
          if (published?.version !== latest.version) {
            const detail = await api.report(sessionId, latest.version);
            published = { version: latest.version, refs: detail.artifact_refs ?? [] };
          }
          reportEvidence = published.refs;
        } catch { reportFailed = true; }
      }
      if (!active) return;
      setRead(previous => ({
        attachments: attachments.status === "fulfilled" ? attachments.value.attachments : previous?.attachments ?? [],
        workerFindings: workerFindings.status === "fulfilled" ? workerFindings.value : previous?.workerFindings ?? [],
        workerUnavailable: workerFindings.status === "rejected",
        findingsUnavailable: findings.status === "rejected",
        reportsUnavailable: reports.status === "rejected",
        findingsNext: findings.status === "fulfilled" ? findings.value.next_offset : previous?.findingsNext,
        reports: reportList ?? previous?.reports ?? [],
        findings: findings.status === "fulfilled" ? findings.value.findings : previous?.findings ?? [],
        reportEvidence,
        partial: attachments.status === "rejected" || reports.status === "rejected" || findings.status === "rejected" || reportFailed,
      }));
      timer = window.setTimeout(load, 8000);
    };
    void load();
    return () => { active = false; window.clearTimeout(timer); };
  }, [sessionId, missionId, epoch]);
  return { read, refresh: () => setEpoch(value => value + 1) };
}
