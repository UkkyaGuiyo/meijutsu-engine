"""M3 拡張 JIT 右辺の検証 (積分ランの前に実施)。

(a) コンパイル済み _legendre の次数 5・6 を、漸化式から Fraction で
    生成した参照値 (moon_m3_gen_legendre の A 多項式) と照合。
(b) 次数 4/4 (現行構成) の全加速度を、本家 rhs_jit の
    build_accelerations2_jit と固定状態で照合 (複製の正確さ)。
(c) 次数 5・6 の調和加速度を、scipy lpmv で独立に構成した
    ポテンシャルの Richardson 外挿差分勾配と照合 (M1 と同じ方法)。
    地球場 (全項)・月場 (帯状のみ・全項) の両方。
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.special import lpmv

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(LAB / "rhs_jit"))
sys.path.insert(0, str(ROOT / "src"))

import final_run  # noqa: E402
import moon_m3_jit as m3  # noqa: E402
from moon_m3_coeffs_lib import EARTH_COEFFS_EXT, MOON_COEFFS_EXT  # noqa: E402
from moon_m3_gen_legendre import A as LEG_A  # noqa: E402
from moon_m3_gen_legendre import pderiv  # noqa: E402
from rhs_jit import build_accelerations2_jit as orig_acc  # noqa: E402

from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import AU_KM  # noqa: E402

results = {}


def peval(p, u):
    return sum(float(c) * u ** i for i, c in enumerate(p))


def ref_p_dp(n, m, u, s):
    a = LEG_A[(n, m)]
    ap = pderiv(a)
    p = peval(a, u) * s ** m
    if m == 0:
        dp = peval(ap, u)
    elif m == 1:
        dp = s * peval(ap, u) - (u / s) * peval(a, u) if s > 0 else 0.0
    else:
        b = [0.0] * 8
        # B = (1-u^2) A' - m u A  (float 係数で再構成)
        apf = [float(c) for c in ap]
        af = [float(c) for c in a]
        bb = {}
        for i, c in enumerate(apf):
            bb[i] = bb.get(i, 0.0) + c
            bb[i + 2] = bb.get(i + 2, 0.0) - c
        for i, c in enumerate(af):
            bb[i + 1] = bb.get(i + 1, 0.0) - m * c
        dp = sum(c * u ** i for i, c in bb.items()) * s ** (m - 2)
    return p, dp


# --- (a) _legendre 次数 5・6 ---
rng = np.random.default_rng(777)
worst = 0.0
for _ in range(3000):
    u = rng.uniform(-0.999, 0.999)
    s = np.sqrt(1.0 - u * u)
    p = np.empty(28)
    dp = np.empty(28)
    m3._legendre(u, s, p, dp)
    for n in (5, 6):
        for m in range(0, n + 1):
            k = n * (n + 1) // 2 + m
            rp, rd = ref_p_dp(n, m, u, s)
            scale = max(1.0, abs(rp), abs(rd))
            worst = max(worst, abs(p[k] - rp) / scale,
                        abs(dp[k] - rd) / scale)
results["legendre_deg56_vs_fraction_ref_max_rel"] = float(worst)

# --- (b) 全加速度: M3 JIT (次数4) vs 本家 rhs_jit ---
y0, gm, _eph = final_run.load_y0()
n = len(gm)
pos0 = y0[:3 * n].reshape(n, 3).copy()
vel0 = y0[3 * n:].reshape(n, 3).copy()
cfg4 = ModelConfig(tau_e_seconds=641.6, tau_m_seconds=0.0,
                   moon_zonal_only=True, moon_field_degree=4, tides=True)
acc_orig = orig_acc(gm, cfg4)
acc_m3 = m3.build_accelerations2_jit(gm, cfg4)
jd = 2451545.0
a1 = acc_orig(pos0, vel0, jd)
a2 = acc_m3(pos0, vel0, jd)
rel = np.abs(a2 - a1) / np.maximum(np.abs(a1), 1e-30)
results["accel_deg4_m3jit_vs_orig_max_rel"] = float(rel.max())

# --- (c) 調和加速度 (次数 5・6) vs 独立ポテンシャル勾配 ---
def potential(r_bf, gm_, ae, coeffs, max_degree):
    x, y, z = r_bf
    r = np.sqrt(x * x + y * y + z * z)
    u = z / r
    lam = np.arctan2(y, x)
    total = 0.0
    for nn in range(2, max_degree + 1):
        rn = (ae / r) ** nn
        for mm in range(0, nn + 1):
            c, sv = coeffs.get((nn, mm), (0.0, 0.0))
            if c == 0.0 and sv == 0.0:
                continue
            sign = -1.0 if mm % 2 else 1.0
            pnm = sign * lpmv(mm, nn, u)
            total += rn * pnm * (c * np.cos(mm * lam)
                                  + sv * np.sin(mm * lam))
    return gm_ / r * total


def fd_gradient(r_bf, gm_, ae, coeffs, max_degree):
    grad = np.zeros(3)
    for i in range(3):
        def f(h):
            rp = np.array(r_bf, dtype=float)
            rm = np.array(r_bf, dtype=float)
            rp[i] += h
            rm[i] -= h
            return (potential(rp, gm_, ae, coeffs, max_degree)
                    - potential(rm, gm_, ae, coeffs, max_degree)) / (2 * h)
        h0 = 1e-6 * np.linalg.norm(r_bf)
        d1, d2 = f(h0), f(h0 / 2.0)
        grad[i] = d2 + (d2 - d1) / 3.0
    return grad


def check_field(name, gm_body, ae_km, coeffs, zonal_only, degree,
                r_over_ae, trials=6):
    ae = ae_km / AU_KM
    cc, ss = m3._coef_arrays(coeffs, zonal_only)
    if zonal_only:
        coeffs = {k: (v[0], 0.0) if k[1] == 0 else (0.0, 0.0)
                  for k, v in coeffs.items()}
    worst = 0.0
    for t in range(trials):
        rng2 = np.random.default_rng(1000 + t)
        v = rng2.normal(size=3)
        v /= np.linalg.norm(v)
        r_bf = v * (r_over_ae * ae)
        a_jit = m3._harmonic_acceleration(r_bf[0], r_bf[1], r_bf[2],
                                          gm_body, ae, cc, ss, degree)
        a_ref = fd_gradient(r_bf, gm_body, ae, coeffs, degree)
        scale = np.abs(a_ref).max()
        worst = max(worst, float(np.abs(a_jit - a_ref).max() / scale))
    results[name] = worst


gm_e = float(gm[3])
gm_m = float(gm[4])
# 地球場 → 月の位置 (r ≈ 60.3 ae)、全項、次数 5 と 6
check_field("harm_earth_full_deg5_vs_fd_max_rel", gm_e, d2.EARTH_AE_KM,
            EARTH_COEFFS_EXT, False, 5, 60.3)
check_field("harm_earth_full_deg6_vs_fd_max_rel", gm_e, d2.EARTH_AE_KM,
            EARTH_COEFFS_EXT, False, 6, 60.3)
# 月場 → 地球の位置 (r ≈ 221 ae)、帯状のみ (製品構成) と全項、次数 6
check_field("harm_moon_zonal_deg6_vs_fd_max_rel", gm_m, d2.MOON_AE_KM,
            MOON_COEFFS_EXT, True, 6, 221.0)
check_field("harm_moon_full_deg6_vs_fd_max_rel", gm_m, d2.MOON_AE_KM,
            MOON_COEFFS_EXT, False, 6, 221.0)

print(json.dumps(results, indent=1))
(HERE / "moon_m3_verify_results.json").write_text(
    json.dumps(results, indent=1))
