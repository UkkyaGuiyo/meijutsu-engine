"""M3 拡張版 JIT 右辺 (次数 6 対応)。生成元は rhs_jit/rhs_jit.py で、
変更点は moon_m3_build_jit.py に列挙した 5 点のみ。

生成 RHS (dynamics2 + 相対座標ラッパ) の Numba コンパイル版。

対象は v3/v4 生成系の右辺そのもの:
  exp1_relative.make_rhs_b  (地球‐月相対座標への変換 + 復元)
    -> dynamics2.accelerations2 (完全 EIH 1PN、地球重力場 次数4、
       月重力場 次数4 帯状のみ、地球・月の固体潮汐 τ_E 較正値)

移植方針: 本家 (src/.../dynamics2.py) の演算順序・分岐・定数を
そのまま写す。係数 dict は (n=2..4, m=0..n) の 12 要素の固定長
配列に展開し、設定 (ModelConfig) の zonal-only フィルタと地球係数
の永年変化率はビルド時に織り込む (変化率の時間依存だけは実行時に
年数を掛ける)。fastmath は使わない (FP64 の IEEE 意味論を維持)。

使い方:
    rhs_b = build_rhs_b_jit(gm, CFG)   # CFG は dynamics2.ModelConfig
    dy = rhs_b(t, yb)                  # t: J2000 からの日数
"""
import math
import sys
from pathlib import Path

import numpy as np
from numba import njit

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics import C_AU_DAY  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB)

# (n, m) の列挙順は本家の harmonic ループ (n=2..4, m=0..n) と同一。
_NM = [(n, m) for n in range(2, 7) for m in range(0, n + 1)]
_NCOEF = len(_NM)  # 25 (n=2..6)


def _coef_arrays(coeffs, zonal_only):
    c = np.zeros(_NCOEF)
    s = np.zeros(_NCOEF)
    for k, (n, m) in enumerate(_NM):
        if zonal_only and m != 0:
            continue
        cv, sv = coeffs.get((n, m), (0.0, 0.0))
        c[k] = cv
        s[k] = sv
    return c, s


# ---------------------------------------------------------------------------
# 小物 (3x3 行列)
# ---------------------------------------------------------------------------

@njit
def _mat3_vec(mtx, v):
    out = np.empty(3)
    for i in range(3):
        out[i] = mtx[i, 0] * v[0] + mtx[i, 1] * v[1] + mtx[i, 2] * v[2]
    return out


@njit
def _mat3t_vec(mtx, v):
    out = np.empty(3)
    for i in range(3):
        out[i] = mtx[0, i] * v[0] + mtx[1, i] * v[1] + mtx[2, i] * v[2]
    return out


@njit
def _mat3_mul(a, b):
    out = np.empty((3, 3))
    for i in range(3):
        for j in range(3):
            out[i, j] = (a[i, 0] * b[0, j] + a[i, 1] * b[1, j]
                         + a[i, 2] * b[2, j])
    return out


@njit
def _cross(a, b):
    out = np.empty(3)
    out[0] = a[1] * b[2] - a[2] * b[1]
    out[1] = a[2] * b[0] - a[0] * b[2]
    out[2] = a[0] * b[1] - a[1] * b[0]
    return out


# ---------------------------------------------------------------------------
# ルジャンドル関数 (本家 _legendre_p_and_dpdu の明示式をそのまま)
# 添字: idx(n, m) = n(n+1)/2 + m  (n = 0..6)
# ---------------------------------------------------------------------------

