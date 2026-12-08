"""太乙神数 (太乙人道命法) (Phase 34 ― 枠組み) のテスト。

本フェーズは「確定できる部分だけ」を実装する:
- 十六神の配置表・太乙九宮・十二宮名 (調査 #12 の提示表)
- 命宮の進行方向 (陽男=順行 / 陰男=逆行 / 陰女=順行 / 陽女=逆行)
- 人道命法の剰余計算の算術 (合計 -> mod 720 -> mod 72 -> mod 12)
- 盤の生成 API が未確定 (UNRESOLVED) を理由付きで返すこと
正本テーブル (祖数・歳実数・節数) が未入手のため、出生情報から
盤を生成できることは検証しない (生成できないことが仕様)。
"""
from __future__ import annotations

import unittest

from meijutsu_engine.constants import STEMS, STEM_YANG
from meijutsu_engine.qimen.constants import PALACE_NAMES as QIMEN_PALACE_NAMES
from meijutsu_engine.taiyi import (
    STATUS_UNRESOLVED,
    FourCountsChart,
    RenDaoInput,
    TaiyiChart,
    compute_four_counts_chart,
    compute_rendao_numbers,
    compute_taiyi_chart,
    life_palace_direction,
    unresolved_items,
)
from meijutsu_engine.taiyi.constants import (
    DIRECTION_BACKWARD,
    DIRECTION_FORWARD,
    SIXTEEN_GODS,
    SIXTEEN_POSITIONS,
    SYSTEM_CYCLES,
    SYSTEM_FOUR_COUNTS,
    SYSTEM_RENDAO,
    TAIYI_PALACES,
    TAIYI_TRAVEL_PALACE_NUMBERS,
    TWELVE_PALACE_NAMES,
    UNRESOLVED_ITEMS,
)


class TestSixteenGods(unittest.TestCase):
    def test_table(self):
        # 調査 #12 で提示された十六神の配置表 (全件)
        self.assertEqual(
            SIXTEEN_GODS,
            {
                "子": "地主", "丑": "陽德", "艮": "和德", "寅": "呂申",
                "卯": "高叢", "辰": "太陽", "巽": "大炅", "巳": "大神",
                "午": "大威", "未": "天道", "坤": "大武", "申": "武德",
                "酉": "太簇", "戌": "陰主", "乾": "陰德", "亥": "大義",
            },
        )

    def test_positions(self):
        # 16 位置は重複なく、十二支 + 四維 (艮・巽・坤・乾) を含む
        self.assertEqual(len(SIXTEEN_POSITIONS), 16)
        self.assertEqual(set(SIXTEEN_POSITIONS), set(SIXTEEN_GODS))
        for corner in ("艮", "巽", "坤", "乾"):
            self.assertIn(corner, SIXTEEN_POSITIONS)
        for branch in "子丑寅卯辰巳午未申酉戌亥":
            self.assertIn(branch, SIXTEEN_POSITIONS)


class TestTaiyiPalaces(unittest.TestCase):
    def test_table(self):
        # 太乙九宮: 1=乾・2=離・3=艮・4=震・5=中・6=兌・7=坤・8=坎・9=巽
        self.assertEqual(
            TAIYI_PALACES,
            {1: "乾", 2: "離", 3: "艮", 4: "震", 5: "中",
             6: "兌", 7: "坤", 8: "坎", 9: "巽"},
        )

    def test_differs_from_qimen_luoshu(self):
        # 奇門の洛書九宮 (1=坎・2=坤・…) とは配列が異なる (混用しない)
        self.assertNotEqual(TAIYI_PALACES, QIMEN_PALACE_NAMES)
        self.assertEqual(TAIYI_PALACES[1], "乾")
        self.assertEqual(QIMEN_PALACE_NAMES[1], "坎")

    def test_travel_palaces_exclude_center(self):
        # 太乙は中五を行宮に使わず八宮を巡る
        self.assertNotIn(5, TAIYI_TRAVEL_PALACE_NUMBERS)
        self.assertEqual(len(TAIYI_TRAVEL_PALACE_NUMBERS), 8)


