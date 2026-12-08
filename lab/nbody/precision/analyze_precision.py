"""精度向上フェーズ1「基準の固定」: 解析。

run_precision.py の出力 (states_main_*.npz / states_ctrl_*.npz) から
1. 全対象天体の符号付き地心黄経残差 (対 DE440): 最大・RMS・ピーク時刻
2. ピーク時刻における寄与分解 (地球/対象の4通り置換診断)
3. 床の評価: 刻み対照 (ctrl) との差、公開API (製品係数) との差、
   純補間誤差 (製品メタ)、月の平均の定義確認
を計算し、baseline_results.json に書く。

使い方: .venv(rhs_jit) python analyze_precision.py
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NB = HERE.parent
ROOT = NB.parents[1]
for p in (str(NB), str(NB / "final"), str(NB / "moon_diag"),
          str(ROOT / "src")):
    sys.path.insert(0, p)

import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH, RANGE_END_JD_TDB as END)
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)

MAIN_KEYS = final_run.MAIN_KEYS
N_MAIN = final_run.N_MAIN
EARTH_I = final_run.EARTH_I
MOON_I = final_run.MOON_I
API_NAME = final_run.API_NAME
CENTURY_JD = final_run.CENTURY_JD
TARGET_KEYS = [k for k in MAIN_KEYS if k != "earth"]


def jd_to_ymd(jd):
    """JD (TDB) -> グレゴリオ暦 (年, 月, 日)。Fliegel–Van Flandern。"""
    J = int(jd + 0.5)
    l = J + 68569
    n = (4 * l) // 146097
    l = l - (146097 * n + 3) // 4
    i = (4000 * (l + 1)) // 1461001
    l = l - (1461 * i) // 4 + 31
    j = (80 * l) // 2447
    d = l - (2447 * j) // 80
    l = j // 11
    m = j + 2 - 12 * l
    y = 100 * (n - 49) + i + l
    return y, m, d


def jd_str(jd):
    y, m, d = jd_to_ymd(jd)
    return f"{y:04d}-{m:02d}-{d:02d}"


assert jd_str(2451545.0) == "2000-01-01"
assert jd_str(2378497.0) == "1800-01-01"
assert jd_str(2597649.0) == "2400-01-08"


def merge_dir(prefix, with_vel):
    """fwd/bwd の npz を JD 昇順に統合する (元期の重複を除く)。"""
    b = np.load(HERE / f"{prefix}_bwd.npz")
    f = np.load(HERE / f"{prefix}_fwd.npz")
    out = {}
    for key in ("jd_daily", "jd_h6"):
        out[key] = np.concatenate([b[key], f[key][1:]])
    for key in ("pos_daily", "pos_h6"):
        out[key] = np.concatenate([b[key], f[key][1:]], axis=0)
    if with_vel:
        for key in ("vel_daily", "vel_h6"):
            out[key] = np.concatenate([b[key], f[key][1:]], axis=0)
    return out


def lon_of(rel):
    lon, _lat = mc.ecliptic_lonlat(rel)
    return lon


def dlon_series(pos_my, pos_de):
    """(S, N, 3) 同士から天体ごとの符号付き地心黄経差 (秒角) を返す。"""
    out = {}
    e_my = pos_my[:, EARTH_I]
    e_de = pos_de[:, EARTH_I]
    for i, key in enumerate(MAIN_KEYS):
        if key == "earth":
            continue
        lon_my = lon_of(pos_my[:, i] - e_my)
        lon_de = lon_of(pos_de[:, i] - e_de)
        out[key] = mc.wrap_deg(lon_my - lon_de) * 3600.0
    return out


def series_stats(jd, dlon):
    a = np.abs(dlon)
    k = int(np.argmax(a))
    by_century = {}
    bounds = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
    for name, cjd in bounds:
        nxt = min([v for _n, v in bounds if v > cjd] + [END])
        sel = (jd >= cjd) & (jd < nxt)
        if sel.any():
            kk = int(np.argmax(a[sel]))
            jj = jd[sel][kk]
            by_century[name] = {
                "max_abs_arcsec": float(a[sel][kk]),
                "signed_arcsec": float(dlon[sel][kk]),
                "jd": float(jj), "date": jd_str(float(jj))}
    return {
        "n": int(len(jd)),
        "max_abs_arcsec": float(a[k]),
        "signed_at_max_arcsec": float(dlon[k]),
        "jd_at_max": float(jd[k]),
        "date_at_max": jd_str(float(jd[k])),
        "rms_arcsec": float(np.sqrt((dlon ** 2).mean())),
        "mean_signed_arcsec": float(dlon.mean()),
        "mean_abs_arcsec": float(a.mean()),
        "by_century": by_century,
    }


def de440_state_ssb(eph, key, jd):
    """DE440 の SSB 状態 (位置 AU, 速度 AU/day) を単一時刻で返す。"""
    pos = np.zeros(3)
    vel = np.zeros(3)
    cur = mc.TARGET[key]
    while cur != 0:
        seg = eph.kernel[eph.chain[cur], cur]
        p, v = seg.compute_and_differentiate(float(jd), 0.0)
        pos = pos + p
        vel = vel + v
        cur = eph.chain[cur]
    return pos / AU_KM, vel / AU_KM


def main():
    t0 = time.time()
    result = {"meta": {
        "model": "nbody-cheb/4.0 generation system (condition A, JIT RHS)",
        "grids": {"daily": "219153 epochs, 12:00 TDB, 1800-01-01..2400-01-08",
                  "h6": "876609 epochs, 6-hourly, same span"},
        "indicator": "signed geocentric ecliptic longitude difference "
                     "vs DE440 (arcsec), IAU 2006 obliquity convention "
                     "of MODEL_SPEC section 8"}}

    # ---------- 状態の読み込みと DE440 参照 ----------
    st = merge_dir("states_main", with_vel=True)
    jd_d, pos_d, vel_d = st["jd_daily"], st["pos_daily"], st["vel_daily"]
    jd_h, pos_h, vel_h = st["jd_h6"], st["pos_h6"], st["vel_h6"]
    assert len(jd_d) == 219153 and len(jd_h) == 876609
    assert abs(jd_d[0] - 2378497.0) < 1e-9 and abs(jd_d[-1] - 2597649.0) < 1e-9

    _y0, gm, eph = final_run.load_y0()
    ref_d = np.zeros((len(jd_d), N_MAIN, 3))
    for i, key in enumerate(MAIN_KEYS):
        ref_d[:, i] = mc.de440_ssb(eph, key, jd_d)
    ref_h = np.zeros((len(jd_h), 2, 3))
    ref_h[:, 0] = mc.de440_ssb(eph, "earth", jd_h)
    ref_h[:, 1] = mc.de440_ssb(eph, "moon", jd_h)
    print(f"states+DE440 loaded ({time.time() - t0:.0f}s)", flush=True)

    # ---------- 1. 符号付き残差 ----------
    dl_d = dlon_series(pos_d, ref_d)
    # 月の 6 時間系列 (地球・月のみの配列から)
    lon_my_h = lon_of(pos_h[:, 1] - pos_h[:, 0])
    lon_de_h = lon_of(ref_h[:, 1] - ref_h[:, 0])
    dlon_moon_h = mc.wrap_deg(lon_my_h - lon_de_h) * 3600.0

    residuals = {}
    for key in TARGET_KEYS:
        api = API_NAME.get(key, key)
        if key == "moon":
            s = series_stats(jd_h, dlon_moon_h)
            s["daily_grid"] = series_stats(jd_d, dl_d["moon"])
            residuals[api] = s
        else:
            residuals[api] = series_stats(jd_d, dl_d[key])
    result["residuals"] = residuals

    dpos_e = np.linalg.norm(pos_d[:, EARTH_I] - ref_d[:, EARTH_I],
                            axis=1) * AU_KM
    ke = int(np.argmax(dpos_e))
    result["earth_ssb_pos_diff_km"] = {
        "max": float(dpos_e[ke]), "jd_at_max": float(jd_d[ke]),
        "date_at_max": jd_str(float(jd_d[ke])),
        "rms": float(np.sqrt((dpos_e ** 2).mean()))}
    print(f"residuals done ({time.time() - t0:.0f}s)", flush=True)

    # ---------- J2000 状態差 ----------
    j2000 = []
    y0 = _y0
    n_all = len(gm)
    for i, key in enumerate(MAIN_KEYS):
        p_km, v_km_day = eph.state_ssb(mc.TARGET[key], EPOCH)
        my_p = y0[:3 * n_all].reshape(n_all, 3)[i]
        my_v = y0[3 * n_all:].reshape(n_all, 3)[i]
        dp = np.linalg.norm(my_p - p_km / AU_KM) * AU_KM
        dv = np.linalg.norm(my_v - v_km_day / AU_KM) * AU_KM  # km/day
        j2000.append({"body": API_NAME.get(key, key),
                      "dpos_km": float(dp),
                      "dvel_km_per_day": float(dv),
                      "dvel_m_per_s": float(dv * 1000.0 / 86400.0)})
    result["j2000_state_check"] = j2000

    # ---------- 2. 寄与分解 ----------
    decomp = []

    def decompose(jd_pk, key, my_e, my_t, de_e, de_t, my_ev, my_tv,
                  de_ev, de_tv, source):
        lam_mm = float(lon_of((my_t - my_e)[None, :])[0])
        lam_md = float(lon_of((de_t - my_e)[None, :])[0])
        lam_dm = float(lon_of((my_t - de_e)[None, :])[0])
        lam_dd = float(lon_of((de_t - de_e)[None, :])[0])
        total = float(mc.wrap_deg(lam_mm - lam_dd) * 3600.0)
        earth_part = float(mc.wrap_deg(lam_md - lam_dd) * 3600.0)
        target_part = float(mc.wrap_deg(lam_dm - lam_dd) * 3600.0)
        return {
            "body": API_NAME.get(key, key), "jd": float(jd_pk),
            "date": jd_str(float(jd_pk)), "peak_kind": source,
            "lam_myE_myT_deg": lam_mm, "lam_myE_deT_deg": lam_md,
            "lam_deE_myT_deg": lam_dm, "lam_deE_deT_deg": lam_dd,
            "total_arcsec": total,
            "earth_contribution_arcsec": earth_part,
            "target_contribution_arcsec": target_part,
            "cross_term_arcsec": total - earth_part - target_part,
            "earth_pos_diff_km": float(np.linalg.norm(my_e - de_e) * AU_KM),
            "target_pos_diff_km": float(np.linalg.norm(my_t - de_t) * AU_KM),
            "earth_vel_diff_km_day": float(np.linalg.norm(my_ev - de_ev) * AU_KM),
            "target_vel_diff_km_day": float(np.linalg.norm(my_tv - de_tv) * AU_KM),
        }

    for key in TARGET_KEYS:
        i = MAIN_KEYS.index(key)
        if key == "moon":
            jd_s, dl_s = jd_h, dlon_moon_h
        else:
            jd_s, dl_s = jd_d, dl_d[key]
        peaks = {}
        k_all = int(np.argmax(np.abs(dl_s)))
        peaks[float(jd_s[k_all])] = "overall"
        bounds = sorted(CENTURY_JD.items(), key=lambda kv: kv[1])
        for name, cjd in bounds:
            nxt = min([v for _n, v in bounds if v > cjd] + [END])
            sel = np.where((jd_s >= cjd) & (jd_s < nxt))[0]
            if len(sel):
                kk = sel[int(np.argmax(np.abs(dl_s[sel])))]
                peaks.setdefault(float(jd_s[kk]), f"century:{name}")
        for jd_pk, kind in sorted(peaks.items()):
            if key == "moon":
                ih = int(np.where(jd_h == jd_pk)[0][0])
                my_e, my_t = pos_h[ih, 0], pos_h[ih, 1]
                my_ev, my_tv = vel_h[ih, 0], vel_h[ih, 1]
                de_e, de_t = ref_h[ih, 0], ref_h[ih, 1]
            else:
                idd = int(np.where(jd_d == jd_pk)[0][0])
                my_e, my_t = pos_d[idd, EARTH_I], pos_d[idd, i]
                my_ev, my_tv = vel_d[idd, EARTH_I], vel_d[idd, i]
                de_e, de_t = ref_d[idd, EARTH_I], ref_d[idd, i]
            _pe, de_ev = de440_state_ssb(eph, "earth", jd_pk)
            _pt, de_tv = de440_state_ssb(eph, key, jd_pk)
            decomp.append(decompose(jd_pk, key, my_e, my_t, de_e, de_t,
                                    my_ev, my_tv, de_ev, de_tv, kind))
    result["decomposition"] = decomp
    print(f"decomposition done ({time.time() - t0:.0f}s)", flush=True)

    # ---------- 3a. 刻み対照 (ctrl) との差 ----------
    ct = merge_dir("states_ctrl", with_vel=False)
    assert np.array_equal(ct["jd_daily"], jd_d)
    assert np.array_equal(ct["jd_h6"], jd_h)
    dl_d_ctrl = dlon_series(ct["pos_daily"], ref_d)
    lon_ctrl_h = lon_of(ct["pos_h6"][:, 1] - ct["pos_h6"][:, 0])
    dlon_moon_h_ctrl = mc.wrap_deg(lon_ctrl_h - lon_de_h) * 3600.0
    ctrl_floor = {}
    for key in TARGET_KEYS:
        api = API_NAME.get(key, key)
        if key == "moon":
            diff = dlon_moon_h_ctrl - dlon_moon_h
        else:
            diff = dl_d_ctrl[key] - dl_d[key]
        ctrl_floor[api] = {
            "max_abs_arcsec": float(np.abs(diff).max()),
            "rms_arcsec": float(np.sqrt((diff ** 2).mean())),
            "signed_at_max_arcsec": float(diff[int(np.argmax(np.abs(diff)))])}
    result["floors"] = {"ctrl_maxstep0.4d_vs_main": ctrl_floor}
    print(f"ctrl floor done ({time.time() - t0:.0f}s)", flush=True)

    # ---------- 3b. 公開API (製品係数) との差 ----------
    data_dir = ROOT / "src" / "meijutsu_engine" / "astronomy" / "ephemeris" / "data"
    provider = NBodyEphemerisProvider(data_path=data_dir / "planets_v4.zip")
    data = provider._load()
    assert data is not None
    meta = data.meta
    prod_keys = ["sun", "mercury", "venus", "earth", "moon",
                 "mars_barycenter", "jupiter_barycenter",
                 "saturn_barycenter", "uranus_barycenter",
                 "neptune_barycenter", "pluto_barycenter"]
    api_pos = {}
    for key in prod_keys:
        arr = np.empty((len(jd_d), 3))
        for r, t in enumerate(jd_d):
            p, _v = data.state_ssb(key, float(t))
            arr[r] = p
        api_pos[key] = arr
        print(f"  api daily {key} ({time.time() - t0:.0f}s)", flush=True)
    api_pos_h = {}
    for key in ("earth", "moon"):
        arr = np.empty((len(jd_h), 3))
        for r, t in enumerate(jd_h):
            p, _v = data.state_ssb(key, float(t))
            arr[r] = p
        api_pos_h[key] = arr
        print(f"  api h6 {key} ({time.time() - t0:.0f}s)", flush=True)

    dl_d_api = {}
    for key in TARGET_KEYS:
        lon_api = lon_of(api_pos[key] - api_pos["earth"])
        i = MAIN_KEYS.index(key)
        lon_de = lon_of(ref_d[:, i] - ref_d[:, EARTH_I])
        dl_d_api[key] = mc.wrap_deg(lon_api - lon_de) * 3600.0
    lon_api_h = lon_of(api_pos_h["moon"] - api_pos_h["earth"])
    dlon_moon_h_api = mc.wrap_deg(lon_api_h - lon_de_h) * 3600.0

    api_floor = {}
    for key in TARGET_KEYS:
        api = API_NAME.get(key, key)
        if key == "moon":
            diff = dlon_moon_h_api - dlon_moon_h
            own = series_stats(jd_h, dlon_moon_h_api)
        else:
            diff = dl_d_api[key] - dl_d[key]
            own = series_stats(jd_d, dl_d_api[key])
        api_floor[api] = {
            "api_minus_integration_max_abs_arcsec": float(np.abs(diff).max()),
            "api_minus_integration_rms_arcsec": float(np.sqrt((diff ** 2).mean())),
            "api_vs_de440_max_abs_arcsec": own["max_abs_arcsec"]}
    result["floors"]["api_vs_integration"] = api_floor
    result["floors"]["interpolation_meta"] = meta.get(
        "interpolation_max_arcsec")
    print(f"api floor done ({time.time() - t0:.0f}s)", flush=True)

    # ---------- 3c. 月の平均の定義確認 ----------
    v4dir = NB / "v4"
    parts = []
    for tag in ("bwd", "fwd"):
        z = np.load(v4dir / f"moon_series_v4_{tag}.npz")
        parts.append((z["jd"], z["dlon"]))
    jd_g = np.concatenate([parts[0][0][parts[0][0] < EPOCH], parts[1][0]])
    dl_g = np.concatenate([parts[0][1][parts[0][0] < EPOCH], parts[1][1]])
    result["moon_mean_check"] = {
        "generation_series_v4": {
            "n": int(len(dl_g)),
            "mean_signed_arcsec": float(dl_g.mean()),
            "mean_abs_arcsec": float(np.abs(dl_g).mean()),
            "rms_arcsec": float(np.sqrt((dl_g ** 2).mean())),
            "note": "REPORT_V4.md の『平均 6.15 秒角』は mean_abs "
                    "(平均絶対値) であり、符号付き平均ではない "
                    "(BodyStats.mean は sum_abs/n の定義)"},
        "phase1_main_series": {
            "n": int(len(dlon_moon_h)),
            "mean_signed_arcsec": float(dlon_moon_h.mean()),
            "mean_abs_arcsec": float(np.abs(dlon_moon_h).mean()),
            "rms_arcsec": float(np.sqrt((dlon_moon_h ** 2).mean()))}}

    (HERE / "baseline_results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(f"ALL DONE ({time.time() - t0:.0f}s)", flush=True)
    for api, s in residuals.items():
        print(f"  {api:8s} max={s['max_abs_arcsec']:.4f} "
              f"rms={s['rms_arcsec']:.4f} peak {s['date_at_max']}", flush=True)


if __name__ == "__main__":
    main()
