"""Doğrulanmış TaxiBJ örnek kesitleri (dosyadan). `sample_id` kullanıldığında geçmiş haritalar, gerçek hedefler
ve dört gözlemli hava geçmişi İSTEMCİDEN DEĞİL buradan gelir.

Örnek dosya biçimi (data/taxibj_samples/<id>.json):
    {"id", "title", "source", "history": [{"timestamp", "channels"} x4],
     "actual": [{"timestamp", "channels"} x4] | null,
     "context": {"weather_history": [{"timestamp", "category", "temperature_c", "wind_speed_ms"} x4]} | null}
`manifest.json` varsa içindeki sha256 değerleri zorunlu tutulur; uyuşmayan örnek yüklenmez.
Bozuk örnekler veya bozuk manifest uygulama başlangıcını durdurmaz.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from datetime import datetime, timedelta
from pathlib import Path

from app.config import Settings
from app.errors import ApiError
from app.logging_config import log_event
from app.services.flow import TEMP_RANGE, WIND_RANGE, check_maps

logger = logging.getLogger("traffic.samples")
ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
STEP = timedelta(minutes=30)


class SampleStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._samples: dict[str, dict] = {}

    def load(self) -> None:
        root = Path(self.settings.samples_dir)
        self._samples = {}
        if not root.is_dir():
            log_event(logger, "samples_dir_missing", logging.WARNING)
            return
        manifest = None
        manifest_path = root / "manifest.json"
        if manifest_path.is_file():
            try:
                parsed_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                files_map = parsed_manifest.get("files") if isinstance(parsed_manifest, dict) else None
                if not isinstance(files_map, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in files_map.items()):
                    raise ValueError("manifest.json 'files' sözlüğü geçersiz")
                manifest = files_map
            except Exception as exc:  # noqa: BLE001 - bozuk manifest uygulama başlangıcını durdurmaz
                log_event(logger, "manifest_invalid", logging.ERROR, reason=str(exc)[:120])
                return
        for f in sorted(root.glob("*.json")):
            if f.name == "manifest.json":
                continue
            try:
                raw = f.read_bytes()
                if manifest is not None and manifest.get(f.name) != hashlib.sha256(raw).hexdigest():
                    raise ValueError("manifest sha256 uyuşmuyor veya dosya manifestte yok")
                sample = self._parse(json.loads(raw), f.stem)
            except Exception as exc:  # noqa: BLE001 - bozuk örnek servisi düşürmez, yalnızca atlanır
                log_event(logger, "sample_rejected", logging.ERROR, sample=f.stem, reason=str(exc)[:120])
                continue
            self._samples[sample["id"]] = sample
        log_event(logger, "samples_loaded", count=len(self._samples))

    def _parse(self, d: dict, stem: str) -> dict:
        s = self.settings
        if not isinstance(d, dict) or d.get("id") != stem or not ID_RE.match(stem):
            raise ValueError("id dosya adıyla eşleşmiyor")
        hist, actual = d["history"], d.get("actual")
        h_maps, h_times = [m["channels"] for m in hist], [datetime.fromisoformat(m["timestamp"]) for m in hist]
        check_maps(h_maps, count=4, channels=s.flow_channels, size=s.flow_grid_size, label="history")
        if any(t.tzinfo is None or t.utcoffset() is None for t in h_times) or any(b - a != STEP for a, b in zip(h_times, h_times[1:])):
            raise ValueError("history zaman damgaları offset'li ve 30 dk aralıklı olmalı")
        a_maps = a_times = None
        if actual is not None:
            a_maps, a_times = [m["channels"] for m in actual], [datetime.fromisoformat(m["timestamp"]) for m in actual]
            check_maps(a_maps, count=4, channels=s.flow_channels, size=s.flow_grid_size, label="actual")
            if any(t.tzinfo is None or t.utcoffset() is None for t in a_times) or a_times != [h_times[-1] + STEP * k for k in range(1, 5)]:
                raise ValueError("actual zaman damgaları +30..+120 dk olmalı")

        weather_history = None
        raw_ctx = d.get("context")
        if raw_ctx is not None:
            if not isinstance(raw_ctx, dict) or not isinstance(raw_ctx.get("weather_history"), list) or len(raw_ctx["weather_history"]) != 4:
                raise ValueError("context.weather_history dört gözlem içermeli")
            parsed_wh = []
            for i, item in enumerate(raw_ctx["weather_history"]):
                if not isinstance(item, dict):
                    raise ValueError("weather_history öğesi nesne olmalı")
                wt = datetime.fromisoformat(item["timestamp"])
                if wt.tzinfo is None or wt.utcoffset() is None or wt != h_times[i]:
                    raise ValueError("weather_history zaman damgaları history ile birebir eşleşmeli")
                cat, temp, wind = item["category"], item["temperature_c"], item["wind_speed_ms"]
                if not isinstance(cat, str) or not cat:
                    raise ValueError("weather_history category geçersiz")
                for v, (lo, hi) in ((temp, TEMP_RANGE), (wind, WIND_RANGE)):
                    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or not lo <= v <= hi:
                        raise ValueError("weather_history sayısal değeri geçersiz")
                parsed_wh.append({"timestamp": wt, "category": cat, "temperature_c": float(temp), "wind_speed_ms": float(wind)})
            weather_history = parsed_wh

        return {
            "id": stem, "title": d.get("title", stem), "source": d.get("source", "unknown"),
            "reference_time": h_times[-1], "history_maps": h_maps, "history_times": h_times,
            "actual_maps": a_maps, "actual_times": a_times, "weather_history": weather_history,
        }  # fmt: skip

    def list(self) -> list[dict]:
        return [
            {"id": x["id"], "title": x["title"], "source": x["source"], "reference_time": x["reference_time"],
             "has_actual": x["actual_maps"] is not None, "has_context": x["weather_history"] is not None}
            for x in self._samples.values()
        ]  # fmt: skip

    def get(self, sample_id: str) -> dict:
        sample = self._samples.get(sample_id)
        if sample is None:
            raise ApiError(404, "SAMPLE_NOT_FOUND", "Örnek bulunamadı.", details={"available": sorted(self._samples)})
        return sample
