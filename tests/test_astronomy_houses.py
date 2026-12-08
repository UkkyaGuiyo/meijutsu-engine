"""astronomy.houses (Phase 3 先行): ASC / MC とハウスカスプのテスト。

検証方法:
- Swiss Ephemeris (western アダプタ) をテスト専用オラクルとして
  突き合わせる。製品コードは pyswisseph に依存しない。
- オラクルへ渡す JD (UT) を jd_ut1 とし、jd_tt は astronomy.time の
  ΔT モデルで導く。GAST の TT 依存項は小さいため、この構成で
  ASC / MC は現代の日時で 1 秒角以内、カスプも 2 秒角以内で
  一致する (ΔT モデル自体の検証は Phase 0 の time テストの担当)。
- 定義不能の扱い (フォールバックしないこと) は状態で検証する。

pyswisseph が無い環境ではオラクル照合テストを skip する。
"""
import unittest

from meijutsu_engine.astronomy.houses import (
    HOUSE_SYSTEMS,
    chart_angles,
    house_cusps,
)
from meijutsu_engine.astronomy.models import CalculationStatus
from meijutsu_engine.astronomy.time import delta_t_for_jd
from meijutsu_engine.western.ephemeris import (
    EphemerisUnavailableError,
    HouseCalculationError,
    SwissEphemerisAdapter,
)

try:
    _ADAPTER = SwissEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    _ADAPTER = None
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

ARCSEC = 1.0 / 3600.0

# (JD_UT, 緯度, 経度東経)
CASES = (
    (2451545.0, 35.6762, 139.6503),    # 2000-01-01 12:00 UT, 東京
    (2460000.5, 51.5074, -0.1278),     # ロンドン
    (2461000.0, -33.8688, 151.2093),   # シドニー
    (2430000.0, 40.7128, -74.0060),    # ニューヨーク
    (2470000.0, 64.0, 20.0),           # 高緯度 (極圏内)
    (2451545.0, -45.0, -70.0),         # 南半球
)


def _jd_tt(jd_ut: float) -> float:
    dt = delta_t_for_jd(jd_ut)
    assert dt.value_seconds is not None
    return jd_ut + dt.value_seconds / 86400.0


def _angdiff(a: float, b: float) -> float:
    return ((a - b + 180.0) % 360.0) - 180.0


class TestChartAnglesOracle(unittest.TestCase):
    @requires_swe
    def test_asc_mc_match_swiss(self):
        for jd, lat, lon in CASES:
            _cusps, asc_ref, mc_ref = _ADAPTER.houses(jd, lat, lon, "whole_sign")
            angles = chart_angles(jd, _jd_tt(jd), lat, lon)
            self.assertEqual(angles.status, CalculationStatus.CALCULATED)
            self.assertLess(abs(_angdiff(angles.ascendant_deg, asc_ref)), 2 * ARCSEC,
                            f"ASC jd={jd} lat={lat}")
            self.assertLess(abs(_angdiff(angles.mc_deg, mc_ref)), 2 * ARCSEC,
                            f"MC jd={jd} lat={lat}")


class TestHouseCuspsOracle(unittest.TestCase):
    @requires_swe
    def test_all_systems_match_swiss(self):
        for system in HOUSE_SYSTEMS:
            for jd, lat, lon in CASES:
                ref, _asc, _mc = _ADAPTER.houses(jd, lat, lon, system)
                result = house_cusps(jd, _jd_tt(jd), lat, lon, system)
                self.assertEqual(result.status, CalculationStatus.CALCULATED,
                                 f"{system} jd={jd} lat={lat}")
                self.assertIsNotNone(result.cusps)
                for i, (mine, expected) in enumerate(zip(result.cusps, ref)):
                    self.assertLess(
                        abs(_angdiff(mine, expected)), 2 * ARCSEC,
                        f"{system} cusp{i + 1} jd={jd} lat={lat} lon={lon}",
                    )


