import type {
  AnalyzeSessionRequest,
  GuidelineCategory,
  GuidelineDetail,
  GuidelineSummary,
  HealthResponse,
} from "../../types/api";
import type { SessionAnalysisResult } from "../../types/telemetry";
import { ApiError } from "./errors";
import { MOCK_ANALYSIS_RESULT, MOCK_GUIDELINE_CATALOG, MOCK_STORAGE_BASE_URL } from "./mock-fixtures";
import type { MrPongApi, RequestOptions } from "./types";

export interface MockApiOptions {
  readonly latencyMs?: number;
}

function delay(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    setTimeout(() => {
      if (signal?.aborted) reject(new DOMException("Aborted", "AbortError"));
      else resolve();
    }, ms);
  });
}

type CatalogEntry = (typeof MOCK_GUIDELINE_CATALOG)[number];

function toSummary(entry: CatalogEntry): GuidelineSummary {
  return {
    slug: entry.slug,
    title: entry.title,
    category: entry.category,
    summary: entry.summary,
    related_rule_ids: entry.related_rule_ids,
  };
}

export function createMockApi(options: MockApiOptions = {}): MrPongApi {
  const latencyMs = options.latencyMs ?? 300;

  return {
    mode: "mock",
    async getHealth(opts?: RequestOptions): Promise<HealthResponse> {
      await delay(latencyMs, opts?.signal);
      return { status: "ok", service: "mr-pong-api" };
    },
    async analyzeSession(req: AnalyzeSessionRequest, opts?: RequestOptions): Promise<SessionAnalysisResult> {
      await delay(latencyMs, opts?.signal);
      const sessionId = req.session_id.trim();
      if (sessionId === "") throw new ApiError(422, "validation_error", "session_id is required");
      return { ...MOCK_ANALYSIS_RESULT, session_id: sessionId, camera_preset: req.calibration.camera_preset };
    },
    async listGuidelines(category?: GuidelineCategory, opts?: RequestOptions): Promise<readonly GuidelineSummary[]> {
      await delay(latencyMs, opts?.signal);
      return MOCK_GUIDELINE_CATALOG.filter((g) => category === undefined || g.category === category).map(toSummary);
    },
    async getGuideline(slug: string, opts?: RequestOptions): Promise<GuidelineDetail> {
      await delay(latencyMs, opts?.signal);
      const entry = MOCK_GUIDELINE_CATALOG.find((g) => g.slug === slug);
      if (entry === undefined) throw new ApiError(404, "not_found", `Guideline '${slug}' not found`);
      return {
        ...toSummary(entry),
        steps: entry.steps,
        media: entry.media.map((m) => ({
          kind: m.kind,
          url: `${MOCK_STORAGE_BASE_URL}/storage/v1/object/public/guidelines-media/${encodeURI(m.path)}`,
          alt_text: m.alt_text,
        })),
      };
    },
  };
}
