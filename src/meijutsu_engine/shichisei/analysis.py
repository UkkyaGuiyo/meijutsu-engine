"""七政四余の判断規則 (Phase 28)。

chart モジュールが計算した位置・宮・宿に対して、E.L.I.S. 調査 #09 の
判断規則を機械的に適用する。行うのは次の範囲までであり、吉凶の総合
判断・スコア化・占断 prose の生成はしない:

- 宮主・度主の対応付けと、命主・身主の決定
- 入垣 (星が自ら主宰する宮に入る)・升殿 (星が自ら主宰する宿に入る)
  の機械抽出
- 廟旺などの状態判定 (規則セットは設定化し、出典を保持する)
- 命主の五行を基準にした他の星曜の分類 (恩・難・比・子・制)
- 星同士の関係 (同宮・対宮・三合) の機械抽出。黄経差の実数値を
  併記するだけで、オーブ (許容角) による成立判定は行わない
  (古典に共通基準が確認できないため)

欠けた情報を推測で埋めない:
- 廟旺表に記載の無いカテゴリは None のまま保持する (例: 『三辰通載』
  総論系で木星の「旺」は表に無い)。
- 四余の五行は仕様 #09 に無いため、五行関係では四余を対象外として
  明示する。近世以降の「恩・用・仇・難」四分類は古典での明確な出典が
  確認できないため実装しない。
- 七強五弱は人事十二宮の名前に対する分類だが、人事宮の並び
  (命宮からの順行・逆行) は仕様 #09 では確定していない。したがって
  規則セットのデータと出典だけを保持し、地支宮への適用は未確定として
  明示する。紫微斗数の人事宮の並び・宮名は別物であり、流用しない。
- 出生時刻が不明な場合、確定できる項目だけを返し、命主など時刻に
  依存する項目は判定不能と明示する。

出典仕様: notes/elis_research_09_shichisei.md (E.L.I.S. 調査 #09)
"""
from __future__ import annotations

from dataclasses import dataclass

from .chart import (
    STATUS_CANDIDATES,
    STATUS_DETERMINED,
    STATUS_HELD,
    STATUS_INDETERMINATE,
    ShichiseiChart,
    _catalog_starts,
    _mansion_of,
)
from .constants import (
    BODY_ELEMENTS,
    BRANCH_INDEX,
    DIGNITY_RULESET_SOURCES,
    DIGNITY_RULESET_UNIMPLEMENTED_SOURCES,
    DIGNITY_RULESETS,
    MANSION_CATALOGS,
    MANSION_RULERS,
    PALACE_BRANCH_BY_BLOCK,
    PALACE_RULERS,
    PALACE_STRENGTH_RULESETS,
)

STATUS_NOT_APPLICABLE = "対象外"
STATUS_NONE = "なし"
STATUS_POSSIBLE = "候補"

# ---------------------------------------------------------------------------
# 五行の関係
# ---------------------------------------------------------------------------
# 相生: 木→火→土→金→水→木 (キーが生む相手)
ELEMENT_GENERATES: dict[str, str] = {
    "木": "火", "火": "土", "土": "金", "金": "水", "水": "木",
}
# 相剋: 木→土→水→火→金→木 (キーが剋す相手)
ELEMENT_CONTROLS: dict[str, str] = {
    "木": "土", "土": "水", "水": "火", "火": "金", "金": "木",
}


def element_relation(base_element: str, other_element: str) -> str:
    """基準の五行 base から見た other の関係を返す。

    生我者 (other が base を生む) = 恩 / 克我者 (other が base を剋す)
    = 難 / 同じ五行 = 比 / 我生者 (base が other を生む) = 子 /
    我克者 (base が other を剋す) = 制 (E.L.I.S. 調査 #09)。
    """
    if other_element == base_element:
        return "比"
    if ELEMENT_GENERATES[other_element] == base_element:
        return "恩"
    if ELEMENT_CONTROLS[other_element] == base_element:
        return "難"
    if ELEMENT_GENERATES[base_element] == other_element:
        return "子"
    # 残りは ELEMENT_CONTROLS[base_element] == other_element の場合のみ
    return "制"


