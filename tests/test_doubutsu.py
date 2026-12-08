"""動物占い (Phase 38) のテスト。

検証範囲:
- ゴールデンケース (公開資料の計算例): 1976-09-13 はコード 5・
  戊辰・冠帯・黒ひょう、1980-06-27 はコード 8・辛未・衰・たぬき
- 日支だけの変換ではないこと (甲子日は沐浴でチータ)
- 全 60 干支の照合: コードと干支の一致、十二運から動物への対応、
  日干からカラーへの対応、動物ごとの色数 (4 色・6 色)
- 4 グループ・3 グループ・10 自然要素グループの対応
- 未確定項目 (5 アニマル・相性・運勢) が理由付きで返ること、
  修飾語付き名称と解釈文が対象外として明示されること

出典: notes/elis_research_15_doubutsu.md (E.L.I.S. 調査 #15)
"""
from __future__ import annotations

import unittest
from datetime import date, timedelta

from meijutsu_engine.constants import STEMS, pillar_name
from meijutsu_engine.doubutsu.chart import (
    animal_colors,
    build_doubutsu_chart,
    twelve_stage_of,
    unresolved_items,
)
from meijutsu_engine.doubutsu.constants import (
    ANIMAL_NAMES,
    FOUR_COLOR_ANIMALS,
    GROUP3_OF_GROUP4,
    GROUP4_OF_ANIMAL,
    NATURAL_ELEMENT_BY_DIGIT,
    SIX_COLOR_ANIMALS,
    STAGE_TO_ANIMAL,
    STEM_TO_COLOR,
    animal_of_stage,
    color_of_stem,
    group3_of_animal,
    group4_of_animal,
    natural_element_of_code,
)

# 1949-10-01 は日柱 = 甲子 (GC-002)。ここを起点に全 60 干支を走査する
KOSHI_DATE = date(1949, 10, 1)


def date_of_cycle_index(idx: int) -> date:
    return KOSHI_DATE + timedelta(days=idx)


class TestGoldenCases(unittest.TestCase):
    def test_1976_09_13(self):
        # 個性心理學研究所の公式換算表の例 (基準コード 52 + 13 日 -> 5)
        chart = build_doubutsu_chart(date(1976, 9, 13))
        self.assertEqual(chart.code, 5)
        self.assertEqual(chart.day_cycle_index, 4)
        self.assertEqual(chart.day_pillar, "戊辰")
        self.assertEqual(chart.day_stem, "戊")
        self.assertEqual(chart.day_branch, "辰")
        self.assertEqual(chart.twelve_stage, "冠帯")
        self.assertEqual(chart.animal, "黒ひょう")
        self.assertEqual(chart.color, "ブラウン")
        self.assertEqual(chart.group4, "満月")
        self.assertEqual(chart.group3, "MOON")
        self.assertEqual(chart.natural_element_group, "山岳")

    def test_1980_06_27(self):
        # 国際文化フォーラム教材の例 (基準コード 41 + 27 日 -> 8、たぬき)
        chart = build_doubutsu_chart(date(1980, 6, 27))
        self.assertEqual(chart.code, 8)
        self.assertEqual(chart.day_cycle_index, 7)
        self.assertEqual(chart.day_pillar, "辛未")
        self.assertEqual(chart.day_stem, "辛")
        self.assertEqual(chart.day_branch, "未")
        self.assertEqual(chart.twelve_stage, "衰")
        self.assertEqual(chart.animal, "たぬき")
        self.assertEqual(chart.color, "シルバー")
        self.assertEqual(chart.group4, "新月")
        self.assertEqual(chart.group3, "MOON")
        self.assertEqual(chart.natural_element_group, "宝石")


class TestBasicAnimal(unittest.TestCase):
    def test_koshi_is_cheetah_not_rat(self):
        # 甲子日: 日支は子だが動物は鼠ではなく、十二運 (沐浴) のチータ
        chart = build_doubutsu_chart(KOSHI_DATE)
        self.assertEqual(chart.day_pillar, "甲子")
        self.assertEqual(chart.code, 1)
        self.assertEqual(chart.twelve_stage, "沐浴")
        self.assertEqual(chart.animal, "チータ")
        self.assertEqual(chart.color, "イエロー")
        self.assertEqual(chart.group4, "太陽")
        self.assertEqual(chart.group3, "SUN")
        self.assertEqual(chart.natural_element_group, "天樹")

    def test_stage_table(self):
        expected = {
            "長生": "猿", "沐浴": "チータ", "冠帯": "黒ひょう",
            "建禄": "ライオン", "帝旺": "虎", "衰": "たぬき",
            "病": "子守熊", "死": "ゾウ", "墓": "ひつじ",
            "絶": "ペガサス", "胎": "狼", "養": "こじか",
        }
        self.assertEqual(STAGE_TO_ANIMAL, expected)
        self.assertEqual(set(ANIMAL_NAMES), set(expected.values()))

    def test_kenroku_alias(self):
        # 本エンジンの十二運名「臨官」は動物占い側の「建禄」と同じ運
        self.assertEqual(twelve_stage_of("甲", "寅"), "建禄")
        self.assertEqual(animal_of_stage("臨官"), "ライオン")
        self.assertEqual(animal_of_stage("建禄"), "ライオン")

    def test_unknown_stage(self):
        with self.assertRaises(ValueError):
            animal_of_stage("不明")


