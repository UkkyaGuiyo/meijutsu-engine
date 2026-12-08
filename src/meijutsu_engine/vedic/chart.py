"""インド占星術 (ジョーティシャ) のチャート生成 (Phase 17)。

天体位置の計算は ephemeris.py のアダプタ (Swiss Ephemeris の
サイデリアル計算) に委ね、本モジュールは占星術固有の規則 ―
ラーシ (サイン) 割り当て、ホールサインのハウス、ナクシャトラ、
ヴァルゴッタマ ― を担う (E.L.I.S. 調査 #05 §2 / §4)。
計算と解釈は分離する。本モジュールは位置・所属・成立判定までで、
意味付け・吉凶は返さない。

基本プロファイル (同調査 §0-1): パラシャラ / サイデリアル /
Lahiri / 平均ノード (設定で切替可) / ホールサイン。
北インド式・南インド式等のチャート様式は表示形式だけの違いであり、
計算には含めない (データ構造は様式非依存。同 §2-5)。

入力欠落の扱い (同調査 §7):
- 出生時刻が不明な場合はラグナ・ハウスを推測で作らない。
  build_vedic_day_range が、その日の天体位置の範囲と、月のサイン・
  ナクシャトラの候補を保持する形で返す (ラグナは判定不能として None)。
- チャンドラ・ラグナ (月を第 1 ハウスとする配置) は
  build_chandra_lagna_chart でのみ生成でき、結果には「代替ラグナであり
  出生ラグナの復元ではない」ことが必ず明示される。
- 夏時間の重複時刻・不存在時刻は western と同じく自動補正せず
  明示エラーにする (local_to_utc を再利用)。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from ..config import MeijutsuConfig
from ..western.chart import local_to_utc
from ..western.ephemeris import RawPosition
from .constants import (
    CLASSICAL_GRAHAS,
    GRAHAS,
    NAKSHATRAS,
    SIGNS,
)
from .ephemeris import SiderealEphemerisAdapter
from .varga import is_vargottama, longitude_to_arcsec, normalize_division, varga_sign

# ナクシャトラ 1 区画 = 13 度 20 分 = 48000 秒角、1 パダ = 3 度 20 分 = 12000 秒角
NAKSHATRA_ARCSEC = 48000
PADA_ARCSEC = 12000
SIGN_ARCSEC = 108000


# ---------------------------------------------------------------------------
# ナクシャトラ
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NakshatraPlacement:
    index: int                 # 0..26
    name: str
    lord: str                  # 支配惑星 (ヴィムショッタリの順序)
    pada: int                  # 1..4
    degree_in_nakshatra: float  # ナクシャトラ内の経過角度 (度)
    degree_in_pada: float       # パダ内の経過角度 (度)


def nakshatra_of(longitude: float) -> NakshatraPlacement:
    """黄経からナクシャトラとパダを決める純粋関数。

    サイデリアル黄道を 27 等分 (各 13 度 20 分) し、牡羊座 0 度から
    始める。各ナクシャトラは 4 パダ (各 3 度 20 分)。境界は左閉右開で、
    13 度 20 分ちょうどは Ashwini ではなく Bharani に所属する
    (E.L.I.S. 調査 #05 §4-1 / §4-3)。境界判定は秒角の整数演算で行う。
    パダの幅 (3 度 20 分) は D9 の 1 区画と等しく、同じ黄経から算出した
    パダと D9 サインには対応関係がある (同 §4-4)。
    """
    total = longitude_to_arcsec(longitude)
    index = total // NAKSHATRA_ARCSEC
    within = total - index * NAKSHATRA_ARCSEC
    pada = within // PADA_ARCSEC + 1
    name, lord = NAKSHATRAS[index]
    return NakshatraPlacement(
        index=index,
        name=name,
        lord=lord,
        pada=pada,
        degree_in_nakshatra=within / 3600.0,
        degree_in_pada=(within - (pada - 1) * PADA_ARCSEC) / 3600.0,
    )


def sign_of_sidereal(longitude: float) -> tuple[int, str, float]:
    """サイデリアル黄経から (サインインデックス, サイン名, サイン内度数) を返す。

    境界は半開区間で、western の sign_of と同じ作法 (5 度ルール等は無い)。
    """
    total = longitude_to_arcsec(longitude)
    index = total // SIGN_ARCSEC
    return index, SIGNS[index], (total - index * SIGN_ARCSEC) / 3600.0


# ---------------------------------------------------------------------------
# チャート
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GrahaPosition:
    body: str
    longitude: float          # サイデリアル黄経 (度, 0..360)
    latitude: float           # 黄緯 (度)
    distance: float           # 距離 (AU)。ケートゥはラーフの値を引き継ぐ
    speed_longitude: float    # 黄経速度 (度/日)。負なら逆行
    retrograde: bool
    sign: str
    sign_index: int
    degree_in_sign: float
    house: int                # 基準サイン (ラグナ or 月) から数えたホールサインのハウス
    nakshatra: NakshatraPlacement
    ephemeris: str            # この天体に使われた暦種別


@dataclass(frozen=True)
class LagnaPosition:
    longitude: float          # サイデリアル黄経 (度, 0..360)
    sign: str
    sign_index: int
    degree_in_sign: float
    nakshatra: NakshatraPlacement


@dataclass
class VedicChart:
    local_datetime: datetime       # 入力された現地時刻 (naive)
    tz_name: str
    utc_datetime: datetime         # 変換後の UTC (aware)
    julian_day: float              # ユリウス日 (UT)
    latitude: float
    longitude: float
    grahas: dict[str, GrahaPosition]
    lagna: LagnaPosition | None    # チャンドラ・ラグナ図では None (出生ラグナではない)
    midheaven: float               # サイデリアル MC (参考値。ホールサインの判定には使わない)
    ayanamsha: float               # 計算時点のアヤナムシャ (度)
    ayanamsha_mode: str
    node_type: str                 # "mean" / "true"
    reference: str                 # ハウスの基準: "lagna" / "moon"
    vargottama: dict[str, bool]    # グラハごと (+ 出生図では "lagna")
    chart_kind: str = "natal"      # "natal" / "chandra_lagna_reference"
    notes: tuple[str, ...] = ()
    metadata: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        def graha_dict(p: GrahaPosition) -> dict:
            return {
                "body": p.body,
                "longitude": p.longitude,
                "latitude": p.latitude,
                "distance": p.distance,
                "speed_longitude": p.speed_longitude,
                "retrograde": p.retrograde,
                "sign": p.sign,
                "sign_index": p.sign_index,
                "degree_in_sign": p.degree_in_sign,
                "house": p.house,
                "nakshatra": {
                    "index": p.nakshatra.index,
                    "name": p.nakshatra.name,
                    "lord": p.nakshatra.lord,
                    "pada": p.nakshatra.pada,
                    "degree_in_nakshatra": p.nakshatra.degree_in_nakshatra,
                    "degree_in_pada": p.nakshatra.degree_in_pada,
                },
                "ephemeris": p.ephemeris,
            }

        lagna_dict = None
        if self.lagna is not None:
            lagna_dict = {
                "longitude": self.lagna.longitude,
                "sign": self.lagna.sign,
                "sign_index": self.lagna.sign_index,
                "degree_in_sign": self.lagna.degree_in_sign,
                "nakshatra": {
                    "index": self.lagna.nakshatra.index,
                    "name": self.lagna.nakshatra.name,
                    "lord": self.lagna.nakshatra.lord,
                    "pada": self.lagna.nakshatra.pada,
                },
            }
        return {
            "chart_kind": self.chart_kind,
            "local_datetime": self.local_datetime.isoformat(),
            "tz_name": self.tz_name,
            "utc_datetime": self.utc_datetime.isoformat(),
            "julian_day": self.julian_day,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "grahas": {k: graha_dict(v) for k, v in self.grahas.items()},
            "lagna": lagna_dict,
            "midheaven": self.midheaven,
            "ayanamsha": self.ayanamsha,
            "ayanamsha_mode": self.ayanamsha_mode,
            "node_type": self.node_type,
            "reference": self.reference,
            "vargottama": dict(self.vargottama),
            "notes": list(self.notes),
            "metadata": dict(self.metadata),
        }


def _validate_geo(latitude: float, longitude: float) -> None:
    if not (-90.0 < latitude < 90.0):
        raise ValueError(f"latitude は (-90, 90) の範囲で指定してください: {latitude}")
    if not (-180.0 <= longitude <= 180.0):
        raise ValueError(f"longitude は [-180, 180] の範囲で指定してください: {longitude}")


def _resolve_ephe_path(config: MeijutsuConfig) -> str | None:
    # vedic 専用設定があればそれを使い、無ければ western の設定を引き継ぐ
    return config.vedic_ephe_path if config.vedic_ephe_path is not None else config.western_ephe_path


def _make_adapter(config: MeijutsuConfig) -> SiderealEphemerisAdapter:
    return SiderealEphemerisAdapter(_resolve_ephe_path(config), config.vedic_ayanamsha)


def _build_chart(
    local_datetime: datetime,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig,
    *,
    fold: int | None,
    adapter: SiderealEphemerisAdapter | None,
    reference: str,
) -> VedicChart:
    _validate_geo(latitude, longitude)
    adapter = adapter or _make_adapter(config)
    utc_dt = local_to_utc(local_datetime, tz_name, fold=fold)
    jd = adapter.julian_day_ut(utc_dt)

    # --- 天体位置 (ライブラリ委任・サイデリアル) ---
    raw = {body: adapter.body_position(jd, body) for body in CLASSICAL_GRAHAS}
    node_raw = adapter.node_position(jd, config.vedic_node_type)
    asc_lon, mc_lon = adapter.ascendant(jd, latitude, longitude)
    ayanamsha_value = adapter.ayanamsha(jd)

    lagna_sign_index, lagna_sign, lagna_deg = sign_of_sidereal(asc_lon)
    moon_sign_index = sign_of_sidereal(raw["moon"].longitude)[0]
    reference_sign = lagna_sign_index if reference == "lagna" else moon_sign_index

    def house_of(sign_index: int) -> int:
        return (sign_index - reference_sign) % 12 + 1

    def make_position(body: str, raw_pos: RawPosition, lon: float | None = None) -> GrahaPosition:
        use_lon = raw_pos.longitude if lon is None else lon
        sign_index, sign, deg = sign_of_sidereal(use_lon)
        return GrahaPosition(
            body=body,
            longitude=use_lon,
            latitude=raw_pos.latitude,
            distance=raw_pos.distance,
            speed_longitude=raw_pos.speed_longitude,
            retrograde=raw_pos.speed_longitude < 0.0,
            sign=sign,
            sign_index=sign_index,
            degree_in_sign=deg,
            house=house_of(sign_index),
            nakshatra=nakshatra_of(use_lon),
            ephemeris=raw_pos.ephemeris,
        )

    grahas = {body: make_position(body, raw[body]) for body in CLASSICAL_GRAHAS}
    grahas["rahu"] = make_position("rahu", node_raw)
    # ケートゥはラーフ + 180 度 (E.L.I.S. 調査 #05 §2-2)
    ketu_lon = (node_raw.longitude + 180.0) % 360.0
    ketu_raw = RawPosition(
        longitude=ketu_lon,
        latitude=-node_raw.latitude,
        distance=node_raw.distance,
        speed_longitude=node_raw.speed_longitude,
        ephemeris=node_raw.ephemeris,
    )
    grahas["ketu"] = make_position("ketu", ketu_raw, lon=ketu_lon)
    grahas = {body: grahas[body] for body in GRAHAS}

    vargottama = {body: is_vargottama(g.longitude) for body, g in grahas.items()}
    notes: list[str] = []
    lagna: LagnaPosition | None = None
    if reference == "lagna":
        lagna = LagnaPosition(
            longitude=asc_lon,
            sign=lagna_sign,
            sign_index=lagna_sign_index,
            degree_in_sign=lagna_deg,
            nakshatra=nakshatra_of(asc_lon),
        )
        vargottama["lagna"] = is_vargottama(asc_lon)
        chart_kind = "natal"
    else:
        chart_kind = "chandra_lagna_reference"
        notes.append(
            "チャンドラ・ラグナ: 月のサインを第 1 ハウスとする代替ラグナであり、"
            "出生ラグナの復元ではない。出生ラグナはこのチャートには含まれない"
        )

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
        "ephemerides_used": sorted({g.ephemeris for g in grahas.values()}),
        "zodiac": "sidereal",
        "ayanamsha_mode": config.vedic_ayanamsha,
        "node_type": config.vedic_node_type,
        "house_system": "whole_sign",
        "utc_offset": offset_str,
    }
    if "moshier" in metadata["ephemerides_used"]:
        notes.append(
            "エフェメリスファイルが無い天体は Moshier 暦で計算された "
            "(ephemerides_used を参照。精度は Swiss Ephemeris ファイル使用時より落ちる)"
        )

    return VedicChart(
        local_datetime=local_datetime,
        tz_name=tz_name,
        utc_datetime=utc_dt,
        julian_day=jd,
        latitude=latitude,
        longitude=longitude,
        grahas=grahas,
        lagna=lagna,
        midheaven=mc_lon,
        ayanamsha=ayanamsha_value,
        ayanamsha_mode=config.vedic_ayanamsha,
        node_type=config.vedic_node_type,
        reference=reference,
        vargottama=vargottama,
        chart_kind=chart_kind,
        notes=tuple(notes),
        metadata=metadata,
    )


def build_vedic_chart(
    local_datetime: datetime,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    fold: int | None = None,
    adapter: SiderealEphemerisAdapter | None = None,
) -> VedicChart:
    """出生チャート (D1・ラーシ) を生成する。

    local_datetime は現地時刻 (naive)、tz_name は IANA タイムゾーン ID、
    latitude / longitude は出生地の地理座標 (北緯・東経を正)。
    ハウスはラグナのサイン全体を第 1 ハウスとするホールサイン。
    """
    config = config or MeijutsuConfig()
    return _build_chart(
        local_datetime, tz_name, latitude, longitude, config,
        fold=fold, adapter=adapter, reference="lagna",
    )


def build_chandra_lagna_chart(
    local_datetime: datetime,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    fold: int | None = None,
    adapter: SiderealEphemerisAdapter | None = None,
) -> VedicChart:
    """チャンドラ・ラグナ (月を第 1 ハウスとする配置) を生成する。

    出生時刻不明時の補助情報として伝統的に用いられる代替ラグナであり、
    出生ラグナの復元ではない (E.L.I.S. 調査 #05 §7-4)。結果の
    chart_kind は "chandra_lagna_reference"、lagna は None となり、
    ハウスは月のサインから数える。通常の出生チャートとは混ざらない。
    """
    config = config or MeijutsuConfig()
    return _build_chart(
        local_datetime, tz_name, latitude, longitude, config,
        fold=fold, adapter=adapter, reference="moon",
    )


# ---------------------------------------------------------------------------
# 分割図 (ヴァルガ) チャート
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VargaPlacement:
    body: str                  # グラハ名。ラグナは "lagna"
    sign: str
    sign_index: int
    house: int                 # その分割図のラグナから数えたハウス


@dataclass
class VargaChart:
    division: int
    lagna_sign: str
    lagna_sign_index: int
    placements: dict[str, VargaPlacement]   # グラハ + "lagna"
    vargottama: dict[str, bool]             # D9 の場合のみ意味を持つ (他は空)

    def as_dict(self) -> dict:
        return {
            "division": self.division,
            "lagna_sign": self.lagna_sign,
            "lagna_sign_index": self.lagna_sign_index,
            "placements": {
                k: {
                    "body": p.body,
                    "sign": p.sign,
                    "sign_index": p.sign_index,
                    "house": p.house,
                }
                for k, p in self.placements.items()
            },
            "vargottama": dict(self.vargottama),
        }


def build_varga_chart(chart: VedicChart, division: int | str) -> VargaChart:
    """出生チャートから分割図 (ヴァルガ) を構成する。

    同じサイデリアル黄経を分割規則で変換するだけで、新しい天文位置は
    計算しない (E.L.I.S. 調査 #05 §3-1)。各分割図のラグナも同じ規則で
    再配置し、その分割図のホールサインを再構成する (同 §3-4)。
    出生ラグナが無いチャート (時刻不明・チャンドラ・ラグナ図) では
    分割図のラグナは判定不能のため、明示エラーにする。
    """
    n = normalize_division(division)
    if chart.lagna is None:
        raise ValueError(
            "出生ラグナが無いチャート (時刻不明 / チャンドラ・ラグナ図) では "
            "分割図のラグナは判定不能のため、分割図を構成できません"
        )
    lagna_sign_index = varga_sign(chart.lagna.longitude, n)
    placements: dict[str, VargaPlacement] = {
        "lagna": VargaPlacement(
            body="lagna",
            sign=SIGNS[lagna_sign_index],
            sign_index=lagna_sign_index,
            house=1,
        )
    }
    for body, graha in chart.grahas.items():
        sign_index = varga_sign(graha.longitude, n)
        placements[body] = VargaPlacement(
            body=body,
            sign=SIGNS[sign_index],
            sign_index=sign_index,
            house=(sign_index - lagna_sign_index) % 12 + 1,
        )
    return VargaChart(
        division=n,
        lagna_sign=SIGNS[lagna_sign_index],
        lagna_sign_index=lagna_sign_index,
        placements=placements,
        vargottama=dict(chart.vargottama) if n == 9 else {},
    )


# ---------------------------------------------------------------------------
# 時刻不明: 1 日の範囲
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GrahaDayRange:
    body: str
    longitude_start: float     # 現地 0 時時点のサイデリアル黄経 (0..360)
    longitude_end: float       # 翌日 0 時時点のサイデリアル黄経 (0..360)
    # 1 日の値域は黄経をアンラップして保持する (western の日範囲と同じ作法)
    longitude_min: float
    longitude_max: float
    possible_signs: tuple[str, ...]
    sign_certain: bool         # 1 日を通して同じサインなら True
    retrograde_during: bool


@dataclass
class VedicDayRange:
    """出生時刻不明の場合の、その日の天体位置の範囲。

    ラグナとハウスは時刻が決まらない限り判定不能であり、ここには値を
    持たない (None のまま返す)。月についてはサイン候補に加えて
    ナクシャトラ候補も保持する (月のナクシャトラが確定しない場合、
    ヴィムショッタリ・ダシャーの開始惑星も確定しない。同 §7-3)。
    """

    local_date: date
    tz_name: str
    latitude: float
    longitude: float
    grahas: dict[str, GrahaDayRange]
    moon_possible_nakshatras: tuple[str, ...]
    moon_nakshatra_certain: bool
    chandra_lagna_sign: str | None   # 月のサインが 1 日を通して確定する場合のみ
    lagna: None = None
    houses: None = None
    notes: tuple[str, ...] = (
        "出生時刻不明: ラグナ・ハウス・ハウス支配星は判定不能。"
        "天体位置は現地 0 時から翌日 0 時までの範囲として保持する",
        "チャンドラ・ラグナは月のサインが確定する場合にのみ代替ラグナとして "
        "使える (出生ラグナの復元ではない)",
    )
    metadata: dict = field(default_factory=dict)


def _range_from_samples(body: str, lons: list[float], speeds: list[float]) -> GrahaDayRange:
    unwrapped = [lons[0]]
    for prev, cur in zip(lons, lons[1:]):
        delta = (cur - prev + 180.0) % 360.0 - 180.0
        unwrapped.append(unwrapped[-1] + delta)
    lo = min(unwrapped)
    hi = max(unwrapped)
    lo_as = int(round(lo * 3600.0))
    hi_as = int(round(hi * 3600.0))
    signs: list[str] = []
    for k in range(lo_as // SIGN_ARCSEC, hi_as // SIGN_ARCSEC + 1):
        s = SIGNS[k % 12]
        if s not in signs:
            signs.append(s)
    return GrahaDayRange(
        body=body,
        longitude_start=lons[0],
        longitude_end=lons[-1],
        longitude_min=lo,
        longitude_max=hi,
        possible_signs=tuple(signs),
        sign_certain=len(signs) == 1,
        retrograde_during=any(s < 0.0 for s in speeds),
    )


def build_vedic_day_range(
    local_date: date,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SiderealEphemerisAdapter | None = None,
) -> VedicDayRange:
    """出生時刻不明の場合に、その日 (現地) の天体位置の範囲を返す。

    現地 0 時から翌日 0 時までを 30 分刻みでサンプリングする
    (western の日範囲と同じ作法)。サイン・ナクシャトラをまたぐ場合は
    候補を併記し、certain=False とする。
    """
    config = config or MeijutsuConfig()
    _validate_geo(latitude, longitude)
    adapter = adapter or _make_adapter(config)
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

    ranges: dict[str, GrahaDayRange] = {}
    moon_lons: list[float] = []
    for body in CLASSICAL_GRAHAS:
        lons: list[float] = []
        speeds: list[float] = []
        for jd in samples:
            raw = adapter.body_position(jd, body)
            lons.append(raw.longitude)
            speeds.append(raw.speed_longitude)
        ranges[body] = _range_from_samples(body, lons, speeds)
        if body == "moon":
            moon_lons = lons
    node_lons: list[float] = []
    node_speeds: list[float] = []
    for jd in samples:
        raw = adapter.node_position(jd, config.vedic_node_type)
        node_lons.append(raw.longitude)
        node_speeds.append(raw.speed_longitude)
    ranges["rahu"] = _range_from_samples("rahu", node_lons, node_speeds)
    ketu_lons = [(lon + 180.0) % 360.0 for lon in node_lons]
    ranges["ketu"] = _range_from_samples("ketu", ketu_lons, node_speeds)
    ranges = {body: ranges[body] for body in GRAHAS}

    # 月のナクシャトラ候補 (アンラップした値域から機械的に導く)
    moon_range = ranges["moon"]
    lo_as = int(round(moon_range.longitude_min * 3600.0))
    hi_as = int(round(moon_range.longitude_max * 3600.0))
    nakshatras: list[str] = []
    for k in range(lo_as // NAKSHATRA_ARCSEC, hi_as // NAKSHATRA_ARCSEC + 1):
        name = NAKSHATRAS[k % 27][0]
        if name not in nakshatras:
            nakshatras.append(name)

    moon_sign = moon_range.possible_signs[0] if moon_range.sign_certain else None
    return VedicDayRange(
        local_date=local_date,
        tz_name=tz_name,
        latitude=latitude,
        longitude=longitude,
        grahas=ranges,
        moon_possible_nakshatras=tuple(nakshatras),
        moon_nakshatra_certain=len(nakshatras) == 1,
        chandra_lagna_sign=moon_sign,
        metadata={
            "ephemeris_library": "Swiss Ephemeris",
            "ephemeris_version": adapter.version,
            "ephe_path": adapter.ephe_path,
            "zodiac": "sidereal",
            "ayanamsha_mode": config.vedic_ayanamsha,
            "node_type": config.vedic_node_type,
            "sample_interval_minutes": 30,
            "day_length_hours": total_seconds / 3600.0,
        },
    )
