import type {
  AnalyzeSessionRequest,
  GuidelineCategory,
  GuidelineDetail,
  GuidelineListResponse,
  GuidelineSummary,
  HealthResponse,
} from "../../types/api";
import type { SessionAnalysisResult } from "../../types/telemetry";
import { ApiError } from "./errors";
import type { AccessTokenProvider, MrPongApi, RequestOptions } from "./types";

export interface HttpApiConfig {
  readonly baseUrl: string;
  readonly getAccessToken: AccessTokenProvider;
  readonly fetchImpl?: typeof fetch;
}

interface RequestInit_ {
  readonly body?: unknown;
  readonly token?: string;
  readonly signal?: AbortSignal;
}

function isErrorBody(value: unknown): value is { error: string; detail: string } {
  if (typeof value !== "object" || value === null) return false;
  const rec = value as Record<string, unknown>;
  return typeof rec.error === "string" && typeof rec.detail === "string";
}

export function createHttpApi(config: HttpApiConfig): MrPongApi {
  const baseUrl = config.baseUrl.replace(/\/+$/, "");
  const fetchImpl = config.fetchImpl ?? globalThis.fetch;

  async function request<T>(method: "GET" | "POST", path: string, init: RequestInit_ = {}): Promise<T> {
    const headers: Record<string, string> = { Accept: "application/json" };
    let body: string | undefined;
    if (init.body !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(init.body);
    }
    if (init.token) headers.Authorization = `Bearer ${init.token}`;

    let res: Response;
    try {
      res = await fetchImpl(`${baseUrl}${path}`, { method, headers, body, signal: init.signal });
    } catch (err) {
      if (init.signal?.aborted) throw err;
      throw new ApiError(0, "network_error", String(err instanceof Error ? err.message : err));
    }

    if (!res.ok) {
      let parsed: unknown;
      try {
        parsed = await res.json();
      } catch {
        parsed = undefined;
      }
      if (isErrorBody(parsed)) throw new ApiError(res.status, parsed.error, parsed.detail);
      throw new ApiError(res.status, "http_error", `HTTP ${res.status}`);
    }

    try {
      return (await res.json()) as T;
    } catch {
      throw new ApiError(res.status, "invalid_response", "Response body is not valid JSON");
    }
  }

  return {
    mode: "http",
    getHealth(opts?: RequestOptions): Promise<HealthResponse> {
      return request<HealthResponse>("GET", "/health", { signal: opts?.signal });
    },
    async analyzeSession(req: AnalyzeSessionRequest, opts?: RequestOptions): Promise<SessionAnalysisResult> {
      const token = await config.getAccessToken();
      if (token === null || token.trim() === "") {
        throw new ApiError(401, "unauthorized", "No Supabase session access token");
      }
      return request<SessionAnalysisResult>("POST", "/api/v1/sessions/analyze", {
        body: req,
        token,
        signal: opts?.signal,
      });
    },
    async listGuidelines(category?: GuidelineCategory, opts?: RequestOptions): Promise<readonly GuidelineSummary[]> {
      const query = category === undefined ? "" : `?category=${encodeURIComponent(category)}`;
      const res = await request<GuidelineListResponse>("GET", `/api/v1/guidelines${query}`, {
        signal: opts?.signal,
      });
      return res.items;
    },
    getGuideline(slug: string, opts?: RequestOptions): Promise<GuidelineDetail> {
      return request<GuidelineDetail>("GET", `/api/v1/guidelines/${encodeURIComponent(slug)}`, {
        signal: opts?.signal,
      });
    },
  };
}
