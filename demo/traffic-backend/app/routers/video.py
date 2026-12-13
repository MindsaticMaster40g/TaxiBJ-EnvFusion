import hashlib
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from starlette.concurrency import run_in_threadpool

from app import SCHEMA_VERSION
from app.ai.runtime import ModelRegistry
from app.config import Settings
from app.deps import (get_idempotency_key, get_jobs, get_registry, get_request_id, get_settings, require_session)
from app.routers.common import errors
from app.routers.photo import ROI_HELP
from app.schemas import JobError, VideoJobResponse, VideoMeta
from app.services.jobs import TERMINAL, Job, JobManager
from app.validation.files import save_upload, validate_video
from app.validation.roi import canonical, parse_roi

router = APIRouter(prefix="/video/jobs", tags=["Video analizi (arka plan işi)"])


def _dt(ts: float | None) -> datetime | None:
    return datetime.fromtimestamp(ts, tz=timezone.utc) if ts is not None else None


def job_to_response(job: Job, request_id: str, settings: Settings) -> VideoJobResponse:
    return VideoJobResponse(
        request_id=request_id,
        schema_version=SCHEMA_VERSION,
        model_version=job.model_version,
        model_backend=job.model_backend,
        job_id=job.job_id,
        status=job.status,
        progress=job.progress,
        created_at=_dt(job.created_at),
        started_at=_dt(job.started_at),
        finished_at=_dt(job.finished_at),
        expires_at=_dt(job.expires_at),
        poll_after_ms=None if job.status in TERMINAL else settings.job_poll_after_ms,
        video=VideoMeta(
            duration_seconds=round(job.video_meta.duration_seconds, 2),
            width=job.video_meta.width,
            height=job.video_meta.height,
        ),
        result=job.result,
        error=JobError(**job.error) if job.error else None,
    )


@router.post(
    "",
    status_code=202,
    response_model=VideoJobResponse,
    summary="Video analiz job'ı oluştur",
    responses=errors(409, 413, 415, 422, 429, 503),
)
async def create_video_job(
    response: Response,
    file: UploadFile = File(..., description="MP4/H.264; 5-60 sn; en fazla 100 MB; en fazla 1920x1080. Uzantıya bakılmaz."),
    roi: str = Form(..., description=ROI_HELP),
    request_id: str = Depends(get_request_id),
    settings: Settings = Depends(get_settings),
    registry: ModelRegistry = Depends(get_registry),
    jobs: JobManager = Depends(get_jobs),
    session_id: str = Depends(require_session),
    idempotency_key: str | None = Depends(get_idempotency_key),
):
    """Video kabul edilir ve **hemen** `202` + `job_id` döner; analiz arka planda sürer.
    İlerleme `GET /v1/video/jobs/{job_id}` ile izlenir (`poll_after_ms` null olunca sorgulamayı bırakın).

    `Idempotency-Key` gönderirseniz aynı istek (aynı dosya + ROI) tekrarlandığında yeni job açılmaz,
    mevcut job döner (`Idempotent-Replayed: true`)."""
    registry.video()  # kapalı/yüklenememiş özellik: dosya okunmadan 503
    roi_points = parse_roi(roi)
    workdir = Path(settings.temp_dir) / "uploads" / uuid.uuid4().hex
    workdir.mkdir(parents=True, exist_ok=True)
    keep = False
    try:
        video_path = workdir / "video.mp4"
        size, sha = await save_upload(file, video_path, settings.max_video_bytes)
        meta = await run_in_threadpool(validate_video, video_path, settings)
        fingerprint = hashlib.sha256(f"{sha}|{canonical(roi_points)}".encode()).hexdigest()
        job, replayed = jobs.submit(
            session_id=session_id, request_id=request_id, workdir=workdir, video_path=video_path,
            roi=roi_points, video_meta=meta, size_bytes=size, idem_key=idempotency_key, fingerprint=fingerprint,
        )
        keep = not replayed
    finally:
        if not keep:  # doğrulama hatası, tekrar isteği veya istisna: geçici dosyalar silinir
            shutil.rmtree(workdir, ignore_errors=True)

    response.headers["X-Model-Backend"] = job.model_backend
    response.headers["Location"] = f"/v1/video/jobs/{job.job_id}"
    if replayed:
        response.headers["Idempotent-Replayed"] = "true"
    return job_to_response(job, request_id, settings)


@router.get(
    "/{job_id}",
    response_model=VideoJobResponse,
    summary="Job durumu ve sonucu",
    responses=errors(404, 410),
)
def get_video_job(
    job_id: str,
    response: Response,
    request_id: str = Depends(get_request_id),
    settings: Settings = Depends(get_settings),
    jobs: JobManager = Depends(get_jobs),
    session_id: str = Depends(require_session),
):
    """Durumlar: `queued` → `running` → `succeeded` | `failed` | `canceled`.
    Sonuç, terminal durumdan itibaren 30 dk saklanır; sonra `410 JOB_EXPIRED`."""
    response.headers["Cache-Control"] = "no-store"
    job = jobs.get(job_id, session_id)
    response.headers["X-Model-Backend"] = job.model_backend
    return job_to_response(job, request_id, settings)


@router.delete(
    "/{job_id}",
    response_model=VideoJobResponse,
    summary="Job'ı iptal et / sonucunu sil",
    responses=errors(404, 410),
)
def delete_video_job(
    job_id: str,
    response: Response,
    request_id: str = Depends(get_request_id),
    settings: Settings = Depends(get_settings),
    jobs: JobManager = Depends(get_jobs),
    session_id: str = Depends(require_session),
):
    """Kuyruktaki/çalışan job iptal edilir (`status="canceled"`, geçici dosyalar silinir).
    Zaten bitmiş bir job'da DELETE kaydı ve sonucu siler (yanıtta `result` null)."""
    response.headers["Cache-Control"] = "no-store"
    return job_to_response(jobs.cancel(job_id, session_id), request_id, settings)
