import { describe, expect, it, vi } from "vitest";
import { dispatchToolCall, getToolDefinitions } from "../src/toolHandlers.js";
import type { BridgeClient } from "../src/bridgeClient.js";

function createBridgeMock() {
  const invoke = vi.fn<BridgeClient["invoke"]>();
  const close = vi.fn<BridgeClient["close"]>();
  const bridge: BridgeClient = { invoke, close };
  return { bridge, invoke, close };
}

describe("getToolDefinitions", () => {
  it("exposes all required phase 2 tool names", () => {
    const defs = getToolDefinitions();
    const names = defs.map((d) => d.name).sort();

    expect(names).toEqual(
      [
        "context_generate",
        "instructions_apply",
        "instructions_preview",
        "instructions_rollback",
        "memory_add",
        "memory_list",
        "memory_search",
        "session_end",
        "session_history",
        "session_start",
        "stats",
      ].sort()
    );
  });
});

describe("dispatchToolCall", () => {
  it("validates args and calls bridge with normalized payload", async () => {
    const { bridge, invoke } = createBridgeMock();
    invoke.mockResolvedValue({ memory_id: "abc" });

    const result = await dispatchToolCall(bridge, "memory_add", {
      content: "remember this",
      tags: ["tag-a"],
    });

    expect(invoke).toHaveBeenCalledWith("memory_add", {
      content: "remember this",
      tags: ["tag-a"],
    });
    expect(result).toEqual({ memory_id: "abc" });
  });

  it("rejects invalid arguments", async () => {
    const { bridge } = createBridgeMock();
    await expect(
      dispatchToolCall(bridge, "memory_search", {
        query: "",
      })
    ).rejects.toThrowError();
  });

  it("throws for unknown tools", async () => {
    const { bridge } = createBridgeMock();
    await expect(dispatchToolCall(bridge, "not_a_tool", {})).rejects.toThrow(
      "Unknown tool"
    );
  });

  it("passes through bridge errors", async () => {
    const { bridge, invoke } = createBridgeMock();
    invoke.mockRejectedValue(new Error("bridge failed"));

    await expect(dispatchToolCall(bridge, "stats", {})).rejects.toThrow("bridge failed");
  });

  it("validates instructions_apply argument types", async () => {
    const { bridge } = createBridgeMock();
    await expect(
      dispatchToolCall(bridge, "instructions_apply", {
        agents: "copilot",
      })
    ).rejects.toThrowError();
  });
});
