"""実験5 解析: 締めた解 (条件A) の順方向残差の集計。

- 年代別 max/mean/RMS (final_run.CENTURY_JD と同一境界)、
  2300 年代と全体の 60" ゲート判定
- 基準解 (実験3) との解同士の差を年代別に出し、数値ドリフトの
  寄与を定量化 (月次平均の傾き・端点)
- 再開点 (ステッパ再構築点) 前後の月次平均の連続性確認:
  再開点を挟む月次平均と、前後窓の線形フィットの接続ジャンプ
- 成長フィット (月次平均への線形+二次) と 60" 初回超過
出力: exp5_results.json
"""
import json
from pathlib import Path

import numpy as np

DIAG = Path(__file__).resolve().parent
GATE = 60.0

# final_run.CENTURY_JD を EPOCH (2451545.0) からのオフセットに換算
CENTURY_OFF = {"2000s": 0.0, "2100s": 36525.0, "2200s": 73049.0,
               "2300s": 108573.0}
SPAN_END = 146104.0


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


def per_century(off, dlon):
    out = {}
    names = list(CENTURY_OFF)
    for i, name in enumerate(names):
        lo = CENTURY_OFF[name]
        hi = (CENTURY_OFF[names[i + 1]] if i + 1 < len(names)
              else SPAN_END + 0.25)
        sel = (off >= lo) & (off < hi)
        if sel.any():
            a = np.abs(dlon[sel])
            out[name] = {"max_arcsec": float(a.max()),
                         "mean_arcsec": float(a.mean()),
                         "rms_arcsec": float(np.sqrt((a ** 2).mean())),
                         "epochs": int(sel.sum()),
                         "complete": bool(off.max() >= hi - 0.25)}
    a = np.abs(dlon)
    out["overall"] = {"max_arcsec": float(a.max()),
                      "mean_arcsec": float(a.mean()),
                      "rms_arcsec": float(np.sqrt((a ** 2).mean())),
                      "epochs": int(len(a)),
                      "reached_day": float(off.max()),
                      "reached_years": float(off.max() / 365.25)}
    return out


def continuity(off, dlon, resume_points):
    tb, db = monthly_means(off, dlon)
    res = []
    for tr in resume_points:
        if tr <= 0.0:
            continue
        pre = (tb >= tr - 130.0) & (tb <= tr - 15.0)
        post = (tb >= tr + 15.0) & (tb <= tr + 130.0)
        item = {"resume_day": float(tr),
                "resume_years": float(tr / 365.25)}
        # 再開点を挟む直前・直後の月次平均
        before = tb < tr
        after = tb >= tr
        if before.any() and after.any():
            item["monthly_mean_just_before"] = float(db[before][-1])
            item["monthly_mean_just_after"] = float(db[after][0])
            item["adjacent_monthly_diff"] = float(
                db[after][0] - db[before][-1])
        if pre.sum() >= 3 and post.sum() >= 3:
            c_pre = np.polyfit(tb[pre], db[pre], 1)
            c_post = np.polyfit(tb[post], db[post], 1)
            item["jump_at_resume_arcsec"] = float(
                np.polyval(c_post, tr) - np.polyval(c_pre, tr))
            item["slope_before_arcsec_per_yr"] = float(c_pre[0] * 365.25)
            item["slope_after_arcsec_per_yr"] = float(c_post[0] * 365.25)
        res.append(item)
    return res


def growth_fit(off, dlon):
    tb, db = monthly_means(off, dlon)
    t_yr = tb / 365.25
    c2 = np.polyfit(t_yr, db, 2)
    c1 = np.polyfit(t_yr, db, 1)
    return {"months": len(tb),
            "linear_arcsec_per_yr": float(c1[0]),
            "quad_arcsec_per_yr2": float(c2[0]),
            "quad_linear_arcsec_per_yr": float(c2[1]),
            "end_value_arcsec": float(db[-1]),
            "max_abs_monthly_mean": float(np.abs(db).max())}


def first_crossings(off, dlon):
    a = np.abs(dlon)
    res = {}
    hit = np.nonzero(a > GATE)[0]
    res["first_raw_exceed_day"] = (float(off[hit[0]]) if len(hit) else None)
    nd = len(a) // 4
    daily_max = a[:nd * 4].reshape(nd, 4).max(axis=1)
    hitd = np.nonzero(daily_max > GATE)[0]
    res["first_daily_max_exceed_day"] = (float(off[hitd[0] * 4])
                                         if len(hitd) else None)
    if nd >= 30:
        from numpy.lib.stride_tricks import sliding_window_view
        roll_min = sliding_window_view(daily_max, 30).min(axis=1)
        hits = np.nonzero(roll_min > GATE)[0]
        res["first_sustained_30d_exceed_day"] = (
            float(off[hits[0] * 4]) if len(hits) else None)
    res["frac_samples_over_gate"] = float((a > GATE).mean())
    return res


def main():
    final = DIAG / "exp5_series_A_fwd.npz"
    src = final if final.exists() else DIAG / "exp5_series_A_fwd_partial.npz"
    st = np.load(src)
    off_t, dl_t = st["offsets"], st["dlon"]
    resume_points = ([float(x) for x in st["resume_points"]]
                     if "resume_points" in st else [])
    sb = np.load(DIAG / "exp3_series_fwd.npz")
    off_b, dl_b = sb["offsets"], sb["dlon"]

    out = {"source_series": src.name, "gate_arcsec": GATE}
    out["tight_per_century"] = per_century(off_t, dl_t)
    out["base_per_century"] = per_century(off_b, dl_b)

    c2300 = out["tight_per_century"].get("2300s", {})
    out["gate_2300s_pass"] = (bool(c2300.get("complete"))
                              and c2300.get("max_arcsec", 1e9) <= GATE)
    out["gate_2300s_max_arcsec"] = c2300.get("max_arcsec")
    out["gate_overall_pass"] = bool(
        out["tight_per_century"]["overall"]["max_arcsec"] <= GATE)

    # 解同士の差 (数値ドリフトの寄与)
    n = min(len(off_t), len(off_b))
    assert np.allclose(off_t[:n], off_b[:n])
    diff = dl_t[:n] - dl_b[:n]
    out["diff_tight_minus_base"] = per_century(off_t[:n], diff)
    tb, db = monthly_means(off_t[:n], diff)
    for label, day in (("at_100y", 36525.0), ("at_200y", 73050.0),
                       ("at_300y", 109575.0)):
        j = int(np.argmin(np.abs(tb - day)))
        out["diff_tight_minus_base"][label] = {
            "day": float(tb[j]), "monthly_mean_arcsec": float(db[j])}
    out["diff_tight_minus_base"]["end_monthly_mean_arcsec"] = float(db[-1])
    c1 = np.polyfit(tb / 365.25, db, 1)
    out["diff_tight_minus_base"]["monthly_mean_slope_arcsec_per_yr"] = \
        float(c1[0])

    out["continuity"] = continuity(off_t, dl_t, resume_points)
    out["growth_fit_tight"] = growth_fit(off_t, dl_t)
    out["crossings_tight"] = first_crossings(off_t, dl_t)

    pj = DIAG / "exp5_partial_A_fwd.json"
    if pj.exists():
        out["run_info"] = json.loads(pj.read_text())

    (DIAG / "exp5_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
