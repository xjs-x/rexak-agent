// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { api, type FindingItem } from "../api/client";
import { TaskResults } from "./TaskResults";
import { useTaskResources } from "./taskReads";

vi.mock("./taskReads", () => ({ useTaskResources: vi.fn() }));
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

function finding(id: string, status: string): FindingItem {
  return { id, status, title: id, verification_id: null, category: "other" };
}

function show(read: Partial<NonNullable<ReturnType<typeof useTaskResources>["read"]>>, snapshot: FindingItem[] = []) {
  vi.mocked(useTaskResources).mockReturnValue({ refresh: vi.fn(), read: {
    workerFindings: [], workerUnavailable: false, findingsUnavailable: false, reportsUnavailable: false,
    attachments: [], reports: [], reportEvidence: [], findings: [], partial: false, ...read,
  } });
  render(<TaskResults sessionId="test" cards={[]} findings={snapshot} onWork={vi.fn()} onEvidence={vi.fn()} onFinding={vi.fn()} onReport={vi.fn()} />);
}

test("reads the findings page and never promotes a record missing verification", async () => {
  show({ findings: [finding("记录", "confirmed")], findingsNext: 100 }, [finding("过期快照", "candidate")]);
  expect(screen.queryByText("过期快照")).toBeNull();
  expect(screen.getByText("需复核验证记录")).toBeTruthy();
  const page = vi.spyOn(api, "findings").mockResolvedValue({ findings: [finding("较早记录", "inconclusive")], next_offset: null });
  fireEvent.click(screen.getByText("读取更早的发现"));
  await screen.findByText("证据不足");
  expect(page).toHaveBeenCalledWith("test", 100);
  expect(screen.queryByText("读取更早的发现")).toBeNull();
});

test("keeps pending, failed and unknown report versions out of the download flow", () => {
  show({ reports: ["pending", "failed", "unknown"].map((status, index) => ({
    version: index + 1, status, is_historical: false, created_at: "2026-11-30T01:00:00Z",
  })) });
  fireEvent.click(screen.getByRole("button", { name: "报告版本" }));
  for (const state of ["生成中", "生成失败", "状态待核对"]) expect(screen.getByText(state)).toBeTruthy();
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.queryByText("当前版本")).toBeNull();
});

test("distinguishes a failed read from an empty library and does not replay an uncertain generation", async () => {
  show({ reportsUnavailable: true });
  const create = vi.spyOn(api, "createReport").mockRejectedValue(new Error("连接断开"));
  fireEvent.click(screen.getByRole("button", { name: "报告版本" }));
  expect(screen.queryByText(/尚无报告/)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "生成报告" }));
  await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("请先核对版本清单"));
  expect(create).toHaveBeenCalledTimes(1);
});
