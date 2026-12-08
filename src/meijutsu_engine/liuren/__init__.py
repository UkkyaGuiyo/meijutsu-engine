"""大六壬 (盤計算エンジン) (Phase 33)。

三式 (太乙・六壬・奇門) は一つのモジュールに統合せず、六壬は独立
モジュールとして実装する。本実装は盤計算エンジン (月将・天地盤・
四課三伝・十二天将) までとし、出生盤にも共通する部分を扱う。

位置づけ: 六壬の推命は専用文献 (『大六壬尋源』巻四「推命秘旨」
1810 年、『六壬論命秘要』、『六壬銀河棹』「身命門」) が実在するが、
古典の編者自身が稀少性を認める専門体系である。推命レイヤー
(二十四格・二十六局・命宮の起法など) は資料間の差が大きく今回の
仕様では確定できないため未実装として分離し、通常の占事の課体判定を
無条件に命理へ転用しない。

欠けた情報を推測で埋めない:
- 出生時刻が不明な場合、天地盤は成立しない (LiurenTimeUnknownError)。
  12 時支の候補盤は enumerate_liuren_candidates で「候補分析」として
  分離し、標準方式と混同しない。正午での代用はしない。
- 涉害法は克の深さの完全な計算規則が未確定のため、孟→仲→季の
  簡易規則で実装し、結果に simplified を明記する。
- 伏吟・返吟で四課に克が無い場合、中伝・末伝は確定範囲外として
  未確定 (partial) にする。
- 貴人の『星歴考原』系定法と、昼夜の日出・日没方式は、プロファイル
  名だけ登録し未実装として明示的に拒否する (設定側で検証)。
"""
from __future__ import annotations

_CHART_NAMES = (
    "GeneralsPlacement",
    "Lesson",
    "LiurenChart",
    "LiurenTimeUnknownError",
    "Transmissions",
    "build_lessons",
    "build_liuren_chart",
    "build_liuren_plate",
    "derive_transmissions",
    "heaven_plate",
    "place_generals",
    "enumerate_liuren_candidates",
)
_CALENDAR_NAMES = (
    "YuejiangInfo",
    "current_zhongqi",
    "yuejiang_for_datetime",
)

__all__ = [*_CHART_NAMES, *_CALENDAR_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    if name in _CALENDAR_NAMES:
        from . import calendar

        return getattr(calendar, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
