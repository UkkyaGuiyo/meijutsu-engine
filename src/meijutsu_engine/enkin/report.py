"""演禽命理の構造化レポート生成 (Phase 36。他命術のレポート
(karaku/report.py、liuren/report.py など) の作法を踏襲)。

位置づけ:
- 本モジュールは演禽命理エンジン (chart.py) の結果を、人間が読める
  日本語の構造化レポート (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付けを文章で創作しない。確定した
  計算 (身宮・寿宮・流星・数え順の列挙) の値と過程は出すが、解釈の
  prose (占断) は仕様に無いので書かない。
- 確定項目と未確定項目を分けて表示する。未確定の項目は推測で
  埋めず、理由を添えて「未確定・判定不能の一覧」に明示する。

確度表示の原則 (他命術のレポートと共通):
- 確定 (計算): 採用した設定プロファイルの下での決定的計算の結果。
- 判定不能: 入力欠落や規則の未確定のためエンジンが返せないもの。

演禽命理固有の注意 (落としてはならない):
- 対象は『演禽通纂』系の出生命理であり、占事式の『禽星易見』
  (翻禽・倒将) は別系統として混入させない。
- 二十八宿禽は中国の二十八宿であり、宿曜占星術の 27 宿とは別体系。
  三十六禽は二十八宿禽とは別データセットである。
- 三元の暦年割当ては未確定であり、一般の三元九運表を流用しない。
  三元は入力で明示された場合にのみ使う。
- 主星・胎星の最終決定、命宮・命星・身星・寿星は中間規則の原典
  照合が済むまで未確定であり、原典例の値は参照データとして
  記録するに留め、計算で再現したことにはしない。
- 寿宮の「前」「後」の方向の解釈は原典照合待ちであり、レポートに
  注記を必ず添える。
- 出生時刻が不明でも計算可能な項目 (身宮など) は返し、時刻依存の
  項目は入力不足による「不明」として保持する (子時で代用しない)。

使い方 (CLI):
    python -m meijutsu_engine.enkin.report --year-stem 辛 \\
        --year-branch 卯 --lunar-month 8 --lunar-day 8 \\
        --gender female --hour-branch 子 --yuan 下元
    (三元は --yuan で明示した場合にのみ数え順の列挙が出る)
"""
from __future__ import annotations

import argparse
import sys

from ..config import MeijutsuConfig
from .chart import EnkinChart, compute_enkin_chart
from .constants import (
    LODGE_ATTRIBUTES_AS_ELEMENT,
    LODGES,
    REFERENCE_EXAMPLE,
    THIRTY_SIX_ANIMALS,
    UNRESOLVED_ITEMS,
)

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_UNKNOWN = "判定不能"

_GENDER_LABELS = {"male": "男性", "female": "女性"}


def _section_input(chart: EnkinChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 入力と使用プロファイル",
        "",
        f"- 年柱: {chart.year_pillar}（旬: {chart.decade}旬）",
        f"- 出生月日: 旧暦 {chart.lunar_month} 月 {chart.lunar_day} 日",
        "- 性別: "
        + (_GENDER_LABELS[chart.gender] if chart.gender else "未指定"),
        "- 出生時刻: "
        + (f"{chart.hour_branch}時" if chart.hour_branch else "不明"),
        "- 三元: "
        + (chart.yuan if chart.yuan else "未指定（三元の暦年割当ては未確定のため、年からは導出しない）"),
        f"- 出生年に閏月があるか: {'あり' if chart.has_leap_month else 'なし'}",
        "",
        "使用プロファイル:",
        "",
        "- 三元の暦年割当て: enkin_yuan_assignment = \"explicit\""
        "（入力で明示された場合にのみ三元を使う。一般の三元九運表は流用しない）",
        "- 宿体系: 中国の二十八宿（宿曜占星術の 27 宿とは別体系）",
        "- 対象体系: 『演禽通纂』系の出生命理（占事式の『禽星易見』は対象外）",
        "",
    ]
    return lines


def _section_lodges(number: int) -> list[str]:
    lines = [
        f"## {number}. 二十八宿・禽星と三十六禽（確定データ）",
        "",
        "二十八宿と禽星の対応（順序固定）:",
        "",
        "| 宿 | 禽星（全名） |",
        "|---|---|",
    ]
    for name, attr, animal in LODGES:
        lines.append(f"| {name} | {name}{attr}{animal} |")
    lines += [
        "",
        "宿の属性のうち「日」「月」は、判断では"
        + "・".join(
            f"{k}を{v}" for k, v in LODGE_ATTRIBUTES_AS_ELEMENT.items()
        )
        + "として扱う規則がある。本レポートではデータとして記録するに"
        "留め、判断には使わない。",
        "",
        "三十六禽（地支ごとに 3 禽。二十八宿禽とは別データセット）:",
        "",
        "| 地支 | 三十六禽 |",
        "|---|---|",
    ]
    for branch, animals in THIRTY_SIX_ANIMALS.items():
        lines.append(f"| {branch} | {'・'.join(animals)} |")
    lines.append("")
    return lines


