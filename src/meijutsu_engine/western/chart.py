"""西洋占星術のチャート生成 (Phase 14: Astrology Core)。

天体位置の計算は ephemeris.py のアダプタ (Swiss Ephemeris) に委ね、
本モジュールは占星術固有の規則 ― サイン割り当て、ハウス所属判定、
アスペクトとオーブ、アスペクトパターン、ディグニティ、相互受容、
パート・オブ・フォーチュン、セクト ― を担う (E.L.I.S. 調査 #04 §8-1)。
計算と解釈は分離する。本モジュールは位置・成立判定までで、
意味付け・吉凶は返さない。

入力欠落の扱い (同調査 §7):
- 出生時刻が不明な場合は ASC・MC・ハウス・パート・オブ・フォーチュンを
  推測で作らない。build_western_day_range が、その日の天体位置の範囲と
  取り得るサイン候補を保持する形で返す (角度は判定不能として None)。
- ヌーンチャートは build_noon_chart でのみ生成でき、結果には
  「参考用の代表時刻チャート」であることが必ず明示される。
- 夏時間の重複時刻・不存在時刻は自動補正せず明示エラーにする。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from itertools import combinations
from zoneinfo import ZoneInfo

from ..config import MeijutsuConfig
from .constants import (
    ASPECTS,
    BODIES,
    DIGNITY_TABLE,
    HOUSE_FALLBACK_SYSTEM,
    LUMINARIES,
    ORB_PROFILES,
    SIGNS,
    TRADITIONAL_RULERS,
)
from .ephemeris import HouseCalculationError, SwissEphemerisAdapter


class AmbiguousLocalTimeError(ValueError):
    """夏時間終了時の重複時刻 (どちらの時刻か区別できない) の明示エラー。"""


class NonexistentLocalTimeError(ValueError):
    """夏時間開始時に存在しない現地時刻の明示エラー。"""


# ---------------------------------------------------------------------------
# 時刻変換
# ---------------------------------------------------------------------------


def local_to_utc(local_dt: datetime, tz_name: str, fold: int | None = None) -> datetime:
    """現地時刻 (naive) + IANA タイムゾーンから UTC (aware) へ変換する。

    歴史的タイムゾーン・夏時間は IANA Time Zone Database (zoneinfo) に委ねる。
    重複時刻は fold を明示しない限り自動で選ばず AmbiguousLocalTimeError、
    存在しない時刻は NonexistentLocalTimeError にする (自動補正しない)。
    """
    if local_dt.tzinfo is not None:
        raise ValueError("local_dt はタイムゾーンなし (naive) で渡してください")
    if fold not in (None, 0, 1):
        raise ValueError(f"fold must be 0 or 1: {fold}")
    zone = ZoneInfo(tz_name)
    valid: dict[int, datetime] = {}
    for f in (0, 1):
        aware = local_dt.replace(tzinfo=zone, fold=f)
        utc = aware.astimezone(timezone.utc)
        if utc.astimezone(zone).replace(tzinfo=None) == local_dt:
            valid[f] = utc
    if not valid:
        raise NonexistentLocalTimeError(
            f"{local_dt} はタイムゾーン {tz_name} に存在しない時刻です "
            "(夏時間開始時の空白)。自動補正はしません"
        )
    distinct = set(valid.values())
    if len(distinct) == 2:
        if fold is None:
            raise AmbiguousLocalTimeError(
                f"{local_dt} はタイムゾーン {tz_name} で重複する時刻です "
                "(夏時間終了時)。fold=0 (夏時間側) か fold=1 (標準時側) を明示してください"
            )
        return valid[fold]
    return next(iter(distinct))


# ---------------------------------------------------------------------------
# 基礎関数
# ---------------------------------------------------------------------------


def sign_of(longitude: float) -> tuple[str, float]:
    """黄経から (サイン, サイン内度数) を返す。

    黄経を 0..360 に正規化し 30 度ごとに割り当てる。境界は半開区間で、
    29°59′59″ は前のサイン、30°00′00″ は次のサインになる。
    サイン所属を変更する「5 度ルール」は適用しない (E.L.I.S. 調査 #04 §3-8)。
    """
    lon = longitude % 360.0
    idx = int(lon // 30.0)
    return SIGNS[idx], lon - 30.0 * idx


def _separation(lon_a: float, lon_b: float) -> float:
    """2 黄経の最短角距離 (0..180)。"""
    d = abs(lon_a - lon_b) % 360.0
    return min(d, 360.0 - d)


def essential_dignities(body: str, sign: str) -> tuple[str, ...]:
    """天体 body がサイン sign にある場合のエッセンシャル・ディグニティ。

    DIGNITY_TABLE (古典表) による機械判定。該当するものをすべて返す
    (例: 乙女座の水星は domicile と exaltation の両方)。
    判定には古典ルーラーのみを使う。現代ルーラー (constants.MODERN_RULERS)
    は保持だけで判定には使わない (初期仕様)。
    """
    row = DIGNITY_TABLE[sign]
    found = []
    if row["ruler"] == body:
        found.append("domicile")
    if row["detriment"] == body:
        found.append("detriment")
    if row["exaltation"] == body:
        found.append("exaltation")
    if row["fall"] == body:
        found.append("fall")
    return tuple(found)


def mutual_receptions(signs: dict[str, str]) -> tuple[tuple[str, str], ...]:
    """ドミサイルによる相互受容 (ミューチュアルレセプション) を判定する。

    signs は 天体 -> その天体がいるサイン。天体 A が B の支配サインに、
    B が A の支配サインにいるペアを返す (古典ルーラーのみで判定)。
    """
    pairs = []
    bodies = [b for b in BODIES if b in signs]
    for a, b in combinations(bodies, 2):
        if TRADITIONAL_RULERS[signs[a]] == b and TRADITIONAL_RULERS[signs[b]] == a:
            pairs.append((a, b))
    return tuple(pairs)


# ---------------------------------------------------------------------------
# アスペクト / パターン
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Aspect:
    body_a: str
    body_b: str
    aspect: str          # ASPECTS のキー
    angle: float         # アスペクトの正確な角度
    orb: float           # 正確な角度からのずれ (度)
    orb_limit: float     # 採用したオーブ上限 (度)
    state: str           # "applying" / "separating" / "stationary"


@dataclass(frozen=True)
class Pattern:
    pattern: str               # "grand_trine" / "t_square" / "grand_cross" / "yod" / "kite"
    bodies: tuple[str, ...]    # 構成天体
    apex: str | None = None    # 頂点天体 (t_square / yod / kite)。他は None


def _aspect_state(
    lon_a: float, speed_a: float, lon_b: float, speed_b: float, angle: float, orb: float
) -> str:
    """速度からアプリケイション / セパレーションを判定する。

    1 時間後の位置 (黄経 + 速度/24) でオーブが縮むなら applying、
    広がるなら separating、変化が無視できる場合は stationary。
    """
    dt = 1.0 / 24.0
    future = _separation(lon_a + speed_a * dt, lon_b + speed_b * dt)
    orb_future = abs(future - angle)
    if orb_future < orb - 1e-9:
        return "applying"
    if orb_future > orb + 1e-9:
        return "separating"
    return "stationary"


def detect_aspects(
    positions: dict[str, tuple[float, float]],
    config: MeijutsuConfig | None = None,
) -> tuple[Aspect, ...]:
    """天体位置 {body: (黄経, 黄経速度)} からアスペクトを検出する純粋関数。

    オーブは設定のプロファイル (ORB_PROFILES) から取る。太陽・月が
    関わるアスペクトにはプロファイルの luminary_bonus を加算する。
    複数のアスペクトが同時に許容範囲に入れば、それぞれ独立して返す。
    パターン判定に必要なクインカンクス (minor) も検出対象に含む。
    """
    config = config or MeijutsuConfig()
    profile = ORB_PROFILES[config.western_orb_profile]
    orbs = profile["orbs"]
    bonus = profile["luminary_bonus"]
    ordered = [b for b in BODIES if b in positions]
    found: list[Aspect] = []
    for a, b in combinations(ordered, 2):
        lon_a, speed_a = positions[a]
        lon_b, speed_b = positions[b]
        sep = _separation(lon_a, lon_b)
        for name, spec in ASPECTS.items():
            angle = spec["angle"]
            orb = abs(sep - angle)
            limit = orbs[name]
            if a in LUMINARIES or b in LUMINARIES:
                limit += bonus
            if orb <= limit:
                found.append(
                    Aspect(
                        body_a=a,
                        body_b=b,
                        aspect=name,
                        angle=angle,
                        orb=orb,
                        orb_limit=limit,
                        state=_aspect_state(lon_a, speed_a, lon_b, speed_b, angle, orb),
                    )
                )
    return tuple(found)


def detect_patterns(
    positions: dict[str, tuple[float, float]],
    aspects: tuple[Aspect, ...],
) -> tuple[Pattern, ...]:
    """アスペクトの幾何条件からアスペクトパターンを機械判定する純粋関数。

    パターン用のオーブは通常のアスペクト判定と同じプロファイルを使う
    (初期仕様。パターン専用の厳しいオーブを要求する流派もあるが、
    専用値は仕様化されていないため作らない)。
    幾何学的な成立だけを判定し、パターンの解釈は返さない。
    """
    pair_aspects: dict[frozenset, set[str]] = {}
    for asp in aspects:
        pair_aspects.setdefault(frozenset((asp.body_a, asp.body_b)), set()).add(asp.aspect)

    def has(a: str, b: str, name: str) -> bool:
        return name in pair_aspects.get(frozenset((a, b)), set())

    bodies = [b for b in BODIES if b in positions]
    patterns: list[Pattern] = []

    # グランドトライン: 3 天体が相互にトライン
    trines: list[tuple[str, str, str]] = []
    for triple in combinations(bodies, 3):
        a, b, c = triple
        if has(a, b, "trine") and has(b, c, "trine") and has(a, c, "trine"):
            trines.append(triple)
            patterns.append(Pattern("grand_trine", triple))

    # T スクエア: オポジションの両端にスクエアする頂点天体
    for a, b in combinations(bodies, 2):
        if not has(a, b, "opposition"):
            continue
        for c in bodies:
            if c in (a, b):
                continue
            if has(c, a, "square") and has(c, b, "square"):
                patterns.append(
                    Pattern("t_square", tuple(sorted((a, b, c))), apex=c)
                )

    # グランドクロス: 4 天体の全ペアが 2 組のオポジション + 4 組のスクエア
    for quad in combinations(bodies, 4):
        opp = 0
        sq = 0
        other = 0
        for a, b in combinations(quad, 2):
            names = pair_aspects.get(frozenset((a, b)), set())
            if "opposition" in names:
                opp += 1
            elif "square" in names:
                sq += 1
            else:
                other += 1
        if opp == 2 and sq == 4 and other == 0:
            patterns.append(Pattern("grand_cross", quad))

    # ヨッド: セクスタイルの 2 天体に、両方へクインカンクスする頂点天体
    for a, b in combinations(bodies, 2):
        if not has(a, b, "sextile"):
            continue
        for c in bodies:
            if c in (a, b):
                continue
            if has(c, a, "quincunx") and has(c, b, "quincunx"):
                patterns.append(Pattern("yod", tuple(sorted((a, b, c))), apex=c))

    # カイト: グランドトラインの 1 頂点とオポジションし、他の 2 頂点と
    # セクスタイルする天体が加わる
    for triple in trines:
        for d in bodies:
            if d in triple:
                continue
            for member in triple:
                others = [x for x in triple if x != member]
                if (
                    has(d, member, "opposition")
                    and has(d, others[0], "sextile")
                    and has(d, others[1], "sextile")
                ):
                    patterns.append(
                        Pattern(
                            "kite",
                            tuple(sorted(triple + (d,))),
                            apex=d,
                        )
                    )
    return tuple(patterns)


# ---------------------------------------------------------------------------
# チャート
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BodyPosition:
    body: str
    longitude: float
    latitude: float
    distance: float          # AU
    speed_longitude: float   # 度/日
    retrograde: bool
    sign: str
    degree_in_sign: float
    house: int | None        # 時刻不明等で決まらない場合は None にしない
    # (チャート生成時は必ず決まる。決まらない入力は day_range 側で扱う)
    ephemeris: str           # この天体に使われた暦種別


@dataclass
class WesternChart:
    local_datetime: datetime       # 入力された現地時刻 (naive)
    tz_name: str
    utc_datetime: datetime         # 変換後の UTC (aware)
    julian_day: float              # ユリウス日 (UT)
    latitude: float
    longitude: float
    bodies: dict[str, BodyPosition]
    north_node: BodyPosition
    south_node: BodyPosition
    ascendant: float
    midheaven: float
    cusps: tuple[float, ...]       # 12 カスプ (第 1 ハウスから)
    house_system_requested: str
    house_system_effective: str
    house_fallback_reason: str | None
    sect: str                      # "day" / "night"
    part_of_fortune: float
    part_of_fortune_sign: str
    aspects: tuple[Aspect, ...]
    patterns: tuple[Pattern, ...]
    dignities: dict[str, tuple[str, ...]]
    mutual_receptions: tuple[tuple[str, str], ...]
    chart_kind: str = "natal"      # "natal" / "noon_reference" / "solar_return"
    notes: tuple[str, ...] = ()
    metadata: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        def body_dict(p: BodyPosition) -> dict:
            return {
                "body": p.body,
                "longitude": p.longitude,
                "latitude": p.latitude,
                "distance": p.distance,
                "speed_longitude": p.speed_longitude,
                "retrograde": p.retrograde,
                "sign": p.sign,
                "degree_in_sign": p.degree_in_sign,
                "house": p.house,
                "ephemeris": p.ephemeris,
            }

        return {
            "chart_kind": self.chart_kind,
            "local_datetime": self.local_datetime.isoformat(),
            "tz_name": self.tz_name,
            "utc_datetime": self.utc_datetime.isoformat(),
            "julian_day": self.julian_day,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "bodies": {k: body_dict(v) for k, v in self.bodies.items()},
            "north_node": body_dict(self.north_node),
            "south_node": body_dict(self.south_node),
            "ascendant": self.ascendant,
            "midheaven": self.midheaven,
            "cusps": list(self.cusps),
            "house_system_requested": self.house_system_requested,
            "house_system_effective": self.house_system_effective,
            "house_fallback_reason": self.house_fallback_reason,
            "sect": self.sect,
            "part_of_fortune": self.part_of_fortune,
            "part_of_fortune_sign": self.part_of_fortune_sign,
            "aspects": [vars(a) for a in self.aspects],
            "patterns": [
                {"pattern": p.pattern, "bodies": list(p.bodies), "apex": p.apex}
                for p in self.patterns
            ],
            "dignities": {k: list(v) for k, v in self.dignities.items()},
            "mutual_receptions": [list(p) for p in self.mutual_receptions],
            "notes": list(self.notes),
            "metadata": dict(self.metadata),
        }


def _house_of_cusps(longitude: float, cusps: tuple[float, ...]) -> int:
    """カスプ区間 [cusp_i, cusp_{i+1}) によるハウス所属判定 (エンジン側)。"""
    for i in range(12):
        start = cusps[i]
        end = cusps[(i + 1) % 12]
        span = (end - start) % 360.0
        if span == 0.0:
            continue
        if (longitude - start) % 360.0 < span:
            return i + 1
    # 全区間が縮退する異常ケース。黙って誤魔化さず明示エラーにする
    raise HouseCalculationError("ハウスカスプ区間が縮退しており所属を判定できません")


def _house_of_whole_sign(longitude: float, ascendant: float) -> int:
    body_sign = int((longitude % 360.0) // 30.0)
    asc_sign = int((ascendant % 360.0) // 30.0)
    return (body_sign - asc_sign) % 12 + 1


def _validate_geo(latitude: float, longitude: float) -> None:
    if not (-90.0 < latitude < 90.0):
        raise ValueError(f"latitude は (-90, 90) の範囲で指定してください: {latitude}")
    if not (-180.0 <= longitude <= 180.0):
        raise ValueError(f"longitude は [-180, 180] の範囲で指定してください: {longitude}")


def build_western_chart(
    local_datetime: datetime,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    fold: int | None = None,
    adapter: SwissEphemerisAdapter | None = None,
    _chart_kind: str = "natal",
    _notes: tuple[str, ...] = (),
) -> WesternChart:
    """出生チャートを生成する。

    local_datetime は現地時刻 (naive)、tz_name は IANA タイムゾーン ID、
    latitude / longitude は出生地の地理座標 (北緯・東経を正)。
    """
    config = config or MeijutsuConfig()
    _validate_geo(latitude, longitude)
    adapter = adapter or SwissEphemerisAdapter(config.western_ephe_path)
    utc_dt = local_to_utc(local_datetime, tz_name, fold=fold)
    jd = adapter.julian_day_ut(utc_dt)

    # --- 天体位置 (ライブラリ委任) ---
    raw = {body: adapter.body_position(jd, body) for body in BODIES}
    node_raw = adapter.node_position(jd, config.western_node_type)

    # --- ハウス (カスプ生成はライブラリ委任、所属判定はエンジン側) ---
    requested = config.western_house_system
    effective = requested
    fallback_reason: str | None = None
    try:
        cusps, asc, mc = adapter.houses(jd, latitude, longitude, requested)
    except HouseCalculationError as exc:
        if not config.western_allow_house_fallback:
            raise
        cusps, asc, mc = adapter.houses(
            jd, latitude, longitude, HOUSE_FALLBACK_SYSTEM
        )
        effective = HOUSE_FALLBACK_SYSTEM
        fallback_reason = (
            f"ハウスシステム {requested} では計算できないため "
            f"{HOUSE_FALLBACK_SYSTEM} にフォールバックした: {exc}"
        )

    def house_of(lon: float) -> int:
        if effective == "whole_sign":
            return _house_of_whole_sign(lon, asc)
        return _house_of_cusps(lon, cusps)

    def make_position(body: str, raw_pos) -> BodyPosition:
        sign, deg = sign_of(raw_pos.longitude)
        return BodyPosition(
            body=body,
            longitude=raw_pos.longitude,
            latitude=raw_pos.latitude,
            distance=raw_pos.distance,
            speed_longitude=raw_pos.speed_longitude,
            retrograde=raw_pos.speed_longitude < 0.0,
            sign=sign,
            degree_in_sign=deg,
            house=house_of(raw_pos.longitude),
            ephemeris=raw_pos.ephemeris,
        )

    bodies = {body: make_position(body, raw[body]) for body in BODIES}
    north_node = make_position("north_node", node_raw)
    south_lon = (node_raw.longitude + 180.0) % 360.0
    south_sign, south_deg = sign_of(south_lon)
    south_node = BodyPosition(
        body="south_node",
        longitude=south_lon,
        latitude=-node_raw.latitude,
        distance=node_raw.distance,
        speed_longitude=node_raw.speed_longitude,
        retrograde=node_raw.speed_longitude < 0.0,
        sign=south_sign,
        degree_in_sign=south_deg,
        house=house_of(south_lon),
        ephemeris=node_raw.ephemeris,
    )

    # --- セクト (太陽が地平線の上 = 昼)。地平線上の弧は ASC から DSC へ
    # 黄経が増える向きで、(ASC - 太陽黄経) mod 360 が [0, 180) なら昼 ---
    sun_lon = bodies["sun"].longitude
    sect = "day" if (asc - sun_lon) % 360.0 < 180.0 else "night"

    # --- パート・オブ・フォーチュン ---
    moon_lon = bodies["moon"].longitude
    if sect == "night" and config.western_pof_night_reversal:
        pof = (asc + sun_lon - moon_lon) % 360.0
    else:
        pof = (asc + moon_lon - sun_lon) % 360.0
    pof_sign, _ = sign_of(pof)

    # --- アスペクト / パターン (10 天体間) ---
    positions = {
        body: (bodies[body].longitude, bodies[body].speed_longitude) for body in BODIES
    }
    aspects = detect_aspects(positions, config)
    patterns = detect_patterns(positions, aspects)

    # --- ディグニティ / 相互受容 ---
    all_positions = dict(bodies)
    all_positions["north_node"] = north_node
    all_positions["south_node"] = south_node
    dignities = {
        body: essential_dignities(body, pos.sign) for body, pos in bodies.items()
    }
    receptions = mutual_receptions({b: p.sign for b, p in bodies.items()})

    zone = ZoneInfo(tz_name)
    offset = utc_dt.astimezone(zone).utcoffset()
    offset_str = None
    if offset is not None:
        total_minutes = int(offset.total_seconds()) // 60
        sign_ch = "+" if total_minutes >= 0 else "-"
        total_minutes = abs(total_minutes)
        offset_str = f"{sign_ch}{total_minutes // 60:02d}:{total_minutes % 60:02d}"
    metadata = {
        "ephemeris_library": "Swiss Ephemeris",
        "ephemeris_version": adapter.version,
        "ephe_path": adapter.ephe_path,
        "ephemerides_used": sorted(
            {p.ephemeris for p in all_positions.values()}
        ),
        "zodiac": "tropical",
        "node_type": config.western_node_type,
        "orb_profile": config.western_orb_profile,
        "utc_offset": offset_str,
    }
    notes = list(_notes)
    if fallback_reason is not None:
        notes.append(fallback_reason)
    if "moshier" in metadata["ephemerides_used"]:
        notes.append(
            "エフェメリスファイルが無い天体は Moshier 暦で計算された "
            "(ephemerides_used を参照。精度は Swiss Ephemeris ファイル使用時より落ちる)"
        )

    return WesternChart(
        local_datetime=local_datetime,
        tz_name=tz_name,
        utc_datetime=utc_dt,
        julian_day=jd,
        latitude=latitude,
        longitude=longitude,
        bodies=bodies,
        north_node=north_node,
        south_node=south_node,
        ascendant=asc,
        midheaven=mc,
        cusps=cusps,
        house_system_requested=requested,
        house_system_effective=effective,
        house_fallback_reason=fallback_reason,
        sect=sect,
        part_of_fortune=pof,
        part_of_fortune_sign=pof_sign,
        aspects=aspects,
        patterns=patterns,
        dignities=dignities,
        mutual_receptions=receptions,
        chart_kind=_chart_kind,
        notes=tuple(notes),
        metadata=metadata,
    )


def build_noon_chart(
    local_date: date,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SwissEphemerisAdapter | None = None,
) -> WesternChart:
    """ヌーンチャート (参考用の代表時刻チャート) を生成する。

    出生時刻が不明な場合の便宜的な方法で、実際の出生時刻を復元するもの
    ではない。現地正午で計算し、ASC・MC・ハウスは実際の出生時刻のもの
    ではない。結果の chart_kind は "noon_reference" となり、通常の出生
    チャート (build_western_chart) とは混ざらない。
    """
    local_dt = datetime.combine(local_date, time(12, 0))
    return build_western_chart(
        local_dt,
        tz_name,
        latitude,
        longitude,
        config,
        adapter=adapter,
        _chart_kind="noon_reference",
        _notes=(
            "ヌーンチャート: 出生時刻不明のため現地正午を代表時刻として計算した "
            "参考用チャート。ASC・MC・ハウスは実際の出生時刻のものではない",
        ),
    )


# ---------------------------------------------------------------------------
# 時刻不明: 1 日の範囲
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BodyDayRange:
    body: str
    longitude_start: float     # 現地 0 時時点の黄経 (0..360)
    longitude_end: float       # 翌日 0 時時点の黄経 (0..360)
    # 1 日の値域は黄経をアンラップして保持する。0 度境界を跨ぐ場合は
    # longitude_max が 360 以上 (または longitude_min が負) になり得る。
    # サイン候補はこの値域から機械的に導く。
    longitude_min: float
    longitude_max: float
    possible_signs: tuple[str, ...]
    sign_certain: bool         # 1 日を通して同じサインなら True
    retrograde_during: bool    # 1 日の間に逆行していた時間があるか


@dataclass
class WesternDayRange:
    """出生時刻不明の場合の、その日の天体位置の範囲。

    ASC・MC・ハウス・パート・オブ・フォーチュンは時刻が決まらない限り
    判定不能であり、ここには値を持たない (None のまま返す)。
    """

    local_date: date
    tz_name: str
    latitude: float
    longitude: float
    bodies: dict[str, BodyDayRange]
    north_node: BodyDayRange
    ascendant: None = None
    midheaven: None = None
    cusps: None = None
    part_of_fortune: None = None
    notes: tuple[str, ...] = (
        "出生時刻不明: ASC・MC・ハウス・パート・オブ・フォーチュンは判定不能。"
        "天体位置は現地 0 時から翌日 0 時までの範囲として保持する",
    )
    metadata: dict = field(default_factory=dict)


def _day_range_for(
    adapter: SwissEphemerisAdapter,
    body: str,
    samples: list[float],
    is_node: bool,
    config: MeijutsuConfig,
) -> BodyDayRange:
    lons: list[float] = []
    speeds: list[float] = []
    for jd in samples:
        raw = (
            adapter.node_position(jd, config.western_node_type)
            if is_node
            else adapter.body_position(jd, body)
        )
        lons.append(raw.longitude)
        speeds.append(raw.speed_longitude)
    # 黄経をアンラップして連続値域にする
    unwrapped = [lons[0]]
    for prev, cur in zip(lons, lons[1:]):
        delta = (cur - prev + 180.0) % 360.0 - 180.0
        unwrapped.append(unwrapped[-1] + delta)
    lo = min(unwrapped)
    hi = max(unwrapped)
    signs: list[str] = []
    for k in range(int(lo // 30.0), int(hi // 30.0) + 1):
        s = SIGNS[k % 12]
        if s not in signs:
            signs.append(s)
    return BodyDayRange(
        body=body,
        longitude_start=lons[0],
        longitude_end=lons[-1],
        longitude_min=lo,
        longitude_max=hi,
        possible_signs=tuple(signs),
        sign_certain=len(signs) == 1,
        retrograde_during=any(s < 0.0 for s in speeds),
    )


def build_western_day_range(
    local_date: date,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SwissEphemerisAdapter | None = None,
) -> WesternDayRange:
    """出生時刻不明の場合に、その日 (現地) の天体位置の範囲を返す。

    現地 0 時から翌日 0 時までを 30 分刻みでサンプリングする
    (夏時間で 23 時間・25 時間になる日も UTC の実経過で扱う)。
    サインをまたぐ天体は possible_signs に候補を併記し、
    sign_certain=False とする。正確な黄経は範囲 (min/max) で保持する。
    """
    config = config or MeijutsuConfig()
    _validate_geo(latitude, longitude)
    adapter = adapter or SwissEphemerisAdapter(config.western_ephe_path)
    zone = ZoneInfo(tz_name)
    start_local = datetime.combine(local_date, time(0, 0))
    end_local = start_local + timedelta(days=1)
    start_utc = start_local.replace(tzinfo=zone).astimezone(timezone.utc)
    end_utc = end_local.replace(tzinfo=zone).astimezone(timezone.utc)
    total_seconds = (end_utc - start_utc).total_seconds()
    steps = max(1, int(total_seconds // 1800))
    samples = [
        adapter.julian_day_ut(start_utc + timedelta(seconds=1800 * i))
        for i in range(steps + 1)
    ]
    bodies = {
        body: _day_range_for(adapter, body, samples, False, config) for body in BODIES
    }
    node = _day_range_for(adapter, "north_node", samples, True, config)
    return WesternDayRange(
        local_date=local_date,
        tz_name=tz_name,
        latitude=latitude,
        longitude=longitude,
        bodies=bodies,
        north_node=node,
        metadata={
            "ephemeris_library": "Swiss Ephemeris",
            "ephemeris_version": adapter.version,
            "ephe_path": adapter.ephe_path,
            "zodiac": "tropical",
            "node_type": config.western_node_type,
            "sample_interval_minutes": 30,
            "day_length_hours": total_seconds / 3600.0,
        },
    )
