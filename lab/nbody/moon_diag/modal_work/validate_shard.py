"""製品検証のシャード実行 (validate_product_v3.py の分散版)。

検証格子 219,153 時刻を N 分割し、自シャードの時刻について全製品
天体の地心黄経差・黄緯差を公開経路 (provider state_ssb) で評価する。
返す統計はマージ可能: 天体ごとに |dlon| の max/sum/sumsq/count、
|dlat| の max、argmax の JD。マージ側で全体の max/mean/rms を復元
できる。

使い方:
  python validate_shard.py --shards 16 --index 0 \
      --data src/.../data/planets_v3.zip --out shard_0.json
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
# 配置先 (lab/nbody/v3/) から見たリポジトリルート
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "lab" / "nbody"))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)

PRODUCT_KEYS = ["sun", "mercury", "venus", "earth", "mars_barycenter",
                "jupiter_barycenter", "saturn_barycenter",
                "uranus_barycenter", "neptune_barycenter",
                "pluto_barycenter"]
API_NAME = {"mars_barycenter": "mars", "jupiter_barycenter": "jupiter",
            "saturn_barycenter": "saturn", "uranus_barycenter": "uranus",
            "neptune_barycenter": "neptune", "pluto_barycenter": "pluto"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shards", type=int, required=True)
    ap.add_argument("--index", type=int, required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t0 = time.time()
    provider = NBodyEphemerisProvider(data_path=args.data)
    data = provider._load()
    assert data is not None
    meta = data.meta
    start = float(meta["range_start_jd_tdb"])
    end = float(meta["range_end_jd_tdb"])
    jd_all = np.arange(start, end + 0.5, 1.0)
    idx = np.array_split(np.arange(len(jd_all)), args.shards)[args.index]
    jd = jd_all[idx]
    print(f"shard {args.index}/{args.shards}: {len(jd)} epochs", flush=True)

    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    earth_ref = mc.de440_ssb(eph, "earth", jd)
    earth_prod = np.empty((len(jd), 3))
    for i, t in enumerate(jd):
        earth_prod[i], _v = data.state_ssb("earth", float(t))

    bodies = {}
    for key in PRODUCT_KEYS:
        if key == "earth":
            continue
        pos = np.empty((len(jd), 3))
        for i, t in enumerate(jd):
            pos[i], _v = data.state_ssb(key, float(t))
        ref = mc.de440_ssb(eph, key, jd) - earth_ref
        pr = pos - earth_prod
        lon_ref, lat_ref = mc.ecliptic_lonlat(ref)
        lon_pr, lat_pr = mc.ecliptic_lonlat(pr)
        d = np.abs(mc.wrap_deg(lon_pr - lon_ref)) * 3600.0
        dlat = np.abs(lat_pr - lat_ref) * 3600.0
        am = int(np.argmax(d))
        bodies[API_NAME.get(key, key)] = {
            "n": int(len(jd)),
            "max_abs_dlon_arcsec": float(d[am]),
            "argmax_jd": float(jd[am]),
            "sum_dlon": float(d.sum()),
            "sumsq_dlon": float((d ** 2).sum()),
            "max_abs_dlat_arcsec": float(dlat.max()),
        }
    result = {"shard": args.index, "n_shards": args.shards,
              "epochs": int(len(jd)), "model_id": meta["model_id"],
              "bodies": bodies, "seconds": round(time.time() - t0, 1)}
    Path(args.out).write_text(json.dumps(result, indent=1))
    print(f"shard {args.index} done in {result['seconds']} s", flush=True)


if __name__ == "__main__":
    main()
