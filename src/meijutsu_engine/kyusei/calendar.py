"""九星気学の暦計算: 至 (冬至・夏至) と甲子切り替え日、日盤の解決。

日家九星は冬至・夏至そのものではなく、**至に最も近い甲子日** で
陽遁・陰遁を切り替える (園田 1930『干支九星閏解説』、調査 #07 §2-3):

- 冬至側の甲子日: 一白から陽遁開始 (星は順行)
- 夏至側の甲子日: 九紫から陰遁開始 (星は逆行)

甲子の選び方: 至の日 (JST の暦日) の干支番号を K (甲子=0) として、
K <= cutoff (初期値 29) なら至より前の甲子、K > cutoff なら次の甲子を
取る。境界を 28 とする方式もあり (癸巳=29 の扱いが 1 日ずれる)、
設定 ``kyusei_jiazi_cutoff`` で切り替える (調査 #07 §2-4)。

各遁は上元・中元・下元の各 60 日、計 180 日。通常は切り替え間隔が
180 日だが、太陽年とのずれの蓄積で間隔が 240 日になる場合があり、
その 60 日分が置閏として挿入される (園田 1930 方式)。置閏期間の
星の進行は単なる日数加算では再現できないため、状態遷移として
明示的に扱う (resolve_day の docstring 参照)。

至の瞬間は既存の節気基盤 (solar_terms) と同じバックエンド制で求める
(sxtwl があれば sxtwl、無ければ Meeus 近似)。冬至・夏至は 12 節では
ないため solar_terms.term_instant の対象外であり、本モジュールで
sxtwl の節気表 (jqIndex: 冬至=0 / 夏至=12) を直接引く。使用した
バックエンドは結果に必ず明示する。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import lru_cache

from .. import solar_terms
from ..chart import day_cycle_index
from ..config import MeijutsuConfig
from .constants import (
    DUN_DAYS,
    DUN_DIRECTION,
    DUN_START_STAR,
    DUN_YANG,
    DUN_YIN,
    GEN_DAYS,
    GEN_NAMES,
    GEN_START_STARS,
    LEAP_DAYS,
    LEAP_GAP_DAYS,
)

# sxtwl の節気インデックス (solar_terms の docstring 参照): 冬至=0 / 夏至=12
_JQ_WINTER_SOLSTICE = 0
_JQ_SUMMER_SOLSTICE = 12
# 近似バックエンド用: (太陽黄経, 概算月, 概算日)
_SOLSTICE_APPROX = {
    "winter": (270.0, 12, 22),
    "summer": (90.0, 6, 21),
}


def solstice_instant(year: int, kind: str, backend: str = "auto") -> datetime:
    """指定年の冬至 ("winter") / 夏至 ("summer") の瞬間 (JST, naive)。

    kind は "winter" (太陽黄経 270 度) / "summer" (同 90 度)。
    バックエンドは solar_terms と同じ解決規則 (auto/sxtwl/approx)。
    """
    if kind not in _SOLSTICE_APPROX:
        raise ValueError(f"unknown solstice kind: {kind}")
    if solar_terms.active_backend(backend) == "sxtwl":
        return _sxtwl_solstice_instant(year, kind)
    lon, m, d = _SOLSTICE_APPROX[kind]
    return solar_terms._approx_term_instant(year, lon, m, d)


@lru_cache(maxsize=None)
def _sxtwl_solstice_instant(year: int, kind: str) -> datetime:
    jq = _JQ_WINTER_SOLSTICE if kind == "winter" else _JQ_SUMMER_SOLSTICE
    sxtwl = solar_terms._load_sxtwl()
    # getJieQiByYear(y) は立春(y) 〜 立春(y+1) の節気列を返すため、
    # 暦年 year 内の至は y-1 / y の両方を走査して拾う。
    for y in (year - 1, year):
        for info in sxtwl.getJieQiByYear(y):
            if int(info.jqIndex) != jq:
                continue
            instant = solar_terms._sxtwl_jd_to_jst(float(info.jd))
            if instant.year == year:
                return instant
    raise RuntimeError(f"sxtwl solstice not found: year={year} kind={kind}")


def nearest_jiazi_switch(solstice_day: date, cutoff: int) -> date:
    """至の日 (JST 暦日) に最も近い甲子日を返す。

    至の日の干支番号 K (甲子=0) が cutoff 以下なら至より前の甲子日
    (至の日を含む)、cutoff より大きければ次の甲子日を取る。
    """
    k = day_cycle_index(solstice_day)
    if k <= cutoff:
        return solstice_day - timedelta(days=k)
    return solstice_day + timedelta(days=60 - k)


@dataclass(frozen=True)
class SwitchPoint:
    """陽遁・陰遁の切り替え点 (甲子日)。"""

    date: date            # 切り替え日 (甲子日)
    dun: str              # この日から始まる遁 ("yang" = 陽遁 / "yin" = 陰遁)
    solstice_date: date   # 対応する至の JST 暦日
    solstice_kind: str    # "winter" (冬至) / "summer" (夏至)


def _switch_points_for_years(
    years: range, backend: str, cutoff: int
) -> tuple[SwitchPoint, ...]:
    out: list[SwitchPoint] = []
    for y in years:
        for kind, dun in (("winter", DUN_YANG), ("summer", DUN_YIN)):
            sdate = solstice_instant(y, kind, backend).date()
            out.append(
                SwitchPoint(
                    date=nearest_jiazi_switch(sdate, cutoff),
                    dun=dun,
                    solstice_date=sdate,
                    solstice_kind=kind,
                )
            )
    out.sort(key=lambda s: s.date)
    return tuple(out)


@lru_cache(maxsize=None)
def _switch_points_cached(
    center_year: int, backend: str, cutoff: int
) -> tuple[SwitchPoint, ...]:
    """center_year の前後 2 年分の切り替え点 (時刻順、重複なし)。"""
    pts = _switch_points_for_years(
        range(center_year - 2, center_year + 3), backend, cutoff
    )
    seen: list[SwitchPoint] = []
    for p in pts:
        if not seen or seen[-1].date != p.date:
            seen.append(p)
    return tuple(seen)


def switch_points_around(d: date, config: MeijutsuConfig) -> tuple[SwitchPoint, ...]:
    """d の前後 (年単位で前後 2 年) の切り替え点を時刻順で返す。"""
    return _switch_points_cached(
        d.year, solar_terms.active_backend(config.solar_term_backend),
        config.kyusei_jiazi_cutoff,
    )


@dataclass(frozen=True)
class DayResolution:
    """1 日分の日家九星の解決結果 (日盤の中宮星と、その根拠)。"""

    date: date
    center_star: int          # 日盤の中宮星 (1..9)
    dun: str                  # "yang" / "yin" / "leap" (置閏期間)
    gen: str | None           # 上元/中元/下元。置閏期間は None
    gen_start_star: int | None  # その元の開始星 (置閏期間は None)
    switch_date: date         # 現在の遁の切り替え日 (甲子日)
    next_switch_date: date | None  # 次の切り替え日 (判明している場合)
    gap_days: int | None      # 切り替え間隔 (180 = 通常 / 240 = 置閏あり)
    days_from_switch: int     # 切り替え日からの経過日数 (切り替え日 = 0)
    leap_phase: str | None    # 置閏期間内のみ: "first" (旧遁継続) /
    #                           "duplicate" (甲午の重複日) / "second" (新遁方向)
    solar_term_backend: str   # 至の計算に使ったバックエンド ("sxtwl"/"approx")
    notes: tuple[str, ...] = ()


def _advance(star: int, direction: int, days: int) -> int:
    """star から direction 方向へ days 日進めた星 (1..9 で循環)。"""
    return ((star - 1 + direction * days) % 9) + 1


def resolve_day(d: date, config: MeijutsuConfig | None = None) -> DayResolution:
    """日付 d の日家九星 (日盤の中宮星) を園田 1930 方式で解決する。

    進行規則:
    - 通常期間 (切り替え間隔 180 日): 切り替え日から遁の方向へ毎日
      ±1 ずつ進む。三元 (各 60 日) の開始星はこの連続進行と一致する。
    - 置閏期間 (切り替え間隔 240 日): 旧遁が 180 日進んだ後、60 日の
      閏が挿入される。閏の構造 (園田 1930 方式、調査 #07 §2-5):
        * 最初の 30 日: 旧遁の方向のまま進行を継続する
          (甲子日に旧遁の開始星へ戻ったところから始まる)
        * 31 日目 (甲午日): 前日と同じ星を重複させる
        * 残りの 29 日: 新遁の方向へ進む
        * 次の甲子日: 新遁の上元が開始星から始まる
      例 (夏至側): 甲子・一白 -> (陽遁継続) -> 癸巳・三碧 ->
      甲午・三碧 (重複) -> (陰遁方向へ) 二黒・一白・九紫... ->
      次の甲子・九紫から陰遁上元。
    - 切り替え間隔が 180 / 240 のどちらでもない場合は、仕様の前提が
      崩れているため推測で埋めず明示エラーにする。
    """
    config = config or MeijutsuConfig()
    backend = solar_terms.active_backend(config.solar_term_backend)
    points = switch_points_around(d, config)
    idx = None
    for i, p in enumerate(points):
        if p.date <= d:
            idx = i
        else:
            break
    if idx is None:
        raise RuntimeError(f"no switch point found on or before {d}")
    current = points[idx]
    next_point = points[idx + 1] if idx + 1 < len(points) else None
    offset = (d - current.date).days
    start_star = DUN_START_STAR[current.dun]
    direction = DUN_DIRECTION[current.dun]
    gap = (next_point.date - current.date).days if next_point else None
    notes: list[str] = []

    if gap is not None and gap not in (DUN_DAYS, LEAP_GAP_DAYS):
        raise RuntimeError(
            f"unsupported switch gap {gap} days at {current.date} "
            "(園田方式の前提は 180 日または置閏込み 240 日)"
        )

    if gap == LEAP_GAP_DAYS and offset >= DUN_DAYS:
        # 置閏期間 (切り替え日から 180 日目〜239 日目)
        t = offset - DUN_DAYS  # 0..59
        new_direction = -direction
        if t < 30:
            star = _advance(start_star, direction, offset)
            phase = "first"
        else:
            dup_star = _advance(start_star, direction, DUN_DAYS + 29)
            if t == 30:
                star = dup_star
                phase = "duplicate"
            else:
                star = _advance(dup_star, new_direction, t - 30)
                phase = "second"
        notes.append(
            "置閏期間 (園田 1930 方式): 旧遁を 180 日進めた後、60 日の閏を挿入。"
            "前半 30 日は旧遁の方向を継続し、甲午日に同じ星を重複させてから"
            "新遁の方向へ進む"
        )
        return DayResolution(
            date=d,
            center_star=star,
            dun="leap",
            gen=None,
            gen_start_star=None,
            switch_date=current.date,
            next_switch_date=next_point.date if next_point else None,
            gap_days=gap,
            days_from_switch=offset,
            leap_phase=phase,
            solar_term_backend=backend,
            notes=tuple(notes),
        )

    gen_index = offset // GEN_DAYS
    if gen_index > 2:  # 次の切り替え点が範囲外で gap 不明の場合の保険
        gen_index = 2
    gen_start = GEN_START_STARS[current.dun][gen_index]
    star = _advance(start_star, direction, offset)
    return DayResolution(
        date=d,
        center_star=star,
        dun=current.dun,
        gen=GEN_NAMES[gen_index],
        gen_start_star=gen_start,
        switch_date=current.date,
        next_switch_date=next_point.date if next_point else None,
        gap_days=gap,
        days_from_switch=offset,
        leap_phase=None,
        solar_term_backend=backend,
        notes=tuple(notes),
    )
