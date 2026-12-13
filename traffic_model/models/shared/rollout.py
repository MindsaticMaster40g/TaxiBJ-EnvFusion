"""Dört gözlemden başlayarak gelecek akış haritalarını sırayla üretir."""

from collections.abc import Callable

import torch
from torch import Tensor

from traffic_model.config import FORECAST_STEPS, FRAME_SHAPE, HISTORY_STEPS


Step = Callable[[Tensor, Tensor | None, Tensor | None, int | None], tuple[Tensor, Tensor]]


def rollout(history: Tensor, step: Step, decode: Callable[[Tensor], Tensor]) -> Tensor:
    """step(kare, h, c, gözlem_indeksi) ile belleği günceller, decode(h) ile tahmin eder."""
    if history.numel() == 0 or history.shape[1:] != (HISTORY_STEPS, *FRAME_SHAPE):
        raise ValueError("Geçmiş, boş olmayan [B, 4, 2, 32, 32] biçiminde olmalı.")

    h, c = None, None
    for t in range(HISTORY_STEPS):
        h, c = step(history[:, t], h, c, t)

    predictions = []
    for horizon in range(FORECAST_STEPS):
        # İlk tahmin son gözlemden çıkar. Sonrakilerde yeni gözlem yoktur.
        if horizon > 0:
            h, c = step(predictions[-1], h, c, None)
        frame = decode(h)
        if frame.shape != (history.shape[0], *FRAME_SHAPE):
            raise ValueError("Her tahmin [B, 2, 32, 32] biçiminde olmalı.")
        predictions.append(frame)

    return torch.stack(predictions, dim=1)
