"""τ_E 較正の第 2 反復: τ=641.6 秒で ṅ_tidal を実測し直す。

第 1 反復 (calibrate_tau.py): τ* = 637.35 秒で ṅ_tidal = −25.647
(目標 −25.82、帯域 −26.0〜−25.7 のわずかに外)。線形補正した
τ = 637.35 × 25.82/25.647 = 641.6 秒で再測定する。
τ=0 の ṅ は tau_calibration.json の値を再利用する。
"""
import json
from pathlib import Path

import numpy as np

import moon_common as mc
from calibrate_tau import run_ndot

LAB = Path(__file__).resolve().parent
TAU2 = 641.6


def main():
    prev = json.loads((LAB / "tau_calibration.json").read_text())
    ndot_0 = prev["ndot_tau0"]
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    ndot_2, _ = run_ndot(eph, gm, y0, TAU2)
    tidal = ndot_2 - ndot_0
    print(f"tau={TAU2}: ndot_total={ndot_2:.4f} ndot_tidal={tidal:.4f}",
          flush=True)
    prev["tau_iter2_seconds"] = TAU2
    prev["ndot_tau_iter2"] = ndot_2
    prev["ndot_tidal_iter2"] = tidal
    prev["tau_final_seconds"] = TAU2
    (LAB / "tau_calibration.json").write_text(
        json.dumps(prev, ensure_ascii=False, indent=1))
    print("updated tau_calibration.json", flush=True)


if __name__ == "__main__":
    main()
