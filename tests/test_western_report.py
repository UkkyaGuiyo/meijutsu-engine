"""西洋占星術 (Phase 16) の構造化レポートのテスト。

既知の出生データ 1990-03-24 10:30 (Asia/Tokyo、東京) については
test_western で照合済みの値を期待値とする:
- 太陽: 牡羊座 3.15°、木星: 蟹座 2.00°、ASC: 蟹座 91.43°、MC: 魚座 342.02°
- 太陽-木星 スクエア (オーブ 1.15°)、Tスクエア (頂点=太陽)
- セクトは昼、パート・オブ・フォーチュンは牡牛座
- ディグニティ: 太陽・木星はエグザルテーション、土星はドミサイル、
  水星はコンバスト (太陽との離角 5.00°)
検証の観点 (四柱推命側 test_report・紫微斗数側 test_ziwei_report・
算命学側 test_sanmei_report と共通):
- 必須セクション (1〜8) と確度表示 (確定／候補／判定不能) がある
- 主要項目 (太陽のサイン・ASC・成立アスペクト・ディグニティ) が転記される
- 使用した暦の内訳 (ファイル／Moshier の別) が §1 に必ず出る
- 時刻不明モードでは ASC・ハウス系が判定不能と明示され、範囲情報が出る
- 占断の文章を創作していない (吉凶断定の語がレポートに出ない)
pyswisseph が無い環境では、天体計算を要するテストは skip する。
"""
import subprocess
import sys
import unittest
from datetime import date, datetime
from pathlib import Path

from meijutsu_engine.western import (
    EphemerisUnavailableError,
    SwissEphemerisAdapter,
    build_western_report,
    build_western_time_unknown_report,
)

try:
    SwissEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

ROOT = Path(__file__).resolve().parent.parent
TOKYO = (35.6762, 139.6503)


