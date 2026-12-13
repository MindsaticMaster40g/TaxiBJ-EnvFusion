"""TaxiBJ akış haritalarını ve ham zaman kodlarını aynı sırada yükler."""

import h5py
import numpy as np

from traffic_model.config import FRAME_SHAPE, RAW_DIR


def load_flows():
    """Akışları [N, 2, 32, 32], zaman kodlarını [N] biçiminde döndürür."""
    flow_parts = []
    date_parts = []

    for year in (13, 14, 15, 16):
        path = RAW_DIR / f"BJ{year}_M32x32_T30_InOut.h5"
        with h5py.File(path, "r") as source:
            dates = source["date"][:]
            data = source["data"]
            if dates.ndim != 1 or data.shape != (dates.size, *FRAME_SHAPE):
                raise ValueError(f"{path.name}: akış ve tarih boyutları uyumsuz")

            # Okurken dönüştürmek RAM'de ayrı bir float64 kopyası tutmayı önler.
            flow_parts.append(data.astype(np.float32)[:])
            date_parts.append(dates)

    flows = np.concatenate(flow_parts, axis=0)
    timestamps = np.concatenate(date_parts, axis=0)
    return flows, timestamps
