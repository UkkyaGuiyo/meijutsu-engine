"""600 年検証: 製品データ (Chebyshev 係数) を DE440 と 1 日間隔で比較。

比較条件は MODEL_SPEC.md §8 で固定したもの:
- 両側とも幾何学的位置、同一時刻 (TDB)・同一原点 (太陽系重心)・
  同一座標 (ICRF)。
- 黄経への回転は両側に同一の ε_A(J2000) = 84381.406 秒角 (IAU 2006)。
- 主指標は地心黄経差。副指標に黄緯差・位置差 (km)。
- DE440 は初期条件の取得元でもあるため、本検証は「DE440 の軌道を
  自作モデルがどれほど再現できるか」の試験である (独立した絶対
  検証ではない。監査 #21 の指摘どおり)。

実行: cd lab/nbody && ../../.venv/bin/python validate_600y.py
出力: validation_600y.json / VALIDATION_600Y.md /
      src/.../ephemeris/data/planets_v1.validation.json (プロバイダ用)
"""

import io
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from numpy.polynomial import chebyshev as C

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))

from run_prototype import De440  # noqa: E402

AU_KM = 149597870.7
DATA = (ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris"
        / "data" / "planets_v1.zip")
EPS_RAD = np.radians(84381.406 / 3600.0)  # IAU 2006, J2000

API_NAME = {
    "sun": "sun", "mercury": "mercury", "venus": "venus",
    "mars_barycenter": "mars", "jupiter_barycenter": "jupiter",
    "saturn_barycenter": "saturn", "uranus_barycenter": "uranus",
    "neptune_barycenter": "neptune", "pluto_barycenter": "pluto",
}
TARGET_ID = {
    "sun": 10, "mercury": 199, "venus": 299, "earth": 399,
    "mars_barycenter": 4, "jupiter_barycenter": 5,
    "saturn_barycenter": 6, "uranus_barycenter": 7,
    "neptune_barycenter": 8, "pluto_barycenter": 9,
}


# 世紀境界 (各世紀の 1 月 1 日 12:00 の JD)。J2000 = 2451545.0 を基準に
# 暦のうるう年規則で積み上げた値。
CENTURY_JD = {
    "1800s": 2378497.0,
    "1900s": 2415021.0,
    "2000s": 2451545.0,
    "2100s": 2488070.0,
    "2200s": 2524594.0,
    "2300s": 2560118.0,
}
CENTURY_END = 2597649.0


def load_product():
    with zipfile.ZipFile(DATA) as zf:
        meta = json.loads(zf.read("meta.json").decode("utf-8"))
        bodies = {}
        for key in meta["bodies"]:
            starts = np.load(io.BytesIO(zf.read(f"{key}_starts.npy")))
            coeffs = np.load(io.BytesIO(zf.read(f"{key}_coeffs.npy")))
            bodies[key] = (starts, coeffs)
    return meta, bodies


def evaluate(bodies, key, jd, range_end):
    """製品データから SSB 位置 (AU) を一括評価する。(S, 3)。"""
    starts, coeffs = bodies[key]
    idx = np.searchsorted(starts, jd, side="right") - 1
    idx = np.clip(idx, 0, len(starts) - 1)
    seg_len = np.empty_like(starts)
    seg_len[:-1] = np.diff(starts)
    seg_len[-1] = range_end - starts[-1]  # 最終区間は範囲終端まで
    length = seg_len[idx]
    tau = 2.0 * (jd - starts[idx]) / length - 1.0
    out = np.empty((len(jd), 3))
    # 区間ごとにまとめて評価する
    order = np.argsort(idx, kind="stable")
    sorted_idx = idx[order]
    bounds = np.searchsorted(sorted_idx, np.arange(len(starts) + 1))
    for s in range(len(starts)):
        a, b = bounds[s], bounds[s + 1]
        if a == b:
            continue
        rows = order[a:b]
        out[rows] = C.chebval(tau[rows], coeffs[s].T).T  # (n, 3)
    return out


def de440_positions(eph, jd):
    """DE440 の SSB 位置 (AU) を全対象天体について返す。dict[key] -> (S,3)。"""
    out = {}
    for key, target in TARGET_ID.items():
        pos = np.zeros((3, len(jd)))
        cur = target
        while cur != 0:
            seg = eph.kernel[eph.chain[cur], cur]
            p, _v = seg.compute_and_differentiate(jd, 0.0)
            pos = pos + p
            cur = eph.chain[cur]
        out[key] = (pos / AU_KM).T
    return out


