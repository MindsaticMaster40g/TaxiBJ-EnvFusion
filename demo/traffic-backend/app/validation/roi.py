"""ROI (Region of Interest) doğrulaması. Saf Python; koordinatlar 0-1 aralığında normalize.

Kabul edilen biçim (multipart `roi` alanı, JSON metin):
    {"points": [{"x": 0.1, "y": 0.5}, {"x": 0.9, "y": 0.5}, {"x": 0.5, "y": 0.9}]}

Çokgen örtük olarak kapalıdır (son köşe ilk köşeye bağlanır). İstemci ilk köşeyi sona
tekrar eklediyse veya art arda aynı noktayı iki kez gönderdiyse (çift tık) normalize edilir.
Koordinatlar, EXIF yönü uygulanmış (dik) görüntüye göredir.
"""
from __future__ import annotations

import json
import math

from app.errors import ApiError

Point = tuple[float, float]

EPS = 1e-9
MIN_AREA = 0.001  # karenin %0.1'inden küçük alanlar anlamsız kabul edilir


def _bad(reason: str, message: str, **extra) -> None:
    raise ApiError(422, "INVALID_ROI", message, details={"reason": reason, **extra})


def _reject_constant(name: str):
    raise ValueError(name)  # NaN / Infinity


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def parse_roi(raw: str) -> list[Point]:
    try:
        data = json.loads(raw, parse_constant=_reject_constant)
    except (ValueError, TypeError):
        _bad("invalid_json", "ROI geçerli bir JSON değil.")
    if not isinstance(data, dict) or not isinstance(data.get("points"), list):
        _bad("invalid_schema", 'ROI {"points": [{"x": .., "y": ..}, ...]} biçiminde olmalı.')
    pts: list[Point] = []
    for i, p in enumerate(data["points"]):
        if not isinstance(p, dict) or not _is_num(p.get("x")) or not _is_num(p.get("y")):
            _bad("invalid_schema", "Her köşe sayısal x ve y alanı içermeli.", index=i)
        pts.append((float(p["x"]), float(p["y"])))
    return validate_polygon(pts)


def validate_polygon(pts: list[Point]) -> list[Point]:
    if len(pts) < 3:
        _bad("too_few_points", "ROI en az 3 köşe içermeli.", count=len(pts))
    for i, (x, y) in enumerate(pts):
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            _bad("out_of_range", "Koordinatlar 0-1 aralığında olmalı.", index=i)

    # Normalize: art arda tekrarlayan noktaları ve kapatan son köşeyi at.
    norm: list[Point] = []
    for p in pts:
        if not norm or not _same(norm[-1], p):
            norm.append(p)
    while len(norm) > 1 and _same(norm[0], norm[-1]):
        norm.pop()

    if len({(round(x, 9), round(y, 9)) for x, y in norm}) < 3:
        _bad("too_few_distinct_points", "ROI en az 3 farklı köşe içermeli.")
    if len({(round(x, 9), round(y, 9)) for x, y in norm}) != len(norm):
        _bad("duplicate_points", "Aynı köşe birden fazla kez kullanılmış.")
    if _all_collinear(norm):
        _bad("degenerate_area", "ROI alanı çok küçük veya köşeler doğrusal.")
    # Kendini kesme, alan kontrolünden ÖNCE: papyon biçiminde işaretli alan 0 çıkabilir.
    if _self_intersects(norm):
        _bad("self_intersecting", "ROI kendi kendini kesiyor.")
    if polygon_area(norm) < MIN_AREA:
        _bad("degenerate_area", "ROI alanı çok küçük veya köşeler doğrusal.")
    return norm


def polygon_area(pts: list[Point]) -> float:
    s = 0.0
    for i, (x1, y1) in enumerate(pts):
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def point_in_polygon(x: float, y: float, pts: list[Point]) -> bool:
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def canonical(pts: list[Point]) -> str:
    """Idempotency parmak izi için kararlı metin."""
    return json.dumps([[round(x, 9), round(y, 9)] for x, y in pts], separators=(",", ":"))


# ---- geometri yardımcıları -------------------------------------------------
def _same(a: Point, b: Point) -> bool:
    return abs(a[0] - b[0]) < EPS and abs(a[1] - b[1]) < EPS


def _orient(a: Point, b: Point, c: Point) -> int:
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return 0 if abs(v) < 1e-12 else (1 if v > 0 else -1)


def _on_segment(a: Point, b: Point, c: Point) -> bool:
    return (
        min(a[0], b[0]) - EPS <= c[0] <= max(a[0], b[0]) + EPS
        and min(a[1], b[1]) - EPS <= c[1] <= max(a[1], b[1]) + EPS
    )


def _all_collinear(pts: list[Point]) -> bool:
    a, b = pts[0], pts[1]
    return all(_orient(a, b, c) == 0 for c in pts[2:])


def _segments_intersect(p1: Point, p2: Point, p3: Point, p4: Point) -> bool:
    o1, o2 = _orient(p1, p2, p3), _orient(p1, p2, p4)
    o3, o4 = _orient(p3, p4, p1), _orient(p3, p4, p2)
    if o1 != o2 and o3 != o4:
        return True
    return (
        (o1 == 0 and _on_segment(p1, p2, p3))
        or (o2 == 0 and _on_segment(p1, p2, p4))
        or (o3 == 0 and _on_segment(p3, p4, p1))
        or (o4 == 0 and _on_segment(p3, p4, p2))
    )


def _self_intersects(pts: list[Point]) -> bool:
    n = len(pts)
    for i in range(n):
        a1, a2 = pts[i], pts[(i + 1) % n]
        for j in range(i + 1, n):
            b1, b2 = pts[j], pts[(j + 1) % n]
            adjacent = j == i + 1 or (i == 0 and j == n - 1)
            if adjacent:
                # Komşu kenarlar köşede buluşur; yalnızca üst üste binerse (geri kıvrılma) geçersiz.
                shared = a2 if j == i + 1 else a1
                other_a = a1 if j == i + 1 else a2
                other_b = b2 if j == i + 1 else b1
                if _orient(other_a, shared, other_b) == 0:
                    d = (shared[0] - other_a[0]) * (other_b[0] - shared[0]) + (
                        shared[1] - other_a[1]
                    ) * (other_b[1] - shared[1])
                    if d < 0:
                        return True
                continue
            if _segments_intersect(a1, a2, b1, b2):
                return True
    return False
