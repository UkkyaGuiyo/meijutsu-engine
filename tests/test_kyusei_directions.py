"""九星気学 (Phase 23) 方位の吉凶判定のテスト。

ゴールデン値の出典: E.L.I.S. 調査 #07 (notes/elis_research_07_kyusei.md)。
- 五行関係の例 (本命 一白水星: 六白・七赤=生気 / 三碧・四緑=退気 /
  二黒・五黄・八白=殺気 / 九紫=死気) は同調査 §4-4。
- 五黄が中宮なら五黄殺・暗剣殺は成立せず、本命星が中宮なら本命殺・
  本命的殺は成立しない (八方塞がりは別項目) ことは同調査 §3-4。
- 破は支の冲 (index + 6) を使う (同調査 §4-1)。
- 同会吉方 (被同会星方式) は同調査 §4-6 の一方式。
"""
import unittest
from datetime import date, datetime

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.kyusei import (
    analyze_directions,
    break_for_branch,
    build_day_chart,
    build_kyusei_chart,
    check_doukai,
    detect_position_oppositions,
    element_relation,
    favorable_directions,
    favorable_stars,
    flying_chart,
)


class TestElementRelation(unittest.TestCase):
    def test_golden_base_ippaku(self):
        # 調査 #07 §4-4 の例: 本命星が一白水星の場合
        expected = {
            6: "生気", 7: "生気",      # 金生水
            1: "比和",                  # 同じ水
            3: "退気", 4: "退気",      # 水生木
            2: "殺気", 5: "殺気", 8: "殺気",  # 土剋水
            9: "死気",                  # 水剋火
        }
        for star, rel in expected.items():
            self.assertEqual(element_relation(1, star), rel, f"star {star}")

    def test_relation_symmetry(self):
        # 生気 <-> 退気、殺気 <-> 死気 は視点を変えると入れ替わる
        pair = {"生気": "退気", "退気": "生気", "殺気": "死気",
                "死気": "殺気", "比和": "比和"}
        for a in range(1, 10):
            for b in range(1, 10):
                self.assertEqual(
                    element_relation(b, a), pair[element_relation(a, b)],
                    f"{a} vs {b}",
                )

    def test_favorable_stars(self):
        self.assertEqual(
            favorable_stars(1, ("生気", "比和", "退気")), (1, 3, 4, 6, 7)
        )
        self.assertEqual(favorable_stars(1, ("生気",)), (6, 7))


class TestGoouAndHonmeiSatsu(unittest.TestCase):
    def test_goou_satsu_and_anken(self):
        chart = flying_chart(1)  # 五黄は離宮 (南)
        a = analyze_directions(chart, "year", honmei_star=2)
        self.assertEqual(a.goou_satsu, "south")
        self.assertEqual(a.anken_satsu, "north")
        self.assertIn("south", a.bad_directions)
        self.assertIn("north", a.bad_directions)

    def test_honmei_satsu_pair(self):
        chart = flying_chart(6)  # 一白は離宮 (南)
        a = analyze_directions(chart, "month", honmei_star=1)
        self.assertEqual(a.honmei_satsu, "south")
        self.assertEqual(a.honmei_tekisatsu, "north")
        self.assertFalse(a.happo_fusagari)

    def test_goou_center_year(self):
        # 本命星=五黄の節年 (2031) の年盤: 中宮=五黄のため
        # 五黄殺・暗剣殺・本命殺・本命的殺はすべて成立しない
        chart = build_kyusei_chart(datetime(2031, 6, 1, 12, 0))
        self.assertEqual(chart.honmei.value, 5)
        a = analyze_directions(
            chart.year_chart, "year", honmei_star=5,
            getsumei_star=chart.getsumei.value,
        )
        self.assertIsNone(a.goou_satsu)
        self.assertIsNone(a.anken_satsu)
        self.assertIsNone(a.honmei_satsu)
        self.assertIsNone(a.honmei_tekisatsu)
        # 八方塞がりは方位判定とは別項目として記録される
        self.assertTrue(a.happo_fusagari)

    def test_year_chart_honmei_always_center(self):
        # 年盤は中宮=本命星で作るため、本命殺は年盤では常に成立しない
        chart = build_kyusei_chart(datetime(1928, 1, 20, 12, 0))
        a = analyze_directions(chart.year_chart, "year", honmei_star=1)
        self.assertIsNone(a.honmei_satsu)
        self.assertTrue(a.happo_fusagari)


