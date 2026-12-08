"""作業1: 月の出力経路の確認 (E.L.I.S. の訂正2への回答)。

同一時刻で次の 3 者の地心黄経を比較する:
  (a) 積分器が保持する地球‐月相対状態 r から得る黄経
      (35 天体系、条件A + JIT 右辺で J2000 から両方向へ積分し、
      b 状態の月のスロット = r そのものを使う)
  (b) 保存済み Chebyshev 係数 (製品データ v4) から復元した
      月 SSB 位置 − 地球 SSB 位置による黄経
  (c) 公開 API (NBodyEphemerisProvider) の黄経

併せて切り分けの実験を 2 つ行う:
  (d) 非対称な置換: 月は積分器の SSB 復元、地球だけ DE440 に
      置き換えた黄経。フェーズ1の寄与分解で現れた「地球 SSB 誤差の
      角度レバー」が、この非対称な経路でのみ現れることを示す。
  (e) 共通並進の不変性: (b) の両位置へ同一の並進ベクトルを加えても
      黄経が変わらないこと (浮動小数点水準) を数値で示す。

出力: moon_path_results.json と標準出力の表。
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fit_common as fc  # noqa: E402

LAB = fc.LAB
ROOT = fc.ROOT
sys.path.insert(0, str(LAB / "moon_diag"))
import exp1_relative as e1  # noqa: E402
import moon_common as mc  # noqa: E402
import final_run  # noqa: E402
from rhs_jit import build_rhs_b_jit  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.datafile import (  # noqa: E402
    EphemerisData)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH, RANGE_END_JD_TDB as END,
    RANGE_START_JD_TDB as START)
from meijutsu_engine.astronomy.ephemeris.provider import (  # noqa: E402
    NBodyEphemerisProvider)

DATA_ZIP = ROOT / "src/meijutsu_engine/astronomy/ephemeris/data/planets_v4.zip"


def lon_of(rel):
    lon, _lat = mc.ecliptic_lonlat(np.atleast_2d(rel))
    return lon


def main():
    y0, gm, eph = final_run.load_y0()
    n = len(gm)
    rhs = build_rhs_b_jit(gm, final_run.CFG)
    yb0 = e1.to_b_state(y0, gm)
    gm_e, gm_m = gm[fc.EARTH_I], gm[fc.MOON_I]
    fe, fm = gm_e / (gm_e + gm_m), gm_m / (gm_e + gm_m)

    # 疎なサンプル時刻: 20 年刻み + 元期 + フェーズ1でピークが出た
    # 1801-04-05 (JD 2378956.0)
    jds = list(np.arange(START, END, 7305.0)) + [EPOCH, 2378956.0]
    jds = np.array(sorted(set(float(j) for j in jds)))
    offsets = jds - EPOCH

    series = fc.integrate_series(rhs, yb0, offsets)
    pos_b = series[:, :3 * n].reshape(-1, n, 3)
    r_rel = pos_b[:, fc.MOON_I]                       # (a) の相対状態
    bary = pos_b[:, fc.EARTH_I]
    moon_ssb_int = bary + fe * r_rel                  # 積分器の月 SSB
    earth_ssb_int = bary - fm * r_rel                 # 積分器の地球 SSB

    data = EphemerisData(DATA_ZIP)
    provider = NBodyEphemerisProvider(DATA_ZIP)

    rows = []
    for k, jd in enumerate(jds):
        # (a) 相対状態そのもの
        lon_a = float(lon_of(r_rel[k])[0])
        # (a') 積分器の SSB 復元同士の差 (代数的に r と同一のはず)
        lon_a2 = float(lon_of(moon_ssb_int[k] - earth_ssb_int[k])[0])
        # (b) Chebyshev 係数から復元
        pm, _ = data.state_ssb("moon", float(jd))
        pe, _ = data.state_ssb("earth", float(jd))
        pm = np.array(pm); pe = np.array(pe)
        lon_b = float(lon_of(pm - pe)[0])
        # (c) 公開 API
        lon_c = provider.body_position(float(jd), "moon").longitude
        # (d) 非対称置換 (地球だけ DE440)
        pe_ref = mc.de440_ssb(eph, "earth", np.array([jd]))[0]
        pm_ref = mc.de440_ssb(eph, "moon", np.array([jd]))[0]
        lon_d = float(lon_of(moon_ssb_int[k] - pe_ref)[0])
        lon_ref = float(lon_of(pm_ref - pe_ref)[0])
        # (e) 共通並進 (1000, -500, 250) km を両方へ
        tvec = np.array([1000.0, -500.0, 250.0]) / AU_KM
        lon_b_shift = float(lon_of((pm + tvec) - (pe + tvec))[0])

        def d_arcsec(x, y):
            return float(mc.wrap_deg(np.array([x - y]))[0] * 3600.0)

        rows.append({
            "jd": float(jd),
            "a_minus_b_arcsec": d_arcsec(lon_a, lon_b),
            "a_minus_c_arcsec": d_arcsec(lon_a, lon_c),
            "b_minus_c_arcsec": d_arcsec(lon_b, lon_c),
            "a_minus_a2_arcsec": d_arcsec(lon_a, lon_a2),
            "rel_diff_km": float(np.linalg.norm(r_rel[k] - (pm - pe)) * AU_KM),
            "d_minus_a_arcsec": d_arcsec(lon_d, lon_a),
            "a_minus_de440_arcsec": d_arcsec(lon_a, lon_ref),
            "common_translation_shift_arcsec": d_arcsec(lon_b_shift, lon_b),
        })
        print(f"JD {jd:.1f}: a-b={rows[-1]['a_minus_b_arcsec']:+.4f}\" "
              f"a-c={rows[-1]['a_minus_c_arcsec']:+.4f}\" "
              f"|r-cheb|={rows[-1]['rel_diff_km']:.2f} km "
              f"d-a={rows[-1]['d_minus_a_arcsec']:+.2f}\" "
              f"a-DE440={rows[-1]['a_minus_de440_arcsec']:+.2f}\"",
              flush=True)

    def mx(key):
        return float(np.max(np.abs([r[key] for r in rows])))

    summary = {
        "n_epochs": len(rows),
        "max_abs_a_minus_b_arcsec": mx("a_minus_b_arcsec"),
        "max_abs_a_minus_c_arcsec": mx("a_minus_c_arcsec"),
        "max_abs_b_minus_c_arcsec": mx("b_minus_c_arcsec"),
        "max_abs_a_minus_a2_arcsec": mx("a_minus_a2_arcsec"),
        "max_rel_diff_km": mx("rel_diff_km"),
        "max_abs_d_minus_a_arcsec": mx("d_minus_a_arcsec"),
        "max_abs_common_translation_shift_arcsec":
            mx("common_translation_shift_arcsec"),
        "max_abs_a_minus_de440_arcsec": mx("a_minus_de440_arcsec"),
        "rows": rows,
    }
    (HERE / "moon_path_results.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"},
                     indent=1))


if __name__ == "__main__":
    main()
