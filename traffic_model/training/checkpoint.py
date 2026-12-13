from pathlib import Path

import torch


def save_checkpoint(
    target, model, optimizer, generator, *, epoch: int, seed: int, best_val_loss: float
) -> None:
    state = {
        "model_name": type(model).__name__,
        "model": model.state_dict(),
        "optimizer": optimizer.state_dict(),
        "data_rng": generator.get_state(),
        "epoch": int(epoch),
        "seed": int(seed),
        "best_val_loss": float(best_val_loss),
    }
    if hasattr(target, "write"):
        torch.save(state, target)
        return

    # Yazma yarıda kalırsa önceki kayıt korunur.
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    torch.save(state, temporary)
    temporary.replace(path)


def load_checkpoint(source, model, optimizer=None, generator=None) -> dict:
    state = torch.load(source, map_location="cpu", weights_only=True)
    if state["model_name"] != type(model).__name__:
        raise ValueError("Kayıt farklı bir modele ait.")
    model.load_state_dict(state["model"])
    if optimizer is not None:
        optimizer.load_state_dict(state["optimizer"])
    if generator is not None:
        generator.set_state(state["data_rng"])
    return {key: state[key] for key in ("epoch", "seed", "best_val_loss")}
