"""astronomy.frames (Phase 0): 歳差・章動・黄道傾斜角・恒星時のテスト。

既知値による検証に加え、検証用オラクルとして pyerfa (ERFA、BSD) が
使える環境では IAU SOFA 実装と突き合わせる。pyerfa は製品コードの
依存には入れない (テスト専用・無ければ skip)。
"""
import math
import unittest

from meijutsu_engine.astronomy.frames import (
    earth_rotation_angle,
    equation_of_equinoxes,
    fukushima_williams_angles,
    gast,
    gmst,
    mean_obliquity_arcsec,
    mean_obliquity_rad,
    nutation_2000a,
    nutation_iau2006,
    nutation_matrix,
    precession_angles,
    precession_matrix,
)
from meijutsu_engine.astronomy.frames.obliquity import DAS2R
from meijutsu_engine.astronomy.time import context_from_ut1

try:
    import erfa

    HAS_ERFA = True
except ImportError:  # pragma: no cover - 環境依存
    HAS_ERFA = False

SAMPLE_JD_TT = (2451545.0, 2430000.0, 2460000.5, 2500000.0, 2380000.0)


def _centuries(jd_tt: float) -> float:
    return (jd_tt - 2451545.0) / 36525.0


def _max_matrix_diff(a, b) -> float:
    return max(abs(a[i][j] - b[i][j]) for i in range(3) for j in range(3))


class TestObliquity(unittest.TestCase):
    def test_j2000_value(self):
        # IAU 2006: ε_A(J2000.0) = 84381.406 秒角 (調査 #19 §5.3)
        self.assertEqual(mean_obliquity_arcsec(0.0), 84381.406)

    def test_decreasing(self):
        self.assertLess(mean_obliquity_arcsec(1.0), mean_obliquity_arcsec(0.0))
        expected = (
            84381.406 - 46.836769 - 0.0001831 + 0.00200340
            - 0.000000576 - 0.0000000434
        )
        self.assertAlmostEqual(mean_obliquity_arcsec(1.0), expected, places=9)


class TestPrecession(unittest.TestCase):
    def test_angles_at_j2000(self):
        angles = precession_angles(0.0)
        self.assertEqual(angles.psia_arcsec, 0.0)
        self.assertEqual(angles.chia_arcsec, 0.0)
        self.assertEqual(angles.epsa_arcsec, 84381.406)
        # ω_A は J2000.0 で ε0 そのもの (オフセット多項式の定数項は 0)
        self.assertEqual(angles.oma_arcsec, 84381.406)

    def test_matrix_orthonormal(self):
        for jd in SAMPLE_JD_TT:
            m = precession_matrix(_centuries(jd))
            for i in range(3):
                for j in range(3):
                    dot = sum(m[i][k] * m[j][k] for k in range(3))
                    self.assertAlmostEqual(dot, 1.0 if i == j else 0.0,
                                           places=12)
            det = (
                m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
                - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
            )
            self.assertAlmostEqual(det, 1.0, places=12)

    def test_matrix_at_j2000_near_identity(self):
        # フレームバイアス (約 0.05 秒角) の分だけ単位行列からずれる
        m = precession_matrix(0.0)
        identity = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
        self.assertLess(_max_matrix_diff(m, identity), 1e-5)


class TestNutation(unittest.TestCase):
    def test_j2000_values(self):
        # IAU 2000A_R06 の J2000.0 値 (ERFA iauNut06a との照合で確認済み)
        result = nutation_iau2006(0.0)
        self.assertAlmostEqual(result.dpsi_arcsec, -13.931, delta=0.005)
        self.assertAlmostEqual(result.deps_arcsec, -5.770, delta=0.005)
        self.assertEqual(result.model_id, "iau2000a_r06")

    def test_series_table_sizes(self):
        from meijutsu_engine.astronomy.frames import _nutation_data

        self.assertEqual(len(_nutation_data.NUTATION_LUNI_SOLAR), 678)
        self.assertEqual(len(_nutation_data.NUTATION_PLANETARY), 687)

    def test_matrix_orthonormal(self):
        m = nutation_matrix(0.25)
        for i in range(3):
            for j in range(3):
                dot = sum(m[i][k] * m[j][k] for k in range(3))
                self.assertAlmostEqual(dot, 1.0 if i == j else 0.0, places=12)


