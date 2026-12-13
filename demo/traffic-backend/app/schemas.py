"""Frontend <-> Backend JSON sözleşmesi v1.2 (istek/yanıt şemaları).

Kurallar:
  * Her başarılı yanıtta request_id, schema_version, model_version (+ model_backend: "mock" | "real").
  * Değeri olmayan alan ATLANMAZ, null döner (şema sabittir). Ölçülemeyen değer 0 DEĞİL null'dır.
  * Zamanlar ISO-8601 (offset'li). Koordinatlar ve bounding box'lar normalize (0-1), dönüş bilgisi uygulanmış görüntüye göre.
  * Trafik haritaları HAM akış ölçeğindedir (normalizasyon AI paketinde); kanal sırası: inflow, outflow.
  * M3 EnvFusion bağlamı dört geçmiş zaman dilimine ait dört meteoroloji gözlemi (weather_history) taşır.
"""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app import SCHEMA_VERSION
from app.contracts import PhotoModelOutput, VideoModelOutput
from app.services.jobs import JobState


class _Base(BaseModel):
    model_config = ConfigDict(protected_namespaces=())  # "model_version" alanına izin ver


# ---- hata -------------------------------------------------------------------
class ErrorBody(BaseModel):
    code: str = Field(description="Makine tarafından okunur sabit kod (ör. INVALID_ROI)")
    message: str = Field(description="Kullanıcıya gösterilebilir Türkçe açıklama")
    details: Any | None = None


class ErrorResponse(BaseModel):
    request_id: str
    schema_version: str = SCHEMA_VERSION
    error: ErrorBody


# ---- sağlık (özellik bazlı) ---------------------------------------------------
class FeatureStatus(_Base):
    ready: bool
    backend: str = Field(description="mock | real | off")
    model_version: str | None = None
    error: str | None = Field(default=None, description='"disabled" veya kısa yükleme hatası')


class ForecastFeatureStatus(_Base):
    ready: bool = Field(description="En az bir tahmin modeli hazır")
    models: dict[str, FeatureStatus]


class FeaturesStatus(_Base):
    photo: FeatureStatus
    video: FeatureStatus
    forecast: ForecastFeatureStatus


class ModelStatus(_Base):
    """v1.0 uyumlu tekil özet (eski). Yeni kod `features` kullanmalı. Karışık durumda backend="mock" döner."""

    backend: str
    ready: bool
    model_version: str | None = None
    error: str | None = None


class HealthResponse(_Base):
    request_id: str
    schema_version: str = SCHEMA_VERSION
    status: Literal["ok", "degraded"]
    app_version: str
    model: ModelStatus
    features: FeaturesStatus
    active_jobs: int
    uptime_seconds: float


# ---- fotoğraf ---------------------------------------------------------------
class ImageInfo(BaseModel):
    width: int
    height: int


class PhotoAnalyzeResponse(PhotoModelOutput):
    model_config = ConfigDict(protected_namespaces=())

    request_id: str
    schema_version: str = SCHEMA_VERSION
    model_version: str
    model_backend: str = Field(description="mock | real")
    image: ImageInfo = Field(description="EXIF yönü uygulanmış (kullanıcının gördüğü) boyut")


# ---- video job --------------------------------------------------------------
class VideoMeta(BaseModel):
    duration_seconds: float
    width: int
    height: int


class JobError(BaseModel):
    code: str
    message: str


class VideoJobResponse(_Base):
    request_id: str
    schema_version: str = SCHEMA_VERSION
    model_version: str | None = None
    model_backend: str | None = None
    job_id: str
    status: JobState
    progress: int = Field(ge=0, le=100)
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    expires_at: datetime | None = Field(default=None, description="Sonucun silineceği an (terminal durum + 30 dk)")
    poll_after_ms: int | None = Field(
        default=None, description="Bir sonraki sorgu için önerilen bekleme; null ise job bitti, sorgulamayı bırakın"
    )
    video: VideoMeta
    result: VideoModelOutput | None = None
    error: JobError | None = None


