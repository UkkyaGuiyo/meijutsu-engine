"""ASC (上昇点) と MC の算出 (Phase 3 先行実装)。

Phase 0 の恒星時 (GAST = IAU 2006 GMST + 分点均差) と真黄道傾斜角
(IAU 2006 平均黄道傾斜角 + IAU 2000A_R06 章動) から、地方視恒星時と
ASC / MC を計算する。Swiss Ephemeris の swe.houses_ex が返す
ASC / MC と、現代の日時では 0.01 秒角未満、遠い将来でも数秒角以内で
一致することを検証している (tests/test_astronomy_houses.py)。
差が残る主因は恒星時のモデル差 (IAU 2006 と Swiss の採る式の差) で、
ΔT モデルの差は UT1 経由で別途効く (Phase 0 の time 側の責務)。

ASC の公式 (地平座標と黄道の交点):
  λ_ASC = atan2(cos θ, −(sin θ · cos ε + tan φ · sin ε))
θ は地方視恒星時、φ は緯度、ε は真黄道傾斜角。

極点 (|φ| = 90°) では ASC が定義できないため、その場合は
ascendant_deg = None とし、状態を UNDEFINED として返す。MC は
緯度に依存しないため極点でも返す。
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..frames.nutation import nutation_iau2006
from ..frames.obliquity import mean_obliquity_rad
from ..frames.sidereal_time import gast, local_sidereal_time
from ..models import CalculationStatus
from ..time.timescales import julian_centuries_tt
from .midheaven import mc_longitude

MODEL_ID = "inhouse_angles_v1"


@dataclass(frozen=True)
class ChartAngles:
    """ASC / MC の計算結果。計算できない場合は None + 状態で表す。"""

    ascendant_deg: float | None
    mc_deg: float | None
    ramc_deg: float              # 地方視恒星時 (度、[0, 360))
    true_obliquity_deg: float    # 真黄道傾斜角 (度)
    status: CalculationStatus
    model_id: str = MODEL_ID
    notes: tuple[str, ...] = ()


def _validate_latitude(latitude_deg: float) -> None:
    if not -90.0 <= latitude_deg <= 90.0:
        raise ValueError(f"latitude out of range [-90, 90]: {latitude_deg}")


def ascendant_longitude(lst_deg: float, latitude_deg: float,
                        true_obliquity_rad: float) -> float:
    """地方視恒星時・緯度・真黄道傾斜角から ASC の黄経 (度) を返す。

    極点 (|緯度| = 90°) では呼び出し側で除外すること (tan φ が発散する)。
    """
    theta = math.radians(lst_deg)
    phi = math.radians(latitude_deg)
    eps = true_obliquity_rad
    lam = math.atan2(
        math.cos(theta),
        -(math.sin(theta) * math.cos(eps) + math.tan(phi) * math.sin(eps)),
    )
    return math.degrees(lam) % 360.0


def chart_angles(jd_ut1: float, jd_tt: float, latitude_deg: float,
                 longitude_east_deg: float) -> ChartAngles:
    """UT1 / TT の JD から ASC・MC を計算する。

    時刻系の分離は呼び出し側の責務 (astronomy.time の TimeScaleContext
    から jd_ut1 / jd_tt を渡す)。恒星時は UT1、章動・黄道傾斜角は TT で
    評価する (Phase 0 の frames と同じ作法)。
    """
    _validate_latitude(latitude_deg)
    t = julian_centuries_tt(jd_tt)
    nut = nutation_iau2006(t)
    eps_true = mean_obliquity_rad(t) + nut.deps_rad
    lst = local_sidereal_time(gast(jd_ut1, jd_tt, nut.dpsi_rad), longitude_east_deg)
    lst_deg = math.degrees(lst) % 360.0
    mc = mc_longitude(lst_deg, eps_true)
    if abs(latitude_deg) >= 90.0:
        return ChartAngles(
            ascendant_deg=None,
            mc_deg=mc,
            ramc_deg=lst_deg,
            true_obliquity_deg=math.degrees(eps_true),
            status=CalculationStatus.UNDEFINED,
            notes=("極点では ASC が定義できません",),
        )
    asc = ascendant_longitude(lst_deg, latitude_deg, eps_true)
    return ChartAngles(
        ascendant_deg=asc,
        mc_deg=mc,
        ramc_deg=lst_deg,
        true_obliquity_deg=math.degrees(eps_true),
        status=CalculationStatus.CALCULATED,
    )
