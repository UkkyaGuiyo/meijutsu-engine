"""星平会海 (Phase 29・統合レイヤー) のテスト。

ゴールデンは E.L.I.S. 調査 #10 が提示した古典の具体例:
安命法は五月・寅時 -> 酉宮 (『星平会海』巻五「論起安命法」)。
暗蔵は巻六の 30 日分割 (確認済み 5 支のみ)。
"""
from __future__ import annotations

import unittest

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.seihei import (
    SeiheiChartInput,
    build_seihei_report,
    compute_seihei_chart,
    select_anzou_stem,
    tenpan_heaven_branch,
    tsukan_target,
    xingping_life_palace,
)
from meijutsu_engine.seihei.constants import (
    BOOK_ROUNDED_RATES,
    TENKAN_HENYO_KINDS,
    TENKAN_HENYO_MAPPING_STATUS,
    TSUKAN_MAP,
)
from meijutsu_engine.shichisei import (
    ShichiseiChartInput,
    compute_shichisei_chart,
)
from meijutsu_engine.western.ephemeris import SwissEphemerisAdapter

BRANCHES = "子丑寅卯辰巳午未申酉戌亥"


def known_input(**kwargs) -> SeiheiChartInput:
    params = dict(year=1990, month=3, day=24, hour=10, minute=30)
    params.update(kwargs)
    return SeiheiChartInput(**params)


class TestAnmeiGolden(unittest.TestCase):
    """安命法 (巻五): 五月・寅時 -> 酉宮。"""

    def test_formula_golden(self):
        # 寅時 = 時支 index 2
        self.assertEqual(xingping_life_palace(5, 2), "酉")

    def test_formula_other_cases(self):
        # 正月・子時: month_position=0、offset=(3-0)=3 -> 卯
        self.assertEqual(xingping_life_palace(1, 0), "卯")
        # 正月・卯時: offset=0 -> 子
        self.assertEqual(xingping_life_palace(1, 3), "子")
        # 十二月・亥時: month_position=(0-11)%12=1 (丑)、
        # offset=(3-11)%12=4 -> (1+4)=5 (巳)
        self.assertEqual(xingping_life_palace(12, 11), "巳")

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            xingping_life_palace(0, 2)
        with self.assertRaises(ValueError):
            xingping_life_palace(13, 2)
        with self.assertRaises(ValueError):
            xingping_life_palace(5, 12)

    def test_full_chart_golden(self):
        # 寅時 (3〜5 時) に 4 時を指定し、旧暦月番号は独立入力で 5 を与える
        chart = compute_seihei_chart(known_input(hour=4, minute=0, lunar_month=5))
        self.assertEqual(chart.life_palace, "酉")
        self.assertEqual(chart.life_palace_status, "確定")
        # 酉宮の宮主は金 (宮主・度主は独立評価。度主は命度未確定のため未確定)
        self.assertEqual(chart.life_palace_palace_ruler, "金")
        self.assertEqual(chart.life_palace_mansion_ruler_status, "未確定")

    def test_lunar_month_not_identified_with_bazi_month(self):
        # 旧暦月番号を与えなければ、四柱の月支で代用せず判定不能にする
        chart = compute_seihei_chart(known_input())
        self.assertIsNone(chart.life_palace)
        self.assertEqual(chart.life_palace_status, "判定不能")


class TestShiyoAssignment(unittest.TestCase):
    """四余の名称対応: 星平会海プロファイルでは計都=昇交点・羅睺=降交点。"""

    @classmethod
    def setUpClass(cls):
        cls.chart = compute_seihei_chart(known_input(lunar_month=3))
        cls.by_name = {b.name: b for b in cls.chart.star_chart.bodies}

    def test_profile_settings(self):
        self.assertEqual(self.chart.rahu_node, "descending")
        self.assertEqual(self.chart.ziqi_model, "datong_hongwu_1384")
        self.assertEqual(self.chart.profile, "xingping_huihai")

    def test_ketu_is_ascending_node(self):
        adapter = SwissEphemerisAdapter(None)
        jd = self.chart.star_chart.jd_ut
        ascending = adapter.node_position(jd, self.chart.node_method).longitude
        self.assertAlmostEqual(
            self.by_name["計都"].longitude_deg, ascending % 360.0, places=6
        )
        self.assertAlmostEqual(
            self.by_name["羅睺"].longitude_deg,
            (ascending + 180.0) % 360.0,
            places=6,
        )

    def test_reversed_against_ascending_assignment(self):
        # shichisei_rahu_node="ascending" (羅睺=昇交点) の割り当てとは
        # 羅睺・計都が入れ替わる (逆の対応であることの確認)。
        other = compute_shichisei_chart(
            ShichiseiChartInput(
                year=1990, month=3, day=24, hour=10, minute=30,
                config=MeijutsuConfig(shichisei_rahu_node="ascending"),
            )
        )
        other_by = {b.name: b for b in other.bodies}
        self.assertAlmostEqual(
            self.by_name["計都"].longitude_deg,
            other_by["羅睺"].longitude_deg,
            places=6,
        )
        self.assertAlmostEqual(
            self.by_name["羅睺"].longitude_deg,
            other_by["計都"].longitude_deg,
            places=6,
        )


