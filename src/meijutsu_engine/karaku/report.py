"""河洛命理 (河洛理数) の構造化レポート生成 (Phase 31。四柱推命側
report.py・数秘術側 numerology/report.py などの作法を踏襲)。

位置づけ:
- 本モジュールは河洛命理エンジン (chart.py の基本命盤と判断材料、
  timeline.py の河洛式の大運) の結果を、人間が読める日本語の
  構造化レポート (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付けを文章で創作しない。卦・数・
  爻の値と計算過程 (数の内訳・還元の過程・元堂の数え方・後天卦への
  変換手順) は出すが、卦辞・爻辞の本文は収録せず、解釈の prose
  (占断) は仕様に無いので書かない。

確度表示の原則 (他命術のレポートと共通):
- レポート内の項目に「確定 (計算) ／候補／判定不能」の区別を付ける。
  - 確定 (計算): 採用した設定プロファイルの下での決定的計算の結果。
  - 候補: 性別不明などで一意に決まらない場合に併記する候補。
  - 判定不能: 入力欠落や規則の未確定のためエンジンが返せないもの。
    推測で埋めず、「入力の不確実性と判定不能の一覧」に明示する。

河洛命理固有の注意 (落としてはならない):
- 『河洛理数』は伝・陳摶撰／邵雍述と表示されるが、宋代成立は文献
  学的に確定していない (現存する早い版本は 1632 年序刊)。伝統的
  帰属と文献学的な成立は分けて扱う。
- 大運の配列順は 1988 年の実務書 (張耀文・佐藤六龍『河洛理数
  推命術』) 系の説明に基づく実装であり、原典の全例との照合は
  未了である。巻 7 の四柱推命式の大運 (三日一歳法) は別系統であり
  混ぜない。

入力欠落への対処:
- 出生時刻が不明な場合: 天数・地数は確定できず、先天卦・元堂・
  後天卦・大運は判定不能とする。年月日の三柱分の部分集計と、
  時刻に依存しない判断材料 (五命・元気・化工) だけを報告する
  (正午などで代用しない)。
- 性別が不明な場合: 先天卦は候補を併記し、元堂・後天卦・大運は
  判定しない。
- 純乾・純坤の元堂と三至尊卦の後天卦変換は、規則の対応が未確定の
  ため判定不能として明示する (通常の数え方・変換で代用しない)。

使い方 (CLI):
    python -m meijutsu_engine.karaku.report 1984-03-27 --hour 8 \
        --gender male
    python -m meijutsu_engine.karaku.report 1984-03-27 --gender female
        (時刻省略 = 出生時刻不明として部分計算のみ)
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from ..config import MeijutsuConfig
from ..constants import BRANCHES
from .chart import (
    STATUS_CANDIDATES,
    STATUS_DETERMINED,
    Hexagram,
    KarakuChart,
    KarakuChartInput,
    ReductionResult,
    TrigramResolution,
    compute_karaku_chart,
    line_name,
)
from .constants import LUOSHU_CENTER_NUMBER
from .timeline import KarakuTimeline, build_karaku_timeline

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補"
TAG_UNKNOWN = "判定不能"

_GENDER_LABELS = {"male": "男性", "female": "女性", None: "不明"}

# 未確定・対象外 (レポート共通)。エンジンの残件と対応させる。
_UNRESOLVED_ITEMS = (
    "純乾・純坤の元堂: 男女と冬至・夏至前後で変わる特別規則が必要だが"
    "詳細が未確定のため判定不能として保持する (推測で数えない)",
    "三至尊卦 (坎為水・水雷屯・水山蹇) の後天卦変換: 元堂が第 5 爻"
    "または上爻の場合に出生月の陰陽で変換が変わる規則があるが、対応が"
    "未確定のため判定不能とする (要原本照合。通常変換で代用しない)",
    "元気の辛に対応する部分: 原典の電子テキストに曖昧さがあるため"
    "未確認とし、対応表に収録しない。仕様に挙がっていない辰・巳も"
    "未収録とする",
    "化工の季月 18 日の補足規則: 境界詳細が未確定のため未実装",
    "流年卦・流月卦: 方式が複数あり確定できないため未実装",
    "巻 7 に収録された四柱推命式の大運 (三日一歳法): 別系統のため"
    "対象外とし、河洛式の大運とは混ぜない (実装もしない)",
    "大運の配列順: 1988 年の実務書 (張耀文・佐藤六龍『河洛理数"
    "推命術』) 系の説明に基づく実装であり、原典との全例照合は未了",
    "還元の境界例 (21 など): 原典の電子テキストに誤読の疑いがあり、"
    "影印本との照合が残件 (手続き自体は仕様どおりに適用する)",
    "卦辞・爻辞の本文: 収録しない (六十四卦の名称と番号の対応まで)",
    "解釈の prose (占断): 生成しない",
)


def _tag(status: str) -> str:
    if status == STATUS_DETERMINED:
        return TAG_CALC
    if status == STATUS_CANDIDATES:
        return TAG_CAND
    return TAG_UNKNOWN


def _hexagram_lines_text(hexa: Hexagram) -> list[str]:
    """六爻を上爻から初爻の順に表示する行を作る。"""
    rows = []
    for position in range(6, 0, -1):
        is_yang = hexa.lines[position - 1] == 1
        bar = "⚊ 陽爻" if is_yang else "⚋ 陰爻"
        rows.append(f"  - 第{position}爻 ({line_name(position, is_yang)}): {bar}")
    return rows


def _reduction_text(label: str, red: ReductionResult) -> str:
    if len(red.trace) > 1:
        process = (
            " → ".join(str(v) for v in red.trace)
            + f" (基準 {red.base} を繰り返し引いて基準以下にする)"
        )
    else:
        process = f"{red.original} (基準 {red.base} 以下、そのまま)"
    return (
        f"- {label}: {process} → 残り {red.remainder} の一の位 "
        f"(0 なら十の位) を取り **{red.digit}**"
    )


def _resolution_text(
    label: str, res: TrigramResolution, chart: KarakuChart
) -> list[str]:
    """還元した数から八卦への変換 (五数寄宮の判定材料を含む)。"""
    lines = [f"- {label}の数 {res.digit}:"]
    if not res.via_kigu:
        lines.append(
            f"  - 洛書の対応により **{res.trigram}** [{_tag(res.status)}]"
        )
        return lines
    gender_label = _GENDER_LABELS[chart.gender]
    yang_label = "陽" if chart.year_stem_is_yang else "陰"
    lines.append(
        f"  - 数が {LUOSHU_CENTER_NUMBER} (中宮) のため五数寄宮で処理する。"
        f"判定材料: 三元 = {chart.sangen}、年干の陰陽 = {yang_label}、"
        f"性別 = {gender_label}"
    )
    if res.trigram is not None:
        lines.append(f"  - 寄宮先: **{res.trigram}** [{_tag(res.status)}]")
    else:
        joined = "・".join(res.candidates)
        lines.append(
            f"  - 性別が不明なため寄宮先を一意に決められず、候補を併記する: "
            f"{joined} [{_tag(res.status)}]"
        )
    return lines


def _section_input(chart: KarakuChart) -> list[str]:
    lines = ["## 1. 入力と使用プロファイル", ""]
    if chart.time_known:
        time_text = (
            f"{chart.hour:02d}:{chart.minute:02d}:{chart.second:02d}"
        )
    else:
        time_text = "不明 (時柱なし。三柱分の部分計算のみ)"
    lines.append(
        f"- 生年月日: {chart.year}-{chart.month:02d}-{chart.day:02d}"
    )
    lines.append(f"- 出生時刻: {time_text}")
    lines.append(f"- 性別: {_GENDER_LABELS[chart.gender]}")
    lines.append(f"- 計算プロファイル: {chart.profile} (原典系)")
    lines.append(f"- 三元: {chart.sangen}")
    for note in chart.notes:
        lines.append(f"- 典拠上の注意: {note}")
    lines.append("")
    return lines


def _section_numbers(chart: KarakuChart) -> list[str]:
    lines = ["## 2. 四柱と数の内訳", ""]
    bazi = chart.bazi_chart
    pillars = [
        ("年柱", bazi.year_pillar),
        ("月柱", bazi.month_pillar),
        ("日柱", bazi.day_pillar),
    ]
    if bazi.hour_pillar is not None:
        pillars.append(("時柱", bazi.hour_pillar))
    lines.append("| 柱 | 干支 | 天干 → 洛書の数 | 地支 → 河図の数 (生数・成数) |")
    lines.append("|---|---|---|---|")
    stem_by_pillar = {e.pillar: e for e in chart.breakdown.stem_entries}
    branch_by_pillar = {e.pillar: e for e in chart.breakdown.branch_entries}
    for label, pillar in pillars:
        se = stem_by_pillar[label]
        be = branch_by_pillar[label]
        lines.append(
            f"| {label} | {pillar.name} | {se.stem} → {se.number} "
            f"| {be.branch} → ({be.numbers[0]}, {be.numbers[1]}) |"
        )
    lines.append("")
    bd = chart.breakdown
    all_numbers = "・".join(str(n) for n in bd.all_numbers)
    odd = [n for n in bd.all_numbers if n % 2 == 1]
    even = [n for n in bd.all_numbers if n % 2 == 0]
    lines.append(f"- 全数値 ({len(bd.all_numbers)} 個): {all_numbers}")
    lines.append(
        f"- 天数 (奇数の合計): {' + '.join(map(str, odd))} = **{bd.tian_shu}**"
    )
    lines.append(
        f"- 地数 (偶数の合計): {' + '.join(map(str, even))} = **{bd.di_shu}**"
    )
    if bd.partial:
        lines.append(
            "- 出生時刻が不明なため、以上は年月日の三柱分の**部分集計**であり、"
            "天数・地数は確定しない。還元と先天卦は判定不能とする "
            f"[{TAG_UNKNOWN}]"
        )
    else:
        assert chart.tian_reduction is not None
        assert chart.di_reduction is not None
        lines.append(_reduction_text("天数の還元", chart.tian_reduction))
        lines.append(_reduction_text("地数の還元", chart.di_reduction))
    lines.append("")
    return lines


def _section_senten(chart: KarakuChart) -> list[str]:
    lines = ["## 3. 先天卦", ""]
    if chart.tian_resolution is not None and chart.di_resolution is not None:
        lines.extend(_resolution_text("天数側", chart.tian_resolution, chart))
        lines.extend(_resolution_text("地数側", chart.di_resolution, chart))
    yang_label = "陽" if chart.year_stem_is_yang else "陰"
    if chart.gender is None:
        lines.append(
            f"- 上下の決定: 年干は{yang_label}だが性別が不明なため、"
            "「陽男・陰女は天数側を上卦・地数側を下卦、陰男・陽女は逆」"
            "の規則を両方向に適用し、候補を併記する"
        )
    else:
        positive = (chart.year_stem_is_yang and chart.gender == "male") or (
            not chart.year_stem_is_yang and chart.gender == "female"
        )
        gender_label = _GENDER_LABELS[chart.gender]
        if positive:
            lines.append(
                f"- 上下の決定: {yang_label}年・{gender_label}のため、"
                "天数側を上卦・地数側を下卦とする"
            )
        else:
            lines.append(
                f"- 上下の決定: {yang_label}年・{gender_label}のため、"
                "地数側を上卦・天数側を下卦とする (上下を逆にする)"
            )
    if chart.senten is not None:
        senten = chart.senten
        lines.append(
            f"- 先天卦: **{senten.name}** (第 {senten.number} 卦、"
            f"上卦 = {senten.upper}・下卦 = {senten.lower}) "
            f"[{_tag(chart.senten_status)}]"
        )
        lines.extend(_hexagram_lines_text(senten))
    elif chart.senten_candidates:
        lines.append(f"- 先天卦: 候補を併記する [{_tag(chart.senten_status)}]")
        for cand in chart.senten_candidates:
            lines.append(
                f"  - 候補: {cand.name} (第 {cand.number} 卦、"
                f"上卦 = {cand.upper}・下卦 = {cand.lower})"
            )
        lines.append(
            "- 先天卦が確定しないため、元堂・後天卦・大運は判定しない"
        )
    else:
        lines.append(
            f"- 先天卦: 出生時刻が不明なため判定不能 [{TAG_UNKNOWN}]"
        )
    lines.append("")
    return lines


def _section_gendo(chart: KarakuChart) -> list[str]:
    lines = ["## 4. 元堂", ""]
    gendo = chart.gendo
    if gendo is None:
        lines.append(
            f"- 元堂: 先天卦が確定しないため判定不能 [{TAG_UNKNOWN}]"
        )
        lines.append("")
        return lines
    hour_kind = "陽時" if gendo.hour_is_yang else "陰時"
    target_kind = "陽爻" if gendo.target_is_yang else "陰爻"
    origin = "子時" if gendo.hour_is_yang else "午時"
    assert chart.bazi_chart.hour_pillar is not None
    hour_index = BRANCHES.index(chart.bazi_chart.hour_pillar.branch)
    offset = hour_index if gendo.hour_is_yang else hour_index - 6
    lines.append(
        f"- 出生時辰: {gendo.hour_branch}時 ({hour_kind})。"
        f"{hour_kind}の場合は{origin}を起点 (0 番目) とし、"
        f"{target_kind}を対象として初爻から上爻へ数える。"
        f"{gendo.hour_branch}時は起点から {offset} 番目に当たる"
    )
    target_positions = "・".join(
        f"第{p}爻" for p in gendo.target_positions
    )
    lines.append(
        f"- 対象の{target_kind}の位置: {target_positions} "
        f"({len(gendo.target_positions)} 本)"
    )
    if gendo.sequence:
        sequence = " → ".join(f"第{p}爻" for p in gendo.sequence)
        lines.append(f"- 数え順: {sequence}")
        lines.append(
            f"- 数え順の {offset + 1} 番目 (起点から {offset} 番目) "
            "が元堂になる"
        )
    if gendo.status == STATUS_DETERMINED:
        lines.append(
            f"- 元堂: **第{gendo.position}爻 ({gendo.name})** "
            f"[{_tag(gendo.status)}]"
        )
    else:
        lines.append(f"- 元堂: 判定不能 [{TAG_UNKNOWN}]")
        if gendo.note:
            lines.append(f"  - 理由: {gendo.note}")
    lines.append("")
    return lines


def _section_kouten(chart: KarakuChart) -> list[str]:
    lines = ["## 5. 後天卦", ""]
    kouten = chart.kouten
    if kouten is None:
        lines.append(
            f"- 後天卦: 先天卦が確定しないため判定不能 [{TAG_UNKNOWN}]"
        )
        lines.append("")
        return lines
    if kouten.status != STATUS_DETERMINED or kouten.hexagram is None:
        lines.append(f"- 後天卦: 判定不能 [{TAG_UNKNOWN}]")
        if kouten.note:
            lines.append(f"  - 理由: {kouten.note}")
        lines.append("")
        return lines
    gendo = chart.gendo
    assert gendo is not None and gendo.position is not None
    p = gendo.position
    hexa = kouten.hexagram
    lines.append(
        f"- 変換の手順: 先天卦の元堂 (第{p}爻・{gendo.name}) の爻を反転し、"
        "上下卦を入れ替える。元堂の位置は 3 つ移動する "
        f"(第{p}爻 → 第{kouten.gendo_position}爻)"
    )
    lines.append(
        f"- 後天卦: **{hexa.name}** (第 {hexa.number} 卦、"
        f"上卦 = {hexa.upper}・下卦 = {hexa.lower}) [{_tag(kouten.status)}]"
    )
    lines.append(
        f"- 後天卦における元堂: 第{kouten.gendo_position}爻 "
        f"({kouten.gendo_name})"
    )
    lines.extend(_hexagram_lines_text(hexa))
    lines.append("")
    return lines


def _section_materials(chart: KarakuChart) -> list[str]:
    lines = ["## 6. 判断材料 (五命・元気・化工・五行関係)", ""]
    fl = chart.five_life_result
    lines.append("### 五命")
    lines.append(
        f"- 年干 {fl.year_stem} の五行: {fl.by_stem} / "
        f"年支 {fl.year_branch} の五行: {fl.by_branch}"
    )
    if fl.element is not None:
        lines.append(f"- 五命: **{fl.element}** [{_tag(fl.status)}]")
    else:
        lines.append(
            f"- 五命: 年干と年支で五行が異なるため一意に決めない "
            f"(両方を保持する) [{_tag(fl.status)}]"
        )
        if fl.note:
            lines.append(f"  - {fl.note}")
    lines.append("")
    lines.append("### 元気")
    for g in chart.genki:
        if g.trigram is not None:
            if chart.senten is None:
                present = "先天卦が確定しないため未照合"
            elif g.present_in:
                present = "、".join(g.present_in)
            else:
                present = "先天・後天卦には現れない"
            lines.append(
                f"- {g.kind} ({g.char}): **{g.trigram}** [{_tag(g.status)}]"
                f" ― 現れる位置: {present}"
            )
        else:
            lines.append(
                f"- {g.kind} ({g.char}): 対応する卦なし [{_tag(g.status)}]"
            )
        if g.note:
            lines.append(f"  - {g.note}")
    lines.append("")
    lines.append("### 化工")
    kako = chart.kako
    if kako.trigram is not None:
        lines.append(
            f"- 化工: **{kako.trigram}** ({kako.season_term}後の区間) "
            f"[{_tag(kako.status)}]"
        )
    else:
        lines.append(f"- 化工: 判定不能 [{_tag(kako.status)}]")
    if kako.note:
        lines.append(f"  - {kako.note}")
    lines.append("")
    lines.append("### 五行関係 (五命と卦の五行の機械抽出)")
    if chart.relations:
        lines.append("| 対象 | 五命の五行 | 対象の五行 | 関係 | 状態 |")
        lines.append("|---|---|---|---|---|")
        for rel in chart.relations:
            lines.append(
                f"| {rel.target} | {rel.five_life_element or '―'} "
                f"| {rel.target_element} | {rel.relation or '―'} "
                f"| {_tag(rel.status)} |"
            )
    else:
        lines.append(
            f"- 五行関係: 対象の卦が確定しないため抽出しない [{TAG_UNKNOWN}]"
        )
    lines.append("")
    return lines


def _section_timeline(timeline: KarakuTimeline) -> list[str]:
    lines = ["## 7. 大運 (河洛式)", ""]
    lines.append(
        f"- 年齢の数え方: {timeline.age_system} "
        "(出生時 1 歳、旧正月で加算) を初期値とする"
    )
    if timeline.note:
        lines.append(f"- 出典・確定度: {timeline.note}")
    lines.append(
        "- 巻 7 の四柱推命式の大運 (三日一歳法) は別系統のため混ぜない"
    )
    if timeline.status != STATUS_DETERMINED:
        lines.append(f"- 大運: 判定不能 [{TAG_UNKNOWN}]")
        if timeline.reason:
            lines.append(f"  - 理由: {timeline.reason}")
        lines.append("")
        return lines
    lines.append(
        "- 配列: 先天卦の元堂から上へ進み (上爻の次は初爻へ戻る)、"
        "一巡後は後天卦をその元堂から同じく進める。陽爻は 9 年、"
        "陰爻は 6 年"
    )
    lines.append("")
    lines.append(
        "| # | 由来 | 卦 | 爻 | 極性 | 年数 | 年齢 (虚歳) | 暦年 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for p in timeline.periods:
        polarity = "陽" if p.is_yang else "陰"
        lines.append(
            f"| {p.index} | {p.source} | {p.hexagram_name} "
            f"| 第{p.line_position}爻 ({p.line_name}) | {polarity} "
            f"| {p.years} 年 | {p.start_age}〜{p.end_age} 歳 "
            f"| {p.start_year}〜{p.end_year} 年 |"
        )
    lines.append("")
    lines.append(
        f"- 合計: {timeline.total_years} 年 "
        f"(1 歳から {timeline.periods[-1].end_age} 歳まで)"
    )
    lines.append("")
    return lines


def _section_unresolved(
    chart: KarakuChart, timeline: KarakuTimeline
) -> list[str]:
    lines = ["## 8. 入力の不確実性と判定不能の一覧", ""]
    items: list[str] = []

    def add(item: str) -> None:
        if item not in items:
            items.append(item)

    for item in chart.unresolved:
        add(item)
    if timeline.status != STATUS_DETERMINED and timeline.reason:
        add(f"大運: {timeline.reason}")
    if chart.gendo is not None and chart.gendo.status != STATUS_DETERMINED:
        add("元堂は判定不能 (純乾・純坤の特別規則が未確定)")
    if (
        chart.kouten is not None
        and chart.kouten.status != STATUS_DETERMINED
    ):
        add("後天卦は判定不能 (三至尊卦の変換対応が未確定など)")
    if chart.five_life_result.element is None:
        add("五命は年干と年支で五行が異なるため一意に決めない (両方を保持)")
    if chart.kako.status != STATUS_DETERMINED:
        add("化工は判定不能 (出生日が節気の当日で時刻が不明など)")
    if items:
        for item in items:
            lines.append(f"- {item}")
    else:
        lines.append("- (なし)")
    lines.append("")
    return lines


def _section_out_of_scope() -> list[str]:
    lines = ["## 9. 未確定・対象外の一覧", ""]
    for item in _UNRESOLVED_ITEMS:
        lines.append(f"- {item}")
    lines.append("")
    return lines


def build_karaku_report(inp: KarakuChartInput) -> str:
    """河洛命理の構造化レポート (Markdown) を組み立てる。

    解釈の prose (占断) は生成しない。性別不明で先天卦が候補併記の
    場合や、出生時刻不明で部分計算のみの場合もレポートは成立する
    (該当セクションは候補の併記・判定不能として明示する)。
    """
    chart = compute_karaku_chart(inp)
    timeline = build_karaku_timeline(chart)
    title_gender = _GENDER_LABELS[chart.gender]
    if chart.time_known:
        title = (
            f"# 河洛命理レポート "
            f"{chart.year}-{chart.month:02d}-{chart.day:02d} "
            f"{chart.hour:02d}:{chart.minute:02d} ({title_gender})"
        )
    else:
        title = (
            f"# 河洛命理レポート "
            f"{chart.year}-{chart.month:02d}-{chart.day:02d} "
            f"時刻不明 ({title_gender})"
        )
    lines: list[str] = [title, ""]
    lines.extend(_section_input(chart))
    lines.extend(_section_numbers(chart))
    lines.extend(_section_senten(chart))
    lines.extend(_section_gendo(chart))
    lines.extend(_section_kouten(chart))
    lines.extend(_section_materials(chart))
    lines.extend(_section_timeline(timeline))
    lines.extend(_section_unresolved(chart, timeline))
    lines.extend(_section_out_of_scope())
    return "\n".join(lines)


# 別名 (他モジュールのレポートと同じ命名)
generate_karaku_report = build_karaku_report
build_karaku_markdown_report = build_karaku_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.karaku.report",
        description="河洛命理の構造化レポート (Markdown) を生成する",
    )
    parser.add_argument(
        "birth_date", help="生年月日 (YYYY-MM-DD、グレゴリオ暦)"
    )
    parser.add_argument(
        "--hour", type=int, default=None,
        help="出生時刻の時 (0〜23)。省略時は出生時刻不明として扱う",
    )
    parser.add_argument(
        "--minute", type=int, default=0, help="出生時刻の分 (初期値 0)"
    )
    parser.add_argument(
        "--second", type=int, default=0, help="出生時刻の秒 (初期値 0)"
    )
    parser.add_argument(
        "--gender", choices=("male", "female"), default=None,
        help="性別 (male / female)。省略時は不明として候補を併記する",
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
    inp = KarakuChartInput(
        year=birth.year, month=birth.month, day=birth.day,
        hour=args.hour, minute=args.minute, second=args.second,
        gender=args.gender, config=MeijutsuConfig(),
    )
    print(build_karaku_report(inp))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "build_karaku_markdown_report",
    "build_karaku_report",
    "generate_karaku_report",
    "main",
]
