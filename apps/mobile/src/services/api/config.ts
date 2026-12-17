import { createHttpApi } from "./http";
import { createMockApi } from "./mock";
import type { AccessTokenProvider, ApiMode, MrPongApi } from "./types";

export interface ApiEnv {
  readonly mode: string | undefined;
  readonly baseUrl: string | undefined;
}

/** Literal dotted accesses: Expo only inlines static EXPO_PUBLIC_* references. */
export function readApiEnv(): ApiEnv {
  return {
    mode: process.env.EXPO_PUBLIC_API_MODE,
    baseUrl: process.env.EXPO_PUBLIC_API_BASE_URL,
  };
}

export function resolveApiMode(raw: string | undefined): ApiMode {
  if (raw === undefined || raw === "") return "http";
  if (raw === "http" || raw === "mock") return raw;
  throw new Error(`EXPO_PUBLIC_API_MODE must be 'mock' or 'http', got '${raw}'`);
}

export function createApi(options: {
  readonly getAccessToken: AccessTokenProvider;
  readonly env?: ApiEnv;
  readonly fetchImpl?: typeof fetch;
  readonly mockLatencyMs?: number;
}): MrPongApi {
  const env = options.env ?? readApiEnv();
  if (resolveApiMode(env.mode) === "mock") {
    return createMockApi({ latencyMs: options.mockLatencyMs });
  }
  const baseUrl = env.baseUrl?.trim() ?? "";
  if (baseUrl === "") {
    throw new Error("EXPO_PUBLIC_API_BASE_URL is required when EXPO_PUBLIC_API_MODE is 'http'");
  }
  return createHttpApi({ baseUrl, getAccessToken: options.getAccessToken, fetchImpl: options.fetchImpl });
}