class TestTenpanTsuuka(unittest.TestCase):
    """天盤通加: 提示された 12 組の回転写像そのものを検証する。"""

    EXPECTED = {
        "酉": "子", "戌": "丑", "亥": "寅", "子": "卯",
        "丑": "辰", "寅": "巳", "卯": "午", "辰": "未",
        "巳": "申", "午": "酉", "未": "戌", "申": "亥",
    }

    def test_all_twelve_pairs(self):
        for earth, heaven in self.EXPECTED.items():
            with self.subTest(earth=earth):
                self.assertEqual(tenpan_heaven_branch(earth), heaven)

    def test_rotation_is_plus_three(self):
        # 12 組すべてが、地盤支 index に対して +3 (mod 12) の回転である
        # ことを確認する (提示された「+4」ではなく、写像表から導かれる値)。
        for earth, heaven in self.EXPECTED.items():
            self.assertEqual(
                (BRANCHES.index(earth) + 3) % 12, BRANCHES.index(heaven)
            )

    def test_chart_extraction(self):
        chart = compute_seihei_chart(known_input(lunar_month=3))
        tenpan = chart.tenpan
        self.assertEqual(tenpan.status, "確定")
        self.assertEqual(len(tenpan.placements), len(chart.star_chart.bodies))
        for p in tenpan.placements:
            self.assertEqual(p.heaven_palace, tenpan_heaven_branch(p.earth_palace))
        for o in tenpan.overlaps:
            self.assertTrue(o.earth_bodies)
            self.assertTrue(o.heaven_bodies)


class TestTsukan(unittest.TestCase):
    EXPECTED = {
        "子": "卯", "丑": "寅", "寅": "丑", "卯": "子",
        "辰": "亥", "巳": "戌", "午": "酉", "未": "申",
        "申": "未", "酉": "午", "戌": "巳", "亥": "辰",
    }

    def test_all_twelve_pairs(self):
        self.assertEqual(TSUKAN_MAP, self.EXPECTED)
        for branch, target in self.EXPECTED.items():
            with self.subTest(branch=branch):
                self.assertEqual(tsukan_target(branch), target)

    def test_chart_extraction(self):
        chart = compute_seihei_chart(known_input(hour=4, minute=0, lunar_month=5))
        self.assertEqual(chart.life_palace, "酉")
        tsukan = chart.tsukan
        self.assertEqual(tsukan.status, "確定")
        self.assertEqual(tsukan.source_palace, "酉")
        self.assertEqual(tsukan.target_branch, "午")
        expected_bodies = tuple(
            b.name for b in chart.star_chart.bodies if b.palace == "午"
        )
        self.assertEqual(tsukan.bodies_at_target, expected_bodies)


