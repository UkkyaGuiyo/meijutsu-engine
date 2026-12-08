"""astronomy.frames.ayanamsa (Phase 4 先行): アヤナムシャのテスト。

検証方法:
- 既存 vedic アダプタ (Swiss Ephemeris の get_ayanamsa_ex_ut) を
  テスト専用オラクルとして突き合わせる。許容差 2 秒角は、歳差
  モデルの差 (IAU 2006 の古典角多項式 vs Swiss の Vondrák 2011 系)
  に由来する実測の最大残差 (1900〜2400 年で約 0.83 秒角) を
  余裕をもって包む値。製品コードは pyswisseph に依存しない。
- Lahiri はインド暦の定義 (1956-03-21 に真アヤナムシャ
  23°15′00″) でも検証する。
- 定数は出典を明示できるものだけが登録されていることを、定義に
  source が入っていることで確認する (数値の推測登録を防ぐ)。
"""
import unittest

from meijutsu_engine.astronomy.frames.ayanamsa import (
    ayanamsa,
    defined_ayanamshas,
    definition_of,
    unresolved_ayanamshas,
)
from meijutsu_engine.astronomy.models import CalculationStatus
from meijutsu_engine.astronomy.time import delta_t_for_jd
from meijutsu_engine.vedic.ephemeris import (
    EphemerisUnavailableError,
    SiderealEphemerisAdapter,
)

try:
    _ADAPTERS = {mode: SiderealEphemerisAdapter(ayanamsha=mode)
                 for mode in ("lahiri", "raman", "krishnamurti", "fagan_bradley")}
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    _ADAPTERS = {}
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

ARCSEC = 1.0 / 3600.0
MODES = ("lahiri", "raman", "krishnamurti", "fagan_bradley")
SAMPLE_JDS_UT = (2415020.0, 2435553.5, 2451545.0, 2460000.5, 2480000.0)


def _jd_tt(jd_ut: float) -> float:
    dt = delta_t_for_jd(jd_ut)
    assert dt.value_seconds is not None
    return jd_ut + dt.value_seconds / 86400.0


class TestDefinitions(unittest.TestCase):
    def test_four_modes_defined_with_sources(self):
        self.assertEqual(set(defined_ayanamshas()), set(MODES))
        for mode in MODES:
            definition = definition_of(mode)
            self.assertIsNotNone(definition)
            self.assertTrue(definition.source, f"{mode} の出典が空")
            self.assertGreater(definition.value_at_epoch_deg, 0.0)

    def test_unresolved_registry_has_no_defined_mode(self):
        unresolved = unresolved_ayanamshas()
        for mode in MODES:
            self.assertNotIn(mode, unresolved)

    def test_unknown_mode_raises(self):
        with self.assertRaises(ValueError):
            ayanamsa("true_pushya", 2451545.0)
        self.assertIsNone(definition_of("true_pushya"))


class TestAyanamsaOracle(unittest.TestCase):
    @requires_swe
    def test_matches_swiss_within_two_arcsec(self):
        for mode in MODES:
            for jd_ut in SAMPLE_JDS_UT:
                expected = _ADAPTERS[mode].ayanamsha(jd_ut)
                result = ayanamsa(mode, _jd_tt(jd_ut))
                self.assertEqual(result.status, CalculationStatus.CALCULATED)
                diff = abs(result.value_deg - expected)
                self.assertLess(diff, 2 * ARCSEC,
                                f"{mode} jd={jd_ut}: diff={diff * 3600:.3f} arcsec")

    @requires_swe
    def test_mean_value_differs_by_nutation(self):
        # 平均アヤナムシャは真の値から章動 Δψ の分だけずれる。
        # 章動込みでオラクルに一致し、章動なしでは一致しない
        # (= オラクルが真アヤナムシャであることの裏付け)
        jd_ut = 2451545.0
        expected = _ADAPTERS["lahiri"].ayanamsha(jd_ut)
        jd_tt = _jd_tt(jd_ut)
        true_result = ayanamsa("lahiri", jd_tt, include_nutation=True)
        mean_result = ayanamsa("lahiri", jd_tt, include_nutation=False)
        self.assertLess(abs(true_result.value_deg - expected), 2 * ARCSEC)
        self.assertGreater(abs(mean_result.value_deg - expected), 2 * ARCSEC)
        self.assertAlmostEqual(mean_result.value_deg, mean_result.mean_value_deg,
                               places=12)


class TestAyanamsaProperties(unittest.TestCase):
    def test_lahiri_indian_calendar_anchor(self):
        # 1956-03-21 (JD 2435553.5 TT) に真アヤナムシャ = 23°15′00″
        result = ayanamsa("lahiri", 2435553.5)
        self.assertAlmostEqual(result.value_deg, 23.25, delta=15 * ARCSEC)

    def test_increases_about_50_arcsec_per_year(self):
        a = ayanamsa("lahiri", 2451545.0, include_nutation=False)
        b = ayanamsa("lahiri", 2451545.0 + 365.25, include_nutation=False)
        rate = (b.mean_value_deg - a.mean_value_deg) * 3600.0
        self.assertGreater(rate, 49.0)
        self.assertLess(rate, 51.5)

    def test_epoch_value_is_the_registered_constant(self):
        for mode in MODES:
            definition = definition_of(mode)
            result = ayanamsa(mode, definition.epoch_jd_tt,
                              include_nutation=False)
            self.assertAlmostEqual(result.mean_value_deg,
                                   definition.value_at_epoch_deg, places=9,
                                   msg=mode)

    def test_modes_differ(self):
        jd = 2451545.0
        values = {m: ayanamsa(m, jd, include_nutation=False).mean_value_deg
                  for m in MODES}
        self.assertLess(values["raman"], values["krishnamurti"])
        self.assertLess(values["krishnamurti"], values["lahiri"])
        self.assertLess(values["lahiri"], values["fagan_bradley"])


if __name__ == "__main__":
    unittest.main()
