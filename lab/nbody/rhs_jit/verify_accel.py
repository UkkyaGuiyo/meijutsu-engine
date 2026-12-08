"""検証 (a): 固定状態での加速度一致 (Python 版 vs Numba 版)。

- dynamics2.accelerations2 と JIT 版を、J2000 初期状態・短い参照
  積分の途中状態・摂動状態で比較する。
- あわせて生成 RHS 全体 (exp1_relative.make_rhs_b vs JIT rhs_b)
  の出力 dy も比較する。
結果は verify_accel_results.json に書く。
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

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
import rhs_jit  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH)

CFG = final_run.CFG


def compare(name, acc_py, acc_jit, results):
    diff = np.abs(acc_py - acc_jit)
    scale = np.abs(acc_py).max()
    per_body = []
    for i in range(acc_py.shape[0]):
        bmax = np.abs(acc_py[i]).max()
        per_body.append(float(diff[i].max() / bmax) if bmax > 0 else 0.0)
    rec = {"state": name,
           "max_abs_diff_au_day2": float(diff.max()),
           "global_rel": float(diff.max() / scale),
           "worst_per_body_rel": float(max(per_body))}
    results.append(rec)
    print(f"{name:24s} max_abs={rec['max_abs_diff_au_day2']:.3e} "
          f"global_rel={rec['global_rel']:.3e} "
          f"worst_body_rel={rec['worst_per_body_rel']:.3e}", flush=True)
    return rec


def main():
    y0, gm, _eph = final_run.load_y0()
    n = len(gm)
    acc_jit = rhs_jit.build_accelerations2_jit(gm, CFG)
    rhs_b_py = e1.make_rhs_b(gm)
    rhs_b_jit = rhs_jit.build_rhs_b_jit(gm, CFG)

    # JIT の初回コンパイル (検証対象外のウォームアップ)
    pos0 = y0[:3 * n].reshape(n, 3)
    vel0 = y0[3 * n:].reshape(n, 3)
    t_c0 = time.time()
    acc_jit(pos0, vel0, EPOCH)
    compile_s = time.time() - t_c0
    print(f"JIT compile (acc): {compile_s:.1f}s", flush=True)

    states = [("j2000_y0", 0.0, y0)]
    # 参照積分 (Python rhs2) の途中状態
    for t_end in (30.0, 365.25, -365.25, 3652.5):
        sol = solve_ivp(dynamics2.rhs2, (0.0, t_end), y0,
                        method="DOP853", rtol=1e-13, atol=1e-14,
                        args=(gm, CFG))
        assert sol.success, sol.message
        states.append((f"ref_t{t_end:+.2f}d", t_end, sol.y[:, -1]))
    # 摂動状態 (軌道外の点でも一致するか)
    rng = np.random.default_rng(20261207)
    for k in range(3):
        yp = y0.copy()
        yp[:3 * n] *= 1.0 + 1e-9 * rng.standard_normal(3 * n)
        yp[3 * n:] *= 1.0 + 1e-9 * rng.standard_normal(3 * n)
        states.append((f"perturbed_{k}", 1234.5, yp))

    results = []
    rhs_results = []
    for name, t, y in states:
        pos = y[:3 * n].reshape(n, 3)
        vel = y[3 * n:].reshape(n, 3)
        jd = EPOCH + t
        acc_py = dynamics2.accelerations2(pos, vel, gm, jd, CFG)
        acc_j = acc_jit(pos, vel, jd)
        compare(name, acc_py, acc_j, results)
        # rhs_b 全体 (dy) の比較
        yb = e1.to_b_state(y, gm)
        dy_py = rhs_b_py(t, yb)
        dy_j = rhs_b_jit(t, yb)
        d = np.abs(dy_py - dy_j)
        vel_part = float(d[:3 * n].max())
        acc_part = float(d[3 * n:].max())
        rhs_results.append({
            "state": name, "dy_max_abs_diff": float(d.max()),
            "dy_velocity_part_max_abs_diff": vel_part,
            "dy_accel_part_max_abs_diff": acc_part,
            "dy_global_rel": float(d.max() / np.abs(dy_py).max())})
        print(f"  rhs_b {name:20s} dy_max_abs={d.max():.3e} "
              f"(vel part {vel_part:.3e}, acc part {acc_part:.3e})",
              flush=True)

    out = {"compile_seconds_acc": compile_s,
           "accelerations2": results,
           "rhs_b": rhs_results,
           "max_global_rel": max(r["global_rel"] for r in results),
           "max_worst_per_body_rel": max(
               r["worst_per_body_rel"] for r in results),
           "max_abs_diff": max(
               r["max_abs_diff_au_day2"] for r in results)}
    (HERE / "verify_accel_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps({k: out[k] for k in
                      ("max_global_rel", "max_worst_per_body_rel",
                       "max_abs_diff")}, indent=1))


if __name__ == "__main__":
    main()
