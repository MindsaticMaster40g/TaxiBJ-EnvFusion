import torch

from traffic_model.evaluation.metrics import flow_metrics
from traffic_model.training.checkpoint import load_checkpoint


@torch.inference_mode()
def evaluate(model, loader, checkpoint, scaler: dict) -> dict:
    metadata = load_checkpoint(checkpoint, model)
    model.eval()
    device = next(model.parameters()).device
    predictions, targets, window_ids = [], [], []

    for batch in loader:
        history = batch["x"].to(device)
        if "context" in batch:
            prediction = model(history, batch["context"].to(device))
        else:
            prediction = model(history)
        target = batch["y"]
        if prediction.shape != target.shape or len(target) != len(batch["window_id"]):
            raise ValueError("Tahmin, hedef ve pencere sayıları uyuşmuyor.")
        predictions.append(prediction.cpu())
        targets.append(target.cpu())
        window_ids.extend(batch["window_id"].tolist())

    if not window_ids or len(window_ids) != len(loader.dataset):
        raise ValueError("Değerlendirme kümesi boş veya eksik işlendi.")
    if len(set(window_ids)) != len(window_ids):
        raise ValueError("Aynı pencere birden fazla kez değerlendirildi.")

    # Küçük son gruba fazla ağırlık vermemek için hataları birlikte ölç.
    scores = flow_metrics(torch.cat(predictions), torch.cat(targets), scaler)
    return {
        "model_name": type(model).__name__,
        **metadata,
        "window_ids": window_ids,
        "metrics": scores,
    }
