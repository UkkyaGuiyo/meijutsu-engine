"""数秘術モジュール (Phase 25・26)。

生年月日由来の数 (ライフパス・バースデー・ピナクル・チャレンジ・
パーソナルサイクル) と、名前由来の数 (Expression / Soul Urge /
Personality) の計算コア (Phase 25) と、構造化レポート (Phase 26)。
出典仕様: notes/elis_research_08_numerology.md (E.L.I.S. 調査 #08)。

構成:
- constants: 文字変換表 (ピタゴラス式/カルデア式)、カルミックデット
- core: 数字根と還元 (元の数・過程・派生属性を保持する)
- names: 名前の入力 (役割・ローマ字表記の記録) と名前の数、Y の母音判定
- cycles: ピナクル・チャレンジ・パーソナルイヤー/マンス/デー
- chart: 出生チャートの組み立て、旧暦入力の変換
- report: 構造化レポート (Markdown。数の意味の解釈 prose は生成しない)

歴史的な位置づけ: ピタゴラス式の文字表は 20 世紀初頭の Balliett
(1908) に先行例が確認できるもので、古代ピタゴラス本人の作とは
断定しない。マスターナンバーやカルミックデットは 20 世紀以降の
体系である (調査 #08 §8)。

入力欠落の原則: 欠落を推測で埋めない。名前が無ければ名前由来の数は
判定不能とし、旧暦の日付は変換してから計算する (変換できない場合は
判定不能)。日本語の名前は自動でローマ字化しない。
"""
from .chart import (
    LifePathResult,
    LunarBirthConversion,
    LunarBirthConversionError,
    LunarBirthDate,
    NumerologyChart,
    birthday_number,
    build_numerology_chart,
    build_numerology_chart_from_lunar,
    convert_lunar_birth_date,
    life_path,
)
from .constants import (
    CHALDEAN_TABLE,
    KARMIC_DEBT_NUMBERS,
    NAME_CHART_TABLES,
    PYTHAGOREAN_TABLE,
    VOWELS,
)
from .core import ReducedNumber, digit_sum, digital_root, reduce_number
from .cycles import (
    ChallengeResult,
    Pinnacle,
    PinnacleResult,
    build_challenges,
    build_pinnacles,
    personal_day,
    personal_month,
    personal_year,
)
from .names import (
    LetterEntry,
    NameInput,
    NameNumbers,
    NamePartResult,
    classify_y,
    compute_name_numbers,
)

__all__ = [
    "CHALDEAN_TABLE",
    "KARMIC_DEBT_NUMBERS",
    "NAME_CHART_TABLES",
    "PYTHAGOREAN_TABLE",
    "VOWELS",
    "ChallengeResult",
    "LetterEntry",
    "LifePathResult",
    "LunarBirthConversion",
    "LunarBirthConversionError",
    "LunarBirthDate",
    "NameInput",
    "NameNumbers",
    "NamePartResult",
    "NumerologyChart",
    "Pinnacle",
    "PinnacleResult",
    "ReducedNumber",
    "birthday_number",
    "build_numerology_markdown_report",
    "build_numerology_report",
    "build_numerology_report_from_lunar",
    "generate_numerology_report",
    "generate_numerology_report_from_lunar",
    "build_challenges",
    "build_numerology_chart",
    "build_numerology_chart_from_lunar",
    "build_pinnacles",
    "classify_y",
    "compute_name_numbers",
    "convert_lunar_birth_date",
    "digit_sum",
    "digital_root",
    "life_path",
    "personal_day",
    "personal_month",
    "personal_year",
    "reduce_number",
]


def __getattr__(name: str):
    # report は遅延 import する (python -m meijutsu_engine.numerology.report
    # 実行時にパッケージ初期化で report が sys.modules に入ると
    # RuntimeWarning が出るため、他命術の report と同じ作法で
    # eager に import しない)
    if name in (
        "build_numerology_report",
        "generate_numerology_report",
        "build_numerology_markdown_report",
        "build_numerology_report_from_lunar",
        "generate_numerology_report_from_lunar",
    ):
        from . import report as _report

        return getattr(_report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
