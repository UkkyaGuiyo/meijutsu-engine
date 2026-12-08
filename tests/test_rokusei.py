"""六星占術 (Phase 37) のテスト。

検証範囲:
- 星数の 2 方式 (六十干支方式 / 運命数方式) と公開計算例との一致
  (ケースA: 1989-07-10、ケースB: 1975-05-07。両方式とも一致する)
- 星人の範囲・空亡と旬の空亡 (constants.kongwang) との整合 (全 60)
- 極性 (出生年の十二支の陰陽) と霊合星人 (停止の支・サブ星人)
- 年運 (ケースC: 2027 年の公式発表との照合) と 12 周期の生成規則
- 年界 (jan_1 / lichun) の分離
- 未確定項目 (月運・日運・宿命大殺界) が理由付きで返ること

出典: notes/elis_research_14_rokusei.md (E.L.I.S. 調査 #14)
"""
from __future__ import annotations

import unittest
from datetime import date, timedelta

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.constants import BRANCHES, kongwang
from meijutsu_engine.rokusei.chart import (
    annual_fortune,
    annual_fortune_table,
    birth_year_branch,
    build_rokusei_chart,
    polarity_of_branch,
    star_number_by_day,
    star_number_by_fate_number,
    target_year_branch,
    unresolved_items,
)
from meijutsu_engine.rokusei.constants import (
    DAISAKKAI_PHASES,
    PHASES,
    REIGO_PAIRS,
    star_person_of,
    stop_branch_of,
    void_branches_of,
)

FATE_CONFIG = MeijutsuConfig(rokusei_star_number_method="fate_number")
LICHUN_CONFIG = MeijutsuConfig(rokusei_year_boundary="lichun")


class TestStarNumber(unittest.TestCase):
    def test_method_a_equals_day_index(self):
        # 2000-01-01 の日柱は戊午 (GC-001) = 六十干支の番号 55
        self.assertEqual(star_number_by_day(date(2000, 1, 1)), 55)

    def test_method_b_formula(self):
        self.assertEqual(star_number_by_fate_number(59, 10), 8)
        self.assertEqual(star_number_by_fate_number(44, 7), 50)
        # 61 以上は 60 を引く: 60 - 1 + 31 = 90 -> 30
        self.assertEqual(star_number_by_fate_number(60, 31), 30)
        # 境界: 運命数 1・1 日 -> 1、運命数 60・1 日 -> 60
        self.assertEqual(star_number_by_fate_number(1, 1), 1)
        self.assertEqual(star_number_by_fate_number(60, 1), 60)

    def test_method_b_validation(self):
        with self.assertRaises(ValueError):
            star_number_by_fate_number(0, 10)
        with self.assertRaises(ValueError):
            star_number_by_fate_number(10, 0)
        with self.assertRaises(ValueError):
            star_number_by_fate_number(10, 32)


class TestGoldenCaseA(unittest.TestCase):
    """1989-07-10 (婦人画報の細木かおり氏解説の例)。"""

    def test_method_a(self):
        chart = build_rokusei_chart(date(1989, 7, 10))
        self.assertEqual(chart.star_number, 8)
        self.assertEqual(chart.day_pillar, "辛未")
        self.assertEqual(chart.star_person, "土星人")
        self.assertEqual(chart.void_branches, ("戌", "亥"))
        self.assertEqual(chart.birth_year_branch, "巳")
        self.assertEqual(chart.polarity, "minus")
        self.assertEqual(chart.person_label, "土星人－")
        self.assertFalse(chart.is_reigo)
        self.assertIsNone(chart.reigo_sub_person)

    def test_method_b_agrees(self):
        chart = build_rokusei_chart(
            date(1989, 7, 10), config=FATE_CONFIG, fate_number=59
        )
        self.assertEqual(chart.star_number, 8)
        self.assertEqual(chart.person_label, "土星人－")


