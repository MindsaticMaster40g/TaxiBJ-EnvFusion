"""Uygulama fabrikası. Çalıştırma:  uvicorn app.main:app --reload"""
import shutil
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.ai.runtime import ModelRegistry
from app.config import Settings
from app.contracts import VideoModelOutput
from app.error_handlers import install_error_handlers
from app.logging_config import configure_logging
from app.middleware import RequestContextMiddleware
from app.routers import flow, health, photo, video
from app.services.idempotency import IdempotencyStore
from app.services.jobs import JobManager, start_sweeper
from app.services.samples import SampleStore

DESCRIPTION = """
Trafik analizi backend'i: fotoğraf analizi, arka plan video işleri ve SwinLSTM trafik tahmini.

**Ortak kurallar**
* Her yanıtta `request_id`, `schema_version` (ve varsa `model_version`) bulunur; `X-Request-ID` başlığı da döner.
* Hata formatı hep aynıdır: `{"request_id", "schema_version", "error": {"code", "message", "details"}}`.
* Değeri olmayan alanlar atlanmaz, `null` döner. Ölçülemeyen değer **0 değil null**'dır.
* Analiz yanıtlarında `model_backend` (`mock` | `real`) bulunur; `X-Model-Backend` başlığı da döner.
* Video job uçları `X-Session-Id` başlığı ister; bir oturum yalnızca kendi job'larını görür.
* Tekrarlanabilir POST'lar için `Idempotency-Key` başlığı gönderin.
"""


def create_app(settings: Settings | None = None, *, clock: Callable[[], float] = time.time) -> FastAPI:
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level)

    registry = ModelRegistry(settings)
    samples = SampleStore(settings)
    idem = IdempotencyStore(settings.idempotency_ttl_seconds, clock)
    jobs = JobManager(settings, registry, idem, output_validator=VideoModelOutput.model_validate, clock=clock)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        root = Path(settings.temp_dir)
        shutil.rmtree(root, ignore_errors=True)  # önceki çalıştırmadan kalan geçici dosyalar
        (root / "uploads").mkdir(parents=True, exist_ok=True)
        (root / "photos").mkdir(parents=True, exist_ok=True)
        registry.load()  # her özellik ayrı, BİR KEZ, açılışta yüklenir
        samples.load()
        stop_sweeper = start_sweeper(settings.cleanup_interval_seconds, jobs.sweep, idem.sweep)
        yield
        stop_sweeper()
        jobs.shutdown()

    app = FastAPI(
        title="Trafik Analizi API",
        version=__version__,
        description=DESCRIPTION,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.registry = registry
    app.state.samples = samples
    app.state.jobs = jobs
    app.state.idem = idem
    app.state.started_at = clock()

    install_error_handlers(app)
    app.include_router(health.router)
    for r in (photo.router, video.router, flow.router):
        app.include_router(r, prefix="/v1")

    # Sıra önemli: en son eklenen en dışta çalışır -> CORS, 413/500 yanıtlarına da başlık ekler.
    app.add_middleware(RequestContextMiddleware, settings=settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Session-Id", "X-Request-ID"],
        expose_headers=["X-Request-ID", "X-Model-Backend", "Location", "Idempotent-Replayed", "Retry-After"],
    )
    return app


app = create_app()
