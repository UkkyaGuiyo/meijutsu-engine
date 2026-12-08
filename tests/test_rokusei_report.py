"""六星占術の構造化レポート (Phase 37) のテスト。

検証範囲:
- 使用した方式 (星数の方式・年界) がレポートに明示されること
- 星数・星人・霊合星人の判定がセクションに出ること
- 年運 (対象年と 12 支の表) が出ること
- 未確定項目 (月運・日運・宿命大殺界) と解釈文が対象外である
  ことが「未確定・対象外の一覧」に出ること
- CLI が正常終了し、入力エラーで終了コード 2 になること
"""
from __future__ import annotations

import unittest
from datetime import date

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.rokusei.report import build_rokusei_report, main


class TestReport(unittest.TestCase):
    def test_case_a_report(self):
        report = build_rokusei_report(date(1989, 7, 10), 2027)
        self.assertIn("# 六星占術レポート", report)
        # 使用プロファイルの明示
        self.assertIn("sexagenary_day", report)
        self.assertIn("jan_1", report)
        self.assertIn("細木数子", report)
        # 星数と星人
        self.assertIn("星数: 8", report)
        self.assertIn("土星人－", report)
        self.assertIn("戌・亥", report)
        # 霊合星人には該当しない
        self.assertIn("霊合星人には該当しない", report)
        # 年運: 土星人－ の 2027 年 (未年)。空亡戌亥・マイナスの規則で
        # 戌=陰影の 4 年前 -> 未は再会
        self.assertIn("2027 年の運気: 再会", report)
        self.assertIn("| 未 | 再会 |", report)

    def test_case_b_report_reigo(self):
        report = build_rokusei_report(date(1975, 5, 7), 2027)
        self.assertIn("星数: 50", report)
        self.assertIn("木星人－", report)
        self.assertIn("霊合星人に該当する", report)
        self.assertIn("サブ: 金星人－", report)

    def test_fate_number_report(self):
        config = MeijutsuConfig(rokusei_star_number_method="fate_number")
        report = build_rokusei_report(
            date(1989, 7, 10), 2027, config=config, fate_number=59
        )
        self.assertIn("fate_number", report)
        self.assertIn("運命数（入力）: 59", report)
        self.assertIn("星数 = 59 - 1 + 10 → 8", report)

    def test_unresolved_section(self):
        report = build_rokusei_report(date(1989, 7, 10), 2027)
        self.assertIn("未確定・対象外の一覧", report)
        self.assertIn("月運", report)
        self.assertIn("日運", report)
        self.assertIn("宿命大殺界", report)
        self.assertIn("解釈文", report)


class TestCli(unittest.TestCase):
    def test_cli_ok(self):
        self.assertEqual(main(["1989-07-10", "--fortune-year", "2027"]), 0)

    def test_cli_fate_number(self):
        self.assertEqual(
            main([
                "1975-05-07", "--method", "fate_number",
                "--fate-number", "44", "--fortune-year", "2027",
            ]),
            0,
        )

    def test_cli_bad_date(self):
        self.assertEqual(main(["1989-13-40"]), 2)

    def test_cli_fate_number_missing(self):
        # 方式B で運命数が無い場合は推測で埋めずエラーにする
        self.assertEqual(main(["1989-07-10", "--method", "fate_number"]), 2)


if __name__ == "__main__":
    unittest.main()
