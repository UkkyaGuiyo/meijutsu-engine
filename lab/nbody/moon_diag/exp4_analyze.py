"""実験4 集計: 各条件の DE440 残差と、基準解 (実験3) との解同士差を
年代別に出し、数値寄与と物理寄与の分離判定材料をまとめる。

Δλ は全条件で同一の DE440 参照から計算されているため、
Δλ_cond − Δλ_base = λ_cond − λ_base (DE440 は厳密に消える)。

窓: 基準解 (実験3) は ±200 年の系列を持つが、本実験の再積分は
計算資源 (共有 CPU クォータ) の制約で ±100 年 (36,524 日) に
絞った。比較は全て共通窓 ±100 年で行い、基準解の ±200 年残差は
参考値として併記する。
"""
import json
from pathlib import Path

import numpy as np

DIAG = Path(__file__).resolve().parent

EPOCH = 2451545.0  # J2000.0 TDB (model.EPOCH_JD_TDB)
CENTURY_JD = {  # final_run.CENTURY_JD と同一
    "1800s": 2378497.0, "1900s": 2415021.0, "2000s": 2451545.0,
    "2100s": 2488070.0, "2200s": 2524594.0, "2300s": 2560118.0,
}
CENTURIES = ["1800s", "1900s", "2000s", "2100s", "2200s", "2300s"]
SPAN200 = 73048.0
SPAN100 = 36524.0
N100 = int(SPAN100 / 0.25) + 1


def load_series(path):
    z = np.load(path)
    return z["offsets"], z["dlon"]


def century_of(jd):
    out = np.full(len(jd), "", dtype=object)
    bounds = [(CENTURY_JD["1800s"], CENTURY_JD["1900s"], "1800s"),
              (CENTURY_JD["1900s"], CENTURY_JD["2000s"], "1900s"),
              (CENTURY_JD["2000s"], CENTURY_JD["2100s"], "2000s"),
              (CENTURY_JD["2100s"], CENTURY_JD["2200s"], "2100s"),
              (CENTURY_JD["2200s"], CENTURY_JD["2300s"], "2200s"),
              (CENTURY_JD["2300s"], 1e12, "2300s")]
    for lo, hi, name in bounds:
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
    """解同士差の符号付き系列 (元期対称) の奇・偶分解。"""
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
    base_full, base, jd, jd100 = {}, {}, {}, {}
    for tag, sign in (("fwd", 1.0), ("bwd", -1.0)):
        off, dl = load_series(DIAG / f"exp3_series_{tag}.npz")
        sel = off <= SPAN200 + 1e-9
        base_full[tag] = dl[sel]
        base[tag] = dl[sel][:N100]
        jd[tag] = EPOCH + sign * off[sel]
        jd100[tag] = jd[tag][:N100]
    off100 = np.arange(0.0, SPAN100 + 1e-9, 0.25)

    out = {"baseline": "exp3 (relative coords, DOP853 rtol=1e-13/atol=1e-14)",
           "baseline_vs_de440_200y_reference": {
               tag: {"overall": stats(base_full[tag]),
                     "per_century": per_century(jd[tag], base_full[tag])}
               for tag in ("fwd", "bwd")},
           "baseline_vs_de440_100y": {
               tag: {"overall": stats(base[tag]),
                     "per_century": per_century(jd100[tag], base[tag])}
               for tag in ("fwd", "bwd")}}

    sol = {}
    for cond, label in (("A", "A_dop853_rtol3e-14_atol1e-15"),
                        ("D", "D_lsoda_rtol1e-12_atol1e-14")):
        sol[cond] = {}
        entry = {}
        for tag in ("fwd", "bwd"):
            off, dl = load_series(DIAG / f"exp4_series_{cond}_{tag}.npz")
            assert np.allclose(off, off100), (cond, tag, len(off))
            sol[cond][tag] = dl
            entry[tag] = {
                "vs_de440": {"overall": stats(dl),
                             "per_century": per_century(jd100[tag], dl)},
                "diff_vs_baseline": {
                    "overall": stats(dl - base[tag]),
                    "per_century": per_century(jd100[tag], dl - base[tag])}}
        entry["diff_oddeven_100y"] = odd_even(
            sol[cond]["fwd"] - base["fwd"], sol[cond]["bwd"] - base["bwd"],
            off100)
        out[label] = entry

    ad = {}
    for tag in ("fwd", "bwd"):
        diff = sol["A"][tag] - sol["D"][tag]
        ad[tag] = {"overall": stats(diff),
                   "per_century": per_century(jd100[tag], diff)}
    ad["diff_oddeven_100y"] = odd_even(
        sol["A"]["fwd"] - sol["D"]["fwd"], sol["A"]["bwd"] - sol["D"]["bwd"],
        off100)
    out["A_vs_D_diff_100y"] = ad

    (DIAG / "exp4_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
