"""自前天文暦 v2 物理モデル (astronomy.ephemeris.dynamics2) のテスト。

検証可能な解析的・数値的事実との照合:
- 地球 J2 加速度が閉形式の解析解と一致する。
- 球面調和加速度がポテンシャルの有限差分勾配と一致する。
- EIH がテスト粒子極限で v1 簡約 1PN と一致する (質量比の水準)。
- EIH による水星の近日点移動が既知値 (約 43 秒角/世紀) と合う。
- IAU 2006 歳差行列が frames.precession と一致する。
- 月の IAU 回転系で地球方向が平均的な秤動範囲内にある。
- 潮汐: τ=0 では膨らみの力は動径方向のみ、τ>0 では順行方向の
  接線成分 (ṅ < 0 を生む向き) が現れる。
"""
import math
import unittest

import numpy as np

from meijutsu_engine.astronomy.ephemeris import dynamics as dynamics_v1
from meijutsu_engine.astronomy.ephemeris import dynamics2
from meijutsu_engine.astronomy.ephemeris.model import (
    AU_KM, EPOCH_JD_TDB, GM_KM3_S2)

DAY_S = 86400.0


def gm_au(gm_id):
    return GM_KM3_S2[gm_id] * DAY_S ** 2 / AU_KM ** 3


class TestHarmonicField(unittest.TestCase):
    def test_j2_matches_analytic(self):
        gm_e = gm_au(399)
        ae = dynamics2.EARTH_AE_KM / AU_KM
        j2 = 0.0010826358699107248  # IERS Cbar20 から換算した非正規化 J2
        coeffs = {(2, 0): (-j2, 0.0)}
        rng = np.random.default_rng(42)
        for _ in range(5):
            rvec = rng.normal(size=3)
            rvec *= 0.0026 / np.linalg.norm(rvec)
            a = dynamics2.harmonic_acceleration(rvec, gm_e, ae, coeffs, 2)
            rn = np.linalg.norm(rvec)
            z2 = (rvec[2] / rn) ** 2
            fac = 1.5 * j2 * gm_e * ae ** 2 / rn ** 5
            a_ref = -fac * np.array([
                rvec[0] * (1 - 5 * z2), rvec[1] * (1 - 5 * z2),
                rvec[2] * (3 - 5 * z2)])
            rel = np.linalg.norm(a - a_ref) / np.linalg.norm(a_ref)
            self.assertLess(rel, 1e-12)

    def test_gradient_matches_finite_difference(self):
        gm_e = gm_au(399)
        ae = dynamics2.EARTH_AE_KM / AU_KM
        coeffs = dynamics2.EARTH_COEFFS_UNNORM
        rvec = np.array([0.0015, 0.0018, 0.0011])
        a = dynamics2.harmonic_acceleration(rvec, gm_e, ae, coeffs, 4)
        h = 1e-9
        fd = np.empty(3)
        for k in range(3):
            step = np.zeros(3)
            step[k] = h
            fd[k] = (dynamics2.harmonic_potential(
                rvec + step, gm_e, ae, coeffs, 4)
                - dynamics2.harmonic_potential(
                    rvec - step, gm_e, ae, coeffs, 4)) / (2 * h)
        rel = np.linalg.norm(a - fd) / np.linalg.norm(a)
        self.assertLess(rel, 1e-7)