@requires_swe
class TestWesternReportGolden(unittest.TestCase):
    """1990-03-24 10:30・Asia/Tokyo・東京 のレポート。"""

    def setUp(self):
        self.report = build_western_report(
            datetime(1990, 3, 24, 10, 30), "Asia/Tokyo", *TOKYO
        )

    def test_required_sections_present(self):
        self.assertIn("# 西洋占星術 構造化レポート", self.report)
        for i in range(1, 9):
            self.assertIn(f"## {i}. ", self.report)

    def test_certainty_tags_present(self):
        self.assertIn("確定（計算）", self.report)
        self.assertIn("候補（流派依存）", self.report)
        self.assertIn("判定不能", self.report)

    def test_input_section(self):
        sec1 = self.report.split("## 2. ", 1)[0]
        self.assertIn("1990-03-24 10:30", sec1)
        self.assertIn("Asia/Tokyo", sec1)
        # UTC 変換 (10:30 JST = 01:30 UTC)
        self.assertIn("1990-03-24 01:30 UTC", sec1)
        self.assertIn("緯度 35.6762", sec1)
        self.assertIn("経度 139.6503", sec1)
        # 使用した設定
        self.assertIn("トロピカル", sec1)
        self.assertIn("placidus", sec1)
        self.assertIn("standard", sec1)
        self.assertIn("真ノード", sec1)

    def test_ephemeris_breakdown_shows_file_use(self):
        # 1800〜2399 年は同梱ファイルの対象範囲: 全天体がファイル使用で、
        # Moshier 暦へのフォールバックは起きていないことが明示される
        sec1 = self.report.split("## 2. ", 1)[0]
        self.assertIn("Swiss Ephemeris ファイル", sec1)
        self.assertIn("太陽", sec1)
        self.assertNotIn("Moshier", self.report)

    def test_body_table(self):
        sec2 = self.report.split("## 2. ", 1)[1].split("## 3. ", 1)[0]
        # 太陽のサイン (牡羊座) と度数
        self.assertIn("太陽 | 牡羊座 3°09′", sec2)
        self.assertIn("木星 | 蟹座 2°00′", sec2)
        # 冥王星は逆行
        pluto_row = [ln for ln in sec2.splitlines() if ln.startswith("| 冥王星")][0]
        self.assertIn("逆行", pluto_row)
        # ノードも天体表に含まれる
        self.assertIn("月北ノード", sec2)
        self.assertIn("月南ノード", sec2)

    def test_angles_and_cusps(self):
        sec3 = self.report.split("## 3. ", 1)[1].split("## 4. ", 1)[0]
        self.assertIn("ASC（アセンダント）: 蟹座", sec3)
        self.assertIn("MC（ミディアム・コエリ）: 魚座", sec3)
        self.assertIn("フォールバックなし", sec3)
        cusp_rows = [
            ln for ln in sec3.splitlines()
            if ln.startswith("| 第") and "ハウス" in ln
        ]
        self.assertEqual(len(cusp_rows), 12)

    def test_aspects_present(self):
        sec4 = self.report.split("## 4. ", 1)[1].split("## 5. ", 1)[0]
        # 照合済みの成立アスペクト: 太陽-木星 スクエア (オーブ 1.15°)
        self.assertIn("| 太陽 | 木星 | スクエア | 90° | 1.15°", sec4)
        self.assertIn("分離（セパレーション）", sec4)

    def test_patterns_present(self):
        sec5 = self.report.split("## 5. ", 1)[1].split("## 6. ", 1)[0]
        self.assertIn("Tスクエア", sec5)
        self.assertIn("太陽", sec5)  # 頂点天体

    def test_dignities(self):
        sec6 = self.report.split("## 6. ", 1)[1].split("## 7. ", 1)[0]
        sun_row = [ln for ln in sec6.splitlines() if ln.startswith("| 太陽")][0]
        self.assertIn("エグザルテーション（高揚）", sun_row)
        saturn_row = [ln for ln in sec6.splitlines() if ln.startswith("| 土星")][0]
        self.assertIn("ドミサイル（支配）", saturn_row)
        # 水星は太陽との離角 5.00° でコンバスト (古典7天体)
        mercury_row = [ln for ln in sec6.splitlines() if ln.startswith("| 水星")][0]
        self.assertIn("コンバスト", mercury_row)
        # 外惑星の太陽との関係は対象外
        uranus_row = [ln for ln in sec6.splitlines() if ln.startswith("| 天王星")][0]
        self.assertIn("対象外（古典7天体のみ判定）", uranus_row)
        # スコア化しないことの明示
        self.assertIn("スコアには集約しない", sec6)

    def test_sect_and_part_of_fortune(self):
        sec7 = self.report.split("## 7. ", 1)[1].split("## 8. ", 1)[0]
        self.assertIn("昼生まれ（day）", sec7)
        self.assertIn("パート・オブ・フォーチュン: 牡牛座", sec7)
        self.assertIn("ASC + 月 − 太陽", sec7)

    def test_unknown_section(self):
        sec8 = self.report.split("## 8. ", 1)[1]
        self.assertIn("留（ステーション）の判定", sec8)
        self.assertIn("サイデリアル黄道（アヤナムシャ）", sec8)

    def test_no_fortune_telling_prose(self):
        """占断の文章を創作していない: 吉凶断定の語がレポートに出ない"""
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


@requires_swe
class TestWesternReportHouseFallback(unittest.TestCase):
    def test_fallback_is_disclosed(self):
        # トロムソ (北緯 69.68) ではプラシーダスが計算できず、
        # フォールバックの事実と理由が §3 に明示される
        report = build_western_report(
            datetime(2000, 6, 1, 12, 0), "Europe/Oslo", 69.68, 18.96
        )
        sec3 = report.split("## 3. ", 1)[1].split("## 4. ", 1)[0]
        self.assertIn("フォールバック", sec3)
        self.assertIn("porphyry", sec3)
        sec1 = report.split("## 2. ", 1)[0]
        self.assertIn("実効=porphyry", sec1)


