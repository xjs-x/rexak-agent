// @vitest-environment jsdom
import { cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App";

const fixture = vi.hoisted(() => ({
  send: vi.fn(),
  payload: vi.fn(async () => ({ ids: [] as string[], session: undefined as string | undefined })),
  clear: vi.fn(),
}));

vi.mock("./console/useWorkbench", () => ({
  useWorkbench: () => ({
    executionMode: "ultra",
    ready: true,
    bootError: "",
    connection: "online",
    notice: "",
    projects: [],
    standalone: [],
    recent: [],
    events: [],
    sessionId: "",
    session: null,
    snapshot: null,
    run: null,
    ackRun: null,
    pendingProjectId: null,
    selectedProjectId: null,
    modelLocked: false,
    currentModelKey: "fixture/mock",
    modelOptions: [{ key: "fixture/mock", model: "mock", providerLabel: "Fixture", configured: true }],
    modelSettings: { profiles: [] },
    send: fixture.send,
    prepareAttachmentSession: vi.fn(async () => "draft"),
    clearAck: vi.fn(),
    selectSession: vi.fn(),
    newChat: vi.fn(),
    setSelectedModelKey: vi.fn(),
    setNotice: vi.fn(),
    onModelsSaved: vi.fn(),
    busy: false,
    attachmentsEnabled: false,
  }),
}));

vi.mock("./console/Sidebar", () => ({ Sidebar: () => null }));
vi.mock("./console/TaskDrawer", () => ({ TaskDrawer: () => null }));
vi.mock("./console/Attachments", () => ({
  AttachmentCards: () => null,
  PendingAttachments: () => null,
  formatSize: (value: number) => `${value} B`,
  useAttachments: () => ({
    capabilities: null,
    files: [],
    blocked: false,
    payload: fixture.payload,
    clear: fixture.clear,
  }),
}));
vi.mock("./console/ChatView", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./console/ChatView")>();
  return { ...actual, ChatView: () => null };
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

test("App 普通消息保留附件与幂等发送链", async () => {
  fixture.send.mockResolvedValue(true);
  const view = render(<App />);
  fireEvent.click(view.getByRole("button", { name: "任务" }));
  fireEvent.change(view.getByLabelText("输入指令"), { target: { value: "普通测试" } });
  fireEvent.click(view.getByTitle("发送"));

  await waitFor(() => expect(fixture.send).toHaveBeenCalledTimes(1));
  const call = fixture.send.mock.calls[0]!;
  expect(call[0]).toBe("普通测试");
  expect(call[1]).toEqual([]);
  expect(call[2]).toBeUndefined();
  expect(call[3]).toEqual(expect.any(String));
  expect(call[4]).toBeUndefined();
  expect(call).toHaveLength(5);
});
