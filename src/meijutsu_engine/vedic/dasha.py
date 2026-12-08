"""ヴィムショッタリ・ダシャー (Phase 18)。

E.L.I.S. 調査 #05 §5 の仕様に基づく時間軸エンジン。出生時の月の
ナクシャトラの支配惑星から開始し、Ketu 7・Venus 20・Sun 6・Moon 10・
Mars 7・Rahu 18・Jupiter 16・Saturn 19・Mercury 17 (合計 120 年) の
順序で循環する (constants.DASHA_ORDER / DASHA_YEARS)。

流派分岐は設定化する (推測で単一方式に決めない):
- 出生時の残量の按分方式 (設定 vedic_dasha_balance_method):
  - "angle" (角度比例法・初期値): ナクシャトラ内の月の経過割合
    f = 経過角度 / 13 度 20 分 を使い、残量 = 支配惑星の年数 × (1 − f)。
  - "time" (時間比例法): 月がそのナクシャトラに入ってから出るまでの
    実時間で按分する。月の角速度は一定でないため、両方式は完全には
    一致しない (同 §5-2)。パラシャラ本文との照合用に必須とされた方式。
- 1 年の長さ (設定 vedic_dasha_year_model): 統一された実装慣行が無い
  ため、365.25 日 (初期値) / 360 日 / 365.2425 日 / 暦年 を切り替える
  (同 §5-3)。暦年方式は単純な日数乗算ではなく、暦上の年数加算として
  実装する (端数年は、加算先の暦年の実日数に対する割合として扱う。
  これは実装上の取り決めであり、モジュールの docstring に明記する)。

開始日時は出生時刻そのものから起算し、日付への丸めはしない (同 §5-5)。
内部計算は UTC の連続した日時で保持し、各階層の期間を独立して
丸めない (累積誤差を作らない)。

階層は 5 階層 (マハー / アンタル / プラティヤンタル / スークシュマ /
プラーナ) まで、各階層で同じ按分規則を再帰適用する (同 §5-4):
下位期間の長さ = 親期間の年数 × 対象惑星の年数 / 120 で、開始は
親惑星から同じ順序で進む。

解釈は返さない。本モジュールは期間の展開と引き当てまでであり、
ダシャーの意味付け・吉凶は扱わない。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Iterator

from ..config import MeijutsuConfig
from .chart import VedicChart
from .constants import DASHA_ORDER, DASHA_TOTAL_YEARS, DASHA_YEARS
from .ephemeris import SiderealEphemerisAdapter

# 階層名 (レベル 1..5)
DASHA_LEVEL_NAMES = (
    "mahadasha",
    "antardasha",
    "pratyantardasha",
    "sookshma_dasha",
    "prana_dasha",
)
MAX_DASHA_LEVEL = len(DASHA_LEVEL_NAMES)

# 日数換算する年モデル (暦年方式は年数加算のためここには入れない)
_YEAR_MODEL_DAYS = {
    "julian_365_25": 365.25,
    "savana_360": 360.0,
    "gregorian_365_2425": 365.2425,
}

# ナクシャトラ 1 区画の幅 (度) = 13 度 20 分
NAKSHATRA_SPAN_DEGREES = 40.0 / 3.0


# ---------------------------------------------------------------------------
# 年モデルの換算
# ---------------------------------------------------------------------------


def _shift_years(dt: datetime, years: int) -> datetime:
    """暦年を加算する (2 月 29 日は非うるう年では 2 月 28 日にする)。"""
    try:
        return dt.replace(year=dt.year + years)
    except ValueError:
        # 2/29 -> 2/28 (非うるう年に同日が存在しない場合の取り決め)
        return dt.replace(year=dt.year + years, day=28)


def add_years(start: datetime, years: float, year_model: str) -> datetime:
    """開始日時に「年数」を年モデルに従って加算した日時を返す。

    日数換算モデルでは years × 日数 を timedelta として加える。
    暦年モデルでは整数年は暦上の年数加算とし、端数年は加算先の
    暦年 (その 1 年間) の実日数に対する割合として加える。
    """
    if year_model in _YEAR_MODEL_DAYS:
        return start + timedelta(days=years * _YEAR_MODEL_DAYS[year_model])
    if year_model == "calendar_year":
        whole = int(math.floor(years))
        frac = years - whole
        base = _shift_years(start, whole)
        if frac == 0.0:
            return base
        nxt = _shift_years(base, 1)
        return base + (nxt - base) * frac
    raise ValueError(f"unknown dasha year model: {year_model}")


def _next_lord(lord: str) -> str:
    return DASHA_ORDER[(DASHA_ORDER.index(lord) + 1) % len(DASHA_ORDER)]


def _lord_sequence(start_lord: str) -> list[str]:
    """start_lord から始まる 9 惑星の循環順序を返す。"""
    i = DASHA_ORDER.index(start_lord)
    return [DASHA_ORDER[(i + k) % len(DASHA_ORDER)] for k in range(len(DASHA_ORDER))]


# ---------------------------------------------------------------------------
# 出生時の残量 (バランス)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DashaBalance:
    """出生時点で進行中のマハーダシャーの残量。"""

    starting_lord: str            # 出生時の月のナクシャトラの支配惑星
    nakshatra_index: int
    nakshatra_name: str
    fraction_elapsed: float       # ナクシャトラ内の経過割合 (0..1)
    balance_years: float          # 最初のマハーダシャーの残量 (年)
    method: str                    # "angle" / "time"
    nakshatra_entry: datetime | None = None  # 時間比例法のみ: 月の入宿時刻 (UTC)
    nakshatra_exit: datetime | None = None   # 時間比例法のみ: 月の出宿時刻 (UTC)

    def as_dict(self) -> dict:
        return {
            "starting_lord": self.starting_lord,
            "nakshatra_index": self.nakshatra_index,
            "nakshatra_name": self.nakshatra_name,
            "fraction_elapsed": self.fraction_elapsed,
            "balance_years": self.balance_years,
            "method": self.method,
            "nakshatra_entry": (
                self.nakshatra_entry.isoformat() if self.nakshatra_entry else None
            ),
            "nakshatra_exit": (
                self.nakshatra_exit.isoformat() if self.nakshatra_exit else None
            ),
        }


def _time_fraction(
    adapter: SiderealEphemerisAdapter,
    jd_birth: float,
    moon_longitude: float,
    degree_in_nakshatra: float,
) -> tuple[float, float, float]:
    """時間比例法の経過割合と、入宿・出宿のユリウス日を返す。

    月のアンラップ黄経がナクシャトラ境界と一致する時刻を、刻み探索で
    挟んでから二分法で求める。月は逆行しないため、出生前後の
    約 1.2 日の範囲に境界は必ず収まる。
    """

    def unwrapped(jd: float) -> float:
        lon = adapter.body_position(jd, "moon").longitude
        return moon_longitude + ((lon - moon_longitude + 180.0) % 360.0) - 180.0

    target_lo = moon_longitude - degree_in_nakshatra
    target_hi = moon_longitude + (NAKSHATRA_SPAN_DEGREES - degree_in_nakshatra)

    if degree_in_nakshatra == 0.0:
        jd_entry = jd_birth
    else:
        step = 0.02  # 約 29 分刻み
        jd_lo = jd_birth
        for _ in range(1000):
            jd_lo -= step
            if unwrapped(jd_lo) <= target_lo:
                break
        else:  # pragma: no cover - 月の運動からは到達しない
            raise AssertionError("nakshatra entry not bracketed")
        lo, hi = jd_lo, jd_birth  # unwrapped(lo) <= target_lo < unwrapped(hi)
        for _ in range(80):
            mid = (lo + hi) / 2.0
            if unwrapped(mid) <= target_lo:
                lo = mid
            else:
                hi = mid
        jd_entry = (lo + hi) / 2.0

    step = 0.02
    jd_hi = jd_birth
    for _ in range(1000):
        jd_hi += step
        if unwrapped(jd_hi) >= target_hi:
            break
    else:  # pragma: no cover - 月の運動からは到達しない
        raise AssertionError("nakshatra exit not bracketed")
    lo, hi = jd_birth, jd_hi  # unwrapped(lo) < target_hi <= unwrapped(hi)
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if unwrapped(mid) >= target_hi:
            hi = mid
        else:
            lo = mid
    jd_exit = (lo + hi) / 2.0

    fraction = (jd_birth - jd_entry) / (jd_exit - jd_entry)
    return fraction, jd_entry, jd_exit


def _make_adapter(chart: VedicChart, config: MeijutsuConfig) -> SiderealEphemerisAdapter:
    ephe_path = (
        config.vedic_ephe_path
        if config.vedic_ephe_path is not None
        else config.western_ephe_path
    )
    return SiderealEphemerisAdapter(ephe_path, config.vedic_ayanamsha)


def dasha_balance(
    chart: VedicChart,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SiderealEphemerisAdapter | None = None,
) -> DashaBalance:
    """出生時の月のナクシャトラから、ダシャーの開始惑星と残量を求める。

    角度比例法 (初期値) はエフェメリスを必要としない。時間比例法は
    月の入宿・出宿時刻の探索にアダプタを使う (adapter を渡さない場合は
    設定から生成する)。
    """
    config = config or MeijutsuConfig()
    moon = chart.grahas["moon"]
    nak = moon.nakshatra
    lord = nak.lord
    total_years = float(DASHA_YEARS[lord])
    method = config.vedic_dasha_balance_method

    if method == "angle":
        fraction = nak.degree_in_nakshatra / NAKSHATRA_SPAN_DEGREES
        return DashaBalance(
            starting_lord=lord,
            nakshatra_index=nak.index,
            nakshatra_name=nak.name,
            fraction_elapsed=fraction,
            balance_years=total_years * (1.0 - fraction),
            method=method,
        )

    # 時間比例法
    adapter = adapter or _make_adapter(chart, config)
    fraction, jd_entry, jd_exit = _time_fraction(
        adapter, chart.julian_day, moon.longitude, nak.degree_in_nakshatra
    )
    birth = chart.utc_datetime
    entry_dt = birth + timedelta(days=jd_entry - chart.julian_day)
    exit_dt = birth + timedelta(days=jd_exit - chart.julian_day)
    return DashaBalance(
        starting_lord=lord,
        nakshatra_index=nak.index,
        nakshatra_name=nak.name,
        fraction_elapsed=fraction,
        balance_years=total_years * (1.0 - fraction),
        method=method,
        nakshatra_entry=entry_dt,
        nakshatra_exit=exit_dt,
    )


# ---------------------------------------------------------------------------
# 期間
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DashaPeriod:
    """ダシャーの 1 期間。内部計算では日付を丸めない。"""

    level: int          # 1..5
    lord: str
    start: datetime     # UTC (aware)
    end: datetime       # UTC (aware)
    years: float        # この期間の長さ (年単位)

    @property
    def level_name(self) -> str:
        return DASHA_LEVEL_NAMES[self.level - 1]

    def contains(self, when: datetime) -> bool:
        return self.start <= when < self.end

    def as_dict(self) -> dict:
        return {
            "level": self.level,
            "level_name": self.level_name,
            "lord": self.lord,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "years": self.years,
        }


def _iter_mahadashas(
    balance: DashaBalance, birth: datetime, year_model: str
) -> Iterator[DashaPeriod]:
    """出生時点からマハーダシャーを順に生成する (最初の期間は残量分)。"""
    lord = balance.starting_lord
    years = balance.balance_years
    start = birth
    while True:
        end = add_years(start, years, year_model)
        yield DashaPeriod(level=1, lord=lord, start=start, end=end, years=years)
        lord = _next_lord(lord)
        years = float(DASHA_YEARS[lord])
        start = end


def mahadasha_periods(
    chart: VedicChart,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SiderealEphemerisAdapter | None = None,
) -> tuple[DashaPeriod, ...]:
    """出生から 120 年分を覆うマハーダシャーの列を返す。

    最初の期間は出生時の残量、以降は配分表の全期間が続く。列の合計が
    120 年以上になる最初の期間までを含み、最後の期間は切り捨てない
    (期間の途中で打ち切らない)。
    """
    config = config or MeijutsuConfig()
    balance = dasha_balance(chart, config, adapter=adapter)
    birth = chart.utc_datetime
    limit = add_years(birth, float(DASHA_TOTAL_YEARS), config.vedic_dasha_year_model)
    periods: list[DashaPeriod] = []
    for period in _iter_mahadashas(balance, birth, config.vedic_dasha_year_model):
        periods.append(period)
        if period.end >= limit:
            break
    return tuple(periods)


def subdivide_period(
    period: DashaPeriod,
    config: MeijutsuConfig | None = None,
) -> tuple[DashaPeriod, ...]:
    """期間を 1 階層下の 9 期間に按分する (同 §5-4 の再帰規則)。

    下位期間の長さ = 親期間の年数 × 対象惑星の年数 / 120。開始は
    親惑星から同じ順序で進む。境界は親期間の開始からの累積年数で
    求め、各期間を独立して丸めない。
    """
    config = config or MeijutsuConfig()
    if period.level >= MAX_DASHA_LEVEL:
        raise ValueError(
            f"level {period.level} ({period.level_name}) は最下位のため分割できません"
        )
    model = config.vedic_dasha_year_model
    result: list[DashaPeriod] = []
    cumulative = 0.0
    for sub_lord in _lord_sequence(period.lord):
        sub_years = period.years * DASHA_YEARS[sub_lord] / float(DASHA_TOTAL_YEARS)
        start = add_years(period.start, cumulative, model)
        cumulative += sub_years
        end = add_years(period.start, cumulative, model)
        result.append(
            DashaPeriod(
                level=period.level + 1,
                lord=sub_lord,
                start=start,
                end=end,
                years=sub_years,
            )
        )
    return tuple(result)


def dasha_at(
    chart: VedicChart,
    when: datetime,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SiderealEphemerisAdapter | None = None,
    depth: int = MAX_DASHA_LEVEL,
) -> tuple[DashaPeriod, ...]:
    """指定日時に有効なダシャーの階層 (マハーから depth 階層まで) を返す。

    when は aware な日時 (UTC 以外のタイムゾーンでもよい)。出生前の
    日時は指定できない。期間の境界ちょうどの日時は、次の期間に属する
    (開始を含み終了を含まない)。
    """
    config = config or MeijutsuConfig()
    if not 1 <= depth <= MAX_DASHA_LEVEL:
        raise ValueError(f"depth は 1..{MAX_DASHA_LEVEL} で指定してください: {depth}")
    if when.tzinfo is None:
        raise ValueError("when must be timezone-aware")
    when_utc = when.astimezone(timezone.utc)
    birth = chart.utc_datetime
    if when_utc < birth:
        raise ValueError("出生前の日時は指定できません")
    balance = dasha_balance(chart, config, adapter=adapter)
    current: DashaPeriod | None = None
    for period in _iter_mahadashas(balance, birth, config.vedic_dasha_year_model):
        if period.contains(when_utc):
            current = period
            break
    assert current is not None  # 生成器は無限に続くため必ず見つかる
    chain = [current]
    while len(chain) < depth:
        subs = subdivide_period(chain[-1], config)
        nxt = next(s for s in subs if s.contains(when_utc))
        chain.append(nxt)
    return tuple(chain)


# ---------------------------------------------------------------------------
# 統合
# ---------------------------------------------------------------------------


@dataclass
class VimshottariDasha:
    """ヴィムショッタリ・ダシャーの計算結果一式。"""

    balance: DashaBalance
    mahadashas: tuple[DashaPeriod, ...]
    balance_method: str
    year_model: str
    birth_utc: datetime
    notes: tuple[str, ...] = ()
    metadata: dict = field(default_factory=dict)

    def at(
        self,
        when: datetime,
        config: MeijutsuConfig | None = None,
        *,
        depth: int = MAX_DASHA_LEVEL,
    ) -> tuple[DashaPeriod, ...]:
        """この結果に含まれるマハーダシャーの範囲内で階層を引く。

        範囲外 (出生前・生成済み期間の終了後) は明示エラーにする。
        範囲に制限の無い引き当ては dasha_at を使うこと。
        """
        config = config or MeijutsuConfig()
        if not 1 <= depth <= MAX_DASHA_LEVEL:
            raise ValueError(
                f"depth は 1..{MAX_DASHA_LEVEL} で指定してください: {depth}"
            )
        if when.tzinfo is None:
            raise ValueError("when must be timezone-aware")
        when_utc = when.astimezone(timezone.utc)
        current: DashaPeriod | None = None
        for period in self.mahadashas:
            if period.contains(when_utc):
                current = period
                break
        if current is None:
            raise ValueError(
                "指定日時は生成済みのマハーダシャー範囲外です "
                "(範囲を広げる場合は dasha_at を使ってください)"
            )
        chain = [current]
        while len(chain) < depth:
            subs = subdivide_period(chain[-1], config)
            nxt = next(s for s in subs if s.contains(when_utc))
            chain.append(nxt)
        return tuple(chain)

    def as_dict(self) -> dict:
        return {
            "balance": self.balance.as_dict(),
            "mahadashas": [p.as_dict() for p in self.mahadashas],
            "balance_method": self.balance_method,
            "year_model": self.year_model,
            "birth_utc": self.birth_utc.isoformat(),
            "notes": list(self.notes),
            "metadata": dict(self.metadata),
        }


def build_vimshottari(
    chart: VedicChart,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SiderealEphemerisAdapter | None = None,
) -> VimshottariDasha:
    """出生チャートからヴィムショッタリ・ダシャー (残量 + マハーダシャー列) を作る。"""
    config = config or MeijutsuConfig()
    balance = dasha_balance(chart, config, adapter=adapter)
    periods = mahadasha_periods(chart, config, adapter=adapter)
    notes = [
        "ダシャーは出生時刻そのものから起算し、日付への丸めはしない",
        f"残量の按分方式: {balance.method} / 1 年の長さ: {config.vedic_dasha_year_model}",
    ]
    if balance.method == "time":
        notes.append(
            "時間比例法: 月の入宿・出宿時刻をエフェメリスで探索して按分した "
            "(角度比例法とは完全には一致しない)"
        )
    return VimshottariDasha(
        balance=balance,
        mahadashas=periods,
        balance_method=balance.method,
        year_model=config.vedic_dasha_year_model,
        birth_utc=chart.utc_datetime,
        notes=tuple(notes),
        metadata={
            "ayanamsha_mode": chart.ayanamsha_mode,
            "node_type": chart.node_type,
            "moon_nakshatra": chart.grahas["moon"].nakshatra.name,
        },
    )
