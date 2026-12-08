"""数秘術 (Phase 26) の構造化レポートのテスト。

期待値は test_numerology で照合済みの値を使う:
- 1990-03-14 -> ライフパス 9、ピナクル P1=8・P2=6・P3=14/5・P4=4、
  チャレンジ (2, 4, 2, 2)。2026 年のパーソナルイヤー 9
  (E.L.I.S. 調査 #08 §4 の計算例)
- 1975-02-09 + HENRY ELDER -> ライフパス 33/6 (マスター 33 を保持)、
  Expression 6 (Balliett の原著例)
- 1990-09-05 -> ライフパスは個別還元方式で 6、全桁一括方式で 33
  (還元方式の差。調査 #08 §7-2)
- SYDNEY -> 最初の Y が判定保留で候補が併記される (調査 #08 §7-5)
- 旧暦 1986 年 9 月 16 日 -> 1986-10-19 (宿曜調査 #06 の G01)
検証の観点 (他命術のレポートテストと共通):
- 必須セクションと確度表示 (確定／候補／判定不能) がある
- 採用した設定プロファイルがすべて §1 に明示される
- ライフパスは両方式の結果が併記され、採用方式が明示される
- 各数について元の数・還元の過程・マスター該当・カルミックデット
  該当が転記される
- 名前が無い場合は名前由来の数だけが判定不能になる
- 対象日未指定ではパーソナルサイクルを出さず判定不能と明示する
- 旧暦入力では変換の記録 (元の日付と変換後の日付) が残り、変換
  できない場合は生年月日由来の数を出さず理由を明示する
- 数の意味の解釈 (占断 prose) を生成していない
旧暦変換のテストは、天文計算バックエンドが使えない環境では skip する。
"""
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.numerology import (
    LunarBirthDate,
    NameInput,
    convert_lunar_birth_date,
)
from meijutsu_engine.numerology.report import (
    build_numerology_report,
    build_numerology_report_from_lunar,
)

ROOT = Path(__file__).resolve().parent.parent

# 旧暦変換バックエンドが使えるかどうか (変換が確定するかで判定する)
_probe = convert_lunar_birth_date(LunarBirthDate(1986, 9, 16))
SWE_AVAILABLE = _probe.status == "confirmed"
requires_swe = unittest.skipUnless(
    SWE_AVAILABLE, "旧暦変換バックエンドが使えない環境"
)


def _section(report: str, start: str, end: str | None = None) -> str:
    sec = report.split(start, 1)[1]
    if end is not None:
        sec = sec.split(end, 1)[0]
    return sec


class TestNumerologyReportProfile(unittest.TestCase):
    def setUp(self):
        self.report = build_numerology_report(
            date(1990, 3, 14),
            names=[NameInput(role="birth", romanized="HENRY ELDER")],
            as_of=date(2026, 6, 1),
        )

    def test_title_and_sections(self):
        self.assertTrue(self.report.startswith("# 数秘術 構造化レポート"))
        for heading in (
            "## 1. 入力情報と使用プロファイル",
            "## 2. 生年月日由来の数",
            "## 3. 名前由来の数",
            "## 4. 時間軸",
            "## 5. 入力の不確実性と判定不能の一覧",
            "## 6. 未実装・対象外の一覧",
        ):
            self.assertIn(heading, self.report)

    def test_profile_settings_all_listed(self):
        sec = _section(self.report, "## 1.", "## 2.")
        # 採用設定がすべて明示される (調査 #08 §6-1 の設定項目)
        self.assertIn("マスターナンバー（還元を止める数の集合）: 11・22・33", sec)
        self.assertIn("マスター保持の段階: components", sec)
        self.assertIn("カルミックデット（13・14・16・19）の検出範囲: "
                      "final_and_pinnacles", sec)
        self.assertIn("ライフパスの方式（採用）: component", sec)
        self.assertIn("名前の変換表: pythagorean", sec)
        self.assertIn("名前の合計方法: per_part", sec)
        self.assertIn("Y の母音判定: phonetic", sec)
        self.assertIn("パーソナルイヤーの切り替わり: jan1", sec)
        self.assertIn("周期数（パーソナルイヤー等）のマスター保持: しない", sec)

    def test_pythagorean_provenance_note(self):
        # 文字表を古代ピタゴラスの作と断定しない旨が明示される
        self.assertIn("Balliett (1908)", self.report)
        self.assertIn("古代ピタゴラス本人の作とは断定しない", self.report)

    def test_no_undetermined_when_complete(self):
        sec = _section(self.report, "## 5.")
        self.assertIn("判定不能の項目はない", sec)

    def test_out_of_scope_listed(self):
        sec = _section(self.report, "## 6.")
        self.assertIn("ヘブライ文字のゲマトリア", sec)
        self.assertIn("Sepharial", sec)
        self.assertIn("W の母音扱い", sec)
        self.assertIn("数の意味の解釈（占断 prose）", sec)


