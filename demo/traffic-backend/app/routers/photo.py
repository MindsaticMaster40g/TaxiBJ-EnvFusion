import hashlib
import logging
import shutil
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from app import SCHEMA_VERSION
from app.ai.base import ModelUnavailableError, PhotoModel
from app.ai.runtime import ModelRegistry
from app.config import Settings
from app.contracts import PhotoModelOutput
from app.deps import get_idem, get_idempotency_key, get_registry, get_request_id, get_settings, optional_session
from app.errors import ApiError
from app.logging_config import log_event
from app.routers.common import errors
from app.schemas import ImageInfo, PhotoAnalyzeResponse
from app.services.idempotency import IdempotencyStore
from app.validation.files import save_upload, validate_photo
from app.validation.roi import canonical, parse_roi

logger = logging.getLogger("traffic.photo")
router = APIRouter(prefix="/photo", tags=["Fotoğraf analizi"])

ROI_HELP = (
    'JSON metin: {"points": [{"x": 0.1, "y": 0.9}, {"x": 0.9, "y": 0.9}, {"x": 0.5, "y": 0.3}]}. '
    "Koordinatlar 0-1 aralığında, EXIF yönü uygulanmış (dik) görüntüye göre; en az 3 farklı köşe; "
    "çokgen kapalı ve kendini kesmeyen olmalı."
)


def _process(*, model: PhotoModel, settings: Settings, idem: IdempotencyStore, scope: str, key: str | None,
             fingerprint: str, raw: Path, workdir: Path, roi_points: list, request_id: str):
    """Senkron iş (thread havuzunda): doğrula -> modeli çağır -> sözleşmeyi doğrula."""

    def run() -> PhotoAnalyzeResponse:
        norm = workdir / "normalized.jpg"
        width, height = validate_photo(raw, norm, settings)
        try:
            out = model.analyze_photo(str(norm), roi_points)
        except ModelUnavailableError:
            raise ApiError(503, "MODEL_UNAVAILABLE", "AI modeli şu an kullanılamıyor.")
        except Exception:  # noqa: BLE001
            logger.error("photo_model_error", exc_info=True)
            raise ApiError(500, "MODEL_ERROR", "Analiz sırasında beklenmeyen bir hata oluştu.")
        try:
            parsed = PhotoModelOutput.model_validate(out)
        except ValidationError:
            log_event(logger, "model_output_invalid", logging.ERROR, model_version=model.version)
            raise ApiError(500, "MODEL_OUTPUT_INVALID", "Model çıktısı sözleşmeye uymuyor.")
        return PhotoAnalyzeResponse(
            request_id=request_id,
            schema_version=SCHEMA_VERSION,
            model_version=model.version,
            model_backend=model.backend,
            image=ImageInfo(width=width, height=height),
            **parsed.model_dump(),
        )

    if not key:
        return run(), False
    with idem.key_lock(scope, key):  # çift tık: ikinci istek birincinin bitmesini bekler
        entry = idem.get(scope, key)
        if entry:
            if entry.fingerprint != fingerprint:
                raise ApiError(409, "IDEMPOTENCY_KEY_REUSED", "Bu Idempotency-Key farklı bir istekle zaten kullanıldı.")
            return PhotoAnalyzeResponse.model_validate(entry.payload).model_copy(update={"request_id": request_id}), True
        result = run()
        idem.put(scope, key, fingerprint, result.model_dump(mode="json"))
        return result, False


@router.post(
    "/analyze",
    response_model=PhotoAnalyzeResponse,
    summary="Fotoğraf analizi (araç sayısı, yoğunluk, öneri)",
    responses=errors(409, 413, 415, 422, 500, 503),
)
async def analyze_photo(
    response: Response,
    file: UploadFile = File(..., description="JPEG veya PNG; en fazla 10 MB ve 20 MP. Uzantıya bakılmaz."),
    roi: str = Form(..., description=ROI_HELP),
    request_id: str = Depends(get_request_id),
    settings: Settings = Depends(get_settings),
    registry: ModelRegistry = Depends(get_registry),
    idem: IdempotencyStore = Depends(get_idem),
    session_id: str | None = Depends(optional_session),
    idempotency_key: str | None = Depends(get_idempotency_key),
):
    """Fotoğraf ve yol alanı (ROI) alınır, AI modeli çalıştırılır, sonuç JSON döner.

    * `status="ok"` + `vehicle_count=0`: yol gerçekten boş.
    * `status="uncertain"` + `vehicle_count=null`: model karar veremedi (bu bir sunucu hatası DEĞİLDİR, HTTP 200).
    * Fotoğraf yanıt hazırlandıktan sonra diskten silinir; EXIF ve dosya adı saklanmaz/loglanmaz.
    """
    started = time.perf_counter()
    model = registry.photo()
    roi_points = parse_roi(roi)
    workdir = Path(settings.temp_dir) / "photos" / uuid.uuid4().hex
    workdir.mkdir(parents=True, exist_ok=True)
    try:
        raw = workdir / "upload.bin"
        size, sha = await save_upload(file, raw, settings.max_photo_bytes)
        fingerprint = hashlib.sha256(f"{sha}|{canonical(roi_points)}".encode()).hexdigest()
        result, replayed = await run_in_threadpool(
            _process, model=model, settings=settings, idem=idem, scope=f"photo:{session_id or 'anon'}",
            key=idempotency_key, fingerprint=fingerprint, raw=raw, workdir=workdir,
            roi_points=roi_points, request_id=request_id,
        )
    finally:
        shutil.rmtree(workdir, ignore_errors=True)  # fotoğraf yanıt dönmeden silinir

    response.headers["X-Model-Backend"] = result.model_backend
    if replayed:
        response.headers["Idempotent-Replayed"] = "true"
    log_event(logger, "photo_analyzed", model_version=result.model_version, model_backend=result.model_backend, status=result.status,
              size_bytes=size, width=result.image.width, height=result.image.height,
              inference_ms=result.inference_ms, replayed=replayed,
              duration_ms=round((time.perf_counter() - started) * 1000, 1))
    return result
