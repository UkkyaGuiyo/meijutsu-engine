"""検証 (b): 条件A (rtol=3e-14/atol=1e-15) で月 ±2 年を両 RHS で
積分し、解同士の地心黄経差を比較する。

DOP853 ステッパを直接駆動し (v3_run と同じ作法)、6 時間間隔で
密出力から SSB 位置を復元して月の地心黄経を比べる。
結果は verify_integration_results.json に書く。
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate._ivp.rk import DOP853 as Dop853

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[0]
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(LAB / "moon_diag"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

import final_run  # noqa: E402
import exp1_relative as e1  # noqa: E402
import moon_common as mc  # noqa: E402
import rhs_jit  # noqa: E402

CFG = final_run.CFG
RTOL_A, ATOL_A = 3e-14, 1e-15
SPAN = 2.0 * 365.25
E_I, M_I = final_run.EARTH_I, final_run.MOON_I


def b_to_ssb(yb, gm):
    n = len(gm)
    gm_e, gm_m = gm[E_I], gm[M_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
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
    y = np.empty_like(yb)
    y[:3 * n] = pos.ravel()
    y[3 * n:] = vel.ravel()
    return y


def integrate(rhs_b, yb0, forward):
    """|t| を 0→SPAN まで進め、0.25 日間隔の SSB 位置を返す。"""
    sign = 1.0 if forward else -1.0
    if forward:
        fun = rhs_b
    else:
        def fun(t, y):
            return -rhs_b(-t, y)
    stepper = Dop853(fun, 0.0, yb0, SPAN, rtol=RTOL_A, atol=ATOL_A)
    offsets = np.arange(0.0, SPAN + 1e-9, 0.25)
    pos_out = []
    idx = 0
    steps = 0
    while stepper.status == "running":
        stepper.step()
        steps += 1
        interp = stepper.dense_output()
        while idx < len(offsets) and offsets[idx] <= stepper.t + 1e-12:
            yb_s = interp(offsets[idx])
            y_s = b_to_ssb(yb_s, _GM)
            pos_out.append(y_s[:3 * len(_GM)].reshape(len(_GM), 3).copy())
            idx += 1
    return np.array(pos_out), steps, stepper.nfev


_GM = None


def main():
    global _GM
    y0, gm, _eph = final_run.load_y0()
    _GM = gm
    yb0 = e1.to_b_state(y0, gm)
    rhs_py = e1.make_rhs_b(gm)
    rhs_j = rhs_jit.build_rhs_b_jit(gm, CFG)
    rhs_j(0.0, yb0)  # コンパイル (時間計測の外)

    results = {}
    for forward, tag in ((True, "fwd"), (False, "bwd")):
        t0 = time.time()
        pos_py, steps_py, nfev_py = integrate(rhs_py, yb0, forward)
        t_py = time.time() - t0
        t0 = time.time()
        pos_j, steps_j, nfev_j = integrate(rhs_j, yb0, forward)
        t_j = time.time() - t0
        dlon, _dlat, dpos = mc.moon_dlon_arcsec(pos_j, pos_py)
        rec = {"steps_py": steps_py, "steps_jit": steps_j,
               "nfev_py": int(nfev_py), "nfev_jit": int(nfev_j),
               "seconds_py": t_py, "seconds_jit": t_j,
               "max_abs_dlon_arcsec": float(np.abs(dlon).max()),
               "rms_dlon_arcsec": float(np.sqrt((dlon ** 2).mean())),
               "end_dlon_arcsec": float(dlon[-1]),
               "max_pos_diff_km": float(dpos.max())}
        results[tag] = rec
        print(f"{tag}: steps py={steps_py} jit={steps_j} "
              f"max|dlon|={rec['max_abs_dlon_arcsec']:.6f} arcsec "
              f"rms={rec['rms_dlon_arcsec']:.6f} "
              f"max_dpos={rec['max_pos_diff_km']:.4f} km "
              f"({t_py:.1f}s vs {t_j:.1f}s)", flush=True)
    (HERE / "verify_integration_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
