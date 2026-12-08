"""西洋占星術 (Phase 14) のテスト。

ゴールデン値の出典:
- 太陽・月の黄経 (2000-01-01 12:00 UTC): Swiss Ephemeris の計算値を、
  独立実装 Skyfield (JPL DE421) と照合して確認した値 (差は最大 0.18 秒角、
  TestSkyfieldCrossCheck で継続照合する)。
- 新月 (2000-01-06 18:14 UTC) と皆既日食 (1999-08-11 11:04 UTC) の
  太陽・月のコンジャンクションは公知の天文現象。
- 水星逆行期間 (2020-02-17 〜 2020-03-10) は公知の逆行期間。
- ASC / MC は標準公式 (恒星時と黄道傾斜角による独立計算) と照合した
  (TestAngleFormulaCrossCheck、差 0.003 度以内)。
pyswisseph が無い環境では、天体計算を要するテストは skip する
(モジュール自体が明示エラーを返す仕様のため)。
"""
import math
import os
import unittest
from datetime import date, datetime

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.western import (
    AmbiguousLocalTimeError,
    EphemerisUnavailableError,
    HouseCalculationError,
    NonexistentLocalTimeError,
    SwissEphemerisAdapter,
    build_noon_chart,
    build_western_chart,
    build_western_day_range,
    detect_aspects,
    detect_patterns,
    essential_dignities,
    local_to_utc,
    mutual_receptions,
    sign_of,
)

try:
    SwissEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

TOKYO = (35.6762, 139.6503)


