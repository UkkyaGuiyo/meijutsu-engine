"""インド占星術 (Phase 19) の構造化レポートのテスト。

既知の出生データ 1990-03-24 10:30 (Asia/Tokyo、東京) については
test_vedic / test_vedic_dasha / test_vedic_states / test_vedic_yogas で
照合済みの値を期待値とする:
- サイデリアル太陽: 魚座 9.43 度、ラグナ: 双子座 7.70 度
  (アヤナムシャ Lahiri 約 23.72 度)
- 月: 水瓶座、ナクシャトラはダニシュター第 3 パダ
- 状態: 火星は高揚、水星は減衰かつ燃焼、土星は自宮でヴァルゴッタマ
- ヨーガ: ラージャ・ヨーガ (木星―水星の星座交換)、ダナ・ヨーガ
- チャラカラカ (7 カラカ制): アートマカラカは金星
- ダシャー: 火星マハーダシャー (残量約 2.22 年) から開始し、
  2026-12-06 時点の現行マハーダシャーは土星
検証の観点 (他命術のレポートテストと共通):
- 必須セクション (1〜9) と確度表示 (確定／候補／判定不能) がある
- 主要項目 (サイデリアル太陽のサイン・ラグナ・ダシャー表) が転記される
- 使用した暦の内訳 (ファイル／Moshier の別) が §1 に必ず出る
- 基準日未指定では現在のダシャーを出さず判定不能と明示する
- 時刻不明モードではラグナが判定不能と明示され、月のナクシャトラ
  候補とダシャー開始惑星の候補が併記される
- 占断の文章を創作していない (吉凶断定の語がレポートに出ない)
pyswisseph が無い環境では、天体計算を要するテストは skip する。
"""
import subprocess
import sys
import unittest
from datetime import date, datetime
from pathlib import Path

from meijutsu_engine.vedic import (
    EphemerisUnavailableError,
    SiderealEphemerisAdapter,
    build_vedic_report,
    build_vedic_time_unknown_report,
)

try:
    SiderealEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

ROOT = Path(__file__).resolve().parent.parent
TOKYO = (35.6762, 139.6503)
BIRTH = datetime(1990, 3, 24, 10, 30)


def _section(report: str, start: str, end: str | None = None) -> str:
    sec = report.split(start, 1)[1]
    if end is not None:
        sec = sec.split(end, 1)[0]
    return sec


