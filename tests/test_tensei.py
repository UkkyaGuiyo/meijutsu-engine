"""天星術 (Phase 40) のテスト。

検証範囲:
- ゴールデンケース 4 件 (公開資料の計算例) で公式手順 (早見表
  方式) と簡略式 (推論) の双方が一致すること
- 対応表の完全性 (全 60 番号が 12 タイプのいずれか 1 つに
  一意に属し、各タイプの番号数が仕様どおりであること)
- 運命数 0 の処理、天星ナンバーの境界値 (60 / 61 / 90)
- 入力検証 (運命数の範囲、日付の型)
- 根拠区分 (早見表方式 / 簡略式) が結果に保持されること

出典: notes/elis_research_17_tenseijutsu.md (E.L.I.S. 調査 #17)
"""
from __future__ import annotations

import unittest
from datetime import date

from meijutsu_engine.tensei.chart import (
    build_tensei_chart,
    tensei_number_from_date,
    tensei_number_from_fate_number,
    unresolved_items,
)
from meijutsu_engine.tensei.constants import (
    NUMBER_METHOD_LOOKUP_TABLE,
    NUMBER_METHOD_SIMPLIFIED_FORMULA,
    NUMBER_TO_TYPE,
    RHYTHM_NAMES,
    TYPE_GROUPS,
    TYPE_NUMBERS,
    group_of_type,
    star_type_of_number,
)

# 公開資料の計算例 (ゴールデン)。出典: ESSE / Oggi / FIGARO
GOLDEN_CASES = (
    # (生年月日, 運命数, 天星ナンバー, 天星タイプ, グループ)
    (date(1992, 6, 21), 44, 5, "大陸", "地球グループ"),
    (date(1987, 6, 26), 17, 43, "空", "地球グループ"),
    (date(1987, 2, 19), 17, 36, "新月", "月グループ"),
    (date(1983, 4, 10), 55, 5, "大陸", "地球グループ"),
)

EXPECTED_TYPE_COUNTS = {
    "満月": 5,
    "上弦の月": 4,
    "下弦の月": 5,
    "新月": 6,
    "空": 6,
    "山脈": 6,
    "大陸": 6,
    "海": 4,
    "朝日": 4,
    "真昼": 4,
    "夕焼け": 4,
    "深夜": 6,
}


class TestGoldenOfficial(unittest.TestCase):
    def test_golden_cases_lookup_table(self):
        for birth, fate, number, star_type, group in GOLDEN_CASES:
            with self.subTest(birth=birth):
                chart = build_tensei_chart(birth, fate_number=fate)
                self.assertEqual(chart.tensei_number, number)
                self.assertEqual(chart.star_type, star_type)
                self.assertEqual(chart.group, group)
                self.assertEqual(chart.fate_number, fate)
                self.assertEqual(
                    chart.number_method, NUMBER_METHOD_LOOKUP_TABLE
                )

    def test_golden_function_direct(self):
        for birth, fate, number, _star_type, _group in GOLDEN_CASES:
            with self.subTest(birth=birth):
                self.assertEqual(
                    tensei_number_from_fate_number(fate, birth.day), number
                )


class TestSimplifiedFormula(unittest.TestCase):
    def test_simplified_matches_golden(self):
        # 簡略式 (推論) がゴールデン 4 件すべてで公式手順と一致
        # することを確認する (調査 #17 の検証結果の再現)
        for birth, _fate, number, star_type, _group in GOLDEN_CASES:
            with self.subTest(birth=birth):
                self.assertEqual(tensei_number_from_date(birth), number)
                chart = build_tensei_chart(birth)
                self.assertEqual(chart.tensei_number, number)
                self.assertEqual(chart.star_type, star_type)

    def test_simplified_marks_basis_as_inference(self):
        chart = build_tensei_chart(date(1992, 6, 21))
        self.assertEqual(
            chart.number_method, NUMBER_METHOD_SIMPLIFIED_FORMULA
        )
        self.assertIn("推論", chart.number_basis)
        self.assertIn("確定として扱わない", chart.number_basis)
        # 簡略式では運命数 (早見表の値) は保持しない
        self.assertIsNone(chart.fate_number)

    def test_epoch_date(self):
        # 起点 1944-01-01 は経過日数 0 なので天星ナンバー 1
        self.assertEqual(tensei_number_from_date(date(1944, 1, 1)), 1)
        self.assertEqual(tensei_number_from_date(date(1944, 1, 2)), 2)
        self.assertEqual(tensei_number_from_date(date(1944, 3, 1)), 1)


