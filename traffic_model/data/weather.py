"""TaxiBJ hava gözlemlerini trafik zamanlarıyla eşleştirir."""

import h5py
import numpy as np

from traffic_model.config import RAW_DIR
from traffic_model.data.timestamps import parse_timestamps


def load_weather():
    with h5py.File(RAW_DIR / "BJ_Meteorology.h5", "r") as source:
        times = parse_timestamps(source["date"][:])
        fields = ("Temperature", "WindSpeed", "Weather")
        columns = [source[key][:] for key in fields]

    # İlk iki sütun sıcaklık ve rüzgâr, kalan 17 sütun hava kategorileri.
    values = np.column_stack(columns)
    if values.shape != (len(times), 19):
        raise ValueError("Meteoroloji alanlarının boyutları hatalı")

    # Aynı saatte çelişen ölçümler varsa o saati geçersiz bırak.
    observations = {}
    for time, row in zip(times, values):
        previous = observations.setdefault(time, row)
        if previous is not row and not np.array_equal(previous, row):
            observations[time] = None
    return observations


def match_weather(traffic_times, observations):
    # Tam eşleşme yoksa gelecekteki bir gözlemle boşluğu doldurma.
    context = np.full((len(traffic_times), 19), np.nan, dtype=np.float32)
    for index, time in enumerate(traffic_times):
        row = observations.get(time)
        if row is not None:
            context[index] = row

    valid = np.isfinite(context).all(axis=1)
    return context, valid
