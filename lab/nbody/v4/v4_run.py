"""v4 製品積分: v3 (地球‐月相対座標版の定式化、dynamics2 の物理)
を条件A (DOP853、rtol=3e-14 / atol=1e-15) で J2000 から
1800〜2399 年を両方向へ積分する。v3_run.py との違いは:

- 許容誤差を条件Aに締めた (実験5・実験6 のゲート確定条件)。
  rtol=1e-13 の v3 生成では月の 600 年最大誤差が 150 秒角に
  達したが、その大半は積分器の数値ドリフトだったことが実験5
  (順方向: 締めた解で最大 14.90 秒角) と実験6 (逆方向: 同
  14.24 秒角) で確定し、条件Aでは両方向とも 60 秒角ゲートを
  合格した。v4 はこの条件で製品を生成し直す。
- 月の検証系列 (符号付き黄経差、6 時間間隔) を全点保存する
  (moon_series_v4_<dir>.npz)。チェックポイント再開が起きた
  場合に、再開点前後の月次平均残差の連続性を確認するため
  (実験5・6 の作法)。再開点 (元期からの日数) も記録する。

力モデル・初期条件・定式化は v3 と完全同一 (モデルF = 周波数
依存潮汐は実験6 で不採用が確定済みで、現行モデルを使う)。

1 回の積分で同時に:
- 惑星検証: 1 日間隔で DE440 と比較 (MODEL_SPEC §8 と同一条件)
- 月検証: 6 時間間隔で DE440 と比較
- 製品サンプル収集: 製品天体 (10 天体 + 月) の Chebyshev
  節点・検査点における位置 (SSB 座標に復元して記録)

DOP853 ステッパを直接駆動する (solve_ivp のブロック再開は位相
キックを注入するため)。チェックポイントは予防措置であり、再開
した場合は回数と再開点を partial JSON に記録する (隠さない)。

使い方:
  python v4_run.py fwd
  python v4_run.py bwd
出力 (v4/): samples_v4_<dir>.npz, moon_series_v4_<dir>.npz,
      validation_v4_partial_<dir>.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(LAB / "moon_diag"))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
import exp1_relative as e1  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris import dynamics  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, CHEBYSHEV_DEGREE as DEG, EPOCH_JD_TDB as EPOCH,
    RANGE_END_JD_TDB as END, RANGE_START_JD_TDB as START)

# 条件A (実験5・実験6 のゲート確定条件)
RTOL, ATOL = 3e-14, 1e-15
MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
PRODUCT_ALL = final_run.PRODUCT_ALL
BodyStats = final_run.BodyStats
API_NAME = final_run.API_NAME
build_segments = final_run.build_segments
load_y0 = final_run.load_y0


def b_to_ssb_state(yb, gm):
    """相対座標版の状態 (位置+速度) を SSB 状態へ復元する。"""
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
    vel[EARTH_I] = vel_b[EARTH_I] - fm * u
    vel[MOON_I] = vel_b[EARTH_I] + fe * u
    y = np.empty_like(yb)
    y[:3 * n] = pos.ravel()
    y[3 * n:] = vel.ravel()
    return y


def run(forward: bool):
    tag = "fwd" if forward else "bwd"
    sign = 1.0 if forward else -1.0
    span_total = (END - EPOCH) if forward else (EPOCH - START)
    y0, gm, eph = load_y0()
    n = len(gm)
    seg = build_segments()

    rhs_b = e1.make_rhs_b(gm)
    yb0 = e1.to_b_state(y0, gm)

    # この方向の製品サンプル時刻マップ (final_run と同一方式)
    sample_map: dict[float, list] = {}
    for key in PRODUCT_ALL:
        s = seg[key]
        lo = EPOCH if forward else START
        hi = END if forward else EPOCH
        for kind, times, per in (("node", s["node_times"], DEG + 1),
                                 ("chk", s["chk_times"], DEG)):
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
    moon_jd: list[float] = []
    moon_dlon: list[float] = []
    resume_points: list[float] = []

    ckpt_path = OUT / f"ckpt_v4_{tag}.npz"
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
            seg[key]["min_geo_km"] = ck[f"{key}_geo"]
        ps = json.loads(str(ck["planet_stats"]))
        for k, v in ps.items():
            planet_stats[k].load(v)
        moon_stats.load(json.loads(str(ck["moon_stats"])))
        earth_stats = json.loads(str(ck["earth_stats"]))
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
                 **{f"{k}_node": seg[k]["node_pos"] for k in PRODUCT_ALL},
                 **{f"{k}_chk": seg[k]["chk_pos"] for k in PRODUCT_ALL},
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
                else:
                    s["chk_pos"][si, k] = p
                d_km = float(np.linalg.norm(p - epos)) * AU_KM
                if d_km < s["min_geo_km"][si]:
                    s["min_geo_km"][si] = d_km
            prod_idx += 1
        if len(buf_jd) >= 20000:
            flush()
        if steps - last_ckpt_step >= 20000:
            flush()
            save_ckpt()
            last_ckpt_step = steps
            print(f"  {tag} t={t_new:.0f}d steps={steps} "
                  f"moon_max={moon_stats.max_abs:.2f} "
                  f"elapsed={time.time() - t_begin:.0f}s", flush=True)
    flush()
    yb_end = stepper.y
    y_end = b_to_ssb_state(yb_end, gm)
    e_end = dynamics.total_energy(y_end, gm)
    ckpt_path.unlink(missing_ok=True)

    np.savez(OUT / f"samples_v4_{tag}.npz",
             **{f"{k}_node": seg[k]["node_pos"] for k in PRODUCT_ALL},
             **{f"{k}_chk": seg[k]["chk_pos"] for k in PRODUCT_ALL},
             **{f"{k}_geo": seg[k]["min_geo_km"] for k in PRODUCT_ALL},
             y_end=y_end, yb_end=yb_end)
    np.savez(OUT / f"moon_series_v4_{tag}.npz",
             jd=np.array(moon_jd), dlon=np.array(moon_dlon))
    result = {
        "model_formulation": "earth_moon_relative_coordinates",
        "integrator_condition": "A (DOP853, rtol=3e-14, atol=1e-15)",
        "direction": tag, "steps": steps, "resumes": resumes,
        "resume_points_days_from_epoch": resume_points,
        "seconds": time.time() - t_begin,
        "energy_end": float(e_end),
        "planets_daily": {API_NAME.get(k, k): v.summary()
                          for k, v in planet_stats.items()},
        "moon_6h": moon_stats.summary(),
        "earth_ssb_km": {
            "max": earth_stats["max_pos_diff_km"],
            "rms": float(np.sqrt(earth_stats["sum_sq_km2"]
                                 / max(earth_stats["n"], 1))),
            "epochs": earth_stats["n"]},
    }
    (OUT / f"validation_v4_partial_{tag}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(json.dumps({k: result[k]
                      for k in ("direction", "steps", "resumes", "seconds")},
                     indent=1), flush=True)
    print(f"  {tag} moon max = {moon_stats.max_abs:.3f} arcsec", flush=True)
    for k, v in result["planets_daily"].items():
        print(f"  {tag} {k:8s} max = {v['max_arcsec']:.4f} arcsec",
              flush=True)


if __name__ == "__main__":
    run(forward=(sys.argv[1] == "fwd"))