# ---- tahmin: ortak ------------------------------------------------------------
Channels = list[list[list[float]]]


class FlowMap(BaseModel):
    channels: Channels = Field(description="[kanal][satır][sütun]; kanal 0=inflow, 1=outflow; HAM akış ölçeği")


class TimedFlowMap(FlowMap):
    timestamp: datetime | None = Field(
        default=None,
        description="ISO-8601, saat dilimi offset'li (TaxiBJ: +08:00). M3 için zorunlu; 4 haritada ardışık, 30 dk aralıklı.",
    )


class WeatherObservation(BaseModel):
    timestamp: datetime = Field(
        description="ISO-8601, saat dilimi offset'li; ilgili history[i].timestamp ile birebir eşleşmeli."
    )
    category: str = Field(description="TaxiBJ'nin 17 hava kategorisinden biri (GET /v1/flow/models → supports.weather_categories)")
    temperature_c: float
    wind_speed_ms: float


class ForecastContextIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["observed", "scenario"] | None = Field(
        default=None,
        description="observed: gerçek dört meteoroloji gözlemi · scenario: varsayımsal (ilk 3 gözlem korunur, 4. gözlem senaryoyla değişir). Boşsa scenario alanına göre çıkarılır.",
    )
    weather_history: list[WeatherObservation] | None = Field(
        default=None,
        description="Dört geçmiş zaman dilimine ait dört meteoroloji gözlemi (history[0..3] ile zaman bakımından birebir eşleşmeli). sample_id ile birlikte gönderilemez.",
    )
    scenario: str | None = Field(default=None, description="scenario modda: GET /v1/flow/models → supports.scenarios")
    reference_time: datetime | None = Field(default=None, description="İsteğe bağlı; verilirse son haritanın timestamp'ine eşit olmalı")


class FlowForecastRequest(BaseModel):
    model: Literal["m1", "m3"] = Field(default="m1", description="m1: yalnızca trafik haritaları · m3: EnvFusion (harita + 4'lü hava + takvim)")
    history: list[TimedFlowMap] | None = Field(default=None, description="Son 4 gözlem haritası (eskiden yeniye). sample_id ile birlikte verilemez.")
    sample_id: str | None = Field(default=None, description="Doğrulanmış örnek: geçmiş, gerçek hedefler ve dört gözlenen hava kaydı backend'den alınır")
    context: ForecastContextIn | None = Field(default=None, description="Yalnızca m3 kullanır; m1'de yok sayılır (yanıtta uyarı)")
    weather_scenario: str | None = Field(default=None, description="ESKİ (v1.0): context.mode=scenario ile eşdeğer. Yeni kodda context kullanın.")
    actual: list[TimedFlowMap] | None = Field(
        default=None,
        description="Gerçekleşen 4 harita (+30..+120 dk); YALNIZCA değerlendirme: modele girmez, hata haritası ve metrik hesaplanır. timestamp verilirse ufuklarla eşleştiği doğrulanır.",
    )


class GridInfo(BaseModel):
    height: int
    width: int
    channel_names: list[str]
    value: dict[str, Any] = Field(description='{"scale": "raw_flow", "normalized": false}')


class CalendarInfo(BaseModel):
    day_of_week: int = Field(description="0=Pazartesi … 6=Pazar (reference_time'ın kendi saat diliminde)")
    is_weekend: bool


class ContextUsed(BaseModel):
    reference_time: datetime | None = None
    mode: Literal["observed", "scenario"] | None = None
    is_hypothetical: bool = Field(default=False, description="true: varsayımsal hava senaryosu analizi (scenario modu)")
    scenario: str | None = None
    weather_history: list[WeatherObservation] = Field(
        default_factory=list,
        description="Modele GİREN dört meteoroloji gözlemi (senaryo modunda ilk üç gözlem korunur, son gözlem ön ayarla değişir)",
    )
    is_holiday: bool | None = Field(default=None, description="TaxiBJ tatil dosyasından AI paketinde üretilir")
    calendar: CalendarInfo | None = None