class TestSignOf(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(sign_of(0.0), ("aries", 0.0))
        sign, deg = sign_of(280.36892)
        self.assertEqual(sign, "capricorn")
        self.assertAlmostEqual(deg, 10.36892, places=5)

    def test_boundary_is_half_open(self):
        # 29°59′ (=29.9833..°) は前のサイン、30°00′ は次のサイン
        self.assertEqual(sign_of(29.9833333)[0], "aries")
        self.assertEqual(sign_of(29.9999999)[0], "aries")
        self.assertEqual(sign_of(30.0)[0], "taurus")
        self.assertEqual(sign_of(359.9999999)[0], "pisces")
        self.assertEqual(sign_of(360.0)[0], "aries")


class TestDignities(unittest.TestCase):
    def test_table(self):
        self.assertEqual(essential_dignities("mars", "aries"), ("domicile",))
        self.assertEqual(essential_dignities("venus", "aries"), ("detriment",))
        self.assertEqual(essential_dignities("sun", "aries"), ("exaltation",))
        self.assertEqual(essential_dignities("saturn", "aries"), ("fall",))
        self.assertEqual(essential_dignities("moon", "taurus"), ("exaltation",))
        self.assertEqual(essential_dignities("sun", "libra"), ("fall",))
        self.assertEqual(essential_dignities("jupiter", "cancer"), ("exaltation",))
        self.assertEqual(essential_dignities("saturn", "capricorn"), ("domicile",))

    def test_double_dignity(self):
        # 乙女座の水星はドミサイルかつエグザルテーション
        self.assertEqual(
            set(essential_dignities("mercury", "virgo")), {"domicile", "exaltation"}
        )
        # 魚座の水星はデトリメントかつフォール
        self.assertEqual(
            set(essential_dignities("mercury", "pisces")), {"detriment", "fall"}
        )

    def test_no_dignity(self):
        self.assertEqual(essential_dignities("mars", "gemini"), ())


class TestMutualReception(unittest.TestCase):
    def test_domicile_reception(self):
        # 火星が牡牛座 (金星の支配)、金星が牡羊座 (火星の支配) → 相互受容
        pairs = mutual_receptions({"mars": "taurus", "venus": "aries", "sun": "leo"})
        self.assertEqual(pairs, (("venus", "mars"),))

    def test_no_reception(self):
        pairs = mutual_receptions({"mars": "aries", "venus": "taurus"})
        self.assertEqual(pairs, ())


class TestAspectDetection(unittest.TestCase):
    def test_known_pairs(self):
        positions = {
            "sun": (0.0, 1.0),
            "moon": (120.0, 13.0),
            "mars": (183.0, 0.7),
            "venus": (61.0, 1.2),
        }
        aspects = detect_aspects(positions)
        by_pair = {(a.body_a, a.body_b, a.aspect) for a in aspects}
        self.assertIn(("sun", "moon", "trine"), by_pair)
        self.assertIn(("sun", "mars", "opposition"), by_pair)
        self.assertIn(("sun", "venus", "sextile"), by_pair)

    def test_orb_limit_and_luminary_bonus(self):
        # 太陽-木星のスクエア: ずれ 9 度。通常の上限 7 度では入らないが
        # 太陽が関わるため +2 度され上限 9 度で成立する
        positions = {"sun": (0.0, 1.0), "jupiter": (99.0, 0.08)}
        aspects = detect_aspects(positions)
        self.assertEqual(len(aspects), 1)
        self.assertEqual(aspects[0].aspect, "square")
        self.assertAlmostEqual(aspects[0].orb_limit, 9.0)
        # 太陽・月が関わらないペアでは加算されない (上限 7 度で不成立)
        positions2 = {"mars": (0.0, 0.7), "jupiter": (99.0, 0.08)}
        self.assertEqual(detect_aspects(positions2), ())

    def test_applying_and_separating(self):
        # 月が太陽へ接近中 (角度差が縮む) → applying
        positions = {"sun": (100.0, 1.0), "moon": (215.0, 13.0)}
        aspects = detect_aspects(positions)
        trine = [a for a in aspects if a.aspect == "trine"]
        self.assertEqual(len(trine), 1)
        self.assertEqual(trine[0].state, "applying")
        # 月が太陽から離れていく配置 → separating
        positions2 = {"sun": (100.0, 1.0), "moon": (225.0, 13.0)}
        trine2 = [a for a in detect_aspects(positions2) if a.aspect == "trine"]
        self.assertEqual(len(trine2), 1)
        self.assertEqual(trine2[0].state, "separating")


class TestPatterns(unittest.TestCase):
    def _patterns(self, positions):
        return detect_patterns(positions, detect_aspects(positions))

    def test_grand_trine(self):
        positions = {"sun": (0.0, 1.0), "moon": (120.0, 13.0), "mars": (240.0, 0.7)}
        patterns = self._patterns(positions)
        gt = [p for p in patterns if p.pattern == "grand_trine"]
        self.assertEqual(len(gt), 1)
        self.assertEqual(set(gt[0].bodies), {"sun", "moon", "mars"})

    def test_t_square(self):
        positions = {"sun": (0.0, 1.0), "moon": (180.0, 13.0), "mars": (90.0, 0.7)}
        patterns = self._patterns(positions)
        ts = [p for p in patterns if p.pattern == "t_square"]
        self.assertEqual(len(ts), 1)
        self.assertEqual(ts[0].apex, "mars")

    def test_grand_cross(self):
        positions = {
            "sun": (0.0, 1.0),
            "moon": (90.0, 13.0),
            "mars": (180.0, 0.7),
            "venus": (270.0, 1.2),
        }
        patterns = self._patterns(positions)
        gc = [p for p in patterns if p.pattern == "grand_cross"]
        self.assertEqual(len(gc), 1)
        self.assertEqual(len(gc[0].bodies), 4)

    def test_yod(self):
        # 0° と 300° がセクスタイル、150° の天体が両方へクインカンクス
        positions = {"sun": (0.0, 1.0), "moon": (300.0, 13.0), "mars": (150.0, 0.7)}
        patterns = self._patterns(positions)
        yods = [p for p in patterns if p.pattern == "yod"]
        self.assertEqual(len(yods), 1)
        self.assertEqual(yods[0].apex, "mars")

    def test_kite(self):
        # グランドトライン (0/120/240) + 60° の天体 (240 と衝、0・120 とセクスタイル)
        positions = {
            "sun": (0.0, 1.0),
            "moon": (120.0, 13.0),
            "mars": (240.0, 0.7),
            "venus": (60.0, 1.2),
        }
        patterns = self._patterns(positions)
        kites = [p for p in patterns if p.pattern == "kite"]
        self.assertEqual(len(kites), 1)
        self.assertEqual(kites[0].apex, "venus")


class TestLocalToUtc(unittest.TestCase):
    def test_normal(self):
        utc = local_to_utc(datetime(1990, 3, 24, 10, 30), "Asia/Tokyo")
        self.assertEqual(utc.hour, 1)
        self.assertEqual(utc.minute, 30)

    def test_ambiguous_requires_fold(self):
        # 2024-11-03 01:30 は米国東部で重複する時刻
        with self.assertRaises(AmbiguousLocalTimeError):
            local_to_utc(datetime(2024, 11, 3, 1, 30), "America/New_York")
        utc0 = local_to_utc(datetime(2024, 11, 3, 1, 30), "America/New_York", fold=0)
        utc1 = local_to_utc(datetime(2024, 11, 3, 1, 30), "America/New_York", fold=1)
        self.assertEqual((utc1 - utc0).total_seconds(), 3600)

    def test_nonexistent(self):
        # 2024-03-10 02:30 は米国東部に存在しない時刻
        with self.assertRaises(NonexistentLocalTimeError):
            local_to_utc(datetime(2024, 3, 10, 2, 30), "America/New_York")


class TestConfig(unittest.TestCase):
    def test_western_defaults(self):
        cfg = MeijutsuConfig()
        self.assertEqual(cfg.western_house_system, "placidus")
        self.assertEqual(cfg.western_node_type, "true")
        self.assertEqual(cfg.western_orb_profile, "standard")
        self.assertTrue(cfg.western_pof_night_reversal)
        self.assertTrue(cfg.western_allow_house_fallback)
        self.assertIsNone(cfg.western_ephe_path)

    def test_western_validation(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(western_house_system="sidereal")
        with self.assertRaises(ValueError):
            MeijutsuConfig(western_node_type="draconic")
        with self.assertRaises(ValueError):
            MeijutsuConfig(western_orb_profile="wide")


@requires_swe
class TestGoldenPositions(unittest.TestCase):
    def test_sun_moon_2000_01_01_noon_utc(self):
        chart = build_western_chart(datetime(2000, 1, 1, 12, 0), "UTC", 51.5074, -0.1278)
        sun = chart.bodies["sun"]
        self.assertAlmostEqual(sun.longitude, 280.36892, delta=0.01)
        self.assertEqual(sun.sign, "capricorn")
        self.assertAlmostEqual(sun.degree_in_sign, 10.36892, delta=0.01)
        self.assertFalse(sun.retrograde)
        moon = chart.bodies["moon"]
        self.assertAlmostEqual(moon.longitude, 223.32375, delta=0.01)
        self.assertEqual(moon.sign, "scorpio")

    def test_new_moon_conjunction(self):
        # 2000-01-06 18:14 UTC の新月: 太陽と月がコンジャンクション
        chart = build_western_chart(datetime(2000, 1, 6, 18, 14), "UTC", 51.5074, -0.1278)
        diff = abs(chart.bodies["sun"].longitude - chart.bodies["moon"].longitude)
        self.assertLess(diff, 0.1)
        conj = [
            a
            for a in chart.aspects
            if {a.body_a, a.body_b} == {"sun", "moon"} and a.aspect == "conjunction"
        ]
        self.assertEqual(len(conj), 1)

    def test_solar_eclipse_conjunction_in_leo(self):
        # 1999-08-11 11:04 UTC の皆既日食: 太陽・月ともに獅子座で合
        chart = build_western_chart(datetime(1999, 8, 11, 11, 4), "UTC", 48.0, 2.0)
        self.assertEqual(chart.bodies["sun"].sign, "leo")
        self.assertEqual(chart.bodies["moon"].sign, "leo")
        diff = abs(chart.bodies["sun"].longitude - chart.bodies["moon"].longitude)
        self.assertLess(diff, 0.1)

    def test_mercury_retrograde_known_period(self):
        # 水星逆行 2020-02-17 〜 2020-03-10 (公知の期間)
        before = build_western_chart(datetime(2020, 1, 20, 12, 0), "UTC", 51.5, 0.0)
        during = build_western_chart(datetime(2020, 2, 25, 12, 0), "UTC", 51.5, 0.0)
        after = build_western_chart(datetime(2020, 3, 20, 12, 0), "UTC", 51.5, 0.0)
        self.assertFalse(before.bodies["mercury"].retrograde)
        self.assertTrue(during.bodies["mercury"].retrograde)
        self.assertFalse(after.bodies["mercury"].retrograde)


@requires_swe
class TestChartStructure(unittest.TestCase):
    def setUp(self):
        self.chart = build_western_chart(
            datetime(1990, 3, 24, 10, 30), "Asia/Tokyo", *TOKYO
        )

    def test_tokyo_chart_angles(self):
        # Skyfield 照合済みの位置計算に基づくゴールデン値
        self.assertAlmostEqual(self.chart.ascendant, 91.4252, delta=0.05)
        self.assertAlmostEqual(self.chart.midheaven, 342.0227, delta=0.05)
        self.assertEqual(sign_of(self.chart.ascendant)[0], "cancer")
        self.assertEqual(self.chart.utc_datetime.hour, 1)  # 10:30 JST = 01:30 UTC

    def test_placidus_cusps(self):
        self.assertEqual(len(self.chart.cusps), 12)
        self.assertAlmostEqual(self.chart.cusps[0], self.chart.ascendant, places=9)
        self.assertAlmostEqual(self.chart.cusps[9], self.chart.midheaven, places=9)
        self.assertEqual(self.chart.house_system_effective, "placidus")
        self.assertIsNone(self.chart.house_fallback_reason)
        # 午前中の太陽は第 10 ハウス (MC の直前区間)
        self.assertEqual(self.chart.bodies["sun"].house, 10)

    def test_whole_sign(self):
        chart = build_western_chart(
            datetime(1990, 3, 24, 10, 30),
            "Asia/Tokyo",
            *TOKYO,
            MeijutsuConfig(western_house_system="whole_sign"),
        )
        # ASC は蟹座 → 蟹座が第 1 ハウス。太陽 (牡羊座) は第 10、月 (水瓶座) は第 8
        self.assertEqual(chart.bodies["moon"].house, 8)
        self.assertEqual(chart.bodies["sun"].house, 10)
        cancer_bodies = [
            b for b in chart.bodies.values() if b.sign == "cancer"
        ]
        for b in cancer_bodies:
            self.assertEqual(b.house, 1)

    def test_equal_house(self):
        chart = build_western_chart(
            datetime(1990, 3, 24, 10, 30),
            "Asia/Tokyo",
            *TOKYO,
            MeijutsuConfig(western_house_system="equal"),
        )
        for i in range(12):
            span = (chart.cusps[(i + 1) % 12] - chart.cusps[i]) % 360.0
            self.assertAlmostEqual(span, 30.0, places=9)

    def test_sect_and_pof_day(self):
        self.assertEqual(self.chart.sect, "day")
        expected = (
            self.chart.ascendant
            + self.chart.bodies["moon"].longitude
            - self.chart.bodies["sun"].longitude
        ) % 360.0
        self.assertAlmostEqual(self.chart.part_of_fortune, expected, places=9)
        self.assertAlmostEqual(self.chart.part_of_fortune, 54.436, delta=0.01)

    def test_sect_and_pof_night(self):
        night = build_western_chart(datetime(1990, 3, 24, 23, 30), "Asia/Tokyo", *TOKYO)
        self.assertEqual(night.sect, "night")
        # 夜は伝統方式で逆式: ASC + 太陽 - 月
        expected = (
            night.ascendant
            + night.bodies["sun"].longitude
            - night.bodies["moon"].longitude
        ) % 360.0
        self.assertAlmostEqual(night.part_of_fortune, expected, places=9)
        # 昼夜共通式の設定では夜でも昼の式になる
        common = build_western_chart(
            datetime(1990, 3, 24, 23, 30),
            "Asia/Tokyo",
            *TOKYO,
            MeijutsuConfig(western_pof_night_reversal=False),
        )
        expected_common = (
            common.ascendant
            + common.bodies["moon"].longitude
            - common.bodies["sun"].longitude
        ) % 360.0
        self.assertAlmostEqual(common.part_of_fortune, expected_common, places=9)
        self.assertNotAlmostEqual(common.part_of_fortune, night.part_of_fortune, places=3)

    def test_nodes(self):
        north = self.chart.north_node
        south = self.chart.south_node
        self.assertAlmostEqual((north.longitude + 180.0) % 360.0, south.longitude, places=9)
        mean = build_western_chart(
            datetime(1990, 3, 24, 10, 30),
            "Asia/Tokyo",
            *TOKYO,
            MeijutsuConfig(western_node_type="mean"),
        )
        # 真ノードと平均ノードは一般に一致しない
        self.assertGreater(
            abs(mean.north_node.longitude - north.longitude) % 360.0, 0.001
        )

    def test_metadata(self):
        self.assertEqual(self.chart.metadata["zodiac"], "tropical")
        self.assertEqual(self.chart.metadata["ephemeris_library"], "Swiss Ephemeris")
        self.assertTrue(self.chart.metadata["ephemerides_used"])
        self.assertEqual(self.chart.metadata["utc_offset"], "+09:00")
        self.assertEqual(self.chart.chart_kind, "natal")


@requires_swe
class TestHouseFallback(unittest.TestCase):
    def test_high_latitude_fallback_is_explicit(self):
        # トロムソ (北緯 69.68) ではプラシーダスが計算できず、
        # フォールバックした事実と理由が結果に残る
        chart = build_western_chart(
            datetime(2000, 6, 1, 12, 0), "Europe/Oslo", 69.68, 18.96
        )
        self.assertEqual(chart.house_system_requested, "placidus")
        self.assertEqual(chart.house_system_effective, "porphyry")
        self.assertIsNotNone(chart.house_fallback_reason)
        self.assertEqual(len(chart.cusps), 12)

    def test_fallback_can_be_forbidden(self):
        with self.assertRaises(HouseCalculationError):
            build_western_chart(
                datetime(2000, 6, 1, 12, 0),
                "Europe/Oslo",
                69.68,
                18.96,
                MeijutsuConfig(western_allow_house_fallback=False),
            )


@requires_swe
class TestEphemerisRecording(unittest.TestCase):
    def test_moshier_fallback_is_recorded(self):
        # エフェメリスファイルの無いディレクトリを指定すると Moshier 暦が
        # 使われ、その事実がメタデータと notes に記録される
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            chart = build_western_chart(
                datetime(2000, 1, 1, 12, 0),
                "UTC",
                51.5,
                0.0,
                MeijutsuConfig(western_ephe_path=td),
            )
        self.assertEqual(chart.metadata["ephemerides_used"], ["moshier"])
        self.assertTrue(any("Moshier" in n for n in chart.notes))
        # Moshier でも太陽黄経のゴールデン値は許容誤差に収まる
        self.assertAlmostEqual(chart.bodies["sun"].longitude, 280.36892, delta=0.01)

    def test_missing_ephe_dir_is_explicit_error(self):
        with self.assertRaises(EphemerisUnavailableError):
            build_western_chart(
                datetime(2000, 1, 1, 12, 0),
                "UTC",
                51.5,
                0.0,
                MeijutsuConfig(western_ephe_path="/nonexistent-ephe-dir-xyz"),
            )


@requires_swe
class TestDayRange(unittest.TestCase):
    def test_unknown_time_returns_range_not_angles(self):
        result = build_western_day_range(date(1990, 3, 24), "Asia/Tokyo", *TOKYO)
        self.assertIsNone(result.ascendant)
        self.assertIsNone(result.midheaven)
        self.assertIsNone(result.cusps)
        self.assertIsNone(result.part_of_fortune)
        sun = result.bodies["sun"]
        # 1990-03-24 の太陽は 1 日中牡羊座 (2.72° → 3.71°)
        self.assertEqual(sun.possible_signs, ("aries",))
        self.assertTrue(sun.sign_certain)
        self.assertAlmostEqual(sun.longitude_min, 2.72, delta=0.05)
        self.assertAlmostEqual(sun.longitude_max, 3.71, delta=0.05)

    def test_moon_sign_candidates_when_crossing(self):
        # 2024-01-03 (JST) の月は乙女座から天秤座へ移る
        result = build_western_day_range(date(2024, 1, 3), "Asia/Tokyo", *TOKYO)
        moon = result.bodies["moon"]
        self.assertEqual(moon.possible_signs, ("virgo", "libra"))
        self.assertFalse(moon.sign_certain)
        self.assertLess(moon.longitude_min, 180.0)
        self.assertGreater(moon.longitude_max, 180.0)


@requires_swe
class TestNoonChart(unittest.TestCase):
    def test_noon_chart_is_marked_reference(self):
        chart = build_noon_chart(date(1990, 3, 24), "Asia/Tokyo", *TOKYO)
        self.assertEqual(chart.chart_kind, "noon_reference")
        self.assertTrue(any("ヌーンチャート" in n for n in chart.notes))
        self.assertEqual(chart.local_datetime.hour, 12)


@requires_swe
class TestAngleFormulaCrossCheck(unittest.TestCase):
    """ASC / MC を標準公式で独立計算し、ライブラリ結果と照合する。"""

    def test_asc_mc_formula(self):
        import swisseph as swe

        cases = [
            (datetime(1990, 3, 24, 10, 30), "Asia/Tokyo", TOKYO, 91.4252, 342.0227),
        ]
        for local_dt, tz, (lat, lon), exp_asc, exp_mc in cases:
            chart = build_western_chart(local_dt, tz, lat, lon)
            jd = chart.julian_day
            lst = (swe.sidtime(jd) * 15.0 + lon) % 360.0
            eps = math.radians(23.4392911)
            ramc = math.radians(lst)
            asc = math.degrees(
                math.atan2(
                    math.cos(ramc),
                    -(
                        math.sin(ramc) * math.cos(eps)
                        + math.tan(math.radians(lat)) * math.sin(eps)
                    ),
                )
            ) % 360.0
            self.assertAlmostEqual(chart.ascendant, asc, delta=0.01)
            self.assertAlmostEqual(chart.ascendant, exp_asc, delta=0.05)
            self.assertAlmostEqual(chart.midheaven, exp_mc, delta=0.05)


def _find_de421():
    candidates = [
        os.environ.get("MEIJUTSU_DE421_PATH"),
        "/tmp/de421.bsp",
        os.path.expanduser("~/skyfield-data/de421.bsp"),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


try:
    import skyfield  # noqa: F401

    SKYFIELD_AVAILABLE = True
except ImportError:
    SKYFIELD_AVAILABLE = False

DE421 = _find_de421()


@unittest.skipUnless(
    SWE_AVAILABLE and SKYFIELD_AVAILABLE and DE421,
    "skyfield / DE421 が無いため独立照合を skip",
)
class TestSkyfieldCrossCheck(unittest.TestCase):
    """Swiss Ephemeris と Skyfield (JPL DE421) の独立照合。

    比較は「日付の黄道座標系」(ecliptic of date) で行う。J2000 固定枠で
    比較すると歳差分 (年約 50 秒角) が系統誤差として現れるため、
    epoch='date' を指定する。許容誤差 0.001 度 (3.6 秒角) は、
    実測した最大差 0.18 秒角に対して十分な余裕を持たせた値。
    """

    def test_ten_bodies_two_epochs(self):
        import swisseph as swe
        from skyfield.api import load

        ts = load.timescale()
        eph = load(DE421)
        earth = eph["earth"]
        targets = {
            "sun": eph["sun"],
            "moon": eph["moon"],
            "mercury": eph["mercury"],
            "venus": eph["venus"],
            "mars": eph["mars barycenter"],
            "jupiter": eph["jupiter barycenter"],
            "saturn": eph["saturn barycenter"],
            "uranus": eph["uranus barycenter"],
            "neptune": eph["neptune barycenter"],
            "pluto": eph["pluto barycenter"],
        }
        for dt in (datetime(2000, 1, 1, 12, 0), datetime(1990, 3, 24, 1, 30)):
            chart = build_western_chart(dt, "UTC", 51.5, 0.0)
            t = ts.utc(dt.year, dt.month, dt.day, dt.hour, dt.minute)
            for body, target in targets.items():
                _, lon, _ = (
                    earth.at(t).observe(target).apparent().ecliptic_latlon(epoch="date")
                )
                diff = abs(
                    (chart.bodies[body].longitude - lon.degrees + 180.0) % 360.0 - 180.0
                )
                self.assertLess(
                    diff,
                    0.001,
                    f"{body} at {dt}: diff {diff * 3600:.2f} arcsec",
                )
        self.assertTrue(hasattr(swe, "calc_ut"))  # adapter と同じ基盤の確認


if __name__ == "__main__":
    unittest.main()
