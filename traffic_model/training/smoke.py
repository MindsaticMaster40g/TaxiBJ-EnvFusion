import numpy as np
import torch
from torch.nn.utils import parameters_to_vector

from traffic_model.config import PROCESSED_DIR
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.data.timestamps import STEP, parse_timestamps
from traffic_model.models.m1.model import M1
from traffic_model.training.engine import run_batch
from traffic_model.training.reproducibility import set_seed


def smoke(model, data):
    batch = torch.utils.data.default_collate([data[0]])
    shape = (1, 4, 2, 32, 32)
    if batch["x"].shape != shape or batch["y"].shape != shape:
        raise ValueError("Giriş veya hedef şekli hatalı.")

    rows = data.windows[data.rows[0]]
    with np.load(PROCESSED_DIR / "windows.npz") as source:
        times = parse_timestamps(source["codes"][rows])
    if any(b - a != STEP for a, b in zip(times, times[1:])):
        raise ValueError("Pencerede zaman kesintisi var.")
    print(f"{torch.cuda.get_device_name()} | X, Y {shape} | {times[0]} - {times[-1]}")

    params = list(model.cuda().parameters())
    # Gradyan sıfırken bile weight decay ağırlıkları değiştirebilir.
    optimizer = torch.optim.AdamW(params, lr=1e-3, weight_decay=0)
    before = parameters_to_vector(params).detach()
    loss = run_batch(model, batch, optimizer)
    grad = parameters_to_vector(p.grad for p in params).norm().item()
    delta = (parameters_to_vector(params).detach() - before).abs().max().item()
    if not all(0 < value < float("inf") for value in (grad, delta)):
        raise FloatingPointError("Gradyan veya ağırlık değişimi geçersiz.")
    print(f"loss={loss:.8f} | grad_norm={grad:.8f} | max_delta={delta:.8f}")


if __name__ == "__main__":
    set_seed(42)
    smoke(M1(), TaxiBJDataset("train"))
