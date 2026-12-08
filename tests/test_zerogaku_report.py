"""0学占いの構造化レポート (Phase 39) のテスト。

検証範囲:
- ゴールデンケース (1985-09-23 / 1980-06-27) のレポート内容
- 運命数の根拠 (公式手順 / JDN 仮説) が必ず表示されること
- 年運の表示 (推定できる 5 星と、判定不能の表示)
- 未確定・対象外の一覧の明示
- CLI (正常系・入力エラー)

出典: notes/elis_research_16_zerogaku.md (E.L.I.S. 調査 #16)
"""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date

from meijutsu_engine.zerogaku.chart import build_zerogaku_chart
from meijutsu_engine.zerogaku.report import (
    build_zerogaku_report,
    main,
    render_zerogaku_report,
)


class TestReportGolden(unittest.TestCase):
    def test_case_a_official(self):
        report = build_zerogaku_report(date(1985, 9, 23), cross_number=39)
        self.assertIn("# 0学占いレポート", report)
        self.assertIn("1985-09-23", report)
        self.assertIn("方式: 公式手順（生年月交叉数表）", report)
        self.assertIn("交叉数 39", report)
        self.assertIn("運命数: 2", report)
        self.assertIn("六王星: 土王星", report)
        self.assertIn("陰陽: 陰", report)
        self.assertIn("支配星: 天王星", report)
        self.assertIn("0学星座: 牡牛座", report)

    def test_case_b_official(self):
        report = build_zerogaku_report(date(1980, 6, 27), cross_number=41)
        self.assertIn("運命数: 8", report)
        self.assertIn("支配星: 土星", report)
        self.assertIn("0学星座: ヘラクレス座", report)

    def test_render_from_chart(self):
        chart = build_zerogaku_chart(date(1985, 9, 23), cross_number=39)
        report = render_zerogaku_report(chart)
        self.assertIn("運命数: 2", report)
        self.assertIn("支配星: 天王星", report)


class TestReportBasisDisclosure(unittest.TestCase):
    def test_jdn_hypothesis_is_disclosed(self):
        # 交叉数が無い場合は JDN 仮説であることを必ず表示する
        report = build_zerogaku_report(date(1985, 9, 23))
        self.assertIn("JDN 仮説", report)
        self.assertIn("運命数: 2", report)
        self.assertIn("確定として扱わない", report)

    def test_year_boundary_undetermined_is_disclosed(self):
        report = build_zerogaku_report(date(1985, 9, 23))
        self.assertIn("年界", report)
        self.assertIn("未確定", report)

    def test_phases_section(self):
        report = build_zerogaku_report(date(1985, 9, 23))
        self.assertIn("12 運命期", report)
        self.assertIn("0地点", report)
        self.assertIn("背信", report)
        self.assertIn("0地帯", report)

    def test_unresolved_section(self):
        report = build_zerogaku_report(date(1985, 9, 23))
        self.assertIn("未確定・対象外の一覧", report)
        for name in (
            "生年月交叉数表の全データ",
            "月運・日運の基準データ",
            "生まれの性 (6 分類)",
            "0王星の成立条件",
            "運命相性",
            "大運 (0学星座に基づく社会周期)",
            "解釈文 (性格説明・運勢解説など)",
        ):
            self.assertIn(name, report)


class TestReportAnnualFortune(unittest.TestCase):
    def test_anchored_star(self):
        # 1980-01-15 + 交叉数 45 -> 運命数 60 -> 水王星・陽 -> 水星
        report = build_zerogaku_report(
            date(1980, 1, 15), cross_number=45, fortune_year=2026
        )
        self.assertIn("支配星: 水星", report)
        self.assertIn("年運（推定）", report)
        self.assertIn("運命期: 人気", report)
        self.assertIn("基準年（0地点の年）: 2020 年", report)

    def test_undetermined_star(self):
        # 土星は基準年が無いため年運は判定不能と表示される
        report = build_zerogaku_report(
            date(1980, 6, 27), cross_number=41, fortune_year=2026
        )
        self.assertIn("年運（判定不能）", report)
        self.assertIn("判定不能", report)

    def test_no_annual_section_without_year(self):
        report = build_zerogaku_report(date(1985, 9, 23), cross_number=39)
        self.assertNotIn("## 6. 年運", report)


class TestReportCli(unittest.TestCase):
    def test_cli_official(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["1985-09-23", "--cross-number", "39"])
        self.assertEqual(rc, 0)
        self.assertIn("支配星: 天王星", out.getvalue())

    def test_cli_hypothesis(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["1980-06-27", "--fortune-year", "2026"])
        self.assertEqual(rc, 0)
        self.assertIn("JDN 仮説", out.getvalue())
        self.assertIn("支配星: 土星", out.getvalue())

    def test_cli_bad_date(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["1985/09/23"])
        self.assertEqual(rc, 2)

    def test_cli_bad_cross_number(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["1985-09-23", "--cross-number", "0"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
