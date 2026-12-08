"""フェーズ2 (惑星側) の解析: 各バリアント系列を DE440 と比較する。

指標 (惑星 = 重心系キー、月は対象外):
- 地心黄経差 Δλ (符号付き、秒角): 最大絶対値・RMS・平均、その最大の
  時刻 (JD・年代区分)。基準 (base) との比較で改善/悪化を明示する。
- base のピーク時刻における各バリアントの符号付き Δλ (同一時刻の
  符号付き変化)。バリアント側のピークが別の年代へ移った場合は
  その旨を記録する。
- 地球は SSB 位置差 (km) の最大・RMS (回帰監視)、土星も同じ表で監視。
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))

import final_run  # noqa: E402
import moon_common as mc  # noqa: E402

MAIN_KEYS = final_run.MAIN_KEYS
API_NAME = final_run.API_NAME
CENTURY_JD = final_run.CENTURY_JD
EARTH_I = MAIN_KEYS.index("earth")
VARIANTS = ["base", "kbo_ind", "kbo_ring", "kbo_both",
            "j2", "lt", "j2lt", "all"]
PLANETS = [k for k in MAIN_KEYS
           if k not in ("earth", "moon")]


def century_of(jd):
    items = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
    name = items[0][0]
    for nm, cjd in items:
        if jd >= cjd:
            name = nm
    return name


def load_series(variant):
    parts = []
    for d in ("bwd", "fwd"):
        p = HERE / f"planet_series_{variant}_{d}.npz"
        if not p.exists():
            return None
        z = np.load(p)
        parts.append((z["jd"], z["pos"]))
    jd = np.concatenate([parts[0][0][::-1], parts[1][0][1:]])
    pos = np.concatenate([parts[0][1][::-1], parts[1][1][1:]])
    assert np.all(np.diff(jd) > 0)
    return jd, pos


def body_stats(jd, dlon):
    a = np.abs(dlon)
    k = int(np.argmax(a))
    per_century = {}
    items = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
    for idx, (nm, cjd) in enumerate(items):
        nxt = items[idx + 1][1] if idx + 1 < len(items) else np.inf
        sel = (jd >= cjd) & (jd < nxt)
        if sel.any():
            kk = int(np.argmax(a[sel]))
            per_century[nm] = float(dlon[sel][kk])
    return {"max_arcsec": float(a[k]), "rms_arcsec": float(
        np.sqrt((dlon ** 2).mean())), "mean_arcsec": float(dlon.mean()),
        "peak_jd": float(jd[k]), "peak_century": century_of(jd[k]),
        "peak_signed_arcsec": float(dlon[k]),
        "per_century_signed_at_max": per_century}


def decompose(jd_query, my_pos, ref_pos, body_i):
    """4 通り置換分解 (フェーズ1 §2 と同一定義)。

    合計 = 地球の寄与 + 対象の寄与 + 交差項 (秒角、符号付き)。
    jd_query に最も近い格子点で評価する。
    """
    def lon(earth, target):
        rel = target - earth
        lo, _ = mc.ecliptic_lonlat(rel[None, :])
        return float(lo[0])

    lam_mm = lon(my_pos[EARTH_I], my_pos[body_i])
    lam_rr = lon(ref_pos[EARTH_I], ref_pos[body_i])
    lam_mr = lon(my_pos[EARTH_I], ref_pos[body_i])
    lam_rm = lon(ref_pos[EARTH_I], my_pos[body_i])
    total = mc.wrap_deg(lam_mm - lam_rr) * 3600.0
    earth_c = mc.wrap_deg(lam_mr - lam_rr) * 3600.0
    target_c = mc.wrap_deg(lam_rm - lam_rr) * 3600.0
    return {"jd": float(jd_query), "total_arcsec": float(total),
            "earth_contrib_arcsec": float(earth_c),
            "target_contrib_arcsec": float(target_c),
            "cross_arcsec": float(total - earth_c - target_c)}


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    series = {}
    for v in VARIANTS:
        s = load_series(v)
        if s is not None:
            series[v] = s
    assert "base" in series, "base 系列が無い"
    jd, _ = series["base"]
    # DE440 参照位置 (主天体)
    ref = np.zeros((len(jd), len(MAIN_KEYS), 3))
    for i, key in enumerate(MAIN_KEYS):
        ref[:, i] = mc.de440_ssb(eph, key, jd)
    earth_ref = ref[:, EARTH_I]

    dlon_all = {}
    results = {"grid": {"n_epochs": int(len(jd)),
                        "jd_min": float(jd[0]), "jd_max": float(jd[-1])},
               "bodies": {}}
    for v, (jd_v, pos) in series.items():
        assert np.array_equal(jd_v, jd), f"{v}: jd グリッド不一致"
        earth_my = pos[:, EARTH_I]
        d_km = np.linalg.norm(earth_my - earth_ref, axis=1) * mc.AU_KM \
            if hasattr(mc, "AU_KM") else \
            np.linalg.norm(earth_my - earth_ref, axis=1) * 149597870.700
        results.setdefault("earth_ssb_km", {})[v] = {
            "max": float(d_km.max()),
            "rms": float(np.sqrt((d_km ** 2).mean()))}
        for i, key in enumerate(MAIN_KEYS):
            if key in ("earth", "moon"):
                continue
            my_rel = pos[:, i] - earth_my
            ref_rel = ref[:, i] - earth_ref
            my_lon, _ = mc.ecliptic_lonlat(my_rel)
            ref_lon, _ = mc.ecliptic_lonlat(ref_rel)
            dlon = mc.wrap_deg(my_lon - ref_lon) * 3600.0
            dlon_all[(v, key)] = dlon
            name = API_NAME.get(key, key)
            results["bodies"].setdefault(name, {})[v] = body_stats(jd, dlon)

    base = results["bodies"]
    for name, per in base.items():
        if "base" not in per:
            continue
        b = per["base"]
        key = next(k for k in MAIN_KEYS if API_NAME.get(k, k) == name)
        bi = MAIN_KEYS.index(key)
        jd_peak = jd[int(np.argmax(np.abs(dlon_all[("base", key)])))]
        for v, st in per.items():
            st["delta_max_vs_base"] = st["max_arcsec"] - b["max_arcsec"]
            st["delta_rms_vs_base"] = st["rms_arcsec"] - b["rms_arcsec"]
            k = int(np.argmin(np.abs(jd - jd_peak)))
            st["signed_at_base_peak_arcsec"] = float(dlon_all[(v, key)][k])
            st["peak_moved"] = st["peak_century"] != b["peak_century"]
            # 寄与分解: base ピーク時刻と自バリアントのピーク時刻
            pos_v = series[v][1]
            st["decomp_at_base_peak"] = decompose(
                jd[k], pos_v[k], ref[k], bi)
            kv = int(np.argmax(np.abs(dlon_all[(v, key)])))
            st["decomp_at_own_peak"] = decompose(
                jd[kv], pos_v[kv], ref[kv], bi)
    # 地球 SSB 位置差の base 比 (フェーズ1申し送り: 全実験で併記)
    if "base" in results.get("earth_ssb_km", {}):
        eb = results["earth_ssb_km"]["base"]
        for v, st in results["earth_ssb_km"].items():
            st["delta_max_vs_base_km"] = st["max"] - eb["max"]
            st["delta_rms_vs_base_km"] = st["rms"] - eb["rms"]
    results["variants_present"] = sorted(series.keys())
    (HERE / "planet_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))
    # コンソール表
    for name, per in base.items():
        if "base" not in per:
            continue
        b = per["base"]
        print(f"== {name}: base max {b['max_arcsec']:.4f}\" "
              f"rms {b['rms_arcsec']:.4f}\" peak {b['peak_century']}")
        for v in VARIANTS:
            if v in per and v != "base":
                st = per[v]
                print(f"   {v:9s} max {st['max_arcsec']:9.4f} "
                      f"({st['delta_max_vs_base']:+.4f}) "
                      f"rms {st['rms_arcsec']:.4f} "
                      f"({st['delta_rms_vs_base']:+.4f}) "
                      f"peak {st['peak_century']}"
                      f"{' [MOVED]' if st['peak_moved'] else ''}")
    print("earth SSB km:", json.dumps(results["earth_ssb_km"], indent=1))


if __name__ == "__main__":
    main()