# ---------------------------------------------------------------------------
# 結果の型
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BodyRulerFacts:
    """一つの星の宮主・度主・入垣・升殿・廟旺 (時刻が確定している場合)。"""

    name: str
    kind: str  # "七政" | "四余"
    palace: str | None
    palace_ruler: str | None  # その宮の宮主
    mansion: str | None
    mansion_ruler: str | None  # その宿の度主
    # 入垣・升殿。四余は宮主・度主表の主宰者として現れないため None
    # (対象外)。位置が無い星 (紫気の判定保留) も None。
    in_own_palace: bool | None
    in_own_mansion: bool | None
    dignity_states: tuple[str, ...]  # 該当した廟旺カテゴリ (廟・旺・楽・…)
    status: str


@dataclass(frozen=True)
class BodyRangeRulerFacts:
    """一つの星の宮主・度主など (出生時刻が不明で範囲で返る場合)。"""

    name: str
    kind: str
    palaces_visited: tuple[str, ...]
    palace_rulers: tuple[str, ...]  # 訪問した宮の宮主 (重複なし・訪問順)
    mansions_visited: tuple[str, ...]
    mansion_rulers: tuple[str, ...]
    # "確定" (訪問範囲すべてが自ら主宰) / "候補" (一部が該当) /
    # "なし" / "対象外" (四余)
    in_own_palace: str
    in_own_mansion: str
    # (宮, その宮での廟旺カテゴリ) の列。訪問した宮ごとに評価する
    dignity_candidates: tuple[tuple[str, tuple[str, ...]], ...]
    status: str


@dataclass(frozen=True)
class RulerResult:
    """命主・身主の決定結果。"""

    body: str | None
    candidates: tuple[str, ...]
    status: str  # 確定 / 候補併記 / 判定不能 / 判定保留
    method: str
    basis: str | None  # 根拠 (どの宮・宿から決めたか)
    note: str | None = None


@dataclass(frozen=True)
class ElementRelationEntry:
    """命主の五行を基準にした一つの星の分類。"""

    body: str
    element: str | None  # 四余は仕様に無いため None
    relation: str | None  # 恩・難・比・子・制。基準自身と対象外は None
    status: str
    note: str | None = None


@dataclass(frozen=True)
class ElementRelations:
    base_body: str | None  # 命主
    base_element: str | None
    entries: tuple[ElementRelationEntry, ...]
    status: str
    note: str | None = None


@dataclass(frozen=True)
class PalaceStrengthResult:
    """七強五弱の規則セットと、その適用可否。

    人事十二宮の並びが仕様未確定のため、地支宮への適用は行わない
    (application_status は常に「未確定」)。保持するのは規則セットの
    データと出典だけである。
    """

    ruleset: str
    source: str
    strong_personal_palaces: tuple[str, ...]
    weak_personal_palaces: tuple[str, ...]
    application_status: str
    note: str


@dataclass(frozen=True)
class BodyRelation:
    """星同士の関係の事実 (吉凶の断定はしない)。"""

    body_a: str
    body_b: str
    relation: str  # "同宮" | "対宮" | "三合"
    longitude_difference_deg: float  # 黄経差の実数値 (0〜180、事実の併記)


@dataclass(frozen=True)
class ShichiseiAnalysis:
    palace_rulers: dict[str, str]
    mansion_rulers: dict[str, str]
    body_facts: tuple[BodyRulerFacts, ...]
    body_range_facts: tuple[BodyRangeRulerFacts, ...]
    life_ruler: RulerResult
    body_ruler: RulerResult
    dignity_ruleset: str
    dignity_ruleset_source: str
    element_relations: ElementRelations
    palace_strength: PalaceStrengthResult
    relations: tuple[BodyRelation, ...]
    relations_status: str
    warnings: tuple[str, ...] = ()


# 三合のグループ (地支 index の集合): 申子辰・亥卯未・寅午戌・巳酉丑
_TRIPLICITY_GROUPS: tuple[frozenset, ...] = (
    frozenset({8, 0, 4}),  # 申・子・辰
    frozenset({11, 3, 7}),  # 亥・卯・未
    frozenset({2, 6, 10}),  # 寅・午・戌
    frozenset({5, 9, 1}),  # 巳・酉・丑
)


