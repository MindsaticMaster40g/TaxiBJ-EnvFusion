from time import monotonic

import torch
from traffic_model.training.checkpoint import load_checkpoint, save_checkpoint
from traffic_model.training.engine import run_batch


def train(model, optimizer, train_loader, val_loader, folder, *, epochs, resume=False):
    rng = train_loader.generator
    if rng is None or not train_loader or not val_loader:
        raise ValueError("Tohumlu eğitim üreteci ve iki dolu veri yükleyici gerekli.")
    folder = folder / f"seed_{rng.initial_seed()}"
    state = {"epoch": 0, "seed": rng.initial_seed(), "best_val_loss": float("inf")}
    if resume:
        state = load_checkpoint(folder / "last.pt", model, optimizer, rng)

    phases = (("train", train_loader, optimizer), ("val", val_loader, None))
    steps = (epochs - state["epoch"]) * (len(train_loader) + len(val_loader))
    start = monotonic()
    done = 0
    for epoch in range(state["epoch"] + 1, epochs + 1):
        for phase, loader, opt in phases:
            total = count = 0
            for i, batch in enumerate(loader, 1):
                size = len(batch["x"])
                total += size * run_batch(model, batch, opt)
                count += size
                done += 1
                if i == 1 or i % 50 == 0 or i == len(loader):
                    eta = (monotonic() - start) * (steps - done) / done
                    vram = torch.cuda.memory_allocated() / 2**30
                    print(f"Epoch {epoch}/{epochs} {phase} {i}/{len(loader)} "
                          f"loss={total / count:.6f} lr={optimizer.param_groups[0]['lr']:.2g} "
                          f"VRAM={vram:.2f}GiB ETA~{eta / 60:.1f}min", flush=True)
        state["epoch"] = epoch
        if total / count < state["best_val_loss"]:
            state["best_val_loss"] = total / count
            save_checkpoint(folder / "best.pt", model, optimizer, rng, **state)
        save_checkpoint(folder / "last.pt", model, optimizer, rng, **state)
    return state