def ecliptic_lonlat(rel):
    x, y, z = rel[:, 0], rel[:, 1], rel[:, 2]
    ce, se = np.cos(EPS_RAD), np.sin(EPS_RAD)
    ye = ce * y + se * z
    ze = -se * y + ce * z
    lon = np.degrees(np.arctan2(ye, x)) % 360.0
    lat = np.degrees(np.arcsin(ze / np.linalg.norm(rel, axis=1)))
    return lon, lat


def wrap_deg(d):
    return (d + 180.0) % 360.0 - 180.0


def stats(values):
    v = np.abs(values)
    return {
        "max": float(v.max()),
        "mean": float(v.mean()),
        "rms": float(np.sqrt((v ** 2).mean())),
        "p50": float(np.percentile(v, 50)),
        "p95": float(np.percentile(v, 95)),
        "p99": float(np.percentile(v, 99)),
        "p99_9": float(np.percentile(v, 99.9)),
    }


def main():
    t0 = time.time()
    meta, bodies = load_product()
    start = float(meta["range_start_jd_tdb"])
    end = float(meta["range_end_jd_tdb"])
    jd = start + np.arange(0.0, end - start + 1.0, 1.0)
    print(f"epochs: {len(jd)} ({jd[0]} .. {jd[-1]})", flush=True)

    eph = De440(str(LAB / "ephemeris_cache" / "de440.bsp"))
    print("querying DE440 ...", flush=True)
    ref = de440_positions(eph, jd)
    print("evaluating product data ...", flush=True)
    mine = {key: evaluate(bodies, key, jd, end) for key in bodies}

    century_bounds = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
    results = {"meta": {
        "data_file": str(DATA.relative_to(ROOT)),
        "model_id": meta["model_id"],
        "epochs": int(len(jd)),
        "jd_start": float(jd[0]), "jd_end": float(jd[-1]),
        "step_days": 1.0,
        "comparison": ("geometric positions, SSB/ICRF both sides, "
                       "geocentric ecliptic longitude with IAU 2006 "
                       "obliquity 84381.406 arcsec applied to both sides, "
                       "TDB epochs"),
        "note": ("DE440 is both the initial-condition source and the "
                 "oracle; this measures reproduction of DE440, not "
                 "independent absolute accuracy."),
    }, "bodies": {}}

    for key in meta["bodies"]:
        api = API_NAME.get(key, key)
        if key == "earth":
            dpos = np.linalg.norm(mine[key] - ref[key], axis=1) * AU_KM
            results["bodies"][api] = {
                "kind": "ssb_position_diff_km",
                "max_pos_diff_km": float(dpos.max()),
                "rms_pos_diff_km": float(np.sqrt((dpos ** 2).mean())),
            }
            print(f"  earth (SSB) max|dpos| = {dpos.max():.1f} km",
                  flush=True)
            continue
        my_rel = mine[key] - mine["earth"]
        ref_rel = ref[key] - ref["earth"]
        my_lon, my_lat = ecliptic_lonlat(my_rel)
        ref_lon, ref_lat = ecliptic_lonlat(ref_rel)
        dlon = np.abs(wrap_deg(my_lon - ref_lon)) * 3600.0
        dlat = np.abs(my_lat - ref_lat) * 3600.0
        dpos = np.linalg.norm(my_rel - ref_rel, axis=1) * AU_KM
        entry = {
            "dlon_arcsec": stats(dlon),
            "max_abs_dlat_arcsec": float(dlat.max()),
            "max_pos_diff_km": float(dpos.max()),
            "max_by_century_arcsec": {},
        }
        for name, cjd in century_bounds:
            nxt = min([v for _n, v in century_bounds if v > cjd]
                      + [CENTURY_END])
            sel = (jd >= cjd) & (jd < nxt)
            entry["max_by_century_arcsec"][name] = float(dlon[sel].max())
        results["bodies"][api] = entry
        print(f"  {api:8s} max|dlon| = {dlon.max():9.4f} arcsec  "
              f"rms = {entry['dlon_arcsec']['rms']:8.4f}  "
              f"max|dpos| = {dpos.max():10.1f} km", flush=True)

    (LAB / "validation_600y.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    prov = {"bodies": {
        api: {"max_abs_dlon_arcsec": e["dlon_arcsec"]["max"]}
        for api, e in results["bodies"].items() if "dlon_arcsec" in e}}
    prov_path = DATA.parent / "planets_v1.validation.json"
    prov_path.write_text(json.dumps(prov, ensure_ascii=False, indent=1))
    print(f"wrote validation_600y.json and {prov_path} "
          f"in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