@njit
def _legendre(u, s, p, dp):
    p[0] = 1.0
    dp[0] = 0.0
    # n = 1
    p[1] = u
    dp[1] = 1.0
    p[2] = s
    dp[2] = -u / s if s > 0.0 else 0.0
    # n = 2
    p[3] = 0.5 * (3.0 * u * u - 1.0)
    dp[3] = 3.0 * u
    p[4] = 3.0 * u * s
    dp[4] = 3.0 * (s - u * u / s) if s > 0.0 else 0.0
    p[5] = 3.0 * s * s
    dp[5] = -6.0 * u
    # n = 3
    p[6] = 0.5 * (5.0 * u ** 3 - 3.0 * u)
    dp[6] = 0.5 * (15.0 * u * u - 3.0)
    p[7] = 1.5 * (5.0 * u * u - 1.0) * s
    dp[7] = 1.5 * (10.0 * u * s - (5.0 * u * u - 1.0) * u / s) \
        if s > 0.0 else 0.0
    p[8] = 15.0 * u * s * s
    dp[8] = 15.0 * (s * s - 2.0 * u * u)
    p[9] = 15.0 * s ** 3
    dp[9] = -45.0 * s * u
    # n = 4
    p[10] = 0.125 * (35.0 * u ** 4 - 30.0 * u * u + 3.0)
    dp[10] = 0.125 * (140.0 * u ** 3 - 60.0 * u)
    p[11] = 2.5 * (7.0 * u ** 3 - 3.0 * u) * s
    dp[11] = 2.5 * ((21.0 * u * u - 3.0) * s
                    - (7.0 * u ** 3 - 3.0 * u) * u / s) \
        if s > 0.0 else 0.0
    p[12] = 7.5 * (7.0 * u * u - 1.0) * s * s
    dp[12] = 7.5 * (14.0 * u * s * s - 2.0 * u * (7.0 * u * u - 1.0))
    p[13] = 105.0 * u * s ** 3
    dp[13] = 105.0 * (s ** 3 - 3.0 * u * u * s)
    p[14] = 105.0 * s ** 4
    dp[14] = -420.0 * u * s * s
    # n = 5 (M3 拡張: moon_m3_gen_legendre.py で生成・照合済み)
    p[15] = 7.875 * u ** 5 - 8.75 * u ** 3 + 1.875 * u
    dp[15] = 39.375 * u ** 4 - 26.25 * u * u + 1.875
    p[16] = (39.375 * u ** 4 - 26.25 * u * u + 1.875) * s
    dp[16] = (157.5 * u ** 3 - 52.5 * u) * s \
        - (39.375 * u ** 4 - 26.25 * u * u + 1.875) * u / s \
        if s > 0.0 else 0.0
    p[17] = (157.5 * u ** 3 - 52.5 * u) * s ** 2
    dp[17] = -787.5 * u ** 4 + 630.0 * u * u - 52.5
    p[18] = (472.5 * u * u - 52.5) * s ** 3
    dp[18] = (-2362.5 * u ** 3 + 1102.5 * u) * s
    p[19] = (945.0 * u) * s ** 4
    dp[19] = (-4725.0 * u * u + 945.0) * s ** 2
    p[20] = 945.0 * s ** 5
    dp[20] = (-4725.0 * u) * s ** 3
    # n = 6 (M3 拡張)
    p[21] = 14.4375 * u ** 6 - 19.6875 * u ** 4 + 6.5625 * u * u - 0.3125
    dp[21] = 86.625 * u ** 5 - 78.75 * u ** 3 + 13.125 * u
    p[22] = (86.625 * u ** 5 - 78.75 * u ** 3 + 13.125 * u) * s
    dp[22] = (433.125 * u ** 4 - 236.25 * u * u + 13.125) * s \
        - (86.625 * u ** 5 - 78.75 * u ** 3 + 13.125 * u) * u / s \
        if s > 0.0 else 0.0
    p[23] = (433.125 * u ** 4 - 236.25 * u * u + 13.125) * s ** 2
    dp[23] = -2598.75 * u ** 5 + 2677.5 * u ** 3 - 498.75 * u
    p[24] = (1732.5 * u ** 3 - 472.5 * u) * s ** 3
    dp[24] = (-10395.0 * u ** 4 + 7087.5 * u * u - 472.5) * s
    p[25] = (5197.5 * u * u - 472.5) * s ** 4
    dp[25] = (-31185.0 * u ** 3 + 12285.0 * u) * s ** 2
    p[26] = (10395.0 * u) * s ** 5
    dp[26] = (-62370.0 * u * u + 10395.0) * s ** 3
    p[27] = 10395.0 * s ** 6
    dp[27] = (-62370.0 * u) * s ** 4


