"""七政四余の命盤計算 (コア)。

清代後期の時憲書方式 (qing_late_classical) を初期プロファイルとする。
計算するのは天体・計算点の位置、十二宮 (中気分宮)、二十八宿の入宿度、
命宮・身宮・命度までであり、宮主・度主・廟旺などの判断規則は
analysis モジュール (Phase 28) が本モジュールの結果に対して行う。

欠けた情報を推測で埋めない:
- 出生時刻が不明な場合、命宮・命度は判定不能とし、各星はその日の
  黄経の範囲 (最小・最大・宮と宿の変化) で返す。
- 紫気のモデルが disabled / unresolved の場合、紫気の位置は返さず
  (0 度で誤魔化さず)、紫気に依存する項目は判定保留とする。

地心位置そのものは UTC が確定すれば出生地なしで計算できる。出生地
(経度) が要るのは地方時への変換と時支の決定だけであり、その区別を
入力と設定 (time_basis) で明示する。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from ..config import MeijutsuConfig
from ..western.ephemeris import SwissEphemerisAdapter
from .constants import (
    BRANCHES,
    BRANCH_INDEX,
    FOUR_REMAINDERS,
    MANSION_CATALOG_SOURCES,
    MANSION_CATALOGS,
    SEVEN_GOVERNOR_BODIES,
    SEVEN_GOVERNORS,
    palace_of_longitude,
)
from .ephemeris import (
    ZiqiComputation,
    determinant_star_longitudes,
    ziqi_longitude_datong,
)

STATUS_DETERMINED = "確定"
STATUS_CANDIDATES = "候補併記"
STATUS_INDETERMINATE = "判定不能"
STATUS_HELD = "判定保留"


# ---------------------------------------------------------------------------
# 結果の型
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ShichiseiBody:
    """一つの星 (七政または四余) の位置と宮・宿 (時刻が確定している場合)。"""

    name: str
    kind: str  # "七政" | "四余"
    longitude_deg: float | None
    latitude_deg: float | None
    speed_deg_per_day: float | None
    retrograde: bool | None
    palace: str | None  # 十二宮 (地支)
    degree_in_palace: float | None
    mansion: str | None  # 二十八宿
    degree_in_mansion: float | None
    mansion_width_deg: float | None
    ephemeris_mode: str | None
    status: str  # "確定" | "判定保留"
    note: str | None = None


@dataclass(frozen=True)
class ShichiseiBodyRange:
    """一つの星の、その日の黄経の範囲 (出生時刻が不明な場合)。"""

    name: str
    kind: str
    longitude_min_deg: float | None
    longitude_max_deg: float | None  # min + 移動量 (360 を超えることがある)
    span_deg: float | None
    palaces_visited: tuple[str, ...]
    mansions_visited: tuple[str, ...]
    status: str
    note: str | None = None


@dataclass(frozen=True)
class ShichiseiChart:
    # 入力のエコー
    year: int
    month: int
    day: int
    hour: int | None
    minute: int
    second: float
    tz_offset_hours: float
    longitude_deg: float | None
    time_basis: str
    time_known: bool
    # 計算の基礎
    jd_ut: float | None  # 時刻確定時のユリウス日 (UT)
    window_jd_ut: tuple[float, float] | None  # 時刻不明時の対象区間
    hour_branch: int | None  # 採用した出生時支 (子=0〜亥=11)
    hour_branch_source: str | None
    # 結果
    bodies: tuple[ShichiseiBody, ...]
    body_ranges: tuple[ShichiseiBodyRange, ...]
    determinant_longitudes: dict[str, float]  # 距星の黄経 (時刻確定時 / 区間開始時)
    life_palace: str | None
    life_palace_candidates: tuple[str, ...]
    life_palace_status: str
    life_degree_in_palace_deg: float | None  # 命度 (量天尺): 太陽の宮内度数を命宮へ移した値
    body_palace: str | None  # 身宮
    body_palace_candidates: tuple[str, ...]
    body_palace_status: str
    ziqi: ZiqiComputation | None
    ziqi_status: str
    # 設定のエコー
    profile: str
    node_method: str
    rahu_node: str
    apogee_method: str
    ziqi_model: str
    body_palace_method: str
    mansion_catalog: str
    mansion_catalog_source: str
    ephemeris_mode: str | None
    ephemeris_file: str | None
    warnings: tuple[str, ...] = ()
    # 判断規則 (Phase 28) の設定エコー。analysis はこの値を参照する。
    life_ruler_method: str = "degree_ruler"
    dignity_ruleset: str = "sanchentongzai_general"
    palace_strength_ruleset: str = "xingxue_dacheng"


@dataclass(frozen=True)
class ShichiseiChartInput:
    """七政四余の入力。

    hour が None の場合は出生時刻不明として扱う (各星は範囲で返す)。
    hour_branch (0=子 〜 11=亥) を与えると時支を直接指定したことになり、
    命宮・身宮の判定に使う (time_basis="shichen_direct" では必須)。
    tz_offset_hours は民用時の UTC からのオフセット (日本 = 9.0)。
    """

    year: int
    month: int
    day: int
    hour: int | None = None
    minute: int = 0
    second: float = 0.0
    tz_offset_hours: float = 9.0
    longitude_deg: float | None = None  # 出生地経度 (東経を正)
    hour_branch: int | None = None
    config: MeijutsuConfig = field(default_factory=MeijutsuConfig)


# ---------------------------------------------------------------------------
# 時刻の扱い
# ---------------------------------------------------------------------------
def _branch_from_hour(hour_float: float) -> int:
    """時刻 (0〜24 の小数) から時支 index (子=0) を返す。子時は 23〜1 時。"""
    return int(((hour_float % 24.0) + 1.0) // 2.0) % 12


def _equation_of_time_minutes(
    year: int, month: int, day: int, hour_float: float
) -> float:
    """均時差 (分)。視太陽時 = 平均太陽時 + 均時差。

    NOAA / Spencer の近似式 (年間の分数で表す方式) による。時支の判定に
    必要な精度 (分単位) を満たす近似であることを明記する。
    """
    import datetime as _dt

    doy = _dt.date(year, month, day).timetuple().tm_yday
    gamma = 2.0 * math.pi / 365.0 * (doy - 1 + (hour_float - 12.0) / 24.0)
    return 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2.0 * gamma)
        - 0.040849 * math.sin(2.0 * gamma)
    )


def _jd_from_civil(
    adapter: SwissEphemerisAdapter,
    inp: ShichiseiChartInput,
    utc_offset_hours: float,
) -> float:
    """民用時 (地方時) の入力日時を JD (UT) に変換する。"""
    sec = int(inp.second)
    micro = int(round((inp.second - sec) * 1_000_000))
    base = datetime(
        inp.year, inp.month, inp.day, inp.hour or 0, inp.minute, sec, micro
    )
    utc_dt = (base - timedelta(hours=utc_offset_hours)).replace(tzinfo=timezone.utc)
    return adapter.julian_day_ut(utc_dt)


def _resolve_instant(
    adapter: SwissEphemerisAdapter, inp: ShichiseiChartInput
) -> tuple[float | None, int | None, str | None]:
    """(JD(UT), 時支 index, 時支の由来) を決める。時刻不明なら JD は None。"""
    cfg = inp.config
    basis = cfg.shichisei_time_basis
    if basis in ("local_mean_time", "true_solar_time") and inp.longitude_deg is None:
        raise ValueError(
            f"time_basis={basis} には出生地経度 (longitude_deg) が必要です"
        )
    if basis == "shichen_direct" and inp.hour_branch is None:
        raise ValueError(
            "time_basis='shichen_direct' には hour_branch (時支の直接指定) が必要です"
        )
    if inp.hour_branch is not None and not (0 <= inp.hour_branch <= 11):
        raise ValueError(f"hour_branch は 0 (子) 〜 11 (亥): {inp.hour_branch}")

    if inp.hour is None:
        # 時刻不明。時支だけが分かっている場合はそれを採用する。
        if inp.hour_branch is not None:
            return None, inp.hour_branch, "direct"
        return None, None, None

    if basis == "local_mean_time":
        jd = _jd_from_civil(adapter, inp, inp.longitude_deg / 15.0)
    else:
        jd = _jd_from_civil(adapter, inp, inp.tz_offset_hours)

    if inp.hour_branch is not None:
        return jd, inp.hour_branch, "direct"
    hour_float = inp.hour + inp.minute / 60.0 + inp.second / 3600.0
    if basis == "true_solar_time":
        # 視太陽時 = 民用時 + 経度補正 (標準子午線との差) + 均時差
        correction_min = 4.0 * (inp.longitude_deg - 15.0 * inp.tz_offset_hours)
        correction_min += _equation_of_time_minutes(
            inp.year, inp.month, inp.day, hour_float
        )
        apparent = hour_float + correction_min / 60.0
        return jd, _branch_from_hour(apparent), "true_solar_time"
    return jd, _branch_from_hour(hour_float), basis


def _day_window_jd(
    adapter: SwissEphemerisAdapter, inp: ShichiseiChartInput
) -> tuple[float, float]:
    """時刻不明時の対象区間 (JD UT の開始・終了) を返す。

    時支が分かっている場合はその時辰の 2 時間、分からない場合は
    民用時の 1 日 (0 時〜24 時) を対象とする。UTC への変換は
    time_basis に従う (local_mean_time は経度、他は tz_offset_hours)。
    """
    cfg = inp.config
    if cfg.shichisei_time_basis == "local_mean_time":
        if inp.longitude_deg is None:
            raise ValueError(
                "time_basis='local_mean_time' には出生地経度 (longitude_deg) が必要です"
            )
        offset = inp.longitude_deg / 15.0
    else:
        offset = inp.tz_offset_hours
    midnight = datetime(inp.year, inp.month, inp.day)
    base = adapter.julian_day_ut(
        (midnight - timedelta(hours=offset)).replace(tzinfo=timezone.utc)
    )
    if inp.hour_branch is not None:
        # 時支 b は地方時 [2b-1, 2b+1) 時 (子時は前日 23 時から)
        if inp.hour_branch == 0:
            start = base - 1.0 / 24.0
        else:
            start = base + (2 * inp.hour_branch - 1) / 24.0
        return start, start + 2.0 / 24.0
    return base, base + 1.0


# ---------------------------------------------------------------------------
# 宿の判定
# ---------------------------------------------------------------------------
def _mansion_of(
    longitude_deg: float,
    catalog_starts: list[tuple[str, float]],
) -> tuple[str, float, float]:
    """黄経から (宿名, 入宿度, 宿幅) を返す。"""
    lon = longitude_deg % 360.0
    n = len(catalog_starts)
    for i, (name, start) in enumerate(catalog_starts):
        next_start = catalog_starts[(i + 1) % n][1]
        width = (next_start - start) % 360.0
        degree = (lon - start) % 360.0
        if degree < width:
            return name, degree, width
    raise AssertionError("unreachable: mansion widths must tile the circle")


def _catalog_starts(determinant_longitudes: dict[str, float], catalog):
    return [(s.mansion, determinant_longitudes[s.mansion]) for s in catalog]


# ---------------------------------------------------------------------------
# 本体
# ---------------------------------------------------------------------------
def _place(
    catalog_starts: list[tuple[str, float]],
    name: str,
    kind: str,
    longitude: float | None,
    latitude: float | None,
    speed: float | None,
    mode: str | None,
    status: str = STATUS_DETERMINED,
    note: str | None = None,
) -> ShichiseiBody:
    if longitude is None:
        return ShichiseiBody(
            name=name, kind=kind, longitude_deg=None, latitude_deg=None,
            speed_deg_per_day=None, retrograde=None, palace=None,
            degree_in_palace=None, mansion=None, degree_in_mansion=None,
            mansion_width_deg=None, ephemeris_mode=mode, status=status,
            note=note,
        )
    palace, _idx, deg_in_palace = palace_of_longitude(longitude)
    mansion, deg_in_mansion, width = _mansion_of(longitude, catalog_starts)
    return ShichiseiBody(
        name=name, kind=kind, longitude_deg=longitude % 360.0,
        latitude_deg=latitude,
        speed_deg_per_day=speed,
        retrograde=(speed < 0.0) if speed is not None else None,
        palace=palace, degree_in_palace=deg_in_palace,
        mansion=mansion, degree_in_mansion=deg_in_mansion,
        mansion_width_deg=width, ephemeris_mode=mode, status=status,
        note=note,
    )


def _point_bodies(
    adapter: SwissEphemerisAdapter,
    jd_ut: float,
    inp: ShichiseiChartInput,
    catalog_starts: list[tuple[str, float]],
    determinant_longitudes: dict[str, float],
) -> tuple[tuple[ShichiseiBody, ...], ZiqiComputation | None, str]:
    cfg = inp.config
    bodies: list[ShichiseiBody] = []

    # 七政 (western 基盤を再利用。当日の真春分点基準の黄経)
    for name in SEVEN_GOVERNORS:
        pos = adapter.body_position(jd_ut, SEVEN_GOVERNOR_BODIES[name])
        bodies.append(
            _place(catalog_starts, name, "七政", pos.longitude, pos.latitude,
                   pos.speed_longitude, pos.ephemeris)
        )

    # 羅睺・計都 (月の交点)。名称対応は時代で逆転する歴史があるため、
    # 計算方式 (node_method) と割り当て (rahu_node) は独立に設定する。
    node_pos = adapter.node_position(jd_ut, cfg.shichisei_node_method)
    ascending = node_pos.longitude
    descending = (ascending + 180.0) % 360.0
    if cfg.shichisei_rahu_node == "descending":
        rahu_lon, ketu_lon = descending, ascending
    else:
        rahu_lon, ketu_lon = ascending, descending
    node_note = (
        f"交点方式={cfg.shichisei_node_method}、"
        f"羅睺={'降交点' if cfg.shichisei_rahu_node == 'descending' else '昇交点'}"
        " (設定で変更可能。名称対応は時代により逆転する)"
    )
    bodies.append(_place(catalog_starts, "羅睺", "四余", rahu_lon, 0.0,
                         node_pos.speed_longitude,
                         f"node:{cfg.shichisei_node_method}", note=node_note))
    bodies.append(_place(catalog_starts, "計都", "四余", ketu_lon, 0.0,
                         node_pos.speed_longitude,
                         f"node:{cfg.shichisei_node_method}", note=node_note))

    # 月孛 (月の遠地点)
    apog = adapter.apogee_position(jd_ut, cfg.shichisei_apogee_method)
    bodies.append(_place(catalog_starts, "月孛", "四余", apog.longitude,
                         apog.latitude, apog.speed_longitude,
                         f"apogee:{cfg.shichisei_apogee_method}"))

    # 紫気 (歴史的計算点。実在天体ではない)
    ziqi: ZiqiComputation | None = None
    if cfg.shichisei_ziqi_model == "datong_hongwu_1384":
        ziqi = ziqi_longitude_datong(
            adapter, jd_ut, inp.year, determinant_longitudes
        )
        bodies.append(
            _place(catalog_starts, "紫気", "四余", ziqi.absolute_longitude_deg,
                   None, ziqi.speed_deg_per_day, "ziqi:datong_hongwu_1384",
                   note="実在天体ではない歴史的計算点 (大統暦法)。"
                        "定数は原典の分秒単位との照合未了")
        )
        ziqi_status = STATUS_DETERMINED
    else:
        bodies.append(
            _place(catalog_starts, "紫気", "四余", None, None, None,
                   f"ziqi:{cfg.shichisei_ziqi_model}", status=STATUS_HELD,
                   note=f"紫気モデルが {cfg.shichisei_ziqi_model} のため位置を"
                        "返さない (0 度で誤魔化さない)。"
                        "紫気に依存する項目は判定保留")
        )
        ziqi_status = STATUS_HELD
    return tuple(bodies), ziqi, ziqi_status


def compute_shichisei_chart(inp: ShichiseiChartInput) -> ShichiseiChart:
    cfg = inp.config
    catalog = MANSION_CATALOGS[cfg.shichisei_mansion_catalog]
    ephe_path = cfg.shichisei_ephe_path
    if ephe_path is None:
        ephe_path = cfg.western_ephe_path
    adapter = SwissEphemerisAdapter(ephe_path)
    jd_ut, hour_branch, branch_source = _resolve_instant(adapter, inp)
    warnings: list[str] = []
    catalog_source = MANSION_CATALOG_SOURCES[cfg.shichisei_mansion_catalog]

    if jd_ut is not None:
        # ---- 時刻が確定している場合 ----
        determinant_longitudes = determinant_star_longitudes(adapter, jd_ut, catalog)
        starts = _catalog_starts(determinant_longitudes, catalog)
        bodies, ziqi, ziqi_status = _point_bodies(
            adapter, jd_ut, inp, starts, determinant_longitudes
        )
        by_name = {b.name: b for b in bodies}
        sun = by_name["日"]
        moon = by_name["月"]
        # 命宮 (卯上起命): (太陽宮 index + 3 − 出生時支 index) mod 12
        life_palace = None
        life_degree = None
        if sun.palace is not None and hour_branch is not None:
            sun_idx = BRANCH_INDEX[sun.palace]
            life_palace = BRANCHES[(sun_idx + 3 - hour_branch) % 12]
            life_status = STATUS_DETERMINED
            # 命度 (量天尺): 太陽の宮内度数を命宮へ移す (中気分宮の初期方式)
            life_degree = sun.degree_in_palace
        else:
            life_status = STATUS_INDETERMINATE
        # 身宮: 太陰所在宮 (初期値) またはその対宮
        body_palace = None
        if moon.palace is not None:
            idx = BRANCH_INDEX[moon.palace]
            if cfg.shichisei_body_palace_method == "opposite_moon_palace":
                idx = (idx + 6) % 12
            body_palace = BRANCHES[idx]
            body_status = STATUS_DETERMINED
        else:
            body_status = STATUS_INDETERMINATE
        eph_mode = sun.ephemeris_mode
        if eph_mode == "moshier":
            warnings.append(
                "Swiss Ephemeris のデータファイルが無い範囲のため Moshier "
                "フォールバックで計算した (western 基盤の記録に従う)"
            )
        if ziqi_status == STATUS_HELD:
            warnings.append(
                f"紫気モデルが {cfg.shichisei_ziqi_model} のため紫気は判定保留"
            )
        return ShichiseiChart(
            year=inp.year, month=inp.month, day=inp.day, hour=inp.hour,
            minute=inp.minute, second=inp.second,
            tz_offset_hours=inp.tz_offset_hours,
            longitude_deg=inp.longitude_deg,
            time_basis=cfg.shichisei_time_basis, time_known=True,
            jd_ut=jd_ut, window_jd_ut=None,
            hour_branch=hour_branch, hour_branch_source=branch_source,
            bodies=bodies, body_ranges=(),
            determinant_longitudes=determinant_longitudes,
            life_palace=life_palace, life_palace_candidates=(),
            life_palace_status=life_status,
            life_degree_in_palace_deg=life_degree,
            body_palace=body_palace, body_palace_candidates=(),
            body_palace_status=body_status,
            ziqi=ziqi, ziqi_status=ziqi_status,
            profile=cfg.shichisei_profile,
            node_method=cfg.shichisei_node_method,
            rahu_node=cfg.shichisei_rahu_node,
            apogee_method=cfg.shichisei_apogee_method,
            ziqi_model=cfg.shichisei_ziqi_model,
            body_palace_method=cfg.shichisei_body_palace_method,
            mansion_catalog=cfg.shichisei_mansion_catalog,
            mansion_catalog_source=catalog_source,
            ephemeris_mode=eph_mode, ephemeris_file=adapter.ephe_path,
            warnings=tuple(warnings),
            life_ruler_method=cfg.shichisei_life_ruler_method,
            dignity_ruleset=cfg.shichisei_dignity_ruleset,
            palace_strength_ruleset=cfg.shichisei_palace_strength_ruleset,
        )

    # ---- 出生時刻が不明な場合: 各星は対象区間の範囲で返す ----
    start_jd, end_jd = _day_window_jd(adapter, inp)
    sample_jds = [start_jd + (end_jd - start_jd) * i / 12.0 for i in range(13)]
    determinant_longitudes = determinant_star_longitudes(
        adapter, start_jd, catalog
    )
    per_body: dict[str, dict] = {}
    ziqi_first: ZiqiComputation | None = None
    eph_mode: str | None = None
    for jd in sample_jds:
        det = determinant_star_longitudes(adapter, jd, catalog)
        starts = _catalog_starts(det, catalog)
        bodies, ziqi_c, _zs = _point_bodies(adapter, jd, inp, starts, det)
        if ziqi_first is None:
            ziqi_first = ziqi_c
        if eph_mode is None:
            eph_mode = bodies[0].ephemeris_mode
        for b in bodies:
            slot = per_body.setdefault(
                b.name,
                {"kind": b.kind, "lons": [], "palaces": [], "mansions": [],
                 "status": b.status, "note": b.note},
            )
            if b.longitude_deg is not None:
                slot["lons"].append(b.longitude_deg)
                if b.palace not in slot["palaces"]:
                    slot["palaces"].append(b.palace)
                if b.mansion not in slot["mansions"]:
                    slot["mansions"].append(b.mansion)
    ranges: list[ShichiseiBodyRange] = []
    for name in list(SEVEN_GOVERNORS) + list(FOUR_REMAINDERS):
        slot = per_body[name]
        lons: list[float] = slot["lons"]
        if not lons:
            ranges.append(ShichiseiBodyRange(
                name=name, kind=slot["kind"], longitude_min_deg=None,
                longitude_max_deg=None, span_deg=None, palaces_visited=(),
                mansions_visited=(), status=slot["status"], note=slot["note"],
            ))
            continue
        unwrapped = [lons[0]]
        for lon in lons[1:]:
            prev = unwrapped[-1]
            unwrapped.append(prev + ((lon - prev + 180.0) % 360.0 - 180.0))
        lo, hi = min(unwrapped), max(unwrapped)
        ranges.append(ShichiseiBodyRange(
            name=name, kind=slot["kind"],
            longitude_min_deg=lo % 360.0, longitude_max_deg=hi,
            span_deg=hi - lo,
            palaces_visited=tuple(slot["palaces"]),
            mansions_visited=tuple(slot["mansions"]),
            status=STATUS_DETERMINED, note=slot["note"],
        ))

    # 命宮: 時支が不明なら判定不能。時支が分かっていても太陽宮が
    # 区間内で変わる場合は候補併記とする。
    life_palace = None
    life_candidates: tuple[str, ...] = ()
    if hour_branch is None:
        life_status = STATUS_INDETERMINATE
    else:
        sun_range = next(r for r in ranges if r.name == "日")
        if len(sun_range.palaces_visited) == 1:
            sun_idx = BRANCH_INDEX[sun_range.palaces_visited[0]]
            life_palace = BRANCHES[(sun_idx + 3 - hour_branch) % 12]
            life_status = STATUS_DETERMINED
        else:
            life_candidates = tuple(
                BRANCHES[(BRANCH_INDEX[p] + 3 - hour_branch) % 12]
                for p in sun_range.palaces_visited
            )
            life_status = STATUS_CANDIDATES
    # 身宮: 太陰所在宮が区間内で一意なら確定、変わる場合は候補併記。
    moon_range = next(r for r in ranges if r.name == "月")
    body_palace = None
    body_candidates: tuple[str, ...] = ()

    def _body_palace_from(palace_name: str) -> str:
        idx = BRANCH_INDEX[palace_name]
        if cfg.shichisei_body_palace_method == "opposite_moon_palace":
            idx = (idx + 6) % 12
        return BRANCHES[idx]

    if len(moon_range.palaces_visited) == 1:
        body_palace = _body_palace_from(moon_range.palaces_visited[0])
        body_status = STATUS_DETERMINED
    elif moon_range.palaces_visited:
        body_candidates = tuple(
            _body_palace_from(p) for p in moon_range.palaces_visited
        )
        body_status = STATUS_CANDIDATES
    else:
        body_status = STATUS_INDETERMINATE

    ziqi_status = (
        STATUS_DETERMINED
        if cfg.shichisei_ziqi_model == "datong_hongwu_1384"
        else STATUS_HELD
    )
    warnings.append(
        "出生時刻が不明なため、各星は対象区間の黄経の範囲で返し、"
        "命宮・命度は原則として判定不能とする (推測で埋めない)"
    )
    if ziqi_status == STATUS_HELD:
        warnings.append(
            f"紫気モデルが {cfg.shichisei_ziqi_model} のため紫気は判定保留"
        )
    return ShichiseiChart(
        year=inp.year, month=inp.month, day=inp.day, hour=None,
        minute=inp.minute, second=inp.second,
        tz_offset_hours=inp.tz_offset_hours,
        longitude_deg=inp.longitude_deg,
        time_basis=cfg.shichisei_time_basis, time_known=False,
        jd_ut=None, window_jd_ut=(start_jd, end_jd),
        hour_branch=hour_branch, hour_branch_source=branch_source,
        bodies=(), body_ranges=tuple(ranges),
        determinant_longitudes=determinant_longitudes,
        life_palace=life_palace, life_palace_candidates=life_candidates,
        life_palace_status=life_status,
        life_degree_in_palace_deg=None,
        body_palace=body_palace, body_palace_candidates=body_candidates,
        body_palace_status=body_status,
        ziqi=ziqi_first, ziqi_status=ziqi_status,
        profile=cfg.shichisei_profile,
        node_method=cfg.shichisei_node_method,
        rahu_node=cfg.shichisei_rahu_node,
        apogee_method=cfg.shichisei_apogee_method,
        ziqi_model=cfg.shichisei_ziqi_model,
        body_palace_method=cfg.shichisei_body_palace_method,
        mansion_catalog=cfg.shichisei_mansion_catalog,
        mansion_catalog_source=catalog_source,
        ephemeris_mode=eph_mode, ephemeris_file=adapter.ephe_path,
        warnings=tuple(warnings),
        life_ruler_method=cfg.shichisei_life_ruler_method,
        dignity_ruleset=cfg.shichisei_dignity_ruleset,
        palace_strength_ruleset=cfg.shichisei_palace_strength_ruleset,
    )
