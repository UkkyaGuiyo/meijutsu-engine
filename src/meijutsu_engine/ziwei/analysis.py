"""紫微斗数の事実抽出・格局判定・飛化 (Phase 9)。

設計原則 (命盤生成・時間軸と共通):
- 計算と解釈は分離する。本モジュールが行うのは
  (1) 三方四正の機械抽出 (配置事実の列挙)、
  (2) 条件が仕様化された格局の成立／不成立の機械判定、
  (3) 宮干飛化の発生記録 (発射元と到達先の記録)、
  までであり、星の重み付け・吉凶評価・意味の文章化は行わない。
- 格局判定は成立／不成立と破格を分離して記録し、成立そのものを
  破格条件で取り消さない (E.L.I.S. 仕様 #02 §4-4 の推奨する考え方)。
  破格条件が仕様化されていない格局では broken=None (未判定) とする。
- 流派で割れる判定条件は MeijutsuConfig の ziwei_* 設定を経由する。
- 仕様に無い格局・条件は推測で作らない。実装する格局は E.L.I.S. が
  条件を明示した 紫府同宮格・殺破狼格・君臣慶會格 (形式A・B・D) に限る。
- 君臣慶會格の形式Cは、E.L.I.S. のフォローアップ裁定により、出典が
  確定できないとして採用が撤回された。成立／不成立の判定対象からは
  外し、判定対象外の記録 (PatternExclusion) としてのみ保持する
  (「不成立」と表示すること自体が不正確なため、PatternResult には
  含めない)。

出典仕様: notes/elis_research_02_ziwei.md (E.L.I.S. 調査 #02 §2-6, §4
およびそのフォローアップ裁定)
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..constants import BRANCHES
from . import constants as Z
from .chart import ZiweiChart, sihua_for_year_stem

# 六煞星 (殺破狼格の破格記録と、成立条件への組み込み設定で参照する)。
SHA_STARS = ("擎羊", "陀羅", "火星", "鈴星", "地空", "地劫")

# 殺破狼格の三星。
SHA_PO_LANG_STARS = ("七殺", "破軍", "貪狼")


# ---------------------------------------------------------------------------
# 三方四正 (事実抽出)
# ---------------------------------------------------------------------------

# 対象宮 P からのオフセットと関係ラベル (E.L.I.S. 仕様 #02 §4-3):
# S(P) = {P, P+4, P+6, P+8} mod 12。本宮・三合宮・対宮・三合宮の順に返す。
_SFSZ_OFFSETS = ((0, "self"), (4, "triad"), (6, "opposite"), (8, "triad"))


@dataclass
class RelatedPalace:
    """三方四正に含まれる宮1つの配置事実。"""

    relation: str          # "self" (本宮) / "triad" (三合宮) / "opposite" (対宮)
    branch_index: int
    palace_name: str       # 本命盤での宮名
    main_stars: list[str]
    aux_stars: list[str]
    sihua: dict[str, str]  # 星名 -> 化 (本命盤に付着した生年四化)

    @property
    def branch(self) -> str:
        return BRANCHES[self.branch_index]

    def as_dict(self) -> dict:
        return {
            "relation": self.relation,
            "branch": self.branch,
            "palace_name": self.palace_name,
            "main_stars": self.main_stars,
            "aux_stars": self.aux_stars,
            "sihua": self.sihua,
        }


@dataclass
class SanFangSiZheng:
    """ある宮の三方四正 (本宮・三合宮×2・対宮) の配置事実の抽出結果。

    星の重み付けや吉凶評価は含まない (流派依存のため分離する。
    E.L.I.S. 仕様 #02 §4-3)。
    """

    target_branch_index: int
    target_palace_name: str
    palaces: list[RelatedPalace]  # [本宮, 三合(+4), 対宮(+6), 三合(+8)] の順
    main_stars: list[str]         # 4宮全体の主星 (配置順)
    aux_stars: list[str]          # 4宮全体の輔星 (配置順)
    sihua: dict[str, str]         # 4宮全体の四化付着 (星名 -> 化)

    @property
    def target_branch(self) -> str:
        return BRANCHES[self.target_branch_index]

    @property
    def branch_indices(self) -> list[int]:
        return [p.branch_index for p in self.palaces]

    def has_main_star(self, star: str) -> bool:
        return star in self.main_stars

    def has_aux_star(self, star: str) -> bool:
        return star in self.aux_stars

    def as_dict(self) -> dict:
        return {
            "target_branch": self.target_branch,
            "target_palace_name": self.target_palace_name,
            "palaces": [p.as_dict() for p in self.palaces],
            "main_stars": self.main_stars,
            "aux_stars": self.aux_stars,
            "sihua": self.sihua,
        }


def san_fang_si_zheng(chart: ZiweiChart, branch_index: int) -> SanFangSiZheng:
    """地支 index で指定した宮の三方四正を機械抽出する。

    対象宮 P に対し、本宮 P・三合宮 P+4, P+8・対宮 P+6 (すべて mod 12) の
    4宮について、配置された主星・輔星と、本命盤に付着した生年四化を
    そのまま列挙する。評価・重み付けは一切行わない。
    """
    if not 0 <= branch_index < 12:
        raise ValueError(f"branch_index must be 0..11: {branch_index}")
    related: list[RelatedPalace] = []
    for off, relation in _SFSZ_OFFSETS:
        palace = chart.palace_at((branch_index + off) % 12)
        related.append(RelatedPalace(
            relation=relation,
            branch_index=palace.branch_index,
            palace_name=palace.name,
            main_stars=list(palace.main_stars),
            aux_stars=list(palace.aux_stars),
            sihua=dict(palace.star_sihua),
        ))
    return SanFangSiZheng(
        target_branch_index=branch_index,
        target_palace_name=chart.palace_at(branch_index).name,
        palaces=related,
        main_stars=[s for p in related for s in p.main_stars],
        aux_stars=[s for p in related for s in p.aux_stars],
        sihua={s: k for p in related for s, k in p.sihua.items()},
    )


def san_fang_si_zheng_by_palace(chart: ZiweiChart, palace_name: str) -> SanFangSiZheng:
    """宮名 (命宮・兄弟宮・... 本命盤での役割名) で指定した宮の三方四正。"""
    for palace in chart.palaces:
        if palace.name == palace_name:
            return san_fang_si_zheng(chart, palace.branch_index)
    raise ValueError(f"unknown palace name: {palace_name}")


# ---------------------------------------------------------------------------
# 格局判定 (成立／不成立の機械判定のみ。破格は分離して記録する)
# ---------------------------------------------------------------------------


@dataclass
class PatternResult:
    """格局判定の結果1件。

    broken は破格条件が仕様化されている範囲でのみ True/False を返し、
    仕様化されていない格局では None (未判定) とする。broken が True でも
    is_established は取り消さない。
    participating_stars は、判定対象の位置で実際に確認できた当該格局の
    構成星 (成立時は全構成星、不成立時は確認できた分だけ) を返す。
    provenance は判定条件の出典の位置づけ: "classical" (古典準拠) /
    "modern" (現代資料由来) / None (区別を付けていない格局)。
    判定対象外とした形式は PatternResult には含めず、PatternExclusion
    として別に保持する。
    """

    pattern_id: str
    name: str
    is_established: bool
    variant: str | None
    broken: bool | None
    participating_stars: list[str]
    notes: list[str] = field(default_factory=list)
    provenance: str | None = None

    def as_dict(self) -> dict:
        return {
            "pattern_id": self.pattern_id,
            "name": self.name,
            "is_established": self.is_established,
            "variant": self.variant,
            "broken": self.broken,
            "participating_stars": self.participating_stars,
            "notes": self.notes,
            "provenance": self.provenance,
        }


@dataclass
class PatternExclusion:
    """判定対象外とした格局・形式の記録。

    出典が確定できない等の理由で、成立／不成立の判定そのものを行わない
    もの。PatternResult には含めない (「不成立」と表示すること自体が
    不正確なため)。対象外であることと理由を、結果・レポートの双方で
    明示できるよう、PatternResult とは別枠で保持する。
    """

    pattern_id: str
    name: str
    variant: str | None
    reason: str
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "pattern_id": self.pattern_id,
            "name": self.name,
            "variant": self.variant,
            "status": "excluded",
            "reason": self.reason,
            "notes": self.notes,
        }


# 君臣慶會格 形式C: E.L.I.S. フォローアップ裁定により採用撤回・判定対象外。
JUN_CHEN_VARIANT_C_EXCLUSION = PatternExclusion(
    pattern_id="jun_chen_qing_hui",
    name="君臣慶會格",
    variant="C",
    reason=(
        "出典が確定できないため、E.L.I.S. のフォローアップ裁定により採用撤回。"
        "当エンジンでは成立／不成立の判定を行わない"
    ),
    notes=[
        "当初案: 天府が命宮に在り、天機・太陰・天同・天梁が「周囲」に揃う"
        "という形式 (仕様 #02 §4-4 が挙げた4形式の一つ)",
        "「周囲」を命宮の三方四正と定義した当初実装では、天府星系の配置"
        "規則上、太陰は常に命宮の隣宮 (+1) に、天梁は +5 の宮に在り、"
        "幾何的にも成立し得ないことが確認されている。ただし裁定の理由は"
        "幾何ではなく出典の未確定であり、条件を拡張して成立させることは"
        "しない",
        "『紫微斗数全書』巻三の「天府天相天梁同君臣慶會」は独立した原文"
        "記述として記録するのみで、本形式の判定条件とはしない "
        "(README の紫微斗数セクション参照)",
    ],
)


def pattern_exclusions() -> list[PatternExclusion]:
    """判定対象外の格局・形式の一覧を返す (現在は君臣慶會格 形式C のみ)。

    detect_patterns / check_* の結果には含まれない。呼び出し側
    (レポート等) が、対象外であることを明示するために使う。
    """
    return [JUN_CHEN_VARIANT_C_EXCLUSION]


def check_zi_fu_tong_gong(chart: ZiweiChart) -> PatternResult:
    """紫府同宮格 (E.L.I.S. 仕様 #02 §4-4 の厳格条件)。

    成立条件: 命宮の地支が寅または申 AND 命宮に紫微と天府が同宮する。
    (紫微と天府が同宮になるのは地支が寅・申の宮だけであり、命宮の地支
    条件はその同宮が命宮で起きることの確認である。)
    破格条件は仕様化されていないため broken=None (未判定)。
    """
    ming = chart.palace_at(chart.ming_gong_branch)
    found = [s for s in ("紫微", "天府") if s in ming.main_stars]
    branch_ok = chart.ming_gong_branch in (
        BRANCHES.index("寅"), BRANCHES.index("申")
    )
    established = branch_ok and len(found) == 2
    notes = [
        f"命宮は {ming.pillar_name} (地支条件 寅/申: {'満たす' if branch_ok else '満たさない'})",
        f"命宮の主星: {ming.main_stars}",
    ]
    if established:
        notes.append("厳格条件 (命宮が寅/申 かつ 紫微・天府が命宮に同宮) を満たす")
    return PatternResult(
        pattern_id="zi_fu_tong_gong",
        name="紫府同宮格",
        is_established=established,
        variant=None,
        broken=None,
        participating_stars=found,
        notes=notes,
    )


def check_sha_po_lang(chart: ZiweiChart, *, scope: str | None = None,
                      sha_in_condition: bool | None = None) -> PatternResult:
    """殺破狼格 (E.L.I.S. 仕様 #02 §4-4)。

    基本条件: 対象宮の三方四正に七殺・破軍・貪狼の三星が揃うこと。
    三星は互いに三合関係にあるため、対象宮が三星のいずれかの宮か
    その三合宮である場合にこの条件を満たす。

    対象範囲 (scope、設定 ziwei_sha_po_lang_scope が初期値。初期値 "ming"):
    - "ming": 命宮の三方四正だけを対象にする。
    - "ming_and_shen": 命宮に加え、身宮の三方四正も対象にする
      (いずれか一方で条件を満たせば成立)。

    六煞星の扱い (sha_in_condition、設定
    ziwei_sha_po_lang_sha_in_condition が初期値。初期値 False):
    - False (初期値): 煞星の有無は成立条件に含めない。
    - True: 対象の三方四正に六煞星 (擎羊・陀羅・火星・鈴星・地空・地劫)
      が1つでも在れば、その対象については不成立とする。
      ※「有無を条件に含める」場合の方向 (在れば不成立) は仕様が明示
      しないため、ここで定義したものである (推測で他の解釈は作らない)。

    破格 (broken): 仕様 #02 §4-4 の例示に従い、成立した対象の三方四正に
    六煞星のいずれか、または生年化忌の星が在る場合に True と記録する。
    成立そのものは取り消さない。不成立の場合は broken=None (未判定)。
    """
    cfg = chart.config
    if scope is None:
        scope = cfg.ziwei_sha_po_lang_scope
    if sha_in_condition is None:
        sha_in_condition = cfg.ziwei_sha_po_lang_sha_in_condition
    if scope not in ("ming", "ming_and_shen"):
        raise ValueError(f"unknown sha_po_lang scope: {scope}")

    targets: list[tuple[str, int]] = [("命宮", chart.ming_gong_branch)]
    if scope == "ming_and_shen":
        targets.append(("身宮", chart.shen_gong_branch))

    ji_star = chart.sihua.get("化忌")
    notes: list[str] = [f"判定対象: {scope}、煞を成立条件に含める: {sha_in_condition}"]
    established_target: tuple[str, SanFangSiZheng] | None = None
    ming_sfsz: SanFangSiZheng | None = None
    for label, branch in targets:
        sfsz = san_fang_si_zheng(chart, branch)
        if label == "命宮":
            ming_sfsz = sfsz
        has_all = all(s in sfsz.main_stars for s in SHA_PO_LANG_STARS)
        sha_present = [s for s in SHA_STARS if s in sfsz.aux_stars]
        blocked = sha_in_condition and bool(sha_present)
        notes.append(
            f"{label} ({sfsz.target_branch}) の三方四正: 三星 "
            f"{'揃う' if has_all else '揃わない'}"
            + (f"、六煞星 {sha_present} が在るため成立条件から除外" if blocked else "")
        )
        if has_all and not blocked and established_target is None:
            established_target = (label, sfsz)

    if established_target is None:
        found = [s for s in SHA_PO_LANG_STARS if s in (ming_sfsz.main_stars if ming_sfsz else [])]
        return PatternResult(
            pattern_id="sha_po_lang",
            name="殺破狼格",
            is_established=False,
            variant=None,
            broken=None,
            participating_stars=found,
            notes=notes,
        )

    label, sfsz = established_target
    sha_present = [s for s in SHA_STARS if s in sfsz.aux_stars]
    ji_present = ji_star is not None and (
        ji_star in sfsz.main_stars or ji_star in sfsz.aux_stars
    )
    broken = bool(sha_present) or ji_present
    if sha_present:
        notes.append(f"破格記録: 成立した {label} の三方四正に六煞星 {sha_present} が在る")
    if ji_present:
        notes.append(f"破格記録: 成立した {label} の三方四正に生年化忌の星 {ji_star} が在る")
    notes.append(f"{label} の三方四正で三星が揃い成立 (破格は別記録とし成立は取り消さない)")
    return PatternResult(
        pattern_id="sha_po_lang",
        name="殺破狼格",
        is_established=True,
        variant=None,
        broken=broken,
        participating_stars=list(SHA_PO_LANG_STARS),
        notes=notes,
    )


def check_jun_chen_qing_hui(chart: ZiweiChart) -> list[PatternResult]:
    """君臣慶會格 (E.L.I.S. 仕様 #02 §4-4 とフォローアップ裁定)。

    単一条件では定義できないため、形式ごとに別 variant として個別に
    判定し、3件の PatternResult を返す (variant = "A"/"B"/"D")。
    各形式の位置づけ (provenance) と幾何条件は次のとおり:

    - D (provenance="classical"、古典準拠): 紫微・左輔・右弼が命宮に
      同宮する。『紫微斗数全書』巻一「定貴局」の「君臣慶會 紫微左右
      同守命是也」に対応する、正規の古典形式 (フォローアップ裁定)。
    - A (provenance="modern"、現代資料由来): 紫微と破軍が命宮に同宮
      し、左輔・右弼が命宮の前後隣宮 (地支 index で命宮 ±1 の宮) に
      分かれて入る (「両側から挟む」の幾何定義はここで置いたもの。
      左右どちらの星がどちら側でもよい)。仕様 #02 が挙げた現代の
      格局判定仕様による形式であり、古典の確定規則ではない。なお紫微
      が命宮にあり左輔・右弼が拱照／挟む形は、全書では「輔弼拱主」
      として独立した格局に挙げられており、本形式とは同一視しない。
    - B (provenance="modern"、現代資料由来): 紫微と天相が命宮に同宮
      し、文昌・文曲が命宮と遷移宮 (命宮の対宮) に分かれて入る
      (一方が命宮、他方が遷移宮)。A と同様、現代資料由来の形式で
      あり古典の確定規則ではない。

    形式C (天府が命宮に在り、天機・太陰・天同・天梁が「周囲」に揃う)
    は、出典が確定できないためフォローアップ裁定により採用撤回され、
    判定対象外である (pattern_exclusions() を参照)。成立／不成立の
    判定そのものを行わないため、この関数の結果には含まれない。

    破格条件は各形式とも仕様化されていないため broken=None (未判定)。
    """
    ming_branch = chart.ming_gong_branch
    ming = chart.palace_at(ming_branch)
    qianyi_branch = (ming_branch + 6) % 12  # 遷移宮 = 命宮の対宮
    results: list[PatternResult] = []

    def _branch_of(star: str) -> int:
        return chart.star_branch(star)

    # --- A: 紫微破軍が命宮 + 左右が隣宮から挟む ---
    a_core = [s for s in ("紫微", "破軍") if s in ming.main_stars]
    zuo, you = _branch_of("左輔"), _branch_of("右弼")
    neighbors = {(ming_branch - 1) % 12, (ming_branch + 1) % 12}
    a_flanked = {zuo, you} == neighbors
    a_found = list(a_core)
    if a_flanked:
        a_found += ["左輔", "右弼"]
    results.append(PatternResult(
        pattern_id="jun_chen_qing_hui",
        name="君臣慶會格",
        is_established=len(a_core) == 2 and a_flanked,
        variant="A",
        broken=None,
        participating_stars=a_found,
        provenance="modern",
        notes=[
            "形式A: 紫微・破軍が命宮に同宮 かつ 左輔・右弼が命宮の前後隣宮に分かれて入る",
            "位置づけ: 現代資料由来の形式 (仕様 #02 が挙げた現代の格局判定仕様による)。"
            "古典の確定規則ではない",
            f"左輔は {BRANCHES[zuo]}、右弼は {BRANCHES[you]}、命宮の隣宮は "
            f"{BRANCHES[(ming_branch - 1) % 12]} と {BRANCHES[(ming_branch + 1) % 12]}",
        ],
    ))

    # --- B: 紫微天相が命宮 + 昌曲が命宮と遷移宮に分かれる ---
    b_core = [s for s in ("紫微", "天相") if s in ming.main_stars]
    chang, qu = _branch_of("文昌"), _branch_of("文曲")
    b_split = {chang, qu} == {ming_branch, qianyi_branch}
    b_found = list(b_core)
    if b_split:
        b_found += ["文昌", "文曲"]
    results.append(PatternResult(
        pattern_id="jun_chen_qing_hui",
        name="君臣慶會格",
        is_established=len(b_core) == 2 and b_split,
        variant="B",
        broken=None,
        participating_stars=b_found,
        provenance="modern",
        notes=[
            "形式B: 紫微・天相が命宮に同宮 かつ 文昌・文曲が命宮と遷移宮 (対宮) に分かれて入る",
            "位置づけ: 現代資料由来の形式 (仕様 #02 が挙げた現代の格局判定仕様による)。"
            "古典の確定規則ではない",
            f"文昌は {BRANCHES[chang]}、文曲は {BRANCHES[qu]}、命宮は {ming.branch}、"
            f"遷移宮は {BRANCHES[qianyi_branch]}",
        ],
    ))

    # --- C は判定対象外 (E.L.I.S. フォローアップ裁定により採用撤回)。
    # ここでは判定せず、pattern_exclusions() の記録にのみ残す ---

    # --- D: 紫微・左輔・右弼が命宮に同宮 (古典準拠) ---
    d_found = [s for s in ("紫微",) if s in ming.main_stars]
    d_found += [s for s in ("左輔", "右弼") if s in ming.aux_stars]
    results.append(PatternResult(
        pattern_id="jun_chen_qing_hui",
        name="君臣慶會格",
        is_established=len(d_found) == 3,
        variant="D",
        broken=None,
        participating_stars=d_found,
        provenance="classical",
        notes=[
            "形式D: 紫微・左輔・右弼が命宮に同宮する",
            "位置づけ: 古典準拠 (『紫微斗数全書』巻一「定貴局」の "
            "「君臣慶會 紫微左右同守命是也」に対応する正規の古典形式。"
            "E.L.I.S. フォローアップ裁定)",
        ],
    ))

    return results


def detect_patterns(chart: ZiweiChart) -> list[PatternResult]:
    """実装済みの格局を全て判定する。

    返すのは 紫府同宮格・殺破狼格・君臣慶會格 (形式A・B・D) の5件。
    君臣慶會格の形式Cは判定対象外であり、ここには含まれない
    (pattern_exclusions() を参照)。
    これ以外の格局は条件の仕様化が済んでから追加する (推測で作らない)。
    殺破狼格の対象範囲・煞の扱いは命盤生成時の設定 (chart.config) に従う。
    """
    return [
        check_zi_fu_tong_gong(chart),
        check_sha_po_lang(chart),
        *check_jun_chen_qing_hui(chart),
    ]


# ---------------------------------------------------------------------------
# 飛化 (宮干飛化): 発生記録のみ。解釈はしない
# ---------------------------------------------------------------------------


@dataclass
class FeiHuaRecord:
    """宮干飛化の発生記録1件。

    発射元の宮の宮干を採用中の四化プロファイルの対応表へ入力し、対象星が
    実際に配置されている宮を到達先として記録する。自化に相当する場合も
    名称 (向心／離心など、流派で呼称と向きの説明が異なる) では分類せず、
    is_same_palace / is_opposite_palace の幾何フラグだけで保持する。
    生年四化 (chart.sihua / timeline の SihuaEvent) とは別レイヤーであり、
    統合しない。
    """

    source_palace_name: str      # 発射元の宮名 (本命盤)
    source_branch_index: int     # 発射元の地支 index
    source_stem: str             # 発射元の宮干
    kind: str                    # 化禄 / 化権 / 化科 / 化忌
    star: str                    # 対象星
    target_palace_name: str | None   # 到達先の宮名 (対象星が盤上に無い場合は None)
    target_branch_index: int | None  # 到達先の地支 index
    is_same_palace: bool         # 到達先が発射元自身の宮
    is_opposite_palace: bool     # 到達先が発射元の対宮

    @property
    def source_branch(self) -> str:
        return BRANCHES[self.source_branch_index]

    @property
    def target_branch(self) -> str | None:
        return BRANCHES[self.target_branch_index] if self.target_branch_index is not None else None

    def as_dict(self) -> dict:
        return {
            "source_palace_name": self.source_palace_name,
            "source_branch": self.source_branch,
            "source_stem": self.source_stem,
            "kind": self.kind,
            "star": self.star,
            "target_palace_name": self.target_palace_name,
            "target_branch": self.target_branch,
            "is_same_palace": self.is_same_palace,
            "is_opposite_palace": self.is_opposite_palace,
        }


def build_feihua(chart: ZiweiChart) -> list[FeiHuaRecord]:
    """本命盤の全12宮について宮干飛化の発生記録を作る (12宮 × 4化 = 48件)。

    対応表は命盤生成時と同じ四化プロファイル (config.ziwei_sihua_profile)
    を使う。返す順序は命盤の宮順 (命宮から) × 化禄・化権・化科・化忌の順。
    対象星が盤上に配置されていない場合は到達先を None とし、
    フラグはどちらも False にする (推測で埋めない)。
    """
    profile = chart.config.ziwei_sihua_profile
    records: list[FeiHuaRecord] = []
    for palace in chart.palaces:
        table = sihua_for_year_stem(palace.stem, profile)
        for kind in Z.SIHUA_KINDS:
            star = table[kind]
            try:
                target_branch = chart.star_branch(star)
                target_name = chart.palace_at(target_branch).name
            except KeyError:
                target_branch, target_name = None, None
            records.append(FeiHuaRecord(
                source_palace_name=palace.name,
                source_branch_index=palace.branch_index,
                source_stem=palace.stem,
                kind=kind,
                star=star,
                target_palace_name=target_name,
                target_branch_index=target_branch,
                is_same_palace=(target_branch == palace.branch_index),
                is_opposite_palace=(
                    target_branch is not None
                    and target_branch == (palace.branch_index + 6) % 12
                ),
            ))
    return records
