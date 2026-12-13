"""M4, M3'ün görsel yamalarını üç bağlam grubuyla birleştirir."""

from torch import Tensor, nn, stack

from traffic_model.models.envfusion.model import M3


def _encoder(features: int, dim: int) -> nn.Sequential:
    return nn.Sequential(nn.Linear(features, dim), nn.GELU(), nn.Linear(dim, dim))


class CrossAttention(nn.Module):
    def __init__(self, dim: int, num_heads: int):
        super().__init__()
        self.weather = _encoder(19, dim)
        self.calendar = _encoder(6, dim)
        self.road_risk = _encoder(1, dim)
        self.attention = nn.MultiheadAttention(dim, num_heads, batch_first=True)

    def forward(self, h: Tensor, context: Tensor) -> Tensor:
        # Tek anahtarda softmax her zaman 1 olur. Üç grup ayrı tutulur.
        weather = self.weather(context[:, :19])
        calendar = self.calendar(context[:, 19:25])
        risk = self.road_risk(context[:, 25:26])
        tokens = stack((weather, calendar, risk), dim=1)
        update, _ = self.attention(h, tokens, tokens, average_attn_weights=False)
        return h + update


class M4(M3):
    def __init__(
        self, dim: int = 64, num_heads: int = 4, depth: int = 12, window_size: int = 4
    ):
        super().__init__(dim, num_heads, depth, window_size)
        # M3'ün gözlem ve tahmin adımlarını koruyup yalnızca FiLM'i değiştir.
        self.film = CrossAttention(dim, num_heads)
