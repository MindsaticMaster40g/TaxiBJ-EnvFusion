"""TaxiBJ akışı ve sürekli hava değişkenleri için min-maks ölçekleme."""

import numpy as np

from traffic_model.config import HISTORY_STEPS


def _fit_range(values: np.ndarray) -> dict[str, float]:
    low = float(values.min())
    high = float(values.max())
    if not np.isfinite([low, high]).all():
        raise ValueError("Eğitim verisinde sonlu olmayan değer var.")
    # Sabit özellikte sıfıra bölmeden ters dönüşümü koru.
    return {"min": low, "span": high - low if high > low else 1.0}


def fit_scaler(flows, weather, windows, splits):
    """Ölçekleri yalnızca eğitim pencerelerinden öğrenir."""
    train = windows[splits["train"]]
    if train.size == 0:
        raise ValueError("Ölçekleme için eğitim penceresi gerekli.")

    # Akışta giriş ve hedef aynı ölçeği kullanır. Hava yalnızca geçmişten gelir.
    history = np.unique(train[:, :HISTORY_STEPS])
    return {
        "flow": _fit_range(flows[np.unique(train)]),
        "temperature": _fit_range(weather[history, 0]),
        "wind": _fit_range(weather[history, 1]),
    }


def scale(values, params):
    return (values - params["min"]) / params["span"]


def inverse_scale(values, params):
    return values * params["span"] + params["min"]
