"""小惑星の初期状態導出 (最終段ステップ1)。

手順:
1. asteroids.json の接線要素 (元期 JD 2461200.5 TDB、太陽中心・黄道J2000)
   からケプラー方程式を解いて元期の太陽中心直交状態 (黄道J2000) を得て、
   黄道→赤道 (IAU 2006 ε_A) 回転 + DE440 の太陽 SSB 状態で重心系へ移す。
2. GM のある 24 天体を採用 (GM 無し 6 天体は質量を推測で作らないため除外)。
3. 主天体 (DE440 から元期の状態を取得) と一緒に dynamics2 の物理で
   元期→J2000.0 を逆向きに連続積分し、J2000 の小惑星状態を得る。
4. 閉合検査: 得た J2000 状態を順方向に元期まで積分し直し、要素由来の
   元期状態との差を測る。また逆伝播後の主天体と DE440 J2000 状態の差を
   伝播誤差の実務指標として記録する。

出力: final/asteroid_ic_j2000.npz, final/asteroid_ic_report.json
"""
import json, math, sys, time
from pathlib import Path
import numpy as np

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB)); sys.path.insert(0, str(ROOT / "src"))
import moon_common as mc
from meijutsu_engine.astronomy.ephemeris import dynamics2
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig
from meijutsu_engine.astronomy.ephemeris.model import (
    AU_KM, DAY_S, EPOCH_JD_TDB as J2000, GM_KM3_S2, INTEGRATION_BODIES)

OUT = Path(__file__).resolve().parent
AST_EPOCH = 2461200.5
EPS = math.radians(84381.406 / 3600.0)
TAU_E = 641.6
CFG = ModelConfig(tau_e_seconds=TAU_E)

def kepler_E(M, e):
    E = M if e < 0.8 else math.pi
    for _ in range(50):
        d = (E - e * math.sin(E) - M) / (1.0 - e * math.cos(E))
        E -= d
        if abs(d) < 1e-14: break
    return E

def elements_to_state(el, mu_km3_s2):
    """太陽中心・黄道J2000 の (位置 km, 速度 km/day)。

    mu は km^3/day^2 に換算して使う (GM の表値は km^3/s^2)。
    """
    mu_km3_s2 = mu_km3_s2 * DAY_S ** 2
    a_km = el["a_au"] * AU_KM; e = el["e"]
    Om = math.radians(el["Omega_deg"]); om = math.radians(el["omega_deg"])
    inc = math.radians(el["i_deg"]); M = math.radians(el["M_deg"]) % (2*math.pi)
    E = kepler_E(M, e)
    cE, sE = math.cos(E), math.sin(E)
    r = a_km * (1 - e * cE)
    xp = a_km * (cE - e); yp = a_km * math.sqrt(1 - e*e) * sE
    n = math.sqrt(mu_km3_s2 / a_km**3)  # rad/day
    fac = math.sqrt(mu_km3_s2 * a_km) / r
    vxp = -fac * sE; vyp = fac * math.sqrt(1 - e*e) * cE
    cO, sO = math.cos(Om), math.sin(Om); co, so = math.cos(om), math.sin(om)
    ci, si = math.cos(inc), math.sin(inc)
    R = np.array([
        [cO*co - sO*so*ci, -cO*so - sO*co*ci, sO*si],
        [sO*co + cO*so*ci, -sO*so + cO*co*ci, -cO*si],
        [so*si, co*si, ci]])
    return R @ np.array([xp, yp, 0.0]), R @ np.array([vxp, vyp, 0.0])

def ecl_to_eq(v):
    ce, se = math.cos(EPS), math.sin(EPS)
    return np.array([v[0], ce*v[1] - se*v[2], se*v[1] + ce*v[2]])

def sigma_pos_km(el):
    """要素 σ の一次伝播による元期位置不確かさの概算 (km, RSS)。"""
    a_km = el["a_au"] * AU_KM; s = el["sigma"]
    terms = [s["a_au"] * AU_KM,
             a_km * s["e"],
             a_km * math.radians(s["M_deg"]),
             a_km * math.radians(s["omega_deg"]),
             a_km * math.radians(s["Omega_deg"]),
             a_km * math.radians(s["i_deg"])]
    return float(np.sqrt(np.sum(np.square(terms))))