class TestBreak(unittest.TestCase):
    def test_palace_scope(self):
        # 子の冲は午 -> 離宮 (南)。日盤なら日破
        r = break_for_branch("day", 0)
        self.assertEqual(r.name, "日破")
        self.assertEqual(r.opposing_branch, "午")
        self.assertEqual(r.scope, "palace")
        self.assertEqual(r.palace, "south")

    def test_names_by_kind(self):
        self.assertEqual(break_for_branch("year", 0).name, "歳破")
        self.assertEqual(break_for_branch("month", 0).name, "月破")
        self.assertEqual(break_for_branch("hour", 0).name, "時破")

    def test_branch_pairs(self):
        # 支の冲は index + 6: 卯 (3) の冲は酉 (9) -> 兌宮 (西)
        r = break_for_branch("month", 3)
        self.assertEqual(r.opposing_branch, "酉")
        self.assertEqual(r.palace, "west")

    def test_day_chart_2026_12_04(self):
        # 2026-12-04 の日干支は壬子 (調査 #07 §7-3) -> 日破は南
        dc = build_day_chart(date(2026, 12, 4))
        self.assertEqual(dc.day_pillar, "壬子")
        a = analyze_directions(
            dc.chart, "day", honmei_star=1, base_branch_index=0
        )
        self.assertIsNotNone(a.ha)
        self.assertEqual(a.ha.palace, "south")
        self.assertIn("south", a.bad_directions)

    def test_scope_30deg(self):
        config = MeijutsuConfig(kyusei_break_scope="branch_30deg")
        r = break_for_branch("month", 3, config)  # 卯 -> 冲は酉
        self.assertEqual(r.scope, "branch_30deg")
        self.assertIsNone(r.palace)
        self.assertEqual(r.sector_center_deg, 270.0)
        self.assertEqual(r.sector_width_deg, 30.0)

    def test_scope_30deg_not_in_bad_palaces(self):
        config = MeijutsuConfig(kyusei_break_scope="branch_30deg")
        a = analyze_directions(
            flying_chart(2), "day", honmei_star=3,
            base_branch_index=0, config=config,
        )
        self.assertIsNotNone(a.ha)
        self.assertEqual(a.ha.opposing_branch, "午")
        # 30 度方式では宮単位の凶方位集合には含めない
        # (この盤では他の判定でも南は凶にならない)
        self.assertNotIn("south", a.bad_directions)
        self.assertTrue(
            any("30 度方式" in n for n in a.notes)
        )

    def test_no_branch_no_break(self):
        a = analyze_directions(flying_chart(1), "year", honmei_star=1)
        self.assertIsNone(a.ha)


class TestGetsumeiSatsuModes(unittest.TestCase):
    def setUp(self):
        # 中宮=一白の盤では二黒は乾宮 (北西)
        self.chart = flying_chart(1)

    def test_reference_mode(self):
        a = analyze_directions(self.chart, "month", honmei_star=3,
                               getsumei_star=2)
        self.assertEqual(a.getsumei_satsu, "northwest")
        self.assertEqual(a.getsumei_tekisatsu, "southeast")
        self.assertIn("northwest", a.reference_directions)
        self.assertNotIn("northwest", a.bad_directions)

    def test_active_mode(self):
        config = MeijutsuConfig(kyusei_getsumei_satsu_mode="active")
        a = analyze_directions(self.chart, "month", honmei_star=3,
                               getsumei_star=2, config=config)
        self.assertIn("northwest", a.bad_directions)
        self.assertIn("southeast", a.bad_directions)

    def test_disabled_mode(self):
        config = MeijutsuConfig(kyusei_getsumei_satsu_mode="disabled")
        a = analyze_directions(self.chart, "month", honmei_star=3,
                               getsumei_star=2, config=config)
        self.assertIsNone(a.getsumei_satsu)
        self.assertIsNone(a.getsumei_tekisatsu)

    def test_getsumei_in_center(self):
        a = analyze_directions(flying_chart(6), "month", honmei_star=1,
                               getsumei_star=6)
        self.assertIsNone(a.getsumei_satsu)


class TestPositionOpposition(unittest.TestCase):
    def test_detect(self):
        # 中宮=一白の盤では三碧が兌宮 (西) = 震宮 (東) の正反対
        self.assertEqual(detect_position_oppositions(flying_chart(1)), (3,))

    def test_reference_mode_not_bad(self):
        a = analyze_directions(flying_chart(1), "year", honmei_star=2)
        self.assertEqual(a.position_oppositions, (3,))
        self.assertIn("west", a.reference_directions)
        self.assertNotIn("west", a.bad_directions)

    def test_bad_mode(self):
        config = MeijutsuConfig(kyusei_position_opposition_mode="bad")
        a = analyze_directions(flying_chart(1), "year", honmei_star=2,
                               config=config)
        self.assertIn("west", a.bad_directions)

    def test_disabled_mode(self):
        config = MeijutsuConfig(kyusei_position_opposition_mode="disabled")
        a = analyze_directions(flying_chart(1), "year", honmei_star=2,
                               config=config)
        self.assertEqual(a.position_oppositions, ())


