"""v3 製品積分: 地球‐月相対座標版の定式化で 35 天体 (主天体11 +
小惑星24) を dynamics2 の物理 (EIH・地球/月の重力場・潮汐
τ_E=641.6s) で J2000 から 1800〜2399 年を両方向へ rtol=1e-13 で
積分する。final_run.py (v2、SSB 座標版) との違いは積分変数だけ:

- 地球と月の代わりに「地球‐月重心の SSB 状態」と「相対状態
  r = x_M - x_E, u = v_M - v_E」を積分変数にする
  (moon_diag/exp1_relative.make_rhs_b)。力の評価は内部で元の
  配置に復元して dynamics2.accelerations2 を呼ぶため、力モデル・
  初期条件・許容誤差は v2 と完全同一。違うのは積分変数と誤差
  制御が掛かる対象だけ。
- 根拠: moon_diag/REPORT_EXP3_600Y.md (実験3)。同じ定式化の
  600 年再測定で惑星も改善した (金星 0.3658→0.0588 秒角など)。

1 回の積分で同時に:
- 惑星検証: 1 日間隔で DE440 と比較 (MODEL_SPEC §8 と同一条件)
- 月検証: 6 時間間隔で DE440 と比較
- 製品サンプル収集: 製品天体 (10 天体 + 月候補) の Chebyshev
  節点・検査点における位置 (SSB 座標に復元して記録)

DOP853 ステッパを直接駆動する (solve_ivp のブロック再開は位相
キックを注入するため)。チェックポイントは予防措置であり、再開
した場合は回数を partial JSON に記録する (隠さない)。

使い方:
  python v3_run.py fwd
  python v3_run.py bwd
出力 (v3/): samples_v3_<dir>.npz, validation_v3_partial_<dir>.json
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

RTOL, ATOL = final_run.RTOL, final_run.ATOL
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

    ckpt_path = OUT / f"ckpt_v3_{tag}.npz"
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

    np.savez(OUT / f"samples_v3_{tag}.npz",
             **{f"{k}_node": seg[k]["node_pos"] for k in PRODUCT_ALL},
             **{f"{k}_chk": seg[k]["chk_pos"] for k in PRODUCT_ALL},
             **{f"{k}_geo": seg[k]["min_geo_km"] for k in PRODUCT_ALL},
             y_end=y_end, yb_end=yb_end)
    result = {
        "model_formulation": "earth_moon_relative_coordinates",
        "direction": tag, "steps": steps, "resumes": resumes,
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
    (OUT / f"validation_v3_partial_{tag}.json").write_text(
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
