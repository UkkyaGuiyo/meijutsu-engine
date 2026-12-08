"""INPOP21a との三者比較 (フェーズ4 手順4)。

共通期間 (1800〜2399) で、自前暦 (候補データセット)・DE440・
INPOP21a の3暦の地心黄経を pairwise に比較する。DE440 との差が
「自前暦の誤差」なのか「暦同士の差」の規模なのかを切り分ける
ための測定 (彼女の設計: 暦同士の差は真値誤差そのものではない)。

- INPOP: inpop21a_TDB_m1000_p1000_spice.bsp (IMCCE、TDB、
  JD 2076601〜2826489 = 西暦 1000〜3000 年を収録) を jplephem で
  読む。惑星は系重心セグメント (SSB→1..9)、太陽は SSB→10、
  地球は SSB→399、月は 399→301 を地球に加える。
- 格子: 惑星は 5 日間隔 (43,831 時刻)、月は日次 (219,153 時刻)。
- 指標: 地心黄経差 (秒角) の最大・RMS を3ペア × 天体で表にする。
- 比較規約は他検証と同一 (幾何学位置、ε_A(J2000)、TDB)。

使い方: .venv/bin/python inpop_compare.py <候補ZIP>
出力: inpop_compare.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from jplephem.spk import SPK

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
for p in (str(LAB), str(LAB / "final"), str(ROOT / "src")):
    sys.path.insert(0, p)

import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)

START, END = 2378497.0, 2597649.0
KEYS = ["sun", "mercury", "venus", "mars_barycenter",
        "jupiter_barycenter", "saturn_barycenter", "uranus_barycenter",
        "neptune_barycenter", "pluto_barycenter"]
SEG = {"sun": (0, 10), "mercury": (0, 1), "venus": (0, 2),
       "mars_barycenter": (0, 4), "jupiter_barycenter": (0, 5),
       "saturn_barycenter": (0, 6), "uranus_barycenter": (0, 7),
       "neptune_barycenter": (0, 8), "pluto_barycenter": (0, 9),
       "earth": (0, 399)}
API = {"mars_barycenter": "mars", "jupiter_barycenter": "jupiter",
       "saturn_barycenter": "saturn", "uranus_barycenter": "uranus",
       "neptune_barycenter": "neptune", "pluto_barycenter": "pluto"}


def inpop_ssb(kern, key, jd):
    """INPOP の SSB 位置 (km)。月は地球 + (399→301)。"""
    if key == "moon":
        return (inpop_ssb(kern, "earth", jd)
                + kern[399, 301].compute(jd)[:3].T)
    c, t = SEG[key]
    return kern[c, t].compute(jd)[:3].T


def to_au(pos_km):
    return pos_km / mc.AU_KM


def dlon_stats(a, b):
    d = np.abs(mc.wrap_deg(a - b)) * 3600.0
    return {"max_arcsec": float(d.max()),
            "rms_arcsec": float(np.sqrt((d ** 2).mean()))}


def main(zip_path):
    t0 = time.time()
    kern = SPK.open(str(HERE / "inpop"
                        / "inpop21a_TDB_m1000_p1000_spice.bsp"))
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    provider = NBodyEphemerisProvider(data_path=Path(zip_path))
    data = provider._load()
    assert data is not None
    out = {"dataset": Path(zip_path).name,
           "model_id": data.meta["model_id"],
           "inpop": "INPOP21a (TDB, m1000_p1000 spice)",
           "planets": {}, "moon": {}}

    def prod_pos(key, jd):
        pos = np.empty((len(jd), 3))
        for i, t in enumerate(jd):
            pos[i] = data.state_ssb(key, float(t))[0]
        return pos

    # 惑星: 5 日格子
    jd = np.arange(START, END + 1e-9, 5.0)
    earth_ref = mc.de440_ssb(eph, "earth", jd)
    earth_inp = to_au(inpop_ssb(kern, "earth", jd))
    earth_pr = prod_pos("earth", jd)
    for key in KEYS:
        ref = mc.de440_ssb(eph, key, jd) - earth_ref
        inp = to_au(inpop_ssb(kern, key, jd)) - earth_inp
        pr = prod_pos(key, jd) - earth_pr
        lon_ref, _ = mc.ecliptic_lonlat(ref)
        lon_inp, _ = mc.ecliptic_lonlat(inp)
        lon_pr, _ = mc.ecliptic_lonlat(pr)
        api = API.get(key, key)
        out["planets"][api] = {
            "ours_vs_de440": dlon_stats(lon_pr, lon_ref),
            "ours_vs_inpop": dlon_stats(lon_pr, lon_inp),
            "inpop_vs_de440": dlon_stats(lon_inp, lon_ref)}
        print(f"{api:8s} ours-DE440 "
              f"{out['planets'][api]['ours_vs_de440']['max_arcsec']:.4f} / "
              f"ours-INPOP "
              f"{out['planets'][api]['ours_vs_inpop']['max_arcsec']:.4f} / "
              f"INPOP-DE440 "
              f"{out['planets'][api]['inpop_vs_de440']['max_arcsec']:.4f}",
              flush=True)

    # 月: 日次格子
    jd1 = np.arange(START, END + 0.5, 1.0)
    earth_ref1 = mc.de440_ssb(eph, "earth", jd1)
    ref1 = mc.de440_ssb(eph, "moon", jd1) - earth_ref1
    earth_inp1 = to_au(inpop_ssb(kern, "earth", jd1))
    inp1 = to_au(inpop_ssb(kern, "moon", jd1)) - earth_inp1
    pr1 = prod_pos("moon", jd1) - prod_pos("earth", jd1)
    lon_ref, _ = mc.ecliptic_lonlat(ref1)
    lon_inp, _ = mc.ecliptic_lonlat(inp1)
    lon_pr, _ = mc.ecliptic_lonlat(pr1)
    out["moon"] = {
        "ours_vs_de440": dlon_stats(lon_pr, lon_ref),
        "ours_vs_inpop": dlon_stats(lon_pr, lon_inp),
        "inpop_vs_de440": dlon_stats(lon_inp, lon_ref)}
    print(f"moon     ours-DE440 {out['moon']['ours_vs_de440']['max_arcsec']:.4f}"
          f" / ours-INPOP {out['moon']['ours_vs_inpop']['max_arcsec']:.4f}"
          f" / INPOP-DE440 {out['moon']['inpop_vs_de440']['max_arcsec']:.4f}",
          flush=True)
    out["seconds"] = round(time.time() - t0, 1)
    (HERE / "inpop_compare.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(f"wrote inpop_compare.json in {out['seconds']} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
