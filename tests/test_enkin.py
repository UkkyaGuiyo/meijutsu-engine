"""演禽命理 (Phase 36) のテスト。

検証範囲 (E.L.I.S. 調査 #13 の確定仕様):
- 二十八宿・禽星の対応表と三十六禽 (確定データ)
- 三元旬頭表の 18 組
- 合宿 14 組の相互対応
- 身宮の原典例 (辛卯年・八月八日 -> 辛卯宮)
- 寿宮の規則 (「前」「後」の解釈注記付き)
- 流星 (胎星 = 斗 の 1〜10 歳)
- 数え順の列挙 (除外なし・除外あり・閏月あり)
- 未確定項目が理由付きで返ること
- 設定: 三元九運表の流用プロファイルが未実装として拒否されること
"""
from __future__ import annotations

import unittest

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.enkin import (
    STATUS_UNIMPLEMENTED,
    STATUS_UNKNOWN,
    STATUS_UNRESOLVED,
    compute_body_palace,
    compute_enkin_chart,
    compute_longevity_palace,
    decade_of_pillar,
    enumerate_counting,
    flowing_star_at_age,
    palace_stem,
)
from meijutsu_engine.enkin.constants import (
    BODY_PALACE_WEIGHTS,
    DECADES,
    GASSHUKU_PAIRS,
    GASSHUKU_PARTNER,
    LODGE_FULL_NAMES,
    LODGE_NAMES,
    LODGES,
    REFERENCE_EXAMPLE,
    THIRTY_SIX_ANIMALS,
    UNRESOLVED_ITEMS,
    XUNTOU_START,
    YUANS,
)


class TestLodges(unittest.TestCase):
    def test_table(self):
        # 調査 #13 で提示された二十八宿・禽星の対応 (全件・順序固定)
        self.assertEqual(
            LODGE_FULL_NAMES,
            (
                "角木蛟", "亢金龍", "氐土貉", "房日兔", "心月狐", "尾火虎",
                "箕水豹", "斗木獬", "牛金牛", "女土蝠", "虚日鼠", "危月燕",
                "室火猪", "壁水貐", "奎木狼", "娄金狗", "胃土雉", "昴日鶏",
                "畢月烏", "觜火猴", "参水猿", "井木犴", "鬼金羊", "柳土獐",
                "星日馬", "張月鹿", "翼火蛇", "軫水蚓",
            ),
        )
        self.assertEqual(len(LODGES), 28)
        self.assertEqual(len(set(LODGE_NAMES)), 28)

    def test_sun_moon_attributes(self):
        # 房は「日」、心は「月」の別を持つ (例: 房日兔・心月狐)
        attrs = {name: attr for name, attr, _ in LODGES}
        self.assertEqual(attrs["房"], "日")
        self.assertEqual(attrs["心"], "月")
        self.assertEqual(attrs["角"], "木")

    def test_thirty_six_animals(self):
        # 三十六禽: 12 地支 × 3 禽 (二十八宿禽とは別データセット)
        self.assertEqual(len(THIRTY_SIX_ANIMALS), 12)
        for animals in THIRTY_SIX_ANIMALS.values():
            self.assertEqual(len(animals), 3)
        self.assertEqual(THIRTY_SIX_ANIMALS["子"], ("鼠", "蝠", "燕"))
        self.assertEqual(THIRTY_SIX_ANIMALS["辰"], ("龍", "蛟", "鯨"))
        self.assertEqual(THIRTY_SIX_ANIMALS["亥"], ("猪", "貐", "熊"))


class TestXuntou(unittest.TestCase):
    def test_all_18(self):
        # 三元旬頭表 (旬 × 元 -> 起点宿) の 18 組すべて
        expected = {
            "甲子": {"上元": "箕", "中元": "鬼", "下元": "角"},
            "甲戌": {"上元": "昴", "中元": "心", "下元": "危"},
            "甲申": {"上元": "軫", "中元": "娄", "下元": "井"},
            "甲午": {"上元": "虚", "中元": "張", "下元": "房"},
            "甲辰": {"上元": "参", "中元": "斗", "下元": "奎"},
            "甲寅": {"上元": "氐", "中元": "畢", "下元": "星"},
        }
        self.assertEqual(XUNTOU_START, expected)
        count = sum(len(XUNTOU_START[d]) for d in DECADES)
        self.assertEqual(count, 18)
        for decade in DECADES:
            for yuan in YUANS:
                self.assertIn(XUNTOU_START[decade][yuan], LODGE_NAMES)

    def test_decade_of_pillar(self):
        # 辛卯は甲申旬 (干支 index 48 -> 旬頭は 40 番 = 甲申)
        self.assertEqual(decade_of_pillar("辛", "卯"), "甲申")
        self.assertEqual(decade_of_pillar("甲", "子"), "甲子")
        self.assertEqual(decade_of_pillar("癸", "亥"), "甲寅")