class TestGoldenCaseB(unittest.TestCase):
    """1975-05-07 (公開計算例)。霊合星人の検証を含む。"""

    def test_method_a(self):
        chart = build_rokusei_chart(date(1975, 5, 7))
        self.assertEqual(chart.star_number, 50)
        self.assertEqual(chart.day_pillar, "癸丑")
        self.assertEqual(chart.star_person, "木星人")
        self.assertEqual(chart.void_branches, ("寅", "卯"))
        self.assertEqual(chart.birth_year_branch, "卯")
        self.assertEqual(chart.polarity, "minus")
        self.assertEqual(chart.person_label, "木星人－")
        # 卯は木星人マイナスの「停止」の支 -> 霊合星人、サブは金星人
        self.assertTrue(chart.is_reigo)
        self.assertEqual(chart.reigo_sub_person, "金星人")

    def test_method_b_agrees(self):
        chart = build_rokusei_chart(
            date(1975, 5, 7), config=FATE_CONFIG, fate_number=44
        )
        self.assertEqual(chart.star_number, 50)
        self.assertTrue(chart.is_reigo)


class TestStarPersonTable(unittest.TestCase):
    def test_ranges(self):
        expected = [
            (1, "土星人"), (10, "土星人"), (11, "金星人"), (20, "金星人"),
            (21, "火星人"), (30, "火星人"), (31, "天王星人"),
            (40, "天王星人"), (41, "木星人"), (50, "木星人"),
            (51, "水星人"), (60, "水星人"),
        ]
        for number, name in expected:
            self.assertEqual(star_person_of(number)[0], name)

    def test_out_of_range(self):
        with self.assertRaises(ValueError):
            star_person_of(0)
        with self.assertRaises(ValueError):
            star_person_of(61)

    def test_void_matches_kongwang_for_all_60(self):
        # 2000-01-01 は日柱インデックス 54 (戊午)。そこから全 60 を走査し、
        # 星人の空亡がその日の旬の空亡と一致することを確認する
        base = date(2000, 1, 1)
        for idx in range(60):
            d = base + timedelta(days=(idx - 54) % 60)
            chart = build_rokusei_chart(d)
            self.assertEqual(chart.star_number, idx + 1)
            self.assertEqual(chart.day_cycle_index, idx)
            self.assertEqual(chart.void_branches, kongwang(idx))


class TestPolarityAndReigo(unittest.TestCase):
    def test_polarity_all_branches(self):
        for branch in "子寅辰午申戌":
            self.assertEqual(polarity_of_branch(branch), "plus")
        for branch in "丑卯巳未酉亥":
            self.assertEqual(polarity_of_branch(branch), "minus")

    def test_stop_branch_table(self):
        # 調査 #14 の対応表: プラスは空亡の第 1 支、マイナスは第 2 支
        expected = {
            ("土星人", "plus"): "戌", ("土星人", "minus"): "亥",
            ("金星人", "plus"): "申", ("金星人", "minus"): "酉",
            ("火星人", "plus"): "午", ("火星人", "minus"): "未",
            ("天王星人", "plus"): "辰", ("天王星人", "minus"): "巳",
            ("木星人", "plus"): "寅", ("木星人", "minus"): "卯",
            ("水星人", "plus"): "子", ("水星人", "minus"): "丑",
        }
        for (person, polarity), branch in expected.items():
            self.assertEqual(stop_branch_of(person, polarity), branch)

    def test_reigo_pairs_symmetric(self):
        for main, sub in REIGO_PAIRS.items():
            self.assertEqual(REIGO_PAIRS[sub], main)
        self.assertEqual(void_branches_of("水星人"), ("子", "丑"))


