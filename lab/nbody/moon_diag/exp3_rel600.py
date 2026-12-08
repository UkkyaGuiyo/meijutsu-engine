"""実験3: 相対座標版 (実験1の (b)) で 600 年全体を測り直す。

力モデルは最終モデルと完全同一 (dynamics2、35 天体、τ_E=641.6s、
rtol=1e-13/atol=1e-14、再開なし連続積分)。積分変数だけを
「地球‐月重心 + 地球‐月相対状態」に変える (exp1_relative.make_rhs_b)。
積分は final_run.py と同じく DOP853 ステッパ直接駆動 + dense output。

1 回の積分で同時に:
- 月検証: 6 時間間隔、符号付き Δλ 系列を保存 (奇・偶分解用)
- 惑星回帰: 1 日間隔で v2 (validation_final.json) と同じ統計

使い方:
  python exp3_rel600.py fwd
  python exp3_rel600.py bwd
出力 (moon_diag/): exp3_partial_<dir>.json, exp3_series_<dir>.npz
チェックポイント: exp3_ckpt_<dir>.npz (再開時はステッパ再構築が
1 回入る。再開回数は partial JSON に記録する)。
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
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(DIAG))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
import exp1_relative as e1  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH, RANGE_END_JD_TDB as END,
    RANGE_START_JD_TDB as START)

CFG = final_run.CFG
RTOL, ATOL = final_run.RTOL, final_run.ATOL
MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
BodyStats = final_run.BodyStats
API_NAME = final_run.API_NAME


def run(forward: bool):
    tag = "fwd" if forward else "bwd"
    sign = 1.0 if forward else -1.0
    span_total = (END - EPOCH) if forward else (EPOCH - START)
    y0, gm, eph = final_run.load_y0()
    n = len(gm)
    gm_e, gm_m = gm[EARTH_I], gm[MOON_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot

    rhs_b = e1.make_rhs_b(gm)
    yb0 = e1.to_b_state(y0, gm)

    def fun(t, y):
        return rhs_b(t, y)

    if forward:
        stepper_fun = fun
    else:
        def stepper_fun(t, y):
            return -fun(-t, y)

    val_offsets = np.arange(0.0, span_total + 1e-9, 0.25)
    val_jds = EPOCH + sign * val_offsets

    planet_stats = {MAIN_KEYS[i]: BodyStats()
                    for i in range(N_MAIN) if MAIN_KEYS[i] != "earth"}
    moon_stats = BodyStats()
    earth_stats = {"max_pos_diff_km": 0.0, "sum_sq_km2": 0.0, "n": 0}
    moon_series: list[np.ndarray] = []

    ckpt_path = DIAG / f"exp3_ckpt_{tag}.npz"
    t_start_step = 0.0
    y_start = yb0
    val_idx0 = 0
    steps0 = 0
    resumes = 0
    if ckpt_path.exists():
        ck = np.load(ckpt_path)
        t_start_step = float(ck["t"])
        y_start = ck["y"]
        val_idx0 = int(ck["val_idx"])
        steps0 = int(ck["steps"])
        resumes = int(ck["resumes"]) + 1
        ps = json.loads(str(ck["planet_stats"]))
        for k, v in ps.items():
            planet_stats[k].load(v)
        moon_stats.load(json.loads(str(ck["moon_stats"])))
        earth_stats = json.loads(str(ck["earth_stats"]))
        if len(ck["moon_dlon"]) > 0:
            moon_series.append(ck["moon_dlon"])
        print(f"  {tag}: resuming from checkpoint t={t_start_step:.0f}d "
              f"(resume #{resumes})", flush=True)

    stepper = Dop853(stepper_fun, t_start_step, y_start, span_total,
                     rtol=RTOL, atol=ATOL)

    val_idx = val_idx0
    buf_jd: list[float] = []
    buf_pos: list[np.ndarray] = []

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
        for i, key in enumerate(MAIN_KEYS):
            if key == "earth":
                d = np.linalg.norm(earth_my - earth_ref, axis=1) * AU_KM
                earth_stats["max_pos_diff_km"] = max(
                    earth_stats["max_pos_diff_km"], float(d.max()))
                earth_stats["sum_sq_km2"] += float((d ** 2).sum())
                earth_stats["n"] += len(jd)
                continue
            daily = np.abs((jd - np.round(jd))) < 1e-9
            if key == "moon":
                dlon, dlat, dpos = mc.moon_dlon_arcsec(pos, ref)
                moon_stats.add(jd, np.abs(dlon), dlat, dpos)
                moon_series.append(dlon.copy())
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
        flush()
        np.savez(ckpt_path, t=stepper.t, y=stepper.y,
                 val_idx=val_idx, steps=steps, resumes=resumes,
                 planet_stats=json.dumps(
                     {k: v.state() for k, v in planet_stats.items()}),
                 moon_stats=json.dumps(moon_stats.state()),
                 earth_stats=json.dumps(earth_stats),
                 moon_dlon=(np.concatenate(moon_series)
                            if moon_series else np.zeros(0)))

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
            pos_b = yb_s[:3 * n].reshape(n, 3)
            pos = pos_b.copy()
            r = pos_b[MOON_I]
            pos[EARTH_I] = pos_b[EARTH_I] - fm * r
            pos[MOON_I] = pos_b[EARTH_I] + fe * r
            buf_pos.append(pos[:N_MAIN].copy())
            buf_jd.append(float(val_jds[val_idx]))
            val_idx += 1
        if len(buf_jd) >= 20000:
            flush()
        if steps - last_ckpt_step >= 20000:
            save_ckpt()
            last_ckpt_step = steps
            print(f"  {tag} t={t_new:.0f}d steps={steps} "
                  f"moon_max={moon_stats.max_abs:.2f} "
                  f"elapsed={time.time() - t_begin:.0f}s", flush=True)
    flush()
    ckpt_path.unlink(missing_ok=True)

    dlon_all = (np.concatenate(moon_series) if moon_series
                else np.zeros(0))
    np.savez(DIAG / f"exp3_series_{tag}.npz",
             offsets=val_offsets[:len(dlon_all)], dlon=dlon_all)
    result = {
        "experiment": "exp3_relative_coords_600y",
        "direction": tag, "steps": steps, "resumes": resumes,
        "seconds": time.time() - t_begin,
        "planets_daily": {API_NAME.get(k, k): v.summary()
                          for k, v in planet_stats.items()},
        "moon_6h": moon_stats.summary(),
        "earth_ssb_km": {
            "max": earth_stats["max_pos_diff_km"],
            "rms": float(np.sqrt(earth_stats["sum_sq_km2"]
                                 / max(earth_stats["n"], 1))),
            "epochs": earth_stats["n"]},
    }
    (DIAG / f"exp3_partial_{tag}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(f"  {tag} moon max = {moon_stats.max_abs:.3f} arcsec "
          f"steps={steps} resumes={resumes}", flush=True)
    for k, v in result["planets_daily"].items():
        print(f"  {tag} {k:8s} max = {v['max_arcsec']:.4f} arcsec",
              flush=True)


if __name__ == "__main__":
    run(forward=(sys.argv[1] == "fwd"))
