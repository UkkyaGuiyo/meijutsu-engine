"""月の物理モデル増強 (v2) の検証用共通基盤。

初期条件・GM は v1 と同一 (DE440 J2000.0、gm_de440.tpc 由来の
model.GM_KM3_S2)。比較条件は MODEL_SPEC.md §8 と同一:
幾何学位置・同一 ε_A(J2000)=84381.406"・TDB・地心黄経差。
"""
import sys
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

from run_prototype import De440  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics, dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, DAY_S, EPOCH_JD_TDB as EPOCH, GM_KM3_S2, INTEGRATION_BODIES,
    INTEGRATOR_ATOL, INTEGRATOR_RTOL)

KEYS = [k for k, _t, _g in INTEGRATION_BODIES]
TARGET = {k: t for k, t, _g in INTEGRATION_BODIES}
EARTH_I = KEYS.index("earth")
MOON_I = KEYS.index("moon")
EPS_RAD = np.radians(84381.406 / 3600.0)
CACHE = LAB / "ephemeris_cache"


def load_gm():
    return np.array([GM_KM3_S2[g] for _k, _t, g in INTEGRATION_BODIES],
                    dtype=float) * DAY_S ** 2 / AU_KM ** 3


def load_initial_state(eph):
    n = len(KEYS)
    pos0 = np.zeros((n, 3))
    vel0 = np.zeros((n, 3))
    for i, (_k, target, _g) in enumerate(INTEGRATION_BODIES):
        p_km, v_km_day = eph.state_ssb(target, EPOCH)
        pos0[i] = p_km / AU_KM
        vel0[i] = v_km_day / AU_KM
    gm = load_gm()
    mtot = gm.sum()
    vel0 -= (gm[:, None] * vel0).sum(axis=0) / mtot
    pos0 -= (gm[:, None] * pos0).sum(axis=0) / mtot
    return np.concatenate([pos0.ravel(), vel0.ravel()])


def de440_ssb(eph, key, jd):
    """DE440 の SSB 位置 (AU) を jd 配列について一括で返す。(S, 3)。"""
    pos = np.zeros((3, len(jd)))
    cur = TARGET[key]
    while cur != 0:
        seg = eph.kernel[eph.chain[cur], cur]
        p, _v = seg.compute_and_differentiate(np.asarray(jd, dtype=float),
                                              0.0)
        pos = pos + p
        cur = eph.chain[cur]
    return (pos / AU_KM).T


def ecliptic_lonlat(rel):
    x, y, z = rel[:, 0], rel[:, 1], rel[:, 2]
    ce, se = np.cos(EPS_RAD), np.sin(EPS_RAD)
    ye = ce * y + se * z
    ze = -se * y + ce * z
    lon = np.degrees(np.arctan2(ye, x)) % 360.0
    lat = np.degrees(np.arcsin(ze / np.linalg.norm(rel, axis=1)))
    return lon, lat


def wrap_deg(d):
    return (d + 180.0) % 360.0 - 180.0


def integrate_v2(y0, gm, cfg, t0, t1, t_eval, rtol=INTEGRATOR_RTOL,
                 atol=INTEGRATOR_ATOL, max_step=np.inf, first_step=None):
    """dynamics2 で [t0, t1] (J2000 からの日数) を積分する。"""
    sol = solve_ivp(dynamics2.rhs2, (t0, t1), y0, method="DOP853",
                    rtol=rtol, atol=atol, max_step=max_step,
                    first_step=first_step,
                    t_eval=t_eval, args=(gm, cfg))
    assert sol.success, sol.message
    return sol


def integrate_v1(y0, gm, t0, t1, t_eval, rtol=INTEGRATOR_RTOL,
                 atol=INTEGRATOR_ATOL):
    sol = solve_ivp(dynamics.rhs, (t0, t1), y0, method="DOP853",
                    rtol=rtol, atol=atol,
                    t_eval=t_eval, args=(gm, True))
    assert sol.success, sol.message
    return sol


def sol_positions(sol):
    """solve_ivp 結果から (S, N, 3) の位置配列を作る。"""
    n = sol.y.shape[0] // 6
    return sol.y[:3 * n].T.reshape(-1, n, 3)


def moon_dlon_arcsec(my_pos, ref_pos):
    """地心黄経差 (秒角、符号つき) と黄緯差・位置差を返す。"""
    my_rel = my_pos[:, MOON_I] - my_pos[:, EARTH_I]
    ref_rel = ref_pos[:, MOON_I] - ref_pos[:, EARTH_I]
    my_lon, my_lat = ecliptic_lonlat(my_rel)
    ref_lon, ref_lat = ecliptic_lonlat(ref_rel)
    dlon = wrap_deg(my_lon - ref_lon) * 3600.0
    dlat = (my_lat - ref_lat) * 3600.0
    dpos = np.linalg.norm(my_rel - ref_rel, axis=1) * AU_KM
    return dlon, dlat, dpos


def ref_earth_moon(eph, jd):
    """DE440 の地球・月 SSB 位置を (S, N, 3) 形 (他天体は 0) で返す。"""
    n = len(KEYS)
    out = np.zeros((len(jd), n, 3))
    out[:, EARTH_I] = de440_ssb(eph, "earth", jd)
    out[:, MOON_I] = de440_ssb(eph, "moon", jd)
    return out


def stats_of(values):
    v = np.abs(values)
    return {"max": float(v.max()), "mean": float(v.mean()),
            "rms": float(np.sqrt((v ** 2).mean()))}
