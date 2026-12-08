"""天星術の計算 (Phase 40)。

天星術は星ひとみ氏の体系であり、六星占術 (細木数子氏) とは
別体系である。本モジュールは計算規則 (事実としての手順)
のみを実装する。解釈文 (性格説明など) は収録しない
(E.L.I.S. 調査 #17)。

確定済みとして実装する計算:
- 天星ナンバー (公式手順): 運命数 + 出生日、61 以上なら
  60 を引く (結果は 1〜60。運命数 0 も中間値として有効)
- 12 天星: 天星ナンバーから決まる固定の対応表
- 3 グループ: 月・地球・太陽

早見表の扱い (重要):
- 運命数の早見表 (生年 x 生月) そのものは本実装では保持
  しない
- 運命数が与えられた場合は公式手順を正本として使う
- 運命数が与えられない場合は簡略式 (推論) で算出し、結果の
  根拠が「推論」であることを必ず明示する (確定として提示
  しない)。簡略式: 天星ナンバー = ((1944 年 1 月 1 日から
  出生日までの経過日数) mod 60) + 1

入力について:
- グレゴリオ暦の生年月日のみで決まる。出生時刻・出生地は
  不要であり、要求しない
- 立春による年界補正はしない (早見表は西暦年・月をそのまま
  使う)

未確定として型で返す部分 (推測で埋めない):
- 天星リズム (12 運気) の計算規則。12 天星タイプから運気を
  導出しない
- 地星・人星という分類 (根拠がないため扱わない)

出典仕様: notes/elis_research_17_tenseijutsu.md (E.L.I.S. 調査 #17)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .constants import (
    NUMBER_BASIS_LOOKUP_TABLE,
    NUMBER_BASIS_SIMPLIFIED_FORMULA,
    NUMBER_METHOD_LOOKUP_TABLE,
    NUMBER_METHOD_SIMPLIFIED_FORMULA,
    SIMPLIFIED_EPOCH_DAY,
    SIMPLIFIED_EPOCH_MONTH,
    SIMPLIFIED_EPOCH_YEAR,
    UNRESOLVED_ITEMS,
    group_of_type,
    star_type_of_number,
)

STATUS_DETERMINED = "確定"
STATUS_INFERRED = "推論"
STATUS_UNRESOLVED = "未確定"
STATUS_OUT_OF_SCOPE = "対象外"

SIMPLIFIED_EPOCH = date(
    SIMPLIFIED_EPOCH_YEAR, SIMPLIFIED_EPOCH_MONTH, SIMPLIFIED_EPOCH_DAY
)


# ---------------------------------------------------------------------------
# 天星ナンバー
# ---------------------------------------------------------------------------
def tensei_number_from_fate_number(fate_number: int, day_of_month: int) -> int:
    """公式手順で天星ナンバーを出す (正本)。

    運命数は生年 x 生月の早見表から引いた値 (0〜59。呼び出し側が
    与える)。天星ナンバー = 運命数 + 出生日、61 以上なら 60 を
    引く。結果は 1〜60。
    """
    if not isinstance(fate_number, int) or isinstance(fate_number, bool):
        raise ValueError(f"fate_number は整数です: {fate_number!r}")
    if not 0 <= fate_number <= 59:
        raise ValueError(f"fate_number は 0〜59 です: {fate_number!r}")
    if not 1 <= day_of_month <= 31:
        raise ValueError(f"day_of_month は 1〜31 です: {day_of_month!r}")
    n = fate_number + day_of_month
    if n >= 61:
        n -= 60
    return n


def tensei_number_from_date(birth_date: date) -> int:
    """簡略式 (推論) で天星ナンバーを出す。

    天星ナンバー = ((1944 年 1 月 1 日から出生日までの経過日数)
    mod 60) + 1。公開された早見表の値から導かれた推論式であり、
    式自体が公式に公開された規則かどうかは未確認である。
    """
    if not isinstance(birth_date, date):
        raise ValueError(f"birth_date は date です: {birth_date!r}")
    return ((birth_date - SIMPLIFIED_EPOCH).days % 60) + 1


# ---------------------------------------------------------------------------
# 盤
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class UnresolvedEntry:
    """未確定・対象外の項目を理由付きで保持する型。"""

    item: str
    status: str                      # 未確定 / 推論 / 対象外
    reason: str


def unresolved_items() -> tuple[UnresolvedEntry, ...]:
    """天星術の未確定・対象外項目の一覧を返す。"""
    return tuple(
        UnresolvedEntry(item=e["item"], status=e["status"], reason=e["reason"])
        for e in UNRESOLVED_ITEMS
    )


@dataclass(frozen=True)
class TenseiChart:
    """天星術の基本分類 (天星ナンバー・12 天星タイプ・グループ)。

    生年月日のみで決まる。出生時刻・出生地は使っていない。
    number_basis には天星ナンバーの根拠 (早見表方式か簡略式か)
    を必ず保持する。簡略式を使った場合、fate_number は早見表の
    値ではないため None のまま保持する (推測で埋めない)。
    """

    birth_date: date
    fate_number: int | None          # 運命数 (与えられた場合のみ)
    tensei_number: int               # 天星ナンバー (1〜60)
    number_method: str               # lookup_table / simplified_formula
    number_basis: str                # 根拠区分 (公式手順 / 簡略式=推論)
    star_type: str                   # 12 天星タイプ
    group: str                       # 月グループ / 地球グループ / 太陽グループ


def build_tensei_chart(
    birth_date: date,
    fate_number: int | None = None,
) -> TenseiChart:
    """グレゴリオ暦の生年月日から天星術の基本分類を作る。

    fate_number (生年 x 生月の運命数早見表の値) が与えられれば
    公式手順を正本として使い、与えられなければ簡略式 (推論)
    で算出して根拠が推論であることを結果に明示する。
    """
    if not isinstance(birth_date, date):
        raise ValueError(f"birth_date は date です: {birth_date!r}")
    if fate_number is not None:
        number = tensei_number_from_fate_number(fate_number, birth_date.day)
        method = NUMBER_METHOD_LOOKUP_TABLE
        basis = NUMBER_BASIS_LOOKUP_TABLE
    else:
        number = tensei_number_from_date(birth_date)
        method = NUMBER_METHOD_SIMPLIFIED_FORMULA
        basis = NUMBER_BASIS_SIMPLIFIED_FORMULA
    star_type = star_type_of_number(number)
    return TenseiChart(
        birth_date=birth_date,
        fate_number=fate_number,
        tensei_number=number,
        number_method=method,
        number_basis=basis,
        star_type=star_type,
        group=group_of_type(star_type),
    )


__all__ = [
    "STATUS_DETERMINED",
    "STATUS_INFERRED",
    "STATUS_OUT_OF_SCOPE",
    "STATUS_UNRESOLVED",
    "SIMPLIFIED_EPOCH",
    "TenseiChart",
    "UnresolvedEntry",
    "build_tensei_chart",
    "tensei_number_from_date",
    "tensei_number_from_fate_number",
    "unresolved_items",
]
