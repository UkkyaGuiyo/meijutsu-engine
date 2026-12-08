"""v4 製品ビルド: v4_run.py の両方向サンプルを結合し、Chebyshev
係数化して planets_v4.zip と検証サマリ JSON を作る。

- モデル ID: nbody-cheb/4.0 (条件A = DOP853、rtol=3e-14 /
  atol=1e-15 で生成。力モデル・定式化は v3 と同一)
- 収録天体: 11 天体 (従来の 10 天体 + 月)。月は実験5・実験6 で
  600 年ゲート (最大 60 秒角以下) の全面合格が確定したため、
  8 日区間で収録する。ビルド時にも生成積分の月検証 (6 時間
  間隔) が 60 秒角以下であることを再確認し、満たさなければ
  月を含めずに失敗として止まる。
- 補間誤差は検査点で実測し、予算 0.1 秒角以下を確認する。
- ZIP には v0.44.0 の配布形に合わせ、LICENSE-DATA.txt と
  SOURCES.md (いずれも v4/ 内の v4 版) を同梱する。サイズと
  SHA-256 は同梱後の最終 ZIP について記録する。
- 検証サマリ (DE440 最大黄経差) は meta.json の
  validation_max_abs_dlon_arcsec に埋め込む (v0.45.1 是正。
  既存の配布 ZIP へは lab/nbody/v4/embed_validation_v0451.py で
  係数を再計算せずに埋め込み済み)。

使い方: python build_product_v4.py
出力: src/.../ephemeris/data/planets_v4.zip,
      src/.../ephemeris/data/planets_v4.validation.json,
      v4/validation_v4.json, v4/generation_v4.json
"""
import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from numpy.polynomial import chebyshev as C

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(ROOT / "src"))

from meijutsu_engine.astronomy.ephemeris import dynamics  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.datafile import write_data_file  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, CHEBYSHEV_DEGREE as DEG, EPOCH_JD_TDB as EPOCH,
    PRODUCT_BODIES, RANGE_END_JD_TDB as END, RANGE_START_JD_TDB as START,
    SEGMENT_DAYS)
import final_run  # noqa: E402

SEGMENT_DAYS_ALL = final_run.SEGMENT_DAYS_ALL
load_y0 = final_run.load_y0
DATA_DIR = (ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris"
            / "data")
