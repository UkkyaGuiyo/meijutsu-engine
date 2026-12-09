"""Ver1 (v1.0.0) 製品データセットの生成積分。

基礎構成は変種 C (ast24c) で確定 (KBO 個別10+リング36、太陽
J2+LT、小惑星は現行24、総計81天体、月の物理は v4 のまま)。
物理・定式化・条件は v5 と同一 (地球‐月相対座標、条件A:
DOP853 rtol=3e-14 / atol=1e-15、J2000 から両方向へ連続積分、
右辺は rhs_jit + planet_physics)。

v5 との違いは係数化の標本採取経路のみ (Ver1 完成計画の実施
事項1)。測定系の整備 (MEASUREMENT_FIXES_REPORT) で、保存系列の
後処理では係数化誤差の作業予算 (月 0.1″ / 惑星 0.001″) に
届かないことが分かり、標本採取から作り直すことになった:

- 区間長を天体別に短縮: 水星 8→2 日、金星 16→8 日、地球
  16→8 日、月 8→4 日、火星 32→16 日。他は v5 のまま。
- 未使用標本点での厳密評価のため、従来の検査点 (chk、区間
  あたり 13 点) に加え、高速天体 (水星・金星・地球・月・火星)
  には Chebyshev–Gauss 点 16 点/区間 (xchk) を追加で採取する。
  どちらも当てはめ (次数13・Lobatto 節点) には使わない。

チェックポイントは v5 と同じ予防措置で、再開回数は partial
JSON に記録する (隠さない)。

使い方:
  python v6_run.py <fwd|bwd>
出力 (v6/): samples_v6_<dir>.npz, moon_series_v6_<dir>.npz,
      validation_v6_partial_<dir>.json
環境変数: V6_MAX_DAYS (検証用の打ち切り), V6_CKPT_STEPS
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
OUT = HERE
for p in (str(LAB), str(LAB / "final"), str(LAB / "precision"),
          str(LAB / "rhs_jit"), str(ROOT / "src"), str(LAB / "v5")):
    sys.path.insert(0, p)

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
import planet_physics as pp  # noqa: E402
import v5_system  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, CHEBYSHEV_DEGREE as DEG, EPOCH_JD_TDB as EPOCH,
    RANGE_END_JD_TDB as END, RANGE_START_JD_TDB as START)

RTOL, ATOL = 3e-14, 1e-15  # 条件A
MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
PRODUCT_ALL = final_run.PRODUCT_ALL
BodyStats = final_run.BodyStats
API_NAME = final_run.API_NAME

# Ver1 の区間長 (日)。v5 (= model.SEGMENT_DAYS + moon 8) からの
# 変更は docstring 参照。
SEGMENT_DAYS_V6 = {
    "sun": 32.0,
    "mercury": 2.0,
    "venus": 8.0,
    "earth": 8.0,
    "moon": 4.0,
    "mars_barycenter": 16.0,
    "jupiter_barycenter": 64.0,
    "saturn_barycenter": 96.0,
    "uranus_barycenter": 128.0,
    "neptune_barycenter": 192.0,
    "pluto_barycenter": 128.0,
}
XCHK_KEYS = {"mercury", "venus", "earth", "moon", "mars_barycenter"}
N_XCHK = 16


def build_segments_v6():
    seg = {}
    for key in PRODUCT_ALL:
        length = SEGMENT_DAYS_V6[key]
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
        node_tau = np.cos(np.pi * (DEG - k) / DEG)
        node_times = mid[:, None] + half[:, None] * node_tau[None, :]
        kc = np.arange(DEG)
        chk_tau = np.cos(np.pi * (DEG - kc - 0.5) / DEG)
        chk_times = mid[:, None] + half[:, None] * chk_tau[None, :]
        n_x = N_XCHK if key in XCHK_KEYS else 0
        if n_x:
            kx = np.arange(n_x)
            x_tau = np.cos(np.pi * (kx + 0.5) / n_x)
            xchk_times = mid[:, None] + half[:, None] * x_tau[None, :]
        else:
            xchk_times = np.zeros((len(starts), 0))
        seg[key] = {
            "starts": starts, "ends": ends,
            "node_times": node_times, "chk_times": chk_times,
            "xchk_times": xchk_times,
            "node_pos": np.zeros((len(starts), DEG + 1, 3)),
            "chk_pos": np.zeros((len(starts), DEG, 3)),
            "xchk_pos": np.zeros((len(starts), n_x, 3)),
            "min_geo_km": np.full(len(starts), np.inf),
        }
    return seg


def b_to_ssb_state(yb, gm):
    """相対座標版の状態 (位置+速度) を SSB 状態へ復元する (v5 と同一)。"""
    n = len(gm)
    gm_e, gm_m = gm[EARTH_I], gm[MOON_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    pos_b = yb[:3 * n].reshape(n, 3)
    vel_b = yb[3 * n:].reshape(n, 3)
    pos = pos_b.copy()
    vel = vel_b.copy()
    r = pos_b[MOON_I]
    u = vel_b[MOON_I]
    pos[EARTH_I] = pos_b[EARTH_I] - fm * r
    pos[MOON_I] = pos_b[EARTH_I] + fe * r
    vel[EARTH_I] = pos_b[EARTH_I] - fm * u
    vel[MOON_I] = vel_b[EARTH_I] + fe * u
    y = np.empty_like(yb)
    y[:3 * n] = pos.ravel()
    y[3 * n:] = vel.ravel()
    return y


def newton_energy(y, gm):
    n = len(gm)
    pos = y[:3 * n].reshape(n, 3)
    vel = y[3 * n:].reshape(n, 3)
    ke = 0.5 * float((gm[:, None] * vel ** 2).sum())
    pe = 0.0
    for i in range(n):
        d = pos[i + 1:] - pos[i]
        r = np.sqrt((d ** 2).sum(axis=1))
        pe -= float((gm[i] * gm[i + 1:] / r).sum())
    return ke + pe


def run(forward: bool):
    tag = "fwd" if forward else "bwd"
    sign = 1.0 if forward else -1.0
    span_total = (END - EPOCH) if forward else (EPOCH - START)
    if os.environ.get("V6_MAX_DAYS"):
        span_total = min(span_total, float(os.environ["V6_MAX_DAYS"]))
    ckpt_every = int(os.environ.get("V6_CKPT_STEPS", "40000"))
    y0, gm, _names = v5_system.build_system("ast24c")
    n = len(gm)
    _y0m, _gmm, eph = final_run.load_y0()
    seg = build_segments_v6()

    rhs_b = pp.make_rhs_b(gm, j2_on=True, lt_on=True)
    yb0 = pp.to_b_state(y0, gm)

    sample_map: dict[float, list] = {}
    for key in PRODUCT_ALL:
        s = seg[key]
        lo = EPOCH if forward else START
        hi = END if forward else EPOCH
        for kind, times, per in (("node", s["node_times"], DEG + 1),
                                 ("chk", s["chk_times"], DEG),
                                 ("xchk", s["xchk_times"],
                                  s["xchk_times"].shape[1])):
            if per == 0:
                continue
            flat = times.ravel()
            sel = np.where((flat >= lo - 1e-9) & (flat <= hi + 1e-9))[0]
            for fi in sel:
                jd = float(flat[fi])
                sample_map.setdefault(round(jd, 6), []).append(
                    (key, kind, int(fi // per), int(fi % per)))
    product_times = sorted(sample_map.keys())
    val_offsets = np.arange(0.0, span_total + 1e-9, 0.25)
    val_jds = EPOCH + sign * val_offsets

    planet_stats = {MAIN_KEYS[i]: BodyStats()
                    for i in range(N_MAIN) if MAIN_KEYS[i] != "earth"}
    moon_stats = BodyStats()
    earth_stats = {"max_pos_diff_km": 0.0, "sum_sq_km2": 0.0, "n": 0}
    em_stats = {"max_abs_km": 0.0, "sum_sq_km2": 0.0, "n": 0}
    moon_jd: list[float] = []
    moon_dlon: list[float] = []
    resume_points: list[float] = []

    ckpt_path = OUT / f"ckpt_v6_{tag}.npz"
    t_start_step = 0.0
    yb_start = yb0
    val_idx0 = 0
    prod_idx0 = 0
    steps0 = 0
    resumes = 0
    if ckpt_path.exists():
        ck = np.load(ckpt_path, allow_pickle=True)
        t_start_step = float(ck["t"])
        yb_start = ck["yb"]
        val_idx0 = int(ck["val_idx"])
        prod_idx0 = int(ck["prod_idx"])
        steps0 = int(ck["steps"])
        resumes = int(ck["resumes"]) + 1
        resume_points = [float(x) for x in ck["resume_points"]]
        resume_points.append(t_start_step)
        moon_jd = [float(x) for x in ck["moon_jd"]]
        moon_dlon = [float(x) for x in ck["moon_dlon"]]
        for key in PRODUCT_ALL:
            seg[key]["node_pos"] = ck[f"{key}_node"]
            seg[key]["chk_pos"] = ck[f"{key}_chk"]
            seg[key]["xchk_pos"] = ck[f"{key}_xchk"]
            seg[key]["min_geo_km"] = ck[f"{key}_geo"]
        ps = json.loads(str(ck["planet_stats"]))
        for k, v in ps.items():
            planet_stats[k].load(v)
        moon_stats.load(json.loads(str(ck["moon_stats"])))
        earth_stats = json.loads(str(ck["earth_stats"]))
        em_stats = json.loads(str(ck["em_stats"]))
        print(f"  {tag}: resuming from checkpoint t={t_start_step:.0f}d "
              f"(resume #{resumes})", flush=True)

    def fun(t, y):
        return rhs_b(t, y)

    if forward:
        stepper_fun = fun
    else:
        def stepper_fun(t, y):
            return -fun(-t, y)

    stepper = Dop853(stepper_fun, t_start_step, yb_start, span_total,
                     rtol=RTOL, atol=ATOL)

    val_idx = val_idx0
    prod_idx = prod_idx0
    order = np.argsort([abs(jd - EPOCH) for jd in product_times],
                       kind="stable")
    product_times = [product_times[i] for i in order]
    prod_offsets = np.array([abs(jd - EPOCH) for jd in product_times])
    buf_jd: list[float] = []
    buf_pos: list[np.ndarray] = []
    MARS_I = MAIN_KEYS.index("mars_barycenter")

    def flush():
        if not buf_jd:
            return
        jd = np.array(buf_jd)
        pos = np.array(buf_pos)  # (S, N_MAIN, 3) SSB
        ref = np.zeros((len(jd), N_MAIN, 3))
        for i, key in enumerate(MAIN_KEYS):
            ref[:, i] = mc.de440_ssb(eph, key, jd)
        earth_my = pos[:, EARTH_I]
        earth_ref = ref[:, EARTH_I]
        daily_all = np.abs((jd - np.round(jd))) < 1e-9
        if daily_all.any():
            d_my = np.linalg.norm(
                pos[daily_all, MARS_I] - earth_my[daily_all], axis=1)
            d_ref = np.linalg.norm(
                ref[daily_all, MARS_I] - earth_ref[daily_all], axis=1)
            dd = np.abs(d_my - d_ref) * AU_KM
            em_stats["max_abs_km"] = max(em_stats["max_abs_km"],
                                         float(dd.max()))
            em_stats["sum_sq_km2"] += float((dd ** 2).sum())
            em_stats["n"] += int(daily_all.sum())
        for i, key in enumerate(MAIN_KEYS):
            if key == "earth":
                d = np.linalg.norm(earth_my - earth_ref, axis=1) * AU_KM
                earth_stats["max_pos_diff_km"] = max(
                    earth_stats["max_pos_diff_km"], float(d.max()))
                earth_stats["sum_sq_km2"] += float((d ** 2).sum())
                earth_stats["n"] += len(jd)
                continue
            daily = daily_all
            if key == "moon":
                dlon, dlat, dpos = mc.moon_dlon_arcsec(pos, ref)
                moon_stats.add(jd, np.abs(dlon), dlat, dpos)
                moon_jd.extend(float(x) for x in jd)
                moon_dlon.extend(float(x) for x in dlon)
                if daily.any():
                    planet_stats[key].add(jd[daily], np.abs(dlon[daily]),
                                          dlat[daily], dpos[daily])
                continue
            if not daily.any():
                continue
            my_rel = pos[daily, i] - earth_my[daily]
            ref_rel = ref[daily, i] - earth_ref[daily]
            my_lon, my_lat = mc.ecliptic_lonlat(my_rel)
            ref_lon, ref_lat = mc.ecliptic_lonlat(ref_rel)
            dlon = np.abs(mc.wrap_deg(my_lon - ref_lon)) * 3600.0
            dlat = (my_lat - ref_lat) * 3600.0
            dpos = np.linalg.norm(my_rel - ref_rel, axis=1) * AU_KM
            planet_stats[key].add(jd[daily], dlon, dlat, dpos)
        buf_jd.clear()
        buf_pos.clear()

    def save_ckpt():
        np.savez(ckpt_path, t=stepper.t, yb=stepper.y,
                 val_idx=val_idx, prod_idx=prod_idx, steps=steps,
                 resumes=resumes,
                 resume_points=np.array(resume_points),
                 moon_jd=np.array(moon_jd), moon_dlon=np.array(moon_dlon),
                 planet_stats=json.dumps(
                     {k: v.state() for k, v in planet_stats.items()}),
                 moon_stats=json.dumps(moon_stats.state()),
                 earth_stats=json.dumps(earth_stats),
                 em_stats=json.dumps(em_stats),
                 **{f"{k}_node": seg[k]["node_pos"] for k in PRODUCT_ALL},
                 **{f"{k}_chk": seg[k]["chk_pos"] for k in PRODUCT_ALL},
                 **{f"{k}_xchk": seg[k]["xchk_pos"] for k in PRODUCT_ALL},
                 **{f"{k}_geo": seg[k]["min_geo_km"] for k in PRODUCT_ALL})

    steps = steps0
    t_begin = time.time()
    last_ckpt_step = steps
    while stepper.status == "running":
        stepper.step()
        steps += 1
        interp = stepper.dense_output()
        t_new = stepper.t
        while val_idx < len(val_offsets) and \
                val_offsets[val_idx] <= t_new + 1e-12:
            yb_s = interp(val_offsets[val_idx])
            y_s = b_to_ssb_state(yb_s, gm)
            buf_pos.append(y_s[:3 * n].reshape(n, 3)[:N_MAIN].copy())
            buf_jd.append(float(val_jds[val_idx]))
            val_idx += 1
        while prod_idx < len(prod_offsets) and \
                prod_offsets[prod_idx] <= t_new + 1e-12:
            jd_key = product_times[prod_idx]
            yb_s = interp(prod_offsets[prod_idx])
            y_s = b_to_ssb_state(yb_s, gm)
            pos = y_s[:3 * n].reshape(n, 3)
            epos = pos[EARTH_I]
            for key, kind, si, k in sample_map[jd_key]:
                bi = MAIN_KEYS.index(key)
                p = pos[bi]
                s = seg[key]
                if kind == "node":
                    s["node_pos"][si, k] = p
                elif kind == "chk":
                    s["chk_pos"][si, k] = p
                else:
                    s["xchk_pos"][si, k] = p
                d_km = float(np.linalg.norm(p - epos)) * AU_KM
                if d_km < s["min_geo_km"][si]:
                    s["min_geo_km"][si] = d_km
            prod_idx += 1
        if len(buf_jd) >= 20000:
            flush()
        if steps - last_ckpt_step >= ckpt_every:
            flush()
            save_ckpt()
            last_ckpt_step = steps
            print(f"  v6 {tag} t={t_new:.0f}d steps={steps} "
                  f"moon_max={moon_stats.max_abs:.2f} "
                  f"elapsed={time.time() - t_begin:.0f}s", flush=True)
    flush()
    yb_end = stepper.y
    y_end = b_to_ssb_state(yb_end, gm)
    e_start = newton_energy(y0, gm)
    e_end = newton_energy(y_end, gm)
    ckpt_path.unlink(missing_ok=True)

    np.savez(OUT / f"samples_v6_{tag}.npz",
             **{f"{k}_node": seg[k]["node_pos"] for k in PRODUCT_ALL},
             **{f"{k}_chk": seg[k]["chk_pos"] for k in PRODUCT_ALL},
             **{f"{k}_xchk": seg[k]["xchk_pos"] for k in PRODUCT_ALL},
             **{f"{k}_geo": seg[k]["min_geo_km"] for k in PRODUCT_ALL},
             y_end=y_end, yb_end=yb_end)
    np.savez(OUT / f"moon_series_v6_{tag}.npz",
             jd=np.array(moon_jd), dlon=np.array(moon_dlon))
    result = {
        "variant": "ast24c",
        "model_formulation": "earth_moon_relative_coordinates",
        "integrator_condition": "A (DOP853, rtol=3e-14, atol=1e-15)",
        "rhs": "rhs_jit (numba JIT of dynamics2 accelerations2) "
               "+ planet_physics solar J2 + Lense-Thirring",
        "segment_days_v6": SEGMENT_DAYS_V6,
        "n_bodies": n,
        "direction": tag, "steps": steps, "resumes": resumes,
        "resume_points_days_from_epoch": resume_points,
        "seconds": time.time() - t_begin,
        "newton_energy_rel_drift_diag": float(
            abs((e_end - e_start) / e_start)),
        "planets_daily": {API_NAME.get(k, k): v.summary()
                          for k, v in planet_stats.items()},
        "moon_6h": moon_stats.summary(),
        "earth_ssb_km": {
            "max": earth_stats["max_pos_diff_km"],
            "rms": float(np.sqrt(earth_stats["sum_sq_km2"]
                                 / max(earth_stats["n"], 1))),
            "epochs": earth_stats["n"]},
        "earth_mars_distance_km": {
            "max_abs": em_stats["max_abs_km"],
            "rms": float(np.sqrt(em_stats["sum_sq_km2"]
                                 / max(em_stats["n"], 1))),
            "epochs": em_stats["n"]},
    }
    (OUT / f"validation_v6_partial_{tag}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(json.dumps({k: result[k] for k in
                      ("variant", "direction", "steps", "resumes",
                       "seconds")}, indent=1), flush=True)
    print(f"  v6 {tag} moon max = {moon_stats.max_abs:.3f} arcsec",
          flush=True)
    for k, v in result["planets_daily"].items():
        print(f"  v6 {tag} {k:8s} max = {v['max_arcsec']:.4f} arcsec",
              flush=True)


if __name__ == "__main__":
    run(forward=(sys.argv[1] == "fwd"))
