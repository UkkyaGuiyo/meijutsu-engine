"""九星気学モジュール (Phase 22・23・24)。

本命星・月命星・日命星・時命星と、年盤・月盤・日盤・時盤の生成までを
担う計算コア (Phase 22) と、傾斜宮・方位の吉凶判定 (Phase 23)、
構造化レポート (report、Phase 24)。
基準プロファイルは園田真次郎『干支九星閏解説』(1930)・
『改正方位明鑑』(1934) (E.L.I.S. 調査 #07)。

構成:
- constants: 九星・九宮の基礎データ、飛泊順路、三元と置閏の定数
- calendar: 冬至・夏至から甲子切り替え日を求め、日盤の中宮星を
  陽遁・陰遁・置閏の状態遷移として解決する
- chart: 飛泊盤の生成、本命星・月命星の算出、時盤、出生盤の組み立て
- keisha: 傾斜宮 (同星時の特例は 3 プロファイルを分離)
- directions: 方位の吉凶判定 (五黄殺・暗剣殺・破・本命殺・本命的殺・
  月命殺・定位対冲・五行関係・最大吉方/小吉方・同会吉方)
- report: 構造化レポート (Markdown)。計算結果・分類・判定の転記
  のみで、占断の文章は生成しない

計算と解釈は分離する。

入力欠落の原則: 欠落を推測で埋めない。出生時刻が不明で立春・節入り
当日に当たる場合は候補を併記し、時命星は判定不能として返す。
"""
from .calendar import (
    DayResolution,
    SwitchPoint,
    nearest_jiazi_switch,
    resolve_day,
    solstice_instant,
    switch_points_around,
)
from .chart import (
    DayChart,
    HourChart,
    KyuseiChart,
    StarResult,
    build_day_chart,
    build_hour_chart,
    build_kyusei_chart,
    flying_chart,
    month_index_of,
    month_star,
    solar_year_of,
    star_palace,
    year_star,
)
from .constants import (
    BRANCH_PALACES,
    DUN_YANG,
    DUN_YIN,
    FLYING_ORDER,
    OPPOSITE_PALACE,
    PALACES,
    STARS,
    STAR_NAMES,
    PalaceInfo,
    StarInfo,
)
from .directions import (
    BREAK_NAMES,
    RELATION_EVALUATION,
    BreakResult,
    DirectionAnalysis,
    DoukaiResult,
    KippouResult,
    analyze_directions,
    break_for_branch,
    check_doukai,
    detect_position_oppositions,
    direction_relations,
    element_relation,
    favorable_directions,
    favorable_stars,
    opposing_branch_index,
)
from .keisha import (
    KeishaResult,
    inclination_for_chart,
    inclination_palace,
)

__all__ = [
    "BRANCH_PALACES",
    "BREAK_NAMES",
    "DUN_YANG",
    "DUN_YIN",
    "FLYING_ORDER",
    "OPPOSITE_PALACE",
    "PALACES",
    "RELATION_EVALUATION",
    "STARS",
    "STAR_NAMES",
    "BreakResult",
    "DayChart",
    "DayResolution",
    "DirectionAnalysis",
    "DoukaiResult",
    "HourChart",
    "KeishaResult",
    "KippouResult",
    "KyuseiChart",
    "PalaceInfo",
    "StarInfo",
    "StarResult",
    "SwitchPoint",
    "analyze_directions",
    "break_for_branch",
    "build_kyusei_markdown_report",
    "build_kyusei_report",
    "build_kyusei_time_unknown_report",
    "check_doukai",
    "detect_position_oppositions",
    "direction_relations",
    "element_relation",
    "favorable_directions",
    "favorable_stars",
    "generate_kyusei_report",
    "generate_kyusei_time_unknown_report",
    "inclination_for_chart",
    "inclination_palace",
    "opposing_branch_index",
    "build_day_chart",
    "build_hour_chart",
    "build_kyusei_chart",
    "flying_chart",
    "month_index_of",
    "month_star",
    "nearest_jiazi_switch",
    "resolve_day",
    "solar_year_of",
    "solstice_instant",
    "star_palace",
    "switch_points_around",
    "year_star",
]


def __getattr__(name: str):
    # report は遅延 import する (python -m meijutsu_engine.kyusei.report
    # 実行時にパッケージ初期化で report が sys.modules に入ると
    # RuntimeWarning が出るため、他命術の report と同じ作法で
    # eager に import しない)
    if name in (
        "build_kyusei_report",
        "generate_kyusei_report",
        "build_kyusei_markdown_report",
        "build_kyusei_time_unknown_report",
        "generate_kyusei_time_unknown_report",
    ):
        from . import report as _report

        return getattr(_report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
