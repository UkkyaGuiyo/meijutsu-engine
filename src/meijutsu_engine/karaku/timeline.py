"""河洛命理 (河洛理数) の時間軸 ― 河洛式の大運 (Phase 31)。

規則 (河洛理数固有の大運):
- 各期間は卦の 1 爻に対応し、陽爻は 9 年、陰爻は 6 年とする。
- 配列は先天卦の元堂の爻から始めて上へ進む (上爻の次は初爻へ戻る)。
  先天卦の 6 爻を一巡した後は、後天卦の 6 爻をその元堂から同じく
  上へ進める。合計 12 期間。
- 年齢は虚歳 (出生時 1 歳、旧正月で加算) を初期値とする。各期間の
  開始・終了の年齢 (虚歳) と、それに対応する暦年範囲を返す
  (暦年範囲は、出生年を 1 歳の年とする暦年で表す)。

出典と確定度 (重要):
- この配列順は 1988 年の実務書 (張耀文・佐藤六龍『河洛理数推命術』)
  系の説明に基づく実装であり、原典 (『河洛理数』) の全例との照合は
  未了である。その旨はレポートと README にも明記する。
- 巻 7 に収録された四柱推命式の大運 (三日一歳法) は別系統であり、
  本モジュールには混ぜない (実装もしない)。
- 流年卦・流月卦は方式が複数あり確定できないため実装しない
  (残件として明示する)。

欠けた情報を推測で埋めない:
- 元堂が判定不能な盤 (純乾・純坤、出生時刻不明で先天卦そのものが
  決まらない場合、性別不明で先天卦が候補併記の場合) では、大運も
  判定不能とする。
- 後天卦が判定不能な盤 (三至尊卦の例外) では、先天卦分だけの
  部分的な大運で代用せず、大運全体を判定不能とする。

出典仕様: notes/elis_research_11_karaku.md (E.L.I.S. 調査 #11)
"""
from __future__ import annotations

from dataclasses import dataclass

from .chart import (
    STATUS_DETERMINED,
    STATUS_INDETERMINATE,
    Hexagram,
    KarakuChart,
    line_name,
)

# 爻の極性ごとの期間年数: 陽爻 9 年・陰爻 6 年
YANG_LINE_YEARS = 9
YIN_LINE_YEARS = 6

AGE_SYSTEM_KAZOE = "虚歳"

TIMELINE_BASIS_NOTE = (
    "大運の配列順 (元堂から上へ進み、先天卦の一巡後は後天卦をその"
    "元堂から進める) は 1988 年の実務書 (張耀文・佐藤六龍"
    "『河洛理数推命術』) 系の説明に基づく実装であり、原典の全例との"
    "照合は未了である"
)


@dataclass(frozen=True)
class DaiunPeriod:
    """大運の 1 期間 (卦の 1 爻に対応する)。"""

    index: int  # 1 〜 12
    source: str  # "先天卦" / "後天卦"
    hexagram_name: str
    hexagram_number: int
    line_position: int  # 1 (初爻) 〜 6 (上爻)
    line_name: str  # 例: 上九・六二
    is_yang: bool
    years: int  # 陽爻 9 年・陰爻 6 年
    start_age: int  # 虚歳
    end_age: int  # 虚歳 (この年齢までを含む)
    start_year: int  # start_age に対応する暦年
    end_year: int  # end_age に対応する暦年


@dataclass(frozen=True)
class KarakuTimeline:
    """河洛式の大運 (12 期間) の計算結果。"""

    status: str  # 確定 / 判定不能
    age_system: str  # "虚歳"
    periods: tuple[DaiunPeriod, ...]
    total_years: int  # 全期間の合計年数 (判定不能なら 0)
    senten_sequence: tuple[int, ...]  # 先天卦で辿る爻の位置の列
    kouten_sequence: tuple[int, ...]  # 後天卦で辿る爻の位置の列
    note: str | None = None  # 出典・確定度に関する注記
    reason: str | None = None  # 判定不能の理由


def line_order_from(start_position: int) -> tuple[int, ...]:
    """start_position から上へ進む爻の巡回順 (6 爻分) を返す。

    上爻 (6) の次は初爻 (1) へ戻る。
    """
    if not (1 <= start_position <= 6):
        raise ValueError(f"start_position は 1 〜 6: {start_position}")
    return tuple((start_position - 1 + k) % 6 + 1 for k in range(6))