@requires_swe
class TestVedicReportGolden(unittest.TestCase):
    """1990-03-24 10:30・Asia/Tokyo・東京 のレポート (基準日なし)。"""

    def setUp(self):
        self.report = build_vedic_report(BIRTH, "Asia/Tokyo", *TOKYO)

    def test_required_sections_present(self):
        self.assertIn("# インド占星術 構造化レポート", self.report)
        for i in range(1, 10):
            self.assertIn(f"## {i}. ", self.report)

    def test_certainty_tags_present(self):
        self.assertIn("確定（計算）", self.report)
        self.assertIn("候補（流派依存）", self.report)
        self.assertIn("判定不能", self.report)

    def test_input_section(self):
        sec1 = _section(self.report, "## 1. ", "## 2. ")
        self.assertIn("1990-03-24 10:30", sec1)
        self.assertIn("Asia/Tokyo", sec1)
        # UTC 変換 (10:30 JST = 01:30 UTC)
        self.assertIn("1990-03-24 01:30 UTC", sec1)
        self.assertIn("緯度 35.6762", sec1)
        self.assertIn("経度 139.6503", sec1)
        # 使用した設定: アヤナムシャとその値・ノード種別・按分方式・1 年の定義
        self.assertIn("Lahiri", sec1)
        self.assertIn("23.72", sec1)
        self.assertIn("平均ノード", sec1)
        self.assertIn("ホールサイン", sec1)
        self.assertIn("角度比例法", sec1)
        self.assertIn("365.25", sec1)

    def test_ephemeris_breakdown_shows_file_use(self):
        # 1800〜2399 年は同梱ファイルの対象範囲: 全グラハがファイル使用で、
        # Moshier 暦へのフォールバックは起きていないことが明示される
        sec1 = _section(self.report, "## 1. ", "## 2. ")
        self.assertIn("Swiss Ephemeris ファイル", sec1)
        self.assertNotIn("Moshier", sec1)

    def test_graha_table(self):
        sec2 = _section(self.report, "## 2. ", "## 3. ")
        sun_row = [ln for ln in sec2.splitlines() if ln.startswith("| 太陽 |")][0]
        self.assertIn("魚座 9°", sun_row)          # サイデリアル太陽は魚座
        self.assertIn("第10ハウス", sun_row)
        moon_row = [ln for ln in sec2.splitlines() if ln.startswith("| 月 |")][0]
        self.assertIn("水瓶座", moon_row)
        self.assertIn("ダニシュター", moon_row)
        self.assertIn("第3パダ", moon_row)
        mars_row = [ln for ln in sec2.splitlines() if ln.startswith("| 火星 |")][0]
        self.assertIn("高揚（ウッチャ）", mars_row)
        mercury_row = [ln for ln in sec2.splitlines() if ln.startswith("| 水星 |")][0]
        self.assertIn("減衰（ニーチャ）", mercury_row)
        self.assertIn("燃焼: 該当", mercury_row)
        saturn_row = [ln for ln in sec2.splitlines() if ln.startswith("| 土星 |")][0]
        self.assertIn("自宮（スワクシェートラ）", saturn_row)
        rahu_row = [ln for ln in sec2.splitlines() if ln.startswith("| ラーフ |")][0]
        self.assertIn("対象外", rahu_row)

    def test_lagna_and_houses(self):
        sec3 = _section(self.report, "## 3. ", "## 4. ")
        self.assertIn("双子座 7°", sec3)            # ラグナは双子座
        self.assertIn("アールドラー", sec3)        # ラグナのナクシャトラ
        first_house = [
            ln for ln in sec3.splitlines() if ln.startswith("| 第1ハウス |")
        ][0]
        self.assertIn("双子座", first_house)
        self.assertIn("水星", first_house)          # 第 1 ハウスの支配星

    def test_varga_section(self):
        sec4 = _section(self.report, "## 4. ", "## 5. ")
        self.assertIn("D9（ナヴァムシャ）", sec4)
        self.assertIn("D9 ラグナ: 射手座", sec4)
        self.assertIn("D10（ダシャムシャ）", sec4)
        self.assertIn("D10 ラグナ: 獅子座", sec4)
        # 土星は D1・D9 ともに山羊座でヴァルゴッタマ
        self.assertIn("ヴァルゴッタマ（D1 と D9 で同じサイン）: 土星", sec4)

    def test_drishti_section(self):
        sec5 = _section(self.report, "## 5. ", "## 6. ")
        mars_row = [ln for ln in sec5.splitlines() if ln.startswith("| 火星 |")][0]
        # 火星の特殊アスペクト (4・7・8 番目): 山羊座から牡羊・蟹・獅子
        self.assertIn("牡羊座・蟹座・獅子座", mars_row)
        rahu_row = [ln for ln in sec5.splitlines() if ln.startswith("| ラーフ |")][0]
        self.assertIn("アスペクトしない", rahu_row)

    def test_yoga_section(self):
        sec6 = _section(self.report, "## 6. ", "## 7. ")
        self.assertIn("ラージャ・ヨーガ", sec6)
        self.assertIn("星座交換（相互受容）", sec6)
        self.assertIn("ダナ・ヨーガ", sec6)

    def test_karaka_section(self):
        sec7 = _section(self.report, "## 7. ", "## 8. ")
        aka_row = [
            ln for ln in sec7.splitlines() if ln.startswith("| アートマカラカ |")
        ][0]
        self.assertIn("金星", aka_row)              # サイン内度数が最大

    def test_dasha_section(self):
        sec8 = _section(self.report, "## 8. ", "## 9. ")
        self.assertIn("ダニシュター", sec8)
        self.assertIn("火星・マハーダシャーから", sec8)
        self.assertIn("残量: 2.22 年", sec8)
        first_row = [
            ln for ln in sec8.splitlines() if ln.startswith("| 1 |")
        ][0]
        self.assertIn("火星", first_row)
        self.assertIn("1990-03-24", first_row)
        # マハーダシャーは 120 年分を覆う列 (10 期間) になる
        rows = [
            ln for ln in sec8.splitlines()
            if ln.startswith("| ") and ln[2].isdigit()
        ]
        self.assertEqual(len(rows), 10)

    def test_current_dasha_unknown_without_as_of(self):
        # 基準日未指定では現在のダシャーを出さず、判定不能として明示する
        sec8 = _section(self.report, "## 8. ", "## 9. ")
        self.assertIn("現在のダシャー階層: 判定不能", sec8)
        sec9 = _section(self.report, "## 9. ")
        self.assertIn("現在のダシャー階層", sec9)

    def test_unknown_section(self):
        sec9 = _section(self.report, "## 9. ")
        self.assertIn("シャドバラ", sec9)
        self.assertIn("Rashi Drishti", sec9)
        self.assertIn("D20・D40・D45・D60", sec9)

    def test_no_fortune_telling_prose(self):
        """占断の文章を創作していない: 吉凶断定の語がレポートに出ない"""
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


