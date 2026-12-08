"""奇門遁甲 (時家転盤) の構造化レポート生成 (Phase 35。河洛命理側
karaku/report.py などの作法を踏襲)。

位置づけ:
- 本モジュールは奇門遁甲エンジン (chart.py の時家転盤と『奇門旨帰』系
  命理レイヤー) の結果を、人間が読める日本語の構造化レポート
  (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付けを文章で創作しない。局数・
  宮・星・門・神の値と判定過程 (節気・符頭・元の決定、値符・値使の
  移動) は出すが、解釈の prose (占断) は仕様に無いので書かない。

確度表示の原則 (他命術のレポートと共通):
- レポート内の項目に「確定 (計算) ／候補／判定不能」の区別を付ける。
  - 確定 (計算): 採用した設定プロファイルの下での決定的計算の結果。
  - 候補: 出生時刻不明時に列挙する候補盤 (候補分析)。
  - 判定不能: 入力欠落や規則の未確定のためエンジンが返せないもの。
    推測で埋めず、「入力の不確実性と判定不能の一覧」に明示する。

奇門遁甲固有の注意 (落としてはならない):
- 定局方式の初期値は拆補法 (節気の交代の実瞬間を境界とする)。
  置閏法は方式として存在するが境界規則が典籍で割れるため未実装で
  あり、設定で選ばれた場合は明示的に拒否される (推測で実装しない)。
- 命理レイヤーは清末『奇門旨帰』の推命総法に基づく後期古典の派生
  体系であり、奇門本来の占事・方位の用法とは分離して扱う。
  『奇門旨帰』の本命識別と現代諸流派の命宮定義が同一とは限らない。
- 年干が甲の場合、甲は地盤の九干に現れない (六儀に隠れる) ため、
  本命の位置は判定不能として保持する (他の干で代用しない)。

入力欠落への対処:
- 出生時刻が不明な場合、時家盤は成立しない。正午などで代用せず、
  12 時支の候補盤を列挙する「候補分析」のレポートとして分離する
  (候補分析は標準方式ではない)。

使い方 (CLI):
    python -m meijutsu_engine.qimen.report 1990-03-24 --hour 10 \
        --minute 30
    python -m meijutsu_engine.qimen.report 1990-03-24
        (--hour 省略 = 出生時刻不明として候補分析のレポート)
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, time

from ..config import MeijutsuConfig
from .chart import (
    QimenChart,
    build_qimen_chart,
    enumerate_qimen_candidates,
)
from .constants import (
    DOOR_HOME,
    PALACE_NAMES,
    PALACES_NUMERIC,
    STAR_HOME,
    UPPER_YUAN_JU,
)

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補"
TAG_UNKNOWN = "判定不能"

_KANJI_NUMERALS = "一二三四五六七八九"

# 未確定・対象外 (レポート共通)。エンジンの残件と対応させる。
_UNRESOLVED_ITEMS = (
    "置閏法 (qimen_ju_method = \"zhiyun\"): 方式として存在するが"
    "境界規則 (閏を置く位置) が典籍で割れるため未実装。プロファイル名"
    "だけ登録し、選択された場合は明示的に拒否する (推測で実装しない)",
    "飛盤: 未実装 (本実装は転盤のみ)",
    "八神の異説: 勾陳・朱雀を使う異説は未実装",
    "命理レイヤーの他プロファイル: 現代諸流派の命宮定義は未実装"
    "(『奇門旨帰』系のみ収録)",
    "解釈の prose (占断): 生成しない",
)


def _palace_label(palace: int) -> str:
    """宮の表示名 (例: 1 -> 坎一宮)。"""
    return f"{PALACE_NAMES[palace]}{_KANJI_NUMERALS[palace - 1]}宮"


def _section_input(
    chart: QimenChart,
    birth_date: date | None,
    birth_time: time | None,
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
    lines.append(f"- 時柱: {chart.hour_pillar} (年干: {chart.year_stem})")
    if chart.is_candidate:
        lines.append(
            f"- この盤は候補分析の一つ (時支 = "
            f"{chart.candidate_hour_branch}) であり、標準方式の盤では"
            f"ない [{TAG_CAND}]"
        )
    lines.append(
        "- 定局方式: 拆補法 (qimen_ju_method = "
        f"\"{chart.ju_info.ju_method}\")。節気の交代の実瞬間を境界とする"
    )
    lines.append(
        "- 置閏法 (qimen_ju_method = \"zhiyun\") は未実装であり、"
        "選択された場合は明示的に拒否される"
    )
    lines.append(
        "- 命理プロファイル: 『奇門旨帰』系 "
        f"(qimen_mingli_profile = \"{chart.mingli.profile}\")"
    )
    lines.append(
        f"- 節気バックエンド: {chart.ju_info.solar_term_backend}"
    )
    for note in chart.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")
    return lines


def _section_ju(chart: QimenChart) -> list[str]:
    lines = ["## 2. 局数の判定過程 (節気・符頭・元)", ""]
    ju = chart.ju_info
    lines.append(
        f"- 節気: 出生瞬間は **{ju.term}** の期間に入っている "
        f"({ju.term} の開始瞬間: "
        f"{ju.term_instant.year}-{ju.term_instant.month:02d}-"
        f"{ju.term_instant.day:02d} "
        f"{ju.term_instant.hour:02d}:{ju.term_instant.minute:02d})"
    )
    if ju.dun == "陽遁":
        lines.append(
            "- 陰陽遁: 冬至以後は陽遁のため **陽遁** とする"
        )
    else:
        lines.append(
            "- 陰陽遁: 夏至以後は陰遁のため **陰遁** とする"
        )
    lines.append(
        f"- 符頭: 出生日が属する 5 日ブロックの符頭は **{ju.futou_pillar}** "
        f"(出生日は符頭から {ju.days_since_futou} 日目)"
    )
    lines.append(f"- 元: 符頭 {ju.futou_pillar} の属する **{ju.yuan}**")
    upper = UPPER_YUAN_JU[ju.term]
    if ju.yuan == "上元":
        derivation = f"{ju.term} の上元局 {upper} をそのまま使う"
    else:
        step = "+6" if ju.dun == "陽遁" else "-6"
        offset = ("上元", "中元", "下元").index(ju.yuan)
        derivation = (
            f"{ju.term} の上元局 {upper} から、{ju.dun}のため {step} "
            f"ずつ {offset} 段進めて 9 で循環させる"
        )
    lines.append(f"- 局数の導出: {derivation}")
    lines.append(f"- 局数: **{ju.dun}{ju.ju}局** [{TAG_CALC}]")
    lines.append("")
    return lines


def _section_earth_plate(chart: QimenChart) -> list[str]:
    lines = ["## 3. 地盤", ""]
    lines.append(
        "- 洛書九宮に九干 (戊・己・庚・辛・壬・癸・丁・丙・乙) を局数の"
        "宮から、陽遁は宮番号の昇順・陰遁は降順に配置する"
    )
    lines.append("")
    lines.append("| 宮 | 地盤干 | 本位の九星 | 本位の八門 |")
    lines.append("|---|---|---|---|")
    for palace in PALACES_NUMERIC:
        door = DOOR_HOME.get(palace)
        door_text = door if door is not None else "― (門なし)"
        lines.append(
            f"| {_palace_label(palace)} | {chart.earth_plate[palace]} "
            f"| {STAR_HOME[palace]} | {door_text} |"
        )
    lines.append("")
    return lines


def _section_heaven_plate(chart: QimenChart) -> list[str]:
    lines = ["## 4. 値符・値使と天盤 (九星・天盤干・八門・八神)", ""]
    lines.append(
        f"- 旬: 時柱 {chart.hour_pillar} は **{chart.xun_name}** に属し、"
        f"旬首の六儀 (甲が隠れる干) は **{chart.xun_rigi}**"
    )
    lines.append(
        f"- 値符: 旬首六儀 {chart.xun_rigi} が地盤の "
        f"{_palace_label(chart.zhifu_origin_palace)} にあるため、その宮の"
        f"本位の九星 **{chart.zhifu_star}** が値符。時干 "
        f"{chart.hour_stem} が地盤にある "
        f"{_palace_label(chart.zhifu_palace)} へ移る [{TAG_CALC}]"
    )
    if chart.zhifu_parasitic:
        lines.append(
            "- 寄宮: 旬首六儀が中五宮にあるため、値符の天禽は坤二宮の"
            "天芮に寄せて同行させた"
        )
    lines.append(
        f"- 値使: 起点は {_palace_label(chart.zhishi_origin_palace)} の"
        f"本位の八門 **{chart.zhishi_door}**。旬首の地支から時支まで "
        f"{chart.zhishi_steps} 歩進めて "
        f"{_palace_label(chart.zhishi_palace)} に置く [{TAG_CALC}]"
    )
    if chart.zhishi_center_diverted:
        lines.append(
            "- 値使の歩行が中五宮に当たったため、坤二宮に寄せた"
        )
    lines.append(
        "- 八神: 値符の宮から 値符・螣蛇・太陰・六合・白虎・玄武・"
        "九地・九天 の順に、陽遁は外周の昇順・陰遁は降順に配置する"
    )
    lines.append("")
    stars_at: dict[int, list[str]] = {p: [] for p in PALACES_NUMERIC}
    for star, palace in chart.star_positions.items():
        stars_at[palace].append(star)
    doors_at = {palace: door for door, palace in chart.door_positions.items()}
    gods_at = {palace: god for god, palace in chart.god_positions.items()}
    lines.append("| 宮 | 地盤干 | 天盤干 | 九星 | 八門 | 八神 |")
    lines.append("|---|---|---|---|---|---|")
    for palace in PALACES_NUMERIC:
        stars = "・".join(stars_at[palace]) if stars_at[palace] else "―"
        door = doors_at.get(palace)
        door_text = door if door is not None else "― (門なし)"
        god = gods_at.get(palace)
        god_text = god if god is not None else "―"
        lines.append(
            f"| {_palace_label(palace)} | {chart.earth_plate[palace]} "
            f"| {chart.heaven_plate[palace]} | {stars} | {door_text} "
            f"| {god_text} |"
        )
    lines.append("")
    return lines


def _section_mingli(chart: QimenChart) -> list[str]:
    lines = ["## 5. 命理レイヤー (年干 = 命主、『奇門旨帰』系)", ""]
    lines.append(
        "- 位置づけ: 清末『奇門旨帰』の推命総法に基づく後期古典の派生"
        "体系であり、奇門本来の占事・方位の用法とは分離して扱う。"
        "旺相休囚や格局の総合判断は行わず、関係の事実抽出までとする"
    )
    m = chart.mingli
    lines.append(
        f"- 命主: 年干 **{m.life_stem}** (五行: {m.life_element}) "
        f"[{TAG_CALC}]"
    )
    if m.life_palace is not None:
        lines.append(
            f"- 本命宮: 年干 {m.life_stem} が地盤にある "
            f"**{_palace_label(m.life_palace)}** "
            f"[{TAG_CALC}]"
        )
    else:
        lines.append(f"- 本命宮: 判定不能 [{TAG_UNKNOWN}]")
        if m.life_palace_note:
            lines.append(f"  - 理由: {m.life_palace_note}")
    lines.append(
        "- 『奇門旨帰』の本命識別と現代諸流派の命宮定義が同一とは"
        "限らないため、プロファイルとして分離している"
    )
    lines.append("")
    lines.append("| 宮 | 地盤干 | 五行 | 命主との関係 (六親) |")
    lines.append("|---|---|---|---|")
    for rel in m.relations:
        lines.append(
            f"| {_palace_label(rel.palace)} | {rel.earth_stem} "
            f"| {rel.element} | {rel.relation} |"
        )
    lines.append("")
    return lines


def _section_unresolved(chart: QimenChart) -> list[str]:
    lines = ["## 6. 入力の不確実性と判定不能の一覧", ""]
    items: list[str] = []

    def add(item: str) -> None:
        if item not in items:
            items.append(item)

    if chart.is_candidate:
        add(
            "出生時刻が不明なため、この盤は 12 時支の候補盤の一つ"
            "(候補分析) であり、確定した盤ではない"
        )
    if chart.mingli.life_palace is None:
        note = chart.mingli.life_palace_note or "年干が地盤に現れない"
        add(f"本命宮は判定不能: {note}")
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


def render_qimen_report(
    chart: QimenChart,
    birth_date: date | None = None,
    birth_time: time | None = None,
) -> str:
    """組み立て済みの奇門盤から構造化レポート (Markdown) を作る。

    build_qimen_plate で直接組み立てた盤 (検証用のゴールデン盤など)
    にも使えるよう、盤そのものを入力に取る。解釈の prose (占断) は
    生成しない。
    """
    ju = chart.ju_info
    if birth_date is not None and birth_time is not None:
        title = (
            f"# 奇門遁甲レポート "
            f"{birth_date.year}-{birth_date.month:02d}-{birth_date.day:02d} "
            f"{birth_time.hour:02d}:{birth_time.minute:02d} "
            f"({ju.dun}{ju.ju}局・時柱 {chart.hour_pillar})"
        )
    elif birth_date is not None:
        title = (
            f"# 奇門遁甲レポート "
            f"{birth_date.year}-{birth_date.month:02d}-{birth_date.day:02d} "
            f"({ju.dun}{ju.ju}局・時柱 {chart.hour_pillar})"
        )
    else:
        title = (
            f"# 奇門遁甲レポート "
            f"({ju.dun}{ju.ju}局・時柱 {chart.hour_pillar})"
        )
    lines: list[str] = [title, ""]
    lines.extend(_section_input(chart, birth_date, birth_time))
    lines.extend(_section_ju(chart))
    lines.extend(_section_earth_plate(chart))
    lines.extend(_section_heaven_plate(chart))
    lines.extend(_section_mingli(chart))
    lines.extend(_section_unresolved(chart))
    lines.extend(_section_out_of_scope(7))
    return "\n".join(lines)


def build_qimen_candidates_report(
    birth_date: date,
    config: MeijutsuConfig | None = None,
) -> str:
    """出生時刻不明時の候補分析レポート (Markdown) を組み立てる。

    時家盤は成立しないため、正午などで代用せず 12 時支の候補盤を
    列挙して分離する。候補分析は標準方式ではない。
    """
    config = config or MeijutsuConfig()
    charts = enumerate_qimen_candidates(birth_date, config)
    title = (
        f"# 奇門遁甲レポート "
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
        "- 出生時刻が不明なため時家盤は成立しない。正午などで代用せず、"
        "12 時支それぞれの候補盤を列挙する (候補分析)。候補分析は"
        "標準方式ではなく、確定した盤ではない "
        f"[{TAG_CAND}]"
    )
    lines.append(
        "- 定局方式: 拆補法 (qimen_ju_method = "
        f"\"{config.qimen_ju_method}\")。節気の交代の実瞬間を境界とする"
    )
    lines.append(
        "- 置閏法 (qimen_ju_method = \"zhiyun\") は未実装であり、"
        "選択された場合は明示的に拒否される"
    )
    lines.append(
        "- 命理プロファイル: 『奇門旨帰』系 "
        f"(qimen_mingli_profile = \"{config.qimen_mingli_profile}\")"
    )
    lines.append("")
    lines.extend(["## 2. 候補盤の一覧 (12 時支)", ""])
    lines.append(
        "| 時支 | 時柱 | 遁 | 元 | 局数 | 値符 | 値使 | 本命宮 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for chart in charts:
        ju = chart.ju_info
        if chart.mingli.life_palace is not None:
            life = _palace_label(chart.mingli.life_palace)
        else:
            life = f"判定不能 [{TAG_UNKNOWN}]"
        lines.append(
            f"| {chart.candidate_hour_branch} | {chart.hour_pillar} "
            f"| {ju.dun} | {ju.yuan} | {ju.ju} "
            f"| {chart.zhifu_star} ({_palace_label(chart.zhifu_palace)}) "
            f"| {chart.zhishi_door} ({_palace_label(chart.zhishi_palace)}) "
            f"| {life} |"
        )
    lines.append("")
    lines.extend(_section_out_of_scope(3))
    return "\n".join(lines)


def build_qimen_report(
    birth_date: date,
    birth_time: time | None = None,
    config: MeijutsuConfig | None = None,
) -> str:
    """奇門遁甲の構造化レポート (Markdown) を組み立てる。

    解釈の prose (占断) は生成しない。出生時刻が不明な場合は
    候補分析のレポートを返す (時刻を代用しない)。
    """
    config = config or MeijutsuConfig()
    if birth_time is None:
        return build_qimen_candidates_report(birth_date, config)
    chart = build_qimen_chart(birth_date, birth_time, config)
    return render_qimen_report(chart, birth_date, birth_time)


# 別名 (他モジュールのレポートと同じ命名)
generate_qimen_report = build_qimen_report
build_qimen_markdown_report = build_qimen_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.qimen.report",
        description="奇門遁甲の構造化レポート (Markdown) を生成する",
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
    print(build_qimen_report(birth, birth_time, MeijutsuConfig()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "build_qimen_candidates_report",
    "build_qimen_markdown_report",
    "build_qimen_report",
    "generate_qimen_report",
    "main",
    "render_qimen_report",
]
