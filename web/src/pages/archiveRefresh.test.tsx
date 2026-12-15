// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { api, type FindingItem, type ReportItem } from "../api/client";
import { TaskResults } from "./TaskResults";

afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); });

function record(id: string): FindingItem {
  return { id, title: id, category: "other", status: "candidate", verification_id: null };
}

async function fixture(reports: ReportItem[] = [], count = 101) {
  vi.useFakeTimers();
  const rows = Array.from({ length: count }, (_, i) => record("r" + i));
  rows[100] = { ...record("r100"), status: "confirmed", verification_id: "v1" };
  vi.spyOn(api, "attachments").mockResolvedValue({ attachments: [] });
  vi.spyOn(api, "reports").mockImplementation(async () => ({ reports: [...reports] }));
  vi.spyOn(api, "workerFindings").mockResolvedValue([]);
  const page = vi.spyOn(api, "findings").mockImplementation(async (_, offset = 0) => ({
    findings: rows.slice(offset, offset + 100),
    next_offset: rows.length > offset + 100 ? offset + 100 : null,
  }));
  const ui = () => <TaskResults sessionId="s" cards={[]} findings={[...rows]}
    onFinding={vi.fn()} onEvidence={vi.fn()} onReport={vi.fn()} onWork={vi.fn()} />;
  const view = render(ui());
  await act(async () => {});
  await act(async () => { fireEvent.click(screen.getByText("读取更早的发现")); });
  const refresh = async () => {
    view.rerender(ui());
    await act(async () => { await vi.advanceTimersByTimeAsync(8000); });
  };
  return { rows, page, refresh };
}

test("an insertion and a withdrawn confirmation across the boundary refresh together", async () => {
  const { rows, refresh, page } = await fixture();
  expect(screen.getByText("r100").closest("article")?.textContent).toContain("已验证");
  rows[100] = record("r100");
  rows.unshift(record("new"));
  await refresh();
  expect(document.querySelectorAll(".result-group article")).toHaveLength(102);
  expect(screen.getByText("r99")).toBeTruthy();
  expect(screen.getByText("r100").closest("article")?.textContent).toContain("待验证");
  page.mockClear();
  await refresh();
  expect(page.mock.calls.some(([, offset]) => !!offset)).toBe(false);
});

test("an older confirmation can change without any insert", async () => {
  const { rows, refresh } = await fixture();
  rows[100] = record("r100");
  await refresh();
  expect(screen.getByText("r100").closest("article")?.textContent).toContain("待验证");
});

test("a full final page stays visible when one new record opens another page", async () => {
  const { rows, refresh, page } = await fixture([], 200);
  rows.unshift(record("new"));
  await refresh();
  expect(document.querySelectorAll(".result-group article")).toHaveLength(201);
  expect(screen.getByText("r199")).toBeTruthy();
  page.mockClear();
  await refresh();
  expect(page.mock.calls).toHaveLength(1);
  expect(screen.getByText("r199")).toBeTruthy();
});

test("failed refresh does not show stale badges and can recover", async () => {
  const { page, refresh } = await fixture();
  page.mockRejectedValueOnce(new Error("offline"));
  await refresh();
  expect(screen.queryByText("已验证")).toBeNull();
  expect(screen.getByText(/暂时无法更新/)).toBeTruthy();
  await refresh();
  expect(screen.getByText("r100").closest("article")?.textContent).toContain("已验证");
});

test("unchanged status with revised text refreshes the affected page", async () => {
  const { rows, refresh, page } = await fixture();
  rows[100] = { ...rows[100]!, revision: 2, description: "修订后的内容" };
  await refresh();
  expect(screen.getByText("修订后的内容")).toBeTruthy();
  page.mockClear();
  await refresh();
  expect(page.mock.calls).toHaveLength(1);
});

test("a failed tail read never mixes a new head with the old tail", async () => {
  const { rows, refresh, page } = await fixture();
  rows.unshift(record("new"));
  page.mockResolvedValueOnce({ findings: rows.slice(0, 100), next_offset: 100 })
    .mockRejectedValueOnce(new Error("page unavailable"));
  await refresh();
  expect(screen.queryByText("new")).toBeNull();
  expect(screen.queryByText("已验证")).toBeNull();
  expect(screen.getByText(/状态待核对。/)).toBeTruthy();
  await refresh();
  expect(screen.getByText("new")).toBeTruthy();
  expect(screen.getByText("r99")).toBeTruthy();
});

test("only the latest completed version owns its file references", async () => {
  const first = { version: 1, status: "completed", is_historical: false, created_at: "2026-12-14T00:00:00Z" };
  const reports = [first];
  const detail = vi.spyOn(api, "report").mockImplementation(async (_, version) => ({
    ...first, version, run_id: null, markdown_artifact_id: null, html_artifact_id: null,
    artifact_refs: ["file-" + version], input_data_revision: null,
  }));
  const { refresh } = await fixture(reports);
  reports.push({ ...first, version: 2, status: "pending" });
  await refresh();
  expect(detail.mock.calls).toEqual([["s", 1]]);
  reports[1] = { ...first, version: 2 };
  detail.mockRejectedValueOnce(new Error("unavailable"));
  await refresh();
  fireEvent.click(screen.getByRole("button", { name: "证据与文件" }));
  expect(screen.queryByText("最近完成的报告")).toBeNull();
  expect(screen.getByText(/部分文件来源暂时无法读取/)).toBeTruthy();
  await refresh();
  await refresh();
  expect(screen.getByText("最近完成的报告")).toBeTruthy();
  expect(detail.mock.calls).toEqual([["s", 1], ["s", 2], ["s", 2]]);
});
