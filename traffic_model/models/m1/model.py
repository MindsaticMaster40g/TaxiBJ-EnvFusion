"""M1 yalnızca geçmiş trafik haritalarından dört gelecek haritası üretir."""

from torch import Tensor, nn

from traffic_model.models.shared.cell import SwinLSTMCell
from traffic_model.models.shared.patches import PatchDecoder, PatchEmbed
from traffic_model.models.shared.rollout import rollout


class M1(nn.Module):
    def __init__(
        self,
        dim: int = 64,
        num_heads: int = 4,
        depth: int = 12,
        window_size: int = 4,
    ):
        super().__init__()
        self.encoder = PatchEmbed(dim)
        self.cell = SwinLSTMCell(dim, num_heads, depth, window_size)
        # Geri beslenen tahminler de eğitimdeki [0, 1] aralığında kalır.
        self.decoder = nn.Sequential(PatchDecoder(dim), nn.Sigmoid())

    def _step(
        self, frame: Tensor, h: Tensor | None, c: Tensor | None, _t: int | None
    ) -> tuple[Tensor, Tensor]:
        # M1 zaman indeksinden ek özellik okumaz.
        return self.cell(self.encoder(frame), h, c)

    def forward(self, history: Tensor) -> Tensor:
        return rollout(history, self._step, self.decoder)