class TestNumerologyReportBirthNumbers(unittest.TestCase):
    def test_life_path_both_methods_listed(self):
        # 1990-09-05: 個別還元 (採用) で 6、全桁一括で 33/6
        report = build_numerology_report(date(1990, 9, 5))
        sec = _section(report, "### ライフパス", "### バースデー")
        self.assertIn("ライフパス [採用方式（component）]: 6 [確定（計算）]", sec)
        self.assertIn(
            "ライフパス [参考: 採用していない方式（full_digits）]: 33/6"
            " [候補（流派依存）]",
            sec,
        )
        self.assertIn("計算ミスではなく", sec)

    def test_life_path_adopted_full_digits(self):
        cfg = MeijutsuConfig(numerology_life_path_method="full_digits")
        report = build_numerology_report(date(1990, 9, 5), config=cfg)
        sec = _section(report, "### ライフパス", "### バースデー")
        self.assertIn("ライフパス [採用方式（full_digits）]: 33/6", sec)
        self.assertIn("採用していない方式（component）]: 6", sec)

    def test_master_33_detail(self):
        report = build_numerology_report(date(1975, 2, 9))
        sec = _section(report, "### ライフパス", "### バースデー")
        self.assertIn("ライフパス [採用方式（component）]: 33/6", sec)
        # 年の段階でも 22 を保持し、最終で 33 のマスターとして止まる
        self.assertIn("年の還元: 1975 → 22（採用値 22、表記 22/4、"
                      "マスターナンバーとして保持）", sec)
        self.assertIn("マスターナンバー: 該当する（33 で還元を停止した）", sec)
        self.assertIn("数字根: 6", sec)

    def test_birthday_karmic_detail(self):
        # 14 日生まれ: バースデーは 14/5 でカルミックデットを保持する
        report = build_numerology_report(date(1990, 3, 14))
        sec = _section(report, "### バースデー", "## 3.")
        self.assertIn("バースデー（生まれた日のみ）: 14/5", sec)
        self.assertIn("元の数（複合数）: 14", sec)
        self.assertIn("還元の過程: 14 → 5", sec)
        self.assertIn("カルミックデット: 該当する（14", sec)


class TestNumerologyReportNames(unittest.TestCase):
    def test_henry_elder(self):
        report = build_numerology_report(
            date(1975, 2, 9),
            names=[NameInput(
                role="birth",
                romanized="HENRY ELDER",
                original="Henry Elder",
                reading="ヘンリー・エルダー",
                romanization_system="user_supplied",
            )],
        )
        sec = _section(report, "## 3.", "## 4.")
        self.assertIn("役割 birth（出生名（正））", sec)
        self.assertIn("元の名前: Henry Elder", sec)
        self.assertIn("読み: ヘンリー・エルダー", sec)
        self.assertIn("ローマ字表記（計算対象）: HENRY ELDER", sec)
        self.assertIn("ローマ字表記方式: user_supplied", sec)
        # パーツ別集計 (HENRY=34 -> 7、ELDER=26 -> 8)
        self.assertIn("| HENRY | 34 |", sec)
        self.assertIn("| ELDER | 26 |", sec)
        # Balliett の原著例: Expression 6
        self.assertIn("Expression（全文字）: 6 [確定（計算）]", sec)

    def test_no_name_is_undetermined(self):
        report = build_numerology_report(date(1990, 3, 14))
        sec = _section(report, "## 3.", "## 4.")
        self.assertIn("名前由来の数: 判定不能", sec)
        # 生年月日由来の数は返る
        self.assertIn("ライフパス [採用方式（component）]: 9", report)
        unknown = _section(report, "## 5.")
        self.assertIn("名前由来の数（Expression / Soul Urge / Personality）",
                      unknown)

    def test_non_birth_role_is_distinguished(self):
        report = build_numerology_report(
            date(1990, 3, 14),
            names=[NameInput(role="nickname", romanized="SATO")],
        )
        sec = _section(report, "## 3.", "## 4.")
        self.assertIn("役割 nickname（通称）", sec)
        self.assertIn("出生名の数とは区別して保持する", sec)
        unknown = _section(report, "## 5.")
        self.assertIn("出生名（役割 birth）の数", unknown)

    def test_sydney_ambiguous_y_candidates(self):
        report = build_numerology_report(
            date(1990, 3, 14),
            names=[NameInput(role="birth", romanized="SYDNEY")],
        )
        sec = _section(report, "## 3.", "## 4.")
        self.assertIn("Y の判定保留: パーツ 1「SYDNEY」の位置 1 の Y", sec)
        self.assertIn("Soul Urge（母音のみ）の候補"
                      "（Y の判定保留を母音として扱った場合）", sec)
        self.assertIn("Personality（子音のみ）の候補"
                      "（Y の判定保留を母音として扱った場合）", sec)

    def test_name_without_vowels_soul_urge_undetermined(self):
        report = build_numerology_report(
            date(1990, 3, 14),
            names=[NameInput(role="birth", romanized="BCDFG")],
        )
        sec = _section(report, "## 3.", "## 4.")
        self.assertIn("Soul Urge（母音のみ）: 判定不能", sec)
        self.assertIn("soul_urge: 母音が無いため判定不能", sec)
        # Expression は計算できる
        self.assertIn("Expression（全文字）:", sec)
        self.assertNotIn("Expression（全文字）: 判定不能", sec)


