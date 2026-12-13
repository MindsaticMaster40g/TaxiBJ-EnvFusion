"""M3 EnvFusion, trafik farklarını ve geçmiş çevresel bilgileri kullanır."""

from torch import Tensor, cat, nn

from traffic_model.config import FRAME_SHAPE
from traffic_model.data.features import flow_deltas
from traffic_model.models.envfusion.film import FiLM
from traffic_model.models.shared.cell import SwinLSTMCell
from traffic_model.models.shared.patches import PatchDecoder, PatchEmbed
from traffic_model.models.shared.rollout import rollout


class M3(nn.Module):
    def __init__(
        self, dim: int = 64, num_heads: int = 4, depth: int = 12, window_size: int = 4
    ):
        super().__init__()
        self.encoder = PatchEmbed(dim, in_channels=2 * FRAME_SHAPE[0])
        self.cell = SwinLSTMCell(dim, num_heads, depth, window_size)
        self.decoder = nn.Sequential(PatchDecoder(dim), nn.Sigmoid())
        self.film = FiLM(dim)

    def forward(self, history: Tensor, context: Tensor) -> Tensor:
        if context.shape != (*history.shape[:2], 26):
            raise ValueError("Her geçmiş harita için 26 çevresel özellik gerekli.")
        deltas = flow_deltas(history)
        previous = history[:, 0]

        def step(frame, h, c, t):
            nonlocal previous
            # Gelecekte yalnızca tahminler ve son bilinen harita kullanılabilir.
            delta = deltas[:, t] if t is not None else frame - previous
            previous = frame
            tokens = self.encoder(cat((frame, delta), dim=1))
            h, c = self.cell(tokens, h, c)
            if t is not None:
                h = self.film(h, context[:, t])
            return h, c

        return rollout(history, step, self.decoder)