def _periods_for(
    source: str,
    hexagram: Hexagram,
    sequence: tuple[int, ...],
    first_index: int,
    start_age: int,
    birth_year: int,
) -> tuple[DaiunPeriod, ...]:
    periods: list[DaiunPeriod] = []
    age = start_age
    for offset, position in enumerate(sequence):
        is_yang = hexagram.lines[position - 1] == 1
        years = YANG_LINE_YEARS if is_yang else YIN_LINE_YEARS
        end_age = age + years - 1
        periods.append(DaiunPeriod(
            index=first_index + offset,
            source=source,
            hexagram_name=hexagram.name,
            hexagram_number=hexagram.number,
            line_position=position,
            line_name=line_name(position, is_yang),
            is_yang=is_yang,
            years=years,
            start_age=age,
            end_age=end_age,
            start_year=birth_year + age - 1,
            end_year=birth_year + end_age - 1,
        ))
        age = end_age + 1
    return tuple(periods)


def _undetermined(reason: str) -> KarakuTimeline:
    return KarakuTimeline(
        status=STATUS_INDETERMINATE,
        age_system=AGE_SYSTEM_KAZOE,
        periods=(),
        total_years=0,
        senten_sequence=(),
        kouten_sequence=(),
        note=TIMELINE_BASIS_NOTE,
        reason=reason,
    )


def build_karaku_timeline(chart: KarakuChart) -> KarakuTimeline:
    """河洛式の大運を計算する。

    先天卦の元堂から上へ 6 爻、続いて後天卦の元堂から上へ 6 爻の
    計 12 期間。元堂または後天卦が判定不能な盤では大運も判定不能
    とし、理由を保持する (部分的な期間列で代用しない)。
    """
    if not chart.time_known:
        return _undetermined(
            "出生時刻が不明なため元堂が判定不能であり、大運も判定不能"
            "とする (正午などで代用しない)"
        )
    if chart.senten is None:
        return _undetermined(
            "先天卦が確定しない (候補併記) ため元堂が判定できず、"
            "大運も判定不能とする"
        )
    gendo = chart.gendo
    if gendo is None or gendo.status != STATUS_DETERMINED or gendo.position is None:
        note = gendo.note if gendo is not None and gendo.note else (
            "元堂が判定不能のため、大運も判定不能とする"
        )
        return _undetermined(f"元堂が判定不能のため大運も判定不能とする: {note}")
    kouten = chart.kouten
    if (
        kouten is None
        or kouten.hexagram is None
        or kouten.gendo_position is None
    ):
        note = kouten.note if kouten is not None and kouten.note else (
            "後天卦が判定不能のため、大運も判定不能とする"
        )
        return _undetermined(
            f"後天卦が判定不能のため大運も判定不能とする "
            f"(先天卦分だけの部分的な大運で代用しない): {note}"
        )

    senten_sequence = line_order_from(gendo.position)
    kouten_sequence = line_order_from(kouten.gendo_position)
    senten_periods = _periods_for(
        "先天卦", chart.senten, senten_sequence,
        first_index=1, start_age=1, birth_year=chart.year,
    )
    next_age = senten_periods[-1].end_age + 1
    kouten_periods = _periods_for(
        "後天卦", kouten.hexagram, kouten_sequence,
        first_index=7, start_age=next_age, birth_year=chart.year,
    )
    periods = senten_periods + kouten_periods
    return KarakuTimeline(
        status=STATUS_DETERMINED,
        age_system=AGE_SYSTEM_KAZOE,
        periods=periods,
        total_years=sum(p.years for p in periods),
        senten_sequence=senten_sequence,
        kouten_sequence=kouten_sequence,
        note=TIMELINE_BASIS_NOTE,
        reason=None,
    )


__all__ = [
    "AGE_SYSTEM_KAZOE",
    "TIMELINE_BASIS_NOTE",
    "YANG_LINE_YEARS",
    "YIN_LINE_YEARS",
    "DaiunPeriod",
    "KarakuTimeline",
    "build_karaku_timeline",
    "line_order_from",
]