class TestKippou(unittest.TestCase):
    def setUp(self):
        # 中宮=六白の盤: 乾宮 七赤 / 兌宮 八白 / 艮宮 九紫 / 離宮 一白 /
        # 坎宮 二黒 / 坤宮 三碧 / 震宮 四緑 / 巽宮 五黄
        self.chart = flying_chart(6)

    def test_maximum_and_small(self):
        # 本命 一白の吉星は {1,3,4,6,7}、月命 六白の吉星は {1,2,5,6,7,8}
        # 共通は {1,6,7}。盤上で方位を持つのは 七赤 (北西) と 一白 (南)
        r = favorable_directions(self.chart, honmei_star=1, getsumei_star=6)
        self.assertEqual(set(r.maximum), {"northwest", "south"})
        # 小吉方は本命のみの吉: 三碧 (南西)・四緑 (東)
        self.assertEqual(set(r.small), {"southwest", "east"})
        self.assertEqual(set(r.maximum_stars), {1, 6, 7})

    def test_bad_directions_excluded(self):
        r = favorable_directions(
            self.chart, honmei_star=1, getsumei_star=6,
            bad_directions={"south"},
        )
        self.assertEqual(set(r.maximum), {"northwest"})
        self.assertEqual(set(r.small), {"southwest", "east"})

    def test_without_getsumei_no_maximum(self):
        config = MeijutsuConfig(kyusei_kippou_use_getsumei=False)
        r = favorable_directions(
            self.chart, honmei_star=1, getsumei_star=6, config=config
        )
        self.assertEqual(r.maximum, ())
        self.assertEqual(
            set(r.small), {"northwest", "south", "southwest", "east"}
        )

    def test_custom_favorable_relations(self):
        # 生気のみを吉とする設定: 本命 一白の吉星は金星 (六白・七赤)、
        # 月命 六白の吉星は土星 (二黒・五黄・八白) で、共通吉星は無い
        config = MeijutsuConfig(kyusei_kippou_favorable_relations=("生気",))
        r = favorable_directions(
            self.chart, honmei_star=1, getsumei_star=6, config=config
        )
        self.assertEqual(r.honmei_favorable_stars, (6, 7))
        self.assertEqual(r.getsumei_favorable_stars, (2, 5, 8))
        self.assertEqual(r.maximum, ())
        # 小吉方は本命の吉星のうち方位を持つ七赤 (北西) のみ
        # (六白は中宮で方位を持たない)
        self.assertEqual(set(r.small), {"northwest"})


class TestDoukai(unittest.TestCase):
    def test_established(self):
        # 中宮=二黒の盤では一白は巽宮 (南東)。巽宮の定位星は四緑 (木)。
        # 一白 (水) から見て退気 = 相剋ではないため成立する
        r = check_doukai(flying_chart(2), "month", honmei_star=1)
        self.assertTrue(r.applicable)
        self.assertTrue(r.established)
        self.assertEqual(r.palace, "southeast")
        self.assertEqual(r.doukai_star, 4)

    def test_conflict_relation(self):
        # 中宮=六白の盤では一白は離宮 (南)。離宮の定位星は九紫 (火)。
        # 水剋火 = 死気 (相剋) のため成立しない
        r = check_doukai(flying_chart(6), "month", honmei_star=1)
        self.assertTrue(r.applicable)
        self.assertFalse(r.established)
        self.assertEqual(r.reason, "doukai_star_in_conflict_relation")

    def test_bad_direction_overlap(self):
        r = check_doukai(
            flying_chart(2), "month", honmei_star=1,
            bad_directions={"southeast"},
        )
        self.assertFalse(r.established)
        self.assertEqual(r.reason, "palace_overlaps_bad_direction")

    def test_day_and_hour_not_applicable(self):
        for kind in ("day", "hour"):
            r = check_doukai(flying_chart(2), kind, honmei_star=1)
            self.assertFalse(r.applicable)
            self.assertFalse(r.established)

    def test_honmei_in_center(self):
        # 年盤 (中宮=本命星) では同会は成立しない
        r = check_doukai(flying_chart(5), "year", honmei_star=5)
        self.assertTrue(r.applicable)
        self.assertFalse(r.established)
        self.assertEqual(r.reason, "honmei_in_center")


class TestConfigValidation(unittest.TestCase):
    def test_new_settings_validation(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_break_scope="unknown")
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_getsumei_satsu_mode="unknown")
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_position_opposition_mode="unknown")
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_kippou_favorable_relations=("不明",))
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_kippou_favorable_relations=())
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_kippou_use_getsumei="yes")


if __name__ == "__main__":
    unittest.main()
