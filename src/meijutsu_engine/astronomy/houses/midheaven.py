"""MC (天頂黄経) と赤経→黄経の変換 (Phase 3 先行実装)。

MC は地方視恒星時 θ (= RAMC) を赤経に持つ黄道点である。黄道点の赤経は
tan α = cos ε · tan λ の関係にあるため、λ は α と同一象限に
λ = atan2(sin α, cos α · cos ε) で求まる。ε は真黄道傾斜角
(平均黄道傾斜角 + 章動 Δε) を使う (Swiss Ephemeris の houses と同じ
作法: 視恒星時と真黄道傾斜角で計算する)。
"""
from __future__ import annotations

import math


def longitude_from_right_ascension(ra_deg: float, true_obliquity_rad: float) -> float:
    """赤経 (度) を持つ黄道点の黄経 (度、[0, 360)) を返す。"""
    ra = math.radians(ra_deg)
    lam = math.atan2(math.sin(ra), math.cos(ra) * math.cos(true_obliquity_rad))
    return math.degrees(lam) % 360.0


def mc_longitude(lst_deg: float, true_obliquity_rad: float) -> float:
    """地方視恒星時 (度) から MC の黄経 (度、[0, 360)) を返す。"""
    return longitude_from_right_ascension(lst_deg, true_obliquity_rad)
