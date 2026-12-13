"""M2, geçmiş meteoroloji ve tatil bilgisini gizli duruma ekler."""

from torch import Tensor, cat, nn

from traffic_model.models.m1.model import M1
from traffic_model.models.shared.rollout import rollout


class M2(M1):
    def __init__(
        self, dim: int = 64, num_heads: int = 4, depth: int = 12, window_size: int = 4
    ):
        super().__init__(dim, num_heads, depth, window_size)
        # Sıfır bağlamda M1'in gizli durumu değişmesin.
        self.projection = nn.Linear(20, dim, bias=False)

    def forward(self, history: Tensor, context: Tensor) -> Tensor:
        if context.shape != (*history.shape[:2], 26):
            raise ValueError("Her geçmiş harita için 26 sütunlu ortak bağlam gerekli.")

        # İlk 19 sütun meteoroloji, sıfır tabanlı 24. indeks tatil bayrağıdır.
        raw = cat((context[..., :19], context[..., 24:25]), dim=-1)
        offsets = self.projection(raw)

        def step(frame, h, c, t):
            h, c = self._step(frame, h, c, t)
            if t is not None:
                # Aynı gözlem tüm yamalara uygulanır. Gelecekte yeni gözlem yoktur.
                h = h + offsets[:, t].unsqueeze(1)
            return h, c

        return rollout(history, step, self.decoder)
