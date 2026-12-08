"""変種 C (ast24c) 生成前の固定状態照合。

v5_verify_accel.py と同一の照合を変種 C (n=81: 主天体11 + 小惑星24
+ KBO 個別10 + リング36) に対してのみ実施する。生成に使う右辺
(planet_physics.make_rhs_b = rhs_jit の JIT 加速度 + 太陽 J2 + LT、
地球‐月相対座標) が、独立経路 (dynamics2.accelerations2 の純
Python 実装 + planet_physics の numpy J2/LT、v5_verify_accel の
ref_rhs_b) と機械精度で一致することを確認する。

出力: v5c_verify_accel_results.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
for p in (str(LAB), str(LAB / "final"), str(LAB / "precision"),
          str(LAB / "rhs_jit"), str(ROOT / "src"), str(HERE)):
    sys.path.insert(0, p)

import planet_physics as pp  # noqa: E402
import v5_system  # noqa: E402
from v5_verify_accel import ref_rhs_b  # noqa: E402


def main():
    variant = "ast24c"
    y0, gm, _names = v5_system.build_system(variant)
    n = len(gm)
    assert n == 81, n
    rhs = pp.make_rhs_b(gm, j2_on=True, lt_on=True)
    yb0 = pp.to_b_state(y0, gm)
    t0 = time.time()
    dy_jit = rhs(0.0, yb0)
    t_jit = time.time() - t0
    t0 = time.time()
    dy_ref = ref_rhs_b(y0, gm)
    t_ref = time.time() - t0
    diff = np.abs(dy_jit - dy_ref)
    scale = np.abs(dy_ref).max()
    rec = {"n_bodies": n,
           "max_abs_diff": float(diff.max()),
           "global_rel": float(diff.max() / scale),
           "jit_first_call_s": t_jit, "ref_call_s": t_ref}
    print(f"{variant}: n={n} max_abs={rec['max_abs_diff']:.3e} "
          f"rel={rec['global_rel']:.3e}", flush=True)
    assert rec["global_rel"] < 1e-12, rec
    (HERE / "v5c_verify_accel_results.json").write_text(
        json.dumps({variant: rec}, ensure_ascii=False, indent=1))
    print("PASS: JIT+J2+LT rhs_b matches independent reference "
          "for variant C")


if __name__ == "__main__":
    main()