class MetricPair(BaseModel):
    mae: float
    rmse: float


class ChannelMetrics(BaseModel):
    inflow: MetricPair
    outflow: MetricPair


class ForecastMetrics(BaseModel):
    overall: MetricPair
    by_channel: ChannelMetrics


class ErrorMap(BaseModel):
    channels: Channels = Field(description="|tahmin - gerçekleşen| (aynı biçim, ham ölçek)")
    mae: float
    rmse: float


class ForecastItem(BaseModel):
    horizon_minutes: int
    target_time: datetime | None = Field(default=None, description="reference_time + ufuk (timestamp verildiyse)")
    channels: Channels
    error: ErrorMap | None = None


class ForecastWarning(BaseModel):
    code: str
    message: str


class FlowForecastResponse(_Base):
    request_id: str
    schema_version: str = SCHEMA_VERSION
    model_id: str
    model_version: str
    model_backend: str
    weather_scenario: str | None = Field(default=None, description="Yalnızca scenario modda doludur (v1.0 uyumu)")
    reference_time: datetime | None = None
    context_mode: Literal["observed", "scenario"] | None = None
    context_used: bool = Field(description="false: model bağlamı kullanmadı (M1) ya da bağlam verilmedi")
    context: ContextUsed | None = None
    grid: GridInfo
    forecasts: list[ForecastItem]
    metrics: ForecastMetrics | None = Field(
        default=None,
        description="Tek örneğin genel ve kanal bazlı ham ölçek metrikleri; gerçek hedef yoksa veya scenario modunda null",
    )
    warnings: list[ForecastWarning]
    inference_ms: float


# ---- tahmin: model / senaryo / örnek keşfi ---------------------------------------
class FlowModelRequires(BaseModel):
    history_maps: int
    timestamps: bool
    context: bool


class FlowModelSupports(BaseModel):
    scenarios: list[str]
    weather_categories: list[str]
    actual: bool


class FlowModelInfo(_Base):
    id: str
    name: str
    ready: bool
    backend: str
    model_version: str | None = None
    error: str | None = None
    requires: FlowModelRequires
    supports: FlowModelSupports


class ModelsResponse(_Base):
    request_id: str
    schema_version: str = SCHEMA_VERSION
    default: str
    models: list[FlowModelInfo]


class ScenariosResponse(_Base):
    request_id: str
    schema_version: str = SCHEMA_VERSION
    model_id: str | None = Field(default=None, description="?model= verildiyse o model; yoksa tüm hazır modellerin birleşimi")
    model_version: str | None = None
    scenarios: list[str]
    default: str | None = None


class SampleSummary(BaseModel):
    id: str
    title: str
    source: str = Field(description='"synthetic-demo" (sentetik) veya doğrulanmış TaxiBJ kesiti')
    reference_time: datetime
    has_actual: bool
    has_context: bool


class SamplesResponse(BaseModel):
    request_id: str
    schema_version: str = SCHEMA_VERSION
    samples: list[SampleSummary]


class TimedMapOut(BaseModel):
    timestamp: datetime
    channels: Channels


class SampleContext(BaseModel):
    weather_history: list[WeatherObservation]


class SampleDetailResponse(BaseModel):
    request_id: str
    schema_version: str = SCHEMA_VERSION
    id: str
    title: str
    source: str
    reference_time: datetime
    history: list[TimedMapOut]
    actual: list[TimedMapOut] | None = Field(default=None, description="+30..+120 dk gerçekleşen haritalar (arayüzde 'gerçek değerler' için)")
    context: SampleContext | None = None
    value: dict[str, Any]
