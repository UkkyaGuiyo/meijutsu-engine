"""章動 (Phase 0): IAU 2000A + IAU 2006 (P03) 補正 = IAU 2000A_R06。

係数の出典と生成方法:
- 級数本体は MHB2000 章動モデル (Mathews, Herring & Buffett 2002、
  IERS Conventions 2003 第5章)。係数表は推測で作らず、IAU SOFA の
  公式派生実装 ERFA (BSD 3-Clause) の公開ソース nut00a.c から
  機械抽出して _nutation_data.py を生成した (手作業の転記なし。
  2026-12-06 取得、luni-solar 678 項 + planetary 687 項)。
- 基本角は IERS Conventions 2003 の多項式 (同じく ERFA fa*03.c から
  機械抽出)。luni-solar 和の l' と D は、原典 MHB2000 の実装が使う
  僅かに異なる多項式を nut00a.c の記載どおりに使い分ける。
- R06 補正は Wallace & Capitaine 2006, Eqs. (5) (ERFA nut06a.c):
  fj2 = −2.7774e-6 · T とし、Δψ *= (1 + 0.4697e-6 + fj2)、
  Δε *= (1 + fj2) を適用する。これにより IAU 2006 歳差と整合する
  IAU 2000A_R06 章動になる (E.L.I.S. 調査 #19 §5.1)。
- 分点均差の相補項は Capitaine et al. 2003 の級数 (ERFA eect00.c から
  機械抽出、T⁰ 33 項 + T¹ 1 項)。
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..models import CalculationStatus
from . import _nutation_data as _data
from ._matrix import Matrix3, mat_mul, rx, rz
from .obliquity import DAS2R, mean_obliquity_rad

TURNAS = 1296000.0  # 1 周の秒角
_U2R = DAS2R / 1.0e7  # 0.1 マイクロ秒角 → ラジアン (ERFA の U2R)

# nut00a.c が luni-solar 和に使う MHB2000 版の l' と D (秒角多項式)
_LP_MHB_COEFFS = (1287104.79305, 129596581.0481, -0.5532, 0.000136, -0.00001149)
_D_MHB_COEFFS = (1072260.70369, 1602961601.2090, -6.3706, 0.006593, -0.00003169)

# planetary 和に使う MHB2000 の線形引数 (ラジアン: 定数, 1世紀あたりの率)
_MHB_LINEAR_ARGS = {
    "al": (2.35555598, 8328.6914269554),    # 月の平均近点角
    "af": (1.627905234, 8433.466158131),    # 月の平均緯度引数
    "ad": (5.198466741, 7771.3771468121),   # 月の平均離角
    "aom": (2.18243920, -33.757045),        # 月の昇交点平均黄経
    "alne": (5.321159000, 3.8127774000),    # 海王星の平均黄経
}


def _poly(coeffs, t: float) -> float:
    v = 0.0
    for c in reversed(coeffs):
        v = v * t + c
    return v


def _fundamental_rad(name: str, t: float) -> float:
    kind, coeffs = _data.FUNDAMENTAL_ARGUMENTS[name]
    v = _poly(coeffs, t)
    if kind == "arcsec":
        return (v % TURNAS) * DAS2R
    return v % (2.0 * math.pi)


@dataclass(frozen=True)
class FundamentalArguments:
    """基本角 (ラジアン)。t は TT のユリウス世紀。"""

    moon_anomaly: float           # l
    sun_anomaly: float            # l'
    moon_latitude_argument: float # F
    moon_elongation: float        # D
    moon_node: float              # Ω
    mercury_longitude: float
    venus_longitude: float
    earth_longitude: float
    mars_longitude: float
    jupiter_longitude: float
    saturn_longitude: float
    uranus_longitude: float
    accumulated_precession: float # pA


def fundamental_arguments(t: float) -> FundamentalArguments:
    """IERS Conventions 2003 の基本角を返す。"""
    names = (
        "moon_anomaly", "sun_anomaly", "moon_latitude_argument",
        "moon_elongation", "moon_node", "mercury_longitude",
        "venus_longitude", "earth_longitude", "mars_longitude",
        "jupiter_longitude", "saturn_longitude", "uranus_longitude",
        "accumulated_precession",
    )
    values = {name: _fundamental_rad(name, t) for name in names}
    return FundamentalArguments(**values)


def _arcsec_poly_rad(coeffs, t: float) -> float:
    return (_poly(coeffs, t) % TURNAS) * DAS2R


def nutation_2000a(t: float) -> tuple[float, float]:
    """IAU 2000A 章動 (Δψ, Δε) をラジアンで返す (R06 補正なし)。"""
    fa = fundamental_arguments(t)
    el = fa.moon_anomaly
    elp = _arcsec_poly_rad(_LP_MHB_COEFFS, t)
    f = fa.moon_latitude_argument
    d = _arcsec_poly_rad(_D_MHB_COEFFS, t)
    om = fa.moon_node

    dp = 0.0
    de = 0.0
    for nl, nlp, nf, nd, nom, sp, spt, cp, ce, cet, se in _data.NUTATION_LUNI_SOLAR:
        arg = nl * el + nlp * elp + nf * f + nd * d + nom * om
        sarg, carg = math.sin(arg), math.cos(arg)
        dp += (sp + spt * t) * sarg + cp * carg
        de += (ce + cet * t) * carg + se * sarg
    dpsi = dp * _U2R
    deps = de * _U2R

    al = _MHB_LINEAR_ARGS["al"][0] + _MHB_LINEAR_ARGS["al"][1] * t
    af = _MHB_LINEAR_ARGS["af"][0] + _MHB_LINEAR_ARGS["af"][1] * t
    ad = _MHB_LINEAR_ARGS["ad"][0] + _MHB_LINEAR_ARGS["ad"][1] * t
    aom = _MHB_LINEAR_ARGS["aom"][0] + _MHB_LINEAR_ARGS["aom"][1] * t
    alne = _MHB_LINEAR_ARGS["alne"][0] + _MHB_LINEAR_ARGS["alne"][1] * t
    planetary = (
        al, af, ad, aom,
        fa.mercury_longitude, fa.venus_longitude, fa.earth_longitude,
        fa.mars_longitude, fa.jupiter_longitude, fa.saturn_longitude,
        fa.uranus_longitude, alne, fa.accumulated_precession,
    )
    dp = 0.0
    de = 0.0
    for row in _data.NUTATION_PLANETARY:
        mult, coeffs = row[:13], row[13:]
        arg = sum(m * a for m, a in zip(mult, planetary))
        sarg, carg = math.sin(arg), math.cos(arg)
        dp += coeffs[0] * sarg + coeffs[1] * carg
        de += coeffs[2] * sarg + coeffs[3] * carg
    dpsi += dp * _U2R
    deps += de * _U2R
    return dpsi, deps


@dataclass(frozen=True)
class NutationResult:
    """章動の計算結果。"""

    dpsi_rad: float
    deps_rad: float
    model_id: str
    status: CalculationStatus

    @property
    def dpsi_arcsec(self) -> float:
        return self.dpsi_rad / DAS2R

    @property
    def deps_arcsec(self) -> float:
        return self.deps_rad / DAS2R


def nutation_iau2006(t: float) -> NutationResult:
    """IAU 2000A_R06 章動 (IAU 2006 歳差と整合する章動) を返す。"""
    dpsi, deps = nutation_2000a(t)
    fj2 = -2.7774e-6 * t
    dpsi = dpsi + dpsi * (0.4697e-6 + fj2)
    deps = deps + deps * fj2
    return NutationResult(
        dpsi_rad=dpsi,
        deps_rad=deps,
        model_id="iau2000a_r06",
        status=CalculationStatus.CALCULATED,
    )


def nutation_matrix(t: float) -> Matrix3:
    """章動行列 (当期の平均赤道・分点 → 真赤道・分点)。

    N = Rx(−(ε_A + Δε)) · Rz(−Δψ) · Rx(ε_A) (SOFA iauNumat06 の構成)。
    """
    nut = nutation_iau2006(t)
    epsa = mean_obliquity_rad(t)
    return mat_mul(
        rx(-(epsa + nut.deps_rad)),
        mat_mul(rz(-nut.dpsi_rad), rx(epsa)),
    )


def equation_of_equinoxes_complementary(t: float) -> float:
    """分点均差の相補項 (ラジアン)。Capitaine et al. 2003 の級数。"""
    fa = fundamental_arguments(t)
    args = (
        fa.moon_anomaly, fa.sun_anomaly, fa.moon_latitude_argument,
        fa.moon_elongation, fa.moon_node, fa.venus_longitude,
        fa.earth_longitude, fa.accumulated_precession,
    )
    total = 0.0
    for mult, s, c in _data.EE_COMPLEMENTARY_T0:
        arg = sum(m * a for m, a in zip(mult, args))
        total += s * math.sin(arg) + c * math.cos(arg)
    t_term = 0.0
    for mult, s, c in _data.EE_COMPLEMENTARY_T1:
        arg = sum(m * a for m, a in zip(mult, args))
        t_term += s * math.sin(arg) + c * math.cos(arg)
    return (total + t_term * t) * DAS2R
