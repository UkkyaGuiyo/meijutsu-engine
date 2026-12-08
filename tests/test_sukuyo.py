"""宿曜占星術 (Phase 20) のテスト。

ゴールデン値の出典:
- 本命宿 G01〜G03 は E.L.I.S. 調査 #06 の提示
  (1986-10-19 -> 旧暦 9月16日・畢宿 / 2026-10-11 -> 旧暦 9月1日・氐宿 /
  2017-06-24 -> 閏5月1日・参宿)。
- 旧暦変換の照合日付は、既知の旧暦 (旧正月・閏月の開始日等) との照合。
  特に 2017 年は日本式では閏五月・中国暦では閏六月になる年で、
  中気の帰属を JST の暦日で判定する日本式再構成の検証になる
  (大暑 2017 は JST 7月23日 00:15、朔は同日 18:45)。
- 三九・六害宿の例も同調査の提示 (本命宿=畢宿で 觜=栄・参=衰・井=安、
  本命宿=婁宿で 意宿=畢・事宿=星・克宿=軫)。
pyswisseph が無い環境では、天文計算を要するテストは skip する
(モジュール自体が明示エラーを返す仕様のため)。
"""
import unittest
from datetime import date, datetime

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.sukuyo import (
    EphemerisUnavailableError,
    LunisolarCalendar,
    candidates_for_ambiguous_date,
    check_ryohan,
    compatibility,
    day_mansion,
    day_types,
    day_types_for_date,
    distance_band,
    honmyo_by_moon_position,
    honmyo_by_moon_position_time_unknown,
    honmyo_from_gregorian,
    honmyo_from_lunar,
    mansion_index,
    nakshatra_to_mansion,
    rokuhai_hit,
    rokuhai_positions,
    ryohan_period,
    sanku_category,
    sanku_classify,
)
from meijutsu_engine.sukuyo.constants import MANSIONS

try:
    LunisolarCalendar()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")


def idx(name: str) -> int:
    return MANSIONS.index(name)


@requires_swe
class TestLunisolarConversion(unittest.TestCase):
    """日本式旧暦の再構成: 既知の旧暦日付との照合。"""

    @classmethod
    def setUpClass(cls):
        cls.cal = LunisolarCalendar()

    def check(self, d: date, year: int, month: int, day: int, leap: bool):
        lunar = self.cal.gregorian_to_lunar(d)
        self.assertEqual(
            (lunar.year, lunar.month, lunar.day, lunar.is_leap),
            (year, month, day, leap),
            f"{d} -> {lunar}",
        )

    def test_known_dates(self):
        self.check(date(2024, 2, 10), 2024, 1, 1, False)    # 旧正月
        self.check(date(2025, 1, 29), 2025, 1, 1, False)    # 旧正月
        self.check(date(2026, 2, 17), 2026, 1, 1, False)    # 旧正月
        self.check(date(2000, 1, 1), 1999, 11, 25, False)
        self.check(date(2026, 1, 19), 2025, 12, 1, False)   # 師走 (旧暦年は前年)
        self.check(date(1949, 10, 1), 1949, 8, 10, False)

    def test_leap_months(self):
        self.check(date(2023, 3, 22), 2023, 2, 1, True)     # 閏二月開始
        self.check(date(2023, 3, 23), 2023, 2, 2, True)
        self.check(date(2020, 5, 23), 2020, 4, 1, True)     # 閏四月開始

    def test_japan_specific_2017_leap_fifth_month(self):
        # 2017 年は日本式では閏五月 (中国暦では閏六月)。中気 (大暑) の
        # 帰属を JST の暦日で判定することの検証。
        self.check(date(2017, 6, 24), 2017, 5, 1, True)     # 閏五月一日
        self.check(date(2017, 7, 22), 2017, 5, 29, True)    # 閏五月の末日
        self.check(date(2017, 7, 23), 2017, 6, 1, False)    # 六月一日 (大暑の日)

    def test_month_start_is_new_moon_date(self):
        lunar = self.cal.gregorian_to_lunar(date(2026, 10, 11))
        self.assertEqual(lunar.month_start, date(2026, 10, 11))
        self.assertEqual(lunar.day, 1)
        self.assertIn(lunar.month_length, (29, 30))

    def test_pre_1873_is_marked_reconstructed(self):
        lunar = self.cal.gregorian_to_lunar(date(1800, 6, 15))
        self.assertTrue(lunar.is_reconstructed)
        self.assertTrue(any("再構成" in n for n in lunar.notes))
        modern = self.cal.gregorian_to_lunar(date(2026, 10, 11))
        self.assertFalse(modern.is_reconstructed)


