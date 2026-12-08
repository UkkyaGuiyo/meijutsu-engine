"""M2 ロングラン: 600 年 (順 400 年 + 逆 200 年) の Δλ 評価。

使い方: moon_m2_longruns.py <tag> <tau_e> <tau_m>
  A0: 641.6  0        (現行 v4 構成の積分ベースライン)
  B : 641.6  9971.11  (τ_M 追加、τ_E 固定)
  C : 653.5407 9971.11 (τ_M 追加 + アンカー維持対照)

系列は moon_m2_series_<tag>_<dir>.npz に保存し、統計は
moon_m2_longrun_<tag>.json に書く。
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from moon_run_lib import run_moon_series, series_stats  # noqa: E402


def main():
    tag, tau_e, tau_m = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    out = {"tag": tag, "tau_e": tau_e, "tau_m": tau_m, "runs": {}}
    all_dlon, all_jd, all_dpos = [], [], []
    for sign, span, name in ((+1, 146100.0, "fwd"), (-1, 73050.0, "bwd")):
        r = run_moon_series(tau_e=tau_e, tau_m=tau_m, sign=sign,
                            span_days=span, grid=0.25)
        st = series_stats(r["jd"], r["dlon"], r["dpos_km"])
        np.savez_compressed(
            HERE / f"moon_m2_series_{tag}_{name}.npz",
            jd=r["jd"], dlon_arcsec=r["dlon"], dpos_km=r["dpos_km"])
        out["runs"][name] = {**st, "steps": r["steps"],
                             "seconds": round(r["seconds"], 1)}
        all_dlon.append(r["dlon"])
        all_jd.append(r["jd"])
        all_dpos.append(r["dpos_km"])
        print(tag, name, json.dumps(st), flush=True)
    dlon = np.concatenate(all_dlon)
    jd = np.concatenate(all_jd)
    out["combined"] = series_stats(jd, dlon, np.concatenate(all_dpos))
    (HERE / f"moon_m2_longrun_{tag}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(tag, "combined", json.dumps(out["combined"]), flush=True)


if __name__ == "__main__":
    main()
