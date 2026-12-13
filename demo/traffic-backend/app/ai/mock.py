"""Sahte (deterministik) modeller. AI paketleri gelene kadar tüm sistemin uçtan uca çalışmasını sağlar.

Aynı girdi her zaman aynı çıktıyı verir. Buradaki sayısal değerler (senaryo ön ayarları, hava etkisi,
tatil listesi, hava kategorisi adları) YER TUTUCUDUR; gerçekleri AI paketlerinden gelir.
"""
from __future__ import annotations

import hashlib
import math
import os
import random
import time
from datetime import datetime
from typing import Callable

from PIL import Image

from app.ai.base import (DATASET_TZ, FLOW_HORIZONS, FLOW_SPECS, SUMMARY_WINDOW_SECONDS, AnalysisCancelled, Point)
from app.validation.mp4 import probe_mp4
from app.validation.roi import point_in_polygon, polygon_area

DENSITY_ADVICE = {
    "empty": "ROAD_CLEAR",
    "low": "NORMAL_FLOW",
    "medium": "MODERATE_TRAFFIC",
    "high": "CONSIDER_ALTERNATE_ROUTE",
    "congested": "AVOID_AREA",
}

# TaxiBJ'nin 17 hava kategorisi — ADLAR TASLAK (gerçek liste AI paketinden gelecek).
WEATHER_CATEGORIES = [
    "Sunny", "Cloudy", "Overcast", "Rainy", "Sprinkle", "ModerateRain", "HeavyRain", "Rainstorm", "Thunderstorm",
    "FreezingRain", "Snowy", "LightSnow", "ModerateSnow", "HeavySnow", "Foggy", "Sandstorm", "Dusty",
]  # fmt: skip
# Senaryo -> sayısal hava ön ayarı: TASLAK (gerçek veri incelendikten sonra AI ekibi netleştirecek).
SCENARIO_PRESETS = {
    "clear": {"category": "Sunny", "temperature_c": 20.0, "wind_speed_ms": 2.0},
    "rain": {"category": "Rainy", "temperature_c": 14.0, "wind_speed_ms": 4.0},
    "snow": {"category": "Snowy", "temperature_c": -2.0, "wind_speed_ms": 3.0},
    "fog": {"category": "Foggy", "temperature_c": 8.0, "wind_speed_ms": 1.0},
}
MOCK_HOLIDAYS = {(1, 1), (5, 1), (10, 1)}  # (ay, gün) — yalnızca mock; gerçek: TaxiBJ tatil dosyası


def density_for_count(count: float) -> str:
    if count <= 0:
        return "empty"
    if count <= 3:
        return "low"
    if count <= 7:
        return "medium"
    if count <= 11:
        return "high"
    return "congested"


class MockPhotoModel:
    name = "mock"
    version = "mock-0.1.0"
    backend = "mock"

    def load(self) -> None:
        pass

    def analyze_photo(self, image_path: str, roi: list[Point]) -> dict:
        """Karanlık -> uncertain; tekdüze parlak -> gerçek sıfır araç; diğerleri sabit sayıda araç."""
        t0 = time.perf_counter()
        with Image.open(image_path) as im:
            data = im.convert("L").resize((64, 64)).tobytes()
        mean = sum(data) / len(data)
        std = math.sqrt(sum((p - mean) ** 2 for p in data) / len(data))

        if mean < 35:
            return self._out("uncertain", "low_light", None, [], None, None, None, t0)
        if std < 3:
            return self._out("ok", None, 0, [], 0.0, "empty", DENSITY_ADVICE["empty"], t0)

        rng = random.Random(int.from_bytes(hashlib.sha256(data).digest()[:8], "big"))
        xs, ys = [p[0] for p in roi], [p[1] for p in roi]
        count = 2 + rng.randrange(12)
        dets, area_sum = [], 0.0
        for _ in range(count * 20):
            if len(dets) >= count:
                break
            cx, cy = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
            if not point_in_polygon(cx, cy, roi):
                continue
            w, h = rng.uniform(0.04, 0.08), rng.uniform(0.04, 0.07)
            x, y = max(0.0, cx - w / 2), max(0.0, cy - h / 2)
            w, h = min(w, 1 - x), min(h, 1 - y)
            dets.append({"bbox": {"x": x, "y": y, "w": w, "h": h}, "confidence": round(rng.uniform(0.5, 0.99), 3), "label": "vehicle"})
            area_sum += w * h
        coverage = min(1.0, area_sum / max(polygon_area(roi), 1e-6))
        density = density_for_count(len(dets))
        return self._out("ok", None, len(dets), dets, round(coverage, 4), density, DENSITY_ADVICE[density], t0)

    @staticmethod
    def _out(status, reason, count, dets, coverage, density, advice, t0) -> dict:
        return {
            "status": status, "uncertain_reason": reason, "vehicle_count": count, "detections": dets,
            "coverage_ratio": coverage, "density_level": density, "advice_code": advice,
            "inference_ms": round((time.perf_counter() - t0) * 1000, 2),
        }  # fmt: skip


