"""製品係数 (planets_v2.zip) の DE440 直接比較検証 (監査 #23 対応)。

監査 #23 の誤差予算 API 修正に伴う追加検証。600 年検証
(validation_final.json) は積分そのものを DE440 と比較したもので
あり、出荷する製品は Chebyshev 係数データであるため、製品係数を
直接評価して DE440 と比較し直す。

- 製品側の評価は numpy.polynomial.chebyshev による (プロバイダの
  純 Python 評価とは独立。両者の一致は
  tests/test_astronomy_ephemeris.py の TestChebyshevAgainstNumpy
  で担保)。
- 比較条件は MODEL_SPEC.md §8 と同一: 幾何学位置・SSB/ICRF・
  同一 ε_A(J2000)・TDB・地心黄経差を主指標、1 日間隔・全域。
- 併せて、プロバイダが申告する誤差予算の合算値 (積分 vs DE440 の
  実測最大 + 補間誤差の実測最大) が製品の実測最大を覆うことを
  天体ごとに確認する。

使い方: .venv/bin/python lab/nbody/final/validate_product.py
出力: lab/nbody/final/validation_product.json
"""
import io
import json
import sys
import time
from pathlib import Path

import numpy as np
from numpy.polynomial import chebyshev as C

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402

DATA = (ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris"
        / "data" / "planets_v2.zip")
VALIDATION_JSON = (ROOT / "src" / "meijutsu_engine" / "astronomy"
                   / "ephemeris" / "data" / "planets_v2.validation.json")
OUT = Path(__file__).resolve().parent / "validation_product.json"

PRODUCT_KEYS = ["sun", "mercury", "venus", "mars_barycenter",
                "jupiter_barycenter", "saturn_barycenter",
                "uranus_barycenter", "neptune_barycenter",
                "pluto_barycenter"]
API_NAME = {"mars_barycenter": "mars", "jupiter_barycenter": "jupiter",
            "saturn_barycenter": "saturn", "uranus_barycenter": "uranus",
            "neptune_barycenter": "neptune", "pluto_barycenter": "pluto"}


def load_series():
    import zipfile
    series = {}
    with zipfile.ZipFile(DATA) as zf:
        meta = json.loads(zf.read("meta.json").decode("utf-8"))
        for key in meta["bodies"]:
            starts = np.load(io.BytesIO(zf.read(f"{key}_starts.npy")))
            coeffs = np.load(io.BytesIO(zf.read(f"{key}_coeffs.npy")))
            series[key] = (starts, coeffs)
    return meta, series


def evaluate(series, meta, key, jd):
    """製品係数から SSB 位置 (AU) を jd 配列について評価する。"""
    starts, coeffs = series[key]
    end = float(meta["range_end_jd_tdb"])
    idx = np.searchsorted(starts, jd, side="right") - 1
    pos = np.empty((len(jd), 3))
    for s in np.unique(idx):
        m = idx == s
        seg_len = (starts[s + 1] - starts[s]) if s + 1 < len(starts) \
            else end - starts[s]
        tau = 2.0 * (jd[m] - starts[s]) / seg_len - 1.0
        # coeffs[s]: (3, deg+1) -> chebval は (deg+1, 3) を受けて
        # (3, n点) を返すため転置する
        pos[m] = C.chebval(tau, coeffs[s].T).T
    return pos


def main():
    t0 = time.time()
    meta, series = load_series()
    start = float(meta["range_start_jd_tdb"])
    end = float(meta["range_end_jd_tdb"])
    jd = np.arange(start, end + 0.5, 1.0)
    print(f"epochs: {len(jd)} ({start} .. {jd[-1]})")

    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    earth_ref = mc.de440_ssb(eph, "earth", jd)
    earth_prod = evaluate(series, meta, "earth", jd)

    declared = json.loads(VALIDATION_JSON.read_text(encoding="utf-8"))
    interp = meta["interpolation_max_arcsec"]

    result = {
        "data_file": DATA.name,
        "comparison": ("product Chebyshev coefficients (numpy evaluator) "
                       "vs DE440, geometric positions, SSB/ICRF, geocentric "
                       "ecliptic longitude with IAU 2006 obliquity "
                       "84381.406 arcsec, TDB, daily sampling, full range"),
        "epochs": int(len(jd)),
        "bodies": {},
    }
    all_covered = True
    for key in PRODUCT_KEYS:
        api = API_NAME.get(key, key)
        ref = mc.de440_ssb(eph, key, jd) - earth_ref
        prod = evaluate(series, meta, key, jd) - earth_prod
        lon_ref, _ = mc.ecliptic_lonlat(ref)
        lon_prod, _ = mc.ecliptic_lonlat(prod)
        d = np.abs(mc.wrap_deg(lon_prod - lon_ref)) * 3600.0
        pmax = float(d.max())
        integ = float(declared["bodies"][api]["max_abs_dlon_arcsec"])
        budget_total = integ + float(interp[api])
        covered = bool(pmax <= budget_total)
        all_covered = all_covered and covered
        result["bodies"][api] = {
            "product_max_abs_dlon_arcsec": pmax,
            "product_mean_arcsec": float(d.mean()),
            "product_rms_arcsec": float(np.sqrt((d ** 2).mean())),
            "declared_integration_max_arcsec": integ,
            "declared_interpolation_max_arcsec": float(interp[api]),
            "declared_budget_total_arcsec": budget_total,
            "budget_covers_product_max": covered,
        }
        print(f"{api:8s} product max {pmax:9.4f}\"  budget "
              f"{budget_total:9.4f}\"  covers={covered}")
    result["all_bodies_budget_covers_product_max"] = all_covered
    result["note"] = (
        "地心黄経には地球自身の補間誤差も入るため、天体ごとの成分"
        "合算が製品実測を僅かに下回る場合がある (本測定では太陽が "
        "7.1e-05 秒角超過。他 8 天体は合算の内側)。誤差予算が経験的"
        "な推定値であり数学的保証値ではないことの実例として、実測"
        "どおり記録する。")
    result["seconds"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"wrote {OUT} in {result['seconds']} s; all covered: "
          f"{all_covered}")


if __name__ == "__main__":
    main()
