"""西洋占星術モジュール (Phase 14 / Phase 15 / Phase 16)。

天体位置は Swiss Ephemeris (pyswisseph) に委ねるアダプタ層
(ephemeris) と、占星術規則を担うコア層 (chart)、時間軸 (timeline)、
ディグニティ拡張 (dignities) を分離する。
Phase 16 で構造化レポート生成 (report) を追加した (遅延 import)。
pyswisseph が無い環境では EphemerisUnavailableError で明示エラーになる。
"""
from .chart import (
    AmbiguousLocalTimeError,
    Aspect,
    BodyDayRange,
    BodyPosition,
    NonexistentLocalTimeError,
    Pattern,
    WesternChart,
    WesternDayRange,
    build_noon_chart,
    build_western_chart,
    build_western_day_range,
    detect_aspects,
    detect_patterns,
    essential_dignities,
    local_to_utc,
    mutual_receptions,
    sign_of,
)
from .dignities import (
    DignityDetail,
    TriplicityRulers,
    dignity_detail,
    face_ruler,
    solar_relation,
    term_bounds,
    term_ruler,
    triplicity_rulers,
)
from .ephemeris import (
    EphemerisUnavailableError,
    HouseCalculationError,
    SwissEphemerisAdapter,
)
from .timeline import (
    AnnualProfection,
    CrossAspect,
    ProgressedChart,
    SolarArcChart,
    TransitChart,
    annual_profection,
    annual_profection_on,
    build_secondary_progression,
    build_solar_arc,
    build_solar_return_chart,
    build_transits,
    find_solar_return_time,
    fractional_age,
    positions_at,
)

__all__ = [
    "AmbiguousLocalTimeError",
    "AnnualProfection",
    "Aspect",
    "BodyDayRange",
    "BodyPosition",
    "CrossAspect",
    "DignityDetail",
    "EphemerisUnavailableError",
    "HouseCalculationError",
    "NonexistentLocalTimeError",
    "Pattern",
    "ProgressedChart",
    "SolarArcChart",
    "SwissEphemerisAdapter",
    "TransitChart",
    "TriplicityRulers",
    "WesternChart",
    "WesternDayRange",
    "annual_profection",
    "annual_profection_on",
    "build_noon_chart",
    "build_secondary_progression",
    "build_solar_arc",
    "build_solar_return_chart",
    "build_transits",
    "build_western_chart",
    "build_western_day_range",
    "detect_aspects",
    "detect_patterns",
    "dignity_detail",
    "essential_dignities",
    "face_ruler",
    "find_solar_return_time",
    "fractional_age",
    "local_to_utc",
    "mutual_receptions",
    "positions_at",
    "sign_of",
    "solar_relation",
    "term_bounds",
    "term_ruler",
    "triplicity_rulers",
    # Phase 16: 構造化レポート生成 (遅延 import)
    "build_western_report",
    "generate_western_report",
    "build_western_markdown_report",
    "build_western_time_unknown_report",
    "generate_western_time_unknown_report",
]


def __getattr__(name: str):
    # report は遅延 import する (python -m meijutsu_engine.western.report
    # 実行時にパッケージ初期化で report が sys.modules に入ると
    # RuntimeWarning が出るため、他命術の report と同じ作法で
    # eager に import しない)
    if name in (
        "build_western_report",
        "generate_western_report",
        "build_western_markdown_report",
        "build_western_time_unknown_report",
        "generate_western_time_unknown_report",
    ):
        from . import report as _report

        return getattr(_report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
