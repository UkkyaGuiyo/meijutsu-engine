"""実験3 解析: 相対座標版 600 年測定の集計。

- 月: 年代別 max/mean/RMS (partial JSON)、60" ゲート判定、
  60" 初回超過 (生系列と日次最大の持続超過)、成長パターンの
  フィット (月次平均した符号付き Δλ への線形+二次)
- 奇・偶分解: 共通窓 ±(EPOCH-START) ≈ ±200 年で exp1 と同手法
  (月次平均 → 奇成分は線形、偶成分は二次でフィット)。
  参考として最初の ±31 年窓でも同じ分解を行い exp1 と接続する
- 惑星: v2 (final/validation_final.json) との回帰比較
出力: exp3_results.json
"""
import json
from pathlib import Path

import numpy as np

DIAG = Path(__file__).resolve().parent
LAB = DIAG.parent

GATE = 60.0


def monthly_means(t_days, d):
    bins = np.arange(0.0, t_days.max() + 30.44, 30.4375)
    idx = np.digitize(t_days, bins)
    tb, db = [], []
    for b in range(1, len(bins)):
        sel = idx == b
        if sel.sum() > 10:
            tb.append(t_days[sel].mean())
            db.append(d[sel].mean())
    return np.array(tb), np.array(db)


def odd_even(off, d_plus, d_minus, span_days):
    """off: 0.25 日グリッドのオフセット (両方向共通)。"""
    sel = off <= span_days + 1e-9
    o = off[sel]
    odd = 0.5 * (d_plus[sel][1:] - d_minus[sel][1:])
    even = 0.5 * (d_plus[sel][1:] + d_minus[sel][1:])
    t = o[1:]
    tb, ob = monthly_means(t, odd)
    _, eb = monthly_means(t, even)
    t_yr = tb / 365.25
    out = {"span_years": span_days / 365.25,
           "max_abs_odd": float(np.abs(odd).max()),
           "max_abs_even": float(np.abs(even).max()),
           "odd_end": float(ob[-1]), "even_end": float(eb[-1])}
    if len(tb) > 3:
        c1 = np.polyfit(t_yr, ob, 1)
        c2 = np.polyfit(t_yr, eb, 2)
        out["odd_linear_arcsec_per_yr"] = float(c1[0])
        out["odd_const_arcsec"] = float(c1[1])
        out["even_quad_arcsec_per_yr2"] = float(c2[0])
        out["even_linear_arcsec_per_yr"] = float(c2[1])
    return out


def first_crossings(off_days, dlon):
    a = np.abs(dlon)
    res = {}
    hit = np.nonzero(a > GATE)[0]
    res["first_raw_exceed_day"] = (float(off_days[hit[0]])
                                   if len(hit) else None)
    # 日次最大 (0.25 日 × 4) で見た持続超過: 以後その水準を
    # 下回らない最初の日、ではなく単に日次最大の初回超過を採る
    nd = len(a) // 4
    daily_max = a[:nd * 4].reshape(nd, 4).max(axis=1)
    hitd = np.nonzero(daily_max > GATE)[0]
    res["first_daily_max_exceed_day"] = (float(off_days[hitd[0] * 4])
                                         if len(hitd) else None)
    # 30 日移動最大が 60" を超えたままになる最初の時点
    if nd >= 30:
        # 30 日窓の最小値が 60" 超 = 窓内ずっと超過
        from numpy.lib.stride_tricks import sliding_window_view
        roll_min = sliding_window_view(daily_max, 30).min(axis=1)
        hits = np.nonzero(roll_min > GATE)[0]
        res["first_sustained_30d_exceed_day"] = (
            float(off_days[hits[0] * 4]) if len(hits) else None)
    res["frac_samples_over_gate"] = float((a > GATE).mean())
    return res


def growth_fit(off_days, dlon):
    tb, db = monthly_means(off_days, dlon)
    t_yr = tb / 365.25
    c2 = np.polyfit(t_yr, db, 2)
    c1 = np.polyfit(t_yr, db, 1)
    return {"months": len(tb),
            "linear_arcsec_per_yr": float(c1[0]),
            "quad_arcsec_per_yr2": float(c2[0]),
            "quad_linear_arcsec_per_yr": float(c2[1]),
            "end_value_arcsec": float(db[-1]),
            "max_abs_monthly_mean": float(np.abs(db).max())}


def main():
    pf = json.loads((DIAG / "exp3_partial_fwd.json").read_text())
    pb = json.loads((DIAG / "exp3_partial_bwd.json").read_text())
    sf = np.load(DIAG / "exp3_series_fwd.npz")
    sb = np.load(DIAG / "exp3_series_bwd.npz")
    off_f, dl_f = sf["offsets"], sf["dlon"]
    off_b, dl_b = sb["offsets"], sb["dlon"]
    assert len(off_f) == len(dl_f) and len(off_b) == len(dl_b)

    out = {"gate_arcsec": GATE,
           "moon_6h": {"fwd": pf["moon_6h"], "bwd": pb["moon_6h"]},
           "earth_ssb_km": {"fwd": pf["earth_ssb_km"],
                            "bwd": pb["earth_ssb_km"]},
           "steps": {"fwd": pf["steps"], "bwd": pb["steps"]},
           "resumes": {"fwd": pf["resumes"], "bwd": pb["resumes"]},
           "seconds": {"fwd": pf["seconds"], "bwd": pb["seconds"]}}

    overall_max = max(pf["moon_6h"]["max_arcsec"],
                      pb["moon_6h"]["max_arcsec"])
    out["moon_gate_pass"] = bool(overall_max <= GATE)
    out["moon_overall_max_arcsec"] = float(overall_max)

    out["crossings"] = {"fwd": first_crossings(off_f, dl_f),
                        "bwd": first_crossings(off_b, dl_b)}
    out["growth_fit"] = {"fwd": growth_fit(off_f, dl_f),
                         "bwd": growth_fit(off_b, dl_b)}

    common = min(off_f.max(), off_b.max())
    nf = int(round(common / 0.25)) + 1
    out["odd_even_200y"] = odd_even(off_f[:nf], dl_f[:nf], dl_b[:nf],
                                    common)
    span31 = 31.0 * 365.25
    n31 = int(round(span31 / 0.25)) + 1
    out["odd_even_31y"] = odd_even(off_f[:n31], dl_f[:n31], dl_b[:n31],
                                   span31)

    v2 = json.loads((LAB / "final" / "validation_final.json").read_text())
    reg = {}
    for tag, part in (("fwd", pf), ("bwd", pb)):
        for body, s in part["planets_daily"].items():
            v2max = v2["planets_daily"][body]["max_arcsec"]
            reg.setdefault(body, {})[tag] = {
                "max_arcsec": s["max_arcsec"], "v2_max_arcsec": v2max,
                "ratio_to_v2": s["max_arcsec"] / v2max,
                "by_century": s["max_by_century_arcsec"]}
    out["planets_regression"] = reg
    out["planets_all_under_1arcsec"] = bool(all(
        s["max_arcsec"] <= 1.0
        for part in (pf, pb) for k, s in part["planets_daily"].items()
        if k != "moon"))

    (DIAG / "exp3_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
