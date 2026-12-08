"""七政四余 (清代後期の時憲書方式) の計算コアと判断規則。

七政・四余の黄経、十二宮 (中気分宮)、二十八宿の入宿度、命宮・身宮・
命度までを計算し (Phase 27)、宮主・度主・命主・身主・入垣・升殿・
廟旺・五行関係・星同士の関係抽出の判断規則を適用する (Phase 28)。
吉凶の総合判断と占断 prose は生成しない。
"""
from __future__ import annotations

__all__ = [
    "BodyRelation",
    "BodyRangeRulerFacts",
    "BodyRulerFacts",
    "ElementRelations",
    "ElementRelationEntry",
    "PalaceStrengthResult",
    "RulerResult",
    "ShichiseiAnalysis",
    "ShichiseiBody",
    "ShichiseiBodyRange",
    "ShichiseiChart",
    "ShichiseiChartInput",
    "analyze_shichisei_chart",
    "build_shichisei_report",
    "compute_shichisei_chart",
    "element_relation",
]


def __getattr__(name: str):
    if name in ("ShichiseiBody", "ShichiseiBodyRange", "ShichiseiChart",
                "ShichiseiChartInput", "compute_shichisei_chart"):
        from . import chart

        return getattr(chart, name)
    if name in (
        "BodyRelation",
        "BodyRangeRulerFacts",
        "BodyRulerFacts",
        "ElementRelations",
        "ElementRelationEntry",
        "PalaceStrengthResult",
        "RulerResult",
        "ShichiseiAnalysis",
        "analyze_shichisei_chart",
        "element_relation",
    ):
        from . import analysis

        return getattr(analysis, name)
    if name == "build_shichisei_report":
        from .report import build_shichisei_report

        return build_shichisei_report
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
