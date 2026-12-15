import { expect, test } from "vitest";
import type { RunItem, Snapshot, TaskWorkItem } from "../api/client";
import { mainActivity, taskStatus, workCards } from "./taskPresentation";

const snapshot: Snapshot = {
  session: { id: "session", title: "归档核对", project_id: null, status: "active" },
  mission: { id: "mission", status: "active", main_state: "sleeping", objective: "核对归档",
    decision_run_id: null, decision_reason: null, next_review_at: null },
  runs: [], leads: [], findings: [], event_cursor: 1,
  coverage: { total: 0, by_status: {}, ratio_definition: "" },
};
const run = (status: string) => ({ status }) as RunItem;

test("主智能体休眠时，整体状态取决于协作是否继续；明确终态优先", () => {
  expect(taskStatus(snapshot, run("running"), false).label).toBe("正在进行");
  expect(taskStatus(snapshot, run("completed"), true).label).toBe("正在进行");
  expect(taskStatus(snapshot, run("completed"), false).label).toBe("正在等待");
  expect(mainActivity(snapshot, run("completed"), true)).toBe("等待协作结果");
  const changed = (status: string) => ({ ...snapshot, mission: { ...snapshot.mission!, status } });
  expect(taskStatus(changed("active"), run("pausing"), true).label).toBe("正在暂停");
  expect(taskStatus(changed("cancelling"), run("completed"), true).label).toBe("正在停止");
  expect(taskStatus(changed("cancelled"), run("completed"), true).label).toBe("已取消");
  expect(taskStatus(changed("completing"), run("running"), false).label).toBe("正在收尾");
  expect(taskStatus(changed("completed"), run("running"), true).label).toBe("已完成");
  expect(taskStatus({ ...snapshot, mission: null }, run("completed"), false).label).toBe("已完成");
});

function work(id: string, state: string, extra: Partial<TaskWorkItem> = {}): TaskWorkItem {
  return { id, state, objective: "核对归档", background: null, origin_kind: "main", origin_delegation_id: null,
    source_work_item_id: null, evidence_refs: [], claimed_by_delegation_id: null, result_usable: false,
    result_artifact_id: null, result_summary: null, updated_at: "2026-11-26T10:00:00Z", attempts: [], ...extra };
}

test("认领与执行分开，同一对话中的助手跨工作保持同名，并保留来源", () => {
  const old = { delegation_id: "old", context_id: "same", state: "completed", summary: "", diagnostic: null,
    created_at: "2026-11-26T09:00:00Z" };
  const next = { ...old, delegation_id: "next", state: "accepted", created_at: "2026-11-26T10:00:00Z" };
  const [first, second, third] = workCards([
    work("first", "completed", { attempts: [old], result_usable: true, result_summary: "核对完成" }),
    work("second", "running", { attempts: [next], claimed_by_delegation_id: next.delegation_id,
      source_work_item_id: "first", origin_kind: "worker", origin_delegation_id: old.delegation_id }),
    work("third", "queued"),
  ], [], "mission");
  expect(first).toMatchObject({ owner: "协作助手 A", status: { label: "已完成" } });
  expect(second).toMatchObject({ owner: "协作助手 A", status: { label: "已分配" }, started: false,
    source: "first", origin: "由协作助手 A 发现" });
  expect(third).toMatchObject({ status: { label: "待分配" }, started: false });
});

test("启动失败的重试项保留待分配状态，提示问题且隐藏原始诊断", () => {
  const [record] = workCards([work("item", "queued", { attempts: [{ delegation_id: "failed", context_id: null,
    state: "failed", summary: "", diagnostic: "Shared model configuration unavailable; no model or tool was started",
    created_at: null }] })], [], "mission");
  expect(record).toMatchObject({ status: { label: "待分配" }, needsAttention: true, started: false,
    activity: "协作助手启动失败，请查看高级运行记录。", diagnosticId: "failed" });
});

test("工作项进入运行态但缺少执行记录时，不计入正在工作的助手", () => {
  const [card] = workCards([work("item", "running", { claimed_by_delegation_id: "owner" })], [], "mission");
  expect(card).toMatchObject({ started: false, status: { label: "已分配" } });
});


test("认领后保留宿主直接委派，实际执行尝试只展示对应工作", () => {
  const direct = { id: "host", context_id: "same", objective: "原目标", state: "working",
    summary: "", created_at: "2026-11-28", updated_at: "2026-11-28", work_item_id: null } as Parameters<typeof workCards>[1][number];
  const attempt = { ...direct, id: "attempt", work_item_id: "item" };
  const cards = workCards([work("item", "claimed", { claimed_by_delegation_id: "host" })], [direct, attempt], "mission");
  expect(cards.map(card => card.id)).toEqual(["item", "host"]);
});


test("活跃内联归属使宿主等待，切回宿主后原委派恢复执行展示", () => {
  const host = { id: "host", context_id: "same", objective: "原目标", state: "working",
    summary: "", created_at: "2026-11-28", updated_at: "2026-11-28" } as Parameters<typeof workCards>[1][number];
  const attempt = { delegation_id: "inline", context_id: "same", state: "working", summary: "", diagnostic: null,
    created_at: null, inline_attempt: true, inline_active: true, host_delegation_id: "host" };
  const cards = workCards([work("item", "running", { attempts: [attempt], claimed_by_delegation_id: "inline" })], [host], "mission");
  expect(cards[0]?.started).toBe(true);
  expect(cards[1]).toMatchObject({ started: false, status: { label: "正在等待" } });
  const restored = workCards([work("item", "running", { attempts: [{ ...attempt, inline_active: false }] })], [host], "mission");
  expect(restored[0]).toMatchObject({ started: false, status: { label: "正在等待" } });
  expect(restored[1]?.started).toBe(true);
});
