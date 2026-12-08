"""実験2: 強制姿勢 (DE440 主慣性軸) + 月重力場の経度依存項の切り分け。

11 天体・最終構成 (dynamics2, τ_E=641.6s, 地球場 次数4, 潮汐 on) で
2000→2062 年を積分し、月の姿勢と重力場の内容だけを変える:

  A0: IAU 運動学姿勢 + 帯状項のみ        (= 現行最終構成, 対照)
  A : DE440 PA 姿勢   + 帯状項のみ        (姿勢だけの効果)
  B : DE440 PA 姿勢   + 帯状項 + C22
  C : DE440 PA 姿勢   + 経度依存項フル (次数4まで全項)

姿勢は NAIF moon_pa_de440_200625.bpc + moon_de440_250416.tf を
spiceypy の pxform('J2000','MOON_PA_DE440', et) で取得し、
dynamics2.moon_rotation_matrix を差し替える (製品コードは無変更)。
GRGM900C 係数は主慣性軸系の値なので、PA 姿勢との組合せが本来の姿。
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
DIAG = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH)

DAYS = 22645.0                 # 2000-01-01.5 -> 2062-01-01.5 (62 年)
OFFSETS = np.arange(0.0, DAYS + 1e-9, 0.25)
RTOL, ATOL = 1e-13, 1e-14

import spiceypy as sp  # noqa: E402

sp.furnsh(str(DIAG / "kernels" / "moon_de440_250416.tf"))
sp.furnsh(str(DIAG / "kernels" / "moon_pa_de440_200625.bpc"))


def pa_matrix(jd_tdb):
    et = (jd_tdb - EPOCH) * 86400.0
    return np.array(sp.pxform("J2000", "MOON_PA_DE440", et))


def attitude_diff_stats():
    """PA 姿勢と IAU 姿勢のなす角 (サンプル時刻, 秒角)。"""
    angs = []
    for off in OFFSETS[::40]:
        r = pa_matrix(EPOCH + off) @ d2.moon_rotation_matrix(EPOCH + off).T
        c = np.clip((np.trace(r) - 1.0) / 2.0, -1.0, 1.0)
        angs.append(np.degrees(np.arccos(c)) * 3600.0)
    angs = np.array(angs)
    return {"max_arcsec": float(angs.max()), "mean_arcsec": float(angs.mean())}


def run(tag, eph, gm, y0, ref, cfg):
    t0 = time.time()
    sol = mc.integrate_v2(y0, gm, cfg, 0.0, DAYS, OFFSETS,
                          rtol=RTOL, atol=ATOL)
    dlon, _dlat, dpos = mc.moon_dlon_arcsec(mc.sol_positions(sol), ref)
    a = np.abs(dlon)
    out = {"tag": tag, "max": float(a.max()), "mean": float(a.mean()),
           "rms": float(np.sqrt((dlon ** 2).mean())),
           "end": float(dlon[-1]),
           "max_first10y": float(a[OFFSETS <= 3652.5].max()),
           "max_dpos_km": float(dpos.max()),
           "nfev": int(sol.nfev), "seconds": round(time.time() - t0, 1)}
    print(f"{tag}: max|dlon|={out['max']:.3f} rms={out['rms']:.3f} "
          f"end={out['end']:.3f} nfev={sol.nfev} ({out['seconds']}s)",
          flush=True)
    return out, dlon


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    jd = EPOCH + OFFSETS
    ref = mc.ref_earth_moon(eph, jd)

    results = {"attitude_pa_vs_iau": attitude_diff_stats()}
    series = {}
    full = dict(d2.MOON_COEFFS_UNNORM)
    orig_coeffs = d2.MOON_COEFFS_UNNORM
    orig_mat = d2.moon_rotation_matrix
    base = ModelConfig(tau_e_seconds=641.6)
    try:
        out, dl = run("A0_iau_zonal", eph, gm, y0, ref, base)
        results["A0_iau_zonal"] = out
        series["A0"] = dl

        d2.moon_rotation_matrix = pa_matrix
        out, dl = run("A_pa_zonal", eph, gm, y0, ref, base)
        results["A_pa_zonal"] = out
        series["A"] = dl

        zonal = {k: v for k, v in full.items() if k[1] == 0}
        with_c22 = dict(zonal)
        with_c22[(2, 2)] = full[(2, 2)]
        d2.MOON_COEFFS_UNNORM = with_c22
        cfg_full = ModelConfig(tau_e_seconds=641.6, moon_zonal_only=False)
        out, dl = run("B_pa_zonal_c22", eph, gm, y0, ref, cfg_full)
        results["B_pa_zonal_c22"] = out
        series["B"] = dl

        d2.MOON_COEFFS_UNNORM = full
        out, dl = run("C_pa_full", eph, gm, y0, ref, cfg_full)
        results["C_pa_full"] = out
        series["C"] = dl
    finally:
        d2.MOON_COEFFS_UNNORM = orig_coeffs
        d2.moon_rotation_matrix = orig_mat

    np.savez(DIAG / "exp2_series.npz", offsets=OFFSETS, **series)
    (DIAG / "exp2_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
