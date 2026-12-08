"""M3 解析: 各構成の絶対統計と、ベースラインとの同一時刻符号付き差。

- 地心黄経差 Δλ (対 DE440、6 時間格子): 構成ごとの max/RMS/mean と、
  ベースラインとの差 ΔΔλ の max/RMS。
- 相対軌道差: dpos_km (対 DE440 の (月-地球) ベクトル差の大きさ) の
  統計に加え、日次相対状態どうしの差 |rel_config - rel_base| (km)。
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "src"))
from moon_run_lib import series_stats  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import AU_KM  # noqa: E402

TAGS = ["base", "E5", "E6", "M5", "M6"]


def load_series(tag):
    out = {}
    for name in ("fwd", "bwd"):
        z = np.load(HERE / f"moon_m3_series_{tag}_{name}.npz")
        out[name] = {k: z[k] for k in z.files}
    return out


def main():
    data = {t: load_series(t) for t in TAGS}
    base = data["base"]
    results = {}
    for tag in TAGS:
        d = data[tag]
        jd = np.concatenate([d["fwd"]["jd"], d["bwd"]["jd"]])
        dlon = np.concatenate([d["fwd"]["dlon_arcsec"],
                                d["bwd"]["dlon_arcsec"]])
        dpos = np.concatenate([d["fwd"]["dpos_km"], d["bwd"]["dpos_km"]])
        entry = {"abs": series_stats(jd, dlon, dpos)}
        if tag != "base":
            dd = []
            rel_diff = []
            for name in ("fwd", "bwd"):
                assert np.array_equal(d[name]["jd"], base[name]["jd"])
                dd.append(d[name]["dlon_arcsec"]
                          - base[name]["dlon_arcsec"])
                assert np.array_equal(d[name]["jd_daily"],
                                      base[name]["jd_daily"])
                rel = d[name]["rel_pos"] - base[name]["rel_pos"]
                rel_diff.append(np.linalg.norm(rel, axis=1) * AU_KM)
            dd = np.concatenate(dd)
            rel_diff = np.concatenate(rel_diff)
            b = results["base"]["abs"]
            entry["vs_base"] = {
                "dlon_diff_max_abs_arcsec": float(np.abs(dd).max()),
                "dlon_diff_rms_arcsec": float(np.sqrt((dd ** 2).mean())),
                "dlon_diff_signed_mean_arcsec": float(dd.mean()),
                "max_change_arcsec": entry["abs"]["max_abs_arcsec"]
                - b["max_abs_arcsec"],
                "rms_change_arcsec": entry["abs"]["rms_arcsec"]
                - b["rms_arcsec"],
                "rel_orbit_diff_max_km": float(rel_diff.max()),
                "rel_orbit_diff_rms_km": float(
                    np.sqrt((rel_diff ** 2).mean())),
                "dpos_max_change_km": entry["abs"]["max_dpos_km"]
                - b["max_dpos_km"],
                "dpos_rms_change_km": entry["abs"]["rms_dpos_km"]
                - b["rms_dpos_km"],
            }
        results[tag] = entry
    (HERE / "moon_m3_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
