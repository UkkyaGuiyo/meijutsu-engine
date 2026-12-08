"""製品係数 (planets_v4.zip) の公開経路での DE440 直接比較検証。

出荷する製品は Chebyshev 係数データであるため、製品係数を直接
評価して DE440 と比較し直す (v3 の validate_product_v3.py と
同方式に、月の検証を追加したもの)。

- 製品側の評価は src の公開データ読み込み経路 (datafile の純
  Python Clenshaw 評価) を使う。天体 SSB 位置は
  NBodyEphemerisProvider.state_ssb 経由 (公開 API と同一経路)。
- 比較条件は MODEL_SPEC.md §8 と同一: 幾何学位置・SSB/ICRF・
  同一 ε_A(J2000)・TDB・地心黄経差を主指標。
- 日次格子: 219,153 ユニーク時刻 = 日次格子 219,145 点
  (1800-01-01〜2399-12-31 の各日 12:00 TDB) + 2400-01-01〜
  2400-01-08 の 8 点 (収録範囲終端 JD 2597649.0 まで)。
  惑星は 1 秒角以下、月は 60 秒角以下を確認する。
- 月は追加で 6 時間間隔の格子 (876,609 時刻、ゲート測定と同一
  密度) でも評価し、60 秒角以下と年代別最大を確認する。
- 併せて、誤差予算 API の推定値 (積分 vs DE440 の実測最大 +
  補間誤差の実測最大の合算) が製品実測最大を覆うかを天体ごとに
  確認し、覆わない場合は超過量を実測どおり記録する。

使い方: .venv/bin/python lab/nbody/v4/validate_product_v4.py
出力: lab/nbody/v4/validation_product_v4.json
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
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)

DATA_DIR = (ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris"
            / "data")
DATA = DATA_DIR / "planets_v4.zip"
VALIDATION_JSON = DATA_DIR / "planets_v4.validation.json"
OUT_JSON = OUT / "validation_product_v4.json"

PRODUCT_KEYS = ["sun", "mercury", "venus", "earth", "moon",
                "mars_barycenter", "jupiter_barycenter",
                "saturn_barycenter", "uranus_barycenter",
                "neptune_barycenter", "pluto_barycenter"]
API_NAME = final_run.API_NAME
CENTURY_JD = final_run.CENTURY_JD
END_JD = final_run.END


def century_maxima(jd, d):
    bounds = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
    out = {}
    for name, cjd in bounds:
        nxt = min([v for _n, v in bounds if v > cjd] + [END_JD])
        sel = (jd >= cjd) & (jd < nxt)
        out[name] = float(d[sel].max()) if sel.any() else 0.0
    return out


def main():
    t0 = time.time()
    provider = NBodyEphemerisProvider(data_path=DATA)
    data = provider._load()
    assert data is not None, "planets_v4.zip が読み込めない"
    meta = data.meta
    assert meta["model_id"] == "nbody-cheb/4.0", meta["model_id"]
    assert "moon" in meta["bodies"], meta["bodies"]
    start = float(meta["range_start_jd_tdb"])
    end = float(meta["range_end_jd_tdb"])
    jd = np.arange(start, end + 0.5, 1.0)
    print(f"epochs: {len(jd)} ({start} .. {jd[-1]})", flush=True)
    jd_end_2399 = 2597641.0  # 2399-12-31 12:00 TDB
    n_daily_grid = int(((jd <= jd_end_2399)).sum())
    n_extra = int(len(jd) - n_daily_grid)
    print(f"grid breakdown: daily grid {n_daily_grid} + extra {n_extra}",
          flush=True)
    assert len(jd) == 219153 and n_daily_grid == 219145 and n_extra == 8

    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    earth_ref = mc.de440_ssb(eph, "earth", jd)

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
                       "sampling (planets and moon) plus 6-hourly "
                       "sampling (moon), full range"),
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
        limit = 60.0 if key == "moon" else 1.0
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
        ok = bool(pmax <= limit)
        all_ok = all_ok and ok
        result["bodies"][api] = {
            "product_max_abs_dlon_arcsec": pmax,
            "product_mean_arcsec": float(d.mean()),
            "product_rms_arcsec": float(np.sqrt((d ** 2).mean())),
            "product_max_abs_dlat_arcsec": float(dlat.max()),
            "product_max_by_century_arcsec": century_maxima(jd, d),
            "declared_integration_max_arcsec": integ,
            "declared_interpolation_max_arcsec": float(interp[api]),
            "declared_budget_total_arcsec": budget_total,
            "budget_covers_product_max": covered,
            "budget_excess_arcsec": excess,
            "gate_limit_arcsec": limit,
            "within_gate": ok,
        }
        print(f"{api:8s} product max {pmax:9.4f}\"  budget "
              f"{budget_total:9.4f}\"  covers={covered}  "
              f"<={limit:g}\"={ok}", flush=True)
    result["all_bodies_within_gate_daily"] = all_ok
    result["all_bodies_budget_covers_product_max_daily"] = all_covered

    # --- 月: 6 時間間隔の追加検証 (ゲート測定と同一密度) ---
    jd6 = np.arange(start, end + 0.125, 0.25)
    print(f"moon 6h epochs: {len(jd6)}", flush=True)
    earth_ref6 = mc.de440_ssb(eph, "earth", jd6)
    moon_ref6 = mc.de440_ssb(eph, "moon", jd6) - earth_ref6
    moon_pr6 = np.empty((len(jd6), 3))
    earth_pr6 = np.empty((len(jd6), 3))
    for i, t in enumerate(jd6):
        moon_pr6[i] = data.state_ssb("moon", float(t))[0]
        earth_pr6[i] = data.state_ssb("earth", float(t))[0]
        if i % 200000 == 0:
            print(f"  moon 6h evaluated {i}/{len(jd6)}", flush=True)
    moon_pr6 -= earth_pr6
    lon_ref, lat_ref = mc.ecliptic_lonlat(moon_ref6)
    lon_pr, lat_pr = mc.ecliptic_lonlat(moon_pr6)
    d6 = np.abs(mc.wrap_deg(lon_pr - lon_ref)) * 3600.0
    dlat6 = np.abs(lat_pr - lat_ref) * 3600.0
    pmax6 = float(d6.max())
    integ6 = float(declared["bodies"]["moon"]["max_abs_dlon_arcsec"])
    budget6 = integ6 + float(interp["moon"])
    result["moon_6h"] = {
        "epochs": int(len(jd6)),
        "product_max_abs_dlon_arcsec": pmax6,
        "product_mean_arcsec": float(d6.mean()),
        "product_rms_arcsec": float(np.sqrt((d6 ** 2).mean())),
        "product_max_abs_dlat_arcsec": float(dlat6.max()),
        "product_max_by_century_arcsec": century_maxima(jd6, d6),
        "declared_integration_max_arcsec": integ6,
        "declared_interpolation_max_arcsec": float(interp["moon"]),
        "declared_budget_total_arcsec": budget6,
        "budget_covers_product_max": bool(pmax6 <= budget6),
        "budget_excess_arcsec": float(pmax6 - budget6) if pmax6 > budget6
        else 0.0,
        "within_60_arcsec": bool(pmax6 <= 60.0),
    }
    print(f"moon 6h product max {pmax6:9.4f}\"  budget {budget6:9.4f}\"  "
          f"<=60\"={pmax6 <= 60.0}", flush=True)
    result["seconds"] = round(time.time() - t0, 1)
    OUT_JSON.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"wrote {OUT_JSON} in {result['seconds']} s; "
          f"daily all within gate: {all_ok}; "
          f"moon 6h within 60: {pmax6 <= 60.0}", flush=True)


if __name__ == "__main__":
    main()
