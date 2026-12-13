"""Çevresel bağlama göre SwinLSTM gizli durumunu ölçekler ve kaydırır."""

from torch import Tensor, nn


class FiLM(nn.Module):
    def __init__(self, dim: int, context_dim: int = 26):
        super().__init__()
        if dim < 1 or context_dim < 1:
            raise ValueError("Özellik ve bağlam boyutları pozitif olmalı.")
        self.dim = dim
        self.affine = nn.Linear(context_dim, 2 * dim)

        # Başlangıçta her bağlam için ölçek 1, kaydırma 0 olsun.
        nn.init.zeros_(self.affine.weight)
        nn.init.zeros_(self.affine.bias)

    def forward(self, h: Tensor, context: Tensor) -> Tensor:
        if h.ndim != 3 or h.shape[-1] != self.dim:
            raise ValueError(f"Gizli durum [B, N, {self.dim}] biçiminde olmalı.")
        if context.shape != (h.shape[0], self.affine.in_features):
            raise ValueError("Her örnek için tek zaman adımına ait bağlam gerekli.")

        # Aynı zamanın çevresel özellikleri tüm yamalar için ortaktır.
        params = self.affine(context).unsqueeze(1)
        delta_gamma, beta = params.chunk(2, dim=-1)
        return (1 + delta_gamma) * h + beta
