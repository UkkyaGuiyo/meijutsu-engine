"""実験6: 集計解析。

- ベースライン A (条件A・逆方向 −200年) の年代別統計と、
  実験3基準解との解同士の差 (逆方向の数値ドリフト寄与)。
- 周波数依存モデル B との同一時刻符号付き差 d(t) = λ_B − λ_A
  (追加指示1: 最大残差の引き算ではなく d(t) で評価する)。
- 刻み感度対照 (追加指示2): max_step=0.4 の B 対照ランから
  d_ctrl(t) を作り、d(t) と比較する。
- 順方向 +100年: B の残差と実験5 (A) の同区間値との比較、
  および d_fwd(t)。
- ベースラインの再開点 (種 12,893.66d、再開 39,970.37d)
  前後の月次平均の連続性。

出力: exp6_results.json
"""
import json
import sys
from pathlib import Path

import numpy as np

DIAG = Path(__file__).resolve().parent

# 逆方向: オフセット (J2000 からの日数、正) で年代を分ける
# 1900s: offset <= 36524 (JD >= 2415021.0)、1800s: それ以遠
BWD_1900_MAX = 36524.0


def load_series(name):
    z = np.load(DIAG / name)
    return z["offsets"], z["dlon"]


def seg_stats(offsets, dlon, lo, hi):
    sel = (offsets > lo) & (offsets <= hi)
    if sel.sum() == 0:
        return None
    v = dlon[sel]
    a = np.abs(v)
    return {"n": int(sel.sum()), "max_abs": float(a.max()),
            "mean_signed": float(v.mean()),
            "mean_abs": float(a.mean()),
            "rms": float(np.sqrt((v ** 2).mean())),
            "end_signed": float(v[-1])}


def monthly_means(offsets, values, bin_days=30.4375):
    bins = np.arange(0.0, offsets.max() + bin_days, bin_days)
    idx = np.digitize(offsets, bins)
    out_t, out_v = [], []
    for b in range(1, len(bins)):
        sel = idx == b
        if sel.sum() > 10:
            out_t.append(float(offsets[sel].mean()))
            out_v.append(float(values[sel].mean()))
    return np.array(out_t), np.array(out_v)


def continuity(offsets, dlon, points):
    """再開点前後の月次平均の接続ジャンプ (exp5 と同じ方法)。"""
    mt, mv = monthly_means(offsets, dlon)
    res = {}
    for p in points:
        before = mv[(mt > p - 130) & (mt < p - 15)]
        after = mv[(mt > p + 15) & (mt < p + 130)]
        tb = mt[(mt > p - 130) & (mt < p - 15)]
        ta = mt[(mt > p + 15) & (mt < p + 130)]
        if len(before) >= 2 and len(after) >= 2:
            cb = np.polyfit(tb, before, 1)
            ca = np.polyfit(ta, after, 1)
            jump = float(np.polyval(ca, p) - np.polyval(cb, p))
            res[f"{p:.2f}"] = {
                "monthly_mean_before": float(before[-1]),
                "monthly_mean_after": float(after[0]),
                "fit_jump_arcsec": jump}
    return res


