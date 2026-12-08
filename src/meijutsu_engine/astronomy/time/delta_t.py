"""ΔT = TT − UT1 のモデル (Phase 0)。

出典: Espenak & Meeus, Five Millennium Canon of Solar Eclipses
(NASA, 2006) の区分多項式。NASA eclipse サイトの "Polynomial Expressions
for Delta T" が原典で、R.H. van Gent (ユトレヒト大学) の Delta T ページに
転載された式と、Astronomical Almanac の観測値テーブルで照合した
(2026-12-06 取得)。多項式は u = (年 − 基準年) / 100 の形で原典どおりに
保持する。

範囲と正直な開示:
- 1800〜1961 年: 観測値への当てはめ (NASA の区分多項式)。
- 1962〜2005 年: 同じく観測値への当てはめ区間 (1961〜1986 / 1986〜2005)。
- 2005〜2050 年: Espenak の「将来予測」多項式。2005 年以降の実測 ΔT とは
  徐々にずれる (2020 年時点で予測約 71.6 秒に対し実測約 69.4 秒)。
  そのためこの区間は sigma を大きめに取り、状態を
  CALCULATED_WITH_UNCERTAINTY とする。IERS EOP の実測データを同梱する
  設計にはしていない (eop.py はインターフェースのみ)。
- 2050〜2150 年: 接続多項式。2150〜2399 年: ΔT = −20 + 32u²
  (u = (年 − 1820)/100)。E.L.I.S. 調査 #19 §7.3 の指定どおり。
- 将来の sigma は、Huber のモデルに基づく NASA の推定 (調査 #19 §7.4:
  2399 年で約 427 秒 = 1σ) にアンカーした二次式で近似する当エンジンの
  モデル値であり、実測値ではない。sigma が 60 秒以上になる年代は
  時刻系の不確かさが支配的として TIME_SCALE_UNCERTAIN を返す
  (調査 #19 §7.4: 2399 年では月の位置で約 3.9 分角、地球回転角で
  約 1.78 度の不確かさに相当する)。
- 1800 年より前・2400 年以降は適用範囲外として OUT_OF_RANGE を返し、
  値で誤魔化さない。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..models import CalculationStatus

# (開始年, 終了年 [排他], 基準年, 係数 [u の昇冪], モデル ID, sigma [秒])
# 係数は Espenak & Meeus (2006) の u = (年 - 基準年)/100 形式。
_SEGMENTS: tuple[tuple[float, float, float, tuple[float, ...], str, float], ...] = (
    (1800.0, 1860.0, 1800.0,
     (13.72, -33.2447, 68.612, 4111.6, -37436.0, 121272.0, -169900.0, 87500.0),
     "espenak_meeus_2006:fit_1800_1860", 1.5),
    (1860.0, 1900.0, 1860.0,
     (7.62, 57.37, -2517.54, 16806.68, -44736.24, 1.0 / 0.0000233174),
     "espenak_meeus_2006:fit_1860_1900", 1.0),
    (1900.0, 1920.0, 1900.0,
     (-2.79, 149.4119, -598.939, 6196.6, -19700.0),
     "espenak_meeus_2006:fit_1900_1920", 1.0),
    (1920.0, 1941.0, 1920.0,
     (21.20, 84.493, -761.00, 2093.6),
     "espenak_meeus_2006:fit_1920_1941", 1.0),
    (1941.0, 1961.0, 1950.0,
     (29.07, 40.7, -1.0 / 0.0233, 1.0 / 0.002547),
     "espenak_meeus_2006:fit_1941_1961", 1.0),
    (1961.0, 1986.0, 1975.0,
     (45.45, 106.7, -1.0 / 0.026, -1.0 / 0.000718),
     "espenak_meeus_2006:fit_1961_1986", 0.5),
    (1986.0, 2005.0, 2000.0,
     (63.86, 33.45, -603.74, 1727.5, 65181.4, 237359.9),
     "espenak_meeus_2006:fit_1986_2005", 0.5),
    (2005.0, 2050.0, 2000.0,
     (62.92, 32.217, 55.89),
     "espenak_meeus_2006:prediction_2005_2050", 2.5),
    (2050.0, 2150.0, 1820.0,
     (-205.72, 56.28, 32.0),
     "espenak_meeus_2006:prediction_2050_2150", 2.5),
    (2150.0, 2400.0, 1820.0,
     (-20.0, 0.0, 32.0),
     "espenak_meeus_2006:prediction_after_2150", 2.5),
)

_RANGE_START = 1800.0
_RANGE_END = 2400.0
# 将来 sigma のアンカー: 2399 年で 427 秒 (調査 #19 §7.4、NASA/Huber 推定)
_FUTURE_SIGMA_ANCHOR_YEAR = 2399.0
_FUTURE_SIGMA_ANCHOR_VALUE = 427.0
_FUTURE_SIGMA_PIVOT_YEAR = 2020.0
_TIME_SCALE_UNCERTAIN_SIGMA = 60.0


@dataclass(frozen=True)
class DeltaTResult:
    """ΔT の計算結果。value_seconds が None の場合は計算不能。"""

    value_seconds: float | None
    sigma_seconds: float | None  # 推定標準誤差 (1σ)
    model_id: str
    status: CalculationStatus
    note: str = ""


def _future_sigma(year: float) -> float:
    """将来予測区間の sigma (秒)。2399 年 = 427 秒に較正した二次式。"""
    span = _FUTURE_SIGMA_ANCHOR_YEAR - _FUTURE_SIGMA_PIVOT_YEAR
    return _FUTURE_SIGMA_ANCHOR_VALUE * ((year - _FUTURE_SIGMA_PIVOT_YEAR) / span) ** 2


def delta_t_for_year(year: float) -> DeltaTResult:
    """西暦年 (小数可) に対する ΔT を返す。範囲外は OUT_OF_RANGE。"""
    if not (_RANGE_START <= year < _RANGE_END):
        return DeltaTResult(
            value_seconds=None,
            sigma_seconds=None,
            model_id="espenak_meeus_2006",
            status=CalculationStatus.OUT_OF_RANGE,
            note=f"ΔT モデルの適用範囲は 1800〜2399 年です (year={year})",
        )
    for start, end, base, coeffs, model_id, sigma in _SEGMENTS:
        if start <= year < end:
            u = (year - base) / 100.0
            value = 0.0
            for c in reversed(coeffs):
                value = value * u + c
            if year > 2005.0:
                sigma = max(sigma, _future_sigma(year))
            if sigma >= _TIME_SCALE_UNCERTAIN_SIGMA:
                status = CalculationStatus.TIME_SCALE_UNCERTAIN
            elif year > 2005.0:
                status = CalculationStatus.CALCULATED_WITH_UNCERTAINTY
            else:
                status = CalculationStatus.CALCULATED
            note = ""
            if 2005.0 < year < 2027.0:
                note = (
                    "2005〜2050 区間は Espenak の将来予測多項式であり、"
                    "実測 ΔT から最大で約 2.5 秒ずれる (IERS EOP は未同梱)"
                )
            return DeltaTResult(
                value_seconds=value,
                sigma_seconds=sigma,
                model_id=model_id,
                status=status,
                note=note,
            )
    raise AssertionError("segment table is not exhaustive")  # pragma: no cover