class TestGasshuku(unittest.TestCase):
    def test_mutual_and_complete(self):
        # 合宿 14 組: 相互対応であり、全 28 宿がちょうど 1 回ずつ現れる
        self.assertEqual(len(GASSHUKU_PAIRS), 14)
        seen: list[str] = []
        for a, b in GASSHUKU_PAIRS:
            self.assertEqual(GASSHUKU_PARTNER[a], b)
            self.assertEqual(GASSHUKU_PARTNER[b], a)
            seen += [a, b]
        self.assertEqual(sorted(seen), sorted(LODGE_NAMES))


class TestBodyPalace(unittest.TestCase):
    def test_golden_example(self):
        # 原典例: 辛卯年・八月八日 -> 身宮は辛卯宮
        body = compute_body_palace("辛", 8, 8)
        self.assertEqual(body.total, 24)
        self.assertEqual(body.branch, "卯")
        self.assertEqual(body.stem, "辛")
        self.assertEqual(body.name, "辛卯")
        # 数えの過程: 子3・亥2・戌2・酉3・申2・未2・午3・巳2・辰2・卯3
        self.assertEqual(
            [(s.branch, s.weight, s.cumulative) for s in body.steps],
            [
                ("子", 3, 3), ("亥", 2, 5), ("戌", 2, 7), ("酉", 3, 10),
                ("申", 2, 12), ("未", 2, 14), ("午", 3, 17), ("巳", 2, 19),
                ("辰", 2, 21), ("卯", 3, 24),
            ],
        )

    def test_weights(self):
        for branch in ("子", "午", "卯", "酉"):
            self.assertEqual(BODY_PALACE_WEIGHTS[branch], 3)
        for branch in ("丑", "寅", "辰", "巳", "未", "申", "戌", "亥"):
            self.assertEqual(BODY_PALACE_WEIGHTS[branch], 2)

    def test_smallest_total(self):
        # 1 月 1 日: 合計 3 -> 子 (重み 3) でちょうど届く
        body = compute_body_palace("甲", 1, 1)
        self.assertEqual(body.total, 3)
        self.assertEqual(body.branch, "子")
        # 甲年の五虎遁: 寅=丙、逆向きに数えて子=丙
        self.assertEqual(body.name, "丙子")

    def test_palace_stem(self):
        # 五虎遁: 辛年の正月 (寅) は庚寅、卯は辛
        self.assertEqual(palace_stem("辛", "寅"), "庚")
        self.assertEqual(palace_stem("辛", "卯"), "辛")
        # 甲年の正月は丙寅
        self.assertEqual(palace_stem("甲", "寅"), "丙")

    def test_validation(self):
        with self.assertRaises(ValueError):
            compute_body_palace("辛", 13, 8)
        with self.assertRaises(ValueError):
            compute_body_palace("辛", 8, 31)
        with self.assertRaises(ValueError):
            compute_body_palace("X", 8, 8)


class TestLongevityPalace(unittest.TestCase):
    def test_rules(self):
        # 年支 子の冲は午。「前」= +1 で未、「後」= -1 で巳
        # 陽年 (甲) ・男性 -> 冲の前 = 未
        palace = compute_longevity_palace("甲", "子", "male")
        self.assertEqual(palace.opposing_branch, "午")
        self.assertEqual(palace.direction, "前")
        self.assertEqual(palace.branch, "未")
        # 陽年・女性 -> 冲の後 = 巳
        palace = compute_longevity_palace("甲", "子", "female")
        self.assertEqual(palace.direction, "後")
        self.assertEqual(palace.branch, "巳")
        # 陰年 (乙) ・男性 -> 冲の後 = 巳
        palace = compute_longevity_palace("乙", "子", "male")
        self.assertEqual(palace.direction, "後")
        self.assertEqual(palace.branch, "巳")
        # 陰年・女性 -> 冲の前 = 未
        palace = compute_longevity_palace("乙", "子", "female")
        self.assertEqual(palace.direction, "前")
        self.assertEqual(palace.branch, "未")

    def test_interpretation_note(self):
        # 「前」「後」の解釈は原典照合待ちであることが結果に明示される
        palace = compute_longevity_palace("甲", "子", "male")
        self.assertIn("原典照合待ち", palace.interpretation_note)
        # 天干は五虎遁 (甲年: 寅=丙・卯=丁・辰=戊・巳=己・午=庚・未=辛)
        self.assertEqual(palace.name, "辛未")

    def test_gender_required(self):
        with self.assertRaises(ValueError):
            compute_longevity_palace("甲", "子", None)  # type: ignore[arg-type]


