"""フェーズ4 製品候補ビルド: v5_run.py の両方向サンプルを結合し、
Chebyshev 係数化して候補データセット ZIP を作る。

- モデル ID: 変種 A (ast30) = nbody-cheb/5.0a、変種 B (ast64) =
  nbody-cheb/5.0b。力モデルは両変種共通 (KBO 個別10+リング36、
  太陽 J2+LT、月の物理は v4 のまま) で、小惑星の収録数だけが違う。
- 収録天体: 11 天体 (10 天体 + 月)。ビルド時に生成積分の月検証
  (6 時間間隔) が 60 秒角以下であることを再確認し、満たさなければ
  失敗として止まる (v4 ビルドと同じ規律)。
- 補間誤差は検査点で実測する。
- 検証サマリ (DE440 最大黄経差) は meta.json の
  validation_max_abs_dlon_arcsec に埋め込む (v0.45.1 方式3)。
- 出力先は lab/nbody/v5/ (候補データセット。src/ には触れない)。
  ZIP には v5 版の LICENSE-DATA.txt / SOURCES.md を同梱する。

使い方: python build_product_v5.py <ast30|ast64|ast24c>
出力: planets_v5<variant>.zip, planets_v5<variant>.validation.json,
      validation_v5<variant>.json, generation_v5<variant>.json
"""
import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from numpy.polynomial import chebyshev as C

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
OUT = HERE
for p in (str(LAB), str(LAB / "final"), str(ROOT / "src")):
    sys.path.insert(0, p)

from meijutsu_engine.astronomy.ephemeris import dynamics  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.datafile import write_data_file  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, CHEBYSHEV_DEGREE as DEG, EPOCH_JD_TDB as EPOCH,
    PRODUCT_BODIES, RANGE_END_JD_TDB as END, RANGE_START_JD_TDB as START,
    SEGMENT_DAYS)
import final_run  # noqa: E402

SEGMENT_DAYS_ALL = final_run.SEGMENT_DAYS_ALL
API_NAME = final_run.API_NAME
MODEL_ID = {"ast30": "nbody-cheb/5.0a", "ast64": "nbody-cheb/5.0b",
            "ast24c": "nbody-cheb/5.0c"}
N_AST = {"ast30": 30, "ast64": 64, "ast24c": 24}
N_BODIES = {"ast30": 87, "ast64": 121, "ast24c": 81}
_GM_TAIL = ("KBO GM: DE440 header.440 and Pitjeva & Pitjev 2018 "
            "(lab/nbody/precision/planet_kbo_inputs.json); "
            "ring GM: DE440 header.440")
GM_SOURCE = {
    "ast30": "NAIF gm_de440.tpc (DE440 values); asteroid GM: "
             "lab/nbody/inputs_v2/asteroids.json (24), DE430/431 "
             "adopted values (6), per-body sources in "
             "lab/nbody/precision/asteroid_ranking.json (34); "
             + _GM_TAIL,
    "ast64": "NAIF gm_de440.tpc (DE440 values); asteroid GM: "
             "lab/nbody/inputs_v2/asteroids.json (24), DE430/431 "
             "adopted values (6), per-body sources in "
             "lab/nbody/precision/asteroid_ranking.json (34); "
             + _GM_TAIL,
    "ast24c": "NAIF gm_de440.tpc (DE440 values); asteroid GM: "
              "lab/nbody/inputs_v2/asteroids.json (24); "
              + _GM_TAIL,
}
_IC_TAIL = ("KBO J2000 states from JPL HORIZONS "
            "(lab/nbody/precision/planet_kbo_fetch.py)")
INITIAL_CONDITIONS = {
    "ast30": "JPL DE440 (de440.bsp), JD 2451545.0 TDB; "
             "asteroid J2000 states derived in "
             "lab/nbody/final/asteroid_ic.py and "
             "lab/nbody/precision/asteroid_ic_ext.py; " + _IC_TAIL,
    "ast64": "JPL DE440 (de440.bsp), JD 2451545.0 TDB; "
             "asteroid J2000 states derived in "
             "lab/nbody/final/asteroid_ic.py and "
             "lab/nbody/precision/asteroid_ic_ext.py; " + _IC_TAIL,
    "ast24c": "JPL DE440 (de440.bsp), JD 2451545.0 TDB; "
              "asteroid J2000 states derived in "
              "lab/nbody/final/asteroid_ic.py; " + _IC_TAIL,
}


def merge_stats(a, b):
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


def merge_em(a, b):
    n = a["epochs"] + b["epochs"]
    return {"max_abs_km": max(a["max_abs"], b["max_abs"]),
            "rms_km": float(np.sqrt(
                (a["rms"] ** 2 * a["epochs"]
                 + b["rms"] ** 2 * b["epochs"]) / max(n, 1))),
            "epochs": n}


