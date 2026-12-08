"""星平会海の統合レイヤー (Phase 29)。

七政四余 (shichisei) と四柱推命 (shichu) を再利用し、星平会海独自の
規則を独立した統合レイヤーとして実装する。単純な合算ではない:

- 命宮は巻五の安命法 (月順方式) で決める。七政四余モジュールの
  卯上起命 (太陽宮方式) とは別物として併記し、混同しない。
- 四余は明代大統暦の対応 (計都=昇交点・羅睺=降交点) と大統暦法の
  紫気モデルを星平会海プロファイルとして組み立てて使う。
- 天盤通加・地盤通関・人盤虚実・暗蔵 (30 日分割) は星平会海側の
  規則として新規に実装する。
- 星盤と子平盤の結果は合算・スコア化せず並列に保持し、一致・不一致
  だけを機械検出する (古典に単一の優先順位は無い)。

欠けた情報を推測で埋めない:
- 出生時刻が不明な場合、星盤側の命宮 (安命法) は確定不可とし、
  子平側は三柱までを返す。
- 身宮は古典から計算式が確定できないため未確定として保持する
  (太陰を自動的に身星に割り当てない)。
- 暗蔵は確認できた 5 支のみ実装し、残りは未転記として明示する。
- 十干変曜は名称と吉凶属性のみ保持し、対応表は作らない。

出典仕様: notes/elis_research_10_seihei.md (E.L.I.S. 調査 #10)
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime, time

from .. import solar_terms
from ..chart import Chart as BaziChart
from ..chart import build_chart
from ..config import MeijutsuConfig
from ..constants import STEM_ELEMENT, STEMS
from ..shichisei.chart import (
    ShichiseiChart,
    ShichiseiChartInput,
    compute_shichisei_chart,
)
from ..shichisei.constants import BODY_ELEMENTS, PALACE_RULERS
from .constants import (
    ANZOU_MONTH_DAYS,
    ANZOU_SEGMENTS,
    BRANCH_INDEX,
    BRANCHES,
    SEIHEI_RAHU_NODE,
    SEIHEI_ZIQI_MODEL,
    tenpan_heaven_branch,
    tsukan_target,
)

STATUS_DETERMINED = "確定"
STATUS_MATCH = "一致"
STATUS_MISMATCH = "不一致"
STATUS_INDETERMINATE = "判定不能"
STATUS_UNRESOLVED = "未確定"
STATUS_UNTRANSCRIBED = "未転記"
STATUS_AMBIGUOUS = "解釈分岐"
STATUS_OUT_OF_RANGE = "範囲外"


# ---------------------------------------------------------------------------
# 安命法 (星平会海巻五)
# ---------------------------------------------------------------------------
def xingping_life_palace(lunar_month: int, hour_branch: int) -> str:
    """安命法による命宮 (地支) を返す。

    月順方式: 正月の位置を子とし、出生月まで逆行した位置から、
    出生時支が卯に到達するまでの順行距離を進めた位置が命宮。
      month_position = (0 - (出生月 - 1)) mod 12
      offset         = (卯の index 3 - 出生時支 index) mod 12
      命宮           = (month_position + offset) mod 12
    ゴールデン (古典の具体例): 五月・寅時 -> 酉宮。

    出生月は旧暦の月番号 (1〜12) であり、四柱の月支とは自動的に
    同一視しない (独立入力)。七政四余モジュールの卯上起命
    (太陽宮方式) とは計算の出発点が違う別方式である。
    """
    if not (1 <= lunar_month <= 12):
        raise ValueError(f"lunar_month は 1〜12: {lunar_month}")
    if not (0 <= hour_branch <= 11):
        raise ValueError(f"hour_branch は 0 (子) 〜 11 (亥): {hour_branch}")
    month_position = (0 - (lunar_month - 1)) % 12
    offset = (BRANCH_INDEX["卯"] - hour_branch) % 12
    return BRANCHES[(month_position + offset) % 12]


# ---------------------------------------------------------------------------
# 暗蔵 (30 日分割の蔵干)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AnzouSelection:
    """暗蔵の選択結果 (月支に対して、節気からの日数で選ぶ)。"""

    branch: str
    day_number: int | None  # 節入りの日を第 1 日とする 1 始まりの日数
    stem: str | None
    status: str  # 確定 / 未転記 / 範囲外 / 判定不能
    segments: tuple[tuple[int, str], ...]  # その支の分割表 (未転記なら空)
    note: str | None = None


def select_anzou_stem(branch: str, day_number: int) -> AnzouSelection:
    """地支 branch の暗蔵を、節気からの日数 day_number (1 始まり) で選ぶ。

    例: 寅で節気から 10 日目なら、戊 7 日・丙 7 日・甲 16 日の分割により
    丙が選ばれる。未転記の地支は静的蔵干表で代用せず未転記として返す。
    30 日を超える日数は「每月三十日」の枠組みの範囲外として返す
    (推測で延長しない)。
    """
    if branch not in BRANCH_INDEX:
        raise ValueError(f"unknown branch: {branch}")
    if day_number < 1:
        raise ValueError(f"day_number は 1 始まり: {day_number}")
    segments = ANZOU_SEGMENTS.get(branch)
    if segments is None:
        return AnzouSelection(
            branch=branch, day_number=day_number, stem=None,
            status=STATUS_UNTRANSCRIBED, segments=(),
            note=(
                f"{branch} の暗蔵は今回の仕様で確認できていない (未転記)。"
                "既存の静的蔵干表では代用しない"
            ),
        )
    if day_number > ANZOU_MONTH_DAYS:
        return AnzouSelection(
            branch=branch, day_number=day_number, stem=None,
            status=STATUS_OUT_OF_RANGE, segments=segments,
            note=(
                "暗蔵は「每月三十日」の枠組みであり、30 日を超える日数は"
                "範囲外とする (推測で延長しない)"
            ),
        )
    elapsed = 0
    for days, stem in segments:
        elapsed += days
        if day_number <= elapsed:
            return AnzouSelection(
                branch=branch, day_number=day_number, stem=stem,
                status=STATUS_DETERMINED, segments=segments,
            )
    raise AssertionError("unreachable: segments must total 30 days")


# ---------------------------------------------------------------------------
# 入力と結果の型
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SeiheiChartInput:
    """星平会海の入力。

    lunar_month は安命法のための旧暦の月番号 (1〜12) で、四柱の月支
    とは独立した入力である。None の場合は安命法の命宮は判定不能。
    hour が None の場合は出生時刻不明として扱う。
    tz_offset_hours は民用時の UTC からのオフセット (日本 = 9.0)。
    """

    year: int
    month: int
    day: int
    hour: int | None = None
    minute: int = 0
    second: float = 0.0
    tz_offset_hours: float = 9.0
    longitude_deg: float | None = None
    lunar_month: int | None = None
    config: MeijutsuConfig = field(default_factory=MeijutsuConfig)


@dataclass(frozen=True)
class TenpanBodyPlacement:
    """一つの星の地盤宮と天盤宮 (天盤通加)。"""

    name: str
    earth_palace: str  # 地盤宮 (星が実際に入っている宮)
    heaven_palace: str  # 天盤宮 (地盤宮を通加写像した先)


@dataclass(frozen=True)
class TenpanOverlap:
    """一つの宮について、地盤と天盤の双方に星が重なる事実。"""

    palace: str
    earth_bodies: tuple[str, ...]  # 地盤でこの宮に入っている星
    heaven_bodies: tuple[str, ...]  # 天盤でこの宮に写る星


@dataclass(frozen=True)
class TenpanResult:
    placements: tuple[TenpanBodyPlacement, ...]
    overlaps: tuple[TenpanOverlap, ...]
    status: str
    note: str | None = None


@dataclass(frozen=True)
class TsukanResult:
    """地盤通関: 命宮から通関先を求め、その位置にある星曜を抽出する。"""

    source_palace: str | None  # 安命法の命宮
    target_branch: str | None  # 通関先
    bodies_at_target: tuple[str, ...]
    status: str
    note: str | None = None


@dataclass(frozen=True)
class JinbanResult:
    """人盤虚実: 四柱の旬空 (虚) と四柱の地支 (実) の抽出。

    陽干・陰干による虚実の振り分け規則は現存テキストに矛盾があり
    原本照合が必要なため、その部分は解釈分岐として適用しない。
    ここで行うのは、旬空の支と四柱の地支の抽出、および星盤の星が
    どちらの位置に入っているかの事実の併記までである。
    """

    void_branches: tuple[str, str]  # 日柱の旬による空亡 (虚の位置)
    actual_branches: tuple[str, ...]  # 四柱の地支 (実の位置、出現順)
    void_bodies: tuple[str, ...]  # 空亡の支の宮に入っている星
    actual_bodies: tuple[str, ...]  # 四柱の地支の宮に入っている星
    yin_yang_rule_status: str  # 常に "解釈分岐" (適用しない)
    bodies_status: str  # 星の抽出の状態 (確定 / 判定不能)
    note: str | None = None


@dataclass(frozen=True)
class CrossCheck:
    """星盤と子平盤の照合 1 件 (当機の設計案による機械検出)。"""

    topic: str
    star_value: str | None
    bazi_value: str | None
    result: str  # 一致 / 不一致 / 判定不能
    note: str | None = None


@dataclass(frozen=True)
class SeiheiChart:
    # 入力のエコー
    year: int
    month: int
    day: int
    hour: int | None
    minute: int
    second: float
    tz_offset_hours: float
    longitude_deg: float | None
    lunar_month: int | None
    time_known: bool
    hour_branch: int | None  # 安命法に使った出生時支 (民用時から導出)
    # 星平会海プロファイル (shichisei 設定の組み立て結果)
    profile: str
    node_method: str
    rahu_node: str
    ziqi_model: str
    # 両盤
    star_chart: ShichiseiChart  # 七政四余 (星平会海プロファイル)
    bazi_chart: BaziChart  # 四柱推命
    # 星平会海独自の規則
    life_palace: str | None  # 安命法の命宮
    life_palace_status: str
    life_palace_palace_ruler: str | None  # 命宮の宮主
    life_palace_mansion_ruler_status: str  # 命宮の度主は命度未確定のため未確定
    body_palace: str | None  # 常に None (未確定として保持)
    body_palace_status: str  # 常に "未確定"
    tenpan: TenpanResult
    tsukan: TsukanResult
    anzou: AnzouSelection
    jinban: JinbanResult
    cross_checks: tuple[CrossCheck, ...]
    warnings: tuple[str, ...] = ()


# ---------------------------------------------------------------------------
# 本体
# ---------------------------------------------------------------------------
def _hour_branch_from_civil(hour: int, minute: int, second: float) -> int:
    """民用時から時支 index (子=0) を返す。子時は 23〜1 時。"""
    hour_float = hour + minute / 60.0 + second / 3600.0
    return int(((hour_float % 24.0) + 1.0) // 2.0) % 12


def compute_seihei_chart(inp: SeiheiChartInput) -> SeiheiChart:
    cfg = inp.config
    if inp.lunar_month is not None and not (1 <= inp.lunar_month <= 12):
        raise ValueError(f"lunar_month は 1〜12: {inp.lunar_month}")
    warnings: list[str] = []

    # ---- 星盤: 星平会海プロファイルで七政四余を組み立てる ----
    seihei_cfg = replace(
        cfg,
        shichisei_rahu_node=SEIHEI_RAHU_NODE,
        shichisei_ziqi_model=SEIHEI_ZIQI_MODEL,
    )
    star_chart = compute_shichisei_chart(
        ShichiseiChartInput(
            year=inp.year, month=inp.month, day=inp.day,
            hour=inp.hour, minute=inp.minute, second=inp.second,
            tz_offset_hours=inp.tz_offset_hours,
            longitude_deg=inp.longitude_deg,
            config=seihei_cfg,
        )
    )

    # ---- 子平盤: 四柱推命 ----
    birth_date = date(inp.year, inp.month, inp.day)
    birth_time = (
        time(inp.hour, inp.minute, int(inp.second))
        if inp.hour is not None
        else None
    )
    bazi_chart = build_chart(birth_date, birth_time, cfg)

    time_known = inp.hour is not None
    hour_branch = (
        _hour_branch_from_civil(inp.hour, inp.minute, inp.second)
        if time_known
        else None
    )

    # ---- 安命法の命宮 ----
    life_palace: str | None = None
    if inp.lunar_month is None:
        life_status = STATUS_INDETERMINATE
        warnings.append(
            "旧暦の月番号 (安命法の独立入力) が無いため、安命法の命宮は"
            "判定不能とする (四柱の月支で代用しない)"
        )
    elif hour_branch is None:
        life_status = STATUS_INDETERMINATE
        warnings.append(
            "出生時刻が不明なため、安命法の命宮は確定不可とする"
            " (正午などで代用しない)"
        )
    else:
        life_palace = xingping_life_palace(inp.lunar_month, hour_branch)
        life_status = STATUS_DETERMINED
    life_palace_ruler = (
        PALACE_RULERS[life_palace] if life_palace is not None else None
    )

    # ---- 天盤通加 ----
    if star_chart.time_known:
        placements = tuple(
            TenpanBodyPlacement(
                name=b.name,
                earth_palace=b.palace,
                heaven_palace=tenpan_heaven_branch(b.palace),
            )
            for b in star_chart.bodies
            if b.palace is not None
        )
        overlaps = []
        for palace in BRANCHES:
            earth = tuple(p.name for p in placements if p.earth_palace == palace)
            heaven = tuple(
                p.name for p in placements if p.heaven_palace == palace
            )
            if earth and heaven:
                overlaps.append(
                    TenpanOverlap(
                        palace=palace, earth_bodies=earth, heaven_bodies=heaven
                    )
                )
        tenpan = TenpanResult(
            placements=placements, overlaps=tuple(overlaps),
            status=STATUS_DETERMINED,
            note=(
                "位置が判定保留の星 (紫気のモデル次第) は地盤宮が無いため"
                "通加の対象から外れている"
                if len(placements) < len(star_chart.bodies)
                else None
            ),
        )
    else:
        tenpan = TenpanResult(
            placements=(), overlaps=(), status=STATUS_INDETERMINATE,
            note=(
                "出生時刻が不明で各星が範囲で返るため、天盤通加の重なりは"
                "抽出しない (範囲同士の重なりで事実を断定しない)"
            ),
        )

    # ---- 地盤通関 ----
    if life_palace is None:
        tsukan = TsukanResult(
            source_palace=None, target_branch=None, bodies_at_target=(),
            status=STATUS_INDETERMINATE,
            note="安命法の命宮が確定しないため通関先も決まらない",
        )
    elif not star_chart.time_known:
        tsukan = TsukanResult(
            source_palace=life_palace,
            target_branch=tsukan_target(life_palace),
            bodies_at_target=(), status=STATUS_INDETERMINATE,
            note=(
                "通関先は決まるが、出生時刻が不明で星の宮が範囲のため、"
                "その位置にある星曜は抽出しない"
            ),
        )
    else:
        target = tsukan_target(life_palace)
        tsukan = TsukanResult(
            source_palace=life_palace, target_branch=target,
            bodies_at_target=tuple(
                b.name for b in star_chart.bodies if b.palace == target
            ),
            status=STATUS_DETERMINED,
        )

    # ---- 暗蔵 (月支に対して、節気からの日数で選ぶ) ----
    month_branch = bazi_chart.month_pillar.branch
    if time_known:
        ref_dt = datetime(inp.year, inp.month, inp.day, inp.hour, inp.minute)
    else:
        ref_dt = datetime(inp.year, inp.month, inp.day, 12, 0)
    jie_instant, jie_branch = solar_terms.current_jie(
        ref_dt, cfg.solar_term_backend
    )
    if jie_branch != BRANCH_INDEX[month_branch]:
        # 節入り当日の境界など、参照時刻の取り方で月がずれる場合は
        # 四柱側の月支を正とし、日数は数え直さず判定不能として明示する。
        anzou = AnzouSelection(
            branch=month_branch, day_number=None, stem=None,
            status=STATUS_INDETERMINATE, segments=(),
            note=(
                "参照時刻における節月の支と四柱の月支が一致しないため、"
                "暗蔵の日数を確定しない (境界ケース)"
            ),
        )
    else:
        day_number = (birth_date - jie_instant.date()).days + 1
        anzou = select_anzou_stem(month_branch, day_number)

    # ---- 人盤虚実 ----
    pillar_branches: list[str] = []
    for p in (
        bazi_chart.year_pillar,
        bazi_chart.month_pillar,
        bazi_chart.day_pillar,
        bazi_chart.hour_pillar,
    ):
        if p is not None and p.branch not in pillar_branches:
            pillar_branches.append(p.branch)
    if star_chart.time_known:
        void_bodies = tuple(
            b.name
            for b in star_chart.bodies
            if b.palace is not None and b.palace in bazi_chart.kongwang
        )
        actual_bodies = tuple(
            b.name
            for b in star_chart.bodies
            if b.palace is not None and b.palace in pillar_branches
        )
        bodies_status = STATUS_DETERMINED
        jinban_note = (
            "陽干・陰干による虚実の振り分けは解釈分岐のため適用していない。"
            "旬空の支を虚の位置、四柱の地支を実の位置として抽出した"
            + (
                " (出生時刻不明のため時柱を除く三柱の地支)"
                if not time_known
                else ""
            )
        )
    else:
        void_bodies = ()
        actual_bodies = ()
        bodies_status = STATUS_INDETERMINATE
        jinban_note = (
            "陽干・陰干による虚実の振り分けは解釈分岐のため適用していない。"
            "出生時刻が不明で星の宮が範囲のため、虚地・実地にある星の"
            "抽出はしない (旬空と四柱の地支そのものは抽出する)"
        )
    jinban = JinbanResult(
        void_branches=bazi_chart.kongwang,
        actual_branches=tuple(pillar_branches),
        void_bodies=void_bodies,
        actual_bodies=actual_bodies,
        yin_yang_rule_status=STATUS_AMBIGUOUS,
        bodies_status=bodies_status,
        note=jinban_note,
    )

    # ---- 照合 (当機の設計案による機械検出) ----
    cross_checks: list[CrossCheck] = []
    # 命宮: 安命法 (星平会海) と卯上起命 (七政四余) は、同じ「命宮」を
    # 違う古典方式で決める。両方式の結果の一致・不一致は事実として
    # 検出できる (どちらを正とするかは判断しない)。
    shichisei_life = star_chart.life_palace
    if life_palace is None or shichisei_life is None:
        cross_checks.append(CrossCheck(
            topic="命宮",
            star_value=life_palace,
            bazi_value=shichisei_life,
            result=STATUS_INDETERMINATE,
            note=(
                "安命法 (星平会海巻五・月順方式) と卯上起命 (七政四余・"
                "太陽宮方式) の照合。どちらかが確定しないため判定不能"
            ),
        ))
    else:
        cross_checks.append(CrossCheck(
            topic="命宮",
            star_value=life_palace,
            bazi_value=shichisei_life,
            result=STATUS_MATCH if life_palace == shichisei_life else STATUS_MISMATCH,
            note=(
                "安命法 (星平会海巻五・月順方式) と卯上起命 (七政四余・"
                "太陽宮方式) の照合。方式が違うため不一致はあり得ることであり、"
                "どちらを採用するかは古典に統一規則が無いため判断しない"
            ),
        ))
    # 中核の五行: 星盤側は安命法の命宮の宮主 (命主) の五行、子平側は
    # 日干 (日主) の五行。指す対象が異なる概念同士の五行の一致・不一致を
    # 事実として記録するに留める (設計案)。
    day_stem = bazi_chart.day_pillar.stem
    day_element = STEM_ELEMENT[STEMS.index(day_stem)]
    if life_palace_ruler is None:
        cross_checks.append(CrossCheck(
            topic="中核の五行",
            star_value=None,
            bazi_value=day_element,
            result=STATUS_INDETERMINATE,
            note=(
                "星盤側の命主 (安命法の命宮の宮主) が確定しないため判定不能。"
                "この照合は当機の設計案であり、古典の対応表ではない"
            ),
        ))
    else:
        life_element = BODY_ELEMENTS[life_palace_ruler]
        cross_checks.append(CrossCheck(
            topic="中核の五行",
            star_value=life_element,
            bazi_value=day_element,
            result=(
                STATUS_MATCH if life_element == day_element else STATUS_MISMATCH
            ),
            note=(
                f"星盤側は命主 {life_palace_ruler} の五行、子平側は日主 "
                f"{day_stem} の五行。この照合は当機の設計案であり、古典の"
                "対応表ではない (指す対象が異なる概念同士の比較であるため、"
                "一致・不一致から吉凶は判断しない)"
            ),
        ))

    return SeiheiChart(
        year=inp.year, month=inp.month, day=inp.day, hour=inp.hour,
        minute=inp.minute, second=inp.second,
        tz_offset_hours=inp.tz_offset_hours,
        longitude_deg=inp.longitude_deg,
        lunar_month=inp.lunar_month,
        time_known=time_known,
        hour_branch=hour_branch,
        profile="xingping_huihai",
        node_method=star_chart.node_method,
        rahu_node=star_chart.rahu_node,
        ziqi_model=star_chart.ziqi_model,
        star_chart=star_chart,
        bazi_chart=bazi_chart,
        life_palace=life_palace,
        life_palace_status=life_status,
        life_palace_palace_ruler=life_palace_ruler,
        life_palace_mansion_ruler_status=STATUS_UNRESOLVED,
        body_palace=None,
        body_palace_status=STATUS_UNRESOLVED,
        tenpan=tenpan,
        tsukan=tsukan,
        anzou=anzou,
        jinban=jinban,
        cross_checks=tuple(cross_checks),
        warnings=tuple(warnings),
    )


__all__ = [
    "AnzouSelection",
    "CrossCheck",
    "JinbanResult",
    "SeiheiChart",
    "SeiheiChartInput",
    "TenpanBodyPlacement",
    "TenpanOverlap",
    "TenpanResult",
    "TsukanResult",
    "compute_seihei_chart",
    "select_anzou_stem",
    "xingping_life_palace",
]
