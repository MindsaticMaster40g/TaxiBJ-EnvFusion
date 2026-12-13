"""Normalize tahmin ve hedefleri ham trafik biriminde değerlendirir."""

import torch

from traffic_model.config import CHANNEL_NAMES, FRAME_SHAPE, HORIZONS_MINUTES
from traffic_model.data.scaling import inverse_scale


def _scores(error: torch.Tensor) -> dict[str, float]:
    return {
        "mae": error.abs().mean().item(),
        "rmse": error.square().mean().sqrt().item(),
    }


@torch.no_grad()
def flow_metrics(prediction: torch.Tensor, target: torch.Tensor, scaler: dict) -> dict:
    expected = (len(HORIZONS_MINUTES), *FRAME_SHAPE)
    if prediction.shape != target.shape or target.shape[1:] != expected:
        raise ValueError("Tahmin ve hedef aynı [B, 4, 2, 32, 32] şeklinde olmalı.")
    if target.numel() == 0:
        raise ValueError("Boş bir örnek grubunda hata hesaplanamaz.")

    params = scaler["flow"]
    error = inverse_scale(prediction.double(), params) - inverse_scale(target.double(), params)
    if not torch.isfinite(error).all():
        raise ValueError("Akış hatasında NaN veya sonsuz değer var.")

    # Genel RMSE için bütün kareli hatalar kök alınmadan önce birleştirilir.
    return {
        "overall": _scores(error),
        "by_horizon": {
            minutes: _scores(error[:, i])
            for i, minutes in enumerate(HORIZONS_MINUTES)
        },
        "by_channel": {
            name: _scores(error[:, :, i]) for i, name in enumerate(CHANNEL_NAMES)
        },
    }
