"""月の 600 年検証: 1800〜2399 年全域、6 時間間隔、DE440 と比較。

比較条件は MODEL_SPEC.md §8 と同一 (幾何学位置・同一 ε_A・TDB・
地心黄経差)。合格条件 (監査 #21): 最大黄経誤差 60 秒角以下。

積分は元期 J2000.0 から順方向 (→2400) と逆方向 (→1800) を
各方向とも再開なしの連続積分で進め (DOP853 ステッパを直接
駆動)、6 時間間隔サンプルで DE440 と比較して統計を蓄積する
(全サンプルは保持しない)。solve_ivp のブロック再開は再開
ごとに位相キックを注入し誤差が連続積分の 13 倍に増えることを
実測したため使わない (diag_blockcheck.py、報告書参照)。

使い方: python validate_moon_600y.py <tau_e_seconds>
出力: validation_moon_600y.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

import moon_common as mc
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig
from meijutsu_engine.astronomy.ephemeris.model import (
    RANGE_END_JD_TDB as END, RANGE_START_JD_TDB as START)

LAB = Path(__file__).resolve().parent
BLOCK_DAYS = 1461.0
STEP = 0.25  # 6 時間

CENTURY_JD = {
    "1800s": 2378497.0, "1900s": 2415021.0, "2000s": 2451545.0,
    "2100s": 2488070.0, "2200s": 2524594.0, "2300s": 2560118.0,
}


class Accumulator:
    def __init__(self):
        self.n = 0
        self.max_abs = 0.0
        self.sum_abs = 0.0
        self.sum_sq = 0.0
        self.max_dlat = 0.0
        self.max_dpos = 0.0
        self.by_century = {k: 0.0 for k in CENTURY_JD}
        self.daily_max = {}  # jd (int day) -> max |dlon| that day

    def add(self, jd, dlon, dlat, dpos):
        a = np.abs(dlon)
        self.n += len(jd)
        self.max_abs = max(self.max_abs, float(a.max()))
        self.sum_abs += float(a.sum())
        self.sum_sq += float((a ** 2).sum())
        self.max_dlat = max(self.max_dlat, float(np.abs(dlat).max()))
        self.max_dpos = max(self.max_dpos, float(dpos.max()))
        bounds = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
        for name, cjd in bounds:
            nxt = min([v for _n, v in bounds if v > cjd] + [END])
            sel = (jd >= cjd) & (jd < nxt)
            if sel.any():
                self.by_century[name] = max(self.by_century[name],
                                            float(a[sel].max()))
        days = np.floor(jd).astype(int)
        for d in np.unique(days):
            sel = days == d
            v = float(a[sel].max())
            if v > self.daily_max.get(int(d), 0.0):
                self.daily_max[int(d)] = v

    def summary(self):
        return {
            "epochs": self.n,
            "max_arcsec": self.max_abs,
            "mean_arcsec": self.sum_abs / self.n,
            "rms_arcsec": float(np.sqrt(self.sum_sq / self.n)),
            "max_abs_dlat_arcsec": self.max_dlat,
            "max_pos_diff_km": self.max_dpos,
            "max_by_century_arcsec": self.by_century,
            "pass_le_60_arcsec": bool(self.max_abs <= 60.0),
        }

    def state_dict(self):
        return {"n": self.n, "max_abs": self.max_abs,
                "sum_abs": self.sum_abs, "sum_sq": self.sum_sq,
                "max_dlat": self.max_dlat, "max_dpos": self.max_dpos,
                "by_century": self.by_century,
                "daily_max": {str(k): v for k, v in
                              self.daily_max.items()}}

    def load_state(self, s):
        self.n = s["n"]
        self.max_abs = s["max_abs"]
        self.sum_abs = s["sum_abs"]
        self.sum_sq = s["sum_sq"]
        self.max_dlat = s["max_dlat"]
        self.max_dpos = s["max_dpos"]
        self.by_century = s["by_century"]
        self.daily_max = {int(k): v for k, v in s["daily_max"].items()}


def run_direction(eph, gm, y0, cfg, forward, acc, rtol=1e-13,
                  atol=1e-14):
    """1 方向を再開なしの連続積分で進める (Dop853 ステッパを直接駆動)。

    solve_ivp をブロックごとに再開する方式では、再開のたびに
    位相キックが注入され誤差が増えることを実測した
    (diag_blockcheck: 4 年ブロック×13 で連続積分の 5 倍)。
    そのためステッパを手で回し、ステップ内の稠密出力で
    6 時間間隔サンプルを評価する (メモリはステップ単位で一定)。
    """
    from scipy.integrate._ivp.rk import DOP853 as Dop853
    from meijutsu_engine.astronomy.ephemeris import dynamics2

    span_total = (END - mc.EPOCH) if forward else (mc.EPOCH - START)
    sign = 1.0 if forward else -1.0
    tag = "fwd" if forward else "bwd"
    ckpt_path = LAB / f"validate_ckpt_{tag}.json"

    # チェックポイントがあれば再開する (実行環境の再起動対策)。
    # 再開はステッパの作り直しを 1 回だけ伴う。状態 (t, y) 自体は
    # ステッパ端点の厳密値を使う。
    t_start = 0.0
    y_start = y0
    sample_t0 = 0.0
    steps0 = 0
    if ckpt_path.exists():
        ck = json.loads(ckpt_path.read_text())
        if (ck["tau"] == cfg.tau_e_seconds and ck["rtol"] == rtol
                and ck["atol"] == atol):
            t_start = ck["t"]
            y_start = np.array(ck["y"])
            sample_t0 = ck["sample_t"]
            steps0 = ck["steps"]
            acc.load_state(ck["acc"])
            print(f"  {tag}: resuming from checkpoint t={t_start:.0f}d",
                  flush=True)

    def fun(t, y):
        return dynamics2.rhs2(t, y, gm, cfg)

    if forward:
        stepper = Dop853(fun, t_start, y_start, span_total, rtol=rtol,
                         atol=atol)
    else:
        def fun_rev(t, y):
            return -fun(-t, y)
        stepper = Dop853(fun_rev, t_start, y_start, span_total,
                         rtol=rtol, atol=atol)
    n = len(gm)
    sample_t = sample_t0
    buf_jd, buf_pos = [], []

    def flush():
        if not buf_jd:
            return
        jd = np.array(buf_jd)
        pos = np.array(buf_pos)
        ref = mc.ref_earth_moon(eph, jd)
        dlon, dlat, dpos = mc.moon_dlon_arcsec(pos, ref)
        acc.add(jd, dlon, dlat, dpos)
        buf_jd.clear()
        buf_pos.clear()

    steps = steps0
    while stepper.status == "running":
        stepper.step()
        steps += 1
        interp = stepper.dense_output()
        t_old, t_new = stepper.t_old, stepper.t
        while sample_t <= t_new:
            y_s = interp(sample_t)
            buf_pos.append(y_s[:3 * n].reshape(n, 3).copy())
            buf_jd.append(mc.EPOCH + sign * sample_t)
            sample_t += STEP
        if len(buf_jd) >= 20000:
            flush()
            ckpt = {"tau": cfg.tau_e_seconds, "rtol": rtol,
                    "atol": atol, "t": float(stepper.t),
                    "sample_t": float(sample_t), "steps": steps,
                    "y": stepper.y.tolist(), "acc": acc.state_dict()}
            ckpt_path.write_text(json.dumps(ckpt))
            print(f"  {tag} t={t_new:.0f}d steps={steps} "
                  f"running max = {acc.max_abs:.3f} arcsec", flush=True)
    flush()
    ckpt_path.unlink(missing_ok=True)
    print(f"  {tag} done: steps={steps} "
          f"max = {acc.max_abs:.3f} arcsec", flush=True)
    return stepper.y


def main():
    tau = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
    rtol = float(sys.argv[2]) if len(sys.argv) > 2 else 1e-13
    atol = float(sys.argv[3]) if len(sys.argv) > 3 else 1e-14
    cfg = ModelConfig(tau_e_seconds=tau)
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    acc = Accumulator()
    t_start = time.time()
    print(f"validating Moon 1800-2399, tau_E = {tau} s, "
          f"rtol={rtol} ...", flush=True)
    run_direction(eph, gm, y0, cfg, True, acc, rtol, atol)
    partial = acc.summary()
    (LAB / "validation_moon_600y_fwd_partial.json").write_text(
        json.dumps(partial, ensure_ascii=False, indent=1))
    print("wrote forward partial summary", flush=True)
    run_direction(eph, gm, y0, cfg, False, acc, rtol, atol)
    summary = acc.summary()
    summary["tau_e_seconds"] = tau
    summary["integrator"] = {"method": "DOP853", "rtol": rtol,
                             "atol": atol}
    summary["config"] = {
        "eih": cfg.eih, "earth_field_degree": cfg.earth_field_degree,
        "moon_field_degree": cfg.moon_field_degree, "tides": cfg.tides,
        "tau_m_seconds": cfg.tau_m_seconds}
    summary["seconds"] = time.time() - t_start
    summary["comparison"] = (
        "geometric positions, SSB/ICRF both sides, geocentric ecliptic "
        "longitude with IAU 2006 obliquity 84381.406 arcsec, TDB, "
        "6-hour sampling, DE440 oracle (also the IC source)")
    daily = {str(k): v for k, v in sorted(acc.daily_max.items())}
    out = {"summary": summary, "daily_max_arcsec": daily}
    (LAB / "validation_moon_600y.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False, indent=1), flush=True)
    print(f"wrote validation_moon_600y.json in {summary['seconds']:.0f}s",
          flush=True)


if __name__ == "__main__":
    main()
