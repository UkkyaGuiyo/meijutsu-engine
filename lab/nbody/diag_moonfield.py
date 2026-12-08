"""診断: 月の重力場の入れ方 (帯状のみ / 次数2全項 / W オフセット走査)。

土台は S3 (EIH + 地球場 次数4)。窓は 2000〜2050 年、rtol=1e-13。
W オフセットは月固定系の経度方向の定数回転で、GRGM900C の主軸系と
IAU 平均回転系のずれの切り分けに使う (診断専用)。
"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402

DAYS = 18263.0
RTOL, ATOL = 1e-13, 1e-14


def run(name, eph, gm, y0, ref, offsets, cfg):
    t0 = time.time()
    sol = mc.integrate_v2(y0, gm, cfg, 0.0, DAYS, offsets,
                          rtol=RTOL, atol=ATOL)
    dlon, _, _ = mc.moon_dlon_arcsec(mc.sol_positions(sol), ref)
    print(f"{name}: max|dlon| = {np.abs(dlon).max():9.3f} arcsec "
          f"rms = {np.sqrt((dlon**2).mean()):8.3f} ({time.time()-t0:.0f}s)",
          flush=True)
    return float(np.abs(dlon).max())


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    offsets = np.arange(0.0, DAYS + 1.0, 1.0)
    jd = mc.EPOCH + offsets
    ref = mc.ref_earth_moon(eph, jd)

    base = dict(earth_field_degree=4, tides=False)
    run("S3 base (no moon field)", eph, gm, y0, ref, offsets,
        ModelConfig(moon_field_degree=0, **base))

    # 月場・帯状のみは ModelConfig に無いため係数を差し替える
    full = dict(d2.MOON_COEFFS_UNNORM)
    zonal = {k: v for k, v in full.items() if k[1] == 0}
    orig = d2.MOON_COEFFS_UNNORM
    try:
        d2.MOON_COEFFS_UNNORM = zonal
        run("Moon zonal only (deg<=4)", eph, gm, y0, ref, offsets,
            ModelConfig(moon_field_degree=4, **base))
        d2.MOON_COEFFS_UNNORM = {k: v for k, v in full.items()
                                 if k[0] == 2}
        run("Moon deg2 full", eph, gm, y0, ref, offsets,
            ModelConfig(moon_field_degree=2, **base))
    finally:
        d2.MOON_COEFFS_UNNORM = orig

    # W オフセット走査 (次数4 全項、経度回転のみ)
    orig_mat = d2.moon_rotation_matrix

    def make_mat(dw_deg):
        dw = np.radians(dw_deg)
        rot = np.array([[np.cos(dw), -np.sin(dw), 0.0],
                        [np.sin(dw), np.cos(dw), 0.0],
                        [0.0, 0.0, 1.0]])
        return lambda jd: rot @ orig_mat(jd)
    try:
        for dw in (-1.0, -0.5, -0.25, 0.25, 0.5, 1.0):
            d2.moon_rotation_matrix = make_mat(dw)
            run(f"Moon deg4 W offset {dw:+.2f} deg", eph, gm, y0, ref,
                offsets, ModelConfig(moon_field_degree=4, **base))
    finally:
        d2.moon_rotation_matrix = orig_mat


if __name__ == "__main__":
    main()
