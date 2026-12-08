"""0学占い (Phase 39)。

0学占いは御射山宇彦氏が 1940 年に確立したと公式が説明する体系
である (E.L.I.S. 調査 #16)。本モジュールは計算規則 (事実としての
手順) のみを実装し、解釈文 (性格説明など) は収録しない。

確定済みとして実装する部分:
- 運命数 (公式手順): 生年月交叉数表の交叉数 + 出生日、61 以上
  なら 60 を引く (運命数は 1〜60、0 は正規値として使わない)
- 六王星 (運命数の範囲) / 陰陽 (西暦年の偶奇) / 12 支配星
- 0学星座 (出生年の十二支に対応する別軸の 12 分類)
- 12 運命期 (順序と季節の対応)

仮説として分離する部分:
- JDN 仮説: 交叉数表の全データは未取得のため、交叉数が与えられ
  ない場合は運命数 = (JDN - 10) mod 60 で算出し、根拠が仮説で
  あることを必ず明示する

推定として明示する部分:
- 年運の基準年: 公式の 2026 年版ガイドの掲載例から逆算した
  5 星分のみ年運を計算し、残り 7 星は判定不能とする

未確定として型で返す部分 (推測で埋めない):
- 月運・日運の基準データ、生まれの性の振り分け規則、0王星の
  成立条件、運命相性、大運、0学星座の年界

基本分類はグレゴリオ暦の生年月日のみで決まる。出生時刻は不要。
性別は入力として記録するだけで、支配星の計算には使わない。
"""
from __future__ import annotations

_CHART_NAMES = (
    "AnnualFortune",
    "STATUS_DETERMINED",
    "STATUS_ESTIMATED",
    "STATUS_HYPOTHESIS",
    "STATUS_OUT_OF_SCOPE",
    "STATUS_UNDETERMINED",
    "STATUS_UNRESOLVED",
    "UnresolvedEntry",
    "ZerogakuChart",
    "annual_fortune",
    "annual_fortune_for_chart",
    "birth_branch_of_year",
    "build_zerogaku_chart",
    "fate_number_from_cross",
    "fate_number_from_jdn",
    "reduce_fate_number",
    "unresolved_items",
)

__all__ = [*_CHART_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
