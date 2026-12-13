import re

from fastapi import Header, Request

from app.ai.runtime import ModelRegistry
from app.config import Settings
from app.errors import ApiError
from app.services.idempotency import IdempotencyStore
from app.services.jobs import JobManager
from app.services.samples import SampleStore

SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_registry(request: Request) -> ModelRegistry:
    return request.app.state.registry


def get_samples(request: Request) -> SampleStore:
    return request.app.state.samples


def get_jobs(request: Request) -> JobManager:
    return request.app.state.jobs


def get_idem(request: Request) -> IdempotencyStore:
    return request.app.state.idem


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def optional_session(x_session_id: str | None = Header(default=None, alias="X-Session-Id")) -> str | None:
    if x_session_id is None:
        return None
    if not SESSION_RE.match(x_session_id):
        raise ApiError(400, "INVALID_SESSION", "X-Session-Id 8-128 karakter (harf, rakam, _ veya -) olmalı.")
    return x_session_id


def require_session(x_session_id: str | None = Header(default=None, alias="X-Session-Id")) -> str:
    if x_session_id is None:
        raise ApiError(400, "SESSION_REQUIRED", "X-Session-Id başlığı zorunlu (frontend bir kez üretip saklar).")
    return optional_session(x_session_id)  # type: ignore[return-value]


def get_idempotency_key(
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> str | None:
    if idempotency_key is not None and not KEY_RE.match(idempotency_key):
        raise ApiError(422, "INVALID_IDEMPOTENCY_KEY", "Idempotency-Key 1-128 karakter (harf, rakam, _ . : -) olmalı.")
    return idempotency_key