class TestOrientations(unittest.TestCase):
    def test_precession_matches_frames_module(self):
        from meijutsu_engine.astronomy.frames.precession import (
            precession_matrix)
        for jd in (2378497.0, 2451545.0, 2500000.5, 2597649.0):
            t = (jd - EPOCH_JD_TDB) / 36525.0
            ref = np.array(precession_matrix(t))
            mine = dynamics2.precession_matrix_np(jd)
            self.assertLess(np.abs(ref - mine).max(), 1e-13)

    def test_moon_pole_matches_elements(self):
        alpha, delta, _w = dynamics2.moon_rotation_elements(EPOCH_JD_TDB)
        m = dynamics2.moon_rotation_matrix(EPOCH_JD_TDB)
        pole = m[2]
        expected = np.array([math.cos(delta) * math.cos(alpha),
                             math.cos(delta) * math.sin(alpha),
                             math.sin(delta)])
        self.assertLess(np.abs(pole - expected).max(), 1e-14)
        # 行列が回転行列 (直交・行列式 +1) であること
        self.assertLess(np.abs(m @ m.T - np.eye(3)).max(), 1e-14)
        self.assertAlmostEqual(np.linalg.det(m), 1.0, places=12)

    def test_earth_direction_in_moon_frame(self):
        # DE440 の J2000 状態で、月固定系 (IAU) での地球方向が
        # 経度 ±15 度・緯度 ±10 度の範囲 (物理的秤動の範囲) にある。
        try:
            from jplephem.spk import SPK
        except ImportError:
            self.skipTest("jplephem が無いため skip")
        from pathlib import Path
        kpath = (Path(__file__).resolve().parents[1] / "lab" / "nbody"
                 / "ephemeris_cache" / "de440.bsp")
        if not kpath.exists():
            self.skipTest("de440.bsp が無いため skip")
        kernel = SPK.open(str(kpath))
        chain = {}
        for s in kernel.segments:
            chain[s.target] = s.center

        def ssb(target):
            pos = np.zeros(3)
            cur = target
            while cur != 0:
                seg = kernel[chain[cur], cur]
                p, _v = seg.compute_and_differentiate(EPOCH_JD_TDB, 0.0)
                pos = pos + p
                cur = chain[cur]
            return pos

        rel = (ssb(399) - ssb(301)) / AU_KM
        r_pa = dynamics2.moon_rotation_matrix(EPOCH_JD_TDB) @ rel
        lon = math.degrees(math.atan2(r_pa[1], r_pa[0]))
        lat = math.degrees(math.asin(r_pa[2] / np.linalg.norm(r_pa)))
        self.assertLess(abs(lon), 15.0)
        self.assertLess(abs(lat), 10.0)


class TestEIH(unittest.TestCase):
    def test_test_particle_limit_matches_v1(self):
        gm = np.array([gm_au(10), gm_au(199)])
        pos = np.array([[0.0, 0.0, 0.0], [0.387, 0.0, 0.0]])
        vel = np.array([[0.0, 0.0, 0.0],
                        [0.0, 47.4 * DAY_S / AU_KM, 0.0]])
        vel[0] = -(gm[1] * vel[1]) / gm[0]  # 重心静止系
        a_eih = dynamics2.eih_accelerations(pos, vel, gm)
        a_v1 = dynamics_v1.accelerations(pos, vel, gm, pn=True)
        rel = (np.linalg.norm(a_eih[1] - a_v1[1])
               / np.linalg.norm(a_v1[1]))
        # 差は質量比 μ_水星/μ_太陽 ≒ 1.7e-7 の水準で現れる
        self.assertLess(rel, 2e-6)

    def test_eih_matches_scalar_reference(self):
        # 愚直なスカラーループによる独立実装 (Standish & Williams の
        # 式をそのまま写したもの) とベクトル化実装が一致すること。
        from meijutsu_engine.astronomy.ephemeris.dynamics import C_AU_DAY
        rng = np.random.default_rng(7)
        n = 5
        gm = rng.uniform(1e-6, 3e-4, n)
        pos = rng.normal(size=(n, 3))
        vel = rng.normal(size=(n, 3)) * 0.01
        a_n = np.zeros_like(pos)
        for a in range(n):
            for b in range(n):
                if a != b:
                    r = pos[a] - pos[b]
                    a_n[a] -= gm[b] * r / np.linalg.norm(r) ** 3
        pot = np.array([sum(gm[c] / np.linalg.norm(pos[a] - pos[c])
                            for c in range(n) if c != a)
                        for a in range(n)])
        ref = a_n.copy()
        c2 = C_AU_DAY ** 2
        for a in range(n):
            for b in range(n):
                if a == b:
                    continue
                rab = pos[a] - pos[b]
                d = np.linalg.norm(rab)
                nab = rab / d
                s = (vel[a] @ vel[a] + 2 * vel[b] @ vel[b]
                     - 4 * vel[a] @ vel[b] - 1.5 * (nab @ vel[b]) ** 2
                     - 4 * pot[a] - pot[b]
                     + 0.5 * ((pos[b] - pos[a]) @ a_n[b]))
                ref[a] += gm[b] * (-nab) / d ** 2 * s / c2
                ref[a] += (gm[b] / d ** 2
                           * (nab @ (4 * vel[a] - 3 * vel[b]))
                           * (vel[a] - vel[b]) / c2)
                ref[a] += 3.5 / c2 * gm[b] * a_n[b] / d
        fast = dynamics2.eih_accelerations(pos, vel, gm)
        for a in range(n):
            rel = np.linalg.norm(fast[a] - ref[a]) / np.linalg.norm(ref[a])
            self.assertLess(rel, 1e-12)

    def test_mercury_perihelion_advance(self):
        # 太陽+水星の 2 体 EIH 積分で近日点黄経の永年移動を測る。
        # 既知値: 約 42.98 秒角/世紀 (一般相対論の 1PN 寄与)。
        from scipy.integrate import solve_ivp
        gm = np.array([gm_au(10), gm_au(199)])
        a_sem = 0.387098
        ecc = 0.20563
        # 近日点 (x 軸上) から開始
        r_p = a_sem * (1 - ecc)
        v_p = math.sqrt(gm[0] * (1 + ecc) / (a_sem * (1 - ecc)))
        mtot = gm.sum()
        pos = np.array([[-(gm[1] / mtot) * r_p, 0.0, 0.0],
                        [(gm[0] / mtot) * r_p, 0.0, 0.0]])
        vel = np.array([[0.0, -(gm[1] / mtot) * v_p, 0.0],
                        [0.0, (gm[0] / mtot) * v_p, 0.0]])
        y0 = np.concatenate([pos.ravel(), vel.ravel()])
        years = 30.0
        samples = np.linspace(0.0, years * 365.25, 121)
        sol = solve_ivp(
            lambda t, y: np.concatenate([
                y[6:], dynamics2.eih_accelerations(
                    y[:6].reshape(2, 3), y[6:].reshape(2, 3), gm).ravel()]),
            (0.0, years * 365.25), y0, method="DOP853",
            rtol=1e-11, atol=1e-12, t_eval=samples)
        self.assertTrue(sol.success)
        rel_pos = sol.y[3:6] - sol.y[0:3]
        rel_vel = sol.y[9:12] - sol.y[6:9]
        mu = gm.sum()
        varpi = []
        for k in range(rel_pos.shape[1]):
            rvec, vvec = rel_pos[:, k], rel_vel[:, k]
            h = np.cross(rvec, vvec)
            evec = np.cross(vvec, h) / mu - rvec / np.linalg.norm(rvec)
            varpi.append(math.atan2(evec[1], evec[0]))
        varpi = np.unwrap(np.array(varpi))
        slope = np.polyfit(samples / 36525.0, varpi, 1)[0]
        advance = math.degrees(slope) * 3600.0  # 秒角/世紀
        self.assertTrue(38.0 < advance < 48.0,
                        f"perihelion advance {advance:.2f} arcsec/cy")


