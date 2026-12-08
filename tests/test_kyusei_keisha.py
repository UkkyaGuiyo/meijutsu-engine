"""九星気学 (Phase 23) 傾斜宮のテスト。

ゴールデン値の出典: E.L.I.S. 調査 #07 (notes/elis_research_07_kyusei.md)。
- 1928-01-20 (本命 一白・月命 六白) -> 離宮傾斜 は同調査 §1-4 の例
  (月盤の中宮に六白を置くと一白は離宮に入る) と §7-1。
- 同星時の特例表 (東洋運勢学会方式の裏卦表、八雲院方式の五黄男女別表)
  は同調査 §1-4 の比較表。
- 2022-08-10 -> 本命 五黄・節月 申月・月命 五黄 は同調査 §7-5 の
  追加テストケース (プロファイルごとに期待値が変わる)。
"""
import unittest
from datetime import date, datetime

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.kyusei import (
    build_kyusei_chart,
    inclination_for_chart,
    inclination_palace,
)
from meijutsu_engine.kyusei.chart import KyuseiChart, StarResult


class TestInclinationNormal(unittest.TestCase):
    def test_golden_1928_01_20(self):
        # 本命 一白・月命 六白 -> 離宮 (南) 傾斜 (調査 #07 §1-4)
        r = inclination_palace(1, 6)
        self.assertEqual(r.status, "confirmed")
        self.assertEqual(r.palace, "south")

    def test_golden_via_chart(self):
        chart = build_kyusei_chart(datetime(1928, 1, 20, 12, 0))
        self.assertEqual(chart.honmei.value, 1)
        self.assertEqual(chart.getsumei.value, 6)
        r = inclination_for_chart(chart)
        self.assertEqual(r.status, "confirmed")
        self.assertEqual(r.palace, "south")

    def test_normal_case_ignores_profile(self):
        # 同星でなければ特例プロファイルは結果に影響しない
        for profile in ("centered", "opposite_home_palace", "gender_specific"):
            r = inclination_palace(2, 5, profile=profile)
            self.assertEqual(r.status, "confirmed")
            self.assertIsNotNone(r.palace)
            self.assertNotEqual(r.palace, "center")


class TestSameStarProfiles(unittest.TestCase):
    def test_centered(self):
        for star in range(1, 10):
            r = inclination_palace(star, star, profile="centered")
            self.assertEqual(r.status, "confirmed")
            self.assertEqual(r.palace, "center", f"star {star}")

    def test_opposite_home_palace_table(self):
        # 調査 #07 §1-4 の東洋運勢学会方式の表 (裏卦)
        expected = {
            1: "south",       # 離宮
            2: "northwest",   # 乾宮
            3: "southeast",   # 巽宮
            4: "east",        # 震宮
            6: "southwest",   # 坤宮
            7: "northeast",   # 艮宮
            8: "west",        # 兌宮
            9: "north",       # 坎宮
        }
        for star, palace in expected.items():
            r = inclination_palace(star, star, profile="opposite_home_palace")
            self.assertEqual(r.status, "confirmed", f"star {star}")
            self.assertEqual(r.palace, palace, f"star {star}")

    def test_opposite_goou_is_none_but_confirmed(self):
        # 五黄・五黄は裏卦方式では「傾斜なし」。未確定ではなく
        # 確定した「なし」として返る
        r = inclination_palace(5, 5, profile="opposite_home_palace")
        self.assertEqual(r.status, "confirmed")
        self.assertIsNone(r.palace)
        self.assertEqual(r.reason, "keisha_none_in_opposite_home_palace")

    def test_gender_specific_goou(self):
        r = inclination_palace(5, 5, profile="gender_specific", gender="male")
        self.assertEqual(r.status, "confirmed")
        self.assertEqual(r.palace, "west")  # 兌宮
        r = inclination_palace(5, 5, profile="gender_specific", gender="female")
        self.assertEqual(r.status, "confirmed")
        self.assertEqual(r.palace, "northwest")  # 乾宮

    def test_gender_specific_goou_unknown_gender(self):
        r = inclination_palace(5, 5, profile="gender_specific")
        self.assertEqual(r.status, "candidates")
        self.assertEqual(set(r.candidates), {"west", "northwest"})

    def test_gender_specific_other_stars_same_as_opposite(self):
        for star in (1, 2, 3, 4, 6, 7, 8, 9):
            a = inclination_palace(star, star, profile="gender_specific")
            b = inclination_palace(star, star, profile="opposite_home_palace")
            self.assertEqual(a.palace, b.palace, f"star {star}")

    def test_default_profile_is_centered(self):
        r = inclination_palace(5, 5)
        self.assertEqual(r.profile, "centered")
        self.assertEqual(r.palace, "center")

    def test_profile_from_config(self):
        config = MeijutsuConfig(kyusei_keisha_profile="opposite_home_palace")
        r = inclination_palace(1, 1, config=config)
        self.assertEqual(r.profile, "opposite_home_palace")
        self.assertEqual(r.palace, "south")

    def test_invalid_profile_and_gender(self):
        with self.assertRaises(ValueError):
            inclination_palace(1, 1, profile="unknown")
        with self.assertRaises(ValueError):
            inclination_palace(5, 5, profile="gender_specific", gender="x")