@requires_swe
class TestHonmyoGolden(unittest.TestCase):
    """E.L.I.S. 調査 #06 のゴールデンケース G01〜G03。"""

    def test_g01(self):
        result = honmyo_from_gregorian(date(1986, 10, 19))
        self.assertEqual(
            (result.lunar.month, result.lunar.day, result.lunar.is_leap),
            (9, 16, False),
        )
        self.assertEqual(result.mansion, "畢")

    def test_g02(self):
        result = honmyo_from_gregorian(date(2026, 10, 11))
        self.assertEqual(
            (result.lunar.month, result.lunar.day, result.lunar.is_leap),
            (9, 1, False),
        )
        self.assertEqual(result.mansion, "氐")

    def test_g03(self):
        result = honmyo_from_gregorian(date(2017, 6, 24))
        self.assertEqual(
            (result.lunar.month, result.lunar.day, result.lunar.is_leap),
            (5, 1, True),
        )
        self.assertEqual(result.mansion, "参")
        # 閏月の月初宿の扱いは現代の慣行である旨が注記される
        self.assertTrue(any("現代の慣行" in n for n in result.notes))

    def test_day_mansion_uses_same_calculation(self):
        self.assertEqual(
            day_mansion(date(1986, 10, 19)).mansion_index,
            honmyo_from_gregorian(date(1986, 10, 19)).mansion_index,
        )


class TestMansionIndex(unittest.TestCase):
    def test_standard_profile(self):
        # 9月1日 = 氐 (月初宿)、9月16日 = 畢
        self.assertEqual(mansion_index(9, 1, "jp27_standard"), idx("氐"))
        self.assertEqual(mansion_index(9, 16, "jp27_standard"), idx("畢"))
        # 1月1日 = 室、12月1日 = 虚
        self.assertEqual(mansion_index(1, 1, "jp27_standard"), idx("室"))
        self.assertEqual(mansion_index(12, 1, "jp27_standard"), idx("虚"))

    def test_variant_a_profile_differs(self):
        # 別表では 3月の月初宿が胃ではなく婁、9月は氐ではなく角
        self.assertEqual(mansion_index(3, 1, "jp27_variant_a"), idx("婁"))
        self.assertEqual(mansion_index(9, 1, "jp27_variant_a"), idx("角"))
        self.assertNotEqual(
            mansion_index(9, 1, "jp27_variant_a"),
            mansion_index(9, 1, "jp27_standard"),
        )

    def test_wraps_around(self):
        # 1月 (月初宿=室 22) の 30 日は (22+29) mod 27 = 24 = 奎
        self.assertEqual(mansion_index(1, 30, "jp27_standard"), idx("奎"))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            mansion_index(13, 1, "jp27_standard")
        with self.assertRaises(ValueError):
            mansion_index(1, 31, "jp27_standard")
        with self.assertRaises(ValueError):
            mansion_index(1, 1, "no_such_profile")

    def test_config_profile_is_applied(self):
        cfg = MeijutsuConfig(sukuyo_month_table_profile="jp27_variant_a")
        result = honmyo_from_lunar(2026, 9, 1, config=cfg)
        self.assertEqual(result.mansion, "角")
        self.assertEqual(result.profile, "jp27_variant_a")

    def test_invalid_config_profile_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(sukuyo_month_table_profile="unknown")
        with self.assertRaises(ValueError):
            MeijutsuConfig(sukuyo_distance_method="C")