@njit
def _harmonic_acceleration(x, y, z, gm, ae, coef_c, coef_s, max_degree):
    """本家 harmonic_acceleration の移植 (天体固定系、AU/day^2)。"""
    r = math.sqrt(x * x + y * y + z * z)
    u = z / r
    s = math.sqrt(max(0.0, 1.0 - u * u))
    lam = math.atan2(y, x)
    p = np.empty(28)
    dp = np.empty(28)
    _legendre(u, s, p, dp)
    du_dr = 0.0
    du_dphi = 0.0
    du_dlam = 0.0
    for n in range(2, max_degree + 1):
        rn = (ae / r) ** n
        base_p = n * (n + 1) // 2        # ルジャンドル配列の添字
        base_c = (n - 2) * (n + 3) // 2  # 係数配列 (列挙順) の添字
        for m in range(0, n + 1):
            kp = base_p + m
            kc = base_c + m
            c = coef_c[kc]
            sv = coef_s[kc]
            if c == 0.0 and sv == 0.0:
                continue
            cs = c * math.cos(m * lam) + sv * math.sin(m * lam)
            du_dr += (n + 1) * rn * p[kp] * cs
            du_dphi += rn * (s * dp[kp]) * cs
            if m:
                du_dlam += rn * p[kp] * m * (
                    -c * math.sin(m * lam) + sv * math.cos(m * lam))
    cf, sf = s, u
    cl, sl = math.cos(lam), math.sin(lam)
    a_r = -gm / (r * r) * du_dr
    a_phi = gm / (r * r) * du_dphi
    a_lam = gm / (r * r) * du_dlam / s if s > 1e-12 else 0.0
    out = np.empty(3)
    out[0] = (a_r * (cf * cl) + a_phi * (-sf * cl) + a_lam * (-sl))
    out[1] = (a_r * (cf * sl) + a_phi * (-sf * sl) + a_lam * cl)
    out[2] = (a_r * sf + a_phi * cf)
    return out


# ---------------------------------------------------------------------------
# 姿勢 (歳差・地球回転・月回転要素)
# ---------------------------------------------------------------------------

@njit
def _poly6(coeffs, t):
    v = 0.0
    for i in range(5, -1, -1):
        v = v * t + coeffs[i]
    return v


@njit
def _rz(theta):
    c, s = math.cos(theta), math.sin(theta)
    out = np.empty((3, 3))
    out[0, 0] = c
    out[0, 1] = s
    out[0, 2] = 0.0
    out[1, 0] = -s
    out[1, 1] = c
    out[1, 2] = 0.0
    out[2, 0] = 0.0
    out[2, 1] = 0.0
    out[2, 2] = 1.0
    return out


@njit
def _rx(theta):
    c, s = math.cos(theta), math.sin(theta)
    out = np.empty((3, 3))
    out[0, 0] = 1.0
    out[0, 1] = 0.0
    out[0, 2] = 0.0
    out[1, 0] = 0.0
    out[1, 1] = c
    out[1, 2] = s
    out[2, 0] = 0.0
    out[2, 1] = -s
    out[2, 2] = c
    return out


@njit
def _precession_matrix(jd_tdb, fw_gamma, fw_phi, fw_psi, epsa_c, das2r,
                       epoch):
    t = (jd_tdb - epoch) / 36525.0
    gamma = _poly6(fw_gamma, t) * das2r
    phi = _poly6(fw_phi, t) * das2r
    psi = _poly6(fw_psi, t) * das2r
    epsa = _poly6(epsa_c, t) * das2r
    return _mat3_mul(_mat3_mul(_mat3_mul(_rx(-epsa), _rz(-psi)),
                               _rx(phi)), _rz(gamma))


@njit
def _delta_t_parabola(jd_tdb, epoch):
    year = 2000.0 + (jd_tdb - epoch) / 365.25
    u = (year - 1820.0) / 100.0
    return -20.0 + 32.0 * u * u


@njit
def _earth_rotation_matrix(jd_tdb, fw_gamma, fw_phi, fw_psi, epsa_c,
                           das2r, epoch):
    p_mat = _precession_matrix(jd_tdb, fw_gamma, fw_phi, fw_psi, epsa_c,
                               das2r, epoch)
    pole = np.empty(3)
    x_date = np.empty(3)
    for i in range(3):
        pole[i] = p_mat[2, i]
        x_date[i] = p_mat[0, i]
    jd_ut1 = jd_tdb - _delta_t_parabola(jd_tdb, epoch) / 86400.0
    d = jd_ut1 - epoch
    era = 2.0 * math.pi * (0.7790572732640 + 1.00273781191135448 * d)
    y_date = _cross(pole, x_date)
    ce, se = math.cos(era), math.sin(era)
    greenwich = np.empty(3)
    for i in range(3):
        greenwich[i] = ce * x_date[i] + se * y_date[i]
    y_bf = _cross(pole, greenwich)
    out = np.empty((3, 3))
    for i in range(3):
        out[0, i] = greenwich[i]
        out[1, i] = y_bf[i]
        out[2, i] = pole[i]
    return out


