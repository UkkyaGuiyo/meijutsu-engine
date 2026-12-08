"""西暦 -> 農暦 (太陰太陽暦) 変換 (紫微斗数の起点)。

紫微斗数は農暦の月・日を基礎とするため、変換の誤りが命盤全体に及ぶ。
そのため近似変換では誤魔化さず、暦ライブラリ sxtwl が利用できる環境でのみ
変換し、無い環境では明示エラー (LunarConversionUnavailable) にする。

sxtwl の農暦取得 API (実測 2026-12-06、sxtwl 2.0.7 / venv 環境):
- ``sxtwl.fromSolar(year, month, day)`` -> Day オブジェクト
- ``Day.getLunarYear()`` / ``getLunarMonth()`` / ``getLunarDay()``: 農暦の年月日
- ``Day.isLunarLeap()``: その月が閏月かどうか
実測例: 2024-02-10 -> 農暦 2024年1月1日 (閏なし)、
2023-03-23 -> 農暦 2023年2月2日・閏月 (閏二月)、
1990-03-24 -> 農暦 1990年2月28日 (閏なし)。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..solar_terms import _load_sxtwl


class LunarConversionUnavailable(RuntimeError):
    """sxtwl が無い環境で農暦変換を要求された場合の明示エラー。"""


def sxtwl_available() -> bool:
    return _load_sxtwl() is not None


@dataclass(frozen=True)
class LunarDate:
    year: int
    month: int  # 1-12 (閏月もその月番号。閏かどうかは is_leap で区別する)
    day: int    # 1-30
    is_leap: bool

    def as_dict(self) -> dict:
        return {
            "year": self.year,
            "month": self.month,
            "day": self.day,
            "is_leap": self.is_leap,
        }


def to_lunar(year: int, month: int, day: int) -> LunarDate:
    """西暦日付 -> 農暦。sxtwl が無い環境では LunarConversionUnavailable。"""
    sxtwl = _load_sxtwl()
    if sxtwl is None:
        raise LunarConversionUnavailable(
            "農暦変換には sxtwl が必要です (pip install sxtwl)。"
            "近似変換では命盤全体が誤り得るため、無い環境では変換しません。"
        )
    d = sxtwl.fromSolar(year, month, day)
    return LunarDate(
        year=int(d.getLunarYear()),
        month=int(d.getLunarMonth()),
        day=int(d.getLunarDay()),
        is_leap=bool(d.isLunarLeap()),
    )
