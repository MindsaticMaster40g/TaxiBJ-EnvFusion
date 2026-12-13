"""AI modelleri için sözleşmeler. Backend yalnızca bu arayüzleri bilir; gerçek paketler `real.py`'de bağlanır.

Üç ayrı özellik, üç ayrı arayüz (bağımsız yüklenir, bağımsız hazır olur):
    PhotoModel   - fotoğraf analizi
    VideoModel   - video analizi (5 sn'lik özetler)
    FlowModel    - trafik tahmini; M1 (yalnızca haritalar) ve M3 EnvFusion (haritalar + meteoroloji + takvim)

Tüm metodlar düz Python tipleri alır/döner. Dönen sözlükler `app/contracts.py` / `app/services/flow.py`
içinde doğrulanır. Gerçek paket imzaları AI geliştirmesi sırasında kesinleşir (TASLAK).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable, Protocol

Point = tuple[float, float]

# TaxiBJ yerel saati (Pekin, UTC+8): takvim özellikleri (hafta günü/hafta sonu/tatil) bu saate göre türetilir (TASLAK: AI doğrular).
DATASET_TZ = timezone(timedelta(hours=8))
SUMMARY_WINDOW_SECONDS = 5  # video zaman çizelgesi özet penceresi
FLOW_HORIZONS = [30, 60, 90, 120]  # dakika

# Modellerin yüklenmesine gerek kalmadan bilinen sabit yetenekler (/v1/flow/models için).
FLOW_SPECS = {
    "m1": {"name": "M1 — yalnızca trafik haritaları", "requires_timestamps": False, "uses_context": False},
    "m3": {"name": "M3 EnvFusion", "requires_timestamps": True, "uses_context": True},
}


class AnalysisCancelled(Exception):
    """Kullanıcı job'ı iptal etti; analiz yarıda bırakıldı."""


class ModelUnavailableError(Exception):
    """Model yüklenemedi / hazır değil (HTTP 503)."""


class UnsupportedScenarioError(ValueError):
    """Model bu hava senaryosunu desteklemiyor (HTTP 422)."""


class InvalidContextError(ValueError):
    """Model bağlam girdisini (hava/takvim) kabul etmedi (HTTP 422)."""


class PhotoModel(Protocol):
    name: str
    version: str
    backend: str  # "mock" | "real"

    def load(self) -> None: ...

    def analyze_photo(self, image_path: str, roi: list[Point]) -> dict:
        """EXIF yönü uygulanmış JPEG yolu + normalize ROI -> PhotoModelOutput sözlüğü."""


class VideoModel(Protocol):
    name: str
    version: str
    backend: str

    def load(self) -> None: ...

    def analyze_video(
        self,
        video_path: str,
        roi: list[Point],
        on_progress: Callable[[int], None],
        should_cancel: Callable[[], bool],
    ) -> dict:
        """-> VideoModelOutput sözlüğü. ROI, dönüş meta verisi uygulanmış kareye göre normalize.
        İptalde AnalysisCancelled fırlatmalı."""


class FlowModel(Protocol):
    model_id: str  # "m1" | "m3"
    name: str
    version: str
    backend: str
    requires_timestamps: bool
    uses_context: bool

    def load(self) -> None: ...

    def supported_scenarios(self) -> list[str]: ...

    def weather_categories(self) -> list[str]: ...

    def forecast(self, history: list, timestamps: list[datetime] | None, context: dict | None) -> dict:
        """history: [4][C][H][W] HAM akış ölçeğinde (normalizasyon/ters normalizasyon pakette yapılır).

        context (yalnızca uses_context=True modellerde; AI tarafında gerçek bağlam boyutu [B, 4, 26]):
            {"mode": "observed"|"scenario", "reference_time": datetime,
             "weather_history": [{"timestamp": datetime, "category": str, "temperature_c": float, "wind_speed_ms": float}] * 4,
             "scenario": str | None}
        Senaryo modunda ilk üç geçmiş gözlem korunur; yalnızca dördüncü gözlemin meteorolojik değerleri
        seçilen senaryo ön ayarıyla değiştirilir.
        Dönüş: {"horizons_minutes": [30,60,90,120], "maps": [4][C][H][W] ham ölçek,
                "context_used": {"weather_history": [4 çözümlenmiş gözlem], "is_holiday": bool} | None}
        Takvim, tatil, trafik farkı ve risk hesabı AI paketinde yapılır; istemci göndermez."""
