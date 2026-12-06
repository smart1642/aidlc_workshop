import { describe, expect, it, vi } from "vitest";
import { ConfigLoadError, loadConfig, parseConfig } from "../src/config";
import example from "../config.example.json";

describe("/config.json", () => {
  it("loads and validates the example shape (no-store)", async () => {
    const fetcher = vi.fn(async () => Response.json(example));
    expect(await loadConfig(fetcher)).toEqual(example);
    expect(fetcher).toHaveBeenCalledWith("/config.json", { cache: "no-store" });
  });

  it.each([
    ["status", async () => new Response("", { status: 404 })],
    ["not json", async () => new Response("<html>")],
    ["missing key", async () => Response.json({ ...example, clientId: "" })],
    ["network", async () => Promise.reject(new TypeError("offline"))],
  ])("fails with ConfigLoadError: %s", async (_name, impl) => {
    await expect(loadConfig(vi.fn(impl) as typeof fetch)).rejects.toBeInstanceOf(ConfigLoadError);
  });

  it("rejects non-objects", () => {
    expect(() => parseConfig(null)).toThrow(ConfigLoadError);
    expect(() => parseConfig("x")).toThrow(ConfigLoadError);
  });

  it("the example has fake values only", () => {
    expect(example.userPoolId).toContain("EXAMPLE");
    expect(example.cognitoDomain).toContain("example");
  });

  it("uses the global fetch by default", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json(example));
    expect(await loadConfig()).toEqual(example);
  });
});
