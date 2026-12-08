"""精度向上フェーズ1「基準の固定」: 条件A積分の状態サンプリング。

現行モデル (nbody-cheb/4.0 の生成系) を条件A (DOP853、
rtol=3e-14 / atol=1e-15、地球‐月相対座標定式化、dynamics2 の
物理、τ_E=641.6s、35 天体) で J2000 から両方向へ積分し、製品
検証と同一の格子で主天体 (11 天体) の SSB 状態を保存する。

- main: 刻み制限なし (生成条件そのもの)。日次格子 (12:00 TDB、
  219,153 点) で全主天体の位置+速度、6 時間格子 (876,609 点) で
  地球・月の位置+速度を保存する。
- ctrl: 刻み対照 (独立解)。条件A + max_step=0.4d とし、刻み
  パターンだけを変えた解の位置 (日次=全主天体、6時間=地球・月)
  を保存する。main との差が条件Aの刻み感度フロアを与える。

右辺は lab/nbody/rhs_jit の Numba 移植版 (本家 dynamics2 経路と
固定状態で機械精度一致・±2 年積分で解同士差 4e-5 秒角以下を
検証済み) を使う。積分の駆動は v4_run.py と同じく DOP853
ステッパを直接回す方式 (solve_ivp のブロック再開は位相キックを
注入するため)。

使い方:
  .venv(rhs_jit) python run_precision.py main fwd
  .venv(rhs_jit) python run_precision.py main bwd
  .venv(rhs_jit) python run_precision.py ctrl fwd
  .venv(rhs_jit) python run_precision.py ctrl bwd
出力 (precision/): states_<mode>_<dir>.npz、
      progress_<mode>_<dir>.json、ckpt_<mode>_<dir>.npz (再開用)
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NB = HERE.parent
ROOT = NB.parents[1]
for p in (str(NB), str(NB / "final"), str(NB / "moon_diag"),
          str(NB / "rhs_jit"), str(ROOT / "src")):
    sys.path.insert(0, p)

import final_run  # noqa: E402
import exp1_relative as e1  # noqa: E402
from rhs_jit import build_rhs_b_jit  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH, RANGE_END_JD_TDB as END,
    RANGE_START_JD_TDB as START)

RTOL, ATOL = 3e-14, 1e-15          # 条件A
CTRL_MAX_STEP = 0.4                # 刻み対照の刻み上限 (日) ※実験6と同値
MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
CKPT_EVERY_STEPS = 50000

# 全格子 (製品検証と同一)
JD_DAILY_ALL = START + np.arange(219153, dtype=float)
JD_H6_ALL = START + 0.25 * np.arange(876609, dtype=float)


def b_to_ssb_state(yb, gm):
    """相対座標版の状態 (位置+速度) を SSB 状態へ復元する (v4_run と同一)。"""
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


def run(mode: str, forward: bool):
    tag = "fwd" if forward else "bwd"
    sign = 1.0 if forward else -1.0
    span_total = (END - EPOCH) if forward else (EPOCH - START)
    max_step = CTRL_MAX_STEP if mode == "ctrl" else np.inf

    y0, gm, _eph = final_run.load_y0()
    n = len(gm)
    rhs = build_rhs_b_jit(gm, final_run.CFG)
    yb0 = e1.to_b_state(y0, gm)
    rhs(0.0, yb0)  # JIT ウォームアップ (コンパイルを計時外で済ませる)

    # この方向のサンプル格子 (変換時間 s = |JD - EPOCH| の昇順)
    if forward:
        jd_d = JD_DAILY_ALL[JD_DAILY_ALL >= EPOCH]
        jd_h = JD_H6_ALL[JD_H6_ALL >= EPOCH]
    else:
        jd_d = JD_DAILY_ALL[JD_DAILY_ALL <= EPOCH][::-1]
        jd_h = JD_H6_ALL[JD_H6_ALL <= EPOCH][::-1]
    off_d = np.abs(jd_d - EPOCH)
    off_h = np.abs(jd_h - EPOCH)
    nd, nh = len(jd_d), len(jd_h)

    store_vel = mode == "main"
    d_pos = np.zeros((nd, N_MAIN, 3))
    d_vel = np.zeros((nd, N_MAIN, 3)) if store_vel else None
    h_pos = np.zeros((nh, 2, 3))
    h_vel = np.zeros((nh, 2, 3)) if store_vel else None

    ckpt_path = HERE / f"ckpt_{mode}_{tag}.npz"
    t_start, yb_start = 0.0, yb0
    di0 = hi0 = steps0 = resumes = 0
    if ckpt_path.exists():
        ck = np.load(ckpt_path)
        t_start = float(ck["t"])
        yb_start = ck["yb"]
        di0, hi0 = int(ck["di"]), int(ck["hi"])
        steps0 = int(ck["steps"])
        resumes = int(ck["resumes"]) + 1
        d_pos[:di0] = ck["d_pos"]
        h_pos[:hi0] = ck["h_pos"]
        if store_vel:
            d_vel[:di0] = ck["d_vel"]
            h_vel[:hi0] = ck["h_vel"]
        print(f"  {mode} {tag}: checkpoint から再開 t={t_start:.0f}d "
              f"(resume #{resumes})", flush=True)

    if forward:
        def fun(t, y):
            return rhs(t, y)
    else:
        def fun(t, y):
            return -rhs(-t, y)

    stepper = Dop853(fun, t_start, yb_start, span_total,
                     rtol=RTOL, atol=ATOL, max_step=max_step)
    di, hi, steps = di0, hi0, steps0
    last_ckpt = steps
    t_begin = time.time()

    def save_ckpt():
        payload = dict(t=stepper.t, yb=stepper.y, steps=steps,
                       di=di, hi=hi, resumes=resumes,
                       d_pos=d_pos[:di], h_pos=h_pos[:hi])
        if store_vel:
            payload["d_vel"] = d_vel[:di]
            payload["h_vel"] = h_vel[:hi]
        np.savez(ckpt_path, **payload)

    while stepper.status == "running":
        stepper.step()
        steps += 1
        interp = stepper.dense_output()
        t_new = stepper.t
        while di < nd and off_d[di] <= t_new + 1e-12:
            y_s = b_to_ssb_state(interp(off_d[di]), gm)
            pos = y_s[:3 * n].reshape(n, 3)
            d_pos[di] = pos[:N_MAIN]
            if store_vel:
                vel = y_s[3 * n:].reshape(n, 3)
                d_vel[di] = vel[:N_MAIN]
            di += 1
        while hi < nh and off_h[hi] <= t_new + 1e-12:
            y_s = b_to_ssb_state(interp(off_h[hi]), gm)
            pos = y_s[:3 * n].reshape(n, 3)
            h_pos[hi, 0] = pos[EARTH_I]
            h_pos[hi, 1] = pos[MOON_I]
            if store_vel:
                vel = y_s[3 * n:].reshape(n, 3)
                h_vel[hi, 0] = vel[EARTH_I]
                h_vel[hi, 1] = vel[MOON_I]
            hi += 1
        if steps - last_ckpt >= CKPT_EVERY_STEPS:
            save_ckpt()
            last_ckpt = steps
            print(f"  {mode} {tag} t={t_new:.0f}/{span_total:.0f}d "
                  f"steps={steps} di={di}/{nd} hi={hi}/{nh} "
                  f"elapsed={time.time() - t_begin:.0f}s", flush=True)
    assert di == nd and hi == nh, (di, nd, hi, nh)

    # JD 昇順に直して保存 (bwd は逆転)
    if forward:
        out = dict(jd_daily=jd_d, pos_daily=d_pos,
                   jd_h6=jd_h, pos_h6=h_pos)
        if store_vel:
            out["vel_daily"] = d_vel
            out["vel_h6"] = h_vel
    else:
        out = dict(jd_daily=jd_d[::-1].copy(), pos_daily=d_pos[::-1].copy(),
                   jd_h6=jd_h[::-1].copy(), pos_h6=h_pos[::-1].copy())
        if store_vel:
            out["vel_daily"] = d_vel[::-1].copy()
            out["vel_h6"] = h_vel[::-1].copy()
    out_path = HERE / f"states_{mode}_{tag}.npz"
    np.savez(out_path, **out)
    ckpt_path.unlink(missing_ok=True)
    meta = {"mode": mode, "direction": tag, "steps": steps,
            "resumes": resumes, "seconds": time.time() - t_begin,
            "rtol": RTOL, "atol": ATOL,
            "max_step": (None if np.isinf(max_step) else max_step),
            "rhs": "rhs_jit (numba, dynamics2 equivalent)",
            "n_daily": nd, "n_h6": nh}
    (HERE / f"progress_{mode}_{tag}.json").write_text(
        json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1), flush=True)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2] == "fwd")