class TestTwelvePalaceNames(unittest.TestCase):
    def test_names(self):
        self.assertEqual(
            TWELVE_PALACE_NAMES,
            ("命宮", "兄弟", "妻妾", "男女", "財帛", "田宅",
             "官禄", "婢僕", "疾厄", "福徳", "相貌", "父母"),
        )
        self.assertEqual(TWELVE_PALACE_NAMES[0], "命宮")


class TestLifePalaceDirection(unittest.TestCase):
    def test_four_combinations(self):
        # 陽男=順行 / 陰男=逆行 / 陰女=順行 / 陽女=逆行
        self.assertEqual(life_palace_direction("甲", "male"), DIRECTION_FORWARD)
        self.assertEqual(life_palace_direction("乙", "male"), DIRECTION_BACKWARD)
        self.assertEqual(life_palace_direction("乙", "female"), DIRECTION_FORWARD)
        self.assertEqual(life_palace_direction("甲", "female"), DIRECTION_BACKWARD)

    def test_all_stems(self):
        # 全 10 干で、方向は年干の陰陽と性別の組合せどおりになる
        for stem, yang in zip(STEMS, STEM_YANG):
            self.assertEqual(
                life_palace_direction(stem, "male"),
                DIRECTION_FORWARD if yang else DIRECTION_BACKWARD,
            )
            self.assertEqual(
                life_palace_direction(stem, "female"),
                DIRECTION_BACKWARD if yang else DIRECTION_FORWARD,
            )

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            life_palace_direction("甲子", "male")
        with self.assertRaises(ValueError):
            life_palace_direction("X", "male")
        with self.assertRaises(ValueError):
            life_palace_direction("甲", "unknown")


class TestRenDaoNumbers(unittest.TestCase):
    def test_basic_arithmetic(self):
        # 合計 380 -> 天数 380 -> 地数 380 mod 72 = 20 -> 人数 20 mod 12 = 8
        numbers = compute_rendao_numbers(
            RenDaoInput(zushu=100, suijitsu=200, setsu=50, days_after_term=30)
        )
        self.assertEqual(numbers.total, 380)
        self.assertEqual(numbers.tianshu, 380)
        self.assertEqual(numbers.dishu, 20)
        self.assertEqual(numbers.renshu, 8)
        self.assertEqual(numbers.zero_positions, ())
        self.assertFalse(numbers.has_zero_remainder)

    def test_wraps_at_720(self):
        # 合計 1000 -> 天数 280 -> 地数 280 mod 72 = 64 -> 人数 64 mod 12 = 4
        numbers = compute_rendao_numbers(
            RenDaoInput(zushu=1000, suijitsu=0, setsu=0, days_after_term=0)
        )
        self.assertEqual(numbers.total, 1000)
        self.assertEqual(numbers.tianshu, 280)
        self.assertEqual(numbers.dishu, 64)
        self.assertEqual(numbers.renshu, 4)

    def test_zero_remainder_is_kept_not_substituted(self):
        # 合計 720 -> 三数すべて 0。置換規則は未確定のため 0 のまま保持し、
        # 0 が出た位置を記録する (720・72・12 へ勝手に置換しない)
        numbers = compute_rendao_numbers(
            RenDaoInput(zushu=720, suijitsu=0, setsu=0, days_after_term=0)
        )
        self.assertEqual(numbers.tianshu, 0)
        self.assertEqual(numbers.dishu, 0)
        self.assertEqual(numbers.renshu, 0)
        self.assertEqual(numbers.zero_positions, ("天数", "地数", "人数"))
        self.assertTrue(numbers.has_zero_remainder)

    def test_partial_zero_remainder(self):
        # 合計 72 -> 天数 72 -> 地数 0 -> 人数 0
        numbers = compute_rendao_numbers(
            RenDaoInput(zushu=72, suijitsu=0, setsu=0, days_after_term=0)
        )
        self.assertEqual(numbers.tianshu, 72)
        self.assertEqual(numbers.dishu, 0)
        self.assertEqual(numbers.renshu, 0)
        self.assertEqual(numbers.zero_positions, ("地数", "人数"))

    def test_input_validation(self):
        with self.assertRaises(ValueError):
            RenDaoInput(zushu=-1, suijitsu=0, setsu=0, days_after_term=0)
        with self.assertRaises(ValueError):
            RenDaoInput(zushu=1.5, suijitsu=0, setsu=0, days_after_term=0)
        with self.assertRaises(ValueError):
            RenDaoInput(zushu=True, suijitsu=0, setsu=0, days_after_term=0)
        with self.assertRaises(ValueError):
            compute_rendao_numbers({"zushu": 1})