class TestGolden2022Goou(unittest.TestCase):
    """2022-08-10 (本命 五黄・月命 五黄) の特例検証 (調査 #07 §7-5)。"""

    def setUp(self):
        self.chart = build_kyusei_chart(date(2022, 8, 10))
        self.assertEqual(self.chart.honmei.value, 5)
        self.assertEqual(self.chart.getsumei.value, 5)

    def test_centered(self):
        r = inclination_for_chart(self.chart, profile="centered")
        self.assertEqual(r.status, "confirmed")
        self.assertEqual(r.palace, "center")

    def test_opposite_is_none(self):
        r = inclination_for_chart(
            self.chart, profile="opposite_home_palace"
        )
        self.assertEqual(r.status, "confirmed")
        self.assertIsNone(r.palace)

    def test_gender_specific_unknown_gender_candidates(self):
        r = inclination_for_chart(self.chart, profile="gender_specific")
        self.assertEqual(r.status, "candidates")
        self.assertEqual(set(r.candidates), {"west", "northwest"})

    def test_gender_specific_with_gender(self):
        r = inclination_for_chart(
            self.chart, profile="gender_specific", gender="female"
        )
        self.assertEqual(r.status, "confirmed")
        self.assertEqual(r.palace, "northwest")


class TestCandidatePropagation(unittest.TestCase):
    def test_risshun_day_candidates(self):
        # 2026-02-04 (立春当日・時刻不明): 本命星は 二黒/一白、
        # 月命星は 九紫/八白 の候補 -> 傾斜宮も候補併記になる
        chart = build_kyusei_chart(date(2026, 2, 4))
        self.assertEqual(chart.honmei.status, "candidates")
        r = inclination_for_chart(chart)
        self.assertEqual(r.status, "candidates")
        self.assertEqual(
            set(r.candidates), {"west", "northeast", "northwest"}
        )

    def test_undetermined_propagates(self):
        chart = KyuseiChart(
            birth=date(2000, 1, 1),
            time_known=False,
            solar_year=None,
            month_index=None,
            honmei=StarResult.undetermined("birth_time_missing"),
            getsumei=StarResult.confirmed(3),
            nichimei=StarResult.undetermined("birth_time_missing"),
            jimei=StarResult.undetermined("birth_time_missing"),
            year_chart=None,
            month_chart=None,
            day_chart=None,
            hour_chart=None,
        )
        r = inclination_for_chart(chart)
        self.assertEqual(r.status, "undetermined")


class TestConfigValidation(unittest.TestCase):
    def test_keisha_profile_validation(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_keisha_profile="unknown")


if __name__ == "__main__":
    unittest.main()
