"""六星占術の構造化レポート生成 (Phase 37。他命術のレポート
(karaku/report.py、enkin/report.py など) の作法を踏襲)。

位置づけ:
- 本モジュールは六星占術エンジン (chart.py) の結果を、人間が読める
  日本語の構造化レポート (Markdown) として組み立てるだけである。
- 六星占術は細木数子氏が体系化した近現代の著作物に基づく体系で
  あり、本レポートも計算規則 (事実としての手順) の結果だけを出す。
  星人の性格・運勢の解説・開運アドバイスなどの解釈文 (prose) は
  生成しない。
- 使用した方式 (星数の方式・年界) を必ず明示する。未確定の項目
  (月運・日運・宿命大殺界) は推測で埋めず、理由を添えて
  「未確定・対象外の一覧」に明示する。

使い方 (CLI):
    python -m meijutsu_engine.rokusei.report 1989-07-10
    python -m meijutsu_engine.rokusei.report 1975-05-07 \\
        --fate-number 44 --fortune-year 2027
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from ..config import MeijutsuConfig
from .chart import (
    RokuseiChart,
    annual_fortune,
    annual_fortune_table,
    build_rokusei_chart,
    unresolved_items,
)
from .constants import DAISAKKAI_PHASES, POLARITY_LABELS

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_UNKNOWN = "判定不能"

_METHOD_LABELS = {
    "sexagenary_day": "方式A（六十干支方式）: 出生日の六十干支の番号を星数とする",
    "fate_number": "方式B（運命数方式）: 星数 = 運命数 - 1 + 出生日（61 以上は 60 を引く）",
}
_BOUNDARY_LABELS = {
    "jan_1": "jan_1（現行方式）: グレゴリオ暦の 1 月 1 日を年界とする",
    "lichun": "lichun（旧方式）: 立春を年界とする（旧暦への変換ではない）",
}


def _section_input(chart: RokuseiChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 入力と使用プロファイル",
        "",
        f"- 生年月日: {chart.birth_date.isoformat()}（西暦・グレゴリオ暦）",
        "- 出生時刻・出生地・性別: 不要（基本判定では使用しない）",
        "",
        "使用プロファイル:",
        "",
        f"- 星数の方式: rokusei_star_number_method = \"{chart.star_number_method}\""
        f" ― {_METHOD_LABELS[chart.star_number_method]}",
        f"- 年界: rokusei_year_boundary = \"{chart.year_boundary}\""
        f" ― {_BOUNDARY_LABELS[chart.year_boundary]}",
        "- 対象体系: 六星占術（細木数子氏が体系化した近現代の占術。"
        "古典中国占術そのものではない）",
        "- 収録範囲: 計算規則（事実としての手順）のみ。解釈文"
        "（星人の性格・運勢の解説・開運アドバイス）は対象外",
        "",
    ]
    return lines


def _section_star(chart: RokuseiChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 星数と星人（{TAG_CALC}）",
        "",
        f"- 出生日の干支: {chart.day_pillar}（六十干支の番号 {chart.day_cycle_index + 1}）",
    ]
    if chart.star_number_method == "fate_number":
        lines.append(
            f"- 運命数（入力）: {chart.fate_number}"
            f"／星数 = {chart.fate_number} - 1 + {chart.birth_date.day}"
            f" → {chart.star_number}"
        )
    else:
        lines.append(f"- 星数: {chart.star_number}")
    lines += [
        f"- 星人: {chart.star_person}",
        f"- 空亡: {'・'.join(chart.void_branches)}"
        "（出生日の六十干支の旬の空亡と一致する）",
        f"- 出生年の十二支: {chart.birth_year_branch}"
        f"（極性: {POLARITY_LABELS[chart.polarity]}）",
        f"- 判定: {chart.person_label}",
        "",
    ]
    return lines


def _section_reigo(chart: RokuseiChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 霊合星人（{TAG_CALC}）",
        "",
        f"- この星人・極性に対応する「停止」の出生年支: {chart.stop_branch}",
        f"- 出生年の十二支: {chart.birth_year_branch}",
    ]
    if chart.is_reigo:
        lines += [
            "- 判定: 霊合星人に該当する（出生年支が「停止」の支に一致）",
            f"- メイン: {chart.person_label}",
            f"- サブ: {chart.reigo_sub_person}{chart.person_label[-1]}"
            "（対になる星人。極性はメインから引き継ぐ）",
            "- 霊合星人は 7 番目の星人ではなく、通常の星人に付加される区分である",
        ]
    else:
        lines.append("- 判定: 霊合星人には該当しない")
    lines.append("")
    return lines


def _section_annual(
    chart: RokuseiChart, fortune_year: int, number: int
) -> list[str]:
    fortune = annual_fortune(chart, fortune_year)
    category = fortune.category if fortune.category else "―（殺界ではない）"
    lines = [
        f"## {number}. 年運（{TAG_CALC}）",
        "",
        f"- 対象年: {fortune.target_year} 年（十二支: {fortune.target_year_branch}）",
        f"- {fortune.target_year} 年の運気: {fortune.phase}（区分: {category}）",
        f"- 大殺界（{'・'.join(DAISAKKAI_PHASES)}）: "
        + ("該当する" if fortune.is_daisakkai else "該当しない"),
        "",
        "十二支ごとの年運（12 年周期）:",
        "",
        "| 対象年の十二支 | 運気 | 区分 |",
        "|---|---|---|",
    ]
    for entry in annual_fortune_table(chart):
        lines.append(
            f"| {entry.branch} | {entry.phase} | "
            f"{entry.category if entry.category else '―'} |"
        )
    lines.append("")
    return lines


def _section_unresolved(number: int) -> list[str]:
    lines = [
        f"## {number}. 未確定・対象外の一覧",
        "",
        "以下は規則が確定していない、または本実装の対象外のため、"
        "推測で埋めずに明示する:",
        "",
        "| 項目 | 状態 | 理由 |",
        "|---|---|---|",
    ]
    for entry in unresolved_items():
        lines.append(f"| {entry.item} | {entry.status} | {entry.reason} |")
    lines.append("")
    return lines


def render_rokusei_report(chart: RokuseiChart, fortune_year: int) -> str:
    """RokuseiChart から構造化レポート (Markdown) を組み立てる。"""
    lines = [
        "# 六星占術レポート",
        "",
        "六星占術は細木数子氏が体系化した近現代の占術である。"
        "本レポートは計算規則の結果のみを示し、解釈文は含まない。",
        "",
    ]
    number = 1
    for section in (
        lambda n: _section_input(chart, n),
        lambda n: _section_star(chart, n),
        lambda n: _section_reigo(chart, n),
        lambda n: _section_annual(chart, fortune_year, n),
        _section_unresolved,
    ):
        lines += section(number)
        number += 1
    return "\n".join(lines)


def build_rokusei_report(
    birth_date: date,
    fortune_year: int,
    config: MeijutsuConfig | None = None,
    fate_number: int | None = None,
) -> str:
    """生年月日と対象年から構造化レポートを生成する。"""
    chart = build_rokusei_chart(birth_date, config=config, fate_number=fate_number)
    return render_rokusei_report(chart, fortune_year)


# 別名 (他モジュールのレポートと同じ命名)
generate_rokusei_report = build_rokusei_report
build_rokusei_markdown_report = build_rokusei_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.rokusei.report",
        description="六星占術の構造化レポート (Markdown) を生成する",
    )
    parser.add_argument("birth_date", help="生年月日 (YYYY-MM-DD)")
    parser.add_argument(
        "--fortune-year", type=int, default=None,
        help="年運を求める対象年 (省略時は今年)",
    )
    parser.add_argument(
        "--fate-number", type=int, default=None,
        help="運命数 (方式B の場合に入力する。運命数表は保持していない)",
    )
    parser.add_argument(
        "--method", choices=("sexagenary_day", "fate_number"),
        default="sexagenary_day", help="星数の方式 (初期値: sexagenary_day)",
    )
    parser.add_argument(
        "--year-boundary", choices=("jan_1", "lichun"), default="jan_1",
        help="年界 (初期値: jan_1 = 現行方式)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
        config = MeijutsuConfig(
            rokusei_star_number_method=args.method,
            rokusei_year_boundary=args.year_boundary,
        )
        fortune_year = (
            args.fortune_year if args.fortune_year is not None
            else date.today().year
        )
        report = build_rokusei_report(
            birth_date,
            fortune_year,
            config=config,
            fate_number=args.fate_number,
        )
    except ValueError as e:
        print(f"入力形式エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "build_rokusei_markdown_report",
    "build_rokusei_report",
    "generate_rokusei_report",
    "main",
    "render_rokusei_report",
]
