"""Phase 3 (大運・流年・流月・流日) のテスト。

実行: PYTHONPATH=src python3 -m unittest discover -s tests -v
境界付近の日時は、approx / sxtwl どちらの節気バックエンドでも
結論が変わらないよう、節入りから十分離れた日を選んでいる。
"""
import sys
import unittest
from datetime import date, datetime, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from meijutsu_engine import (  # noqa: E402
    MeijutsuConfig,
    build_chart,
    build_da_yun,
    flow_day_pillar,
    flow_month_pillar,
    flow_year_pillar,
    luck_direction,
)


class TestLuckDirection(unittest.TestCase):
    def test_direction_table_by_stem_and_sex(self):
        """順逆は年干陰陽×性別で切り替わる (陽年男・陰年女=順行)"""
        self.assertEqual(luck_direction("甲", "male"), "forward")    # 陽年男
        self.assertEqual(luck_direction("甲", "female"), "backward")  # 陽年女
        self.assertEqual(luck_direction("乙", "male"), "backward")   # 陰年男
        self.assertEqual(luck_direction("乙", "female"), "forward")  # 陰年女

    def test_direction_integrated_with_charts(self):
        """実際の命式経由でも切り替わる: 2024甲辰年 (陽) / 2025乙巳年 (陰)"""
        dy = build_da_yun(date(2024, 3, 1), time(12, 0), "male")
        self.assertEqual(dy.direction, "forward")
        dy = build_da_yun(date(2024, 3, 1), time(12, 0), "female")
        self.assertEqual(dy.direction, "backward")
        dy = build_da_yun(date(2025, 3, 1), time(12, 0), "male")
        self.assertEqual(dy.direction, "backward")
        dy = build_da_yun(date(2025, 3, 1), time(12, 0), "female")
        self.assertEqual(dy.direction, "forward")

    def test_sequence_steps_from_month_pillar(self):
        """干支列は月柱から順行 +1 / 逆行 -1 ずつ進む"""
        chart = build_chart(date(1990, 3, 24), time(10, 30))  # 月柱 己卯
        fwd = build_da_yun(date(1990, 3, 24), time(10, 30), "male")  # 庚年(陽)男=順行
        self.assertEqual([p.name for p in fwd.pillars[:3]], ["庚辰", "辛巳", "壬午"])
        bwd = build_da_yun(date(1990, 3, 24), time(10, 30), "female")  # 陽年女=逆行
        self.assertEqual(bwd.direction, "backward")
        month_idx = chart.month_pillar.cycle_index
        for i, p in enumerate(bwd.pillars[:3]):
            self.assertEqual(p.cycle_index, (month_idx - (i + 1)) % 60)


class TestStartAgeMethods(unittest.TestCase):
    BIRTH = (date(1990, 3, 24), time(10, 30))

    def test_two_methods_differ_and_in_range(self):
        """起運年齢: 両方式で値が異なり、どちらも妥当な範囲 (0〜11歳) に入る"""
        ages = {}
        for method in ("three_day", "jie_interval_proportional_10y"):
            cfg = MeijutsuConfig(luck_start_method=method)
            dy = build_da_yun(*self.BIRTH, "male", cfg)
            ages[method] = dy.start_age_years
            self.assertEqual(dy.start_method, method)
            self.assertGreaterEqual(dy.start_age_years, 0.0)
            self.assertLessEqual(dy.start_age_years, 11.0)
        self.assertGreater(
            abs(ages["three_day"] - ages["jie_interval_proportional_10y"]), 0.001
        )

    def test_proportional_alias_normalizes_to_canonical(self):
        """旧名 "proportional" は後方互換 alias: 正規名
        "jie_interval_proportional_10y" へ正規化され、結果も正規名で返り、
        起運年齢は正規名指定と一致する"""
        cfg = MeijutsuConfig(luck_start_method="proportional")
        self.assertEqual(cfg.luck_start_method, "jie_interval_proportional_10y")
        dy_alias = build_da_yun(*self.BIRTH, "male", cfg)
        self.assertEqual(dy_alias.start_method, "jie_interval_proportional_10y")
        dy_canonical = build_da_yun(
            *self.BIRTH,
            "male",
            MeijutsuConfig(luck_start_method="jie_interval_proportional_10y"),
        )
        self.assertAlmostEqual(dy_alias.start_age_years, dy_canonical.start_age_years)

    def test_pillars_are_ten_years_apart(self):
        """各大運は10年刻みで開始年齢が並ぶ"""
        dy = build_da_yun(*self.BIRTH, "male")
        starts = [p.start_age_years for p in dy.pillars]
        for a, b in zip(starts, starts[1:]):
            self.assertAlmostEqual(b - a, 10.0)

    def test_missing_time_marks_note(self):
        """時刻不明時は正午代表値である旨が notes に明示される"""
        dy = build_da_yun(date(1990, 3, 24), None, "male")
        self.assertTrue(any("時刻不明" in n for n in dy.notes))
        self.assertEqual(len(dy.pillars), 10)


class TestFlowPillars(unittest.TestCase):
    def test_flow_year_switches_at_lichun(self):
        """流年は立春で切り替わる: 2024-02-03 (立春前) =癸卯 / 02-05 (後) =甲辰"""
        before = flow_year_pillar(datetime(2024, 2, 3, 12, 0))
        after = flow_year_pillar(datetime(2024, 2, 5, 12, 0))
        self.assertEqual(before.name, "癸卯")
        self.assertEqual(after.name, "甲辰")

    def test_flow_month_switches_at_jie(self):
        """流月は節で切り替わる: 2024-03-01 (驚蟄前) =丙寅 / 03-10 (後) =丁卯"""
        before = flow_month_pillar(datetime(2024, 3, 1, 12, 0))
        after = flow_month_pillar(datetime(2024, 3, 10, 12, 0))
        self.assertEqual(before.name, "丙寅")
        self.assertEqual(after.name, "丁卯")

    def test_flow_day_matches_day_pillar(self):
        """流日は日柱周期そのもの: 2000-01-01 = 戊午 (GC-001 と一致)"""
        self.assertEqual(flow_day_pillar(date(2000, 1, 1)).name, "戊午")
        self.assertEqual(flow_day_pillar(date(1949, 10, 1)).name, "甲子")

    def test_flow_pillar_ten_god_uses_day_stem(self):
        """日主を渡すと十神が既存 derived で付与される (甲日主→庚は七殺)"""
        p = flow_day_pillar(date(2000, 1, 1), day_stem="甲")  # 戊午: 戊は甲の偏財
        self.assertEqual(p.ten_god, "偏財")


if __name__ == "__main__":
    unittest.main()
