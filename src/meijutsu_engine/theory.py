"""L3 子平理論エンジン v1 (流派別ルールエンジン層)。

仕様: notes/elis_spec_01_shichusuimei_summary.md §5 (L3 子平理論)。
旺衰・格局・用神は「流派の再現」として実装し、単一の正解や
単一の数値スコアには統合しない (E.L.I.S. 設計条件)。

設計条件 (絶対条件):
- 旺衰: 判定材料 (得令・得地・得勢・負荷・旺相休囚死) を証拠リストとして
  抽出し、結論は「身強候補／身弱候補／中和候補」のいずれかに
  evidence / counter_evidence / confidence (流派依存の旨を含む) を付けた
  形で返す。絶対的な点数化はしない。
- 格局: 月支の蔵干 (本気=司令、中気、余気) と日干から十神を求め、格局は
  「候補」として返す。status は「成立候補」までとし、成格／破格の
  最終確定はしない (それは残件)。
- 用神: 扶抑／調候／格局 の3方式を別フィールドで返し、混ぜない。
  方式間で候補が食い違う場合は conflicts に記録する。
- 干支関係: 検出した関係は消去しない (合があっても冲は冲として残す)。
  六破は古典的統一性がないため拡張扱いとし、デフォルトでは検出しない
  (MeijutsuConfig.detect_liupo または detect_relations の引数で有効化)。

判定できない点は「候補／未確定」として返し、仕様に無い重み付けや
閾値は発明しない。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .chart import Chart
from .constants import (
    BRANCHES,
    CONTROLS,
    ELEMENTS,
    GENERATES,
    STEMS,
    STEM_ELEMENT,
)
from .derived import ten_god

# 五行の逆関係: X を生じる五行 / X を剋する五行
_GENERATED_BY = {v: k for k, v in GENERATES.items()}   # 水->木 なら 木 を生じるのは水
_CONTROLLED_BY = {v: k for k, v in CONTROLS.items()}   # 金->木 なら 木 を剋するのは金

_SUPPORT_GODS = ("比肩", "劫財", "正印", "偏印")          # 日主を扶ける十神 (得勢の材料)
_BURDEN_GODS = {                                        # 日主への負荷の十神 -> 負荷の種別
    "正官": "抑制", "七殺": "抑制",                        # 官殺: 剋による抑制
    "食神": "洩気", "傷官": "洩気",                        # 食傷: 生出による洩気
    "正財": "耗身", "偏財": "耗身",                        # 財: 剋出による耗身
}


# ---------------------------------------------------------------------------
# 季節表 (旺相休囚死)
#
# 月支 -> 季節の令となる五行。四季月 (辰未戌丑) は土が令となる扱い。
# 状態は規則で導く: 当令=旺、令が生じる=相、令を生じる=休、
# 令を剋する=囚、令が剋する=死。
# ---------------------------------------------------------------------------
_SEASON_RULING = {
    "寅": "木", "卯": "木",
    "巳": "火", "午": "火",
    "申": "金", "酉": "金",
    "亥": "水", "子": "水",
    "辰": "土", "未": "土", "戌": "土", "丑": "土",
}
_SEASON_NAME = {"木": "木季(春)", "火": "火季(夏)", "金": "金季(秋)", "水": "水季(冬)", "土": "土季(四季月)"}


def seasonal_state(month_branch: str, element: str) -> str:
    """月支の季節表における五行 element の状態 (旺/相/休/囚/死) を返す。"""
    ruling = _SEASON_RULING[month_branch]
    if element == ruling:
        return "旺"
    if GENERATES[ruling] == element:
        return "相"
    if GENERATES[element] == ruling:
        return "休"
    if CONTROLS[element] == ruling:
        return "囚"
    # 残りは ruling が element を剋する関係 (令剋)
    return "死"


# ---------------------------------------------------------------------------
# 旺衰 (候補判定)
# ---------------------------------------------------------------------------
@dataclass
class StrengthAnalysis:
    """旺衰の候補判定。点数化はせず、証拠リストと候補ラベルで返す。"""

    conclusion: str                    # "身強候補" / "身弱候補" / "中和候補"
    evidence: list[str] = field(default_factory=list)          # 結論を支持する材料
    counter_evidence: list[str] = field(default_factory=list)  # 結論と逆向きの材料
    confidence: str = ""               # 流派依存の旨を含む確度表記
    factors: dict = field(default_factory=dict)                # 抽出した判定材料そのもの

    def as_dict(self) -> dict:
        return {
            "conclusion": self.conclusion,
            "evidence": list(self.evidence),
            "counter_evidence": list(self.counter_evidence),
            "confidence": self.confidence,
            "factors": self.factors,
        }


def _pillar_list(chart: Chart) -> list[tuple[str, object]]:
    """(柱名, Pillar) のリスト。時刻不明時は時柱を含まない。"""
    pillars = [
        ("year", chart.year_pillar),
        ("month", chart.month_pillar),
        ("day", chart.day_pillar),
    ]
    if chart.hour_pillar is not None:
        pillars.append(("hour", chart.hour_pillar))
    return pillars


def analyze_strength(chart: Chart) -> StrengthAnalysis:
    """旺衰の判定材料を抽出し、候補ラベルを返す (最終確定はしない)。

    候補の導出規則 (v1・三得の有無に基づく予備判定):
    - 得令 かつ 得地 -> 身強候補
    - 得令でなく 得地もない -> 身弱候補 (得勢のみでは覆らない)
    - 上記以外 (得令と得地が割れる) -> 中和候補
    これは重み付けスコアではなく、古典的な「得令・得地・得勢」の
    有無の組み合わせによる分類であり、流派により結論は変わり得る。
    """
    day_stem = chart.day_pillar.stem
    day_elem = STEM_ELEMENT[STEMS.index(day_stem)]
    month = chart.month_pillar
    pillars = _pillar_list(chart)

    support_materials: list[str] = []
    burden_materials: list[str] = []

    # --- 得令: 月支本気 (司令) の五行が日主を助けるか ---
    month_main_stem, month_main_kind, month_main_god = month.zanggan[0]
    month_main_elem = STEM_ELEMENT[STEMS.index(month_main_stem)]
    tokurei = month_main_elem == day_elem or GENERATES[month_main_elem] == day_elem
    if tokurei:
        rel = "同五行(比劫)" if month_main_elem == day_elem else "日主を生じる(印)"
        support_materials.append(
            f"得令: 月支{month.branch}の本気{month_main_stem}({month_main_elem})は{rel}で日主{day_stem}({day_elem})を助ける"
        )
    else:
        burden_materials.append(
            f"失令: 月支{month.branch}の本気{month_main_stem}({month_main_elem})は日主を助けない(十神={month_main_god})"
        )

    # --- 季節表: 日主の五行の旺相休囚死 ---
    state = seasonal_state(month.branch, day_elem)
    ruling = _SEASON_RULING[month.branch]
    state_text = (
        f"季節表: 月支{month.branch}は{_SEASON_NAME[ruling]}で、日主の五行{day_elem}は「{state}」"
    )
    if state in ("旺", "相"):
        support_materials.append(state_text)
    else:
        burden_materials.append(state_text)

    # --- 得地: 地支に通根 (蔵干に日主と同五行の干) があるか ---
    roots: list[dict] = []
    for pillar_name, pillar in pillars:
        for stem, kind, _god in pillar.zanggan:
            if STEM_ELEMENT[STEMS.index(stem)] == day_elem:
                roots.append(
                    {"pillar": pillar_name, "branch": pillar.branch, "stem": stem, "kind": kind}
                )
    tokuchi = len(roots) > 0
    if tokuchi:
        for r in roots:
            support_materials.append(
                f"得地(通根): {r['pillar']}柱の地支{r['branch']}の蔵干{r['stem']}({r['kind']})が日主と同五行"
            )
    else:
        burden_materials.append("得地なし: いずれの地支の蔵干にも日主と同五行の干がない(通根なし)")

    # --- 得勢 / 負荷: 年・月・時干の十神 ---
    tokusei = False
    for pillar_name, pillar in pillars:
        if pillar_name == "day":
            continue
        god = pillar.ten_god
        if god in _SUPPORT_GODS:
            tokusei = True
            support_materials.append(
                f"得勢: {pillar_name}干{pillar.stem}は十神「{god}」で日主を扶ける"
            )
        elif god in _BURDEN_GODS:
            burden_materials.append(
                f"負荷({_BURDEN_GODS[god]}): {pillar_name}干{pillar.stem}は十神「{god}」"
            )

    # --- 候補ラベルの導出 (三得の有無の組み合わせ。点数化しない) ---
    if tokurei and tokuchi:
        conclusion = "身強候補"
        evidence, counter = support_materials, burden_materials
        confidence = "中(候補段階: 得令・得地が揃うが、流派により判定が変わり得るため確定しない)"
    elif not tokurei and not tokuchi:
        conclusion = "身弱候補"
        evidence, counter = burden_materials, support_materials
        confidence = "中(候補段階: 得令・得地を欠くが、流派により判定が変わり得るため確定しない)"
    else:
        conclusion = "中和候補"
        evidence = [
            f"得令={tokurei}・得地={tokuchi}・得勢={tokusei} と材料が割れており、強弱いずれにも寄せ切れない"
        ] + support_materials
        counter = burden_materials
        confidence = "低(候補段階: 材料が拮抗し流派依存性が高いため確定しない)"

    factors = {
        "day_master": day_stem,
        "day_element": day_elem,
        "tokurei": tokurei,
        "tokuchi": tokuchi,
        "tokusei": tokusei,
        "roots": roots,
        "seasonal_state": state,
        "season": _SEASON_NAME[ruling],
        "month_main_stem": month_main_stem,
        "month_main_ten_god": month_main_god,
        "support_materials": support_materials,
        "burden_materials": burden_materials,
        "three_pillar": chart.hour_pillar is None,
    }
    result = StrengthAnalysis(
        conclusion=conclusion,
        evidence=evidence,
        counter_evidence=counter,
        confidence=confidence,
        factors=factors,
    )
    if chart.hour_pillar is None:
        result.evidence = result.evidence + [
            "注記: 出生時刻不明のため時柱を欠き、得地・得勢の材料は3柱分に限られる"
        ]
    return result


# ---------------------------------------------------------------------------
# 格局 (候補列挙)
# ---------------------------------------------------------------------------
_TEN_GOD_TO_PATTERN = {
    "正官": "正官格",
    "七殺": "七殺格",
    "正財": "正財格",
    "偏財": "偏財格",
    "正印": "正印格",
    "偏印": "偏印格",
    "食神": "食神格",
    "傷官": "傷官格",
}


def _pattern_name(day_stem: str, god: str) -> str:
    if god in _TEN_GOD_TO_PATTERN:
        return _TEN_GOD_TO_PATTERN[god]
    if god == "比肩":
        return "建禄格"
    if god == "劫財":
        # 月劫: 陽干なら陽刃格、陰干なら月劫格 (候補の切り分け)
        from .constants import STEM_YANG

        return "陽刃格" if STEM_YANG[STEMS.index(day_stem)] else "月劫格"
    raise RuntimeError(f"unreachable ten god: {god}")


@dataclass
class PatternCandidate:
    """格局候補。status は「成立候補」まで (成格/破格の最終確定はしない)。"""

    name: str
    ten_god: str
    basis_stem: str          # 格局の根拠となった月支蔵干
    basis_kind: str          # "本気" / "中気" / "余気"
    status: str = "成立候補"
    transparent: bool = False                    # その蔵干が天干に透出しているか
    transparent_pillars: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "ten_god": self.ten_god,
            "basis_stem": self.basis_stem,
            "basis_kind": self.basis_kind,
            "status": self.status,
            "transparent": self.transparent,
            "transparent_pillars": list(self.transparent_pillars),
            "evidence": list(self.evidence),
        }


def pattern_candidates(chart: Chart) -> list[PatternCandidate]:
    """月支の蔵干から格局候補を列挙する。

    - 本気 (司令) の十神による格局は常に第一候補として返す。
    - 中気・余気は、その干が天干に透出している場合に限り候補に加える
      (透干の有無は evidence に記録する)。
    - いずれも status は「成立候補」まで。成格/破格の最終確定はしない。
    """
    day_stem = chart.day_pillar.stem
    month = chart.month_pillar
    visible = {
        pillar_name: pillar.stem
        for pillar_name, pillar in _pillar_list(chart)
        if pillar_name != "day"
    }
    candidates: list[PatternCandidate] = []
    for stem, kind, god in month.zanggan:
        transparent_pillars = [name for name, s in visible.items() if s == stem]
        is_primary = kind == "本気"
        if not is_primary and not transparent_pillars:
            continue  # 中気・余気は透干がある場合のみ候補にする
        evidence = [
            f"月支{month.branch}の{kind}{stem}は日干{day_stem}に対して十神「{god}」",
        ]
        if is_primary:
            evidence.append("月支本気(司令)に基づく第一候補")
        if transparent_pillars:
            evidence.append(
                f"透干あり: {stem} が {', '.join(transparent_pillars)}干に透出している"
            )
        else:
            evidence.append(f"透干なし: {stem} は天干に透出していない")
        evidence.append("status は成立候補まで。成格/破格の最終確定はしていない(残件)")
        candidates.append(
            PatternCandidate(
                name=_pattern_name(day_stem, god),
                ten_god=god,
                basis_stem=stem,
                basis_kind=kind,
                status="成立候補",
                transparent=bool(transparent_pillars),
                transparent_pillars=transparent_pillars,
                evidence=evidence,
            )
        )
    return candidates


# ---------------------------------------------------------------------------
# 用神 (方式別候補。混ぜない)
# ---------------------------------------------------------------------------
@dataclass
class YojinCandidates:
    """用神候補。扶抑/調候/格局を別フィールドで保持し、統合しない。"""

    fuyoku: dict = field(default_factory=dict)     # 扶抑方式
    choko: dict = field(default_factory=dict)      # 調候方式
    kakkyoku: dict = field(default_factory=dict)   # 格局方式
    conflicts: list[dict] = field(default_factory=list)  # 方式間の食い違い
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "fuyoku": self.fuyoku,
            "choko": self.choko,
            "kakkyoku": self.kakkyoku,
            "conflicts": list(self.conflicts),
            "notes": list(self.notes),
        }


# 調候の基本候補: 冬 (亥子丑月) -> 火、夏 (巳午未月) -> 水。
# 仕様はこの基本のみで、それ以上 (春・秋や月ごとの細分) には広げない。
_CHOKO_BY_BRANCH = {}
for _b in "亥子丑":
    _CHOKO_BY_BRANCH[_b] = ("冬", "火")
for _b in "巳午未":
    _CHOKO_BY_BRANCH[_b] = ("夏", "水")


def yojin_candidates(chart: Chart) -> YojinCandidates:
    """用神候補を方式別 (扶抑/調候/格局) に分離して返す。"""
    day_stem = chart.day_pillar.stem
    day_elem = STEM_ELEMENT[STEMS.index(day_stem)]
    strength = analyze_strength(chart)
    month = chart.month_pillar

    # --- 扶抑: 旺衰候補に基づく方向性のみ (最終決定はしない) ---
    if strength.conclusion == "身強候補":
        fuyoku = {
            "basis": "身強候補",
            "candidates": [
                {"element": GENERATES[day_elem], "role": "食傷(洩)"},
                {"element": _CONTROLLED_BY[day_elem], "role": "官殺(剋)"},
                {"element": CONTROLS[day_elem], "role": "財(耗)"},
            ],
            "note": "身強候補に基づく方向性であり、用神の最終決定ではない",
        }
    elif strength.conclusion == "身弱候補":
        fuyoku = {
            "basis": "身弱候補",
            "candidates": [
                {"element": _GENERATED_BY[day_elem], "role": "印(生)"},
                {"element": day_elem, "role": "比劫(扶)"},
            ],
            "note": "身弱候補に基づく方向性であり、用神の最終決定ではない",
        }
    else:
        fuyoku = {
            "basis": "中和候補",
            "candidates": [],
            "note": "中和候補のため扶抑の方向性は未確定 (候補を発明しない)",
        }

    # --- 調候: 季節からの基本候補のみ ---
    if month.branch in _CHOKO_BY_BRANCH:
        season_label, choko_elem = _CHOKO_BY_BRANCH[month.branch]
        choko = {
            "season": season_label,
            "candidates": [{"element": choko_elem, "role": "調候(基本候補)"}],
            "note": f"{season_label}生まれの基本候補のみ。月ごとの細分など仕様に無い拡張はしていない",
        }
    else:
        choko = {
            "season": "春・秋",
            "candidates": [],
            "note": "仕様の基本候補 (冬->火、夏->水) の対象外のため、調候候補は未確定として広げない",
        }

    # --- 格局: 月令の十神そのもの ---
    main_stem, _kind, main_god = month.zanggan[0]
    kakkyoku = {
        "ten_god": main_god,
        "pattern": _pattern_name(day_stem, main_god),
        "stem": main_stem,
        "element": STEM_ELEMENT[STEMS.index(main_stem)],
        "note": "格局用神は月令(月支本気)の十神そのものとして候補を記録する",
    }

    # --- 方式間の食い違いを conflicts に記録 (統合はしない) ---
    conflicts: list[dict] = []
    fuyoku_elems = {c["element"] for c in fuyoku["candidates"]}
    choko_elems = {c["element"] for c in choko["candidates"]}
    kakkyoku_elem = kakkyoku["element"]
    if fuyoku_elems and choko_elems and not (choko_elems & fuyoku_elems):
        conflicts.append(
            {
                "methods": ["扶抑", "調候"],
                "detail": (
                    f"扶抑候補の五行 {sorted(fuyoku_elems)} に調候候補 "
                    f"{sorted(choko_elems)} が含まれない (方式間で方向が食い違う)"
                ),
            }
        )
    if fuyoku_elems and kakkyoku_elem not in fuyoku_elems:
        conflicts.append(
            {
                "methods": ["扶抑", "格局"],
                "detail": (
                    f"格局用神 (月令十神 {main_god}・五行 {kakkyoku_elem}) が"
                    f"扶抑候補の五行 {sorted(fuyoku_elems)} に含まれない (方式間で方向が食い違う)"
                ),
            }
        )
    if choko_elems and kakkyoku_elem not in choko_elems:
        conflicts.append(
            {
                "methods": ["調候", "格局"],
                "detail": (
                    f"格局用神の五行 {kakkyoku_elem} が調候候補 {sorted(choko_elems)} "
                    "と一致しない (方式間で方向が食い違う)"
                ),
            }
        )

    notes = [
        "用神は方式別 (扶抑/調候/格局) の候補列挙まで。方式を統合した最終決定はしない",
        "旺衰・格局が候補段階のため、用神もすべて候補段階である",
    ]
    return YojinCandidates(
        fuyoku=fuyoku, choko=choko, kakkyoku=kakkyoku, conflicts=conflicts, notes=notes
    )


# ---------------------------------------------------------------------------
# 干支関係の検出 (検出した関係は消去しない)
# ---------------------------------------------------------------------------
_STEM_COMBINES = {  # 天干五合 -> 化五行
    frozenset("甲己"): "土",
    frozenset("乙庚"): "金",
    frozenset("丙辛"): "水",
    frozenset("丁壬"): "木",
    frozenset("戊癸"): "火",
}
_BRANCH_SIX_COMBINE = {frozenset(p) for p in ["子丑", "寅亥", "卯戌", "辰酉", "巳申", "午未"]}
_BRANCH_SIX_CLASH = {frozenset(p) for p in ["子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥"]}
_BRANCH_SIX_HARM = {frozenset(p) for p in ["子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌"]}
# 六破: 古典的統一性がないため拡張扱い。デフォルトでは検出しない。
_BRANCH_SIX_BREAK = {frozenset(p) for p in ["子酉", "卯午", "辰丑", "戌未", "寅亥", "巳申"]}
_TRIAD_COMBINE = [  # 三合: (構成支, 局の五行, 中神=帝旺支)
    ("申子辰", "水局", "子"),
    ("寅午戌", "火局", "午"),
    ("巳酉丑", "金局", "酉"),
    ("亥卯未", "木局", "卯"),
]
_TRIAD_MEET = [  # 三会: (構成支, 方位・五行)
    ("寅卯辰", "東方木"),
    ("巳午未", "南方火"),
    ("申酉戌", "西方金"),
    ("亥子丑", "北方水"),
]
_TRIPLE_PUNISH = [  # 三刑 (三支そろった場合)
    ("寅巳申", "無恩之刑"),
    ("丑戌未", "恃勢之刑"),
]
_PAIR_PUNISH = (frozenset("子卯"), "無礼之刑")  # 子卯刑は二支の刑
_SELF_PUNISH_BRANCHES = "辰午酉亥"  # 自刑となる支


@dataclass
class Relation:
    """検出された干支関係1件。検出のみで、関係同士の消去はしない。"""

    category: str                    # "天干" / "地支"
    type: str                        # 五合/六合/三合/三会/六冲/三刑/自刑/六害/六破(拡張)
    members: str                     # 関係を構成する干または支 (例 "子丑", "申子辰")
    pillars: list[str] = field(default_factory=list)  # 関係が成立する柱の位置
    detail: str = ""                 # 化五行・局・刑の別名など
    extension: bool = False          # 拡張扱い (六破) の場合は True

    def as_dict(self) -> dict:
        return {
            "category": self.category,
            "type": self.type,
            "members": self.members,
            "pillars": list(self.pillars),
            "detail": self.detail,
            "extension": self.extension,
        }


def detect_relations(chart: Chart, include_liupo: bool | None = None) -> list[Relation]:
    """命式内の干支関係を検出して返す。

    検出した関係は消去しない (例: 六合があっても六冲はそのまま残す)。
    六破は拡張扱い: デフォルトでは検出せず、include_liupo=True の場合
    (または chart の設定 MeijutsuConfig.detect_liupo=True) のみ検出する。
    引数 include_liupo が None の場合は設定値に従う。
    """
    if include_liupo is None:
        include_liupo = bool(getattr(chart.config, "detect_liupo", False))
    pillars = _pillar_list(chart)
    relations: list[Relation] = []

    # --- 天干五合 (柱同士のペア) ---
    stem_positions = [(name, p.stem) for name, p in pillars]
    for i in range(len(stem_positions)):
        for j in range(i + 1, len(stem_positions)):
            pair = frozenset((stem_positions[i][1], stem_positions[j][1]))
            if len(pair) == 2 and pair in _STEM_COMBINES:
                members = stem_positions[i][1] + stem_positions[j][1]
                relations.append(
                    Relation(
                        category="天干",
                        type="五合",
                        members=members,
                        pillars=[stem_positions[i][0], stem_positions[j][0]],
                        detail=f"{members}合化{_STEM_COMBINES[pair]}(化の成立可否は判定しない)",
                    )
                )

    # --- 地支のペア関係: 六合・六冲・六害・(拡張)六破・子卯刑 ---
    branch_positions = [(name, p.branch) for name, p in pillars]
    pair_tables = [
        (_BRANCH_SIX_COMBINE, "六合", "", False),
        (_BRANCH_SIX_CLASH, "六冲", "", False),
        (_BRANCH_SIX_HARM, "六害", "", False),
    ]
    if include_liupo:
        pair_tables.append((_BRANCH_SIX_BREAK, "六破", "拡張扱い(古典的統一性なし)", True))
    for i in range(len(branch_positions)):
        for j in range(i + 1, len(branch_positions)):
            b1, b2 = branch_positions[i][1], branch_positions[j][1]
            if b1 == b2:
                continue
            pair = frozenset((b1, b2))
            for table, type_name, detail, ext in pair_tables:
                if pair in table:
                    relations.append(
                        Relation(
                            category="地支",
                            type=type_name,
                            members=b1 + b2,
                            pillars=[branch_positions[i][0], branch_positions[j][0]],
                            detail=detail,
                            extension=ext,
                        )
                    )
            if pair == _PAIR_PUNISH[0]:
                relations.append(
                    Relation(
                        category="地支",
                        type="三刑",
                        members=b1 + b2,
                        pillars=[branch_positions[i][0], branch_positions[j][0]],
                        detail=_PAIR_PUNISH[1],
                    )
                )

    present = {b for _, b in branch_positions}

    def _pillars_of(branches: str) -> list[str]:
        return [name for name, b in branch_positions if b in branches]

    # --- 三合 (完全/半合を区別。半合は中神を含む2支の場合) ---
    for members, bureau, center in _TRIAD_COMBINE:
        found = [b for b in members if b in present]
        if len(found) == 3:
            relations.append(
                Relation(
                    category="地支",
                    type="三合",
                    members=members,
                    pillars=_pillars_of(members),
                    detail=f"{bureau}(完全)",
                )
            )
        elif len(found) == 2 and center in found:
            relations.append(
                Relation(
                    category="地支",
                    type="半合",
                    members="".join(found),
                    pillars=_pillars_of("".join(found)),
                    detail=f"{bureau}の半合(中神{center}を含む)",
                )
            )

    # --- 三会 (三支そろった場合のみ) ---
    for members, direction in _TRIAD_MEET:
        if all(b in present for b in members):
            relations.append(
                Relation(
                    category="地支",
                    type="三会",
                    members=members,
                    pillars=_pillars_of(members),
                    detail=direction,
                )
            )

    # --- 三刑 (三支そろった場合) ---
    for members, alias in _TRIPLE_PUNISH:
        if all(b in present for b in members):
            relations.append(
                Relation(
                    category="地支",
                    type="三刑",
                    members=members,
                    pillars=_pillars_of(members),
                    detail=alias,
                )
            )

    # --- 自刑 (辰午酉亥が2つ以上ある場合) ---
    for branch in _SELF_PUNISH_BRANCHES:
        positions = [name for name, b in branch_positions if b == branch]
        if len(positions) >= 2:
            relations.append(
                Relation(
                    category="地支",
                    type="自刑",
                    members=branch + branch,
                    pillars=positions,
                    detail="自刑",
                )
            )

    return relations


# ---------------------------------------------------------------------------
# 統合レポート (L3 の出力一式。L4 占断は含まない)
# ---------------------------------------------------------------------------
def theory_report(chart: Chart, include_liupo: bool | None = None) -> dict:
    """L3 子平理論エンジン v1 の結果を辞書形式で返す (JSON 化可能)。

    旺衰・格局・用神はいずれも候補段階であり、単一スコアへの統合や
    最終確定は行わない。干支関係は検出結果の一覧である。
    """
    strength = analyze_strength(chart)
    patterns = pattern_candidates(chart)
    yojin = yojin_candidates(chart)
    relations = detect_relations(chart, include_liupo=include_liupo)
    liupo_enabled = (
        bool(getattr(chart.config, "detect_liupo", False))
        if include_liupo is None
        else include_liupo
    )
    return {
        "strength": strength.as_dict(),
        "patterns": [p.as_dict() for p in patterns],
        "yojin": yojin.as_dict(),
        "relations": [r.as_dict() for r in relations],
        "notes": [
            "L3 v1: 旺衰・格局・用神は候補段階 (流派の再現) であり、単一の数値スコアには統合していない",
            "格局の成格/破格の最終確定、用神の最終決定はしていない (残件)",
            "干支関係は検出のみ。合による冲の消去など、関係同士の相殺は行っていない",
            (
                "六破は拡張扱いとして検出に含めた (有効化指定あり)"
                if liupo_enabled
                else "六破は古典的統一性がないため拡張扱いとし、デフォルトでは検出していない (設定で有効化可能)"
            ),
        ],
    }
