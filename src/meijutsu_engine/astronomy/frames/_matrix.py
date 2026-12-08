"""3x3 回転行列の最小ヘルパー (frames 内部用)。

回転行列の規約は IAU SOFA に合わせる:
- rx(θ): x 軸まわり。[[1,0,0],[0,cosθ,sinθ],[0,−sinθ,cosθ]]
- ry(θ): y 軸まわり。[[cosθ,0,−sinθ],[0,1,0],[sinθ,0,cosθ]]
- rz(θ): z 軸まわり。[[cosθ,sinθ,0],[−sinθ,cosθ,0],[0,0,1]]
行列は列ベクトルに左から掛ける (v' = R · v)。
"""
from __future__ import annotations

import math

Matrix3 = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]
Vector3 = tuple[float, float, float]

IDENTITY: Matrix3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def rx(theta: float) -> Matrix3:
    c, s = math.cos(theta), math.sin(theta)
    return ((1.0, 0.0, 0.0), (0.0, c, s), (0.0, -s, c))


def ry(theta: float) -> Matrix3:
    c, s = math.cos(theta), math.sin(theta)
    return ((c, 0.0, -s), (0.0, 1.0, 0.0), (s, 0.0, c))


def rz(theta: float) -> Matrix3:
    c, s = math.cos(theta), math.sin(theta)
    return ((c, s, 0.0), (-s, c, 0.0), (0.0, 0.0, 1.0))


def mat_mul(a: Matrix3, b: Matrix3) -> Matrix3:
    """行列積 a · b。"""
    return tuple(
        tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3))
        for i in range(3)
    )  # type: ignore[return-value]


def mat_vec(a: Matrix3, v: Vector3) -> Vector3:
    return tuple(sum(a[i][k] * v[k] for k in range(3)) for i in range(3))  # type: ignore[return-value]


def transpose(a: Matrix3) -> Matrix3:
    return tuple(tuple(a[j][i] for j in range(3)) for i in range(3))  # type: ignore[return-value]
