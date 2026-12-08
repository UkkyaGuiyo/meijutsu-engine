"""M1: 月の次数2の力の項別照合 (DE440 PA 姿勢の構成、製品コード無変更)。

照合項目:
  A. ルジャンドル明示式 vs scipy.special.lpmn (独立実装、CS 位相補正つき)
  B. 係数: gravity.json の Cbar×Nnm 再計算 vs dynamics2.MOON_COEFFS_UNNORM、
     基準半径・GM の照合
  C. PA 姿勢: pxform の規約 (慣性→天体固定) を SPICE 状態変換と突合、
     直交性・行列式、地球方向の PA 経度/緯度、PA vs IAU のなす角
  D. 独立微分: scipy lpmn で独立実装したポテンシャルの FD 勾配 vs
     dynamics2.harmonic_acceleration (J2000 + 複数の月相、次数2 と全次数)
  E. 配線と反作用: accelerations2 の差分 (月場 on/off) で地球・月への
     作用を取り出し、反作用の符号・質量比・運動量恒等式を検証
  F. 重複計上: τ_M=0 の月潮汐が静的場と重なる大きさ (等価 ΔC20/ΔC22 への
     射影)、地球側の zero-tide 規約との整合

実行環境: リポジトリ .venv (spiceypy + scipy + jplephem)。
出力: moon_m1_results.json
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.special import lpmv


def lpmn_all(u, maxdeg):
    """P_n^m(u) と dP_n^m/du を (m, n) 配列で返す (scipy lpmv 使用)。

    lpmv は CS 位相 (-1)^m を含む。微分は標準漸化式
    (1-u^2) dP_n^m/du = -n*u*P_n^m + (n+m)*P_{n-1}^m による。
    """
    P = np.zeros((maxdeg + 1, maxdeg + 1))
    for n in range(maxdeg + 1):
        for m in range(n + 1):
            P[m, n] = lpmv(m, n, u)
    dP = np.zeros_like(P)
    for n in range(maxdeg + 1):
        for m in range(n + 1):
            if n == 0:
                dP[m, n] = 0.0
            else:
                dP[m, n] = (-n * u * P[m, n]
                            + (n + m) * P[m, n - 1]) / (1.0 - u * u)
    return P, dP

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
DIAG = LAB / "moon_diag"
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
import spiceypy as sp  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import (  # noqa: E402
    ModelConfig)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH, GM_KM3_S2)

sp.furnsh(str(DIAG / "kernels" / "moon_de440_250416.tf"))
sp.furnsh(str(DIAG / "kernels" / "moon_pa_de440_200625.bpc"))
sp.furnsh(str(LAB / "ephemeris_cache" / "de440.bsp"))

R = {}


def pa_matrix(jd_tdb):
    et = (jd_tdb - EPOCH) * 86400.0
    return np.array(sp.pxform("J2000", "MOON_PA_DE440", et))


# ---------------------------------------------------------------------------
# A. ルジャンドル関数
# ---------------------------------------------------------------------------
def check_legendre():
    rng = np.random.default_rng(42)
    max_p = max_d = 0.0
    for _ in range(300):
        u = rng.uniform(-0.999, 0.999)
        s = math.sqrt(1.0 - u * u)
        p, dp = d2._legendre_p_and_dpdu(u, s, 4)
        # scipy lpmv は CS 位相 (-1)^m を含む。測地規約へ直して比較。
        pmn, dpmn = lpmn_all(u, 4)
        for n in range(0, 5):
            for m in range(0, n + 1):
                cs = (-1.0) ** m
                max_p = max(max_p, abs(p[(n, m)] - cs * pmn[m, n]))
                max_d = max(max_d, abs(dp[(n, m)] - cs * dpmn[m, n]))
    R["A_legendre_vs_scipy"] = {"max_abs_P": max_p, "max_abs_dP": max_d}


# ---------------------------------------------------------------------------
# B. 係数・基準半径・GM
# ---------------------------------------------------------------------------
def check_coefficients():
    g = json.loads((LAB / "inputs_v2" / "gravity.json").read_text())
    moon = g["moon"]
    diffs = {}
    for entry in moon["coefficients_to_degree_4"]:
        n, m = entry["n"], entry["m"]
        nfac = math.sqrt(math.factorial(n - m) / math.factorial(n + m)
                         * (2 * n + 1) * (2 - (1 if m == 0 else 0)))
        c_rec = nfac * entry["Cbar_normalized"]
        s_rec = nfac * entry["Sbar_normalized"]
        c_mod, s_mod = d2.MOON_COEFFS_UNNORM[(n, m)]
        diffs[f"C{n}{m}"] = abs(c_rec - c_mod)
        diffs[f"S{n}{m}"] = abs(s_rec - s_mod)
        # gravity.json 自身の換算値とも照合
        diffs[f"C{n}{m}_json"] = abs(entry["C_unnormalized"] - c_mod)
    R["B_coefficients"] = {
        "max_abs_diff_recomputed_vs_code": max(
            v for k, v in diffs.items() if not k.endswith("_json")),
        "max_abs_diff_json_vs_code": max(
            v for k, v in diffs.items() if k.endswith("_json")),
        "ae_km_json": moon["ae_km"], "ae_km_code": d2.MOON_AE_KM,
        "gm_moon_json": moon["GM_km3_s2"],
        "gm_moon_model": GM_KM3_S2[301],
        "gm_rel_diff": abs(moon["GM_km3_s2"] - GM_KM3_S2[301])
        / moon["GM_km3_s2"],
        "normalization_as_distributed": g["normalization"]
        ["as_distributed"],
        "deg2_code": {str(k): v for k, v in
                      d2.MOON_COEFFS_UNNORM.items() if k[0] == 2},
    }


# ---------------------------------------------------------------------------
# C. PA 姿勢の規約
# ---------------------------------------------------------------------------
def check_attitude(epochs):
    ortho = det = conv = 0.0
    lon_lat = []
    pa_iau_ang = []
    for jd in epochs:
        et = (jd - EPOCH) * 86400.0
        m_pa = pa_matrix(jd)
        ortho = max(ortho, float(np.abs(m_pa @ m_pa.T - np.eye(3)).max()))
        det = max(det, abs(float(np.linalg.det(m_pa)) - 1.0))
        # SPICE の状態変換 (MOON_PA_DE440 系での地球の状態) との突合
        st_pa, _ = sp.spkezr("EARTH", et, "MOON_PA_DE440", "NONE",
                             "MOON")
        st_j2, _ = sp.spkezr("EARTH", et, "J2000", "NONE", "MOON")
        conv = max(conv, float(np.abs(
            m_pa @ np.array(st_j2[:3]) - np.array(st_pa[:3])).max()))
        r_pa = m_pa @ np.array(st_j2[:3])
        lon = math.degrees(math.atan2(r_pa[1], r_pa[0]))
        lat = math.degrees(math.asin(r_pa[2] / np.linalg.norm(r_pa)))
        lon_lat.append((lon, lat))
        m_iau = d2.moon_rotation_matrix(jd)
        rr = m_pa @ m_iau.T
        c = np.clip((np.trace(rr) - 1.0) / 2.0, -1.0, 1.0)
        pa_iau_ang.append(math.degrees(math.acos(c)) * 3600.0)
    R["C_attitude"] = {
        "max_orthonormality_dev": ortho,
        "max_det_minus_1": det,
        "max_pxform_vs_spkezr_km": conv,
        "earth_lon_in_PA_deg": [round(v[0], 4) for v in lon_lat],
        "earth_lat_in_PA_deg": [round(v[1], 4) for v in lon_lat],
        "pa_vs_iau_angle_arcsec": [round(v, 2) for v in pa_iau_ang],
        "kernels": {
            "fk": "moon_de440_250416.tf (2025-04-16, NAIF; "
                  "MOON_PA_DE440 = frame 31008, PCK class, rel. ICRF/J2000;"
                  " MOON_PA=31000 は同一行列の FIXED alias)",
            "bpc": "moon_pa_de440_200625.bpc (2020-06-25; DE440 の月姿勢"
                   "そのもの)",
        },
    }


# ---------------------------------------------------------------------------
# D. 独立微分との突合
# ---------------------------------------------------------------------------
def potential_independent(r_bf, gm, ae, coeffs, max_degree):
    """scipy lpmn (CS 位相を測地規約へ補正) による独立ポテンシャル。"""
    x, y, z = (float(v) for v in r_bf)
    r = math.sqrt(x * x + y * y + z * z)
    u = z / r
    lam = math.atan2(y, x)
    pmn, _ = lpmn_all(u, max_degree)
    total = 0.0
    for n in range(2, max_degree + 1):
        rn = (ae / r) ** n
        for m in range(0, n + 1):
            c, sv = coeffs.get((n, m), (0.0, 0.0))
            if c == 0.0 and sv == 0.0:
                continue
            pnm = (-1.0) ** m * pmn[m, n]
            total += rn * pnm * (c * math.cos(m * lam)
                                  + sv * math.sin(m * lam))
    return gm / r * total


def fd_gradient(r_bf, gm, ae, coeffs, max_degree):
    r = float(np.linalg.norm(r_bf))
    grad = np.zeros(3)
    for i in range(3):
        vals = []
        for hrel in (1e-6, 5e-7):
            h = r * hrel
            rp = np.array(r_bf, dtype=float)
            rm = np.array(r_bf, dtype=float)
            rp[i] += h
            rm[i] -= h
            vals.append((potential_independent(rp, gm, ae, coeffs,
                                               max_degree)
                         - potential_independent(rm, gm, ae, coeffs,
                                                 max_degree))
                        / (2.0 * h))
        grad[i] = 2.0 * vals[1] - vals[0]  # Richardson
    return grad


def check_acceleration(epochs, eph):
    gm = mc.load_gm()
    gm_m = gm[mc.MOON_I]
    ae = d2.MOON_AE_KM / AU_KM
    full = dict(d2.MOON_COEFFS_UNNORM)
    deg2 = {k: v for k, v in full.items() if k[0] == 2}
    res = {}
    for label, coeffs, deg in (("degree2", deg2, 2), ("degree4", full, 4)):
        worst_rel = 0.0
        worst_abs = 0.0
        pot_rel = 0.0
        for jd in epochs:
            ref = mc.ref_earth_moon(eph, np.array([jd]))
            r_in = ref[0, mc.EARTH_I] - ref[0, mc.MOON_I]
            m_pa = pa_matrix(jd)
            r_pa = m_pa @ r_in
            a_code = d2.harmonic_acceleration(r_pa, gm_m, ae, coeffs, deg)
            a_ind = fd_gradient(r_pa, gm_m, ae, coeffs, deg)
            scale = np.linalg.norm(a_ind)
            worst_abs = max(worst_abs,
                            float(np.abs(a_code - a_ind).max()))
            worst_rel = max(worst_rel,
                            float(np.abs(a_code - a_ind).max()) / scale)
            u_code = d2.harmonic_potential(r_pa, gm_m, ae, coeffs, deg)
            u_ind = potential_independent(r_pa, gm_m, ae, coeffs, deg)
            pot_rel = max(pot_rel, abs(u_code - u_ind) / abs(u_ind))
        res[label] = {"max_abs_diff_AU_day2": worst_abs,
                      "max_rel_diff": worst_rel,
                      "max_potential_rel_diff": pot_rel}
    R["D_acceleration_crosscheck"] = res


# ---------------------------------------------------------------------------
# E. 配線と反作用 (PA 構成、次数2)
# ---------------------------------------------------------------------------
def check_wiring(eph):
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    n = len(gm)
    pos = y0[:3 * n].reshape(n, 3)
    vel = y0[3 * n:].reshape(n, 3)
    orig = d2.moon_rotation_matrix
    d2.moon_rotation_matrix = pa_matrix
    try:
        base = ModelConfig(tau_e_seconds=641.6, moon_field_degree=0)
        withf = ModelConfig(tau_e_seconds=641.6, moon_field_degree=2,
                            moon_zonal_only=False)
        a0 = d2.accelerations2(pos, vel, gm, EPOCH, base)
        a1 = d2.accelerations2(pos, vel, gm, EPOCH, withf)
    finally:
        d2.moon_rotation_matrix = orig
    e, m = mc.EARTH_I, mc.MOON_I
    da_e = a1[e] - a0[e]
    da_m = a1[m] - a0[m]
    # 直接計算との一致
    ae = d2.MOON_AE_KM / AU_KM
    deg2 = {k: v for k, v in d2.MOON_COEFFS_UNNORM.items() if k[0] == 2}
    r_pa = pa_matrix(EPOCH) @ (pos[e] - pos[m])
    a_direct = pa_matrix(EPOCH).T @ d2.harmonic_acceleration(
        r_pa, gm[m], ae, deg2, 2)
    R["E_wiring_reaction"] = {
        "earth_delta_matches_direct_maxabs": float(
            np.abs(da_e - a_direct).max()),
        "reaction_ratio_vs_expected": float(
            np.linalg.norm(da_m) / np.linalg.norm(da_e)
            / (gm[e] / gm[m])),
        "reaction_sign_dot": float(
            (da_m @ da_e) / (np.linalg.norm(da_m)
                             * np.linalg.norm(da_e))),
        "momentum_residual": float(np.abs(
            gm[e] * da_e + gm[m] * da_m).max()),
        "da_earth_AU_day2": da_e.tolist(),
        "da_moon_AU_day2": da_m.tolist(),
    }


# ---------------------------------------------------------------------------
# F. 重複計上: 月潮汐 (τ=0) の静的等価成分
# ---------------------------------------------------------------------------
def check_double_count(eph):
    gm = mc.load_gm()
    gm_e, gm_m = gm[mc.EARTH_I], gm[mc.MOON_I]
    ae = d2.MOON_AE_KM / AU_KM
    k2 = d2.MOON_K2
    # 1 か月分の地球方向 (PA 系) をサンプルし、等価係数の時間平均を取る
    offs = np.arange(0.0, 27.55455, 0.25)
    jd = EPOCH + offs
    ref = mc.ref_earth_moon(eph, jd)
    c20_eq, c22_eq, s22_eq = [], [], []
    kvals = []
    for i in range(len(jd)):
        r_in = ref[i, mc.EARTH_I] - ref[i, mc.MOON_I]
        d = np.linalg.norm(r_in)
        r_pa = pa_matrix(jd[i]) @ r_in
        sinphi = r_pa[2] / d
        lam = math.atan2(r_pa[1], r_pa[0])
        K = k2 * (gm_e / gm_m) * (ae / d) ** 3
        kvals.append(K)
        # 加法定理 (非正規化): P2(cosγ) = Σ_m w_m P2m(sinφ)P2m(sinφ_E)
        #   cos m(λ-λ_E),  w = (2-δ) (2-m)!/(2+m)! → w0=1, w1=1/3, w2=1/12
        p20_e = 0.5 * (3 * sinphi ** 2 - 1)
        p22_e = 3.0 * (1 - sinphi ** 2)
        c20_eq.append(K * p20_e)
        c22_eq.append(K * (1.0 / 12.0) * p22_e * math.cos(2 * lam))
        s22_eq.append(K * (1.0 / 12.0) * p22_e * math.sin(2 * lam))
    c20_eq, c22_eq, s22_eq = map(np.array, (c20_eq, c22_eq, s22_eq))
    st = d2.MOON_COEFFS_UNNORM
    R["F_double_count"] = {
        "K_mean": float(np.mean(kvals)),
        "equiv_static_mean": {
            "dC20": float(c20_eq.mean()), "dC22": float(c22_eq.mean()),
            "dS22": float(s22_eq.mean())},
        "static": {"C20": st[(2, 0)][0], "C22": st[(2, 2)][0],
                   "S22": st[(2, 2)][1]},
        "ratio_to_static": {
            "C20": float(abs(c20_eq.mean() / st[(2, 0)][0])),
            "C22": float(abs(c22_eq.mean() / st[(2, 2)][0]))},
        "equiv_time_varying_rms": {
            "C20": float(np.sqrt(((c20_eq - c20_eq.mean()) ** 2).mean())),
            "C22": float(np.sqrt(((c22_eq - c22_eq.mean()) ** 2).mean()))},
        "note_earth_side": "地球の静的 C20 は IERS zero-tide 値 (dynamics2 "
                           "コメント明記)。地球潮汐項は永久潮汐分を含む全応答を"
                           "足すため zero-tide 規約と整合し二重計上なし。",
    }


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    epochs = [EPOCH + d for d in
              (0.0, 3.44, 6.89, 10.33, 13.78, 17.22, 20.67, 24.11,
               27.55, 100.0, 1000.0, 10000.0)]
    check_legendre()
    print("A done", flush=True)
    check_coefficients()
    print("B done", flush=True)
    check_attitude(epochs)
    print("C done", flush=True)
    check_acceleration(epochs, eph)
    print("D done", flush=True)
    check_wiring(eph)
    print("E done", flush=True)
    check_double_count(eph)
    print("F done", flush=True)
    (HERE / "moon_m1_results.json").write_text(
        json.dumps(R, ensure_ascii=False, indent=1))
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
