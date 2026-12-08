"""M3 ロングラン: 600 年 (順 400 年 + 逆 200 年) の Δλ 評価。

使い方: moon_m3_runs.py <tag>[,<tag>...]
  base: 地球 4 / 月 4 (現行構成、M3 JIT での再現確認を兼ねる)
  E5  : 地球 5 / 月 4
  E6  : 地球 6 / 月 4
  M5  : 地球 4 / 月 5
  M6  : 地球 4 / 月 6
系列は moon_m3_series_<tag>_<dir>.npz、統計は moon_m3_run_<tag>.json。
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from moon_m3_run_lib import run_m3_series  # noqa: E402
from moon_run_lib import series_stats  # noqa: E402

CONFIGS = {
    "base": (4, 4),
    "E5": (5, 4),
    "E6": (6, 4),
    "M5": (4, 5),
    "M6": (4, 6),
}


def run_tag(tag):
    ed, md = CONFIGS[tag]
    out = {"tag": tag, "earth_degree": ed, "moon_degree": md, "runs": {}}
    all_dlon, all_jd, all_dpos = [], [], []
    for sign, span, name in ((+1, 146100.0, "fwd"), (-1, 73050.0, "bwd")):
        r = run_m3_series(earth_degree=ed, moon_degree=md, sign=sign,
                          span_days=span, grid=0.25)
        st = series_stats(r["jd"], r["dlon"], r["dpos_km"])
        np.savez_compressed(
            HERE / f"moon_m3_series_{tag}_{name}.npz",
            jd=r["jd"], dlon_arcsec=r["dlon"], dlat_arcsec=r["dlat"],
            dpos_km=r["dpos_km"], jd_daily=r["jd_daily"],
            rel_pos=r["rel_pos"], rel_vel=r["rel_vel"])
        out["runs"][name] = {**st, "steps": r["steps"],
                             "seconds": round(r["seconds"], 1)}
        all_dlon.append(r["dlon"])
        all_jd.append(r["jd"])
        all_dpos.append(r["dpos_km"])
        print(tag, name, json.dumps(st), "steps", r["steps"], flush=True)
    out["combined"] = series_stats(np.concatenate(all_jd),
                                   np.concatenate(all_dlon),
                                   np.concatenate(all_dpos))
    (HERE / f"moon_m3_run_{tag}.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(tag, "combined", json.dumps(out["combined"]), flush=True)


def main():
    for tag in sys.argv[1].split(","):
        run_tag(tag)


if __name__ == "__main__":
    main()