class TestAllSixty(unittest.TestCase):
    def test_code_matches_pillar_for_all_60(self):
        for idx in range(60):
            chart = build_doubutsu_chart(date_of_cycle_index(idx))
            self.assertEqual(chart.day_cycle_index, idx)
            self.assertEqual(chart.code, idx + 1)
            self.assertEqual(chart.day_pillar, pillar_name(idx))

    def test_animal_and_color_for_all_60(self):
        for idx in range(60):
            chart = build_doubutsu_chart(date_of_cycle_index(idx))
            self.assertEqual(
                chart.twelve_stage,
                twelve_stage_of(chart.day_stem, chart.day_branch),
            )
            self.assertEqual(chart.animal, STAGE_TO_ANIMAL[chart.twelve_stage])
            self.assertEqual(chart.color, STEM_TO_COLOR[chart.day_stem])
            self.assertEqual(chart.group4, GROUP4_OF_ANIMAL[chart.animal])
            self.assertEqual(
                chart.group3, GROUP3_OF_GROUP4[chart.group4]
            )
            self.assertEqual(
                chart.natural_element_group,
                NATURAL_ELEMENT_BY_DIGIT[chart.code % 10],
            )

    def test_color_counts_per_animal(self):
        colors = animal_colors()
        self.assertEqual(set(colors), set(ANIMAL_NAMES))
        for animal in FOUR_COLOR_ANIMALS:
            self.assertEqual(len(colors[animal]), 4, animal)
        for animal in SIX_COLOR_ANIMALS:
            self.assertEqual(len(colors[animal]), 6, animal)
        # 4 色の動物の色は陽干・陰干の組 (甲乙庚辛)、6 色は残りの干
        for animal in FOUR_COLOR_ANIMALS:
            self.assertEqual(set(colors[animal]),
                             {STEM_TO_COLOR[s] for s in "甲乙庚辛"})
        for animal in SIX_COLOR_ANIMALS:
            self.assertEqual(set(colors[animal]),
                             {STEM_TO_COLOR[s] for s in "丙丁戊己壬癸"})

    def test_pillar_counts_per_animal(self):
        counts = {animal: 0 for animal in ANIMAL_NAMES}
        for idx in range(60):
            chart = build_doubutsu_chart(date_of_cycle_index(idx))
            counts[chart.animal] += 1
        for animal in FOUR_COLOR_ANIMALS:
            self.assertEqual(counts[animal], 4, animal)
        for animal in SIX_COLOR_ANIMALS:
            self.assertEqual(counts[animal], 6, animal)
        self.assertEqual(sum(counts.values()), 60)


class TestColorAndGroups(unittest.TestCase):
    def test_color_table(self):
        expected = {
            "甲": "イエロー", "乙": "グリーン", "丙": "レッド",
            "丁": "オレンジ", "戊": "ブラウン", "己": "ブラック",
            "庚": "ゴールド", "辛": "シルバー", "壬": "ブルー",
            "癸": "パープル",
        }
        self.assertEqual(STEM_TO_COLOR, expected)
        for stem in STEMS:
            self.assertEqual(color_of_stem(stem), expected[stem])
        with self.assertRaises(ValueError):
            color_of_stem("不明")

    def test_group4_table(self):
        expected = {
            "太陽": {"ライオン", "ゾウ", "ペガサス", "チータ"},
            "地球": {"虎", "狼", "猿", "子守熊"},
            "満月": {"黒ひょう", "ひつじ"},
            "新月": {"こじか", "たぬき"},
        }
        for group, members in expected.items():
            for animal in members:
                self.assertEqual(group4_of_animal(animal), group)
        self.assertEqual(set(GROUP4_OF_ANIMAL), set(ANIMAL_NAMES))

    def test_group3_table(self):
        self.assertEqual(group3_of_animal("チータ"), "SUN")
        self.assertEqual(group3_of_animal("虎"), "EARTH")
        self.assertEqual(group3_of_animal("黒ひょう"), "MOON")
        self.assertEqual(group3_of_animal("たぬき"), "MOON")

    def test_natural_element_table(self):
        expected = ["天樹", "草花", "太陽", "灯火", "山岳",
                    "天地", "鉱脈", "宝石", "海洋", "雨露"]
        for code in range(1, 61):
            self.assertEqual(
                natural_element_of_code(code), expected[(code - 1) % 10]
            )
        with self.assertRaises(ValueError):
            natural_element_of_code(0)
        with self.assertRaises(ValueError):
            natural_element_of_code(61)


class TestInputRules(unittest.TestCase):
    def test_no_time_or_gender_needed(self):
        # 同じ日付は常に同じ結果 (時刻・性別の入力欄自体がない)
        a = build_doubutsu_chart(date(1976, 9, 13))
        b = build_doubutsu_chart(date(1976, 9, 13))
        self.assertEqual(a, b)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            build_doubutsu_chart("1976-09-13")  # type: ignore[arg-type]


class TestUnresolved(unittest.TestCase):
    def test_unresolved_items(self):
        items = {e.item: e for e in unresolved_items()}
        for name in (
            "5アニマル (本質・表面・希望・意思決定・隠れ)",
            "相性の詳細計算",
            "運勢 (年運・月運・日運) の計算式",
        ):
            self.assertIn(name, items)
            self.assertEqual(items[name].status, "未確定")
            self.assertTrue(items[name].reason)

    def test_out_of_scope_items(self):
        items = {e.item: e for e in unresolved_items()}
        decorated = items["60分類の修飾語付きキャラクター名称"]
        self.assertEqual(decorated.status, "対象外")
        self.assertIn("編集著作物", decorated.reason)
        interpretation = items["解釈文 (性格説明・運勢解説など)"]
        self.assertEqual(interpretation.status, "対象外")

    def test_inferred_rule_basis_is_explicit(self):
        chart = build_doubutsu_chart(date(1976, 9, 13))
        self.assertIn("推定規則", chart.color_rule_basis)
        self.assertIn("推定規則", chart.natural_element_rule_basis)


if __name__ == "__main__":
    unittest.main()
