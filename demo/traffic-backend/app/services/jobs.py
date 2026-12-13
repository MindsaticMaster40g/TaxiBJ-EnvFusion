"""Video job yönetimi: kuyruk, arka plan işleyici, iptal, süre dolumu, dosya temizliği.

Durum bellek içidir (tek süreç). Çoklu worker/instance için Redis + Celery/RQ gerekir (README).
"""
from __future__ import annotations

import logging
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable

from app.ai.base import AnalysisCancelled, ModelUnavailableError, Point
from app.ai.runtime import ModelRegistry
from app.config import Settings
from app.errors import ApiError
from app.logging_config import log_event
from app.services.idempotency import IdempotencyStore

logger = logging.getLogger("traffic.jobs")

TOMBSTONE_SECONDS = 3600  # süresi dolan job kaydı 410 verebilmek için bu kadar daha tutulur


class JobState(str, Enum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    canceled = "canceled"


TERMINAL = {JobState.succeeded, JobState.failed, JobState.canceled}


@dataclass
class Job:
    job_id: str
    session_id: str
    request_id: str
    model_version: str
    model_backend: str
    workdir: Path
    video_path: Path
    roi: list[Point]  # bu job'a ait ROI; fotoğraf ROI'lerinden ayrı saklanır
    video_meta: Any
    size_bytes: int
    created_at: float
    status: JobState = JobState.queued
    progress: int = 0
    started_at: float | None = None
    finished_at: float | None = None
    expires_at: float | None = None
    result: Any = None
    error: dict | None = None
    expired: bool = False
    cancel_event: threading.Event = field(default_factory=threading.Event)


class JobManager:
    def __init__(
        self,
        settings: Settings,
        registry: ModelRegistry,
        idem: IdempotencyStore,
        output_validator: Callable[[dict], Any],
        clock: Callable[[], float] = time.time,
    ):
        self._settings = settings
        self._registry = registry
        self._idem = idem
        self._validate = output_validator
        self._clock = clock
        self._jobs: dict[str, Job] = {}
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=settings.job_workers, thread_name_prefix="video-worker")

    # ---- dış API ----------------------------------------------------------
    def submit(
        self,
        *,
        session_id: str,
        request_id: str,
        workdir: Path,
        video_path: Path,
        roi: list[Point],
        video_meta: Any,
        size_bytes: int,
        idem_key: str | None,
        fingerprint: str,
    ) -> tuple[Job, bool]:
        """(job, replayed) döner. replayed=True ise çağıran yeni workdir'i silmelidir."""
        model = self._registry.video()
        if self.active_count() >= self._settings.max_active_jobs:
            raise ApiError(429, "QUEUE_FULL", "Analiz kuyruğu dolu, lütfen biraz sonra tekrar deneyin.", headers={"Retry-After": "10"})
        scope = f"video:{session_id}"
        with (self._idem.key_lock(scope, idem_key) if idem_key else nullcontext()):
            if idem_key:
                entry = self._idem.get(scope, idem_key)
                if entry:
                    if entry.fingerprint != fingerprint:
                        raise ApiError(409, "IDEMPOTENCY_KEY_REUSED", "Bu Idempotency-Key farklı bir istekle zaten kullanıldı.")
                    existing = self._jobs.get(entry.payload)
                    if existing and not existing.expired:
                        return existing, True
            job = Job(
                job_id=uuid.uuid4().hex,
                session_id=session_id,
                request_id=request_id,
                model_version=model.version,
                model_backend=model.backend,
                workdir=workdir,
                video_path=video_path,
                roi=roi,
                video_meta=video_meta,
                size_bytes=size_bytes,
                created_at=self._clock(),
            )
            with self._lock:
                self._jobs[job.job_id] = job
            if idem_key:
                self._idem.put(scope, idem_key, fingerprint, job.job_id)
            self._executor.submit(self._run, job.job_id)
        log_event(logger, "job_queued", job_id=job.job_id, model_version=job.model_version, model_backend=job.model_backend, size_bytes=size_bytes,
                  duration_seconds=round(video_meta.duration_seconds, 2), status="queued")
        return job, False

    def get(self, job_id: str, session_id: str) -> Job:
        with self._lock:
            return self._owned(job_id, session_id)

    def cancel(self, job_id: str, session_id: str) -> Job:
        """Aktif job'ı iptal eder; bitmiş job'ın kaydını/sonucunu siler."""
        with self._lock:
            job = self._owned(job_id, session_id)
            if job.status in (JobState.queued, JobState.running):
                was_queued = job.status is JobState.queued
                job.cancel_event.set()
                self._set_terminal(job, JobState.canceled)
                if was_queued:
                    self._cleanup_files(job)  # çalışıyorsa işleyici kendi temizler
                log_event(logger, "job_canceled", job_id=job.job_id, status="canceled")
            else:
                job.result = None
                self._jobs.pop(job_id, None)
                log_event(logger, "job_deleted", job_id=job.job_id, status=job.status.value)
            return job

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for j in self._jobs.values() if j.status in (JobState.queued, JobState.running))

    def sweep(self) -> None:
        """Süresi dolan sonuçları siler (periyodik + get() sırasında tembel)."""
        now = self._clock()
        with self._lock:
            for job in list(self._jobs.values()):
                if job.expires_at is None:
                    continue
                self._expire_if_due(job, now)
                if now >= job.expires_at + TOMBSTONE_SECONDS:
                    del self._jobs[job.job_id]

    def shutdown(self) -> None:
        with self._lock:
            for job in self._jobs.values():
                job.cancel_event.set()
        self._executor.shutdown(wait=False, cancel_futures=True)

    # ---- iç --------------------------------------------------------------
    def _owned(self, job_id: str, session_id: str) -> Job:
        job = self._jobs.get(job_id)
        # Başka oturumun job'ı "yok" gibi davranır: id sızdırılmaz.
        if job is None or job.session_id != session_id:
            raise ApiError(404, "JOB_NOT_FOUND", "Job bulunamadı.")
        self._expire_if_due(job, self._clock())
        if job.expired:
            raise ApiError(410, "JOB_EXPIRED", "Job sonucunun saklama süresi doldu.")
        return job

    def _expire_if_due(self, job: Job, now: float) -> None:
        if job.expires_at is not None and now >= job.expires_at and not job.expired:
            job.expired, job.result, job.error = True, None, None
            log_event(logger, "job_expired", job_id=job.job_id, status=job.status.value)

    def _set_terminal(self, job: Job, state: JobState, *, result: Any = None, error: dict | None = None) -> None:
        now = self._clock()
        job.status, job.result, job.error = state, result, error
        job.finished_at = now
        job.expires_at = now + self._settings.job_result_ttl_seconds
        if state is JobState.succeeded:
            job.progress = 100

    @staticmethod
    def _cleanup_files(job: Job) -> None:
        shutil.rmtree(job.workdir, ignore_errors=True)

    def _set_progress(self, job: Job, pct: int) -> None:
        with self._lock:
            if job.status is JobState.running:
                job.progress = max(job.progress, min(99, int(pct)))

    def _finish(self, job: Job, state: JobState, **kw) -> None:
        with self._lock:
            if job.status is JobState.canceled:  # kullanıcı zaten iptal etti
                return
            self._set_terminal(job, state, **kw)

    def _run(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            if job.status is not JobState.queued:  # kuyruktayken iptal edildi
                self._cleanup_files(job)
                return
            job.status, job.started_at = JobState.running, self._clock()
        log_event(logger, "job_running", job_id=job.job_id, status="running")
        t0 = time.perf_counter()
        try:
            model = self._registry.video()
            raw = model.analyze_video(
                str(job.video_path), job.roi, lambda p: self._set_progress(job, p), job.cancel_event.is_set
            )
        except AnalysisCancelled:
            self._finish(job, JobState.canceled)
        except (ModelUnavailableError, ApiError):
            self._finish(job, JobState.failed, error={"code": "MODEL_UNAVAILABLE", "message": "AI modeli kullanılamıyor."})
        except Exception:  # noqa: BLE001
            logger.error("job_model_error", exc_info=True, extra={"fields": {"job_id": job.job_id}})
            self._finish(job, JobState.failed, error={"code": "MODEL_ERROR", "message": "Analiz sırasında beklenmeyen bir hata oluştu."})
        else:
            try:
                result = self._validate(raw)
            except Exception as exc:  # noqa: BLE001 - pydantic.ValidationError dahil
                log_event(logger, "model_output_invalid", logging.ERROR, job_id=job.job_id, reason=type(exc).__name__)
                self._finish(job, JobState.failed, error={"code": "MODEL_OUTPUT_INVALID", "message": "Model çıktısı sözleşmeye uymuyor."})
            else:
                self._finish(job, JobState.succeeded, result=result)
        finally:
            self._cleanup_files(job)  # ham video analiz bitince / hata / iptalde silinir
            log_event(logger, "job_finished", job_id=job.job_id, status=job.status.value,
                      duration_ms=round((time.perf_counter() - t0) * 1000, 1), model_version=job.model_version,
                      size_bytes=job.size_bytes)


def start_sweeper(interval: float, *tasks: Callable[[], None]) -> Callable[[], None]:
    """Periyodik temizlik iş parçacığı başlatır; durdurma fonksiyonu döner."""
    stop = threading.Event()

    def loop() -> None:
        while not stop.wait(interval):
            for task in tasks:
                try:
                    task()
                except Exception:  # noqa: BLE001
                    logger.error("sweeper_error", exc_info=True)

    threading.Thread(target=loop, name="sweeper", daemon=True).start()
    return stop.set
