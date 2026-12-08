"""DE440 header.440 (JPL SSD 公式配布) の GROUP 1040/1041 を整列し、
太陽 J2・角運動量関連定数と KBO (MA8xxx) の GM を抽出する。

出典: https://ssd.jpl.nasa.gov/ftp/eph/planets/ascii/de440/header.440
単位: GM は AU^3/day^2 (DE ヘッダの慣例)。
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
text = (HERE / "inputs" / "header.440").read_text()

# GROUP 1040: 定数名 (645 個)
g1040 = text.split("GROUP   1040")[1].split("GROUP   1041")[0]
first_num = re.search(r"\n\s*645\s*\n", g1040)
names = g1040[first_num.end():].split()
assert len(names) == 645, len(names)

# GROUP 1041: 値 (645 個、Fortran D 指数)
g1041 = text.split("GROUP   1041")[1]
tokens = re.findall(r"[-+]?\d+\.\d+(?:[DEde][-+]?\d+)?", g1041)
values = [float(t.replace("D", "E").replace("d", "e")) for t in tokens]
assert len(values) == 645, len(values)

const = dict(zip(names, values))

# アンカーで整列を検証
assert const["CLIGHT"] == 299792.458
assert abs(const["AU"] - 149597870.7) < 1e-6
assert abs(const["GMS"] - 2.95912208284119561e-4) < 1e-18
assert abs(const["RE"] - 6378.1366) < 1e-9
assert abs(const["J2E"] - 1.08262539e-3) < 1e-11

out = {
    "source": "JPL SSD DE440 header.440 (GROUP 1040/1041)",
    "sun": {k: const[k] for k in
            ("ASUN", "J2SUN", "J3SUN", "J4SUN", "MOISUN", "OMGSUN")},
    "kbo_individual_gm_au3_day2": {
        f"MA{8000 + i}": const[f"MA{8000 + i}"] for i in range(1, 31)},
    "kbo_ring_gm_au3_day2": {
        f"MA{8200 + i}": const[f"MA{8200 + i}"] for i in range(1, 37)},
}
(HERE / "planet_de440_header_constants.json").write_text(
    json.dumps(out, indent=1))
print(json.dumps(out["sun"], indent=1))
kbo = list(out["kbo_individual_gm_au3_day2"].values())
ring = list(out["kbo_ring_gm_au3_day2"].values())
DAY = 86400.0
AU_KM = 149597870.7
conv = AU_KM ** 3 / DAY ** 2  # AU^3/day^2 -> km^3/s^2
print("KBO individual GM [km^3/s^2]:")
for i, v in enumerate(kbo, 1):
    print(f"  MA{8000 + i}: {v * conv:12.5f}")
print(f"  sum = {sum(kbo) * conv:.5f} km^3/s^2 "
      f"({sum(kbo) / const['GMS']:.4e} GMS)")
print("ring per-point GM [km^3/s^2]:", [round(v * conv, 6) for v in ring[:3]],
      "... unique:", len(set(ring)))
print(f"ring total = {sum(ring) * conv:.5f} km^3/s^2 "
      f"({sum(ring) / const['GMS']:.4e} GMS)")
print(f"J2SUN = {const['J2SUN']:.6e}, ASUN = {const['ASUN']}, "
      f"MOISUN = {const['MOISUN']}, OMGSUN = {const['OMGSUN']} rad/day")
