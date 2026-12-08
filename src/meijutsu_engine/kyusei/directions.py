"""九星気学の方位の吉凶判定 (Phase 23)。

盤 (年盤・月盤・日盤・時盤) と本命星・月命星から、各種の凶方位と
吉方位を機械判定する (調査 #07 §4)。判定は個別の規則ごとに分離し、
流派差のある項目は設定として切り替えられるようにする:

- 五黄殺・暗剣殺: 五黄が回座する方位とその正反対。五黄が中宮に
  いる場合はどちらも成立しない (調査 #07 §3-4)。
- 破 (歳破・月破・日破・時破): その盤の対象支と冲する支の方位。
  冲は支 index + 6 (mod 12)。対象範囲は設定 kyusei_break_scope
  (初期値 "palace" = 宮全体 / "branch_30deg" = 支の 30 度セクター)。
- 本命殺・本命的殺: 本命星が回座する方位とその正反対。本命星が
  中宮に入る場合はどちらも成立しない。「八方塞がり」は運勢上の
  呼称として別項目 (happo_fusagari) に記録し、方位判定とは分ける。
- 月命殺・月命的殺: 月命星について同様。採用は設定
  kyusei_getsumei_satsu_mode (初期値 "reference" = 参考表示とし
  凶方位には含めない / "active" / "disabled")。
- 定位対冲: 各星が定位の正反対に回座している状態の検出。扱いは
  設定 kyusei_position_opposition_mode (初期値 "reference" =
  検出フラグのみ / "bad" / "disabled")。
- 五行関係と吉方: 本命星から見た各方位の星との五行関係
  (生気・比和・退気・殺気・死気) を判定し、最大吉方 (本命星と
  月命星の両方から見て吉の星が回座する方位から凶方位を除いた
  もの) と小吉方 (本命星のみの吉) を区別する (調査 #07 §4-4・§4-5)。
- 同会吉方: 一方式のみを実装する (唯一の定義ではない。調査 #07
  §4-6)。年盤・月盤のみに適用し、日盤・時盤には適用しない。

方位の区画 (30/60 度・45 度・12 方位) と北の基準 (真北・磁北) は
方位・移動計算レイヤーの分岐であり、本モジュールの宮単位の判定
には含めない (破の 30 度方式のみ、支セクターとして併記する)。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import MeijutsuConfig
from ..constants import BRANCHES
from .chart import star_palace
from .constants import (
    BRANCH_PALACES,
    HOME_STAR_BY_PALACE,
    OPPOSITE_PALACE,
    STARS,
)

# ---------------------------------------------------------------------------
# 五行関係
# ---------------------------------------------------------------------------

# 相生: 木 -> 火 -> 土 -> 金 -> 水 -> 木
GENERATES: dict[str, str] = {
    "木": "火", "火": "土", "土": "金", "金": "水", "水": "木",
}
# 相剋: 木 -> 土 -> 水 -> 火 -> 金 -> 木
CONTROLS: dict[str, str] = {
    "木": "土", "土": "水", "水": "火", "火": "金", "金": "木",
}

RELATION_SEIKI = "生気"    # 相手が自分を生む (大吉)
RELATION_HIWA = "比和"     # 同じ五行 (吉)
RELATION_TAIKI = "退気"    # 自分が相手を生む (吉)
RELATION_SAKKI = "殺気"    # 相手が自分を剋す (凶)
RELATION_SHIKI = "死気"    # 自分が相手を剋す (凶)

# 関係の一般的評価 (園田 1934: 生気=大吉 / 比和・退気=吉 / 殺気・
# 死気=凶)。評価の付け方自体には流派差がある (調査 #07 §4-4)。
RELATION_EVALUATION: dict[str, str] = {
    RELATION_SEIKI: "大吉",
    RELATION_HIWA: "吉",
    RELATION_TAIKI: "吉",
    RELATION_SAKKI: "凶",
    RELATION_SHIKI: "凶",
}

# 相剋関係 (同会吉方の判定で使う)
KEKKOKU_RELATIONS = (RELATION_SAKKI, RELATION_SHIKI)


def element_relation(base_star: int, other_star: int) -> str:
    """base_star から見た other_star との五行関係を返す。

    相手が自分を生む=生気 / 同じ五行=比和 / 自分が相手を生む=退気 /
    相手が自分を剋す=殺気 / 自分が相手を剋す=死気。
    例 (本命星が一白水星): 六白・七赤 (金) は金生水で生気、
    三碧・四緑 (木) は水生木で退気、二黒・五黄・八白 (土) は
    土剋水で殺気、九紫 (火) は水剋火で死気 (調査 #07 §4-4)。
    """
    base = STARS[base_star].element
    other = STARS[other_star].element
    if other == base:
        return RELATION_HIWA
    if GENERATES[other] == base:
        return RELATION_SEIKI
    if GENERATES[base] == other:
        return RELATION_TAIKI
    if CONTROLS[other] == base:
        return RELATION_SAKKI
    return RELATION_SHIKI


def direction_relations(
    chart: dict[str, int], base_star: int
) -> dict[str, dict]:
    """盤の 8 方位について、base_star から見た回座星との五行関係を返す。

    戻り値: 宮キー -> {"star", "relation", "evaluation"}。中宮は
    方位ではないため含めない。
    """
    out: dict[str, dict] = {}
    for palace, star in chart.items():
        if palace == "center":
            continue
        rel = element_relation(base_star, star)
        out[palace] = {
            "star": star,
            "relation": rel,
            "evaluation": RELATION_EVALUATION[rel],
        }
    return out


# ---------------------------------------------------------------------------
# 破 (歳破・月破・日破・時破)
# ---------------------------------------------------------------------------

# 盤種別ごとの破の名称
BREAK_NAMES: dict[str, str] = {
    "year": "歳破",
    "month": "月破",
    "day": "日破",
    "hour": "時破",
}

CHART_KINDS = tuple(BREAK_NAMES)


@dataclass(frozen=True)
class BreakResult:
    """破の判定結果 (その盤の対象支と冲する支の方位)。"""

    chart_kind: str            # "year" / "month" / "day" / "hour"
    name: str                  # 歳破 / 月破 / 日破 / 時破
    base_branch_index: int     # 対象支の index (子=0)
    base_branch: str
    opposing_branch_index: int  # 冲する支の index (base + 6 mod 12)
    opposing_branch: str
    scope: str                 # "palace" / "branch_30deg"
    palace: str | None         # scope="palace" のときの対象宮
    sector_center_deg: float | None  # scope="branch_30deg" のときの
    #                                  セクター中心角 (北から時計回り)
    sector_width_deg: float | None   # 同、セクター幅 (30 度)

    def as_dict(self) -> dict:
        return {
            "chart_kind": self.chart_kind,
            "name": self.name,
            "base_branch_index": self.base_branch_index,
            "base_branch": self.base_branch,
            "opposing_branch_index": self.opposing_branch_index,
            "opposing_branch": self.opposing_branch,
            "scope": self.scope,
            "palace": self.palace,
            "sector_center_deg": self.sector_center_deg,
            "sector_width_deg": self.sector_width_deg,
        }


def opposing_branch_index(branch_index: int) -> int:
    """支の冲 (index + 6 mod 12)。"""
    return (branch_index + 6) % 12


def break_for_branch(
    chart_kind: str,
    base_branch_index: int,
    config: MeijutsuConfig | None = None,
) -> BreakResult:
    """盤種別と対象支 index から破を求める。

    対象範囲は設定 kyusei_break_scope に従う。"palace" (初期値) では
    冲する支が属する宮全体、"branch_30deg" では冲する支の 30 度
    セクター (中心角 = 支 index x 30 度、北から時計回り) を対象とする。
    """
    config = config or MeijutsuConfig()
    if chart_kind not in BREAK_NAMES:
        raise ValueError(f"unknown chart_kind: {chart_kind}")
    if not 0 <= base_branch_index <= 11:
        raise ValueError(f"branch index must be 0..11: {base_branch_index}")
    opp = opposing_branch_index(base_branch_index)
    scope = config.kyusei_break_scope
    if scope == "palace":
        return BreakResult(
            chart_kind=chart_kind,
            name=BREAK_NAMES[chart_kind],
            base_branch_index=base_branch_index,
            base_branch=BRANCHES[base_branch_index],
            opposing_branch_index=opp,
            opposing_branch=BRANCHES[opp],
            scope=scope,
            palace=BRANCH_PALACES[opp],
            sector_center_deg=None,
            sector_width_deg=None,
        )
    return BreakResult(
        chart_kind=chart_kind,
        name=BREAK_NAMES[chart_kind],
        base_branch_index=base_branch_index,
        base_branch=BRANCHES[base_branch_index],
        opposing_branch_index=opp,
        opposing_branch=BRANCHES[opp],
        scope=scope,
        palace=None,
        sector_center_deg=float(opp * 30),
        sector_width_deg=30.0,
    )


# ---------------------------------------------------------------------------
# 盤の方位判定 (凶方位)
# ---------------------------------------------------------------------------


@dataclass
class DirectionAnalysis:
    """1 つの盤に対する凶方位の機械判定結果。

    bad_directions は「凶方位として数える宮」の集合 (最大吉方・
    同会吉方の除外に使う)。reference_directions は参考表示に留める
    宮 (月命殺の参考モード、定位対冲の参考モード) で、bad には
    含めない。破が 30 度方式の場合は宮単位の集合には含めず、
    BreakResult 側に保持する (宮の一部のみが対象のため)。
    """

    chart_kind: str
    honmei_star: int
    getsumei_star: int | None
    goou_satsu: str | None          # 五黄殺の宮 (五黄が中宮なら None)
    anken_satsu: str | None         # 暗剣殺の宮 (同上)
    ha: BreakResult | None          # 破 (対象支が与えられた場合のみ)
    honmei_satsu: str | None        # 本命殺の宮 (本命星が中宮なら None)
    honmei_tekisatsu: str | None    # 本命的殺の宮 (同上)
    getsumei_satsu: str | None      # 月命殺の宮 (未採用・中宮なら None)
    getsumei_tekisatsu: str | None  # 月命的殺の宮 (同上)
    getsumei_satsu_mode: str        # "reference" / "active" / "disabled"
    position_oppositions: tuple[int, ...]  # 定位対冲になっている星
    position_opposition_mode: str   # "reference" / "bad" / "disabled"
    happo_fusagari: bool            # 本命星が中宮 (八方塞がりの呼称)
    bad_directions: frozenset = frozenset()
    reference_directions: frozenset = frozenset()
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {
            "chart_kind": self.chart_kind,
            "honmei_star": self.honmei_star,
            "getsumei_star": self.getsumei_star,
            "goou_satsu": self.goou_satsu,
            "anken_satsu": self.anken_satsu,
            "ha": self.ha.as_dict() if self.ha else None,
            "honmei_satsu": self.honmei_satsu,
            "honmei_tekisatsu": self.honmei_tekisatsu,
            "getsumei_satsu": self.getsumei_satsu,
            "getsumei_tekisatsu": self.getsumei_tekisatsu,
            "getsumei_satsu_mode": self.getsumei_satsu_mode,
            "position_oppositions": list(self.position_oppositions),
            "position_opposition_mode": self.position_opposition_mode,
            "happo_fusagari": self.happo_fusagari,
            "bad_directions": sorted(self.bad_directions),
            "reference_directions": sorted(self.reference_directions),
            "notes": list(self.notes),
        }


def _satsu_pair(chart: dict[str, int], star: int) -> tuple[str | None, str | None]:
    """星が回座する宮 (殺) とその正反対 (的殺) を返す。

    星が中宮にいる場合はどちらも成立しないため (None, None)。
    """
    palace = star_palace(chart, star)
    if palace == "center":
        return None, None
    return palace, OPPOSITE_PALACE[palace]


def detect_position_oppositions(chart: dict[str, int]) -> tuple[int, ...]:
    """定位対冲 (星が定位の正反対に回座している状態) の星を検出する。

    五黄は定位が中宮で正反対が無いため対象外とする。
    """
    out: list[int] = []
    for star in range(1, 10):
        home = STARS[star].home_palace
        if home == "center":
            continue
        if star_palace(chart, star) == OPPOSITE_PALACE[home]:
            out.append(star)
    return tuple(out)


def analyze_directions(
    chart: dict[str, int],
    chart_kind: str,
    honmei_star: int,
    getsumei_star: int | None = None,
    base_branch_index: int | None = None,
    config: MeijutsuConfig | None = None,
) -> DirectionAnalysis:
    """盤 chart に対する凶方位を機械判定する。

    chart_kind は "year" / "month" / "day" / "hour" (破の名称と
    同会の適用可否に使う)。base_branch_index は破の対象支
    (年盤=年支 / 月盤=月支 / 日盤=日支 / 時盤=時支 の index)。
    与えなければ破は判定しない。
    """
    config = config or MeijutsuConfig()
    if chart_kind not in BREAK_NAMES:
        raise ValueError(f"unknown chart_kind: {chart_kind}")
    notes: list[str] = []

    goou_satsu, anken_satsu = _satsu_pair(chart, 5)
    if goou_satsu is None:
        notes.append("五黄が中宮のため五黄殺・暗剣殺は成立しない")

    honmei_satsu, honmei_tekisatsu = _satsu_pair(chart, honmei_star)
    happo_fusagari = star_palace(chart, honmei_star) == "center"
    if happo_fusagari:
        notes.append(
            "本命星が中宮のため本命殺・本命的殺は成立しない"
            " (運勢上の呼称「八方塞がり」は方位判定とは別項目として記録する)"
        )

    getsumei_mode = config.kyusei_getsumei_satsu_mode
    if getsumei_star is None or getsumei_mode == "disabled":
        getsumei_satsu, getsumei_tekisatsu = None, None
        if getsumei_star is not None:
            notes.append("月命殺・月命的殺は設定により判定しない (disabled)")
    else:
        getsumei_satsu, getsumei_tekisatsu = _satsu_pair(chart, getsumei_star)
        if getsumei_satsu is None:
            notes.append("月命星が中宮のため月命殺・月命的殺は成立しない")

    ha = (
        break_for_branch(chart_kind, base_branch_index, config)
        if base_branch_index is not None
        else None
    )

    opp_mode = config.kyusei_position_opposition_mode
    oppositions = (
        detect_position_oppositions(chart) if opp_mode != "disabled" else ()
    )

    bad: set[str] = set()
    reference: set[str] = set()
    for p in (goou_satsu, anken_satsu, honmei_satsu, honmei_tekisatsu):
        if p is not None:
            bad.add(p)
    if ha is not None and ha.palace is not None:
        bad.add(ha.palace)
    elif ha is not None:
        notes.append(
            "破は 30 度方式のため宮単位の凶方位集合には含めない "
            "(BreakResult のセクターを参照)"
        )
    if getsumei_mode == "active":
        for p in (getsumei_satsu, getsumei_tekisatsu):
            if p is not None:
                bad.add(p)
    elif getsumei_mode == "reference":
        for p in (getsumei_satsu, getsumei_tekisatsu):
            if p is not None:
                reference.add(p)
    if opp_mode == "bad":
        for star in oppositions:
            bad.add(star_palace(chart, star))
    elif opp_mode == "reference":
        for star in oppositions:
            reference.add(star_palace(chart, star))

    return DirectionAnalysis(
        chart_kind=chart_kind,
        honmei_star=honmei_star,
        getsumei_star=getsumei_star,
        goou_satsu=goou_satsu,
        anken_satsu=anken_satsu,
        ha=ha,
        honmei_satsu=honmei_satsu,
        honmei_tekisatsu=honmei_tekisatsu,
        getsumei_satsu=getsumei_satsu,
        getsumei_tekisatsu=getsumei_tekisatsu,
        getsumei_satsu_mode=getsumei_mode,
        position_oppositions=oppositions,
        position_opposition_mode=opp_mode,
        happo_fusagari=happo_fusagari,
        bad_directions=frozenset(bad),
        reference_directions=frozenset(reference),
        notes=tuple(notes),
    )


# ---------------------------------------------------------------------------
# 最大吉方・小吉方
# ---------------------------------------------------------------------------


@dataclass
class KippouResult:
    """最大吉方・小吉方の判定結果 (宮キーの組)。

    maximum: 最大吉方 (本命星と月命星の両方から見て吉の星が回座し、
    凶方位でない宮)。small: 小吉方 (本命星のみから見て吉で、
    最大吉方ではなく、凶方位でない宮)。
    """

    maximum: tuple[str, ...]
    small: tuple[str, ...]
    honmei_favorable_stars: tuple[int, ...]
    getsumei_favorable_stars: tuple[int, ...] | None
    maximum_stars: tuple[int, ...]
    favorable_relations: tuple[str, ...]
    use_getsumei: bool
    excluded_bad_directions: tuple[str, ...]
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {
            "maximum": list(self.maximum),
            "small": list(self.small),
            "honmei_favorable_stars": list(self.honmei_favorable_stars),
            "getsumei_favorable_stars": (
                list(self.getsumei_favorable_stars)
                if self.getsumei_favorable_stars is not None
                else None
            ),
            "maximum_stars": list(self.maximum_stars),
            "favorable_relations": list(self.favorable_relations),
            "use_getsumei": self.use_getsumei,
            "excluded_bad_directions": list(self.excluded_bad_directions),
            "notes": list(self.notes),
        }


def favorable_stars(
    base_star: int, favorable_relations: tuple[str, ...]
) -> tuple[int, ...]:
    """base_star から見て、指定した関係に当たる星の組を返す。"""
    return tuple(
        s for s in range(1, 10)
        if element_relation(base_star, s) in favorable_relations
    )


def favorable_directions(
    chart: dict[str, int],
    honmei_star: int,
    getsumei_star: int | None = None,
    bad_directions: frozenset | set = frozenset(),
    config: MeijutsuConfig | None = None,
) -> KippouResult:
    """盤 chart における最大吉方と小吉方を求める。

    「吉」に含める五行関係は設定 kyusei_kippou_favorable_relations
    (初期値: 生気・比和・退気)。月命星の観点を使うかは設定
    kyusei_kippou_use_getsumei (初期値 True)。月命星を使わない
    (または月命星が与えられない) 場合は最大吉方を成立させず、
    本命星のみの吉はすべて小吉方として返す。最大吉方の定義自体に
    流派差があることは調査 #07 §4-5 のとおりであり、本実装は
    「本命・月命の共通吉から凶方位を除外する」方式の一実装である。
    """
    config = config or MeijutsuConfig()
    relations = tuple(config.kyusei_kippou_favorable_relations)
    use_getsumei = bool(config.kyusei_kippou_use_getsumei) and getsumei_star is not None
    notes: list[str] = []
    honmei_fav = favorable_stars(honmei_star, relations)
    getsumei_fav = (
        favorable_stars(getsumei_star, relations) if use_getsumei else None
    )
    if config.kyusei_kippou_use_getsumei and getsumei_star is None:
        notes.append("月命星が与えられないため最大吉方は成立させない")
    if not config.kyusei_kippou_use_getsumei:
        notes.append("設定により月命星を使わないため最大吉方は成立させない")

    bad = set(bad_directions)

    def dirs_for(stars: tuple[int, ...]) -> list[str]:
        star_set = set(stars)
        return [
            palace
            for palace, star in chart.items()
            if palace != "center" and star in star_set and palace not in bad
        ]

    honmei_dirs = dirs_for(honmei_fav)
    if use_getsumei:
        maximum_stars = tuple(s for s in honmei_fav if s in set(getsumei_fav))
        maximum = dirs_for(maximum_stars)
    else:
        maximum_stars = ()
        maximum = []
    small = [p for p in honmei_dirs if p not in set(maximum)]
    return KippouResult(
        maximum=tuple(maximum),
        small=tuple(small),
        honmei_favorable_stars=honmei_fav,
        getsumei_favorable_stars=getsumei_fav,
        maximum_stars=maximum_stars,
        favorable_relations=relations,
        use_getsumei=use_getsumei,
        excluded_bad_directions=tuple(sorted(bad)),
        notes=tuple(notes),
    )


# ---------------------------------------------------------------------------
# 同会吉方
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DoukaiResult:
    """同会吉方の判定結果 (一方式の実装。唯一の定義ではない)。"""

    applicable: bool          # 年盤・月盤かどうか
    established: bool         # 同会吉方が成立するか
    palace: str | None        # 本命星が回座する宮 (対象宮)
    doukai_star: int | None   # 被同会星 (対象宮の定位星)
    reason: str | None        # 不成立・対象外の理由コード
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {
            "applicable": self.applicable,
            "established": self.established,
            "palace": self.palace,
            "doukai_star": self.doukai_star,
            "reason": self.reason,
            "notes": list(self.notes),
        }


_DOUKAI_NOTE = (
    "同会吉方は流派により定義が異なる。本実装は調査 #07 §4-6 の"
    "被同会星方式の一実装であり、唯一の定義ではない"
)


def check_doukai(
    chart: dict[str, int],
    chart_kind: str,
    honmei_star: int,
    bad_directions: frozenset | set = frozenset(),
) -> DoukaiResult:
    """同会吉方 (被同会星方式) の成立を判定する。

    規則: 対象盤で本命星が回座する宮の定位星を被同会星とし、
    被同会星が五黄でなく、本命星と相剋関係 (殺気・死気) でなく、
    その方位に他の凶が重なっていなければ同会吉方とする。
    年盤・月盤のみに適用し、日盤・時盤には適用しない。
    """
    if chart_kind not in BREAK_NAMES:
        raise ValueError(f"unknown chart_kind: {chart_kind}")
    if chart_kind not in ("year", "month"):
        return DoukaiResult(
            applicable=False,
            established=False,
            palace=None,
            doukai_star=None,
            reason="doukai_applies_to_year_and_month_only",
            notes=(_DOUKAI_NOTE, "同会吉方は年盤・月盤のみに適用する"),
        )
    palace = star_palace(chart, honmei_star)
    if palace == "center":
        return DoukaiResult(
            applicable=True,
            established=False,
            palace=None,
            doukai_star=None,
            reason="honmei_in_center",
            notes=(_DOUKAI_NOTE, "本命星が中宮のため同会吉方は成立しない"),
        )
    doukai_star = HOME_STAR_BY_PALACE[palace]
    if doukai_star == 5:
        return DoukaiResult(
            applicable=True,
            established=False,
            palace=palace,
            doukai_star=doukai_star,
            reason="doukai_star_is_goou",
            notes=(_DOUKAI_NOTE, "被同会星が五黄のため同会吉方は成立しない"),
        )
    relation = element_relation(honmei_star, doukai_star)
    if relation in KEKKOKU_RELATIONS:
        return DoukaiResult(
            applicable=True,
            established=False,
            palace=palace,
            doukai_star=doukai_star,
            reason="doukai_star_in_conflict_relation",
            notes=(
                _DOUKAI_NOTE,
                f"被同会星との五行関係が{relation} (相剋) のため成立しない",
            ),
        )
    if palace in set(bad_directions):
        return DoukaiResult(
            applicable=True,
            established=False,
            palace=palace,
            doukai_star=doukai_star,
            reason="palace_overlaps_bad_direction",
            notes=(_DOUKAI_NOTE, "対象方位に他の凶が重なるため成立しない"),
        )
    return DoukaiResult(
        applicable=True,
        established=True,
        palace=palace,
        doukai_star=doukai_star,
        reason=None,
        notes=(_DOUKAI_NOTE,),
    )
