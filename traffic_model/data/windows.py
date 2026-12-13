"""Kesintisiz TaxiBJ pencerelerinin satır indekslerini üretir."""

from collections.abc import Sequence
from datetime import datetime

import numpy as np

from traffic_model.config import WINDOW_STEPS
from traffic_model.data.timestamps import STEP


def build_windows(timestamps: Sequence[datetime]) -> np.ndarray:
    """Her satırda önce geçmiş, ardından hedef indeksleri yer alır."""
    windows = []
    run_start = 0

    for end, current in enumerate(timestamps):
        # Kesinti, tekrar veya geri gidiş yeni bir seri başlatır.
        if end > 0 and current - timestamps[end - 1] != STEP:
            run_start = end

        start = end - WINDOW_STEPS + 1
        if start >= run_start:
            windows.append(range(start, end + 1))

    # Geçerli pencere yokken de çıktı iki boyutlu kalır.
    return np.asarray(windows, dtype=np.intp).reshape(-1, WINDOW_STEPS)
