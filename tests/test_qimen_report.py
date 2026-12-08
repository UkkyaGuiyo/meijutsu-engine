"""奇門遁甲 (Phase 35) の構造化レポートのテスト。

ゴールデン盤は Phase 32 (test_qimen.py) と同じ陽遁一局の盤を使う:
- 甲子時: 値符は天蓬で坎一宮、値使は休門で坎一宮
- 乙丑時: 値符の天蓬が離九宮へ、値使の休門が坤二宮へ移る
レポートは各セクションの見出しと必須項目 (使用プロファイルの明示、
未確定一覧) が含まれることを検証する。
"""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, time

from meijutsu_engine.qimen import JuInfo, build_qimen_plate
from meijutsu_engine.qimen.report import (
    build_qimen_candidates_report,
    build_qimen_report,
    main,
    render_qimen_report,
)


def _ju_info() -> JuInfo:
    # 陽遁一局 (立春・上元) の JuInfo (test_qimen.py と同じ構成)
    return JuInfo(
        term="立春",
        term_instant=datetime(2024, 2, 4, 17, 27),
        dun="陽遁",
        yuan="上元",
        ju=1,
        futou_pillar="己卯",
        days_since_futou=0,
        ju_method="chaibu",
        solar_term_backend="approx",
    )


SECTION_HEADINGS = (
    "## 1. 入力と使用プロファイル",
    "## 2. 局数の判定過程 (節気・符頭・元)",
    "## 3. 地盤",
    "## 4. 値符・値使と天盤 (九星・天盤干・八門・八神)",
    "## 5. 命理レイヤー (年干 = 命主、『奇門旨帰』系)",
    "## 6. 入力の不確実性と判定不能の一覧",
    "## 7. 未確定・対象外の一覧",
)


class TestGoldenJiaziReport(unittest.TestCase):
    """陽遁一局・甲子時 (値符=天蓬@坎一宮、値使=休門@坎一宮)。"""

    @classmethod
    def setUpClass(cls):
        chart = build_qimen_plate(_ju_info(), 0, "庚")  # 甲子時
        cls.report = render_qimen_report(chart)

    def test_section_headings(self):
        for heading in SECTION_HEADINGS:
            self.assertIn(heading, self.report)

    def test_profiles_are_explicit(self):
        # 定局方式は拆補法、置閏法は未実装であることが明示される
        self.assertIn("拆補法", self.report)
        self.assertIn('qimen_ju_method = "chaibu"', self.report)
        self.assertIn("置閏法", self.report)
        self.assertIn("未実装", self.report)
        # 命理プロファイルは『奇門旨帰』系
        self.assertIn("奇門旨帰", self.report)
        self.assertIn('qimen_mingli_profile = "qimen_zhigui"', self.report)

    def test_ju_process(self):
        self.assertIn("陽遁1局", self.report)
        self.assertIn("己卯", self.report)  # 符頭
        self.assertIn("上元", self.report)

    def test_zhifu_zhishi_golden(self):
        self.assertIn("天蓬", self.report)
        self.assertIn("坎一宮", self.report)
        self.assertIn("休門", self.report)

    def test_earth_plate_golden(self):
        # 陽遁一局の地盤: 坎一宮=戊、離九宮=乙
        self.assertIn("| 坎一宮 | 戊 | 天蓬 | 休門 |", self.report)
        self.assertIn("| 離九宮 | 乙 | 天英 | 景門 |", self.report)

    def test_mingli(self):
        # 年干 庚 (金) が命主、本命宮は庚のある震三宮
        self.assertIn("命主", self.report)
        self.assertIn("震三宮", self.report)
        # 六親の表 (坎一宮の戊=土は金を生むため父母)
        self.assertIn("| 坎一宮 | 戊 | 土 | 父母 |", self.report)

    def test_no_unresolved_for_this_chart(self):
        section6 = self.report.split("## 6. 入力の不確実性と判定不能の一覧")[1]
        section6 = section6.split("## 7.")[0]
        self.assertIn("- (なし)", section6)

    def test_out_of_scope_list(self):
        section7 = self.report.split("## 7. 未確定・対象外の一覧")[1]
        self.assertIn("置閏法", section7)
        self.assertIn("飛盤", section7)
        self.assertIn("勾陳・朱雀", section7)


class TestGoldenYichouReport(unittest.TestCase):
    """陽遁一局・乙丑時 (天蓬は離九宮へ、休門は坤二宮へ)。"""

    @classmethod
    def setUpClass(cls):
        chart = build_qimen_plate(_ju_info(), 1, "庚")  # 乙丑時
        cls.report = render_qimen_report(chart)

    def test_zhifu_moves_to_li_palace(self):
        self.assertIn("離九宮", self.report)

    def test_zhishi_moves_to_kun_palace(self):
        self.assertIn("坤二宮", self.report)
        self.assertIn("休門", self.report)


class TestJiaYearReport(unittest.TestCase):
    """年干が甲の場合、本命宮は判定不能として明示される。"""

    @classmethod
    def setUpClass(cls):
        chart = build_qimen_plate(_ju_info(), 0, "甲")  # 甲子時・年干 甲
        cls.report = render_qimen_report(chart)

    def test_life_palace_undetermined_in_mingli_section(self):
        section5 = self.report.split("## 5. 命理レイヤー")[1]
        section5 = section5.split("## 6.")[0]
        self.assertIn("本命宮: 判定不能", section5)
        # 甲は地盤の九干に現れない (六儀に隠れる) ことが理由として出る
        self.assertIn("六儀に隠れる", section5)

    def test_life_palace_listed_in_unresolved_section(self):
        section6 = self.report.split("## 6. 入力の不確実性と判定不能の一覧")[1]
        section6 = section6.split("## 7.")[0]
        self.assertIn("本命宮は判定不能", section6)


class TestBuildReport(unittest.TestCase):
    def test_full_report_from_datetime(self):
        report = build_qimen_report(date(1990, 3, 24), time(10, 30))
        self.assertIn("# 奇門遁甲レポート 1990-03-24 10:30", report)
        for heading in SECTION_HEADINGS:
            self.assertIn(heading, report)

    def test_time_unknown_gives_candidates_report(self):
        report = build_qimen_report(date(1990, 3, 24), None)
        self.assertIn("時刻不明 (候補分析)", report)
        self.assertIn("## 2. 候補盤の一覧 (12 時支)", report)
        # 候補分析は標準方式ではないことが明示される
        self.assertIn("標準方式ではなく", report)
        # 12 時支すべての候補行がある
        for branch in "子丑寅卯辰巳午未申酉戌亥":
            self.assertIn(f"| {branch} |", report)
        # 未確定・対象外の一覧も付く
        self.assertIn("## 3. 未確定・対象外の一覧", report)
        self.assertIn("置閏法", report)

    def test_candidates_report_direct(self):
        report = build_qimen_candidates_report(date(1990, 3, 24))
        self.assertIn("候補分析", report)
        self.assertIn("拆補法", report)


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
        self.assertIn("# 奇門遁甲レポート 1990-03-24 10:30", out)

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
