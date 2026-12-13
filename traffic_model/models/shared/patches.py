"""Trafik haritası ve yama vektörleri arasındaki öğrenilebilir dönüşümler."""

from torch import Tensor, nn

from traffic_model.config import FRAME_SHAPE


CHANNELS, HEIGHT, WIDTH = FRAME_SHAPE
PATCH_SIZE = 4
GRID_SIZE = (HEIGHT // PATCH_SIZE, WIDTH // PATCH_SIZE)
NUM_PATCHES = GRID_SIZE[0] * GRID_SIZE[1]


class PatchEmbed(nn.Module):
    def __init__(self, dim: int, in_channels: int = CHANNELS):
        super().__init__()
        self.proj = nn.Conv2d(in_channels, dim, PATCH_SIZE, stride=PATCH_SIZE)

    def forward(self, frame: Tensor) -> Tensor:
        expected = (self.proj.in_channels, HEIGHT, WIDTH)
        if frame.shape[1:] != expected:
            raise ValueError(f"Her giriş haritasının şekli {expected} olmalı.")
        # Yamaları soldan sağa, yukarıdan aşağıya sıralarız.
        return self.proj(frame).flatten(2).transpose(1, 2)


class PatchDecoder(nn.Module):
    def __init__(self, dim: int):
        super().__init__()
        self.proj = nn.ConvTranspose2d(dim, CHANNELS, PATCH_SIZE, stride=PATCH_SIZE)

    def forward(self, tokens: Tensor) -> Tensor:
        expected = (NUM_PATCHES, self.proj.in_channels)
        if tokens.shape[1:] != expected:
            raise ValueError(f"Her yama dizisinin şekli {expected} olmalı.")
        grid = tokens.transpose(1, 2).unflatten(2, GRID_SIZE)
        return self.proj(grid)
