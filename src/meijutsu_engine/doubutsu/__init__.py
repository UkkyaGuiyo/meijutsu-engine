"""動物占い (Phase 38)。

動物占いは 1990 年代に成立した商業的な体系であり、四柱推命の
十二運星を動物キャラクターへ置き換えたものである (E.L.I.S. 調査
#15)。本モジュールは計算規則 (事実としての手順) のみを実装し、
解釈文 (性格説明など) は収録しない。60 分類の修飾語付き
キャラクター名称は、2018 年の東京地方裁判所判決で編集著作物と
認められた経緯があるため一切収録しない。

確定済みとして実装する部分:
- 60 分類コード (出生日の六十干支の通し番号)
- 基本動物 (日柱の十二運星に対応)
- 4 グループ / 3 グループ (個性心理學側)

推定規則 (高確度) として明示する部分:
- アニマルカラー (日干に対応)
- 10 自然要素グループ (60 分類コードの一の位に対応)

未確定として型で返す部分 (推測で埋めない):
- 5 アニマル・相性の詳細計算・運勢の計算式 (規則が確定して
  いないため実装しない)

基本分類はグレゴリオ暦の生年月日のみで決まる。出生時刻・性別は
不要。立春による年界変更は行わない。
"""
from __future__ import annotations

_CHART_NAMES = (
    "DoubutsuChart",
    "STATUS_DETERMINED",
    "STATUS_INFERRED",
    "STATUS_OUT_OF_SCOPE",
    "STATUS_UNRESOLVED",
    "UnresolvedEntry",
    "animal_colors",
    "build_doubutsu_chart",
    "twelve_stage_of",
    "unresolved_items",
)

__all__ = [*_CHART_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
