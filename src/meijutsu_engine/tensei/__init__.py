"""天星術 (Phase 40)。

天星術は星ひとみ氏の体系であり、六星占術 (細木数子氏) とは
別体系である (E.L.I.S. 調査 #17)。本モジュールは計算規則
(事実としての手順) のみを実装し、解釈文 (性格説明など) は
収録しない。

確定済みとして実装する部分:
- 天星ナンバー (公式手順): 生年 x 生月の早見表の運命数
  (0〜59) + 出生日、61 以上なら 60 を引く (結果は 1〜60)
- 12 天星 (天星ナンバーから決まる固定の対応表)
- 3 グループ (月・地球・太陽)

推論として分離する部分:
- 簡略式: 運命数が与えられない場合は、天星ナンバー =
  ((1944 年 1 月 1 日からの経過日数) mod 60) + 1 という
  60 日周期の式で算出し、根拠が推論であることを必ず明示
  する (式自体が公式に公開された規則かどうかは未確認)

未確定として型で返す部分 (推測で埋めない):
- 天星リズム (12 運気) の計算規則 (並び順・個人ごとの
  起点・計算式が未確認。12 天星タイプから運気を導出しない)
- 地星・人星という分類 (根拠がないため扱わない)

基本分類はグレゴリオ暦の生年月日のみで決まる。出生時刻・
出生地は不要。立春による年界補正はしない。
"""
from __future__ import annotations

_CHART_NAMES = (
    "STATUS_DETERMINED",
    "STATUS_INFERRED",
    "STATUS_OUT_OF_SCOPE",
    "STATUS_UNRESOLVED",
    "TenseiChart",
    "UnresolvedEntry",
    "build_tensei_chart",
    "tensei_number_from_date",
    "tensei_number_from_fate_number",
    "unresolved_items",
)

__all__ = [*_CHART_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
