"""τ_E 較正: 月の平均黄経の潮汐加速度 ṅ を自前積分から測る。

手順:
- 最終構成 (EIH + 地球場 次数4 + 月場 次数4 + 潮汐) で 2000〜2100 年
  を τ_E = 0 と τ_E = τ_test の 2 本積分する。
- 各積分の月の地心黄経 (展開済み) に 2 次式を当てはめ、2 次係数
  の差から潮汐寄与 ṅ_tidal(τ) を得る (他項は差で相殺される)。
- ṅ は τ にほぼ比例するため、ṅ_tidal = −25.82 "/cy²
  (Williams, Turyshev & Boggs 2014) となる τ* を線形に解く。
- τ* で再積分し、ṅ_tidal(τ*) の実測と、DE440 自身の 2 次
  フィット (参考) を記録する。

出力: tau_calibration.json
"""
import json
import time
from pathlib import Path

import numpy as np

import moon_common as mc
from meijutsu_engine.astronomy.ephemeris.dynamics2 import (
    NDOT_ANCHOR_ARCSEC_PER_CY2, ModelConfig)

LAB = Path(__file__).resolve().parent
DAYS = 36525.0
TAU_TEST = 200.0  # 秒 (走査点。公表範囲ではなく較正用の任意の正値)


def fit_ndot(jd, lon_deg):
    """黄経の 2 次フィットから ṅ (秒角/cy²) を返す。"""
    t_cy = (jd - mc.EPOCH) / 36525.0
    unwrapped = np.unwrap(np.radians(lon_deg))
    coef = np.polyfit(t_cy, unwrapped, 2)
    return 2.0 * coef[0] * 206264.80624709636  # rad/cy^2 -> arcsec/cy^2


def run_ndot(eph, gm, y0, tau):
    cfg = ModelConfig(tau_e_seconds=tau)
    offsets = np.arange(0.0, DAYS + 1.0, 1.0)
    jd = mc.EPOCH + offsets
    # 積分器の位相誤差を潮汐信号 (~13 秒角/世紀) 以下に抑えるため
    # rtol=1e-13 で積分する (収束試験 diag_convergence 参照)。
    sol = mc.integrate_v2(y0, gm, cfg, 0.0, DAYS, offsets,
                          rtol=1e-13, atol=1e-14)
    pos = mc.sol_positions(sol)
    my_lon, _ = mc.ecliptic_lonlat(pos[:, mc.MOON_I] - pos[:, mc.EARTH_I])
    return fit_ndot(jd, my_lon), sol


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    out = {"anchor_arcsec_per_cy2": NDOT_ANCHOR_ARCSEC_PER_CY2,
           "window": "2000-2100", "tau_test_seconds": TAU_TEST}

    t0 = time.time()
    ndot_0, _ = run_ndot(eph, gm, y0, 0.0)
    print(f"tau=0: ndot_total = {ndot_0:.4f} ({time.time() - t0:.0f}s)",
          flush=True)
    t0 = time.time()
    ndot_t, _ = run_ndot(eph, gm, y0, TAU_TEST)
    print(f"tau={TAU_TEST}: ndot_total = {ndot_t:.4f} "
          f"({time.time() - t0:.0f}s)", flush=True)
    ndot_tidal_test = ndot_t - ndot_0
    tau_star = TAU_TEST * NDOT_ANCHOR_ARCSEC_PER_CY2 / ndot_tidal_test
    out.update({"ndot_tau0": ndot_0, "ndot_tau_test": ndot_t,
                "ndot_tidal_at_tau_test": ndot_tidal_test,
                "tau_star_seconds": tau_star})
    print(f"ndot_tidal({TAU_TEST}s) = {ndot_tidal_test:.4f} -> "
          f"tau* = {tau_star:.2f} s", flush=True)

    t0 = time.time()
    ndot_star, _ = run_ndot(eph, gm, y0, tau_star)
    out["ndot_tau_star"] = ndot_star
    out["ndot_tidal_at_tau_star"] = ndot_star - ndot_0
    print(f"tau*: ndot_total = {ndot_star:.4f}, "
          f"ndot_tidal = {ndot_star - ndot_0:.4f} "
          f"({time.time() - t0:.0f}s)", flush=True)

    # 参考: DE440 自身の黄経への同じフィット
    offsets = np.arange(0.0, DAYS + 1.0, 1.0)
    jd = mc.EPOCH + offsets
    ref = mc.ref_earth_moon(eph, jd)
    ref_lon, _ = mc.ecliptic_lonlat(ref[:, mc.MOON_I] - ref[:, mc.EARTH_I])
    out["ndot_de440_fit_reference"] = fit_ndot(jd, ref_lon)
    print(f"DE440 fit (reference): {out['ndot_de440_fit_reference']:.4f}",
          flush=True)

    (LAB / "tau_calibration.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print("wrote tau_calibration.json", flush=True)


if __name__ == "__main__":
    main()
