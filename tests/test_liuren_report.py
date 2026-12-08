"""大六壬 (Phase 35) の構造化レポートのテスト。

ゴールデン盤は Phase 33 (test_liuren.py) と同じ盤を使う:
- 甲子日・丑将・子時: 四課は 一課=卯/甲、二課=辰/卯、三課=丑/子、
  四課=寅/丑。三伝は初伝=辰・中伝=巳・末伝=午 (二課の下賊上による)
レポートは各セクションの見出しと必須項目 (使用プロファイルの明示、
未確定一覧) が含まれることを検証する。
"""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, time

from meijutsu_engine.liuren import build_liuren_plate
from meijutsu_engine.liuren.report import (
    build_liuren_candidates_report,
    build_liuren_report,
    main,
    render_liuren_report,
)

SECTION_HEADINGS = (
    "## 1. 入力と使用プロファイル",
    "## 2. 月将の判定",
    "## 3. 天地盤",
    "## 4. 四課",
    "## 5. 三伝",
    "## 6. 十二天将",
    "## 7. 入力の不確実性と判定不能の一覧",
    "## 8. 未確定・対象外の一覧",
)


class TestGoldenReport(unittest.TestCase):
    """甲子日・丑将 (大吉)・子時のゴールデン盤。"""

    @classmethod
    def setUpClass(cls):
        chart = build_liuren_plate("甲", "子", "子", "丑")
        cls.report = render_liuren_report(chart)

    def test_section_headings(self):
        for heading in SECTION_HEADINGS:
            self.assertIn(heading, self.report)

    def test_profiles_are_explicit(self):
        # 貴人は通行俗例、昼夜境界は卯酉、考原定法は未実装と明示される
        self.assertIn("通行俗例", self.report)
        self.assertIn('liuren_guiren_profile = "common"', self.report)
        self.assertIn("卯酉", self.report)
        self.assertIn('liuren_day_night_boundary = "mao_you"', self.report)
        self.assertIn("星歴考原", self.report)
        self.assertIn("未実装", self.report)

    def test_yuejiang(self):
        # 丑将 = 大吉。直接入力の盤なので中気の根拠は含まれない旨が出る
        self.assertIn("大吉", self.report)
        self.assertIn("入力として直接与えて", self.report)

    def test_lessons_golden(self):
        self.assertIn("| 一課 | 甲 (日干) | 卯 |", self.report)
        self.assertIn("| 二課 | 卯 | 辰 |", self.report)
        self.assertIn("| 三課 | 子 | 丑 |", self.report)
        self.assertIn("| 四課 | 丑 | 寅 |", self.report)
        # 二課は下賊上
        self.assertIn("下賊上", self.report)

    def test_transmissions_golden(self):
        self.assertIn("賊克法", self.report)
        self.assertIn("- 初伝: **辰**", self.report)
        self.assertIn("- 中伝: **巳**", self.report)
        self.assertIn("- 末伝: **午**", self.report)

    def test_generals_golden(self):
        # 甲日・子時は夜課: 夜貴は未、逆行配置
        self.assertIn("夜課", self.report)
        self.assertIn("逆行", self.report)
        # 貴人は地盤の未に置かれ、その位置の上神は申 (天地盤は d+1)
        self.assertIn("| 未 | 申 | 貴人 |", self.report)

    def test_out_of_scope_list(self):
        section8 = self.report.split("## 8. 未確定・対象外の一覧")[1]
        # 推命レイヤーは未実装で、占事の課体判定を命理へ転用していない
        self.assertIn("推命レイヤー", section8)
        self.assertIn("命理へ転用していない", section8)
        self.assertIn("kaoyuan", section8)
        self.assertIn("sunrise_sunset", section8)


class TestShehaiReport(unittest.TestCase):
    """涉害法 (簡易規則) の盤では、その旨が三伝と未確定一覧に出る。"""

    @classmethod
    def setUpClass(cls):
        # 甲子日・子時・寅将 (test_liuren.py の涉害の実例)
        chart = build_liuren_plate("甲", "子", "子", "寅")
        cls.report = render_liuren_report(chart)

    def test_shehai_simplified_is_explicit(self):
        self.assertIn("涉害法", self.report)
        self.assertIn("簡易規則", self.report)
        self.assertIn("完全な深さ計算ではない", self.report)

    def test_shehai_listed_in_unresolved_section(self):
        section7 = self.report.split("## 7. 入力の不確実性と判定不能の一覧")[1]
        section7 = section7.split("## 8.")[0]
        self.assertIn("涉害法は簡易規則", section7)


class TestFuyinPartialReport(unittest.TestCase):
    """伏吟で克が無い盤では、三伝が partial で中末伝が判定不能と出る。"""

    @classmethod
    def setUpClass(cls):
        # 甲子日・子将・子時 (test_liuren.py の伏吟 partial の実例)
        chart = build_liuren_plate("甲", "子", "子", "子")
        cls.report = render_liuren_report(chart)

    def test_partial_is_explicit(self):
        self.assertIn("伏吟法", self.report)
        self.assertIn("partial", self.report)
        self.assertIn("- 初伝: **寅**", self.report)
        self.assertIn("- 中伝: 判定不能", self.report)
        self.assertIn("- 末伝: 判定不能", self.report)

    def test_partial_listed_in_unresolved_section(self):
        section7 = self.report.split("## 7. 入力の不確実性と判定不能の一覧")[1]
        section7 = section7.split("## 8.")[0]
        self.assertIn("partial", section7)


class TestBuildReport(unittest.TestCase):
    def test_full_report_from_datetime(self):
        report = build_liuren_report(date(1990, 3, 24), time(10, 30))
        self.assertIn("# 大六壬レポート 1990-03-24 10:30", report)
        for heading in SECTION_HEADINGS:
            self.assertIn(heading, report)
        # 日時から作った盤では月将の根拠 (中気) が出る
        self.assertIn("中気", report)
        self.assertIn("春分", report)

    def test_time_unknown_gives_candidates_report(self):
        report = build_liuren_report(date(1990, 3, 24), None)
        self.assertIn("時刻不明 (候補分析)", report)
        self.assertIn("## 2. 候補盤の一覧 (12 時支)", report)
        # 候補分析は標準方式ではないことが明示される
        self.assertIn("標準方式ではなく", report)
        for branch in "子丑寅卯辰巳午未申酉戌亥":
            self.assertIn(f"| {branch} |", report)
        # 未確定・対象外の一覧も付く
        self.assertIn("## 3. 未確定・対象外の一覧", report)
        self.assertIn("推命レイヤー", report)

    def test_candidates_report_direct(self):
        report = build_liuren_candidates_report(date(1990, 3, 24))
        self.assertIn("候補分析", report)
        self.assertIn("通行俗例", report)


class TestCli(unittest.TestCase):
    def _run(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_with_hour(self):
        code, out, _ = self._run(["1990-03-24", "--hour", "10",
                                  "--minute", "30"])
        self.assertEqual(code, 0)
        self.assertIn("# 大六壬レポート 1990-03-24 10:30", out)

    def test_cli_without_hour_is_candidates(self):
        code, out, _ = self._run(["1990-03-24"])
        self.assertEqual(code, 0)
        self.assertIn("候補分析", out)

    def test_cli_invalid_date(self):
        code, _, err = self._run(["1990-13-40"])
        self.assertEqual(code, 2)
        self.assertIn("入力形式エラー", err)

    def test_cli_invalid_hour(self):
        code, _, err = self._run(["1990-03-24", "--hour", "24"])
        self.assertEqual(code, 2)
        self.assertIn("入力形式エラー", err)


if __name__ == "__main__":
    unittest.main()
