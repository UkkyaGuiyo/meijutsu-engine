"""西洋占星術の時間軸 (Phase 15) のテスト。

検証の要点:
- セカンダリープログレッション: 小数年齢 A の位置が「出生 + A 日」の
  エフェメリス位置と一致すること (アダプタで直接計算した値と照合)。
- ソーラーアーク: 真のアーク (プログレス太陽 − 出生太陽) と
  Naibod (年齢 × 0.98564733 度) の両方式。
- ソーラーリターン: 探索した時刻で太陽黄経が出生黄経と一致すること。
- トランジット: 太陽回帰時刻でのトランジット太陽 = 出生太陽の合
  (既知の天文的事実) と、オーブ 1 度の分離。
- プロフェクション: 年齢 → ハウスの対応 (0歳=1、11歳=12、12歳=1、24歳=1)。
pyswisseph が無い環境では、天体計算を要するテストは skip する。
"""
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.western import (
    EphemerisUnavailableError,
    SwissEphemerisAdapter,
    annual_profection,
    annual_profection_on,
    build_noon_chart,
    build_secondary_progression,
    build_solar_arc,
    build_solar_return_chart,
    build_transits,
    build_western_chart,
    find_solar_return_time,
    fractional_age,
)

try:
    SwissEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

TOKYO = (35.6762, 139.6503)
BIRTH_LOCAL = datetime(1990, 3, 24, 10, 30)


def _to_local(utc_dt, tz_name):
    return utc_dt.astimezone(ZoneInfo(tz_name)).replace(tzinfo=None)


@requires_swe
class TestTransit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.natal = build_western_chart(BIRTH_LOCAL, "Asia/Tokyo", *TOKYO)

    def test_sun_conjunct_natal_sun_at_solar_return(self):
        # 太陽回帰の時刻には、トランジット太陽が出生太陽と正確に合になる
        # (ソーラーリターンの定義そのもの = 既知の天文的事実)
        return_utc = find_solar_return_time(self.natal, 2024)
        transit = build_transits(
            self.natal, _to_local(return_utc, "Asia/Tokyo"), "Asia/Tokyo"
        )
        hits = [
            a
            for a in transit.aspects
            if a.moving_body == "sun" and a.natal_body == "sun"
            and a.aspect == "conjunction"
        ]
        self.assertEqual(len(hits), 1)
        self.assertLess(hits[0].orb, 0.01)
        self.assertEqual(hits[0].orb_limit, 1.0)

    def test_applying_and_separating(self):
        # 回帰の 12 時間前は接近中 (applying)、12 時間後は分離中 (separating)
        return_utc = find_solar_return_time(self.natal, 2024)
        before = build_transits(
            self.natal,
            _to_local(return_utc - timedelta(hours=12), "Asia/Tokyo"),
            "Asia/Tokyo",
        )
        after = build_transits(
            self.natal,
            _to_local(return_utc + timedelta(hours=12), "Asia/Tokyo"),
            "Asia/Tokyo",
        )

        def sun_sun(chart):
            return [
                a
                for a in chart.aspects
                if a.moving_body == "sun" and a.natal_body == "sun"
                and a.aspect == "conjunction"
            ]

        self.assertEqual(len(sun_sun(before)), 1)
        self.assertEqual(sun_sun(before)[0].state, "applying")
        self.assertEqual(len(sun_sun(after)), 1)
        self.assertEqual(sun_sun(after)[0].state, "separating")

    def test_transit_orb_is_tight_and_separate(self):
        # 出生から 2 日後: トランジット太陽は出生太陽から約 2 度先。
        # トランジット用オーブ (1 度) では合にならない
        target = _to_local(self.natal.utc_datetime + timedelta(days=2), "Asia/Tokyo")
        transit = build_transits(self.natal, target, "Asia/Tokyo")
        self.assertFalse(
            any(
                a.moving_body == "sun" and a.natal_body == "sun"
                for a in transit.aspects
            )
        )
        for a in transit.aspects:
            self.assertEqual(a.orb_limit, 1.0)
        # 設定でオーブを広げれば同じペアが拾える (設定が効いていること)
        wide = build_transits(
            self.natal,
            target,
            "Asia/Tokyo",
            MeijutsuConfig(western_transit_orb=3.0),
        )
        self.assertTrue(
            any(
                a.moving_body == "sun" and a.natal_body == "sun"
                and a.aspect == "conjunction"
                for a in wide.aspects
            )
        )


