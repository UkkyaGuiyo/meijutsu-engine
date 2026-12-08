"""astronomy: 自作天文計算基盤 (E.L.I.S. 調査 #19 の段階計画)。

Phase 0: 共通インターフェースと時刻系・座標系の基盤。
- models / provider: 位置結果の型と EphemerisProvider インターフェース
- time: UTC/UT1/TT/TDB の分離、ΔT (Espenak & Meeus)、EOP インターフェース
- frames: IAU 2006 歳差、IAU 2000A_R06 章動、黄道傾斜角、恒星時

係数権利の確認に触れない部分の先行実装:
- houses (Phase 3 先行): ASC / MC と 7 方式のハウスカスプ。定義
  できない場合はフォールバックせず UNDEFINED を返す
- lunar.events (Phase 3 先行): Brent 法による黄経交差イベントの
  汎用探索 (新月・中気)。位置関数は呼び出し側が与える
- frames.ayanamsa (Phase 4 先行): 出典明示の基準定数 + 自作歳差に
  よる伝播 (Lahiri / Raman / Krishnamurti / Fagan-Bradley)

天体位置の具体理論 (VSOP87E / ELP/MPP02) は未実装。係数データの
商用利用権の確認 (調査 #19 §13 U-1) が済むまで係数には触れない。
その代替として、カケル氏の決定により「重力の法則から数値積分して
自前の暦を作る」路線を取り、監査 #21 の裁定で惑星分を製品実装した
(ephemeris/)。月は当初別ゲート (60 秒角ゲート) のため含めなかった
が、生成積分を条件Aに締めた v4 (nbody-cheb/4.0、パッケージ
v0.45.0) でゲートに合格したため、現在は月も収録している。
既存モジュール (western 等) の pyswisseph 依存はまだ置き換えていない
(置き換えは Phase 5)。
"""
from __future__ import annotations

from . import ephemeris, frames, houses, lunar, time
from .models import CalculationStatus, ErrorBudget, PositionResult
from .provider import EphemerisProvider, UnavailableProvider

__all__ = [
    "CalculationStatus",
    "EphemerisProvider",
    "ErrorBudget",
    "PositionResult",
    "UnavailableProvider",
    "ephemeris",
    "frames",
    "houses",
    "lunar",
    "time",
]