class TestComputeTaiyiChart(unittest.TestCase):
    def test_unresolved_by_default(self):
        chart = compute_taiyi_chart()
        self.assertIsInstance(chart, TaiyiChart)
        self.assertEqual(chart.system, SYSTEM_RENDAO)
        self.assertEqual(chart.status, STATUS_UNRESOLVED)
        # 正本テーブルが無いため三数・命宮・身宮は返らない
        self.assertIsNone(chart.numbers)
        self.assertIsNone(chart.life_palace_position)
        self.assertIsNone(chart.body_palace_position)
        self.assertIsNone(chart.life_palace_direction)
        # 理由が列挙される (不足している正本データを明示する)
        self.assertTrue(chart.unresolved_reasons)
        joined = "".join(chart.unresolved_reasons)
        self.assertIn("正本テーブル", joined)
        self.assertIn("七十二局表", joined)
        self.assertIn("命宮・身宮", joined)
        # 十二宮名 (確定済みの静的データ) は保持する
        self.assertEqual(chart.palace_names, TWELVE_PALACE_NAMES)

    def test_direction_only_when_stem_and_gender_given(self):
        chart = compute_taiyi_chart(year_stem="甲", gender="male")
        self.assertEqual(chart.life_palace_direction, DIRECTION_FORWARD)
        # 方向が確定しても盤全体は未確定のまま
        self.assertEqual(chart.status, STATUS_UNRESOLVED)
        self.assertIsNone(chart.life_palace_position)

    def test_numbers_only_from_external_input(self):
        chart = compute_taiyi_chart(
            rendao_input=RenDaoInput(
                zushu=100, suijitsu=200, setsu=50, days_after_term=30
            )
        )
        self.assertIsNotNone(chart.numbers)
        self.assertEqual(chart.numbers.tianshu, 380)
        # 算術ができても、正本未照合のため盤は未確定のまま
        self.assertEqual(chart.status, STATUS_UNRESOLVED)
        joined = "".join(chart.unresolved_reasons)
        self.assertIn("未照合", joined)


class TestFourCountsSeparation(unittest.TestCase):
    def test_systems_are_distinct_types(self):
        # 四計 (360 周期) と人道命法 (720 周期) は別体系・別型
        self.assertEqual(SYSTEM_CYCLES[SYSTEM_FOUR_COUNTS], 360)
        self.assertEqual(SYSTEM_CYCLES[SYSTEM_RENDAO], 720)
        four = compute_four_counts_chart()
        self.assertIsInstance(four, FourCountsChart)
        self.assertNotIsInstance(four, TaiyiChart)
        self.assertEqual(four.system, SYSTEM_FOUR_COUNTS)
        self.assertEqual(four.cycle, 360)
        self.assertEqual(four.status, STATUS_UNRESOLVED)
        self.assertTrue(four.unresolved_reasons)


class TestUnresolvedItems(unittest.TestCase):
    def test_registry(self):
        items = unresolved_items()
        self.assertIs(items, UNRESOLVED_ITEMS)
        names = [item["item"] for item in items]
        # 未確定事項が型として列挙されている
        self.assertTrue(any("正本テーブル" in name for name in names))
        self.assertTrue(any("七十二局表" in name for name in names))
        self.assertTrue(any("命宮・身宮" in name for name in names))
        self.assertTrue(any("剰余が 0" in name for name in names))
        self.assertTrue(any("四計" in name for name in names))
        for item in items:
            self.assertTrue(item["status"])
            self.assertTrue(item["reason"])


if __name__ == "__main__":
    unittest.main()
