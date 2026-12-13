"""Ortak TaxiBJ pencerelerini PyTorch örneklerine dönüştürür."""

import numpy as np
import torch
from torch.utils.data import Dataset

from traffic_model.config import FORECAST_STEPS, HISTORY_STEPS, PROCESSED_DIR


class TaxiBJDataset(Dataset):
    def __init__(self, split: str, with_context: bool = False):
        with np.load(PROCESSED_DIR / "splits.npz") as parts:
            if split not in parts.files:
                raise ValueError(f"Bilinmeyen veri bölmesi: {split}")
            self.rows = parts[split]
        with np.load(PROCESSED_DIR / "windows.npz") as data:
            self.flows = data["flows"]
            self.windows = data["windows"]
            self.ids = data["window_ids"]

        # M1 için çevresel veri dosyasını açmaya gerek yok.
        self.context = None
        if with_context:
            with np.load(PROCESSED_DIR / "context.npz") as env:
                if not np.array_equal(self.ids, env["window_ids"]):
                    raise ValueError("Akış ve bağlam pencere kimlikleri uyuşmuyor.")
                self.context = env["context"]

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int) -> dict:
        row = self.rows[index]
        frames = torch.from_numpy(self.flows[self.windows[row]])
        x, y = frames.split((HISTORY_STEPS, FORECAST_STEPS))
        sample = {"x": x, "y": y, "window_id": int(self.ids[row])}
        if self.context is not None:
            sample["context"] = torch.from_numpy(self.context[row])
        return sample
