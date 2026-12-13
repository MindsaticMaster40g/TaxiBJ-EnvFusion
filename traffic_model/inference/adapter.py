import json
import numpy as np
from ..config import PROCESSED_DIR, flow_checkpoint
from ..data import calendar, features, scaling
from ..models.envfusion.model import M3
from ..models.m1.model import M1
from ..training.checkpoint import load_checkpoint
from .predictor import predict

WEATHER_CATEGORIES = ("Sunny Cloudy Overcast Rainy Sprinkle ModerateRain HeavyRain Rainstorm "
                      "Thunderstorm FreezingRain Snowy LightSnow ModerateSnow HeavySnow Foggy Sandstorm Dusty").split()
PRESETS = {"clear": ("Sunny", 20, 2), "rain": ("Rainy", 14, 4),
           "snow": ("Snowy", -2, 3), "fog": ("Foggy", 8, 1)}
FLOW_SCENARIOS = {"m1": [], "m3": list(PRESETS)}

def load_flow(model_id, weights_dir):
    model = {"m1": M1, "m3": M3}[model_id]()
    info = load_checkpoint(flow_checkpoint(weights_dir, model_id), model)
    model.version = f"{model_id}-seed{info['seed']}-epoch{info['epoch']}"
    model.scaler = json.loads((PROCESSED_DIR / "scaler.json").read_text())
    return model.eval()

def forecast_flow(handle, history, timestamps, context):
    if isinstance(handle, M1):
        return dict(predict(handle, history, handle.scaler), context_used=None)
    observations = {r["timestamp"]: r for r in context["weather_history"]}
    rows = [observations[t].copy() for t in timestamps]
    if context["mode"] == "scenario":
        cat, temp, wind = PRESETS[context["scenario"]]
        rows[-1].update(category=cat, temperature_c=temp, wind_speed_ms=wind)
    raw = np.zeros((4, 19), dtype=np.float32)
    for row, obs in zip(raw, rows, strict=True):
        row[:2] = obs["temperature_c"], obs["wind_speed_ms"]
        row[2 + WEATHER_CATEGORIES.index(obs["category"])] = 1
    t = scaling.scale(raw[:, 0], handle.scaler["temperature"])
    w = scaling.scale(raw[:, 1], handle.scaler["wind"])
    cal = calendar.calendar_features(timestamps, calendar.load_holidays())
    env = np.column_stack((t, w, raw[:, 2:], cal, features.road_risk(raw, w)))
    used = dict(weather_history=rows, is_holiday=bool(cal[-1, -1]))
    return dict(predict(handle, history, handle.scaler, env), context_used=used)
