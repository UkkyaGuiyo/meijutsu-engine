"""数秘術の構造化レポート生成 (Phase 26。四柱推命側 report.py・
紫微斗数側 ziwei/report.py・算命学側 sanmei/report.py・西洋占星術側
western/report.py・インド占星術側 vedic/report.py・宿曜占星術側
sukuyo/report.py の作法を踏襲)。

位置づけ:
- 本モジュールは数秘術エンジン (core.py の還元、chart.py のライフパス・
  バースデーと旧暦入力の変換、names.py の名前の数、cycles.py の
  ピナクル・チャレンジ・パーソナルサイクル) の結果を、人間が読める
  日本語の構造化レポート (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付けを文章で創作しない。数の値・
  表記 (11/2 など)・還元の過程・派生属性 (マスターナンバー該当・
  カルミックデット該当) は出すが、数の意味の説明文 (占断 prose) は
  仕様に無いので書かない。

確度表示の原則 (他命術のレポートと共通):
- レポート内の項目に「確定 (計算) ／候補 (流派依存) ／判定不能」の
  区別を付ける。
  - 確定 (計算): 採用した設定プロファイルの下での決定的計算の結果。
  - 候補 (流派依存): 採用していない方式の結果や、判定保留に対する
    代替結果。採用値とは分けて併記する。
  - 判定不能: 入力欠落のためエンジンが返せないもの。推測で埋めず、
    「入力の不確実性と判定不能の一覧」に明示する。

流派差の扱い (数秘術固有・落としてはならない):
- 数秘術の流派差の核心は「どの段階の数を保存し、どの段階で還元を
  止めるか」にある (調査 #08 §10)。採用した設定 (マスターナンバー
  の集合・保持の段階・カルミックデットの検出範囲・ライフパスの
  方式・変換表・Y の判定方式など) を §1 にすべて明示する。
- ライフパスは両方式 (個別還元／全桁一括) の結果を併記し、採用
  方式を明示する。両方式で結果が異なるのは計算ミスではない。
- ピタゴラス式の文字変換表は 20 世紀初頭の Balliett (1908) に
  先行例が確認できる表であり、古代ピタゴラス本人の作とは断定
  しない。カルデア式についても Cheiro の主張する古代カルデア
  由来は確証できない。その旨を §1 の変換表の表示に付ける。

入力欠落への対処:
- 名前が無い場合: 名前由来の数 (Expression / Soul Urge /
  Personality) は判定不能とし、生年月日由来の数だけを返す
  (build_numerology_report)。
- 対象日 (--as-of) 未指定: パーソナルイヤー／マンス／デーは判定
  せず、判定不能として明示する (今日で代用しない)。
- 旧暦入力: sukuyo モジュールの日本式旧暦再構成でグレゴリオ暦へ
  変換してから計算し、元の旧暦日付と変換後の日付の両方を記録
  する (build_numerology_report_from_lunar)。変換できない場合は
  変換の記録と判定不能の理由をレポートに残し、生年月日由来の数
  は出さない (名前由来の数は生年月日に依存しないため計算する)。

使い方 (CLI):
    python -m meijutsu_engine.numerology.report 1975-02-09 \
        --name "birth:HENRY ELDER"
    python -m meijutsu_engine.numerology.report 1990-03-14 \
        --as-of 2026-06-01
    python -m meijutsu_engine.numerology.report --lunar-date 1986-09-16
    --name の形式: "役割:ローマ字表記" の後に "|original=元の名前"
    "|reading=読み" "|system=表記方式" を続けられる (任意)。
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from datetime import date

from ..config import MeijutsuConfig
from .chart import (
    LifePathResult,
    LunarBirthConversion,
    LunarBirthDate,
    NumerologyChart,
    build_numerology_chart,
    convert_lunar_birth_date,
    life_path,
)
from .core import ReducedNumber
from .cycles import personal_day, personal_month, personal_year
from .names import NameInput, NameNumbers, compute_name_numbers

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補（流派依存）"
TAG_UNKNOWN = "判定不能"

_RETENTION_LABELS = {
    "final_only": "最終合計の還元のときだけマスターで止める"
    "（構成要素は数字根まで完全還元する）",
    "components": "構成要素（月・日・年、名前のパーツ）の還元でも"
    "マスターで止め、最終合計でも止める",
    "all_stages": "構成要素・合成の途中段階・最終合計のすべてで"
    "マスターで止める",
}
_KARMIC_SCOPE_LABELS = {
    "final": "各数の最終合計（複合数）のみ",
    "final_and_pinnacles": "最終合計に加え、ピナクルの複合数も判定する",
    "all": "構成要素・名前のパーツ・還元の途中段階もすべて判定する",
}
_LIFE_PATH_LABELS = {
    "component": "component（月・日・年を個別に還元してから合計する）",
    "full_digits": "full_digits（生年月日の全桁の合計から還元を始める）",
}
_NAME_CHART_LABELS = {
    "pythagorean": "pythagorean（ピタゴラス式: A=1 … I=9、J=1 … の"
    "循環対応。20 世紀初頭の Balliett (1908) に先行例が確認できる表で"
    "あり、古代ピタゴラス本人の作とは断定しない）",
    "chaldean": "chaldean（カルデア式: Cheiro が普及させた方式。"
    "文字の値は 1〜8 で、9 はどの文字にも割り当てない。Cheiro の主張"
    "する古代カルデア由来は現存資料から確証できない）",
}
_NAME_REDUCTION_LABELS = {
    "per_part": "per_part（パーツごとに還元してから合計する）",
    "whole": "whole（全文字を一括で合計してから還元する）",
}
_Y_POLICY_LABELS = {
    "phonetic": "phonetic（Decoz 方式: Y が音節の母音の役割を果たす"
    "位置でのみ母音とする。機械判定できない位置は保留とし、両方の"
    "結果を候補として併記する）",
    "strict": "strict（Y は常に子音として扱う）",
    "always_vowel": "always_vowel（Y は常に母音として扱う）",
}
_PY_BOUNDARY_LABELS = {
    "jan1": "jan1（対象年の 1 月 1 日に切り替わる）",
    "birthday": "birthday（本人の誕生日に切り替わる）",
}
_ROLE_LABELS = {
    "birth": "出生名（正）",
    "current": "現在名",
    "renamed": "改名",
    "stage": "芸名",
    "nickname": "通称",
}


# ---------------------------------------------------------------------------
# 数の転記ヘルパー
# ---------------------------------------------------------------------------


def _trace_text(rn: ReducedNumber) -> str:
    return " → ".join(str(x) for x in rn.trace)


def _master_text(rn: ReducedNumber) -> str:
    if rn.is_master:
        return f"該当する（{rn.value} で還元を停止した）"
    return "該当しない"


def _karmic_text(rn: ReducedNumber) -> str:
    if rn.karmic_debt is not None:
        return (
            f"該当する（{rn.karmic_debt}。還元は止めず、複合数を保存する）"
        )
    return "検出なし（採用した検出範囲では検出されなかった）"


def _reduced_detail_lines(rn: ReducedNumber, indent: str = "  ") -> list[str]:
    """ReducedNumber の内訳 (元の数・還元の過程・数字根・派生属性)。"""
    return [
        f"{indent}- 元の数（複合数）: {rn.raw}",
        f"{indent}- 還元の過程: {_trace_text(rn)}",
        f"{indent}- 数字根: {rn.root}",
        f"{indent}- マスターナンバー: {_master_text(rn)}",
        f"{indent}- カルミックデット: {_karmic_text(rn)}",
    ]


def _component_flags(rn: ReducedNumber) -> str:
    """構成要素の還元に付ける派生属性の短い注記。"""
    flags: list[str] = []
    if rn.is_master:
        flags.append("マスターナンバーとして保持")
    if rn.karmic_debt is not None:
        flags.append(f"カルミックデット {rn.karmic_debt} を検出")
    return "、".join(flags)


# ---------------------------------------------------------------------------
# §1 入力情報と使用プロファイル
# ---------------------------------------------------------------------------


def _profile_lines(config: MeijutsuConfig) -> list[str]:
    """使用した設定プロファイルの表示行 (採用設定をすべて明示する)。"""
    masters = config.numerology_master_numbers
    masters_text = (
        "・".join(str(m) for m in masters)
        if masters
        else "なし（マスターナンバーを一切保持しない）"
    )
    return [
        "- 使用した設定プロファイル:",
        f"  - マスターナンバー（還元を止める数の集合）: {masters_text}",
        "  - マスター保持の段階: "
        f"{config.numerology_master_retention_scope}"
        f"（{_RETENTION_LABELS.get(config.numerology_master_retention_scope, config.numerology_master_retention_scope)}）",
        "  - カルミックデット（13・14・16・19）の検出範囲: "
        f"{config.numerology_karmic_debt_scope}"
        f"（{_KARMIC_SCOPE_LABELS.get(config.numerology_karmic_debt_scope, config.numerology_karmic_debt_scope)}）",
        "  - ライフパスの方式（採用）: "
        f"{_LIFE_PATH_LABELS.get(config.numerology_life_path_method, config.numerology_life_path_method)}",
        "  - 名前の変換表: "
        f"{_NAME_CHART_LABELS.get(config.numerology_name_chart, config.numerology_name_chart)}",
        "  - 名前の合計方法: "
        f"{_NAME_REDUCTION_LABELS.get(config.numerology_name_reduction_method, config.numerology_name_reduction_method)}",
        "  - Y の母音判定: "
        f"{_Y_POLICY_LABELS.get(config.numerology_y_vowel_policy, config.numerology_y_vowel_policy)}",
        "  - パーソナルイヤーの切り替わり: "
        f"{_PY_BOUNDARY_LABELS.get(config.numerology_personal_year_boundary, config.numerology_personal_year_boundary)}",
        "  - 周期数（パーソナルイヤー等）のマスター保持: "
        + (
            "する"
            if config.numerology_cycle_master_retention
            else "しない（周期数は 1〜9 に還元する）"
        ),
    ]


def _intro_lines(title: str) -> list[str]:
    return [
        f"# {title}",
        "",
        "本レポートは計算結果と還元の過程の構造化転記であり、数の意味"
        "の解釈（占断 prose）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。",
        "",
    ]


# ---------------------------------------------------------------------------
# 生年月日由来の数 (ライフパス両方式併記・バースデー)
# ---------------------------------------------------------------------------


def _life_path_block(
    lines: list[str],
    lp: LifePathResult,
    *,
    adopted: bool,
) -> None:
    """ライフパス 1 方式分の転記。"""
    if adopted:
        heading = f"採用方式（{lp.method}）"
        tag = TAG_CALC
    else:
        heading = f"参考: 採用していない方式（{lp.method}）"
        tag = TAG_CAND
    lines.append(f"- ライフパス [{heading}]: {lp.result.notation} [{tag}]")
    if lp.method == "component":
        assert lp.month is not None and lp.day is not None and lp.year is not None
        for label, comp in (
            ("月", lp.month),
            ("日", lp.day),
            ("年", lp.year),
        ):
            flags = _component_flags(comp)
            lines.append(
                f"  - {label}の還元: {_trace_text(comp)}"
                f"（採用値 {comp.value}、表記 {comp.notation}"
                + (f"、{flags}" if flags else "")
                + "）"
            )
        lines.append(
            f"  - 構成要素の合計: {lp.month.value} + {lp.day.value} + "
            f"{lp.year.value} = {lp.result.raw}"
        )
    else:
        lines.append(
            f"  - 全桁の合計（この合計から還元を始める）: {lp.result.raw}"
        )
    lines.extend(_reduced_detail_lines(lp.result))
    if not adopted:
        lines.append(
            "  - 注記: 採用方式との結果の相違は計算ミスではなく、還元の"
            "流派差である。採用値は §1 に明示した方式の結果である"
        )


def _birth_numbers_section(
    lines: list[str],
    chart: NumerologyChart,
    config: MeijutsuConfig,
    number: int,
) -> None:
    """生年月日由来の数 (ライフパス両方式・バースデー)。"""
    lines.append(f"## {number}. 生年月日由来の数")
    lines.append("")
    lines.append("### ライフパス")
    lines.append("")
    adopted_method = config.numerology_life_path_method
    other_method = (
        "full_digits" if adopted_method == "component" else "component"
    )
    other_lp = life_path(
        chart.birth_date,
        replace(config, numerology_life_path_method=other_method),
    )
    _life_path_block(lines, chart.life_path, adopted=True)
    _life_path_block(lines, other_lp, adopted=False)
    lines.append("")
    lines.append("### バースデー")
    lines.append("")
    lines.append(
        f"- バースデー（生まれた日のみ）: {chart.birthday.notation}"
        f" [{TAG_CALC}]"
    )
    lines.extend(_reduced_detail_lines(chart.birthday))
    lines.append("")


# ---------------------------------------------------------------------------
# 名前由来の数
# ---------------------------------------------------------------------------


def _reason_for(reasons: tuple[str, ...], key: str) -> str | None:
    for reason in reasons:
        if reason.startswith(f"{key}:"):
            return reason
    return None


def _name_number_line(
    lines: list[str],
    label: str,
    key: str,
    rn: ReducedNumber | None,
    reasons: tuple[str, ...],
    candidates: tuple[ReducedNumber, ...] = (),
) -> None:
    if rn is None:
        reason = _reason_for(reasons, key) or f"{key}: 判定不能"
        lines.append(f"- {label}: {TAG_UNKNOWN}（{reason}）")
        return
    lines.append(f"- {label}: {rn.notation} [{TAG_CALC}]")
    lines.extend(_reduced_detail_lines(rn))
    for cand in candidates:
        lines.append(
            f"  - {label}の候補（Y の判定保留を母音として扱った場合）: "
            f"{cand.notation} [{TAG_CAND}：判定保留に対する代替結果]"
        )
        lines.extend(_reduced_detail_lines(cand, indent="    "))


def _names_section(
    lines: list[str],
    name_results: tuple[NameNumbers, ...],
    number: int,
    unknown_items: list[tuple[str, str]],
) -> None:
    """名前由来の数。名前が無ければ判定不能として明示する。"""
    lines.append(f"## {number}. 名前由来の数")
    lines.append("")
    if not name_results:
        lines.append(
            f"名前由来の数: {TAG_UNKNOWN}"
            "（名前が入力されていないため、Expression / Soul Urge / "
            "Personality は判定しない。名前由来の数を推測で埋めず、"
            "0 や 1 も代入しない）"
        )
        lines.append("")
        unknown_items.append((
            "名前由来の数（Expression / Soul Urge / Personality）",
            "名前が入力されていないため判定不能。名前由来の数を推測で"
            "埋めず、0 や 1 も代入しない。",
        ))
        return
    for i, result in enumerate(name_results):
        name = result.name
        role_label = _ROLE_LABELS.get(name.role, name.role)
        lines.append(f"### 名前 {i + 1}: 役割 {name.role}（{role_label}）")
        lines.append("")
        lines.append(
            f"- 元の名前: {name.original if name.original else '（記録なし）'}"
        )
        lines.append(
            f"- 読み: {name.reading if name.reading else '（記録なし）'}"
        )
        lines.append(f"- ローマ字表記（計算対象）: {name.romanized}")
        lines.append(
            "- ローマ字表記方式: "
            + (
                name.romanization_system
                if name.romanization_system
                else "（未指定）"
            )
        )
        lines.append(
            "- 変換表: "
            f"{_NAME_CHART_LABELS.get(result.chart_name, result.chart_name)}"
        )
        if name.role != "birth":
            lines.append(
                "- 注記: 出生名以外の名前で計算した数であり、出生名の数"
                "とは区別して保持する"
            )
        lines.append("- パーツ別集計:")
        lines.append("")
        lines.append("| パーツ | 全文字の合計 | 母音の合計 | 子音の合計 | パーツ合計の還元 |")
        lines.append("|---|---|---|---|---|")
        for part in result.parts:
            lines.append(
                f"| {part.text} | {part.total} | {part.vowel_total} | "
                f"{part.consonant_total} | {part.reduced.notation} |"
            )
        lines.append("")
        reasons = result.undetermined_reasons
        _name_number_line(
            lines, "Expression（全文字）", "expression",
            result.expression, reasons,
        )
        _name_number_line(
            lines, "Soul Urge（母音のみ）", "soul_urge",
            result.soul_urge, reasons, result.soul_urge_candidates,
        )
        _name_number_line(
            lines, "Personality（子音のみ）", "personality",
            result.personality, reasons, result.personality_candidates,
        )
        for part_index, position in result.ambiguous_y:
            word = (
                result.parts[part_index].text
                if part_index < len(result.parts)
                else "?"
            )
            lines.append(
                f"- Y の判定保留: パーツ {part_index + 1}「{word}」の"
                f"位置 {position} の Y は機械判定できないため保留とした"
                "（主結果では子音として扱い、母音として扱った代替結果を"
                f"候補として併記する） [{TAG_CAND}]"
            )
        for note in result.notes:
            lines.append(f"- 注記: {note}")
        lines.append("")
        for reason in reasons:
            unknown_items.append((
                f"名前（役割 {name.role}）の判定不能項目",
                reason,
            ))


# ---------------------------------------------------------------------------
# 時間軸 (ピナクル・チャレンジ・パーソナルサイクル)
# ---------------------------------------------------------------------------


def _cycles_section(
    lines: list[str],
    chart: NumerologyChart,
    config: MeijutsuConfig,
    as_of: date | None,
    number: int,
    unknown_items: list[tuple[str, str]],
) -> None:
    lines.append(f"## {number}. 時間軸")
    lines.append("")
    pin = chart.pinnacles
    lines.append("### ピナクル")
    lines.append("")
    lines.append(
        f"- 構成要素の基礎数（数字根）: 月 = {pin.month_base}／"
        f"日 = {pin.day_base}／年 = {pin.year_base}"
    )
    lines.append(
        f"- 第 1 ピナクルの終了年齢: 36 − ライフパスの基礎数 "
        f"{chart.life_path.result.root} = {pin.first_end_age} 歳"
    )
    lines.append(
        "- ピナクルの還元ではマスターナンバーは保持しない"
        "（仕様に定めが無いため）。カルミックデットの検出は §1 の"
        "検出範囲の設定に従う"
    )
    lines.append("")
    lines.append("| ピナクル | 元の数 | 採用値 | 表記 | カルミックデット | 期間（年齢） |")
    lines.append("|---|---|---|---|---|---|")
    for p in pin.pinnacles:
        if p.end_age is None:
            period = f"{p.start_age} 歳以降（残りの期間）"
        else:
            period = f"{p.start_age} 歳 〜 {p.end_age} 歳"
        karmic = (
            f"該当する（{p.number.karmic_debt}）"
            if p.number.karmic_debt is not None
            else "検出なし"
        )
        lines.append(
            f"| 第{p.index} | {p.number.raw} | {p.number.value} | "
            f"{p.number.notation} | {karmic} | {period} |"
        )
    lines.append("")
    lines.append("### チャレンジ")
    lines.append("")
    ch = chart.challenges
    # 式の絶対値記号は Markdown 表の区切りと衝突しないよう全角 ｜ で書く
    formulas = (
        ("C1", f"｜月 − 日｜ = ｜{ch.month_base} − {ch.day_base}｜"),
        ("C2", f"｜日 − 年｜ = ｜{ch.day_base} − {ch.year_base}｜"),
        ("C3", "｜C1 − C2｜"),
        ("C4", f"｜月 − 年｜ = ｜{ch.month_base} − {ch.year_base}｜"),
    )
    lines.append("| チャレンジ | 式 | 値 |")
    lines.append("|---|---|---|")
    for (label, formula), value in zip(formulas, ch.challenges):
        lines.append(f"| {label} | {formula} | {value} |")
    lines.append("")
    lines.append(
        "- チャレンジは Jordan / Decoz 型の 4 チャレンジである"
        f" [{TAG_CALC}]"
    )
    if 0 in ch.challenges:
        lines.append(
            "- 0 チャレンジが含まれている。0 は 0 のまま保持し、解釈は"
            "付けない（0 の解釈は著者間で割れる。対象外の一覧を参照）"
        )
    lines.append("")
    lines.append("### パーソナルサイクル")
    lines.append("")
    if as_of is None:
        lines.append(
            f"パーソナルイヤー／マンス／デー: {TAG_UNKNOWN}"
            "（対象日（--as-of）が未指定のため判定していない。"
            "今日で代用しない）"
        )
        lines.append("")
        unknown_items.append((
            "パーソナルイヤー／マンス／デー",
            "対象日（--as-of）が未指定のため判定していない。"
            "今日で代用しない。",
        ))
        return
    lines.append(f"- 対象日: {as_of.isoformat()} [{TAG_CALC}]")
    lines.append(
        "- パーソナルイヤーの切り替わり: "
        f"{_PY_BOUNDARY_LABELS.get(config.numerology_personal_year_boundary, config.numerology_personal_year_boundary)}"
    )
    py = personal_year(chart.birth_date, as_of, config)
    pm = personal_month(chart.birth_date, as_of, config)
    pd = personal_day(chart.birth_date, as_of, config)
    lines.append(f"- パーソナルイヤー: {py.notation} [{TAG_CALC}]")
    lines.extend(_reduced_detail_lines(py))
    lines.append(f"- パーソナルマンス: {pm.notation} [{TAG_CALC}]")
    lines.extend(_reduced_detail_lines(pm))
    lines.append(f"- パーソナルデー: {pd.notation} [{TAG_CALC}]")
    lines.extend(_reduced_detail_lines(pd))
    lines.append("")


# ---------------------------------------------------------------------------
# 旧暦変換の記録
# ---------------------------------------------------------------------------


def _lunar_text(lunar: LunarBirthDate) -> str:
    text = f"{lunar.year}年{lunar.month}月{lunar.day}日"
    if lunar.is_leap:
        text += "（閏月）"
    return text


def _conversion_section(
    lines: list[str],
    conversion: LunarBirthConversion,
    number: int,
) -> None:
    lines.append(f"## {number}. 旧暦変換の記録")
    lines.append("")
    lines.append(f"- 入力された旧暦日付: {_lunar_text(conversion.source)}")
    lines.append(
        "- 変換方式: sukuyo モジュールの日本式旧暦再構成（グレゴリオ暦"
        "→ 旧暦）を走査する逆変換。旧暦の日付をそのまま西暦の年月日"
        "として計算はしない"
    )
    if conversion.status == "confirmed" and conversion.gregorian is not None:
        lines.append(
            f"- 変換結果: {TAG_CALC}（一致するグレゴリオ暦日が 1 つだけ"
            "見つかった）"
        )
        lines.append(
            f"- 変換後のグレゴリオ暦日: {conversion.gregorian.isoformat()}"
            "（計算にはこの日付を使う）"
        )
    else:
        lines.append(f"- 変換結果: {TAG_UNKNOWN}")
        if conversion.candidates:
            lines.append(
                "- 変換候補: "
                + "、".join(d.isoformat() for d in conversion.candidates)
                + "（複数一致したため単一の日付として確定させない）"
            )
        if conversion.reason:
            lines.append(f"- 判定不能の理由: {conversion.reason}")
    for note in conversion.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")


# ---------------------------------------------------------------------------
# 最終 2 節 (判定不能の一覧・未実装/対象外の一覧)
# ---------------------------------------------------------------------------


def _unknown_section(
    lines: list[str], items: list[tuple[str, str]], number: int
) -> None:
    """入力の不確実性と判定不能の一覧 (重複を除いて順序を保つ)。"""
    lines.append(f"## {number}. 入力の不確実性と判定不能の一覧")
    lines.append("")
    seen: set[tuple[str, str]] = set()
    unique: list[tuple[str, str]] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    if not unique:
        lines.append("判定不能の項目はない。")
        lines.append("")
        return
    lines.append("| 項目 | 状態 | 理由 |")
    lines.append("|---|---|---|")
    for item, reason in unique:
        lines.append(f"| {item} | {TAG_UNKNOWN} | {reason} |")
    lines.append("")
    lines.append(
        "以上は推測で埋めていない項目の一覧である。"
        "本レポートに数の意味の解釈（占断 prose）は含まれない。"
    )
    lines.append("")


def _out_of_scope_items() -> list[tuple[str, str]]:
    """数秘術の未実装・対象外 (レポート共通)。"""
    return [
        (
            "ヘブライ文字のゲマトリア（Mispar Hechrechi 等）",
            "対象外。「カバラ式」という名前だけの変換表は作らない"
            "（調査 #08 §3-3）。",
        ),
        (
            "Sepharial のカバラ式変換表",
            "対象外。ピタゴラス式・カルデア式とは別の体系として分離し、"
            "本実装には含めない。",
        ),
        (
            "W の母音扱い",
            "一部の方式で母音扱いする例があるが少数派であり、仕様が"
            "確定していないため未実装。W は常に子音として扱う。",
        ),
        (
            "0 チャレンジの解釈",
            "0 の解釈は著者間で割れるため、計算結果（0 のまま保持）への"
            "解釈付けは行わない。",
        ),
        (
            "日本語名の自動ローマ字化",
            "漢字・かなから自動ではローマ字化しない（統一規則が無い"
            "ため）。ローマ字表記で入力し、採用した表記と方式を記録する。",
        ),
        (
            "数の意味の解釈（占断 prose）",
            "本レポートは計算結果と還元の過程の転記のみであり、数の"
            "意味の解釈文は生成しない（仕様に無い解釈は作らない）。",
        ),
    ]


def _out_of_scope_section(lines: list[str], number: int) -> None:
    lines.append(f"## {number}. 未実装・対象外の一覧")
    lines.append("")
    lines.append("| 項目 | 扱い |")
    lines.append("|---|---|")
    for item, handling in _out_of_scope_items():
        lines.append(f"| {item} | {handling} |")
    lines.append("")


# ---------------------------------------------------------------------------
# グレゴリオ暦入力のレポート
# ---------------------------------------------------------------------------


def build_numerology_report(
    birth_date: date,
    names: list[NameInput] | tuple[NameInput, ...] | None = None,
    config: MeijutsuConfig | None = None,
    *,
    as_of: date | None = None,
) -> str:
    """グレゴリオ暦の生年月日から構造化レポート (Markdown) を組み立てる。

    names は NameInput の列 (役割つき)。無い場合は名前由来の数を
    判定不能とし、生年月日由来の数だけを返す。
    as_of はパーソナルサイクルの判定対象日。None の場合は判定せず
    判定不能として明示する (今日で代用しない)。
    数の意味の解釈 (占断 prose) は生成しない。返すのは計算結果と
    還元の過程の転記のみ。
    """
    config = config or MeijutsuConfig()
    chart = build_numerology_chart(birth_date, names, config)
    unknown_items: list[tuple[str, str]] = []

    lines = _intro_lines("数秘術 構造化レポート")

    # ------------------------------------------------------------------
    # ① 入力情報と使用プロファイル
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と使用プロファイル")
    lines.append("")
    lines.append(f"- 生年月日（グレゴリオ暦）: {birth_date.isoformat()} [{TAG_CALC}]")
    lines.append("- 入力の暦種別: グレゴリオ暦（新暦）として解釈した")
    if names:
        roles = "、".join(
            f"{n.role}（{_ROLE_LABELS.get(n.role, n.role)}）" for n in names
        )
        lines.append(f"- 名前の入力: {len(names)} 件（役割: {roles}）")
    else:
        lines.append("- 名前の入力: なし（§3 参照）")
    if as_of is not None:
        lines.append(f"- 判定対象日（パーソナルサイクル）: {as_of.isoformat()} [{TAG_CALC}]")
    else:
        lines.append("- 判定対象日（パーソナルサイクル）: 未指定（§4 参照）")
    lines.extend(_profile_lines(config))
    lines.append("")

    # ------------------------------------------------------------------
    # ② 生年月日由来の数 / ③ 名前由来の数 / ④ 時間軸
    # ------------------------------------------------------------------
    _birth_numbers_section(lines, chart, config, 2)
    _names_section(lines, chart.names, 3, unknown_items)
    if chart.names and chart.canonical_name is None:
        unknown_items.append((
            "出生名（役割 birth）の数",
            "出生名が入力されていないため判定不能。入力された他の役割"
            "の名前の数は、出生名の数とは区別して保持する。",
        ))
    _cycles_section(lines, chart, config, as_of, 4, unknown_items)

    # ------------------------------------------------------------------
    # ⑤ 判定不能の一覧 / ⑥ 未実装・対象外の一覧
    # ------------------------------------------------------------------
    _unknown_section(lines, unknown_items, 5)
    _out_of_scope_section(lines, 6)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 旧暦入力のレポート
# ---------------------------------------------------------------------------


def build_numerology_report_from_lunar(
    lunar: LunarBirthDate,
    names: list[NameInput] | tuple[NameInput, ...] | None = None,
    config: MeijutsuConfig | None = None,
    *,
    as_of: date | None = None,
) -> str:
    """旧暦 (日本式太陰太陽暦) の生年月日から構造化レポートを組み立てる。

    変換の記録 (元の旧暦日付と変換後のグレゴリオ暦日) を必ず含める。
    変換できない場合は例外にせず、変換の記録と判定不能の理由を
    レポートに残す。その場合、生年月日由来の数は出さないが、
    名前由来の数は生年月日に依存しないため計算する。
    """
    config = config or MeijutsuConfig()
    conversion = convert_lunar_birth_date(lunar, config)
    name_inputs = list(names) if names is not None else []
    unknown_items: list[tuple[str, str]] = []

    lines = _intro_lines("数秘術 構造化レポート（旧暦入力）")

    # ------------------------------------------------------------------
    # ① 入力情報と使用プロファイル
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と使用プロファイル")
    lines.append("")
    lines.append(f"- 生年月日（旧暦）: {_lunar_text(lunar)}")
    lines.append(
        "- 入力の暦種別: 日本式旧暦（太陰太陽暦）。グレゴリオ暦へ変換"
        "してから計算する（§2 参照）"
    )
    if name_inputs:
        roles = "、".join(
            f"{n.role}（{_ROLE_LABELS.get(n.role, n.role)}）"
            for n in name_inputs
        )
        lines.append(f"- 名前の入力: {len(name_inputs)} 件（役割: {roles}）")
    else:
        lines.append("- 名前の入力: なし")
    if as_of is not None:
        lines.append(f"- 判定対象日（パーソナルサイクル）: {as_of.isoformat()} [{TAG_CALC}]")
    else:
        lines.append("- 判定対象日（パーソナルサイクル）: 未指定")
    lines.extend(_profile_lines(config))
    lines.append("")

    # ------------------------------------------------------------------
    # ② 旧暦変換の記録
    # ------------------------------------------------------------------
    _conversion_section(lines, conversion, 2)

    if conversion.status != "confirmed" or conversion.gregorian is None:
        # 変換できない場合: 生年月日由来の数は出さない。名前由来の数
        # だけを計算し、残りは判定不能として明示する。
        name_results = tuple(
            compute_name_numbers(n, config) for n in name_inputs
        )
        _names_section(lines, name_results, 3, unknown_items)
        lines.append("## 4. 生年月日由来の数と時間軸")
        lines.append("")
        lines.append(
            f"生年月日由来の数（ライフパス・バースデー・ピナクル・"
            f"チャレンジ）とパーソナルサイクル: {TAG_UNKNOWN}"
            "（旧暦の生年月日をグレゴリオ暦へ変換できないため、"
            "生年月日が確定せず判定しない）"
        )
        lines.append("")
        unknown_items.append((
            "生年月日由来の数と時間軸すべて",
            "旧暦の生年月日をグレゴリオ暦へ変換できないため判定不能: "
            f"{conversion.reason}",
        ))
        _unknown_section(lines, unknown_items, 5)
        _out_of_scope_section(lines, 6)
        return "\n".join(lines)

    chart = build_numerology_chart(
        conversion.gregorian,
        name_inputs,
        config,
        source_calendar="japanese_lunisolar",
        source_lunar_date=lunar,
    )
    lines.append(
        f"- 計算に使うグレゴリオ暦日: {conversion.gregorian.isoformat()}"
        "（§2 の変換結果）"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ③ 生年月日由来の数 / ④ 名前由来の数 / ⑤ 時間軸
    # ------------------------------------------------------------------
    _birth_numbers_section(lines, chart, config, 3)
    _names_section(lines, chart.names, 4, unknown_items)
    if chart.names and chart.canonical_name is None:
        unknown_items.append((
            "出生名（役割 birth）の数",
            "出生名が入力されていないため判定不能。入力された他の役割"
            "の名前の数は、出生名の数とは区別して保持する。",
        ))
    _cycles_section(lines, chart, config, as_of, 5, unknown_items)

    # ------------------------------------------------------------------
    # ⑥ 判定不能の一覧 / ⑦ 未実装・対象外の一覧
    # ------------------------------------------------------------------
    _unknown_section(lines, unknown_items, 6)
    _out_of_scope_section(lines, 7)

    return "\n".join(lines)


# 後方互換・別名
generate_numerology_report = build_numerology_report
build_numerology_markdown_report = build_numerology_report
generate_numerology_report_from_lunar = build_numerology_report_from_lunar


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_name_option(raw: str) -> NameInput:
    """--name の値 "役割:ローマ字表記|original=..|reading=..|system=.."
    を NameInput に変換する。形式が不正なら ValueError。"""
    parts = raw.split("|")
    head = parts[0]
    if ":" not in head:
        raise ValueError(
            f"--name の形式が不正です (役割:ローマ字表記): {raw!r}"
        )
    role, romanized = head.split(":", 1)
    role = role.strip()
    romanized = romanized.strip()
    if not romanized:
        raise ValueError(f"--name のローマ字表記が空です: {raw!r}")
    kwargs: dict[str, str] = {}
    keymap = {
        "original": "original",
        "reading": "reading",
        "system": "romanization_system",
    }
    for extra in parts[1:]:
        if "=" not in extra:
            raise ValueError(
                f"--name の追加指定の形式が不正です (キー=値): {extra!r}"
            )
        key, value = extra.split("=", 1)
        key = key.strip()
        if key not in keymap:
            raise ValueError(
                f"--name の追加指定のキーが不明です: {key!r}"
                " (original / reading / system のいずれか)"
            )
        kwargs[keymap[key]] = value.strip()
    return NameInput(role=role, romanized=romanized, **kwargs)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.numerology.report",
        description="数秘術 構造化レポートを標準出力に出す",
    )
    parser.add_argument(
        "birth_date",
        nargs="?",
        default=None,
        help="生年月日 YYYY-MM-DD (グレゴリオ暦。--lunar-date とは"
             "併用できない)",
    )
    parser.add_argument(
        "--lunar-date",
        default=None,
        help="旧暦の生年月日 YYYY-MM-DD (日本式旧暦の年・月・日。"
             "グレゴリオ暦へ変換してから計算する)",
    )
    parser.add_argument(
        "--lunar-leap",
        action="store_true",
        help="--lunar-date の月を閏月として扱う",
    )
    parser.add_argument(
        "--as-of",
        default=None,
        help="パーソナルサイクルの判定対象日 YYYY-MM-DD "
             "(未指定なら判定しない)",
    )
    parser.add_argument(
        "--name",
        action="append",
        default=[],
        metavar="ROLE:ROMANIZED",
        help="名前の入力 (複数指定可)。形式: \"birth:HENRY ELDER\"。"
             "後に \"|original=元の名前\" \"|reading=読み\" "
             "\"|system=hepburn|kunrei|passport|user_supplied\" を"
             "続けられる",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.birth_date is not None and args.lunar_date is not None:
        print(
            "入力形式エラー: 生年月日と --lunar-date は同時に指定できません",
            file=sys.stderr,
        )
        return 2
    if args.birth_date is None and args.lunar_date is None:
        print(
            "入力形式エラー: 生年月日 (YYYY-MM-DD) か --lunar-date の"
            "いずれかを指定してください",
            file=sys.stderr,
        )
        return 2
    if args.lunar_leap and args.lunar_date is None:
        print(
            "入力形式エラー: --lunar-leap は --lunar-date と組み合わせて"
            "使います",
            file=sys.stderr,
        )
        return 2
    birth_date: date | None = None
    if args.birth_date is not None:
        try:
            birth_date = date.fromisoformat(args.birth_date)
        except ValueError as e:
            print(
                f"入力形式エラー: {e} (日付は YYYY-MM-DD)", file=sys.stderr
            )
            return 2
    lunar: LunarBirthDate | None = None
    if args.lunar_date is not None:
        try:
            lunar_date = date.fromisoformat(args.lunar_date)
        except ValueError as e:
            print(
                f"入力形式エラー: {e} (--lunar-date は YYYY-MM-DD)",
                file=sys.stderr,
            )
            return 2
        lunar = LunarBirthDate(
            year=lunar_date.year,
            month=lunar_date.month,
            day=lunar_date.day,
            is_leap=args.lunar_leap,
        )
    as_of: date | None = None
    if args.as_of is not None:
        try:
            as_of = date.fromisoformat(args.as_of)
        except ValueError as e:
            print(
                f"入力形式エラー: {e} (--as-of は YYYY-MM-DD)",
                file=sys.stderr,
            )
            return 2
    names: list[NameInput] = []
    for raw_name in args.name:
        try:
            names.append(_parse_name_option(raw_name))
        except ValueError as e:
            print(f"入力形式エラー: {e}", file=sys.stderr)
            return 2
    if lunar is not None:
        report = build_numerology_report_from_lunar(
            lunar, names, as_of=as_of
        )
    else:
        assert birth_date is not None
        report = build_numerology_report(birth_date, names, as_of=as_of)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