class TestHouseStructure(unittest.TestCase):
    JD = 2451545.0
    LAT, LON = 35.6762, 139.6503

    def _cusps(self, system):
        result = house_cusps(self.JD, _jd_tt(self.JD), self.LAT, self.LON, system)
        self.assertEqual(result.status, CalculationStatus.CALCULATED)
        return result

    def test_whole_sign_cusps_are_sign_starts(self):
        result = self._cusps("whole_sign")
        asc_sign = int(result.ascendant_deg // 30.0)
        for i, cusp in enumerate(result.cusps):
            self.assertEqual(cusp, 30.0 * ((asc_sign + i) % 12))

    def test_equal_cusps_spacing(self):
        result = self._cusps("equal")
        self.assertAlmostEqual(result.cusps[0], result.ascendant_deg, places=12)
        for i in range(12):
            nxt = result.cusps[(i + 1) % 12]
            self.assertAlmostEqual(_angdiff(nxt, result.cusps[i]) % 360.0, 30.0, places=9)

    def test_opposite_cusps_differ_by_180(self):
        for system in HOUSE_SYSTEMS:
            result = self._cusps(system)
            for i in range(6):
                diff = abs(_angdiff(result.cusps[i + 6], result.cusps[i]))
                self.assertAlmostEqual(diff, 180.0, places=9, msg=system)
            if system == "whole_sign":
                # whole sign ではカスプはサイン境界そのもので、
                # ASC / MC の度数とは一致しない (定義どおり)
                continue
            self.assertAlmostEqual(result.cusps[0], result.ascendant_deg, places=12)
            if system == "equal":
                # equal は ASC 基準の等分のため、第 10 カスプは
                # 定義上 MC とは一致しない (MC はハウス内に落ちる)
                continue
            self.assertAlmostEqual(result.cusps[9], result.mc_deg, places=12)

    def test_intermediate_cusps_in_quadrant_arcs(self):
        # 中間カスプは MC→ASC→IC の順方向弧の中に順序どおり入る
        for system in ("porphyry", "placidus", "koch", "regiomontanus", "campanus"):
            result = self._cusps(system)
            c = result.cusps
            arc_total = _angdiff(c[0], c[9]) % 360.0
            d11 = _angdiff(c[10], c[9]) % 360.0
            d12 = _angdiff(c[11], c[9]) % 360.0
            self.assertLess(0.0, d11, msg=system)
            self.assertLess(d11, d12, msg=system)
            self.assertLess(d12, arc_total, msg=system)


class TestUndefinedHandling(unittest.TestCase):
    def test_placidus_high_latitude_is_undefined_not_fallback(self):
        jd = 2451545.0
        result = house_cusps(jd, _jd_tt(jd), 70.0, 20.0, "placidus")
        self.assertEqual(result.status, CalculationStatus.UNDEFINED)
        self.assertIsNone(result.cusps)
        # フォールバックしていないこと: ASC / MC は返るが porphyry の
        # カスプが紛れ込んでいない
        self.assertIsNotNone(result.ascendant_deg)
        self.assertIsNotNone(result.mc_deg)

    def test_koch_high_latitude_is_undefined(self):
        jd = 2451545.0
        result = house_cusps(jd, _jd_tt(jd), 70.0, 20.0, "koch")
        self.assertEqual(result.status, CalculationStatus.UNDEFINED)
        self.assertIsNone(result.cusps)

    def test_placidus_polar_circle_boundary(self):
        # 極圏境界 (90° − ε ≈ 66.56°) の内側では計算でき、外側では不能
        jd = 2451545.0
        inside = house_cusps(jd, _jd_tt(jd), 66.5, 20.0, "placidus")
        self.assertEqual(inside.status, CalculationStatus.CALCULATED)
        outside = house_cusps(jd, _jd_tt(jd), 67.0, 20.0, "placidus")
        self.assertEqual(outside.status, CalculationStatus.UNDEFINED)

    def test_regiomontanus_still_defined_at_high_latitude(self):
        jd = 2451545.0
        result = house_cusps(jd, _jd_tt(jd), 80.0, 20.0, "regiomontanus")
        self.assertEqual(result.status, CalculationStatus.CALCULATED)
        self.assertIsNotNone(result.cusps)

    def test_pole_is_undefined_for_all_systems(self):
        jd = 2451545.0
        for system in HOUSE_SYSTEMS:
            result = house_cusps(jd, _jd_tt(jd), 90.0, 20.0, system)
            self.assertEqual(result.status, CalculationStatus.UNDEFINED, msg=system)
            self.assertIsNone(result.cusps)
            self.assertIsNone(result.ascendant_deg)

    @requires_swe
    def test_swiss_also_fails_where_we_return_undefined(self):
        # 参照実装も同じ地点・方式で計算不能になることの確認
        for system in ("placidus", "koch"):
            with self.assertRaises(HouseCalculationError):
                _ADAPTER.houses(2451545.0, 70.0, 20.0, system)

    def test_unknown_system_raises(self):
        with self.assertRaises(ValueError):
            house_cusps(2451545.0, _jd_tt(2451545.0), 35.0, 139.0, "alcabitius")

    def test_invalid_latitude_raises(self):
        with self.assertRaises(ValueError):
            house_cusps(2451545.0, _jd_tt(2451545.0), 91.0, 139.0, "equal")
        with self.assertRaises(ValueError):
            chart_angles(2451545.0, _jd_tt(2451545.0), -90.5, 139.0)


if __name__ == "__main__":
    unittest.main()
