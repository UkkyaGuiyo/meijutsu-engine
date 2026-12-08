"""星平会海 (Phase 29) の統合レイヤー。

『星平会海』(全 10 巻・著者不詳、明代の編纂物) は七政四余と子平法を
収録した集成書であり、両者の判断を統合する単一の優先順位は古典に
存在しない。本モジュールは七政四余 (shichisei) と四柱推命 (shichu)
を再利用しつつ、星平会海独自の規則 (安命法・天盤通加・地盤通関・
人盤虚実・暗蔵) を独立した統合レイヤーとして実装する。星盤と
子平盤の結果は合算・スコア化せず並列に保持し、一致・不一致だけを
機械検出する。身宮・量天尺・十干変曜の対応表など、古典から確定
できない項目は未確定・未転記のまま保持する (推測で埋めない)。
"""
from __future__ import annotations

__all__ = [
    "AnzouSelection",
    "CrossCheck",
    "JinbanResult",
    "SeiheiChart",
    "SeiheiChartInput",
    "TenpanBodyPlacement",
    "TenpanOverlap",
    "TenpanResult",
    "TsukanResult",
    "build_seihei_report",
    "compute_seihei_chart",
    "select_anzou_stem",
    "tenpan_heaven_branch",
    "tsukan_target",
    "xingping_life_palace",
]


def __getattr__(name: str):
    if name in (
        "AnzouSelection",
        "CrossCheck",
        "JinbanResult",
        "SeiheiChart",
        "SeiheiChartInput",
        "TenpanBodyPlacement",
        "TenpanOverlap",
        "TenpanResult",
        "TsukanResult",
        "compute_seihei_chart",
        "select_anzou_stem",
        "xingping_life_palace",
    ):
        from . import chart

        return getattr(chart, name)
    if name in ("tenpan_heaven_branch", "tsukan_target"):
        from . import constants

        return getattr(constants, name)
    if name == "build_seihei_report":
        from .report import build_seihei_report

        return build_seihei_report
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