class TestHonmyoFromLunar(unittest.TestCase):
    def test_direct_lunar_input(self):
        result = honmyo_from_lunar(2017, 5, 1, is_leap=True)
        self.assertEqual(result.mansion, "参")
        self.assertIsNone(result.gregorian_date)
        self.assertTrue(any("現代の慣行" in n for n in result.notes))


@requires_swe
class TestAmbiguousDate(unittest.TestCase):
    def test_both_interpretations_returned(self):
        cands = candidates_for_ambiguous_date(1986, 10, 19)
        # 新暦と解釈すれば旧暦 9月16日 -> 畢宿
        self.assertEqual(cands.as_gregorian.mansion, "畢")
        # 旧暦 10月19日と解釈すれば (10月の月初宿=心 + 18) -> 柳宿
        self.assertEqual(cands.as_lunar.mansion, "柳")
        self.assertNotEqual(
            cands.as_gregorian.mansion_index, cands.as_lunar.mansion_index
        )
        self.assertTrue(any("自動判別はしない" in n for n in cands.notes))


class TestSanku(unittest.TestCase):
    def test_golden_examples_from_bi(self):
        bi = idx("畢")
        self.assertEqual(sanku_classify(bi, idx("觜")), "栄")
        self.assertEqual(sanku_classify(bi, idx("参")), "衰")
        self.assertEqual(sanku_classify(bi, idx("井")), "安")

    def test_special_positions(self):
        base = idx("室")
        self.assertEqual(sanku_category(0), "命")
        self.assertEqual(sanku_category(9), "業")
        self.assertEqual(sanku_category(18), "胎")
        self.assertEqual(sanku_classify(base, base), "命")
        self.assertEqual(sanku_classify(base, (base + 9) % 27), "業")
        self.assertEqual(sanku_classify(base, (base + 18) % 27), "胎")

    def test_cycle_wraps_every_nine(self):
        # d=1 と d=10 と d=19 は同じ分類 (栄) になる
        self.assertEqual(sanku_category(1), sanku_category(10))
        self.assertEqual(sanku_category(10), sanku_category(19))
        self.assertEqual(sanku_category(1), "栄")
        # 8 分類すべてが d=1..8 に現れる
        self.assertEqual(
            {sanku_category(d) for d in range(1, 9)},
            {"栄", "衰", "安", "危", "成", "壊", "友", "親"},
        )

    def test_compatibility_group_tomo_sui(self):
        # 畢 -> 参 は衰、参 -> 畢 は友。グループは友衰
        result = compatibility(idx("畢"), idx("参"))
        self.assertEqual(result.category_a_to_b, "衰")
        self.assertEqual(result.category_b_to_a, "友")
        self.assertEqual(result.group, "友衰")

    def test_compatibility_same_mansion(self):
        result = compatibility(idx("畢"), idx("畢"))
        self.assertEqual(result.group, "命")
        self.assertIsNone(result.band_a_to_b)

    def test_compatibility_gyotai_group(self):
        # 距離 9 (業) の相手とは、逆方向は距離 18 (胎) でグループは業胎
        a = idx("室")
        result = compatibility(a, (a + 9) % 27)
        self.assertEqual(result.category_a_to_b, "業")
        self.assertEqual(result.category_b_to_a, "胎")
        self.assertEqual(result.group, "業胎")

    def test_distance_bands_method_a(self):
        self.assertEqual(distance_band(1, "A"), "近")
        self.assertEqual(distance_band(4, "A"), "近")
        self.assertEqual(distance_band(5, "A"), "中")
        self.assertEqual(distance_band(8, "A"), "中")
        self.assertEqual(distance_band(13, "A"), "遠")
        # 環状: d=26 は最短距離 1 で「近」
        self.assertEqual(distance_band(26, "A"), "近")
        self.assertEqual(distance_band(20, "A"), "中")  # 最短距離 7
        self.assertIsNone(distance_band(0, "A"))
        self.assertIsNone(distance_band(9, "A"))
        self.assertIsNone(distance_band(18, "A"))

    def test_distance_bands_method_b(self):
        self.assertEqual(distance_band(8, "B"), "近")
        self.assertEqual(distance_band(10, "B"), "中")
        self.assertEqual(distance_band(17, "B"), "中")
        self.assertEqual(distance_band(19, "B"), "遠")
        self.assertEqual(distance_band(26, "B"), "遠")
        self.assertIsNone(distance_band(9, "B"))

    def test_distance_method_from_config(self):
        cfg = MeijutsuConfig(sukuyo_distance_method="B")
        result = compatibility(idx("畢"), idx("参"), cfg)
        self.assertEqual(result.distance_method, "B")
        # 順方向: 畢->参 は d=2 で近、参->畢 は d=25 で遠
        self.assertEqual(result.band_a_to_b, "近")
        self.assertEqual(result.band_b_to_a, "遠")


