import { describe, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { ApiError, createApi, createHttpApi, createMockApi } from "../services/api";
import { MOCK_GUIDELINE_CATALOG } from "../services/api/mock-fixtures";
import type { AnalyzeSessionRequest } from "../types/api";

interface Recorded {
  readonly url: string;
  readonly init: RequestInit | undefined;
}

function fakeFetch(respond: () => Response | Error): { impl: typeof fetch; calls: Recorded[] } {
  const calls: Recorded[] = [];
  const impl = (async (url: unknown, init?: RequestInit) => {
    calls.push({ url: String(url), init });
    const out = respond();
    if (out instanceof Error) throw out;
    return out;
  }) as typeof fetch;
  return { impl, calls };
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

async function capture(call: () => Promise<unknown>): Promise<unknown> {
  let err: unknown;
  try {
    await call();
  } catch (e) {
    err = e;
  }
  return err;
}

const point = { u: 0, v: 0 };
function request(sessionId: string): AnalyzeSessionRequest {
  return {
    session_id: sessionId,
    calibration: {
      camera_preset: "end_line",
      top_left: point,
      top_right: { u: 1, v: 0 },
      bottom_right: { u: 1, v: 1 },
      bottom_left: { u: 0, v: 1 },
    },
    ball_observations: [{ frame_index: 1, timestamp_ms: 10, u: 5, v: 6, confidence: 0.9 }],
    pose_frames: [],
  };
}

const noToken = async () => null;

describe("SCRUM-73: HTTP API client", () => {
  test("listGuidelines builds the category query and returns items", async () => {
    const items = [{ slug: "stance-knee-flexion", title: "t", category: "stance", summary: "s", related_rule_ids: [] }];
    const { impl, calls } = fakeFetch(() => json({ items }));
    const api = createHttpApi({ baseUrl: "http://api.test/", getAccessToken: noToken, fetchImpl: impl });
    const result = await api.listGuidelines("stance");
    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe("http://api.test/api/v1/guidelines?category=stance");
    expect(calls[0]?.init?.method).toBe("GET");
    expect(result).toEqual(items);
  });

  test("server error envelope passes through as ApiError", async () => {
    const { impl } = fakeFetch(() => json({ error: "not_found", detail: "Guideline 'nope' not found" }, 404));
    const api = createHttpApi({ baseUrl: "http://api.test", getAccessToken: noToken, fetchImpl: impl });
    const err = await capture(() => api.getGuideline("nope"));
    expect(err instanceof ApiError).toBe(true);
    expect((err as ApiError).status).toBe(404);
    expect((err as ApiError).code).toBe("not_found");
  });

  test("analyzeSession without a token fails with unauthorized and never calls fetch", async () => {
    const { impl, calls } = fakeFetch(() => json({}));
    const api = createHttpApi({ baseUrl: "http://api.test", getAccessToken: noToken, fetchImpl: impl });
    const err = await capture(() => api.analyzeSession(request("s-1")));
    expect(err instanceof ApiError).toBe(true);
    expect((err as ApiError).status).toBe(401);
    expect((err as ApiError).code).toBe("unauthorized");
    expect(calls).toHaveLength(0);
  });

  test("analyzeSession sends bearer token and JSON body", async () => {
    const { impl, calls } = fakeFetch(() => json({ session_id: "s-1" }));
    const api = createHttpApi({ baseUrl: "http://api.test", getAccessToken: async () => "tok", fetchImpl: impl });
    const req = request("s-1");
    await api.analyzeSession(req);
    const init = calls[0]?.init;
    expect(calls[0]?.url).toBe("http://api.test/api/v1/sessions/analyze");
    expect(init?.method).toBe("POST");
    const headers = init?.headers as Record<string, string>;
    expect(headers.Authorization).toBe("Bearer tok");
    expect(headers["Content-Type"]).toBe("application/json");
    expect(JSON.parse(String(init?.body))).toEqual(req);
  });

  test("fetch rejection becomes network_error with status 0", async () => {
    const { impl } = fakeFetch(() => new TypeError("Failed to fetch"));
    const api = createHttpApi({ baseUrl: "http://api.test", getAccessToken: noToken, fetchImpl: impl });
    const err = await capture(() => api.getHealth());
    expect(err instanceof ApiError).toBe(true);
    expect((err as ApiError).status).toBe(0);
    expect((err as ApiError).code).toBe("network_error");
  });

  test("non-envelope error body becomes http_error", async () => {
    const { impl } = fakeFetch(() => new Response("<html>boom</html>", { status: 500 }));
    const api = createHttpApi({ baseUrl: "http://api.test", getAccessToken: noToken, fetchImpl: impl });
    const err = await capture(() => api.getHealth());
    expect(err instanceof ApiError).toBe(true);
    expect((err as ApiError).status).toBe(500);
    expect((err as ApiError).code).toBe("http_error");
  });
});

describe("SCRUM-73: mock API mode", () => {
  test("getGuideline miss is 404 not_found", async () => {
    const api = createMockApi({ latencyMs: 0 });
    const err = await capture(() => api.getGuideline("does-not-exist"));
    expect(err instanceof ApiError).toBe(true);
    expect((err as ApiError).status).toBe(404);
    expect((err as ApiError).code).toBe("not_found");
  });

  test("analyzeSession trims session_id and echoes camera preset", async () => {
    const api = createMockApi({ latencyMs: 0 });
    const result = await api.analyzeSession(request("  s-9 "));
    expect(result.session_id).toBe("s-9");
    expect(result.camera_preset).toBe("end_line");
    expect(result.bounces).toHaveLength(1);
  });

  test("blank session_id is 422 validation_error", async () => {
    const api = createMockApi({ latencyMs: 0 });
    const err = await capture(() => api.analyzeSession(request("   ")));
    expect(err instanceof ApiError).toBe(true);
    expect((err as ApiError).status).toBe(422);
    expect((err as ApiError).code).toBe("validation_error");
  });

  test("listGuidelines filters by category", async () => {
    const api = createMockApi({ latencyMs: 0 });
    const items = await api.listGuidelines("recovery");
    expect(items.map((i) => i.slug)).toEqual(["recovery-split-step"]);
  });
});

describe("SCRUM-73: API config", () => {
  test("mock mode selects the mock api", () => {
    const api = createApi({ getAccessToken: noToken, env: { mode: "mock", baseUrl: undefined } });
    expect(api.mode).toBe("mock");
  });

  test("unknown mode throws", () => {
    expect(() => createApi({ getAccessToken: noToken, env: { mode: "prod", baseUrl: "http://x" } })).toThrow();
  });

  test("http mode with blank base url throws", () => {
    expect(() => createApi({ getAccessToken: noToken, env: { mode: "http", baseUrl: "  " } })).toThrow();
  });
});

describe("SCRUM-73: mock/server catalog parity", () => {
  test("mock catalog equals services/api/data/guidelines.json", () => {
    const file = path.resolve(import.meta.dir, "../../../../services/api/data/guidelines.json");
    const server = JSON.parse(fs.readFileSync(file, "utf8")) as { guidelines: unknown };
    expect(server.guidelines).toEqual(MOCK_GUIDELINE_CATALOG);
  });
});
