"""天星術の構造化レポート生成 (Phase 40。他命術のレポート
(zerogaku/report.py など) の作法を踏襲)。

位置づけ:
- 本モジュールは天星術エンジン (chart.py) の結果を、人間が読める
  日本語の構造化レポート (Markdown) として組み立てるだけである。
- 天星術は星ひとみ氏の体系であり、六星占術 (細木数子氏) とは
  別体系である。本レポートも計算規則 (事実としての手順) の
  結果だけを出す。性格説明などの解釈文 (prose) は生成しない。
- 天星ナンバーの根拠 (早見表方式か簡略式か) を必ず表示する。
  簡略式で算出した場合は、確定として提示せず根拠が推論で
  あることを明示する。
- 未確定の項目 (天星リズムの計算規則、簡略式の公式性、早見表
  の全データの保持、地星・人星) は推測で埋めず、理由を添えて
  「未確定・対象外の一覧」に明示する。

使い方 (CLI):
    python -m meijutsu_engine.tensei.report 1992-06-21 \
        --fate-number 44
    python -m meijutsu_engine.tensei.report 1987-06-26
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from .chart import TenseiChart, build_tensei_chart, unresolved_items
from .constants import (
    GROUPS,
    NUMBER_METHOD_LOOKUP_TABLE,
    TYPE_GROUPS,
    TYPE_NUMBERS,
)

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_INFERRED = "推論"


def _section_input(chart: TenseiChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 入力と前提",
        "",
        f"- 生年月日: {chart.birth_date.isoformat()}（西暦・グレゴリオ暦）",
        "- 出生時刻・出生地: 不要（基本分類では使用しない）",
        "- 年界: 立春による補正はしない（早見表は西暦年・月を"
        "そのまま使う）",
        "- 対象体系: 天星術（星ひとみ氏の体系。六星占術"
        "（細木数子氏）とは別体系）",
        "- 収録範囲: 計算規則（事実としての手順）のみ。解釈文"
        "（性格説明など）は対象外",
        "",
    ]
    return lines


def _section_number(chart: TenseiChart, number: int) -> list[str]:
    if chart.number_method == NUMBER_METHOD_LOOKUP_TABLE:
        tag = TAG_CALC
        method_line = (
            "- 方式: 公式手順（運命数早見表）"
            f" ― 運命数 {chart.fate_number} + 出生日 "
            f"{chart.birth_date.day}"
        )
    else:
        tag = TAG_INFERRED
        method_line = (
            "- 方式: 簡略式（運命数が与えられなかったため）"
            " ― 天星ナンバー = ((1944 年 1 月 1 日からの"
            "経過日数) mod 60) + 1"
        )
    lines = [
        f"## {number}. 天星ナンバーとその根拠（{tag}）",
        "",
        method_line,
        f"- 天星ナンバー: {chart.tensei_number}（1〜60）",
        f"- 根拠区分: {chart.number_basis}",
        "",
    ]
    return lines


def _section_star(chart: TenseiChart, number: int) -> list[str]:
    numbers = "、".join(str(n) for n in TYPE_NUMBERS[chart.star_type])
    lines = [
        f"## {number}. 12 天星タイプとグループ（{TAG_CALC}）",
        "",
        f"- 天星タイプ: {chart.star_type}",
        f"- グループ: {chart.group}",
        f"- {chart.star_type} の天星ナンバー: {numbers}",
        "",
    ]
    return lines


def _section_mapping(number: int) -> list[str]:
    lines = [
        f"## {number}. 対応表の概要（{TAG_CALC}）",
        "",
        "天星ナンバー（1〜60）から 12 天星タイプへの対応は固定"
        "であり、全 60 番号が重複・欠落なく分類される:",
        "",
    ]
    for group in GROUPS:
        members = [
            f"{name}（{len(TYPE_NUMBERS[name])} 番号）"
            for name, g in TYPE_GROUPS.items()
            if g == group
        ]
        lines.append(f"- {group}: " + "、".join(members))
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


def render_tensei_report(chart: TenseiChart) -> str:
    """TenseiChart から構造化レポート (Markdown) を組み立てる。"""
    lines = [
        "# 天星術レポート",
        "",
        "天星術は星ひとみ氏の体系であり、六星占術（細木数子氏）"
        "とは別体系である。本レポートは計算規則の結果のみを示し、"
        "解釈文は含まない。天星ナンバーの根拠（早見表方式か"
        "簡略式か）を必ず表示する。",
        "",
    ]
    sections = [
        lambda n: _section_input(chart, n),
        lambda n: _section_number(chart, n),
        lambda n: _section_star(chart, n),
        _section_mapping,
        _section_unresolved,
    ]
    number = 1
    for section in sections:
        lines += section(number)
        number += 1
    return "\n".join(lines)


def build_tensei_report(
    birth_date: date,
    fate_number: int | None = None,
) -> str:
    """生年月日から構造化レポートを生成する。"""
    chart = build_tensei_chart(birth_date, fate_number=fate_number)
    return render_tensei_report(chart)


# 別名 (他モジュールのレポートと同じ命名)
generate_tensei_report = build_tensei_report
build_tensei_markdown_report = build_tensei_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.tensei.report",
        description="天星術の構造化レポート (Markdown) を生成する",
    )
    parser.add_argument("birth_date", help="生年月日 (YYYY-MM-DD)")
    parser.add_argument(
        "--fate-number",
        type=int,
        default=None,
        help="生年 x 生月の運命数早見表の値 (0〜59。与えれば"
        "公式手順を使う。省略時は簡略式 (推論) で算出し、"
        "その旨を明示する)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
        report = build_tensei_report(
            birth_date,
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
    "build_tensei_markdown_report",
    "build_tensei_report",
    "generate_tensei_report",
    "main",
    "render_tensei_report",
]
