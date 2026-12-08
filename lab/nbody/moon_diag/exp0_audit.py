"""実験0: 前提の照合 (J2000.0 残差 + GM 照合 + 力ブロックの実装監査)。

- 初期状態 (11 天体・35 天体) の再センタリング量と、J2000.0 における
  地心月状態 (自前 y0) vs DE440 直接値の残差。
- GM: model.GM_KM3_S2 を gm_de440.tpc の実ファイルと照合し、
  地球+月の合計と BODY3_GM (地球‐月重心) の一致、EMRAT を確認。
- 力ブロック監査 (数値): 地球重力場・月重力場・潮汐の各ブロックに
  ついて Σ_i gm_i * a_i = 0 (運動量保存 = 反作用の実装確認) を、
  ニュートン重力を差し引いて単独評価する。潮汐カーネルは閉形式と照合。
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
DIAG = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(ROOT / "src"))

import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics, dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, DAY_S, EPOCH_JD_TDB as EPOCH, GM_KM3_S2)

OUT = {}


def parse_tpc():
    text = (mc.CACHE / "gm_de440.tpc").read_text()
    gm = {}
    for m in re.finditer(r"BODY(\d+)_GM\s*=\s*\(\s*([0-9.EDed+-]+)\s*\)", text):
        gm[int(m.group(1))] = float(m.group(2).replace("D", "E").replace("d", "e"))
    return gm


def main():
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))

    # ---- GM 照合 ----
    tpc = parse_tpc()
    gm_cmp = {}
    for gid, val in GM_KM3_S2.items():
        gm_cmp[str(gid)] = {"model": val, "tpc": tpc[gid],
                            "abs_diff": abs(val - tpc[gid])}
    gm_e, gm_m = GM_KM3_S2[399], GM_KM3_S2[301]
    OUT["gm"] = {
        "per_body": gm_cmp,
        "earth_plus_moon": gm_e + gm_m,
        "body3_gm_tpc": tpc[3],
        "sum_minus_body3": (gm_e + gm_m) - tpc[3],
        "emrat": gm_e / gm_m,
    }

    # ---- 初期状態 (11 天体) ----
    n11 = len(mc.KEYS)
    pos_raw = np.zeros((n11, 3))
    vel_raw = np.zeros((n11, 3))
    from meijutsu_engine.astronomy.ephemeris.model import INTEGRATION_BODIES
    for i, (_k, target, _g) in enumerate(INTEGRATION_BODIES):
        p_km, v_km_day = eph.state_ssb(target, EPOCH)
        pos_raw[i] = p_km / AU_KM
        vel_raw[i] = v_km_day / AU_KM
    gm11 = mc.load_gm()
    mtot = gm11.sum()
    shift_p = (gm11[:, None] * pos_raw).sum(axis=0) / mtot
    shift_v = (gm11[:, None] * vel_raw).sum(axis=0) / mtot
    y0 = mc.load_initial_state(eph)
    pos0 = y0[:3 * n11].reshape(n11, 3)
    vel0 = y0[3 * n11:].reshape(n11, 3)
    OUT["recentering_11body"] = {
        "pos_shift_km": (shift_p * AU_KM).tolist(),
        "pos_shift_norm_km": float(np.linalg.norm(shift_p) * AU_KM),
        "vel_shift_mm_s": (shift_v * AU_KM / DAY_S * 1e6).tolist(),
        "vel_shift_norm_mm_s": float(np.linalg.norm(shift_v) * AU_KM / DAY_S * 1e6),
    }

    # DE440 直接の地心月状態 (state_ssb 経由)
    pe, ve = eph.state_ssb(399, EPOCH)
    pm, vm = eph.state_ssb(301, EPOCH)
    ref_rel_p = (pm - pe) / AU_KM          # AU
    ref_rel_v = (vm - ve) / AU_KM          # AU/day
    my_rel_p = pos0[mc.MOON_I] - pos0[mc.EARTH_I]
    my_rel_v = vel0[mc.MOON_I] - vel0[mc.EARTH_I]
    dp = (my_rel_p - ref_rel_p) * AU_KM    # km
    dv = (my_rel_v - ref_rel_v) * AU_KM    # km/day
    # 接線方向 (黄道面内・進行方向) への射影を秒角に換算
    lon, _lat = mc.ecliptic_lonlat(ref_rel_p[None, :])
    lam = np.radians(lon[0])
    t_hat = np.array([-np.sin(lam), np.cos(lam), 0.0])
    # 黄道面内の接線: 赤道座標の射影として近似せず、黄経差で評価する
    my_lon, _ = mc.ecliptic_lonlat(my_rel_p[None, :])
    dlon0 = mc.wrap_deg(my_lon[0] - lon[0]) * 3600.0
    OUT["j2000_relative_state_11body"] = {
        "dpos_km": dp.tolist(), "dpos_norm_km": float(np.linalg.norm(dp)),
        "dvel_km_per_day": dv.tolist(),
        "dvel_norm_mm_s": float(np.linalg.norm(dv) / DAY_S * 1e6),
        "dlon_arcsec": float(dlon0),
    }

    # 検証パス (de440_ssb) と初期条件パス (state_ssb) の一致
    jd1 = np.array([EPOCH])
    alt_e = mc.de440_ssb(eph, "earth", jd1)[0]
    alt_m = mc.de440_ssb(eph, "moon", jd1)[0]
    OUT["path_consistency"] = {
        "earth_km": float(np.linalg.norm(alt_e - pe / AU_KM) * AU_KM),
        "moon_km": float(np.linalg.norm(alt_m - pm / AU_KM) * AU_KM),
    }

    # ---- 初期状態 (35 天体、最終段の load_y0) ----
    import final_run  # noqa: E402
    y35, gm35, _e = final_run.load_y0()
    n35 = len(gm35)
    pos35 = y35[:3 * n35].reshape(n35, 3)
    vel35 = y35[3 * n35:].reshape(n35, 3)
    my_rel35 = pos35[4] - pos35[3]
    dp35 = (my_rel35 - ref_rel_p) * AU_KM
    # 再センタリング量 (35 天体): load_y0 内の処理を再現
    z = np.load(LAB / "final" / "asteroid_ic_j2000.npz")
    y_ast, gm_z = z["y"], z["gm"]
    y_pre = y_ast.copy()
    y_pre[:3 * 11] = y0[:3 * 11]
    y_pre[3 * n35:3 * n35 + 3 * 11] = y0[3 * 11:]
    pos_pre = y_pre[:3 * n35].reshape(n35, 3)
    vel_pre = y_pre[3 * n35:].reshape(n35, 3)
    mt35 = gm_z.sum()
    sh35p = (gm_z[:, None] * pos_pre).sum(axis=0) / mt35
    sh35v = (gm_z[:, None] * vel_pre).sum(axis=0) / mt35
    OUT["j2000_relative_state_35body"] = {
        "dpos_norm_km": float(np.linalg.norm(dp35)),
        "recenter_pos_shift_norm_km": float(np.linalg.norm(sh35p) * AU_KM),
        "recenter_vel_shift_norm_mm_s": float(
            np.linalg.norm(sh35v) * AU_KM / DAY_S * 1e6),
    }

    # ---- 力ブロック監査 ----
    pos, vel = pos0, vel0
    jd = EPOCH
    newton = dynamics.accelerations(pos, vel, gm11, pn=False)

    def block_momentum(acc_block, label):
        mom = (gm11[:, None] * acc_block).sum(axis=0)  # AU^3/day^2 * AU/day^2
        scale = float(np.abs(gm11[:, None] * acc_block).sum())
        OUT.setdefault("momentum", {})[label] = {
            "sum_gm_a": mom.tolist(),
            "norm": float(np.linalg.norm(mom)),
            "relative_to_abs_sum": float(np.linalg.norm(mom) / scale),
        }
        return acc_block

    # 地球重力場ブロック
    cfg = ModelConfig(eih=False, earth_field_degree=4, moon_field_degree=0,
                      tides=False)
    acc_ef = dynamics2.accelerations2(pos, vel, gm11, jd, cfg) - newton
    block_momentum(acc_ef, "earth_field")
    # 配線照合: 月への加速度が harmonic_acceleration の直接評価と一致するか
    m_e = dynamics2.earth_rotation_matrix(jd)
    ae = dynamics2.EARTH_AE_KM / AU_KM
    a_direct = m_e.T @ dynamics2.harmonic_acceleration(
        m_e @ (pos[mc.MOON_I] - pos[mc.EARTH_I]), gm11[mc.EARTH_I], ae,
        dynamics2.EARTH_COEFFS_UNNORM, 4)
    OUT["earth_field_wiring_moon_diff"] = float(
        np.linalg.norm(acc_ef[mc.MOON_I] - a_direct))

    # 月重力場ブロック
    cfg = ModelConfig(eih=False, earth_field_degree=0, moon_field_degree=4,
                      tides=False)
    acc_mf = dynamics2.accelerations2(pos, vel, gm11, jd, cfg) - newton
    block_momentum(acc_mf, "moon_field_full")

    # 潮汐ブロック (τ_E 較正値、τ_M=0: 最終構成)
    cfg = ModelConfig(eih=False, earth_field_degree=0, moon_field_degree=0,
                      tides=True, tau_e_seconds=641.6, tau_m_seconds=0.0)
    acc_td = dynamics2.accelerations2(pos, vel, gm11, jd, cfg) - newton
    block_momentum(acc_td, "tides_final")

    # 潮汐カーネルの閉形式照合 (軸上配置: 起潮天体方向 = 場の点方向)
    k2, gm_r, ae_t = 0.29525, 5.0e-3, 4.26e-5
    d = 2.57e-3
    r_pt = np.array([d, 0.0, 0.0])
    d_vec = np.array([d, 0.0, 0.0])
    a_code = dynamics2._tide_bulge_acceleration(r_pt, d_vec, gm_r, ae_t, k2)
    a_form = -3.0 * k2 * gm_r * ae_t ** 5 / d ** 7  # r 方向成分 (P2=1)
    OUT["tide_kernel_onaxis"] = {
        "code": a_code.tolist(), "closed_form_radial": a_form,
        "rel_diff": float(abs(a_code[0] - a_form) / abs(a_form)),
    }

    # 遅延方向の照合: コードの d_ret (一次近似) vs 厳密な t-τ の固定系方向
    tau_d = 641.6 / DAY_S
    e_i, m_i = mc.EARTH_I, mc.MOON_I
    m_e_jd = dynamics2.earth_rotation_matrix(jd)
    d_in = pos[m_i] - pos[e_i]
    v_in = vel[m_i] - vel[e_i]
    d_bf = m_e_jd @ d_in
    spin = np.array([0.0, 0.0, dynamics2.EARTH_SPIN_RAD_PER_DAY])
    v_bf = m_e_jd @ v_in - np.cross(spin, d_bf)
    d_ret_code = d_bf - v_bf * tau_d
    m_e_ret = dynamics2.earth_rotation_matrix(jd - tau_d)
    d_ret_exact = m_e_ret @ (d_in - v_in * tau_d)  # 慣性位置は一次外挿
    ang = float(np.degrees(np.arccos(
        np.clip(d_ret_code @ d_ret_exact
                / np.linalg.norm(d_ret_code) / np.linalg.norm(d_ret_exact),
                -1, 1))) * 3600.0)
    OUT["tide_retardation"] = {
        "angle_diff_arcsec": ang,
        "rel_vector_diff": float(np.linalg.norm(d_ret_code - d_ret_exact)
                                 / np.linalg.norm(d_ret_exact)),
    }

    (DIAG / "exp0_results.json").write_text(
        json.dumps(OUT, ensure_ascii=False, indent=1))
    print(json.dumps(OUT, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
