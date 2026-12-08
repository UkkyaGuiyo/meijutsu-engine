"""astronomy.time (Phase 0): JD 変換・ΔT・時刻系分離のテスト。

ΔT の照合値は Astronomical Almanac の観測値テーブル
(1800: 13.7, 1850: 7.1, 1900: -2.72, 1920: 21.16, 1950: 29.15,
1975: 45.48, 1990: 56.86, 2000: 63.83)。多項式は当てはめのため、
観測値との差が 0.3 秒以内であることを確認する。
"""
import unittest

from meijutsu_engine.astronomy.models import CalculationStatus
from meijutsu_engine.astronomy.time import (
    context_from_utc,
    context_from_ut1,
    delta_t_for_jd,
    delta_t_for_year,
    gregorian_from_jd,
    jd_from_gregorian,
    tai_minus_utc,
    tdb_from_tt,
    tdb_minus_tt_seconds,
    tt_from_tdb,
    tt_from_ut1,
    ut1_from_tt,
    year_fraction_from_jd,
)
from meijutsu_engine.astronomy.time.eop import UnavailableEOPProvider


class TestJulianDay(unittest.TestCase):
    def test_j2000(self):
        self.assertEqual(jd_from_gregorian(2000, 1, 1, 12.0), 2451545.0)

    def test_midnight(self):
        self.assertEqual(jd_from_gregorian(2000, 1, 1), 2451544.5)

    def test_gregorian_from_jd_j2000(self):
        self.assertEqual(gregorian_from_jd(2451545.0), (2000, 1, 1, 0.5))

    def test_round_trip(self):
        for y, m, d in (
            (1800, 1, 1), (1850, 6, 15), (1900, 2, 28), (2000, 2, 29),
            (2024, 2, 29), (2100, 3, 1), (2399, 12, 31),
        ):
            jd = jd_from_gregorian(y, m, d, 12.0)
            yy, mm, dd, frac = gregorian_from_jd(jd)
            self.assertEqual((yy, mm, dd), (y, m, d))
            self.assertAlmostEqual(frac, 0.5, places=9)

    def test_year_fraction(self):
        jd = jd_from_gregorian(2000, 7, 1, 12.0)
        self.assertAlmostEqual(year_fraction_from_jd(jd), 2000.497, delta=0.005)
        jd = jd_from_gregorian(1990, 1, 1, 12.0)
        self.assertAlmostEqual(year_fraction_from_jd(jd), 1990.0, delta=0.001)


class TestDeltaT(unittest.TestCase):
    def test_observed_anchors(self):
        anchors = (
            (1800.0, 13.7), (1850.0, 7.1), (1900.0, -2.72), (1920.0, 21.16),
            (1950.0, 29.15), (1975.0, 45.48), (1990.0, 56.86), (2000.0, 63.83),
        )
        for year, observed in anchors:
            result = delta_t_for_year(year)
            self.assertIsNotNone(result.value_seconds)
            self.assertAlmostEqual(result.value_seconds, observed, delta=0.3,
                                   msg=f"year={year}")
            self.assertEqual(result.status, CalculationStatus.CALCULATED)

    def test_future_formula(self):
        # 2150 年: -20 + 32 * ((2150-1820)/100)^2 = 328.48 (接続式とも一致)
        self.assertAlmostEqual(
            delta_t_for_year(2150.0).value_seconds, 328.48, delta=1e-9
        )
        # 2200 年: -20 + 32 * 3.8^2 = 442.08
        self.assertAlmostEqual(
            delta_t_for_year(2200.0).value_seconds, 442.08, delta=1e-9
        )

    def test_sigma_at_2399(self):
        # E.L.I.S. 調査 #19 §7.4: 2399 年の ΔT 推定標準誤差は約 427 秒 (1σ)
        result = delta_t_for_year(2399.0)
        self.assertIsNotNone(result.sigma_seconds)
        self.assertGreaterEqual(result.sigma_seconds, 400.0)
        self.assertLessEqual(result.sigma_seconds, 455.0)
        self.assertEqual(
            result.status, CalculationStatus.TIME_SCALE_UNCERTAIN
        )

    def test_modern_prediction_segment_is_flagged(self):
        # 2005〜2050 区間は将来予測多項式。実測 (2010: 66.07) からは
        # ずれるが 1 秒以内に収まること、不確かさ付きで返ることを確認
        result = delta_t_for_year(2010.0)
        self.assertAlmostEqual(result.value_seconds, 66.07, delta=1.0)
        self.assertEqual(
            result.status, CalculationStatus.CALCULATED_WITH_UNCERTAINTY
        )
        self.assertGreaterEqual(result.sigma_seconds, 2.0)

    def test_out_of_range(self):
        for year in (1700.0, 1799.9, 2400.0, 3000.0):
            result = delta_t_for_year(year)
            self.assertIsNone(result.value_seconds)
            self.assertEqual(result.status, CalculationStatus.OUT_OF_RANGE)

    def test_delta_t_for_jd(self):
        jd = jd_from_gregorian(2000, 1, 1, 12.0)
        result = delta_t_for_jd(jd)
        self.assertAlmostEqual(result.value_seconds, 63.83, delta=0.3)


