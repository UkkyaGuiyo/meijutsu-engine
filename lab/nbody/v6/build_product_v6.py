"""Ver1 製品ビルド: v6_run.py の両方向サンプルを結合し、Chebyshev
係数化して Ver1 データセット ZIP (planets_v6.zip) を作る。

- モデル ID: nbody-cheb/6.0。基礎構成は変種 C (ast24c)。
- 収録天体: 11 天体 (10 天体 + 月)。ビルド時に生成積分の月検証
  (6 時間間隔) が 60 秒角以下であることを再確認し、満たさなけ
  れば失敗として止まる (v4・v5 ビルドと同じ規律)。
- 補間誤差は当てはめに使っていない標本点で実測する: 従来の
  検査点 (chk) と、高速天体に追加した Gauss 点 (xchk) の両方で
  測り、天体ごとに chk / xchk / 合算の最大値を記録する。
- meta.json の validation_max_abs_dlon_arcsec には、まず生成
  積分の検証値 (積分レベル) を入れ、製品検証
  (v6_validate_product.py) が公開 API 経由の製品レベルの値で
  上書きする (v0.45.1 と同じ作法)。
- 出力先は lab/nbody/v6/。ZIP には v6 版の LICENSE-DATA.txt /
  SOURCES.md を同梱する。

使い方: python build_product_v6.py
出力: planets_v6.zip, planets_v6.validation.json,
      validation_v6.json, generation_v6.json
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
for p in (str(LAB), str(LAB / "final"), str(ROOT / "src"),
          str(HERE)):
    sys.path.insert(0, p)

from meijutsu_engine.astronomy.ephemeris.datafile import (  # noqa: E402
    write_data_file)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, CHEBYSHEV_DEGREE as DEG, EPOCH_JD_TDB as EPOCH,
    PRODUCT_BODIES, RANGE_END_JD_TDB as END, RANGE_START_JD_TDB as START)
import final_run  # noqa: E402
from v6_run import SEGMENT_DAYS_V6  # noqa: E402

API_NAME = final_run.API_NAME
MODEL_ID = "nbody-cheb/6.0"
RAD2ARCSEC = 206264.80624709636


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
    return {"max_abs_km": max(a["max_abs"], b["max_abs"]),
            "rms_km": float(np.sqrt(
                (a["rms"] ** 2 * a["epochs"]
                 + b["rms"] ** 2 * b["epochs"])
                / max(a["epochs"] + b["epochs"], 1))),
            "epochs": a["epochs"] + b["epochs"]}


def main():
    t0 = time.time()
    fwd = json.loads(
        (OUT / "validation_v6_partial_fwd.json").read_text())
    bwd = json.loads(
        (OUT / "validation_v6_partial_bwd.json").read_text())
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
    print(f"[v6] moon gate: max={moon['max_arcsec']:.3f} arcsec -> "
          f"{'PASS' if moon_pass else 'FAIL'}", flush=True)
    for api, e in planets.items():
        print(f"  {api:8s} max = {e['max_arcsec']:.4f} arcsec", flush=True)
    print(f"  earth-mars distance: max {em['max_abs_km']:.2f} km "
          f"rms {em['rms_km']:.2f} km", flush=True)
    if not moon_pass:
        raise SystemExit("月のゲート未達のためデータセットは生成しない")

    bodies = list(dict.fromkeys(list(PRODUCT_BODIES) + ["moon"]))
    seg_days = {k: SEGMENT_DAYS_V6[k] for k in bodies}

    zf = np.load(OUT / "samples_v6_fwd.npz")
    zb = np.load(OUT / "samples_v6_bwd.npz")

    def combined(key, kind):
        a, b = zf[f"{key}_{kind}"], zb[f"{key}_{kind}"]
        filled = np.linalg.norm(a, axis=2) > 0
        return np.where(filled[:, :, None], a, b)

    series = {}
    interp = {}
    for key in bodies:
        node_pos = combined(key, "node")
        chk_pos = combined(key, "chk")
        xchk_pos = combined(key, "xchk")
        geo = np.minimum(zf[f"{key}_geo"], zb[f"{key}_geo"])
        length0 = seg_days[key]
        starts = []
        t = START
        while t < END - 1e-9:
            starts.append(t)
            t += length0
        starts = np.array(starts)
        assert len(starts) == node_pos.shape[0], (key, len(starts),
                                                  node_pos.shape)
        nseg = len(starts)
        coeffs = np.zeros((nseg, 3, DEG + 1))
        k = np.arange(DEG + 1)
        node_tau = np.cos(np.pi * (DEG - k) / DEG)
        kc = np.arange(DEG)
        chk_tau = np.cos(np.pi * (DEG - kc - 0.5) / DEG)
        n_x = xchk_pos.shape[1]
        if n_x:
            kx = np.arange(n_x)
            x_tau = np.cos(np.pi * (kx + 0.5) / n_x)
        res = {"chk_km": 0.0, "xchk_km": 0.0,
               "chk_arcsec": 0.0, "xchk_arcsec": 0.0}
        for si in range(nseg):
            pred_chk = np.empty_like(chk_pos[si])
            pred_x = (np.empty_like(xchk_pos[si]) if n_x else None)
            for axis in range(3):
                coef = C.chebfit(node_tau, node_pos[si][:, axis], DEG)
                coeffs[si, axis] = coef
                pred_chk[:, axis] = C.chebval(chk_tau, coef)
                if n_x:
                    pred_x[:, axis] = C.chebval(x_tau, coef)
            ref_km = geo[si] if key != "earth" else AU_KM
            if not np.isfinite(ref_km):
                ref_km = AU_KM
            r = float(np.max(np.linalg.norm(
                pred_chk - chk_pos[si], axis=1))) * AU_KM
            res["chk_km"] = max(res["chk_km"], r)
            res["chk_arcsec"] = max(res["chk_arcsec"],
                                    r / ref_km * RAD2ARCSEC)
            if n_x:
                r = float(np.max(np.linalg.norm(
                    pred_x - xchk_pos[si], axis=1))) * AU_KM
                res["xchk_km"] = max(res["xchk_km"], r)
                res["xchk_arcsec"] = max(res["xchk_arcsec"],
                                         r / ref_km * RAD2ARCSEC)
        series[key] = (starts, coeffs)
        api = API_NAME.get(key, key)
        interp[api] = {
            "max_km": max(res["chk_km"], res["xchk_km"]),
            "max_arcsec": max(res["chk_arcsec"], res["xchk_arcsec"]),
            "chk_max_arcsec": res["chk_arcsec"],
            "xchk_max_arcsec": res["xchk_arcsec"],
        }
        print(f"  {key:20s} segments={nseg:6d} interp max = "
              f"{interp[api]['max_km']:.5f} km "
              f"({interp[api]['max_arcsec']:.6f} arcsec; "
              f"chk {res['chk_arcsec']:.6f} / "
              f"xchk {res['xchk_arcsec']:.6f})", flush=True)

    validation_dlon = {api: e["max_arcsec"] for api, e in planets.items()}
    validation_dlon["moon"] = moon["max_arcsec"]

    meta = {
        "format_version": 1,
        "model_id": MODEL_ID,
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
        "initial_conditions": "JPL DE440 (de440.bsp), JD 2451545.0 TDB; "
                              "asteroid J2000 states derived in "
                              "lab/nbody/final/asteroid_ic.py; KBO J2000 "
                              "states from JPL HORIZONS "
                              "(lab/nbody/precision/planet_kbo_fetch.py)",
        "gm_source": "NAIF gm_de440.tpc (DE440 values); asteroid GM: "
                     "lab/nbody/inputs_v2/asteroids.json (24); KBO GM: "
                     "DE440 header.440 and Pitjeva & Pitjev 2018 "
                     "(lab/nbody/precision/planet_kbo_inputs.json); "
                     "ring GM: DE440 header.440",
        "physics": "EIH 1PN + Earth/Moon harmonic fields (deg 4) + tides "
                   "(tau_E = 641.6 s calibrated) + solar J2 + solar "
                   "Lense-Thirring + KBO 10 individual bodies + 36-point "
                   "residual ring at 44 au + 24 asteroids as point masses "
                   "(81 bodies total)",
        "interpolation_max_km": {a: v["max_km"]
                                 for a, v in interp.items()},
        "interpolation_max_arcsec": {a: v["max_arcsec"]
                                     for a, v in interp.items()},
        "interpolation_detail": interp,
        "validation_max_abs_dlon_arcsec": validation_dlon,
        "validation_source": "integration-level (generation run vs "
                             "DE440); replaced by product-level values "
                             "after v6_validate_product.py",
        "moon_included": True,
        "generated_by": "lab/nbody/v6/v6_run.py + build_product_v6.py; "
                        "RHS = rhs_jit (numba JIT of dynamics2) + "
                        "planet_physics solar J2/LT; generation on "
                        "TITANG14 (CPU), fwd/bwd in parallel",
    }
    out_path = OUT / "planets_v6.zip"
    write_data_file(out_path, meta, series)
    with zipfile.ZipFile(out_path, "a", zipfile.ZIP_DEFLATED) as z:
        for name in ("LICENSE-DATA.txt", "SOURCES.md"):
            z.write(OUT / name, arcname=name)
    size = out_path.stat().st_size
    sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
    print(f"wrote {out_path} ({size / 1e6:.1f} MB) sha256={sha}",
          flush=True)

    validation = {
        "model_id": MODEL_ID,
        "variant": "ast24c",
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
        "n_bodies": 81,
    }
    (OUT / "validation_v6.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=1))
    prov = {"bodies": {api: {"max_abs_dlon_arcsec": v}
                       for api, v in validation_dlon.items()}}
    (OUT / "planets_v6.validation.json").write_text(
        json.dumps(prov, ensure_ascii=False, indent=1))
    gen = {"meta": meta, "file_size_bytes": size, "sha256": sha,
           "file": str(out_path.relative_to(ROOT)),
           "seconds": time.time() - t0}
    (OUT / "generation_v6.json").write_text(
        json.dumps(gen, ensure_ascii=False, indent=1))
    print("wrote validation / generation JSON", flush=True)


if __name__ == "__main__":
    main()
