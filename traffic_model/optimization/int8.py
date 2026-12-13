from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import onnx
from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static

from traffic_model.data.dataset import TaxiBJDataset


class TrainingReader(CalibrationDataReader):
    def __init__(self, count):
        self.data = TaxiBJDataset("train", with_context=True)
        if not 1 <= count <= len(self.data):
            raise ValueError("Kalibrasyon örnek sayısı geçersiz.")
        # Farklı dönemleri temsil etmek için eğitim boyunca eşit aralıklar seç.
        self.rows = iter(np.linspace(0, len(self.data) - 1, count, dtype=int))

    def get_next(self):
        row = next(self.rows, None)
        if row is None:
            return None
        sample = self.data[row]
        return {"history": sample["x"][None].numpy(), "context": sample["context"][None].numpy()}


def export_int8(source, count=32) -> bytes:
    """M4 için eğitim verisiyle statik INT8 kalibrasyonu yap."""
    with TemporaryDirectory() as folder:
        target = Path(folder) / "m4.onnx"
        quantize_static(
            onnx.load(source), target, TrainingReader(count),
            quant_format=QuantFormat.QDQ, per_channel=True,
            activation_type=QuantType.QInt8, weight_type=QuantType.QInt8,
            op_types_to_quantize=["Conv", "Gemm", "MatMul"],
            extra_options={"MatMulConstBOnly": True},
        )
        return target.read_bytes()
