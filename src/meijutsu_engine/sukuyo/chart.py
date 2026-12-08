"""宿曜占星術の本命宿・日宿の算出 (Phase 20・sukuyo/chart.py)。

基本方式 (E.L.I.S. 調査 #06 の初期採用):
- 生年月日を日本式旧暦 (lunisolar.py の再構成) へ変換し、
  本命宿 = (月初宿 index + 旧暦日 - 1) mod 27 で求める。
  月初宿テーブルは設定 sukuyo_month_table_profile で切り替える
  ("jp27_standard" = 国立天文台の配当表 / "jp27_variant_a" = 別表)。
- 閏月は同番号の通常月と同じ月初宿を使う。これは現代の慣行であり、
  原典の規則ではない (結果の notes に明示する)。
- 日宿も同じ計算で、対象日を旧暦変換して同じ式を適用する。

別プロファイル (初期採用ではない):
- 月位置方式: 出生時の月のサイデリアル黄経からナクシャトラを求め、
  J = (N - 2) mod 27 で日本式 index へ変換する (インド占星術 #05 の
  基盤を再利用)。旧暦方式とは結果が食い違う場合があり、どちらが
  正しいとは言わない (方式の違いとして結果に記録する)。
- 時刻不明時は月位置方式では候補が複数になり得るため、その日の
  範囲で候補を併記する。

入力の扱い:
- 入力日付が旧暦か新暦か不明な場合は自動判別しない。
  candidates_for_ambiguous_date が両解釈の候補を返す。
- 旧暦で直接入力する場合は閏月フラグを受け取る
  (honmyo_from_lunar)。本命宿は旧暦の月日だけで決まるため、
  旧暦入力では暦変換を経由しない。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..config import MeijutsuConfig
from ..vedic.chart import nakshatra_of
from ..vedic.ephemeris import SiderealEphemerisAdapter
from ..western.chart import local_to_utc
from .constants import MANSIONS
from .lunisolar import LunarDate, LunisolarCalendar, default_calendar

JST = ZoneInfo("Asia/Tokyo")


def mansion_index(lunar_month: int, lunar_day: int, profile: str) -> int:
    """月初宿テーブルから (月, 日) の宿 index を求める純粋関数。

    本命宿 = (月初宿 index + 旧暦日 - 1) mod 27。閏月は同番号の通常月と
    同じ月初宿を使うため、この関数は閏月フラグを必要としない
    (現代の慣行であり原典の規則ではない)。
    """
    from .constants import MONTH_START_MANSIONS

    if profile not in MONTH_START_MANSIONS:
        raise ValueError(f"unknown month table profile: {profile}")
    if not 1 <= lunar_month <= 12:
        raise ValueError(f"lunar month out of range: {lunar_month}")
    if not 1 <= lunar_day <= 30:
        raise ValueError(f"lunar day out of range: {lunar_day}")
    start = MONTH_START_MANSIONS[profile][lunar_month]
    return (start + lunar_day - 1) % 27


def nakshatra_to_mansion(nakshatra_index: int) -> int:
    """ナクシャトラ index (0 始まり) を日本式二十七宿 index へ変換する。

    昴宿 = Krittika (ナクシャトラ index 2) が起点で、J = (N - 2) mod 27。
    """
    if not 0 <= nakshatra_index < 27:
        raise ValueError(f"nakshatra index out of range: {nakshatra_index}")
    return (nakshatra_index - 2) % 27


@dataclass(frozen=True)
class SukuyoResult:
    """本命宿・日宿の算出結果。"""

    mansion_index: int
    mansion: str               # 宿名 (例: "畢")
    method: str                # "lunar_calendar" / "moon_position"
    profile: str               # 月初宿プロファイル (月位置方式では "")
    gregorian_date: date | None  # 対応するグレゴリオ暦日 (旧暦直接入力では None)
    lunar: LunarDate | None    # 旧暦変換の内訳 (月位置方式では None)
    notes: tuple[str, ...] = ()

    @property
    def mansion_name(self) -> str:
        return f"{self.mansion}宿"


def _result_from_lunar(
    lunar: LunarDate,
    gregorian: date | None,
    config: MeijutsuConfig,
) -> SukuyoResult:
    profile = config.sukuyo_month_table_profile
    index = mansion_index(lunar.month, lunar.day, profile)
    notes: list[str] = []
    if lunar.is_leap:
        notes.append(
            "閏月は同番号の通常月と同じ月初宿を使う (現代の慣行であり、"
            "原典の規則ではない)"
        )
    notes.extend(lunar.notes)
    return SukuyoResult(
        mansion_index=index,
        mansion=MANSIONS[index],
        method="lunar_calendar",
        profile=profile,
        gregorian_date=gregorian,
        lunar=lunar,
        notes=tuple(notes),
    )


def honmyo_from_gregorian(
    birth_date: date,
    config: MeijutsuConfig | None = None,
    calendar: LunisolarCalendar | None = None,
) -> SukuyoResult:
    """新暦 (グレゴリオ暦) の生年月日から本命宿を求める。"""
    cfg = config or MeijutsuConfig()
    cal = calendar or default_calendar(cfg)
    lunar = cal.gregorian_to_lunar(birth_date)
    return _result_from_lunar(lunar, birth_date, cfg)


def day_mansion(
    target_date: date,
    config: MeijutsuConfig | None = None,
    calendar: LunisolarCalendar | None = None,
) -> SukuyoResult:
    """対象日の日宿を求める (本命宿と同じ計算)。"""
    return honmyo_from_gregorian(target_date, config, calendar)


def honmyo_from_lunar(
    lunar_year: int,
    lunar_month: int,
    lunar_day: int,
    is_leap: bool = False,
    config: MeijutsuConfig | None = None,
) -> SukuyoResult:
    """旧暦の年月日から直接、本命宿を求める。

    本命宿は旧暦の月日だけで決まるため暦変換は経由しない。返す結果の
    lunar は入力値から組み立てたもので、朔日・月の長さは未検証のため
    month_start / month_length にはダミー (入力年の 1 月 1 日 / 0) を入れ、
    gregorian は None とする (検証済みの対応日として扱わない)。
    """
    cfg = config or MeijutsuConfig()
    index = mansion_index(lunar_month, lunar_day, cfg.sukuyo_month_table_profile)
    notes: list[str] = ["旧暦で直接入力された日付から算出 (暦変換は経由しない)"]
    if is_leap:
        notes.append(
            "閏月は同番号の通常月と同じ月初宿を使う (現代の慣行であり、"
            "原典の規則ではない)"
        )
    lunar = LunarDate(
        year=lunar_year,
        month=lunar_month,
        day=lunar_day,
        is_leap=is_leap,
        month_start=date(lunar_year, 1, 1),  # 未検証のダミー (docstring 参照)
        month_length=0,                      # 未検証
        gregorian=date(lunar_year, 1, 1),    # 未検証のダミー
        is_reconstructed=lunar_year < 1873,
        notes=("旧暦直接入力のため朔日・月の長さは未検証",),
    )
    return SukuyoResult(
        mansion_index=index,
        mansion=MANSIONS[index],
        method="lunar_calendar",
        profile=cfg.sukuyo_month_table_profile,
        gregorian_date=None,
        lunar=lunar,
        notes=tuple(notes),
    )


@dataclass(frozen=True)
class AmbiguousDateCandidates:
    """旧暦か新暦か不明な入力日付に対する両解釈の候補。"""

    as_gregorian: SukuyoResult   # 入力を新暦と解釈した候補
    as_lunar: SukuyoResult       # 入力を旧暦と解釈した候補
    notes: tuple[str, ...] = ()


def candidates_for_ambiguous_date(
    year: int,
    month: int,
    day: int,
    is_leap: bool = False,
    config: MeijutsuConfig | None = None,
    calendar: LunisolarCalendar | None = None,
) -> AmbiguousDateCandidates:
    """日付が旧暦か新暦か不明な場合に、両方の候補を返す (自動判別しない)。

    どちらの候補が正しいかは入力の由来でしか決まらないため、判定は
    行わず候補の併記だけを行う (欠落を推測で埋めない原則)。
    """
    cfg = config or MeijutsuConfig()
    as_gregorian = honmyo_from_gregorian(date(year, month, day), cfg, calendar)
    as_lunar = honmyo_from_lunar(year, month, day, is_leap, cfg)
    return AmbiguousDateCandidates(
        as_gregorian=as_gregorian,
        as_lunar=as_lunar,
        notes=(
            "入力日付が旧暦か新暦か不明なため、両解釈の候補を併記する"
            " (自動判別はしない)",
        ),
    )


# ---------------------------------------------------------------------------
# 月位置方式プロファイル (初期採用ではない)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MoonPositionResult:
    """月位置方式による本命宿 (または候補)。"""

    mansion_index: int | None        # 確定した場合のみ。候補が複数の場合は None
    mansion: str | None
    candidates: tuple[int, ...]      # 取り得る宿 index (時刻が確定すれば 1 件)
    candidate_names: tuple[str, ...]
    moon_longitude: float | None     # サイデリアル黄経 (時刻指定時)
    nakshatra_index: int | None
    time_known: bool
    notes: tuple[str, ...] = ()


def _moon_adapter(config: MeijutsuConfig) -> SiderealEphemerisAdapter:
    ephe_path = config.sukuyo_ephe_path
    if ephe_path is None:
        ephe_path = config.vedic_ephe_path
    if ephe_path is None:
        ephe_path = config.western_ephe_path
    return SiderealEphemerisAdapter(ephe_path, config.vedic_ayanamsha)


def honmyo_by_moon_position(
    local_datetime: datetime,
    tz_name: str = "Asia/Tokyo",
    config: MeijutsuConfig | None = None,
) -> MoonPositionResult:
    """出生時刻における月のサイデリアル黄経から本命宿を求める (月位置方式)。

    旧暦方式とは別のプロファイルであり、結果が食い違う場合がある。
    どちらが正しいとは言わず、方式の違いとして扱う。
    """
    cfg = config or MeijutsuConfig()
    adapter = _moon_adapter(cfg)
    utc = local_to_utc(local_datetime, tz_name)
    jd = adapter.julian_day_ut(utc)
    moon = adapter.body_position(jd, "moon")
    placement = nakshatra_of(moon.longitude)
    index = nakshatra_to_mansion(placement.index)
    return MoonPositionResult(
        mansion_index=index,
        mansion=MANSIONS[index],
        candidates=(index,),
        candidate_names=(MANSIONS[index],),
        moon_longitude=moon.longitude,
        nakshatra_index=placement.index,
        time_known=True,
        notes=(
            "月位置方式 (月のサイデリアル黄経 -> ナクシャトラ -> 日本式宿) "
            "による算出。旧暦方式とは結果が食い違う場合がある (方式の違い)",
        ),
    )


def honmyo_by_moon_position_time_unknown(
    local_date: date,
    tz_name: str = "Asia/Tokyo",
    config: MeijutsuConfig | None = None,
) -> MoonPositionResult:
    """出生時刻不明の場合の月位置方式: その日の範囲で候補を併記する。

    現地時間の 0 時から翌日 0 時までを 30 分刻みに走査し、取り得る宿を
    出現順に列挙する。月は 1 日で宿を 1 つ進む程度のため候補は通常
    1〜2 件になる。代表時刻で 1 つに決めることはしない。
    """
    cfg = config or MeijutsuConfig()
    adapter = _moon_adapter(cfg)
    tz = ZoneInfo(tz_name)
    start = datetime.combine(local_date, time(0, 0), tz)
    candidates: list[int] = []
    for step in range(49):  # 0 時 〜 翌日 0 時 (30 分刻み・両端を含む)
        moment = start + timedelta(minutes=30 * step)
        # moment は aware なので UTC へ直接変換して使う
        jd = adapter.julian_day_ut(moment.astimezone(ZoneInfo("UTC")))
        moon = adapter.body_position(jd, "moon")
        index = nakshatra_to_mansion(nakshatra_of(moon.longitude).index)
        if index not in candidates:
            candidates.append(index)
    determined = len(candidates) == 1
    return MoonPositionResult(
        mansion_index=candidates[0] if determined else None,
        mansion=MANSIONS[candidates[0]] if determined else None,
        candidates=tuple(candidates),
        candidate_names=tuple(MANSIONS[i] for i in candidates),
        moon_longitude=None,
        nakshatra_index=None,
        time_known=False,
        notes=(
            "出生時刻不明のため、その日の範囲で取り得る宿の候補を併記する"
            " (代表時刻で確定させない)",
        ),
    )
