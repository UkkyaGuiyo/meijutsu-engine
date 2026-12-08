"""実験1: 現行版 (SSB 座標) vs 地球‐月相対座標版の比較。

力モデル・初期条件・許容誤差を固定 (最終構成: dynamics2, 35 天体,
τ_E=641.6s, rtol=1e-13/atol=1e-14) し、窓は元期対称 ±31 年
(1969〜2062)、6 時間間隔で DE440 と比較する。

(a) 現行版: 状態は全天体の SSB 位置・速度 (rhs2 をそのまま使用)。
(b) 相対座標版: 地球と月の代わりに「地球‐月重心の SSB 状態」と
    「相対状態 r = x_M - x_E, u = v_M - v_E」を積分変数にする。
    力の評価は (b) 内部で元の配置に復元して accelerations2 を
    呼ぶため、力モデルは (a) と完全同一。違うのは積分変数と
    誤差制御が掛かる対象だけ。

出力: 符号付き Δλ(t) (a)/(b)、(a)-(b) の差、奇・偶成分への分解。
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
DIAG = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)

CFG = final_run.CFG
RTOL, ATOL = 1e-13, 1e-14
T = 31.0 * 365.25            # ±31 年
OFFSETS = np.arange(0.0, T + 1e-9, 0.25)
E_I, M_I = 3, 4              # earth, moon のインデックス (35 天体配置)


def run_a(y0, gm, sign):
    t_eval = sign * OFFSETS
    sol = solve_ivp(dynamics2.rhs2, (0.0, sign * T), y0, method="DOP853",
                    rtol=RTOL, atol=ATOL, t_eval=t_eval, args=(gm, CFG))
    assert sol.success, sol.message
    return sol.y[:3 * len(gm)].T.reshape(-1, len(gm), 3), sol.nfev


def make_rhs_b(gm):
    gm_e, gm_m = gm[E_I], gm[M_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    n = len(gm)

    def rhs_b(t, yb):
        pos_b = yb[:3 * n].reshape(n, 3)
        vel_b = yb[3 * n:].reshape(n, 3)
        pos = pos_b.copy()
        vel = vel_b.copy()
        r = pos_b[M_I]
        u = vel_b[M_I]
        pos[E_I] = pos_b[E_I] - fm * r
        pos[M_I] = pos_b[E_I] + fe * r
        vel[E_I] = vel_b[E_I] - fm * u
        vel[M_I] = vel_b[E_I] + fe * u
        acc = dynamics2.accelerations2(pos, vel, gm, EPOCH + t, CFG)
        dy = np.empty_like(yb)
        dy[:3 * n] = vel_b.ravel()
        acc_b = acc.copy()
        acc_b[E_I] = (gm_e * acc[E_I] + gm_m * acc[M_I]) / gtot
        acc_b[M_I] = acc[M_I] - acc[E_I]
        dy[3 * n:] = acc_b.ravel()
        return dy

    return rhs_b


def to_b_state(y0, gm):
    n = len(gm)
    gm_e, gm_m = gm[E_I], gm[M_I]
    gtot = gm_e + gm_m
    yb = y0.copy()
    pos = y0[:3 * n].reshape(n, 3)
    vel = y0[3 * n:].reshape(n, 3)
    pos_b = pos.copy()
    vel_b = vel.copy()
    pos_b[E_I] = (gm_e * pos[E_I] + gm_m * pos[M_I]) / gtot
    pos_b[M_I] = pos[M_I] - pos[E_I]
    vel_b[E_I] = (gm_e * vel[E_I] + gm_m * vel[M_I]) / gtot
    vel_b[M_I] = vel[M_I] - vel[E_I]
    yb[:3 * n] = pos_b.ravel()
    yb[3 * n:] = vel_b.ravel()
    return yb


def from_b_state(yb, gm):
    n = len(gm)
    gm_e, gm_m = gm[E_I], gm[M_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    pos_b = yb[:3 * n].T.reshape(-1, n, 3)
    pos = pos_b.copy()
    r = pos_b[:, M_I]
    pos[:, E_I] = pos_b[:, E_I] - fm * r
    pos[:, M_I] = pos_b[:, E_I] + fe * r
    return pos


def run_b(y0, gm, sign):
    yb0 = to_b_state(y0, gm)
    rhs_b = make_rhs_b(gm)
    sol = solve_ivp(rhs_b, (0.0, sign * T), yb0, method="DOP853",
                    rtol=RTOL, atol=ATOL, t_eval=sign * OFFSETS)
    assert sol.success, sol.message
    return from_b_state(sol.y, gm), sol.nfev


def dlon_series(eph, pos, sign):
    jd = EPOCH + sign * OFFSETS
    ref = mc.ref_earth_moon(eph, jd)
    # ref は 11 天体形だが moon_dlon は index 3/4 のみ使う
    ref35 = np.zeros_like(pos)
    ref35[:, E_I] = ref[:, mc.EARTH_I]
    ref35[:, M_I] = ref[:, mc.MOON_I]
    dlon, _dlat, dpos = mc.moon_dlon_arcsec(pos, ref35)
    return dlon, dpos


def summarize(tag, dlon):
    a = np.abs(dlon)
    return {"tag": tag, "max": float(a.max()), "mean": float(a.mean()),
            "rms": float(np.sqrt((dlon ** 2).mean())),
            "end": float(dlon[-1])}


def odd_even(d_plus, d_minus):
    """d_plus[k]=d(+t_k), d_minus[k]=d(-t_k) (k>=1) から奇・偶成分。"""
    odd = 0.5 * (d_plus[1:] - d_minus[1:])
    even = 0.5 * (d_plus[1:] + d_minus[1:])
    t_yr = OFFSETS[1:] / 365.25
    # 月次平均で周期項を落としてから線形・二次フィット
    bins = np.arange(0.0, T + 30.44, 30.4375)
    idx = np.digitize(t_yr * 365.25, bins)
    tb, ob, eb = [], [], []
    for b in range(1, len(bins)):
        sel = idx == b
        if sel.sum() > 10:
            tb.append(t_yr[sel].mean())
            ob.append(odd[sel].mean())
            eb.append(even[sel].mean())
    tb, ob, eb = map(np.array, (tb, ob, eb))
    alpha = float(np.polyfit(tb, ob, 1)[0]) if len(tb) > 2 else None
    beta = float(np.polyfit(tb, eb, 2)[0]) if len(tb) > 2 else None
    return {"max_abs_odd": float(np.abs(odd).max()),
            "max_abs_even": float(np.abs(even).max()),
            "odd_end": float(odd[-1]), "even_end": float(even[-1]),
            "odd_linear_fit_arcsec_per_yr": alpha,
            "even_quad_fit_arcsec_per_yr2": beta}


def main():
    y0, gm, eph = final_run.load_y0()
    results = {}
    series = {}
    for variant, runner in (("a_ssb", run_a), ("b_rel", run_b)):
        for sign, name in ((1, "fwd"), (-1, "bwd")):
            t0 = time.time()
            pos, nfev = runner(y0, gm, sign)
            dlon, dpos = dlon_series(eph, pos, sign)
            key = f"{variant}_{name}"
            series[key] = dlon
            results[key] = {**summarize(key, dlon),
                            "max_dpos_km": float(dpos.max()),
                            "nfev": int(nfev),
                            "seconds": round(time.time() - t0, 1)}
            print(f"{key}: max|dlon|={results[key]['max']:.3f} "
                  f"rms={results[key]['rms']:.3f} nfev={nfev} "
                  f"({results[key]['seconds']}s)", flush=True)
        # (a)-(b) 差は方向ごとに後でまとめる
    for name in ("fwd", "bwd"):
        diff = series[f"a_ssb_{name}"] - series[f"b_rel_{name}"]
        results[f"diff_ab_{name}"] = {
            "max_abs_arcsec": float(np.abs(diff).max()),
            "rms_arcsec": float(np.sqrt((diff ** 2).mean())),
            "end_arcsec": float(diff[-1])}
    for variant in ("a_ssb", "b_rel"):
        results[f"oddeven_{variant}"] = odd_even(
            series[f"{variant}_fwd"], series[f"{variant}_bwd"])
    np.savez(DIAG / "exp1_series.npz", offsets=OFFSETS, **series)
    (DIAG / "exp1_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
