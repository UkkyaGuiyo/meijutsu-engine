"""実験5: 締めた積分設定 (条件A級) での月の順方向 600 年再測定。

実験4の結論: 順方向の基準解 (rtol=1e-13) には ~6"/35年 の数値
ドリフトがあり、2300 年代の残差 100.05" は物理と断定できない。
ゲート判定は締めた積分での再測定まで保留。本実験は条件A
(DOP853, rtol=3e-14/atol=1e-15) で順方向を J2000 → 2400-01-08
(実験3と同一スパン +146,104 日) まで再積分し、締めた解自身の
DE440 残差でゲートを確定する。

設計:
- 単一プロセス。2,000 ステップごとにチェックポイント
  (exp5_ckpt_A_fwd.npz) と部分系列 (exp5_series_A_fwd_partial.npz)
  を保存し、プロセスが落ちても直近から再開できる。
- 初回起動時は実験4のチェックポイント (exp4_ckpt_A_fwd.npz,
  t=12,894.55d, 条件A・同一力モデル・同一グリッド) を種として
  読み込む。その際のステッパ再構築点も resume_points に記録し、
  解析で再開点前後の月次平均の連続性を確認する。
- 力モデル・初期条件・定式化は実験3/4と同一 (dynamics2、35天体、
  地球‐月相対座標、τ_E=641.6s)。サンプリングは 6 時間間隔、
  符号付き Δλ (MODEL_SPEC §8 と同一の比較条件)。

使い方: python3 exp5_tight_fwd.py
出力: exp5_series_A_fwd.npz, exp5_partial_A_fwd.json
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
    EPOCH_JD_TDB as EPOCH, RANGE_END_JD_TDB as END)

MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
BodyStats = final_run.BodyStats

RTOL, ATOL = 3e-14, 1e-15  # 条件A (実験4)
SPAN = END - EPOCH          # 146,104 日 (実験3 順方向と同一)
CKPT_EVERY = 2000           # ステップ数 (実験4の 20,000 より細かく)
FLUSH_AT = 20000            # サンプル数

CKPT = DIAG / "exp5_ckpt_A_fwd.npz"
SEED_CKPT = DIAG / "exp4_ckpt_A_fwd.npz"
SERIES_PARTIAL = DIAG / "exp5_series_A_fwd_partial.npz"
SERIES_FINAL = DIAG / "exp5_series_A_fwd.npz"
PARTIAL_JSON = DIAG / "exp5_partial_A_fwd.json"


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

    val_offsets = np.arange(0.0, SPAN + 1e-9, 0.25)
    val_jds = EPOCH + val_offsets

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
        seed_info = ("seeded from exp4_ckpt_A_fwd.npz "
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
        # この再構築点自体が位相キックの候補なので記録する
        resume_points.append(t_start_step)
        print(f"  exp5 fwd: resuming from {src.name} t={t_start_step:.2f}d "
              f"steps={steps} (resume #{resumes})", flush=True)
    if seed_info:
        print(f"  {seed_info}", flush=True)

    stepper = Dop853(fun, t_start_step, y_start, SPAN,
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
            print(f"  exp5 fwd t={t_new:.0f}d ({t_new / 365.25:.1f}yr) "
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
        "experiment": "exp5_tight_conditionA_forward_600y",
        "condition": "A", "direction": "fwd",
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
    print(f"  exp5 fwd DONE moon max = {moon_stats.max_abs:.3f} arcsec "
          f"steps={steps} nfev={result['nfev']} resumes={resumes}",
          flush=True)


if __name__ == "__main__":
    main()
