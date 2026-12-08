"""河洛命理 (河洛理数) (Phase 30・31)。

『河洛理数』(伝・陳摶撰／邵雍述と表示されるが、宋代成立は文献学的に
確定しておらず、現存する早い版本は 1632 年序刊) に基づく原典系
プロファイルを実装する。四柱は四柱推命モジュール (shichu) を再利用し、
四柱 8 字を数に変換して (天干は洛書の数、地支は河図のペア) 天数・地数を
立て、還元と五数寄宮を経て先天卦を作り、元堂と後天卦を導く (Phase 30)。
Phase 31 では河洛式の大運 (時間軸) と構造化レポートを追加した。
大運の配列順は 1988 年の実務書系の説明に基づく実装であり、原典の
全例との照合は未了である。巻 7 の四柱推命式の大運 (三日一歳法) は
別系統であり混ぜない。

欠けた情報を推測で埋めない:
- 出生時刻が不明な場合、先天卦・元堂・後天卦は判定不能とし、三柱分の
  部分集計と時刻に依存しない判断材料 (五命・元気・化工) だけを返す。
- 性別が不明な場合は先天卦を候補として併記する。
- 純乾・純坤の元堂と三至尊卦の後天卦変換は、規則の対応が未確定のため
  判定不能として保持する (大運も連動して判定不能とする)。
- 卦辞・爻辞の本文は収録しない (六十四卦の名称と番号の対応まで)。
"""
from __future__ import annotations

_CHART_NAMES = (
    "BranchNumberEntry",
    "ElementRelationRecord",
    "FiveLifeResult",
    "GendoResult",
    "GenkiResult",
    "Hexagram",
    "KakoResult",
    "KarakuChart",
    "KarakuChartInput",
    "KoutenResult",
    "NumberBreakdown",
    "ReductionResult",
    "StemNumberEntry",
    "TrigramResolution",
    "compute_breakdown",
    "compute_karaku_chart",
    "derive_kouten",
    "enumerate_karaku_candidates",
    "find_gendo",
    "five_life",
    "gendo_sequence",
    "hexagram_from_lines",
    "kako_for_datetime",
    "line_name",
    "make_hexagram",
    "reduce_number",
    "resolve_trigram",
    "sangen_for_year",
)

_TIMELINE_NAMES = (
    "AGE_SYSTEM_KAZOE",
    "TIMELINE_BASIS_NOTE",
    "YANG_LINE_YEARS",
    "YIN_LINE_YEARS",
    "DaiunPeriod",
    "KarakuTimeline",
    "build_karaku_timeline",
    "line_order_from",
)

# report は遅延 import する (python -m meijutsu_engine.karaku.report
# 実行時にパッケージ初期化で report が sys.modules に入ると
# runpy の警告が出るため、他モジュールと同じ作法にする)
_REPORT_NAMES = (
    "build_karaku_markdown_report",
    "build_karaku_report",
    "generate_karaku_report",
)

__all__ = [*_CHART_NAMES, *_TIMELINE_NAMES, *_REPORT_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    if name in _TIMELINE_NAMES:
        from . import timeline

        return getattr(timeline, name)
    if name in _REPORT_NAMES:
        from . import report

        return getattr(report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
