from math import isfinite

from traffic_model.config import CHANNEL_NAMES, HORIZONS_MINUTES


def _compare_scores(base: dict, candidate: dict) -> dict:
    scores = {}
    for metric in ("mae", "rmse"):
        a, b = base[metric], candidate[metric]
        if not all(isfinite(v) and v >= 0 for v in (a, b)):
            raise ValueError("Hatalar sonlu ve negatif olmayan değerler olmalı.")
        # M1 hatası sıfırsa göreli iyileşme tanımsızdır.
        scores[metric] = {
            "m1": a,
            "m3": b,
            "delta": b - a,
            "improvement_pct": 100 * (a - b) / a if a else None,
        }
    return scores


def compare(m1: dict, m3: dict) -> dict:
    if (m1["model_name"], m3["model_name"]) != ("M1", "M3"):
        raise ValueError("Beklenen model sırası M1 ve M3.")
    if m1["seed"] != m3["seed"]:
        raise ValueError("Deney tohumları farklı.")
    ids = m1["window_ids"]
    if not ids or ids != m3["window_ids"] or len(set(ids)) != len(ids):
        raise ValueError("Test pencereleri boş, tekrarlı veya aynı sırada eşleşmiyor.")
    for run in (m1, m3):
        if (run["split"], run["scale"], run["n_windows"]) != ("test", "raw_flow", len(ids)):
            raise ValueError("Test bölmesi, ham ölçek veya pencere sayısı hatalı.")

    a, b = m1["metrics"], m3["metrics"]
    result = {"seed": m1["seed"], "n_windows": len(ids)}
    result["overall"] = _compare_scores(a["overall"], b["overall"])
    horizons = tuple(map(str, HORIZONS_MINUTES))
    for group, keys in (("by_horizon", horizons), ("by_channel", CHANNEL_NAMES)):
        result[group] = {k: _compare_scores(a[group][k], b[group][k]) for k in keys}
    return result
