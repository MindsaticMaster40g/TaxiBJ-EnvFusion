"""M1 ve M3 deneylerinde başlangıç koşullarını ve veri sırasını sabitler."""

import os
import random

import numpy as np
import torch


def set_seed(seed: int) -> torch.Generator:
    """Her koşuda model oluşturulmadan ve CUDA başlatılmadan önce çağrılır."""
    if not isinstance(seed, int) or not 0 <= seed < 2**32:
        raise ValueError("Tohum, 0 ile 2**32 - 1 arasında bir tam sayı olmalı.")

    # cuBLAS çalışma alanını ilk CUDA işleminden önce yapılandır.
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.use_deterministic_algorithms(True)

    # Modelin kaç rastgele sayı tükettiği veri sırasını değiştirmesin.
    return torch.Generator().manual_seed(seed)
