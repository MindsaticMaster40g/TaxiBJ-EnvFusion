"""Trafik yamaları için sabit veya kaydırılmış pencereli Swin bloğu."""

from torch import Tensor, nn

from traffic_model.models.shared.attention import WindowAttention


class SwinBlock(nn.Module):
    def __init__(
        self,
        dim: int,
        num_heads: int,
        window_size: int = 4,
        shifted: bool = False,
    ):
        super().__init__()
        # Yarım pencere kaydırmak komşu pencerelerdeki yamaları buluşturur.
        shift = window_size // 2 if shifted else 0
        self.norm1 = nn.LayerNorm(dim)
        self.attention = WindowAttention(dim, num_heads, window_size, shift)
        self.norm2 = nn.LayerNorm(dim)
        self.mlp = nn.Sequential(
            nn.Linear(dim, 4 * dim),
            nn.GELU(),
            nn.Linear(4 * dim, dim),
        )

    def forward(self, tokens: Tensor) -> Tensor:
        # Her iki artık bağlantı da giriş bilgisini doğrudan taşır.
        tokens = tokens + self.attention(self.norm1(tokens))
        return tokens + self.mlp(self.norm2(tokens))
