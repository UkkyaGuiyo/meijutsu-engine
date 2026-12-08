"""フェーズ2 (惑星側) の事前検証。

1. 加速度の一致: 拡張なしの acc_aug (JIT) が dynamics2.accelerations2
   と機械精度で一致すること (n=35/45/81)。
2. 太陽 J2 の永年変化: 太陽+水星の2体問題で、太陽赤道面内の
   Ω・ω のドリフトを標準式 (J2 永年変化率) と照合する。
3. 太陽 LT の永年変化: 同じく Ω̇ = 2GS/(c^2 a^3 (1-e^2)^{3/2})、
   ω̇ = -6GS cos i /(c^2 a^3 (1-e^2)^{3/2}) と照合する
   (ϖ̇ = Ω̇+ω̇ ≈ -0.0020 "/cy は DE440 文脈の公表値とも整合)。
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))

import moon_common as mc  # noqa: E402
import planet_physics as pp  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import AU_KM  # noqa: E402

OUT = {"checks": []}


def check(name, ok, detail):
    OUT["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
    print(f"[{'OK' if ok else 'FAIL'}] {name}: {detail}", flush=True)


# --- 1. 加速度の一致 -------------------------------------------------------
def accel_agreement():
    for variant in ("base", "kbo_ind", "kbo_both"):
        y0, gm, _ = pp.build_system(variant)
        n = len(gm)
        pos = y0[:3 * n].reshape(n, 3)
        vel = y0[3 * n:].reshape(n, 3)
        acc_jit = pp.make_acc_aug(gm, False, False)(pos, vel, 2451545.0)
        acc_ref = dynamics2.accelerations2(pos, vel, gm, 2451545.0, pp.CFG)
        scale = np.abs(acc_ref).max()
        rel = np.abs(acc_jit - acc_ref).max() / scale
        check(f"accel_agreement_{variant}_n{n}", rel < 1e-11,
              f"max rel diff = {rel:.3e}")


# --- 2/3. 永年変化テスト ---------------------------------------------------
def rot_to_sun_equator():
    """SUN_AXIS を +z に写す回転行列 (行ベクトルが新基底)。"""
    z = pp.SUN_AXIS
    x = np.cross([0.0, 0.0, 1.0], z)
    x = x / np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z])


def elements_eq(r, v, mu):
    """太陽赤道面座標での軌道要素 (a, e, i, Omega, omega)。"""
    R = rot_to_sun_equator()
    re = R @ r
    ve = R @ v
    h = np.cross(re, ve)
    hn = np.linalg.norm(h)
    n_vec = np.cross([0.0, 0.0, 1.0], h)
    e_vec = np.cross(ve, h) / mu - re / np.linalg.norm(re)
    e = np.linalg.norm(e_vec)
    energy = np.dot(ve, ve) / 2 - mu / np.linalg.norm(re)
    a = -mu / (2 * energy)
    inc = np.arccos(h[2] / hn)
    om = np.arctan2(n_vec[1], n_vec[0])
    w = np.arctan2(np.dot(np.cross(n_vec, e_vec), h) / hn,
                   np.dot(n_vec, e_vec))
    return a, e, inc, om, w


def secular_test(term):
    """term = 'j2' | 'lt'。太陽+水星 2 体、200 年。"""
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    y_main = mc.load_initial_state(eph)
    gm_all = mc.load_gm()
    n_main = len(gm_all)
    pos = y_main[:3 * n_main].reshape(n_main, 3)
    vel = y_main[3 * n_main:].reshape(n_main, 3)
    r0 = (pos[1] - pos[0]).copy()
    v0 = (vel[1] - vel[0]).copy()
    mu = gm_all[0] + gm_all[1]
    gm2 = np.array([gm_all[0], gm_all[1]])

    def rhs(t, y):
        p = np.array([[0.0, 0.0, 0.0], y[:3]])
        v = np.array([[0.0, 0.0, 0.0], y[3:]])
        acc = np.zeros((2, 3))
        r = p[1] - p[0]
        acc[1] = -gm2[0] * r / np.linalg.norm(r) ** 3  # 水星 (太陽へ向かう)
        acc[0] = gm2[1] * r / np.linalg.norm(r) ** 3   # 太陽 (水星へ向かう)
        if term == "j2":
            extra = pp.sun_j2_acc(p, gm2)
        else:
            extra = pp.sun_lt_acc(p, v, gm2)
        acc = acc + extra
        return np.concatenate([v[1] - v[0], acc[1] - acc[0]])

    span = 200.0 * 365.25
    t_eval = np.arange(0.0, span, 20.0)
    sol = solve_ivp(rhs, (0.0, span), np.concatenate([r0, v0]),
                    method="DOP853", rtol=1e-13, atol=1e-15,
                    t_eval=t_eval)
    assert sol.success, sol.message
    oms, ws, aa, ee, ii = [], [], [], [], []
    for k in range(sol.y.shape[1]):
        a, e, inc, om, w = elements_eq(sol.y[:3, k], sol.y[3:, k], mu)
        aa.append(a); ee.append(e); ii.append(inc)
        oms.append(om); ws.append(w)
    t_yr = t_eval / 365.25
    om_u = np.unwrap(np.array(oms))
    w_u = np.unwrap(np.array(ws))
    om_dot = np.polyfit(t_yr, np.degrees(om_u) * 3600.0, 1)[0] * 100.0
    w_dot = np.polyfit(t_yr, np.degrees(w_u) * 3600.0, 1)[0] * 100.0
    a = float(np.mean(aa)); e = float(np.mean(ee)); inc = float(np.mean(ii))
    n_mean = np.sqrt(mu / a ** 3)  # rad/day
    p = a * (1 - e ** 2)
    arcsec_per_rad = 206264.80624709636
    cy_days = 36525.0
    if term == "j2":
        fac = 1.5 * pp.SUN_J2 * (pp.SUN_R_AU / p) ** 2 * n_mean
        om_pred = -fac * np.cos(inc) * cy_days * arcsec_per_rad
        w_pred = 0.5 * fac * (5 * np.cos(inc) ** 2 - 1) \
            * cy_days * arcsec_per_rad
    else:
        gs = gm_all[0] * pp.SUN_MOI * pp.SUN_R_AU ** 2 * pp.SUN_OMG_RAD_DAY
        base = 2.0 * gs / (pp.C_AU_DAY ** 2 * a ** 3 * (1 - e ** 2) ** 1.5)
        om_pred = base * cy_days * arcsec_per_rad
        w_pred = -3.0 * np.cos(inc) * om_pred
    check(f"secular_{term}_node",
          abs(om_dot / om_pred - 1) < 0.03,
          f"measured {om_dot:+.6f} \"/cy vs predicted {om_pred:+.6f}")
    check(f"secular_{term}_peri",
          abs(w_dot / w_pred - 1) < 0.03,
          f"measured {w_dot:+.6f} \"/cy vs predicted {w_pred:+.6f} "
          f"(a={a:.4f} au, e={e:.4f}, i_eq={np.degrees(inc):.2f} deg)")
    if term == "lt":
        check("secular_lt_varpi_literature",
              -0.0035 < (om_dot + w_dot) < -0.0012,
              f"varpi_dot = {om_dot + w_dot:+.6f} \"/cy "
              "(DE440 文脈の公表値 ≈ -0.0020)")


def main():
    t0 = time.time()
    accel_agreement()
    secular_test("j2")
    secular_test("lt")
    OUT["seconds"] = round(time.time() - t0, 1)
    OUT["all_ok"] = all(c["ok"] for c in OUT["checks"])
    (HERE / "planet_verify_results.json").write_text(
        json.dumps(OUT, ensure_ascii=False, indent=1))
    print(f"all_ok = {OUT['all_ok']} ({OUT['seconds']}s)", flush=True)


if __name__ == "__main__":
    main()