class TestFateNumberBoundaries(unittest.TestCase):
    def test_fate_zero_is_valid(self):
        # 運命数 0 は中間値として有効 (調査 #17)
        self.assertEqual(tensei_number_from_fate_number(0, 15), 15)
        self.assertEqual(star_type_of_number(15), "山脈")
        self.assertEqual(tensei_number_from_fate_number(0, 1), 1)

    def test_exactly_60_stays(self):
        self.assertEqual(tensei_number_from_fate_number(59, 1), 60)
        self.assertEqual(star_type_of_number(60), "空")
        self.assertEqual(tensei_number_from_fate_number(30, 30), 60)

    def test_61_wraps_to_1(self):
        self.assertEqual(tensei_number_from_fate_number(59, 2), 1)
        self.assertEqual(star_type_of_number(1), "大陸")

    def test_max_sum(self):
        # 59 + 31 = 90 -> 30
        self.assertEqual(tensei_number_from_fate_number(59, 31), 30)
        self.assertEqual(star_type_of_number(30), "深夜")

    def test_invalid_fate_number(self):
        for bad in (-1, 60, 100):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    tensei_number_from_fate_number(bad, 15)
        with self.assertRaises(ValueError):
            tensei_number_from_fate_number(True, 15)

    def test_invalid_day(self):
        for bad in (0, 32):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    tensei_number_from_fate_number(10, bad)

    def test_invalid_birth_date_type(self):
        with self.assertRaises(ValueError):
            build_tensei_chart("1992-06-21")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            tensei_number_from_date("1992-06-21")  # type: ignore[arg-type]


class TestMappingCompleteness(unittest.TestCase):
    def test_all_60_numbers_classified_uniquely(self):
        self.assertEqual(sorted(NUMBER_TO_TYPE.keys()), list(range(1, 61)))
        all_numbers = [
            n for numbers in TYPE_NUMBERS.values() for n in numbers
        ]
        self.assertEqual(len(all_numbers), 60)
        self.assertEqual(len(set(all_numbers)), 60)

    def test_type_counts(self):
        for type_name, count in EXPECTED_TYPE_COUNTS.items():
            with self.subTest(type_name=type_name):
                self.assertEqual(len(TYPE_NUMBERS[type_name]), count)

    def test_star_type_of_number_all(self):
        for number in range(1, 61):
            self.assertEqual(
                star_type_of_number(number), NUMBER_TO_TYPE[number]
            )

    def test_star_type_out_of_range(self):
        for bad in (0, 61):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    star_type_of_number(bad)

    def test_groups(self):
        self.assertEqual(group_of_type("満月"), "月グループ")
        self.assertEqual(group_of_type("空"), "地球グループ")
        self.assertEqual(group_of_type("深夜"), "太陽グループ")
        # 12 タイプすべてにグループが定義されている
        self.assertEqual(len(TYPE_GROUPS), 12)
        with self.assertRaises(ValueError):
            group_of_type("地星")


class TestUnresolvedItems(unittest.TestCase):
    def test_unresolved_items_present(self):
        items = {e.item: e for e in unresolved_items()}
        self.assertIn("天星リズム (12 運気) の計算規則", items)
        self.assertEqual(
            items["天星リズム (12 運気) の計算規則"].status, "未確定"
        )
        self.assertIn("地星・人星という分類", items)
        self.assertEqual(items["地星・人星という分類"].status, "対象外")
        self.assertIn("解釈文 (性格説明・運勢解説など)", items)

    def test_rhythm_names_are_reference_only(self):
        # 天星リズムの名称と区分は参考記録として保持するのみで、
        # 盤の計算には接続されていない
        self.assertEqual(len(RHYTHM_NAMES), 12)
        chart = build_tensei_chart(date(1992, 6, 21), fate_number=44)
        self.assertFalse(hasattr(chart, "rhythm"))


if __name__ == "__main__":
    unittest.main()
