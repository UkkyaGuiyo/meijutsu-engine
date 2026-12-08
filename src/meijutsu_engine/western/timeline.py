"""西洋占星術の時間軸 (Phase 15)。

出生図に対する時間技法を実装する (E.L.I.S. 調査 #04 §4)。
天体位置の計算は Phase 14 と同じく ephemeris.py のアダプタ
(Swiss Ephemeris) に委ね、本モジュールは技法固有の規則を担う。

実装する技法:
- トランジット: 対象日時の天体位置と出生図とのアスペクト判定。
  オーブは出生図用と分離した設定 (western_transit_orb、初期値 1 度、
  主要 5 アスペクトに一律適用)。指定日時の判定までで、逆行による
  再接近を含む成立区間 (イベント) の列挙は行わない (残件)。
- セカンダリープログレッション: 出生後 N 日の位置を N 歳時点とする
  (1 日 = 1 年)。N は対象日時と出生日時の差を 365.2422 日で割った
  小数年齢。プログレスの ASC・MC は方式が割れる (Naibod キー /
  ソーラーアーク加算 / ARMC 進行) ため計算せず、判定不能として
  None と理由を返す。
- ソーラーアーク: 真のアーク (プログレス太陽 − 出生太陽) と
  Naibod (年齢 × 0.98564733 度) を設定で切替。全天体に同じアークを
  加算する。ハウスは再計算しない (アーク加算方式と MC 起点の
  再計算方式は別方式として区別する。同調査 §4-3)。
- ソーラーリターン: 太陽が出生黄経へ戻る時刻を二分法で数値探索する。
  リターン時刻の計算 (場所に依存しない) と、リターンチャートの
  作成場所の指定は別機能として分ける (同調査 §4-4)。
- 年次プロフェクション: 年齢から有効ハウス ((年齢 mod 12) + 1) と
  そのサイン・古典ルーラーを返す。出生時刻が不明な場合 (実 ASC の
  無いヌーンチャート等) は判定不能として返す。

計算と解釈は分離する。本モジュールは位置と成立判定までで、
意味付け・吉凶は返さない。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from itertools import product
from zoneinfo import ZoneInfo

from ..config import MeijutsuConfig
from .chart import (
    BodyPosition,
    WesternChart,
    _aspect_state,
    _separation,
    build_western_chart,
    detect_aspects,
    local_to_utc,
    sign_of,
)
from .constants import ASPECTS, BODIES, LUMINARIES, ORB_PROFILES, SIGNS, TRADITIONAL_RULERS
from .ephemeris import SwissEphemerisAdapter

# セカンダリープログレッションの年齢換算に使う 1 年の日数
# (E.L.I.S. 調査 #04 §4-2 の推奨方式: 実経過時間 / 365.2422 日)
DAYS_PER_YEAR = 365.2422
# Naibod キー (度/年)。太陽の平均日運動に基づく (同調査 §4-3)
NAIBOD_KEY = 0.98564733

_MAJOR_ASPECTS = tuple(
    name for name, spec in ASPECTS.items() if spec["kind"] == "major"
)


# ---------------------------------------------------------------------------
# 位置の取得 (ハウスを持たない時点位置)
# ---------------------------------------------------------------------------


def positions_at(
    adapter: SwissEphemerisAdapter,
    jd_ut: float,
    config: MeijutsuConfig | None = None,
) -> dict[str, BodyPosition]:
    """ユリウス日 (UT) 時点の 10 天体の位置を返す (ハウスなし)。

    トランジット・プログレッション等の「チャートではない時点位置」に
    使う。house は None。ノードは含まない (出生図との比較対象は
    Phase 14 と同じく 10 天体)。
    """
    config = config or MeijutsuConfig()
    result: dict[str, BodyPosition] = {}
    for body in BODIES:
        raw = adapter.body_position(jd_ut, body)
        sign, deg = sign_of(raw.longitude)
        result[body] = BodyPosition(
            body=body,
            longitude=raw.longitude,
            latitude=raw.latitude,
            distance=raw.distance,
            speed_longitude=raw.speed_longitude,
            retrograde=raw.speed_longitude < 0.0,
            sign=sign,
            degree_in_sign=deg,
            house=None,
            ephemeris=raw.ephemeris,
        )
    return result


def _positions_dict(
    positions: dict[str, BodyPosition],
) -> dict[str, tuple[float, float]]:
    return {
        body: (pos.longitude, pos.speed_longitude) for body, pos in positions.items()
    }


def _chart_positions_dict(chart: WesternChart) -> dict[str, tuple[float, float]]:
    return {
        body: (pos.longitude, pos.speed_longitude)
        for body, pos in chart.bodies.items()
    }


# ---------------------------------------------------------------------------
# チャート間のアスペクト (動く側 × 固定側)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CrossAspect:
    moving_body: str     # 動く側 (トランジット / プログレス) の天体
    natal_body: str      # 固定側 (出生図) の天体
    aspect: str          # ASPECTS のキー
    angle: float         # アスペクトの正確な角度
    orb: float           # 正確な角度からのずれ (度)
    orb_limit: float     # 採用したオーブ上限 (度)
    state: str           # "applying" / "separating" / "stationary"


def _cross_aspects(
    moving: dict[str, tuple[float, float]],
    fixed: dict[str, tuple[float, float]],
    orb_limit_for,
) -> tuple[CrossAspect, ...]:
    """動く側 × 固定側のアスペクトを判定する。

    アプリケイション / セパレーションは動く側の運動で決まるため、
    固定側の速度は 0 として状態判定する (出生図の天体は動かない)。
    orb_limit_for(aspect_name, moving_body, fixed_body) が上限を返す。
    """
    found: list[CrossAspect] = []
    for moving_body, fixed_body in product(
        [b for b in BODIES if b in moving], [b for b in BODIES if b in fixed]
    ):
        lon_m, speed_m = moving[moving_body]
        lon_f, _ = fixed[fixed_body]
        sep = _separation(lon_m, lon_f)
        for name in _MAJOR_ASPECTS:
            angle = ASPECTS[name]["angle"]
            orb = abs(sep - angle)
            limit = orb_limit_for(name, moving_body, fixed_body)
            if orb <= limit:
                found.append(
                    CrossAspect(
                        moving_body=moving_body,
                        natal_body=fixed_body,
                        aspect=name,
                        angle=angle,
                        orb=orb,
                        orb_limit=limit,
                        state=_aspect_state(lon_m, speed_m, lon_f, 0.0, angle, orb),
                    )
                )
    return tuple(found)


def _standard_orb_limit(config: MeijutsuConfig):
    """出生図用プロファイル (standard) の上限を返す関数を作る。"""
    profile = ORB_PROFILES[config.western_orb_profile]
    orbs = profile["orbs"]
    bonus = profile["luminary_bonus"]

    def limit(name: str, body_a: str, body_b: str) -> float:
        value = orbs[name]
        if body_a in LUMINARIES or body_b in LUMINARIES:
            value += bonus
        return value

    return limit


# ---------------------------------------------------------------------------
# トランジット
# ---------------------------------------------------------------------------


@dataclass
class TransitChart:
    natal: WesternChart
    target_local_datetime: datetime   # 入力された対象現地時刻 (naive)
    tz_name: str
    target_utc_datetime: datetime     # 変換後の UTC (aware)
    julian_day: float
    bodies: dict[str, BodyPosition]   # 対象日時の天体位置 (ハウスなし)
    aspects: tuple[CrossAspect, ...]  # 出生図とのアスペクト
    notes: tuple[str, ...] = (
        "トランジットは指定日時の判定のみ。逆行による再接近を含む "
        "成立区間 (イベント) の列挙は未実装",
    )
    metadata: dict = field(default_factory=dict)


def build_transits(
    natal: WesternChart,
    target_local_datetime: datetime,
    tz_name: str,
    config: MeijutsuConfig | None = None,
    *,
    fold: int | None = None,
    adapter: SwissEphemerisAdapter | None = None,
) -> TransitChart:
    """対象日時のトランジットと、出生図とのアスペクトを返す。

    オーブは出生図用と分離した設定 western_transit_orb (初期値 1 度) を
    主要 5 アスペクトに一律適用する (ルミナリー加算なし)。
    外惑星の逆行期間に特別な計算規則は設けない (通常の位置比較)。
    """
    config = config or MeijutsuConfig()
    adapter = adapter or SwissEphemerisAdapter(config.western_ephe_path)
    target_utc = local_to_utc(target_local_datetime, tz_name, fold=fold)
    jd = adapter.julian_day_ut(target_utc)
    bodies = positions_at(adapter, jd, config)
    orb = float(config.western_transit_orb)
    aspects = _cross_aspects(
        _positions_dict(bodies),
        _chart_positions_dict(natal),
        lambda name, a, b: orb,
    )
    return TransitChart(
        natal=natal,
        target_local_datetime=target_local_datetime,
        tz_name=tz_name,
        target_utc_datetime=target_utc,
        julian_day=jd,
        bodies=bodies,
        aspects=aspects,
        metadata={
            "ephemeris_library": "Swiss Ephemeris",
            "ephemeris_version": adapter.version,
            "transit_orb": orb,
        },
    )


# ---------------------------------------------------------------------------
# セカンダリープログレッション
# ---------------------------------------------------------------------------


def fractional_age(birth_utc: datetime, target_utc: datetime) -> float:
    """出生から対象日時までの小数年齢 (実経過時間 / 365.2422 日)。"""
    for dt in (birth_utc, target_utc):
        if dt.tzinfo is None:
            raise ValueError("birth_utc / target_utc は timezone-aware で渡してください")
    seconds = (target_utc - birth_utc).total_seconds()
    return seconds / (DAYS_PER_YEAR * 86400.0)


@dataclass
class ProgressedChart:
    natal: WesternChart
    target_local_datetime: datetime
    tz_name: str
    target_utc_datetime: datetime
    age: float                        # 小数年齢
    progressed_utc_datetime: datetime  # = 出生 UTC + age 日
    julian_day: float                 # プログレス時点のユリウス日 (UT)
    bodies: dict[str, BodyPosition]   # プログレス位置 (ハウスなし)
    aspects_within: tuple             # プログレス天体同士のアスペクト (Aspect)
    aspects_to_natal: tuple           # 出生図とのアスペクト (CrossAspect)
    # プログレスの ASC・MC は方式が割れるため計算しない (判定不能)
    ascendant: None = None
    midheaven: None = None
    notes: tuple[str, ...] = (
        "プログレスの ASC・MC は計算方式が流派で割れるため計算しない (判定不能)",
    )
    metadata: dict = field(default_factory=dict)


def build_secondary_progression(
    natal: WesternChart,
    target_local_datetime: datetime,
    tz_name: str,
    config: MeijutsuConfig | None = None,
    *,
    fold: int | None = None,
    adapter: SwissEphemerisAdapter | None = None,
) -> ProgressedChart:
    """セカンダリープログレッション (1 日 = 1 年) を計算する。

    小数年齢 A = (対象日時 − 出生) / 365.2422 日 とし、出生後 A 日の
    エフェメリス位置を A 歳時点の位置とする (E.L.I.S. 調査 #04 §4-2)。
    プログレス天体同士のアスペクトは出生図用プロファイル、出生図との
    アスペクトも同じプロファイルの上限で判定する (初期仕様)。
    """
    config = config or MeijutsuConfig()
    adapter = adapter or SwissEphemerisAdapter(config.western_ephe_path)
    target_utc = local_to_utc(target_local_datetime, tz_name, fold=fold)
    age = fractional_age(natal.utc_datetime, target_utc)
    progressed_utc = natal.utc_datetime + timedelta(days=age)
    jd = adapter.julian_day_ut(progressed_utc)
    bodies = positions_at(adapter, jd, config)
    pos = _positions_dict(bodies)
    return ProgressedChart(
        natal=natal,
        target_local_datetime=target_local_datetime,
        tz_name=tz_name,
        target_utc_datetime=target_utc,
        age=age,
        progressed_utc_datetime=progressed_utc,
        julian_day=jd,
        bodies=bodies,
        aspects_within=detect_aspects(pos, config),
        aspects_to_natal=_cross_aspects(
            pos, _chart_positions_dict(natal), _standard_orb_limit(config)
        ),
        metadata={
            "ephemeris_library": "Swiss Ephemeris",
            "ephemeris_version": adapter.version,
            "days_per_year": DAYS_PER_YEAR,
        },
    )


# ---------------------------------------------------------------------------
# ソーラーアーク
# ---------------------------------------------------------------------------


@dataclass
class SolarArcChart:
    natal: WesternChart
    target_local_datetime: datetime
    tz_name: str
    target_utc_datetime: datetime
    age: float                 # 小数年齢
    method: str                # "true" / "naibod"
    arc: float                 # 加算したアーク (度, 0..360)
    bodies: dict[str, BodyPosition]  # アーク加算後の位置 (ハウスなし)
    ascendant: float           # 出生 ASC にアークを直接加算した値
    midheaven: float           # 出生 MC にアークを直接加算した値
    notes: tuple[str, ...] = (
        "ASC・MC はアークを直接加算した値。MC からハウスを再計算する "
        "方式とは別方式であり、ハウスは再計算しない",
    )
    metadata: dict = field(default_factory=dict)


def build_solar_arc(
    natal: WesternChart,
    target_local_datetime: datetime,
    tz_name: str,
    config: MeijutsuConfig | None = None,
    *,
    fold: int | None = None,
    adapter: SwissEphemerisAdapter | None = None,
) -> SolarArcChart:
    """ソーラーアーク・ディレクションを計算する。

    方式は設定 western_solar_arc_method で切り替える:
    - "true" (初期値): 真のアーク = プログレス太陽 − 出生太陽
    - "naibod": Naibod キー = 年齢 × 0.98564733 度
    出生図の全天体 (と ASC・MC) に同じアークを加算する。
    速度は出生図の値を保持するが、アーク後の位置に対する
    アプリケイション / セパレーションの意味は持たない。
    """
    config = config or MeijutsuConfig()
    adapter = adapter or SwissEphemerisAdapter(config.western_ephe_path)
    target_utc = local_to_utc(target_local_datetime, tz_name, fold=fold)
    age = fractional_age(natal.utc_datetime, target_utc)
    method = config.western_solar_arc_method
    if method == "naibod":
        arc = (age * NAIBOD_KEY) % 360.0
    else:
        progressed_utc = natal.utc_datetime + timedelta(days=age)
        jd = adapter.julian_day_ut(progressed_utc)
        progressed_sun = adapter.body_position(jd, "sun")
        arc = (progressed_sun.longitude - natal.bodies["sun"].longitude) % 360.0
    bodies: dict[str, BodyPosition] = {}
    for body, pos in natal.bodies.items():
        lon = (pos.longitude + arc) % 360.0
        sign, deg = sign_of(lon)
        bodies[body] = BodyPosition(
            body=body,
            longitude=lon,
            latitude=pos.latitude,
            distance=pos.distance,
            speed_longitude=pos.speed_longitude,
            retrograde=pos.retrograde,
            sign=sign,
            degree_in_sign=deg,
            house=None,
            ephemeris=pos.ephemeris,
        )
    return SolarArcChart(
        natal=natal,
        target_local_datetime=target_local_datetime,
        tz_name=tz_name,
        target_utc_datetime=target_utc,
        age=age,
        method=method,
        arc=arc,
        bodies=bodies,
        ascendant=(natal.ascendant + arc) % 360.0,
        midheaven=(natal.midheaven + arc) % 360.0,
        metadata={
            "ephemeris_library": "Swiss Ephemeris",
            "ephemeris_version": adapter.version,
            "naibod_key": NAIBOD_KEY if method == "naibod" else None,
        },
    )


# ---------------------------------------------------------------------------
# ソーラーリターン
# ---------------------------------------------------------------------------


def find_solar_return_time(
    natal: WesternChart,
    year: int,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SwissEphemerisAdapter | None = None,
) -> datetime:
    """暦年 year に太陽が出生黄経へ戻る時刻 (UTC, aware) を返す。

    リターン時刻は世界共通で、作成場所には依存しない (場所で変わるのは
    ASC・MC・ハウスだけ)。出生の月日付近を初期範囲として、太陽黄経と
    出生黄経の符号付き差が 0 になる時刻を二分法で探索する。
    太陽は逆行しないため、この差は時間に対して単調に増加する。
    """
    config = config or MeijutsuConfig()
    adapter = adapter or SwissEphemerisAdapter(config.western_ephe_path)
    natal_sun = natal.bodies["sun"].longitude
    birth_utc = natal.utc_datetime

    def sun_diff(jd: float) -> float:
        lon = adapter.body_position(jd, "sun").longitude
        return (lon - natal_sun + 540.0) % 360.0 - 180.0

    # 初期範囲: 出生の月日 (UTC) を year 年に移した前後 ±3 日。
    # うるう日生まれで対象年に 2/29 が無い場合は 2/28 を中心にする。
    try:
        center = birth_utc.replace(year=year)
    except ValueError:
        center = birth_utc.replace(year=year, month=2, day=28)
    lo_dt = center - timedelta(days=3)
    hi_dt = center + timedelta(days=3)
    jd_start = adapter.julian_day_ut(lo_dt)
    jd_lo = jd_start
    jd_hi = adapter.julian_day_ut(hi_dt)
    diff_lo = sun_diff(jd_lo)
    diff_hi = sun_diff(jd_hi)
    if not (diff_lo <= 0.0 <= diff_hi):
        raise ValueError(
            f"{year} 年のソーラーリターン時刻を初期範囲で挟めませんでした "
            f"(範囲端の黄経差: {diff_lo}, {diff_hi})"
        )
    for _ in range(80):
        jd_mid = (jd_lo + jd_hi) / 2.0
        if sun_diff(jd_mid) < 0.0:
            jd_lo = jd_mid
        else:
            jd_hi = jd_mid
        if jd_hi - jd_lo < 1e-7:  # 約 0.01 秒
            break
    jd_return = (jd_lo + jd_hi) / 2.0
    return lo_dt + timedelta(days=jd_return - jd_start)


def build_solar_return_chart(
    natal: WesternChart,
    year: int,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SwissEphemerisAdapter | None = None,
) -> WesternChart:
    """ソーラーリターンチャートを作成する。

    リターン時刻は find_solar_return_time で求め (場所に依存しない)、
    チャートの作成場所 (緯度経度とタイムゾーン) は呼び出し側が指定する
    (出生地 / 居住地 / リターン時にいる場所は流派で割れるため、
    ここでは決めない)。結果は通常の WesternChart で、chart_kind は
    "solar_return"、notes と metadata にリターンである旨を記録する。
    """
    config = config or MeijutsuConfig()
    adapter = adapter or SwissEphemerisAdapter(config.western_ephe_path)
    return_utc = find_solar_return_time(natal, year, config, adapter=adapter)
    zone = ZoneInfo(tz_name)
    local_aware = return_utc.astimezone(zone)
    local_dt = local_aware.replace(tzinfo=None)
    chart = build_western_chart(
        local_dt,
        tz_name,
        latitude,
        longitude,
        config,
        fold=local_aware.fold,
        adapter=adapter,
        _chart_kind="solar_return",
        _notes=(
            f"ソーラーリターン ({year} 年): 太陽が出生黄経 "
            f"{natal.bodies['sun'].longitude:.6f} 度へ戻る時刻のチャート。"
            "作成場所は呼び出し側の指定による",
        ),
    )
    chart.metadata["solar_return_year"] = year
    chart.metadata["solar_return_utc"] = return_utc.isoformat()
    return chart


# ---------------------------------------------------------------------------
# 年次プロフェクション
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AnnualProfection:
    age: int                  # 満年齢
    house: int | None         # 有効ハウス (1..12)。判定不能なら None
    sign: str | None          # そのハウスのサイン。判定不能なら None
    ruler: str | None         # そのサインの古典ルーラー (年主)。同上
    determined: bool
    reason: str | None        # 判定不能の場合の理由


def annual_profection(natal: WesternChart, age: int) -> AnnualProfection:
    """満年齢 age の年次プロフェクションを返す。

    出生時の ASC サインを第 1 ハウスとし、誕生日ごとに次のサインへ
    進める。有効ハウス = (age mod 12) + 1、そのサインの古典ルーラーが
    年主 (Lord of the Year) になる (E.L.I.S. 調査 #04 §4-5)。

    出生時刻が不明な場合 (実 ASC を持たないヌーンチャート等) は
    ASC 起点のプロフェクションは判定不能として返す。
    """
    if not isinstance(age, int) or isinstance(age, bool) or age < 0:
        raise ValueError(f"age は 0 以上の整数で指定してください: {age!r}")
    if natal.chart_kind != "natal":
        return AnnualProfection(
            age=age,
            house=None,
            sign=None,
            ruler=None,
            determined=False,
            reason=(
                "出生時刻が不明なチャート (ヌーンチャート等) では実 ASC が "
                "無いため、ASC 起点の年次プロフェクションは判定不能"
            ),
        )
    house = (age % 12) + 1
    asc_sign_index = SIGNS.index(sign_of(natal.ascendant)[0])
    sign = SIGNS[(asc_sign_index + age) % 12]
    return AnnualProfection(
        age=age,
        house=house,
        sign=sign,
        ruler=TRADITIONAL_RULERS[sign],
        determined=True,
        reason=None,
    )


def annual_profection_on(
    natal: WesternChart,
    target_local_datetime: datetime,
    tz_name: str,
    *,
    fold: int | None = None,
) -> AnnualProfection:
    """対象日 (現地) 時点の満年齢で年次プロフェクションを返す。

    満年齢は現地の暦日で数える (誕生日を迎えた時点で加齢)。
    2/29 生まれは、うるう年でない年は 2/28 を誕生日として扱う
    (実装上の取り決めとして明記する)。
    """
    target_utc = local_to_utc(target_local_datetime, tz_name, fold=fold)
    zone = ZoneInfo(tz_name)
    target_local = target_utc.astimezone(zone).replace(tzinfo=None)
    birth_local = natal.local_datetime
    age = target_local.year - birth_local.year
    try:
        anniversary = birth_local.replace(year=target_local.year)
    except ValueError:
        anniversary = birth_local.replace(year=target_local.year, month=2, day=28)
    if target_local < anniversary:
        age -= 1
    if age < 0:
        raise ValueError("対象日時が出生日時より前です")
    return annual_profection(natal, age)
