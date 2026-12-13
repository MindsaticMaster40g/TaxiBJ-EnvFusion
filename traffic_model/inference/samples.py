import json

import numpy as np

from traffic_model.config import HISTORY_STEPS, PROCESSED_DIR, WINDOW_STEPS
from traffic_model.data.dataset import TaxiBJDataset
from traffic_model.data.scaling import inverse_scale
from traffic_model.data.timestamps import STEP, parse_timestamps


def prepare_sample(index: int = 0):
    """Test sırasındaki bir pencereden ayrı girdi ve ölçüm kayıtları üret."""
    data = TaxiBJDataset("test", with_context=True)
    if not 0 <= index < len(data):
        raise IndexError("Test penceresi bulunamadı.")
    sample = data[index]
    rows = data.windows[data.rows[index]]
    with np.load(PROCESSED_DIR / "windows.npz") as archive:
        times = parse_timestamps(archive["codes"][rows])
    if len(times) != WINDOW_STEPS or any(b - a != STEP for a, b in zip(times, times[1:])):
        raise ValueError("Pencerede zaman kesintisi var.")

    scaler = json.loads((PROCESSED_DIR / "scaler.json").read_text(encoding="utf-8"))
    frames = np.concatenate((sample["x"].numpy(), sample["y"].numpy()))
    raw = inverse_scale(frames, scaler["flow"])
    # TaxiBJ sayımları tam sayıdır. Yalnızca kayan nokta hatasını yuvarla.
    counts = np.rint(raw)
    if not np.isfinite(raw).all() or (raw < 0).any() or not np.allclose(raw, counts, atol=1e-4, rtol=0):
        raise ValueError("Ham akış sayımları geçersiz.")
    context = sample["context"].numpy()
    if context.shape != (HISTORY_STEPS, 26) or not np.isfinite(context).all():
        raise ValueError("Geçmiş bağlam eksik veya geçersiz.")

    timestamps = [t.isoformat() for t in times]
    history, actual = np.split(counts.astype(int), [HISTORY_STEPS])
    inputs = dict(window_id=sample["window_id"], timestamps=timestamps[:HISTORY_STEPS],
                  history=history.tolist(), context=context.tolist())
    targets = dict(window_id=sample["window_id"], timestamps=timestamps[HISTORY_STEPS:],
                   actual=actual.tolist())
    return inputs, targets
