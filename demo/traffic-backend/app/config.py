"""Ortam değişkenlerinden okunan ayarlar. Değişken adı = alan adının BÜYÜK harfi."""
from __future__ import annotations

import os
import tempfile
from dataclasses import MISSING, dataclass, fields
from pathlib import Path


def _load_dotenv(path: str = ".env") -> None:
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    log_level: str = "INFO"

    # AI modelleri — özellik bazlı bağımsız yükleme. Değerler: mock | real | off.
    # Özellik değişkeni boşsa MODEL_BACKEND'e düşülür (v1.0 .env dosyaları aynen çalışır).
    model_backend: str = "mock"
    model_backend_photo: str = ""
    model_backend_video: str = ""
    model_backend_forecast_m1: str = ""
    model_backend_forecast_m3: str = ""
    model_package_vision: str = "traffic_model"  # foto + video (TASLAK: AI paketi adı kesinleşecek)
    model_package_flow: str = "traffic_model"  # M1 / M3 tahmin (TASLAK)
    model_weights_dir: str = "models"
    mock_step_delay: float = 0.05  # mock video analizinde saniye başına bekleme (ilerleme görmek için)
    # Mock video: 5 sn'lik pencere indeksleri (0'dan) -> belirsiz / geçersiz; arayüzde boşlukları denemek için.
    mock_video_uncertain_windows: tuple = ()
    mock_video_invalid_windows: tuple = ()

    # Dosya kabul kriterleri (PDF)
    max_photo_bytes: int = 10 * 1024 * 1024
    max_video_bytes: int = 100 * 1024 * 1024
    max_photo_pixels: int = 20_000_000
    video_min_seconds: float = 5.0
    video_max_seconds: float = 60.0
    video_max_long_edge: int = 1920
    video_max_short_edge: int = 1080

    # Job yaşam döngüsü
    job_result_ttl_seconds: int = 1800  # terminal durumdan itibaren 30 dk
    idempotency_ttl_seconds: int = 3600
    job_workers: int = 2
    max_active_jobs: int = 20
    job_poll_after_ms: int = 1000
    cleanup_interval_seconds: int = 60
    temp_dir: str = str(Path(tempfile.gettempdir()) / "traffic-backend")

    # Tahmin (TaxiBJ: 2 kanal x 32 x 32)
    flow_grid_size: int = 32
    flow_channels: int = 2
    samples_dir: str = str(Path(__file__).resolve().parents[1] / "data" / "taxibj_samples")

    cors_origins: tuple = ("http://localhost:3000", "http://localhost:5173")

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv()
        kwargs: dict = {}
        for f in fields(cls):
            raw = os.getenv(f.name.upper())
            if raw is None or raw == "":
                continue
            default = f.default if f.default is not MISSING else None
            if isinstance(default, int):
                kwargs[f.name] = int(raw)
            elif isinstance(default, float):
                kwargs[f.name] = float(raw)
            elif isinstance(default, tuple):
                kwargs[f.name] = tuple(x.strip() for x in raw.split(",") if x.strip())
            else:
                kwargs[f.name] = raw
        return cls(**kwargs)

    def backend_for(self, slot: str) -> str:
        """slot: photo | video | forecast_m1 | forecast_m3 -> mock | real | off"""
        return (getattr(self, f"model_backend_{slot}", "") or self.model_backend).strip().lower()

    def max_body_bytes(self, path: str) -> int:
        """İstek gövdesi üst sınırı (multipart zarfı için 1 MB pay)."""
        if path.startswith("/v1/video"):
            return self.max_video_bytes + 1_048_576
        if path.startswith("/v1/photo"):
            return self.max_photo_bytes + 1_048_576
        return 4 * 1024 * 1024