def _triplicity_group(branch_index: int) -> frozenset:
    for group in _TRIPLICITY_GROUPS:
        if branch_index in group:
            return group
    raise AssertionError("unreachable")


def _unique_in_order(values) -> tuple:
    seen: list = []
    for v in values:
        if v not in seen:
            seen.append(v)
    return tuple(seen)


# ---------------------------------------------------------------------------
# 命主・身主
# ---------------------------------------------------------------------------
def _life_ruler(chart: ShichiseiChart) -> RulerResult:
    method = chart.life_ruler_method
    if chart.life_palace is not None:
        if method == "palace_ruler":
            return RulerResult(
                body=PALACE_RULERS[chart.life_palace],
                candidates=(),
                status=STATUS_DETERMINED,
                method=method,
                basis=f"命宮 {chart.life_palace} の宮主",
            )
        # degree_ruler: 命点 (命宮の中の命度) がある宿の度主
        if chart.life_degree_in_palace_deg is None:
            return RulerResult(
                body=None, candidates=(), status=STATUS_INDETERMINATE,
                method=method, basis=None,
                note="命宮は確定しているが命度が無いため、命点の宿が決まらない",
            )
        block = PALACE_BRANCH_BY_BLOCK.index(chart.life_palace)
        life_longitude = (
            block * 30.0 + chart.life_degree_in_palace_deg
        ) % 360.0
        catalog = MANSION_CATALOGS[chart.mansion_catalog]
        starts = _catalog_starts(chart.determinant_longitudes, catalog)
        mansion, _deg, _width = _mansion_of(life_longitude, starts)
        return RulerResult(
            body=MANSION_RULERS[mansion],
            candidates=(),
            status=STATUS_DETERMINED,
            method=method,
            basis=(
                f"命点 (命宮 {chart.life_palace} の命度 "
                f"{chart.life_degree_in_palace_deg:.3f} 度、黄経 "
                f"{life_longitude:.3f} 度) がある宿 {mansion} の度主"
            ),
        )
    if chart.life_palace_candidates:
        if method == "palace_ruler":
            candidates = _unique_in_order(
                PALACE_RULERS[p] for p in chart.life_palace_candidates
            )
            return RulerResult(
                body=None, candidates=candidates,
                status=STATUS_CANDIDATES, method=method,
                basis="命宮の候補それぞれの宮主",
                note="命宮が候補併記のため命主も候補併記とする",
            )
        return RulerResult(
            body=None, candidates=(), status=STATUS_INDETERMINATE,
            method=method, basis=None,
            note="命宮が候補併記で命度も確定しないため、命点の宿が決まらない",
        )
    return RulerResult(
        body=None, candidates=(), status=STATUS_INDETERMINATE,
        method=method, basis=None,
        note="命宮が判定不能のため命主も判定不能 (推測で埋めない)",
    )


def _body_ruler(chart: ShichiseiChart) -> RulerResult:
    method = "moon_degree_ruler"
    if chart.time_known:
        moon = next((b for b in chart.bodies if b.name == "月"), None)
        if moon is not None and moon.mansion is not None:
            return RulerResult(
                body=MANSION_RULERS[moon.mansion],
                candidates=(),
                status=STATUS_DETERMINED,
                method=method,
                basis=f"太陰がある宿 {moon.mansion} の度主",
            )
        return RulerResult(
            body=None, candidates=(), status=STATUS_INDETERMINATE,
            method=method, basis=None,
            note="太陰の宿が確定しないため身主も判定不能",
        )
    moon_range = next((r for r in chart.body_ranges if r.name == "月"), None)
    if moon_range is not None and moon_range.mansions_visited:
        candidates = _unique_in_order(
            MANSION_RULERS[m] for m in moon_range.mansions_visited
        )
        if len(candidates) == 1:
            return RulerResult(
                body=candidates[0], candidates=(),
                status=STATUS_DETERMINED, method=method,
                basis=(
                    f"太陰が範囲内を通る宿 "
                    f"{'・'.join(moon_range.mansions_visited)} の度主"
                ),
            )
        return RulerResult(
            body=None, candidates=candidates,
            status=STATUS_CANDIDATES, method=method,
            basis="太陰が範囲内を通る宿それぞれの度主",
            note="出生時刻が不明で太陰の宿が一意に決まらないため候補併記",
        )
    return RulerResult(
        body=None, candidates=(), status=STATUS_INDETERMINATE,
        method=method, basis=None,
        note="太陰の宿が確定しないため身主も判定不能",
    )


