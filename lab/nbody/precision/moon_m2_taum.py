"""M2: 月の潮汐遅れ τ_M≠0 の試験。

公表値・公表規約:
  - LLR (Williams et al., LPSC 2016): 月次周期で k2/Q = (6.4±0.6)e-4、
    Q = 38±4 (GRAIL 解では Q = 41±4)。定時間遅れへの換算は
    tanδ ≒ στ = 1/Q、σ は近点月の角周波数 → τ_M ≈ 9.97e3 s。
  - 公表分解 (tides.json / Williams 2001 ほか): 月潮汐の ṅ 寄与は
    全体 (-25.82 "/cy^2) の約 1%、ė 寄与は約 -0.4e-11/yr。
  - τ_M の単独公表定数は存在しない (JPL 解の内部パラメータ)。

手順:
  probes (100 年順方向、条件A・JIT・相対座標):
    P0: τ_E=641.6, τ_M=0        … 現行モデルの ṅ/ȧ/ė 実測
    PM: τ_E=641.6, τ_M=τ_Q      … 月潮汐の寄与 Δṅ_M 等を分離
    PE: τ_E=741.6, τ_M=0        … dṅ/dτ_E の局所勾配
    → τ_E* = 641.6 - Δṅ_M/slope を解き、アンカー維持対照を作る
    PC: τ_E=τ_E*, τ_M=τ_Q       … 合計 ṅ が -25.82 に戻ることを確認
  long (600 年 = 順 400 + 逆 200、6 時間格子):
    B: τ_E=641.6, τ_M=τ_Q (τ_E 固定)
    C: τ_E=τ_E*,  τ_M=τ_Q (アンカー維持)
    基準 A は v4 製品系列 (moon_spectrum で集計済み) を使う。

使い方: python moon_m2_taum.py [probes|long|all]
出力: moon_m2_results.json, moon_m2_series_{B,C}_{fwd,bwd}.npz,
      moon_m2_probes.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from moon_run_lib import (orbital_diagnostics, run_moon_series,  # noqa: E402
                          series_stats)

TAU_E0 = 641.6
NDOT_ANCHOR = -25.82
# Q=38 (LLR, 月次) を近点月の角周波数で定時間遅れへ換算
SIGMA_ANOM = 2.0 * np.pi / (27.554549878 * 86400.0)   # rad/s
TAU_M_Q38 = 1.0 / (SIGMA_ANOM * 38.0)                 # ≒ 9971 s
TAU_M_Q41 = 1.0 / (SIGMA_ANOM * 41.0)
PROBE_SPAN = 36525.0       # 100 年
FWD_SPAN = 146104.0        # J2000 -> 2400-01-08
BWD_SPAN = 73048.0         # J2000 -> 1800-01-01


def probe(tag, tau_e, tau_m):
    r = run_moon_series(tau_e=tau_e, tau_m=tau_m, sign=+1,
                        span_days=PROBE_SPAN, grid=1.0)
    diag = orbital_diagnostics(r["jd_daily"], r["rel_pos"],
                                r["rel_vel"], r["gm"])
    st = series_stats(r["jd"], r["dlon"], r["dpos_km"])
    out = {"tag": tag, "tau_e": tau_e, "tau_m": tau_m,
           "ndot": diag["ndot_arcsec_per_cy2"],
           "adot_mm_per_yr": diag["adot_mm_per_yr"],
           "edot_per_yr": diag["edot_per_yr"],
           "a_mean_AU": diag["a_mean_AU"], "e_mean": diag["e_mean"],
           "dlon_100y": st, "steps": r["steps"],
           "seconds": round(r["seconds"], 1)}
    print(json.dumps(out, ensure_ascii=False), flush=True)
    return out


def run_probes():
    res = {"tau_m_from_Q": {"Q38_anomalistic": float(TAU_M_Q38),
                            "Q41_anomalistic": float(TAU_M_Q41),
                            "sigma_rad_s": float(SIGMA_ANOM)}}
    p0 = probe("P0_base", TAU_E0, 0.0)
    pm = probe("PM_taum_fixed_taue", TAU_E0, float(TAU_M_Q38))
    pe = probe("PE_taue_plus100", TAU_E0 + 100.0, 0.0)
    res["P0"] = p0
    res["PM"] = pm
    res["PE"] = pe
    d_ndot_m = pm["ndot"] - p0["ndot"]
    slope_e = (pe["ndot"] - p0["ndot"]) / 100.0     # "/cy^2 per second
    tau_e_star = TAU_E0 - d_ndot_m / slope_e
    res["responses"] = {
        "d_ndot_moon_tide": d_ndot_m,
        "d_adot_moon_tide_mm_yr": pm["adot_mm_per_yr"]
        - p0["adot_mm_per_yr"],
        "d_edot_moon_tide_per_yr": pm["edot_per_yr"] - p0["edot_per_yr"],
        "dndot_dtaue_per_s": slope_e,
        "tau_e_star": float(tau_e_star),
        "moon_share_of_anchor_pct": float(
            100.0 * d_ndot_m / NDOT_ANCHOR),
    }
    pc = probe("PC_anchor_control", float(tau_e_star), float(TAU_M_Q38))
    res["PC"] = pc
    res["PC_ndot_vs_anchor"] = pc["ndot"] - NDOT_ANCHOR
    (HERE / "moon_m2_probes.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1))
    return res


def run_long(tag, tau_e, tau_m):
    out = {"tag": tag, "tau_e": tau_e, "tau_m": tau_m}
    for sign, span, name in ((+1, FWD_SPAN, "fwd"), (-1, BWD_SPAN, "bwd")):
        r = run_moon_series(tau_e=tau_e, tau_m=tau_m, sign=sign,
                            span_days=span, grid=0.25, progress=True)
        out[name] = {**series_stats(r["jd"], r["dlon"], r["dpos_km"]),
                     "steps": r["steps"],
                     "seconds": round(r["seconds"], 1)}
        np.savez(HERE / f"moon_m2_series_{tag}_{name}.npz",
                 jd=r["jd"], dlon=r["dlon"], dpos_km=r["dpos_km"])
        print(tag, name, out[name], flush=True)
    # 合算統計
    zf = np.load(HERE / f"moon_m2_series_{tag}_fwd.npz")
    zb = np.load(HERE / f"moon_m2_series_{tag}_bwd.npz")
    dl = np.concatenate([zb["dlon"], zf["dlon"]])
    dp = np.concatenate([zb["dpos_km"], zf["dpos_km"]])
    out["combined"] = {
        "max_abs_arcsec": float(np.abs(dl).max()),
        "mean_abs_arcsec": float(np.abs(dl).mean()),
        "rms_arcsec": float(np.sqrt((dl ** 2).mean())),
        "max_dpos_km": float(dp.max())}
    return out


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    results = {}
    probes = None
    if mode in ("probes", "all"):
        probes = run_probes()
        results["probes"] = probes
    if mode in ("long", "all"):
        if probes is None:
            probes = json.loads(
                (HERE / "moon_m2_probes.json").read_text())
        tau_e_star = probes["responses"]["tau_e_star"]
        results["B_fixed_taue"] = run_long("B", TAU_E0, float(TAU_M_Q38))
        results["C_anchor_control"] = run_long(
            "C", float(tau_e_star), float(TAU_M_Q38))
    (HERE / "moon_m2_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    print("M2 done", flush=True)


if __name__ == "__main__":
    main()
