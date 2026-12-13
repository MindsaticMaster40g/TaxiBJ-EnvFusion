"""JSON loglama. Ham görüntü, EXIF ve kullanıcı dosya adları ASLA loglanmaz."""
from __future__ import annotations

import json
import logging
import sys
import time

from app.context import request_id_var

# Bu anahtarlar log alanlarına yanlışlıkla girse bile süzülür.
FORBIDDEN_FIELDS = {"filename", "file_name", "original_filename", "exif", "path", "file_path"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ts = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created))
        payload = {
            "ts": f"{ts}.{int(record.msecs):03d}Z",
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        fields = getattr(record, "fields", None)
        if fields:
            payload.update({k: v for k, v in fields.items() if k not in FORBIDDEN_FIELDS})
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    logger = logging.getLogger("traffic")
    logger.setLevel(level.upper())
    if not any(getattr(h, "_traffic", False) for h in logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        handler._traffic = True  # type: ignore[attr-defined]
        logger.addHandler(handler)


def log_event(logger: logging.Logger, event: str, level: int = logging.INFO, **fields) -> None:
    logger.log(level, event, extra={"fields": fields})
