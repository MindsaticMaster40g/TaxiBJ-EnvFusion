from fastapi import APIRouter, Depends, Query, Response
from starlette.concurrency import run_in_threadpool

from app import SCHEMA_VERSION
from app.ai.base import FLOW_SPECS
from app.ai.runtime import ModelRegistry
from app.config import Settings
from app.deps import get_registry, get_request_id, get_samples, get_settings
from app.routers.common import errors
from app.schemas import (FlowForecastRequest, FlowForecastResponse, ModelsResponse, SampleDetailResponse,
                         SamplesResponse, ScenariosResponse)
from app.services.flow import VALUE_INFO, run_forecast
from app.services.samples import SampleStore

router = APIRouter(prefix="/flow", tags=["Trafik tahmini (M1 / M3 EnvFusion)"])
DEFAULT_MODEL = "m1"


@router.get("/models", response_model=ModelsResponse, summary="Tahmin modelleri: yetenekler ve hazır olma durumu")
def models(request_id: str = Depends(get_request_id), registry: ModelRegistry = Depends(get_registry)):
    """Arayüz bu listeyle çalışır: `requires.context` false (M1) ise senaryo/bağlam seçimini kapatın;
    `ready=false` modeli devre dışı gösterin; `backend` ile "Simülasyon — Mock" / "Gerçek model" etiketini koyun."""
    return ModelsResponse(request_id=request_id, schema_version=SCHEMA_VERSION, default=DEFAULT_MODEL, models=registry.flow_catalog())


@router.get("/scenarios", response_model=ScenariosResponse, summary="Hava senaryoları (v1.0 uyumlu)", responses=errors(422, 503))
def scenarios(
    model: str | None = Query(default=None, description="Verilirse yalnızca o modelin senaryoları"),
    request_id: str = Depends(get_request_id),
    registry: ModelRegistry = Depends(get_registry),
):
    """`model` yoksa hazır modellerin senaryolarının birleşimi döner (M1 senaryo kullanmaz)."""
    if model is not None:
        m = registry.flow(model)
        scen, version, mid = m.supported_scenarios(), m.version, model
    else:
        scen, version, mid = [], None, None
        for entry in registry.flow_catalog():
            for s in entry["supports"]["scenarios"]:
                if s not in scen:
                    scen.append(s)
    return ScenariosResponse(request_id=request_id, schema_version=SCHEMA_VERSION, model_id=mid, model_version=version,
                             scenarios=scen, default="clear" if "clear" in scen else (scen[0] if scen else None))


@router.get("/samples", response_model=SamplesResponse, summary="Doğrulanmış TaxiBJ örnek kesitleri")
def list_samples(request_id: str = Depends(get_request_id), samples: SampleStore = Depends(get_samples)):
    return SamplesResponse(request_id=request_id, schema_version=SCHEMA_VERSION, samples=samples.list())


@router.get("/samples/{sample_id}", response_model=SampleDetailResponse, summary="Örnek kesit: geçmiş, gerçek hedefler, dört gözlemli hava geçmişi",
            responses=errors(404))
def get_sample(sample_id: str, request_id: str = Depends(get_request_id), samples: SampleStore = Depends(get_samples)):
    """Arayüzde GEÇMİŞ ve 'GERÇEK DEĞERLER' satırlarını çizmek içindir. Tahmin için bu verileri geri göndermeyin:
    `POST /v1/flow/forecast` içinde yalnızca `sample_id` verin."""
    x = samples.get(sample_id)
    ctx = {"weather_history": x["weather_history"]} if x["weather_history"] else None
    pair = lambda maps, ts: [{"timestamp": t, "channels": m} for m, t in zip(maps, ts)]  # noqa: E731
    return SampleDetailResponse(
        request_id=request_id, schema_version=SCHEMA_VERSION, id=x["id"], title=x["title"], source=x["source"],
        reference_time=x["reference_time"], history=pair(x["history_maps"], x["history_times"]),
        actual=pair(x["actual_maps"], x["actual_times"]) if x["actual_maps"] else None, context=ctx, value=dict(VALUE_INFO),
    )


@router.post(
    "/forecast",
    response_model=FlowForecastResponse,
    summary="Dört geçmiş haritadan +30/+60/+90/+120 dk tahmini",
    responses=errors(404, 422, 500, 503),
)
async def forecast(
    body: FlowForecastRequest,
    response: Response,
    request_id: str = Depends(get_request_id),
    settings: Settings = Depends(get_settings),
    registry: ModelRegistry = Depends(get_registry),
    samples: SampleStore = Depends(get_samples),
):
    """**M1**: yalnızca 4 harita. **M3 EnvFusion**: timestamp'li 4 harita + `context` (dört gözlemli `weather_history` ve `observed` veya `scenario` modu).
    Haritalar HAM akış ölçeğindedir. Takvim, tatil, trafik farkı ve risk hesabı AI paketinde yapılır.

    `sample_id` verilirse geçmiş, gerçek hedefler (`actual`) ve dört gözlemli hava geçmişi backend'in doğrulanmış örneğinden alınır.
    `actual` yalnızca değerlendirme içindir (modele girmez); `scenario` modunda hata haritası ve `metrics` üretilmez (`null`).
    M1'e gönderilen bağlam yok sayılır ve yanıtta `warnings` ile bildirilir."""
    history = [m.channels for m in body.history] if body.history is not None else None
    timestamps = [m.timestamp for m in body.history] if body.history is not None else None
    actual = [m.channels for m in body.actual] if body.actual is not None else None
    actual_timestamps = [m.timestamp for m in body.actual] if body.actual is not None else None
    result = await run_in_threadpool(
        run_forecast, registry, settings, samples,
        model_id=body.model, history=history, timestamps=timestamps,
        context=(body.context.model_dump(exclude_none=True) or None) if body.context else None, weather_scenario=body.weather_scenario,
        actual=actual, actual_timestamps=actual_timestamps, sample_id=body.sample_id,
    )  # fmt: skip
    response.headers["X-Model-Backend"] = result["model_backend"]
    return FlowForecastResponse(request_id=request_id, schema_version=SCHEMA_VERSION, **result)
