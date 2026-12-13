"""EnvFusion için hava kaynaklı risk göstergesi ve akış farkları."""

import numpy as np
import torch
from scipy.special import expit

from traffic_model.config import FRAME_SHAPE, HISTORY_STEPS


def road_risk(weather, wind_norm):
    """Ham [N, 19] hava ve eğitim ölçeğindeki [N] rüzgârdan [N, 1] üretir."""
    if weather.ndim != 2 or weather.shape[1] != 19:
        raise ValueError("Hava matrisi [N, 19] olmalı")
    if wind_norm.shape != (len(weather),):
        raise ValueError("Ölçeklenmiş rüzgâr [N] olmalı")

    categories = weather[:, 2:]
    # TaxiBJ'de 3–13 arasındaki kategoriler yağmur veya kar içerir.
    precipitation = categories[:, 3:14].sum(axis=1)
    cold = np.maximum(0.0, -weather[:, 0])
    # Deneysel ağırlıklar: 10 °C donma altı, bir yağış terimine eşdeğer.
    score = precipitation + 0.1 * cold + wind_norm
    return expit(score).astype(np.float32)[:, None]


def flow_deltas(history: torch.Tensor) -> torch.Tensor:
    """Her örneğin [B, 4, 2, 32, 32] akış farklarını zaman ekseninde alır."""
    if history.shape[1:] != (HISTORY_STEPS, *FRAME_SHAPE):
        raise ValueError("Geçmiş akış [B, 4, 2, 32, 32] olmalı")

    # İlk kareyi kendisinden çıkararak pencere dışına çıkmayı önle.
    return torch.diff(history, dim=1, prepend=history[:, :1])
