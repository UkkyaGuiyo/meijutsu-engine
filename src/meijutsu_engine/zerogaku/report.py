"""0学占いの構造化レポート生成 (Phase 39。他命術のレポート
(doubutsu/report.py など) の作法を踏襲)。

位置づけ:
- 本モジュールは 0学占いエンジン (chart.py) の結果を、人間が読める
  日本語の構造化レポート (Markdown) として組み立てるだけである。
- 0学占いは現代の著作物に基づく体系であり、本レポートも計算規則
  (事実としての手順) の結果だけを出す。性格説明などの解釈文
  (prose) は生成しない。
- 運命数の根拠 (公式手順か JDN 仮説か) を必ず表示する。JDN 仮説で
  算出した場合は、確定として提示せず仮説であることを明示する。
- 年運の基準年は公式の掲載例からの逆算 (推定) であり、その旨を
  明示する。基準年が無い支配星の年運は判定不能と表示する。
- 未確定の項目 (交叉数表の全データ・年界・月運・日運の基準・
  生まれの性・0王星・相性・大運) は推測で埋めず、理由を添えて
  「未確定・対象外の一覧」に明示する。

使い方 (CLI):
    python -m meijutsu_engine.zerogaku.report 1985-09-23 \
        --cross-number 39 --fortune-year 2026
    python -m meijutsu_engine.zerogaku.report 1980-06-27
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from .chart import (
    AnnualFortune,
    ZerogakuChart,
    annual_fortune_for_chart,
    build_zerogaku_chart,
    unresolved_items,
)
from .constants import (
    ANNUAL_ANCHOR_YEARS,
    FATE_NUMBER_METHOD_CROSS_TABLE,
    FORTUNE_PHASES,
    PHASE_SEASONS,
    ZERO_ZONE_PHASES,
)

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_HYPOTHESIS = "仮説"
TAG_ESTIMATED = "推定"


def _section_input(chart: ZerogakuChart, number: int) -> list[str]:
    sex_line = (
        f"- 性別: {chart.sex}（入力の記録のみ。2016 年の書籍の計算式"
        "には登場しないため、支配星の計算には使っていない）"
        if chart.sex is not None
        else "- 性別: 未入力（支配星の計算には使わない。公式サービス"
        "では入力されるが、2016 年の書籍の計算式には登場しない）"
    )
    lines = [
        f"## {number}. 入力と前提",
        "",
        f"- 生年月日: {chart.birth_date.isoformat()}（西暦・グレゴリオ暦）",
        "- 出生時刻: 不要（基本分類では使用しない）",
        sex_line,
        "- 年界（0学星座）: 西暦の年区切りを初期値とする。"
        f"{chart.year_boundary_basis}",
        "- 対象体系: 0学占い（御射山宇彦氏が 1940 年に確立したと"
        "公式が説明する体系）",
        "- 収録範囲: 計算規則（事実としての手順）のみ。解釈文"
        "（性格説明など）は対象外",
        "",
    ]
    return lines


def _section_fate_number(chart: ZerogakuChart, number: int) -> list[str]:
    if chart.fate_number_method == FATE_NUMBER_METHOD_CROSS_TABLE:
        tag = TAG_CALC
        method_line = (
            "- 方式: 公式手順（生年月交叉数表）"
            f" ― 交叉数 {chart.cross_number} + 出生日 "
            f"{chart.birth_date.day}"
        )
    else:
        tag = TAG_HYPOTHESIS
        method_line = (
            "- 方式: JDN 仮説（交叉数が与えられなかったため）"
            " ― 運命数 = (JDN - 10) mod 60（結果 0 は 60）"
        )
    lines = [
        f"## {number}. 運命数とその根拠（{tag}）",
        "",
        method_line,
        f"- 運命数: {chart.fate_number}（1〜60。0 は正規値として"
        "使わない）",
        f"- 根拠区分: {chart.fate_number_basis}",
        "",
    ]
    return lines


def _section_stars(chart: ZerogakuChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 六王星と支配星（{TAG_CALC}）",
        "",
        f"- 六王星: {chart.king_star}（運命数 {chart.fate_number} の範囲）",
        f"- 陰陽: {chart.yin_yang}（西暦 {chart.birth_year} 年は"
        f"{'偶数' if chart.birth_year % 2 == 0 else '奇数'}年）",
        f"- 支配星: {chart.dominant_star}",
        "",
    ]
    return lines


def _section_sign(chart: ZerogakuChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 0学星座（{TAG_CALC}／年界は未確定）",
        "",
        f"- 出生年の十二支: {chart.birth_branch}"
        "（西暦の年区切りによる）",
        f"- 0学星座: {chart.birth_sign}（支配星とは別の分類軸）",
        f"- 年界の根拠区分: {chart.year_boundary_basis}",
        "",
    ]
    return lines


def _section_phases(number: int) -> list[str]:
    lines = [
        f"## {number}. 12 運命期（{TAG_CALC}）",
        "",
        "- 順序: " + " → ".join(FORTUNE_PHASES) + " → 0地点へ戻る",
    ]
    for season, phases in PHASE_SEASONS.items():
        lines.append(f"- {season}: " + "・".join(phases))
    lines += [
        f"- 0地帯: {'・'.join(ZERO_ZONE_PHASES)}（冬の 3 期）",
        "",
    ]
    return lines


def _section_annual(fortune: AnnualFortune, number: int) -> list[str]:
    if fortune.phase is None:
        lines = [
            f"## {number}. 年運（判定不能）",
            "",
            f"- 支配星: {fortune.dominant_star}",
            f"- 対象年: {fortune.year} 年",
            f"- 年運: 判定不能 ― {fortune.basis}",
            "",
        ]
        return lines
    lines = [
        f"## {number}. 年運（{TAG_ESTIMATED}）",
        "",
        f"- 支配星: {fortune.dominant_star}",
        f"- 対象年: {fortune.year} 年",
        f"- 運命期: {fortune.phase}（季節: {fortune.season}"
        f"{'、0地帯' if fortune.zero_zone else ''}）",
        f"- 基準年（0地点の年）: {fortune.zero_point_year} 年",
        f"- 根拠区分: {fortune.basis}",
        "",
    ]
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
    lines.append(
        "- 年運の基準年が推定できる支配星は "
        + "・".join(
            f"{star}（{year} 年）"
            for star, year in ANNUAL_ANCHOR_YEARS.items()
        )
        + " の 5 星のみである"
    )
    lines.append("")
    return lines


def render_zerogaku_report(
    chart: ZerogakuChart,
    fortune_year: int | None = None,
) -> str:
    """ZerogakuChart から構造化レポート (Markdown) を組み立てる。"""
    lines = [
        "# 0学占いレポート",
        "",
        "0学占いは御射山宇彦氏が 1940 年に確立したと公式が説明する"
        "体系である。本レポートは計算規則の結果のみを示し、解釈文は"
        "含まない。運命数の根拠（公式手順か JDN 仮説か）を必ず"
        "表示する。",
        "",
    ]
    sections = [
        lambda n: _section_input(chart, n),
        lambda n: _section_fate_number(chart, n),
        lambda n: _section_stars(chart, n),
        lambda n: _section_sign(chart, n),
        _section_phases,
    ]
    if fortune_year is not None:
        fortune = annual_fortune_for_chart(chart, fortune_year)
        sections.append(lambda n: _section_annual(fortune, n))
    sections.append(_section_unresolved)
    number = 1
    for section in sections:
        lines += section(number)
        number += 1
    return "\n".join(lines)


def build_zerogaku_report(
    birth_date: date,
    cross_number: int | None = None,
    sex: str | None = None,
    fortune_year: int | None = None,
) -> str:
    """生年月日から構造化レポートを生成する。"""
    chart = build_zerogaku_chart(
        birth_date, cross_number=cross_number, sex=sex
    )
    return render_zerogaku_report(chart, fortune_year=fortune_year)


# 別名 (他モジュールのレポートと同じ命名)
generate_zerogaku_report = build_zerogaku_report
build_zerogaku_markdown_report = build_zerogaku_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.zerogaku.report",
        description="0学占いの構造化レポート (Markdown) を生成する",
    )
    parser.add_argument("birth_date", help="生年月日 (YYYY-MM-DD)")
    parser.add_argument(
        "--cross-number",
        type=int,
        default=None,
        help="生年月交叉数表の交叉数 (与えれば公式手順を使う。"
        "省略時は JDN 仮説で算出し、その旨を明示する)",
    )
    parser.add_argument(
        "--sex",
        default=None,
        help="性別 (記録のみ。支配星の計算には使わない)",
    )
    parser.add_argument(
        "--fortune-year",
        type=int,
        default=None,
        help="年運を求める対象年 (基準年が無い支配星では判定不能)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
        report = build_zerogaku_report(
            birth_date,
            cross_number=args.cross_number,
            sex=args.sex,
            fortune_year=args.fortune_year,
        )
    except ValueError as e:
        print(f"入力形式エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "build_zerogaku_markdown_report",
    "build_zerogaku_report",
    "generate_zerogaku_report",
    "main",
    "render_zerogaku_report",
]