def main():
    out = {}
    off_a, dl_a = load_series("exp6_series_A_bwd.npz")
    off_3, dl_3 = load_series("exp3_series_bwd.npz")
    assert len(off_a) == len(off_3)
    out["baseline_A_bwd"] = {
        "1900s": seg_stats(off_a, dl_a, 0.0, BWD_1900_MAX),
        "1800s": seg_stats(off_a, dl_a, BWD_1900_MAX, np.inf),
        "all": seg_stats(off_a, dl_a, -1.0, np.inf),
    }
    diff = dl_a - dl_3  # 締めた解 − 基準解 = 基準解ドリフトの符号反転
    out["drift_bwd_A_minus_exp3"] = {
        "1900s": seg_stats(off_a, diff, 0.0, BWD_1900_MAX),
        "1800s": seg_stats(off_a, diff, BWD_1900_MAX, np.inf),
        "all": seg_stats(off_a, diff, -1.0, np.inf),
    }
    z = np.load(DIAG / "exp6_series_A_bwd.npz")
    rp = [float(x) for x in z["resume_points"]] \
        if "resume_points" in z else []
    out["baseline_resume_continuity"] = continuity(off_a, dl_a, rp)
    out["baseline_resume_points"] = rp

    # --- B (周波数依存) 逆方向 ---
    b_path = DIAG / "exp6B_bwd_series.npz"
    if b_path.exists():
        off_b, dl_b = load_series("exp6B_bwd_series.npz")
        m = min(len(off_b), len(off_a))
        d = dl_b[:m] - dl_a[:m]
        out["model_B_bwd_residual"] = {
            "1900s": seg_stats(off_b, dl_b, 0.0, BWD_1900_MAX),
            "1800s": seg_stats(off_b, dl_b, BWD_1900_MAX, np.inf),
            "all": seg_stats(off_b, dl_b, -1.0, np.inf),
        }
        out["d_t_B_minus_A_bwd"] = {
            "1900s": seg_stats(off_a[:m], d, 0.0, BWD_1900_MAX),
            "1800s": seg_stats(off_a[:m], d, BWD_1900_MAX, np.inf),
            "all": seg_stats(off_a[:m], d, -1.0, np.inf),
        }
        # 1800年代の残差を縮める符号か: A の残差と d の相関・
        # 月次平均での符号一致率 (遠方 1/3 区間)
        sel = off_a[:m] > BWD_1900_MAX
        mt, mv_a = monthly_means(off_a[:m][sel], dl_a[:m][sel])
        _mt2, mv_d = monthly_means(off_a[:m][sel], d[sel])
        out["d_t_1800s_monthly"] = {
            "n_months": int(len(mv_a)),
            "corr_A_d": float(np.corrcoef(mv_a, mv_d)[0, 1]),
            "frac_months_opposite_sign": float(
                np.mean(np.sign(mv_a) != np.sign(mv_d))),
            "mean_A": float(mv_a.mean()),
            "mean_d": float(mv_d.mean()),
            "last_month_A": float(mv_a[-1]),
            "last_month_d": float(mv_d[-1]),
        }

    # --- 刻み感度対照 ---
    c_path = DIAG / "exp6B_bwd_ctrl_series.npz"
    if c_path.exists() and b_path.exists():
        off_c, dl_c = load_series("exp6B_bwd_ctrl_series.npz")
        m = min(len(off_c), len(off_a), len(off_b))
        d_ctrl = dl_c[:m] - dl_a[:m]
        d_main = dl_b[:m] - dl_a[:m]
        dd = d_ctrl - d_main
        out["step_control"] = {
            "d_ctrl_minus_d_main": {
                "1900s": seg_stats(off_a[:m], dd, 0.0, BWD_1900_MAX),
                "1800s": seg_stats(off_a[:m], dd, BWD_1900_MAX,
                                   np.inf),
                "all": seg_stats(off_a[:m], dd, -1.0, np.inf)},
            "B_ctrl_residual": {
                "1800s": seg_stats(off_c, dl_c, BWD_1900_MAX,
                                   np.inf),
                "all": seg_stats(off_c, dl_c, -1.0, np.inf)},
        }

    # --- 順方向 +100年 ---
    f_path = DIAG / "exp6B_fwd_series.npz"
    if f_path.exists():
        off_f, dl_f = load_series("exp6B_fwd_series.npz")
        off_5, dl_5 = load_series("exp5_series_A_fwd.npz")
        m = min(len(off_f), len(off_5))
        sel = off_f[:m] <= 36525.0
        d_fwd = dl_f[:m] - dl_5[:m]
        out["forward_100y"] = {
            "B_residual": seg_stats(off_f, dl_f, -1.0, 36525.0),
            "A_residual_exp5_same_window":
                seg_stats(off_5, dl_5, -1.0, 36525.0),
            "d_fwd_B_minus_A": seg_stats(off_f[:m], d_fwd, -1.0,
                                         36525.0),
        }

    (DIAG / "exp6_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
