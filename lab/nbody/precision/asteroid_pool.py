"""フェーズ3 (小惑星選定): 候補プールの構築。

公表 GM のある主帯天体を広く集め、感度測定の候補プールを作る。

GM の出典と優先順位 (inputs_v2/asteroids.json の来歴方針に倣う):
  1. SBDB phys-par の GM (探査機・連星系の現代的測定)
  2. Baer & Chesley 2017 Table 1 の Average (暦フィット)
  3. Carry 2012 (Planet. Space Sci. 73:98, arXiv:1203.4336) の
     平均質量 (tab-density.tex の M ± δM; tab-mass.tex に直接推定が
     ある天体に限る)。GM 換算には G = 6.67428e-20 km^3 kg^-1 s^-2
     (CODATA 2010) を使う。

プールの定義:
  - Carry の力学分類で MBA、かつ SBDB 要素で a ∈ [2.0, 4.3] au、
    q >= 1.6 au (主帯の範囲チェック。Carry 分類だけでは 624 Hektor
    のようなトロヤ群が混ざるため)
  - 採用 GM >= 0.30 km^3/s^2 (現行採用セットの最小 GM = 11
    Parthenope 0.3185 と同水準の下限。これ未満の個別効果は本測定の
    差分ノイズ床 (~0.003 秒角) 以下になる見込みで、帯質量としての
    集団効果は個別選定の対象外)
  - 現行の 30 天体 (採用24 + 除外6) は除く

出力: asteroid_pool.json (GM・出典・σ・Carry ランク・要素・
      生応答の SHA-256)、inputs/sbdb_pool/NNNN.json (SBDB 生応答)
"""
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
INPUTS = HERE / "inputs"
RAW = INPUTS / "sbdb_pool"
RAW.mkdir(parents=True, exist_ok=True)
CARRY_DIR = INPUTS / "carry2012"
G_KM = 6.67428e-20  # km^3 kg^-1 s^-2
GM_FLOOR = 0.30
ADOPTED30 = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
             20, 29, 31, 45, 48, 52, 65, 87, 88, 107, 324, 511, 532,
             704}
BC2017_FILE = (HERE.parent / "ephemeris_cache" / "inputs_v2"
               / "literature" / "baer_chesley_2017_table1_mrt.txt")
GMSUN_KM3_S2 = 1.3271244004127942e11


def parse_carry():
    """tab-density.tex の平均質量と tab-mass.tex の収録天体を返す。"""
    rows = {}
    for ln in (CARRY_DIR / "tab-density.tex").read_text().splitlines():
        parts = [p.strip() for p in ln.split("&")]
        if len(parts) < 21 or not re.fullmatch(r"\d+", parts[0] or ""):
            continue
        try:
            m_man = float(parts[5])
            dm_man = float(parts[6])
            exp = int(re.search(r"10\^{(\d+)}", parts[7]).group(1))
        except Exception:
            continue
        rank = parts[-1].replace("\\\\", "").strip()
        rows[int(parts[0])] = {
            "name": parts[1], "dyn": parts[2],
            "gm_km3_s2": m_man * 10 ** exp * G_KM,
            "gm_sigma_km3_s2": dm_man * 10 ** exp * G_KM,
            "density_rank": ("crossed" if "ding{55}" in rank else rank)}
    mass_objs = set()
    for ln in (CARRY_DIR / "tab-mass.tex").read_text().splitlines():
        m = re.match(r"\s*(\d+)\s*&", ln)
        if m and "E+" in ln:
            mass_objs.add(int(m.group(1)))
    return rows, mass_objs


def parse_bc2017():
    avg = {}
    for ln in BC2017_FILE.read_text().splitlines():
        p = ln.split()
        if len(p) >= 4 and p[1] == "Average":
            avg[int(p[0])] = {"gm_km3_s2": float(p[2]) * GMSUN_KM3_S2,
                              "gm_sigma_km3_s2": float(p[3])
                              * GMSUN_KM3_S2}
    return avg


def fetch_sbdb(number):
    cache = RAW / f"{number:04d}.json"
    if cache.exists():
        return json.loads(cache.read_text()), hashlib.sha256(
            cache.read_bytes()).hexdigest()
    url = ("https://ssd-api.jpl.nasa.gov/sbdb.api?"
           + urllib.parse.urlencode(
               {"sstr": str(number), "full-prec": "1", "phys-par": "1"}))
    req = urllib.request.Request(
        url, headers={"User-Agent": "meijutsu-engine-research/1.0"})
    last = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
            cache.write_bytes(raw)
            return json.loads(raw), hashlib.sha256(raw).hexdigest()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(5.0 * (attempt + 1))
    raise last


