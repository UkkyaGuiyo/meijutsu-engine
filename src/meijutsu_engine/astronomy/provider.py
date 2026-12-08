"""天文計算プロバイダの共通インターフェース (Phase 0: 定義のみ)。

E.L.I.S. 調査 #19 §10.1 の設計: western / vedic / shichisei / sukuyo の
各アダプタは具体的な天文理論を知らず、この EphemerisProvider を呼ぶ。
Phase 0 ではインターフェースだけを定義し、具体理論 (VSOP87E / ELP/MPP02)
は後続フェーズで実装する。VSOP87・ELP の係数データは商用利用権の確認が
済むまで一切扱わない (同 §9・§13 U-1)。

デフォルト実装はすべて「計算不能 (CALCULATION_UNAVAILABLE)」を結果として
返す。近似計算への自動フォールバックはしない (同 §10.2)。
"""
from __future__ import annotations

from abc import ABC

from .models import CalculationStatus, PositionResult


class EphemerisProvider(ABC):
    """天体位置計算の共通インターフェース。

    時刻引数 jd_tt は TT (地球時) のユリウス日。時刻系の分離と変換は
    astronomy.time 側の責務で、プロバイダは TT を受け取る形に統一する
    (UTC と UT1 の混同を防ぐため。同 §10.1 TimeScaleContext の設計)。
    """

    model_id: str = "unavailable"

    def body_position(self, jd_tt: float, body: str) -> PositionResult:
        """惑星・太陽・月の位置。body は "sun" / "moon" / "mercury" 等。"""
        return PositionResult.unavailable(
            self.model_id,
            f"天体位置の計算理論が未実装です (body={body})",
        )

    def node_position(self, jd_tt: float, node_type: str) -> PositionResult:
        """月の交点 (昇交点) の位置。node_type は "mean" / "true"。"""
        return PositionResult.unavailable(
            self.model_id,
            f"月交点の計算理論が未実装です (node_type={node_type})",
        )

    def apogee_position(self, jd_tt: float, apogee_type: str) -> PositionResult:
        """月の近点・遠点の位置。apogee_type は "mean" / "osculating"。"""
        return PositionResult.unavailable(
            self.model_id,
            f"月近点の計算理論が未実装です (apogee_type={apogee_type})",
        )

    def fixed_star_position(self, jd_tt: float, star_id: str) -> PositionResult:
        """恒星の視位置。恒星カタログの独立化は Phase 4 の対象 (調査 #19 §11)。"""
        return PositionResult.unavailable(
            self.model_id,
            f"恒星位置の計算が未実装です (star_id={star_id})",
        )


class UnavailableProvider(EphemerisProvider):
    """常に計算不能を返すプロバイダ。理論未実装の明示とテスト用。"""

    model_id = "unavailable"

    def body_position(self, jd_tt: float, body: str) -> PositionResult:
        result = super().body_position(jd_tt, body)
        assert result.status is CalculationStatus.CALCULATION_UNAVAILABLE
        return result
