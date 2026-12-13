"""AI modelinden dönen verinin Pydantic sözleşmeleri.

Backend, modelin ham çıktısını bu şemalarla doğrular; uymayan çıktı 500 MODEL_OUTPUT_INVALID olur.
Önemli kural: "gerçek sıfır araç" ile "belirsiz görüntü" ayrıdır.
  - status="ok"        + vehicle_count=0     -> yolda gerçekten araç yok
  - status="uncertain" + vehicle_count=null  -> model karar veremedi (karanlık, bulanık, ...)
"""
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class DensityLevel(str, Enum):
    empty = "empty"
    low = "low"
    medium = "medium"
    high = "high"
    congested = "congested"


class BBox(BaseModel):
    """Sol-üst köşe + genişlik/yükseklik; görüntü boyutuna göre normalize (0-1)."""

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(ge=0, le=1)
    h: float = Field(ge=0, le=1)


class Detection(BaseModel):
    bbox: BBox
    confidence: float | None = Field(default=None, ge=0, le=1)
    label: str = "vehicle"


class PhotoModelOutput(BaseModel):
    status: Literal["ok", "uncertain"]
    uncertain_reason: str | None = None
    vehicle_count: int | None = Field(default=None, ge=0)
    detections: list[Detection] = Field(default_factory=list)
    coverage_ratio: float | None = Field(default=None, ge=0, le=1)
    density_level: DensityLevel | None = None
    advice_code: str | None = None
    inference_ms: float = Field(ge=0)

    @model_validator(mode="after")
    def _zero_vs_uncertain(self):
        if self.status == "uncertain":
            if self.vehicle_count is not None or self.detections:
                raise ValueError("uncertain sonuçta vehicle_count null ve detections boş olmalı")
        elif self.vehicle_count is None:
            raise ValueError("ok sonuçta vehicle_count zorunlu (araç yoksa 0)")
        return self


class VideoTimelinePoint(BaseModel):
    """Videonun bir PENCERE özeti (varsayılan 5 sn). Ölçüm yoksa sayısal alanlar null'dır; 0 araç ile karıştırılmaz.

    status: ok = ölçüm var (0 olabilir = gerçekten boş) · uncertain = model emin değil · invalid = kare yok/çözülemedi.
    vehicle_count: pencere özeti (TASLAK: pencere içi ortalama, en yakın tam sayı; istatistiği AI ekibi doğrular).
    """

    t_seconds: float = Field(ge=0, description="Pencere başlangıcı (videodaki saniye)")
    window_seconds: float = Field(default=5.0, gt=0, description="Pencere uzunluğu; son pencere kısa olabilir")
    status: Literal["ok", "uncertain", "invalid"] = "ok"
    uncertain_reason: str | None = None
    vehicle_count: int | None = Field(default=None, ge=0)
    coverage_ratio: float | None = Field(default=None, ge=0, le=1)
    density_level: DensityLevel | None = None

    @model_validator(mode="after")
    def _null_unless_ok(self):
        numeric = (self.vehicle_count, self.coverage_ratio, self.density_level)
        if self.status == "ok" and self.vehicle_count is None:
            raise ValueError("ok pencerede vehicle_count zorunlu (araç yoksa 0)")
        if self.status != "ok" and any(v is not None for v in numeric):
            raise ValueError("uncertain/invalid pencerede sayısal alanlar null olmalı")
        return self


class VideoModelOutput(BaseModel):
    status: Literal["ok", "uncertain"]
    uncertain_reason: str | None = None
    vehicle_count_avg: float | None = Field(default=None, ge=0)
    vehicle_count_max: int | None = Field(default=None, ge=0)
    coverage_ratio: float | None = Field(default=None, ge=0, le=1)
    density_level: DensityLevel | None = None
    advice_code: str | None = None
    valid_ratio: float = Field(default=1.0, ge=0, le=1, description="Geçerli (ok) sürenin toplam süreye oranı")
    uncertain_seconds: float = Field(default=0.0, ge=0, description="ok olmayan pencerelerin toplam süresi")
    timeline: list[VideoTimelinePoint] = Field(default_factory=list)
    frames_analyzed: int = Field(default=0, ge=0)
    inference_ms: float = Field(ge=0)

    @model_validator(mode="after")
    def _consistency(self):
        if self.status == "uncertain":
            if any(v is not None for v in (self.vehicle_count_avg, self.vehicle_count_max, self.coverage_ratio, self.density_level)):
                raise ValueError("uncertain sonuçta toplam sayısal alanlar null olmalı")
        else:
            if self.vehicle_count_avg is None:
                raise ValueError("ok sonuçta vehicle_count_avg zorunlu")
            if self.timeline and not any(p.status == "ok" for p in self.timeline):
                raise ValueError("hiç geçerli pencere yokken sonuç ok olamaz")
        return self