class TestAnzou(unittest.TestCase):
    """暗蔵 (30 日分割): 確認済み 5 支のみ実装し、残りは未転記。"""

    def test_confirmed_branches(self):
        cases = [
            ("子", 5, "壬"), ("子", 10, "壬"), ("子", 11, "癸"), ("子", 30, "癸"),
            ("寅", 3, "戊"), ("寅", 7, "戊"), ("寅", 8, "丙"),
            ("寅", 10, "丙"),  # 仕様の例: 寅で節気から 10 日目なら丙
            ("寅", 14, "丙"), ("寅", 15, "甲"), ("寅", 30, "甲"),
            ("卯", 10, "甲"), ("卯", 11, "乙"),
            ("辰", 9, "乙"), ("辰", 10, "癸"), ("辰", 12, "癸"), ("辰", 13, "戊"),
            ("酉", 10, "庚"), ("酉", 11, "辛"), ("酉", 25, "辛"),
        ]
        for branch, day, stem in cases:
            with self.subTest(branch=branch, day=day):
                sel = select_anzou_stem(branch, day)
                self.assertEqual(sel.status, "確定")
                self.assertEqual(sel.stem, stem)

    def test_untranscribed_branches(self):
        for branch in ("丑", "巳", "午", "未", "申", "戌", "亥"):
            with self.subTest(branch=branch):
                sel = select_anzou_stem(branch, 10)
                self.assertEqual(sel.status, "未転記")
                self.assertIsNone(sel.stem)

    def test_out_of_range(self):
        sel = select_anzou_stem("寅", 31)
        self.assertEqual(sel.status, "範囲外")
        self.assertIsNone(sel.stem)

    def test_invalid_day(self):
        with self.assertRaises(ValueError):
            select_anzou_stem("寅", 0)

    def test_full_chart_transcribed(self):
        # 2024-02-15: 立春 (2/4) 後の寅月。節入りを第 1 日として 12 日目
        chart = compute_seihei_chart(
            SeiheiChartInput(year=2024, month=2, day=15, hour=12, lunar_month=1)
        )
        self.assertEqual(chart.bazi_chart.month_pillar.branch, "寅")
        self.assertEqual(chart.anzou.branch, "寅")
        self.assertEqual(chart.anzou.day_number, 12)
        self.assertEqual(chart.anzou.status, "確定")
        self.assertEqual(chart.anzou.stem, "丙")

    def test_full_chart_untranscribed(self):
        # 2024-06-15: 芒種 (6/5) 後の午月。午の暗蔵は未転記
        chart = compute_seihei_chart(
            SeiheiChartInput(year=2024, month=6, day=15, hour=12, lunar_month=5)
        )
        self.assertEqual(chart.bazi_chart.month_pillar.branch, "午")
        self.assertEqual(chart.anzou.status, "未転記")
        self.assertIsNone(chart.anzou.stem)


class TestBodyPalaceUnresolved(unittest.TestCase):
    def test_body_palace_held_unresolved(self):
        chart = compute_seihei_chart(known_input(lunar_month=3))
        self.assertIsNone(chart.body_palace)
        self.assertEqual(chart.body_palace_status, "未確定")
        # 七政四余モジュールは身宮 (太陰所在宮) を計算するが、
        # 星平会海の身宮としては採用しない
        self.assertIsNotNone(chart.star_chart.body_palace)
        self.assertIsNone(chart.body_palace)


class TestJinban(unittest.TestCase):
    def test_void_and_actual_extraction(self):
        chart = compute_seihei_chart(known_input(lunar_month=3))
        jinban = chart.jinban
        self.assertEqual(jinban.void_branches, chart.bazi_chart.kongwang)
        self.assertEqual(len(jinban.void_branches), 2)
        self.assertIn(chart.bazi_chart.day_pillar.branch, jinban.actual_branches)
        # 陽干・陰干の振り分けは解釈分岐として適用しない
        self.assertEqual(jinban.yin_yang_rule_status, "解釈分岐")
        self.assertEqual(jinban.bodies_status, "確定")
        expected_void = tuple(
            b.name
            for b in chart.star_chart.bodies
            if b.palace in chart.bazi_chart.kongwang
        )
        self.assertEqual(jinban.void_bodies, expected_void)
        expected_actual = tuple(
            b.name
            for b in chart.star_chart.bodies
            if b.palace in jinban.actual_branches
        )
        self.assertEqual(jinban.actual_bodies, expected_actual)


