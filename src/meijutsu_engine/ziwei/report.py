"""紫微斗数の構造化レポート生成 (Phase 10。四柱推命側 report.py の作法を踏襲)。

位置づけ:
- 本モジュールは命盤生成 (chart.py)、時間軸 (timeline.py)、事実抽出・
  格局判定・飛化 (analysis.py) の結果を、人間が読める日本語の構造化
  レポート (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付け・吉凶判断を文章で創作しない。
  星や格局の名称そのものは出すが、その意味の説明文は仕様に無いので
  書かない。格局は成立／不成立の機械判定の転記のみであり、成立した
  格局に吉凶の評価は付けない。

確度表示の原則 (四柱推命側と共通):
- レポート内の項目に「確定 (計算) ／候補 (流派依存) ／判定不能」の
  区別を付ける。
  - 確定 (計算): 命盤生成・時間軸・格局判定などの決定的計算の結果。
  - 候補 (流派依存): 設定プロファイルに依存する値であることの明示。
  - 判定不能: 入力欠落や仕様未設定のため、エンジンが返せないもの。
    推測で埋めず、最終節「判定不能・未確定の一覧」に明示する。

出生時刻不明の場合は部分結果モードになる: 時刻不明でも決まる要素
(build_ziwei_partial) だけを出し、命盤・五行局・大限・流年・格局・
飛化は判定不能として一覧に明示する。

使い方 (CLI):
    python -m meijutsu_engine.ziwei.report 1990-03-24 10:30 --sex male --as-of 2026-12-06
    python -m meijutsu_engine.ziwei.report 1990-03-24   # 時刻省略 = 部分結果レポート
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, time

from ..config import MeijutsuConfig
from ..constants import BRANCHES
from .analysis import build_feihua, detect_patterns, pattern_exclusions
from .chart import ZiweiChart, ZiweiPartial, build_ziwei_chart, build_ziwei_partial
from .lunar import LunarConversionUnavailable
from .timeline import (
    AGE_SYSTEM_NOTE,
    annual_sihua_events,
    build_annual_layer,
    build_da_xian,
)

# 確度タグ (四柱推命側 report.py と同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補（流派依存）"
TAG_UNKNOWN = "判定不能"

# 格局の形式ごとの出典の位置づけの表示名 (analysis.PatternResult.provenance)。
_PROVENANCE_LABELS = {
    "classical": "古典準拠",
    "modern": "現代資料由来",
}


def _exclusion_footnote_lines() -> list[str]:
    """判定対象外の格局・形式についての脚注 (格局節の末尾に付ける)。

    対象外の記録は analysis.pattern_exclusions() が正本。現在は君臣慶會格
    形式C のみ: 出典が確定できないため E.L.I.S. のフォローアップ裁定に
    より採用撤回され、成立／不成立の判定そのものを行わない。
    """
    lines: list[str] = []
    for ex in pattern_exclusions():
        lines.append(
            f"注: {ex.name}の形式{ex.variant}は判定対象外である。{ex.reason}。"
            "なお当初の定義（「周囲」= 命宮の三方四正）では、天府星系の配置"
            "規則上、太陰は常に命宮の隣宮（+1）に、天梁は +5 の宮に在り、"
            "幾何的にも成立し得ないことが確認されているが、条件を拡張して"
            "成立させることはしない。"
        )
    return lines


def _lunar_text(lunar) -> str:
    leap = "（閏月）" if lunar.is_leap else ""
    return f"農暦 {lunar.year}年{lunar.month}月{lunar.day}日{leap}"


def _settings_lines(config: MeijutsuConfig) -> list[str]:
    return [
        f"  - 年界: {config.ziwei_year_boundary} [{TAG_CAND}：流派分岐を設定化したもの]",
        f"  - 閏月の扱い: {config.ziwei_leap_month_mode} [{TAG_CAND}：流派分岐を設定化したもの]",
        f"  - 火星・鈴星の方式: {config.ziwei_fire_bell_mode} [{TAG_CAND}：流派分岐を設定化したもの]",
        f"  - 生年四化プロファイル: {config.ziwei_sihua_profile} [{TAG_CAND}：流派分岐を設定化したもの]",
        f"  - 流年四化の基準: {config.ziwei_annual_sihua_basis} [{TAG_CAND}：流派分岐を設定化したもの]",
        f"  - 天魁・天鉞プロファイル: {config.ziwei_kuai_yue_profile}（現代通行形のみ実装）",
        f"  - 殺破狼格の判定対象: {config.ziwei_sha_po_lang_scope}"
        f"／煞を成立条件に含める: {config.ziwei_sha_po_lang_sha_in_condition}",
    ]


def _unknown_section(lines: list[str], items: list[tuple[str, str]], number: int) -> None:
    """判定不能・未確定の一覧 (重複を除いて順序を保つ)。"""
    lines.append(f"## {number}. 判定不能・未確定の一覧")
    lines.append("")
    seen: set[str] = set()
    unique: list[tuple[str, str]] = []
    for item, reason in items:
        if item not in seen:
            seen.add(item)
            unique.append((item, reason))
    lines.append("| 項目 | 状態 | 理由 |")
    lines.append("|---|---|---|")
    for item, reason in unique:
        lines.append(f"| {item} | {TAG_UNKNOWN} | {reason} |")
    lines.append("")
    lines.append(
        "以上は推測で埋めていない項目の一覧である。"
        "本レポートに占断の文章（解釈・意味付け・吉凶判断）は含まれない。"
    )
    lines.append("")


# ---------------------------------------------------------------------------
# 完全な命盤のレポート
# ---------------------------------------------------------------------------


def _full_report(
    birth_date: date,
    birth_time: time,
    sex: str | None,
    config: MeijutsuConfig,
    as_of: date | None,
) -> str:
    chart = build_ziwei_chart(birth_date, birth_time, config)
    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# 紫微斗数 構造化レポート")
    lines.append("")
    lines.append(
        "本レポートは計算結果・検出結果・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ① 入力情報と精度
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と精度")
    lines.append("")
    lines.append(f"- 生年月日: {birth_date.isoformat()} [{TAG_CALC}]")
    lines.append(
        f"- 出生時刻: {birth_time.strftime('%H:%M')}（入力値）／時辰: {chart.hour_branch}時 [{TAG_CALC}]"
    )
    lines.append(
        f"- 性別: {sex if sex else '未指定'}"
        + (f" [{TAG_CALC}]" if sex else f" [{TAG_UNKNOWN}：大限の順逆に影響]")
    )
    if as_of is not None:
        lines.append(f"- 判定基準日（現在の流年・大運の基準）: {as_of.isoformat()} [{TAG_CALC}]")
    else:
        lines.append("- 判定基準日: 未指定（流年は §5 で判定不能として明示する）")
    lines.append(f"- 農暦変換結果: {_lunar_text(chart.lunar)} [{TAG_CALC}]")
    if chart.effective_lunar_month != chart.lunar.month:
        lines.append(
            f"- 命宮・身宮の算出に使う有効月: {chart.effective_lunar_month}月"
            f"（閏月の扱い {config.ziwei_leap_month_mode} による調整後。"
            "紫微星の配置に使う日は実際の農暦日を維持）"
        )
    else:
        lines.append(f"- 命宮・身宮の算出に使う有効月: {chart.effective_lunar_month}月")
    lines.append(f"- 生年干支: {chart.year_stem}{chart.year_branch} [{TAG_CALC}]")
    lines.append("- 使用した設定プロファイル:")
    lines.extend(_settings_lines(config))
    for note in chart.notes:
        lines.append(f"- 注記: {note}")
        if "閏12月" in note:
            unknown_items.append((
                "閏12月の次月扱いの境界",
                "閏月が12月の場合の「次月」の定義（翌年1月とするか等）は仕様未確定。現実装は月を 12→1 へ繰り上げて計算している（未確定）。",
            ))
    lines.append("")

    # ------------------------------------------------------------------
    # ② 命盤（十二宮）
    # ------------------------------------------------------------------
    lines.append("## 2. 命盤（十二宮）")
    lines.append("")
    ming = chart.palace_at(chart.ming_gong_branch)
    shen = chart.palace_at(chart.shen_gong_branch)
    if chart.ming_gong_branch == chart.shen_gong_branch:
        lines.append(f"命宮・身宮: ともに {ming.name}（{ming.pillar_name}）で同宮 [{TAG_CALC}]")
    else:
        lines.append(
            f"命宮: {ming.name}（{ming.pillar_name}）／身宮: {shen.name}（{shen.pillar_name}） [{TAG_CALC}]"
        )
    lines.append("")
    lines.append("| 宮 | 干支 | 主星 | 輔星 | 生年四化の付着 | 備考 |")
    lines.append("|---|---|---|---|---|---|")
    for p in chart.palaces:
        main = "、".join(p.main_stars) if p.main_stars else "-"
        aux = "、".join(p.aux_stars) if p.aux_stars else "-"
        sihua = "、".join(f"{star}（{kind}）" for star, kind in p.star_sihua.items()) or "-"
        marks = []
        if p.is_ming:
            marks.append("命宮")
        if p.is_shen:
            marks.append("身宮")
        lines.append(
            f"| {p.name} | {p.pillar_name} | {main} | {aux} | {sihua} | {'・'.join(marks) or '-'} |"
        )
    lines.append("")

    # ------------------------------------------------------------------
    # ③ 五行局と14主星の配置要約
    # ------------------------------------------------------------------
    lines.append("## 3. 五行局と14主星の配置要約")
    lines.append("")
    lines.append(
        f"五行局: {chart.bureau_name}（命宮 {ming.pillar_name} の納音 {ming.nayin} による） [{TAG_CALC}]"
    )
    ziwei_palace = chart.palace_at(chart.ziwei_branch)
    lines.append(
        f"紫微星の配置: {ziwei_palace.name}（{BRANCHES[chart.ziwei_branch]}） [{TAG_CALC}]"
    )
    lines.append("")
    lines.append("| 主星 | 宮 | 地支 |")
    lines.append("|---|---|---|")
    for p in chart.palaces:
        for star in p.main_stars:
            lines.append(f"| {star} | {p.name} | {p.branch} |")
    lines.append("")
    lines.append("生年四化（対象星と落宮）:")
    lines.append("")
    lines.append("| 化 | 対象星 | 落宮 |")
    lines.append("|---|---|---|")
    for kind, star in chart.sihua.items():
        try:
            b = chart.star_branch(star)
            lines.append(f"| {kind} | {star} | {chart.palace_at(b).name}（{BRANCHES[b]}） |")
        except KeyError:
            lines.append(f"| {kind} | {star} | 盤上に配置なし |")
            unknown_items.append((
                f"生年四化 {kind}（{star}）の落宮",
                "対象星が配置対象（主星・輔星 Core）に含まれないため、落宮は判定できない。",
            ))
    lines.append("")

    # ------------------------------------------------------------------
    # ④ 大限
    # ------------------------------------------------------------------
    lines.append("## 4. 大限")
    lines.append("")
    da_xian = build_da_xian(chart, sex)
    current_period = None
    nominal_age = None
    if as_of is not None:
        # 虚歳の近似: 西暦年の差 + 1 (虚歳は農暦新年で加算されるため近似である)
        nominal_age = as_of.year - birth_date.year + 1
    if not da_xian.determined:
        lines.append(f"大限: {da_xian.undetermined_reason} [{TAG_UNKNOWN}]")
        unknown_items.append((
            "大限（順逆・開始年齢・12大限の配分）",
            "性別が未指定のため順逆（陽年男・陰年女=順行／陰年男・陽年女=逆行）を確定できない。",
        ))
    else:
        direction_jp = "順行" if da_xian.direction == "forward" else "逆行"
        lines.append(f"- 順逆: {direction_jp} [{TAG_CALC}]")
        lines.append(f"- 第一大限の開始年齢: {da_xian.start_age}歳（虚歳） [{TAG_CALC}]")
        lines.append(f"- 注記: {AGE_SYSTEM_NOTE}")
        if nominal_age is not None:
            current_period = da_xian.period_at_age(nominal_age)
            lines.append(
                f"- 判定基準日の虚歳（近似）: {nominal_age}歳"
                "（虚歳は農暦新年で加算されるため、西暦年の差 +1 による近似）"
            )
        for note in da_xian.notes:
            if note != AGE_SYSTEM_NOTE and not note.startswith(("順逆:", "第一大限は")):
                lines.append(f"- 注記: {note}")
        lines.append("")
        lines.append("| # | 大限命宮（本命盤の宮名） | 干支 | 年齢範囲（虚歳） | 現在 |")
        lines.append("|---|---|---|---|---|")
        for p in da_xian.periods:
            is_current = current_period is not None and p.index == current_period.index
            lines.append(
                f"| {p.index + 1} | {p.palace_name} | {p.pillar_name} "
                f"| {p.start_age}〜{p.end_age}歳 | {'現在' if is_current else ''} |"
            )
        if nominal_age is not None and current_period is None:
            lines.append("")
            lines.append(
                "現在の大限: 判定基準日の虚歳（近似）が第一大限の開始前、"
                "または12大限の範囲外にある。第一大限開始前の期間（童限相当）の"
                "扱いは仕様未確定のため作っていない。"
            )
            unknown_items.append((
                "現在の大限（第一大限開始前・範囲外の場合）",
                "第一大限開始前の期間（童限相当）の扱いが仕様未確定のため、該当期間の大限は判定不能。",
            ))
    lines.append("")

    # ------------------------------------------------------------------
    # ⑤ 現在の流年
    # ------------------------------------------------------------------
    lines.append("## 5. 現在の流年")
    lines.append("")
    if as_of is None:
        lines.append(f"流年: 判定基準日が未指定のため計算していない。 [{TAG_UNKNOWN}]")
        unknown_items.append((
            "流年（流年命宮・流年四化）",
            "判定基準日（--as-of）が未指定のため、対象年が定まらない。",
        ))
    else:
        annual = build_annual_layer(chart, as_of.year)
        annual_ming = chart.palace_at(annual.ming_branch_index)
        lines.append(f"- 対象年: {annual.year}年（{annual.year_stem}{annual.year_branch}） [{TAG_CALC}]")
        lines.append(
            f"- 流年命宮: {BRANCHES[annual.ming_branch_index]}の宮"
            f"（太歳地支。本命盤では {annual_ming.name}） [{TAG_CALC}]"
        )
        lines.append(
            f"- 流年四化の基準: {config.ziwei_annual_sihua_basis} [{TAG_CAND}]"
        )
        lines.append("")
        lines.append("流年四化（発生元の層を保持し、生年四化とは統合しない）:")
        lines.append("")
        lines.append("| 化 | 基準干 | 対象星 | 落宮（本命盤） |")
        lines.append("|---|---|---|---|")
        for ev in annual_sihua_events(chart, annual):
            palace = (
                f"{ev.palace_name}（{ev.palace_branch}）"
                if ev.palace_name is not None
                else "盤上に配置なし"
            )
            lines.append(f"| {ev.kind} | {ev.basis_stem} | {ev.star} | {palace} |")
    lines.append("")

    # ------------------------------------------------------------------
    # ⑥ 格局判定結果
    # ------------------------------------------------------------------
    lines.append("## 6. 格局判定結果")
    lines.append("")
    lines.append(
        "成立／不成立の機械判定のみ。破格は成立とは分離して記録し、成立を"
        f"取り消さない。格局への吉凶評価は付けない。 [{TAG_CALC}：判定]"
    )
    lines.append("")
    lines.append("| 格局 | 形式 | 成立 | 破格 | 構成星（確認できた分） |")
    lines.append("|---|---|---|---|---|")
    for r in detect_patterns(chart):
        variant = r.variant if r.variant else "-"
        if r.variant and r.provenance in _PROVENANCE_LABELS:
            # 古典形式と現代形式の区別が表示で付くようにする
            variant = f"{r.variant}（{_PROVENANCE_LABELS[r.provenance]}）"
        established = "成立（計算）" if r.is_established else "不成立（計算）"
        if r.broken is None:
            broken = "未判定（破格条件が仕様化されていない）"
        elif r.broken:
            broken = "破格の記録あり（成立は取り消さない）"
        else:
            broken = "破格なし"
        stars = "、".join(r.participating_stars) if r.participating_stars else "-"
        lines.append(f"| {r.name} | {variant} | {established} | {broken} | {stars} |")
    lines.append("")
    lines.extend(_exclusion_footnote_lines())
    lines.append("")
    unknown_items.append((
        "君臣慶會格 形式C",
        "出典が確定できないため、E.L.I.S. のフォローアップ裁定により採用撤回・判定対象外とした。当エンジンでは成立／不成立の判定を行わない（不成立とも表示しない）。",
    ))
    unknown_items.append((
        "格局の吉凶評価・破格条件の拡張",
        "格局への吉凶評価は流派依存のため行っていない。破格条件は殺破狼格についてのみ仕様化されており、他の格局では未判定。",
    ))
    unknown_items.append((
        "実装済み3格局以外の格局",
        "条件が仕様化された格局（紫府同宮格・殺破狼格・君臣慶會格）だけを判定している。それ以外は条件の仕様化が済んでから追加する。",
    ))

    # ------------------------------------------------------------------
    # ⑦ 飛化の要約
    # ------------------------------------------------------------------
    lines.append("## 7. 飛化の要約")
    lines.append("")
    lines.append(
        "宮干飛化の発生記録（全12宮 × 4化）の集計のみ。飛化の解釈は書かない。"
        "自化に相当する記録も呼称では分類せず、幾何フラグ"
        "（到達先が発射元自身の宮か、対宮か）だけで保持する。"
    )
    lines.append("")
    records = build_feihua(chart)
    same = [r for r in records if r.is_same_palace]
    opposite = [r for r in records if r.is_opposite_palace]
    no_target = [r for r in records if r.target_branch_index is None]
    lines.append(f"- 飛化の発生記録: 全 {len(records)} 件 [{TAG_CALC}]")
    lines.append(f"- 発射元自身の宮への飛化（is_same_palace）: {len(same)} 件")
    lines.append(f"- 発射元の対宮への飛化（is_opposite_palace）: {len(opposite)} 件")
    if no_target:
        lines.append(f"- 対象星が盤上に無く到達先が無い記録: {len(no_target)} 件")
    lines.append("")
    lines.append("自身の宮への飛化の内訳:")
    lines.append("")
    if same:
        lines.append("| 発射元宮 | 宮干 | 化 | 対象星 |")
        lines.append("|---|---|---|---|")
        for r in same:
            lines.append(f"| {r.source_palace_name}（{r.source_branch}） | {r.source_stem} | {r.kind} | {r.star} |")
    else:
        lines.append("なし")
    lines.append("")
    lines.append("対宮への飛化の内訳:")
    lines.append("")
    if opposite:
        lines.append("| 発射元宮 | 宮干 | 化 | 対象星 | 到達先宮 |")
        lines.append("|---|---|---|---|---|")
        for r in opposite:
            lines.append(
                f"| {r.source_palace_name}（{r.source_branch}） | {r.source_stem} | {r.kind} "
                f"| {r.star} | {r.target_palace_name}（{r.target_branch}） |"
            )
    else:
        lines.append("なし")
    lines.append("")

    # 恒常的な未実装事項
    unknown_items.append((
        "廟旺利陥（星の輝度）",
        "輝度表は出典（伝本）によって一致しない箇所があるため、出典別テーブルが確定するまで実装していない（判定不能）。",
    ))
    unknown_items.append((
        "雑曜（Extended）",
        "紅鸞・天喜・天刑・天姚などの雑曜は未実装。配置しているのは主星14と輔星 Core のみ。",
    ))
    unknown_items.append((
        "流日・流時",
        "斗君方式の展開規則は仕様にあるが未実装。流月までは §5 の対象年とは別に timeline 側で生成できる。",
    ))
    unknown_items.append((
        "紫微側の真太陽時補正・早子時/晩子時の日付処理",
        "紫微側では未設定。時計時刻の時辰をそのまま使って計算している。",
    ))

    # ------------------------------------------------------------------
    # ⑧ 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    _unknown_section(lines, unknown_items, 8)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 時刻不明時の部分結果レポート
# ---------------------------------------------------------------------------


def _partial_report(
    birth_date: date,
    sex: str | None,
    config: MeijutsuConfig,
    as_of: date | None,
) -> str:
    partial = build_ziwei_partial(birth_date, config)
    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# 紫微斗数 構造化レポート（部分結果：出生時刻不明）")
    lines.append("")
    lines.append(
        "出生時刻が不明のため命盤は生成していない。本レポートは時刻不明でも"
        "決まる要素だけの部分結果であり、占断の文章（解釈・意味付け・"
        "吉凶判断）は含まない。この部分結果は伝統方式ではなく、当エンジンが"
        "不確実性を保持するための機能である。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
    )
    lines.append("")

    # ① 入力情報と精度
    lines.append("## 1. 入力情報と精度")
    lines.append("")
    lines.append(f"- 生年月日: {birth_date.isoformat()} [{TAG_CALC}]")
    lines.append(f"- 出生時刻: 不明（入力なし） [{TAG_UNKNOWN}]")
    lines.append("  - 時刻は補完していない。命宮・身宮が決まらないため命盤は生成しない。")
    lines.append(
        f"- 性別: {sex if sex else '未指定'}"
        + (f" [{TAG_CALC}]" if sex else f" [{TAG_UNKNOWN}：大限の順逆に影響]")
    )
    if as_of is not None:
        lines.append(f"- 判定基準日: {as_of.isoformat()} [{TAG_CALC}]（流年は命盤が無いため判定不能）")
    lines.append(f"- 農暦変換結果: {_lunar_text(partial.lunar)} [{TAG_CALC}]")
    if partial.effective_lunar_month != partial.lunar.month:
        lines.append(
            f"- 有効月（閏月調整後）: {partial.effective_lunar_month}月"
            f"（閏月の扱い {config.ziwei_leap_month_mode} による）"
        )
    lines.append(f"- 生年干支: {partial.year_stem}{partial.year_branch} [{TAG_CALC}]")
    lines.append("- 使用した設定プロファイル:")
    lines.extend(_settings_lines(config))
    for note in partial.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")

    # ② 時刻不明でも決まる要素
    lines.append("## 2. 時刻不明でも決まる要素（部分結果）")
    lines.append("")
    lines.append("生年四化（対象星は年干だけで決まる。ただし対象星の落宮は主星配置が無いため判定不能）:")
    lines.append("")
    lines.append("| 化 | 対象星 | 落宮 |")
    lines.append("|---|---|---|")
    for kind, star in partial.sihua.items():
        lines.append(f"| {kind} | {star} | {TAG_UNKNOWN} |")
    lines.append("")
    lines.append("時刻なしで決まる星の配置（年干基準・年支基準・月基準の星）:")
    lines.append("")
    lines.append("| 星 | 地支 |")
    lines.append("|---|---|")
    for star, branch in partial.determined_stars.items():
        lines.append(f"| {star} | {branch} |")
    lines.append("")

    # ③ 判定不能・未確定の一覧
    reason_by_item = {
        "命宮": "命宮は出生時辰で決まるため、時刻不明では判定できない。",
        "身宮": "身宮は出生時辰で決まるため、時刻不明では判定できない。",
        "五行局": "五行局は命宮干支の納音で決まるため、命宮が決まらなければ判定できない。",
        "14主星": "14主星は五行局と農暦日から紫微星を配置して決まるため、五行局が決まらなければ判定できない。",
    }
    for item in partial.undetermined:
        unknown_items.append((
            item,
            reason_by_item.get(item, "出生時辰で決まる星のため、時刻不明では判定できない。"),
        ))
    unknown_items.append((
        "命盤（十二宮）・宮干",
        "命宮が決まらなければ十二宮の配置と宮干が定まらない。",
    ))
    unknown_items.append((
        "大限（順逆・開始年齢・配分）",
        "命盤と五行局が決まらなければ大限は展開できない（性別の有無にかかわらず判定不能）。",
    ))
    unknown_items.append((
        "流年・流月と層別四化の落宮",
        "本命盤が無いため、流年命宮の本命盤上での位置や四化の落宮は判定できない。",
    ))
    unknown_items.append((
        "格局判定・飛化",
        "命盤（主星配置・宮干）が無いため判定・記録できない。",
    ))
    _unknown_section(lines, unknown_items, 3)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 公開 API
# ---------------------------------------------------------------------------


def build_ziwei_report(
    birth_date: date,
    birth_time: time | None = None,
    sex: str | None = None,
    config: MeijutsuConfig | None = None,
    as_of: date | None = None,
) -> str:
    """紫微斗数エンジンの計算結果から構造化レポート (Markdown) を組み立てる。

    - birth_time が None の場合は部分結果モード: 時刻不明でも決まる要素
      だけを出し、命盤以下は判定不能として明示する (補完しない)。
    - sex が None の場合、大限は順逆を確定できないため計算せず、
      §4 と判定不能一覧にその旨を明示する。
    - as_of は現在の流年の判定基準日。None の場合は流年を計算せず、
      §5 と判定不能一覧にその旨を明示する (今日で代用しない)。
    - 占断の文章は生成しない。返すのは計算結果・検出結果・判定結果の
      転記のみ。
    """
    config = config or MeijutsuConfig()
    if sex is not None and sex not in ("male", "female"):
        raise ValueError(f"sex must be 'male' or 'female': {sex!r}")
    if birth_time is None:
        return _partial_report(birth_date, sex, config, as_of)
    return _full_report(birth_date, birth_time, sex, config, as_of)


# 後方互換・別名
generate_ziwei_report = build_ziwei_report
build_ziwei_markdown_report = build_ziwei_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.ziwei.report",
        description="紫微斗数 構造化レポートを標準出力に出す",
    )
    parser.add_argument("birth_date", help="生年月日 YYYY-MM-DD")
    parser.add_argument(
        "birth_time",
        nargs="?",
        default=None,
        help="出生時刻 HH:MM (省略時は時刻不明として部分結果レポートになる)",
    )
    parser.add_argument("--sex", choices=["male", "female"], default=None,
                        help="性別 (大運の順逆に必要。省略時は大限を判定不能として明示)")
    parser.add_argument("--as-of", default=None,
                        help="判定基準日 YYYY-MM-DD (現在の流年用。省略時は流年を判定不能として明示)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
        birth_time = None
        if args.birth_time is not None:
            hh, mm = args.birth_time.split(":")
            birth_time = time(int(hh), int(mm))
        as_of = date.fromisoformat(args.as_of) if args.as_of else None
    except ValueError as e:
        print(f"入力形式エラー: {e} (日付は YYYY-MM-DD、時刻は HH:MM)", file=sys.stderr)
        return 2
    try:
        report = build_ziwei_report(birth_date, birth_time, sex=args.sex, as_of=as_of)
    except LunarConversionUnavailable as e:
        print(f"農暦変換エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
