"""診断: 積分設定の収束試験 (S1 構成、2000〜2100 年)。

設定を変えた 3 本 (rtol=1e-13+max_step / rtol=1e-14) を走らせ、
既存の A (1e-12)・B (1e-13) と相互分離と DE440 比較を出す。
"""
import sys
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402
from calibrate_tau import fit_ndot  # noqa: E402


def run(name, y0, gm, cfg, offsets, jd, ref, ref_lon, **kw):
    sol = solve_ivp(dynamics2.rhs2, (0.0, offsets[-1]), y0,
                    method="DOP853", t_eval=offsets, args=(gm, cfg), **kw)
    assert sol.success, sol.message
    pos = mc.sol_positions(sol)
    lon, _ = mc.ecliptic_lonlat(pos[:, mc.MOON_I] - pos[:, mc.EARTH_I])
    dlon, _, _ = mc.moon_dlon_arcsec(pos, ref)
    print(f"{name}: vs DE440 max={np.abs(dlon).max():9.2f} "
          f"ndot={fit_ndot(jd, lon):9.2f} nfev={sol.nfev}", flush=True)
    return lon


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    cfg = ModelConfig(earth_field_degree=0, moon_field_degree=0,
                      tides=False)
    offsets = np.arange(0.0, 36525.0, 5.0)
    jd = mc.EPOCH + offsets
    ref = mc.ref_earth_moon(eph, jd)
    ref_lon, _ = mc.ecliptic_lonlat(ref[:, mc.MOON_I]
                                    - ref[:, mc.EARTH_I])
    lon_a = run("A rtol=1e-12", y0, gm, cfg, offsets, jd, ref, ref_lon,
                rtol=1e-12, atol=1e-13)
    lon_b = run("B rtol=1e-13", y0, gm, cfg, offsets, jd, ref, ref_lon,
                rtol=1e-13, atol=1e-14)
    lon_c = run("C rtol=1e-13 max_step=2d", y0, gm, cfg, offsets, jd,
                ref, ref_lon, rtol=1e-13, atol=1e-14, max_step=2.0)
    lon_d = run("D rtol=1e-14", y0, gm, cfg, offsets, jd, ref, ref_lon,
                rtol=1e-14, atol=1e-15)
    for nm, x, y in (("A-B", lon_a, lon_b), ("B-C", lon_b, lon_c),
                     ("B-D", lon_b, lon_d), ("C-D", lon_c, lon_d)):
        sep = np.abs(mc.wrap_deg(x - y)) * 3600.0
        print(f"sep {nm}: at 50yr={sep[int(50*365.25/5)]:.3f} "
              f"at 100yr={sep[-1]:.3f} max={sep.max():.3f}", flush=True)


if __name__ == "__main__":
    main()
