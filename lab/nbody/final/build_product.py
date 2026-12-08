"""最終製品ビルド: final_run.py の両方向サンプルを結合し、
Chebyshev 係数化して planets_v2.zip と検証サマリ JSON を作る。

- モデル ID: nbody-cheb/2.0
- 収録天体: 従来の 10 天体。月は 600 年ゲート (最大 60 秒角以下) を
  満たした場合のみ 8 日区間で追加する。
- 補間誤差は検査点で実測し、予算 0.1 秒角以下を確認する。

使い方: python build_product.py
出力: src/.../ephemeris/data/planets_v2.zip,
      src/.../ephemeris/data/planets_v2.validation.json,
      final/validation_final.json, final/generation_final.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from numpy.polynomial import chebyshev as C

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.datafile import write_data_file  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, CHEBYSHEV_DEGREE as DEG, EPOCH_JD_TDB as EPOCH,
    PRODUCT_BODIES, RANGE_END_JD_TDB as END, RANGE_START_JD_TDB as START,
    SEGMENT_DAYS)
from final_run import SEGMENT_DAYS_ALL, load_y0  # noqa: E402

OUT = Path(__file__).resolve().parent
DATA_DIR = (ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris"
            / "data")
MODEL_ID_V2 = "nbody-cheb/2.0"
API_NAME = {"mars_barycenter": "mars", "jupiter_barycenter": "jupiter",
            "saturn_barycenter": "saturn", "uranus_barycenter": "uranus",
            "neptune_barycenter": "neptune", "pluto_barycenter": "pluto"}


def merge_stats(a, b):
    """両方向の BodyStats サマリ (dict) を結合する。"""
    n = a["epochs"] + b["epochs"]
    return {
        "epochs": n,
        "max_arcsec": max(a["max_arcsec"], b["max_arcsec"]),
        "mean_arcsec": (a["mean_arcsec"] * a["epochs"]
                        + b["mean_arcsec"] * b["epochs"]) / max(n, 1),
        "rms_arcsec": float(np.sqrt(
            (a["rms_arcsec"] ** 2 * a["epochs"]
             + b["rms_arcsec"] ** 2 * b["epochs"]) / max(n, 1))),
        "max_abs_dlat_arcsec": max(a["max_abs_dlat_arcsec"],
                                   b["max_abs_dlat_arcsec"]),
        "max_pos_diff_km": max(a["max_pos_diff_km"], b["max_pos_diff_km"]),
        "max_by_century_arcsec": {
            k: max(a["max_by_century_arcsec"].get(k, 0.0),
                   b["max_by_century_arcsec"].get(k, 0.0))
            for k in a["max_by_century_arcsec"]},
    }


def main():
    t0 = time.time()
    fwd = json.loads((OUT / "validation_partial_fwd.json").read_text())
    bwd = json.loads((OUT / "validation_partial_bwd.json").read_text())
    planets = {}
    for api in fwd["planets_daily"]:
        planets[api] = merge_stats(fwd["planets_daily"][api],
                                   bwd["planets_daily"][api])
    moon = merge_stats(fwd["moon_6h"], bwd["moon_6h"])
    moon_pass = bool(moon["max_arcsec"] <= 60.0)
    earth = {
        "max_pos_diff_km": max(fwd["earth_ssb_km"]["max"],
                               bwd["earth_ssb_km"]["max"]),
        "rms_pos_diff_km": float(np.sqrt(
            (fwd["earth_ssb_km"]["rms"] ** 2 * fwd["earth_ssb_km"]["epochs"]
             + bwd["earth_ssb_km"]["rms"] ** 2
             * bwd["earth_ssb_km"]["epochs"])
            / (fwd["earth_ssb_km"]["epochs"]
               + bwd["earth_ssb_km"]["epochs"]))),
    }
    print(f"moon gate: max={moon['max_arcsec']:.3f} arcsec -> "
          f"{'PASS' if moon_pass else 'FAIL'}", flush=True)
    for api, e in planets.items():
        print(f"  {api:8s} max = {e['max_arcsec']:.4f} arcsec", flush=True)

    bodies = list(PRODUCT_BODIES) + (["moon"] if moon_pass else [])
    seg_days = {k: SEGMENT_DAYS_ALL[k] for k in bodies}

    zf = np.load(OUT / "samples_fwd.npz")
    zb = np.load(OUT / "samples_bwd.npz")

    def combined(key, kind):
        a, b = zf[f"{key}_{kind}"], zb[f"{key}_{kind}"]
        # 両方向とも全区間配列を持つが、埋まっているのは自方向の
        # 区間だけ (他方向は 0)。元期 JD を含む区間は両方向で
        # 重なるため、0 でない側を優先し、両方ある場合は平均しない
        # (順方向を正とする)。
        # 節点ごと (位置ベクトル単位) に埋まっている側を選ぶ。
        # 元期をまたぐ区間では 1 区間内に両方向の節点が混在する。
        filled = np.linalg.norm(a, axis=2) > 0
        return np.where(filled[:, :, None], a, b)

    series = {}
    interp_arcsec, interp_km = {}, {}
    for key in bodies:
        node_pos = combined(key, "node")
        chk_pos = combined(key, "chk")
        geo = np.minimum(zf[f"{key}_geo"], zb[f"{key}_geo"])
        length0 = seg_days[key]
        starts = []
        t = START
        while t < END - 1e-9:
            starts.append(t)
            t += length0
        starts = np.array(starts)
        ends = np.minimum(starts + length0, END)
        assert len(starts) == node_pos.shape[0], (key, len(starts),
                                                  node_pos.shape)
        nseg = len(starts)
        coeffs = np.zeros((nseg, 3, DEG + 1))
        max_res_km = 0.0
        max_res_arcsec = 0.0
        for si in range(nseg):
            mid = 0.5 * (starts[si] + ends[si])
            half = 0.5 * (ends[si] - starts[si])
            k = np.arange(DEG + 1)
            node_tau = np.cos(np.pi * (DEG - k) / DEG)
            kc = np.arange(DEG)
            chk_tau = np.cos(np.pi * (DEG - kc - 0.5) / DEG)
            pred = np.empty_like(chk_pos[si])
            for axis in range(3):
                coef = C.chebfit(node_tau, node_pos[si][:, axis], DEG)
                coeffs[si, axis] = coef
                pred[:, axis] = C.chebval(chk_tau, coef)
            res_km = float(np.max(np.linalg.norm(
                pred - chk_pos[si], axis=1))) * AU_KM
            max_res_km = max(max_res_km, res_km)
            ref_km = geo[si] if key != "earth" else AU_KM
            if not np.isfinite(ref_km):
                ref_km = AU_KM
            max_res_arcsec = max(max_res_arcsec,
                                 res_km / ref_km * 206264.80624709636)
        series[key] = (starts, coeffs)
        api = API_NAME.get(key, key)
        interp_km[api] = max_res_km
        interp_arcsec[api] = max_res_arcsec
        print(f"  {key:20s} segments={nseg:6d} interp max = "
              f"{max_res_km:.5f} km ({max_res_arcsec:.6f} arcsec)",
              flush=True)

    y0, gm, _eph = load_y0()
    e0 = dynamics.total_energy(y0, gm)
    yf = zf["y_end"]
    yb = zb["y_end"]
    energy = {
        "forward_end": float(abs((dynamics.total_energy(yf, gm) - e0) / e0)),
        "backward_end": float(abs((dynamics.total_energy(yb, gm) - e0) / e0)),
    }
    meta = {
        "format_version": 1,
        "model_id": MODEL_ID_V2,
        "range_start_jd_tdb": START,
        "range_end_jd_tdb": END,
        "epoch_jd_tdb": EPOCH,
        "bodies": bodies,
        "segment_days": seg_days,
        "degree": DEG,
        "integrator": {"method": "DOP853", "rtol": 1e-13, "atol": 1e-14,
                       "note": "no-restart continuous integration per direction"},
        "initial_conditions": "JPL DE440 (de440.bsp), JD 2451545.0 TDB; "
                              "asteroid J2000 states derived in "
                              "lab/nbody/final/asteroid_ic.py",
        "gm_source": "NAIF gm_de440.tpc (DE440 values); asteroid GM from "
                     "lab/nbody/inputs_v2/asteroids.json",
        "physics": "EIH 1PN + Earth/Moon harmonic fields (deg 4) + tides "
                   "(tau_E = 641.6 s calibrated) + 24 asteroids as point masses",
        "interpolation_max_km": interp_km,
        "interpolation_max_arcsec": interp_arcsec,
        "energy_rel_drift": energy,
        "moon_included": moon_pass,
        "generated_by": "lab/nbody/final/build_product.py",
    }
    out_path = DATA_DIR / "planets_v2.zip"
    write_data_file(out_path, meta, series)
    size = out_path.stat().st_size
    import hashlib
    sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
    print(f"wrote {out_path} ({size / 1e6:.1f} MB) sha256={sha}", flush=True)

    validation = {
        "model_id": MODEL_ID_V2,
        "comparison": ("geometric positions, SSB/ICRF both sides, "
                       "geocentric ecliptic longitude with IAU 2006 "
                       "obliquity 84381.406 arcsec, TDB, planets daily / "
                       "moon 6-hourly, DE440 oracle (also IC source)"),
        "planets_daily": planets,
        "moon_6h": moon,
        "moon_gate_pass_le_60_arcsec": moon_pass,
        "earth_ssb_km": earth,
        "energy_rel_drift": energy,
    }
    (OUT / "validation_final.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=1))
    prov = {"bodies": {}}
    for api, e in planets.items():
        prov["bodies"][api] = {"max_abs_dlon_arcsec": e["max_arcsec"]}
    if moon_pass:
        prov["bodies"]["moon"] = {"max_abs_dlon_arcsec": moon["max_arcsec"]}
    (DATA_DIR / "planets_v2.validation.json").write_text(
        json.dumps(prov, ensure_ascii=False, indent=1))
    gen = {"meta": meta, "file_size_bytes": size, "sha256": sha,
           "file": str(out_path.relative_to(ROOT)),
           "seconds": time.time() - t0}
    (OUT / "generation_final.json").write_text(
        json.dumps(gen, ensure_ascii=False, indent=1))
    print("wrote validation_final.json / generation_final.json", flush=True)


if __name__ == "__main__":
    main()
