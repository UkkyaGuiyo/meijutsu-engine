"""段階実験: 2000〜2100 年の窓で物理項ごとの寄与を切り分ける。

注意: 積分許容誤差は rtol=1e-13/atol=1e-14 とする。rtol=1e-12 では
月の位相誤差 (積分器由来) が 100 年で ~1000 秒角に達し、物理項の
切り分けができないことを収束試験 (diag_convergence) で確認した。

構成 (各段は前段に 1 項を追加):
  S0 v1 基準 (ニュートン + 簡約 1PN、点質量)
  S1 EIH のみ (点質量)
  S2 S1 + 地球 J2 のみ (帯状 次数2)
  S3 S1 + 地球重力場 次数4 (全係数)
  S4 S3 + 月の重力場 次数4
  S5 S4 + 潮汐 (τ_E = 0、散逸なし)
  (S6 は較正後に validate_moon_600y.py / calibrate_tau.py で測る)

測定: 1 日間隔、地心黄経差 (MODEL_SPEC §8 の比較条件)。
出力: stage_results.json
"""
import json
import time
from pathlib import Path

import numpy as np

import moon_common as mc
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig

LAB = Path(__file__).resolve().parent
DAYS = 36525.0  # 2000-01-01 12:00 -> 2100-01-01 12:00 (うるう年込み)

STAGES = [
    ("S1_eih_only", ModelConfig(earth_field_degree=0, moon_field_degree=0,
                                tides=False)),
    ("S2_plus_earth_j2", ModelConfig(earth_field_degree=2,
                                     earth_zonal_only=True,
                                     moon_field_degree=0, tides=False)),
    ("S3_plus_earth_deg4", ModelConfig(earth_field_degree=4,
                                       moon_field_degree=0, tides=False)),
    ("S4_plus_moon_deg4", ModelConfig(earth_field_degree=4,
                                      moon_field_degree=4, tides=False)),
    ("S5_plus_tides_tau0", ModelConfig(earth_field_degree=4,
                                       moon_field_degree=4, tides=True,
                                       tau_e_seconds=0.0)),
]


RTOL = 1e-13
ATOL = 1e-14


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    offsets = np.arange(0.0, DAYS + 1.0, 1.0)
    jd = mc.EPOCH + offsets
    ref = mc.ref_earth_moon(eph, jd)

    results = {"window": "2000-2100", "step_days": 1.0,
               "rtol": RTOL, "atol": ATOL, "stages": {}}

    t0 = time.time()
    sol = mc.integrate_v1(y0, gm, 0.0, DAYS, offsets,
                          rtol=RTOL, atol=ATOL)
    dlon, dlat, dpos = mc.moon_dlon_arcsec(mc.sol_positions(sol), ref)
    results["stages"]["S0_v1_baseline"] = {
        "dlon_arcsec": mc.stats_of(dlon),
        "max_abs_dlat_arcsec": float(np.abs(dlat).max()),
        "max_pos_diff_km": float(dpos.max()),
        "seconds": time.time() - t0, "nfev": int(sol.nfev)}
    print(f"S0 v1 baseline: max|dlon| = {np.abs(dlon).max():9.3f} arcsec "
          f"({time.time() - t0:.0f}s)", flush=True)

    for name, cfg in STAGES:
        t0 = time.time()
        sol = mc.integrate_v2(y0, gm, cfg, 0.0, DAYS, offsets,
                              rtol=RTOL, atol=ATOL)
        dlon, dlat, dpos = mc.moon_dlon_arcsec(mc.sol_positions(sol), ref)
        results["stages"][name] = {
            "dlon_arcsec": mc.stats_of(dlon),
            "max_abs_dlat_arcsec": float(np.abs(dlat).max()),
            "max_pos_diff_km": float(dpos.max()),
            "seconds": time.time() - t0, "nfev": int(sol.nfev)}
        print(f"{name}: max|dlon| = {np.abs(dlon).max():9.3f} arcsec "
              f"rms = {results['stages'][name]['dlon_arcsec']['rms']:8.3f} "
              f"({time.time() - t0:.0f}s, nfev={sol.nfev})", flush=True)

    (LAB / "stage_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    print("wrote stage_results.json", flush=True)


if __name__ == "__main__":
    main()
