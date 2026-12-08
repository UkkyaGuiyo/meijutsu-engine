"""実験6: 汎用ラン (モデル/方向/スパン/max_step を指定)。

exp5_tight_fwd.py / exp6_bwd_base.py と同じ枠組み (DOP853
ステッパ直接駆動、6 時間間隔サンプリング、符号付き Δλ、
2,000 ステップごとのチェックポイント) で、力モデルを
差し替え可能にしたもの。

使い方:
  python3 exp6_run.py --model freq --scale 1.023 --dir bwd \
      --span 73048 --tag exp6B_bwd [--max-step 0.4]
出力: <tag>_series.npz, <tag>_partial.json (と中間 ckpt)
"""
import argparse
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
import exp6_freq_tides as ft  # noqa: E402
from scipy.integrate._ivp.rk import DOP853 as Dop853  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH)

MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
BodyStats = final_run.BodyStats

CKPT_EVERY = 2000
FLUSH_AT = 20000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["base", "freq"], required=True)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--dir", choices=["fwd", "bwd"], required=True)
    ap.add_argument("--span", type=float, required=True)
    ap.add_argument("--max-step", type=float, default=None)
    ap.add_argument("--rtol", type=float, default=3e-14)
    ap.add_argument("--atol", type=float, default=1e-15)
    ap.add_argument("--tag", required=True)
    args = ap.parse_args()

    span = args.span
    sign = 1.0 if args.dir == "fwd" else -1.0
    ckpt_path = DIAG / f"{args.tag}_ckpt.npz"
    series_partial = DIAG / f"{args.tag}_series_partial.npz"
    series_final = DIAG / f"{args.tag}_series.npz"
    partial_json = DIAG / f"{args.tag}_partial.json"

    y0, gm, eph = final_run.load_y0()
    n = len(gm)
    gm_e, gm_m = gm[EARTH_I], gm[MOON_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot

    if args.model == "base":
        rhs_b = e1.make_rhs_b(gm)
    else:
        rhs_b = ft.make_rhs_b_freq(gm, args.scale)
    yb0 = e1.to_b_state(y0, gm)

    def fun(t, y):
        return rhs_b(t, y)

    if sign > 0:
        stepper_fun = fun
    else:
        def stepper_fun(t, y):
            return -fun(-t, y)

    val_offsets = np.arange(0.0, span + 1e-9, 0.25)
    val_jds = EPOCH + sign * val_offsets

    moon_stats = BodyStats()
    moon_series: list[np.ndarray] = []
    resume_points: list[float] = []
    t_start_step = 0.0
    y_start = yb0
    val_idx = 0
    steps = 0
    resumes = 0
    if ckpt_path.exists():
        ck = np.load(ckpt_path)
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
        print(f"  {args.tag}: resuming from ckpt t={t_start_step:.2f}d "
              f"steps={steps} (resume #{resumes})", flush=True)

    stepper = Dop853(stepper_fun, t_start_step, y_start, span,
                     rtol=args.rtol, atol=args.atol,
                     max_step=(args.max_step if args.max_step
                               else np.inf))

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
        np.savez(ckpt_path, t=stepper.t, y=stepper.y,
                 val_idx=val_idx, steps=steps, resumes=resumes,
                 moon_stats=json.dumps(moon_stats.state()),
                 moon_dlon=dlon_all,
                 resume_points=np.array(resume_points))
        np.savez(series_partial,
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
            print(f"  {args.tag} t={t_new:.0f}d "
                  f"({t_new / 365.25:.1f}yr) steps={steps} "
                  f"moon_max={moon_stats.max_abs:.2f} "
                  f"elapsed={el:.0f}s rate={steps / max(el, 1):.1f}st/s",
                  flush=True)
    flush()
    ckpt_path.unlink(missing_ok=True)

    dlon_all = (np.concatenate(moon_series) if moon_series
                else np.zeros(0))
    np.savez(series_final,
             offsets=val_offsets[:len(dlon_all)], dlon=dlon_all,
             resume_points=np.array(resume_points))
    result = {
        "experiment": f"exp6_{args.tag}",
        "model": args.model, "scale": args.scale,
        "direction": args.dir,
        "integrator": "dop853", "rtol": args.rtol, "atol": args.atol,
        "max_step_days": args.max_step,
        "span_days": span,
        "steps": steps, "nfev": int(getattr(stepper, "nfev", -1)),
        "resumes": resumes,
        "resume_points_days": resume_points,
        "seconds_this_process": time.time() - t_begin,
        "moon_6h": moon_stats.summary(),
    }
    partial_json.write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(f"  {args.tag} DONE moon max = {moon_stats.max_abs:.3f} "
          f"arcsec steps={steps} nfev={result['nfev']} "
          f"resumes={resumes}", flush=True)


if __name__ == "__main__":
    main()