# ---------------------------------------------------------------------------
# 五行関係
# ---------------------------------------------------------------------------
def _element_relations(life_ruler: RulerResult) -> ElementRelations:
    if life_ruler.status != STATUS_DETERMINED or life_ruler.body is None:
        return ElementRelations(
            base_body=None, base_element=None, entries=(),
            status=life_ruler.status,
            note=(
                "命主が確定しないため五行関係も判定しない "
                f"(命主の状態: {life_ruler.status})"
            ),
        )
    base = life_ruler.body
    base_element = BODY_ELEMENTS[base]
    entries: list[ElementRelationEntry] = []
    for name in ("日", "月", "木", "火", "土", "金", "水"):
        element = BODY_ELEMENTS[name]
        if name == base:
            entries.append(ElementRelationEntry(
                body=name, element=element, relation=None,
                status=STATUS_DETERMINED, note="基準 (命主自身)",
            ))
        else:
            entries.append(ElementRelationEntry(
                body=name, element=element,
                relation=element_relation(base_element, element),
                status=STATUS_DETERMINED,
            ))
    for name in ("羅睺", "計都", "月孛", "紫気"):
        entries.append(ElementRelationEntry(
            body=name, element=None, relation=None,
            status=STATUS_NOT_APPLICABLE,
            note="四余の五行は仕様 #09 に無いため分類対象外 (推測で割り当てない)",
        ))
    return ElementRelations(
        base_body=base, base_element=base_element,
        entries=tuple(entries), status=STATUS_DETERMINED,
    )


