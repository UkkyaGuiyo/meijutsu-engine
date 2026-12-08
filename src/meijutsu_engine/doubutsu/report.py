"""動物占いの構造化レポート生成 (Phase 38。他命術のレポート
(rokusei/report.py など) の作法を踏襲)。

位置づけ:
- 本モジュールは動物占いエンジン (chart.py) の結果を、人間が読める
  日本語の構造化レポート (Markdown) として組み立てるだけである。
- 動物占いは現代の商業的な著作物に基づく体系であり、本レポートも
  計算規則 (事実としての手順) の結果だけを出す。性格説明などの
  解釈文 (prose) は生成しない。
- 60 分類の修飾語付きキャラクター名称は、編集著作物と認められた
  経緯があるため収録していない。その旨をレポートに明示する。
- アニマルカラーと 10 自然要素グループは推定規則 (公式の算出規則
  としては未確認) であり、その旨を明示する。
- 未確定の項目 (5 アニマル・相性・運勢の計算式) は推測で埋めず、
  理由を添えて「未確定・対象外の一覧」に明示する。

使い方 (CLI):
    python -m meijutsu_engine.doubutsu.report 1976-09-13
    python -m meijutsu_engine.doubutsu.report 1980-06-27
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from .chart import DoubutsuChart, build_doubutsu_chart, unresolved_items

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_INFERRED = "推定（高確度）"


def _section_input(chart: DoubutsuChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 入力と前提",
        "",
        f"- 生年月日: {chart.birth_date.isoformat()}（西暦・グレゴリオ暦）",
        "- 出生時刻・性別: 不要（基本分類では使用しない）",
        "- 日付の扱い: 入力された日付をそのまま使う。出生時刻による"
        "前日・翌日への移動はしない（四柱推命の日界設定は流用しない）",
        "- 年界: 西暦の年区切り。立春は使わない（この計算では年柱を"
        "求めるのではなく、年月日から 60 日周期の番号を求める）",
        "- 対象体系: 動物占い（四柱推命の十二運星を動物に置き換えた"
        "現代の体系）",
        "- 収録範囲: 計算規則（事実としての手順）のみ。解釈文"
        "（性格説明など）は対象外",
        "- 60 分類の名称: 修飾語付きキャラクター名称は、編集著作物と"
        "認められた経緯があるため収録していない。出力は動物名・"
        "カラー・グループ・六十干支番号などの計算結果だけである",
        "",
    ]
    return lines


def _section_basic(chart: DoubutsuChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 基本分類（{TAG_CALC}）",
        "",
        f"- 60 分類コード: {chart.code}",
        f"- 出生日の干支: {chart.day_pillar}"
        f"（六十干支の通し番号 {chart.code} と一致する）",
        f"- 日干・日支: {chart.day_stem}・{chart.day_branch}",
        f"- 十二運星: {chart.twelve_stage}（日干 x 日支から求める。"
        "日支だけの変換ではない）",
        f"- 動物: {chart.animal}",
        "",
    ]
    return lines


def _section_color(chart: DoubutsuChart, number: int) -> list[str]:
    lines = [
        f"## {number}. アニマルカラー（{TAG_INFERRED}）",
        "",
        f"- 日干: {chart.day_stem}",
        f"- カラー: {chart.color}",
        f"- 根拠区分: {chart.color_rule_basis}",
        "",
    ]
    return lines


def _section_groups(chart: DoubutsuChart, number: int) -> list[str]:
    lines = [
        f"## {number}. グループ（{TAG_CALC}／拡張は{TAG_INFERRED}）",
        "",
        f"- 4 グループ: {chart.group4}（動物から決まる固定分類）",
        f"- 3 グループ（個性心理學側）: {chart.group3}"
        "（4 グループとは別フィールドで保持する）",
        f"- 10 自然要素グループ（拡張）: {chart.natural_element_group}",
        f"- 自然要素の根拠区分: {chart.natural_element_rule_basis}",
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
    return lines


def render_doubutsu_report(chart: DoubutsuChart) -> str:
    """DoubutsuChart から構造化レポート (Markdown) を組み立てる。"""
    lines = [
        "# 動物占いレポート",
        "",
        "動物占いは四柱推命の十二運星を動物に置き換えた現代の体系"
        "である。本レポートは計算規則の結果のみを示し、解釈文は"
        "含まない。",
        "",
    ]
    number = 1
    for section in (
        lambda n: _section_input(chart, n),
        lambda n: _section_basic(chart, n),
        lambda n: _section_color(chart, n),
        lambda n: _section_groups(chart, n),
        _section_unresolved,
    ):
        lines += section(number)
        number += 1
    return "\n".join(lines)


def build_doubutsu_report(birth_date: date) -> str:
    """生年月日から構造化レポートを生成する。"""
    chart = build_doubutsu_chart(birth_date)
    return render_doubutsu_report(chart)


# 別名 (他モジュールのレポートと同じ命名)
generate_doubutsu_report = build_doubutsu_report
build_doubutsu_markdown_report = build_doubutsu_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.doubutsu.report",
        description="動物占いの構造化レポート (Markdown) を生成する",
    )
    parser.add_argument("birth_date", help="生年月日 (YYYY-MM-DD)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
        report = build_doubutsu_report(birth_date)
    except ValueError as e:
        print(f"入力形式エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "build_doubutsu_markdown_report",
    "build_doubutsu_report",
    "generate_doubutsu_report",
    "main",
    "render_doubutsu_report",
]
