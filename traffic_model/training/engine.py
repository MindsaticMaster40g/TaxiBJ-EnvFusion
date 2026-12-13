"""M1 ve M3 için tek bir eğitim veya doğrulama grubunu işler."""

import torch
from torch import nn
from torch.nn import functional as F
from torch.nn.utils import get_total_norm
from torch.optim import Optimizer


def run_batch(model: nn.Module, batch: dict, optimizer: Optimizer | None = None) -> float:
    """Optimizer verilirse ağırlıkları günceller, aksi hâlde yalnızca kaybı ölçer."""
    training = optimizer is not None
    model.train(training)
    device = next(model.parameters()).device
    x = batch["x"].to(device)
    y = batch["y"].to(device)
    inputs = (x, batch["context"].to(device)) if "context" in batch else (x,)

    if training:
        optimizer.zero_grad(set_to_none=True)

    with torch.set_grad_enabled(training):
        prediction = model(*inputs)
        if prediction.shape != y.shape:
            raise ValueError("Tahmin ve hedef boyutları eşleşmeli.")
        loss = F.l1_loss(prediction, y) + F.mse_loss(prediction, y)

    if not torch.isfinite(loss):
        raise FloatingPointError("Kayıp sonlu değil.")
    if training:
        loss.backward()
        # Geçersiz gradyanlar ağırlıkları bozmadan önce dur.
        grads = [p.grad for p in model.parameters() if p.grad is not None]
        get_total_norm(grads, error_if_nonfinite=True)
        optimizer.step()

    return loss.item()
