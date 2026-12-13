import { apiRequest, getSessionId } from "./api";
import type {
  FlowForecastRequest,
  FlowForecastResponse,
  FlowModelId,
  FlowModelsResponse,
  FlowSamplesResponse,
  HealthResponse,
  PhotoResult,
  SampleDetailResponse,
  ScenariosResponse,
  VideoJob,
} from "../types/api";

export const getHealth = (signal?: AbortSignal) =>
  apiRequest<HealthResponse>("/health", { signal });

export async function analyzePhoto(file: File, points: { x: number; y: number }[]) {
  const body = new FormData();
  body.append("file", file);
  body.append("roi", JSON.stringify({ points }));
  return apiRequest<PhotoResult>("/v1/photo/analyze", {
    method: "POST",
    headers: { "Idempotency-Key": crypto.randomUUID() },
    body,
  });
}

export async function startVideo(file: File, points: { x: number; y: number }[]) {
  const body = new FormData();
  body.append("file", file);
  body.append("roi", JSON.stringify({ points }));
  return apiRequest<VideoJob>("/v1/video/jobs", {
    method: "POST",
    headers: {
      "X-Session-Id": getSessionId(),
      "Idempotency-Key": crypto.randomUUID(),
    },
    body,
  });
}

export const getVideoJob = (jobId: string, signal?: AbortSignal) =>
  apiRequest<VideoJob>(`/v1/video/jobs/${encodeURIComponent(jobId)}`, {
    headers: { "X-Session-Id": getSessionId() },
    signal,
  });

export const cancelVideoJob = (jobId: string) =>
  apiRequest<VideoJob>(`/v1/video/jobs/${encodeURIComponent(jobId)}`, {
    method: "DELETE",
    headers: { "X-Session-Id": getSessionId() },
  });

// ---- Trafik Tahmini (v1.2) ----
export const getFlowModels = (signal?: AbortSignal) =>
  apiRequest<FlowModelsResponse>("/v1/flow/models", { signal });

export const getFlowSamples = (signal?: AbortSignal) =>
  apiRequest<FlowSamplesResponse>("/v1/flow/samples", { signal });

export const getFlowSampleDetail = (sampleId: string, signal?: AbortSignal) =>
  apiRequest<SampleDetailResponse>(`/v1/flow/samples/${encodeURIComponent(sampleId)}`, { signal });

export const getFlowScenarios = (model?: FlowModelId, signal?: AbortSignal) => {
  const query = model ? `?model=${encodeURIComponent(model)}` : "";
  return apiRequest<ScenariosResponse>(`/v1/flow/scenarios${query}`, { signal });
};

export const createForecast = (payload: FlowForecastRequest, signal?: AbortSignal) =>
  apiRequest<FlowForecastResponse>("/v1/flow/forecast", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
