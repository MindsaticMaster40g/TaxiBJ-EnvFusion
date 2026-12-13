"""Özellik bazlı model kayıt defteri: her özellik AYRI yüklenir, biri düşünce diğerleri etkilenmez.

Slotlar: photo · video · forecast_m1 · forecast_m3. Her biri MODEL_BACKEND_<SLOT> ile mock | real | off seçilir.
Modeller açılışta BİR KEZ yüklenir; her istekte yeniden yüklenmez.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.ai.base import FLOW_SPECS, ModelUnavailableError
from app.config import Settings
from app.errors import ApiError
from app.logging_config import log_event

logger = logging.getLogger("traffic.model")

SLOTS = ("photo", "video", "forecast_m1", "forecast_m3")


def build_model(slot: str, backend: str, s: Settings) -> Any:
    if backend == "mock":
        from app.ai import mock

        if slot == "photo":
            return mock.MockPhotoModel()
        if slot == "video":
            return mock.MockVideoModel(s.mock_step_delay, s.mock_video_uncertain_windows, s.mock_video_invalid_windows)
        return mock.MockFlowModel(slot.removeprefix("forecast_"))
    if backend == "real":
        from app.ai import real

        if slot == "photo":
            return real.PackagedPhotoModel(s.model_package_vision, s.model_weights_dir)
        if slot == "video":
            return real.PackagedVideoModel(s.model_package_vision, s.model_weights_dir)
        return real.PackagedFlowModel(slot.removeprefix("forecast_"), s.model_package_flow, s.model_weights_dir)
    raise ValueError(f"Geçersiz backend {backend!r} (mock | real | off)")


@dataclass
class Slot:
    key: str
    configured: str  # mock | real | off
    model: Any = None
    ready: bool = False
    error: str | None = None  # "disabled" | kısa yükleme hatası

    @property
    def feature(self) -> str:
        return self.key.split("_")[0]

    @property
    def backend(self) -> str:
        return self.model.backend if self.model is not None else self.configured

    @property
    def version(self) -> str | None:
        return self.model.version if self.ready else None


class ModelRegistry:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.slots = {k: Slot(k, settings.backend_for(k)) for k in SLOTS}

    def load(self) -> None:
        for slot in self.slots.values():
            if slot.configured == "off":
                slot.error = "disabled"
                continue
            try:
                model = build_model(slot.key, slot.configured, self.settings)
                model.load()
            except (ModelUnavailableError, ValueError) as exc:
                slot.error = str(exc)
            except Exception as exc:  # noqa: BLE001
                slot.error = type(exc).__name__
            else:
                slot.model, slot.ready, slot.error = model, True, None
                log_event(logger, "model_loaded", feature=slot.key, backend=slot.backend, model_version=model.version)
                continue
            log_event(logger, "model_load_failed", logging.ERROR, feature=slot.key, backend=slot.configured, reason=slot.error)

    # ---- istek zamanı erişimi ------------------------------------------------
    def _require(self, key: str):
        slot = self.slots[key]
        if not slot.ready:
            raise ApiError(
                503, "MODEL_UNAVAILABLE", "Bu özellik için AI modeli şu an kullanılamıyor.",
                details={"feature": slot.feature, "model": key.split("_", 1)[1] if "_" in key else None,
                         "reason": "disabled" if slot.configured == "off" else "load_failed"},
            )  # fmt: skip
        return slot.model

    def photo(self):
        return self._require("photo")

    def video(self):
        return self._require("video")

    def flow(self, model_id: str):
        if model_id not in FLOW_SPECS:
            raise ApiError(422, "UNKNOWN_MODEL", "Bilinmeyen tahmin modeli.", details={"supported": list(FLOW_SPECS)})
        return self._require(f"forecast_{model_id}")

    # ---- bilgi ---------------------------------------------------------------
    def flow_catalog(self) -> list[dict]:
        out = []
        for mid, spec in FLOW_SPECS.items():
            slot = self.slots[f"forecast_{mid}"]
            m = slot.model if slot.ready else None
            out.append({
                "id": mid, "name": spec["name"], "ready": slot.ready, "backend": slot.backend,
                "model_version": slot.version, "error": slot.error,
                "requires": {"history_maps": 4, "timestamps": spec["requires_timestamps"], "context": spec["uses_context"]},
                "supports": {"scenarios": m.supported_scenarios() if m else [],
                             "weather_categories": m.weather_categories() if m else [], "actual": True},
            })  # fmt: skip
        return out

    def health(self) -> dict:
        def one(slot: Slot) -> dict:
            return {"ready": slot.ready, "backend": slot.backend, "model_version": slot.version, "error": slot.error}

        enabled = [s for s in self.slots.values() if s.configured != "off"]
        forecast = {k.removeprefix("forecast_"): one(s) for k, s in self.slots.items() if s.feature == "forecast"}
        all_ready = bool(enabled) and all(s.ready for s in enabled)
        backends = {s.backend for s in enabled if s.ready}
        # v1.0 uyumlu tekil "model" alanı: karışık durumda "mock" (temkinli etiket); ayrıntı için features kullanın.
        legacy_backend = "mock" if "mock" in backends else ("real" if backends else "off")
        return {
            "status": "ok" if all_ready else "degraded",
            "model": {"backend": legacy_backend, "ready": all_ready,
                      "model_version": self.slots["photo"].version, "error": None if all_ready else "bazı özellikler hazır değil"},
            "features": {
                "photo": one(self.slots["photo"]),
                "video": one(self.slots["video"]),
                "forecast": {"ready": any(m["ready"] for m in forecast.values()), "models": forecast},
            },
        }  # fmt: skip
