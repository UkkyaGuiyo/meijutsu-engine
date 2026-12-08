"""課題0: v4 製品の月残差系列 (符号付き Δλ, 6時間格子, 1800〜2399) の
スペクトル解析と統計の切り分け。

- 「平均 6.15 秒角」が符号付き平均か平均絶対値かを確定する。
- 対象周期 (月周期=朔望月 / 近点周期=近点月 / 年周期 / 18.6 年節点周期、
  対照として近点歳差 8.85 年・交点月・回帰月・出差・二均差) について、
  二次トレンドと同時の最小二乗フィットで振幅を測る。
- FFT (二次デトレンド後) の上位ピークも併記する。

入力: lab/nbody/v4/moon_series_v4_{fwd,bwd}.npz (jd, dlon[秒角])
出力: moon_spectrum_results.json, moon_spectrum_periodogram.npz
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
V4 = HERE.parent / "v4"
EPOCH = 2451545.0

# 対象周期 [日]
PERIODS = {
    "synodic_month": 29.530588853,       # 朔望月 (月周期)
    "anomalistic_month": 27.554549878,   # 近点月 (近点周期)
    "draconic_month": 27.212220817,      # 交点月
    "tropical_month": 27.321661547,      # 回帰月
    "evection": 31.811935,               # 出差
    "variation": 14.765294,              # 二均差
    "annual": 365.25,                    # 年周期
    "semiannual": 182.625,
    "apsidal_precession_8.85y": 3232.60545,   # 近点歳差周期
    "nodal_18.6y": 6798.383,             # 節点 (交点) 歳差周期
    "nodal_half_9.3y": 3399.19,
}


def load_series():
    parts = []
    for tag in ("bwd", "fwd"):
        z = np.load(V4 / f"moon_series_v4_{tag}.npz")
        parts.append((z["jd"], z["dlon"]))
    jd = np.concatenate([p[0] for p in parts])
    dl = np.concatenate([p[1] for p in parts])
    order = np.argsort(jd)
    jd, dl = jd[order], dl[order]
    # J2000 の重複点を落とす
    keep = np.ones(len(jd), dtype=bool)
    dup = np.where(np.diff(jd) < 1e-9)[0]
    keep[dup + 1] = False
    return jd[keep], dl[keep]


def fit_period(t_day, y, period):
    """二次トレンド + sin/cos(period) の同時 LSQ。振幅と位相を返す。"""
    tc = (t_day - t_day.mean()) / 36525.0
    w = 2.0 * np.pi / period
    A = np.column_stack([np.ones_like(tc), tc, tc ** 2,
                         np.sin(w * t_day), np.cos(w * t_day)])
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    amp = float(np.hypot(coef[3], coef[4]))
    resid = y - A @ coef
    return amp, float(np.sqrt((resid ** 2).mean()))


def main():
    jd, dl = load_series()
    t = jd - EPOCH
    dt = np.median(np.diff(jd))
    out = {"grid": {"n": int(len(jd)), "dt_days": float(dt),
                    "span": [float(jd[0]), float(jd[-1])]}}
    out["stats"] = {
        "max_abs_arcsec": float(np.abs(dl).max()),
        "signed_mean_arcsec": float(dl.mean()),
        "mean_abs_arcsec": float(np.abs(dl).mean()),
        "rms_arcsec": float(np.sqrt((dl ** 2).mean())),
        "median_abs_arcsec": float(np.median(np.abs(dl))),
    }
    # 世紀別
    cent = {}
    edges = [(2378497.0, "1800s"), (2415021.0, "1900s"),
             (2451545.0, "2000s"), (2488070.0, "2100s"),
             (2524594.0, "2200s"), (2560118.0, "2300s")]
    for i, (lo, name) in enumerate(edges):
        hi = edges[i + 1][0] if i + 1 < len(edges) else jd[-1] + 1.0
        sel = (jd >= lo) & (jd < hi)
        if sel.sum():
            cent[name] = {
                "max_abs": float(np.abs(dl[sel]).max()),
                "mean_abs": float(np.abs(dl[sel]).mean()),
                "signed_mean": float(dl[sel].mean()),
                "rms": float(np.sqrt((dl[sel] ** 2).mean()))}
    out["by_century"] = cent

    # 対象周期フィット (全区間 + 前半/後半で成長を見る)
    fits = {}
    for name, per in PERIODS.items():
        amp_all, _ = fit_period(t, dl, per)
        entry = {"period_days": per, "amp_all_arcsec": amp_all}
        for lab, sel in (("1800_2000", jd < EPOCH),
                         ("2000_2400", jd >= EPOCH)):
            if sel.sum() > 1000:
                a, _ = fit_period(t[sel], dl[sel], per)
                entry[f"amp_{lab}"] = a
        fits[name] = entry
    out["targeted_fits"] = fits

    # FFT (二次デトレンド、Hann 窓) の上位ピーク
    tc = t / 36525.0
    trend = np.polyval(np.polyfit(tc, dl, 2), tc)
    y = (dl - trend) * np.hanning(len(dl))
    spec = np.fft.rfft(y)
    freq = np.fft.rfftfreq(len(dl), d=dt)  # cycles/day
    amp = 2.0 * np.abs(spec) / (0.5 * len(dl))  # Hann coherent gain 補正概算
    peaks = []
    idx = np.argsort(amp[1:])[::-1][:400] + 1
    used = []
    for i in idx:
        per = 1.0 / freq[i]
        if any(abs(per - u) / u < 0.02 for u in used):
            continue
        used.append(per)
        peaks.append({"period_days": float(per),
                      "amp_arcsec_approx": float(amp[i])})
        if len(peaks) >= 15:
            break
    out["fft_top_peaks_detrended"] = peaks
    np.savez(HERE / "moon_spectrum_periodogram.npz",
             freq_cyc_per_day=freq, amp_arcsec=amp)
    (HERE / "moon_spectrum_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
