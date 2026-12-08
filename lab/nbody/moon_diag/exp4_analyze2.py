"""実験4 集計 (最終形): 条件 A (チェックポイント部分系列) と
条件 D (LSODA、±100 年完了) を基準解 (実験3) と比較する。

- A: DOP853 rtol=3e-14/atol=1e-15。共有 CPU クォータ逼迫のため
  ±100 年完走前に停止し、チェックポイント (20,000 ステップ、
  t≈12,894 日 ≈ ±35.3 年) までの Δλ 系列を使う。
- D: LSODA rtol=1e-12/atol=1e-14、±100 年完走 (再開 1 回)。
Δλ は全条件で同一の DE440 参照から計算されているため、
Δλ_cond − Δλ_base = λ_cond − λ_base (DE440 は厳密に消える)。
"""
import json
from pathlib import Path

import numpy as np

DIAG = Path(__file__).resolve().parent
EPOCH = 2451545.0
CENTURY_JD = {
    "1800s": 2378497.0, "1900s": 2415021.0, "2000s": 2451545.0,
    "2100s": 2488070.0, "2200s": 2524594.0, "2300s": 2560118.0,
}
CENTURIES = list(CENTURY_JD)


def load_series(path):
    z = np.load(path)
    return z["offsets"], z["dlon"]


def century_of(jd):
    out = np.full(len(jd), "", dtype=object)
    items = list(CENTURY_JD.items())
    for i, (name, lo) in enumerate(items):
        hi = items[i + 1][1] if i + 1 < len(items) else 1e12
        out[(jd >= lo) & (jd < hi)] = name
    return out


def stats(x):
    x = np.asarray(x, dtype=float)
    return {"max": float(np.abs(x).max()), "mean_abs": float(np.abs(x).mean()),
            "rms": float(np.sqrt((x ** 2).mean())), "end": float(x[-1]),
            "n": int(len(x))}


def per_century(jd, x):
    c = century_of(jd)
    return {name: stats(x[c == name]) for name in CENTURIES
            if (c == name).any()}


def odd_even(diff_plus, diff_minus, offsets):
    odd = 0.5 * (diff_plus[1:] - diff_minus[1:])
    even = 0.5 * (diff_plus[1:] + diff_minus[1:])
    t_yr = offsets[1:] / 365.25
    span = offsets[-1]
    bins = np.arange(0.0, span + 30.44, 30.4375)
    idx = np.digitize(t_yr * 365.25, bins)
    tb, ob, eb = [], [], []
    for b in range(1, len(bins)):
        sel = idx == b
        if sel.sum() > 10:
            tb.append(t_yr[sel].mean())
            ob.append(odd[sel].mean())
            eb.append(even[sel].mean())
    tb, ob, eb = map(np.array, (tb, ob, eb))
    res = {"max_abs_odd": float(np.abs(odd).max()),
           "max_abs_even": float(np.abs(even).max()),
           "odd_end": float(odd[-1]), "even_end": float(even[-1])}
    if len(tb) > 2:
        res["odd_linear_fit_arcsec_per_yr"] = float(np.polyfit(tb, ob, 1)[0])
        res["even_quad_fit_arcsec_per_yr2"] = float(np.polyfit(tb, eb, 2)[0])
    return res


def main():
    base, jd = {}, {}
    for tag, sign in (("fwd", 1.0), ("bwd", -1.0)):
        off, dl = load_series(DIAG / f"exp3_series_{tag}.npz")
        base[tag] = (off, dl)
        jd[tag] = EPOCH + sign * off

    out = {"baseline": "exp3 (relative coords, DOP853 rtol=1e-13/atol=1e-14)"}

    # --- 基準解の窓別残差 (成長の物差し) ---
    growth = {}
    for wname, wdays in (("10y", 3652.5), ("31y", 11322.75),
                         ("35.3y", 12894.0), ("100y", 36524.0),
                         ("200y", 73048.0)):
        g = {}
        for tag in ("fwd", "bwd"):
            off, dl = base[tag]
            sel = off <= wdays + 1e-9
            g[tag] = stats(dl[sel])
        growth[wname] = g
    out["baseline_residual_growth"] = growth
    out["baseline_vs_de440_100y"] = {
        tag: {"overall": stats(base[tag][1][base[tag][0] <= 36524.0 + 1e-9]),
              "per_century": per_century(
                  jd[tag][base[tag][0] <= 36524.0 + 1e-9],
                  base[tag][1][base[tag][0] <= 36524.0 + 1e-9])}
        for tag in ("fwd", "bwd")}

    # --- 条件 D (LSODA、±100 年) ---
    d = {}
    entry = {}
    for tag in ("fwd", "bwd"):
        off, dl = load_series(DIAG / f"exp4_series_D_{tag}.npz")
        n = len(dl)
        d[tag] = dl
        b = base[tag][1][:n]
        entry[tag] = {
            "vs_de440": {"overall": stats(dl),
                         "per_century": per_century(jd[tag][:n], dl)},
            "diff_vs_baseline": {
                "overall": stats(dl - b),
                "per_century": per_century(jd[tag][:n], dl - b)}}
    entry["diff_oddeven_100y"] = odd_even(
        d["fwd"] - base["fwd"][1][:len(d["fwd"])],
        d["bwd"] - base["bwd"][1][:len(d["bwd"])],
        base["fwd"][0][:len(d["fwd"])])
    out["D_lsoda_rtol1e-12"] = entry

    # --- 条件 A (DOP853 rtol=3e-14、チェックポイント部分系列) ---
    a = {}
    entry = {}
    for tag in ("fwd", "bwd"):
        ck = np.load(DIAG / f"exp4_ckpt_A_{tag}.npz")
        dl = ck["moon_dlon"]
        off = np.arange(len(dl)) * 0.25
        np.savez(DIAG / f"exp4_series_A_{tag}_partial.npz",
                 offsets=off, dlon=dl)
        a[tag] = (off, dl)
        b = base[tag][1][:len(dl)]
        entry[tag] = {
            "span_days": float(off[-1]),
            "vs_de440": {"overall": stats(dl),
                         "per_century": per_century(jd[tag][:len(dl)], dl)},
            "diff_vs_baseline": {
                "overall": stats(dl - b),
                "per_century": per_century(jd[tag][:len(dl)], dl - b)},
            "baseline_same_window": stats(b)}
    ncommon = min(len(a["fwd"][1]), len(a["bwd"][1]))
    entry["diff_oddeven"] = odd_even(
        a["fwd"][1][:ncommon] - base["fwd"][1][:ncommon],
        a["bwd"][1][:ncommon] - base["bwd"][1][:ncommon],
        a["fwd"][0][:ncommon])
    entry["common_window_days"] = float(a["fwd"][0][ncommon - 1])
    # A と D の差 (A の窓まで)
    ad = {}
    for tag in ("fwd", "bwd"):
        n = len(a[tag][1])
        ad[tag] = stats(a[tag][1] - d[tag][:n])
    entry["diff_vs_D_same_window"] = ad
    out["A_dop853_rtol3e-14_partial"] = entry

    (DIAG / "exp4_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
