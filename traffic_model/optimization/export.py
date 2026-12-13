from copy import deepcopy
from io import BytesIO
from pathlib import Path

import torch


def export_fp32(model, history, context=None, *, target=None):
    """Tek normalize TaxiBJ penceresini kullanarak FP32 ONNX grafiğini doğrula."""
    if history.shape != (1, 4, 2, 32, 32):
        raise ValueError("Geçmiş akış boyutu [1, 4, 2, 32, 32] olmalı.")
    inputs = {"history": history.detach().cpu().float()}
    if context is not None:
        if context.shape != (1, 4, 26):
            raise ValueError("Bağlam boyutu [1, 4, 26] olmalı.")
        inputs["context"] = context.detach().cpu().float()

    # Eğitimdeki modelin kipini ve cihazını değiştirme.
    network = deepcopy(model).cpu().float().eval()
    args = tuple(inputs.values())
    with torch.no_grad():
        expected = network(*args)
    if expected.shape != history.shape or not torch.isfinite(expected).all():
        raise ValueError("PyTorch tahmin boyutu veya değerleri geçersiz.")

    import onnxruntime as ort

    buffer = BytesIO()
    torch.onnx.export(network, args, buffer, dynamo=False, opset_version=17,
                      input_names=list(inputs), output_names=["forecast"])
    graph = buffer.getvalue()
    session = ort.InferenceSession(graph, providers=["CPUExecutionProvider"])
    feed = {key: value.numpy() for key, value in inputs.items()}
    actual = torch.from_numpy(session.run(["forecast"], feed)[0])
    torch.testing.assert_close(actual, expected, rtol=1e-4, atol=1e-5)
    if target is not None:
        with Path(target).open("xb") as stream:
            stream.write(graph)
    return graph, (actual - expected).abs().max().item()
