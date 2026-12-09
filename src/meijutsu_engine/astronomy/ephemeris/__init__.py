"""ephemeris: 自前天文暦 (N 体積分 + Chebyshev 係数化)。

E.L.I.S. 監査 #21 の裁定に基づく製品実装。惑星 (太陽・8惑星・
冥王星) と月 の 1800〜2399 年の位置を、自前の N 体積分から生成
した Chebyshev 係数データで提供する。月は当初別ゲートだったが、
v4 (nbody-cheb/4.0) で 600 年ゲート (最大 60 秒角以下) に合格
したため収録している。現行モデルは nbody-cheb/6.0 (Ver1)。
仕様は MODEL_SPEC.md、来歴は PROVENANCE.md。
"""
from __future__ import annotations

from .model import MODEL_ID
from .provider import NBodyEphemerisProvider

__all__ = ["MODEL_ID", "NBodyEphemerisProvider"]
