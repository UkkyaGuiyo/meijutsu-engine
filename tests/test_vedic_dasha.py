"""インド占星術 (Phase 18) ヴィムショッタリ・ダシャーのテスト。

検証方針:
- 配分表・順序は E.L.I.S. 調査 #05 §5-1 の確定表 (合計 120 年) と照合する。
- 角度比例法の残量は、ナクシャトラ内の月の位置から手計算で検証する
  (開始直後 = ほぼ全期間、半分 = 半分、終了直前 = ほぼ 0)。
- 下位ダシャーの按分は §5-4 の再帰規則 (親期間 × 対象年数 / 120) で
  検証する (木星マハー 16 年での土星アンタル = 16 × 19 / 120 年)。
- 時間比例法は角度比例法と近接するが完全には一致しないこと、入宿・
  出宿時刻が出生を挟むことを検証する。
pyswisseph が無い環境では、実チャートを使うテストは skip する
(純粋な期間計算のテストは全環境で動作する)。
"""
import unittest
from datetime import datetime, timedelta, timezone

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.vedic import (
    EphemerisUnavailableError,
    GrahaPosition,
    LagnaPosition,
    SiderealEphemerisAdapter,
    VedicChart,
    add_years,
    build_vedic_chart,
    build_vimshottari,
    dasha_at,
    dasha_balance,
    mahadasha_periods,
    nakshatra_of,
    subdivide_period,
)
from meijutsu_engine.vedic.constants import (
    DASHA_ORDER,
    DASHA_TOTAL_YEARS,
    DASHA_YEARS,
    GRAHAS,
    NAKSHATRAS,
    SIGNS,
)
from meijutsu_engine.vedic.dasha import DashaPeriod

try:
    SiderealEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

TOKYO = (35.6762, 139.6503)
BIRTH = datetime(1990, 3, 24, 10, 30)
BIRTH_UTC = datetime(1990, 3, 24, 1, 30, tzinfo=timezone.utc)


def make_chart(moon_longitude: float, birth_utc: datetime) -> VedicChart:
    """月の黄経だけを指定した最小のフェイクチャートを作る。"""
    grahas = {}
    for body in GRAHAS:
        lon = moon_longitude if body == "moon" else 0.0
        sign_index = int(lon // 30)
        grahas[body] = GrahaPosition(
            body=body,
            longitude=lon,
            latitude=0.0,
            distance=1.0,
            speed_longitude=1.0,
            retrograde=False,
            sign=SIGNS[sign_index],
            sign_index=sign_index,
            degree_in_sign=lon - sign_index * 30.0,
            house=1,
            nakshatra=nakshatra_of(lon),
            ephemeris="test",
        )
    return VedicChart(
        local_datetime=birth_utc.replace(tzinfo=None),
        tz_name="UTC",
        utc_datetime=birth_utc,
        julian_day=2451545.0,
        latitude=0.0,
        longitude=0.0,
        grahas=grahas,
        lagna=LagnaPosition(
            longitude=10.0,
            sign=SIGNS[0],
            sign_index=0,
            degree_in_sign=10.0,
            nakshatra=nakshatra_of(10.0),
        ),
        midheaven=0.0,
        ayanamsha=24.0,
        ayanamsha_mode="lahiri",
        node_type="mean",
        reference="lagna",
        vargottama={},
    )


FAKE_BIRTH = datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc)


class TestDashaTable(unittest.TestCase):
    def test_years_sum_to_120(self):
        self.assertEqual(sum(DASHA_YEARS.values()), 120)
        self.assertEqual(DASHA_TOTAL_YEARS, 120)

    def test_order_matches_spec(self):
        self.assertEqual(
            DASHA_ORDER,
            ("ketu", "venus", "sun", "moon", "mars",
             "rahu", "jupiter", "saturn", "mercury"),
        )
        expected_years = {
            "ketu": 7, "venus": 20, "sun": 6, "moon": 10, "mars": 7,
            "rahu": 18, "jupiter": 16, "saturn": 19, "mercury": 17,
        }
        self.assertEqual(DASHA_YEARS, expected_years)

    def test_nakshatra_lords_follow_dasha_order(self):
        lords = [lord for _name, lord in NAKSHATRAS]
        self.assertEqual(lords, [DASHA_ORDER[i % 9] for i in range(27)])


