"""惑星監査フォローアップ実験 (planet_audit_reply_2026-12-07 の「次の一手」)。

製品コード (src/) と製品データは変更しない。本スクリプトは:

1. 検証時刻集合の内訳をコードと定数から確定する
   (積分検証 final_run.py の両方向グリッドと、製品検証
   validate_product.py のグリッド、日次暦格子との差)。
2. 金星ピークの分解: 製品係数を公開 API (NBodyEphemerisProvider)
   で読み、日次格子全点で DE440 と比較して最大差の時刻を特定し、
   その時刻で (a) 自作の地球 + DE440 の金星、(b) DE440 の地球 +
   自作の金星 を計算して 0.366 秒角の寄与を分解する。

使い方: .venv/bin/python lab/nbody/planet_audit_followup/followup.py
出力:   lab/nbody/planet_audit_followup/results.json
"""
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH, RANGE_END_JD_TDB as END,
    RANGE_START_JD_TDB as START)
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)

OUT = HERE / "results.json"
CHUNK = 8192


def jd_to_date(jd):
    """JD (小数部 .0 = 12:00) の暦日を返す (Fliegel–Van Flandern)。"""
    jdn = int(np.floor(jd + 0.5))
    l = jdn + 68569
    n = (4 * l) // 146097
    l = l - (146097 * n + 3) // 4
    i = (4000 * (l + 1)) // 1461001
    l = l - (1461 * i) // 4 + 31
    j = (80 * l) // 2447
    day = l - (2447 * j) // 80
    l = j // 11
    month = j + 2 - 12 * l
    year = 100 * (n - 49) + i + l
    return date(year, month, day)


def part1_grid():
    """検証時刻集合の内訳を定数とコード条件から確定する。"""
    # 暦アンカーの自己検証
    assert jd_to_date(EPOCH) == date(2000, 1, 1)
    assert jd_to_date(START) == date(1800, 1, 1)
    assert jd_to_date(END) == date(2400, 1, 8)

    # final_run.py: 検証は 0.25 日グリッド、惑星は整数日オフセットのみ。
    # 順方向オフセット 0..(END-EPOCH)、逆方向 0..(EPOCH-START)。
    fwd_span = END - EPOCH          # 146104 日
    bwd_span = EPOCH - START        # 73048 日
    fwd_daily = int(fwd_span) + 1   # 146105 (J2000 を含む)
    bwd_daily = int(bwd_span) + 1   # 73049  (J2000 を含む)
    evaluations = fwd_daily + bwd_daily          # 219154
    unique = evaluations - 1                     # J2000 が両方向に重複

    # validate_product.py: jd = arange(START, END + 0.5, 1.0)
    product_grid = int(END - START) + 1          # 219153

    # 暦の日次格子 1800-01-01 .. 2399-12-31 (各日 12:00 TDB)
    calendar_grid = (date(2399, 12, 31) - date(1800, 1, 1)).days + 1

    extra = [str(jd_to_date(START + k))
             for k in range(calendar_grid, int(END - START) + 1)]
    return {
        "range_start_jd_tdb": START,
        "range_end_jd_tdb": END,
        "epoch_jd_tdb": EPOCH,
        "range_start_date": f"{jd_to_date(START)} 12:00 TDB",
        "range_end_date": f"{jd_to_date(END)} 12:00 TDB",
        "integration_validation": {
            "forward_daily_epochs": fwd_daily,
            "backward_daily_epochs": bwd_daily,
            "total_evaluations": evaluations,
            "unique_epochs": unique,
            "duplicated_epoch": "JD 2451545.0 (J2000.0) が両方向に含まれる",
        },
        "product_validation_grid_epochs": product_grid,
        "calendar_daily_grid_1800-01-01_to_2399-12-31": calendar_grid,
        "extra_points_beyond_calendar_grid": extra,
        "extra_points_note": (
            "検証格子は JD 2378497.0 (1800-01-01 12:00 TDB) から "
            "JD 2597649.0 (2400-01-08 12:00 TDB) まで 1 日刻みの "
            "219,153 点。暦の 1800-01-01〜2399-12-31 の日次格子 "
            "(219,145 点) との差 8 点は 2400-01-01〜2400-01-08 の "
            "各 12:00 TDB で、範囲終端 RANGE_END_JD_TDB が "
            "2400-01-08 12:00 TDB に置かれていることによる "
            "(model.py の定義どおり)。"),
    }