def _section_counting(chart: EnkinChart, number: int) -> list[str]:
    lines = [f"## {number}. 主星・胎星の数え順の列挙（下準備）", ""]
    counting = chart.counting
    if counting is None:
        lines += [
            f"- 判定: {TAG_UNKNOWN}",
            "- 三元が入力で明示されていないため、旬頭の起点宿と数え順の"
            "列挙は行わない（三元の暦年割当ては未確定）。",
            "",
        ]
        return lines
    lines += [
        f"- 判定: {TAG_CALC}（列挙まで。主星・胎星の最終決定ではない）",
        f"- 三元・旬: {counting.yuan}・{counting.decade}旬",
        f"- 旬頭の起点宿: {counting.start_full_name}",
        f"- 数えた日数: {counting.day_count} 日",
        "- 除外の適用: "
        + (
            "あり（"
            + "・".join(counting.excluded_lodges)
            + " を数えない）"
            if counting.exclusion_applied
            else "なし"
        ),
        f"- 列挙: {' → '.join(counting.sequence_full)}",
        "",
    ]
    for note in counting.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")
    return lines


def _section_body_palace(chart: EnkinChart, number: int) -> list[str]:
    body = chart.body_palace
    steps = "、".join(
        f"{s.branch}{s.weight}（累計{s.cumulative}）" for s in body.steps
    )
    return [
        f"## {number}. 身宮",
        "",
        f"- 判定: {TAG_CALC}",
        f"- 合計数: 出生月 × 2 + 出生日 = {body.total}",
        f"- 数えの過程（子宮から逆行）: {steps}",
        f"- 身宮: {body.name}宮（天干 {body.stem}・地支 {body.branch}、五虎遁）",
        "",
        "身宮は月と日だけで計算でき、出生時刻・性別は不要である。",
        "",
    ]


def _section_longevity_palace(chart: EnkinChart, number: int) -> list[str]:
    lines = [f"## {number}. 寿宮", ""]
    palace = chart.longevity_palace
    if palace is None:
        lines += [
            f"- 判定: {TAG_UNKNOWN}",
            "- 寿宮の選択には性別が必要であり、未指定のため計算しない。",
            "",
        ]
        return lines
    lines += [
        f"- 判定: {TAG_CALC}（ただし下記の解釈注記あり）",
        f"- 出生年支の冲: {palace.opposing_branch}",
        f"- 選択: 冲の{palace.direction}",
        f"- 寿宮: {palace.name}宮（天干 {palace.stem}・地支 {palace.branch}、五虎遁）",
        f"- 解釈注記: {palace.interpretation_note}",
        "",
    ]
    return lines


def _section_flowing_star(chart: EnkinChart, number: int) -> list[str]:
    lines = [f"## {number}. 流星", ""]
    flowing = chart.flowing_star
    if flowing is None:
        lines += [
            f"- 判定: {TAG_UNKNOWN}",
            "- 流星は胎星を起点とするが、胎星の最終決定が未確定のため、"
            "胎星と年齢の両方が外部から与えられた場合にのみ計算する。",
            "",
        ]
        return lines
    lines += [
        f"- 判定: {TAG_CALC}（胎星は外部から与えられた値）",
        f"- 胎星: {flowing.tai_star}",
        f"- 年齢: {flowing.age} 歳",
        f"- 流星: {flowing.full_name}",
        "",
    ]
    return lines


def _section_unresolved(chart: EnkinChart, number: int) -> list[str]:
    lines = [
        f"## {number}. 未確定・判定不能の一覧",
        "",
        "以下の項目は推測で埋めず、理由を添えて保持する:",
        "",
        "| 項目 | 状態 | 理由 |",
        "|---|---|---|",
    ]
    for entry in chart.unresolved:
        lines.append(f"| {entry.item} | {entry.status} | {entry.reason} |")
    lines.append("")
    return lines


