"""M3 用の次数 5・6 重力場係数の抽出と検証。

GMAT 配布の .cof ファイル (完全正規化係数) を読み、非正規化値へ
変換して、次数 2〜4 が既存の正本 (月の dynamics2.MOON_COEFFS_UNNORM、
地球の inputs_v2/gravity.json の EGM96 採用値) と一致することを
確認したうえで、次数 5・6 を moon_m3_coeffs.json へ書き出す。

出典:
  月: GRGM900C (NASA GSFC、GRAIL) — ephemeris_cache/inputs_v2/gmat/
      grgm900c.cof (GMAT 配布、Apache-2.0 リポジトリ;  underlying model
      は米国政府著作物)
  地球: EGM96 (NGA / NASA GSFC、米国政府著作物) — 同ディレクトリの
      earth_EGM96.cof (GMAT 配布)。現行テーブル (dynamics2) の
      IERS 優先項以外はこの EGM96 が補填元であり、次数 5・6 も
      同一モデルで揃える。

非正規化の変換 (M1 で照合済みの規約):
  C_unnorm = Cbar * N_nm,
  N_nm = sqrt( (2n+1) * (2 - delta_m0) * (n-m)! / (n+m)! )
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402

GMAT_DIR = LAB / "ephemeris_cache" / "inputs_v2" / "gmat"
FLOAT_RE = re.compile(r"[-+]?\d+\.\d+(?:[Ee][-+]?\d+)?")


def parse_cof(path):
    """GMAT .cof の RECOEF 行を {(n, m): (Cbar, Sbar)} で返す。"""
    out = {}
    for line in path.read_text().splitlines():
        if not line.startswith("RECOEF"):
            continue
        rest = line[len("RECOEF"):]
        ints = re.findall(r"\d+", rest.split(".")[0])  # n, m は先頭の整数
        # n, m は小数点より前に現れる整数 2 つ
        head = rest[:rest.index(".")] if "." in rest else rest
        nm = [int(t) for t in re.findall(r"\d+", head)]
        n, m = nm[0], nm[1]
        vals = [float(v) for v in FLOAT_RE.findall(rest)]
        cbar = vals[0]
        sbar = vals[1] if len(vals) > 1 else 0.0
        out[(n, m)] = (cbar, sbar)
    return out


def norm_factor(n, m):
    delta = 1.0 if m == 0 else 0.0
    return math.sqrt((2 * n + 1) * (2.0 - delta)
                     * math.factorial(n - m) / math.factorial(n + m))


def unnormalize(normed, nmax=6):
    out = {}
    for (n, m), (cb, sb) in normed.items():
        if n > nmax:
            continue
        f = norm_factor(n, m)
        out[(n, m)] = (cb * f, sb * f)
    return out


def rel_diff(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1e-300)


def main():
    moon_normed = parse_cof(GMAT_DIR / "grgm900c.cof")
    earth_normed = parse_cof(GMAT_DIR / "earth_EGM96.cof")
    moon_un = unnormalize(moon_normed)
    earth_un = unnormalize(earth_normed)

    report = {"verification": {}, "coefficients": {}}

    # --- 月: 次数 2〜4 の全項を dynamics2 の正本と照合 ---
    worst = 0.0
    for (n, m), (c, s) in sorted(d2.MOON_COEFFS_UNNORM.items()):
        cc, ss = moon_un[(n, m)]
        worst = max(worst, rel_diff(cc, c), rel_diff(ss, s))
    report["verification"]["moon_deg2_4_vs_dynamics2_max_rel"] = worst

    # --- 地球: 次数 2〜4 を gravity.json の EGM96 採用値と照合 ---
    grav = json.loads((LAB / "inputs_v2" / "gravity.json").read_text())
    egm96_json = {}
    for e in grav["earth"]["adopted_file_set"]["coefficients_to_degree_4"]:
        egm96_json[(e["n"], e["m"])] = (e["C_unnormalized"],
                                        e["S_unnormalized"])
    worst_e = 0.0
    for (n, m), (c, s) in sorted(egm96_json.items()):
        cc, ss = earth_un[(n, m)]
        worst_e = max(worst_e, rel_diff(cc, c), rel_diff(ss, s))
    report["verification"]["earth_deg2_4_vs_egm96json_max_rel"] = worst_e

    # --- 次数 5・6 の書き出し ---
    for name, un in (("earth_egm96", earth_un), ("moon_grgm900c", moon_un)):
        d = {}
        for n in (5, 6):
            for m in range(0, n + 1):
                c, s = un[(n, m)]
                d[f"{n},{m}"] = [c, s]
        report["coefficients"][name] = d

    (HERE / "moon_m3_coeffs.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report["verification"], indent=1))
    print("moon (5,0),(6,0) unnorm:",
          moon_un[(5, 0)], moon_un[(6, 0)])
    print("earth (5,0),(6,0) unnorm:",
          earth_un[(5, 0)], earth_un[(6, 0)])


if __name__ == "__main__":
    main()
