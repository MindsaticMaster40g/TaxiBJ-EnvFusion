"""Gerçek AI paketleri için adaptörler.

!!! TASLAK — AI ekibiyle doğrulanacak !!!
Aşağıdaki çağrı imzaları varsayımdır (paket adları, fonksiyon adları, thread-safety). Paketler farklıysa
YALNIZCA bu dosya değişir; backend'in geri kalanı `app/ai/base.py` arayüzlerine bağlıdır.

Beklenen yüzey (vision paketi: foto + video):
    <vision>.load(weights_dir) -> handle
    <vision>.analyze_photo(handle, image_path, roi_points) -> dict      (PhotoModelOutput alanları)
    <vision>.analyze_video(handle, video_path, roi_points, progress_cb, cancel_check) -> dict  (VideoModelOutput)
    <vision>.__version__
Beklenen yüzey (flow paketi: M1 / M3, paket adı: traffic_model):
    <flow>.load_flow(model_id, weights_dir) -> handle     # handle.version: "m1-1.0.0" / "m3-film-1.0.0" benzeri
    <flow>.forecast_flow(handle, history, timestamps, context) -> {"horizons_minutes", "maps", "context_used"}
        # history ve maps: batch boyutu olmadan [4][2][32][32] HAM akış ölçeğinde
        # context (M3): {"mode": "observed"|"scenario", "reference_time": datetime,
        #                "weather_history": [4 gözlem], "scenario": str | None}
        # context_used (M3): {"weather_history": [4 çözümlenmiş gözlem], "is_holiday": bool}
    <flow>.FLOW_SCENARIOS[model_id] -> list[str]          # M1 için boş
    <flow>.WEATHER_CATEGORIES -> list[str]                 # TaxiBJ'nin 17 kategorisi
Sözleşme kuralları: ROI/bbox normalize (0-1) ve dönüş meta verisi uygulanmış görüntüye göre; haritalar HAM akış
ölçeğinde girer/çıkar (normalizasyon/ters normalizasyon pakette); takvim, tatil, trafik farkı ve risk hesabı
AI paketinde yapılır.
"""
from __future__ import annotations

import importlib
from datetime import datetime
from pathlib import Path
from typing import Callable

from app.ai.base import FLOW_SPECS, ModelUnavailableError, Point


def _import(package: str):
    try:
        return importlib.import_module(package)
    except ImportError as exc:
        raise ModelUnavailableError(f"{package} paketi kurulu değil (pip install ./{package}-<sürüm>.whl)") from exc


def _safe_load(fn, *args):
    try:
        return fn(*args)
    except ModelUnavailableError:
        raise
    except Exception as exc:  # noqa: BLE001 - paket hatası ne olursa 503'e çevrilir
        raise ModelUnavailableError(f"Model ağırlıkları yüklenemedi: {type(exc).__name__}") from exc


class _VisionBase:
    backend = "real"
    name = "traffic_model"

    def __init__(self, package: str, weights_dir: str):
        self.package, self.weights_dir = package, weights_dir
        self.version = "unknown"
        self._pkg = self._handle = None

    def load(self) -> None:
        pkg = _import(self.package)
        self._handle = _safe_load(pkg.load, self.weights_dir)
        self._pkg = pkg
        self.version = str(getattr(pkg, "__version__", "unknown"))


class PackagedPhotoModel(_VisionBase):
    def analyze_photo(self, image_path: str, roi: list[Point]) -> dict:
        return self._pkg.analyze_photo(self._handle, image_path, roi)


class PackagedVideoModel(_VisionBase):
    def analyze_video(self, video_path: str, roi: list[Point], on_progress: Callable[[int], None],
                      should_cancel: Callable[[], bool]) -> dict:
        return self._pkg.analyze_video(self._handle, video_path, roi, on_progress, should_cancel)


class PackagedFlowModel:
    backend = "real"

    def __init__(self, model_id: str, package: str, weights_dir: str):
        spec = FLOW_SPECS[model_id]
        self.model_id, self.name = model_id, spec["name"]
        self.requires_timestamps, self.uses_context = spec["requires_timestamps"], spec["uses_context"]
        self.package, self.weights_dir = package, str(Path(weights_dir) / model_id)
        self.version = "unknown"
        self._pkg = self._handle = None

    def load(self) -> None:
        pkg = _import(self.package)
        self._handle = _safe_load(pkg.load_flow, self.model_id, self.weights_dir)
        self._pkg = pkg
        self.version = str(getattr(self._handle, "version", None) or f"{self.model_id}-{getattr(pkg, '__version__', 'unknown')}")

    def supported_scenarios(self) -> list[str]:
        return list(getattr(self._pkg, "FLOW_SCENARIOS", {}).get(self.model_id, [])) if self.uses_context else []

    def weather_categories(self) -> list[str]:
        return list(getattr(self._pkg, "WEATHER_CATEGORIES", [])) if self.uses_context else []

    def forecast(self, history: list, timestamps: list[datetime] | None, context: dict | None) -> dict:
        return self._pkg.forecast_flow(self._handle, history, timestamps, context)
