"""astronomy.lunar.events (Phase 3 先行): Brent 法と黄経交差探索のテスト。

検証方法:
- 解析関数 (線形運動) では厳密解と突き合わせる。
- Swiss Ephemeris の位置関数を渡した場合は、既存の宿曜モジュール
  (Swiss-backed の二分法探索) の朔・中気の結果と突き合わせる。
  製品コードは pyswisseph に依存せず、位置関数はテスト側が与える。
"""
import math
import unittest

from meijutsu_engine.astronomy.lunar.events import (
    brent_root,
    find_phase_crossing,
    next_longitude_crossing,
    next_new_moon,
    wrap180,
)
from meijutsu_engine.western.ephemeris import (
    EphemerisUnavailableError,
    SwissEphemerisAdapter,
)

try:
    _ADAPTER = SwissEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    _ADAPTER = None
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

JD0 = 2451545.0  # 2000-01-01 12:00 UT


class TestWrap180(unittest.TestCase):
    def test_wrap(self):
        self.assertEqual(wrap180(0.0), 0.0)
        self.assertEqual(wrap180(180.0), 180.0)
        self.assertEqual(wrap180(-180.0), 180.0)
        self.assertAlmostEqual(wrap180(270.0), -90.0)
        self.assertAlmostEqual(wrap180(-270.0), 90.0)
        self.assertAlmostEqual(wrap180(720.5), 0.5)


class TestBrentRoot(unittest.TestCase):
    def test_sin(self):
        root = brent_root(math.sin, 3.0, 3.5)
        self.assertAlmostEqual(root, math.pi, places=9)

    def test_polynomial(self):
        root = brent_root(lambda x: x * x - 2.0, 1.0, 2.0)
        self.assertAlmostEqual(root, math.sqrt(2.0), places=10)

    def test_endpoint_root(self):
        self.assertEqual(brent_root(lambda x: x - 1.0, 1.0, 5.0), 1.0)

    def test_same_sign_raises(self):
        with self.assertRaises(ValueError):
            brent_root(lambda x: x * x + 1.0, -1.0, 1.0)


def _linear_longitude(rate_deg_per_day: float, offset_deg: float):
    def fn(t: float) -> float:
        return (offset_deg + rate_deg_per_day * (t - JD0)) % 360.0

    return fn


class TestAnalyticCrossings(unittest.TestCase):
    def test_longitude_crossing_linear(self):
        # 太陽様の線形運動: 280° から 0.9856°/日。目標 300° は
        # (300-280)/0.9856 日後に通過する
        sun = _linear_longitude(0.9856, 280.0)
        expected = JD0 + 20.0 / 0.9856
        got = next_longitude_crossing(sun, 300.0, JD0)
        self.assertIsNotNone(got)
        self.assertAlmostEqual(got, expected, places=7)

    def test_longitude_crossing_wraps(self):
        # 350° から進んで 10° を通過する (0° を跨ぐ)
        sun = _linear_longitude(1.0, 350.0)
        got = next_longitude_crossing(sun, 10.0, JD0)
        self.assertAlmostEqual(got, JD0 + 20.0, places=7)

    def test_new_moon_linear(self):
        # 月: 100° から 13.176°/日、太陽: 280° から 0.9856°/日。
        # 離角は 180° から 12.1904°/日で増え、360° (=合) に達するのは
        # 180/12.1904 日後
        moon = _linear_longitude(13.176, 100.0)
        sun = _linear_longitude(0.9856, 280.0)
        expected = JD0 + 180.0 / (13.176 - 0.9856)
        got = next_new_moon(moon, sun, JD0)
        self.assertIsNotNone(got)
        self.assertAlmostEqual(got, expected, places=6)

    def test_not_found_returns_none(self):
        sun = _linear_longitude(0.9856, 280.0)
        # 300° の通過は約 20.3 日後。max_days=5 では見つからない
        self.assertIsNone(next_longitude_crossing(sun, 300.0, JD0, max_days=5.0))

    def test_find_phase_crossing_direct(self):
        phase = lambda t: wrap180((t - JD0) * 10.0 - 30.0)
        got = find_phase_crossing(phase, JD0, max_days=10.0, step_days=0.5)
        self.assertAlmostEqual(got, JD0 + 3.0, places=7)


class TestSwissBackedCrossings(unittest.TestCase):
    """Swiss-backed 位置関数での照合 (オラクルは宿曜モジュールの探索)。"""

    def _sun(self, t: float) -> float:
        return _ADAPTER.body_position(t, "sun").longitude

    def _moon(self, t: float) -> float:
        return _ADAPTER.body_position(t, "moon").longitude

    @requires_swe
    def test_new_moon_matches_sukuyo(self):
        from meijutsu_engine.sukuyo.lunisolar import LunisolarCalendar

        calendar = LunisolarCalendar()
        for jd_start in (2451545.0, 2460000.5, 2430000.0):
            expected = calendar._next_new_moon(jd_start)
            got = next_new_moon(self._moon, self._sun, jd_start)
            self.assertIsNotNone(got)
            self.assertAlmostEqual(got, expected, delta=1e-5,
                                   msg=f"jd_start={jd_start}")

    @requires_swe
    def test_new_moon_known_event(self):
        # 公知の新月: 2000-01-06 18:14 UTC (JD ≈ 2451550.26)
        got = next_new_moon(self._moon, self._sun, 2451545.0)
        self.assertIsNotNone(got)
        self.assertAlmostEqual(got, 2451550.26, delta=0.01)

    @requires_swe
    def test_solar_term_crossing_matches_sukuyo(self):
        from meijutsu_engine.sukuyo.lunisolar import LunisolarCalendar

        calendar = LunisolarCalendar()
        # 宿曜側の探索窓は 35 日 (朔を起点に使う設計) のため、交差が
        # その範囲に入る開始日を選ぶ
        for jd_start, target in ((2451545.0, 300.0), (2460000.5, 0.0),
                                 (2430030.0, 330.0)):
            expected = calendar._zhongqi_instant(jd_start, target)
            # 汎用探索は任意の開始日から探すため、探索範囲は 1 年分
            # 与える (宿曜側は朔を起点にするため範囲が短くて済む)
            got = next_longitude_crossing(self._sun, target, jd_start,
                                          max_days=400.0)
            self.assertIsNotNone(got)
            self.assertAlmostEqual(got, expected, delta=1e-5,
                                   msg=f"jd_start={jd_start} target={target}")


if __name__ == "__main__":
    unittest.main()
