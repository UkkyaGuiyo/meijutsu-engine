"""製品データ生成: 1800〜2399 年を N 体積分し Chebyshev 係数化する。

製品仕様 (src/meijutsu_engine/astronomy/ephemeris/MODEL_SPEC.md) に
従い、元期 J2000.0 から順方向・逆方向に積分し、天体ごとに固定した
区間長・次数 13 で位置ベクトルを係数化して
src/meijutsu_engine/astronomy/ephemeris/data/planets_v1.zip を作る。

月は積分に含めるが製品データには含めない (別ゲート)。
DE440 は初期条件の取得元としてのみ使う。IMCCE 係数は不使用。

実行: cd lab/nbody && ../../.venv/bin/python generate_product.py
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

from run_prototype import De440, load_gm  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.datafile import write_data_file  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM,
    CHEBYSHEV_DEGREE as DEG,
    DAY_S,
    EPOCH_JD_TDB as EPOCH,
    GM_KM3_S2,
    INTEGRATION_BODIES,
    INTEGRATOR_ATOL,
    INTEGRATOR_RTOL,
    MODEL_ID,
    PRODUCT_BODIES,
    RANGE_END_JD_TDB as END,
    RANGE_START_JD_TDB as START,
    SEGMENT_DAYS,
)

BLOCK_DAYS = 1461.0  # 積分ブロックの長さ (約4年)
CACHE = LAB / "ephemeris_cache"
OUT = (ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris"
       / "data" / "planets_v1.zip")

N = len(INTEGRATION_BODIES)
KEYS = [k for k, _t, _g in INTEGRATION_BODIES]
EARTH_I = KEYS.index("earth")


def build_segments():
    """天体ごとの区間と節点・検査点の時刻を作る。"""
    seg = {}
    for key in PRODUCT_BODIES:
        length = SEGMENT_DAYS[key]
        starts = []
        t = START
        while t < END - 1e-9:
            starts.append(t)
            t += length
        starts = np.array(starts)
        ends = np.minimum(starts + length, END)
        mid = 0.5 * (starts + ends)
        half = 0.5 * (ends - starts)
        k = np.arange(DEG + 1)
        node_tau = np.cos(np.pi * (DEG - k) / DEG)      # 増加順
        node_times = mid[:, None] + half[:, None] * node_tau[None, :]
        kc = np.arange(DEG)
        chk_tau = np.cos(np.pi * (DEG - kc - 0.5) / DEG)
        chk_times = mid[:, None] + half[:, None] * chk_tau[None, :]
        seg[key] = {
            "starts": starts, "ends": ends,
            "node_times": node_times, "chk_times": chk_times,
            "node_flat": node_times.ravel(), "chk_flat": chk_times.ravel(),
            "node_pos": np.zeros((len(starts), DEG + 1, 3)),
            "chk_pos": np.zeros((len(starts), DEG, 3)),
            "min_geo_km": np.full(len(starts), np.inf),
        }
    return seg


def integrate_direction(y0, gm, seg, forward):
    """一方向の積分。サンプルを seg バッファへ散布し、最終状態を返す。"""
    span_total = (END - EPOCH) if forward else (EPOCH - START)
    n_blocks = int(np.ceil(span_total / BLOCK_DAYS))
    y = y0.copy()
    for b in range(n_blocks):
        u0 = b * BLOCK_DAYS
        u1 = min((b + 1) * BLOCK_DAYS, span_total)
        jd0 = EPOCH + u0 if forward else EPOCH - u0
        jd1 = EPOCH + u1 if forward else EPOCH - u1
        lo, hi = min(jd0, jd1), max(jd0, jd1)

        # このブロックに入るサンプル時刻と行き先を集める
        entries = []  # (jd, key, kind, seg_idx, k)
        for key in PRODUCT_BODIES:
            s = seg[key]
            for kind, flat, per in (("node", s["node_flat"], DEG + 1),
                                    ("chk", s["chk_flat"], DEG)):
                i0 = np.searchsorted(flat, lo, side="left")
                i1 = np.searchsorted(flat, hi, side="right")
                for fi in range(i0, i1):
                    entries.append((float(flat[fi]), key, kind,
                                    fi // per, fi % per))
        times = np.array(sorted({e[0] for e in entries} | {jd1}))
        if forward:
            t_eval = times
            sol = solve_ivp(dynamics.rhs, (jd0, jd1), y, method="DOP853",
                            rtol=INTEGRATOR_RTOL, atol=INTEGRATOR_ATOL,
                            t_eval=t_eval, args=(gm, True))
        else:
            # 逆方向は u = EPOCH - JD で正方向に直して積分する
            t_eval_u = EPOCH - times[::-1]
            sol = solve_ivp(lambda t, yy: -dynamics.rhs(t, yy, gm, True),
                            (u0, u1), y, method="DOP853",
                            rtol=INTEGRATOR_RTOL, atol=INTEGRATOR_ATOL,
                            t_eval=t_eval_u, args=())
            sol_t = EPOCH - sol.t[::-1]
            sol_y = sol.y[:, ::-1]
            sol = type("S", (), {"success": sol.success, "message": sol.message,
                                 "t": sol_t, "y": sol_y, "nfev": sol.nfev})()
        assert sol.success, sol.message
        # 逆方向では JD の復元で 1 ulp 程度ずれるため、丸めたキーで引く
        col = {round(float(t), 6): i for i, t in enumerate(sol.t)}
        Y = sol.y
        for jd, key, kind, si, k in entries:
            c = col[round(jd, 6)]
            bi = KEYS.index(key)
            pos = Y[3 * bi:3 * bi + 3, c]
            s = seg[key]
            if kind == "node":
                s["node_pos"][si, k] = pos
            else:
                s["chk_pos"][si, k] = pos
            epos = Y[3 * EARTH_I:3 * EARTH_I + 3, c]
            d_km = float(np.linalg.norm(pos - epos)) * AU_KM
            if d_km < s["min_geo_km"][si]:
                s["min_geo_km"][si] = d_km
        y = Y[:, col[round(jd1, 6)]].copy()
        print(f"  {'fwd' if forward else 'bwd'} block {b + 1}/{n_blocks} "
              f"JD {jd1:.1f} nfev={sol.nfev}", flush=True)
    return y


def main():
    t_start = time.time()
    eph = De440(str(CACHE / "de440.bsp"))
    gm_table = load_gm()
    gm_km = np.array([GM_KM3_S2[g] for _k, _t, g in INTEGRATION_BODIES])
    for (key, _t, g) in INTEGRATION_BODIES:
        assert gm_table[g] == GM_KM3_S2[g], f"GM mismatch {key}"
    gm = gm_km * DAY_S ** 2 / AU_KM ** 3

    pos0 = np.zeros((N, 3))
    vel0 = np.zeros((N, 3))
    for i, (_k, target, _g) in enumerate(INTEGRATION_BODIES):
        p_km, v_km_day = eph.state_ssb(target, EPOCH)
        pos0[i] = p_km / AU_KM
        vel0[i] = v_km_day / AU_KM
    mtot = gm.sum()
    vel0 -= (gm[:, None] * vel0).sum(axis=0) / mtot
    pos0 -= (gm[:, None] * pos0).sum(axis=0) / mtot
    y0 = np.concatenate([pos0.ravel(), vel0.ravel()])
    e0 = dynamics.total_energy(y0, gm)

    seg = build_segments()
    cache_path = LAB / "sample_cache.npz"
    if len(sys.argv) > 1 and sys.argv[1] == "cache" and cache_path.exists():
        print("loading samples from cache ...", flush=True)
        z = np.load(cache_path)
        for key in PRODUCT_BODIES:
            seg[key]["node_pos"] = z[f"{key}_node"]
            seg[key]["chk_pos"] = z[f"{key}_chk"]
            seg[key]["min_geo_km"] = z[f"{key}_geo"]
        energy = {"forward_end": float(z["drift_fwd"]),
                  "backward_end": float(z["drift_bwd"])}
    else:
        print("integrating forward (2000 -> 2400) ...", flush=True)
        y_end = integrate_direction(y0, gm, seg, forward=True)
        print("integrating backward (2000 -> 1800) ...", flush=True)
        y_start = integrate_direction(y0, gm, seg, forward=False)
        e_end = dynamics.total_energy(y_end, gm)
        e_start = dynamics.total_energy(y_start, gm)
        energy = {"forward_end": float(abs((e_end - e0) / e0)),
                  "backward_end": float(abs((e_start - e0) / e0))}
        print(f"energy drift: fwd {energy['forward_end']:.3e}  "
              f"bwd {energy['backward_end']:.3e}", flush=True)
        np.savez(cache_path,
                 **{f"{k}_node": seg[k]["node_pos"] for k in PRODUCT_BODIES},
                 **{f"{k}_chk": seg[k]["chk_pos"] for k in PRODUCT_BODIES},
                 **{f"{k}_geo": seg[k]["min_geo_km"] for k in PRODUCT_BODIES},
                 drift_fwd=energy["forward_end"],
                 drift_bwd=energy["backward_end"])
        print("saved sample cache", flush=True)

    # ---- Chebyshev fit と補間残差の検査 --------------------------------
    from numpy.polynomial import chebyshev as C
    api_name = {k: k.replace("_barycenter", "") for k in PRODUCT_BODIES}
    series = {}
    interp_arcsec = {}
    interp_km = {}
    for key in PRODUCT_BODIES:
        s = seg[key]
        nseg = len(s["starts"])
        coeffs = np.zeros((nseg, 3, DEG + 1))
        max_res_km = 0.0
        max_res_arcsec = 0.0
        for si in range(nseg):
            length = s["ends"][si] - s["starts"][si]
            mid = 0.5 * (s["starts"][si] + s["ends"][si])
            half = 0.5 * length
            node_tau = (s["node_times"][si] - mid) / half
            chk_tau = (s["chk_times"][si] - mid) / half
            pred = np.empty_like(s["chk_pos"][si])
            for axis in range(3):
                coef = C.chebfit(node_tau, s["node_pos"][si][:, axis], DEG)
                coeffs[si, axis] = coef
                pred[:, axis] = C.chebval(chk_tau, coef)
            res_km = float(np.max(np.linalg.norm(
                pred - s["chk_pos"][si], axis=1))) * AU_KM
            max_res_km = max(max_res_km, res_km)
            # 地球自身は地心距離が 0 になるため、換算距離は 1 AU を使う
            ref_km = s["min_geo_km"][si] if key != "earth" else AU_KM
            arcsec = res_km / ref_km * 206264.80624709636
            max_res_arcsec = max(max_res_arcsec, arcsec)
        series[key] = (s["starts"], coeffs)
        interp_km[api_name[key]] = max_res_km
        interp_arcsec[api_name[key]] = max_res_arcsec
        print(f"  {key:20s} segments={nseg:6d}  interp max = "
              f"{max_res_km:.5f} km  ({max_res_arcsec:.5f} arcsec)",
              flush=True)

    meta = {
        "format_version": 1,
        "model_id": MODEL_ID,
        "range_start_jd_tdb": START,
        "range_end_jd_tdb": END,
        "epoch_jd_tdb": EPOCH,
        "bodies": list(PRODUCT_BODIES),
        "segment_days": {k: SEGMENT_DAYS[k] for k in PRODUCT_BODIES},
        "degree": DEG,
        "integrator": {"method": "DOP853",
                       "rtol": INTEGRATOR_RTOL, "atol": INTEGRATOR_ATOL},
        "initial_conditions": "JPL DE440 (de440.bsp), JD 2451545.0 TDB",
        "gm_source": "NAIF gm_de440.tpc (DE440 values)",
        "interpolation_max_km": interp_km,
        "interpolation_max_arcsec": interp_arcsec,
        "energy_rel_drift": energy,
        "moon_included": False,
        "generated_by": "lab/nbody/generate_product.py",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    write_data_file(OUT, meta, series)
    size = OUT.stat().st_size
    print(f"wrote {OUT} ({size / 1e6:.1f} MB) in "
          f"{time.time() - t_start:.0f}s", flush=True)
    summary = {"meta": meta, "file_size_bytes": size,
               "file": str(OUT.relative_to(ROOT))}
    (LAB / "generation_product.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1))
    print("wrote lab/nbody/generation_product.json", flush=True)


if __name__ == "__main__":
    main()
