"""request_id üretimi, istek boyutu koruması ve erişim logu (saf ASGI)."""
import logging
import re
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import Settings
from app.context import request_id_var
from app.errors import error_body
from app.logging_config import log_event

logger = logging.getLogger("traffic.http")
RID_RE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings):
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        incoming = headers.get("x-request-id")
        rid = incoming if incoming and RID_RE.match(incoming) else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = rid
        token = request_id_var.set(rid)
        started = time.perf_counter()
        state = {"status": 500, "started": False}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                state["status"], state["started"] = message["status"], True
                MutableHeaders(scope=message).append("X-Request-ID", rid)
            await send(message)

        try:
            limit = self.settings.max_body_bytes(scope["path"])
            length = headers.get("content-length")
            if scope["method"] in ("POST", "PUT", "PATCH") and length and length.isdigit() and int(length) > limit:
                resp = JSONResponse(
                    error_body(rid, "FILE_TOO_LARGE", "İstek gövdesi izin verilen boyutu aşıyor.", {"max_bytes": limit}),
                    status_code=413,
                )
                await resp(scope, receive, send_wrapper)
            else:
                await self.app(scope, receive, send_wrapper)
        except Exception:  # noqa: BLE001 - beklenmeyen hata: ayrıntı loga, istemciye genel mesaj
            logger.error("unhandled_error", exc_info=True)
            if state["started"]:
                raise
            resp = JSONResponse(
                error_body(rid, "INTERNAL_ERROR", "Beklenmeyen bir sunucu hatası oluştu."), status_code=500
            )
            await resp(scope, receive, send_wrapper)
        finally:
            log_event(
                logger, "http_request",
                method=scope["method"], endpoint=scope["path"], status=state["status"],
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )
            request_id_var.reset(token)
