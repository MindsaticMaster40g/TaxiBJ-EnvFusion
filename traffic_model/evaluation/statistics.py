import numpy as np

SEEDS = {42, 43, 44}


def paired_statistics(m1: dict, candidate: dict, *, unit: str) -> dict:
    """V2 kapsamında aynı gün veya tohum için aday − M1 farklarını özetle."""
    if unit not in ("day", "seed") or not m1 or m1.keys() != candidate.keys():
        raise ValueError("Birim day veya seed olmalı ve aynı kimlikler eşleşmeli.")
    if unit == "seed" and m1.keys() - SEEDS:
        raise ValueError("Protokol dışı deney tohumu.")

    keys = sorted(m1) if unit == "seed" else list(m1)
    base = np.array([m1[k] for k in keys], dtype=float)
    other = np.array([candidate[k] for k in keys], dtype=float)
    for values in (base, other):
        if values.ndim != 1 or not np.isfinite(values).all() or (values < 0).any():
            raise ValueError("Her hata sonlu, negatif olmayan tek bir sayı olmalı.")

    delta = other - base
    result = {"unit": unit, "n": len(keys), "deltas": dict(zip(keys, delta.tolist()))}
    # Üç çift tamamlanmadan tohumlar arası ortalama yanıltıcı olabilir.
    if unit == "seed":
        result["missing_seeds"] = sorted(SEEDS - m1.keys())
        if result["missing_seeds"]:
            return result

    for name, values in (("m1", base), ("candidate", other), ("delta", delta)):
        result[name] = {
            "mean": float(values.mean()),
            "std": float(values.std(ddof=1)) if len(keys) > 1 else None,
        }
    return result
