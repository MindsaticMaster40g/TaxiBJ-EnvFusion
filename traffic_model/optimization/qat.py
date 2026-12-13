from copy import deepcopy

import torch
from torch import nn
from torch.ao import quantization as quant


def _prepare(layer):
    # Kuantize bölgenin iki yanındaki işlemler FP32 kalır.
    wrapped = quant.QuantWrapper(layer)
    wrapped.qconfig = quant.get_default_qat_qconfig(torch.backends.quantized.engine)
    return quant.prepare_qat(wrapped, inplace=True)


class M4QAT(nn.Module):
    def __init__(self, trained):
        super().__init__()
        self.model = deepcopy(trained).cpu().train()
        self.model.encoder = _prepare(self.model.encoder)
        # Dikkat katmanları bazı ağırlıklara doğrudan erişir.
        for group in list(self.model.modules()):
            if isinstance(group, nn.Sequential):
                for index, layer in enumerate(group):
                    if isinstance(layer, nn.Linear):
                        group[index] = _prepare(layer)

    def train(self, mode=True):
        super().train(mode)
        # Doğrulama verisi kuantizasyon ölçeklerini değiştirmemeli.
        self.apply(quant.enable_observer if mode else quant.disable_observer)
        return self

    def forward(self, history, context):
        return self.model(history, context)

    def to_int8(self):
        frozen = deepcopy(self).cpu().eval()
        return quant.convert(frozen.model, inplace=True)
