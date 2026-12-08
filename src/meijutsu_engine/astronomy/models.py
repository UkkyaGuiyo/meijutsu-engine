"""天文計算基盤 (Phase 0) の共通データ型。

E.L.I.S. 調査 #19 §10.1 の共通 API 設計に基づく。位置結果には値そのもの
だけでなく、座標系・原点・視位置かどうか・使用モデル・誤差情報・計算状態
を必ず持たせる。計算できない場合は例外で落とすのではなく、状態として
返す (同 §10.2)。統計的な標準誤差と決定論的な最大誤差は区別し、
無条件に合算して「絶対誤差」と呼ばない (同 §8.2)。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class CalculationStatus(str, Enum):
    """計算結果の状態 (E.L.I.S. 調査 #19 §10.2)。"""

    CALCULATED = "calculated"
    CALCULATED_WITH_UNCERTAINTY = "calculated_with_uncertainty"
    OUT_OF_RANGE = "out_of_range"
    TIME_SCALE_UNCERTAIN = "time_scale_uncertain"
    UNDEFINED = "undefined"
    CALCULATION_UNAVAILABLE = "calculation_unavailable"


@dataclass(frozen=True)
class ErrorBudget:
    """誤差情報。total_arcsec は代表値 (秒角)。

    components は誤差要因ごとの内訳 (秒角)。kind は誤差の性質:
    "deterministic_bound" (決定論的な上限) / "statistical_1sigma"
    (統計的な 1σ 推定) / "empirical_upper_estimate" (経験的な上限
    推定値: 成分ごとの実測最大値を合算したもので、実測範囲内での
    経験的な目安であり数学的な保証値ではない) / "mixed"。性質の
    異なる誤差を混ぜる場合は mixed とし、内訳を保持する。
    """

    total_arcsec: float | None
    components: dict[str, float] = field(default_factory=dict)
    kind: str = "deterministic_bound"
    note: str = ""


@dataclass(frozen=True)
class PositionResult:
    """天体位置の計算結果 (E.L.I.S. 調査 #19 §10.1)。

    計算できなかった場合、数値フィールドは None で、status が理由を表す。
    """

    longitude: float | None        # 黄経 (度)
    latitude: float | None         # 黄緯 (度)
    distance: float | None         # 距離 (AU)
    speed_longitude: float | None  # 黄経速度 (度/日)
    speed_latitude: float | None   # 黄緯速度 (度/日)
    frame: str                     # 座標系 (例: "mean_equator_equinox_of_date")
    origin: str                    # 原点 ("geocenter" / "solar_system_barycenter" 等)
    apparent: bool                 # 視位置なら True、幾何学的位置なら False
    model_id: str                  # 使用した理論とバージョンの識別子
    error_budget: ErrorBudget | None
    status: CalculationStatus
    notes: tuple[str, ...] = ()

    @classmethod
    def unavailable(
        cls,
        model_id: str,
        reason: str,
        *,
        frame: str = "unknown",
        origin: str = "geocenter",
        status: CalculationStatus = CalculationStatus.CALCULATION_UNAVAILABLE,
    ) -> "PositionResult":
        """計算不能を表す結果を作る。近似値で誤魔化さないための入口。"""
        return cls(
            longitude=None,
            latitude=None,
            distance=None,
            speed_longitude=None,
            speed_latitude=None,
            frame=frame,
            origin=origin,
            apparent=False,
            model_id=model_id,
            error_budget=None,
            status=status,
            notes=(reason,),
        )