@requires_swe
class TestSecondaryProgression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.natal = build_western_chart(BIRTH_LOCAL, "Asia/Tokyo", *TOKYO)
        cls.adapter = SwissEphemerisAdapter()

    def test_age_30_matches_ephemeris_plus_30_days(self):
        # 対象 = 出生 + 30 年分 (365.2422 日 × 30) → 小数年齢はちょうど 30。
        # プログレス位置は「出生 + 30 日」のエフェメリスと一致するはず
        target_utc = self.natal.utc_datetime + timedelta(days=30 * 365.2422)
        prog = build_secondary_progression(
            self.natal, _to_local(target_utc, "Asia/Tokyo"), "Asia/Tokyo"
        )
        self.assertAlmostEqual(prog.age, 30.0, places=9)
        jd = self.adapter.julian_day_ut(
            self.natal.utc_datetime + timedelta(days=30)
        )
        self.assertAlmostEqual(prog.julian_day, jd, places=9)
        for body in ("sun", "moon", "mars", "saturn"):
            direct = self.adapter.body_position(jd, body)
            self.assertAlmostEqual(
                prog.bodies[body].longitude, direct.longitude, places=9, msg=body
            )
            self.assertAlmostEqual(
                prog.bodies[body].speed_longitude,
                direct.speed_longitude,
                places=9,
                msg=body,
            )

    def test_fractional_age(self):
        birth = self.natal.utc_datetime
        self.assertAlmostEqual(
            fractional_age(birth, birth + timedelta(days=365.2422)), 1.0, places=9
        )
        self.assertAlmostEqual(fractional_age(birth, birth), 0.0, places=12)

    def test_angles_are_undetermined(self):
        # プログレスの ASC・MC は方式が割れるため計算しない (判定不能)
        target_utc = self.natal.utc_datetime + timedelta(days=10 * 365.2422)
        prog = build_secondary_progression(
            self.natal, _to_local(target_utc, "Asia/Tokyo"), "Asia/Tokyo"
        )
        self.assertIsNone(prog.ascendant)
        self.assertIsNone(prog.midheaven)
        self.assertTrue(any("ASC" in note for note in prog.notes))
        for pos in prog.bodies.values():
            self.assertIsNone(pos.house)

    def test_aspects_are_computed(self):
        target_utc = self.natal.utc_datetime + timedelta(days=20 * 365.2422)
        prog = build_secondary_progression(
            self.natal, _to_local(target_utc, "Asia/Tokyo"), "Asia/Tokyo"
        )
        # プログレス同士・出生図との両方のアスペクトが返る形になっている
        self.assertIsInstance(prog.aspects_within, tuple)
        self.assertIsInstance(prog.aspects_to_natal, tuple)
        for a in prog.aspects_to_natal:
            self.assertIn(a.moving_body, prog.bodies)
            self.assertIn(a.natal_body, self.natal.bodies)


@requires_swe
class TestSolarArc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.natal = build_western_chart(BIRTH_LOCAL, "Asia/Tokyo", *TOKYO)
        cls.adapter = SwissEphemerisAdapter()
        cls.target_utc = cls.natal.utc_datetime + timedelta(days=30 * 365.2422)
        cls.target_local = _to_local(cls.target_utc, "Asia/Tokyo")

    def test_true_arc(self):
        chart = build_solar_arc(self.natal, self.target_local, "Asia/Tokyo")
        self.assertEqual(chart.method, "true")
        jd = self.adapter.julian_day_ut(
            self.natal.utc_datetime + timedelta(days=30)
        )
        progressed_sun = self.adapter.body_position(jd, "sun").longitude
        expected = (progressed_sun - self.natal.bodies["sun"].longitude) % 360.0
        self.assertAlmostEqual(chart.arc, expected, places=9)
        # 全天体に同じアークが加算されている
        for body, pos in self.natal.bodies.items():
            self.assertAlmostEqual(
                chart.bodies[body].longitude,
                (pos.longitude + chart.arc) % 360.0,
                places=9,
                msg=body,
            )
        self.assertAlmostEqual(
            chart.ascendant, (self.natal.ascendant + chart.arc) % 360.0, places=9
        )

    def test_naibod_arc(self):
        config = MeijutsuConfig(western_solar_arc_method="naibod")
        chart = build_solar_arc(self.natal, self.target_local, "Asia/Tokyo", config)
        self.assertEqual(chart.method, "naibod")
        self.assertAlmostEqual(chart.age, 30.0, places=9)
        self.assertAlmostEqual(chart.arc, (30.0 * 0.98564733) % 360.0, places=7)
        # 真のアークとは (この年齢では) 一致しない = 方式が実際に切り替わる
        true_chart = build_solar_arc(self.natal, self.target_local, "Asia/Tokyo")
        self.assertNotAlmostEqual(chart.arc, true_chart.arc, places=3)


