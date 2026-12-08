"""フェーズ4 生成前の固定状態照合。

v5 の系 (ast30: n=87 / ast64: n=121) について、生成に使う右辺
(planet_physics.make_rhs_b = rhs_jit の JIT 加速度 + 太陽 J2 + LT、
地球‐月相対座標) が、独立経路 (dynamics2.accelerations2 の純
Python 実装 + planet_physics の numpy J2/LT を SSB 座標で組み、
相対座標へ手変換したもの) と機械精度で一致することを確認する。

planet_verify.py (フェーズ2) が n=81 までで確立した照合を、
新しい天体数と系の組立て (小惑星追加段) に対して再実施するもの。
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

import final_run  # noqa: E402
import planet_physics as pp  # noqa: E402
import v5_system  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH)

CFG = final_run.CFG
E_I, M_I = CFG.earth_index, CFG.moon_index


def ref_rhs_b(y0, gm):
    """SSB 座標の独立経路で dy/dt を計算し相対座標へ変換する。"""
    n = len(gm)
    pos = y0[:3 * n].reshape(n, 3)
    vel = y0[3 * n:].reshape(n, 3)
    acc = dynamics2.accelerations2(pos, vel, gm, EPOCH, CFG)
    acc = acc + pp.sun_j2_acc(pos, gm) + pp.sun_lt_acc(pos, vel, gm)
    gm_e, gm_m = gm[E_I], gm[M_I]
    gtot = gm_e + gm_m
    dy = np.empty_like(y0)
    # b 座標の速度: 重心速度と相対速度
    vel_b = vel.copy()
    vel_b[E_I] = (gm_e * vel[E_I] + gm_m * vel[M_I]) / gtot
    vel_b[M_I] = vel[M_I] - vel[E_I]
    dy[:3 * n] = vel_b.ravel()
    acc_b = acc.copy()
    acc_b[E_I] = (gm_e * acc[E_I] + gm_m * acc[M_I]) / gtot
    acc_b[M_I] = acc[M_I] - acc[E_I]
    dy[3 * n:] = acc_b.ravel()
    return dy


def main():
    results = {}
    for variant in v5_system.VARIANTS:
        y0, gm, _names = v5_system.build_system(variant)
        n = len(gm)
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
        results[variant] = rec
        print(f"{variant}: n={n} max_abs={rec['max_abs_diff']:.3e} "
              f"rel={rec['global_rel']:.3e}", flush=True)
        assert rec["global_rel"] < 1e-12, rec
    (HERE / "v5_verify_accel_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    print("PASS: JIT+J2+LT rhs_b matches independent reference "
          "for both variants")


if __name__ == "__main__":
    main()
