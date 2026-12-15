import type {
  AnalyzeSessionRequest,
  GuidelineCategory,
  GuidelineDetail,
  GuidelineSummary,
  HealthResponse,
} from "../../types/api";
import type { SessionAnalysisResult } from "../../types/telemetry";

export type ApiMode = "http" | "mock";

export interface RequestOptions {
  readonly signal?: AbortSignal;
}

export type AccessTokenProvider = () => Promise<string | null>;

export interface MrPongApi {
  readonly mode: ApiMode;
  getHealth(opts?: RequestOptions): Promise<HealthResponse>;
  analyzeSession(request: AnalyzeSessionRequest, opts?: RequestOptions): Promise<SessionAnalysisResult>;
  listGuidelines(category?: GuidelineCategory, opts?: RequestOptions): Promise<readonly GuidelineSummary[]>;
  getGuideline(slug: string, opts?: RequestOptions): Promise<GuidelineDetail>;
}
