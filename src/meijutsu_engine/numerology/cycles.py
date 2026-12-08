"""数秘術の時間軸 (ピナクル・チャレンジ・パーソナルサイクル)。

出典仕様: notes/elis_research_08_numerology.md (E.L.I.S. 調査 #08 §4)。

- ピナクル: M=誕生月、D=誕生日、Y=誕生年 (いずれも基礎数=数字根) から
  P1=M+D、P2=D+Y、P3=P1+P2、P4=M+Y。構成要素に基礎数を使うのは、
  第 1 ピナクルの終了年齢 (36 − ライフパスの基礎数。マスターは還元
  して使う) と同じ約束にそろえるためであり、ライフパスのマスター
  保持とは独立に決める。各ピナクルにはカルミックデット判定を行う
  (設定 numerology_karmic_debt_scope が "final_and_pinnacles" か
  "all" の場合)。ピナクルの還元ではマスターナンバーは保持しない
  (仕様にピナクルのマスター保持の定めは無いため、推測で作らない)。
- チャレンジ: C1=|M−D|、C2=|D−Y|、C3=|C1−C2|、C4=|M−Y|
  (Jordan / Decoz 型の 4 チャレンジ)。0 チャレンジは 0 のまま保持し、
  解釈は付けない (0 の解釈は著者間で割れる。調査 #08 §1-4)。
- パーソナルイヤー/マンス/デー: 周期数は初期値ではマスターを保持
  せず 1〜9 に還元する (設定 numerology_cycle_master_retention)。
  周期数へのカルミックデット判定は仕様に定めが無いため行わない。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..config import MeijutsuConfig
from .constants import KARMIC_DEBT_NUMBERS
from .core import ReducedNumber, digital_root, reduce_number


def _bases(birth: date) -> tuple[int, int, int]:
    """ピナクル・チャレンジの構成要素 (月・日・年の基礎数)。"""
    return (
        digital_root(birth.month),
        digital_root(birth.day),
        digital_root(birth.year),
    )


@dataclass(frozen=True)
class Pinnacle:
    """ピナクル 1 件。期間は年齢 (end_age はその年齢を含む)。"""

    index: int                 # 1..4
    number: ReducedNumber
    start_age: int
    end_age: int | None        # 第 4 ピナクルは None (残りの期間)


@dataclass(frozen=True)
class PinnacleResult:
    month_base: int
    day_base: int
    year_base: int
    first_end_age: int         # 36 − ライフパスの基礎数
    pinnacles: tuple[Pinnacle, ...]


def build_pinnacles(
    birth: date,
    life_path_root: int,
    config: MeijutsuConfig | None = None,
) -> PinnacleResult:
    """ピナクル 4 件を計算する。life_path_root はライフパスの数字根
    (マスターは還元した基礎数)。"""
    cfg = config or MeijutsuConfig()
    m, d, y = _bases(birth)
    detect_pinnacle_karmic = cfg.numerology_karmic_debt_scope in (
        "final_and_pinnacles",
        "all",
    )
    karmic_numbers = KARMIC_DEBT_NUMBERS if detect_pinnacle_karmic else ()

    def _pin(raw: int) -> ReducedNumber:
        return reduce_number(
            raw,
            master_numbers=(),
            retain_master=False,
            karmic_numbers=karmic_numbers,
        )

    p1 = _pin(m + d)
    p2 = _pin(d + y)
    # P3 は P1・P2 の採用値 (還元値) の合計から作る
    p3 = _pin(p1.value + p2.value)
    p4 = _pin(m + y)
    first_end = 36 - life_path_root
    periods = (
        (0, first_end),
        (first_end + 1, first_end + 9),
        (first_end + 10, first_end + 18),
        (first_end + 19, None),
    )
    pinnacles = tuple(
        Pinnacle(
            index=i + 1,
            number=number,
            start_age=periods[i][0],
            end_age=periods[i][1],
        )
        for i, number in enumerate((p1, p2, p3, p4))
    )
    return PinnacleResult(
        month_base=m,
        day_base=d,
        year_base=y,
        first_end_age=first_end,
        pinnacles=pinnacles,
    )


@dataclass(frozen=True)
class ChallengeResult:
    """チャレンジ 4 件 (Jordan / Decoz 型)。0 は 0 のまま保持する。"""

    month_base: int
    day_base: int
    year_base: int
    challenges: tuple[int, int, int, int]  # C1, C2, C3, C4


def build_challenges(birth: date) -> ChallengeResult:
    m, d, y = _bases(birth)
    c1 = abs(m - d)
    c2 = abs(d - y)
    c3 = abs(c1 - c2)
    c4 = abs(m - y)
    return ChallengeResult(
        month_base=m,
        day_base=d,
        year_base=y,
        challenges=(c1, c2, c3, c4),
    )


def _reduce_cycle(raw: int, cfg: MeijutsuConfig) -> ReducedNumber:
    retain = cfg.numerology_cycle_master_retention
    return reduce_number(
        raw,
        master_numbers=cfg.numerology_master_numbers if retain else (),
        retain_master=retain,
        karmic_numbers=(),
    )


def personal_year_value(birth: date, target: date, cfg: MeijutsuConfig) -> int:
    """対象日時点のパーソナルイヤーの採用値。"""
    return personal_year(birth, target, cfg).value


def personal_year(
    birth: date,
    target: date,
    config: MeijutsuConfig | None = None,
) -> ReducedNumber:
    """パーソナルイヤー = DR(出生月 + 出生日 + 対象年)。

    切り替わりは設定 numerology_personal_year_boundary:
    "jan1" (初期値) は対象年の 1 月 1 日、"birthday" は本人の誕生日
    (誕生日より前は前年の数をそのまま使う)。
    """
    cfg = config or MeijutsuConfig()
    year = target.year
    if cfg.numerology_personal_year_boundary == "birthday":
        if (target.month, target.day) < (birth.month, birth.day):
            year -= 1
    raw = birth.month + birth.day + year
    return _reduce_cycle(raw, cfg)


def personal_month(
    birth: date,
    target: date,
    config: MeijutsuConfig | None = None,
) -> ReducedNumber:
    """パーソナルマンス = DR(パーソナルイヤー + 対象月)。"""
    cfg = config or MeijutsuConfig()
    py = personal_year(birth, target, cfg)
    return _reduce_cycle(py.value + target.month, cfg)


def personal_day(
    birth: date,
    target: date,
    config: MeijutsuConfig | None = None,
) -> ReducedNumber:
    """パーソナルデー = DR(パーソナルマンス + 対象日)。"""
    cfg = config or MeijutsuConfig()
    pm = personal_month(birth, target, cfg)
    return _reduce_cycle(pm.value + target.day, cfg)
