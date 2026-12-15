// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { WeaknessDetail } from "../api/client";
import { FindingContent } from "./FindingContent";

describe("structured finding", () => {
  it("shows candidate limits, original worker and evidence roles", () => {
    const open = vi.fn();
    const detail: WeaknessDetail = { weakness: { id: "f", title: "订单读取", category: "access_control", status: "candidate",
      weakness_kind: "unclassified", verification_id: null, applicability: { src: {
        affected_asset: "app.example.test", expected_behavior: "拒绝读取他人订单", observed_behavior: "返回测试数据",
        supported_impact: "一条测试订单", potential_impact: "批量未验证", steps: ["比较两个角色"],
        evidence: [{ artifact_id: "artifact-1", role: "proof", note: "响应中的合成标记" }],
        sources: [{ event_id: "event-1", worker_id: "worker-1", delegation_id: "delegation-1", work_item_id: "work-1", attempt_id: "attempt-1" }],
      } } }, relations: [], related_leads: [], verifications: [], note: "" };
    render(<FindingContent detail={detail} onOpenArtifact={open} />);
    expect(screen.getByText("待复核的影响主张")).toBeTruthy();
    expect(screen.getByText("批量未验证")).toBeTruthy();
    const source = screen.getByText("attempt-1").closest("details");
    expect(source?.open).toBe(false);
    fireEvent.click(screen.getByText("查看协作来源技术详情"));
    expect(source?.open).toBe(true);
    expect(screen.getByText("原始请求：未保存完整请求原件。")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "查看证据 · 证明材料" }));
    expect(open).toHaveBeenCalledWith("artifact-1");
  });
});
