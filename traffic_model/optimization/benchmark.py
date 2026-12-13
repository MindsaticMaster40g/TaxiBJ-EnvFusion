import ctypes as ct
from time import perf_counter_ns

import numpy as np
import torch

from traffic_model.evaluation.metrics import flow_metrics


def process_mib():
    # Windows çalışma kümesi tüm Python işleminin yerleşik belleğidir.
    class Counters(ct.Structure):
        _fields_ = [("size", ct.c_uint32), ("faults", ct.c_uint32),
                    ("peak", ct.c_size_t), ("rss", ct.c_size_t), ("rest", ct.c_size_t * 6)]

    info = Counters(ct.sizeof(Counters))
    if not ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(-1), ct.byref(info), info.size):
        raise ct.WinError()
    return info.rss / 2**20


@torch.inference_mode()
def benchmark(predict, data, scaler, warmup=5):
    sample = data[0]
    for _ in range(warmup):
        predict(sample["x"][None], sample["context"][None])
    rss = process_mib()
    elapsed, predictions, targets = [], [], []
    for i in range(len(data)):
        sample = data[i]
        x, context = sample["x"][None], sample["context"][None]
        start = perf_counter_ns()
        output = predict(x, context)
        elapsed.append((perf_counter_ns() - start) / 1e6)
        predictions.append(output)
        targets.append(sample["y"])
    scores = flow_metrics(torch.cat(predictions), torch.stack(targets), scaler)
    median, p95 = np.percentile(elapsed, [50, 95])
    return dict(n=len(elapsed), mean_ms=float(np.mean(elapsed)), median_ms=float(median),
                p95_ms=float(p95), process_mib=rss, metrics=scores)
