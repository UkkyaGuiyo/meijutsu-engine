"""宿曜の関係判定 (Phase 20・sukuyo/relations.py)。

三九の秘法・六害宿・七曜の吉凶日・凌犯期間の判定を担う。
いずれも「分類・該当の機械判定」までで、吉凶の意味付けや解釈文は
返さない (計算と解釈の分離)。

典拠上の位置づけ:
- 三九の秘法と六害宿の構造は宿曜道の伝統的な枠組み。
- 三九の距離区分 (近/中/遠) は現代の鑑定方式であり、原典の確定規則
  ではない (E.L.I.S. 調査 #06)。方式 A (環状の最短距離) を初期値とし、
  方式 B (順方向) を設定 sukuyo_distance_method で切り替える。
- 凌犯期間の対応表は『宿曜経』原典では確認できていない現代方式である
  (同調査の明示)。結果には必ずその旨の注記を付ける。
- 六害宿は位置の列挙までとし、古典的な「七曜が犯す」判定は、成立に
  必要な角度条件が未確定のため実装しない (残件)。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..config import MeijutsuConfig
from .chart import day_mansion
from .constants import (
    KANRO_NICHI,
    KONGOU_NICHI,
    MANSIONS,
    RASETSU_NICHI,
    ROKUHAI_OFFSETS,
    RYOHAN_TABLE,
    SANKU_CYCLE,
    SANKU_GROUPS,
    SANKU_SPECIAL,
)
from .lunisolar import LunarDate, LunisolarCalendar, default_calendar

# ---------------------------------------------------------------------------
# 三九の秘法
# ---------------------------------------------------------------------------


def sanku_distance(honmyo: int, target: int) -> int:
    """本命宿から対象宿までの順方向距離 d (0..26、包含カウントの距離)。"""
    return (target - honmyo) % 27


def sanku_category(distance: int) -> str:
    """距離 d から三九の分類 (命・業・胎・栄・衰・安・危・成・壊・友・親) を返す。"""
    if distance in SANKU_SPECIAL:
        return SANKU_SPECIAL[distance]
    return SANKU_CYCLE[(distance - 1) % 9]


def sanku_classify(honmyo: int, target: int) -> str:
    """本命宿から見た対象宿の三九分類を返す。"""
    return sanku_category(sanku_distance(honmyo, target))


def distance_band(distance: int, method: str) -> str | None:
    """距離区分 (近/中/遠) を返す。命・業・胎 (d=0・9・18) は区分なし (None)。

    距離区分は現代の鑑定方式であり、原典の確定規則ではない。
    - 方式 A (環状の最短距離): s = min(d, 27-d) として 近=1〜4 / 中=5〜8 /
      遠=10〜13 (s=9 になるのは d=9・18 のみで、それらは区分なし)
    - 方式 B (順方向): 近=1〜8 / 中=10〜17 / 遠=19〜26
    """
    if distance in SANKU_SPECIAL:
        return None
    if method == "A":
        s = min(distance, 27 - distance)
        if 1 <= s <= 4:
            return "近"
        if 5 <= s <= 8:
            return "中"
        return "遠"
    if method == "B":
        if 1 <= distance <= 8:
            return "近"
        if 10 <= distance <= 17:
            return "中"
        return "遠"
    raise ValueError(f"unknown distance method: {method}")


@dataclass(frozen=True)
class Compatibility:
    """二つの本命宿の相性 (三九の秘法による分類とグループ化)。"""

    honmyo_a: int
    honmyo_b: int
    category_a_to_b: str     # A から見た B の分類
    category_b_to_a: str     # B から見た A の分類
    group: str               # 6 関係 (命/業胎/栄親/友衰/安壊/危成) のいずれか
    distance_a_to_b: int
    distance_b_to_a: int
    band_a_to_b: str | None  # 距離区分 (現代の鑑定方式)
    band_b_to_a: str | None
    distance_method: str


def compatibility(
    honmyo_a: int,
    honmyo_b: int,
    config: MeijutsuConfig | None = None,
) -> Compatibility:
    """本命宿同士の相性を返す。両方向の分類と 6 関係へのグループ化を含む。"""
    cfg = config or MeijutsuConfig()
    d_ab = sanku_distance(honmyo_a, honmyo_b)
    d_ba = sanku_distance(honmyo_b, honmyo_a)
    cat_ab = sanku_category(d_ab)
    cat_ba = sanku_category(d_ba)
    group = SANKU_GROUPS[frozenset((cat_ab, cat_ba))]
    method = cfg.sukuyo_distance_method
    return Compatibility(
        honmyo_a=honmyo_a,
        honmyo_b=honmyo_b,
        category_a_to_b=cat_ab,
        category_b_to_a=cat_ba,
        group=group,
        distance_a_to_b=d_ab,
        distance_b_to_a=d_ba,
        band_a_to_b=distance_band(d_ab, method),
        band_b_to_a=distance_band(d_ba, method),
        distance_method=method,
    )


# ---------------------------------------------------------------------------
# 六害宿 (六宮宿)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RokuhaiPosition:
    name: str          # 命宿・意宿・事宿・克宿・聚宿・同宿
    offset: int        # 本命宿からのオフセット
    mansion_index: int
    mansion: str


def rokuhai_positions(honmyo: int) -> tuple[RokuhaiPosition, ...]:
    """本命宿に対する六害宿の 6 位置を返す。

    古典的な「七曜が犯す」判定は角度条件が未確定のため行わない
    (位置の列挙まで。README の残件を参照)。
    """
    return tuple(
        RokuhaiPosition(
            name=name,
            offset=offset,
            mansion_index=(honmyo + offset) % 27,
            mansion=MANSIONS[(honmyo + offset) % 27],
        )
        for offset, name in ROKUHAI_OFFSETS
    )


def rokuhai_hit(honmyo: int, target: int) -> RokuhaiPosition | None:
    """対象宿が六害宿のいずれかと重なれば、その位置を返す。"""
    for pos in rokuhai_positions(honmyo):
        if pos.mansion_index == target:
            return pos
    return None


# ---------------------------------------------------------------------------
# 七曜の吉凶日
# ---------------------------------------------------------------------------

_DAY_TYPE_TABLES = (
    ("甘露日", KANRO_NICHI),
    ("金剛峯日", KONGOU_NICHI),
    ("羅刹日", RASETSU_NICHI),
)


def day_types(weekday: int, mansion_index: int) -> tuple[str, ...]:
    """曜日 (date.weekday(): 月曜=0) と日宿から、該当する七曜の吉凶日を返す。

    甘露日・金剛峯日・羅刹日のうち、組み合わせ表に一致するものを全て
    返す (該当なしの場合は空タプル)。
    """
    if not 0 <= weekday <= 6:
        raise ValueError(f"weekday out of range: {weekday}")
    return tuple(
        name for name, table in _DAY_TYPE_TABLES if table.get(weekday) == mansion_index
    )


def day_types_for_date(
    target_date: date,
    config: MeijutsuConfig | None = None,
    calendar: LunisolarCalendar | None = None,
) -> tuple[str, ...]:
    """対象日について、その日の曜日と日宿から七曜の吉凶日を判定する。"""
    result = day_mansion(target_date, config, calendar)
    return day_types(target_date.weekday(), result.mansion_index)


# ---------------------------------------------------------------------------
# 凌犯期間 (現代方式)
# ---------------------------------------------------------------------------

RYOHAN_PROVENANCE_NOTE = (
    "凌犯期間の対応表は『宿曜経』原典では確認できていない現代方式である"
    " (原典の規則として扱わない)"
)


def ryohan_period(
    lunar_month: int,
    month_first_weekday: int,
    is_leap: bool = False,
) -> tuple[int, int] | None:
    """(旧暦月, 朔日の曜日) から凌犯期間 (開始日, 終了日) を引く。

    表に無い組み合わせは期間なし (None)。閏月への適用は方式が未確定の
    ため行わない (is_leap=True の場合は常に None を返し、呼び出し側で
    その旨を明示すること)。
    """
    if is_leap:
        return None
    return RYOHAN_TABLE.get((lunar_month, month_first_weekday))


@dataclass(frozen=True)
class RyohanCheck:
    """対象日についての凌犯判定 (現代方式)。"""

    target_date: date
    lunar: LunarDate
    month_first_weekday: int          # その月の朔日の曜日 (weekday())
    period: tuple[int, int] | None    # 凌犯期間 (旧暦日)。無ければ None
    in_period: bool                   # 対象日が凌犯期間内か
    day_mansion_index: int            # 対象日の日宿
    day_mansion: str
    rokuhai: RokuhaiPosition | None   # 日宿が本命宿の六害宿と重なる場合の位置
    is_caution_day: bool              # 期間内 かつ 六害宿と重なる (現代運用の注意日)
    notes: tuple[str, ...] = ()


def check_ryohan(
    target_date: date,
    honmyo: int,
    config: MeijutsuConfig | None = None,
    calendar: LunisolarCalendar | None = None,
) -> RyohanCheck:
    """対象日が凌犯期間内か、日宿が本命宿の六害宿と重なるかを判定する。

    凌犯期間は現代方式の対応表による (RYOHAN_PROVENANCE_NOTE)。
    「注意日」は現代運用の組み合わせ (期間内 かつ 六害宿との重なり)
    であり、古典的な六害判定 (七曜が犯す) とは別物である。
    """
    cfg = config or MeijutsuConfig()
    cal = calendar or default_calendar(cfg)
    lunar = cal.gregorian_to_lunar(target_date)
    first_weekday = lunar.month_start.weekday()
    period = ryohan_period(lunar.month, first_weekday, lunar.is_leap)
    in_period = period is not None and period[0] <= lunar.day <= period[1]
    mansion = day_mansion(target_date, cfg, cal)
    hit = rokuhai_hit(honmyo, mansion.mansion_index)
    notes: list[str] = [RYOHAN_PROVENANCE_NOTE]
    if lunar.is_leap:
        notes.append("閏月への凌犯期間の適用は方式が未確定のため、期間なしとする")
    if period is None and not lunar.is_leap:
        notes.append("この (月, 朔日の曜日) の組み合わせに凌犯期間は設定されていない")
    return RyohanCheck(
        target_date=target_date,
        lunar=lunar,
        month_first_weekday=first_weekday,
        period=period,
        in_period=in_period,
        day_mansion_index=mansion.mansion_index,
        day_mansion=mansion.mansion,
        rokuhai=hit,
        is_caution_day=bool(in_period and hit is not None),
        notes=tuple(notes),
    )