class TestTimeScales(unittest.TestCase):
    def test_leap_second_table(self):
        self.assertEqual(
            tai_minus_utc(jd_from_gregorian(2000, 1, 1, 12.0)), (32, False)
        )
        self.assertEqual(
            tai_minus_utc(jd_from_gregorian(2020, 1, 1, 12.0)), (37, True)
        )
        value, _ = tai_minus_utc(jd_from_gregorian(1970, 1, 1, 12.0))
        self.assertIsNone(value)

    def test_context_from_utc_j2000(self):
        ctx = context_from_utc(2451545.0)
        # 2000-01-01 12:00 UTC: TAI-UTC = 32 秒 → TT-UTC = 64.184 秒
        self.assertAlmostEqual((ctx.jd_tt - 2451545.0) * 86400.0, 64.184,
                               delta=0.01)
        self.assertEqual(ctx.ut1_basis, "leap_second_table")
        self.assertEqual(ctx.status, CalculationStatus.CALCULATED)
        self.assertIsNotNone(ctx.jd_ut1)
        self.assertIsNotNone(ctx.jd_tdb)

    def test_context_from_ut1_far_future(self):
        jd = jd_from_gregorian(2399, 6, 1, 12.0)
        ctx = context_from_ut1(jd)
        self.assertEqual(ctx.status, CalculationStatus.TIME_SCALE_UNCERTAIN)
        self.assertIsNotNone(ctx.jd_tt)

    def test_context_from_ut1_out_of_range(self):
        jd = jd_from_gregorian(1700, 1, 1, 12.0)
        ctx = context_from_ut1(jd)
        self.assertEqual(ctx.status, CalculationStatus.OUT_OF_RANGE)
        self.assertIsNone(ctx.jd_tt)

    def test_ut1_tt_round_trip(self):
        jd = 2460000.5
        self.assertAlmostEqual(ut1_from_tt(tt_from_ut1(jd, 69.0), 69.0), jd,
                               places=12)

    def test_tdb_tt_periodic_only(self):
        for jd in (2410000.0, 2451545.0, 2460000.5, 2500000.0):
            self.assertLess(abs(tdb_minus_tt_seconds(jd)), 0.002)

    def test_tdb_round_trip(self):
        jd = 2460000.5
        self.assertAlmostEqual(tt_from_tdb(tdb_from_tt(jd)), jd, delta=1e-9)


class TestEOPInterface(unittest.TestCase):
    def test_unavailable_provider_returns_none(self):
        provider = UnavailableEOPProvider()
        self.assertIsNone(provider.ut1_minus_utc(2451545.0))
        self.assertIsNone(provider.delta_t_observed(2451545.0))


if __name__ == "__main__":
    unittest.main()