def sbdb_elements(resp):
    orb = resp["orbit"]
    el = {e["name"]: e for e in orb["elements"]}
    out = {"epoch_jd_tdb": float(orb["epoch"]),
           "a_au": float(el["a"]["value"]), "e": float(el["e"]["value"]),
           "i_deg": float(el["i"]["value"]),
           "Omega_deg": float(el["om"]["value"]),
           "omega_deg": float(el["w"]["value"]),
           "M_deg": float(el["ma"]["value"]),
           "sigma": {k: (float(el[k]["sigma"]) if el[k].get("sigma")
                         else None)
                     for k in ("a", "e", "i", "om", "w", "ma")}}
    return out


def sbdb_gm(resp):
    for p in resp.get("phys_par", []):
        if p.get("name") == "GM":
            return float(p["value"]), p.get("ref")
    return None, None


def main():
    carry, mass_objs = parse_carry()
    bc = parse_bc2017()
    # まず Carry で候補を立て、SBDB 要素で主帯チェックをする
    prelim = {}
    for num, v in carry.items():
        if v["dyn"] != "MBA" or num not in mass_objs:
            continue
        if num in ADOPTED30:
            continue
        prelim[num] = v
    print(f"carry prelim: {len(prelim)}", flush=True)

    pool, dropped = [], []
    for num in sorted(prelim):
        v = prelim[num]
        resp, sha = fetch_sbdb(num)
        el = sbdb_elements(resp)
        gm_sbdb, gm_ref = sbdb_gm(resp)
        q = el["a_au"] * (1.0 - el["e"])
        entry = {"number": num, "name": v["name"],
                 "carry": {"gm_km3_s2": v["gm_km3_s2"],
                           "gm_sigma_km3_s2": v["gm_sigma_km3_s2"],
                           "density_rank": v["density_rank"]},
                 "bc2017": bc.get(num),
                 "sbdb_gm_km3_s2": gm_sbdb, "sbdb_gm_ref": gm_ref,
                 "elements": el, "sbdb_sha256": sha}
        # GM の優先順位: SBDB > BC2017 > Carry
        if gm_sbdb is not None:
            entry["gm_km3_s2"] = gm_sbdb
            entry["gm_source"] = f"SBDB phys-par ({gm_ref})"
            entry["gm_sigma_km3_s2"] = None
        elif num in bc:
            entry["gm_km3_s2"] = bc[num]["gm_km3_s2"]
            entry["gm_source"] = "Baer & Chesley 2017 Table 1 Average"
            entry["gm_sigma_km3_s2"] = bc[num]["gm_sigma_km3_s2"]
        else:
            entry["gm_km3_s2"] = v["gm_km3_s2"]
            entry["gm_source"] = "Carry 2012 average"
            entry["gm_sigma_km3_s2"] = v["gm_sigma_km3_s2"]
        if not (2.0 <= el["a_au"] <= 4.3 and q >= 1.6):
            entry["drop_reason"] = (f"not main belt by SBDB elements: "
                                    f"a={el['a_au']:.3f} q={q:.3f}")
            dropped.append(entry)
        elif entry["gm_km3_s2"] < GM_FLOOR:
            entry["drop_reason"] = f"GM < {GM_FLOOR} floor"
            dropped.append(entry)
        else:
            pool.append(entry)
        print(f"  {num:5d} {v['name']:16s} gm={entry['gm_km3_s2']:7.3f} "
              f"({entry['gm_source'][:28]}) a={el['a_au']:.3f} q={q:.3f}"
              f"{' DROP' if 'drop_reason' in entry else ''}", flush=True)
        time.sleep(0.3)

    out = {"definition": {
               "gm_floor_km3_s2": GM_FLOOR,
               "main_belt_check": "SBDB elements: 2.0<=a<=4.3 au, q>=1.6 au",
               "gm_priority": "SBDB phys-par > Baer & Chesley 2017 "
                              "Average > Carry 2012 average",
               "carry_G": "6.67428e-20 km^3 kg^-1 s^-2 (CODATA 2010)",
               "excluded_adopted30": sorted(ADOPTED30)},
           "pool": pool, "dropped": dropped}
    (HERE / "asteroid_pool.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(f"pool: {len(pool)}, dropped: {len(dropped)}", flush=True)
    for d in dropped:
        print("  dropped", d["number"], d["name"], d["drop_reason"],
              flush=True)


if __name__ == "__main__":
    main()