@requires_swe
class TestVedicReportAsOf(unittest.TestCase):
    """基準日を指定した場合の現行ダシャー階層。"""

    def setUp(self):
        self.report = build_vedic_report(
            BIRTH, "Asia/Tokyo", *TOKYO, as_of=date(2026, 12, 6)
        )

    def test_as_of_in_input_section(self):
        sec1 = _section(self.report, "## 1. ", "## 2. ")
        self.assertIn("判定基準日（現在のダシャーの基準）: 2026-12-06", sec1)

    def test_current_dasha_chain(self):
        sec8 = _section(self.report, "## 8. ", "## 9. ")
        # 2026-12-06 時点の現行マハーダシャーは土星 (Phase 18 で照合済み)
        self.assertIn("マハーダシャー: 土星", sec8)
        self.assertIn("アンタルダシャー: ", sec8)
        self.assertIn("プラティヤンタルダシャー: ", sec8)
        self.assertNotIn("現在のダシャー階層: 判定不能", sec8)

    def test_current_dasha_not_in_unknown_section(self):
        sec9 = _section(self.report, "## 9. ")
        self.assertNotIn("現在のダシャー階層", sec9)


@requires_swe
class TestVedicTimeUnknownReport(unittest.TestCase):
    """1990-03-24 (月がサインとナクシャトラを跨ぐ日) の時刻不明レポート。"""

    def setUp(self):
        self.report = build_vedic_time_unknown_report(
            date(1990, 3, 24), "Asia/Tokyo", *TOKYO
        )

    def test_required_sections_present(self):
        self.assertIn("# インド占星術 構造化レポート（出生時刻不明）", self.report)
        for i in range(1, 10):
            self.assertIn(f"## {i}. ", self.report)

    def test_input_section(self):
        sec1 = _section(self.report, "## 1. ", "## 2. ")
        self.assertIn("生年月日: 1990-03-24", sec1)
        self.assertIn("出生時刻: 不明", sec1)
        self.assertIn("Lahiri", sec1)
        self.assertIn("平均ノード", sec1)

    def test_lagna_is_unknown(self):
        sec3 = _section(self.report, "## 3. ", "## 4. ")
        self.assertIn("ラグナ・ハウス・各ハウスの支配星: 判定不能", sec3)
        # この日は月がサインを跨ぐためチャンドラ・ラグナも確定しない
        self.assertIn("チャンドラ・ラグナ: 判定不能", sec3)

    def test_moon_candidates_listed(self):
        sec2 = _section(self.report, "## 2. ", "## 3. ")
        moon_row = [ln for ln in sec2.splitlines() if ln.startswith("| 月 |")][0]
        self.assertIn("山羊座・水瓶座", moon_row)
        self.assertIn("判定不能（候補併記）", moon_row)
        # 月のナクシャトラ候補 (ダニシュター・シャタビシャー) を併記する
        self.assertIn("月のナクシャトラ候補", sec2)
        self.assertIn("ダニシュター", sec2)
        self.assertIn("シャタビシャー", sec2)
        # 太陽のサインはこの日 1 日を通して確定する
        sun_row = [ln for ln in sec2.splitlines() if ln.startswith("| 太陽 |")][0]
        self.assertIn("魚座", sun_row)
        self.assertIn("確定", sun_row)

    def test_dasha_candidates_listed(self):
        sec8 = _section(self.report, "## 8. ", "## 9. ")
        # 開始惑星の候補 (ダニシュター→火星、シャタビシャー→ラーフ) を併記
        self.assertIn("ダシャー開始惑星の候補", sec8)
        self.assertIn("ダニシュター → 火星", sec8)
        self.assertIn("シャタビシャー → ラーフ", sec8)
        # 期間は出さない
        self.assertIn("現在のダシャー階層: 判定不能", sec8)
        self.assertNotIn("マハーダシャー |", sec8)

    def test_unknown_section(self):
        sec9 = _section(self.report, "## 9. ")
        self.assertIn("ラグナ・ハウス・ハウス支配星", sec9)
        self.assertIn("ダシャーの残量・期間・現在の階層", sec9)
        self.assertIn("チャンドラ・ラグナ（代替ラグナ）", sec9)

    def test_no_fortune_telling_prose(self):
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