class TestAngleBalance(unittest.TestCase):
    def test_moon_at_nakshatra_start_gets_full_period(self):
        # 黄経 0 度 = Ashwini の開始ちょうど → 経過割合 0、Ketu 7 年が全て残る
        chart = make_chart(0.0, FAKE_BIRTH)
        balance = dasha_balance(chart)
        self.assertEqual(balance.starting_lord, "ketu")
        self.assertEqual(balance.fraction_elapsed, 0.0)
        self.assertEqual(balance.balance_years, 7.0)

    def test_moon_at_nakshatra_middle_gets_half(self):
        # 6 度 40 分 = ナクシャトラ (13 度 20 分) のちょうど半分
        chart = make_chart(6 + 40 / 60.0, FAKE_BIRTH)
        balance = dasha_balance(chart)
        self.assertAlmostEqual(balance.fraction_elapsed, 0.5, places=9)
        self.assertAlmostEqual(balance.balance_years, 3.5, places=9)

    def test_moon_near_nakshatra_end_gets_almost_nothing(self):
        # 13 度 19 分 = 終了 (13 度 20 分) の直前 → 残量はほぼ 0
        chart = make_chart(13 + 19 / 60.0, FAKE_BIRTH)
        balance = dasha_balance(chart)
        self.assertGreater(balance.balance_years, 0.0)
        self.assertLess(balance.balance_years, 0.01)

    def test_balance_uses_nakshatra_lord(self):
        # Bharani (13 度 20 分〜) の支配惑星は Venus で 20 年
        chart = make_chart(20.0, FAKE_BIRTH)
        balance = dasha_balance(chart)
        self.assertEqual(balance.starting_lord, "venus")
        self.assertEqual(balance.nakshatra_name, "bharani")


class TestMahadashaPeriods(unittest.TestCase):
    def test_full_cycle_from_nakshatra_start(self):
        chart = make_chart(0.0, FAKE_BIRTH)
        periods = mahadasha_periods(chart)
        # 残量 7 年 + 残り 8 惑星の全期間 = ちょうど 120 年で 9 期間
        self.assertEqual(len(periods), 9)
        self.assertEqual([p.lord for p in periods], list(DASHA_ORDER))
        self.assertEqual(periods[0].start, FAKE_BIRTH)
        total_years = sum(p.years for p in periods)
        self.assertAlmostEqual(total_years, 120.0, places=9)
        self.assertEqual(
            periods[-1].end, add_years(FAKE_BIRTH, 120.0, "julian_365_25")
        )

    def test_periods_are_contiguous(self):
        chart = make_chart(100.0, FAKE_BIRTH)
        periods = mahadasha_periods(chart)
        for prev, nxt in zip(periods, periods[1:]):
            self.assertEqual(prev.end, nxt.start)
        # 出生から 120 年以上を覆う (最後の期間は切り捨てない)
        self.assertGreaterEqual(periods[-1].end, add_years(FAKE_BIRTH, 120.0, "julian_365_25"))


class TestSubdivide(unittest.TestCase):
    def setUp(self):
        start = datetime(2000, 1, 1, tzinfo=timezone.utc)
        self.jupiter = DashaPeriod(
            level=1, lord="jupiter", start=start,
            end=add_years(start, 16.0, "julian_365_25"), years=16.0,
        )

    def test_starts_from_parent_lord(self):
        subs = subdivide_period(self.jupiter)
        self.assertEqual(len(subs), 9)
        self.assertEqual(subs[0].lord, "jupiter")
        self.assertTrue(all(s.level == 2 for s in subs))

    def test_saturn_antardasha_duration(self):
        subs = {s.lord: s for s in subdivide_period(self.jupiter)}
        # 木星マハー 16 年での土星アンタル = 16 × 19 / 120 年
        self.assertAlmostEqual(subs["saturn"].years, 16.0 * 19 / 120.0, places=12)

    def test_subperiods_tile_parent(self):
        subs = subdivide_period(self.jupiter)
        self.assertEqual(subs[0].start, self.jupiter.start)
        for prev, nxt in zip(subs, subs[1:]):
            self.assertEqual(prev.end, nxt.start)
        self.assertAlmostEqual(
            (subs[-1].end - self.jupiter.end).total_seconds(), 0.0, places=3
        )
        self.assertAlmostEqual(sum(s.years for s in subs), 16.0, places=9)

    def test_deepest_level_cannot_subdivide(self):
        start = datetime(2000, 1, 1, tzinfo=timezone.utc)
        prana = DashaPeriod(
            level=5, lord="sun", start=start,
            end=add_years(start, 0.01, "julian_365_25"), years=0.01,
        )
        with self.assertRaises(ValueError):
            subdivide_period(prana)

    def test_recursion_reaches_five_levels(self):
        period = self.jupiter
        for _ in range(4):
            period = subdivide_period(period)[0]
        self.assertEqual(period.level, 5)
        self.assertEqual(period.level_name, "prana_dasha")


class TestDashaAt(unittest.TestCase):
    def setUp(self):
        self.chart = make_chart(0.0, FAKE_BIRTH)  # Ketu 残量 7 年から

    def test_at_birth_is_starting_lord(self):
        chain = dasha_at(self.chart, FAKE_BIRTH + timedelta(days=1))
        self.assertEqual(chain[0].lord, "ketu")
        self.assertEqual(len(chain), 5)
        self.assertEqual(
            [p.level_name for p in chain],
            ["mahadasha", "antardasha", "pratyantardasha",
             "sookshma_dasha", "prana_dasha"],
        )

    def test_boundary_belongs_to_next_period(self):
        boundary = add_years(FAKE_BIRTH, 7.0, "julian_365_25")
        chain = dasha_at(self.chart, boundary)
        self.assertEqual(chain[0].lord, "venus")

    def test_chain_periods_all_contain_when(self):
        when = FAKE_BIRTH + timedelta(days=4000)
        chain = dasha_at(self.chart, when)
        for period in chain:
            self.assertTrue(period.contains(when))

    def test_depth_limit(self):
        chain = dasha_at(self.chart, FAKE_BIRTH + timedelta(days=1), depth=2)
        self.assertEqual(len(chain), 2)
        with self.assertRaises(ValueError):
            dasha_at(self.chart, FAKE_BIRTH + timedelta(days=1), depth=6)

    def test_before_birth_rejected(self):
        with self.assertRaises(ValueError):
            dasha_at(self.chart, FAKE_BIRTH - timedelta(days=1))

    def test_naive_datetime_rejected(self):
        with self.assertRaises(ValueError):
            dasha_at(self.chart, datetime(2000, 1, 2))