@requires_swe
class TestWesternTimeUnknownReport(unittest.TestCase):
    """1990-03-24・時刻不明・Asia/Tokyo・東京 のレポート。"""

    def setUp(self):
        self.report = build_western_time_unknown_report(
            date(1990, 3, 24), "Asia/Tokyo", *TOKYO
        )

    def test_required_sections_present(self):
        self.assertIn("# 西洋占星術 構造化レポート（出生時刻不明）", self.report)
        for i in range(1, 9):
            self.assertIn(f"## {i}. ", self.report)

    def test_time_unknown_is_explicit(self):
        sec1 = self.report.split("## 2. ", 1)[0]
        self.assertIn("出生時刻: 不明", sec1)
        self.assertIn("代表時刻での代用はしていない", sec1)
        # 使用した暦の内訳も時刻不明レポートで表示される
        self.assertIn("Swiss Ephemeris ファイル", sec1)

    def test_day_range_table(self):
        sec2 = self.report.split("## 2. ", 1)[1].split("## 3. ", 1)[0]
        # 太陽は1日を通して牡羊座で確定
        sun_row = [ln for ln in sec2.splitlines() if ln.startswith("| 太陽")][0]
        self.assertIn("牡羊座", sun_row)
        self.assertIn("確定", sun_row)
        # 月は水瓶座・魚座の候補併記で、サインは判定不能
        moon_row = [ln for ln in sec2.splitlines() if ln.startswith("| 月 |")][0]
        self.assertIn("水瓶座・魚座", moon_row)
        self.assertIn("判定不能（候補併記）", moon_row)

    def test_angles_are_unknown(self):
        sec3 = self.report.split("## 3. ", 1)[1].split("## 4. ", 1)[0]
        self.assertIn("判定不能", sec3)
        # ASC の度数が作られていない (カスプ表が出ない)
        self.assertNotIn("カスプ（サイン・度数）", sec3)

    def test_aspects_and_patterns_are_unknown(self):
        sec4 = self.report.split("## 4. ", 1)[1].split("## 5. ", 1)[0]
        self.assertIn("判定不能", sec4)
        sec5 = self.report.split("## 5. ", 1)[1].split("## 6. ", 1)[0]
        self.assertIn("判定不能", sec5)

    def test_dignity_partial(self):
        sec6 = self.report.split("## 6. ", 1)[1].split("## 7. ", 1)[0]
        # サイン確定の太陽は基本ディグニティ (高揚) が転記される
        sun_row = [ln for ln in sec6.splitlines() if ln.startswith("| 太陽")][0]
        self.assertIn("エグザルテーション（高揚）", sun_row)
        # サイン未確定の月は判定不能
        moon_row = [ln for ln in sec6.splitlines() if ln.startswith("| 月 |")][0]
        self.assertIn("判定不能", moon_row)

    def test_sect_and_pof_are_unknown(self):
        sec7 = self.report.split("## 7. ", 1)[1].split("## 8. ", 1)[0]
        self.assertIn("セクト: 判定不能", sec7)
        self.assertIn("パート・オブ・フォーチュン: 判定不能", sec7)

    def test_unknown_section_lists_angles(self):
        sec8 = self.report.split("## 8. ", 1)[1]
        self.assertIn("ASC・MC・ハウスカスプ・ハウス所属", sec8)
        self.assertIn("セクト（昼生まれ／夜生まれ）", sec8)
        self.assertIn("パート・オブ・フォーチュン", sec8)

    def test_no_fortune_telling_prose(self):
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


class TestWesternReportCli(unittest.TestCase):
    def _run_cli(self, *args):
        env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run(
            [sys.executable, "-m", "meijutsu_engine.western.report", *args],
            capture_output=True, text=True, env=env, cwd=str(ROOT),
        )

    @requires_swe
    def test_cli_natal(self):
        proc = self._run_cli(
            "1990-03-24", "10:30", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# 西洋占星術 構造化レポート", proc.stdout)
        self.assertIn("牡羊座", proc.stdout)
        self.assertIn("## 3. アングルとハウスカスプ", proc.stdout)

    @requires_swe
    def test_cli_time_unknown(self):
        proc = self._run_cli(
            "1990-03-24", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503", "--time-unknown",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("（出生時刻不明）", proc.stdout)
        self.assertIn("判定不能", proc.stdout)

    def test_cli_bad_date_returns_error(self):
        proc = self._run_cli(
            "1990-13-40", "10:30", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503",
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_bad_time_returns_error(self):
        proc = self._run_cli(
            "1990-03-24", "25:99", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503",
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_missing_time_returns_error(self):
        proc = self._run_cli(
            "1990-03-24", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503",
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_time_unknown_with_time_returns_error(self):
        proc = self._run_cli(
            "1990-03-24", "10:30", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503", "--time-unknown",
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_missing_required_option_returns_error(self):
        # --tz は必須 (argparse が終了コード 2 で拒否する)
        proc = self._run_cli("1990-03-24", "10:30", "--lat", "35.0", "--lon", "139.0")
        self.assertEqual(proc.returncode, 2)

    @requires_swe
    def test_cli_unknown_timezone_returns_error(self):
        proc = self._run_cli(
            "1990-03-24", "10:30", "--tz", "Nowhere/Such_Place",
            "--lat", "35.6762", "--lon", "139.6503",
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("計算エラー", proc.stderr)


if __name__ == "__main__":
    unittest.main()
