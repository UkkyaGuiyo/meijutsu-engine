"""九星気学の構造化レポート生成 (Phase 24。四柱推命側 report.py・
紫微斗数側 ziwei/report.py・算命学側 sanmei/report.py・西洋占星術側
western/report.py・インド占星術側 vedic/report.py・宿曜占星術側
sukuyo/report.py の作法を踏襲)。

位置づけ:
- 本モジュールは九星気学エンジン (chart.py の本命星・月命星・日命星・
  時命星と年盤・月盤・日盤・時盤、calendar.py の日盤解決、
  keisha.py の傾斜宮、directions.py の方位の吉凶判定) の結果を、
  人間が読める日本語の構造化レポート (Markdown) として組み立てる
  だけである。
- エンジンが出していない解釈・意味付け・吉凶判断を文章で創作しない。
  判定名・方位名そのものは出すが、その意味の説明文は仕様に無い
  ので書かない。

基準プロファイル:
- 園田真次郎『干支九星閏解説』(1930)・『改正方位明鑑』(1934) を
  基準とする (E.L.I.S. 調査 #07 の回収済み裁定)。九星気学は大正期に
  日本の九星術・方鑑学が「気学」として体系化された実務規則であり、
  古代中国から一つの完成した占術として伝わったものではない
  (調査 #07 §8)。その前提をレポート内でも明示する。

確度表示の原則 (他命術のレポートと共通):
- レポート内の項目に「確定 (計算) ／候補 (併記) ／判定不能／対象外」
  の区別を付ける。
  - 確定 (計算): 本命星・月命星・盤の生成・方位の機械判定などの
    決定的計算の結果。
  - 候補 (併記): 入力欠落 (出生時刻不明で立春・節入り当日に当たる
    等) のため複数候補が残るもの。推測で 1 つに決めない。
  - 判定不能: 入力欠落や仕様未設定のため、エンジンが返せないもの。
    推測で埋めず、最終節「入力の不確実性と判定不能の一覧」に明示
    する。
  - 対象外: 設定により計算しないもの (時盤の無効化など)。

入力欠落への対処:
- 出生時刻不明 (build_kyusei_time_unknown_report): 立春・節入り
  当日に当たれば本命星・月命星は候補を併記し、時命星は判定不能と
  する。候補が残る星については盤を生成せず、方位判定も行わない。
- 方位判定の対象日 (--as-of) 未指定: 方位判定は行わず、判定不能
  として明示する (今日で代用しない)。対象時刻 (--as-of-time) が
  無ければ時盤の方位判定は行わない。
- 参考表示の項目 (初期設定では月命殺・月命的殺と定位対冲) は
  凶方位と区別して明記する。

使い方 (CLI):
    python -m meijutsu_engine.kyusei.report 1928-01-20 --birth-time 12:00
    python -m meijutsu_engine.kyusei.report 1928-01-20 --birth-time 12:00 \
        --as-of 2026-12-04
    python -m meijutsu_engine.kyusei.report 2026-02-04 --time-unknown
    python -m meijutsu_engine.kyusei.report 2022-08-10 --birth-time 12:00 \
        --gender female
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, time

from ..chart import day_cycle_index, year_cycle_index
from ..config import MeijutsuConfig
from ..constants import BRANCHES
from .calendar import DayResolution
from .chart import (
    KyuseiChart,
    StarResult,
    build_day_chart,
    build_hour_chart,
    build_kyusei_chart,
    flying_chart,
    month_index_of,
    month_star,
    solar_year_of,
    star_palace,
    year_star,
)
from .constants import (
    MONTH_NAMES,
    PALACES,
    STAR_NAMES,
    STATUS_CANDIDATES,
    STATUS_CONFIRMED,
    STATUS_NOT_APPLICABLE,
    STATUS_UNDETERMINED,
)
from .directions import (
    DirectionAnalysis,
    analyze_directions,
    check_doukai,
    direction_relations,
    favorable_directions,
)
from .keisha import KeishaResult, inclination_for_chart

# 確度タグ (他命術のレポートと同じ表記法)
TAG_CONFIRMED = "確定（計算）"
TAG_CANDIDATES = "候補（併記）"
TAG_UNDETERMINED = "判定不能"
TAG_NA = "対象外"

_STATUS_TAGS = {
    STATUS_CONFIRMED: TAG_CONFIRMED,
    STATUS_CANDIDATES: TAG_CANDIDATES,
    STATUS_UNDETERMINED: TAG_UNDETERMINED,
    STATUS_NOT_APPLICABLE: TAG_NA,
}

# 理由コード -> 日本語の説明 (結果の notes と併せて表示する)
_REASON_TEXT = {
    "birth_time_unknown_on_risshun":
        "立春当日で出生時刻が不明なため、前年・当年の候補を併記する",
    "birth_time_unknown_on_setsuiri":
        "節入り当日で出生時刻が不明なため、前月・当月の候補を併記する",
    "birth_time_unknown_with_hour23_day_boundary":
        "日界=hour_23 で出生時刻が不明なため、当日・翌日の候補を併記する",
    "birth_time_missing":
        "出生時刻が無いため判定できない",
    "hour_chart_disabled":
        "時盤は設定 kyusei_hour_chart_enabled=False のため計算しない",
    "gender_unknown_for_goou_gender_specific":
        "五黄・五黄で男女別表を使う方式だが性別が不明なため、"
        "男性=兌宮・女性=乾宮の候補を併記する",
    "keisha_none_in_opposite_home_palace":
        "五黄・五黄は定位の裏卦方式では傾斜なしとされる "
        "(この方式での確定結果であり、未確定ではない)",
    "honmei_or_getsumei_undetermined":
        "本命星・月命星のどちらかが確定していないため、傾斜宮も"
        "判定不能とする (推測で埋めない)",
    "keisha_depends_on_star_candidates":
        "本命星・月命星の候補の組み合わせにより傾斜宮が複数に分かれる",
}

_DUN_LABELS = {
    "yang": "陽遁",
    "yin": "陰遁",
    "leap": "置閏期間",
}
_LEAP_PHASE_LABELS = {
    "first": "前半（旧遁の方向を継続）",
    "duplicate": "甲午の重複日",
    "second": "後半（新遁の方向へ進行）",
}
_DAY_BOUNDARY_LABELS = {
    "midnight": "midnight（午前0時。園田 1930 方式）",
    "hour_23": "hour_23（23時から翌日の日盤）",
}
_HOUR_ATTRIBUTION_LABELS = {
    "next_day": "next_day（23時台は翌日の子刻）",
    "same_day": "same_day（23時台は当日の子刻）",
}
_KEISHA_PROFILE_LABELS = {
    "centered": "centered（同星時は中宮傾斜として扱う）",
    "opposite_home_palace":
        "opposite_home_palace（同星時は定位の裏卦を採用。五黄は傾斜なし）",
    "gender_specific":
        "gender_specific（五黄・五黄のみ男女別表。その他の同星は裏卦方式）",
}
_BREAK_SCOPE_LABELS = {
    "palace": "palace（冲支が属する宮全体）",
    "branch_30deg": "branch_30deg（冲支の30度セクターのみ）",
}
_SATSU_MODE_LABELS = {
    "reference": "reference（判定するが参考表示とし、凶方位には含めない）",
    "active": "active（凶方位に含める）",
    "disabled": "disabled（判定しない）",
}
_OPPOSITION_MODE_LABELS = {
    "reference": "reference（検出のみ。凶方位には含めない）",
    "bad": "bad（凶方位に含める）",
    "disabled": "disabled（検出しない）",
}
_GENDER_LABELS = {"male": "男性", "female": "女性"}

# 方位の表示順 (北から時計回り)
_COMPASS_ORDER = (
    "north", "northeast", "east", "southeast",
    "south", "southwest", "west", "northwest",
)
# 盤の作図 (南を上にした 3x3 配置)
_GRID_ROWS = (
    ("southeast", "south", "southwest"),
    ("east", "center", "west"),
    ("northeast", "north", "northwest"),
)

_CHART_KIND_LABELS = {
    "year": "年盤",
    "month": "月盤",
    "day": "日盤",
    "hour": "時盤",
}


# ---------------------------------------------------------------------------
# 表示ヘルパー
# ---------------------------------------------------------------------------


def _star_label(star: int | None) -> str:
    if star is None:
        return "−"
    return STAR_NAMES[star]


def _palace_label(key: str | None) -> str:
    if key is None:
        return "−"
    info = PALACES[key]
    return f"{info.name}（{info.direction}）"


def _palace_list(keys) -> str:
    key_set = set(keys)
    ordered = [k for k in _COMPASS_ORDER if k in key_set]
    ordered += [k for k in keys if k not in _COMPASS_ORDER]
    if not ordered:
        return "なし"
    return "、".join(_palace_label(k) for k in ordered)


def _status_tag(status: str) -> str:
    return _STATUS_TAGS.get(status, status)


def _reason_text(reason: str | None) -> str | None:
    if reason is None:
        return None
    return _REASON_TEXT.get(reason, reason)


def _star_result_cells(result: StarResult) -> tuple[str, str, str]:
    """(星の表示, 状態タグ, 理由・注記) を返す。"""
    if result.status == STATUS_CONFIRMED:
        value_text = _star_label(result.value)
    elif result.status == STATUS_CANDIDATES:
        value_text = "・".join(_star_label(s) for s in result.candidates)
    else:
        value_text = "−"
    parts: list[str] = []
    reason = _reason_text(result.reason)
    if reason:
        parts.append(reason)
    parts.extend(result.notes)
    return value_text, _status_tag(result.status), "／".join(parts)


def _chart_grid(lines: list[str], chart: dict[str, int]) -> None:
    """九宮盤を南を上にした 3x3 の表で描く。"""
    lines.append("|  |  |  |")
    lines.append("|---|---|---|")
    for row in _GRID_ROWS:
        cells = [
            f"{PALACES[p].name} {_star_label(chart[p])}" for p in row
        ]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")


def _resolution_lines(res: DayResolution) -> list[str]:
    """日盤の解決根拠 (遁・三元・置閏) の表示行。"""
    out: list[str] = []
    out.append(f"  - 遁: {_DUN_LABELS.get(res.dun, res.dun)}")
    if res.dun == "leap":
        out.append(
            "  - 三元: 置閏期間のため元には属さない"
            f"（閏の局面: {_LEAP_PHASE_LABELS.get(res.leap_phase or '', res.leap_phase)}）"
        )
    else:
        out.append(
            f"  - 三元: {res.gen}（元の開始星: {_star_label(res.gen_start_star)}）"
        )
    out.append(
        f"  - 現在の遁の切り替え日（甲子日）: {res.switch_date.isoformat()}"
        f"／切り替え日からの経過: {res.days_from_switch} 日"
    )
    if res.next_switch_date is not None:
        out.append(
            f"  - 次の切り替え日: {res.next_switch_date.isoformat()}"
            f"／切り替え間隔: {res.gap_days} 日"
            + ("（置閏あり）" if res.gap_days == 240 else "（通常）")
        )
    else:
        out.append("  - 次の切り替え日: 算出範囲外のため未提示")
    out.append(f"  - 至の計算に使った節気バックエンド: {res.solar_term_backend}")
    for note in res.notes:
        out.append(f"  - 注記: {note}")
    return out


# ---------------------------------------------------------------------------
# 各節の描画
# ---------------------------------------------------------------------------


def _profile_section(
    lines: list[str],
    chart: KyuseiChart,
    config: MeijutsuConfig,
    gender: str | None,
    number: int,
) -> None:
    """入力情報と使用プロファイル (基準プロファイルの明示を含む)。"""
    lines.append(f"## {number}. 入力情報と使用プロファイル")
    lines.append("")
    birth = chart.birth
    if isinstance(birth, datetime):
        lines.append(
            f"- 出生日時: {birth.strftime('%Y-%m-%d %H:%M')}"
            f"（JST として扱う） [{TAG_CONFIRMED}]"
        )
    else:
        lines.append(
            f"- 生年月日: {birth.isoformat()}（出生時刻は不明）"
            f" [{TAG_UNDETERMINED}：時刻]"
        )
    if chart.solar_year is not None:
        lines.append(f"- 節年: {chart.solar_year} 年 [{TAG_CONFIRMED}]")
    else:
        lines.append(
            f"- 節年: {TAG_CANDIDATES}"
            "（立春当日で出生時刻が不明なため、節年も候補に分かれる）"
        )
    if chart.month_index is not None:
        lines.append(
            f"- 節月: {MONTH_NAMES[chart.month_index]} [{TAG_CONFIRMED}]"
        )
    else:
        lines.append(
            f"- 節月: {TAG_CANDIDATES}"
            "（節入り当日で出生時刻が不明なため、節月も候補に分かれる）"
        )
    lines.append(
        "- 性別: "
        + (
            _GENDER_LABELS[gender]
            + "（傾斜宮の同星特例のうち男女別表を使う方式でのみ使う）"
            if gender is not None
            else "未指定（傾斜宮の男女別表を使う方式では候補併記になる）"
        )
    )
    lines.append(
        "- 基準プロファイル: 園田真次郎『干支九星閏解説』(1930)・"
        "『改正方位明鑑』(1934) を基準とする（E.L.I.S. 調査 #07）。"
        "九星気学は大正期に日本の九星術・方鑑学が「気学」として"
        "体系化された実務規則であり、古代中国から一つの完成した"
        "占術として伝わったものではない"
    )
    lines.append("- 使用した設定:")
    lines.append(
        f"  - 節気バックエンド: {config.solar_term_backend}"
        "（実際に使われたものは結果の注記に明示される）"
    )
    lines.append(
        f"  - 甲子選択境界（kyusei_jiazi_cutoff）: {config.kyusei_jiazi_cutoff}"
        "（至の日の干支番号がこの値以下なら至より前の甲子日を取る）"
    )
    lines.append(
        "  - 日盤の日界（kyusei_day_boundary）: "
        + _DAY_BOUNDARY_LABELS.get(
            config.kyusei_day_boundary, config.kyusei_day_boundary
        )
        + "。時盤の子刻開始（23時）とは独立の設定"
    )
    lines.append(
        f"  - 置閏プロファイル（kyusei_leap_profile）: {config.kyusei_leap_profile}"
        "（園田 1930 方式のみ実装済み。別方式は対象外として最終節に明示）"
    )
    lines.append(
        "  - 時盤の計算（kyusei_hour_chart_enabled）: "
        + ("有効" if config.kyusei_hour_chart_enabled else "無効")
    )
    lines.append(
        "  - 子刻の帰属（kyusei_hour_day_attribution）: "
        + _HOUR_ATTRIBUTION_LABELS.get(
            config.kyusei_hour_day_attribution,
            config.kyusei_hour_day_attribution,
        )
    )
    lines.append(
        "  - 傾斜宮の同星特例（kyusei_keisha_profile）: "
        + _KEISHA_PROFILE_LABELS.get(
            config.kyusei_keisha_profile, config.kyusei_keisha_profile
        )
    )
    lines.append(
        "  - 破の対象範囲（kyusei_break_scope）: "
        + _BREAK_SCOPE_LABELS.get(
            config.kyusei_break_scope, config.kyusei_break_scope
        )
    )
    lines.append(
        "  - 月命殺・月命的殺の採用（kyusei_getsumei_satsu_mode）: "
        + _SATSU_MODE_LABELS.get(
            config.kyusei_getsumei_satsu_mode,
            config.kyusei_getsumei_satsu_mode,
        )
    )
    lines.append(
        "  - 定位対冲の扱い（kyusei_position_opposition_mode）: "
        + _OPPOSITION_MODE_LABELS.get(
            config.kyusei_position_opposition_mode,
            config.kyusei_position_opposition_mode,
        )
    )
    lines.append(
        "  - 最大吉方で「吉」に含める五行関係"
        "（kyusei_kippou_favorable_relations）: "
        + "・".join(config.kyusei_kippou_favorable_relations)
    )
    lines.append(
        "  - 最大吉方に月命星の観点を使うか（kyusei_kippou_use_getsumei）: "
        + ("使う" if config.kyusei_kippou_use_getsumei else "使わない")
    )
    for note in chart.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")


def _stars_section(
    lines: list[str],
    chart: KyuseiChart,
    number: int,
    unknown_items: list[tuple[str, str]],
) -> None:
    """本命星・月命星・日命星・時命星 (状態と理由つき)。"""
    lines.append(f"## {number}. 本命星・月命星・日命星・時命星")
    lines.append("")
    lines.append("| 項目 | 星 | 状態 | 理由・注記 |")
    lines.append("|---|---|---|---|")
    rows = (
        ("本命星（年家九星）", chart.honmei),
        ("月命星（月家九星）", chart.getsumei),
        ("日命星（日家九星）", chart.nichimei),
        ("時命星（時家九星）", chart.jimei),
    )
    for label, result in rows:
        value_text, tag, reason_text = _star_result_cells(result)
        lines.append(f"| {label} | {value_text} | {tag} | {reason_text} |")
        if result.status in (STATUS_CANDIDATES, STATUS_UNDETERMINED):
            unknown_items.append((
                label,
                _reason_text(result.reason)
                or "／".join(result.notes)
                or result.status,
            ))
        elif result.status == STATUS_NOT_APPLICABLE:
            unknown_items.append((
                label,
                "対象外: "
                + (
                    _reason_text(result.reason)
                    or "／".join(result.notes)
                    or "設定により計算しない"
                ),
            ))
    lines.append("")


def _natal_charts_section(
    lines: list[str],
    chart: KyuseiChart,
    number: int,
    unknown_items: list[tuple[str, str]],
) -> None:
    """出生盤 （年盤・月盤・日盤・時盤の九宮配置）。"""
    lines.append(f"## {number}. 出生盤（九宮配置）")
    lines.append("")
    lines.append(
        "盤は南を上にした配置で示す（作図の慣例）。飛泊は中宮から"
        "乾 → 兌 → 艮 → 離 → 坎 → 坤 → 震 → 巽 の順に星番号を +1 して"
        "生成する。陰遁でも盤内の飛泊順序は逆転させない。"
    )
    lines.append("")
    if chart.year_chart is not None:
        lines.append(
            f"### 年盤（中宮: {_star_label(chart.honmei.value)}＝本命星）"
        )
        lines.append("")
        _chart_grid(lines, chart.year_chart)
    else:
        lines.append("### 年盤")
        lines.append("")
        lines.append(
            f"年盤: {TAG_UNDETERMINED}"
            "（本命星が候補併記のため、盤を生成しない。候補ごとに"
            "盤を作って並べることはしない）"
        )
        lines.append("")
        unknown_items.append((
            "年盤の生成",
            "本命星が候補併記のため生成しない。",
        ))
    if chart.month_chart is not None:
        lines.append(
            f"### 月盤（中宮: {_star_label(chart.getsumei.value)}＝月命星）"
        )
        lines.append("")
        _chart_grid(lines, chart.month_chart)
    else:
        lines.append("### 月盤")
        lines.append("")
        lines.append(
            f"月盤: {TAG_UNDETERMINED}"
            "（月命星が候補併記のため、盤を生成しない）"
        )
        lines.append("")
        unknown_items.append((
            "月盤の生成",
            "月命星が候補併記のため生成しない。",
        ))
    if chart.day_chart is not None:
        dc = chart.day_chart
        lines.append(
            f"### 日盤（{dc.date.isoformat()}・日干支 {dc.day_pillar}・"
            f"中宮: {_star_label(dc.center_star)}＝日命星）"
        )
        lines.append("")
        _chart_grid(lines, dc.chart)
    else:
        lines.append("### 日盤")
        lines.append("")
        lines.append(
            f"日盤: {TAG_UNDETERMINED}"
            "（日命星が候補併記のため、盤を生成しない）"
        )
        lines.append("")
        unknown_items.append((
            "日盤の生成",
            "日命星が候補併記のため生成しない。",
        ))
    if chart.hour_chart is not None:
        hc = chart.hour_chart
        lines.append(
            f"### 時盤（帰属日 {hc.chart_date.isoformat()}・{hc.hour_branch}刻・"
            f"帰属日の日干支 {hc.day_pillar}・"
            f"中宮: {_star_label(hc.center_star)}＝時命星・"
            f"遁: {_DUN_LABELS.get(hc.dun, hc.dun)}）"
        )
        lines.append("")
        _chart_grid(lines, hc.chart)
    else:
        lines.append("### 時盤")
        lines.append("")
        if chart.jimei.status == STATUS_NOT_APPLICABLE:
            lines.append(
                f"時盤: {TAG_NA}"
                "（設定 kyusei_hour_chart_enabled=False のため計算しない）"
            )
        else:
            lines.append(
                f"時盤: {TAG_UNDETERMINED}"
                "（出生時刻が不明なため、時盤は生成しない）"
            )
        lines.append("")
        unknown_items.append((
            "時盤の生成",
            _reason_text(chart.jimei.reason)
            or "出生時刻が不明、または設定により計算しない。",
        ))


def _birth_day_resolution_section(
    lines: list[str], chart: KyuseiChart, number: int
) -> None:
    """出生日の日盤の遁情報 （陽遁・陰遁・三元・置閏）。"""
    lines.append(f"## {number}. 出生日の日盤の遁情報")
    lines.append("")
    if chart.day_chart is None:
        lines.append(
            f"出生日の日盤の遁情報: {TAG_UNDETERMINED}"
            "（日盤が生成されていないため提示しない）"
        )
        lines.append("")
        return
    lines.append(
        f"- 対象日: {chart.day_chart.date.isoformat()}"
        f"（日干支 {chart.day_chart.day_pillar}）"
    )
    lines.extend(_resolution_lines(chart.day_chart.resolution))
    lines.append("")


def _keisha_section(
    lines: list[str],
    keisha: KeishaResult,
    number: int,
    unknown_items: list[tuple[str, str]],
) -> None:
    """傾斜宮 （採用プロファイルと同星特例の扱い）。"""
    lines.append(f"## {number}. 傾斜宮")
    lines.append("")
    lines.append(
        "- 求め方: 月命星を中宮に置いた月盤で、本命星が入った宮を"
        "傾斜宮とする（性別・出生時刻は通常計算には使わない）"
    )
    lines.append(
        "- 採用プロファイル（同星特例）: "
        + _KEISHA_PROFILE_LABELS.get(keisha.profile, keisha.profile)
    )
    if keisha.honmei_star is not None and keisha.getsumei_star is not None:
        lines.append(
            f"- 本命星: {_star_label(keisha.honmei_star)}"
            f"／月命星: {_star_label(keisha.getsumei_star)}"
            + (
                "（本命星と月命星が同じため、同星特例を適用した）"
                if keisha.honmei_star == keisha.getsumei_star
                else ""
            )
        )
    if keisha.status == STATUS_CONFIRMED:
        if keisha.palace is None:
            lines.append(
                f"- 傾斜宮: なし [{TAG_CONFIRMED}]"
                "（採用プロファイルでは傾斜なしと確定した結果であり、"
                "未確定ではない）"
            )
        else:
            lines.append(
                f"- 傾斜宮: {_palace_label(keisha.palace)} [{TAG_CONFIRMED}]"
            )
    elif keisha.status == STATUS_CANDIDATES:
        names = "・".join(_palace_label(p) for p in keisha.candidates)
        lines.append(f"- 傾斜宮の候補: {names} [{TAG_CANDIDATES}]")
        unknown_items.append((
            "傾斜宮の確定",
            _reason_text(keisha.reason)
            or "候補が複数に分かれるため確定しない。",
        ))
    else:
        lines.append(f"- 傾斜宮: {TAG_UNDETERMINED}")
        unknown_items.append((
            "傾斜宮",
            _reason_text(keisha.reason)
            or "本命星・月命星が確定していないため判定不能。",
        ))
    for note in keisha.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")


# ---------------------------------------------------------------------------
# 方位判定 （対象日の盤）
# ---------------------------------------------------------------------------


def _satsu_text(palace: str | None, none_reason: str) -> str:
    if palace is None:
        return f"成立しない（{none_reason}）"
    return _palace_label(palace)


def _analysis_block(
    lines: list[str],
    kind: str,
    heading_detail: str,
    chart: dict[str, int],
    analysis: DirectionAnalysis,
    honmei_star: int,
    config: MeijutsuConfig,
) -> None:
    """対象日の 1 つの盤について、凶判定・五行関係・吉方・同会を描く。"""
    label = _CHART_KIND_LABELS[kind]
    lines.append(f"### {label}（{heading_detail}）")
    lines.append("")
    _chart_grid(lines, chart)

    lines.append("凶方位の判定:")
    lines.append("")
    lines.append("| 判定項目 | 結果 |")
    lines.append("|---|---|")
    lines.append(
        "| 五黄殺 | "
        + _satsu_text(analysis.goou_satsu, "五黄が中宮のため")
        + " |"
    )
    lines.append(
        "| 暗剣殺 | "
        + _satsu_text(analysis.anken_satsu, "五黄が中宮のため")
        + " |"
    )
    ha = analysis.ha
    if ha is None:
        lines.append("| 破 | 判定しない（対象支が与えられていない） |")
    elif ha.palace is not None:
        lines.append(
            f"| {ha.name} | {_palace_label(ha.palace)}"
            f"（対象支 {ha.base_branch} の冲 {ha.opposing_branch} の方位。"
            "対象範囲は宮全体） |"
        )
    else:
        lines.append(
            f"| {ha.name} | 支セクター（対象支 {ha.base_branch} の冲 "
            f"{ha.opposing_branch}。中心角 {ha.sector_center_deg:.0f} 度・"
            f"幅 {ha.sector_width_deg:.0f} 度。宮単位の凶方位には含めない） |"
        )
    lines.append(
        "| 本命殺 | "
        + _satsu_text(analysis.honmei_satsu, "本命星が中宮のため")
        + " |"
    )
    lines.append(
        "| 本命的殺 | "
        + _satsu_text(analysis.honmei_tekisatsu, "本命星が中宮のため")
        + " |"
    )
    # 月命殺・月命的殺 （参考表示の場合は凶方位と区別して明記する）
    mode = analysis.getsumei_satsu_mode
    if mode == "disabled":
        getsumei_text = "判定しない（設定 disabled）"
        getsumei_tekisatsu_text = "判定しない（設定 disabled）"
    elif analysis.getsumei_star is None:
        getsumei_text = "判定しない（月命星が確定していない）"
        getsumei_tekisatsu_text = "判定しない（月命星が確定していない）"
    else:
        suffix = {
            "reference": "【参考表示：凶方位には含めない】",
            "active": "【凶方位に含める】",
        }.get(mode, "")
        getsumei_text = (
            _satsu_text(analysis.getsumei_satsu, "月命星が中宮のため")
            + suffix
        )
        getsumei_tekisatsu_text = (
            _satsu_text(analysis.getsumei_tekisatsu, "月命星が中宮のため")
            + suffix
        )
    lines.append(f"| 月命殺 | {getsumei_text} |")
    lines.append(f"| 月命的殺 | {getsumei_tekisatsu_text} |")
    # 定位対冲 （参考表示の場合は凶方位と区別して明記する）
    opp_mode = analysis.position_opposition_mode
    if opp_mode == "disabled":
        opp_text = "検出しない（設定 disabled）"
    elif not analysis.position_oppositions:
        opp_text = "なし（定位対冲になっている星はない）"
    else:
        stars = "・".join(
            _star_label(s) for s in analysis.position_oppositions
        )
        suffix = {
            "reference": "【参考表示：凶方位には含めない】",
            "bad": "【その星が回座する方位を凶方位に含める】",
        }.get(opp_mode, "")
        opp_text = f"定位対冲の星: {stars}{suffix}"
    lines.append(f"| 定位対冲 | {opp_text} |")
    lines.append("")
    lines.append(
        f"- 凶方位（宮単位）: {_palace_list(analysis.bad_directions)}"
    )
    lines.append(
        "- 参考表示の方位（凶方位には含めない）: "
        + _palace_list(analysis.reference_directions)
    )
    for note in analysis.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")

    # 五行関係 （本命星から見た各方位）
    lines.append(
        f"本命星（{_star_label(honmei_star)}）から見た各方位の五行関係:"
    )
    lines.append("")
    lines.append("| 方位 | 回座する星 | 五行関係 | 評価 |")
    lines.append("|---|---|---|---|")
    relations = direction_relations(chart, honmei_star)
    for palace in _COMPASS_ORDER:
        rel = relations[palace]
        lines.append(
            f"| {_palace_label(palace)} | {_star_label(rel['star'])} "
            f"| {rel['relation']} | {rel['evaluation']} |"
        )
    lines.append("")

    # 最大吉方・小吉方
    kippou = favorable_directions(
        chart,
        honmei_star,
        analysis.getsumei_star,
        bad_directions=analysis.bad_directions,
        config=config,
    )
    lines.append(
        "- 最大吉方（本命星と月命星の両方から見て吉の星が回座し、"
        f"凶方位でない方位）: {_palace_list(kippou.maximum)}"
    )
    lines.append(
        "- 小吉方（本命星のみから見て吉で、最大吉方ではない方位）: "
        + _palace_list(kippou.small)
    )
    lines.append(
        "- 吉とする五行関係: "
        + "・".join(kippou.favorable_relations)
        + "／月命星の観点: "
        + (
            "使う"
            if kippou.use_getsumei
            else "使わない（最大吉方は成立させない）"
        )
    )
    for note in kippou.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")

    # 同会吉方
    doukai = check_doukai(
        chart, kind, honmei_star, bad_directions=analysis.bad_directions
    )
    if not doukai.applicable:
        lines.append(
            "- 同会吉方: 対象外（同会吉方は年盤・月盤のみに適用し、"
            f"{label}には適用しない）"
        )
    elif doukai.established:
        lines.append(
            f"- 同会吉方: 成立する（対象宮: {_palace_label(doukai.palace)}、"
            f"被同会星: {_star_label(doukai.doukai_star)}）"
        )
    else:
        lines.append("- 同会吉方: 成立しない")
    for note in doukai.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")


def _directions_section(
    lines: list[str],
    chart: KyuseiChart,
    config: MeijutsuConfig,
    as_of: date | None,
    target_datetime: datetime | None,
    number: int,
    unknown_items: list[tuple[str, str]],
) -> None:
    """対象日の盤に対する方位判定 （五黄殺・破・本命殺・吉方・同会）。"""
    lines.append(f"## {number}. 方位判定（対象日の盤）")
    lines.append("")
    if as_of is None:
        lines.append(
            f"方位判定: {TAG_UNDETERMINED}"
            "（対象日（--as-of）が未指定のため、対象日の盤を作らず"
            "判定していない。今日で代用しない）"
        )
        lines.append("")
        unknown_items.append((
            "方位判定（対象日の年盤・月盤・日盤・時盤）",
            "対象日（--as-of）が未指定のため判定していない。"
            "今日で代用しない。",
        ))
        return
    if chart.honmei.status != STATUS_CONFIRMED or chart.honmei.value is None:
        lines.append(
            f"方位判定: {TAG_UNDETERMINED}"
            "（本命星が候補併記のため、方位判定の基準が定まらず"
            "判定していない）"
        )
        lines.append("")
        unknown_items.append((
            "方位判定（対象日の盤）",
            "本命星が候補併記のため、基準が定まらず判定していない。",
        ))
        return
    honmei_star = chart.honmei.value
    getsumei_star: int | None = None
    if chart.getsumei.status == STATUS_CONFIRMED:
        getsumei_star = chart.getsumei.value
    else:
        lines.append(
            "- 月命星が確定していないため、月命殺・月命的殺は判定せず、"
            "最大吉方は月命星なしでは成立させない（小吉方のみを返す）"
        )
        lines.append("")
        unknown_items.append((
            "方位判定における月命星の観点（月命殺・最大吉方）",
            "月命星が候補併記または判定不能のため、月命星なしで判定した。",
        ))

    backend = config.solar_term_backend
    noon = datetime.combine(as_of, time(12, 0))

    # 対象日の日盤の遁情報 （日盤の解決根拠）
    target_day = build_day_chart(as_of, config)
    lines.append(
        f"対象日: {as_of.isoformat()}／対象日の日盤: 日干支 "
        f"{target_day.day_pillar}・中宮 {_star_label(target_day.center_star)}"
    )
    lines.append("- 対象日の日盤の遁情報:")
    lines.extend(_resolution_lines(target_day.resolution))
    lines.append("")

    # 年盤 （対象日の節年）
    t_solar_year = solar_year_of(noon, config)
    t_year_star = year_star(t_solar_year)
    year_chart = flying_chart(t_year_star)
    year_branch_idx = year_cycle_index(noon, backend) % 12
    year_analysis = analyze_directions(
        year_chart, "year", honmei_star, getsumei_star,
        base_branch_index=year_branch_idx, config=config,
    )
    _analysis_block(
        lines, "year",
        f"対象日の節年 {t_solar_year} 年・中宮 {_star_label(t_year_star)}・"
        f"年支 {BRANCHES[year_branch_idx]}",
        year_chart, year_analysis, honmei_star, config,
    )

    # 月盤 （対象日の節月）
    t_month_index = month_index_of(noon, config)
    t_month_star = month_star(t_year_star, t_month_index)
    month_chart = flying_chart(t_month_star)
    month_branch_idx = (t_month_index + 2) % 12
    month_analysis = analyze_directions(
        month_chart, "month", honmei_star, getsumei_star,
        base_branch_index=month_branch_idx, config=config,
    )
    _analysis_block(
        lines, "month",
        f"対象日の節月 {MONTH_NAMES[t_month_index]}・"
        f"中宮 {_star_label(t_month_star)}・"
        f"月支 {BRANCHES[month_branch_idx]}",
        month_chart, month_analysis, honmei_star, config,
    )

    # 日盤 （対象日）
    day_branch_idx = day_cycle_index(as_of) % 12
    day_analysis = analyze_directions(
        target_day.chart, "day", honmei_star, getsumei_star,
        base_branch_index=day_branch_idx, config=config,
    )
    res = target_day.resolution
    _analysis_block(
        lines, "day",
        f"日干支 {target_day.day_pillar}・中宮 "
        f"{_star_label(target_day.center_star)}・"
        f"{_DUN_LABELS.get(res.dun, res.dun)}"
        + (f"・{res.gen}" if res.gen else "（置閏期間）"),
        target_day.chart, day_analysis, honmei_star, config,
    )

    # 時盤 （対象時刻が与えられた場合のみ）
    if target_datetime is None:
        lines.append("### 時盤")
        lines.append("")
        lines.append(
            f"時盤の方位判定: {TAG_UNDETERMINED}"
            "（対象時刻（--as-of-time）が未指定のため、時盤を作らず"
            "判定していない）"
        )
        lines.append("")
        unknown_items.append((
            "時盤の方位判定",
            "対象時刻（--as-of-time）が未指定のため判定していない。",
        ))
        return
    hour_chart = build_hour_chart(target_datetime, config)
    hour_analysis = analyze_directions(
        hour_chart.chart, "hour", honmei_star, getsumei_star,
        base_branch_index=hour_chart.hour_branch_index, config=config,
    )
    _analysis_block(
        lines, "hour",
        f"帰属日 {hour_chart.chart_date.isoformat()}・"
        f"{hour_chart.hour_branch}刻・帰属日の日干支 {hour_chart.day_pillar}・"
        f"中宮 {_star_label(hour_chart.center_star)}・"
        f"遁: {_DUN_LABELS.get(hour_chart.dun, hour_chart.dun)}",
        hour_chart.chart, hour_analysis, honmei_star, config,
    )


def _happo_section(
    lines: list[str], chart: KyuseiChart, number: int
) -> None:
    """八方塞がりの記録 （方位判定とは分離した運勢上の呼称の記録）。"""
    lines.append(f"## {number}. 八方塞がりの記録")
    lines.append("")
    lines.append(
        "「八方塞がり」は、本命星が盤の中宮に入っている状態に対する"
        "運勢上の呼称である。本命星が中宮では本命殺・本命的殺は"
        "方位として成立しないため、この呼称は方位判定とは分離して"
        "ここに記録する（「中宮だから八方すべてが凶」という計算は"
        "導かれない）。"
    )
    lines.append("")
    if chart.honmei.status != STATUS_CONFIRMED or chart.honmei.value is None:
        lines.append(
            f"八方塞がりの記録: {TAG_UNDETERMINED}"
            "（本命星が候補併記のため記録しない）"
        )
        lines.append("")
        return
    honmei_star = chart.honmei.value
    lines.append("| 盤（出生） | 本命星の入る宮 | 八方塞がり（呼称） |")
    lines.append("|---|---|---|")
    targets: list[tuple[str, dict[str, int] | None]] = [
        ("年盤", chart.year_chart),
        ("月盤", chart.month_chart),
        ("日盤", chart.day_chart.chart if chart.day_chart else None),
        ("時盤", chart.hour_chart.chart if chart.hour_chart else None),
    ]
    for label, chart_dict in targets:
        if chart_dict is None:
            lines.append(
                f"| {label} | −（盤が生成されていない） | 記録しない |"
            )
            continue
        palace = star_palace(chart_dict, honmei_star)
        flag = "該当する" if palace == "center" else "該当しない"
        lines.append(f"| {label} | {_palace_label(palace)} | {flag} |")
    lines.append("")
    lines.append(
        "- 注記: 年盤は中宮＝本命星で生成するため、出生の年盤では"
        "常に対象となる（構造上の帰結であり、方位判定の結果ではない）。"
    )
    lines.append("")


def _unknown_section(
    lines: list[str], items: list[tuple[str, str]], number: int
) -> None:
    """入力の不確実性と判定不能の一覧 (重複を除いて順序を保つ)。"""
    lines.append(f"## {number}. 入力の不確実性と判定不能の一覧")
    lines.append("")
    seen: set[str] = set()
    unique: list[tuple[str, str]] = []
    for item, reason in items:
        if item not in seen:
            seen.add(item)
            unique.append((item, reason))
    if not unique:
        lines.append("入力の不確実性・判定不能の項目はない。")
        lines.append("")
        return
    lines.append("| 項目 | 状態 | 理由 |")
    lines.append("|---|---|---|")
    for item, reason in unique:
        if reason.startswith("対象外: "):
            tag = TAG_NA
            reason = reason.removeprefix("対象外: ")
        else:
            tag = TAG_UNDETERMINED
        lines.append(f"| {item} | {tag} | {reason} |")
    lines.append("")
    lines.append("以上は推測で埋めていない項目の一覧である。")
    lines.append("")


def _out_of_scope_section(lines: list[str], number: int) -> None:
    """未実装・対象外の明示。"""
    lines.append(f"## {number}. 未実装・対象外の一覧")
    lines.append("")
    lines.append("| 項目 | 状態 | 理由 |")
    lines.append("|---|---|---|")
    rows = [
        (
            "置閏の別方式（前遠後近置閏法・青柳 1913 方式・無位真人 1915 方式）",
            "未実装",
            "配置規則の詳細が仕様（調査 #07）で確定していないため、"
            "プロファイル枠も作らず未実装とする（推測で規則を作らない）。"
            "本レポートの置閏は園田 1930 方式のみ。",
        ),
        (
            "方位の区画（30/60 度・45 度・12 方位）と北の基準（真北・磁北）",
            "対象外",
            "方位・移動計算レイヤーの分岐であり、本レポートの宮単位の"
            "判定には含めない（破の 30 度方式のみ、支セクターとして併記する）。",
        ),
        (
            "最大吉方・同会吉方の定義の流派差",
            "一方式の実装",
            "最大吉方は「本命星と月命星の共通吉から凶方位を除外する」方式、"
            "同会吉方は被同会星方式の一実装であり、いずれも唯一の定義では"
            "ない（調査 #07 §4-5・§4-6）。設定で分離できる範囲は §1 に明示した。",
        ),
        (
            "月命星の年齢適用（年齢で使う本命を使い分ける規則）",
            "未適用",
            "園田 1934 には生後 60 日〜19 歳は月・日の本命、20 歳以上は"
            "年・月の本命を併用する説明があり、現代の実務には 30 歳を"
            "境界とする方式もある。境界が流派で割れるため、本レポート"
            "では年齢による星の使い分けは適用していない。",
        ),
        (
            "時盤の時刻方式（地方平均太陽時・真太陽時・不定時法）",
            "対象外",
            "本実装の時盤は標準時計時刻による。太陽時方式は流派差として"
            "分離対象だが未実装（調査 #07 §2-6）。",
        ),
        (
            "占断の文章（解釈・意味付け・吉凶判断）",
            "対象外",
            "本レポートは計算結果・分類・判定の転記のみであり、"
            "占断 prose は生成しない（仕様に無い解釈は作らない）。",
        ),
    ]
    for item, state, reason in rows:
        lines.append(f"| {item} | {state} | {reason} |")
    lines.append("")


# ---------------------------------------------------------------------------
# レポート本体
# ---------------------------------------------------------------------------


def _build_report(
    chart: KyuseiChart,
    config: MeijutsuConfig,
    *,
    as_of: date | None,
    target_datetime: datetime | None,
    gender: str | None,
    time_unknown: bool,
) -> str:
    unknown_items: list[tuple[str, str]] = []
    keisha = inclination_for_chart(chart, gender=gender, config=config)

    lines: list[str] = []
    title = "# 九星気学 構造化レポート"
    if time_unknown:
        title += "（出生時刻不明）"
    lines.append(title)
    lines.append("")
    lines.append(
        "本レポートは計算結果・分類・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CONFIRMED}／{TAG_CANDIDATES}／"
        f"{TAG_UNDETERMINED}／{TAG_NA}」で表示する。"
    )
    if time_unknown:
        lines.append(
            "出生時刻が不明である。立春・節入り当日に当たる場合は"
            "本命星・月命星を候補併記し、時命星は判定不能とする。"
            "代表時刻で代用した結果は作らない。"
        )
    lines.append("")

    n = 1
    _profile_section(lines, chart, config, gender, n)
    n += 1
    _stars_section(lines, chart, n, unknown_items)
    n += 1
    _natal_charts_section(lines, chart, n, unknown_items)
    n += 1
    _birth_day_resolution_section(lines, chart, n)
    n += 1
    _keisha_section(lines, keisha, n, unknown_items)
    n += 1
    _directions_section(
        lines, chart, config, as_of, target_datetime, n, unknown_items
    )
    n += 1
    _happo_section(lines, chart, n)
    n += 1
    _unknown_section(lines, unknown_items, n)
    n += 1
    _out_of_scope_section(lines, n)

    return "\n".join(lines)


def build_kyusei_report(
    birth: datetime,
    config: MeijutsuConfig | None = None,
    *,
    as_of: date | None = None,
    target_datetime: datetime | None = None,
    gender: str | None = None,
) -> str:
    """出生日時 (datetime、JST として扱う) から構造化レポート
    (Markdown 文字列) を組み立てる。

    as_of は方位判定の対象日。None の場合は方位判定を行わず、
    判定不能として明示する (今日で代用しない)。target_datetime は
    時盤の方位判定に使う対象日時 (与えた場合はその日付が as_of
    になる)。gender は "male" / "female" / None で、傾斜宮の
    同星特例のうち男女別表を使う方式でのみ使う。
    占断の文章は生成しない。返すのは計算結果・分類・判定結果の
    転記のみ。
    """
    if not isinstance(birth, datetime):
        raise TypeError(
            "build_kyusei_report には出生時刻を含む datetime が必要です"
            "（時刻不明の場合は build_kyusei_time_unknown_report を使うこと）"
        )
    if gender is not None and gender not in ("male", "female"):
        raise ValueError(f"unknown gender: {gender}")
    if target_datetime is not None:
        if as_of is not None and as_of != target_datetime.date():
            raise ValueError("as_of と target_datetime の日付が一致しません")
        as_of = target_datetime.date()
    config = config or MeijutsuConfig()
    chart = build_kyusei_chart(birth, config)
    return _build_report(
        chart, config,
        as_of=as_of, target_datetime=target_datetime,
        gender=gender, time_unknown=False,
    )


def build_kyusei_time_unknown_report(
    birth_date: date,
    config: MeijutsuConfig | None = None,
    *,
    as_of: date | None = None,
    target_datetime: datetime | None = None,
    gender: str | None = None,
) -> str:
    """出生時刻不明の場合の構造化レポート (Markdown 文字列) を
    組み立てる。

    立春・節入り当日に当たる場合は本命星・月命星を候補併記し
    (節年の候補とも連動する)、時命星は判定不能とする。日界が
    0 時方式 (初期値) なら日命星は日付だけで確定する。23 時方式
    では日命星も当日・翌日の候補併記になる。
    as_of / target_datetime / gender の扱いは build_kyusei_report
    と同じ。
    """
    if isinstance(birth_date, datetime):
        raise TypeError(
            "build_kyusei_time_unknown_report には date が必要です"
            "（時刻が分かる場合は build_kyusei_report を使うこと）"
        )
    if gender is not None and gender not in ("male", "female"):
        raise ValueError(f"unknown gender: {gender}")
    if target_datetime is not None:
        if as_of is not None and as_of != target_datetime.date():
            raise ValueError("as_of と target_datetime の日付が一致しません")
        as_of = target_datetime.date()
    config = config or MeijutsuConfig()
    chart = build_kyusei_chart(birth_date, config)
    return _build_report(
        chart, config,
        as_of=as_of, target_datetime=target_datetime,
        gender=gender, time_unknown=True,
    )


# 後方互換・別名
generate_kyusei_report = build_kyusei_report
build_kyusei_markdown_report = build_kyusei_report
generate_kyusei_time_unknown_report = build_kyusei_time_unknown_report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.kyusei.report",
        description="九星気学 構造化レポートを標準出力に出す",
    )
    parser.add_argument(
        "birth_date",
        help="生年月日 YYYY-MM-DD",
    )
    parser.add_argument(
        "--birth-time", default=None,
        help="出生時刻 HH:MM (JST)。未指定なら出生時刻不明モード",
    )
    parser.add_argument(
        "--time-unknown", action="store_true",
        help="出生時刻不明としてレポートを出す (--birth-time と同時指定不可)",
    )
    parser.add_argument(
        "--as-of", default=None,
        help="方位判定の対象日 YYYY-MM-DD (未指定なら方位判定をしない)",
    )
    parser.add_argument(
        "--as-of-time", default=None,
        help="方位判定の対象時刻 HH:MM (時盤の方位判定に使う。"
             "--as-of と組み合わせて使う)",
    )
    parser.add_argument(
        "--gender", default=None, choices=("male", "female"),
        help="性別 (傾斜宮の男女別表を使う方式でのみ使う)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
    except ValueError as e:
        print(f"入力形式エラー: {e} (日付は YYYY-MM-DD)", file=sys.stderr)
        return 2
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
    if args.time_unknown and args.birth_time is not None:
        print(
            "入力形式エラー: --time-unknown と --birth-time は"
            "同時に指定できません",
            file=sys.stderr,
        )
        return 2
    if args.as_of_time is not None and as_of is None:
        print(
            "入力形式エラー: --as-of-time は --as-of と"
            "組み合わせて使います",
            file=sys.stderr,
        )
        return 2
    birth_datetime: datetime | None = None
    if args.birth_time is not None:
        try:
            bt = time.fromisoformat(args.birth_time)
        except ValueError as e:
            print(
                f"入力形式エラー: {e} (時刻は HH:MM)",
                file=sys.stderr,
            )
            return 2
        birth_datetime = datetime.combine(birth_date, bt)
    target_datetime: datetime | None = None
    if args.as_of_time is not None:
        try:
            tt = time.fromisoformat(args.as_of_time)
        except ValueError as e:
            print(
                f"入力形式エラー: {e} (時刻は HH:MM)",
                file=sys.stderr,
            )
            return 2
        assert as_of is not None
        target_datetime = datetime.combine(as_of, tt)
    try:
        if birth_datetime is not None:
            report = build_kyusei_report(
                birth_datetime,
                as_of=as_of,
                target_datetime=target_datetime,
                gender=args.gender,
            )
        else:
            report = build_kyusei_time_unknown_report(
                birth_date,
                as_of=as_of,
                target_datetime=target_datetime,
                gender=args.gender,
            )
    except (ValueError, TypeError, RuntimeError) as e:
        print(f"計算エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
