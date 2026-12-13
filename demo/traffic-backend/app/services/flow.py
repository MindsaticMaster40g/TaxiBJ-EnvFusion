"""Trafik tahmini (M1 / M3 EnvFusion): girdi çözümleme, doğrulama, model çağrısı, hata haritası ve metrikler.

FastAPI'den bağımsızdır; düz Python değerleri alır ve `FlowForecastResponse` alanlarına karşılık gelen sözlük döner.

Kurallar (sözleşme v1.2):
  * M1 yalnızca 4 haritayı kullanır; hava/takvim bağlamı verilirse yok sayılır ve uyarı döner.
  * M3 timestamp'li 4 harita + bağlam ister. Bağlam: 4 geçmiş zaman dilimine ait 4 meteoroloji gözlemi (weather_history).
  * Senaryo modunda ilk 3 gözlem korunur; yalnızca 4. gözlemin meteorolojik değerleri senaryo ön ayarıyla değişir.
  * Takvim, tatil, trafik farkı ve risk hesabı AI paketinde yapılır; istemci göndermez.
  * `actual` yalnızca değerlendirmedir (modele girmez). scenario modunda hata haritası ve metrik hesaplanmaz (null).
  * `sample_id` ile history / actual / 4'lü gözlenen hava geçmişi backend'in doğrulanmış örneğinden gelir.
  * Haritalar HAM akış ölçeğindedir (normalizasyon AI paketinde).
"""
from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timedelta

from app.ai.base import (DATASET_TZ, FLOW_HORIZONS, InvalidContextError, ModelUnavailableError, UnsupportedScenarioError)
from app.ai.runtime import ModelRegistry
from app.config import Settings
from app.errors import ApiError
from app.logging_config import log_event

logger = logging.getLogger("traffic.flow")

HORIZONS = FLOW_HORIZONS
CHANNEL_NAMES = ["inflow", "outflow"]
VALUE_INFO = {"scale": "raw_flow", "normalized": False}
STEP = timedelta(minutes=30)
# Yalnızca makullük sınırları; meteoroloji birimleri/aralıkları AI geliştirmesi sırasında kesinleşecek (TASLAK).
TEMP_RANGE, WIND_RANGE = (-60.0, 60.0), (0.0, 100.0)


def check_maps(maps: list, *, count: int, channels: int, size: int, label: str) -> None:
    """[count][channels][size][size] sonlu sayı şeklini doğrular; bozuksa ValueError."""
    if not isinstance(maps, list) or len(maps) != count:
        raise ValueError(f"{label}: tam {count} harita bekleniyor.")
    for mi, m in enumerate(maps):
        if not isinstance(m, list) or len(m) != channels:
            raise ValueError(f"{label}[{mi}]: {channels} kanal bekleniyor.")
        for ci, ch in enumerate(m):
            if not isinstance(ch, list) or len(ch) != size or any(not isinstance(r, list) or len(r) != size for r in ch):
                raise ValueError(f"{label}[{mi}][{ci}]: {size}x{size} ızgara bekleniyor.")
            for row in ch:
                for v in row:
                    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
                        raise ValueError(f"{label}[{mi}][{ci}]: değerler sonlu sayı olmalı.")


def error_map(pred: list, actual: list) -> dict:
    """Tahmin ile gerçekleşen arasındaki mutlak fark haritası + MAE/RMSE (ham ölçekte)."""
    err = [[[abs(p - a) for p, a in zip(prow, arow)] for prow, arow in zip(pc, ac)] for pc, ac in zip(pred, actual)]
    flat = [v for ch in err for row in ch for v in row]
    mae = sum(flat) / len(flat)
    rmse = math.sqrt(sum(v * v for v in flat) / len(flat))
    return {"channels": err, "mae": round(mae, 6), "rmse": round(rmse, 6)}


def _pair_metrics(diffs: list[float]) -> dict:
    n = len(diffs)
    mae = sum(diffs) / n
    rmse = math.sqrt(sum(d * d for d in diffs) / n)
    return {"mae": round(mae, 6), "rmse": round(rmse, 6)}


def compute_metrics(preds: list, actuals: list) -> dict:
    """Tek örnek için genel ve kanal bazlı (inflow/outflow) MAE ve RMSE (ham ölçekte).

    Genel RMSE, ufuk RMSE'lerinin ortalaması DEĞİL; tüm ufuk, kanal ve hücrelerdeki hata karelerinin ortalamasının kareköküdür.
    """
    by_channel_diffs: dict[str, list[float]] = {name: [] for name in CHANNEL_NAMES}
    all_diffs: list[float] = []
    for pred_map, act_map in zip(preds, actuals):
        for ci, (pc, ac) in enumerate(zip(pred_map, act_map)):
            ch_name = CHANNEL_NAMES[ci]
            ch_diffs = by_channel_diffs[ch_name]
            for prow, arow in zip(pc, ac):
                for p, a in zip(prow, arow):
                    d = abs(p - a)
                    ch_diffs.append(d)
                    all_diffs.append(d)
    return {
        "overall": _pair_metrics(all_diffs),
        "by_channel": {name: _pair_metrics(diffs) for name, diffs in by_channel_diffs.items()},
    }