def main(variant):
    t0 = time.time()
    model_id = MODEL_ID[variant]
    fwd = json.loads(
        (OUT / f"validation_v5{variant}_partial_fwd.json").read_text())
    bwd = json.loads(
        (OUT / f"validation_v5{variant}_partial_bwd.json").read_text())
    planets = {}
    for api in fwd["planets_daily"]:
        planets[api] = merge_stats(fwd["planets_daily"][api],
                                   bwd["planets_daily"][api])
    moon = merge_stats(fwd["moon_6h"], bwd["moon_6h"])
    moon_pass = bool(moon["max_arcsec"] <= 60.0)
    em = merge_em(fwd["earth_mars_distance_km"],
                  bwd["earth_mars_distance_km"])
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
    resumes = {"fwd": fwd.get("resumes", 0), "bwd": bwd.get("resumes", 0)}
    print(f"[{variant}] moon gate: max={moon['max_arcsec']:.3f} arcsec -> "
          f"{'PASS' if moon_pass else 'FAIL'}", flush=True)
    for api, e in planets.items():
        print(f"  {api:8s} max = {e['max_arcsec']:.4f} arcsec", flush=True)
    print(f"  earth-mars distance: max {em['max_abs_km']:.2f} km "
          f"rms {em['rms_km']:.2f} km", flush=True)
    if not moon_pass:
        raise SystemExit("月のゲート未達のため候補データセットは生成しない")

    bodies = list(dict.fromkeys(list(PRODUCT_BODIES) + ["moon"]))
    seg_days = {k: SEGMENT_DAYS_ALL[k] for k in bodies}

    zf = np.load(OUT / f"samples_v5{variant}_fwd.npz")
    zb = np.load(OUT / f"samples_v5{variant}_bwd.npz")

    def combined(key, kind):
        a, b = zf[f"{key}_{kind}"], zb[f"{key}_{kind}"]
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

    validation_dlon = {api: e["max_arcsec"] for api, e in planets.items()}
    validation_dlon["moon"] = moon["max_arcsec"]

    meta = {
        "format_version": 1,
        "model_id": model_id,
        "range_start_jd_tdb": START,
        "range_end_jd_tdb": END,
        "epoch_jd_tdb": EPOCH,
        "bodies": bodies,
        "segment_days": seg_days,
        "degree": DEG,
        "integrator": {"method": "DOP853", "rtol": 3e-14, "atol": 1e-15,
                       "note": "condition A; continuous integration per "
                               "direction; checkpoint resumes: "
                               f"fwd={resumes['fwd']}, bwd={resumes['bwd']}"},
        "formulation": "Earth-Moon barycenter + relative state as "
                       "integration variables (relative-coordinate "
                       "formulation of nbody-cheb/4.0)",
        "initial_conditions": INITIAL_CONDITIONS[variant],
        "gm_source": GM_SOURCE[variant],
        "physics": "EIH 1PN + Earth/Moon harmonic fields (deg 4) + tides "
                   "(tau_E = 641.6 s calibrated) + solar J2 + solar "
                   "Lense-Thirring + KBO 10 individual bodies + 36-point "
                   "residual ring at 44 au + "
                   f"{N_AST[variant]} asteroids as point masses "
                   f"({N_BODIES[variant]} bodies total)",
        "interpolation_max_km": interp_km,
        "interpolation_max_arcsec": interp_arcsec,
        "validation_max_abs_dlon_arcsec": validation_dlon,
        "moon_included": True,
        "generated_by": "lab/nbody/v5/v5_run.py + build_product_v5.py; "
                        "RHS = rhs_jit (numba JIT of dynamics2) + "
                        "planet_physics solar J2/LT; generation on "
                        "Modal (app meijutsu-v5gen), fwd/bwd in parallel",
    }
    out_path = OUT / f"planets_v5{variant}.zip"
    write_data_file(out_path, meta, series)
    with zipfile.ZipFile(out_path, "a", zipfile.ZIP_DEFLATED) as z:
        for name in ("LICENSE-DATA.txt", "SOURCES.md"):
            z.write(OUT / name, arcname=name)
    size = out_path.stat().st_size
    sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
    print(f"wrote {out_path} ({size / 1e6:.1f} MB) sha256={sha}", flush=True)

    validation = {
        "model_id": model_id,
        "variant": variant,
        "comparison": ("geometric positions, SSB/ICRF both sides, "
                       "geocentric ecliptic longitude with IAU 2006 "
                       "obliquity 84381.406 arcsec, TDB, planets daily / "
                       "moon 6-hourly, DE440 oracle (also IC source); "
                       "integration-level statistics (not product "
                       "coefficients)"),
        "planets_daily": planets,
        "moon_6h": moon,
        "moon_gate_pass_le_60_arcsec": moon_pass,
        "earth_ssb_km": earth,
        "earth_mars_distance_km": em,
        "integration_resumes": resumes,
        "n_bodies": N_BODIES[variant],
    }
    (OUT / f"validation_v5{variant}.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=1))
    prov = {"bodies": {api: {"max_abs_dlon_arcsec": v}
                       for api, v in validation_dlon.items()}}
    (OUT / f"planets_v5{variant}.validation.json").write_text(
        json.dumps(prov, ensure_ascii=False, indent=1))
    gen = {"meta": meta, "file_size_bytes": size, "sha256": sha,
           "file": str(out_path.relative_to(ROOT)),
           "seconds": time.time() - t0}
    (OUT / f"generation_v5{variant}.json").write_text(
        json.dumps(gen, ensure_ascii=False, indent=1))
    print("wrote validation / generation JSON", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
