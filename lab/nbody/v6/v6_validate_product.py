"""Ver1 データセット (planets_v6.zip) の公開 API 経由の製品検証。

公開データ経路 (NBodyEphemerisProvider の state_ssb、純 Python
Clenshaw 評価) で DE440 と直接比較する。比較条件は v5 系と同一
(幾何学位置・SSB/ICRF・ε_A(J2000)=84381.406″・TDB・地心黄経差)。

集計は calendar-regions/1 (lab/nbody/fit/calendar_regions.py):
正式期間 [1800-01-01 00:00 TDB, 2400-01-01 00:00 TDB) のみを
対象とし、世紀境界は暦日から生成する。符号つき系列で集計し、
最大・RMS・世紀別 (月の世紀別を含む) を出す。

- 惑星: 日次格子 219,153 時刻 (各日 12:00 TDB)。期間外の末端
  7.5 日分は region_stats が除外し、件数を記録する。
- 月: 日次に加え 6 時間格子 876,609 時刻でも測る (見出しはこちら)。
- 地球: SSB 位置差 (km) の最大・RMS (期間内)。
- 地球‐火星距離 (km) も期間内で集計する。

検証後、製品レベルの値を ZIP の meta.json に埋め込む
(validation_max_abs_dlon_arcsec を製品値へ差し替え、
validation_source と validation_product を記録する。
v0.45.1 と同じ作法)。

使い方: python v6_validate_product.py [--no-embed]
出力: validation_product_v6.json
"""
import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
OUT = HERE
for p in (str(LAB), str(LAB / "final"), str(LAB / "fit"),
          str(ROOT / "src")):
    sys.path.insert(0, p)

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
import calendar_regions as cr  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.datafile import (  # noqa: E402
    EphemerisData, write_data_file)
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)
from meijutsu_engine.astronomy.ephemeris.model import AU_KM  # noqa: E402

PRODUCT_KEYS = ["sun", "mercury", "venus", "earth", "moon",
                "mars_barycenter", "jupiter_barycenter",
                "saturn_barycenter", "uranus_barycenter",
                "neptune_barycenter", "pluto_barycenter"]
API_NAME = final_run.API_NAME
ZIP_PATH = OUT / "planets_v6.zip"


def evaluate(data, key, jd):
    pos = np.empty((len(jd), 3))
    for i, t in enumerate(jd):
        pos[i] = data.state_ssb(key, float(t))[0]
    return pos


def signed_dlon_arcsec(prod_rel, ref_rel):
    lon_p, _ = mc.ecliptic_lonlat(prod_rel)
    lon_r, _ = mc.ecliptic_lonlat(ref_rel)
    return mc.wrap_deg(lon_p - lon_r) * 3600.0


