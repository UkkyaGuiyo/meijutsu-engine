"""惑星回帰確認: v2 (EIH 化) で惑星が壊れていないことの確認。

2000〜2050 年・10 日間隔で全天体の地心黄経差を DE440 と比較する。
v1 の水準は最大 0.058 秒角以下 (監査 #21 の実測)。
出力: planets_regression.json
"""
import json
import time
from pathlib import Path

import numpy as np

import moon_common as mc
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig

LAB = Path(__file__).resolve().parent
DAYS = 18263.0


def main():
    tau = 0.0
    import sys
    if len(sys.argv) > 1:
        tau = float(sys.argv[1])
    cfg = ModelConfig(tau_e_seconds=tau)
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    offsets = np.arange(0.0, DAYS + 1.0, 10.0)
    jd = mc.EPOCH + offsets

    t0 = time.time()
    sol = mc.integrate_v2(y0, gm, cfg, 0.0, DAYS, offsets,
                          rtol=1e-13, atol=1e-14)
    my_pos = mc.sol_positions(sol)
    ref = np.zeros_like(my_pos)
    for key in mc.KEYS:
        ref[:, mc.KEYS.index(key)] = mc.de440_ssb(eph, key, jd)

    results = {"window": "2000-2050", "step_days": 10.0,
               "tau_e_seconds": tau, "seconds": time.time() - t0,
               "bodies": {}}
    for i, key in enumerate(mc.KEYS):
        if key == "earth":
            dpos = np.linalg.norm(my_pos[:, i] - ref[:, i], axis=1) \
                * mc.AU_KM
            results["bodies"]["earth"] = {
                "max_pos_diff_km_ssb": float(dpos.max())}
            continue
        my_rel = my_pos[:, i] - my_pos[:, mc.EARTH_I]
        ref_rel = ref[:, i] - ref[:, mc.EARTH_I]
        my_lon, _ = mc.ecliptic_lonlat(my_rel)
        ref_lon, _ = mc.ecliptic_lonlat(ref_rel)
        dlon = np.abs(mc.wrap_deg(my_lon - ref_lon)) * 3600.0
        results["bodies"][key] = {
            "max_abs_dlon_arcsec": float(dlon.max()),
            "rms_dlon_arcsec": float(np.sqrt((dlon ** 2).mean()))}
        print(f"  {key:18s} max|dlon| = {dlon.max():8.4f} arcsec",
              flush=True)
    (LAB / "planets_regression.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    print("wrote planets_regression.json", flush=True)


if __name__ == "__main__":
    main()
