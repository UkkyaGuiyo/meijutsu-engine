"""宿曜占星術の構造化レポート生成 (Phase 21。四柱推命側 report.py・
紫微斗数側 ziwei/report.py・算命学側 sanmei/report.py・西洋占星術側
western/report.py・インド占星術側 vedic/report.py の作法を踏襲)。

位置づけ:
- 本モジュールは宿曜エンジン (lunisolar.py の日本式旧暦の再構成、
  chart.py の本命宿・日宿の算出と月位置方式プロファイル、
  relations.py の三九の秘法・六害宿・七曜の吉凶日・凌犯期間の判定)
  の結果を、人間が読める日本語の構造化レポート (Markdown) として
  組み立てるだけである。
- エンジンが出していない解釈・意味付け・吉凶判断を文章で創作しない。
  分類名・該当日名そのものは出すが、その意味の説明文は仕様に無い
  ので書かない。

確度表示の原則 (他命術のレポートと共通):
- レポート内の項目に「確定 (計算) ／候補 (流派依存) ／判定不能」の
  区別を付ける。
  - 確定 (計算): 旧暦変換・本命宿・三九の分類・六害宿の位置などの
    決定的計算の結果。
  - 候補 (流派依存): 設定プロファイル (月初宿テーブル・距離区分の
    方式) に依存する値であることの明示。
  - 判定不能: 入力欠落や仕様未設定のため、エンジンが返せないもの。
    推測で埋めず、最終節「判定不能・未確定の一覧」に明示する。

典拠上の位置づけの区別 (宿曜固有・落としてはならない):
- 凌犯期間の対応表は『宿曜経』原典では確認できていない現代方式
  である。その旨をレポート内でも必ず明示する (出典区分)。
- 三九の距離区分 (近/中/遠) も現代の鑑定方式であり、原典の確定
  規則ではない。
- 閏月に同番号の通常月と同じ月初宿を使うのは現代の慣行であり、
  原典の規則ではない。
- 日本式旧暦は天文学的な再構成で求める。1873 年より前の日付に
  ついては、歴史上の旧暦そのものではなく再構成方式である旨を
  明示する。

入力欠落への対処:
- 出生時刻不明: 旧暦方式の本命宿は時刻を使わないため確定する
  (build_sukuyo_time_unknown_report)。月位置方式はその日の範囲で
  候補を併記し、単一の宿に確定させない。
- 暦種別不明 (入力日付が旧暦か新暦か不明): 自動判別せず、両解釈の
  候補を併記する (build_sukuyo_ambiguous_date_report)。本命宿に
  依存する項目 (三九・六害宿・日運) は候補が確定するまで判定
  しない。
- 日運の対象日 (--as-of) 未指定: 日宿・日運・七曜の吉凶日・凌犯
  期間は判定せず、判定不能と明示する (今日で代用しない)。

使い方 (CLI):
    python -m meijutsu_engine.sukuyo.report 1986-10-19 --as-of 2026-12-06
    python -m meijutsu_engine.sukuyo.report 1990-03-24 --birth-time 10:30
    python -m meijutsu_engine.sukuyo.report 1990-03-24 --time-unknown
    python -m meijutsu_engine.sukuyo.report 1986-10-19 --ambiguous
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, time

from ..config import MeijutsuConfig
from ..western.ephemeris import EphemerisUnavailableError
from .chart import (
    MoonPositionResult,
    SukuyoResult,
    candidates_for_ambiguous_date,
    day_mansion,
    honmyo_by_moon_position,
    honmyo_by_moon_position_time_unknown,
    honmyo_from_gregorian,
)
from .constants import (
    KANRO_NICHI,
    KONGOU_NICHI,
    MANSIONS,
    MONTH_START_MANSIONS,
    RASETSU_NICHI,
    WEEKDAY_NAMES_JA,
)
from .lunisolar import LunarDate, LunisolarCalendar, default_calendar
from .relations import (
    RYOHAN_PROVENANCE_NOTE,
    check_ryohan,
    day_types,
    distance_band,
    rokuhai_hit,
    rokuhai_positions,
    sanku_category,
    sanku_distance,
)

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補（流派依存）"
TAG_UNKNOWN = "判定不能"

_MONTH_TABLE_LABELS = {
    "jp27_standard": "標準プロファイル（国立天文台の配当表）",
    "jp27_variant_a": "別表（3月以降が標準表とずれる別系統の配当表）",
}
_DISTANCE_LABELS = {
    "A": "方式 A（環状の最短距離: 近=1〜4／中=5〜8／遠=10〜13）",
    "B": "方式 B（順方向: 近=1〜8／中=10〜17／遠=19〜26）",
}
_DAY_TYPE_TABLES = (
    ("甘露日", KANRO_NICHI),
    ("金剛峯日", KONGOU_NICHI),
    ("羅刹日", RASETSU_NICHI),
)


def _weekday_ja(weekday: int) -> str:
    """date.weekday() (月曜=0) を「月曜日」形式にする。"""
    return f"{WEEKDAY_NAMES_JA[weekday]}曜日"


def _lunar_text(lunar: LunarDate) -> str:
    text = f"{lunar.year}年{lunar.month}月{lunar.day}日"
    if lunar.is_leap:
        text += "（閏月）"
    return text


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


def _profile_lines(config: MeijutsuConfig) -> list[str]:
    """使用した設定プロファイルの表示行 (各レポート共通)。"""
    return [
        "- 使用した設定プロファイル:",
        "  - 本命宿の方式: 旧暦方式（日本式旧暦へ変換し、月初宿テーブル"
        f"で配当する） [{TAG_CALC}]",
        f"  - 月初宿テーブル: {config.sukuyo_month_table_profile}"
        f"（{_MONTH_TABLE_LABELS.get(config.sukuyo_month_table_profile, config.sukuyo_month_table_profile)}）"
        f" [{TAG_CAND}：流派分岐を設定化したもの]",
        f"  - 三九の距離区分: {_DISTANCE_LABELS.get(config.sukuyo_distance_method, config.sukuyo_distance_method)}"
        "（距離区分は現代の鑑定方式であり、原典の確定規則ではない）"
        f" [{TAG_CAND}：流派分岐を設定化したもの]",
        "  - 旧暦変換: 日本式旧暦の天文学的再構成（朔と二十四節気の中気"
        "を Swiss Ephemeris で算出する。中国暦は流用しない）"
        f" [{TAG_CALC}]",
    ]


def _conversion_section(lines: list[str], result: SukuyoResult, number: int) -> None:
    """旧暦変換の内訳 (新暦 -> 旧暦)。result.lunar が変換結果を持つ前提。"""
    lunar = result.lunar
    assert lunar is not None
    lines.append(f"## {number}. 旧暦変換の内訳")
    lines.append("")
    lines.append(f"- 新暦（グレゴリオ暦）: {result.gregorian_date.isoformat()} [{TAG_CALC}]")
    lines.append(f"- 旧暦: {_lunar_text(lunar)} [{TAG_CALC}]")
    lines.append(f"  - その月の朔日（1日）の新暦日: {lunar.month_start.isoformat()}")
    lines.append(f"  - その月の長さ: {lunar.month_length} 日")
    if lunar.is_leap:
        lines.append(
            "  - 閏月: 該当する（閏月の月初宿の扱いは §3 の注記を参照）"
        )
    else:
        lines.append("  - 閏月: 該当しない")
    if lunar.is_reconstructed:
        lines.append(
            "  - 再構成方式の明示: 1873 年より前の日付のため、歴史上の"
            "旧暦そのものではなく、天文学的な再構成方式による旧暦である"
        )
    else:
        lines.append(
            "  - 変換方式: 天文学的再構成（対象は 1873 年以降を基本とする）"
        )
    for note in lunar.notes:
        lines.append(f"  - 注記: {note}")
    lines.append("")


def _honmyo_section(
    lines: list[str], result: SukuyoResult, config: MeijutsuConfig, number: int
) -> None:
    """本命宿 (方式・月初宿・計算過程)。"""
    lunar = result.lunar
    assert lunar is not None
    profile = config.sukuyo_month_table_profile
    start_index = MONTH_START_MANSIONS[profile][lunar.month]
    lines.append(f"## {number}. 本命宿")
    lines.append("")
    lines.append(
        f"- 方式: 旧暦方式（月初宿テーブルによる配当） [{TAG_CALC}]"
    )
    lines.append(
        f"- 月初宿: 旧暦{lunar.month}月の月初宿は "
        f"{MANSIONS[start_index]}宿（index {start_index}、プロファイル "
        f"{profile}） [{TAG_CAND}：月初宿テーブルは流派分岐を設定化したもの]"
    )
    lines.append(
        f"- 計算過程: (月初宿 index {start_index} + 旧暦日 {lunar.day} − 1) "
        f"mod 27 = {result.mansion_index}"
    )
    lines.append(
        f"- 本命宿: {result.mansion_name}（index {result.mansion_index}） [{TAG_CALC}]"
    )
    for note in result.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")


def _sanku_section(
    lines: list[str], honmyo_index: int, config: MeijutsuConfig, number: int
) -> None:
    """三九の秘法: 本命宿から見た全 27 宿の分類表。"""
    method = config.sukuyo_distance_method
    lines.append(f"## {number}. 三九の秘法（全27宿の分類）")
    lines.append("")
    lines.append(
        f"本命宿 {MANSIONS[honmyo_index]}宿を起点（包含カウント）とし、"
        "順方向距離 d = (対象 − 本命 + 27) mod 27 で分類する。"
        "d=0 → 命、d=9 → 業、d=18 → 胎、それ以外は (d−1) mod 9 の位置で"
        "栄・衰・安・危・成・壊・友・親 の順に分類する。"
        f" [{TAG_CALC}：分類]"
    )
    lines.append(
        f"距離区分は {_DISTANCE_LABELS.get(method, method)} による"
        "（現代の鑑定方式であり、原典の確定規則ではない。命・業・胎は"
        f"距離区分を持たない） [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append("")
    lines.append("| 距離 d | 対象宿 | 分類 | 距離区分 |")
    lines.append("|---|---|---|---|")
    for d in range(27):
        target = (honmyo_index + d) % 27
        band = distance_band(d, method)
        band_text = band if band is not None else "−（区分なし）"
        lines.append(
            f"| {d} | {MANSIONS[target]}宿 | {sanku_category(d)} | {band_text} |"
        )
    lines.append("")


def _rokuhai_section(lines: list[str], honmyo_index: int, number: int) -> None:
    """六害宿 (六宮宿) の 6 位置。"""
    lines.append(f"## {number}. 六害宿（六宮宿）")
    lines.append("")
    lines.append(
        f"本命宿 {MANSIONS[honmyo_index]}宿からのオフセットで決まる 6 位置。"
        "位置の列挙までであり、古典的な「七曜が犯す」判定は角度条件が"
        f"未確定のため行わない（最終節参照）。 [{TAG_CALC}：列挙]"
    )
    lines.append("")
    lines.append("| 名称 | オフセット | 宿 |")
    lines.append("|---|---|---|")
    for pos in rokuhai_positions(honmyo_index):
        lines.append(f"| {pos.name} | {pos.offset} | {pos.mansion}宿 |")
    lines.append("")


def _daily_sections(
    lines: list[str],
    honmyo_index: int,
    as_of: date | None,
    config: MeijutsuConfig,
    calendar: LunisolarCalendar,
    first_number: int,
    unknown_items: list[tuple[str, str]],
) -> int:
    """日宿と日運・七曜の吉凶日・凌犯期間の 3 節を描く。次の節番号を返す。

    as_of が None の場合は対象日未指定として各節で判定していない旨を
    明示し、判定不能一覧へ項目を追加する (今日で代用しない)。
    """
    n = first_number
    # ------------------------------------------------------------------
    # 日宿と本命宿との関係 (日運の機械部分)
    # ------------------------------------------------------------------
    lines.append(f"## {n}. 日宿と本命宿との関係（日運）")
    lines.append("")
    n += 1
    day_result: SukuyoResult | None = None
    if as_of is None:
        lines.append(
            f"日運の判定: {TAG_UNKNOWN}"
            "（対象日（--as-of）が未指定のため、日宿と本命宿との関係を"
            "判定していない。今日で代用しない）"
        )
        lines.append("")
        unknown_items.append((
            "日宿と日運（対象日における本命宿との関係）",
            "対象日（--as-of）が未指定のため判定していない。今日で代用しない。",
        ))
    else:
        day_result = day_mansion(as_of, config, calendar)
        d = sanku_distance(honmyo_index, day_result.mansion_index)
        band = distance_band(d, config.sukuyo_distance_method)
        lines.append(
            f"- 対象日: {as_of.isoformat()}（{_weekday_ja(as_of.weekday())}） [{TAG_CALC}]"
        )
        assert day_result.lunar is not None
        lines.append(f"- 対象日の旧暦: {_lunar_text(day_result.lunar)}")
        lines.append(
            f"- 日宿: {day_result.mansion_name}（index {day_result.mansion_index}）"
            f" [{TAG_CALC}]"
        )
        lines.append(
            f"- 本命宿 {MANSIONS[honmyo_index]}宿から見た三九の分類: "
            f"{sanku_category(d)}（距離 d = {d}"
            + (f"、距離区分: {band}" if band is not None else "、距離区分なし")
            + "）"
        )
        hit = rokuhai_hit(honmyo_index, day_result.mansion_index)
        if hit is not None:
            lines.append(
                f"- 六害宿との重なり: 該当する（日宿が{hit.name}＝"
                f"{hit.mansion}宿と重なる）"
            )
        else:
            lines.append("- 六害宿との重なり: 該当しない")
        lines.append("")

    # ------------------------------------------------------------------
    # 七曜の吉凶日 (甘露日・金剛峯日・羅刹日)
    # ------------------------------------------------------------------
    lines.append(f"## {n}. 七曜の吉凶日（甘露日・金剛峯日・羅刹日）")
    lines.append("")
    n += 1
    if as_of is None or day_result is None:
        lines.append(
            f"七曜の吉凶日の判定: {TAG_UNKNOWN}"
            "（対象日（--as-of）が未指定のため判定していない）"
        )
        lines.append("")
        unknown_items.append((
            "七曜の吉凶日（甘露日・金剛峯日・羅刹日）",
            "対象日（--as-of）が未指定のため判定していない。",
        ))
    else:
        weekday = as_of.weekday()
        lines.append(
            f"- 対象日の曜日: {_weekday_ja(weekday)}／日宿: "
            f"{day_result.mansion_name} [{TAG_CALC}]"
        )
        lines.append(
            "- 組み合わせ表（この曜日に各吉凶日となる日宿）: "
            + "／".join(
                f"{name} = {MANSIONS[table[weekday]]}宿"
                for name, table in _DAY_TYPE_TABLES
            )
        )
        types = day_types(weekday, day_result.mansion_index)
        if types:
            lines.append(
                f"- 判定: {'・'.join(types)} に該当する [{TAG_CALC}：判定]"
            )
        else:
            lines.append(
                "- 判定: 甘露日・金剛峯日・羅刹日のいずれにも該当しない"
                f" [{TAG_CALC}：判定]"
            )
        lines.append("")

    # ------------------------------------------------------------------
    # 凌犯期間 (現代方式)
    # ------------------------------------------------------------------
    lines.append(f"## {n}. 凌犯期間")
    lines.append("")
    n += 1
    lines.append(
        f"- 出典区分: {RYOHAN_PROVENANCE_NOTE}。"
        "原典の規則とは分離して表示する"
    )
    if as_of is None:
        lines.append(
            f"- 凌犯期間の判定: {TAG_UNKNOWN}"
            "（対象日（--as-of）が未指定のため判定していない）"
        )
        lines.append("")
        unknown_items.append((
            "凌犯期間（現代方式）と注意日",
            "対象日（--as-of）が未指定のため判定していない。",
        ))
    else:
        check = check_ryohan(as_of, honmyo_index, config, calendar)
        lines.append(
            f"- 対象日の旧暦: {_lunar_text(check.lunar)}"
            f"／その月の朔日（{check.lunar.month_start.isoformat()}）の曜日: "
            f"{_weekday_ja(check.month_first_weekday)}"
        )
        if check.period is not None:
            lines.append(
                f"- 凌犯期間（対応表）: 旧暦 {check.period[0]} 日 〜 "
                f"{check.period[1]} 日"
            )
            lines.append(
                f"- 対象日は期間内か: {'期間内である' if check.in_period else '期間内ではない'}"
                f" [{TAG_CALC}：判定（現代方式の表引き）]"
            )
        else:
            lines.append(
                "- 凌犯期間（対応表）: この（旧暦月, 朔日の曜日）の"
                "組み合わせに期間は設定されていない"
            )
            lines.append(
                f"- 対象日は期間内か: 期間自体が無いため該当しない"
                f" [{TAG_CALC}：判定（現代方式の表引き）]"
            )
        if check.rokuhai is not None:
            lines.append(
                f"- 日宿と六害宿の重なり: 該当する（{check.rokuhai.name}＝"
                f"{check.rokuhai.mansion}宿）"
            )
        else:
            lines.append("- 日宿と六害宿の重なり: 該当しない")
        lines.append(
            "- 注意日（期間内 かつ 六害宿と重なる、現代運用の組み合わせ）: "
            + ("該当する" if check.is_caution_day else "該当しない")
        )
        for note in check.notes:
            lines.append(f"- 注記: {note}")
        lines.append("")
    return n


def _base_unknown_items() -> list[tuple[str, str]]:
    """全レポート共通の未実装・残件 (宿曜の残件)。"""
    return [
        (
            "28 宿方式（中国式の二十八宿による宿曜）",
            "未実装。二十七宿方式とは別の体系であり、本レポートの計算には含めていない。",
        ),
        (
            "歴史的宿曜道の完全再現",
            "明治改暦以前の暦法そのものの再現は未実装。本実装の旧暦は天文学的再構成であり、1873 年より前の日付ではその旨を §2 に明示する。",
        ),
        (
            "古典の六害判定（「七曜が犯す」）",
            "七曜の位置と角度条件に基づく判定は、成立に必要な角度条件が未確定のため未実装。六害宿は位置の列挙まで。",
        ),
        (
            "占断の文章（解釈・意味付け・吉凶判断）",
            "本レポートは計算結果・分類・判定の転記のみであり、占断 prose は生成しない（仕様に無い解釈は作らない）。",
        ),
    ]


# ---------------------------------------------------------------------------
# 出生時刻が分かる場合のレポート (旧暦方式が本体。月位置方式は任意の併記)
# ---------------------------------------------------------------------------


def build_sukuyo_report(
    birth_date: date,
    config: MeijutsuConfig | None = None,
    *,
    as_of: date | None = None,
    birth_datetime: datetime | None = None,
    tz_name: str = "Asia/Tokyo",
    calendar: LunisolarCalendar | None = None,
) -> str:
    """新暦の生年月日から構造化レポート (Markdown 文字列) を組み立てる。

    birth_date は新暦 (グレゴリオ暦) の生年月日。旧暦方式は出生時刻を
    使わないため、時刻の指定は不要である。
    as_of は日運・七曜の吉凶日・凌犯期間の判定対象日。None の場合は
    それらを判定せず、判定不能として明示する (今日で代用しない)。
    birth_datetime (現地時刻の naive datetime) を与えた場合のみ、
    月位置方式プロファイルの本命宿を併記し、旧暦方式との食い違いを
    記録する。与えない場合は併記しない旨を明示する。
    占断の文章は生成しない。返すのは計算結果・分類・判定結果の
    転記のみ。
    """
    config = config or MeijutsuConfig()
    cal = calendar or default_calendar(config)
    result = honmyo_from_gregorian(birth_date, config, cal)
    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# 宿曜占星術 構造化レポート")
    lines.append("")
    lines.append(
        "本レポートは計算結果・分類・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ① 入力情報と計算条件
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と計算条件")
    lines.append("")
    lines.append(f"- 生年月日（新暦）: {birth_date.isoformat()} [{TAG_CALC}]")
    lines.append(
        "- 入力の暦種別: 新暦（グレゴリオ暦）として解釈した"
        "（旧暦か新暦か不明な入力は暦種別不明モードのレポートを使うこと）"
    )
    lines.append(
        "- 出生時刻: 旧暦方式の本命宿には使用しない"
        + (
            f"（月位置方式の併記用に {birth_datetime.strftime('%Y-%m-%d %H:%M')}"
            f"（{tz_name}）が提供された）"
            if birth_datetime is not None
            else "（提供されていない。月位置方式の併記については最終節を参照）"
        )
    )
    if as_of is not None:
        lines.append(f"- 判定対象日（日運・七曜の吉凶日・凌犯期間）: {as_of.isoformat()} [{TAG_CALC}]")
    else:
        lines.append("- 判定対象日（日運・七曜の吉凶日・凌犯期間）: 未指定（§6〜§8 参照）")
    lines.extend(_profile_lines(config))
    lines.append("")

    # ------------------------------------------------------------------
    # ② 旧暦変換の内訳 / ③ 本命宿 / ④ 三九 / ⑤ 六害宿
    # ------------------------------------------------------------------
    _conversion_section(lines, result, 2)
    _honmyo_section(lines, result, config, 3)
    _sanku_section(lines, result.mansion_index, config, 4)
    _rokuhai_section(lines, result.mansion_index, 5)

    # ------------------------------------------------------------------
    # ⑥ 日運 / ⑦ 七曜の吉凶日 / ⑧ 凌犯期間
    # ------------------------------------------------------------------
    n = _daily_sections(lines, result.mansion_index, as_of, config, cal, 6, unknown_items)

    # ------------------------------------------------------------------
    # ⑨ 月位置方式との併記
    # ------------------------------------------------------------------
    lines.append(f"## {n}. 月位置方式との併記")
    lines.append("")
    n += 1
    if birth_datetime is None:
        lines.append(
            "月位置方式（月のサイデリアル黄経から求める別プロファイル）は、"
            "出生時刻が提供されていないため併記しない。"
            "出生時刻不明の場合の候補の併記は、時刻不明モードのレポート"
            "（build_sukuyo_time_unknown_report）が担う。"
        )
        lines.append("")
        unknown_items.append((
            "月位置方式による本命宿の併記",
            "出生時刻が提供されていないため併記していない。時刻不明モードでは候補を併記する。",
        ))
    else:
        moon = honmyo_by_moon_position(birth_datetime, tz_name, config)
        _moon_position_lines(lines, moon, result)
        lines.append("")

    # ------------------------------------------------------------------
    # 最終節: 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    unknown_items.extend(_base_unknown_items())
    _unknown_section(lines, unknown_items, n)

    return "\n".join(lines)


def _moon_position_lines(
    lines: list[str], moon: MoonPositionResult, lunar_result: SukuyoResult
) -> None:
    """月位置方式の結果と、旧暦方式との一致・食い違いの記録。"""
    lines.append(
        "月位置方式は初期採用ではない別プロファイルであり、旧暦方式とは"
        "結果が食い違う場合がある。どちらが正しいとは言わず、方式の"
        "違いとして記録する。"
    )
    if moon.mansion_index is not None:
        lines.append(
            f"- 月位置方式の本命宿: {moon.mansion}宿（index {moon.mansion_index}）"
            f" [{TAG_CALC}]"
        )
        if moon.moon_longitude is not None:
            lines.append(
                f"  - 月のサイデリアル黄経: {moon.moon_longitude:.2f}°"
                f"／ナクシャトラ index: {moon.nakshatra_index}"
                "（日本式 index への変換は J = (N − 2) mod 27）"
            )
        if moon.mansion_index == lunar_result.mansion_index:
            lines.append(
                f"- 方式間の比較: 旧暦方式（{lunar_result.mansion_name}）と"
                "月位置方式は一致する"
            )
        else:
            lines.append(
                f"- 方式間の比較: 旧暦方式は {lunar_result.mansion_name}、"
                f"月位置方式は {moon.mansion}宿 で、結果が食い違う。"
                "これは方式の違いであり、どちらか一方を誤りとはしない"
            )
    else:
        names = "・".join(f"{name}宿" for name in moon.candidate_names)
        lines.append(
            f"- 月位置方式の本命宿候補: {names}"
            f" [{TAG_UNKNOWN}：候補を併記し、単一の宿に確定させない]"
        )
    for note in moon.notes:
        lines.append(f"- 注記: {note}")


# ---------------------------------------------------------------------------
# 出生時刻不明の場合のレポート
# ---------------------------------------------------------------------------


def build_sukuyo_time_unknown_report(
    birth_date: date,
    config: MeijutsuConfig | None = None,
    *,
    as_of: date | None = None,
    tz_name: str = "Asia/Tokyo",
    calendar: LunisolarCalendar | None = None,
) -> str:
    """出生時刻不明の場合の構造化レポート (Markdown 文字列) を組み立てる。

    旧暦方式の本命宿は出生時刻を使わないため、時刻不明でも確定する
    (宿曜の入力欠落への対処は他命術と異なる)。月位置方式は時刻に
    依存するため、その日の範囲で候補を併記する。
    as_of の扱いは build_sukuyo_report と同じ (未指定なら日運等を
    判定せず判定不能と明示する)。
    """
    config = config or MeijutsuConfig()
    cal = calendar or default_calendar(config)
    result = honmyo_from_gregorian(birth_date, config, cal)
    moon = honmyo_by_moon_position_time_unknown(birth_date, tz_name, config)
    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# 宿曜占星術 構造化レポート（出生時刻不明）")
    lines.append("")
    lines.append(
        "本レポートは計算結果・分類・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
        "出生時刻が不明である。旧暦方式の本命宿は時刻を使わないため"
        "確定するが、月位置方式は時刻に依存するため候補を併記し、"
        "代表時刻で代用した本命宿は作らない。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ① 入力情報と計算条件
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と計算条件")
    lines.append("")
    lines.append(f"- 生年月日（新暦）: {birth_date.isoformat()} [{TAG_CALC}]")
    lines.append(
        f"- 出生時刻: 不明 [{TAG_UNKNOWN}：月位置方式にのみ影響。"
        "旧暦方式の本命宿は時刻を使わないため確定する]"
    )
    lines.append(f"- 月位置方式の候補走査のタイムゾーン: {tz_name}")
    if as_of is not None:
        lines.append(f"- 判定対象日（日運・七曜の吉凶日・凌犯期間）: {as_of.isoformat()} [{TAG_CALC}]")
    else:
        lines.append("- 判定対象日（日運・七曜の吉凶日・凌犯期間）: 未指定（§6〜§8 参照）")
    lines.extend(_profile_lines(config))
    lines.append("")

    # ------------------------------------------------------------------
    # ②〜⑤ 旧暦方式 (時刻不明でも確定する部分)
    # ------------------------------------------------------------------
    _conversion_section(lines, result, 2)
    _honmyo_section(lines, result, config, 3)
    _sanku_section(lines, result.mansion_index, config, 4)
    _rokuhai_section(lines, result.mansion_index, 5)

    # ------------------------------------------------------------------
    # ⑥ 日運 / ⑦ 七曜の吉凶日 / ⑧ 凌犯期間
    # ------------------------------------------------------------------
    n = _daily_sections(lines, result.mansion_index, as_of, config, cal, 6, unknown_items)

    # ------------------------------------------------------------------
    # ⑨ 月位置方式の候補
    # ------------------------------------------------------------------
    lines.append(f"## {n}. 月位置方式の候補（出生時刻不明）")
    lines.append("")
    n += 1
    _moon_position_lines(lines, moon, result)
    lines.append("")
    if moon.mansion_index is None:
        unknown_items.append((
            "月位置方式による本命宿の単一確定",
            "出生時刻が不明で、その日の範囲で月が宿の境界を跨ぐため候補が複数ある。候補は併記し、単一の宿には確定させない。",
        ))

    # ------------------------------------------------------------------
    # 最終節: 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    unknown_items.extend(_base_unknown_items())
    _unknown_section(lines, unknown_items, n)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 暦種別不明 (旧暦か新暦か不明) の場合のレポート
# ---------------------------------------------------------------------------


def build_sukuyo_ambiguous_date_report(
    year: int,
    month: int,
    day: int,
    is_leap: bool = False,
    config: MeijutsuConfig | None = None,
    *,
    calendar: LunisolarCalendar | None = None,
) -> str:
    """入力日付が旧暦か新暦か不明な場合の構造化レポート (Markdown)。

    自動判別はせず、両解釈の候補 (本命宿) を併記する。本命宿に依存
    する項目 (三九・六害宿・日運・凌犯期間の注意日) は、候補が
    確定するまで一括して判定せず、判定不能として明示する。
    is_leap は旧暦と解釈した場合の閏月フラグ。
    """
    config = config or MeijutsuConfig()
    cal = calendar or default_calendar(config)
    cands = candidates_for_ambiguous_date(year, month, day, is_leap, config, cal)
    greg = cands.as_gregorian
    lunar_input = cands.as_lunar
    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# 宿曜占星術 構造化レポート（暦種別不明）")
    lines.append("")
    lines.append(
        "本レポートは計算結果・分類・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
        "入力日付が旧暦か新暦か不明なため、自動判別はせず両解釈の"
        "候補を併記する。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ① 入力情報と計算条件
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と計算条件")
    lines.append("")
    lines.append(
        f"- 入力日付: {year}年{month}月{day}日"
        + ("（旧暦解釈の場合は閏月）" if is_leap else "")
        + f" [{TAG_UNKNOWN}：暦種別が不明]"
    )
    lines.append(
        "- 暦種別: 不明（新暦か旧暦かは入力の由来でしか決まらないため、"
        "判定は行わず候補を併記する）"
    )
    for note in cands.notes:
        lines.append(f"- 注記: {note}")
    lines.extend(_profile_lines(config))
    lines.append("")

    # ------------------------------------------------------------------
    # ② 候補 A: 新暦と解釈した場合
    # ------------------------------------------------------------------
    lines.append("## 2. 候補 A: 新暦（グレゴリオ暦）と解釈した場合")
    lines.append("")
    assert greg.lunar is not None
    lines.append(f"- 旧暦変換: {_lunar_text(greg.lunar)} [{TAG_CALC}]")
    lines.append(
        f"  - その月の朔日（1日）の新暦日: {greg.lunar.month_start.isoformat()}"
        f"／その月の長さ: {greg.lunar.month_length} 日"
    )
    if greg.lunar.is_reconstructed:
        lines.append(
            "  - 再構成方式の明示: 1873 年より前の日付のため、歴史上の"
            "旧暦そのものではなく、天文学的な再構成方式による旧暦である"
        )
    profile = config.sukuyo_month_table_profile
    start_index = MONTH_START_MANSIONS[profile][greg.lunar.month]
    lines.append(
        f"- 本命宿（候補）: {greg.mansion_name}（index {greg.mansion_index}）"
        f" [{TAG_CAND}：暦種別の解釈に依存する候補]"
    )
    lines.append(
        f"  - 計算過程: (月初宿 {MANSIONS[start_index]}宿 index {start_index}"
        f" + 旧暦日 {greg.lunar.day} − 1) mod 27 = {greg.mansion_index}"
    )
    for note in greg.notes:
        lines.append(f"  - 注記: {note}")
    lines.append("")

    # ------------------------------------------------------------------
    # ③ 候補 B: 旧暦と解釈した場合
    # ------------------------------------------------------------------
    lines.append("## 3. 候補 B: 旧暦と解釈した場合")
    lines.append("")
    assert lunar_input.lunar is not None
    lines.append(
        f"- 入力された旧暦日付: {year}年{month}月{day}日"
        + ("（閏月）" if is_leap else "")
    )
    lines.append(
        "- 旧暦で直接入力されたため暦変換は経由しない。朔日・月の長さは"
        "未検証であり、検証済みの新暦対応日としては扱わない"
    )
    start_index_b = MONTH_START_MANSIONS[profile][month]
    lines.append(
        f"- 本命宿（候補）: {lunar_input.mansion_name}"
        f"（index {lunar_input.mansion_index}）"
        f" [{TAG_CAND}：暦種別の解釈に依存する候補]"
    )
    lines.append(
        f"  - 計算過程: (月初宿 {MANSIONS[start_index_b]}宿 index "
        f"{start_index_b} + 旧暦日 {day} − 1) mod 27 = "
        f"{lunar_input.mansion_index}"
    )
    for note in lunar_input.notes:
        lines.append(f"  - 注記: {note}")
    lines.append("")

    # ------------------------------------------------------------------
    # 候補の一致・不一致と、依存項目の扱い
    # ------------------------------------------------------------------
    if greg.mansion_index == lunar_input.mansion_index:
        lines.append(
            f"- 候補の比較: 両解釈とも本命宿は {greg.mansion_name} で一致する。"
            "ただし入力の由来（暦種別）自体は未確定のままである"
        )
        lines.append("")
    else:
        lines.append(
            f"- 候補の比較: 新暦解釈では {greg.mansion_name}、旧暦解釈では "
            f"{lunar_input.mansion_name} と食い違う。本命宿は確定しない"
        )
        lines.append("")
        unknown_items.append((
            "本命宿の確定",
            "入力日付の暦種別（旧暦か新暦か）が不明で、両解釈の候補が食い違うため確定しない。候補は §2・§3 に併記した。",
        ))
    unknown_items.append((
        "三九の分類・六害宿・日運・凌犯期間の注意日判定",
        "いずれも本命宿に依存する項目であり、本命宿の候補が確定するまで一括して判定しない。本レポートは候補の提示までとし、確定した入力での通常レポートで算出する。",
    ))

    # ------------------------------------------------------------------
    # 最終節: 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    unknown_items.extend(_base_unknown_items())
    _unknown_section(lines, unknown_items, 4)

    return "\n".join(lines)


# 後方互換・別名
generate_sukuyo_report = build_sukuyo_report
build_sukuyo_markdown_report = build_sukuyo_report
generate_sukuyo_time_unknown_report = build_sukuyo_time_unknown_report
generate_sukuyo_ambiguous_date_report = build_sukuyo_ambiguous_date_report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.sukuyo.report",
        description="宿曜占星術 構造化レポートを標準出力に出す",
    )
    parser.add_argument(
        "birth_date",
        help="生年月日 YYYY-MM-DD (通常・時刻不明モードでは新暦。"
             "--ambiguous の場合は暦種別不明の日付)",
    )
    parser.add_argument(
        "--as-of", default=None,
        help="日運・七曜の吉凶日・凌犯期間の判定対象日 YYYY-MM-DD "
             "(未指定ならそれらを判定しない)",
    )
    parser.add_argument(
        "--birth-time", default=None,
        help="出生時刻 HH:MM (現地時刻。月位置方式を併記する場合のみ使う)",
    )
    parser.add_argument(
        "--tz", default="Asia/Tokyo",
        help="月位置方式で使う IANA タイムゾーン ID (初期値: Asia/Tokyo)",
    )
    parser.add_argument(
        "--time-unknown", action="store_true",
        help="出生時刻不明として、月位置方式の候補を併記するレポートを出す",
    )
    parser.add_argument(
        "--ambiguous", action="store_true",
        help="入力日付が旧暦か新暦か不明として、両解釈の候補を併記する"
             "レポートを出す",
    )
    parser.add_argument(
        "--lunar-leap", action="store_true",
        help="--ambiguous の旧暦解釈で、その月を閏月として扱う",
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
                f"入力形式エラー: {e} (--as-of は YYYY-MM-DD)", file=sys.stderr
            )
            return 2
    if args.time_unknown and args.birth_time is not None:
        print(
            "入力形式エラー: --time-unknown と --birth-time は同時に指定できません",
            file=sys.stderr,
        )
        return 2
    if args.ambiguous and (args.time_unknown or args.birth_time is not None
                           or as_of is not None):
        print(
            "入力形式エラー: --ambiguous は --time-unknown / --birth-time / "
            "--as-of と同時に指定できません",
            file=sys.stderr,
        )
        return 2
    if args.lunar_leap and not args.ambiguous:
        print(
            "入力形式エラー: --lunar-leap は --ambiguous と組み合わせて使います",
            file=sys.stderr,
        )
        return 2
    birth_datetime: datetime | None = None
    if args.birth_time is not None:
        try:
            bt = time.fromisoformat(args.birth_time)
        except ValueError as e:
            print(
                f"入力形式エラー: {e} (時刻は HH:MM)", file=sys.stderr
            )
            return 2
        birth_datetime = datetime.combine(birth_date, bt)
    try:
        if args.ambiguous:
            report = build_sukuyo_ambiguous_date_report(
                birth_date.year, birth_date.month, birth_date.day,
                is_leap=args.lunar_leap,
            )
        elif args.time_unknown:
            report = build_sukuyo_time_unknown_report(
                birth_date, as_of=as_of, tz_name=args.tz
            )
        else:
            report = build_sukuyo_report(
                birth_date,
                as_of=as_of,
                birth_datetime=birth_datetime,
                tz_name=args.tz,
            )
    except (
        ValueError,
        KeyError,  # ZoneInfoNotFoundError (存在しないタイムゾーン ID)
        EphemerisUnavailableError,
    ) as e:
        print(f"計算エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
