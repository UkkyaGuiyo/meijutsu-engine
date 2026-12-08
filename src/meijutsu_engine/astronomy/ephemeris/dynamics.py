"""N 体積分の右辺 (製品仕様の物理モデル)。生成時にのみ使う。

物理モデル (MODEL_SPEC.md §3):
- 全ペアのニュートン重力。
- 簡約 1PN 補正: 各ペアについて、相手天体の質量 μ_j を支配的質量源と
  するテスト粒子 1PN 加速度
      a_i += μ_j / (c^2 |r|^3) * [ (4 μ_j/|r| - v^2) r + 4 (r·v) v ]
  (r = x_i - x_j, v = v_i - v_j) を対称に適用する。完全な EIH 方程式
  (全質量にわたる交差項) ではない簡約形であることを仕様に明記する。

単位: AU・日・AU^3/day^2。座標: 太陽系重心を原点とする ICRF
(J2000 赤道座標)。numpy に依存する (実行時プロバイダは依存しない)。
"""
from __future__ import annotations

import numpy as np

C_AU_DAY = 299792.458 * 86400.0 / 149597870.7  # 光速 (AU/day)


def accelerations(pos, vel, gm, pn=True):
    """加速度 (AU/day^2) を返す。pos, vel: (N, 3)、gm: (N,)。"""
    acc = np.zeros_like(pos)
    r = pos[:, None, :] - pos[None, :, :]          # r[i,j] = x_i - x_j
    v = vel[:, None, :] - vel[None, :, :]
    dist2 = np.einsum('ijk,ijk->ij', r, r)
    np.fill_diagonal(dist2, np.inf)
    dist = np.sqrt(dist2)
    inv_r3 = 1.0 / (dist2 * dist)

    # ニュートン重力: a_i = -Σ_j gm_j * r_ij / |r_ij|^3
    acc -= np.einsum('j,ij,ijk->ik', gm, inv_r3, r)

    if pn:
        v2 = np.einsum('ijk,ijk->ij', v, v)
        rdotv = np.einsum('ijk,ijk->ij', r, v)
        gm_j = gm[None, :]
        coef = gm_j * inv_r3 / (C_AU_DAY ** 2)
        bracket = (4.0 * gm_j / dist - v2)
        pn_acc = coef[:, :, None] * (
            bracket[:, :, None] * r + 4.0 * rdotv[:, :, None] * v
        )
        acc += pn_acc.sum(axis=1)
    return acc


def rhs(t, y, gm, pn=True):
    """solve_ivp 用の右辺。y = [位置 (3N), 速度 (3N)]。"""
    n = len(gm)
    pos = y[:3 * n].reshape(n, 3)
    vel = y[3 * n:].reshape(n, 3)
    acc = accelerations(pos, vel, gm, pn=pn)
    return np.concatenate([vel.ravel(), acc.ravel()])


def total_energy(y, gm):
    """ニュートン全エネルギー (ドリフト監視用)。"""
    n = len(gm)
    pos = y[:3 * n].reshape(n, 3)
    vel = y[3 * n:].reshape(n, 3)
    ke = 0.5 * np.sum(gm[:, None] * vel ** 2)
    pe = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            d = np.linalg.norm(pos[i] - pos[j])
            pe -= gm[i] * gm[j] / d
    return ke + pe
