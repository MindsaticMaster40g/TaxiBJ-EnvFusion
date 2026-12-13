export type DensityLevel = "empty" | "low" | "medium" | "high" | "congested";
export type ModelBackendType = "mock" | "real" | "off" | string;
export type FlowModelId = "m1" | "m3";
export type ContextMode = "observed" | "scenario";

export interface ApiError {
  request_id?: string;
  schema_version?: string;
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
  };
}

export interface FeatureStatus {
  ready: boolean;
  backend: ModelBackendType;
  model_version: string | null;
  error: string | null;
}

export interface ForecastFeatureStatus {
  ready: boolean;
  models: Record<string, FeatureStatus>;
}

export interface FeaturesStatus {
  photo: FeatureStatus;
  video: FeatureStatus;
  forecast: ForecastFeatureStatus;
}

export interface HealthResponse {
  request_id: string;
  schema_version: string;
  status: "ok" | "degraded";
  app_version: string;
  model: {
    backend: string;
    ready: boolean;
    model_version: string | null;
    error: string | null;
  };
  features?: FeaturesStatus;
  active_jobs: number;
  uptime_seconds: number;
}

export interface Detection {
  bbox: { x: number; y: number; w: number; h: number };
  confidence: number | null;
  label: string;
}

export interface PhotoResult {
  request_id: string;
  schema_version: string;
  model_version: string;
  model_backend?: ModelBackendType;
  status: "ok" | "uncertain";
  uncertain_reason: string | null;
  vehicle_count: number | null;
  detections: Detection[];
  coverage_ratio: number | null;
  density_level: DensityLevel | null;
  advice_code: string | null;
  inference_ms: number;
  image: { width: number; height: number };
}

export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "canceled";
export type TimelineWindowStatus = "ok" | "uncertain" | "invalid";

export interface VideoTimelinePoint {
  t_seconds: number;
  window_seconds: number;
  status: TimelineWindowStatus;
  uncertain_reason: string | null;
  vehicle_count: number | null;
  coverage_ratio: number | null;
  density_level: DensityLevel | null;
}

export interface VideoModelOutput {
  status: "ok" | "uncertain";
  uncertain_reason: string | null;
  vehicle_count_avg: number | null;
  vehicle_count_max: number | null;
  coverage_ratio: number | null;
  density_level: DensityLevel | null;
  advice_code: string | null;
  valid_ratio: number;
  uncertain_seconds: number;
  timeline: VideoTimelinePoint[];
  frames_analyzed: number;
  inference_ms: number;
}

export interface VideoJob {
  request_id: string;
  schema_version: string;
  model_version: string | null;
  model_backend?: ModelBackendType | null;
  job_id: string;
  status: JobStatus;
  progress: number;
  poll_after_ms: number | null;
  video: { duration_seconds: number; width: number; height: number };
  result: VideoModelOutput | null;
  error: { code: string; message: string } | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  expires_at: string | null;
}

// ---- Trafik Tahmini (v1.2) ----
export type ChannelsGrid = number[][][]; // [2][32][32]

export interface FlowModelRequires {
  history_maps: number;
  timestamps: boolean;
  context: boolean;
}

export interface FlowModelSupports {
  scenarios: string[];
  weather_categories: string[];
  actual: boolean;
}

export interface FlowModelInfo {
  id: FlowModelId | string;
  name: string;
  ready: boolean;
  backend: ModelBackendType;
  model_version: string | null;
  error: string | null;
  requires: FlowModelRequires;
  supports: FlowModelSupports;
}

export interface FlowModelsResponse {
  request_id: string;
  schema_version: string;
  default: string;
  models: FlowModelInfo[];
}

export interface ScenariosResponse {
  request_id: string;
  schema_version: string;
  model_id: string | null;
  model_version: string | null;
  scenarios: string[];
  default: string | null;
}

export interface WeatherObservation {
  timestamp: string;
  category: string;
  temperature_c: number;
  wind_speed_ms: number;
}

export interface SampleSummary {
  id: string;
  title: string;
  source: string;
  reference_time: string;
  has_actual: boolean;
  has_context: boolean;
}

export interface FlowSamplesResponse {
  request_id: string;
  schema_version: string;
  samples: SampleSummary[];
}

export interface TimedMap {
  timestamp: string;
  channels: ChannelsGrid;
}

export interface SampleDetailResponse {
  request_id: string;
  schema_version: string;
  id: string;
  title: string;
  source: string;
  reference_time: string;
  history: TimedMap[];
  actual: TimedMap[] | null;
  context: {
    weather_history?: WeatherObservation[];
  } | null;
  value: {
    scale?: string;
    normalized?: boolean;
    [key: string]: unknown;
  };
}

export interface FlowForecastRequest {
  model: FlowModelId;
  sample_id: string;
  context?: {
    mode: ContextMode;
    scenario?: string;
  };
}

export interface ErrorMap {
  channels: ChannelsGrid;
  mae: number;
  rmse: number;
}

export interface ForecastItem {
  horizon_minutes: number;
  target_time: string | null;
  channels: ChannelsGrid;
  error: ErrorMap | null;
}

export interface MetricPair {
  mae: number;
  rmse: number;
}

export interface ForecastMetrics {
  overall: MetricPair;
  by_channel: {
    inflow: MetricPair;
    outflow: MetricPair;
  };
}

export interface ForecastWarning {
  code: string;
  message: string;
}

export interface ContextUsed {
  reference_time: string | null;
  mode?: ContextMode | null;
  is_hypothetical?: boolean;
  scenario: string | null;
  weather_history?: WeatherObservation[];
  is_holiday: boolean | null;
  calendar: {
    day_of_week: number;
    is_weekend: boolean;
  } | null;
}

export interface FlowForecastResponse {
  request_id: string;
  schema_version: string;
  model_id: string;
  model_version: string;
  model_backend: ModelBackendType;
  weather_scenario: string | null;
  reference_time: string | null;
  context_mode: ContextMode | null;
  context_used: boolean;
  context: ContextUsed | null;
  grid: {
    height: number;
    width: number;
    channel_names: string[];
    value: {
      scale?: string;
      normalized?: boolean;
      [key: string]: unknown;
    };
  };
  forecasts: ForecastItem[];
  metrics?: ForecastMetrics | null;
  warnings: ForecastWarning[];
  inference_ms: number;
}
