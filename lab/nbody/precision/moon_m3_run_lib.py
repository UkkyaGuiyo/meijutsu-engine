"""M3 用の積分ランナー (moon_run_lib.run_moon_series の次数可変版)。

moon_run_lib と同一の駆動 (DOP853 ステッパ直接駆動 + dense output、
0.25 日格子、条件A rtol=3e-14/atol=1e-15、相対座標定式化) で、
右辺だけを M3 拡張 JIT (moon_m3_jit、次数 6 対応) に差し替え、
地球・月の重力場次数を引数で変えられるようにしたもの。
物理の残りは現行製品構成: τ_E=641.6s、τ_M=0、月は帯状のみ、潮汐あり。
"""
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(LAB / "moon_diag"))
sys.path.insert(0, str(LAB / "rhs_jit"))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
import exp1_relative as e1  # noqa: E402
import moon_m3_jit as m3jit  # noqa: E402
from moon_m3_coeffs_lib import EARTH_COEFFS_EXT, MOON_COEFFS_EXT  # noqa: E402
from moon_run_lib import b_to_ssb, EARTH_I, MOON_I, RTOL, ATOL  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.dynamics2 import (  # noqa: E402
    ModelConfig)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH)


def run_m3_series(earth_degree=4, moon_degree=4, sign=+1,
                  span_days=36525.0, grid=0.25, eph=None, progress=False):
    """指定した重力場次数で積分し、月 Δλ 系列と日次相対状態を返す。"""
    y0, gm, eph0 = final_run.load_y0()
    if eph is None:
        eph = eph0
    n = len(gm)
    cfg = ModelConfig(tau_e_seconds=641.6, tau_m_seconds=0.0,
                      moon_zonal_only=True,
                      moon_field_degree=int(moon_degree),
                      earth_field_degree=int(earth_degree),
                      tides=True)
    rhs_b = m3jit.build_rhs_b_jit(gm, cfg,
                                  earth_coeffs=EARTH_COEFFS_EXT,
                                  moon_coeffs=MOON_COEFFS_EXT)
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
    buf_pos = []
    daily_idx = []
    daily_state = []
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
    pos_em = np.array(buf_pos)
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
