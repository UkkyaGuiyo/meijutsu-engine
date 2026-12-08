"""大六壬の盤計算エンジン (Phase 33): 月将・天地盤・四課三伝・十二天将。

手順 (E.L.I.S. 調査 #12 の仕様):

1. 月将: 中気で交代する (calendar.yuejiang_for_datetime)。節で交代
   する四柱推命の月柱とは別計算である。
2. 天地盤: 地盤に十二支を固定配置し、月将を時支に加える。
   地盤の支 d・月将 J・時支 S として HeavenPlate(d) = (J + d - S) mod 12。
3. 四課: 日干の寄宮から一課 (日干と干上神)、二課 (干上神とその上神)、
   日支から三課 (日支と支上神)、四課 (支上神とその上神) を立てる。
4. 三伝: 九宗門で初伝を選び、中伝・末伝は原則として直前の伝の上神を
   取る。適用順序と本実装の範囲は derive_transmissions の docstring
   参照。
5. 十二天将: 貴人 (日干と昼夜で決まる) を起点に、貴人の位置によって
   順行・逆行に配置する。

位置づけ (調査 #12): 六壬の推命は専用文献 (『大六壬尋源』巻四
「推命秘旨」1810 年、『六壬論命秘要』、『六壬銀河棹』「身命門」) が
実在するが、古典の編者自身が稀少性を認める専門体系である。本実装は
盤計算エンジン (出生盤にも共通する部分) までとし、推命レイヤー
(二十四格・二十六局・命宮の起法など、資料間の差が大きく今回の仕様
では確定できない部分) は未実装として明示的に分離する。通常の占事の
課体判定を無条件に命理へ転用しない。

欠けた情報を推測で埋めない:
- 出生時刻が不明な場合、天地盤は成立しない。正午などで代用せず
  LiurenTimeUnknownError を送出する。12 時支の候補盤は
  enumerate_liuren_candidates で「候補分析」として分離する。
- 涉害法は克の深さの完全な計算規則が本仕様では確定していないため、
  孟→仲→季の順で候補を選ぶ簡易規則で実装し、結果に simplified を
  明記する (完全な深さ計算は残件)。
- 伏吟・返吟で四課に克が無い場合、初伝は古典の入口規則
  (伏吟: 剛日は干上神・柔日は支上神。返吟: 井欄射) で取るが、
  中伝・末伝は刑に基づく特殊な進め方 (伏吟) や資料間で記述の割れる
  取り方 (返吟) が本仕様の確定範囲外のため未確定 (None) とし、
  partial を明示する。克がある場合は通常の九宗門で全伝を解決する。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time

from ..chart import build_chart
from ..config import MeijutsuConfig
from ..constants import (
    BRANCH_ELEMENT,
    BRANCHES,
    CONTROLS,
    STEMS,
    STEM_ELEMENT,
    STEM_YANG,
)
from .calendar import YuejiangInfo, yuejiang_for_datetime
from .constants import (
    DAY_HOUR_BRANCHES,
    GENERALS,
    GUIREN_DAY,
    GUIREN_FORWARD_POSITIONS,
    GUIREN_NIGHT,
    JI_BRANCHES,
    MENG_BRANCHES,
    SANHE_AHEAD,
    STEM_LODGING,
    STEM_PARTNERS,
    YUEJIANG_NAMES,
    ZHONG_BRANCHES,
)

REL_THIEF = "下賊上"      # 下神が上神を剋す (賊)
REL_CONTROL = "上克下"    # 上神が下神を剋す (克)


class LiurenTimeUnknownError(ValueError):
    """出生時刻不明のため天地盤が成立しないことを示す明示エラー。"""


def _branch_yang(branch_index: int) -> bool:
    """地支の陰陽 (子=陽、丑=陰、…と交互)。"""
    return branch_index % 2 == 0


def _relation(lower_element: str, upper_element: str) -> str | None:
    """課の下神・上神の五行関係 (賊克) を返す。"""
    if CONTROLS[lower_element] == upper_element:
        return REL_THIEF
    if CONTROLS[upper_element] == lower_element:
        return REL_CONTROL
    return None


# ---------------------------------------------------------------------------
# 天地盤
# ---------------------------------------------------------------------------
def heaven_plate(yuejiang_index: int, hour_branch_index: int) -> dict[int, int]:
    """天地盤を返す (地盤の支インデックス -> 天盤の支インデックス)。

    地盤に十二支を固定配置し、月将を時支に加える:
    HeavenPlate(d) = (J + d - S) mod 12 (J=月将、S=時支)。
    """
    return {
        d: (yuejiang_index + d - hour_branch_index) % 12 for d in range(12)
    }


# ---------------------------------------------------------------------------
# 四課
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Lesson:
    """四課の一課 (下神と上神の組)。"""

    index: int                   # 1〜4 (一課〜四課)
    lower_kind: str              # "stem" (一課の下神は日干) / "branch"
    lower_label: str             # 下神の表示 (干名または支名)
    lower_branch_index: int      # 下神の地盤位置 (一課は日干の寄宮)
    upper_branch_index: int      # 上神の地支インデックス
    lower_element: str
    upper_element: str
    relation: str | None         # "下賊上" / "上克下" / None

    @property
    def upper(self) -> str:
        return BRANCHES[self.upper_branch_index]

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "lower_kind": self.lower_kind,
            "lower": self.lower_label,
            "lower_branch": BRANCHES[self.lower_branch_index],
            "upper": self.upper,
            "lower_element": self.lower_element,
            "upper_element": self.upper_element,
            "relation": self.relation,
        }


def build_lessons(
    day_stem: str, day_branch_index: int, heaven: dict[int, int]
) -> tuple[Lesson, ...]:
    """日干・日支と天地盤から四課を立てる。

    一課: 日干 (寄宮) と干上神。二課: 干上神とその上神。
    三課: 日支と支上神。四課: 支上神とその上神。
    """
    if day_stem not in STEM_LODGING:
        raise ValueError(f"unknown day stem: {day_stem}")
    lodging = STEM_LODGING[day_stem]
    stem_element = STEM_ELEMENT[STEMS.index(day_stem)]
    u1 = heaven[lodging]
    u2 = heaven[u1]
    u3 = heaven[day_branch_index]
    u4 = heaven[u3]

    def _lesson(index, kind, label, lower_pos, lower_el, upper_idx) -> Lesson:
        upper_el = BRANCH_ELEMENT[upper_idx]
        return Lesson(
            index=index,
            lower_kind=kind,
            lower_label=label,
            lower_branch_index=lower_pos,
            upper_branch_index=upper_idx,
            lower_element=lower_el,
            upper_element=upper_el,
            relation=_relation(lower_el, upper_el),
        )

    return (
        _lesson(1, "stem", day_stem, lodging, stem_element, u1),
        _lesson(2, "branch", BRANCHES[u1], u1, BRANCH_ELEMENT[u1], u2),
        _lesson(3, "branch", BRANCHES[day_branch_index], day_branch_index,
                BRANCH_ELEMENT[day_branch_index], u3),
        _lesson(4, "branch", BRANCHES[u3], u3, BRANCH_ELEMENT[u3], u4),
    )


# ---------------------------------------------------------------------------
# 三伝 (九宗門)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Transmissions:
    """三伝の決定結果。

    partial が True の場合、中伝・末伝 (または全伝) が本仕様の確定
    範囲外のため未確定 (None) であることを示す。推測で補完しない。
    shehai_simplified は涉害法が簡易規則 (孟→仲→季) で解決された
    場合に True になる (完全な深さ計算ではない)。
    """

    method: str                  # 適用した法の名前
    initial: str | None          # 初伝 (地支名)
    middle: str | None           # 中伝
    final: str | None            # 末伝
    partial: bool = False
    shehai_simplified: bool = False
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {
            "method": self.method,
            "initial": self.initial,
            "middle": self.middle,
            "final": self.final,
            "partial": self.partial,
            "shehai_simplified": self.shehai_simplified,
            "notes": list(self.notes),
        }


def _chain(heaven: dict[int, int], initial_index: int) -> tuple[str, str, str]:
    """通常の連鎖: 中伝 = 初伝の上神、末伝 = 中伝の上神。"""
    middle = heaven[initial_index]
    final = heaven[middle]
    return (BRANCHES[initial_index], BRANCHES[middle], BRANCHES[final])


def _shehai_class(branch_index: int) -> int:
    """涉害の簡易規則の優先順位 (孟=0 → 仲=1 → 季=2)。"""
    if branch_index in MENG_BRANCHES:
        return 0
    if branch_index in ZHONG_BRANCHES:
        return 1
    if branch_index in JI_BRANCHES:
        return 2
    raise RuntimeError("unreachable: branch not classified")


def _resolve_control(
    candidates: list[Lesson], stem_yang: bool, heaven: dict[int, int]
) -> Transmissions:
    """賊克の候補 (下賊上または上克下の課) から三伝を解決する。

    候補が 1 つなら賊克法。複数なら比用法 (日干と陰陽が同じ上神)、
    それでも決まらなければ涉害法の簡易規則 (孟→仲→季) を適用する。
    """
    if len(candidates) == 1:
        lesson = candidates[0]
        return Transmissions(
            method="賊克法",
            initial=BRANCHES[lesson.upper_branch_index],
            middle=BRANCHES[heaven[lesson.upper_branch_index]],
            final=BRANCHES[heaven[heaven[lesson.upper_branch_index]]],
            notes=(f"{lesson.index}課の{lesson.relation}により発用",),
        )
    matched = [
        l for l in candidates if _branch_yang(l.upper_branch_index) == stem_yang
    ]
    if len(matched) == 1:
        lesson = matched[0]
        init, mid, fin = _chain(heaven, lesson.upper_branch_index)
        return Transmissions(
            method="比用法",
            initial=init, middle=mid, final=fin,
            notes=(
                f"賊克の候補が複数あるため比用法: 日干と陰陽が同じ"
                f"{lesson.index}課の上神を発用",
            ),
        )
    # 比用で決まらない (陰陽が一致する候補が複数、または皆無) 場合は
    # 涉害法の簡易規則。一致する候補があればその範囲で、無ければ
    # 全候補を対象にする。
    pool = matched if matched else candidates
    chosen = min(pool, key=lambda l: (_shehai_class(l.upper_branch_index), l.index))
    init, mid, fin = _chain(heaven, chosen.upper_branch_index)
    return Transmissions(
        method="涉害法",
        initial=init, middle=mid, final=fin,
        shehai_simplified=True,
        notes=(
            "涉害法は克の深さの完全な計算規則が本仕様で確定していないため、"
            "孟→仲→季の順で候補を選ぶ簡易規則で解決した "
            "(完全な深さ計算ではない。残件)",
            f"候補 {len(pool)} 件の中から {chosen.index}課の上神を発用",
        ),
    )


def _resolve_remote(
    lessons: tuple[Lesson, ...], day_stem: str, heaven: dict[int, int]
) -> Transmissions | None:
    """遥克法: 二・三・四課の上神と日干の関係から三伝を解決する。

    上神が日干を遙克する (蒿矢) を優先し、無ければ日干が上神を遙克
    する (彈射) を取る (『六壬大全』系の規則。一課の上神 = 干上神は
    日干に接するため遥克の対象にしない)。候補が複数の場合は日干と
    陰陽が同じものを優先し、それでも複数なら課の順序で先のものを
    取る (その旨を notes に記録する)。遥克が無ければ None。
    """
    stem_element = STEM_ELEMENT[STEMS.index(day_stem)]
    stem_yang = STEM_YANG[STEMS.index(day_stem)]
    targets = lessons[1:]  # 二・三・四課
    haoshi = [
        l for l in targets
        if CONTROLS[BRANCH_ELEMENT[l.upper_branch_index]] == stem_element
    ]
    danshe = [
        l for l in targets
        if CONTROLS[stem_element] == BRANCH_ELEMENT[l.upper_branch_index]
    ]
    if haoshi:
        pool, kind = haoshi, "蒿矢 (上神が日干を遙克)"
    elif danshe:
        pool, kind = danshe, "彈射 (日干が上神を遙克)"
    else:
        return None
    notes = [f"遥克法: {kind}"]
    if len(pool) == 1:
        chosen = pool[0]
    else:
        matched = [
            l for l in pool if _branch_yang(l.upper_branch_index) == stem_yang
        ]
        chosen = (matched or pool)[0]
        notes.append(
            f"遥克の候補が {len(pool)} 件あるため、日干と陰陽が同じものを"
            f"優先し、課の順序で先の {chosen.index}課の上神を発用した"
        )
    init, mid, fin = _chain(heaven, chosen.upper_branch_index)
    return Transmissions(
        method="遥克法", initial=init, middle=mid, final=fin,
        notes=tuple(notes),
    )


def derive_transmissions(
    day_stem: str,
    day_branch_index: int,
    lessons: tuple[Lesson, ...],
    heaven: dict[int, int],
) -> Transmissions:
    """九宗門で三伝を決定する。

    適用の流れ (E.L.I.S. 調査 #12 の順序を基礎に、構造条件をその
    自然な位置に置いたもの):

    1. 伏吟 (月将 = 時支)・返吟 (月将と時支が冲) の盤では、四課に克が
       あれば通常の賊克系 (賊克→比用→涉害簡易) で全伝を解決する。
       克が無ければ初伝だけを古典の入口規則で取り、中伝・末伝は
       確定範囲外として未確定 (partial) にする。
    2. 四課に克があれば 賊克 (下賊上を優先) → 比用 → 涉害 (簡易)。
    3. 八専 (日干寄宮 = 日支で四課が二課に縮退) では遥克を論じず、
       八専法で取る (『六壬大全』「論克不論遙」)。
    4. 四課不全 (三課のみ) では、遥克があれば遥克法、無ければ別責法。
    5. 四課が揃い克も無ければ、遥克法、それも無ければ昴星法。

    別責・八専・昴星の中伝・末伝の取り方は『六壬大全』系の通行規則
    (別責・八専: 中末伝とも干上神。昴星: 陽日は中=干上神・末=支上神、
    陰日は中=支上神・末=干上神) に従う。調査 #12 では各法の名称と
    順序のみが提示されたため、細則は同書系の規則で補い、その旨を
    ここに明記する。
    """
    if day_stem not in STEM_LODGING:
        raise ValueError(f"unknown day stem: {day_stem}")
    stem_yang = STEM_YANG[STEMS.index(day_stem)]
    thief = [l for l in lessons if l.relation == REL_THIEF]
    control = [l for l in lessons if l.relation == REL_CONTROL]
    candidates = thief if thief else control
    is_fuyin = all(heaven[d] == d for d in range(12))
    is_fanyin = all(heaven[d] == (d + 6) % 12 for d in range(12))
    stem_upper = lessons[0].upper_branch_index   # 干上神
    branch_upper = lessons[2].upper_branch_index  # 支上神

    # --- 1. 伏吟・返吟 ---
    if is_fuyin or is_fanyin:
        plate_name = "伏吟" if is_fuyin else "返吟"
        if candidates:
            result = _resolve_control(candidates, stem_yang, heaven)
            return Transmissions(
                method=result.method,
                initial=result.initial,
                middle=result.middle,
                final=result.final,
                shehai_simplified=result.shehai_simplified,
                notes=(
                    f"{plate_name}盤だが四課に克があるため、通常の九宗門"
                    f"({result.method}) で解決した",
                    *result.notes,
                ),
            )
        if is_fuyin:
            initial = stem_upper if stem_yang else branch_upper
            return Transmissions(
                method="伏吟法",
                initial=BRANCHES[initial],
                middle=None,
                final=None,
                partial=True,
                notes=(
                    "伏吟で四課に克が無いため、初伝は古典の入口規則 "
                    "(剛日は干上神・柔日は支上神) で取った。中伝・末伝は"
                    "刑に基づく特殊な進め方が本仕様の確定範囲外のため"
                    "未確定とする (推測で補完しない)",
                ),
            )
        # 返吟・克なし = 井欄射 (古典では丁・己・辛干と丑・未支の
        # 六日に限られる)。初伝は丑日なら亥位の上神、未日なら巳位の
        # 上神。中末伝の取り方は資料間で記述が割れるため未確定にする。
        if day_branch_index in (1, 7):
            initial = heaven[11] if day_branch_index == 1 else heaven[5]
            return Transmissions(
                method="返吟法",
                initial=BRANCHES[initial],
                middle=None,
                final=None,
                partial=True,
                notes=(
                    "返吟で四課に克が無いため、初伝は井欄射の入口規則 "
                    "(丑日は亥位の上神・未日は巳位の上神) で取った。"
                    "中伝・末伝の取り方は資料間で記述が割れるため"
                    "未確定とする (推測で補完しない)",
                ),
            )
        return Transmissions(
            method="返吟法",
            initial=None, middle=None, final=None,
            partial=True,
            notes=(
                "返吟で四課に克が無く、井欄射の対象日 (丑・未日) でも"
                "ないため、三伝は未確定とする (推測で補完しない)",
            ),
        )

    # --- 2. 賊克系 ---
    if candidates:
        return _resolve_control(candidates, stem_yang, heaven)

    distinct = {
        (l.lower_branch_index, l.upper_branch_index) for l in lessons
    }

    # --- 3. 八専 (干支同位。四課が二課に縮退する) ---
    if STEM_LODGING[day_stem] == day_branch_index:
        if stem_yang:
            initial = (stem_upper + 2) % 12
            rule = "陽日: 干上神から本位を含めて順に三位を数える"
        else:
            initial = (branch_upper - 2) % 12
            rule = "陰日: 支上神から本位を含めて逆に三位を数える"
        return Transmissions(
            method="八専法",
            initial=BRANCHES[initial],
            middle=BRANCHES[stem_upper],
            final=BRANCHES[stem_upper],
            notes=(
                f"日干寄宮と日支が同位で四課が二課に縮退する八専。"
                f"克が無いため八専法で取った ({rule})。"
                "中伝・末伝はともに干上神。八専では遥克を論じない",
            ),
        )

    # --- 4. 四課不全 (三課のみ) ---
    if len(distinct) == 3:
        remote = _resolve_remote(lessons, day_stem, heaven)
        if remote is not None:
            return remote
        if stem_yang:
            partner = STEM_PARTNERS[day_stem]
            initial = heaven[STEM_LODGING[partner]]
            rule = (
                f"剛日: 日干と五合する {partner} の寄宮 "
                f"{BRANCHES[STEM_LODGING[partner]]} の上神を取る"
            )
        else:
            ahead = SANHE_AHEAD[day_branch_index]
            initial = heaven[ahead]
            rule = (
                f"柔日: 日支 {BRANCHES[day_branch_index]} の三合の前の支 "
                f"{BRANCHES[ahead]} の上神を取る"
            )
        return Transmissions(
            method="別責法",
            initial=BRANCHES[initial],
            middle=BRANCHES[stem_upper],
            final=BRANCHES[stem_upper],
            notes=(
                f"四課不全 (三課のみ) で賊克・遥克が無いため別責法で"
                f"取った ({rule})。中伝・末伝はともに干上神",
            ),
        )

    # --- 5. 遥克 → 昴星 ---
    remote = _resolve_remote(lessons, day_stem, heaven)
    if remote is not None:
        return remote
    if stem_yang:
        initial = heaven[9]  # 酉位の上神
        middle, final = stem_upper, branch_upper
        rule = "陽日: 酉位の上神を初伝とし、中伝は干上神、末伝は支上神"
    else:
        # 酉が天盤で乗っている地盤の支
        initial = next(d for d in range(12) if heaven[d] == 9)
        middle, final = branch_upper, stem_upper
        rule = "陰日: 天盤の酉が乗る地盤の支を初伝とし、中伝は支上神、末伝は干上神"
    return Transmissions(
        method="昴星法",
        initial=BRANCHES[initial],
        middle=BRANCHES[middle],
        final=BRANCHES[final],
        notes=(f"四課に克・遥克が無いため昴星法で取った ({rule})",),
    )


# ---------------------------------------------------------------------------
# 十二天将
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GeneralsPlacement:
    """十二天将の配置結果。"""

    guiren_profile: str          # 貴人の起例プロファイル ("common")
    is_day: bool                 # 昼課か (卯酉境界)
    guiren_branch_index: int     # 貴人の地盤位置
    direction: str               # "順行" / "逆行"
    by_position: dict[int, str]  # 地盤位置 -> 天将名
    heaven_by_position: dict[int, str]  # 地盤位置 -> その位置の上神 (支名)

    def as_dict(self) -> dict:
        return {
            "guiren_profile": self.guiren_profile,
            "is_day": self.is_day,
            "guiren_branch": BRANCHES[self.guiren_branch_index],
            "direction": self.direction,
            "by_position": {
                BRANCHES[pos]: name
                for pos, name in sorted(self.by_position.items())
            },
            "heaven_by_position": dict(self.heaven_by_position),
        }


def place_generals(
    day_stem: str,
    hour_branch_index: int,
    heaven: dict[int, int],
    config: MeijutsuConfig | None = None,
) -> GeneralsPlacement:
    """十二天将を配置する。

    貴人の開始位置は日干と昼夜で決まる (通行俗例が初期値。設定
    liuren_guiren_profile)。昼夜の境界は卯酉 (設定
    liuren_day_night_boundary)。貴人が地盤の 亥・子・丑・寅・卯・辰
    にあれば順行、巳・午・未・申・酉・戌 にあれば逆行に、貴人→螣蛇→
    朱雀→六合→勾陳→青龍→天空→白虎→太常→玄武→太陰→天后 の順で
    配置する。
    """
    config = config or MeijutsuConfig()
    if day_stem not in GUIREN_DAY:
        raise ValueError(f"unknown day stem: {day_stem}")
    is_day = hour_branch_index in DAY_HOUR_BRANCHES
    start = (GUIREN_DAY if is_day else GUIREN_NIGHT)[day_stem]
    forward = start in GUIREN_FORWARD_POSITIONS
    step = 1 if forward else -1
    by_position = {
        (start + step * i) % 12: name for i, name in enumerate(GENERALS)
    }
    return GeneralsPlacement(
        guiren_profile=config.liuren_guiren_profile,
        is_day=is_day,
        guiren_branch_index=start,
        direction="順行" if forward else "逆行",
        by_position=by_position,
        heaven_by_position={
            pos: BRANCHES[heaven[pos]] for pos in range(12)
        },
    )


# ---------------------------------------------------------------------------
# 盤の組み立て
# ---------------------------------------------------------------------------
@dataclass
class LiurenChart:
    """大六壬の盤 (盤計算エンジンの結果。推命レイヤーは含まない)。"""

    day_stem: str
    day_branch: str
    day_pillar: str | None       # 日柱名 (build_liuren_chart の場合)
    hour_branch: str
    hour_pillar: str | None      # 時柱名 (build_liuren_chart の場合)
    yuejiang_name: str           # 月将名
    yuejiang_branch: str         # 月将の地支
    yuejiang: YuejiangInfo | None  # 月将の決定根拠 (日時から作った場合)
    heaven_plate: dict[int, int]  # 地盤位置 -> 天盤位置
    lessons: tuple[Lesson, ...]
    transmissions: Transmissions
    generals: GeneralsPlacement
    is_candidate: bool = False   # 候補分析 (時刻不明時の列挙) の盤か
    candidate_hour_branch: str | None = None
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "day_stem": self.day_stem,
            "day_branch": self.day_branch,
            "day_pillar": self.day_pillar,
            "hour_branch": self.hour_branch,
            "hour_pillar": self.hour_pillar,
            "yuejiang": {
                "name": self.yuejiang_name,
                "branch": self.yuejiang_branch,
            },
            "yuejiang_info": self.yuejiang.as_dict() if self.yuejiang else None,
            "heaven_plate": {
                BRANCHES[d]: BRANCHES[h]
                for d, h in sorted(self.heaven_plate.items())
            },
            "lessons": [l.as_dict() for l in self.lessons],
            "transmissions": self.transmissions.as_dict(),
            "generals": self.generals.as_dict(),
            "is_candidate": self.is_candidate,
            "candidate_hour_branch": self.candidate_hour_branch,
            "notes": self.notes,
        }


def build_liuren_plate(
    day_stem: str,
    day_branch: str,
    hour_branch: str,
    yuejiang_branch: str,
    config: MeijutsuConfig | None = None,
    *,
    yuejiang_info: YuejiangInfo | None = None,
) -> LiurenChart:
    """日干・日支・時支・月将 (いずれも名前) から盤を組み立てる中核関数。

    build_liuren_chart は四柱と月将の算出を担い、こちらは盤の
    組み立てだけを行う (奇門の build_qimen_plate と同じ分担)。
    """
    config = config or MeijutsuConfig()
    if day_branch not in BRANCHES:
        raise ValueError(f"unknown day branch: {day_branch}")
    if hour_branch not in BRANCHES:
        raise ValueError(f"unknown hour branch: {hour_branch}")
    if yuejiang_branch not in BRANCHES:
        raise ValueError(f"unknown yuejiang branch: {yuejiang_branch}")
    day_branch_index = BRANCHES.index(day_branch)
    hour_branch_index = BRANCHES.index(hour_branch)
    yuejiang_index = BRANCHES.index(yuejiang_branch)
    heaven = heaven_plate(yuejiang_index, hour_branch_index)
    lessons = build_lessons(day_stem, day_branch_index, heaven)
    transmissions = derive_transmissions(
        day_stem, day_branch_index, lessons, heaven
    )
    generals = place_generals(day_stem, hour_branch_index, heaven, config)
    notes = [
        "本モジュールは盤計算エンジンまで (月将・天地盤・四課三伝・"
        "十二天将)。六壬推命のレイヤー (二十四格・二十六局・命宮の起法等) "
        "は資料間の差が大きく本仕様では確定できないため未実装であり、"
        "通常の占事の課体判定を命理へ転用していない",
    ]
    if transmissions.shehai_simplified:
        notes.append(
            "涉害法は簡易規則 (孟→仲→季) で解決した。"
            "完全な深さ計算は残件"
        )
    if transmissions.partial:
        notes.append("三伝は partial (一部未確定)。詳細は transmissions.notes 参照")
    return LiurenChart(
        day_stem=day_stem,
        day_branch=day_branch,
        day_pillar=None,
        hour_branch=hour_branch,
        hour_pillar=None,
        yuejiang_name=YUEJIANG_NAMES[yuejiang_index],
        yuejiang_branch=yuejiang_branch,
        yuejiang=yuejiang_info,
        heaven_plate=heaven,
        lessons=lessons,
        transmissions=transmissions,
        generals=generals,
        notes=notes,
    )


def build_liuren_chart(
    birth_date: date,
    birth_time: time | None = None,
    config: MeijutsuConfig | None = None,
) -> LiurenChart:
    """出生日時から大六壬の盤を組み立てる。

    日柱・時支は四柱推命モジュール (shichu) の設定 (子時方式・真太陽時)
    に従う。月将は中気で決め、判定は絶対時刻 (補正前) で行う。
    birth_time が None の場合は天地盤が成立しないため、正午などで
    代用せず LiurenTimeUnknownError を送出する。候補盤が必要な場合は
    enumerate_liuren_candidates を使うこと。
    """
    config = config or MeijutsuConfig()
    if birth_time is None:
        raise LiurenTimeUnknownError(
            "出生時刻が不明なため天地盤は成立しません (時刻を代用しません)。"
            "12 時支の候補盤は enumerate_liuren_candidates で列挙できます"
        )
    bazi = build_chart(birth_date, birth_time, config)
    if bazi.hour_pillar is None:  # build_chart の契約上到達しない
        raise LiurenTimeUnknownError("時柱が得られませんでした")
    raw_dt = datetime.combine(birth_date, birth_time)
    yj = yuejiang_for_datetime(raw_dt, config.solar_term_backend)
    chart = build_liuren_plate(
        bazi.day_pillar.stem,
        bazi.day_pillar.branch,
        bazi.hour_pillar.branch,
        yj.branch,
        config,
        yuejiang_info=yj,
    )
    chart.day_pillar = bazi.day_pillar.name
    chart.hour_pillar = bazi.hour_pillar.name
    chart.notes = [
        "日柱・時支は四柱推命モジュールの設定 (子時方式・真太陽時) に従う",
        f"月将は中気で決定 (直近の中気: {yj.zhongqi} / 節気バックエンド: "
        f"{yj.solar_term_backend})",
        *chart.notes,
    ]
    return chart


def enumerate_liuren_candidates(
    birth_date: date,
    config: MeijutsuConfig | None = None,
) -> list[LiurenChart]:
    """出生時刻不明時に、12 時支それぞれの候補盤を列挙する (候補分析)。

    これは標準方式ではなく、欠けた時刻を補完しないための候補列挙
    機能である。各候補は時辰の中央時刻で計算し、is_candidate と
    candidate_hour_branch で通常の盤と区別する。
    """
    config = config or MeijutsuConfig()
    charts: list[LiurenChart] = []
    for branch_i in range(12):
        center_hour = (branch_i * 2) % 24  # 子(0)=0時, 丑(1)=2時, ...
        chart = build_liuren_chart(birth_date, time(center_hour, 0), config)
        chart.is_candidate = True
        chart.candidate_hour_branch = BRANCHES[branch_i]
        chart.notes = [
            "候補分析: 出生時刻不明のため 12 時支の候補盤の一つ。"
            "標準方式の盤ではない",
            *chart.notes,
        ]
        charts.append(chart)
    return charts