@njit
def _moon_rotation_matrix(jd_tdb, e_terms0, e_terms1, alpha_sin,
                          delta_cos, w_sin, epoch):
    d = jd_tdb - epoch
    t = d / 36525.0
    alpha = 269.9949 - 0.0031 * t
    delta = 66.5392 + 0.0130 * t
    w = 38.3213 + 13.17635815 * d
    for k in range(13):
        e = math.radians(e_terms0[k] + e_terms1[k] * d)
        alpha += alpha_sin[k] * math.sin(e)
        delta += delta_cos[k] * math.cos(e)
        w += w_sin[k] * math.sin(e)
    alpha = math.radians(alpha)
    delta = math.radians(delta)
    w = math.radians(w)
    pole = np.empty(3)
    pole[0] = math.cos(delta) * math.cos(alpha)
    pole[1] = math.cos(delta) * math.sin(alpha)
    pole[2] = math.sin(delta)
    node = np.empty(3)
    node[0] = -math.sin(alpha)
    node[1] = math.cos(alpha)
    node[2] = 0.0
    pn = _cross(pole, node)
    cw, sw = math.cos(w), math.sin(w)
    x_axis = np.empty(3)
    for i in range(3):
        x_axis[i] = cw * node[i] + sw * pn[i]
    y_axis = _cross(pole, x_axis)
    out = np.empty((3, 3))
    for i in range(3):
        out[0, i] = x_axis[i]
        out[1, i] = y_axis[i]
        out[2, i] = pole[i]
    return out


# ---------------------------------------------------------------------------
# EIH 1PN (本家 eih_accelerations のループ移植)
# ---------------------------------------------------------------------------

@njit
def _eih_accelerations(pos, vel, gm, n, c2):
    acc = np.empty((n, 3))
    a_newton = np.zeros((n, 3))
    pot = np.zeros(n)
    v2 = np.zeros(n)
    for i in range(n):
        v2[i] = vel[i, 0] ** 2 + vel[i, 1] ** 2 + vel[i, 2] ** 2
    # ニュートン加速度とポテンシャル
    for i in range(n):
        ax = 0.0
        ay = 0.0
        az = 0.0
        pu = 0.0
        for j in range(n):
            if j == i:
                continue
            rx = pos[i, 0] - pos[j, 0]
            ry = pos[i, 1] - pos[j, 1]
            rz = pos[i, 2] - pos[j, 2]
            dist2 = rx * rx + ry * ry + rz * rz
            dist = math.sqrt(dist2)
            inv_r = 1.0 / dist
            inv_r3 = inv_r / dist2
            f = gm[j] * inv_r3
            ax -= f * rx
            ay -= f * ry
            az -= f * rz
            pu += gm[j] * inv_r
        a_newton[i, 0] = ax
        a_newton[i, 1] = ay
        a_newton[i, 2] = az
        pot[i] = pu
    # 1PN 補正 (本家と同じく項ごとに j で総和してから合成する)
    for i in range(n):
        t1x = t1y = t1z = 0.0
        t2x = t2y = t2z = 0.0
        t3x = t3y = t3z = 0.0
        for j in range(n):
            if j == i:
                continue
            rx = pos[i, 0] - pos[j, 0]
            ry = pos[i, 1] - pos[j, 1]
            rz = pos[i, 2] - pos[j, 2]
            dist2 = rx * rx + ry * ry + rz * rz
            dist = math.sqrt(dist2)
            inv_r = 1.0 / dist
            inv_r_dist = inv_r / dist
            nx = rx * inv_r
            ny = ry * inv_r
            nz = rz * inv_r
            vdot = (vel[i, 0] * vel[j, 0] + vel[i, 1] * vel[j, 1]
                    + vel[i, 2] * vel[j, 2])
            ndotv_j = nx * vel[j, 0] + ny * vel[j, 1] + nz * vel[j, 2]
            rdot_a_j = -(rx * a_newton[j, 0] + ry * a_newton[j, 1]
                         + rz * a_newton[j, 2])
            s_ij = (v2[i] + 2.0 * v2[j] - 4.0 * vdot
                    - 1.5 * ndotv_j ** 2
                    - 4.0 * pot[i] - pot[j] + 0.5 * rdot_a_j)
            # 方向項の和: Σ μ_j (1/r²) S_ij n_ij
            f1 = gm[j] * inv_r_dist * s_ij
            t1x += f1 * nx
            t1y += f1 * ny
            t1z += f1 * nz
            # 速度結合項の和: Σ μ_j (1/r²) [n·(4v_i − 3v_j)] (v_i − v_j)
            wx = 4.0 * vel[i, 0] - 3.0 * vel[j, 0]
            wy = 4.0 * vel[i, 1] - 3.0 * vel[j, 1]
            wz = 4.0 * vel[i, 2] - 3.0 * vel[j, 2]
            ndotw = nx * wx + ny * wy + nz * wz
            f2 = gm[j] * inv_r_dist * ndotw
            t2x += f2 * (vel[i, 0] - vel[j, 0])
            t2y += f2 * (vel[i, 1] - vel[j, 1])
            t2z += f2 * (vel[i, 2] - vel[j, 2])
            # (7/2) Σ μ_j a_j^N / r_ij の和
            f3 = gm[j] * inv_r
            t3x += f3 * a_newton[j, 0]
            t3y += f3 * a_newton[j, 1]
            t3z += f3 * a_newton[j, 2]
        acc[i, 0] = a_newton[i, 0] - t1x / c2 + t2x / c2 \
            + 3.5 / c2 * t3x
        acc[i, 1] = a_newton[i, 1] - t1y / c2 + t2y / c2 \
            + 3.5 / c2 * t3y
        acc[i, 2] = a_newton[i, 2] - t1z / c2 + t2z / c2 \
            + 3.5 / c2 * t3z
    return acc


