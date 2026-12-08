"""太乙神数 (太乙人道命法) (Phase 34 ― 枠組みのみ)。

三式 (太乙・六壬・奇門) は一つのモジュールに統合せず、太乙は独立
モジュールとして実装する。人道命法は『古今図書集成』術数部汇考
697・698 巻に収録された専用の出生命理体系であり、古典的根拠を
持つ (E.L.I.S. 調査 #12)。

本フェーズは「枠組み」のみである。同調査で、人道命法の数値計算に
必要な正本データが未確定であることが判明したため:

- 祖数・歳実数・節数の正本テーブルは未入手 (回収した数値例には
  剰余計算と一致しないものがあり、原本照合が必要)
- 七十二局表は版の確定と原本照合が必要
- 命宮・身宮の確定位置は、手順要約だけでは一意のアルゴリズムに
  落とせない

確定できる部分 (十六神の配置表・太乙九宮・十二宮名・命宮の進行
方向・人道命法の剰余計算の算術) だけを実装し、盤の生成 API は
不足している正本データを理由として列挙した未確定 (UNRESOLVED) の
結果を返す。数値をでっち上げない。

通常の太乙四計 (360 周期) と人道命法 (720 周期) は別体系として
型を分け、混用しない。太乙九宮は奇門の洛書九宮とは配列が異なり、
混用しない。
"""
from __future__ import annotations

_CHART_NAMES = (
    "FourCountsChart",
    "RenDaoInput",
    "RenDaoNumbers",
    "STATUS_DETERMINED",
    "STATUS_UNRESOLVED",
    "TaiyiChart",
    "compute_four_counts_chart",
    "compute_rendao_numbers",
    "compute_taiyi_chart",
    "life_palace_direction",
    "unresolved_items",
)

__all__ = [*_CHART_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