def lon_of(rel):
    lon, _lat = mc.ecliptic_lonlat(np.atleast_2d(rel))
    return float(lon[0])


def part3_venus(provider, eph):
    """公開 API で金星ピーク時刻を特定し、地球/金星に分解する。"""
    jd_all = START + np.arange(int(END - START) + 1, dtype=float)
    best = {"abs": -1.0}
    t0 = time.time()
    for s in range(0, len(jd_all), CHUNK):
        jd = jd_all[s:s + CHUNK]
        ref_v = mc.de440_ssb(eph, "venus", jd)
        ref_e = mc.de440_ssb(eph, "earth", jd)
        lon_ref, _ = mc.ecliptic_lonlat(ref_v - ref_e)
        lon_self = np.empty(len(jd))
        for i, t in enumerate(jd):
            pv, _ = provider.state_ssb("venus", float(t))
            pe, _ = provider.state_ssb("earth", float(t))
            rel = np.array([[pv[0] - pe[0], pv[1] - pe[1], pv[2] - pe[2]]])
            lon_self[i] = lon_of(rel)
        d = np.abs(mc.wrap_deg(lon_self - lon_ref)) * 3600.0
        k = int(np.argmax(d))
        if d[k] > best["abs"]:
            best = {"abs": float(d[k]), "jd": float(jd[k])}
    scan_seconds = time.time() - t0

    t_star = best["jd"]
    pv, _ = provider.state_ssb("venus", t_star)
    pe, _ = provider.state_ssb("earth", t_star)
    self_v = np.array(pv)
    self_e = np.array(pe)
    ref_v = mc.de440_ssb(eph, "venus", np.array([t_star]))[0]
    ref_e = mc.de440_ssb(eph, "earth", np.array([t_star]))[0]

    lon_ref = lon_of(ref_v - ref_e)
    total = mc.wrap_deg(lon_of(self_v - self_e) - lon_ref) * 3600.0
    earth_only = mc.wrap_deg(lon_of(ref_v - self_e) - lon_ref) * 3600.0
    venus_only = mc.wrap_deg(lon_of(self_v - ref_e) - lon_ref) * 3600.0

    api = provider.body_position(t_star, "venus")
    return {
        "scan_seconds": round(scan_seconds, 1),
        "peak_jd_tdb": t_star,
        "peak_date": f"{jd_to_date(t_star)} 12:00 TDB",
        "peak_abs_dlon_arcsec_via_provider": best["abs"],
        "signed_total_dlon_arcsec": float(total),
        "earth_contribution_arcsec": float(earth_only),
        "venus_contribution_arcsec": float(venus_only),
        "closure_residual_arcsec": float(total - earth_only - venus_only),
        "earth_ssb_pos_diff_km": float(
            np.linalg.norm(self_e - ref_e) * mc.AU_KM
            if hasattr(mc, "AU_KM") else
            np.linalg.norm(self_e - ref_e) * 149597870.7),
        "venus_ssb_pos_diff_km": float(
            np.linalg.norm(self_v - ref_v) * 149597870.7),
        "provider_body_position_longitude_deg": api.longitude,
        "self_geocentric_longitude_deg": lon_of(self_v - self_e),
    }


def main():
    result = {"part1_grid": part1_grid()}
    provider = NBodyEphemerisProvider()
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    result["part3_venus"] = part3_venus(provider, eph)
    declared = json.loads(
        (LAB / "final" / "validation_product.json").read_text(
            encoding="utf-8"))
    result["declared_product_venus_max_arcsec"] = \
        declared["bodies"]["venus"]["product_max_abs_dlon_arcsec"]
    result["declared_product_epochs"] = declared["epochs"]
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False),
                   encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