def main():
    t0 = time.time()
    data = json.loads((LAB / "inputs_v2" / "asteroids.json").read_text())
    bodies = data["bodies"]
    adopted = [b for b in bodies if b["gm_km3_s2"] is not None]
    excluded = [b for b in bodies if b["gm_km3_s2"] is None]
    print(f"adopted {len(adopted)}, excluded {len(excluded)}: "
          f"{[b['name'] for b in excluded]}", flush=True)
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    sun_p, sun_v = eph.state_ssb(10, AST_EPOCH)  # km, km/day
    gm_sun = GM_KM3_S2[10]
    ast_names, ast_gm_km, epoch_states = [], [], []
    sigmas = {}
    for b in adopted:
        el = b["elements"]
        mu = gm_sun + b["gm_km3_s2"]
        p_ecl, v_ecl = elements_to_state(el, mu)
        p = ecl_to_eq(p_ecl) + sun_p; v = ecl_to_eq(v_ecl) + sun_v
        ast_names.append(b["name"]); ast_gm_km.append(b["gm_km3_s2"])
        epoch_states.append((p, v)); sigmas[b["name"]] = sigma_pos_km(el)
    # 主天体 (元期, DE440) + 小惑星で 35 天体系を組む
    n_main = len(INTEGRATION_BODIES)
    N = n_main + len(adopted)
    gm_km_all = np.array([GM_KM3_S2[g] for _k, _t, g in INTEGRATION_BODIES]
                         + ast_gm_km)
    gm = gm_km_all * DAY_S**2 / AU_KM**3
    pos = np.zeros((N, 3)); vel = np.zeros((N, 3))
    for i, (_k, target, _g) in enumerate(INTEGRATION_BODIES):
        p_km, v_km_day = eph.state_ssb(target, AST_EPOCH)
        pos[i] = p_km / AU_KM; vel[i] = v_km_day / AU_KM
    for j, (p, v) in enumerate(epoch_states):
        pos[n_main + j] = p / AU_KM; vel[n_main + j] = v / AU_KM
    mtot = gm.sum()
    pos -= (gm[:, None] * pos).sum(axis=0) / mtot
    vel -= (gm[:, None] * vel).sum(axis=0) / mtot
    y_epoch = np.concatenate([pos.ravel(), vel.ravel()])
    # 健全性検査: 導出状態から軌道要素を復元し入力と照合する
    for j, b in enumerate(adopted):
        r = pos[n_main + j] - pos[0]
        v = vel[n_main + j] - vel[0]
        mu_d = (gm_sun + b["gm_km3_s2"]) * DAY_S ** 2 / AU_KM ** 3
        rn = np.linalg.norm(r)
        energy = np.dot(v, v) / 2 - mu_d / rn
        a_rec = -mu_d / (2 * energy)
        assert abs(a_rec - b["elements"]["a_au"]) / b["elements"]["a_au"] < 1e-9, \
            (b["name"], a_rec, b["elements"]["a_au"])
    print("  element round-trip check OK (a recovered to <1e-9 rel)", flush=True)
    np.savez(OUT / "asteroid_epoch_state.npz", y=y_epoch, gm=gm,
             names=np.array(ast_names))
    # 元期 -> J2000 逆伝播 (単一 solve_ivp 連続積分, rtol=1e-13)
    from scipy.integrate import solve_ivp
    span = AST_EPOCH - J2000  # 9655.5 day
    print(f"back-propagating {span} d ...", flush=True)
    sol = solve_ivp(lambda t, y: -dynamics2.rhs2(-t, y, gm, CFG),
                    (0.0, span), y_epoch, method="DOP853",
                    rtol=1e-13, atol=1e-14)
    assert sol.success, sol.message
    y_j2000 = sol.y[:, -1]
    print(f"  back-prop done nfev={sol.nfev} in {time.time()-t0:.0f}s", flush=True)
    # 閉合検査: J2000 -> 元期
    sol2 = solve_ivp(dynamics2.rhs2, (0.0, span), y_j2000, method="DOP853",
                     rtol=1e-13, atol=1e-14, args=(gm, CFG))
    assert sol2.success, sol2.message
    y_back = sol2.y[:, -1]
    closure_ast_km = []
    p0 = y_epoch[:3*N].reshape(N, 3); p1 = y_back[:3*N].reshape(N, 3)
    for j in range(len(adopted)):
        closure_ast_km.append(float(np.linalg.norm(
            p1[n_main+j] - p0[n_main+j])) * AU_KM)
    # 逆伝播後の主天体 vs DE440 J2000 (伝播誤差の実務指標)
    y_main_j2000 = mc.load_initial_state(eph)
    pm = y_j2000[:3*N].reshape(N, 3)[:n_main]
    pref = y_main_j2000[:3*n_main].reshape(n_main, 3)
    main_dev_km = {INTEGRATION_BODIES[i][0]:
                   float(np.linalg.norm(pm[i]-pref[i])) * AU_KM
                   for i in range(n_main)}
    np.savez(OUT / "asteroid_ic_j2000.npz", y=y_j2000, gm=gm,
             names=np.array(ast_names), gm_km=gm_km_all)
    report = {
        "epoch_jd_tdb": AST_EPOCH, "n_adopted": len(adopted),
        "adopted": ast_names,
        "excluded_no_gm": [b["name"] for b in excluded],
        "sigma_pos_km_at_epoch": sigmas,
        "sigma_pos_km_max": max(sigmas.values()),
        "backprop_nfev": int(sol.nfev), "closure_nfev": int(sol2.nfev),
        "closure_ast_pos_km": dict(zip(ast_names, closure_ast_km)),
        "closure_ast_max_km": max(closure_ast_km),
        "main_dev_at_j2000_km": main_dev_km,
        "main_dev_max_km": max(main_dev_km.values()),
        "seconds": time.time() - t0,
    }
    (OUT / "asteroid_ic_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps({k: report[k] for k in
          ("sigma_pos_km_max", "closure_ast_max_km", "main_dev_max_km")},
          indent=1), flush=True)

if __name__ == "__main__":
    main()