class TestAnnualFortune(unittest.TestCase):
    def test_golden_case_c_2027(self):
        # 2027 年 (未年) の公式発表: 火星人＋は減退、火星人－は停止、
        # 金星人＋は陰影
        kasei_plus = build_rokusei_chart(date(1990, 3, 24))
        self.assertEqual(kasei_plus.person_label, "火星人＋")
        self.assertEqual(annual_fortune(kasei_plus, 2027).phase, "減退")

        kasei_minus = build_rokusei_chart(date(1981, 1, 6))
        self.assertEqual(kasei_minus.person_label, "火星人－")
        self.assertEqual(annual_fortune(kasei_minus, 2027).phase, "停止")

        kinsei_plus = build_rokusei_chart(date(1980, 1, 2))
        self.assertEqual(kinsei_plus.person_label, "金星人＋")
        self.assertEqual(annual_fortune(kinsei_plus, 2027).phase, "陰影")

    def test_kasei_table(self):
        # 調査 #14 の火星人早見表のうち、生成規則と一致するセル
        # (マイナス・巳年の 1 セルは提示表が規則と整合しないため
        # 採用しない。chart.py のモジュール docstring 参照)
        plus = build_rokusei_chart(date(1990, 3, 24))
        plus_table = {e.branch: e.phase for e in annual_fortune_table(plus)}
        self.assertEqual(plus_table["巳"], "陰影")
        self.assertEqual(plus_table["午"], "停止")
        self.assertEqual(plus_table["未"], "減退")
        self.assertEqual(plus_table["申"], "種子")
        self.assertEqual(plus_table["酉"], "緑生")

        minus = build_rokusei_chart(date(1981, 1, 6))
        minus_table = {e.branch: e.phase for e in annual_fortune_table(minus)}
        self.assertEqual(minus_table["午"], "陰影")
        self.assertEqual(minus_table["未"], "停止")
        self.assertEqual(minus_table["申"], "減退")
        self.assertEqual(minus_table["酉"], "種子")

    def test_table_is_full_cycle(self):
        chart = build_rokusei_chart(date(1989, 7, 10))
        table = annual_fortune_table(chart)
        self.assertEqual([e.branch for e in table], list(BRANCHES))
        self.assertEqual({e.phase for e in table}, {p[0] for p in PHASES})
        daisakkai = [e.branch for e in table if e.category == "大殺界"]
        self.assertEqual(len(daisakkai), 3)
        self.assertEqual(
            {e.phase for e in table if e.category == "大殺界"},
            set(DAISAKKAI_PHASES),
        )
        categories = {e.phase: e.category for e in table}
        self.assertEqual(categories["健弱"], "小殺界")
        self.assertEqual(categories["乱気"], "中殺界")
        self.assertIsNone(categories["種子"])

    def test_annual_fortune_fields(self):
        chart = build_rokusei_chart(date(1990, 3, 24))
        fortune = annual_fortune(chart, 2027)
        self.assertEqual(fortune.target_year_branch, "未")
        self.assertEqual(fortune.phase, "減退")
        self.assertEqual(fortune.category, "大殺界")
        self.assertTrue(fortune.is_daisakkai)


class TestYearBoundary(unittest.TestCase):
    def test_jan_1_default(self):
        # 1990 年は庚午年。1 月生まれでも年支は午
        self.assertEqual(birth_year_branch(date(1990, 1, 15), MeijutsuConfig()), "午")
        self.assertEqual(target_year_branch(2027, MeijutsuConfig()), "未")

    def test_lichun(self):
        # 立春前 (1 月) は前年の巳年として扱う
        self.assertEqual(birth_year_branch(date(1990, 1, 15), LICHUN_CONFIG), "巳")
        # 立春後は午年
        self.assertEqual(birth_year_branch(date(1990, 3, 24), LICHUN_CONFIG), "午")
        self.assertEqual(target_year_branch(2027, LICHUN_CONFIG), "未")

    def test_lichun_changes_polarity(self):
        chart = build_rokusei_chart(date(1990, 1, 15), config=LICHUN_CONFIG)
        self.assertEqual(chart.birth_year_branch, "巳")
        self.assertEqual(chart.polarity, "minus")


class TestConfigAndUnresolved(unittest.TestCase):
    def test_fate_number_required(self):
        with self.assertRaises(ValueError):
            build_rokusei_chart(date(1989, 7, 10), config=FATE_CONFIG)

    def test_unknown_config_values_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(rokusei_star_number_method="unknown")
        with self.assertRaises(ValueError):
            MeijutsuConfig(rokusei_year_boundary="lunar")

    def test_unresolved_items(self):
        items = {e.item: e for e in unresolved_items()}
        for name in ("月運", "日運", "宿命大殺界"):
            self.assertIn(name, items)
            self.assertEqual(items[name].status, "未確定")
            self.assertTrue(items[name].reason)


if __name__ == "__main__":
    unittest.main()