def _bad(status: int, code: str, msg: str, details=None):
    raise ApiError(status, code, msg, details=details)


def _check_timestamps(timestamps: list | None, required: bool) -> list[datetime] | None:
    if timestamps is None or all(t is None for t in timestamps):
        if required:
            _bad(422, "TIMESTAMPS_REQUIRED", "Bu model için history[i].timestamp (4 harita için) zorunlu.")
        return None
    if len(timestamps) != 4 or any(t is None for t in timestamps):
        _bad(422, "INVALID_TIMESTAMPS", "4 haritanın tümünde timestamp olmalı (ya da hiçbirinde).")
    if any(t.tzinfo is None or t.utcoffset() is None for t in timestamps):
        _bad(422, "INVALID_TIMESTAMPS", "Zaman damgaları saat dilimi offset'li ISO-8601 olmalı (örn. 2015-06-08T08:00:00+08:00).")
    if any(b - a != STEP for a, b in zip(timestamps, timestamps[1:])):
        _bad(422, "INVALID_TIMESTAMPS", "Zaman damgaları eskiden yeniye, 30 dakika aralıklı olmalı.")
    return list(timestamps)


def _check_actual_timestamps(actual_timestamps: list | None, reference_time: datetime | None) -> None:
    if actual_timestamps is None or all(t is None for t in actual_timestamps):
        return
    if len(actual_timestamps) != 4 or any(t is None for t in actual_timestamps):
        _bad(422, "INVALID_TIMESTAMPS", "actual kayıtlarında timestamp veriliyorsa 4 kaydın tümünde bulunmalı.")
    if any(t.tzinfo is None or t.utcoffset() is None for t in actual_timestamps):
        _bad(422, "INVALID_TIMESTAMPS", "actual zaman damgaları saat dilimi offset'li ISO-8601 olmalı.")
    if reference_time is not None:
        expected = [reference_time + timedelta(minutes=h) for h in HORIZONS]
        if any(at != exp for at, exp in zip(actual_timestamps, expected)):
            _bad(422, "INVALID_TIMESTAMPS", "actual zaman damgaları +30, +60, +90, +120 dk ufuklarıyla birebir eşleşmeli.")
    elif any(b - a != STEP for a, b in zip(actual_timestamps, actual_timestamps[1:])):
        _bad(422, "INVALID_TIMESTAMPS", "actual zaman damgaları eskiden yeniye, 30 dakika aralıklı olmalı.")


def _parse_weather_ts(raw_ts) -> datetime:
    if isinstance(raw_ts, str):
        try:
            raw_ts = datetime.fromisoformat(raw_ts)
        except ValueError:
            _bad(422, "INVALID_CONTEXT", "weather_history[i].timestamp geçerli ISO-8601 olmalı.")
    if not isinstance(raw_ts, datetime) or raw_ts.tzinfo is None or raw_ts.utcoffset() is None:
        _bad(422, "INVALID_CONTEXT", "weather_history[i].timestamp saat dilimi offset'li ISO-8601 olmalı.")
    return raw_ts


def _check_weather_history(
    weather_history: list,
    expected_timestamps: list[datetime],
    categories: list[str],
) -> list[dict]:
    if not isinstance(weather_history, list) or len(weather_history) != 4:
        _bad(422, "INVALID_CONTEXT", "weather_history dört geçmiş zaman dilimine ait tam 4 gözlem içermeli.")
    ref_time = expected_timestamps[-1]
    normalized: list[dict] = []
    for i, item in enumerate(weather_history):
        if not isinstance(item, dict):
            _bad(422, "INVALID_CONTEXT", f"weather_history[{i}] geçerli bir nesne olmalı.")
        try:
            raw_ts = item["timestamp"]
            cat = item["category"]
            temp = item["temperature_c"]
            wind = item["wind_speed_ms"]
        except KeyError:
            _bad(422, "INVALID_CONTEXT", f"weather_history[{i}] timestamp, category, temperature_c ve wind_speed_ms içermeli.")
        wt = _parse_weather_ts(raw_ts)
        if wt > ref_time:
            _bad(422, "INVALID_CONTEXT", "Gelecekte ölçülen meteoroloji kullanılamaz.")
        if wt != expected_timestamps[i]:
            _bad(422, "INVALID_CONTEXT", "Dört meteoroloji kaydı ilgili dört trafik haritasıyla zaman bakımından birebir eşleşmeli.")
        for name, v, (lo, hi) in (("temperature_c", temp, TEMP_RANGE), ("wind_speed_ms", wind, WIND_RANGE)):
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or not lo <= v <= hi:
                _bad(422, "INVALID_CONTEXT", f"weather_history[{i}].{name} geçerli bir sayı olmalı ({lo:g}..{hi:g}).")
        if cat not in categories:
            _bad(422, "INVALID_CONTEXT", f"weather_history[{i}].category tanınmıyor.", {"categories": categories})
        normalized.append({"timestamp": wt, "category": cat, "temperature_c": float(temp), "wind_speed_ms": float(wind)})
    return normalized


