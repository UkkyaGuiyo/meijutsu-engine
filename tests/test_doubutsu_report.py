"""動物占いの構造化レポート (Phase 38) のテスト。

検証範囲:
- ゴールデンケース (1976-09-13 / 1980-06-27) のレポート内容
- 推定規則 (アニマルカラー・10 自然要素) の明示
- 未確定・対象外の一覧 (5 アニマル・相性・運勢 / 修飾語付き名称・
  解釈文) の明示
- CLI (正常系・入力エラー)

出典: notes/elis_research_15_doubutsu.md (E.L.I.S. 調査 #15)
"""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date

from meijutsu_engine.doubutsu.report import (
    build_doubutsu_report,
    main,
    render_doubutsu_report,
)
from meijutsu_engine.doubutsu.chart import build_doubutsu_chart


class TestReportGolden(unittest.TestCase):
    def test_1976_09_13(self):
        report = build_doubutsu_report(date(1976, 9, 13))
        self.assertIn("# 動物占いレポート", report)
        self.assertIn("1976-09-13", report)
        self.assertIn("60 分類コード: 5", report)
        self.assertIn("戊辰", report)
        self.assertIn("十二運星: 冠帯", report)
        self.assertIn("動物: 黒ひょう", report)
        self.assertIn("カラー: ブラウン", report)
        self.assertIn("4 グループ: 満月", report)
        self.assertIn("3 グループ（個性心理學側）: MOON", report)
        self.assertIn("10 自然要素グループ（拡張）: 山岳", report)

    def test_1980_06_27(self):
        report = build_doubutsu_report(date(1980, 6, 27))
        self.assertIn("60 分類コード: 8", report)
        self.assertIn("辛未", report)
        self.assertIn("十二運星: 衰", report)
        self.assertIn("動物: たぬき", report)
        self.assertIn("カラー: シルバー", report)

    def test_render_from_chart(self):
        chart = build_doubutsu_chart(date(1976, 9, 13))
        self.assertEqual(
            render_doubutsu_report(chart),
            build_doubutsu_report(date(1976, 9, 13)),
        )


class TestReportDisclosure(unittest.TestCase):
    def test_inferred_rules_disclosed(self):
        report = build_doubutsu_report(date(1976, 9, 13))
        self.assertIn("アニマルカラー（推定（高確度））", report)
        self.assertIn("推定規則 (高確度)", report)

    def test_input_rules_disclosed(self):
        report = build_doubutsu_report(date(1976, 9, 13))
        self.assertIn("出生時刻・性別: 不要", report)
        self.assertIn("立春は使わない", report)
        self.assertIn("60 日周期の番号", report)

    def test_unresolved_and_out_of_scope_listed(self):
        report = build_doubutsu_report(date(1976, 9, 13))
        self.assertIn("未確定・対象外の一覧", report)
        self.assertIn("5アニマル", report)
        self.assertIn("相性の詳細計算", report)
        self.assertIn("運勢 (年運・月運・日運) の計算式", report)
        self.assertIn("修飾語付きキャラクター名称", report)
        self.assertIn("編集著作物", report)
        self.assertIn("解釈文 (性格説明・運勢解説など)", report)


class TestReportCli(unittest.TestCase):
    def test_cli_ok(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["1976-09-13"])
        self.assertEqual(rc, 0)
        self.assertIn("動物: 黒ひょう", out.getvalue())

    def test_cli_invalid_date(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["1976-13-40"])
        self.assertEqual(rc, 2)
        self.assertIn("入力形式エラー", err.getvalue())


if __name__ == "__main__":
    unittest.main()
