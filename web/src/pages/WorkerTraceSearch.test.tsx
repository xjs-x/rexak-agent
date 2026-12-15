// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { WorkerTraceSearch } from "./WorkerTraceSearch";

afterEach(() => vi.restoreAllMocks());

it("keeps empty-page continuation and opens the peer original", async () => {
  const search = vi.spyOn(api, "workerTraces").mockResolvedValueOnce({ items: [], has_more: true, next_cursor: "next", search_scope: "bounded", coverage: {} })
    .mockResolvedValueOnce({ items: [{ summary: "周三停用", delegation_id: "peer", artifact_id: "original", source: "artifact", status: "model_output" }], has_more: false, search_scope: "bounded", coverage: {} });
  const open = vi.fn();
  render(<WorkerTraceSearch sessionId="s" runId="r" onEvidence={open} />);
  fireEvent.change(screen.getByLabelText("过程关键词"), { target: { value: "周三" } });
  fireEvent.click(screen.getByText("查询过程"));
  await screen.findByText("本页未命中，还有来源可继续查找。");
  fireEvent.click(screen.getByText("继续查找"));
  await screen.findByText("周三停用");
  fireEvent.click(screen.getByText("读取命中原件"));
  expect(open).toHaveBeenCalledWith("original");
  await waitFor(() => expect(search).toHaveBeenLastCalledWith("s", "r", expect.objectContaining({ query: "周三", cursor: "next" })));
});