def run_forecast(
    registry: ModelRegistry,
    settings: Settings,
    samples,
    *,
    model_id: str = "m1",
    history: list | None = None,
    timestamps: list | None = None,
    context: dict | None = None,
    weather_scenario: str | None = None,
    actual: list | None = None,
    actual_timestamps: list | None = None,
    sample_id: str | None = None,
) -> dict:
    flow = registry.flow(model_id)
    warnings: list[dict] = []
    size, ch = settings.flow_grid_size, settings.flow_channels

    # 1) Girdi kaynağı: istemci verisi veya doğrulanmış örnek
    sample_weather_history = None
    ctx_in = dict(context) if context else None
    if sample_id is not None:
        if history is not None or actual is not None:
            _bad(422, "SAMPLE_ID_CONFLICT", "sample_id ile history/actual birlikte gönderilemez; geçmiş ve gerçek hedefler örnekten alınır.")
        if ctx_in and (ctx_in.get("weather_history") is not None or ctx_in.get("weather") is not None):
            _bad(422, "SAMPLE_ID_CONFLICT", "sample_id ile meteoroloji geçmişi gönderilemez; örnekteki dört gözlem kullanılır.")
        sample = samples.get(sample_id)
        history, timestamps, actual = sample["history_maps"], sample["history_times"], sample["actual_maps"]
        sample_weather_history = sample["weather_history"]
    else:
        if history is None:
            _bad(422, "INVALID_FLOW_INPUT", "history (4 harita) veya sample_id gerekli.")
        try:
            check_maps(history, count=4, channels=ch, size=size, label="history")
            if actual is not None:
                check_maps(actual, count=4, channels=ch, size=size, label="actual")
        except ValueError as exc:
            _bad(422, "INVALID_FLOW_INPUT", str(exc))

    # 2) Zaman damgaları
    ts = _check_timestamps(timestamps, flow.requires_timestamps)
    reference_time = ts[-1] if ts else None
    if sample_id is None and actual is not None:
        _check_actual_timestamps(actual_timestamps, reference_time)
    if ctx_in and ctx_in.get("reference_time") is not None and reference_time is not None and ctx_in["reference_time"] != reference_time:
        _bad(422, "INVALID_TIMESTAMPS", "context.reference_time son haritanın timestamp'ine eşit olmalı.")

    # 3) Bağlam (yalnızca bağlam kullanan modeller için)
    if ctx_in is None and weather_scenario is not None:  # v1.0 uyumu: tek başına weather_scenario
        ctx_in = {"mode": "scenario", "scenario": weather_scenario}
    model_context = None
    if flow.uses_context:
        if ctx_in and ctx_in.get("weather") is not None:
            _bad(422, "INVALID_CONTEXT", "Tekil context.weather v1.2'de kaldırıldı; dört gözlemli context.weather_history kullanılmalı.")
        mode = (ctx_in.get("mode") or ("scenario" if ctx_in.get("scenario") else "observed")) if ctx_in else None
        if mode is None:
            if sample_weather_history is None:
                _bad(422, "CONTEXT_REQUIRED", "Bu model için context zorunlu (dört gözlemli weather_history veya sample_id).")
            mode = "observed"
        if mode not in ("observed", "scenario"):
            _bad(422, "INVALID_CONTEXT", "context.mode observed veya scenario olmalı.")

        if sample_id is not None:
            weather_history = sample_weather_history
            if weather_history is None:
                _bad(422, "CONTEXT_REQUIRED", "Örnekte dört gözlemli meteoroloji geçmişi bulunmuyor.")
        else:
            weather_history = ctx_in.get("weather_history") if ctx_in else None
            if weather_history is None:
                _bad(422, "CONTEXT_REQUIRED", "Doğrudan M3 isteğinde dört geçmiş zaman dilimine ait context.weather_history zorunlu.")

        checked_wh = _check_weather_history(weather_history, ts, flow.weather_categories())

        if mode == "observed":
            if ctx_in and ctx_in.get("scenario"):
                _bad(422, "INVALID_CONTEXT", "observed modda scenario verilemez.")
            model_context = {
                "mode": "observed",
                "reference_time": reference_time,
                "weather_history": checked_wh,
                "scenario": None,
            }
        else:
            scenario, supported = (ctx_in.get("scenario") if ctx_in else None), flow.supported_scenarios()
            if scenario not in supported:
                _bad(422, "UNSUPPORTED_SCENARIO", "Bu hava senaryosu desteklenmiyor.", {"supported": supported})
            model_context = {
                "mode": "scenario",
                "reference_time": reference_time,
                "weather_history": checked_wh,
                "scenario": scenario,
            }
    elif ctx_in is not None:
        warnings.append({"code": "CONTEXT_IGNORED_BY_MODEL",
                         "message": f"{model_id.upper()} hava/takvim bağlamını kullanmaz; gönderilen bağlam yok sayıldı."})  # fmt: skip

    # 4) Model
    t0 = time.perf_counter()
    try:
        out = flow.forecast(history, ts, model_context)
    except ModelUnavailableError:
        raise ApiError(503, "MODEL_UNAVAILABLE", "AI modeli şu an kullanılamıyor.", details={"feature": "forecast", "model": model_id})
    except UnsupportedScenarioError:
        _bad(422, "UNSUPPORTED_SCENARIO", "Bu hava senaryosu desteklenmiyor.", {"supported": flow.supported_scenarios()})
    except InvalidContextError:
        _bad(422, "INVALID_CONTEXT", "Model bağlam girdisini kabul etmedi.")
    except Exception:  # noqa: BLE001
        logger.error("forecast_model_error", exc_info=True)
        raise ApiError(500, "MODEL_ERROR", "Tahmin sırasında beklenmeyen bir hata oluştu.")
    inference_ms = round((time.perf_counter() - t0) * 1000, 2)

    try:
        if list(out["horizons_minutes"]) != HORIZONS:
            raise ValueError("ufuklar")
        maps = out["maps"]
        check_maps(maps, count=4, channels=ch, size=size, label="maps")
        used = out.get("context_used")
        used_weather_history = None
        if model_context is not None:
            if not isinstance(used, dict) or not isinstance(used.get("weather_history"), list) or not isinstance(used.get("is_holiday"), bool):
                raise ValueError("context_used")
            used_weather_history = _check_weather_history(used["weather_history"], ts, flow.weather_categories())
    except (KeyError, TypeError, ValueError, ApiError):
        raise ApiError(500, "MODEL_OUTPUT_INVALID", "Model çıktısı sözleşmeye uymuyor.")

    # 5) Değerlendirme: actual yalnızca hata/metrik hesabı içindir; senaryo modunda karşılaştırma anlamsızdır
    compute_error = actual is not None
    if actual is not None and model_context is not None and model_context["mode"] == "scenario":
        compute_error = False
        warnings.append({"code": "ACTUAL_NOT_COMPARABLE",
                         "message": "Senaryo modu varsayımsaldır; gerçekleşen değerlerle hata ve metrik hesaplanmadı."})  # fmt: skip

    context_echo = None
    if model_context is not None:
        local = reference_time.astimezone(DATASET_TZ)  # takvim, veri setinin yerel saatine göre
        context_echo = {
            "reference_time": reference_time,
            "mode": model_context["mode"],
            "is_hypothetical": model_context["mode"] == "scenario",
            "scenario": model_context["scenario"],
            "weather_history": used_weather_history,
            "is_holiday": used["is_holiday"],
            "calendar": {"day_of_week": local.weekday(), "is_weekend": local.weekday() >= 5},
        }
    forecasts = [
        {
            "horizon_minutes": h,
            "target_time": reference_time + timedelta(minutes=h) if reference_time else None,
            "channels": maps[i],
            "error": error_map(maps[i], actual[i]) if compute_error else None,
        }
        for i, h in enumerate(HORIZONS)
    ]
    metrics = compute_metrics(maps, actual) if compute_error else None
    log_event(logger, "forecast_done", model_id=model_id, model_version=flow.version, model_backend=flow.backend,
              context_mode=model_context["mode"] if model_context else None, has_actual=actual is not None,
              sample=sample_id is not None, inference_ms=inference_ms)  # fmt: skip
    return {
        "model_id": model_id,
        "model_version": flow.version,
        "model_backend": flow.backend,
        "weather_scenario": model_context["scenario"] if model_context else None,
        "reference_time": reference_time,
        "context_mode": model_context["mode"] if model_context else None,
        "context_used": model_context is not None,
        "context": context_echo,
        "grid": {"height": size, "width": size, "channel_names": CHANNEL_NAMES[:ch], "value": dict(VALUE_INFO)},
        "forecasts": forecasts,
        "metrics": metrics,
        "warnings": warnings,
        "inference_ms": inference_ms,
    }