class TestYearModels(unittest.TestCase):
    def test_day_count_models(self):
        start = datetime(2000, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(
            add_years(start, 1.0, "julian_365_25"), start + timedelta(days=365.25)
        )
        self.assertEqual(
            add_years(start, 1.0, "savana_360"), start + timedelta(days=360)
        )
        self.assertEqual(
            add_years(start, 1.0, "gregorian_365_2425"),
            start + timedelta(days=365.2425),
        )

    def test_calendar_year_model(self):
        start = datetime(2020, 2, 29, tzinfo=timezone.utc)
        # 整数年は暦上の加算 (2/29 は非うるう年では 2/28)
        self.assertEqual(
            add_years(start, 1.0, "calendar_year"),
            datetime(2021, 2, 28, tzinfo=timezone.utc),
        )
        start2 = datetime(2000, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(
            add_years(start2, 2.0, "calendar_year"),
            datetime(2002, 1, 1, tzinfo=timezone.utc),
        )

    def test_savana_mahadasha_duration(self):
        chart = make_chart(0.0, FAKE_BIRTH)
        cfg = MeijutsuConfig(vedic_dasha_year_model="savana_360")
        periods = mahadasha_periods(chart, cfg)
        venus = periods[1]
        self.assertEqual(venus.lord, "venus")
        self.assertEqual((venus.end - venus.start).days, 20 * 360)


class TestConfigValidation(unittest.TestCase):
    def test_unknown_balance_method_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(vedic_dasha_balance_method="bogus")

    def test_unknown_year_model_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(vedic_dasha_year_model="bogus")

    def test_node_aspect_unimplemented_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(vedic_node_aspect="five_nine")
        with self.assertRaises(ValueError):
            MeijutsuConfig(vedic_node_aspect="bogus")


@requires_swe
class TestKnownChart(unittest.TestCase):
    """1990-03-24 10:30 JST・東京 (Phase 17 で検証済みの既知例)。"""

    @classmethod
    def setUpClass(cls):
        cls.chart = build_vedic_chart(BIRTH, "Asia/Tokyo", *TOKYO)

    def test_angle_balance(self):
        balance = dasha_balance(self.chart)
        # 月は Dhanishta (支配惑星 Mars) の 9.1044 度地点 → 残量は Mars 7 年の一部
        self.assertEqual(balance.starting_lord, "mars")
        self.assertEqual(balance.nakshatra_name, "dhanishta")
        self.assertAlmostEqual(balance.balance_years, 2.2202, places=3)

    def test_time_balance_is_close_but_not_equal(self):
        cfg = MeijutsuConfig(vedic_dasha_balance_method="time")
        balance_t = dasha_balance(self.chart, cfg)
        balance_a = dasha_balance(self.chart)
        self.assertEqual(balance_t.starting_lord, "mars")
        self.assertLess(abs(balance_t.balance_years - balance_a.balance_years), 0.2)
        self.assertNotAlmostEqual(
            balance_t.balance_years, balance_a.balance_years, places=6
        )
        # 入宿・出宿が出生 (UTC) を挟み、割合と整合する
        self.assertLess(balance_t.nakshatra_entry, BIRTH_UTC)
        self.assertGreater(balance_t.nakshatra_exit, BIRTH_UTC)
        span = (balance_t.nakshatra_exit - balance_t.nakshatra_entry).total_seconds()
        elapsed = (BIRTH_UTC - balance_t.nakshatra_entry).total_seconds()
        self.assertAlmostEqual(balance_t.fraction_elapsed, elapsed / span, places=6)

    def test_mahadasha_sequence(self):
        vim = build_vimshottari(self.chart)
        lords = [p.lord for p in vim.mahadashas]
        self.assertEqual(lords[:4], ["mars", "rahu", "jupiter", "saturn"])
        self.assertEqual(vim.mahadashas[0].start, BIRTH_UTC)

    def test_dasha_at_2026(self):
        chain = dasha_at(
            self.chart, datetime(2026, 12, 6, tzinfo=timezone.utc)
        )
        self.assertEqual(chain[0].lord, "saturn")

    def test_vimshottari_at_out_of_range(self):
        vim = build_vimshottari(self.chart)
        with self.assertRaises(ValueError):
            vim.at(BIRTH_UTC + timedelta(days=365.25 * 130))


if __name__ == "__main__":
    unittest.main()
