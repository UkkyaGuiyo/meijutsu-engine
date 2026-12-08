"""L4 v1 構造化レポート (report.py) のテスト。

検証の主眼:
- 既知命式のレポートに必須セクション (1〜7) がすべて含まれる
- 全項目の確度表示 (確定（計算）／候補（流派依存）／判定不能) が含まれる
- 時刻不明時は時柱の行が無く、判定不能一覧に時柱が載る
- 占断の文章を創作していない (吉凶判断の語がレポートに出ない)
- CLI (python -m meijutsu_engine.report) が標準出力にレポートを出す

実行: PYTHONPATH=src python3 -m unittest discover -s tests -v
"""
import subprocess
import sys
import unittest
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from meijutsu_engine.report import build_report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_SECTIONS = [
    "## 1. 入力情報と精度",
    "## 2. 命式",
    "## 3. 五行集計",
    "## 4. 大運・現在の流年",
    "## 5. 神煞の検出結果",
    "## 6. L3 子平理論エンジンの結果",
    "## 7. 判定不能・未確定の一覧",
]


class TestReportKnownChart(unittest.TestCase):
    """既知命式: 1990-02-08 12:00 = 庚午/戊寅/甲辰/庚午 (手照合済み)"""

    @classmethod
    def setUpClass(cls):
        cls.report = build_report(
            date(1990, 2, 8), time(12, 0), sex="male", as_of=date(2026, 12, 6)
        )

    def test_required_sections_present(self):
        for section in REQUIRED_SECTIONS:
            self.assertIn(section, self.report)

    def test_certainty_tags_present(self):
        self.assertIn("確定（計算）", self.report)
        self.assertIn("候補（流派依存）", self.report)
        self.assertIn("判定不能", self.report)

    def test_chart_pillars_shown(self):
        for name in ("庚午", "戊寅", "甲辰"):
            self.assertIn(name, self.report)
        # 命式テーブルに十神・蔵干・十二運・納音の列がある
        for col in ("十神", "蔵干", "十二運", "空亡該当", "納音"):
            self.assertIn(col, self.report)
        self.assertIn("命式（四柱）", self.report)

    def test_input_section_shows_profile_and_backend(self):
        self.assertIn("子時方式", self.report)
        self.assertIn("節気バックエンド", self.report)
        self.assertIn("蔵干プロファイル", self.report)

    def test_element_count_method_named(self):
        self.assertIn("A方式", self.report)
        self.assertIn("旺衰判定ではない", self.report)

    def test_da_yun_and_flow_year_shown(self):
        self.assertIn("順行", self.report)  # 庚=陽年・男 -> 順行
        self.assertIn("現在の流年", self.report)

    def test_shensha_section_has_basis_and_source(self):
        self.assertIn("算出基準", self.report)
        self.assertIn("典拠", self.report)
        self.assertIn("吉凶は付けない", self.report)

    def test_l3_section_shows_candidates_by_method(self):
        # 旺衰は証拠つき候補 (この命式は身強候補・手照合済み)
        self.assertIn("身強候補", self.report)
        self.assertIn("証拠", self.report)
        # 格局候補
        self.assertIn("建禄格", self.report)
        self.assertIn("成立候補", self.report)
        # 用神は方式別に分離されている
        for label in ("扶抑方式", "調候方式", "格局方式"):
            self.assertIn(label, self.report)
        # 干支関係の一覧
        self.assertIn("干支関係の一覧", self.report)

    def test_unknown_section_lists_finalization_items(self):
        """候補止まりの項目が判定不能・未確定の一覧に明示される"""
        sec7 = self.report.split("## 7. 判定不能・未確定の一覧", 1)[1]
        self.assertIn("格局の成格／破格", sec7)
        self.assertIn("用神の最終決定", sec7)
        self.assertIn("旺衰の最終確定", sec7)

    def test_no_fortune_telling_prose(self):
        """占断の文章を創作していない: 吉凶断定の語がレポートに出ない"""
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


class TestReportTimeUnknown(unittest.TestCase):
    """時刻不明: 1990-03-24 (時刻なし) -> 三柱レポート"""

    @classmethod
    def setUpClass(cls):
        cls.report = build_report(
            date(1990, 3, 24), None, sex="female", as_of=date(2026, 12, 6)
        )

    def test_three_pillar(self):
        self.assertIn("命式（三柱）", self.report)
        self.assertIn("出生時刻: 不明", self.report)

    def test_no_hour_pillar_row(self):
        """命式テーブルに時柱の行が無い"""
        sec2 = self.report.split("## 2. 命式", 1)[1].split("## 3.", 1)[0]
        self.assertNotIn("| 時柱 |", sec2)
        self.assertIn("時柱: なし", sec2)

    def test_unknown_section_lists_hour_pillar(self):
        sec7 = self.report.split("## 7. 判定不能・未確定の一覧", 1)[1]
        self.assertIn("時柱", sec7)
        self.assertIn("判定不能", sec7)

    def test_required_sections_still_present(self):
        for section in REQUIRED_SECTIONS:
            self.assertIn(section, self.report)

    def test_da_yun_start_age_marked_approximate(self):
        """時刻不明でも大運は出るが、起運年齢は近似として明示される"""
        self.assertIn("正午を代表値", self.report)


class TestReportNoSex(unittest.TestCase):
    def test_da_yun_unknown_without_sex(self):
        """性別未指定では大運が判定不能として §4 と §7 に明示される"""
        report = build_report(date(1990, 2, 8), time(12, 0), as_of=date(2026, 12, 6))
        sec4 = report.split("## 4. 大運・現在の流年", 1)[1].split("## 5.", 1)[0]
        self.assertIn("判定不能", sec4)
        sec7 = report.split("## 7. 判定不能・未確定の一覧", 1)[1]
        self.assertIn("大運", sec7)
        # 流年は性別なしでも計算できる
        self.assertIn("現在の流年", report)


class TestReportCli(unittest.TestCase):
    def _run_cli(self, *args):
        env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run(
            [sys.executable, "-m", "meijutsu_engine.report", *args],
            capture_output=True, text=True, env=env, cwd=str(ROOT),
        )

    def test_cli_with_time_and_sex(self):
        proc = self._run_cli("1990-02-08", "12:00", "--sex", "male", "--as-of", "2026-12-06")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# 四柱推命 構造化レポート", proc.stdout)
        self.assertIn("命式（四柱）", proc.stdout)

    def test_cli_without_time_is_three_pillar(self):
        proc = self._run_cli("1990-03-24", "--as-of", "2026-12-06")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("命式（三柱）", proc.stdout)
        self.assertIn("判定不能", proc.stdout)

    def test_cli_bad_date_returns_error(self):
        proc = self._run_cli("1990-13-40")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)


if __name__ == "__main__":
    unittest.main()
