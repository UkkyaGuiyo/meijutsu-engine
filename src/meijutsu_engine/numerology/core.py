"""数秘術の還元の基盤 (数字根・マスターナンバー・カルミックデット)。

出典仕様: notes/elis_research_08_numerology.md (E.L.I.S. 調査 #08 §1)。

設計原則:
- 数字根そのものを書き換えず、元の数 (複合数) と派生属性を両方保持
  する。例えば 16/7 を単なる 7 として保存してしまうと、後から
  カルミックデットを有効にしても復元できない (調査 #08 §10)。
- マスターナンバーは「還元を停止する規則」、カルミックデットは
  「還元前の複合数に付加情報を与える規則」。両者は独立に扱う。
- 0 は 9 に置き換えない。DR(0) = 0 (調査 #08 §1-1・§1-4)。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Collection

from .constants import KARMIC_DEBT_NUMBERS


def digit_sum(n: int) -> int:
    """10 進各桁の合計。"""
    if n < 0:
        raise ValueError(f"digit_sum は非負整数のみ扱います: {n}")
    total = 0
    while n:
        total += n % 10
        n //= 10
    return total


def digital_root(n: int) -> int:
    """数字根 DR(n) = 1 + ((n - 1) mod 9)。ただし DR(0) = 0。"""
    if n < 0:
        raise ValueError(f"digital_root は非負整数のみ扱います: {n}")
    if n == 0:
        return 0
    return 1 + ((n - 1) % 9)


@dataclass(frozen=True)
class ReducedNumber:
    """還元された数と、その計算過程・派生属性の保持。

    - raw: 元の数 (複合数)。還元で捨てない。
    - value: 採用値。マスターナンバーで還元が止まればその数、
      そうでなければ数字根。
    - root: 数字根 (完全還元した値。0 は 0 のまま)。
    - is_master: value がマスターナンバーとして保持されたか。
    - karmic_debt: 検出されたカルミックデット数 (13・14・16・19)。
      検出範囲 (設定) の外では None。還元は止めない。
    - trace: 還元の過程 (raw から value までの数の列)。
    """

    raw: int
    value: int
    root: int
    is_master: bool
    karmic_debt: int | None
    trace: tuple[int, ...]

    @property
    def notation(self) -> str:
        """数秘術の慣用表記 (例: マスターなら "11/2"、カルミック
        デットなら "13/4"、通常は値そのまま)。"""
        if self.is_master:
            return f"{self.value}/{self.root}"
        if self.karmic_debt is not None:
            return f"{self.raw}/{self.root}"
        return str(self.value)


def reduce_number(
    n: int,
    *,
    master_numbers: Collection[int] = (),
    retain_master: bool = True,
    karmic_numbers: Collection[int] = KARMIC_DEBT_NUMBERS,
    detect_karmic_in_trace: bool = False,
) -> ReducedNumber:
    """n を還元し、過程と派生属性を保持して返す。

    - retain_master が True で、還元の途中の数が master_numbers に
      含まれれば、そこで還元を止める (value がその数になる)。
    - カルミックデットは還元を止めない。detect_karmic_in_trace が
      False の場合は raw だけを判定し、True の場合は trace の全要素
      (raw を含む) を判定して最初に当たった数を記録する。検出範囲の
      切り替えは呼び出し側が設定 (numerology_karmic_debt_scope) に
      応じて行う。
    """
    if n < 0:
        raise ValueError(f"reduce_number は非負整数のみ扱います: {n}")
    masters = frozenset(master_numbers)
    trace = [n]
    current = n
    while current > 9:
        if retain_master and current in masters:
            break
        current = digit_sum(current)
        trace.append(current)
    value = current
    karmic: int | None = None
    targets = trace if detect_karmic_in_trace else trace[:1]
    for candidate in targets:
        if candidate in karmic_numbers:
            karmic = candidate
            break
    return ReducedNumber(
        raw=n,
        value=value,
        root=digital_root(n),
        is_master=value in masters and value > 9,
        karmic_debt=karmic,
        trace=tuple(trace),
    )
