"""六星占術 (Phase 37)。

六星占術は細木数子氏が体系化した近現代の占術であり、古典中国占術
そのものではない (E.L.I.S. 調査 #14)。本モジュールは計算規則
(事実としての手順) のみを実装し、解釈文 (星人の性格説明・運勢の
解説文・開運アドバイス) は収録しない。

確定済みとして実装する部分:
- 星数 (2 方式: 出生日の六十干支番号 / 運命数を入力とする方式)
- 星人 (星数の 10 ずつの 6 グループ) と空亡
- 極性 (プラス/マイナス。出生年の十二支の陰陽)
- 霊合星人 (出生年支が「停止」の支に一致する場合。サブ星人を返す)
- 年運 (12 周期。空亡と極性と対象年の十二支から決める)

未確定として型で返す部分 (推測で埋めない):
- 月運・日運・宿命大殺界 (規則が確定していないため実装しない)

基本判定は生年月日のみで決まる。出生時刻・出生地・性別は不要。
"""
from __future__ import annotations

_CHART_NAMES = (
    "AnnualFortune",
    "BranchFortune",
    "RokuseiChart",
    "STATUS_DETERMINED",
    "STATUS_OUT_OF_SCOPE",
    "STATUS_UNRESOLVED",
    "UnresolvedEntry",
    "annual_fortune",
    "annual_fortune_table",
    "birth_year_branch",
    "build_rokusei_chart",
    "polarity_of_branch",
    "star_number_by_day",
    "star_number_by_fate_number",
    "target_year_branch",
    "unresolved_items",
    "void_branches_of",
)

__all__ = [*_CHART_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