class TestSiderealTime(unittest.TestCase):
    def test_era_at_j2000(self):
        # ERA(JD_UT1 = 2451545.0) = 0.7790572732640 回転 = 280.46061837 度
        era_deg = math.degrees(earth_rotation_angle(2451545.0))
        self.assertAlmostEqual(era_deg, 280.46061837, delta=1e-6)

    def test_gmst_at_j2000(self):
        jd_tt = 2451545.0 + 64.184 / 86400.0
        gmst_deg = math.degrees(gmst(2451545.0, jd_tt))
        self.assertAlmostEqual(gmst_deg, 280.46063, delta=0.0002)

    def test_gmst_range(self):
        for jd_ut1 in SAMPLE_JD_TT:
            ctx = context_from_ut1(jd_ut1)
            value = gmst(jd_ut1, ctx.jd_tt)
            self.assertGreaterEqual(value, 0.0)
            self.assertLess(value, 2.0 * math.pi)

    def test_gast_minus_gmst_is_equation_of_equinoxes(self):
        jd_ut1 = 2460000.5
        ctx = context_from_ut1(jd_ut1)
        t = _centuries(ctx.jd_tt)
        nut = nutation_iau2006(t)
        ee = equation_of_equinoxes(ctx.jd_tt, nut.dpsi_rad)
        diff = (gast(jd_ut1, ctx.jd_tt, nut.dpsi_rad)
                - gmst(jd_ut1, ctx.jd_tt) - ee) % (2.0 * math.pi)
        self.assertLess(min(diff, 2.0 * math.pi - diff), 1e-12)
        # 分点均差は章動の大きさ程度 (数秒角〜数十秒角) に収まる
        self.assertLess(abs(ee) / DAS2R, 120.0)


@unittest.skipUnless(HAS_ERFA, "pyerfa (検証用オラクル) が無い環境では skip")
class TestAgainstERFA(unittest.TestCase):
    """IAU SOFA の公式派生実装 ERFA との突き合わせ (製品依存ではない)。"""

    def test_obliquity(self):
        for jd in SAMPLE_JD_TT:
            mine = mean_obliquity_rad(_centuries(jd))
            self.assertAlmostEqual(mine, float(erfa.obl06(jd, 0.0)), places=13)

    def test_precession_angles(self):
        for jd in SAMPLE_JD_TT:
            out = erfa.p06e(jd, 0.0)
            angles = precession_angles(_centuries(jd))
            pairs = (
                (angles.psia_arcsec, out[1]), (angles.oma_arcsec, out[2]),
                (angles.epsa_arcsec, out[7]), (angles.chia_arcsec, out[8]),
                (angles.z_a_arcsec, out[9]), (angles.zeta_a_arcsec, out[10]),
                (angles.theta_a_arcsec, out[11]), (angles.p_a_arcsec, out[12]),
            )
            for mine, ref in pairs:
                self.assertAlmostEqual(mine, float(ref) / DAS2R, delta=1e-6)

    def test_fukushima_williams_angles(self):
        for jd in SAMPLE_JD_TT:
            gamb, phib, psib, epsa = erfa.pfw06(jd, 0.0)
            fw = fukushima_williams_angles(_centuries(jd))
            self.assertAlmostEqual(fw.gamma_rad, float(gamb), delta=1e-12)
            self.assertAlmostEqual(fw.phi_rad, float(phib), delta=1e-12)
            self.assertAlmostEqual(fw.psi_rad, float(psib), delta=1e-12)
            self.assertAlmostEqual(fw.epsa_rad, float(epsa), delta=1e-12)

    def test_precession_matrix(self):
        for jd in SAMPLE_JD_TT:
            mine = precession_matrix(_centuries(jd))
            ref = erfa.pmat06(jd, 0.0)
            self.assertLess(_max_matrix_diff(mine, ref), 1e-9)

    def test_nutation_iau2006(self):
        for jd in SAMPLE_JD_TT:
            result = nutation_iau2006(_centuries(jd))
            dpsi_ref, deps_ref = erfa.nut06a(jd, 0.0)
            self.assertAlmostEqual(result.dpsi_rad, float(dpsi_ref),
                                   delta=1e-6 * DAS2R)
            self.assertAlmostEqual(result.deps_rad, float(deps_ref),
                                   delta=1e-6 * DAS2R)

    def test_nutation_2000a(self):
        for jd in SAMPLE_JD_TT:
            dpsi, deps = nutation_2000a(_centuries(jd))
            dpsi_ref, deps_ref = erfa.nut00a(jd, 0.0)
            self.assertAlmostEqual(dpsi, float(dpsi_ref), delta=1e-6 * DAS2R)
            self.assertAlmostEqual(deps, float(deps_ref), delta=1e-6 * DAS2R)

    def test_nutation_matrix(self):
        for jd in SAMPLE_JD_TT:
            mine = nutation_matrix(_centuries(jd))
            ref = erfa.num06a(jd, 0.0)
            self.assertLess(_max_matrix_diff(mine, ref), 1e-9)

    def test_gmst_and_era(self):
        for jd_ut1 in SAMPLE_JD_TT:
            ctx = context_from_ut1(jd_ut1)
            self.assertAlmostEqual(
                earth_rotation_angle(jd_ut1), float(erfa.era00(jd_ut1, 0.0)),
                delta=1e-9,
            )
            self.assertAlmostEqual(
                gmst(jd_ut1, ctx.jd_tt),
                float(erfa.gmst06(jd_ut1, 0.0, ctx.jd_tt, 0.0)),
                delta=1e-9,
            )

    def test_equation_of_equinoxes(self):
        for jd in SAMPLE_JD_TT:
            t = _centuries(jd)
            nut = nutation_iau2006(t)
            mine = equation_of_equinoxes(jd, nut.dpsi_rad)
            ref = float(erfa.ee06a(jd, 0.0))
            self.assertAlmostEqual(mine, ref, delta=1e-9)


if __name__ == "__main__":
    unittest.main()
