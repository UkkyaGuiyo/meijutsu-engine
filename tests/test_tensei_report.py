"""天星術の構造化レポート (Phase 40) のテスト。

検証範囲:
- ゴールデンケース (1992-06-21 / 1987-06-26) のレポート内容
- 天星ナンバーの根拠 (早見表方式 / 簡略式) が必ず表示されること
- 未確定・対象外の一覧の明示 (天星リズムを含む)
- CLI (正常系・入力エラー)

出典: notes/elis_research_17_tenseijutsu.md (E.L.I.S. 調査 #17)
"""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date

from meijutsu_engine.tensei.chart import build_tensei_chart
from meijutsu_engine.tensei.report import (
    build_tensei_report,
    main,
    render_tensei_report,
)


class TestReportGolden(unittest.TestCase):
    def test_case_official(self):
        report = build_tensei_report(date(1992, 6, 21), fate_number=44)
        self.assertIn("# 天星術レポート", report)
        self.assertIn("1992-06-21", report)
        self.assertIn("方式: 公式手順（運命数早見表）", report)
        self.assertIn("運命数 44", report)
        self.assertIn("天星ナンバー: 5", report)
        self.assertIn("天星タイプ: 大陸", report)
        self.assertIn("グループ: 地球グループ", report)

    def test_case_simplified_same_result(self):
        report = build_tensei_report(date(1987, 6, 26))
        self.assertIn("天星ナンバー: 43", report)
        self.assertIn("天星タイプ: 空", report)

    def test_render_from_chart(self):
        chart = build_tensei_chart(date(1987, 2, 19), fate_number=17)
        report = render_tensei_report(chart)
        self.assertIn("天星ナンバー: 36", report)
        self.assertIn("天星タイプ: 新月", report)
        self.assertIn("グループ: 月グループ", report)


class TestReportBasisDisclosure(unittest.TestCase):
    def test_simplified_formula_is_disclosed(self):
        # 運命数が無い場合は簡略式 (推論) であることを必ず表示する
        report = build_tensei_report(date(1992, 6, 21))
        self.assertIn("簡略式", report)
        self.assertIn("推論", report)
        self.assertIn("天星ナンバー: 5", report)
        self.assertIn("確定として扱わない", report)

    def test_distinct_from_rokusei_is_disclosed(self):
        report = build_tensei_report(date(1992, 6, 21))
        self.assertIn("星ひとみ氏", report)
        self.assertIn("別体系", report)

    def test_mapping_section(self):
        report = build_tensei_report(date(1992, 6, 21))
        self.assertIn("対応表の概要", report)
        self.assertIn("月グループ", report)
        self.assertIn("地球グループ", report)
        self.assertIn("太陽グループ", report)

    def test_unresolved_section(self):
        report = build_tensei_report(date(1992, 6, 21))
        self.assertIn("未確定・対象外の一覧", report)
        for name in (
            "天星リズム (12 運気) の計算規則",
            "簡略式 (60 日周期の式) の公式性",
            "運命数早見表の全データの保持",
            "地星・人星という分類",
            "解釈文 (性格説明・運勢解説など)",
        ):
            self.assertIn(name, report)


class TestReportCli(unittest.TestCase):
    def test_cli_official(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["1992-06-21", "--fate-number", "44"])
        self.assertEqual(rc, 0)
        self.assertIn("天星タイプ: 大陸", out.getvalue())

    def test_cli_simplified(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["1983-04-10"])
        self.assertEqual(rc, 0)
        self.assertIn("簡略式", out.getvalue())
        self.assertIn("天星タイプ: 大陸", out.getvalue())

    def test_cli_bad_date(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["1992/06/21"])
        self.assertEqual(rc, 2)

    def test_cli_bad_fate_number(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["1992-06-21", "--fate-number", "60"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