class TestRokuhai(unittest.TestCase):
    def test_golden_examples_from_rou(self):
        positions = {p.name: p.mansion for p in rokuhai_positions(idx("婁"))}
        self.assertEqual(positions["意宿"], "畢")
        self.assertEqual(positions["事宿"], "星")
        self.assertEqual(positions["克宿"], "軫")
        self.assertEqual(positions["命宿"], "婁")

    def test_offsets(self):
        positions = rokuhai_positions(idx("昴"))
        self.assertEqual(
            [(p.offset, p.mansion) for p in positions],
            [(0, "昴"), (3, "参"), (9, "翼"), (12, "亢"), (15, "心"), (19, "女")],
        )

    def test_hit_and_miss(self):
        hit = rokuhai_hit(idx("婁"), idx("畢"))
        self.assertIsNotNone(hit)
        self.assertEqual(hit.name, "意宿")
        self.assertIsNone(rokuhai_hit(idx("婁"), idx("胃")))


class TestDayTypes(unittest.TestCase):
    def test_kanro(self):
        # 日曜=軫・月曜=畢・土曜=星 が甘露日
        self.assertEqual(day_types(6, idx("軫")), ("甘露日",))
        self.assertEqual(day_types(0, idx("畢")), ("甘露日",))
        self.assertEqual(day_types(5, idx("星")), ("甘露日",))

    def test_kongou(self):
        # 日曜=尾・水曜=昴・金曜=張 が金剛峯日
        self.assertEqual(day_types(6, idx("尾")), ("金剛峯日",))
        self.assertEqual(day_types(2, idx("昴")), ("金剛峯日",))
        self.assertEqual(day_types(4, idx("張")), ("金剛峯日",))

    def test_rasetsu(self):
        # 日曜=胃・火曜=翼・土曜=柳 が羅刹日
        self.assertEqual(day_types(6, idx("胃")), ("羅刹日",))
        self.assertEqual(day_types(1, idx("翼")), ("羅刹日",))
        self.assertEqual(day_types(5, idx("柳")), ("羅刹日",))

    def test_no_match(self):
        self.assertEqual(day_types(6, idx("氐")), ())

    @requires_swe
    def test_for_date_matches_components(self):
        d = date(2026, 10, 11)  # 日曜
        expected = day_types(d.weekday(), day_mansion(d).mansion_index)
        self.assertEqual(day_types_for_date(d), expected)


