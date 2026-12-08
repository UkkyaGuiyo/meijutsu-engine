"""黄道傾斜角 (Phase 0): IAU 2006 平均黄道傾斜角 ε_A。

多項式は IAU 2006 (P03) の公表式 (Capitaine et al. 2003 / IERS
Conventions)。E.L.I.S. 調査 #19 §5.3 の提示式と同一で、IAU SOFA の
iauObl06 実装とも一致することを検証済み (J2000.0 で 84381.406 秒角)。

ε_A = 84381.406 − 46.836769T − 0.0001831T² + 0.00200340T³
      − 0.000000576T⁴ − 0.0000000434T⁵   [秒角、T は TT のユリウス世紀]
"""
from __future__ import annotations

import math

DAS2R = math.pi / (180.0 * 3600.0)  # 秒角 → ラジアン
EPS0_ARCSEC = 84381.406

# ε_A の多項式係数 (秒角、T の昇冪)
_MEAN_OBLIQUITY_COEFFS: tuple[float, ...] = (
    84381.406,
    -46.836769,
    -0.0001831,
    0.00200340,
    -0.000000576,
    -0.0000000434,
)


def _poly(coeffs: tuple[float, ...], t: float) -> float:
    v = 0.0
    for c in reversed(coeffs):
        v = v * t + c
    return v


def mean_obliquity_arcsec(t: float) -> float:
    """IAU 2006 平均黄道傾斜角 ε_A (秒角)。t は J2000.0 からのユリウス世紀 (TT)。"""
    return _poly(_MEAN_OBLIQUITY_COEFFS, t)


def mean_obliquity_rad(t: float) -> float:
    """IAU 2006 平均黄道傾斜角 ε_A (ラジアン)。"""
    return mean_obliquity_arcsec(t) * DAS2R


def mean_obliquity_deg(t: float) -> float:
    """IAU 2006 平均黄道傾斜角 ε_A (度)。"""
    return mean_obliquity_arcsec(t) / 3600.0


def true_obliquity_rad(mean_obliquity: float, delta_epsilon: float) -> float:
    """真黄道傾斜角 = ε_A + Δε (いずれもラジアン)。"""
    return mean_obliquity + delta_epsilon
