"""診断: 連続積分 vs ブロック積分 (最終構成、2000〜2052 年)。

validate_moon_600y.py のブロック方式と、check_planets_regression.py
の連続方式で月の最大誤差が食い違う原因の切り分け。
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402

TAU = 641.6
DAYS = 19000.0


def main():
    cfg = ModelConfig(tau_e_seconds=TAU)
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    offsets = np.arange(0.0, DAYS + 1.0, 1.0)
    jd = mc.EPOCH + offsets
    ref = mc.ref_earth_moon(eph, jd)

    sol = mc.integrate_v2(y0, gm, cfg, 0.0, DAYS, offsets,
                          rtol=1e-13, atol=1e-14)
    dlon, _, _ = mc.moon_dlon_arcsec(mc.sol_positions(sol), ref)
    print(f"continuous: max|dlon| = {np.abs(dlon).max():.3f}", flush=True)

    # ブロック方式 (validate_moon_600y と同じ 1461 日ブロック)
    y = y0.copy()
    worst = 0.0
    done = 0.0
    while done < DAYS:
        u1 = min(done + 1461.0, DAYS)
        off = np.arange(0.0, (u1 - done) + 1e-9, 0.25)
        sol = mc.integrate_v2(y, gm, cfg, done, u1, done + off,
                              rtol=1e-13, atol=1e-14)
        jd_b = mc.EPOCH + sol.t
        ref_b = mc.ref_earth_moon(eph, jd_b)
        dlon_b, _, _ = mc.moon_dlon_arcsec(mc.sol_positions(sol), ref_b)
        worst = max(worst, float(np.abs(dlon_b).max()))
        y = sol.y[:, -1].copy()
        done = u1
        print(f"  block to {done:.0f}: worst so far {worst:.3f}",
              flush=True)
    print(f"blocked: max|dlon| = {worst:.3f}", flush=True)


if __name__ == "__main__":
    main()
