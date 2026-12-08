"""精度向上フェーズ (月側) の共通積分ランナー。

生成系と同一の定式化・物理 (相対座標 + dynamics2、条件A:
DOP853 rtol=3e-14/atol=1e-15) で、右辺は JIT 版を使う。
ステッパ直接駆動 + dense output で 6 時間格子にサンプルする
(v4_run / exp5 と同じ作法。ブロック再開なし)。

使い方 (rhs_jit/.venv の python):
    from moon_run_lib import run_moon_series
    out = run_moon_series(tau_e=641.6, tau_m=0.0, sign=+1,
                          span_days=36525.0)
"""
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(LAB / "moon_diag"))
sys.path.insert(0, str(LAB / "rhs_jit"))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
import exp1_relative as e1  # noqa: E402
from rhs_jit import build_rhs_b_jit  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import (  # noqa: E402
    ModelConfig)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)

RTOL, ATOL = 3e-14, 1e-15  # 条件A
EARTH_I = final_run.EARTH_I   # 3
MOON_I = final_run.MOON_I     # 4


def b_to_ssb(yb, gm):
    """相対座標状態 (1 時刻分) を SSB 状態へ復元する。"""
    n = len(gm)
    gm_e, gm_m = gm[EARTH_I], gm[MOON_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    pos_b = yb[:3 * n].reshape(n, 3)
    vel_b = yb[3 * n:].reshape(n, 3)
    pos = pos_b.copy()
    vel = vel_b.copy()
    r, u = pos_b[MOON_I], vel_b[MOON_I]
    pos[EARTH_I] = pos_b[EARTH_I] - fm * r
    pos[MOON_I] = pos_b[EARTH_I] + fe * r
    vel[EARTH_I] = vel_b[EARTH_I] - fm * u
    vel[MOON_I] = vel_b[EARTH_I] + fe * u
    y = np.empty_like(yb)
    y[:3 * n] = pos.ravel()
    y[3 * n:] = vel.ravel()
    return y


def make_cfg(tau_e=641.6, tau_m=0.0, moon_zonal_only=True,
             moon_field_degree=4, tides=True):
    return ModelConfig(tau_e_seconds=float(tau_e),
                       tau_m_seconds=float(tau_m),
                       moon_zonal_only=moon_zonal_only,
                       moon_field_degree=moon_field_degree,
                       tides=tides)


def run_moon_series(tau_e=641.6, tau_m=0.0, sign=+1, span_days=36525.0,
                    grid=0.25, moon_zonal_only=True, moon_k2=None,
                    moon_field_degree=4, tides=True, eph=None,
                    progress=False):
    """指定構成で積分し、月 Δλ 系列と日次相対状態を返す。

    戻り値 dict:
      jd, dlon, dlat, dpos_km (grid 格子、DE440 比較)
      jd_daily, rel_pos, rel_vel (日次、地球‐月相対状態 SSB)
      steps, seconds
    """
    y0, gm, eph0 = final_run.load_y0()
    if eph is None:
        eph = eph0
    n = len(gm)
    orig_k2 = d2.MOON_K2
    if moon_k2 is not None:
        d2.MOON_K2 = float(moon_k2)
    try:
        cfg = make_cfg(tau_e, tau_m, moon_zonal_only,
                       moon_field_degree, tides)
        rhs_b = build_rhs_b_jit(gm, cfg)
    finally:
        d2.MOON_K2 = orig_k2
    yb0 = e1.to_b_state(y0, gm)

    def fun(t, y):
        return rhs_b(t, y)

    if sign > 0:
        stepper_fun = fun
    else:
        def stepper_fun(t, y):
            return -fun(-t, y)

    stepper = Dop853(stepper_fun, 0.0, yb0, float(span_days),
                     rtol=RTOL, atol=ATOL)
    offsets = np.arange(0.0, span_days + 1e-9, grid)
    jds = EPOCH + sign * offsets
    buf_pos = []       # (S, 2, 3) earth, moon SSB 位置
    daily_idx = []
    daily_state = []   # (rel_pos, rel_vel)
    idx = 0
    steps = 0
    t0 = time.time()
    while stepper.status == "running":
        stepper.step()
        steps += 1
        interp = stepper.dense_output()
        t_new = stepper.t
        while idx < len(offsets) and offsets[idx] <= t_new + 1e-12:
            y_s = b_to_ssb(interp(offsets[idx]), gm)
            pos = y_s[:3 * n].reshape(n, 3)
            vel = y_s[3 * n:].reshape(n, 3)
            buf_pos.append(np.stack([pos[EARTH_I], pos[MOON_I]]))
            if abs(offsets[idx] - round(offsets[idx])) < 1e-9:
                daily_idx.append(idx)
                daily_state.append(np.concatenate(
                    [pos[MOON_I] - pos[EARTH_I],
                     vel[MOON_I] - vel[EARTH_I]]))
            idx += 1
        if progress and steps % 20000 == 0:
            print(f"    step {steps} t={stepper.t:.0f}d "
                  f"({time.time() - t0:.0f}s)", flush=True)
    pos_em = np.array(buf_pos)                     # (S, 2, 3)
    ref = np.zeros((len(jds), 11, 3))
    ref[:, mc.EARTH_I] = mc.de440_ssb(eph, "earth", jds)
    ref[:, mc.MOON_I] = mc.de440_ssb(eph, "moon", jds)
    mine = np.zeros((len(jds), 11, 3))
    mine[:, mc.EARTH_I] = pos_em[:, 0]
    mine[:, mc.MOON_I] = pos_em[:, 1]
    dlon, dlat, dpos = mc.moon_dlon_arcsec(mine, ref)
    daily_state = np.array(daily_state)
    return {
        "jd": jds, "dlon": dlon, "dlat": dlat, "dpos_km": dpos,
        "jd_daily": jds[daily_idx],
        "rel_pos": daily_state[:, :3], "rel_vel": daily_state[:, 3:],
        "steps": steps, "seconds": time.time() - t0,
        "gm": gm,
    }


def series_stats(jd, dlon, dpos):
    a = np.abs(dlon)
    out = {"max_abs_arcsec": float(a.max()),
           "mean_abs_arcsec": float(a.mean()),
           "signed_mean_arcsec": float(dlon.mean()),
           "rms_arcsec": float(np.sqrt((dlon ** 2).mean())),
           "max_dpos_km": float(dpos.max()),
           "rms_dpos_km": float(np.sqrt((dpos ** 2).mean()))}
    edges = [(2378497.0, "1800s"), (2415021.0, "1900s"),
             (2451545.0, "2000s"), (2488070.0, "2100s"),
             (2524594.0, "2200s"), (2560118.0, "2300s")]
    cent = {}
    for i, (lo, name) in enumerate(edges):
        hi = edges[i + 1][0] if i + 1 < len(edges) else jd[-1] + 1.0
        sel = (jd >= lo) & (jd < hi)
        if sel.sum():
            cent[name] = float(np.abs(dlon[sel]).max())
    out["max_by_century"] = cent
    return out


def orbital_diagnostics(jd_daily, rel_pos, rel_vel, gm):
    """相対状態から a(t), e(t) を作り、線形トレンド (ȧ, ė) と
    絶対黄経の二次フィット (ṅ) を返す。"""
    gm_e, gm_m = gm[EARTH_I], gm[MOON_I]
    mu = gm_e + gm_m
    r = np.linalg.norm(rel_pos, axis=1)
    v2 = np.einsum('ij,ij->i', rel_vel, rel_vel)
    a = 1.0 / (2.0 / r - v2 / mu)
    h = np.cross(rel_pos, rel_vel)
    evec = np.cross(rel_vel, h) / mu - rel_pos / r[:, None]
    ecc = np.linalg.norm(evec, axis=1)
    t_yr = (jd_daily - EPOCH) / 365.25
    a_slope = np.polyfit(t_yr, a, 1)[0]           # AU / yr
    e_slope = np.polyfit(t_yr, ecc, 1)[0]         # / yr
    lon, _lat = mc.ecliptic_lonlat(rel_pos)
    t_cy = (jd_daily - EPOCH) / 36525.0
    unwrapped = np.unwrap(np.radians(lon))
    coef = np.polyfit(t_cy, unwrapped, 2)
    ndot = 2.0 * coef[0] * 206264.80624709636     # arcsec / cy^2
    return {"a0_AU": float(a[0]), "adot_mm_per_yr": float(
                a_slope * AU_KM * 1e6),
            "e0": float(ecc[0]), "edot_per_yr": float(e_slope),
            "ndot_arcsec_per_cy2": float(ndot),
            "a_mean_AU": float(a.mean()), "e_mean": float(ecc.mean())}