class TestFlowingStar(unittest.TestCase):
    def test_golden_sequence(self):
        # 胎星 = 斗: 1 歳 = 斗、2 歳 = 牛、…、10 歳 = 胃
        expected = ["斗", "牛", "女", "虚", "危", "室", "壁", "奎", "娄", "胃"]
        for age, lodge in enumerate(expected, start=1):
            result = flowing_star_at_age("斗", age)
            self.assertEqual(result.lodge, lodge)
            self.assertEqual(result.age, age)
        self.assertEqual(flowing_star_at_age("斗", 1).full_name, "斗木獬")
        self.assertEqual(flowing_star_at_age("斗", 10).full_name, "胃土雉")

    def test_wraps_28(self):
        # 29 歳は 1 歳 (胎星) に戻る
        self.assertEqual(flowing_star_at_age("斗", 29).lodge, "斗")

    def test_validation(self):
        with self.assertRaises(ValueError):
            flowing_star_at_age("斗", 0)
        with self.assertRaises(ValueError):
            flowing_star_at_age("X", 1)


class TestCounting(unittest.TestCase):
    def test_spec_example_no_exclusion(self):
        # 下元・甲申旬の起点は井。8 日: 井・鬼・柳・星・張・翼・軫・角
        result = enumerate_counting("下元", "甲申", 8)
        self.assertEqual(result.start_lodge, "井")
        self.assertEqual(
            result.sequence,
            ("井", "鬼", "柳", "星", "張", "翼", "軫", "角"),
        )
        self.assertEqual(result.sequence_full[0], "井木犴")
        self.assertEqual(result.sequence_full[-1], "角木蛟")
        self.assertFalse(result.exclusion_applied)
        self.assertEqual(result.excluded_lodges, ())

    def test_exclusion_male(self):
        # 閏月が無い年の男性は牛を数えない: 斗から 3 日 -> 斗・女・虚
        result = enumerate_counting("中元", "甲辰", 3, gender="male")
        self.assertEqual(result.start_lodge, "斗")
        self.assertTrue(result.exclusion_applied)
        self.assertEqual(result.excluded_lodges, ("牛",))
        self.assertEqual(result.sequence, ("斗", "女", "虚"))

    def test_exclusion_female(self):
        # 閏月が無い年の女性は女を数えない: 斗から 3 日 -> 斗・牛・虚
        result = enumerate_counting("中元", "甲辰", 3, gender="female")
        self.assertTrue(result.exclusion_applied)
        self.assertEqual(result.excluded_lodges, ("女",))
        self.assertEqual(result.sequence, ("斗", "牛", "虚"))

    def test_leap_month_disables_exclusion(self):
        # 閏月がある年は男女とも除外しない: 斗から 3 日 -> 斗・牛・女
        result = enumerate_counting(
            "中元", "甲辰", 3, gender="male", has_leap_month=True
        )
        self.assertFalse(result.exclusion_applied)
        self.assertEqual(result.sequence, ("斗", "牛", "女"))

    def test_gender_unknown_no_exclusion(self):
        # 性別が未指定なら除外は適用できず、その旨が notes に明示される
        result = enumerate_counting("中元", "甲辰", 3)
        self.assertFalse(result.exclusion_applied)
        self.assertTrue(any("性別が未指定" in n for n in result.notes))

    def test_validation(self):
        with self.assertRaises(ValueError):
            enumerate_counting("四元", "甲申", 8)
        with self.assertRaises(ValueError):
            enumerate_counting("下元", "甲申", 0)