# ---------------------------------------------------------------------------
# 本体
# ---------------------------------------------------------------------------
def analyze_shichisei_chart(chart: ShichiseiChart) -> ShichiseiAnalysis:
    dignity_table = DIGNITY_RULESETS[chart.dignity_ruleset]
    warnings: list[str] = []

    # ---- 各星の事実 (宮主・度主・入垣・升殿・廟旺) ----
    body_facts: list[BodyRulerFacts] = []
    for b in chart.bodies:
        if b.longitude_deg is None or b.palace is None or b.mansion is None:
            body_facts.append(BodyRulerFacts(
                name=b.name, kind=b.kind, palace=None, palace_ruler=None,
                mansion=None, mansion_ruler=None, in_own_palace=None,
                in_own_mansion=None, dignity_states=(), status=b.status,
            ))
            continue
        is_ruler = b.name in BODY_ELEMENTS  # 主宰者として現れるのは七政のみ
        body_facts.append(BodyRulerFacts(
            name=b.name, kind=b.kind,
            palace=b.palace, palace_ruler=PALACE_RULERS[b.palace],
            mansion=b.mansion, mansion_ruler=MANSION_RULERS[b.mansion],
            in_own_palace=(
                PALACE_RULERS[b.palace] == b.name if is_ruler else None
            ),
            in_own_mansion=(
                MANSION_RULERS[b.mansion] == b.name if is_ruler else None
            ),
            dignity_states=dignity_table[b.name].states_at(b.palace),
            status=b.status,
        ))
    if any(b.status == STATUS_HELD for b in chart.bodies):
        warnings.append(
            "位置が判定保留の星 (紫気など) は宮主・度主・廟旺の判定と"
            "関係抽出から外し、判定保留として明示する"
        )

    body_range_facts: list[BodyRangeRulerFacts] = []
    for r in chart.body_ranges:
        is_ruler = r.name in BODY_ELEMENTS

        def _own_status(visited: tuple[str, ...], rulers: dict) -> str:
            if not is_ruler:
                return STATUS_NOT_APPLICABLE
            hits = [rulers[v] == r.name for v in visited]
            if hits and all(hits):
                return STATUS_DETERMINED
            if any(hits):
                return STATUS_POSSIBLE
            return STATUS_NONE

        body_range_facts.append(BodyRangeRulerFacts(
            name=r.name, kind=r.kind,
            palaces_visited=r.palaces_visited,
            palace_rulers=_unique_in_order(
                PALACE_RULERS[p] for p in r.palaces_visited
            ),
            mansions_visited=r.mansions_visited,
            mansion_rulers=_unique_in_order(
                MANSION_RULERS[m] for m in r.mansions_visited
            ),
            in_own_palace=_own_status(r.palaces_visited, PALACE_RULERS),
            in_own_mansion=_own_status(r.mansions_visited, MANSION_RULERS),
            dignity_candidates=tuple(
                (p, dignity_table[r.name].states_at(p))
                for p in r.palaces_visited
            ),
            status=r.status,
        ))

    # ---- 命主・身主と五行関係 ----
    life_ruler = _life_ruler(chart)
    body_ruler = _body_ruler(chart)
    element_relations = _element_relations(life_ruler)

    # ---- 七強五弱 (データと出典のみ。人事宮への適用は未確定) ----
    strength = PALACE_STRENGTH_RULESETS[chart.palace_strength_ruleset]
    palace_strength = PalaceStrengthResult(
        ruleset=chart.palace_strength_ruleset,
        source=strength.source,
        strong_personal_palaces=strength.strong,
        weak_personal_palaces=strength.weak,
        application_status="未確定",
        note=(
            "人事十二宮の並び (命宮からの順行・逆行) は仕様 #09 では"
            "確定していないため、地支宮への適用は行わない。規則セットの"
            "データと出典のみを保持する。紫微斗数の人事宮の並び・宮名 "
            "(夫妻・子女・父母など) は別物であり流用しない"
        ),
    )

    # ---- 星同士の関係抽出 ----
    relations: list[BodyRelation] = []
    if chart.time_known:
        placed = [b for b in chart.bodies if b.palace is not None]
        for i, a in enumerate(placed):
            for b in placed[i + 1:]:
                ia, ib = BRANCH_INDEX[a.palace], BRANCH_INDEX[b.palace]
                if ia == ib:
                    relation = "同宮"
                elif (ia - ib) % 12 == 6:
                    relation = "対宮"
                elif _triplicity_group(ia) is _triplicity_group(ib):
                    relation = "三合"
                else:
                    continue
                diff = abs(a.longitude_deg - b.longitude_deg) % 360.0
                relations.append(BodyRelation(
                    body_a=a.name, body_b=b.name, relation=relation,
                    longitude_difference_deg=min(diff, 360.0 - diff),
                ))
        relations_status = STATUS_DETERMINED
    else:
        relations_status = STATUS_INDETERMINATE
        warnings.append(
            "出生時刻が不明なため星同士の関係 (同宮・対宮・三合) は"
            "抽出しない (範囲同士の重なりで関係を断定しない)"
        )

    return ShichiseiAnalysis(
        palace_rulers=dict(PALACE_RULERS),
        mansion_rulers=dict(MANSION_RULERS),
        body_facts=tuple(body_facts),
        body_range_facts=tuple(body_range_facts),
        life_ruler=life_ruler,
        body_ruler=body_ruler,
        dignity_ruleset=chart.dignity_ruleset,
        dignity_ruleset_source=DIGNITY_RULESET_SOURCES[chart.dignity_ruleset],
        element_relations=element_relations,
        palace_strength=palace_strength,
        relations=tuple(relations),
        relations_status=relations_status,
        warnings=tuple(warnings),
    )


__all__ = [
    "BodyRelation",
    "BodyRangeRulerFacts",
    "BodyRulerFacts",
    "ElementRelations",
    "ElementRelationEntry",
    "PalaceStrengthResult",
    "RulerResult",
    "ShichiseiAnalysis",
    "analyze_shichisei_chart",
    "element_relation",
]
