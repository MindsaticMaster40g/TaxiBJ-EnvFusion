"""Trafik haritasındaki yama vektörlerine yerel Swin dikkati uygular."""

from torch import Tensor, nn
from torchvision.models.swin_transformer import ShiftedWindowAttention

from traffic_model.models.shared.patches import GRID_SIZE, NUM_PATCHES


class WindowAttention(nn.Module):
    def __init__(
        self,
        dim: int,
        num_heads: int,
        window_size: int = 4,
        shift_size: int = 0,
    ):
        super().__init__()
        if dim <= 0 or num_heads <= 0 or dim % num_heads:
            raise ValueError("Özellik boyutu başlık sayısına tam bölünmeli.")
        if window_size <= 0 or any(side % window_size for side in GRID_SIZE):
            raise ValueError("Pencereler yama ızgarasını tam kaplamalı.")
        if not 0 <= shift_size < window_size:
            raise ValueError("Kaydırma sıfırdan küçük veya pencere kadar büyük olamaz.")

        self.dim = dim
        self.attention = ShiftedWindowAttention(
            dim=dim,
            num_heads=num_heads,
            window_size=[window_size, window_size],
            shift_size=[shift_size, shift_size],
        )

    def forward(self, tokens: Tensor) -> Tensor:
        if tokens.shape[1:] != (NUM_PATCHES, self.dim):
            raise ValueError(f"Her örnekte {NUM_PATCHES} adet {self.dim} boyutlu yama olmalı.")
        # Komşuluğu korumak için A28'deki satır sırasını geri kurarız.
        grid = tokens.unflatten(1, GRID_SIZE)
        return self.attention(grid).flatten(1, 2)