@njit
def _newton_accelerations(pos, gm, n):
    """cfg.eih=False の経路は生成では使わないが、完全性のため用意。"""
    acc = np.zeros((n, 3))
    for i in range(n):
        for j in range(n):
            if j == i:
                continue
            rx = pos[i, 0] - pos[j, 0]
            ry = pos[i, 1] - pos[j, 1]
            rz = pos[i, 2] - pos[j, 2]
            dist2 = rx * rx + ry * ry + rz * rz
            f = gm[j] / (dist2 * math.sqrt(dist2))
            acc[i, 0] -= f * rx
            acc[i, 1] -= f * ry
            acc[i, 2] -= f * rz
    return acc


# ---------------------------------------------------------------------------
# 潮汐 (本家 _tide_bulge_acceleration / _earth_tide / _moon_tide の移植)
# ---------------------------------------------------------------------------

@njit
def _tide_bulge(rfx, rfy, rfz, drx, dry, drz, gm_raiser, ae, k2):
    r = math.sqrt(rfx * rfx + rfy * rfy + rfz * rfz)
    d = math.sqrt(drx * drx + dry * dry + drz * drz)
    rhx, rhy, rhz = rfx / r, rfy / r, rfz / r
    dhx, dhy, dhz = drx / d, dry / d, drz / d
    cosg = rhx * dhx + rhy * dhy + rhz * dhz
    p2 = 1.5 * cosg * cosg - 0.5
    coef = k2 * gm_raiser * ae ** 5 / (d ** 3)
    r4 = r ** 4
    out = np.empty(3)
    out[0] = coef * (-3.0 * p2 * rhx / r4
                     + 3.0 * cosg * (dhx - cosg * rhx) / r4)
    out[1] = coef * (-3.0 * p2 * rhy / r4
                     + 3.0 * cosg * (dhy - cosg * rhy) / r4)
    out[2] = coef * (-3.0 * p2 * rhz / r4
                     + 3.0 * cosg * (dhz - cosg * rhz) / r4)
    return out