class TestNumerologyReportCycles(unittest.TestCase):
    def test_pinnacles_and_challenges(self):
        report = build_numerology_report(date(1990, 3, 14))
        sec = _section(report, "## 4.", "## 5.")
        self.assertIn("構成要素の基礎数（数字根）: 月 = 3／日 = 5／年 = 1", sec)
        self.assertIn("第 1 ピナクルの終了年齢: 36 − ライフパスの基礎数 9"
                      " = 27 歳", sec)
        self.assertIn("| 第1 | 8 | 8 | 8 | 検出なし | 0 歳 〜 27 歳 |", sec)
        self.assertIn("| 第2 | 6 | 6 | 6 | 検出なし | 28 歳 〜 36 歳 |", sec)
        # 第 3 ピナクルは 14/5 でカルミックピナクル
        self.assertIn("| 第3 | 14 | 5 | 14/5 | 該当する（14） |"
                      " 37 歳 〜 45 歳 |", sec)
        self.assertIn("| 第4 | 4 | 4 | 4 | 検出なし |"
                      " 46 歳以降（残りの期間） |", sec)
        self.assertIn("| C1 |", sec)
        self.assertIn("| C3 | ｜C1 − C2｜ | 2 |", sec)

    def test_personal_cycles_with_as_of(self):
        report = build_numerology_report(
            date(1990, 3, 14), as_of=date(2026, 6, 1)
        )
        sec = _section(report, "### パーソナルサイクル", "## 5.")
        self.assertIn("対象日: 2026-06-01", sec)
        self.assertIn("パーソナルイヤー: 9 [確定（計算）]", sec)
        self.assertIn("パーソナルマンス: 6 [確定（計算）]", sec)
        self.assertIn("パーソナルデー: 7 [確定（計算）]", sec)

    def test_personal_cycles_without_as_of(self):
        report = build_numerology_report(date(1990, 3, 14))
        sec = _section(report, "### パーソナルサイクル", "## 5.")
        self.assertIn("判定不能", sec)
        self.assertIn("今日で代用しない", sec)
        unknown = _section(report, "## 5.")
        self.assertIn("パーソナルイヤー／マンス／デー", unknown)

    def test_zero_challenge_kept_without_interpretation(self):
        # 1990-03-14 は C 値に 0 を含まないため、0 を含む日付を使う:
        # 月=日 (例: 3 月 3 日) で C1 = 0
        report = build_numerology_report(date(1990, 3, 3))
        sec = _section(report, "### チャレンジ", "### パーソナルサイクル")
        self.assertIn("| C1 |", sec)
        self.assertIn("0 チャレンジが含まれている", sec)
        self.assertIn("解釈は付けない", sec)


