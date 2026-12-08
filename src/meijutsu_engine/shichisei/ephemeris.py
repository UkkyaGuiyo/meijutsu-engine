"""七政四余の天文計算アダプタ層。

七政・交点・遠地点の位置は western.ephemeris の SwissEphemerisAdapter
に委ねる (再利用)。ここでは二十八宿の距星位置、冬至の検出、紫気
(大統暦法) の計算を担う。

距星位置は swe.fixstar2_ut が必要とする恒星カタログ (sefstars.txt) を、
カタログデータ (constants の DeterminantStar.star_record) から一時
ディレクトリに生成して使う。本プロジェクト同梱の ephe/ には恒星
カタログが含まれないためである。生成したファイルの置き場所は
SwissEphemerisAdapter.fixed_star_position に渡し、惑星計算用の
エフェメリスパスはアダプタ側で復元される。
"""
from __future__ import annotations

import hashlib
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..western.ephemeris import SwissEphemerisAdapter
from .constants import (
    DeterminantStar,
    ZIQI_BASE_MANSION,
    ZIQI_DATONG_CYCLE_DAYS,
    ZIQI_DATONG_DAYS_PER_DEGREE,
    ZIQI_DATONG_EPOCH_YEAR,
    ZIQI_DATONG_YEAR_DAYS,
    ZIQI_DATONG_ZHIHOU_CE,
)


# ---------------------------------------------------------------------------
# 距星 (恒星) 位置
# ---------------------------------------------------------------------------
def _star_file_dir(catalog: tuple[DeterminantStar, ...]) -> Path:
    """カタログのレコードから sefstars.txt を用意し、そのディレクトリを返す。"""
    content = "\n".join(s.star_record for s in catalog) + "\n"
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
    directory = Path(tempfile.gettempdir()) / f"meijutsu_sefstars_{digest}"
    target = directory / "sefstars.txt"
    if not target.exists() or target.read_text(encoding="utf-8") != content:
        directory.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return directory


def determinant_star_longitudes(
    adapter: SwissEphemerisAdapter,
    jd_ut: float,
    catalog: tuple[DeterminantStar, ...],
) -> dict[str, float]:
    """対象日時の距星 28 星の黄経 (当日の真春分点基準) を宿名 → 度で返す。"""
    star_dir = str(_star_file_dir(catalog))
    longitudes: dict[str, float] = {}
    for star in catalog:
        pos = adapter.fixed_star_position(jd_ut, star.search_key, star_dir)
        longitudes[star.mansion] = pos.longitude
    return longitudes


# ---------------------------------------------------------------------------
# 冬至の検出 (紫気の大統暦法で使う)
# ---------------------------------------------------------------------------
def winter_solstice_jd(adapter: SwissEphemerisAdapter, year: int) -> float:
    """指定した暦年 (UT) の冬至 (太陽黄経 270 度) のユリウス日 (UT)。

    12 月 10 日〜31 日の範囲で二分法により求める。
    """
    lo = adapter.julian_day_ut(datetime(year, 12, 10, tzinfo=timezone.utc))
    hi = adapter.julian_day_ut(datetime(year, 12, 31, tzinfo=timezone.utc))

    def offset(jd: float) -> float:
        lon = adapter.body_position(jd, "sun").longitude
        return (lon - 270.0 + 180.0) % 360.0 - 180.0

    if not (offset(lo) < 0.0 < offset(hi)):
        raise RuntimeError(f"{year} 年の冬至を 12 月の範囲で検出できません")
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if offset(mid) < 0.0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def most_recent_winter_solstice(
    adapter: SwissEphemerisAdapter, jd_ut: float, approx_year: int
) -> tuple[float, int]:
    """jd_ut 以前で最も近い冬至を (ユリウス日, その冬至の暦年) で返す。

    approx_year は出生年 (民用時) で、候補は approx_year とその前年。
    冬至は常に 12 月にあるため、この 2 年分で必ず確定する。
    """
    solstice = winter_solstice_jd(adapter, approx_year)
    if solstice <= jd_ut:
        return solstice, approx_year
    return winter_solstice_jd(adapter, approx_year - 1), approx_year - 1


# ---------------------------------------------------------------------------
# 紫気 (大統暦法モデル)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ZiqiComputation:
    """紫気の大統暦法による計算の中間値と結果。"""

    theta_deg: float  # 箕宿初度からの進行角 (度)
    absolute_longitude_deg: float  # 絶対黄経 (度)
    cycle_position_days: float  # D: 周積内の位置 (日)
    delta_years: int  # ΔY = 冬至の年 − 1384
    delta_days: float  # Δt = 冬至から出生までの日数
    solstice_jd_ut: float  # 基準にした冬至のユリウス日 (UT)
    solstice_year: int
    base_star_longitude_deg: float  # 箕宿距星 (γ Sgr) の黄経
    speed_deg_per_day: float  # 度率から導かれる一様な進行速度 (1/28 度/日)


def ziqi_longitude_datong(
    adapter: SwissEphemerisAdapter,
    jd_ut: float,
    approx_year: int,
    determinant_longitudes: dict[str, float],
) -> ZiqiComputation:
    """大統暦法で紫気の絶対黄経を求める。

    D = (ΔY × 365.2425 + 至後策 8194.9623 + Δt) mod 周積 10227.179
    θ = D / 度率 28 (箕宿初度からの進行角)
    絶対黄経 = 箕宿距星の黄経 + θ
    定数は E.L.I.S. 調査 #09 の整理による。原典照合は未了。
    """
    solstice_jd, solstice_year = most_recent_winter_solstice(
        adapter, jd_ut, approx_year
    )
    delta_years = solstice_year - ZIQI_DATONG_EPOCH_YEAR
    delta_days = jd_ut - solstice_jd
    d = (
        delta_years * ZIQI_DATONG_YEAR_DAYS + ZIQI_DATONG_ZHIHOU_CE + delta_days
    ) % ZIQI_DATONG_CYCLE_DAYS
    theta = d / ZIQI_DATONG_DAYS_PER_DEGREE
    base = determinant_longitudes[ZIQI_BASE_MANSION]
    return ZiqiComputation(
        theta_deg=theta,
        absolute_longitude_deg=(base + theta) % 360.0,
        cycle_position_days=d,
        delta_years=delta_years,
        delta_days=delta_days,
        solstice_jd_ut=solstice_jd,
        solstice_year=solstice_year,
        base_star_longitude_deg=base,
        speed_deg_per_day=1.0 / ZIQI_DATONG_DAYS_PER_DEGREE,
    )