class TestChart(unittest.TestCase):
    def test_minimal_chart(self):
        # 時刻・性別・三元なし: 身宮は確定し、他は理由付きで保持される
        chart = compute_enkin_chart("辛", "卯", 8, 8)
        self.assertEqual(chart.year_pillar, "辛卯")
        self.assertEqual(chart.decade, "甲申")
        self.assertEqual(chart.body_palace.name, "辛卯")
        self.assertIsNone(chart.longevity_palace)
        self.assertIsNone(chart.counting)
        self.assertIsNone(chart.flowing_star)
        by_item = {e.item: e for e in chart.unresolved}
        self.assertEqual(by_item["三元と数え順の列挙"].status, STATUS_UNKNOWN)
        self.assertEqual(
            by_item["主星・胎星の最終決定"].status, STATUS_UNRESOLVED
        )
        # 時刻不明の命宮は入力不足による「不明」(子時で代用しない)
        self.assertEqual(by_item["命宮"].status, STATUS_UNKNOWN)
        self.assertIn("子時で代用しない", by_item["命宮"].reason)
        self.assertEqual(by_item["命星・身星・寿星"].status, STATUS_UNRESOLVED)
        self.assertEqual(by_item["時星"].status, STATUS_UNKNOWN)
        self.assertEqual(by_item["年星・日星"].status, STATUS_UNIMPLEMENTED)
        self.assertEqual(by_item["寿宮"].status, STATUS_UNKNOWN)
        self.assertEqual(by_item["流星"].status, STATUS_UNRESOLVED)

    def test_full_chart(self):
        chart = compute_enkin_chart(
            "辛", "卯", 8, 8,
            gender="female", hour_branch="子", yuan="下元",
        )
        self.assertIsNotNone(chart.longevity_palace)
        self.assertIsNotNone(chart.counting)
        assert chart.counting is not None
        self.assertEqual(chart.counting.start_lodge, "井")
        self.assertEqual(chart.counting.decade, "甲申")
        # 女性・閏月なし -> 女を除外する
        self.assertEqual(chart.counting.excluded_lodges, ("女",))
        by_item = {e.item: e for e in chart.unresolved}
        self.assertNotIn("三元と数え順の列挙", by_item)
        self.assertNotIn("寿宮", by_item)
        # 時刻があっても命宮は配置規則が未確定のため「未確定」
        self.assertEqual(by_item["命宮"].status, STATUS_UNRESOLVED)

    def test_flowing_star_in_chart(self):
        chart = compute_enkin_chart("辛", "卯", 8, 8, tai_star="斗", age=5)
        self.assertIsNotNone(chart.flowing_star)
        assert chart.flowing_star is not None
        self.assertEqual(chart.flowing_star.lodge, "危")
        by_item = {e.item: e for e in chart.unresolved}
        self.assertNotIn("流星", by_item)

    def test_flowing_star_needs_age(self):
        chart = compute_enkin_chart("辛", "卯", 8, 8, tai_star="斗")
        self.assertIsNone(chart.flowing_star)
        by_item = {e.item: e for e in chart.unresolved}
        self.assertEqual(by_item["流星"].status, STATUS_UNKNOWN)

    def test_reference_example_is_not_computed(self):
        # 原典例の主星・胎星・命宮は参照データとして記録されるだけで、
        # 盤の計算結果としては返らない
        self.assertEqual(REFERENCE_EXAMPLE["主星"], "箕水豹")
        self.assertEqual(REFERENCE_EXAMPLE["胎星"], "斗木獬")
        self.assertIn("再現した値ではない", REFERENCE_EXAMPLE["note"])
        chart = compute_enkin_chart(
            "辛", "卯", 8, 8, gender="male", hour_branch="子", yuan="下元"
        )
        self.assertFalse(hasattr(chart, "main_star"))
        self.assertFalse(hasattr(chart, "tai_star_result"))


class TestUnresolvedItems(unittest.TestCase):
    def test_items(self):
        items = {entry["item"] for entry in UNRESOLVED_ITEMS}
        self.assertIn("三元の暦年割当て", items)
        self.assertIn("主星・胎星の最終決定", items)
        self.assertIn("命宮の配置", items)
        self.assertIn("年星・日星", items)
        for entry in UNRESOLVED_ITEMS:
            self.assertTrue(entry["reason"])


class TestConfig(unittest.TestCase):
    def test_default(self):
        self.assertEqual(MeijutsuConfig().enkin_yuan_assignment, "explicit")

    def test_san_yuan_jiu_yun_rejected(self):
        # 一般の三元九運表の流用は未実装として明示的に拒否される
        with self.assertRaises(ValueError):
            MeijutsuConfig(enkin_yuan_assignment="san_yuan_jiu_yun")

    def test_unknown_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(enkin_yuan_assignment="unknown_value")


if __name__ == "__main__":
    unittest.main()
