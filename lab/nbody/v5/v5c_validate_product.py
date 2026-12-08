"""変種 C 候補データセットの公開 API 経由検証。

validate_product_v5.py の C 専用版。候補 ZIP (planets_v5ast24c.zip)
と対照 (planets_v4.zip、planets_v5ast30.zip) を、公開データ経路
(NBodyEphemerisProvider の state_ssb、純 Python Clenshaw 評価) で
DE440 と直接比較する。比較条件は validate_product_v5.py と同一
(幾何学位置・SSB/ICRF・ε_A(J2000)=84381.406″・TDB・地心黄経差)。

- 惑星: 日次格子 219,153 時刻 (1800-01-01〜2400-01-08 の各日
  12:00 TDB)。天体別の最大・RMS・世紀別最大に加え、地球‐火星
  距離の最大・RMS (km) を全データセットで測る。
- 月: 6 時間格子 876,609 時刻でも測り直す (全データセット)。
- 出力: validation_product_v5c.json (v4 / A / C の対照表)。
  A/B の正本 validation_product_v5.json には触れない。

使い方: .venv-gen/bin/python lab/nbody/v5/v5c_validate_product.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
OUT = HERE
for p in (str(LAB), str(LAB / "final"), str(ROOT / "src")):
    sys.path.insert(0, p)

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)
from meijutsu_engine.astronomy.ephemeris.model import AU_KM  # noqa: E402

DATA_DIR = (ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris"
            / "data")
DATASETS = {
    "v4": DATA_DIR / "planets_v4.zip",
    "ast30": OUT / "planets_v5ast30.zip",
    "ast24c": OUT / "planets_v5ast24c.zip",
}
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


def evaluate(data, key, jd):
    pos = np.empty((len(jd), 3))
    for i, t in enumerate(jd):
        pos[i] = data.state_ssb(key, float(t))[0]
    return pos


def main():
    t0 = time.time()
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    result = {"comparison": ("product Chebyshev coefficients via public "
                             "provider state_ssb vs DE440, geometric, "
                             "SSB/ICRF, geocentric ecliptic longitude, "
                             "IAU 2006 obliquity 84381.406 arcsec, TDB"),
              "datasets": {}}

    start, end = 2378497.0, 2597649.0
    jd = np.arange(start, end + 0.5, 1.0)
    assert len(jd) == 219153, len(jd)
    earth_ref = mc.de440_ssb(eph, "earth", jd)
    refs = {key: mc.de440_ssb(eph, key, jd) for key in PRODUCT_KEYS}
    em_ref = np.linalg.norm(refs["mars_barycenter"] - earth_ref,
                            axis=1) * AU_KM

    jd6 = np.arange(start, end + 0.125, 0.25)
    assert len(jd6) == 876609, len(jd6)
    earth_ref6 = mc.de440_ssb(eph, "earth", jd6)
    moon_ref6 = mc.de440_ssb(eph, "moon", jd6) - earth_ref6

    for tag, path in DATASETS.items():
        tt = time.time()
        provider = NBodyEphemerisProvider(data_path=path)
        data = provider._load()
        assert data is not None, f"{path} が読み込めない"
        meta = data.meta
        entry = {"file": path.name, "model_id": meta["model_id"],
                 "bodies": {}}
        prod = {}
        for key in PRODUCT_KEYS:
            prod[key] = evaluate(data, key, jd)
            print(f"[{tag}] evaluated {key} daily", flush=True)
        earth_prod = prod["earth"]
        for key in PRODUCT_KEYS:
            if key == "earth":
                continue
            api = API_NAME.get(key, key)
            ref = refs[key] - earth_ref
            pr = prod[key] - earth_prod
            lon_ref, _ = mc.ecliptic_lonlat(ref)
            lon_pr, _ = mc.ecliptic_lonlat(pr)
            d = np.abs(mc.wrap_deg(lon_pr - lon_ref)) * 3600.0
            entry["bodies"][api] = {
                "product_max_abs_dlon_arcsec": float(d.max()),
                "product_rms_arcsec": float(np.sqrt((d ** 2).mean())),
                "product_max_by_century_arcsec": century_maxima(jd, d),
            }
        em_prod = np.linalg.norm(prod["mars_barycenter"] - earth_prod,
                                 axis=1) * AU_KM
        dd = np.abs(em_prod - em_ref)
        entry["earth_mars_distance_km"] = {
            "max_abs_km": float(dd.max()),
            "rms_km": float(np.sqrt((dd ** 2).mean())),
            "epochs": int(len(jd))}
        # 月 6 時間格子
        moon_pr6 = evaluate(data, "moon", jd6)
        earth_pr6 = evaluate(data, "earth", jd6)
        print(f"[{tag}] evaluated moon/earth 6h", flush=True)
        pr6 = moon_pr6 - earth_pr6
        lon_ref, _ = mc.ecliptic_lonlat(moon_ref6)
        lon_pr, _ = mc.ecliptic_lonlat(pr6)
        d6 = np.abs(mc.wrap_deg(lon_pr - lon_ref)) * 3600.0
        entry["moon_6h"] = {
            "epochs": int(len(jd6)),
            "product_max_abs_dlon_arcsec": float(d6.max()),
            "product_rms_arcsec": float(np.sqrt((d6 ** 2).mean())),
            "product_max_by_century_arcsec": century_maxima(jd6, d6),
        }
        entry["seconds"] = round(time.time() - tt, 1)
        result["datasets"][tag] = entry
        print(f"[{tag}] done in {entry['seconds']} s", flush=True)

    result["seconds"] = round(time.time() - t0, 1)
    (OUT / "validation_product_v5c.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(f"wrote validation_product_v5c.json in {result['seconds']} s",
          flush=True)


if __name__ == "__main__":
    main()