class TestTides(unittest.TestCase):
    def _synthetic(self, tau):
        gm = np.array([gm_au(g) for _k, _t, g in
                       [(None, None, 10), (None, None, 199),
                        (None, None, 299), (None, None, 399),
                        (None, None, 301), (None, None, 4),
                        (None, None, 5), (None, None, 6),
                        (None, None, 7), (None, None, 8),
                        (None, None, 9)]])
        pos = np.zeros((11, 3))
        vel = np.zeros((11, 3))
        for i in range(11):  # 未使用天体は互いに離して置く
            pos[i] = [5.0 + 3.0 * i, 2.0 * i, -1.0 * i]
        pos[0] = [-0.001, 0.0, 0.0]
        pos[3] = [1.0, 0.0, 0.0]
        pos[4] = [1.0 + 0.00257, 0.0, 0.0]
        vel[4] = [0.0, 0.0172, 0.0]
        cfg = dynamics2.ModelConfig(
            eih=False, earth_field_degree=0, moon_field_degree=0,
            tides=True, tau_e_seconds=tau)
        cfg_off = dynamics2.ModelConfig(
            eih=False, earth_field_degree=0, moon_field_degree=0,
            tides=False)
        a = dynamics2.accelerations2(pos, vel, gm, EPOCH_JD_TDB, cfg)
        a_off = dynamics2.accelerations2(pos, vel, gm, EPOCH_JD_TDB,
                                         cfg_off)
        return a[4] - a_off[4]

    def test_tau_zero_is_radial(self):
        tide = self._synthetic(0.0)
        # 月が x 軸上にある構成では接線 (y) 成分は 0
        self.assertAlmostEqual(float(tide[1]), 0.0, places=18)
        # 膨らみは月を地球側へ引く (動径成分は負 = 地球方向)
        self.assertLess(float(tide[0]), 0.0)

    def test_tau_positive_gives_prograde_tangential(self):
        tide = self._synthetic(300.0)
        # 順行方向 (月の進行方向 +y) の接線成分が現れる
        # → 軌道角運動量が増え平均運動は減る (ṅ < 0) 向き
        self.assertGreater(float(tide[1]), 0.0)


if __name__ == "__main__":
    unittest.main()
