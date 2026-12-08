"""実験4: 相対座標版の数値収束試験 (数値寄与と物理寄与の分離)。

実験3 (相対座標版・600年) で残った月の残差 ~100" が、相対座標版に
残る数値誤差なのか物理モデル差なのかを分離するため、力モデル・
初期条件・定式化 (地球‐月相対座標) を固定し、積分条件だけを変えた
再積分を行い、解同士の差 (DE440 は差し引きで消える) から数値寄与の
上限を見積もる。

条件:
  A: DOP853, rtol=3e-14, atol=1e-15 (許容誤差を実効下限近くまで締める)
  B: DOP853, rtol=1e-13, atol=1e-14, max_step=0.4d (ステップ上限を半減)
  C: Radau,  rtol=1e-12, atol=1e-14 (独立な積分方式: 陰的 Runge-Kutta)
基準解は実験3 (DOP853, rtol=1e-13, atol=1e-14, max_step なし) の
exp3_series_<dir>.npz。

使い方:
  python exp4_convergence.py <cond> <fwd|bwd> [span_days]
出力 (moon_diag/): exp4_series_<cond>_<dir>.npz,
exp4_partial_<cond>_<dir>.json, チェックポイント exp4_ckpt_*.npz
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
from scipy.integrate._ivp.radau import Radau  # noqa: E402
from scipy.integrate._ivp.lsoda import LSODA  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)

MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
BodyStats = final_run.BodyStats

CONDS = {
    "BASE": dict(kind="dop853", rtol=1e-13, atol=1e-14, max_step=np.inf),
    "A": dict(kind="dop853", rtol=3e-14, atol=1e-15, max_step=np.inf),
    "B": dict(kind="dop853", rtol=1e-13, atol=1e-14, max_step=0.4),
    "C": dict(kind="radau", rtol=1e-12, atol=1e-14, max_step=np.inf),
    "C2": dict(kind="radau", rtol=1e-13, atol=1e-15, max_step=np.inf),
    "D": dict(kind="lsoda", rtol=1e-12, atol=1e-14, max_step=np.inf),
    "D2": dict(kind="lsoda", rtol=1e-13, atol=1e-15, max_step=np.inf),
}


def run(cond: str, forward: bool, span_total: float):
    tag = "fwd" if forward else "bwd"
    sign = 1.0 if forward else -1.0
    cfg = CONDS[cond]
    y0, gm, eph = final_run.load_y0()
    n = len(gm)
    gm_e, gm_m = gm[EARTH_I], gm[MOON_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot

    rhs_b = e1.make_rhs_b(gm)
    yb0 = e1.to_b_state(y0, gm)

    def fun(t, y):
        return rhs_b(t, y)

    if forward:
        stepper_fun = fun
    else:
        def stepper_fun(t, y):
            return -fun(-t, y)

    val_offsets = np.arange(0.0, span_total + 1e-9, 0.25)
    val_jds = EPOCH + sign * val_offsets

    moon_stats = BodyStats()
    moon_series: list[np.ndarray] = []

    ckpt_path = DIAG / f"exp4_ckpt_{cond}_{tag}.npz"
    t_start_step = 0.0
    y_start = yb0
    val_idx0 = 0
    steps0 = 0
    resumes = 0
    if ckpt_path.exists():
        ck = np.load(ckpt_path)
        t_start_step = float(ck["t"])
        y_start = ck["y"]
        val_idx0 = int(ck["val_idx"])
        steps0 = int(ck["steps"])
        resumes = int(ck["resumes"]) + 1
        moon_stats.load(json.loads(str(ck["moon_stats"])))
        if len(ck["moon_dlon"]) > 0:
            moon_series.append(ck["moon_dlon"])
        print(f"  {cond}{tag}: resuming from checkpoint t={t_start_step:.0f}d "
              f"(resume #{resumes})", flush=True)

    if cfg["kind"] == "dop853":
        stepper = Dop853(stepper_fun, t_start_step, y_start, span_total,
                         rtol=cfg["rtol"], atol=cfg["atol"],
                         max_step=cfg["max_step"])
    elif cfg["kind"] == "radau":
        stepper = Radau(stepper_fun, t_start_step, y_start, span_total,
                        rtol=cfg["rtol"], atol=cfg["atol"],
                        max_step=cfg["max_step"])
    else:
        stepper = LSODA(stepper_fun, t_start_step, y_start, span_total,
                        rtol=cfg["rtol"], atol=cfg["atol"],
                        max_step=cfg["max_step"])

    val_idx = val_idx0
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
        np.savez(ckpt_path, t=stepper.t, y=stepper.y,
                 val_idx=val_idx, steps=steps, resumes=resumes,
                 moon_stats=json.dumps(moon_stats.state()),
                 moon_dlon=(np.concatenate(moon_series)
                            if moon_series else np.zeros(0)))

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
            pos_b = yb_s[:3 * n].reshape(n, 3)
            pos = pos_b.copy()
            r = pos_b[MOON_I]
            pos[EARTH_I] = pos_b[EARTH_I] - fm * r
            pos[MOON_I] = pos_b[EARTH_I] + fe * r
            buf_pos.append(pos[:N_MAIN].copy())
            buf_jd.append(float(val_jds[val_idx]))
            val_idx += 1
        if len(buf_jd) >= 20000:
            flush()
        if steps - last_ckpt_step >= 20000:
            save_ckpt()
            last_ckpt_step = steps
            print(f"  {cond}{tag} t={t_new:.0f}d steps={steps} "
                  f"moon_max={moon_stats.max_abs:.2f} "
                  f"elapsed={time.time() - t_begin:.0f}s", flush=True)
    flush()
    ckpt_path.unlink(missing_ok=True)

    dlon_all = (np.concatenate(moon_series) if moon_series
                else np.zeros(0))
    np.savez(DIAG / f"exp4_series_{cond}_{tag}.npz",
             offsets=val_offsets[:len(dlon_all)], dlon=dlon_all)
    result = {
        "experiment": "exp4_convergence_separation",
        "condition": cond, "direction": tag,
        "integrator": cfg["kind"], "rtol": cfg["rtol"],
        "atol": cfg["atol"],
        "max_step_days": (None if np.isinf(cfg["max_step"])
                          else cfg["max_step"]),
        "span_days": span_total,
        "steps": steps, "nfev": int(getattr(stepper, "nfev", -1)),
        "resumes": resumes,
        "seconds": time.time() - t_begin,
        "moon_6h": moon_stats.summary(),
    }
    (DIAG / f"exp4_partial_{cond}_{tag}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(f"  {cond}{tag} moon max = {moon_stats.max_abs:.3f} arcsec "
          f"steps={steps} nfev={result['nfev']} resumes={resumes} "
          f"seconds={result['seconds']:.0f}", flush=True)


if __name__ == "__main__":
    cond = sys.argv[1]
    forward = (sys.argv[2] == "fwd")
    span = float(sys.argv[3]) if len(sys.argv) > 3 else 73048.0
    run(cond, forward, span)