@njit
def _accelerations2_jit(pos, vel, gm, jd_tdb, n,
                        sun_i, earth_i, moon_i,
                        eih_on, earth_deg, moon_deg, tides_on,
                        earth_c, earth_s, earth_rate, moon_c, moon_s,
                        earth_j2_rate_on, tau_e_days, tau_m_days,
                        earth_ae, moon_ae, earth_k2, moon_k2,
                        earth_spin, moon_w_rate, c2,
                        fw_gamma, fw_phi, fw_psi, epsa_c, das2r, epoch,
                        e_terms0, e_terms1, alpha_sin, delta_cos, w_sin):
    if eih_on:
        acc = _eih_accelerations(pos, vel, gm, n, c2)
    else:
        acc = _newton_accelerations(pos, gm, n)

    e, m, s = earth_i, moon_i, sun_i
    need_earth_mat = earth_deg >= 2 or tides_on
    need_moon_mat = moon_deg >= 2 or tides_on
    if need_earth_mat:
        m_e = _earth_rotation_matrix(jd_tdb, fw_gamma, fw_phi, fw_psi,
                                     epsa_c, das2r, epoch)
    else:
        m_e = np.zeros((3, 3))
    if need_moon_mat:
        m_m = _moon_rotation_matrix(jd_tdb, e_terms0, e_terms1,
                                    alpha_sin, delta_cos, w_sin, epoch)
    else:
        m_m = np.zeros((3, 3))

    # 地球の重力場 → 月・太陽、反作用は地球へ
    if earth_deg >= 2:
        ec = earth_c.copy()
        if earth_j2_rate_on:
            years = (jd_tdb - epoch) / 365.25
            for k in range(_NCOEF):
                if earth_rate[k] != 0.0:
                    ec[k] = earth_c[k] + earth_rate[k] * years
        for target in (m, s):
            rin = np.empty(3)
            for i in range(3):
                rin[i] = pos[target, i] - pos[e, i]
            r_bf = _mat3_vec(m_e, rin)
            a_bf = _harmonic_acceleration(r_bf[0], r_bf[1], r_bf[2],
                                          gm[e], earth_ae, ec, earth_s,
                                          earth_deg)
            a_in = _mat3t_vec(m_e, a_bf)
            ratio = gm[target] / gm[e]
            for i in range(3):
                acc[target, i] += a_in[i]
                acc[e, i] -= ratio * a_in[i]

    # 月の重力場 → 地球、反作用は月へ
    if moon_deg >= 2:
        rin = np.empty(3)
        for i in range(3):
            rin[i] = pos[e, i] - pos[m, i]
        r_pa = _mat3_vec(m_m, rin)
        a_pa = _harmonic_acceleration(r_pa[0], r_pa[1], r_pa[2],
                                      gm[m], moon_ae, moon_c, moon_s,
                                      moon_deg)
        a_in = _mat3t_vec(m_m, a_pa)
        ratio = gm[e] / gm[m]
        for i in range(3):
            acc[e, i] += a_in[i]
            acc[m, i] -= ratio * a_in[i]

    # 潮汐
    if tides_on:
        # 地球潮汐 (起潮: 月・太陽; 被作用: 月・太陽)
        spin_e = np.empty(3)
        spin_e[0] = 0.0
        spin_e[1] = 0.0
        spin_e[2] = earth_spin
        for raiser in (m, s):
            din = np.empty(3)
            vin = np.empty(3)
            for i in range(3):
                din[i] = pos[raiser, i] - pos[e, i]
                vin[i] = vel[raiser, i] - vel[e, i]
            d_bf = _mat3_vec(m_e, din)
            v_in_bf = _mat3_vec(m_e, vin)
            cr = _cross(spin_e, d_bf)
            d_ret = np.empty(3)
            for i in range(3):
                d_ret[i] = d_bf[i] - (v_in_bf[i] - cr[i]) * tau_e_days
            for field_body in (m, s):
                rin = np.empty(3)
                for i in range(3):
                    rin[i] = pos[field_body, i] - pos[e, i]
                r_bf = _mat3_vec(m_e, rin)
                a_bf = _tide_bulge(r_bf[0], r_bf[1], r_bf[2],
                                   d_ret[0], d_ret[1], d_ret[2],
                                   gm[raiser], earth_ae, earth_k2)
                a_in = _mat3t_vec(m_e, a_bf)
                ratio = gm[field_body] / gm[e]
                for i in range(3):
                    acc[field_body, i] += a_in[i]
                    acc[e, i] -= ratio * a_in[i]
        # 月潮汐 (起潮: 地球)
        din = np.empty(3)
        vin = np.empty(3)
        for i in range(3):
            din[i] = pos[e, i] - pos[m, i]
            vin[i] = vel[e, i] - vel[m, i]
        d_pa = _mat3_vec(m_m, din)
        if tau_m_days != 0.0:
            spin_m = np.empty(3)
            spin_m[0] = 0.0
            spin_m[1] = 0.0
            spin_m[2] = moon_w_rate
            v_pa0 = _mat3_vec(m_m, vin)
            cr = _cross(spin_m, d_pa)
            d_ret = np.empty(3)
            for i in range(3):
                d_ret[i] = d_pa[i] - (v_pa0[i] - cr[i]) * tau_m_days
        else:
            d_ret = d_pa
        a_pa = _tide_bulge(d_pa[0], d_pa[1], d_pa[2],
                           d_ret[0], d_ret[1], d_ret[2],
                           gm[e], moon_ae, moon_k2)
        a_in = _mat3t_vec(m_m, a_pa)
        ratio = gm[e] / gm[m]
        for i in range(3):
            acc[e, i] += a_in[i]
            acc[m, i] -= ratio * a_in[i]
    return acc