class TestTimeUnknown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = compute_seihei_chart(
            SeiheiChartInput(year=1990, month=3, day=24, hour=None, lunar_month=5)
        )

    def test_life_palace_indeterminate(self):
        # 旧暦月番号があっても、出生時刻不明なら安命法の命宮は確定不可
        self.assertIsNone(self.chart.life_palace)
        self.assertEqual(self.chart.life_palace_status, "判定不能")

    def test_bazi_three_pillars(self):
        self.assertIsNone(self.chart.bazi_chart.hour_pillar)
        self.assertTrue(self.chart.bazi_chart.is_three_pillar)

    def test_star_side_ranges(self):
        self.assertFalse(self.chart.star_chart.time_known)
        self.assertTrue(self.chart.star_chart.body_ranges)

    def test_extractions_indeterminate(self):
        self.assertEqual(self.chart.tenpan.status, "判定不能")
        self.assertEqual(self.chart.tsukan.status, "判定不能")
        self.assertEqual(self.chart.jinban.bodies_status, "判定不能")
        # 旬空と四柱の地支そのものは三柱でも抽出できる
        self.assertEqual(len(self.chart.jinban.void_branches), 2)
        self.assertEqual(len(self.chart.jinban.actual_branches), 3)


class TestTenkanHenyo(unittest.TestCase):
    def test_kinds_only(self):
        self.assertEqual(len(TENKAN_HENYO_KINDS), 10)
        by_name = {k.name: k.nature for k in TENKAN_HENYO_KINDS}
        self.assertEqual(
            by_name,
            {"禄": "吉", "暗": "凶", "福": "吉", "耗": "凶", "萌": "吉",
             "貴": "吉", "刑": "凶", "印": "吉", "囚": "凶", "権": "吉"},
        )
        # 対応表は作らない (未転記として記録のみ)
        self.assertEqual(TENKAN_HENYO_MAPPING_STATUS, "未転記")

    def test_book_rounded_rates_recorded_only(self):
        self.assertEqual(set(BOOK_ROUNDED_RATES), {"紫気", "月孛", "羅睺", "計都"})


class TestReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = compute_seihei_chart(known_input(hour=4, minute=0, lunar_month=5))
        cls.report = build_seihei_report(cls.chart)

    def test_sections(self):
        r = self.report
        self.assertEqual(r["system"], "xingping_huihai")
        for key in (
            "input", "profile_settings", "star_side", "bazi_side",
            "cross_checks", "cross_check_note", "tenkan_henyo",
            "book_rounded_rates", "unresolved_items",
        ):
            self.assertIn(key, r)
        # 合算スコアは生成しない
        self.assertNotIn("score", r)
        self.assertNotIn("total_score", r)

    def test_star_side_life_palace(self):
        life = self.report["star_side"]["life_palace"]
        self.assertEqual(life["palace"], "酉")
        self.assertEqual(life["palace_ruler"], "金")
        self.assertEqual(life["mansion_ruler_status"], "未確定")
        body = self.report["star_side"]["body_palace"]
        self.assertIsNone(body["palace"])
        self.assertEqual(body["status"], "未確定")

    def test_cross_checks(self):
        checks = {c["topic"]: c for c in self.report["cross_checks"]}
        self.assertIn("命宮", checks)
        self.assertIn("中核の五行", checks)
        ming = checks["命宮"]
        self.assertEqual(ming["star_value"], self.chart.life_palace)
        self.assertEqual(
            ming["bazi_value"], self.chart.star_chart.life_palace
        )
        self.assertIn(ming["result"], ("一致", "不一致"))
        # 設計案である旨の明記
        self.assertIn("設計案", self.report["cross_check_note"])

    def test_unresolved_items(self):
        items = {u["item"]: u for u in self.report["unresolved_items"]}
        for name in ("身宮", "命度・量天尺 (星平会海)", "十干変曜の対応表",
                     "暗蔵の未転記地支", "人盤虚実の陰陽分岐"):
            self.assertIn(name, items)
        self.assertEqual(items["身宮"]["status"], "未確定")
        self.assertEqual(items["十干変曜の対応表"]["status"], "未転記")
        self.assertEqual(items["人盤虚実の陰陽分岐"]["status"], "解釈分岐")

    def test_tenkan_henyo_mapping_absent(self):
        henyo = self.report["tenkan_henyo"]
        self.assertIsNone(henyo["mapping"])
        self.assertEqual(henyo["mapping_status"], "未転記")
        self.assertEqual(len(henyo["kinds"]), 10)

    def test_bazi_side_anzou(self):
        anzou = self.report["bazi_side"]["anzou"]
        self.assertEqual(anzou["branch"], self.chart.anzou.branch)
        self.assertIn("午", anzou["untranscribed_branches"])


if __name__ == "__main__":
    unittest.main()
