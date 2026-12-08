"""実験6: 周波数依存潮汐モデルの較正スケール s の決定。

calibrate_tau.py と同じ手順: 2000〜2100 年を scale=0 と
scale=1 で積分し、月の地心黄経の 2 次フィット差から潮汐寄与
ṅ_tidal(1) を測り、ṅ_tidal = −25.82 "/cy² (Williams, Turyshev
& Boggs 2014、LLR 公表アンカー) となる s* を線形に解く。
s* で再積分して実測を確認する。DE440 への直接フィットでは
ない (アンカーは LLR 公表値のみ)。

scale=0 は弾性モデルであり、tau_calibration.json の
ndot_tau0 = −170.618 "/cy² を再現するはず (経路の検証)。

出力: exp6_calibration.json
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
sys.path.insert(0, str(DIAG))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
import exp6_freq_tides as ft  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import (  # noqa: E402
    NDOT_ANCHOR_ARCSEC_PER_CY2)

DAYS = 36525.0


def fit_ndot(jd, lon_deg):
    t_cy = (jd - mc.EPOCH) / 36525.0
    unwrapped = np.unwrap(np.radians(lon_deg))
    coef = np.polyfit(t_cy, unwrapped, 2)
    return 2.0 * coef[0] * 206264.80624709636


def run_ndot(gm, y0, scale):
    offsets = np.arange(0.0, DAYS + 1.0, 1.0)
    jd = mc.EPOCH + offsets
    sol = solve_ivp(ft.rhs_freq, (0.0, DAYS), y0, method="DOP853",
                    rtol=1e-13, atol=1e-14, t_eval=offsets,
                    args=(gm, scale))
    assert sol.success, sol.message
    pos = mc.sol_positions(sol)
    my_lon, _ = mc.ecliptic_lonlat(pos[:, mc.MOON_I]
                                   - pos[:, mc.EARTH_I])
    return fit_ndot(jd, my_lon), int(sol.nfev)


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    out = {"anchor_arcsec_per_cy2": NDOT_ANCHOR_ARCSEC_PER_CY2,
           "window": "2000-2100",
           "method": "same as calibrate_tau.py (difference of "
                     "quadratic fits), rhs = exp6_freq_tides"}

    t0 = time.time()
    ndot_0, nfev0 = run_ndot(gm, y0, 0.0)
    out["ndot_scale0"] = ndot_0
    print(f"scale=0: ndot_total = {ndot_0:.4f} "
          f"(tau_calibration.json reference: -170.6182) "
          f"nfev={nfev0} ({time.time() - t0:.0f}s)", flush=True)

    t0 = time.time()
    ndot_1, nfev1 = run_ndot(gm, y0, 1.0)
    ndot_tidal_1 = ndot_1 - ndot_0
    out["ndot_scale1"] = ndot_1
    out["ndot_tidal_at_scale1"] = ndot_tidal_1
    print(f"scale=1: ndot_total = {ndot_1:.4f} "
          f"ndot_tidal = {ndot_tidal_1:.4f} nfev={nfev1} "
          f"({time.time() - t0:.0f}s)", flush=True)

    s_star = NDOT_ANCHOR_ARCSEC_PER_CY2 / ndot_tidal_1
    out["scale_star"] = s_star
    print(f"-> scale* = {s_star:.4f}", flush=True)

    t0 = time.time()
    ndot_s, nfevs = run_ndot(gm, y0, s_star)
    out["ndot_scale_star"] = ndot_s
    out["ndot_tidal_at_scale_star"] = ndot_s - ndot_0
    print(f"scale*: ndot_total = {ndot_s:.4f}, "
          f"ndot_tidal = {ndot_s - ndot_0:.4f} "
          f"(anchor -25.82 +/- 0.13) nfev={nfevs} "
          f"({time.time() - t0:.0f}s)", flush=True)

    (DIAG / "exp6_calibration.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
