import time

from fastapi import APIRouter, Depends, Request

from app import __version__
from app.ai.runtime import ModelRegistry
from app.deps import get_jobs, get_registry, get_request_id
from app.schemas import HealthResponse
from app.services.jobs import JobManager

router = APIRouter(tags=["Sistem"])


@router.get("/health", response_model=HealthResponse, summary="Sunucu ve özellik bazlı model durumu")
def health(
    request: Request,
    request_id: str = Depends(get_request_id),
    registry: ModelRegistry = Depends(get_registry),
    jobs: JobManager = Depends(get_jobs),
):
    """Sunucu ayakta olduğu sürece 200 döner.

    `features.photo | video | forecast.models.m1 | m3` her biri **ayrı** raporlanır (`ready`, `backend`: mock|real|off,
    `model_version`). Bir özellik hazır değilse yalnızca onun uçları 503 verir; diğerleri çalışmaya devam eder.
    `status`: etkin (off olmayan) özelliklerden biri hazır değilse `degraded`.
    `model` alanı v1.0 uyumu içindir (eski); arayüz etiketi için `features` kullanın."""
    return HealthResponse(
        request_id=request_id,
        app_version=__version__,
        active_jobs=jobs.active_count(),
        uptime_seconds=round(time.time() - request.app.state.started_at, 1),
        **registry.health(),
    )
