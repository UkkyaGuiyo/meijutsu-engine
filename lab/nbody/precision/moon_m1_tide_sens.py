"""M1 補助: 月潮汐の大きさの感度測定 (重複計上の文脈付け)。

全項場 (moon_zonal_only=False)・条件A・JIT で 62 年順方向を
月潮汐あり (k2=0.024116) / なし (k2=0) で積分し、Δλ の差を測る。
月潮汐全体の寄与が分かれば、静的等価の重なり (F 項、静的 C22 の
約 0.2%) の黄経影響の上限を見積もれる。

実行: rhs_jit/.venv の python。出力: moon_m1_tide_sens_results.json
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from moon_run_lib import run_moon_series, series_stats  # noqa: E402

SPAN = 22645.0  # 62 年 (実験2と同一窓)


def main():
    out = {}
    series = {}
    for tag, k2 in (("tide_on", None), ("tide_off", 0.0)):
        r = run_moon_series(tau_e=641.6, tau_m=0.0, sign=+1,
                            span_days=SPAN, grid=0.25,
                            moon_zonal_only=False, moon_k2=k2,
                            progress=True)
        out[tag] = {**series_stats(r["jd"], r["dlon"], r["dpos_km"]),
                    "steps": r["steps"], "seconds": round(r["seconds"], 1)}
        series[tag] = r["dlon"]
        print(tag, out[tag], flush=True)
    diff = series["tide_on"] - series["tide_off"]
    out["tide_effect_on_dlon"] = {
        "max_abs_arcsec": float(np.abs(diff).max()),
        "end_arcsec": float(diff[-1]),
        "rms_arcsec": float(np.sqrt((diff ** 2).mean()))}
    np.savez(HERE / "moon_m1_tide_sens_series.npz",
             jd=None, on=series["tide_on"], off=series["tide_off"])
    (HERE / "moon_m1_tide_sens_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
