"""ベンチマーク: 条件A (rtol=3e-14/atol=1e-15) での steps/s と
RHS 評価単価を Python 版 / Numba 版で実測する。

- DOP853 ステッパ直接駆動で順方向 20 年 (Modal 計測と同じ物差し:
  11,331 steps / 168.3 s = 67.3 steps/s が Modal の Python 実測)。
- あわせて RHS 1 回評価の µs を測る。
結果は benchmark_results.json に書く。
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
import rhs_jit  # noqa: E402

CFG = final_run.CFG
RTOL_A, ATOL_A = 3e-14, 1e-15
SPAN = 20.0 * 365.25
FWD400_STEPS = 226594  # 実験5 実測 (条件A・順方向 400 年)


def bench_eval(rhs, yb, reps=300):
    rhs(0.0, yb)
    t0 = time.perf_counter()
    for _ in range(reps):
        rhs(0.0, yb)
    return (time.perf_counter() - t0) / reps


def bench_steps(rhs, yb0):
    stepper = Dop853(rhs, 0.0, yb0, SPAN, rtol=RTOL_A, atol=ATOL_A)
    steps = 0
    t0 = time.perf_counter()
    while stepper.status == "running":
        stepper.step()
        steps += 1
    dt = time.perf_counter() - t0
    return steps, int(stepper.nfev), dt, steps / dt


def main():
    y0, gm, _eph = final_run.load_y0()
    yb0 = e1.to_b_state(y0, gm)
    rhs_py = e1.make_rhs_b(gm)

    t_c0 = time.time()
    rhs_j = rhs_jit.build_rhs_b_jit(gm, CFG)
    rhs_j(0.0, yb0)
    compile_s = time.time() - t_c0
    print(f"JIT compile (rhs_b): {compile_s:.1f}s", flush=True)

    ev_py = bench_eval(rhs_py, yb0)
    ev_j = bench_eval(rhs_j, yb0)
    print(f"RHS eval: py {ev_py * 1e6:.1f} us/call, "
          f"jit {ev_j * 1e6:.1f} us/call, ratio {ev_py / ev_j:.2f}x",
          flush=True)

    out = {"compile_seconds_rhs_b": compile_s,
           "eval_us_py": ev_py * 1e6, "eval_us_jit": ev_j * 1e6,
           "eval_ratio": ev_py / ev_j}
    for tag, rhs in (("py", rhs_py), ("jit", rhs_j)):
        steps, nfev, dt, sps = bench_steps(rhs, yb0)
        out[f"steps_{tag}"] = steps
        out[f"nfev_{tag}"] = nfev
        out[f"seconds_{tag}"] = dt
        out[f"steps_per_sec_{tag}"] = sps
        out[f"fwd400_hours_{tag}"] = FWD400_STEPS / sps / 3600.0
        print(f"{tag}: {steps} steps, nfev={nfev}, {dt:.1f}s, "
              f"{sps:.2f} steps/s, fwd400y est "
              f"{FWD400_STEPS / sps / 3600.0:.2f} h", flush=True)
    out["speedup_steps"] = (out["steps_per_sec_jit"]
                            / out["steps_per_sec_py"])
    (HERE / "benchmark_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
