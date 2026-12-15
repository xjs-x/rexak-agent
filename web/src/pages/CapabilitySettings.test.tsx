// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { CapabilitySettings } from "./CapabilitySettings";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it("saves an explicit configuration revision and reports discovery failures", async () => {
  const config = { servers: [{ id: "docs", name: "本地资料", transport: "stdio" as const, command: "python", args: [], enabled: true, roles: ["worker" as const] }], expose_server: false };
  vi.spyOn(api, "mcpConfiguration").mockResolvedValue({ configuration: config, revision: "r1" });
  const save = vi.spyOn(api, "saveMcpConfiguration").mockResolvedValue({ configuration: config, revision: "r2" });
  vi.spyOn(api, "discoverMcpServer").mockRejectedValue(new Error("connection_closed"));
  vi.spyOn(api, "toolCatalog").mockResolvedValue({ tools: [{ name: "browser_navigate", description: "浏览页面", deferred: true }], note: "配置目录，未做实时预检" });
  render(<CapabilitySettings />);
  await screen.findByText("本地资料");
  fireEvent.click(screen.getByText("连接并发现"));
  await screen.findByText(/连接失败.*connection_closed/);
  fireEvent.click(screen.getByText("保存 MCP 配置"));
  await screen.findByText(/配置已保存/);
  expect(save).toHaveBeenCalledWith(config, "r1");
  fireEvent.click(screen.getByText("读取配置目录"));
  await screen.findByText(/browser_navigate/);
});
