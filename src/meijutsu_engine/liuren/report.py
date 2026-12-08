"""大六壬 (盤計算エンジン) の構造化レポート生成 (Phase 35。河洛命理側
karaku/report.py などの作法を踏襲)。

位置づけ:
- 本モジュールは大六壬エンジン (chart.py の月将・天地盤・四課三伝・
  十二天将) の結果を、人間が読める日本語の構造化レポート (Markdown)
  として組み立てるだけである。
- エンジンが出していない解釈・意味付けを文章で創作しない。月将・
  課・伝・天将の値と判定過程 (中気の根拠、採用した法と理由) は
  出すが、解釈の prose (占断) は仕様に無いので書かない。
- 本エンジンは盤計算までであり、六壬推命のレイヤー (二十四格・
  二十六局・命宮の起法など) は未実装として分離する。通常の占事の
  課体判定を無条件に命理へ転用しない。

確度表示の原則 (他命術のレポートと共通):
- レポート内の項目に「確定 (計算) ／候補／判定不能」の区別を付ける。
  - 確定 (計算): 採用した設定プロファイルの下での決定的計算の結果。
  - 候補: 出生時刻不明時に列挙する候補盤 (候補分析)。
  - 判定不能: 入力欠落や規則の未確定のためエンジンが返せないもの。
    推測で埋めず、「入力の不確実性と判定不能の一覧」に明示する。

大六壬固有の注意 (落としてはならない):
- 月将は節ではなく中気で交代する (四柱推命の月柱は流用しない)。
- 貴人の初期プロファイルは通行俗例 (common)、昼夜の境界は卯酉
  (mao_you)。『星歴考原』系定法 (kaoyuan) と昼夜の日出・日没方式
  (sunrise_sunset) は未実装であり、設定で選ばれた場合は明示的に
  拒否される。
- 涉害法は克の深さの完全な計算規則が本仕様で確定していないため、
  孟→仲→季の簡易規則で実装し、その旨を結果と本レポートに明示する。
- 伏吟・返吟で四課に克が無い場合、中伝・末伝は確定範囲外として
  未確定 (partial) にする (推測で補完しない)。

入力欠落への対処:
- 出生時刻が不明な場合、天地盤は成立しない。正午などで代用せず、
  12 時支の候補盤を列挙する「候補分析」のレポートとして分離する
  (候補分析は標準方式ではない)。

使い方 (CLI):
    python -m meijutsu_engine.liuren.report 1990-03-24 --hour 10 \
        --minute 30
    python -m meijutsu_engine.liuren.report 1990-03-24
        (--hour 省略 = 出生時刻不明として候補分析のレポート)
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, time

from ..config import MeijutsuConfig
from ..constants import BRANCHES
from .chart import (
    LiurenChart,
    build_liuren_chart,
    enumerate_liuren_candidates,
)

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補"
TAG_UNKNOWN = "判定不能"

_LESSON_LABELS = {1: "一課", 2: "二課", 3: "三課", 4: "四課"}

# 未確定・対象外 (レポート共通)。エンジンの残件と対応させる。
_UNRESOLVED_ITEMS = (
    "推命レイヤー: 『大六壬尋源』「推命秘旨」等の専用推命法 "
    "(二十四格・二十六局・命宮の起法・大小運など) は、典籍ごとに起法が"
    "異なり資料間の差が大きいため未実装 (典籍別プロファイルとして後続)。"
    "通常の占事の課体判定を命理へ転用していない",
    "涉害の完全な深さ計算: 本仕様では確定していないため、孟→仲→季の"
    "簡易規則で実装し、結果にその旨を明示する",
    "伏吟・返吟の特殊な進め方: 四課に克が無い場合の中伝・末伝は、"
    "刑に基づく進め方等が確定範囲外のため未確定 (partial) とする",
    "貴人の『星歴考原』系定法 (liuren_guiren_profile = \"kaoyuan\"): "
    "プロファイル名だけ登録し未実装として明示的に拒否する",
    "昼夜の日出・日没方式 (liuren_day_night_boundary = "
    "\"sunrise_sunset\"): プロファイル名だけ登録し未実装として"
    "明示的に拒否する",
    "月将の平気方式・宿度方式: 未実装 (定気のみ)",
    "解釈の prose (占断): 生成しない",
)


def _section_input(
    chart: LiurenChart,
    birth_date: date | None,
    birth_time: time | None,
    config: MeijutsuConfig,
) -> list[str]:
    lines = ["## 1. 入力と使用プロファイル", ""]
    if birth_date is not None:
        lines.append(
            f"- 生年月日: {birth_date.year}-{birth_date.month:02d}-"
            f"{birth_date.day:02d}"
        )
    if birth_time is not None:
        lines.append(
            f"- 出生時刻: {birth_time.hour:02d}:{birth_time.minute:02d}:"
            f"{birth_time.second:02d}"
        )
    day_label = chart.day_pillar or f"{chart.day_stem}{chart.day_branch}"
    hour_label = chart.hour_pillar or f"{chart.hour_branch}時"
    lines.append(f"- 日干支: {day_label} / 時: {hour_label}")
    if chart.is_candidate:
        lines.append(
            f"- この盤は候補分析の一つ (時支 = "
            f"{chart.candidate_hour_branch}) であり、標準方式の盤では"
            f"ない [{TAG_CAND}]"
        )
    lines.append(
        "- 貴人プロファイル: 通行俗例 (liuren_guiren_profile = "
        f"\"{config.liuren_guiren_profile}\")"
    )
    lines.append(
        "- 昼夜の境界: 卯酉 (liuren_day_night_boundary = "
        f"\"{config.liuren_day_night_boundary}\")"
    )
    lines.append(
        "- 貴人の『星歴考原』系定法 (kaoyuan) と昼夜の日出・日没方式 "
        "(sunrise_sunset) は未実装であり、選択された場合は明示的に"
        "拒否される"
    )
    for note in chart.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")
    return lines


def _section_yuejiang(chart: LiurenChart) -> list[str]:
    lines = ["## 2. 月将の判定", ""]
    lines.append(
        f"- 月将: **{chart.yuejiang_name}** ({chart.yuejiang_branch}) "
        f"[{TAG_CALC}]"
    )
    info = chart.yuejiang
    if info is not None:
        lines.append(
            f"- 根拠: 月将は節ではなく**中気**で交代する。直近に過ぎた"
            f"中気は **{info.zhongqi}** "
            f"({info.zhongqi_instant.year}-{info.zhongqi_instant.month:02d}-"
            f"{info.zhongqi_instant.day:02d} "
            f"{info.zhongqi_instant.hour:02d}:"
            f"{info.zhongqi_instant.minute:02d}) で、{info.zhongqi}以後は"
            f"月将 {info.name} ({info.branch}) になる"
        )
        lines.append(f"- 節気バックエンド: {info.solar_term_backend}")
    else:
        lines.append(
            "- 根拠: この盤は月将を入力として直接与えて組み立てたため、"
            "日時からの中気の根拠は含まれない"
        )
    lines.append("")
    return lines


def _section_plate(chart: LiurenChart) -> list[str]:
    lines = ["## 3. 天地盤", ""]
    lines.append(
        "- 地盤に十二支を固定配置し、月将を時支に加える。地盤の支 d・"
        "月将 J・時支 S として HeavenPlate(d) = (J + d − S) mod 12"
    )
    lines.append("")
    lines.append("| 地盤 | 天盤 (上神) |")
    lines.append("|---|---|")
    for d in range(12):
        lines.append(
            f"| {BRANCHES[d]} | {BRANCHES[chart.heaven_plate[d]]} |"
        )
    lines.append("")
    return lines


def _section_lessons(chart: LiurenChart) -> list[str]:
    lines = ["## 4. 四課", ""]
    lines.append(
        "- 一課は日干 (寄宮) と干上神、二課は干上神とその上神、三課は"
        "日支と支上神、四課は支上神とその上神"
    )
    lines.append("")
    lines.append(
        "| 課 | 下神 | 上神 | 下神の五行 | 上神の五行 | 関係 (賊克) |"
    )
    lines.append("|---|---|---|---|---|---|")
    for lesson in chart.lessons:
        lower = lesson.lower_label
        if lesson.lower_kind == "stem":
            lower = f"{lower} (日干)"
        relation = lesson.relation if lesson.relation else "―"
        lines.append(
            f"| {_LESSON_LABELS[lesson.index]} | {lower} "
            f"| {lesson.upper} | {lesson.lower_element} "
            f"| {lesson.upper_element} | {relation} |"
        )
    lines.append("")
    return lines


def _section_transmissions(chart: LiurenChart) -> list[str]:
    lines = ["## 5. 三伝", ""]
    t = chart.transmissions
    if t.partial:
        lines.append(
            f"- 採用した法: **{t.method}** (一部未確定・partial)"
        )
    else:
        lines.append(f"- 採用した法: **{t.method}** [{TAG_CALC}]")
    for label, value in (
        ("初伝", t.initial), ("中伝", t.middle), ("末伝", t.final)
    ):
        if value is not None:
            lines.append(f"- {label}: **{value}**")
        else:
            lines.append(
                f"- {label}: 判定不能 [{TAG_UNKNOWN}] "
                "(本仕様の確定範囲外のため未確定とする)"
            )
    if t.shehai_simplified:
        lines.append(
            "- 涉害法は克の深さの完全な計算規則が本仕様で確定して"
            "いないため、孟→仲→季の順で候補を選ぶ**簡易規則**で"
            "解決した (完全な深さ計算ではない)"
        )
    if t.notes:
        lines.append("- 根拠:")
        for note in t.notes:
            lines.append(f"  - {note}")
    lines.append("")
    return lines


def _section_generals(chart: LiurenChart) -> list[str]:
    lines = ["## 6. 十二天将", ""]
    g = chart.generals
    day_night = "昼課" if g.is_day else "夜課"
    lines.append(
        f"- 貴人: 日干と昼夜 ({day_night}) から地盤の "
        f"**{BRANCHES[g.guiren_branch_index]}** に置く "
        f"(プロファイル: {g.guiren_profile}) [{TAG_CALC}]"
    )
    lines.append(
        f"- 配置方向: 貴人の位置により **{g.direction}** に、貴人→螣蛇→"
        "朱雀→六合→勾陳→青龍→天空→白虎→太常→玄武→太陰→天后 の順で"
        "配置する"
    )
    lines.append("")
    lines.append("| 地盤 | 上神 | 天将 |")
    lines.append("|---|---|---|")
    for pos in range(12):
        lines.append(
            f"| {BRANCHES[pos]} | {g.heaven_by_position[pos]} "
            f"| {g.by_position[pos]} |"
        )
    lines.append("")
    return lines


def _section_unresolved(chart: LiurenChart) -> list[str]:
    lines = ["## 7. 入力の不確実性と判定不能の一覧", ""]
    items: list[str] = []

    def add(item: str) -> None:
        if item not in items:
            items.append(item)

    if chart.is_candidate:
        add(
            "出生時刻が不明なため、この盤は 12 時支の候補盤の一つ"
            "(候補分析) であり、確定した盤ではない"
        )
    t = chart.transmissions
    if t.partial:
        missing = [
            label
            for label, value in (
                ("中伝", t.middle), ("末伝", t.final)
            )
            if value is None
        ]
        if t.initial is None:
            missing.insert(0, "初伝")
        add(
            f"三伝 ({t.method}) は partial: "
            f"{'・'.join(missing)}が本仕様の確定範囲外のため未確定"
            "(推測で補完しない)"
        )
    if t.shehai_simplified:
        add(
            "涉害法は簡易規則 (孟→仲→季) で解決したものであり、"
            "完全な深さ計算ではない"
        )
    if items:
        for item in items:
            lines.append(f"- {item}")
    else:
        lines.append("- (なし)")
    lines.append("")
    return lines


def _section_out_of_scope(number: int) -> list[str]:
    lines = [f"## {number}. 未確定・対象外の一覧", ""]
    for item in _UNRESOLVED_ITEMS:
        lines.append(f"- {item}")
    lines.append("")
    return lines


def render_liuren_report(
    chart: LiurenChart,
    birth_date: date | None = None,
    birth_time: time | None = None,
    config: MeijutsuConfig | None = None,
) -> str:
    """組み立て済みの六壬盤から構造化レポート (Markdown) を作る。

    build_liuren_plate で直接組み立てた盤 (検証用のゴールデン盤など)
    にも使えるよう、盤そのものを入力に取る。解釈の prose (占断) は
    生成しない。
    """
    config = config or MeijutsuConfig()
    day_label = chart.day_pillar or f"{chart.day_stem}{chart.day_branch}"
    if birth_date is not None and birth_time is not None:
        title = (
            f"# 大六壬レポート "
            f"{birth_date.year}-{birth_date.month:02d}-{birth_date.day:02d} "
            f"{birth_time.hour:02d}:{birth_time.minute:02d} "
            f"({day_label}日・{chart.hour_branch}時)"
        )
    elif birth_date is not None:
        title = (
            f"# 大六壬レポート "
            f"{birth_date.year}-{birth_date.month:02d}-{birth_date.day:02d} "
            f"({day_label}日・{chart.hour_branch}時)"
        )
    else:
        title = (
            f"# 大六壬レポート "
            f"({day_label}日・{chart.yuejiang_branch}将・"
            f"{chart.hour_branch}時)"
        )
    lines: list[str] = [title, ""]
    lines.extend(_section_input(chart, birth_date, birth_time, config))
    lines.extend(_section_yuejiang(chart))
    lines.extend(_section_plate(chart))
    lines.extend(_section_lessons(chart))
    lines.extend(_section_transmissions(chart))
    lines.extend(_section_generals(chart))
    lines.extend(_section_unresolved(chart))
    lines.extend(_section_out_of_scope(8))
    return "\n".join(lines)


def build_liuren_candidates_report(
    birth_date: date,
    config: MeijutsuConfig | None = None,
) -> str:
    """出生時刻不明時の候補分析レポート (Markdown) を組み立てる。

    天地盤は成立しないため、正午などで代用せず 12 時支の候補盤を
    列挙して分離する。候補分析は標準方式ではない。
    """
    config = config or MeijutsuConfig()
    charts = enumerate_liuren_candidates(birth_date, config)
    title = (
        f"# 大六壬レポート "
        f"{birth_date.year}-{birth_date.month:02d}-{birth_date.day:02d} "
        f"時刻不明 (候補分析)"
    )
    lines: list[str] = [title, ""]
    lines.extend(["## 1. 入力と使用プロファイル", ""])
    lines.append(
        f"- 生年月日: {birth_date.year}-{birth_date.month:02d}-"
        f"{birth_date.day:02d}"
    )
    lines.append("- 出生時刻: 不明")
    lines.append(
        "- 出生時刻が不明なため天地盤は成立しない。正午などで代用せず、"
        "12 時支それぞれの候補盤を列挙する (候補分析)。候補分析は"
        "標準方式ではなく、確定した盤ではない "
        f"[{TAG_CAND}]"
    )
    lines.append(
        "- 貴人プロファイル: 通行俗例 (liuren_guiren_profile = "
        f"\"{config.liuren_guiren_profile}\")"
    )
    lines.append(
        "- 昼夜の境界: 卯酉 (liuren_day_night_boundary = "
        f"\"{config.liuren_day_night_boundary}\")"
    )
    lines.append(
        "- 貴人の『星歴考原』系定法 (kaoyuan) と昼夜の日出・日没方式 "
        "(sunrise_sunset) は未実装であり、選択された場合は明示的に"
        "拒否される"
    )
    lines.append("")
    lines.extend(["## 2. 候補盤の一覧 (12 時支)", ""])
    lines.append(
        "| 時支 | 時柱 | 月将 | 採用した法 | 初伝 | 中伝 | 末伝 "
        "| 貴人の位置 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for chart in charts:
        t = chart.transmissions

        def _v(value: str | None) -> str:
            return value if value is not None else f"判定不能 [{TAG_UNKNOWN}]"

        lines.append(
            f"| {chart.candidate_hour_branch} | {chart.hour_pillar} "
            f"| {chart.yuejiang_name} ({chart.yuejiang_branch}) "
            f"| {t.method} | {_v(t.initial)} | {_v(t.middle)} "
            f"| {_v(t.final)} "
            f"| {BRANCHES[chart.generals.guiren_branch_index]} |"
        )
    lines.append("")
    lines.extend(_section_out_of_scope(3))
    return "\n".join(lines)


def build_liuren_report(
    birth_date: date,
    birth_time: time | None = None,
    config: MeijutsuConfig | None = None,
) -> str:
    """大六壬の構造化レポート (Markdown) を組み立てる。

    解釈の prose (占断) は生成しない。出生時刻が不明な場合は
    候補分析のレポートを返す (時刻を代用しない)。
    """
    config = config or MeijutsuConfig()
    if birth_time is None:
        return build_liuren_candidates_report(birth_date, config)
    chart = build_liuren_chart(birth_date, birth_time, config)
    return render_liuren_report(chart, birth_date, birth_time, config)


# 別名 (他モジュールのレポートと同じ命名)
generate_liuren_report = build_liuren_report
build_liuren_markdown_report = build_liuren_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.liuren.report",
        description="大六壬の構造化レポート (Markdown) を生成する",
    )
    parser.add_argument(
        "birth_date", help="生年月日 (YYYY-MM-DD、グレゴリオ暦)"
    )
    parser.add_argument(
        "--hour", type=int, default=None,
        help="出生時刻の時 (0〜23)。省略時は出生時刻不明として"
             "候補分析のレポートを出す",
    )
    parser.add_argument(
        "--minute", type=int, default=0, help="出生時刻の分 (初期値 0)"
    )
    parser.add_argument(
        "--second", type=int, default=0, help="出生時刻の秒 (初期値 0)"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth = date.fromisoformat(args.birth_date)
    except ValueError as e:
        print(
            f"入力形式エラー: {e} (日付は YYYY-MM-DD)", file=sys.stderr
        )
        return 2
    if args.hour is not None and not (0 <= args.hour <= 23):
        print(
            "入力形式エラー: --hour は 0〜23 で指定してください",
            file=sys.stderr,
        )
        return 2
    if not (0 <= args.minute <= 59) or not (0 <= args.second <= 59):
        print(
            "入力形式エラー: --minute / --second は 0〜59 で"
            "指定してください",
            file=sys.stderr,
        )
        return 2
    birth_time = (
        time(args.hour, args.minute, args.second)
        if args.hour is not None
        else None
    )
    print(build_liuren_report(birth, birth_time, MeijutsuConfig()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "build_liuren_candidates_report",
    "build_liuren_markdown_report",
    "build_liuren_report",
    "generate_liuren_report",
    "main",
    "render_liuren_report",
]
