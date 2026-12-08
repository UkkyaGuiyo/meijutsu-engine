"""製品係数 (planets_v3.zip) の公開経路での DE440 直接比較検証。

出荷する製品は Chebyshev 係数データであるため、製品係数を直接
評価して DE440 と比較し直す (v2 の validate_product.py と同方式)。

- 製品側の評価は src の公開データ読み込み経路 (datafile の純
  Python Clenshaw 評価) を使う。天体 SSB 位置は
  NBodyEphemerisProvider.state_ssb 経由 (公開 API と同一経路)。
- 比較条件は MODEL_SPEC.md §8 と同一: 幾何学位置・SSB/ICRF・
  同一 ε_A(J2000)・TDB・地心黄経差を主指標、1 日間隔・全域。
- 検証格子は 219,153 ユニーク時刻 = 日次格子 219,145 点
  (1800-01-01〜2399-12-31 の各日 12:00 TDB) + 2400-01-01〜
  2400-01-08 の 8 点 (収録範囲終端 JD 2597649.0 まで)。
- 併せて、誤差予算 API の推定値 (積分 vs DE440 の実測最大 +
  補間誤差の実測最大の合算) が製品実測最大を覆うかを天体ごとに
  確認し、覆わない場合は超過量を実測どおり記録する。

使い方: .venv/bin/python lab/nbody/v3/validate_product_v3.py
出力: lab/nbody/v3/validation_product_v3.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)

DATA_DIR = (ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris"
            / "data")
DATA = DATA_DIR / "planets_v3.zip"
VALIDATION_JSON = DATA_DIR / "planets_v3.validation.json"
OUT_JSON = OUT / "validation_product_v3.json"

PRODUCT_KEYS = ["sun", "mercury", "venus", "earth", "mars_barycenter",
                "jupiter_barycenter", "saturn_barycenter",
                "uranus_barycenter", "neptune_barycenter",
                "pluto_barycenter"]
API_NAME = {"mars_barycenter": "mars", "jupiter_barycenter": "jupiter",
            "saturn_barycenter": "saturn", "uranus_barycenter": "uranus",
            "neptune_barycenter": "neptune", "pluto_barycenter": "pluto"}


def main():
    t0 = time.time()
    provider = NBodyEphemerisProvider(data_path=DATA)
    data = provider._load()
    assert data is not None, "planets_v3.zip が読み込めない"
    meta = data.meta
    assert meta["model_id"] == "nbody-cheb/3.0", meta["model_id"]
    start = float(meta["range_start_jd_tdb"])
    end = float(meta["range_end_jd_tdb"])
    jd = np.arange(start, end + 0.5, 1.0)
    print(f"epochs: {len(jd)} ({start} .. {jd[-1]})", flush=True)
    # 格子の内訳確認: 1800-01-01〜2399-12-31 が 219,145 点、
    # 残り 8 点が 2400-01-01〜2400-01-08。
    jd_end_2399 = 2597641.0  # 2399-12-31 12:00 TDB
    n_daily_grid = int(((jd <= jd_end_2399)).sum())
    n_extra = int(len(jd) - n_daily_grid)
    print(f"grid breakdown: daily grid {n_daily_grid} + extra {n_extra}",
          flush=True)

    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    earth_ref = mc.de440_ssb(eph, "earth", jd)

    # 公開経路 (datafile の純 Python 評価) で全天体の SSB 位置を得る
    prod = {}
    for key in PRODUCT_KEYS:
        pos = np.empty((len(jd), 3))
        for i, t in enumerate(jd):
            p, _v = data.state_ssb(key, float(t))
            pos[i] = p
        prod[key] = pos
        print(f"  evaluated {key}", flush=True)
    earth_prod = prod["earth"]

    declared = json.loads(VALIDATION_JSON.read_text(encoding="utf-8"))
    interp = meta["interpolation_max_arcsec"]

    result = {
        "data_file": DATA.name,
        "model_id": meta["model_id"],
        "comparison": ("product Chebyshev coefficients evaluated through "
                       "the public data path (provider state_ssb, pure "
                       "Python Clenshaw) vs DE440, geometric positions, "
                       "SSB/ICRF, geocentric ecliptic longitude with IAU "
                       "2006 obliquity 84381.406 arcsec, TDB, daily "
                       "sampling, full range"),
        "epochs": int(len(jd)),
        "grid_breakdown": {
            "daily_grid_1800-01-01_to_2399-12-31_1200tdb": n_daily_grid,
            "extra_2400-01-01_to_2400-01-08_1200tdb": n_extra,
            "total_unique_epochs": int(len(jd)),
        },
        "bodies": {},
    }
    all_ok = True
    all_covered = True
    for key in PRODUCT_KEYS:
        if key == "earth":
            continue
        api = API_NAME.get(key, key)
        ref = mc.de440_ssb(eph, key, jd) - earth_ref
        pr = prod[key] - earth_prod
        lon_ref, lat_ref = mc.ecliptic_lonlat(ref)
        lon_pr, lat_pr = mc.ecliptic_lonlat(pr)
        d = np.abs(mc.wrap_deg(lon_pr - lon_ref)) * 3600.0
        dlat = np.abs(lat_pr - lat_ref) * 3600.0
        pmax = float(d.max())
        integ = float(declared["bodies"][api]["max_abs_dlon_arcsec"])
        budget_total = integ + float(interp[api])
        covered = bool(pmax <= budget_total)
        excess = float(pmax - budget_total) if not covered else 0.0
        all_covered = all_covered and covered
        ok = bool(pmax <= 1.0)
        all_ok = all_ok and ok
        result["bodies"][api] = {
            "product_max_abs_dlon_arcsec": pmax,
            "product_mean_arcsec": float(d.mean()),
            "product_rms_arcsec": float(np.sqrt((d ** 2).mean())),
            "product_max_abs_dlat_arcsec": float(dlat.max()),
            "declared_integration_max_arcsec": integ,
            "declared_interpolation_max_arcsec": float(interp[api]),
            "declared_budget_total_arcsec": budget_total,
            "budget_covers_product_max": covered,
            "budget_excess_arcsec": excess,
            "within_1_arcsec": ok,
        }
        print(f"{api:8s} product max {pmax:9.4f}\"  budget "
              f"{budget_total:9.4f}\"  covers={covered}  <=1\"={ok}",
              flush=True)
    result["all_bodies_within_1_arcsec"] = all_ok
    result["all_bodies_budget_covers_product_max"] = all_covered
    result["seconds"] = round(time.time() - t0, 1)
    OUT_JSON.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"wrote {OUT_JSON} in {result['seconds']} s; "
          f"all <=1 arcsec: {all_ok}; all covered: {all_covered}",
          flush=True)


if __name__ == "__main__":
    main()
