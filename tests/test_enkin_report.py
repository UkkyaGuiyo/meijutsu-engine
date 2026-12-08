"""演禽命理の構造化レポート (Phase 36) のテスト。

検証範囲:
- 確定項目 (身宮・寿宮・数え順の列挙・流星) がセクションに出ること
- 未確定項目が理由付きで「未確定・判定不能の一覧」に出ること
- 寿宮の解釈注記が必ず出ること
- CLI が正常終了すること
"""
from __future__ import annotations

import unittest

from meijutsu_engine.enkin.report import build_enkin_report, main


class TestReport(unittest.TestCase):
    def test_full_report(self):
        report = build_enkin_report(
            "辛", "卯", 8, 8,
            gender="female", hour_branch="子", yuan="下元",
        )
        self.assertIn("# 演禽命理レポート", report)
        # 入力とプロファイル
        self.assertIn("辛卯", report)
        self.assertIn("甲申旬", report)
        self.assertIn("三元九運表は流用しない", report)
        # 身宮 (確定): 原典例どおり辛卯宮
        self.assertIn("身宮: 辛卯宮", report)
        # 寿宮: 解釈注記が必ず添えられる
        self.assertIn("寿宮", report)
        self.assertIn("原典照合待ち", report)
        # 数え順の列挙: 下元・甲申旬の起点は井木犴
        self.assertIn("井木犴", report)
        # 未確定の一覧
        self.assertIn("未確定・判定不能の一覧", report)
        self.assertIn("主星・胎星の最終決定", report)
        self.assertIn("命宮", report)
        self.assertIn("年星・日星", report)

    def test_minimal_report(self):
        # 時刻・性別・三元なしでも、身宮は確定として出て、
        # 欠けた項目は判定不能として分離される
        report = build_enkin_report("辛", "卯", 8, 8)
        self.assertIn("身宮: 辛卯宮", report)
        self.assertIn("出生時刻: 不明", report)
        self.assertIn("三元が入力で明示されていない", report)
        self.assertIn("性別が必要であり、未指定のため計算しない", report)
        self.assertIn("子時で代用しない", report)

    def test_flowing_star_section(self):
        report = build_enkin_report("辛", "卯", 8, 8, tai_star="斗", age=5)
        self.assertIn("流星: 危月燕", report)

    def test_out_of_scope_section(self):
        report = build_enkin_report("辛", "卯", 8, 8)
        # 占事式の演禽は対象外であることが明示される
        self.assertIn("禽星易見", report)
        self.assertIn("対象外", report)
        # 原典例は参照データとして (計算で再現したことにせず) 出る
        self.assertIn("参照データ", report)
        self.assertIn("箕水豹", report)


class TestCli(unittest.TestCase):
    def test_cli_ok(self):
        code = main(
            [
                "--year-stem", "辛", "--year-branch", "卯",
                "--lunar-month", "8", "--lunar-day", "8",
                "--gender", "female", "--hour-branch", "子",
                "--yuan", "下元",
            ]
        )
        self.assertEqual(code, 0)

    def test_cli_invalid(self):
        code = main(
            [
                "--year-stem", "辛", "--year-branch", "卯",
                "--lunar-month", "13", "--lunar-day", "8",
            ]
        )
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
