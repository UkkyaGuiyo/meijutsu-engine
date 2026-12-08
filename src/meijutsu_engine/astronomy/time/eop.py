"""地球姿勢パラメータ (EOP) のインターフェース (Phase 0: 定義のみ)。

E.L.I.S. 調査 #19 §7.2 では 1962〜2026 年の UT1 に IERS EOP C04 の
使用が推奨されたが、EOP データは継続的に更新される時系列であり、
利用条件の確認も残っている (同 §13 U-5)。そのため Phase 0 では
データ自体を同梱せず、将来差し込めるインターフェースだけを定義する。
現行の ΔT は delta_t.py の多項式モデルで代用し、その旨は結果の
model_id と状態に明示される。
"""
from __future__ import annotations

from abc import ABC


class EOPProvider(ABC):
    """IERS EOP 等の地球姿勢データへのインターフェース。"""

    def ut1_minus_utc(self, jd_utc: float) -> float | None:
        """指定時刻の UT1 − UTC (秒)。データが無ければ None。"""
        return None

    def delta_t_observed(self, jd_ut1: float) -> float | None:
        """観測に基づく ΔT (秒)。データが無ければ None。"""
        return None


class UnavailableEOPProvider(EOPProvider):
    """EOP データ未同梱を表すプロバイダ。常に None を返す。"""
