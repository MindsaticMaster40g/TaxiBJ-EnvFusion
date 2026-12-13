"""TaxiBJ için eğitim gerektirmeyen son gözlem referansı."""

import torch

from traffic_model.config import FORECAST_STEPS, FRAME_SHAPE, HISTORY_STEPS


@torch.no_grad()
def persistence_forecast(history: torch.Tensor) -> torch.Tensor:
    """Her tahmin ufkunda son gözlenen akış haritasını kullanır."""
    expected = (HISTORY_STEPS, *FRAME_SHAPE)
    if history.numel() == 0 or history.shape[1:] != expected:
        raise ValueError(f"Geçmiş boş olmamalı ve her örneğin şekli {expected} olmalı.")

    # -1: zaman boyutunu korur, böylece yalnızca bu boyutta tekrar yaparız.
    last_frame = history[:, -1:]
    return last_frame.repeat_interleave(FORECAST_STEPS, dim=1)