@requires_swe
class TestSolarReturn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.natal = build_western_chart(BIRTH_LOCAL, "Asia/Tokyo", *TOKYO)
        cls.adapter = SwissEphemerisAdapter()

    def test_return_time_sun_matches_natal(self):
        return_utc = find_solar_return_time(self.natal, 2024)
        jd = self.adapter.julian_day_ut(return_utc)
        sun = self.adapter.body_position(jd, "sun").longitude
        self.assertAlmostEqual(
            sun, self.natal.bodies["sun"].longitude, places=4
        )
        # リターンは誕生日 (3/24) の前後にずれる。2024 年は 3/23 (UTC)
        self.assertEqual(return_utc.year, 2024)
        self.assertEqual(return_utc.month, 3)
        self.assertIn(return_utc.day, (23, 24))

    def test_return_time_is_place_independent(self):
        # 時刻そのものは場所に依存しない (変わるのは ASC・MC・ハウス)
        t1 = find_solar_return_time(self.natal, 2025)
        chart_tokyo = build_solar_return_chart(
            self.natal, 2025, "Asia/Tokyo", *TOKYO
        )
        chart_london = build_solar_return_chart(
            self.natal, 2025, "Europe/London", 51.5074, -0.1278
        )
        self.assertEqual(chart_tokyo.metadata["solar_return_utc"], t1.isoformat())
        self.assertEqual(chart_london.metadata["solar_return_utc"], t1.isoformat())
        self.assertEqual(chart_tokyo.chart_kind, "solar_return")
        # 太陽黄経は両チャートで出生値に一致する
        for chart in (chart_tokyo, chart_london):
            self.assertAlmostEqual(
                chart.bodies["sun"].longitude,
                self.natal.bodies["sun"].longitude,
                places=4,
            )
        # 場所が違えば ASC は異なる
        self.assertNotAlmostEqual(
            chart_tokyo.ascendant, chart_london.ascendant, places=3
        )


@requires_swe
class TestProfection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.natal = build_western_chart(BIRTH_LOCAL, "Asia/Tokyo", *TOKYO)

    def test_age_to_house(self):
        # (年齢 mod 12) + 1: 0歳=1、11歳=12、12歳=1、24歳=1
        self.assertEqual(annual_profection(self.natal, 0).house, 1)
        self.assertEqual(annual_profection(self.natal, 11).house, 12)
        self.assertEqual(annual_profection(self.natal, 12).house, 1)
        self.assertEqual(annual_profection(self.natal, 24).house, 1)

    def test_sign_and_ruler_follow_asc(self):
        # ASC は蟹座 (この出生図)。0 歳は蟹座 = 第 1 ハウス、年主は月
        p0 = annual_profection(self.natal, 0)
        self.assertEqual(p0.sign, "cancer")
        self.assertEqual(p0.ruler, "moon")
        self.assertTrue(p0.determined)
        # 1 歳は次のサイン獅子座、年主は太陽
        p1 = annual_profection(self.natal, 1)
        self.assertEqual(p1.house, 2)
        self.assertEqual(p1.sign, "leo")
        self.assertEqual(p1.ruler, "sun")

    def test_noon_chart_is_undetermined(self):
        # 出生時刻不明 (ヌーンチャート) では実 ASC が無いため判定不能
        noon = build_noon_chart(BIRTH_LOCAL.date(), "Asia/Tokyo", *TOKYO)
        result = annual_profection(noon, 5)
        self.assertFalse(result.determined)
        self.assertIsNone(result.house)
        self.assertIsNone(result.sign)
        self.assertIsNone(result.ruler)
        self.assertIsNotNone(result.reason)

    def test_profection_on_date(self):
        # 誕生日 (3/24 10:30) の前後で満年齢が切り替わる
        before = annual_profection_on(
            self.natal, datetime(2020, 3, 24, 10, 29), "Asia/Tokyo"
        )
        self.assertEqual(before.age, 29)
        after = annual_profection_on(
            self.natal, datetime(2020, 3, 24, 10, 30), "Asia/Tokyo"
        )
        self.assertEqual(after.age, 30)
        self.assertEqual(after.house, (30 % 12) + 1)

    def test_invalid_age(self):
        with self.assertRaises(ValueError):
            annual_profection(self.natal, -1)


if __name__ == "__main__":
    unittest.main()