class MockVideoModel:
    """Videoyu 5 sn'lik pencerelere özetler. Belirsiz/geçersiz pencerelerde sayısal alanlar None'dır.

    Üst düzey toplamlar yalnızca geçerli (ok) pencerelerin kare düzeyindeki ölçümlerinden hesaplanır.
    Geçerli süre oranı < UNCERTAIN_BELOW ise sonuç "uncertain" olur (eşik TASLAK; AI ekibi belirler).
    """

    name = "mock"
    version = "mock-0.1.0"
    backend = "mock"
    UNCERTAIN_BELOW = 0.5

    def __init__(self, step_delay: float = 0.0, uncertain_windows=(), invalid_windows=()):
        self.step_delay = step_delay
        self.uncertain = {int(i) for i in uncertain_windows}
        self.invalid = {int(i) for i in invalid_windows}

    def load(self) -> None:
        pass

    def analyze_video(
        self,
        video_path: str,
        roi: list[Point],
        on_progress: Callable[[int], None],
        should_cancel: Callable[[], bool],
    ) -> dict:
        t0 = time.perf_counter()
        steps = max(1, int(probe_mp4(video_path).duration_seconds))
        rng = random.Random(os.path.getsize(video_path))
        base = rng.randint(2, 10)
        raw = []  # saniye başına ham sayım (kare düzeyi ölçümün yerine)
        for i in range(steps):
            if should_cancel():
                raise AnalysisCancelled()
            if self.step_delay:
                time.sleep(self.step_delay)
            raw.append(max(0, base + int(3 * math.sin(i / 3)) + rng.randint(-1, 1)))
            on_progress(int((i + 1) / steps * 100))

        timeline, ok_counts, ok_seconds = [], [], 0.0
        for w, start in enumerate(range(0, steps, SUMMARY_WINDOW_SECONDS)):
            chunk = raw[start : start + SUMMARY_WINDOW_SECONDS]
            point = {"t_seconds": float(start), "window_seconds": float(len(chunk)), "uncertain_reason": None,
                     "vehicle_count": None, "coverage_ratio": None, "density_level": None}  # fmt: skip
            if w in self.invalid:
                point.update(status="invalid", uncertain_reason="frame_decode_error")
            elif w in self.uncertain:
                point.update(status="uncertain", uncertain_reason="low_light")
            else:
                mean = sum(chunk) / len(chunk)
                point.update(status="ok", vehicle_count=int(round(mean)),
                             coverage_ratio=round(min(1.0, mean * 0.035), 4), density_level=density_for_count(int(round(mean))))  # fmt: skip
                ok_counts += chunk
                ok_seconds += len(chunk)
            timeline.append(point)

        valid_ratio = round(ok_seconds / steps, 4)
        out = {
            "valid_ratio": valid_ratio, "uncertain_seconds": float(steps - ok_seconds), "timeline": timeline,
            "frames_analyzed": steps * 5, "inference_ms": round((time.perf_counter() - t0) * 1000, 2),
        }  # fmt: skip
        if valid_ratio < self.UNCERTAIN_BELOW or not ok_counts:
            return {**out, "status": "uncertain", "uncertain_reason": "insufficient_valid_windows",
                    "vehicle_count_avg": None, "vehicle_count_max": None, "coverage_ratio": None,
                    "density_level": None, "advice_code": None}  # fmt: skip
        avg = sum(ok_counts) / len(ok_counts)
        density = density_for_count(round(avg))
        return {**out, "status": "ok", "uncertain_reason": None, "vehicle_count_avg": round(avg, 2),
                "vehicle_count_max": max(ok_counts), "coverage_ratio": round(min(1.0, avg * 0.035), 4),
                "density_level": density, "advice_code": DENSITY_ADVICE[density]}  # fmt: skip


