"""M1 ve M3 için aynı akış satırlarını ve pencere kimliklerini hazırlar."""

import numpy as np

from traffic_model.config import HISTORY_STEPS
from traffic_model.data.calendar import calendar_features
from traffic_model.data.features import road_risk
from traffic_model.data.scaling import fit_scaler, scale
from traffic_model.data.splits import split_windows
from traffic_model.data.timestamps import parse_timestamps
from traffic_model.data.weather import match_weather
from traffic_model.data.windows import build_windows


def prepare_data(flows, codes, observations, holidays):
    if len(flows) != len(codes):
        raise ValueError("Akış ve zaman damgası sayıları eşleşmeli.")
    times = parse_timestamps(codes)
    weather, valid = match_weather(times, observations)
    windows = build_windows(times)

    # Hedef saatlerin hava ölçümleri örnek seçimini etkilememeli.
    windows = windows[valid[windows[:, :HISTORY_STEPS]].all(axis=1)]
    splits = split_windows(times, windows)
    scaler = fit_scaler(flows, weather, windows, splits)

    temperature = scale(weather[:, 0], scaler["temperature"])
    wind = scale(weather[:, 1], scaler["wind"])
    # Risk hesabı sıcaklığı ham derece cinsinden kullanır.
    risk = np.full((len(times), 1), np.nan, dtype=np.float32)
    risk[valid] = road_risk(weather[valid], wind[valid])
    calendar = calendar_features(times, holidays)
    context = np.column_stack((temperature, wind, weather[:, 2:], calendar, risk))
    return {
        "flows": scale(flows, scaler["flow"]),
        "windows": windows,
        "splits": splits,
        "scaler": scaler,
        "context": context[windows[:, :HISTORY_STEPS]],
    }