class TestNumerologyReportLunar(unittest.TestCase):
    @requires_swe
    def test_lunar_confirmed(self):
        report = build_numerology_report_from_lunar(
            LunarBirthDate(1986, 9, 16),
            names=[NameInput(
                role="birth", romanized="SATO", original="佐藤",
                reading="さとう", romanization_system="hepburn",
            )],
        )
        self.assertTrue(
            report.startswith("# 数秘術 構造化レポート（旧暦入力）")
        )
        sec = _section(report, "## 2. 旧暦変換の記録", "## 3.")
        self.assertIn("入力された旧暦日付: 1986年9月16日", sec)
        self.assertIn("変換結果: 確定（計算）", sec)
        self.assertIn("変換後のグレゴリオ暦日: 1986-10-19", sec)
        # 変換後の日付で計算されている (1986-10-19 のライフパス)
        self.assertIn("## 3. 生年月日由来の数", report)
        self.assertIn("Expression（全文字）: 1 [確定（計算）]", report)

    def test_lunar_undetermined_keeps_record(self):
        # 旧暦 1986 年 9 月 31 日は存在しない (バックエンドが使える
        # 環境でも変換できない)。使えない環境でも理由つきで判定不能に
        # なるため、このテストはどちらの環境でも成立する
        report = build_numerology_report_from_lunar(
            LunarBirthDate(1986, 9, 31),
            names=[NameInput(role="birth", romanized="SATO")],
        )
        sec = _section(report, "## 2. 旧暦変換の記録", "## 3.")
        self.assertIn("入力された旧暦日付: 1986年9月31日", sec)
        self.assertIn("変換結果: 判定不能", sec)
        self.assertIn("判定不能の理由:", sec)
        # 生年月日由来の数は出さない
        self.assertNotIn("### ライフパス", report)
        self.assertIn("生年月日由来の数（ライフパス・バースデー・"
                      "ピナクル・チャレンジ）とパーソナルサイクル: 判定不能",
                      report)
        # 名前由来の数は生年月日に依存しないため計算される
        self.assertIn("Expression（全文字）: 1 [確定（計算）]", report)
        unknown = _section(report, "## 5.")
        self.assertIn("生年月日由来の数と時間軸すべて", unknown)


class TestNumerologyReportCli(unittest.TestCase):
    def _run_cli(self, *args):
        env = {"PYTHONPATH": str(ROOT / "src"),
               "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run(
            [sys.executable, "-m", "meijutsu_engine.numerology.report",
             *args],
            capture_output=True, text=True, env=env, cwd=str(ROOT),
        )

    def test_cli_basic(self):
        proc = self._run_cli("1975-02-09", "--name", "birth:HENRY ELDER")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("RuntimeWarning", proc.stderr)
        self.assertIn("# 数秘術 構造化レポート", proc.stdout)
        self.assertIn("ライフパス [採用方式（component）]: 33/6", proc.stdout)
        self.assertIn("Expression（全文字）: 6", proc.stdout)

    def test_cli_with_as_of(self):
        proc = self._run_cli("1990-03-14", "--as-of", "2026-06-01")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("パーソナルイヤー: 9", proc.stdout)

    def test_cli_name_with_metadata(self):
        proc = self._run_cli(
            "1990-03-14", "--name",
            "birth:SATO|original=佐藤|reading=さとう|system=hepburn",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("元の名前: 佐藤", proc.stdout)
        self.assertIn("読み: さとう", proc.stdout)
        self.assertIn("ローマ字表記方式: hepburn", proc.stdout)

    @requires_swe
    def test_cli_lunar(self):
        proc = self._run_cli("--lunar-date", "1986-09-16")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("（旧暦入力）", proc.stdout)
        self.assertIn("変換後のグレゴリオ暦日: 1986-10-19", proc.stdout)

    def test_cli_no_date_returns_error(self):
        proc = self._run_cli()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_both_dates_returns_error(self):
        proc = self._run_cli("1990-03-14", "--lunar-date", "1986-09-16")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_bad_date_returns_error(self):
        proc = self._run_cli("1990-13-01")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_bad_as_of_returns_error(self):
        proc = self._run_cli("1990-03-14", "--as-of", "2026-13-01")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_bad_name_returns_error(self):
        proc = self._run_cli("1990-03-14", "--name", "HENRY")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_bad_name_role_returns_error(self):
        proc = self._run_cli("1990-03-14", "--name", "unknown:HENRY")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_lunar_leap_without_lunar_date_returns_error(self):
        proc = self._run_cli("1990-03-14", "--lunar-leap")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)


if __name__ == "__main__":
    unittest.main()
