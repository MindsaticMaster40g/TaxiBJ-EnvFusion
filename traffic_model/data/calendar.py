"""Pekin saatine göre döngüsel zaman, zirve saat ve tatil özellikleri."""

from datetime import datetime, time
from math import cos, sin, tau

import numpy as np

from traffic_model.config import RAW_DIR
from traffic_model.data.timestamps import BEIJING


def load_holidays():
    lines = (RAW_DIR / "BJ_Holiday.txt").read_text(encoding="ascii").splitlines()
    return {datetime.strptime(line, "%Y%m%d").date() for line in lines}


def calendar_features(timestamps, holidays):
    """Her satırda saat sin/cos, hafta günü sin/cos, zirve ve tatil bulunur."""
    features = np.empty((len(timestamps), 6), dtype=np.float32)
    for i, stamp in enumerate(timestamps):
        if stamp.utcoffset() is None:
            raise ValueError("Zaman damgası saat dilimi içermeli")
        local = stamp.astimezone(BEIJING)
        clock = local.time()
        hour = tau * (clock.hour * 60 + clock.minute) / 1440
        day = tau * local.weekday() / 7
        morning = time(7) <= clock < time(9, 30)
        evening = time(17) <= clock < time(19, 30)
        peak = local.weekday() < 5 and (morning or evening)
        features[i, :4] = sin(hour), cos(hour), sin(day), cos(day)
        features[i, 4:] = peak, local.date() in holidays
    return features
