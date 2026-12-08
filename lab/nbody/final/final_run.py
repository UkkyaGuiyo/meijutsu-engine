"""最終積分 (最終段ステップ2+3): 35 天体 (主天体11 + 小惑星24) を
dynamics2 の物理 (EIH・地球/月の重力場・潮汐 τ_E=641.6s、小惑星は
点質量として全天体と相互作用し小惑星同士も含む) で J2000 から
1800〜2399 年を両方向へ rtol=1e-13・再開なし連続積分する。

1 回の積分で同時に:
- 惑星検証: 1 日間隔で DE440 と比較 (MODEL_SPEC §8 と同一条件)
- 月検証: 6 時間間隔で DE440 と比較
- 製品サンプル収集: 製品天体 (10 天体 + 月候補) の Chebyshev
  節点・検査点における位置

DOP853 ステッパを直接駆動する (solve_ivp のブロック再開は位相
キックを注入するため。VALIDATION_MOON_600Y.md §7)。
チェックポイントは予防措置 (再開時はステッパ再構築が 1 回入る)。

使い方:
  python final_run.py fwd
  python final_run.py bwd
出力 (final/): samples_<dir>.npz, validation_partial_<dir>.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris import dynamics, dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, CHEBYSHEV_DEGREE as DEG, EPOCH_JD_TDB as EPOCH,
    INTEGRATION_BODIES, PRODUCT_BODIES, RANGE_END_JD_TDB as END,
    RANGE_START_JD_TDB as START, SEGMENT_DAYS)

OUT = Path(__file__).resolve().parent
TAU_E = 641.6
RTOL, ATOL = 1e-13, 1e-14
CFG = ModelConfig(tau_e_seconds=TAU_E)

SEGMENT_DAYS_ALL = dict(SEGMENT_DAYS)
SEGMENT_DAYS_ALL["moon"] = 8.0
PRODUCT_ALL = list(dict.fromkeys(list(PRODUCT_BODIES) + ["moon"]))
MAIN_KEYS = [k for k, _t, _g in INTEGRATION_BODIES]
N_MAIN = len(MAIN_KEYS)
EARTH_I = MAIN_KEYS.index("earth")
MOON_I = MAIN_KEYS.index("moon")

CENTURY_JD = {
    "1800s": 2378497.0, "1900s": 2415021.0, "2000s": 2451545.0,
    "2100s": 2488070.0, "2200s": 2524594.0, "2300s": 2560118.0,
}
API_NAME = {"mars_barycenter": "mars", "jupiter_barycenter": "jupiter",
            "saturn_barycenter": "saturn", "uranus_barycenter": "uranus",
            "neptune_barycenter": "neptune", "pluto_barycenter": "pluto"}


def build_segments():
    seg = {}
    for key in PRODUCT_ALL:
        length = SEGMENT_DAYS_ALL[key]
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
        seg[key] = {
            "starts": starts, "ends": ends,
            "node_times": node_times, "chk_times": chk_times,
            "node_pos": np.zeros((len(starts), DEG + 1, 3)),
            "chk_pos": np.zeros((len(starts), DEG, 3)),
            "min_geo_km": np.full(len(starts), np.inf),
        }
    return seg


class BodyStats:
    def __init__(self):
        self.n = 0
        self.sum_abs = 0.0
        self.sum_sq = 0.0
        self.max_abs = 0.0
        self.max_dlat = 0.0
        self.max_dpos = 0.0
        self.by_century = {k: 0.0 for k in CENTURY_JD}

    def add(self, jd, dlon_abs, dlat, dpos):
        self.n += len(jd)
        self.sum_abs += float(dlon_abs.sum())
        self.sum_sq += float((dlon_abs ** 2).sum())
        self.max_abs = max(self.max_abs, float(dlon_abs.max()))
        self.max_dlat = max(self.max_dlat, float(np.abs(dlat).max()))
        self.max_dpos = max(self.max_dpos, float(dpos.max()))
        bounds = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
        for name, cjd in bounds:
            nxt = min([v for _n, v in bounds if v > cjd] + [END])
            sel = (jd >= cjd) & (jd < nxt)
            if sel.any():
                self.by_century[name] = max(
                    self.by_century[name], float(dlon_abs[sel].max()))

    def summary(self):
        return {"epochs": self.n, "max_arcsec": self.max_abs,
                "mean_arcsec": self.sum_abs / max(self.n, 1),
                "rms_arcsec": float(np.sqrt(self.sum_sq / max(self.n, 1))),
                "max_abs_dlat_arcsec": self.max_dlat,
                "max_pos_diff_km": self.max_dpos,
                "max_by_century_arcsec": self.by_century}

    def state(self):
        return self.__dict__.copy()

    def load(self, s):
        self.__dict__.update(s)


def load_y0():
    z = np.load(OUT / "asteroid_ic_j2000.npz")
    y_ast = z["y"]
    gm = z["gm"]
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    y_main = mc.load_initial_state(eph)
    n = len(gm)
    y0 = y_ast.copy()
    # 主天体は DE440 J2000 の正本状態で置き換える (小惑星だけ導出値を使う)
    y0[:3 * N_MAIN] = y_main[:3 * N_MAIN]
    y0[3 * n:3 * n + 3 * N_MAIN] = y_main[3 * N_MAIN:]
    # 35 天体系の重心静止系へ再センタリング
    pos = y0[:3 * n].reshape(n, 3)
    vel = y0[3 * n:].reshape(n, 3)
    mtot = gm.sum()
    pos -= (gm[:, None] * pos).sum(axis=0) / mtot
    vel -= (gm[:, None] * vel).sum(axis=0) / mtot
    return y0, gm, eph


def run(forward: bool):
    tag = "fwd" if forward else "bwd"
    sign = 1.0 if forward else -1.0
    span_total = (END - EPOCH) if forward else (EPOCH - START)
    y0, gm, eph = load_y0()
    n = len(gm)
    seg = build_segments()

    # この方向の製品サンプル時刻マップ: round(jd,6) -> [(key, kind, si, k)]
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
    # 検証時刻: 0.25 日グリッド (月) 。惑星はそのうち整数日を使う。
    val_offsets = np.arange(0.0, span_total + 1e-9, 0.25)
    val_jds = EPOCH + sign * val_offsets

    planet_stats = {MAIN_KEYS[i]: BodyStats()
                    for i in range(N_MAIN) if MAIN_KEYS[i] != "earth"}
    moon_stats = BodyStats()
    earth_stats = {"max_pos_diff_km": 0.0, "sum_sq_km2": 0.0, "n": 0}

    ckpt_path = OUT / f"ckpt_{tag}.npz"
    t_start_step = 0.0
    y_start = y0
    val_idx0 = 0
    prod_idx0 = 0
    steps0 = 0
    if ckpt_path.exists():
        ck = np.load(ckpt_path, allow_pickle=True)
        t_start_step = float(ck["t"])
        y_start = ck["y"]
        val_idx0 = int(ck["val_idx"])
        prod_idx0 = int(ck["prod_idx"])
        steps0 = int(ck["steps"])
        for key in PRODUCT_ALL:
            seg[key]["node_pos"] = ck[f"{key}_node"]
            seg[key]["chk_pos"] = ck[f"{key}_chk"]
            seg[key]["min_geo_km"] = ck[f"{key}_geo"]
        ps = json.loads(str(ck["planet_stats"]))
        for k, v in ps.items():
            planet_stats[k].load(v)
        moon_stats.load(json.loads(str(ck["moon_stats"])))
        earth_stats = json.loads(str(ck["earth_stats"]))
        print(f"  {tag}: resuming from checkpoint t={t_start_step:.0f}d",
              flush=True)

    def fun(t, y):
        return dynamics2.rhs2(t, y, gm, CFG)

    if forward:
        stepper = Dop853(fun, t_start_step, y_start, span_total,
                         rtol=RTOL, atol=ATOL)
    else:
        def fun_rev(t, y):
            return -fun(-t, y)
        stepper = Dop853(fun_rev, t_start_step, y_start, span_total,
                         rtol=RTOL, atol=ATOL)

    val_idx = val_idx0
    prod_idx = prod_idx0
    # 製品サンプルは方向オフセットの昇順に並べ替える (逆方向では
    # JD 昇順 = オフセット降順になるため)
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
        pos = np.array(buf_pos)  # (S, N, 3)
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
        np.savez(ckpt_path, t=stepper.t, y=stepper.y,
                 val_idx=val_idx, prod_idx=prod_idx, steps=steps,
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
        # 検証サンプル
        while val_idx < len(val_offsets) and val_offsets[val_idx] <= t_new + 1e-12:
            y_s = interp(val_offsets[val_idx])
            buf_pos.append(y_s[:3 * n].reshape(n, 3)[:N_MAIN].copy())
            buf_jd.append(float(val_jds[val_idx]))
            val_idx += 1
        # 製品サンプル
        while prod_idx < len(prod_offsets) and prod_offsets[prod_idx] <= t_new + 1e-12:
            jd_key = product_times[prod_idx]
            y_s = interp(prod_offsets[prod_idx])
            pos = y_s[:3 * n].reshape(n, 3)
            epos = pos[EARTH_I]
            for key, kind, si, k in sample_map[jd_key]:
                bi = (MAIN_KEYS.index(key) if key in MAIN_KEYS else None)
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
    y_end = stepper.y
    e_end = dynamics.total_energy(y_end, gm)
    ckpt_path.unlink(missing_ok=True)

    np.savez(OUT / f"samples_{tag}.npz",
             **{f"{k}_node": seg[k]["node_pos"] for k in PRODUCT_ALL},
             **{f"{k}_chk": seg[k]["chk_pos"] for k in PRODUCT_ALL},
             **{f"{k}_geo": seg[k]["min_geo_km"] for k in PRODUCT_ALL},
             y_end=y_end)
    result = {
        "direction": tag, "steps": steps,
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
    (OUT / f"validation_partial_{tag}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(json.dumps({k: result[k] for k in ("direction", "steps", "seconds")},
                     indent=1), flush=True)
    print(f"  {tag} moon max = {moon_stats.max_abs:.3f} arcsec", flush=True)
    for k, v in result["planets_daily"].items():
        print(f"  {tag} {k:8s} max = {v['max_arcsec']:.4f} arcsec", flush=True)


if __name__ == "__main__":
    run(forward=(sys.argv[1] == "fwd"))
