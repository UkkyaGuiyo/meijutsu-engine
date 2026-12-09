"""パイロット: DOP853 密出力サンプルのノイズ床の切り分け。

変種C系を J2000 から 64 日間、条件A (rtol=3e-14) と緩めた条件
(rtol=1e-13) で積分し、同一時刻集合における月・水星の SSB 位置を
密出力経由で比較する。ステップ列が変われば密出力多項式も変わる
ため、両者の差は「密出力＋軌道感度」のノイズ水準の目安になる。
これが係数化誤差の予算 (月 0.1″ ≈ 0.19 km / 水星 0.001″ ≈
0.7 km @1AU) より十分小さければ、係数化誤差の支配項は多項式
打切りであり、区間短縮が正しいレバーだと分かる。

使い方: python pilot_dense_output.py
出力: pilot_dense_output.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
for p in (str(LAB), str(LAB / "final"), str(LAB / "precision"),
          str(LAB / "rhs_jit"), str(ROOT / "src"), str(LAB / "v5")):
    sys.path.insert(0, p)

import planet_physics as pp  # noqa: E402
import v5_system  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.model import AU_KM  # noqa: E402
import final_run  # noqa: E402

EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
MAIN_KEYS = final_run.MAIN_KEYS
MERCURY_I = MAIN_KEYS.index("mercury")
SPAN = 64.0


def b_to_ssb_state(yb, gm):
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


def integrate(rhs_b, yb0, gm, rtol, atol, offsets):
    stepper = Dop853(lambda t, y: rhs_b(t, y), 0.0, yb0, SPAN,
                     rtol=rtol, atol=atol)
    out = np.empty((len(offsets), 3, 3))  # (S, body, xyz) AU
    idx = 0
    steps = 0
    while stepper.status == "running":
        stepper.step()
        steps += 1
        interp = stepper.dense_output()
        while idx < len(offsets) and offsets[idx] <= stepper.t + 1e-12:
            y = b_to_ssb_state(interp(offsets[idx]), gm)
            n = len(gm)
            pos = y[:3 * n].reshape(n, 3)
            out[idx, 0] = pos[MOON_I] - pos[EARTH_I]     # 月 (地心)
            out[idx, 1] = pos[MERCURY_I] - pos[EARTH_I]  # 水星 (地心)
            out[idx, 2] = pos[MOON_I]                     # 月 (SSB)
            idx += 1
    assert idx == len(offsets), (idx, len(offsets))
    return out, steps


def main():
    t0 = time.time()
    y0, gm, _names = v5_system.build_system("ast24c")
    rhs_b = pp.make_rhs_b(gm, j2_on=True, lt_on=True)
    yb0 = pp.to_b_state(y0, gm)
    offsets = np.arange(0.0, SPAN + 1e-9, 0.1)
    a, sa = integrate(rhs_b, yb0, gm, 3e-14, 1e-15, offsets)
    b, sb = integrate(rhs_b, yb0, gm, 1e-13, 1e-14, offsets)
    d_km = np.linalg.norm(a - b, axis=2) * AU_KM
    res = {
        "span_days": SPAN,
        "n_samples": int(len(offsets)),
        "steps_condA": sa,
        "steps_loose": sb,
        "moon_geocentric": {
            "max_km": float(d_km[:, 0].max()),
            "rms_km": float(np.sqrt((d_km[:, 0] ** 2).mean())),
            "max_arcsec_at_384400km": float(
                d_km[:, 0].max() / 384400.0 * 206264.80624709636),
        },
        "mercury_geocentric": {
            "max_km": float(d_km[:, 1].max()),
            "rms_km": float(np.sqrt((d_km[:, 1] ** 2).mean())),
            "max_arcsec_at_1AU": float(
                d_km[:, 1].max() / AU_KM * 206264.80624709636),
        },
        "seconds": round(time.time() - t0, 1),
    }
    (HERE / "pilot_dense_output.json").write_text(
        json.dumps(res, indent=1))
    print(json.dumps(res, indent=1), flush=True)


if __name__ == "__main__":
    main()
