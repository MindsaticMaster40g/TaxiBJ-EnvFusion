"""M1 ve M3 için ortak TaxiBJ veri ve deney ayarları."""

from pathlib import Path

# Yollar, komutun çalıştırıldığı klasörden bağımsız olmalı.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "TaxiBJ"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# Akış haritalarında boyut sırası kanal, satır, sütundur.
CHANNEL_NAMES = ("inflow", "outflow")
FRAME_SHAPE = (len(CHANNEL_NAMES), 32, 32)

STEP_MINUTES = 30
HISTORY_STEPS = 4
FORECAST_STEPS = 4
WINDOW_STEPS = HISTORY_STEPS + FORECAST_STEPS
HORIZONS_MINUTES = tuple(
    step * STEP_MINUTES for step in range(1, FORECAST_STEPS + 1)
)

# Son 28 gün test, hemen öncesindeki 14 gün doğrulama içindir.
TEST_DAYS = 28
VALIDATION_DAYS = 14
SEEDS = (42, 43, 44, 45, 46)


def flow_checkpoint(weights_dir, model_id):
    """Backend model klasörünü, çevrimdışı çağrı ağırlık kökünü verir."""
    folder = Path(weights_dir)
    if folder.name != model_id:
        folder = folder / model_id
    return folder / "seed_42" / "best.pt"