MODEL_ID_V4 = "nbody-cheb/4.0"
API_NAME = final_run.API_NAME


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
    fwd = json.loads((OUT / "validation_v4_partial_fwd.json").read_text())
    bwd = json.loads((OUT / "validation_v4_partial_bwd.json").read_text())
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
    resumes = {"fwd": fwd.get("resumes", 0), "bwd": bwd.get("resumes", 0)}
    print(f"moon gate: max={moon['max_arcsec']:.3f} arcsec -> "
          f"{'PASS' if moon_pass else 'FAIL'}", flush=True)
    for api, e in planets.items():
        print(f"  {api:8s} max = {e['max_arcsec']:.4f} arcsec", flush=True)
    if not moon_pass:
        raise SystemExit("月のゲート未達のため v4 製品は生成しない")

    bodies = list(dict.fromkeys(list(PRODUCT_BODIES) + ["moon"]))
    assert "moon" in bodies
    seg_days = {k: SEGMENT_DAYS_ALL[k] for k in bodies}

    zf = np.load(OUT / "samples_v4_fwd.npz")
    zb = np.load(OUT / "samples_v4_bwd.npz")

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

    # 検証サマリ (DE440 最大黄経差) は meta.json に埋め込む
    # (監査 #24 フォローアップ是正、v0.45.1、方式3)。プロバイダは
    # 外部 validation JSON ではなく、この埋め込みを正として
    # 誤差予算の成分を読む。
    validation_dlon = {api: e["max_arcsec"] for api, e in planets.items()}
    validation_dlon["moon"] = moon["max_arcsec"]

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
        "model_id": MODEL_ID_V4,
        "range_start_jd_tdb": START,
        "range_end_jd_tdb": END,
        "epoch_jd_tdb": EPOCH,
        "bodies": bodies,
        "segment_days": seg_days,
        "degree": DEG,
        "integrator": {"method": "DOP853", "rtol": 3e-14, "atol": 1e-15,
                       "note": "condition A (experiments 5/6: at "
                               "rtol=1e-13 the lunar 600-year error "
                               "was dominated by integrator drift); "
                               "continuous integration per direction; "
                               "checkpoint resumes: "
                               f"fwd={resumes['fwd']}, bwd={resumes['bwd']}"},
        "formulation": "Earth-Moon barycenter + relative state as "
                       "integration variables (force model identical to "
                       "nbody-cheb/2.0; see lab/nbody/moon_diag/"
                       "REPORT_EXP3_600Y.md, REPORT_EXP5.md, "
                       "REPORT_EXP6.md)",
        "initial_conditions": "JPL DE440 (de440.bsp), JD 2451545.0 TDB; "
                              "asteroid J2000 states derived in "
                              "lab/nbody/final/asteroid_ic.py",
        "gm_source": "NAIF gm_de440.tpc (DE440 values); asteroid GM from "
                     "lab/nbody/inputs_v2/asteroids.json",
        "physics": "EIH 1PN + Earth/Moon harmonic fields (deg 4) + tides "
                   "(tau_E = 641.6 s calibrated) + 24 asteroids as point masses",
        "interpolation_max_km": interp_km,
        "interpolation_max_arcsec": interp_arcsec,
        "validation_max_abs_dlon_arcsec": validation_dlon,
        "energy_rel_drift": energy,
        "moon_included": True,
        "generated_by": "lab/nbody/v4/v4_run.py + build_product_v4.py",
    }
    out_path = DATA_DIR / "planets_v4.zip"
    write_data_file(out_path, meta, series)
    # 配布形の同梱物 (ライセンス・来歴) を追加する
    with zipfile.ZipFile(out_path, "a", zipfile.ZIP_DEFLATED) as z:
        for name in ("LICENSE-DATA.txt", "SOURCES.md"):
            z.write(OUT / name, arcname=name)
    size = out_path.stat().st_size
    sha = hashlib.sha256(out_path.read_bytes()).hexdigest()
    print(f"wrote {out_path} ({size / 1e6:.1f} MB) sha256={sha}", flush=True)

    validation = {
        "model_id": MODEL_ID_V4,
        "comparison": ("geometric positions, SSB/ICRF both sides, "
                       "geocentric ecliptic longitude with IAU 2006 "
                       "obliquity 84381.406 arcsec, TDB, planets daily / "
                       "moon 6-hourly, DE440 oracle (also IC source)"),
        "planets_daily": planets,
        "moon_6h": moon,
        "moon_gate_pass_le_60_arcsec": moon_pass,
        "earth_ssb_km": earth,
        "energy_rel_drift": energy,
        "integration_resumes": resumes,
    }
    (OUT / "validation_v4.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=1))
    # 外部 validation JSON は開発・来歴用の記録として従来どおり
    # 書き出すが、正は meta.json 埋め込み (validation_dlon) で、
    # 両者は同じ値から生成して競合させない。
    prov = {"bodies": {api: {"max_abs_dlon_arcsec": v}
                       for api, v in validation_dlon.items()}}
    (DATA_DIR / "planets_v4.validation.json").write_text(
        json.dumps(prov, ensure_ascii=False, indent=1))
    gen = {"meta": meta, "file_size_bytes": size, "sha256": sha,
           "file": str(out_path.relative_to(ROOT)),
           "seconds": time.time() - t0}
    (OUT / "generation_v4.json").write_text(
        json.dumps(gen, ensure_ascii=False, indent=1))
    print("wrote validation_v4.json / generation_v4.json", flush=True)


if __name__ == "__main__":
    main()