class TestRyohan(unittest.TestCase):
    def test_table_lookup(self):
        self.assertEqual(ryohan_period(1, 5), (1, 16))    # 1月・朔日が土曜
        self.assertEqual(ryohan_period(1, 6), (17, 30))   # 1月・朔日が日曜
        self.assertEqual(ryohan_period(8, 1), (1, 27))    # 8月は火曜のみ
        self.assertEqual(ryohan_period(5, 0), (9, 30))    # 5月・朔日が月曜
        self.assertEqual(ryohan_period(12, 4), (19, 30))  # 12月・朔日が金曜

    def test_table_missing_combinations(self):
        self.assertIsNone(ryohan_period(8, 0))   # 8月に月曜始まりの期間はない
        self.assertIsNone(ryohan_period(1, 0))
        self.assertIsNone(ryohan_period(3, 5))

    def test_leap_month_not_applied(self):
        self.assertIsNone(ryohan_period(1, 5, is_leap=True))

    @requires_swe
    def test_check_in_period_and_caution_day(self):
        # 2026-06-23 は旧暦 5月9日。5月の朔日は月曜で凌犯期間は 9〜30 日。
        # 日宿は角で、本命宿=觜 からは事宿 (オフセット 9) に重なる。
        result = check_ryohan(date(2026, 6, 23), honmyo=idx("觜"))
        self.assertEqual((result.lunar.month, result.lunar.day), (5, 9))
        self.assertEqual(result.period, (9, 30))
        self.assertTrue(result.in_period)
        self.assertEqual(result.day_mansion, "角")
        self.assertIsNotNone(result.rokuhai)
        self.assertEqual(result.rokuhai.name, "事宿")
        self.assertTrue(result.is_caution_day)
        # 現代方式である旨の注記が必ず付く
        self.assertTrue(any("現代方式" in n for n in result.notes))

    @requires_swe
    def test_check_outside_period(self):
        # 2026-06-20 は旧暦 5月6日で、期間 (9〜30 日) の外
        result = check_ryohan(date(2026, 6, 20), honmyo=idx("觜"))
        self.assertEqual((result.lunar.month, result.lunar.day), (5, 6))
        self.assertFalse(result.in_period)
        self.assertFalse(result.is_caution_day)


class TestMoonPositionProfile(unittest.TestCase):
    def test_nakshatra_conversion(self):
        # 昴 = Krittika (index 2)、婁 = Ashwini (index 0)、胃 = Bharani (1)
        self.assertEqual(nakshatra_to_mansion(2), idx("昴"))
        self.assertEqual(nakshatra_to_mansion(0), idx("婁"))
        self.assertEqual(nakshatra_to_mansion(1), idx("胃"))
        self.assertEqual(nakshatra_to_mansion(26), idx("奎"))  # Revati -> 奎

    @requires_swe
    def test_moon_position_1990(self):
        # 月のサイデリアル黄経は約 302.44 度 (ダニシュター) -> 虚宿
        result = honmyo_by_moon_position(datetime(1990, 3, 24, 10, 30))
        self.assertEqual(result.mansion, "虚")
        self.assertAlmostEqual(result.moon_longitude, 302.44, delta=0.1)

    @requires_swe
    def test_methods_can_diverge(self):
        # 同じ出生でも、月位置方式 (虚宿) と旧暦方式 (奎宿) で結果が
        # 食い違う例。どちらが正しいとは言わず、方式の違いとして扱う。
        by_moon = honmyo_by_moon_position(datetime(1990, 3, 24, 10, 30))
        by_lunar = honmyo_from_gregorian(date(1990, 3, 24))
        self.assertEqual(by_moon.mansion, "虚")
        self.assertEqual(by_lunar.mansion, "奎")
        self.assertNotEqual(by_moon.mansion_index, by_lunar.mansion_index)

    @requires_swe
    def test_time_unknown_candidates(self):
        # 1990-03-24 は日中に月が虚宿から危宿へ移るため候補は 2 件
        result = honmyo_by_moon_position_time_unknown(date(1990, 3, 24))
        self.assertFalse(result.time_known)
        self.assertIsNone(result.mansion_index)
        self.assertEqual(result.candidate_names, ("虚", "危"))


if __name__ == "__main__":
    unittest.main()
