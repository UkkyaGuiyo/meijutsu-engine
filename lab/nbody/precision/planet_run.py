"""フェーズ2 (惑星側) の積分ランナー。1 バリアント × 1 方向を実行する。

使い方:
  python planet_run.py <variant> <fwd|bwd> [--span-days D] [--step-days S]

条件A (DOP853, rtol=3e-14/atol=1e-15)、地球‐月相対座標定式化、
JIT 右辺 + 拡張項 (planet_physics)。出力は主天体 11 天体の SSB 位置
系列 (2 日間隔) と実行メタ JSON。
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import planet_physics as pp  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH, RANGE_END_JD_TDB as END,
    RANGE_START_JD_TDB as START)

N_MAIN = 11


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant")
    ap.add_argument("direction", choices=["fwd", "bwd"])
    ap.add_argument("--span-days", type=float, default=None)
    ap.add_argument("--step-days", type=float, default=2.0)
    ap.add_argument("--tag", default=None)
    args = ap.parse_args()

    spec = pp.VARIANTS[args.variant]
    y0, gm, _names = pp.build_system(spec["system"])
    yb0 = pp.to_b_state(y0, gm)
    rhs = pp.make_rhs_b(gm, spec["j2"], spec["lt"])
    sign = 1.0 if args.direction == "fwd" else -1.0
    span = args.span_days
    if span is None:
        span = (END - EPOCH) if sign > 0 else (EPOCH - START)
    offsets = np.arange(0.0, span + 1e-9, args.step_days)
    t_eval = sign * offsets
    t0 = time.time()
    sol = solve_ivp(rhs, (0.0, sign * span), yb0, method="DOP853",
                    rtol=pp.RTOL_A, atol=pp.ATOL_A, t_eval=t_eval)
    wall = time.time() - t0
    assert sol.success, sol.message
    pos = pp.from_b_series(sol.y, gm)[:, :N_MAIN]
    jd = EPOCH + t_eval
    tag = args.tag or f"{args.variant}_{args.direction}"
    np.savez_compressed(HERE / f"planet_series_{tag}.npz",
                        jd=jd, pos=pos)
    meta = {"variant": args.variant, "direction": args.direction,
            "system": spec["system"], "j2": spec["j2"], "lt": spec["lt"],
            "n_bodies": int(len(gm)), "span_days": float(span),
            "step_days": args.step_days, "nfev": int(sol.nfev),
            "n_epochs": int(len(jd)), "wall_s": round(wall, 1),
            "rtol": pp.RTOL_A, "atol": pp.ATOL_A}
    (HERE / f"planet_result_{tag}.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1))
    print(json.dumps(meta, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
