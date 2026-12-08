"""算命学の位相法 (Phase 12): 干支関係の検出。

仕様: notes/elis_research_03_sanmeigaku.md (E.L.I.S. 調査 #03 §4-4〜§4-6)。

設計原則:
- 検出対象は陰占の 3 柱同士 (年-月、年-日、月-日)。陽占の人体図の
  星同士からは位相を求めない。後天運 (大運・年運・月運・日運) に対しては、
  運の干支と宿命の各柱を同じ判定関数へ渡して検出する (timeline.py)。
- 基本 8 分類 (朱学院の公式説明): 合法 = 支合・干合・方三位・三合会局、
  散法 = 冲動・刑・害・破。半会は基本 8 分類には含まれない拡張として
  検出する。律音・納音・大半会・大三合会局は特殊位相として別属性で記録する。
- 検出した関係は消去しない。複合関係 (例: 納音のペアは地支が冲でもある、
  大半会のペアは半会でもある、大三合会局は三合会局でもある) があっても、
  基本条件と複合条件の両方を記録する (E.L.I.S. §4-6 の重複処理方針)。
- 合法／散法の分類ラベルは付けるが、吉凶の評価はしない (合法だから
  必ず良い、散法だから必ず悪いとは限らないため、解釈は別レイヤー)。
- 天剋地冲と暗合は、適用条件・詳細な陰陽条件が原典で未確認のため
  本モジュールでは実装しない (残件)。
- ここでいう「納音」は、60 干支番号の差が 30 (干支円盤上で正反対) に
  なる関係を指す算命学の関係判定であり、四柱推命の納音五行
  (干支に割り当てられた五行分類) とは別物である。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from typing import Protocol, Sequence

from .chart import SanmeiChart
from .constants import STEM_COMBINATION_PARTNER


class _PillarLike(Protocol):
    """位相検出が要求する柱の最小インターフェース (SanmeiPillar 等)。"""

    position: str
    name: str
    stem: str
    branch: str
    cycle_index: int


# ---------------------------------------------------------------------------
# 対応表
# ---------------------------------------------------------------------------
# 支合 (六合)
_BRANCH_SIX_COMBINE = {frozenset(p) for p in ["子丑", "寅亥", "卯戌", "辰酉", "巳申", "午未"]}
# 冲動 (六冲)
_BRANCH_SIX_CLASH = {frozenset(p) for p in ["子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥"]}
# 害 (六害)
_BRANCH_SIX_HARM = {frozenset(p) for p in ["子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌"]}
# 破 (算命学の 4 組。四柱推命側 theory の六破表 (6 組) とは異なる)
_BRANCH_BREAK = {frozenset(p) for p in ["子酉", "卯午", "辰丑", "未戌"]}
# 三合会局: (構成支, 局の五行)
_TRIADS = [("申子辰", "水"), ("亥卯未", "木"), ("寅午戌", "火"), ("巳酉丑", "金")]
# 方三位: (構成支, 季節の五行)
_DIRECTIONS = [("寅卯辰", "木"), ("巳午未", "火"), ("申酉戌", "金"), ("亥子丑", "水")]
# 三支の刑: (構成支, 分類名)
_TRIPLE_PUNISH = [("寅巳申", "生貴刑"), ("丑戌未", "庫気刑")]
# 二支の刑: 子卯 (旺気刑)
_PAIR_PUNISH = (frozenset("子卯"), "旺気刑")
# 自刑となる支 (同支の重複)
_SELF_PUNISH_BRANCHES = "辰午酉亥"


@dataclass
class PhaseRelation:
    """検出された位相 1 件。検出のみで、関係同士の消去はしない。"""

    category: str   # "合法" / "散法" / "特殊" / "拡張"
    type: str       # 干合/支合/方三位/三合会局/冲動/刑/害/破/半会/律音/納音/大半会/大三合会局
    members: str    # 関係を構成する干・支・干支 (例 "子丑", "申子辰", "甲子・甲午")
    pillars: list[str] = field(default_factory=list)  # 関係が成立する柱の位置
    detail: str = ""        # 局の五行・刑の分類名などの補足
    complete: bool | None = None  # 刑の三支判定: True=三刑完成 / False=部分成立 / None=対象外

    def as_dict(self) -> dict:
        return {
            "category": self.category,
            "type": self.type,
            "members": self.members,
            "pillars": list(self.pillars),
            "detail": self.detail,
            "complete": self.complete,
        }


def _triad_element(branch_a: str, branch_b: str) -> str | None:
    """2 支が同じ三合グループの異なる支なら、その局の五行を返す。"""
    if branch_a == branch_b:
        return None
    for members, element in _TRIADS:
        if branch_a in members and branch_b in members:
            return element
    return None


def detect_phases(pillars: Sequence[_PillarLike]) -> list[PhaseRelation]:
    """柱の列 (2 柱以上) の中にある位相をすべて検出して返す。

    ペア関係は全ペアについて、三支関係 (方三位・三合会局・三刑完成・
    大三合会局) は全ての 3 柱の組み合わせについて判定する。
    検出した関係は消去しない (複合関係と基本条件を両方記録する)。
    吉凶の評価はしない。
    """
    pillars = list(pillars)
    if len(pillars) < 2:
        raise ValueError("位相検出には 2 柱以上が必要です")
    relations: list[PhaseRelation] = []

    # ------------------------------------------------------------------
    # ペア関係
    # ------------------------------------------------------------------
    for a, b in combinations(pillars, 2):
        positions = [a.position, b.position]

        # 律音: 干支が完全一致 (60 干支番号の差が 0)
        if a.cycle_index == b.cycle_index:
            relations.append(
                PhaseRelation(
                    category="特殊",
                    type="律音",
                    members=a.name,
                    pillars=positions,
                    detail="2柱の干支が完全一致 (60干支番号の差が0)",
                )
            )
        # 納音: 60 干支番号の差が 30 (円盤上で正反対)。
        # 四柱推命の納音五行とは別物である (モジュール冒頭の注記を参照)。
        elif (a.cycle_index - b.cycle_index) % 60 == 30:
            relations.append(
                PhaseRelation(
                    category="特殊",
                    type="納音",
                    members=f"{a.name}・{b.name}",
                    pillars=positions,
                    detail="60干支番号の差が30 (干支円盤上で正反対)。算命学の関係判定であり、四柱推命の納音五行とは別物",
                )
            )

        # 干合 (天干五合): 異なる天干同士が五合の組み合わせになる場合
        if a.stem != b.stem and STEM_COMBINATION_PARTNER[a.stem] == b.stem:
            relations.append(
                PhaseRelation(
                    category="合法",
                    type="干合",
                    members=a.stem + b.stem,
                    pillars=positions,
                    detail="天干五合",
                )
            )

        if a.branch != b.branch:
            pair = frozenset((a.branch, b.branch))
            members = a.branch + b.branch
            if pair in _BRANCH_SIX_COMBINE:
                relations.append(
                    PhaseRelation("合法", "支合", members, positions, "六合")
                )
            if pair in _BRANCH_SIX_CLASH:
                relations.append(
                    PhaseRelation("散法", "冲動", members, positions, "六冲")
                )
            if pair in _BRANCH_SIX_HARM:
                relations.append(
                    PhaseRelation("散法", "害", members, positions, "六害")
                )
            if pair in _BRANCH_BREAK:
                relations.append(
                    PhaseRelation("散法", "破", members, positions, "")
                )
            if pair == _PAIR_PUNISH[0]:
                relations.append(
                    PhaseRelation("散法", "刑", members, positions, _PAIR_PUNISH[1])
                )
            # 三支の刑の部分成立 (2 支のみ)
            for group, alias in _TRIPLE_PUNISH:
                if a.branch in group and b.branch in group:
                    relations.append(
                        PhaseRelation(
                            "散法", "刑", members, positions,
                            f"{alias}(部分成立)", complete=False,
                        )
                    )
            # 半会 (拡張: 基本 8 分類には含まれない)
            triad = _triad_element(a.branch, b.branch)
            if triad is not None:
                relations.append(
                    PhaseRelation(
                        "拡張", "半会", members, positions,
                        f"{triad}局の半会 (基本8分類には含まれない拡張)",
                    )
                )
                # 大半会: 同じ天干で地支が半会 (特殊位相)
                if a.stem == b.stem:
                    relations.append(
                        PhaseRelation(
                            "特殊", "大半会", f"{a.name}・{b.name}", positions,
                            f"同じ天干{a.stem}で地支が{triad}局の半会",
                        )
                    )
        else:
            # 自刑: 辰・午・酉・亥の同支重複
            if a.branch in _SELF_PUNISH_BRANCHES:
                relations.append(
                    PhaseRelation(
                        "散法", "刑", a.branch + b.branch, positions, "自刑"
                    )
                )

    # ------------------------------------------------------------------
    # 三支関係 (3 柱の組み合わせ)
    # ------------------------------------------------------------------
    for trio in combinations(pillars, 3):
        positions = [p.position for p in trio]
        branch_set = {p.branch for p in trio}
        if len(branch_set) == 3:
            members3 = "".join(p.branch for p in trio)
            for group, element in _DIRECTIONS:
                if branch_set == set(group):
                    relations.append(
                        PhaseRelation(
                            "合法", "方三位", group, positions,
                            f"{element}の方三位 (同じ季節の3支)",
                        )
                    )
            for group, element in _TRIADS:
                if branch_set == set(group):
                    relations.append(
                        PhaseRelation(
                            "合法", "三合会局", group, positions, f"{element}局"
                        )
                    )
                    # 大三合会局: 3 柱の天干が同一で地支が三合会局 (特殊位相)。
                    # 三合会局そのものも消去せず両方を記録する。
                    if trio[0].stem == trio[1].stem == trio[2].stem:
                        relations.append(
                            PhaseRelation(
                                "特殊", "大三合会局",
                                "・".join(p.name for p in trio), positions,
                                f"3柱の天干が同一 ({trio[0].stem}) で地支が{element}局の三合会局",
                            )
                        )
            for group, alias in _TRIPLE_PUNISH:
                if branch_set == set(group):
                    relations.append(
                        PhaseRelation(
                            "散法", "刑", group, positions,
                            f"{alias}(三刑完成)", complete=True,
                        )
                    )

    return relations


def detect_sanmei_phases(chart: SanmeiChart) -> list[PhaseRelation]:
    """陰占 3 柱 (年・月・日) の位相を検出する (宿命内の位相法)。"""
    return detect_phases([chart.year_pillar, chart.month_pillar, chart.day_pillar])
