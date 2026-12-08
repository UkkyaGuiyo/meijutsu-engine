"""フェーズ3: 除外6天体 + 候補プール71天体の J2000 初期状態を導出する。

final/asteroid_ic.py と同一の手順・規約 (SBDB 接線要素 @ JD
2461200.5 TDB → ケプラー解 → 黄道→赤道回転 → 太陽 SSB 状態を加算
→ 主天体と一緒に元期から J2000 へ逆伝播) を、主天体11 + 採用30 +
プール71 = 112天体の統合系で1回だけ実行する。24天体の状態は既存
final/asteroid_ic_j2000.npz を正とし、ここでは再導出しない
(再導出値との差は整合性チェックとして報告するだけ)。

除外6天体の GM はタスク指定の DE430/431 公表採用値を使う:
  5 Astraea 0.168126, 12 Victoria 0.086637, 13 Egeria 0.805931,
  14 Irene 0.493624, 45 Eugenia 0.377880, 48 Doris 1.135159 km^3/s^2
プール天体の GM・要素は asteroid_pool.json (asteroid_pool.py が構築)。

加速度は rhs_jit の JIT 版 accelerations2 (dynamics2 と固定状態で
機械精度一致を検証済み) を使う。積分は DOP853、rtol=1e-13 /
atol=1e-14 (asteroid_ic.py と同じ)。

出力: asteroid_ic_ext_j2000.npz / asteroid_ic_ext_report.json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

HERE = Path(__file__).resolve().parent
NB = HERE.parent
sys.path.insert(0, str(NB / "final"))
sys.path.insert(0, str(NB / "rhs_jit"))

from final_run import CFG  # noqa: E402
from asteroid_ic import (  # noqa: E402
    AST_EPOCH, ecl_to_eq, elements_to_state, sigma_pos_km)
from rhs_jit import build_accelerations2_jit  # noqa: E402
import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, DAY_S, EPOCH_JD_TDB as J2000, GM_KM3_S2, INTEGRATION_BODIES)

SIX = [5, 12, 13, 14, 45, 48]
SIX_GM = {5: 0.168126, 12: 0.086637, 13: 0.805931, 14: 0.493624,
          45: 0.377880, 48: 1.135159}
CONV = DAY_S ** 2 / AU_KM ** 3
GM_SUN = GM_KM3_S2[10]


def pool_sigma_shim(el):
    """asteroid_pool の sigma キーを asteroid_ic の規約へ読み替える。"""
    s = el["sigma"]
    return {"a_au": s["a"], "e": s["e"], "i_deg": s["i"],
            "Omega_deg": s["om"], "omega_deg": s["w"],
            "M_deg": s["ma"]}


def main():
    ast_bodies = json.loads(
        (NB / "inputs_v2" / "asteroids.json").read_text())["bodies"]
    pool = json.loads((HERE / "asteroid_pool.json").read_text())["pool"]
    assert all(abs(p["elements"]["epoch_jd_tdb"] - AST_EPOCH) < 1e-9
               for p in pool), "pool epoch mismatch"

    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    sun_p, sun_v = eph.state_ssb(10, AST_EPOCH)  # km, km/day

    labels, gm_km, pos, vel = [], [], [], []
    for _k, target, g in INTEGRATION_BODIES:
        p, v = eph.state_ssb(target, AST_EPOCH)
        labels.append(_k)
        gm_km.append(GM_KM3_S2[g])
        pos.append(p / AU_KM)
        vel.append(v / AU_KM)
    idx_of = {}
    roundtrip = []  # (label, elements, gm)
    for b in ast_bodies:
        gm = SIX_GM.get(b["number"], b["gm_km3_s2"])
        assert gm is not None, b["number"]
        p_ecl, v_ecl = elements_to_state(b["elements"], GM_SUN + gm)
        idx_of[b["number"]] = len(labels)
        labels.append(f"ast{b['number']}_{b['name']}")
        gm_km.append(gm)
        pos.append((ecl_to_eq(p_ecl) + sun_p) / AU_KM)
        vel.append((ecl_to_eq(v_ecl) + sun_v) / AU_KM)
        roundtrip.append((b["name"], b["elements"], gm))
    for p in pool:
        p_ecl, v_ecl = elements_to_state(p["elements"],
                                         GM_SUN + p["gm_km3_s2"])
        idx_of[p["number"]] = len(labels)
        labels.append(f"pool{p['number']}_{p['name']}")
        gm_km.append(p["gm_km3_s2"])
        pos.append((ecl_to_eq(p_ecl) + sun_p) / AU_KM)
        vel.append((ecl_to_eq(v_ecl) + sun_v) / AU_KM)
        roundtrip.append((p["name"], p["elements"], p["gm_km3_s2"]))
    n = len(labels)
    print(f"system: {n} bodies", flush=True)

    gm = np.array(gm_km) * CONV
    pos = np.array(pos)
    vel = np.array(vel)
    # 要素ラウンドトリップ検査 (asteroid_ic と同式)
    worst = 0.0
    for j, (name, el, gmb) in enumerate(roundtrip):
        idx = 11 + j
        r = pos[idx] - pos[0]
        v = vel[idx] - vel[0]
        mu_d = (GM_SUN + gmb) * CONV
        rn = np.linalg.norm(r)
        a_rec = -mu_d / (2 * (np.dot(v, v) / 2 - mu_d / rn))
        worst = max(worst, abs(a_rec - el["a_au"]) / el["a_au"])
    print(f"element round-trip max rel err: {worst:.3e}", flush=True)
    assert worst < 1e-9

    mtot = gm.sum()
    pos = pos - (gm[:, None] * pos).sum(axis=0) / mtot
    vel = vel - (gm[:, None] * vel).sum(axis=0) / mtot
    y_epoch = np.concatenate([pos.ravel(), vel.ravel()])

    acc2 = build_accelerations2_jit(gm, CFG)

    def rhs(t, y):
        p = y[:3 * n].reshape(n, 3)
        v = y[3 * n:].reshape(n, 3)
        return np.concatenate([v.ravel(),
                               acc2(p, v, J2000 + t).ravel()])

    span = AST_EPOCH - J2000
    t0 = time.time()
    sol = solve_ivp(lambda t, y: -rhs(-t, y), (0.0, span), y_epoch,
                    method="DOP853", rtol=1e-13, atol=1e-14)
    assert sol.success, sol.message
    y_j2000 = sol.y[:, -1]
    t_back = time.time() - t0
    print(f"back-prop: {sol.nfev} nfev, {t_back:.1f} s", flush=True)

    t0 = time.time()
    solf = solve_ivp(rhs, (0.0, span), y_j2000, method="DOP853",
                     rtol=1e-13, atol=1e-14)
    assert solf.success, solf.message
    dp = (solf.y[:3 * n, -1] - y_epoch[:3 * n]).reshape(n, 3)
    closure_km = np.linalg.norm(dp, axis=1) * AU_KM
    t_fwd = time.time() - t0
    print(f"closure: ast30 max {closure_km[11:41].max():.5f} km, "
          f"pool max {closure_km[41:].max():.5f} km, "
          f"{solf.nfev} nfev, {t_fwd:.1f} s", flush=True)

    # 整合性: 再導出した採用24 vs 既存 npz (名前順は npz の収録順)
    ref = np.load(NB / "final" / "asteroid_ic_j2000.npz")
    ref_y = ref["y"].reshape(2, -1, 3)
    mine = y_j2000.reshape(2, n, 3)
    adopted = [b for b in ast_bodies if b["gm_km3_s2"] is not None]
    cons = {}
    for j, b in enumerate(adopted):
        d = np.linalg.norm(mine[0, idx_of[b["number"]]]
                           - ref_y[0, 11 + j]) * AU_KM
        cons[b["name"]] = float(d)
    print(f"consistency vs npz (24): max {max(cons.values()):.4f} km",
          flush=True)

    st = y_j2000.reshape(2, n, 3)
    six_idx = [idx_of[num] for num in SIX]
    pool_idx = [idx_of[p["number"]] for p in pool]
    np.savez_compressed(
        HERE / "asteroid_ic_ext_j2000.npz",
        y6=st[:, six_idx, :].transpose(1, 0, 2).reshape(6, 6),
        gm6_km3_s2=np.array([SIX_GM[num] for num in SIX]),
        names6=np.array([f"{num}_" + next(
            b["name"] for b in ast_bodies if b["number"] == num)
            for num in SIX]),
        pool_numbers=np.array([p["number"] for p in pool]),
        pool_y=st[:, pool_idx, :].transpose(1, 0, 2).reshape(len(pool), 6),
        pool_gm_km3_s2=np.array([p["gm_km3_s2"] for p in pool]),
        pool_names=np.array([f"{p['number']}_{p['name']}"
                             for p in pool]))
    report = {
        "system_bodies": n,
        "element_roundtrip_max_rel_err": float(worst),
        "backprop_nfev": int(sol.nfev), "backprop_seconds": t_back,
        "closure_max_km_ast30": float(closure_km[11:41].max()),
        "closure_max_km_pool": float(closure_km[41:].max()),
        "closure_fwd_nfev": int(solf.nfev),
        "consistency_vs_production_npz_km": cons,
        "consistency_max_km": float(max(cons.values())),
        "sigma_pos_km_six": {str(num): sigma_pos_km(
            next(b["elements"] for b in ast_bodies
                 if b["number"] == num)) for num in SIX},
        "sigma_pos_km_pool": {str(p["number"]): sigma_pos_km(
            {**p["elements"], "sigma": pool_sigma_shim(p["elements"])})
            for p in pool},
        "note": "24天体の本番状態は final/asteroid_ic_j2000.npz を正と"
                "し、本導出は除外6とプール専用。再導出24との差は系の"
                "質量構成差 (追加77天体の重力) を含む整合性指標。"}
    (HERE / "asteroid_ic_ext_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1))
    print("saved asteroid_ic_ext_j2000.npz / report", flush=True)


if __name__ == "__main__":
    main()
