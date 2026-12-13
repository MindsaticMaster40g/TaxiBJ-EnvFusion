import onnx
from onnx import TensorProto
from onnxruntime.transformers.float16 import convert_float_to_float16
from onnxruntime.transformers.onnx_model import OnnxModel


def export_fp16(source) -> bytes:
    """FP32 ONNX modelini aynı giriş ve çıkış sözleşmesiyle FP16'ya dönüştür."""
    model = onnx.load(source)
    ports = list(model.graph.input) + list(model.graph.output)
    if any(port.type.tensor_type.elem_type != TensorProto.FLOAT for port in ports):
        raise ValueError("FP32 giriş ve çıkış bekleniyor.")

    # Aynı normalize akış ve bağlam her iki modele de verilebilsin.
    converted = convert_float_to_float16(model, keep_io_types=True)
    # Yeni Cast düğümleri, çıktılarını kullanan işlemlerden önce gelmeli.
    OnnxModel(converted).topological_sort()
    onnx.checker.check_model(converted)
    weights = converted.graph.initializer
    if not any(w.data_type == TensorProto.FLOAT16 for w in weights):
        raise ValueError("FP16 ağırlık bulunamadı.")
    return converted.SerializeToString()
