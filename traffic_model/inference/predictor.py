import numpy as np
import torch

from traffic_model.config import FRAME_SHAPE, HISTORY_STEPS, HORIZONS_MINUTES
from traffic_model.data.scaling import inverse_scale, scale
from traffic_model.models.m1.model import M1


@torch.inference_mode()
def predict(model, history, scaler, context=None):
    """PyTorch modeli veya ONNX oturumuyla dört ham akış haritası üret."""
    x = np.asarray(history, dtype=np.float32)
    if x.shape != (HISTORY_STEPS, *FRAME_SHAPE) or not np.isfinite(x).all() or (x < 0).any():
        raise ValueError("Dört geçerli ham akış haritası gerekli.")
    flow = scaler["flow"]
    inputs = {"history": scale(x, flow)[None]}
    pytorch = isinstance(model, torch.nn.Module)
    if pytorch:
        needs_context = not isinstance(model, M1)
    else:
        needs_context = any(i.name == "context" for i in model.get_inputs())

    if needs_context:
        # Hazır geçmiş bağlamı ikinci kez ölçekleme.
        c = np.asarray(context, dtype=np.float32)
        if c.shape != (HISTORY_STEPS, 26) or not np.isfinite(c).all():
            raise ValueError("Geçmiş bağlam [4, 26] olmalı.")
        inputs["context"] = c[None]
    if pytorch:
        device = next(model.parameters()).device
        args = [torch.as_tensor(v, device=device) for v in inputs.values()]
        out = model.eval()(*args).cpu().numpy()
    else:
        out = model.run(["forecast"], inputs)[0]

    maps = inverse_scale(out, flow)
    if maps.shape != (1, len(HORIZONS_MINUTES), *FRAME_SHAPE) or not np.isfinite(maps).all():
        raise ValueError("Tahmin boyutu veya değerleri geçersiz.")
    return {"horizons_minutes": list(HORIZONS_MINUTES), "maps": maps[0].tolist()}
