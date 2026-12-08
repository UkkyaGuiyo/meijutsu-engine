"""恒星時 (Phase 0): ERA / GMST (IAU 2006) / GAST。

E.L.I.S. 調査 #19 §6 の式に基づく:
- ERA = 2π (0.7790572732640 + 1.00273781191135448 · D)、D = JD_UT1 − 2451545.0
- GMST = ERA + P(T)。P(T) は IAU 2006 の多項式 (秒角、T は TT)。
  ERA の引数は UT1、P(T) の引数は TT で、両者を同じ時刻系で計算しない。
- GAST = GMST + 分点均差。分点均差 = Δψ cos ε_A + 相補項
  (相補項は nutation.equation_of_equinoxes_complementary)。
"""
from __future__ import annotations

import math

from ..time.timescales import J2000, julian_centuries_tt
from .nutation import equation_of_equinoxes_complementary
from .obliquity import DAS2R, mean_obliquity_rad

_TWO_PI = 2.0 * math.pi

# GMST の P(T) 多項式 (秒角、T の昇冪)。出典: IAU 2006 (SOFA iauGmst06)。
_GMST_P_COEFFS = (
    0.014506,
    4612.156534,
    1.3915817,
    -0.00000044,
    -0.000029956,
    -0.0000000368,
)


def _normalize(angle: float) -> float:
    return angle % _TWO_PI


def earth_rotation_angle(jd_ut1: float) -> float:
    """地球回転角 ERA (ラジアン、[0, 2π))。引数は UT1 の JD。"""
    d = jd_ut1 - J2000
    return _normalize(_TWO_PI * (0.7790572732640 + 1.00273781191135448 * d))


def gmst(jd_ut1: float, jd_tt: float) -> float:
    """グリニッジ平均恒星時 GMST (ラジアン、[0, 2π))。

    ERA は UT1 から、歳差多項式 P(T) は TT から計算する (調査 #19 §6.2)。
    """
    t = julian_centuries_tt(jd_tt)
    p = 0.0
    for c in reversed(_GMST_P_COEFFS):
        p = p * t + c
    return _normalize(earth_rotation_angle(jd_ut1) + p * DAS2R)


def gmst_deg(jd_ut1: float, jd_tt: float) -> float:
    """GMST (度、[0, 360))。"""
    return math.degrees(gmst(jd_ut1, jd_tt))


def equation_of_equinoxes(jd_tt: float, dpsi_rad: float,
                            mean_obliquity: float | None = None) -> float:
    """分点均差 (ラジアン) = Δψ cos ε_A + 相補項。"""
    t = julian_centuries_tt(jd_tt)
    epsa = mean_obliquity_rad(t) if mean_obliquity is None else mean_obliquity
    return dpsi_rad * math.cos(epsa) + equation_of_equinoxes_complementary(t)


def gast(jd_ut1: float, jd_tt: float, dpsi_rad: float,
         mean_obliquity: float | None = None) -> float:
    """グリニッジ視恒星時 GAST (ラジアン、[0, 2π))。"""
    return _normalize(
        gmst(jd_ut1, jd_tt) + equation_of_equinoxes(jd_tt, dpsi_rad, mean_obliquity)
    )


def local_sidereal_time(gast_rad: float, longitude_east_deg: float) -> float:
    """地方視恒星時 (ラジアン、[0, 2π))。東経を正とする (調査 #19 §6.3)。"""
    return _normalize(gast_rad + math.radians(longitude_east_deg))
