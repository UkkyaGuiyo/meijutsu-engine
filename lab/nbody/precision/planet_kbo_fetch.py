"""フェーズ2 (惑星側) 用の個別 KBO 入力取得。

個別 KBO の同定方針 (出典と判断の記録は planet_kbo_inputs.json):
- DE440 の MA8001..MA8030 と天体の対応表は公開資料に存在しない
  (Park et al. 2021 AJ 161:105、DE440 .bsp コメント、header.440、
  gm_de440.tpc、Pitjeva & Pitjev 2018 の2論文を確認済み)。
- そこで個別天体は「衛星の運動から質量が測定され公表されている
  TNO 10 天体」(Pitjeva & Pitjev 2018, Celest. Mech. Dyn. Astr.
  130:57, Table 1/3 — DE440 が個別 KBO 質量の出典とした論文) に
  限定する。冥王星系は既存モデルの主天体として既に含まれる。
- GM は、DE440 header.440 の値と Pitjeva の公表値 (不確かさ付き)
  が一意に対応する 6 天体については header 値を採用し、残り
  4 天体は Pitjeva の中心値を DE440 の GM_earth で換算する。
- 元期状態は JPL HORIZONS の軌道解を J2000.0 (JD 2451545.0 TDB)
  で取得する (SSB 原点、ICRF 赤道座標)。

出力: planet_kbo_ic.npz (y0 追加分・gm)、planet_kbo_inputs.json、
       inputs/horizons_<name>.txt (生応答)
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
INPUTS = HERE / "inputs"
INPUTS.mkdir(exist_ok=True)

AU_KM = 149597870.700
DAY_S = 86400.0
GM_EARTH_DE440 = 398600.435507  # header.440 の GM3 (km^3/s^2)

# name, horizons command, gm_km3_s2, gm_source
BODIES = [
    ("eris", "136199", 1114.688287,
     "DE440 header.440 MA8001 (Pitjeva 27.96e-4 Mearth=1114.48±13.15 と整合)"),
    ("haumea", "136108", 267.370676,
     "DE440 header.440 MA8002 (Pitjeva 6.708e-4=267.39±2.67 と整合)"),
    ("makemake", "136472", 153.913865,
     "DE440 header.440 MA8004 (Pitjeva 4.35±0.84e-4 の範囲内の唯一の header 値)"),
    ("gonggong", "225088", 6.3e-4 * GM_EARTH_DE440,
     "Pitjeva & Pitjev 2018 Table 1: (6.3±4.5)e-4 Mearth (header 対応は一意でない)"),
    ("quaoar", "50000", 1.67e-4 * GM_EARTH_DE440,
     "Pitjeva & Pitjev 2018 Table 1: (1.67±0.17)e-4 Mearth (MA8003/MA8005 が Sedna と競合)"),
    ("orcus", "90482", 42.200836,
     "DE440 header.440 MA8007 (Pitjeva 1.0589e-4=42.21±0.33 と整合)"),
    ("az84", "208996", 0.69e-4 * GM_EARTH_DE440,
     "Pitjeva & Pitjev 2018 Table 1: (0.69±0.33)e-4 Mearth (header 対応は一意でない)"),
    ("salacia", "120347", 0.733e-4 * GM_EARTH_DE440,
     "Pitjeva & Pitjev 2018 Table 1: (0.733±0.027)e-4 Mearth (MA8021=29.204 と 0.06% で一致するが一意でないため公表値を採用)"),
    ("varda", "174567", 17.785948,
     "DE440 header.440 MA8012 (Pitjeva 0.446e-4=17.77±0.44 と整合)"),
    ("ux25", "55637", 8.343412,
     "DE440 header.440 MA8009 (Pitjeva 0.2093e-4=8.343±0.199 と整合)"),
]


def fetch_horizons(command: str) -> str:
    params = {
        "format": "text", "COMMAND": f"'{command}'", "OBJ_DATA": "'NO'",
        "MAKE_EPHEM": "'YES'", "EPHEM_TYPE": "'VECTORS'",
        "CENTER": "'500@0'", "START_TIME": "'JD2451545.0'",
        "STOP_TIME": "'JD2451545.5'", "STEP_SIZE": "'1d'",
        "OUT_UNITS": "'KM-S'", "REF_SYSTEM": "'J2000'",
        "REF_PLANE": "'FRAME'", "VEC_TABLE": "'2'", "CSV_FORMAT": "'YES'",
    }
    url = ("https://ssd.jpl.nasa.gov/api/horizons.api?"
           + urllib.parse.urlencode(params))
    req = urllib.request.Request(
        url, headers={"User-Agent": "meijutsu-engine-research/1.0"})
    last = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001 - 接続切断等はリトライする
            last = e
            time.sleep(5.0 * (attempt + 1))
    raise last


def parse_state(txt: str):
    """$$SOE..$$EOE の CSV 行から (pos_km, vel_km_s, frame_line) を返す。"""
    frame = None
    for line in txt.splitlines():
        if "Reference frame" in line:
            frame = line.strip()
    soe = txt.index("$$SOE")
    eoe = txt.index("$$EOE")
    rows = [ln.strip() for ln in txt[soe:eoe].splitlines()
            if ln.strip() and not ln.startswith("$$")]
    parts = rows[0].split(",")
    # CSV: JDTDB, CalendarDate, X, Y, Z, VX, VY, VZ, ...
    pos = np.array([float(parts[i]) for i in (2, 3, 4)])
    vel = np.array([float(parts[i]) for i in (5, 6, 7)])
    return pos, vel, frame


def main():
    names, gm_km, pos_au, vel_au_day = [], [], [], []
    meta = {"bodies": [], "gm_earth_de440_km3_s2": GM_EARTH_DE440,
            "epoch": "JD 2451545.0 TDB (J2000.0)",
            "frame": "SSB, ICRF (J2000 equatorial) — HORIZONS REF_PLANE=FRAME",
            "retrieved": "2026-12-07"}
    for name, cmd, gm, src in BODIES:
        cache = INPUTS / f"horizons_{name}.txt"
        if cache.exists() and "$$SOE" in cache.read_text():
            txt = cache.read_text()
        else:
            txt = fetch_horizons(cmd)
            cache.write_text(txt)
        p_km, v_km_s, frame = parse_state(txt)
        src_line = ""
        for line in txt.splitlines():
            if "Target body name" in line:
                src_line = line.strip()
        names.append(name)
        gm_km.append(gm)
        pos_au.append(p_km / AU_KM)
        vel_au_day.append(v_km_s * DAY_S / AU_KM)
        meta["bodies"].append({
            "name": name, "horizons_command": cmd,
            "horizons_target_line": src_line, "reference_frame_line": frame,
            "gm_km3_s2": gm, "gm_source": src,
            "pos_km": p_km.tolist(), "vel_km_s": v_km_s.tolist()})
        print(f"{name:9s} gm={gm:10.3f} frame={frame} "
              f"r={np.linalg.norm(p_km)/AU_KM:.2f} au", flush=True)
        time.sleep(1.0)
    gm_km = np.array(gm_km)
    pos = np.array(pos_au)
    vel = np.array(vel_au_day)
    y = np.concatenate([pos.ravel(), vel.ravel()])
    gm = gm_km * DAY_S ** 2 / AU_KM ** 3
    np.savez(HERE / "planet_kbo_ic.npz", y=y, gm=gm, gm_km=gm_km,
             names=np.array(names))
    hdr = json.loads((HERE / "planet_de440_header_constants.json")
                     .read_text())
    conv = AU_KM ** 3 / DAY_S ** 2  # AU^3/day^2 -> km^3/s^2
    de440_ind_total = float(sum(
        hdr["kbo_individual_gm_au3_day2"].values())) * conv
    de440_ring_total = float(sum(
        hdr["kbo_ring_gm_au3_day2"].values())) * conv
    meta["mass_accounting_km3_s2"] = {
        "de440_individual_30_total": de440_ind_total,
        "adopted_individual_10_total": float(gm_km.sum()),
        "de440_ring_36_total": de440_ring_total,
        "de440_kbo_total_excl_pluto": de440_ind_total + de440_ring_total,
        "pluto_system_in_existing_model": 975.5,
        "note": ("採用した10天体は DE440 個別質量の "
                 f"{100.0*gm_km.sum()/de440_ind_total:.1f}% を占める。"
                 "残り20天体 (直径・密度からの推定質量) は DE440 内の"
                 "対応と Pitjeva 側の個別値の双方が未公表のため未収録。"),
    }
    (HERE / "planet_kbo_inputs.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1))
    print(json.dumps(meta["mass_accounting_km3_s2"],
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
