"""フェーズ3 (小惑星選定): 観測量の計算と比較・感度ランキング。

観測量 (フェーズ1の規約: 地心黄経は幾何学位置・同一 ε_A・TDB):
  mars_geo   火星の地心黄経残差 (対 DE440, 秒角, 符号付き)
  earth_hel  地球の日心黄経残差 (対 DE440, 秒角) と接線方向差 (km)
  mars_hel   火星の日心黄経残差 (対 DE440, 秒角)
  em_dist    地球‐火星距離の差 (自作 - DE440, km, 符号付き)

モード:
  step1    基準24 / ast30 / ast30z の統計と符号付き変化を出す
  ranking  候補ごとの寄与 (cand - ast30) を測り選定表を作る
DE440 参照 (日次格子) は asteroid_de440_daily.npz にキャッシュする。
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NB = HERE.parent
sys.path.insert(0, str(NB))
sys.path.insert(0, str(NB / "final"))
sys.path.insert(0, str(NB.parents[1] / "src"))

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH, RANGE_START_JD_TDB as START)

JD_ALL = START + np.arange(219153, dtype=float)
EPS_RAD = mc.EPS_RAD
CENTURY_JD = final_run.CENTURY_JD


def de440_ref():
    cache = HERE / "asteroid_de440_daily.npz"
    if cache.exists():
        z = np.load(cache)
        return z["jd"], z["pos"]
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    pos = np.stack([mc.de440_ssb(eph, k, JD_ALL)
                    for k in ("sun", "earth", "mars_barycenter")],
                   axis=1)
    np.savez_compressed(cache, jd=JD_ALL, pos=pos)
    return JD_ALL, pos


def _merge(jd_f, pos_f, jd_b, pos_b):
    m = jd_b < EPOCH
    jd = np.concatenate([jd_b[m], jd_f])
    pos = np.concatenate([pos_b[m], pos_f], axis=0)
    assert len(jd) == 219153 and np.allclose(jd, JD_ALL), len(jd)
    return jd, pos


def load_variant(tag):
    f = np.load(HERE / f"asteroid_series_{tag}_fwd.npz")
    b = np.load(HERE / f"asteroid_series_{tag}_bwd.npz")
    return _merge(f["jd_daily"], f["pos_daily"],
                  b["jd_daily"], b["pos_daily"])


def load_baseline():
    f = np.load(HERE / "states_main_fwd.npz")
    b = np.load(HERE / "states_main_bwd.npz")
    pf = f["pos_daily"][:, [0, 3, 5]]
    pb = b["pos_daily"][:, [0, 3, 5]]
    return _merge(f["jd_daily"], pf, b["jd_daily"], pb)


def _lon(rel):
    return mc.ecliptic_lonlat(rel)[0]


def observables(pos, ref):
    """pos/ref: (S, 3, 3) [sun, earth, mars] SSB 位置 (AU)。"""
    sun, earth, mars = pos[:, 0], pos[:, 1], pos[:, 2]
    rsun, rearth, rmars = ref[:, 0], ref[:, 1], ref[:, 2]
    out = {}
    out["mars_geo"] = mc.wrap_deg(
        _lon(mars - earth) - _lon(rmars - rearth)) * 3600.0
    rho, rho_d = earth - sun, rearth - rsun
    out["earth_hel"] = mc.wrap_deg(_lon(rho) - _lon(rho_d)) * 3600.0
    lam = np.radians(_lon(rho_d))
    t_ecl = np.stack([-np.sin(lam), np.cos(lam), np.zeros_like(lam)],
                     axis=1)
    ce, se = np.cos(EPS_RAD), np.sin(EPS_RAD)
    t_eq = np.stack([t_ecl[:, 0], ce * t_ecl[:, 1], se * t_ecl[:, 1]],
                    axis=1)
    out["earth_tan_km"] = np.einsum("ij,ij->i", rho - rho_d, t_eq) * AU_KM
    out["mars_hel"] = mc.wrap_deg(
        _lon(mars - sun) - _lon(rmars - rsun)) * 3600.0
    out["em_dist_km"] = (np.linalg.norm(mars - earth, axis=1)
                         - np.linalg.norm(rmars - rearth, axis=1)) * AU_KM
    return out


def stats(s):
    i = int(np.argmax(np.abs(s)))
    return {"max_abs": float(np.abs(s[i])), "signed_at_max": float(s[i]),
            "rms": float(np.sqrt(np.mean(s ** 2))),
            "jd_at_max": float(JD_ALL[i])}


def century_max(s):
    bounds = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
    out = {}
    for i, (label, lo) in enumerate(bounds):
        hi = bounds[i + 1][1] if i + 1 < len(bounds) else np.inf
        m = (JD_ALL >= lo) & (JD_ALL < hi)
        out[label] = float(np.abs(s[m]).max())
    return out


def step1():
    jd, ref = de440_ref()
    base = observables(load_baseline()[1], ref)
    a30 = observables(load_variant("ast30")[1], ref)
    a30z = observables(load_variant("ast30z")[1], ref)
    res = {"baseline": {}, "ast30": {}, "ast30z": {},
           "delta_ast30_minus_baseline": {},
           "delta_ast30z_minus_baseline": {}}
    for k in base:
        res["baseline"][k] = stats(base[k])
        res["ast30"][k] = stats(a30[k])
        res["ast30z"][k] = stats(a30z[k])
        res["delta_ast30_minus_baseline"][k] = stats(a30[k] - base[k])
        res["delta_ast30z_minus_baseline"][k] = stats(a30z[k] - base[k])
    res["century_max_mars_geo"] = {
        "baseline": century_max(base["mars_geo"]),
        "ast30": century_max(a30["mars_geo"])}
    res["century_max_earth_hel"] = {
        "baseline": century_max(base["earth_hel"]),
        "ast30": century_max(a30["earth_hel"])}
    (HERE / "asteroid_step1_results.json").write_text(
        json.dumps(res, indent=1))
    for k in base:
        print(f"{k:14s} base max {res['baseline'][k]['max_abs']:10.4f} "
              f"rms {res['baseline'][k]['rms']:9.4f} | "
              f"ast30 max {res['ast30'][k]['max_abs']:10.4f} "
              f"rms {res['ast30'][k]['rms']:9.4f} | "
              f"Δ max {res['delta_ast30_minus_baseline'][k]['max_abs']:9.4f} "
              f"rms {res['delta_ast30_minus_baseline'][k]['rms']:8.4f} | "
              f"Δz max {res['delta_ast30z_minus_baseline'][k]['max_abs']:9.5f}",
              flush=True)


def ranking():
    jd, ref = de440_ref()
    a30_pos = load_variant("ast30")[1]
    a30 = observables(a30_pos, ref)
    pool = json.loads((HERE / "asteroid_pool.json").read_text())["pool"]
    rows = []
    for p in pool:
        tag = f"cand_{p['number']}"
        obs = observables(load_variant(tag)[1], ref)
        row = {"number": p["number"], "name": p["name"],
               "gm_km3_s2": p["gm_km3_s2"], "gm_source": p["gm_source"],
               "density_rank": p["carry"]["density_rank"],
               "a_au": p["elements"]["a_au"]}
        for k in ("earth_hel", "mars_hel", "mars_geo", "em_dist_km",
                  "earth_tan_km"):
            d = obs[k] - a30[k]
            row[f"d_{k}"] = stats(d)
        row["composite_rms"] = max(row["d_earth_hel"]["rms"],
                                   row["d_mars_hel"]["rms"])
        rows.append(row)
        print(f"{tag:12s} composite RMS "
              f"{row['composite_rms']:.5f}\" "
              f"(earth {row['d_earth_hel']['rms']:.5f}, "
              f"mars {row['d_mars_hel']['rms']:.5f}, "
              f"EMdist RMS {row['d_em_dist_km']['rms']:.2f} km)",
              flush=True)
    ctrl = {}
    for tag in ("camilla_alt", "phantom"):
        obs = observables(load_variant(tag)[1], ref)
        ctrl[tag] = {k: stats(obs[k] - a30[k]) for k in obs}
        print(f"control {tag}: earth RMS "
              f"{ctrl[tag]['earth_hel']['rms']:.5f}, mars RMS "
              f"{ctrl[tag]['mars_hel']['rms']:.5f}", flush=True)
    rows.sort(key=lambda r: -r["composite_rms"])
    floor = max(ctrl["phantom"]["earth_hel"]["rms"],
                ctrl["phantom"]["mars_hel"]["rms"])
    out = {"floor_phantom_composite_rms": floor,
           "camilla_alt_vs_production": ctrl["camilla_alt"],
           "phantom": ctrl["phantom"],
           "ranking": rows,
           "selected_top64_additions": [
               r["number"] for r in rows[:34]]}
    (HERE / "asteroid_ranking.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(f"phantom floor (composite RMS): {floor:.5f}\"", flush=True)
    print("top 34:", out["selected_top64_additions"], flush=True)


if __name__ == "__main__":
    {"step1": step1, "ranking": ranking}[sys.argv[1]]()
