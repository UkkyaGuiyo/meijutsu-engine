"""演禽命理の計算 (Phase 36)。

対象は『演禽通纂』(四庫全書収録) 系の出生命理である。占事式の
『禽星易見』(翻禽・倒将) は別系統であり、本モジュールには混入
させない (E.L.I.S. 調査 #13)。

確定済みとして実装する計算:
- 身宮: 出生月 × 2 + 出生日 の合計数を子宮から逆行に数える
  (重みは 子・午・卯・酉 = 3、その他 = 2)。天干は五虎遁
- 寿宮: 出生年支の冲の前後を年干の陰陽と性別で選ぶ。ただし
  「前」「後」の方向の解釈は原典照合待ちであり、解釈注記を
  結果に必ず添える
- 流星: 胎星を 1 歳として二十八宿を順方向に年齢分進める
  (胎星が外部から与えられた場合にのみ計算する)
- 主星・胎星の数え順の列挙: 三元と旬から引いた旬頭の起点宿から、
  旧暦の日数だけ二十八宿を順に数える。牛・女の除外規則 (閏月が
  無い年は男性は牛・女性は女を数えない) を適用でき、除外の有無を
  結果に明示する

未確定として型で返す部分 (推測で埋めない):
- 三元の暦年割当て (基準年が未確定。三元九運表は流用しない)
- 主星・胎星の最終決定 (列挙から宮位展開・五虎遁を経る中間規則が
  一意に確定できない)
- 命宮 (原典の配置規則が単純な時刻オフセットに置き換えられない)
- 命星・身星・寿星 (命宮・命星に依存する)
- 年星・日星 (規則の一部が未確定のため未実装)
- 時星 (日星の規則が未確定)

入力欠落への対処:
- 出生時刻が不明でも、身宮・寿宮・数え順の列挙は計算可能な範囲で
  返す。時刻依存の項目 (命宮・命星・時星など) は入力不足による
  「不明」として保持し、子時などで代用しない。

出典仕様: notes/elis_research_13_enkin.md (E.L.I.S. 調査 #13)
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import MeijutsuConfig
from ..constants import BRANCHES, STEMS, STEM_YANG
from .constants import (
    BODY_PALACE_WEIGHTS,
    DECADES,
    EXCLUDED_LODGE_BY_GENDER,
    LODGE_INDEX,
    LODGE_NAMES,
    UNRESOLVED_ITEMS,
    XUNTOU_START,
    YUANS,
    lodge_full_name,
)

STATUS_DETERMINED = "確定"
STATUS_UNRESOLVED = "未確定"
STATUS_UNKNOWN = "不明"
STATUS_UNIMPLEMENTED = "未実装"

GENDERS = ("male", "female")

# 五虎遁: 年干 index -> 寅宮の宮干 index (四柱推命の月干・紫微斗数の
# 宮干と同じ表)
_PALACE_STEM_START = {0: 2, 5: 2, 1: 4, 6: 4, 2: 6, 7: 6, 3: 8, 8: 8, 4: 0, 9: 0}


def palace_stem(year_stem: str, branch: str) -> str:
    """五虎遁で、出生年干から見た地支 branch の宮の天干を返す。"""
    _validate_stem(year_stem)
    _validate_branch(branch)
    start = _PALACE_STEM_START[STEMS.index(year_stem)]
    stem_index = (start + (BRANCHES.index(branch) - 2) % 12) % 10
    return STEMS[stem_index]


def _validate_stem(stem: str) -> None:
    if stem not in STEMS or len(stem) != 1:
        raise ValueError(f"unknown stem: {stem!r}")


def _validate_branch(branch: str) -> None:
    if branch not in BRANCHES or len(branch) != 1:
        raise ValueError(f"unknown branch: {branch!r}")


def _validate_gender(gender: str | None) -> None:
    if gender is not None and gender not in GENDERS:
        raise ValueError(f"unknown gender: {gender!r} (male / female)")


def decade_of_pillar(year_stem: str, year_branch: str) -> str:
    """年柱が属する旬 (甲子・甲戌・甲申・甲午・甲辰・甲寅) を返す。"""
    _validate_stem(year_stem)
    _validate_branch(year_branch)
    stem_index = STEMS.index(year_stem)
    branch_index = BRANCHES.index(year_branch)
    for i in range(60):
        if i % 10 == stem_index and i % 12 == branch_index:
            decade_start = i - (i % 10)
            return STEMS[decade_start % 10] + BRANCHES[decade_start % 12]
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------------------
# 身宮 (確定済み)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class BodyPalaceStep:
    """身宮の数えの 1 ステップ (地支・重み・累計)。"""

    branch: str
    weight: int
    cumulative: int


@dataclass(frozen=True)
class BodyPalace:
    """身宮 (出生月 × 2 + 出生日 を子宮から逆行に数えた結果)。"""

    total: int                       # 出生月 × 2 + 出生日
    steps: tuple[BodyPalaceStep, ...]
    branch: str                      # 身宮の地支
    stem: str                        # 五虎遁による天干
    name: str                        # 干支名 (例: 辛卯)


def compute_body_palace(
    year_stem: str, lunar_month: int, lunar_day: int
) -> BodyPalace:
    """身宮を計算する (時刻・性別は不要)。

    合計数 = 出生月 × 2 + 出生日 を、子宮から逆行に数える。各地支の
    重みは 子・午・卯・酉 = 3、その他 = 2。累計が合計数以上になった
    地支が身宮。天干は出生年干からの五虎遁で求める。
    """
    _validate_stem(year_stem)
    if not (1 <= lunar_month <= 12):
        raise ValueError(f"lunar_month は 1〜12: {lunar_month!r}")
    if not (1 <= lunar_day <= 30):
        raise ValueError(f"lunar_day は 1〜30: {lunar_day!r}")
    total = lunar_month * 2 + lunar_day
    steps: list[BodyPalaceStep] = []
    cumulative = 0
    index = 0  # 子から逆行
    while True:
        branch = BRANCHES[index % 12]
        weight = BODY_PALACE_WEIGHTS[branch]
        cumulative += weight
        steps.append(
            BodyPalaceStep(branch=branch, weight=weight, cumulative=cumulative)
        )
        if cumulative >= total:
            break
        index -= 1
    stem = palace_stem(year_stem, branch)
    return BodyPalace(
        total=total,
        steps=tuple(steps),
        branch=branch,
        stem=stem,
        name=stem + branch,
    )


# ---------------------------------------------------------------------------
# 寿宮 (確定済み。ただし「前」「後」の解釈は原典照合待ち)
# ---------------------------------------------------------------------------
# 本実装における「前」「後」の解釈 (原典照合待ち。確定規則として
# 提示しない): 「前」= 冲の次の支 (地支 index + 1)、「後」= 冲の
# 前の支 (地支 index - 1)。
LONGEVITY_DIRECTION_INTERPRETATION = (
    "「前」を冲の次の支 (+1)、「後」を冲の前の支 (-1) とする解釈で"
    "実装している。この方向の解釈は原典照合待ちであり、確定規則では"
    "ない"
)


@dataclass(frozen=True)
class LongevityPalace:
    """寿宮 (出生年支の冲の前後を年干の陰陽と性別で選んだ結果)。"""

    opposing_branch: str            # 出生年支の冲
    direction: str                   # "前" / "後"
    branch: str                      # 寿宮の地支
    stem: str                        # 五虎遁による天干
    name: str                        # 干支名
    interpretation_note: str         # 「前」「後」の解釈注記 (照合待ち)


def compute_longevity_palace(
    year_stem: str, year_branch: str, gender: str
) -> LongevityPalace:
    """寿宮を計算する (性別が必須)。

    規則: 陽年・男性 = 冲の前 / 陽年・女性 = 冲の後 /
    陰年・男性 = 冲の後 / 陰年・女性 = 冲の前。
    「前」「後」の方向の解釈は原典照合待ちであり、結果に注記を添える。
    """
    _validate_stem(year_stem)
    _validate_branch(year_branch)
    if gender not in GENDERS:
        raise ValueError(f"gender が必要です: {gender!r} (male / female)")
    branch_index = BRANCHES.index(year_branch)
    opposing = BRANCHES[(branch_index + 6) % 12]
    yang = STEM_YANG[STEMS.index(year_stem)]
    forward = yang == (gender == "male")
    direction = "前" if forward else "後"
    offset = 1 if forward else -1
    branch = BRANCHES[(branch_index + 6 + offset) % 12]
    stem = palace_stem(year_stem, branch)
    return LongevityPalace(
        opposing_branch=opposing,
        direction=direction,
        branch=branch,
        stem=stem,
        name=stem + branch,
        interpretation_note=LONGEVITY_DIRECTION_INTERPRETATION,
    )


# ---------------------------------------------------------------------------
# 流星 (胎星が与えられた場合のみ)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class FlowingStar:
    """流星 (胎星を 1 歳として年齢分、二十八宿を順方向に進めた星)。"""

    tai_star: str                    # 胎星の宿名
    age: int                         # 年齢 (1 歳 = 胎星)
    lodge: str                       # その年齢の流星の宿名
    full_name: str                   # 禽星の全名


def flowing_star_at_age(tai_star: str, age: int) -> FlowingStar:
    """年齢 age の流星を返す。胎星の最終決定は未確定のため、胎星は
    外部から与えられた場合にのみ使う (本関数が胎星を導出しない)。"""
    if tai_star not in LODGE_INDEX:
        raise ValueError(f"unknown tai_star (宿名): {tai_star!r}")
    if isinstance(age, bool) or not isinstance(age, int) or age < 1:
        raise ValueError(f"age は 1 以上の整数: {age!r}")
    lodge = LODGE_NAMES[(LODGE_INDEX[tai_star] + age - 1) % 28]
    return FlowingStar(
        tai_star=tai_star,
        age=age,
        lodge=lodge,
        full_name=lodge_full_name(lodge),
    )


# ---------------------------------------------------------------------------
# 主星・胎星の数え順の列挙 (下準備。最終決定は未確定)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CountingSequence:
    """旬頭の起点宿から旧暦の日数だけ二十八宿を順に数えた列挙。

    これは主星・胎星の最終決定に至る「下準備」であり、列挙そのもの
    が主星・胎星ではない (最終決定の中間規則は未確定)。
    """

    yuan: str                        # 三元 (上元・中元・下元)
    decade: str                      # 旬 (甲子・甲戌・…)
    start_lodge: str                 # 旬頭の起点宿
    start_full_name: str
    day_count: int                   # 数えた日数
    excluded_lodges: tuple[str, ...]  # 除外を適用した宿 (無ければ空)
    exclusion_applied: bool
    sequence: tuple[str, ...]        # 数えた宿名の列 (長さ = day_count)
    sequence_full: tuple[str, ...]   # 禽星の全名の列
    notes: tuple[str, ...]


def enumerate_counting(
    yuan: str,
    decade: str,
    day_count: int,
    gender: str | None = None,
    has_leap_month: bool = False,
) -> CountingSequence:
    """旬頭の起点宿から day_count 日分、二十八宿を順に数える。

    除外規則: 出生年に閏月が無い年 (has_leap_month = False) は、
    男性は牛金牛を、女性は女土蝠を数えない (除外された宿は数えの
    対象から外れ、日数を消費しない)。閏月がある年は男女とも除外
    しない。性別が未指定の場合は除外を適用できず、その旨を結果に
    明示する。
    """
    if yuan not in YUANS:
        raise ValueError(f"unknown yuan: {yuan!r} (上元 / 中元 / 下元)")
    if decade not in DECADES:
        raise ValueError(f"unknown decade: {decade!r}")
    _validate_gender(gender)
    if (
        isinstance(day_count, bool)
        or not isinstance(day_count, int)
        or not (1 <= day_count <= 30)
    ):
        raise ValueError(f"day_count は 1〜30 の整数: {day_count!r}")
    start = XUNTOU_START[decade][yuan]

    excluded: tuple[str, ...] = ()
    notes: list[str] = []
    if has_leap_month:
        notes.append(
            "出生年に閏月があるため、牛・女の除外は適用しない (男女とも)"
        )
    elif gender is None:
        notes.append(
            "性別が未指定のため、牛・女の除外規則を適用していない "
            "(除外の有無は性別と閏月の有無で決まる)"
        )
    else:
        excluded = (EXCLUDED_LODGE_BY_GENDER[gender],)
        notes.append(
            f"出生年に閏月が無いため、{lodge_full_name(excluded[0])} を"
            "数えない除外規則を適用した"
        )
    notes.append(
        "この列挙は主星・胎星の最終決定の下準備であり、列挙の末尾が"
        "そのまま主星・胎星になるわけではない (最終決定の中間規則は"
        "未確定)"
    )

    sequence: list[str] = []
    index = LODGE_INDEX[start]
    while len(sequence) < day_count:
        lodge = LODGE_NAMES[index % 28]
        index += 1
        if lodge in excluded:
            continue
        sequence.append(lodge)
    return CountingSequence(
        yuan=yuan,
        decade=decade,
        start_lodge=start,
        start_full_name=lodge_full_name(start),
        day_count=day_count,
        excluded_lodges=excluded,
        exclusion_applied=bool(excluded),
        sequence=tuple(sequence),
        sequence_full=tuple(lodge_full_name(name) for name in sequence),
        notes=tuple(notes),
    )


# ---------------------------------------------------------------------------
# 盤の生成
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class UnresolvedEntry:
    """未確定・不明・未実装の項目を理由付きで保持する型。"""

    item: str
    status: str                      # 未確定 / 不明 / 未実装
    reason: str


@dataclass(frozen=True)
class EnkinChart:
    """演禽命理の盤 (確定項目と未確定項目を分けて保持する)。"""

    year_stem: str
    year_branch: str
    year_pillar: str                 # 年柱の干支名
    decade: str                      # 年柱が属する旬
    lunar_month: int                 # 出生月 (旧暦)
    lunar_day: int                   # 出生日 (旧暦)
    gender: str | None
    hour_branch: str | None
    yuan: str | None                 # 三元 (明示された場合のみ)
    has_leap_month: bool             # 出生年に閏月があるか
    body_palace: BodyPalace          # 身宮 (確定)
    longevity_palace: LongevityPalace | None  # 寿宮 (性別がある場合)
    counting: CountingSequence | None  # 数え順の列挙 (三元がある場合)
    flowing_star: FlowingStar | None  # 流星 (胎星と年齢がある場合)
    unresolved: tuple[UnresolvedEntry, ...]
    notes: tuple[str, ...]


def _unresolved_reason(item: str) -> str:
    for entry in UNRESOLVED_ITEMS:
        if entry["item"] == item:
            return entry["reason"]
    raise KeyError(item)


def compute_enkin_chart(
    year_stem: str,
    year_branch: str,
    lunar_month: int,
    lunar_day: int,
    gender: str | None = None,
    hour_branch: str | None = None,
    yuan: str | None = None,
    has_leap_month: bool = False,
    tai_star: str | None = None,
    age: int | None = None,
    config: MeijutsuConfig | None = None,
) -> EnkinChart:
    """演禽命理の盤を生成する。

    入力は旧暦の出生月・出生日と年柱の干支を基本とする (暦変換は
    呼び出し側の責務であり、本モジュールは西暦日付を旧暦とみなす
    ような変換をしない)。

    - 身宮は常時計算する (時刻・性別は不要)。
    - 寿宮は性別がある場合に計算する。
    - 数え順の列挙は三元 (yuan) が明示された場合にのみ行う
      (三元の暦年割当ては未確定のため、年からは導出しない)。
    - 流星は胎星 (tai_star) と年齢 (age) の両方が外部から与えられた
      場合にのみ計算する (胎星の最終決定は未確定)。
    - 命宮・命星・身星・寿星・時星・年星・日星と、主星・胎星の
      最終値は、未確定として理由付きで保持する。出生時刻が不明な
      場合、時刻依存の項目は入力不足による「不明」とする
      (子時で代用しない)。
    """
    config = config or MeijutsuConfig()
    _validate_stem(year_stem)
    _validate_branch(year_branch)
    _validate_gender(gender)
    if hour_branch is not None:
        _validate_branch(hour_branch)
    if yuan is not None and yuan not in YUANS:
        raise ValueError(f"unknown yuan: {yuan!r} (上元 / 中元 / 下元)")
    if tai_star is not None and tai_star not in LODGE_INDEX:
        raise ValueError(f"unknown tai_star (宿名): {tai_star!r}")
    decade = decade_of_pillar(year_stem, year_branch)

    body = compute_body_palace(year_stem, lunar_month, lunar_day)

    longevity = None
    if gender is not None:
        longevity = compute_longevity_palace(year_stem, year_branch, gender)

    counting = None
    if yuan is not None:
        counting = enumerate_counting(
            yuan,
            decade,
            lunar_day,
            gender=gender,
            has_leap_month=has_leap_month,
        )

    flowing = None
    if tai_star is not None and age is not None:
        flowing = flowing_star_at_age(tai_star, age)

    unresolved: list[UnresolvedEntry] = []
    if yuan is None:
        unresolved.append(
            UnresolvedEntry(
                item="三元と数え順の列挙",
                status=STATUS_UNKNOWN,
                reason=(
                    "三元が入力で明示されていない。"
                    + _unresolved_reason("三元の暦年割当て")
                    + "。そのため旬頭の起点宿と数え順の列挙は行わない"
                ),
            )
        )
    unresolved.append(
        UnresolvedEntry(
            item="主星・胎星の最終決定",
            status=STATUS_UNRESOLVED,
            reason=_unresolved_reason("主星・胎星の最終決定"),
        )
    )
    if hour_branch is None:
        unresolved.append(
            UnresolvedEntry(
                item="命宮",
                status=STATUS_UNKNOWN,
                reason=(
                    "出生時刻が不明なため確定できない (子時で代用しない)。"
                    "加えて、"
                    + _unresolved_reason("命宮の配置")
                ),
            )
        )
    else:
        unresolved.append(
            UnresolvedEntry(
                item="命宮",
                status=STATUS_UNRESOLVED,
                reason=_unresolved_reason("命宮の配置"),
            )
        )
    unresolved.append(
        UnresolvedEntry(
            item="命星・身星・寿星",
            status=STATUS_UNRESOLVED,
            reason=_unresolved_reason("命星・身星・寿星"),
        )
    )
    if hour_branch is None:
        unresolved.append(
            UnresolvedEntry(
                item="時星",
                status=STATUS_UNKNOWN,
                reason=(
                    "出生時刻が不明なため確定できない (子時で代用しない)。"
                    "加えて、"
                    + _unresolved_reason("時星")
                ),
            )
        )
    else:
        unresolved.append(
            UnresolvedEntry(
                item="時星",
                status=STATUS_UNRESOLVED,
                reason=_unresolved_reason("時星"),
            )
        )
    unresolved.append(
        UnresolvedEntry(
            item="年星・日星",
            status=STATUS_UNIMPLEMENTED,
            reason=_unresolved_reason("年星・日星"),
        )
    )
    if gender is None:
        unresolved.append(
            UnresolvedEntry(
                item="寿宮",
                status=STATUS_UNKNOWN,
                reason="寿宮の選択には性別が必要であり、未指定のため計算しない",
            )
        )
    if tai_star is None:
        unresolved.append(
            UnresolvedEntry(
                item="流星",
                status=STATUS_UNRESOLVED,
                reason=(
                    "流星は胎星を起点とするが、胎星の最終決定が未確定の"
                    "ため、胎星が外部から与えられた場合にのみ計算する"
                ),
            )
        )
    elif age is None:
        unresolved.append(
            UnresolvedEntry(
                item="流星",
                status=STATUS_UNKNOWN,
                reason="流星の計算には年齢 (age) が必要であり、未指定のため計算しない",
            )
        )

    notes = [
        "対象は『演禽通纂』系の出生命理であり、占事式の『禽星易見』"
        "(翻禽・倒将) は混入させていない",
        f"三元の扱い: enkin_yuan_assignment = {config.enkin_yuan_assignment!r}"
        " (入力で明示された場合にのみ三元を使う)",
        "未確定事項の正本は constants.UNRESOLVED_ITEMS",
    ]
    if hour_branch is None:
        notes.append(
            "出生時刻が不明のため、時刻依存の項目は「不明」として保持した"
            " (子時での代用はしていない)"
        )
    return EnkinChart(
        year_stem=year_stem,
        year_branch=year_branch,
        year_pillar=year_stem + year_branch,
        decade=decade,
        lunar_month=lunar_month,
        lunar_day=lunar_day,
        gender=gender,
        hour_branch=hour_branch,
        yuan=yuan,
        has_leap_month=has_leap_month,
        body_palace=body,
        longevity_palace=longevity,
        counting=counting,
        flowing_star=flowing,
        unresolved=tuple(unresolved),
        notes=tuple(notes),
    )


def unresolved_items() -> tuple[dict[str, str], ...]:
    """演禽命理の未確定事項の一覧を返す (constants の正本)。"""
    return UNRESOLVED_ITEMS
