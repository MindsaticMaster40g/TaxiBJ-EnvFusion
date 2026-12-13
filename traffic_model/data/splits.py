"""TaxiBJ pencerelerini kronolojik olarak üç bölmeye ayırır."""

from collections.abc import Sequence
from datetime import datetime

import numpy as np

from traffic_model.config import TEST_DAYS, VALIDATION_DAYS, WINDOW_STEPS


def split_windows(
    timestamps: Sequence[datetime], windows: np.ndarray
) -> dict[str, np.ndarray]:
    """Her bölme için windows tablosundaki satır numaralarını döndürür."""
    if len(timestamps) == 0:
        raise ValueError("Bölme sınırları için zaman damgası gerekli.")
    if windows.ndim != 2 or windows.shape[1] != WINDOW_STEPS:
        raise ValueError(f"Her pencere {WINDOW_STEPS} indeks içermeli.")

    # Pekin'deki son gün eksik olsa da test süresine dahildir.
    days = np.array([t.date() for t in timestamps], dtype="datetime64[D]")
    test_start = days.max() - (TEST_DAYS - 1)
    val_start = test_start - VALIDATION_DAYS

    # A20 kesintisiz ve sıralı pencereler ürettiği için iki uç yeterli.
    first = days[windows[:, 0]]
    last = days[windows[:, -1]]
    return {
        "train": np.flatnonzero(last < val_start),
        "validation": np.flatnonzero((first >= val_start) & (last < test_start)),
        "test": np.flatnonzero(first >= test_start),
    }