def _section_out_of_scope(number: int) -> list[str]:
    lines = [
        f"## {number}. 対象外・残件",
        "",
        "- 占事式の演禽（『禽星易見』の翻禽・倒将）: 出生命理とは別系統"
        "であり、本エンジンの対象外",
        "- 判断材料（十二宮禽・吞啖・真化覚化など）: 未実装。"
        "禽星の性質や関係からの解釈 prose は生成しない",
        "- 日・月の属性を火・水として扱う判断規則: データの記録までで、"
        "判断には使っていない",
        "",
        "未確定事項の正本一覧（constants.UNRESOLVED_ITEMS）:",
        "",
    ]
    for item in UNRESOLVED_ITEMS:
        lines.append(f"- {item['item']}（{item['status']}）: {item['reason']}")
    lines += [
        "",
        "原典例の参照データ（計算で再現したものではない）:",
        "",
        f"- 入力: {REFERENCE_EXAMPLE['input']}",
    ]
    for key in ("主星", "胎星", "主胎宮", "命宮", "命星", "身星"):
        lines.append(f"- {key}: {REFERENCE_EXAMPLE[key]}")
    lines.append(f"- 注記: {REFERENCE_EXAMPLE['note']}")
    lines.append("")
    return lines


def render_enkin_report(chart: EnkinChart) -> str:
    """EnkinChart から構造化レポート (Markdown) を組み立てる。"""
    lines = ["# 演禽命理レポート", ""]
    number = 1
    for section in (
        lambda n: _section_input(chart, n),
        _section_lodges,
        lambda n: _section_counting(chart, n),
        lambda n: _section_body_palace(chart, n),
        lambda n: _section_longevity_palace(chart, n),
        lambda n: _section_flowing_star(chart, n),
        lambda n: _section_unresolved(chart, n),
        _section_out_of_scope,
    ):
        lines += section(number)
        number += 1
    for note in chart.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")
    return "\n".join(lines)


def build_enkin_report(
    year_stem: str,
    year_branch: str,
    lunar_month: int,
    lunar_day: int,
    gender: str | None = None,
    hour_branch: str | None = None,
    yuan: str | None = None,
    has_leap_month: bool = False,
    tai_star: str | None = None,
    age: int | None = None,
    config: MeijutsuConfig | None = None,
) -> str:
    """入力から盤を生成し、構造化レポート (Markdown) を返す。"""
    chart = compute_enkin_chart(
        year_stem,
        year_branch,
        lunar_month,
        lunar_day,
        gender=gender,
        hour_branch=hour_branch,
        yuan=yuan,
        has_leap_month=has_leap_month,
        tai_star=tai_star,
        age=age,
        config=config,
    )
    return render_enkin_report(chart)


# 別名 (他モジュールのレポートと同じ命名)
generate_enkin_report = build_enkin_report
build_enkin_markdown_report = build_enkin_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.enkin.report",
        description="演禽命理の構造化レポート (Markdown) を生成する",
    )
    parser.add_argument("--year-stem", required=True, help="出生年の天干 (例: 辛)")
    parser.add_argument("--year-branch", required=True, help="出生年の地支 (例: 卯)")
    parser.add_argument(
        "--lunar-month", type=int, required=True, help="出生月 (旧暦、1〜12)"
    )
    parser.add_argument(
        "--lunar-day", type=int, required=True, help="出生日 (旧暦、1〜30)"
    )
    parser.add_argument(
        "--gender", choices=("male", "female"), default=None,
        help="性別 (male / female)。省略時は寿宮などを計算しない",
    )
    parser.add_argument(
        "--hour-branch", default=None,
        help="出生時刻の地支 (例: 子)。省略時は時刻不明として扱う",
    )
    parser.add_argument(
        "--yuan", choices=("上元", "中元", "下元"), default=None,
        help="三元。三元の暦年割当ては未確定のため、明示した場合にのみ"
             "数え順の列挙を行う",
    )
    parser.add_argument(
        "--leap-month", action="store_true",
        help="出生年に閏月がある (牛・女の除外を適用しない)",
    )
    parser.add_argument(
        "--tai-star", default=None,
        help="胎星の宿名 (例: 斗)。流星の計算にのみ使う",
    )
    parser.add_argument(
        "--age", type=int, default=None, help="流星を求める年齢"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        report = build_enkin_report(
            args.year_stem,
            args.year_branch,
            args.lunar_month,
            args.lunar_day,
            gender=args.gender,
            hour_branch=args.hour_branch,
            yuan=args.yuan,
            has_leap_month=args.leap_month,
            tai_star=args.tai_star,
            age=args.age,
            config=MeijutsuConfig(),
        )
    except ValueError as e:
        print(f"入力形式エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "build_enkin_markdown_report",
    "build_enkin_report",
    "generate_enkin_report",
    "main",
    "render_enkin_report",
]
