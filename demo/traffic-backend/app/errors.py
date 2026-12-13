"""Ortak hata tipi ve hata yanıtı formatı (FastAPI'den bağımsız)."""
from typing import Any

from app import SCHEMA_VERSION


class ApiError(Exception):
    """Endpoint'lerden fırlatılan, standart hata yanıtına çevrilen hata."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers or {}


def error_body(request_id: str, code: str, message: str, details: Any = None) -> dict:
    """Tüm hata yanıtlarının tek formatı. `details` yoksa null döner (alan hep vardır)."""
    return {
        "request_id": request_id,
        "schema_version": SCHEMA_VERSION,
        "error": {"code": code, "message": message, "details": details},
    }