@requires_swe
class TestVedicTimeUnknownCertainMoon(unittest.TestCase):
    """1990-04-06 (月のナクシャトラが 1 日を通して確定する日)。"""

    def setUp(self):
        self.report = build_vedic_time_unknown_report(
            date(1990, 4, 6), "Asia/Tokyo", *TOKYO
        )

    def test_starting_lord_is_determined(self):
        sec2 = _section(self.report, "## 2. ", "## 3. ")
        # 月のナクシャトラはマガーで確定する
        self.assertIn("月のナクシャトラ: マガー", sec2)
        sec8 = _section(self.report, "## 8. ", "## 9. ")
        # 開始惑星はケートゥで確定するが、期間は出さない
        self.assertIn("ダシャー開始惑星: ケートゥ", sec8)
        self.assertIn("現在のダシャー階層: 判定不能", sec8)


class TestVedicReportCli(unittest.TestCase):
    def _run_cli(self, *args):
        env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run(
            [sys.executable, "-m", "meijutsu_engine.vedic.report", *args],
            capture_output=True, text=True, env=env, cwd=str(ROOT),
        )

    @requires_swe
    def test_cli_natal(self):
        proc = self._run_cli(
            "1990-03-24", "10:30", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# インド占星術 構造化レポート", proc.stdout)
        self.assertIn("魚座", proc.stdout)
        self.assertIn("## 8. ヴィムショッタリ・ダシャー", proc.stdout)

    @requires_swe
    def test_cli_natal_with_as_of(self):
        proc = self._run_cli(
            "1990-03-24", "10:30", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503", "--as-of", "2026-12-06",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("マハーダシャー: 土星", proc.stdout)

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

    def test_cli_bad_as_of_returns_error(self):
        proc = self._run_cli(
            "1990-03-24", "10:30", "--tz", "Asia/Tokyo",
            "--lat", "35.6762", "--lon", "139.6503", "--as-of", "2026-13-06",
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