def main():
    embed = "--no-embed" not in sys.argv
    t0 = time.time()
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    provider = NBodyEphemerisProvider(data_path=ZIP_PATH)
    data = provider._load()
    assert data is not None, "planets_v6.zip が読み込めない"
    meta = data.meta
    result = {
        "model_id": meta["model_id"],
        "file": ZIP_PATH.name,
        "comparison": ("product Chebyshev coefficients via public "
                       "provider state_ssb vs DE440, geometric, "
                       "SSB/ICRF, geocentric ecliptic longitude, "
                       "IAU 2006 obliquity 84381.406 arcsec, TDB; "
                       "signed series aggregated with "
                       + cr.AGGREGATION_VERSION),
        "aggregation_version": cr.AGGREGATION_VERSION,
        "period_jd_tdb": [cr.PERIOD_START_JD, cr.PERIOD_END_JD],
        "bodies": {},
    }

    start, end = 2378497.0, 2597649.0
    jd = np.arange(start, end + 0.5, 1.0)
    assert len(jd) == 219153, len(jd)
    earth_ref = mc.de440_ssb(eph, "earth", jd)
    refs = {key: mc.de440_ssb(eph, key, jd) for key in PRODUCT_KEYS}
    prod = {}
    for key in PRODUCT_KEYS:
        prod[key] = evaluate(data, key, jd)
        print(f"[v6] evaluated {key} daily", flush=True)
    earth_prod = prod["earth"]

    # 地球 SSB 位置差 (km)
    dpos = np.linalg.norm(earth_prod - earth_ref, axis=1) * AU_KM
    keep = cr.in_period(jd)
    result["earth_ssb_km"] = {
        "max": float(dpos[keep].max()),
        "rms": float(np.sqrt((dpos[keep] ** 2).mean())),
        "epochs_in_period": int(keep.sum()),
        "n_outside_period": int((~keep).sum()),
    }
    # 地球‐火星距離 (km)
    em_ref = np.linalg.norm(refs["mars_barycenter"] - earth_ref,
                            axis=1) * AU_KM
    em_prod = np.linalg.norm(prod["mars_barycenter"] - earth_prod,
                             axis=1) * AU_KM
    dd = np.abs(em_prod - em_ref)
    result["earth_mars_distance_km"] = {
        "max_abs_km": float(dd[keep].max()),
        "rms_km": float(np.sqrt((dd[keep] ** 2).mean())),
        "epochs_in_period": int(keep.sum()),
    }

    moon_daily = None
    for key in PRODUCT_KEYS:
        if key == "earth":
            continue
        api = API_NAME.get(key, key)
        s = signed_dlon_arcsec(prod[key] - earth_prod,
                               refs[key] - earth_ref)
        st = cr.region_stats(jd, s)
        result["bodies"][api] = st
        if key == "moon":
            moon_daily = st
        print(f"[v6] {api:8s} daily max = {st['all']['max_abs']:.4f} "
              f"arcsec rms = {st['all']['rms']:.4f}", flush=True)

    # 月 6 時間格子
    jd6 = np.arange(start, end + 0.125, 0.25)
    assert len(jd6) == 876609, len(jd6)
    earth_ref6 = mc.de440_ssb(eph, "earth", jd6)
    moon_ref6 = mc.de440_ssb(eph, "moon", jd6)
    moon_pr6 = evaluate(data, "moon", jd6)
    earth_pr6 = evaluate(data, "earth", jd6)
    print("[v6] evaluated moon/earth 6h", flush=True)
    s6 = signed_dlon_arcsec(moon_pr6 - earth_pr6, moon_ref6 - earth_ref6)
    st6 = cr.region_stats(jd6, s6)
    result["moon_6h"] = st6
    result["moon_daily"] = moon_daily
    print(f"[v6] moon 6h max = {st6['all']['max_abs']:.4f} arcsec "
          f"rms = {st6['all']['rms']:.4f}", flush=True)
    for lab, blk in st6["centuries"].items():
        print(f"       {lab}: max {blk['max_abs']:.4f} "
              f"rms {blk['rms']:.4f}", flush=True)

    result["seconds"] = round(time.time() - t0, 1)
    (OUT / "validation_product_v6.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(f"wrote validation_product_v6.json in {result['seconds']} s",
          flush=True)

    if embed:
        dlon = {api: blk["all"]["max_abs"]
                for api, blk in result["bodies"].items()}
        dlon["moon"] = st6["all"]["max_abs"]
        meta = dict(meta)
        meta["validation_max_abs_dlon_arcsec"] = dlon
        meta["validation_source"] = (
            "product-level: public API (NBodyEphemerisProvider."
            "state_ssb) vs DE440, signed series, aggregation "
            + cr.AGGREGATION_VERSION
            + ", period [1800-01-01, 2400-01-01) TDB; planets "
              "daily grid, moon 6-hour grid")
        meta["validation_product"] = {
            "max_abs_dlon_arcsec": dlon,
            "rms_dlon_arcsec": {
                api: blk["all"]["rms"]
                for api, blk in result["bodies"].items()
                if api != "moon"},
            "moon_6h": {
                "max_abs_dlon_arcsec": st6["all"]["max_abs"],
                "rms_dlon_arcsec": st6["all"]["rms"],
                "max_by_century_arcsec": {
                    lab: blk["max_abs"]
                    for lab, blk in st6["centuries"].items()},
                "rms_by_century_arcsec": {
                    lab: blk["rms"]
                    for lab, blk in st6["centuries"].items()},
            },
            "earth_mars_distance_km": result["earth_mars_distance_km"],
            "earth_ssb_km": result["earth_ssb_km"],
        }
        series = {}
        for key in meta["bodies"]:
            bs = data.bodies[key]
            coeffs = np.array(bs.coeffs, dtype=float)
            series[key] = (np.array(bs.starts, dtype=float), coeffs)
        write_data_file(ZIP_PATH, meta, series)
        with zipfile.ZipFile(ZIP_PATH, "a", zipfile.ZIP_DEFLATED) as z:
            for name in ("LICENSE-DATA.txt", "SOURCES.md"):
                z.write(OUT / name, arcname=name)
        size = ZIP_PATH.stat().st_size
        sha = hashlib.sha256(ZIP_PATH.read_bytes()).hexdigest()
        gen_path = OUT / "generation_v6.json"
        gen = json.loads(gen_path.read_text())
        gen["file_size_bytes"] = size
        gen["sha256"] = sha
        gen["meta"] = meta
        gen["product_validation_embedded"] = True
        gen_path.write_text(json.dumps(gen, ensure_ascii=False, indent=1))
        print(f"embedded product validation into meta.json; "
              f"zip now {size / 1e6:.1f} MB sha256={sha}", flush=True)


if __name__ == "__main__":
    main()