@njit
def _rhs_b_jit(t, yb, gm, n, fe, fm,
               sun_i, earth_i, moon_i,
               eih_on, earth_deg, moon_deg, tides_on,
               earth_c, earth_s, earth_rate, moon_c, moon_s,
               earth_j2_rate_on, tau_e_days, tau_m_days,
               earth_ae, moon_ae, earth_k2, moon_k2,
               earth_spin, moon_w_rate, c2,
               fw_gamma, fw_phi, fw_psi, epsa_c, das2r, epoch,
               e_terms0, e_terms1, alpha_sin, delta_cos, w_sin):
    pos = np.empty((n, 3))
    vel = np.empty((n, 3))
    for i in range(n):
        for a in range(3):
            pos[i, a] = yb[3 * i + a]
            vel[i, a] = yb[3 * n + 3 * i + a]
    r = np.empty(3)
    u = np.empty(3)
    for a in range(3):
        r[a] = pos[moon_i, a]
        u[a] = vel[moon_i, a]
    bary = np.empty(3)
    baryv = np.empty(3)
    for a in range(3):
        bary[a] = pos[earth_i, a]
        baryv[a] = vel[earth_i, a]
    for a in range(3):
        pos[earth_i, a] = bary[a] - fm * r[a]
        pos[moon_i, a] = bary[a] + fe * r[a]
        vel[earth_i, a] = baryv[a] - fm * u[a]
        vel[moon_i, a] = baryv[a] + fe * u[a]
    acc = _accelerations2_jit(pos, vel, gm, epoch + t, n,
                              sun_i, earth_i, moon_i,
                              eih_on, earth_deg, moon_deg, tides_on,
                              earth_c, earth_s, earth_rate, moon_c, moon_s,
                              earth_j2_rate_on, tau_e_days, tau_m_days,
                              earth_ae, moon_ae, earth_k2, moon_k2,
                              earth_spin, moon_w_rate, c2,
                              fw_gamma, fw_phi, fw_psi, epsa_c, das2r,
                              epoch, e_terms0, e_terms1, alpha_sin,
                              delta_cos, w_sin)
    dy = np.empty(6 * n)
    # dy の位置微分は b 状態の速度そのもの (本家 rhs_b: dy[:3n] = vel_b)
    for k in range(3 * n):
        dy[k] = yb[3 * n + k]
    acc_b_e = np.empty(3)
    acc_b_m = np.empty(3)
    gm_e = gm[earth_i]
    gm_m = gm[moon_i]
    gtot = gm_e + gm_m
    for a in range(3):
        acc_b_e[a] = (gm_e * acc[earth_i, a]
                      + gm_m * acc[moon_i, a]) / gtot
        acc_b_m[a] = acc[moon_i, a] - acc[earth_i, a]
    for i in range(n):
        for a in range(3):
            dy[3 * n + 3 * i + a] = acc[i, a]
    for a in range(3):
        dy[3 * n + 3 * earth_i + a] = acc_b_e[a]
        dy[3 * n + 3 * moon_i + a] = acc_b_m[a]
    return dy


# ---------------------------------------------------------------------------
# ビルダ (Python 側): ModelConfig と gm から JIT 版 rhs_b を作る
# ---------------------------------------------------------------------------

