// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { assistantDisplayText } from "./assistantDisplay";
import { MarkdownText } from "./Markdown";

afterEach(cleanup);

test.each([
  ["<think>hidden analysis</think>正常答复", "正常答复"],
  ["<think>hidden</think></think>正常答复", "正常答复"],
  ["</THINK> </think>正常答复", "正常答复"],
  ["</thi", ""],
  ["普通正文 </think>示例", "普通正文 </think>示例"],
  [" \n<THINK>hidden\n</THINK>\n# 结果", "# 结果"],
  ["<think>unfinished", ""],
  ["<think>first</think> <think>second</think>answer", "answer"],
  ["plain <think>example</think>", "plain <think>example</think>"],
  ["```xml\n<think>example</think>\n```", "```xml\n<think>example</think>\n```"],
  ["【host_context_update：完整当前状态】\n## 当前任务上下文", ""],
  ["已找到比赛。\n【host_context_update：完整当前状态】", "已找到比赛。"],
  ["完成初次核对。\n【host_history_reference】\n{}", "完成初次核对。"],
  ["【host_history_ref", ""],
])("projects assistant text without changing quoted examples: %s", (raw, visible) => {
  expect(assistantDisplayText(raw)).toBe(visible);
});

test("streaming host snapshot prefixes stay hidden", () => {
  const marker = "【host_context_update：完整当前状态】";
  for (let end = 1; end <= marker.length; end += 1) {
    expect(assistantDisplayText(marker.slice(0, end))).toBe("");
  }
});

test("every streaming prefix keeps private thinking out of the DOM", () => {
  const raw = "<think>PRIVATE_REASONING_SENTINEL</think></think>**正常答复**";
  for (let end = 0; end <= raw.length; end += 1) {
    const view = render(<MarkdownText text={assistantDisplayText(raw.slice(0, end))} />);
    expect(view.container.textContent).not.toContain("PRIVATE");
    expect(view.container.textContent).not.toContain("<think");
    expect(view.container.textContent).not.toContain("</think");
    view.unmount();
  }
  const view = render(<MarkdownText text={assistantDisplayText(raw)} />);
  expect(view.container.querySelector("strong")?.textContent).toBe("正常答复");
});
