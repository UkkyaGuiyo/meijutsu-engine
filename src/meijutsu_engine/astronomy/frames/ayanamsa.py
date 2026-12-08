"""アヤナムシャの自作計算 (Phase 4 先行実装)。

仕組み (E.L.I.S. 調査 #19 §11 Phase 4 の「アヤナーンシャの独立実装」):
  アヤナムシャ(jd) = 基準時点の平均アヤナムシャ
                     + IAU 2006 一般歳差 p_A の (基準時点→jd) の増分
                     + 章動 Δψ (真アヤナムシャの場合)
伝播は自作の歳差 (frames.precession の p_A 多項式) で行い、特定の
ライブラリの歳差モデルには依存しない。

定数の出典方針:
- 各方式の「基準時点とその時点の平均アヤナムシャ」は、公開資料で
  出典を明示できるものだけを登録する。登録した 4 方式はいずれも
  Swiss Ephemeris 開発文書 (D. Koch ら、Swiss Ephemeris for
  Programmers のアヤナムシャ初期値表) に初期値として明記された
  数値で、独立した二次資料 (Saravali プロジェクトの SE 表の再録、
  AstroNode の SE 始点値の解説) とも一致する。
- 出典を確認できない方式は数値を推測で置かず、UNRESOLVED として
  登録し CALCULATION_UNAVAILABLE を返す (現時点で対象 4 方式は
  全て出典を確認できたため、UNRESOLVED 登録は空)。

真 / 平均の区別 (実測に基づく開示):
- 既存 vedic アダプタが返す swe.get_ayanamsa_ex_ut の値は真
  アヤナムシャ (章動 Δψ を含む) である。章動なしの平均値だけでは
  最大で約 17.5 秒角ずれることを実測し、Δψ を加えた形では
  1900〜2400 年のサンプル全点で 1 秒角以内に一致した (残差の主因は
  歳差モデルの差: IAU 2006 と Swiss の採る Vondrák 2011 系)。
  そのため既定は真アヤナムシャ (include_nutation=True) とし、
  平均アヤナムシャも選べるようにする。
- Lahiri の基準値については、インド暦改革委員会以来の定義
  (1956-03-21 に真アヤナムシャ = 23°15′00″、Indian Astronomical
  Ephemeris 由来) と整合する: 本実装の伝播でも同日に 23°15′ から
  1 秒角以内になることをテストで確認している。
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..models import CalculationStatus
from ..time.timescales import julian_centuries_tt
from .nutation import nutation_iau2006
from .precession import precession_angles

MODEL_ID = "inhouse_ayanamsa_v1"


@dataclass(frozen=True)
class AyanamsaDefinition:
    """アヤナムシャ方式の定義 (基準時点の平均アヤナムシャ)。"""

    name: str
    epoch_jd_tt: float          # 基準時点 (TT のユリウス日)
    value_at_epoch_deg: float   # 基準時点の平均アヤナムシャ (度)
    source: str                 # 定数の出典


@dataclass(frozen=True)
class AyanamsaResult:
    """アヤナムシャの計算結果。"""

    name: str
    value_deg: float | None        # 要求された真/平均の値
    mean_value_deg: float | None   # 平均アヤナムシャ (章動なし)
    includes_nutation: bool
    status: CalculationStatus
    definition: AyanamsaDefinition | None
    model_id: str = MODEL_ID
    notes: tuple[str, ...] = ()


# ---------------------------------------------------------------------------
# 定義済み方式 (出典明示可能なものだけ)
# ---------------------------------------------------------------------------
# 基準時点 JD 2415020.0 は 1900 年 Jan 0.5 (1899-12-31 12:00 TT)。
# JD 2433282.5 は 1950-01-01 00:00 TT。
_DEFINITIONS: dict[str, AyanamsaDefinition] = {
    "lahiri": AyanamsaDefinition(
        name="lahiri",
        epoch_jd_tt=2415020.0,
        value_at_epoch_deg=22.46047,
        source=(
            "Swiss Ephemeris 開発文書のアヤナムシャ初期値表 "
            "(Indian Astronomical Ephemeris 1989 由来。1956-03-21 に "
            "真アヤナムシャ 23°15′00″ となる定義と整合)"
        ),
    ),
    "raman": AyanamsaDefinition(
        name="raman",
        epoch_jd_tt=2415020.0,
        value_at_epoch_deg=21.01444,
        source=(
            "Swiss Ephemeris 開発文書のアヤナムシャ初期値表 "
            "(B. V. Raman 系。同文書では Robert Hand 経由の値と記載)"
        ),
    ),
    "krishnamurti": AyanamsaDefinition(
        name="krishnamurti",
        epoch_jd_tt=2415020.0,
        value_at_epoch_deg=22.363889,
        source=(
            "Swiss Ephemeris 開発文書のアヤナムシャ初期値表 "
            "(K. S. Krishnamurti、KP 占星術)"
        ),
    ),
    "fagan_bradley": AyanamsaDefinition(
        name="fagan_bradley",
        epoch_jd_tt=2433282.5,
        value_at_epoch_deg=24.042044,  # 24°02′31.36″
        source=(
            "Swiss Ephemeris 開発文書 §2.8.2 (1950-01-01 に "
            "24°02′31.36″)。原典は Fagan & Firebrace『Primer of "
            "Sidereal Astrology』第 II 章の Synetic Vernal Point "
            "定義 (1950.0 に SVP = 335°57′28.64″) と相補"
        ),
    ),
}

# 出典を確認できなかった方式の登録場所。ここに名前がある方式は
# 数値を推測で置かず CALCULATION_UNAVAILABLE を返す。
# 現時点では対象 4 方式すべて出典を確認できたため空。
_UNRESOLVED: dict[str, str] = {}


def defined_ayanamshas() -> tuple[str, ...]:
    """出典明示のうえ定義済みの方式名を返す。"""
    return tuple(_DEFINITIONS)


def unresolved_ayanamshas() -> dict[str, str]:
    """UNRESOLVED (出典未確認) として残した方式と理由を返す。"""
    return dict(_UNRESOLVED)


def definition_of(name: str) -> AyanamsaDefinition | None:
    """方式の定義 (定数と出典) を返す。未定義・未解決なら None。"""
    return _DEFINITIONS.get(name)


def ayanamsa(name: str, jd_tt: float, *,
             include_nutation: bool = True) -> AyanamsaResult:
    """指定方式のアヤナムシャ (度) を自作歳差の伝播で計算する。

    jd_tt は TT のユリウス日。include_nutation=True (既定) では
    真アヤナムシャ (章動 Δψ 込み、既存 vedic アダプタの
    get_ayanamsa_ex_ut と同じ流儀) を value_deg に返す。
    未知の方式名は ValueError、UNRESOLVED 登録の方式は
    CALCULATION_UNAVAILABLE の結果を返す。
    """
    if name in _UNRESOLVED:
        return AyanamsaResult(
            name=name,
            value_deg=None,
            mean_value_deg=None,
            includes_nutation=include_nutation,
            status=CalculationStatus.CALCULATION_UNAVAILABLE,
            definition=None,
            notes=(_UNRESOLVED[name],),
        )
    definition = _DEFINITIONS.get(name)
    if definition is None:
        raise ValueError(f"unknown ayanamsa: {name}")
    t = julian_centuries_tt(jd_tt)
    t0 = julian_centuries_tt(definition.epoch_jd_tt)
    delta_pa_deg = (
        precession_angles(t).p_a_arcsec - precession_angles(t0).p_a_arcsec
    ) / 3600.0
    mean_value = definition.value_at_epoch_deg + delta_pa_deg
    if include_nutation:
        nut = nutation_iau2006(t)
        value = mean_value + math.degrees(nut.dpsi_rad)
    else:
        value = mean_value
    return AyanamsaResult(
        name=name,
        value_deg=value,
        mean_value_deg=mean_value,
        includes_nutation=include_nutation,
        status=CalculationStatus.CALCULATED,
        definition=definition,
    )