def build_rhs_b_jit(gm, cfg, earth_coeffs=None, moon_coeffs=None):
    """dynamics2.ModelConfig 互換の設定から Numba 版 rhs_b を返す。

    対応する本家経路: exp1_relative.make_rhs_b(gm) が内部で使う
    dynamics2.accelerations2(pos, vel, gm, jd, cfg)。
    cfg.eih=False の場合は簡約 1PN でなくニュートンになる点に注意
    (生成系では eih=True のみ使用。本モジュールの検証範囲もそれ)。
    """
    gm = np.ascontiguousarray(gm, dtype=np.float64)
    n = len(gm)
    e_i, m_i, s_i = cfg.earth_index, cfg.moon_index, cfg.sun_index
    fe = gm[e_i] / (gm[e_i] + gm[m_i])
    fm = gm[m_i] / (gm[e_i] + gm[m_i])

    earth_c, earth_s = _coef_arrays(
        d2.EARTH_COEFFS_UNNORM if earth_coeffs is None
        else earth_coeffs, cfg.earth_zonal_only)
    moon_c, moon_s = _coef_arrays(
        d2.MOON_COEFFS_UNNORM if moon_coeffs is None
        else moon_coeffs, cfg.moon_zonal_only)
    earth_rate = np.zeros(_NCOEF)
    for k, (nn, mm) in enumerate(_NM):
        earth_rate[k] = d2.EARTH_COEFF_RATES_UNNORM_PER_YEAR.get(
            (nn, mm), 0.0)

    args = (
        gm, n, fe, fm, s_i, e_i, m_i,
        bool(cfg.eih), int(cfg.earth_field_degree),
        int(cfg.moon_field_degree), bool(cfg.tides),
        earth_c, earth_s, earth_rate, moon_c, moon_s,
        bool(cfg.earth_j2_rate), cfg.tau_e_seconds / 86400.0,
        cfg.tau_m_seconds / 86400.0,
        d2.EARTH_AE_KM / AU_KM, d2.MOON_AE_KM / AU_KM,
        d2.EARTH_K2, d2.MOON_K2,
        d2.EARTH_SPIN_RAD_PER_DAY, d2.MOON_W_RATE_RAD_PER_DAY,
        C_AU_DAY ** 2,
        np.array(d2._FW_GAMMA), np.array(d2._FW_PHI),
        np.array(d2._FW_PSI), np.array(d2._EPSA), d2._DAS2R,
        EPOCH_JD_TDB,
        np.array([t[0] for t in d2._MOON_E_TERMS]),
        np.array([t[1] for t in d2._MOON_E_TERMS]),
        np.array(d2._MOON_ALPHA_SIN), np.array(d2._MOON_DELTA_COS),
        np.array(d2._MOON_W_SIN),
    )

    def rhs_b_jit(t, yb):
        return _rhs_b_jit(t, np.ascontiguousarray(yb, dtype=np.float64),
                          *args)

    return rhs_b_jit


def build_accelerations2_jit(gm, cfg, earth_coeffs=None,
                             moon_coeffs=None):
    """検証用: accelerations2 の JIT 版 (pos, vel, jd) -> acc を返す。"""
    gm = np.ascontiguousarray(gm, dtype=np.float64)
    n = len(gm)
    e_i, m_i, s_i = cfg.earth_index, cfg.moon_index, cfg.sun_index
    earth_c, earth_s = _coef_arrays(
        d2.EARTH_COEFFS_UNNORM if earth_coeffs is None
        else earth_coeffs, cfg.earth_zonal_only)
    moon_c, moon_s = _coef_arrays(
        d2.MOON_COEFFS_UNNORM if moon_coeffs is None
        else moon_coeffs, cfg.moon_zonal_only)
    earth_rate = np.zeros(_NCOEF)
    for k, (nn, mm) in enumerate(_NM):
        earth_rate[k] = d2.EARTH_COEFF_RATES_UNNORM_PER_YEAR.get(
            (nn, mm), 0.0)
    args = (s_i, e_i, m_i,
            bool(cfg.eih), int(cfg.earth_field_degree),
            int(cfg.moon_field_degree), bool(cfg.tides),
            earth_c, earth_s, earth_rate, moon_c, moon_s,
            bool(cfg.earth_j2_rate), cfg.tau_e_seconds / 86400.0,
            cfg.tau_m_seconds / 86400.0,
            d2.EARTH_AE_KM / AU_KM, d2.MOON_AE_KM / AU_KM,
            d2.EARTH_K2, d2.MOON_K2,
            d2.EARTH_SPIN_RAD_PER_DAY, d2.MOON_W_RATE_RAD_PER_DAY,
            C_AU_DAY ** 2,
            np.array(d2._FW_GAMMA), np.array(d2._FW_PHI),
            np.array(d2._FW_PSI), np.array(d2._EPSA), d2._DAS2R,
            EPOCH_JD_TDB,
            np.array([t[0] for t in d2._MOON_E_TERMS]),
            np.array([t[1] for t in d2._MOON_E_TERMS]),
            np.array(d2._MOON_ALPHA_SIN), np.array(d2._MOON_DELTA_COS),
            np.array(d2._MOON_W_SIN))

    def acc_jit(pos, vel, jd_tdb):
        return _accelerations2_jit(
            np.ascontiguousarray(pos, dtype=np.float64),
            np.ascontiguousarray(vel, dtype=np.float64),
            gm, jd_tdb, n, *args)

    return acc_jit
