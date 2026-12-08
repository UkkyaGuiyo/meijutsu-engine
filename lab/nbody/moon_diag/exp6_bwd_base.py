"""実験6-1: 締めた積分設定 (条件A級) での月の逆方向 200 年再測定。

実験5は順方向 (+400 年) を条件A (DOP853, rtol=3e-14/atol=1e-15)
で測り直し、順方向ゲート合格 (最大 14.90") を確定した。本ランは
その逆方向版: J2000 から −200 年 (1800-01-01 12:00 TDB、
実験3逆方向と同一スパン 73,048 日) を条件Aで再積分し、逆方向の
確定ベースライン (年代別最大残差) と、実験3基準解 (rtol=1e-13)
との解同士の差による数値ドリフト寄与を確定する。

設計 (実験4/5 の規約を踏襲):
- 単一プロセス。ステッパ時刻は 0 → +73,048 日 (正方向) とし、
  右辺は -rhs_b(-t, y) でラップする (実験4 exp4_convergence.py
  の逆方向規約と同一)。
- 初回起動時は実験4の条件A逆方向チェックポイント
  (exp4_ckpt_A_bwd.npz, t=12,893.66d, 20,000 ステップ、同一力
  モデル・同一グリッド) を種として読み込む。再構築点は
  resume_points に記録する。
- 2,000 ステップごとにチェックポイント (exp6_ckpt_A_bwd.npz)
  と部分系列を保存する。
- 力モデル・初期条件・定式化は実験3/4/5と同一 (dynamics2、
  35 天体、地球‐月相対座標、τ_E=641.6s)。サンプリングは
  6 時間間隔、符号付き Δλ (MODEL_SPEC §8 と同一の比較条件)。

使い方: python3 exp6_bwd_base.py
出力: exp6_series_A_bwd.npz, exp6_partial_A_bwd.json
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
    EPOCH_JD_TDB as EPOCH, RANGE_START_JD_TDB as START)

MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
BodyStats = final_run.BodyStats

RTOL, ATOL = 3e-14, 1e-15  # 条件A (実験4/5)
SPAN = EPOCH - START        # 73,048 日 (実験3 逆方向と同一)
CKPT_EVERY = 2000
FLUSH_AT = 20000

CKPT = DIAG / "exp6_ckpt_A_bwd.npz"
SEED_CKPT = DIAG / "exp4_ckpt_A_bwd.npz"
SERIES_PARTIAL = DIAG / "exp6_series_A_bwd_partial.npz"
SERIES_FINAL = DIAG / "exp6_series_A_bwd.npz"
PARTIAL_JSON = DIAG / "exp6_partial_A_bwd.json"


def main():
    y0, gm, eph = final_run.load_y0()
    n = len(gm)
    gm_e, gm_m = gm[EARTH_I], gm[MOON_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot

    rhs_b = e1.make_rhs_b(gm)
    yb0 = e1.to_b_state(y0, gm)

    def fun(t, y):
        return rhs_b(t, y)

    def stepper_fun(t, y):
        return -fun(-t, y)

    val_offsets = np.arange(0.0, SPAN + 1e-9, 0.25)
    val_jds = EPOCH - val_offsets

    moon_stats = BodyStats()
    moon_series: list[np.ndarray] = []
    resume_points: list[float] = []
    seed_info = None

    t_start_step = 0.0
    y_start = yb0
    val_idx = 0
    steps = 0
    resumes = 0

    src = None
    if CKPT.exists():
        src = CKPT
    elif SEED_CKPT.exists():
        src = SEED_CKPT
        seed_info = ("seeded from exp4_ckpt_A_bwd.npz "
                     "(condition A, stopped at 20,000 steps in exp4)")
    if src is not None:
        ck = np.load(src)
        t_start_step = float(ck["t"])
        y_start = ck["y"]
        val_idx = int(ck["val_idx"])
        steps = int(ck["steps"])
        resumes = int(ck["resumes"]) + 1
        moon_stats.load(json.loads(str(ck["moon_stats"])))
        if len(ck["moon_dlon"]) > 0:
            moon_series.append(ck["moon_dlon"])
        if "resume_points" in ck:
            resume_points = [float(x) for x in ck["resume_points"]]
        resume_points.append(t_start_step)
        print(f"  exp6 bwd base: resuming from {src.name} "
              f"t={t_start_step:.2f}d steps={steps} "
              f"(resume #{resumes})", flush=True)
    if seed_info:
        print(f"  {seed_info}", flush=True)

    stepper = Dop853(stepper_fun, t_start_step, y_start, SPAN,
                     rtol=RTOL, atol=ATOL)

    buf_jd: list[float] = []
    buf_pos: list[np.ndarray] = []

    def flush():
        if not buf_jd:
            return
        jd = np.array(buf_jd)
        pos = np.array(buf_pos)
        ref = np.zeros((len(jd), N_MAIN, 3))
        for i, key in enumerate(MAIN_KEYS):
            ref[:, i] = mc.de440_ssb(eph, key, jd)
        dlon, dlat, dpos = mc.moon_dlon_arcsec(pos, ref)
        moon_stats.add(jd, np.abs(dlon), dlat, dpos)
        moon_series.append(dlon.copy())
        buf_jd.clear()
        buf_pos.clear()

    def save_ckpt():
        flush()
        dlon_all = (np.concatenate(moon_series) if moon_series
                    else np.zeros(0))
        np.savez(CKPT, t=stepper.t, y=stepper.y,
                 val_idx=val_idx, steps=steps, resumes=resumes,
                 moon_stats=json.dumps(moon_stats.state()),
                 moon_dlon=dlon_all,
                 resume_points=np.array(resume_points))
        np.savez(SERIES_PARTIAL,
                 offsets=val_offsets[:len(dlon_all)], dlon=dlon_all,
                 resume_points=np.array(resume_points))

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
        if len(buf_jd) >= FLUSH_AT:
            flush()
        if steps - last_ckpt_step >= CKPT_EVERY:
            save_ckpt()
            last_ckpt_step = steps
            el = time.time() - t_begin
            print(f"  exp6 bwd t={t_new:.0f}d ({t_new / 365.25:.1f}yr) "
                  f"steps={steps} moon_max={moon_stats.max_abs:.2f} "
                  f"elapsed={el:.0f}s rate={steps / max(el, 1):.1f}st/s",
                  flush=True)
    flush()
    CKPT.unlink(missing_ok=True)

    dlon_all = (np.concatenate(moon_series) if moon_series
                else np.zeros(0))
    np.savez(SERIES_FINAL,
             offsets=val_offsets[:len(dlon_all)], dlon=dlon_all,
             resume_points=np.array(resume_points))
    result = {
        "experiment": "exp6_tight_conditionA_backward_200y_baseline",
        "condition": "A", "direction": "bwd",
        "integrator": "dop853", "rtol": RTOL, "atol": ATOL,
        "max_step_days": None,
        "span_days": SPAN,
        "steps": steps, "nfev": int(getattr(stepper, "nfev", -1)),
        "resumes": resumes,
        "resume_points_days": resume_points,
        "seed": seed_info,
        "seconds_this_process": time.time() - t_begin,
        "moon_6h": moon_stats.summary(),
    }
    PARTIAL_JSON.write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(f"  exp6 bwd base DONE moon max = {moon_stats.max_abs:.3f} "
          f"arcsec steps={steps} nfev={result['nfev']} "
          f"resumes={resumes}", flush=True)


if __name__ == "__main__":
    main()
