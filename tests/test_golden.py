"""ゴールデンケーステスト (E.L.I.S. 仕様 §2 の検証アンカー)。

実行: PYTHONPATH=src python3 -m unittest discover -s tests -v
"""
import sys
import unittest
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from meijutsu_engine import MeijutsuConfig, build_chart, ten_god  # noqa: E402


class TestGoldenCases(unittest.TestCase):
    def test_gc001_2000_01_01_day_pillar(self):
        """GC-001: 2000-01-01 の日柱 = 戊午"""
        chart = build_chart(date(2000, 1, 1), time(12, 0))
        self.assertEqual(chart.day_pillar.name, "戊午")

    def test_gc002_1949_10_01_day_pillar(self):
        """GC-002: 1949-10-01 の日柱 = 甲子"""
        chart = build_chart(date(1949, 10, 1), time(12, 0))
        self.assertEqual(chart.day_pillar.name, "甲子")

    def test_gc003_year_boundary_lichun(self):
        """参考アンカー: 2024年立春前は癸卯年、立春後は甲辰年 (節気近似のため月内の代表日で確認)"""
        before = build_chart(date(2024, 1, 20), time(12, 0))
        after = build_chart(date(2024, 3, 1), time(12, 0))
        self.assertEqual(before.year_pillar.name, "癸卯")
        self.assertEqual(after.year_pillar.name, "甲辰")


class TestZiHourModes(unittest.TestCase):
    DATE = date(1990, 3, 24)  # 日柱 戊子 (方式B2・昼間基準)

    def test_mode_a_23h_advances_day(self):
        """方式A: 23時台で日柱が翌日 (己丑) に切り替わる"""
        chart = build_chart(self.DATE, time(23, 30), MeijutsuConfig(zi_hour_mode="A"))
        self.assertEqual(chart.day_pillar.name, "己丑")
        # 時干は翌日日干 (己) の五鼠遁: 己日 -> 甲子時
        self.assertEqual(chart.hour_pillar.name, "甲子")

    def test_mode_b2_23h_keeps_day(self):
        """方式B2: 23時台でも日柱は当日 (戊子) のまま"""
        chart = build_chart(self.DATE, time(23, 30), MeijutsuConfig(zi_hour_mode="B2"))
        self.assertEqual(chart.day_pillar.name, "戊子")
        # 時干は当日日干 (戊) の五鼠遁: 戊日 -> 壬子時
        self.assertEqual(chart.hour_pillar.name, "壬子")

    def test_mode_b1_23h_day_kept_hour_from_next(self):
        """方式B1: 日柱は当日、時干は翌日日干 (己 -> 甲子時)"""
        chart = build_chart(self.DATE, time(23, 30), MeijutsuConfig(zi_hour_mode="B1"))
        self.assertEqual(chart.day_pillar.name, "戊子")
        self.assertEqual(chart.hour_pillar.name, "甲子")

    def test_a_and_b_differ_at_23h(self):
        """方式AとBで23時台の日柱が変わること (境界ケースの主眼)"""
        a = build_chart(self.DATE, time(23, 30), MeijutsuConfig(zi_hour_mode="A"))
        b = build_chart(self.DATE, time(23, 30), MeijutsuConfig(zi_hour_mode="B2"))
        self.assertNotEqual(a.day_pillar.name, b.day_pillar.name)


class TestMissingTime(unittest.TestCase):
    def test_no_time_no_hour_pillar(self):
        """時刻不明 (None) では時柱が出ない (三柱)。勝手に補完しない"""
        chart = build_chart(date(2000, 1, 1), None)
        self.assertIsNone(chart.hour_pillar)
        self.assertTrue(chart.is_three_pillar)
        self.assertEqual(chart.day_pillar.name, "戊午")

    def test_hypothesis_not_used_in_calc(self):
        """推定時刻 (hypothesis) を渡しても計算には使われず、別フィールドに保持される"""
        chart = build_chart(date(2000, 1, 1), None, birth_time_hypothesis="午前中頃と推定")
        self.assertIsNone(chart.hour_pillar)
        self.assertEqual(chart.birth_time_hypothesis, "午前中頃と推定")


class TestTenGod(unittest.TestCase):
    def test_kinoe_day_master_full_table(self):
        """甲日主に対する10干すべての十神対応表 (全件)"""
        expected = {
            "甲": "比肩", "乙": "劫財", "丙": "食神", "丁": "傷官", "戊": "偏財",
            "己": "正財", "庚": "七殺", "辛": "正官", "壬": "偏印", "癸": "正印",
        }
        for stem, god in expected.items():
            with self.subTest(stem=stem):
                self.assertEqual(ten_god("甲", stem), god)


class TestDerivedTables(unittest.TestCase):
    def test_kongwang_kinoe_jun(self):
        """甲子旬の空亡 = 戌亥"""
        chart = build_chart(date(1949, 10, 1), time(12, 0))  # 日柱 甲子
        self.assertEqual(chart.kongwang, ("戌", "亥"))

    def test_nayin_and_stage_present(self):
        """納音・十二運が付与される (甲子 = 海中金)"""
        chart = build_chart(date(1949, 10, 1), time(12, 0))
        self.assertEqual(chart.day_pillar.nayin, "海中金")
        self.assertTrue(chart.day_pillar.twelve_stage)

    def test_element_counts_sum(self):
        """五行集計A: 4柱なら天干4+本気4=合計8、3柱なら6"""
        full = build_chart(date(2000, 1, 1), time(12, 0))
        self.assertEqual(sum(full.element_counts.values()), 8)
        three = build_chart(date(2000, 1, 1), None)
        self.assertEqual(sum(three.element_counts.values()), 6)


if __name__ == "__main__":
    unittest.main()
