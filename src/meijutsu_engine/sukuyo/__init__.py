"""宿曜占星術モジュール (Phase 20・21)。

日本式旧暦の天文学的再構成 (lunisolar)、本命宿・日宿の算出 (chart)、
三九の秘法・六害宿・七曜の吉凶日・凌犯期間の関係判定 (relations)、
構造化レポート (report、Phase 21) を担う。
基本方式は旧暦方式 (月初宿テーブルによる配当) で、月位置方式は別
プロファイルとして分離する (E.L.I.S. 調査 #06)。
計算と解釈は分離し、分類・該当の機械判定までで、吉凶の意味付けは
返さない。

典拠上の注意:
- 凌犯期間の対応表は『宿曜経』原典では確認できていない現代方式である。
- 三九の距離区分も現代の鑑定方式であり、原典の確定規則ではない。
- 古典的な「七曜が犯す」六害判定は角度条件が未確定のため未実装。
pyswisseph が無い環境では EphemerisUnavailableError で明示エラーになる
(旧暦変換・月位置方式とも天文計算を Swiss Ephemeris に委ねるため)。
"""
from ..western.ephemeris import EphemerisUnavailableError
from .chart import (
    AmbiguousDateCandidates,
    MoonPositionResult,
    SukuyoResult,
    candidates_for_ambiguous_date,
    day_mansion,
    honmyo_by_moon_position,
    honmyo_by_moon_position_time_unknown,
    honmyo_from_gregorian,
    honmyo_from_lunar,
    mansion_index,
    nakshatra_to_mansion,
)
from .lunisolar import LunarDate, LunisolarCalendar, make_calendar
from .relations import (
    Compatibility,
    RokuhaiPosition,
    RyohanCheck,
    check_ryohan,
    compatibility,
    day_types,
    day_types_for_date,
    distance_band,
    rokuhai_hit,
    rokuhai_positions,
    ryohan_period,
    sanku_category,
    sanku_classify,
    sanku_distance,
)

__all__ = [
    "AmbiguousDateCandidates",
    "Compatibility",
    "EphemerisUnavailableError",
    "LunarDate",
    "LunisolarCalendar",
    "MoonPositionResult",
    "RokuhaiPosition",
    "RyohanCheck",
    "SukuyoResult",
    "build_sukuyo_ambiguous_date_report",
    "build_sukuyo_markdown_report",
    "build_sukuyo_report",
    "build_sukuyo_time_unknown_report",
    "candidates_for_ambiguous_date",
    "check_ryohan",
    "compatibility",
    "day_mansion",
    "day_types",
    "day_types_for_date",
    "distance_band",
    "generate_sukuyo_ambiguous_date_report",
    "generate_sukuyo_report",
    "generate_sukuyo_time_unknown_report",
    "honmyo_by_moon_position",
    "honmyo_by_moon_position_time_unknown",
    "honmyo_from_gregorian",
    "honmyo_from_lunar",
    "make_calendar",
    "mansion_index",
    "nakshatra_to_mansion",
    "rokuhai_hit",
    "rokuhai_positions",
    "ryohan_period",
    "sanku_category",
    "sanku_classify",
    "sanku_distance",
]


def __getattr__(name: str):
    # report は遅延 import する (python -m meijutsu_engine.sukuyo.report
    # 実行時にパッケージ初期化で report が sys.modules に入ると
    # RuntimeWarning が出るため、他命術の report と同じ作法で
    # eager に import しない)
    if name in (
        "build_sukuyo_report",
        "generate_sukuyo_report",
        "build_sukuyo_markdown_report",
        "build_sukuyo_time_unknown_report",
        "generate_sukuyo_time_unknown_report",
        "build_sukuyo_ambiguous_date_report",
        "generate_sukuyo_ambiguous_date_report",
    ):
        from . import report as _report

        return getattr(_report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
