"""時刻系の分離と相互変換 (Phase 0)。

E.L.I.S. 調査 #19 §6・§7 の設計: UTC / UT1 / TT / TDB を混同しない。
既存アダプタの julian_day_ut() のように UTC と UT1 を曖昧に扱うことは
しない (同 §10.1)。

- JD の算出は暦日からの純粋な算術 (Fliegel & Van Flandern の公式) で、
  時刻系そのものとは独立。
- UT1 ↔ TT は ΔT (delta_t.py) を経由する。
- UTC → TT は閏秒表 (TAI − UTC) + 32.184 秒を経由する。閏秒表は
  1972〜2017 年の実施分を保持し、それ以降は 37 秒のまま外挿する
  (その旨を結果に記録する)。1972 年より前は UTC が存在しないため、
  UTC ≈ UT1 として扱い不確かさを明示する。
- TDB − TT は周期項のみで最大約 1.7 ミリ秒。Fairhead & Bretagnon の
  級数の主要項で近似し、残差は ΔT の不確かさより十分小さい。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date

from ..models import CalculationStatus
from .delta_t import DeltaTResult, delta_t_for_year

J2000 = 2451545.0  # 2000-01-01 12:00 TT のユリウス日
DAYS_PER_JULIAN_CENTURY = 36525.0
SECONDS_PER_DAY = 86400.0


# ---------------------------------------------------------------------------
# 暦日とユリウス日
# ---------------------------------------------------------------------------

def jd_from_gregorian(
    year: int,
    month: int,
    day: int,
    hour: float = 0.0,
    minute: float = 0.0,
    second: float = 0.0,
) -> float:
    """グレゴリオ暦の日時からユリウス日を求める (時刻系に依らない算術)。

    返る JD は、入力した日時が属する時刻系における JD である。
    """
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    jdn = (
        day
        + (153 * m + 2) // 5
        + 365 * y
        + y // 4
        - y // 100
        + y // 400
        - 32045
    )
    day_fraction = (hour - 12.0) / 24.0 + minute / 1440.0 + second / SECONDS_PER_DAY
    return jdn + day_fraction


def gregorian_from_jd(jd: float) -> tuple[int, int, int, float]:
    """ユリウス日から (年, 月, 日, 日の小数部 [0,1)) を返す。

    Meeus の方法。JD 2299160.5 (1582-10-04) 以前はユリウス暦、
    以後はグレゴリオ暦として変換する。
    """
    z = math.floor(jd + 0.5)
    fraction = (jd + 0.5) - z
    a = z
    if z >= 2299161:
        alpha = math.floor((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - math.floor(alpha / 4)
    b = a + 1524
    c = math.floor((b - 122.1) / 365.25)
    d = math.floor(365.25 * c)
    e = math.floor((b - d) / 30.6001)
    day = b - d - math.floor(30.6001 * e)
    month = e - 1 if e < 14 else e - 13
    year = c - 4716 if month > 2 else c - 4715
    return int(year), int(month), int(day), fraction


def year_fraction_from_jd(jd: float) -> float:
    """JD から西暦の年 (小数) を求める。ΔT の区間選択に使う。"""
    year, _, _, _ = gregorian_from_jd(jd)
    jan1 = jd_from_gregorian(year, 1, 1, 12.0)
    next_jan1 = jd_from_gregorian(year + 1, 1, 1, 12.0)
    return year + (jd - jan1) / (next_jan1 - jan1)


def julian_centuries_tt(jd_tt: float) -> float:
    """J2000.0 からのユリウス世紀 (TT)。歳差・章動の時間引数。"""
    return (jd_tt - J2000) / DAYS_PER_JULIAN_CENTURY


def delta_t_for_jd(jd_ut1: float) -> DeltaTResult:
    """UT1 の JD に対する ΔT を返す。"""
    return delta_t_for_year(year_fraction_from_jd(jd_ut1))


# ---------------------------------------------------------------------------
# 閏秒 (TAI − UTC)
# ---------------------------------------------------------------------------

# (実施日, その日以降の TAI − UTC [秒])。1972〜2017 年の実施分。
_LEAP_SECOND_TABLE: tuple[tuple[date, int], ...] = tuple(
    (date(y, m, d), v)
    for (y, m, d), v in (
        ((1972, 1, 1), 10), ((1972, 7, 1), 11), ((1973, 1, 1), 12),
        ((1974, 1, 1), 13), ((1975, 1, 1), 14), ((1976, 1, 1), 15),
        ((1977, 1, 1), 16), ((1978, 1, 1), 17), ((1979, 1, 1), 18),
        ((1980, 1, 1), 19), ((1981, 7, 1), 20), ((1982, 7, 1), 21),
        ((1983, 7, 1), 22), ((1985, 7, 1), 23), ((1988, 1, 1), 24),
        ((1990, 1, 1), 25), ((1991, 1, 1), 26), ((1992, 7, 1), 27),
        ((1993, 7, 1), 28), ((1994, 7, 1), 29), ((1996, 1, 1), 30),
        ((1997, 7, 1), 31), ((1999, 1, 1), 32), ((2006, 1, 1), 33),
        ((2009, 1, 1), 34), ((2012, 7, 1), 35), ((2015, 7, 1), 36),
        ((2017, 1, 1), 37),
    )
)
_LEAP_TABLE_JD: tuple[tuple[float, int], ...] = tuple(
    (jd_from_gregorian(d.year, d.month, d.day), v) for d, v in _LEAP_SECOND_TABLE
)
_LEAP_TABLE_END_JD = jd_from_gregorian(2018, 1, 1)


def tai_minus_utc(jd_utc: float) -> tuple[int | None, bool]:
    """(TAI − UTC [秒], 表の外挿かどうか) を返す。

    1972 年より前は UTC の定義が異なるため None を返す。
    2017 年の最終実施分以降は 37 秒で外挿し、その旨を True で知らせる。
    """
    if jd_utc < _LEAP_TABLE_JD[0][0]:
        return None, False
    value = _LEAP_TABLE_JD[0][1]
    for start_jd, v in _LEAP_TABLE_JD:
        if jd_utc >= start_jd:
            value = v
        else:
            break
    return value, jd_utc >= _LEAP_TABLE_END_JD


# ---------------------------------------------------------------------------
# TDB − TT
# ---------------------------------------------------------------------------

# Fairhead & Bretagnon の TDB − TT 級数の主要項 (秒)。
# (振幅 [秒], 角速度 [rad/世紀], 位相 [rad])。残差は 10 マイクロ秒級。
_TDB_MINUS_TT_TERMS: tuple[tuple[float, float, float], ...] = (
    (0.001657, 628.3076, 6.2401),
    (0.000022, 575.3385, 4.2970),
    (0.000014, 1256.6152, 6.1969),
    (0.000005, 606.9777, 4.0212),
    (0.000005, 52.9691, 0.4444),
    (0.000002, 21.3299, 5.5431),
    (0.000001, 628.3076, 4.2490),
)


def tdb_minus_tt_seconds(jd_tt: float) -> float:
    """TDB − TT (秒)。周期項のみで、平均はゼロ。"""
    t = julian_centuries_tt(jd_tt)
    return sum(a * math.sin(w * t + p) for a, w, p in _TDB_MINUS_TT_TERMS)


# ---------------------------------------------------------------------------
# 時刻コンテキスト
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TimeScaleContext:
    """ある瞬間の各時刻系における JD をまとめたもの (調査 #19 §10.1)。

    導出できなかった時刻系は None。status は全体の確度を表す。
    """

    jd_utc: float | None
    jd_ut1: float | None
    jd_tt: float | None
    jd_tdb: float | None
    delta_t: DeltaTResult | None
    ut1_basis: str  # "delta_t_model" / "leap_second_table" / "utc_assumed_as_ut1"
    status: CalculationStatus
    notes: tuple[str, ...] = ()


def _context_from_ut1_known(jd_ut1: float, jd_utc: float | None, basis: str,
                             notes: list[str]) -> TimeScaleContext:
    dt = delta_t_for_jd(jd_ut1)
    if dt.value_seconds is None:
        return TimeScaleContext(
            jd_utc=jd_utc, jd_ut1=jd_ut1, jd_tt=None, jd_tdb=None,
            delta_t=dt, ut1_basis=basis, status=dt.status,
            notes=tuple(notes + [dt.note or "ΔT が適用範囲外です"]),
        )
    jd_tt = jd_ut1 + dt.value_seconds / SECONDS_PER_DAY
    jd_tdb = jd_tt + tdb_minus_tt_seconds(jd_tt) / SECONDS_PER_DAY
    return TimeScaleContext(
        jd_utc=jd_utc, jd_ut1=jd_ut1, jd_tt=jd_tt, jd_tdb=jd_tdb,
        delta_t=dt, ut1_basis=basis, status=dt.status, notes=tuple(notes),
    )


def context_from_ut1(jd_ut1: float) -> TimeScaleContext:
    """UT1 の JD から全時刻系のコンテキストを構築する。"""
    return _context_from_ut1_known(jd_ut1, None, "delta_t_model", [])


def context_from_utc(jd_utc: float) -> TimeScaleContext:
    """UTC の JD から全時刻系のコンテキストを構築する。

    閏秒表の範囲内 (1972〜2017 年の実施分) では TT を閏秒経由で厳密に
    求め、UT1 は ΔT モデルで差し引く。範囲外では UTC ≈ UT1 として扱い、
    その近似 (DUT1 は最大 0.9 秒) を状態と注記に残す。
    """
    tai_utc, extrapolated = tai_minus_utc(jd_utc)
    if tai_utc is None:
        ctx = _context_from_ut1_known(
            jd_utc, jd_utc, "utc_assumed_as_ut1",
            ["1972 年より前は UTC が存在しないため UTC ≈ UT1 として扱いました"],
        )
        if ctx.status is CalculationStatus.CALCULATED:
            return TimeScaleContext(
                jd_utc=ctx.jd_utc, jd_ut1=ctx.jd_ut1, jd_tt=ctx.jd_tt,
                jd_tdb=ctx.jd_tdb, delta_t=ctx.delta_t,
                ut1_basis=ctx.ut1_basis,
                status=CalculationStatus.CALCULATED_WITH_UNCERTAINTY,
                notes=ctx.notes,
            )
        return ctx
    jd_tt = jd_utc + (tai_utc + 32.184) / SECONDS_PER_DAY
    dt = delta_t_for_jd(jd_tt)  # ΔT の引数は UT1 と TT で実質同一
    notes: list[str] = []
    if extrapolated:
        notes.append(
            "閏秒表は 2017 年の実施分まで。以降は TAI − UTC = 37 秒で外挿しました"
        )
    if dt.value_seconds is None:
        return TimeScaleContext(
            jd_utc=jd_utc, jd_ut1=None, jd_tt=jd_tt, jd_tdb=None,
            delta_t=dt, ut1_basis="leap_second_table", status=dt.status,
            notes=tuple(notes + [dt.note or "ΔT が適用範囲外です"]),
        )
    jd_ut1 = jd_tt - dt.value_seconds / SECONDS_PER_DAY
    jd_tdb = jd_tt + tdb_minus_tt_seconds(jd_tt) / SECONDS_PER_DAY
    status = dt.status
    if extrapolated and status is CalculationStatus.CALCULATED:
        status = CalculationStatus.CALCULATED_WITH_UNCERTAINTY
    return TimeScaleContext(
        jd_utc=jd_utc, jd_ut1=jd_ut1, jd_tt=jd_tt, jd_tdb=jd_tdb,
        delta_t=dt, ut1_basis="leap_second_table", status=status,
        notes=tuple(notes),
    )


# ---------------------------------------------------------------------------
# 単純な変換
# ---------------------------------------------------------------------------

def tt_from_ut1(jd_ut1: float, delta_t_seconds: float) -> float:
    return jd_ut1 + delta_t_seconds / SECONDS_PER_DAY


def ut1_from_tt(jd_tt: float, delta_t_seconds: float) -> float:
    return jd_tt - delta_t_seconds / SECONDS_PER_DAY


def tdb_from_tt(jd_tt: float) -> float:
    return jd_tt + tdb_minus_tt_seconds(jd_tt) / SECONDS_PER_DAY


def tt_from_tdb(jd_tdb: float) -> float:
    # 周期項は最大 1.7 ミリ秒のため、1 回の反復で十分に収束する
    jd_tt = jd_tdb
    for _ in range(2):
        jd_tt = jd_tdb - tdb_minus_tt_seconds(jd_tt) / SECONDS_PER_DAY
    return jd_tt
