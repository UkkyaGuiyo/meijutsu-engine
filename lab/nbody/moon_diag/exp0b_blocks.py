"""実験0 追補: 力ブロックの分離を正した運動量監査。

dynamics2.accelerations2 は eih=False のとき内部で v1 簡約 1PN
(pn=True) を使うため、ニュートン (pn=False) との差し引きでは
ブロックを分離できない (簡約 1PN は運動量を厳密に保存しない)。
ここでは base (全ブロック off, eih=False) との差で各ブロックを
分離し、Σ gm_i a_i = 0 と配線を照合する。
"""
import json
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
DIAG = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)

OUT = {}
eph = mc.De440(str(mc.CACHE / "de440.bsp"))
gm = mc.load_gm()
y0 = mc.load_initial_state(eph)
n = len(mc.KEYS)
pos, vel = y0[:3 * n].reshape(n, 3), y0[3 * n:].reshape(n, 3)
jd = EPOCH

base = dynamics2.accelerations2(
    pos, vel, gm, jd,
    ModelConfig(eih=False, earth_field_degree=0, moon_field_degree=0,
                tides=False))


def isolate(cfg, label):
    acc = dynamics2.accelerations2(pos, vel, gm, jd, cfg) - base
    mom = (gm[:, None] * acc).sum(axis=0)
    scale = float(np.abs(gm[:, None] * acc).sum())
    OUT[label] = {
        "sum_gm_a_norm": float(np.linalg.norm(mom)),
        "relative_to_abs_sum": float(np.linalg.norm(mom) / scale),
        "max_abs_acc": float(np.abs(acc).max()),
    }
    return acc


acc_ef = isolate(ModelConfig(eih=False, earth_field_degree=4,
                             moon_field_degree=0, tides=False),
                 "earth_field")
acc_mf = isolate(ModelConfig(eih=False, earth_field_degree=0,
                             moon_field_degree=4, tides=False,
                             moon_zonal_only=False),
                 "moon_field_full")
acc_mz = isolate(ModelConfig(eih=False, earth_field_degree=0,
                             moon_field_degree=4, tides=False,
                             moon_zonal_only=True),
                 "moon_field_zonal")
acc_td = isolate(ModelConfig(eih=False, earth_field_degree=0,
                             moon_field_degree=0, tides=True,
                             tau_e_seconds=641.6, tau_m_seconds=0.0),
                 "tides_final")

# 配線照合 (地球場 → 月): 直接評価と一致するか
m_e = dynamics2.earth_rotation_matrix(jd)
ae = dynamics2.EARTH_AE_KM / AU_KM
a_direct = m_e.T @ dynamics2.harmonic_acceleration(
    m_e @ (pos[mc.MOON_I] - pos[mc.EARTH_I]), gm[mc.EARTH_I], ae,
    dynamics2.EARTH_COEFFS_UNNORM, 4)
OUT["earth_field_wiring_moon_absdiff"] = float(
    np.linalg.norm(acc_ef[mc.MOON_I] - a_direct))
OUT["earth_field_moon_acc_norm"] = float(np.linalg.norm(a_direct))

# 配線照合 (月場 → 地球): 直接評価と一致するか
m_m = dynamics2.moon_rotation_matrix(jd)
ae_m = dynamics2.MOON_AE_KM / AU_KM
a_direct_m = m_m.T @ dynamics2.harmonic_acceleration(
    m_m @ (pos[mc.EARTH_I] - pos[mc.MOON_I]), gm[mc.MOON_I], ae_m,
    dynamics2.MOON_COEFFS_UNNORM, 4)
OUT["moon_field_wiring_earth_absdiff"] = float(
    np.linalg.norm(acc_mf[mc.EARTH_I] - a_direct_m))
OUT["moon_field_earth_acc_norm"] = float(np.linalg.norm(a_direct_m))

# 反作用の個別照合: 地球場ブロックで地球が受ける加速度が
# -(gm_target/gm_E) * a_target (target=月,太陽) の和と一致するか
pred_e = -(gm[mc.MOON_I] / gm[mc.EARTH_I]) * acc_ef[mc.MOON_I]
sun_i = mc.KEYS.index("sun")
pred_e += -(gm[sun_i] / gm[mc.EARTH_I]) * acc_ef[sun_i]
OUT["earth_field_reaction_absdiff"] = float(
    np.linalg.norm(acc_ef[mc.EARTH_I] - pred_e))

(DIAG / "exp0b_results.json").write_text(
    json.dumps(OUT, ensure_ascii=False, indent=1))
print(json.dumps(OUT, ensure_ascii=False, indent=1))
