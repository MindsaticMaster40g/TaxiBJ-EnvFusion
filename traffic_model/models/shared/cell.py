"""SwinLSTM hücresinin bir zaman adımındaki bellek güncellemesi."""

import torch
from torch import Tensor, nn

from traffic_model.models.shared.block import SwinBlock


class SwinLSTMCell(nn.Module):
    def __init__(self, dim: int, num_heads: int, depth: int = 12, window_size: int = 4):
        super().__init__()
        if depth < 1:
            raise ValueError("Hücre en az bir Swin bloğu içermeli.")
        self.projection = nn.Linear(2 * dim, dim)
        self.blocks = nn.Sequential(
            *[
                SwinBlock(dim, num_heads, window_size, shifted=i % 2 == 1)
                for i in range(depth)
            ]
        )

    def forward(
        self, x: Tensor, h: Tensor | None = None, c: Tensor | None = None
    ) -> tuple[Tensor, Tensor]:
        if h is None and c is None:
            h = torch.zeros_like(x)
            c = torch.zeros_like(x)
        elif h is None or c is None or h.shape != x.shape or c.shape != x.shape:
            raise ValueError("Giriş, gizli durum ve bellek aynı şekilde olmalı.")

        merged = torch.cat((x, h), dim=-1)
        z = self.blocks(self.projection(merged))
        # Aynı kapı hem bellek güncellemesini hem de gizli çıktıyı denetler.
        gate = torch.sigmoid(z)
        new_c = gate * (c + torch.tanh(z))
        new_h = gate * torch.tanh(new_c)
        return new_h, new_c