def _weather_factor(w: dict) -> float:
    cat, f = w["category"], 1.0
    if "Snow" in cat:
        f *= 0.8
    elif any(k in cat for k in ("Rain", "Sprinkle", "Thunder")):
        f *= 0.88
    elif cat in ("Foggy", "Sandstorm", "Dusty"):
        f *= 0.92
    if w["temperature_c"] < -5 or w["temperature_c"] > 35:
        f *= 0.97
    if w["wind_speed_ms"] > 10:
        f *= 0.97
    return f


class MockFlowModel:
    """M1: yalnızca haritalar (bağlamı kullanmaz). M3: haritalar + hava + takvim (yer tutucu etkiler)."""

    backend = "mock"

    def __init__(self, model_id: str):
        spec = FLOW_SPECS[model_id]
        self.model_id = model_id
        self.name = spec["name"]
        self.requires_timestamps = spec["requires_timestamps"]
        self.uses_context = spec["uses_context"]
        self.version = f"{model_id}-mock-0.1.0"

    def load(self) -> None:
        pass

    def supported_scenarios(self) -> list[str]:
        return list(SCENARIO_PRESETS) if self.uses_context else []

    def weather_categories(self) -> list[str]:
        return list(WEATHER_CATEGORIES) if self.uses_context else []

    def forecast(self, history: list, timestamps: list[datetime] | None, context: dict | None) -> dict:
        factor, used = 1.0, None
        if self.uses_context:
            ref: datetime = context["reference_time"].astimezone(DATASET_TZ)  # yerel (Pekin) takvimi
            raw_wh = context["weather_history"]
            if context["mode"] == "scenario":
                # İlk üç geçmiş gözlem korunur; yalnızca 4. gözlemin meteorolojik değerleri senaryoyla değişir.
                preset = SCENARIO_PRESETS[context["scenario"]]
                resolved_wh = [dict(w) for w in raw_wh[:3]] + [
                    {
                        "timestamp": raw_wh[3]["timestamp"],
                        "category": preset["category"],
                        "temperature_c": float(preset["temperature_c"]),
                        "wind_speed_ms": float(preset["wind_speed_ms"]),
                    }
                ]
            else:
                resolved_wh = [dict(w) for w in raw_wh]
            weights = (0.1, 0.2, 0.3, 0.4)
            weather_factor = sum(wt * _weather_factor(obs) for wt, obs in zip(weights, resolved_wh))
            holiday = (ref.month, ref.day) in MOCK_HOLIDAYS
            factor = weather_factor * (0.93 if ref.weekday() >= 5 or holiday else 1.0)
            used = {"weather_history": resolved_wh, "is_holiday": holiday}
        last, n = history[-1], len(history)
        mean = [[[sum(m[c][i][j] for m in history) / n for j in range(len(last[c][i]))]
                 for i in range(len(last[c]))] for c in range(len(last))]  # fmt: skip
        maps = []
        for k in range(1, 5):
            a, scale = 0.7**k, 1 - (1 - factor) * k / 4
            maps.append([[[(a * last[c][i][j] + (1 - a) * mean[c][i][j]) * scale for j in range(len(last[c][i]))]
                          for i in range(len(last[c]))] for c in range(len(last))])  # fmt: skip
        return {"horizons_minutes": list(FLOW_HORIZONS), "maps": maps, "context_used": used}
