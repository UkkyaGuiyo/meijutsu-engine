"""フェーズ3 (小惑星選定): 構成バリアント別の条件A積分ランナー。

run_precision.py (フェーズ1) と同一の駆動方式 (DOP853 ステッパ直接
駆動、地球‐月相対座標、JIT 右辺、条件A rtol=3e-14/atol=1e-15、
チェックポイント再開) で、日次格子 (12:00 TDB) の太陽・地球・
火星 (系重心) の SSB 位置だけを保存する。

バリアント (tag):
  ast30       35 + 除外6 (DE430/431 GM) = 41 天体
  ast30z      ast30 と同じ状態で6天体の GM だけ 0 にした対照
  camilla_alt ast30 で 107 Camilla の GM を 1.4437 に替えた対照
              (本番は Pajuelo et al. 2018 の 0.7475 を維持)
  phantom     ast30 + プール先頭天体を GM=0 で追加した対照
              (天体数を増やすこと自体の差分ノイズ床)
  cand_<番号> ast30 + プール天体1個 = 42 天体

使い方:
  .venv(rhs_jit) python asteroid_run.py ast30 fwd
  .venv(rhs_jit) python asteroid_run.py cand_536 bwd [--span-days D]
出力: asteroid_series_<tag>_<dir>.npz / asteroid_result_<tag>_<dir>.json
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
    AU_KM, DAY_S, EPOCH_JD_TDB as EPOCH, RANGE_END_JD_TDB as END,
    RANGE_START_JD_TDB as START)

RTOL, ATOL = 3e-14, 1e-15          # 条件A
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
CONV = DAY_S ** 2 / AU_KM ** 3
STORE_I = [0, 3, 5]                # sun, earth, mars_barycenter
STORE_KEYS = ["sun", "earth", "mars_barycenter"]
CKPT_EVERY_STEPS = 50000
JD_DAILY_ALL = START + np.arange(219153, dtype=float)
CAMILLA_ALT_GM = 1.4437            # km^3/s^2 (SB441-N16; 対照専用)

EXT = np.load(HERE / "asteroid_ic_ext_j2000.npz")
POOL = json.loads((HERE / "asteroid_pool.json").read_text())["pool"]
POOL_NUMS = [int(x) for x in EXT["pool_numbers"]]


def _append(y0, gm, states6, gm_km):
    """(k, 6) の [pos, vel] 行と GM (km^3/s^2) を系へ追加する。"""
    n = len(gm)
    pos = y0[:3 * n].reshape(n, 3)
    vel = y0[3 * n:].reshape(n, 3)
    pos = np.vstack([pos, states6[:, :3]])
    vel = np.vstack([vel, states6[:, 3:]])
    gm2 = np.concatenate([gm, np.asarray(gm_km, dtype=float) * CONV])
    mtot = gm2.sum()
    pos = pos - (gm2[:, None] * pos).sum(axis=0) / mtot
    vel = vel - (gm2[:, None] * vel).sum(axis=0) / mtot
    return np.concatenate([pos.ravel(), vel.ravel()]), gm2


def build_system(tag):
    y0, gm, _eph = final_run.load_y0()
    if tag == "base24":
        return y0, gm
    y0, gm = _append(y0, gm, EXT["y6"],
                     np.zeros(6) if tag == "ast30z"
                     else EXT["gm6_km3_s2"])
    if tag in ("ast30", "ast30z"):
        return y0, gm
    if tag == "camilla_alt":
        z = np.load(NB / "final" / "asteroid_ic_j2000.npz")
        names = [str(x) for x in z["names"]]
        idx = 11 + names.index("Camilla")
        gm = gm.copy()
        gm[idx] = CAMILLA_ALT_GM * CONV
        return y0, gm
    if tag == "phantom":
        return _append(y0, gm, EXT["pool_y"][:1], [0.0])
    if tag.startswith("cand_"):
        num = int(tag[5:])
        j = POOL_NUMS.index(num)
        return _append(y0, gm, EXT["pool_y"][j:j + 1],
                       [float(EXT["pool_gm_km3_s2"][j])])
    raise ValueError(tag)


def b_to_ssb_pos(yb, gm):
    """相対座標の状態から SSB 位置 (n, 3) だけを復元する。"""
    n = len(gm)
    gm_e, gm_m = gm[EARTH_I], gm[MOON_I]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    pos_b = yb[:3 * n].reshape(n, 3)
    pos = pos_b.copy()
    r = pos_b[MOON_I]
    pos[EARTH_I] = pos_b[EARTH_I] - fm * r
    pos[MOON_I] = pos_b[EARTH_I] + fe * r
    return pos


def run(tag: str, forward: bool, span_days=None):
    dtag = "fwd" if forward else "bwd"
    span_total = (END - EPOCH) if forward else (EPOCH - START)
    if span_days is not None:
        span_total = min(span_total, float(span_days))

    y0, gm = build_system(tag)
    n = len(gm)
    rhs = build_rhs_b_jit(gm, final_run.CFG)
    yb0 = e1.to_b_state(y0, gm)
    rhs(0.0, yb0)  # JIT ウォームアップ

    if forward:
        jd_d = JD_DAILY_ALL[(JD_DAILY_ALL >= EPOCH)
                            & (JD_DAILY_ALL <= EPOCH + span_total)]
    else:
        jd_d = JD_DAILY_ALL[(JD_DAILY_ALL <= EPOCH)
                            & (JD_DAILY_ALL >= EPOCH - span_total)][::-1]
    off_d = np.abs(jd_d - EPOCH)
    nd = len(jd_d)
    d_pos = np.zeros((nd, len(STORE_I), 3))

    ckpt_path = HERE / f"asteroid_ckpt_{tag}_{dtag}.npz"
    t_start, yb_start = 0.0, yb0
    di0 = steps0 = resumes = 0
    if ckpt_path.exists():
        ck = np.load(ckpt_path)
        t_start = float(ck["t"])
        yb_start = ck["yb"]
        di0 = int(ck["di"])
        steps0 = int(ck["steps"])
        resumes = int(ck["resumes"]) + 1
        d_pos[:di0] = ck["d_pos"]
        print(f"  {tag} {dtag}: checkpoint から再開 t={t_start:.0f}d "
              f"(resume #{resumes})", flush=True)

    if forward:
        def fun(t, y):
            return rhs(t, y)
    else:
        def fun(t, y):
            return -rhs(-t, y)

    stepper = Dop853(fun, t_start, yb_start, span_total,
                     rtol=RTOL, atol=ATOL)
    di, steps = di0, steps0
    last_ckpt = steps
    t_begin = time.time()

    def save_ckpt():
        np.savez(ckpt_path, t=stepper.t, yb=stepper.y, steps=steps,
                 di=di, resumes=resumes, d_pos=d_pos[:di])

    while stepper.status == "running":
        stepper.step()
        steps += 1
        interp = stepper.dense_output()
        t_new = stepper.t
        while di < nd and off_d[di] <= t_new + 1e-12:
            pos = b_to_ssb_pos(interp(off_d[di]), gm)
            d_pos[di] = pos[STORE_I]
            di += 1
        if steps - last_ckpt >= CKPT_EVERY_STEPS:
            save_ckpt()
            last_ckpt = steps
            print(f"  {tag} {dtag} t={t_new:.0f}/{span_total:.0f}d "
                  f"steps={steps} di={di}/{nd} "
                  f"elapsed={time.time() - t_begin:.0f}s", flush=True)
    assert di == nd, (di, nd)

    if forward:
        out = dict(jd_daily=jd_d, pos_daily=d_pos)
    else:
        out = dict(jd_daily=jd_d[::-1].copy(),
                   pos_daily=d_pos[::-1].copy())
    out_path = HERE / f"asteroid_series_{tag}_{dtag}.npz"
    np.savez(out_path, **out)
    ckpt_path.unlink(missing_ok=True)
    meta = {"tag": tag, "direction": dtag, "n_bodies": n,
            "steps": steps, "resumes": resumes,
            "seconds": time.time() - t_begin,
            "rtol": RTOL, "atol": ATOL, "span_days": span_total,
            "rhs": "rhs_jit (numba, dynamics2 equivalent)",
            "n_daily": nd, "store_keys": STORE_KEYS}
    (HERE / f"asteroid_result_{tag}_{dtag}.json").write_text(
        json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1), flush=True)


if __name__ == "__main__":
    span = None
    if "--span-days" in sys.argv:
        i = sys.argv.index("--span-days")
        span = float(sys.argv[i + 1])
    run(sys.argv[1], sys.argv[2] == "fwd", span)
