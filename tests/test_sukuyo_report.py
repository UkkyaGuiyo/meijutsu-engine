"""宿曜占星術 (Phase 21) の構造化レポートのテスト。

期待値は test_sukuyo で照合済みの値を使う:
- G01: 1986-10-19 -> 旧暦 9月16日・本命宿は畢宿
  (月初宿は 9月 = 氐 index 13、(13 + 16 - 1) mod 27 = 1 = 畢)
- G03: 2017-06-24 -> 閏5月1日・本命宿は参宿 (閏月の月初宿は現代の慣行)
- 1990-03-24: 旧暦方式では奎宿、月位置方式 (10:30 東京) では虚宿。
  時刻不明では月位置方式の候補は (虚, 危)
- 暦種別不明の 1986-10-19: 新暦解釈では畢宿、旧暦解釈では柳宿
- 日運の例: 2026-06-23 は旧暦 5月9日・日宿は角宿。5月の朔日は月曜で
  凌犯期間は 9〜30 日。本命宿=觜 からは角が事宿 (オフセット 9) に
  重なるため注意日になる。本命宿=畢 からは角までの距離 10 で三九の
  分類は栄、六害宿とは重ならない
検証の観点 (他命術のレポートテストと共通):
- 必須セクションと確度表示 (確定／候補／判定不能) がある
- 旧暦変換の内訳 (朔日・月の長さ・閏月・再構成方式) が転記される
- 本命宿の計算過程 (月初宿と式) が転記される
- 三九の全 27 宿分類表と六害宿 6 位置が転記される
- 対象日未指定では日運・七曜の吉凶日・凌犯期間を出さず判定不能と明示する
- 凌犯期間には現代方式である旨の出典区分が必ず付く
- 月位置方式は出生時刻が提供された場合のみ併記され、食い違いが記録される
- 時刻不明モードでは旧暦方式の本命宿が確定し、月位置方式は候補を併記する
- 暦種別不明モードでは両解釈の候補を併記し、本命宿を確定させない
- 占断の文章を創作していない (吉凶断定の語がレポートに出ない)
pyswisseph が無い環境では、天文計算を要するテストは skip する。
"""
import subprocess
import sys
import unittest
from datetime import date, datetime
from pathlib import Path

from meijutsu_engine.sukuyo import (
    EphemerisUnavailableError,
    LunisolarCalendar,
    build_sukuyo_ambiguous_date_report,
    build_sukuyo_report,
    build_sukuyo_time_unknown_report,
)
from meijutsu_engine.sukuyo.constants import MANSIONS

try:
    LunisolarCalendar()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

ROOT = Path(__file__).resolve().parent.parent
G01 = date(1986, 10, 19)  # 本命宿 = 畢宿


def _section(report: str, start: str, end: str | None = None) -> str:
    sec = report.split(start, 1)[1]
    if end is not None:
        sec = sec.split(end, 1)[0]
    return sec


@requires_swe
class TestSukuyoReportGolden(unittest.TestCase):
    """G01 (1986-10-19・本命宿は畢宿) のレポート (対象日なし)。"""

    def setUp(self):
        self.report = build_sukuyo_report(G01)

    def test_required_sections_present(self):
        self.assertIn("# 宿曜占星術 構造化レポート", self.report)
        for i in range(1, 11):
            self.assertIn(f"## {i}. ", self.report)

    def test_certainty_tags_present(self):
        self.assertIn("確定（計算）", self.report)
        self.assertIn("候補（流派依存）", self.report)
        self.assertIn("判定不能", self.report)

    def test_input_section(self):
        sec1 = _section(self.report, "## 1. ", "## 2. ")
        self.assertIn("1986-10-19", sec1)
        self.assertIn("jp27_standard", sec1)
        self.assertIn("国立天文台の配当表", sec1)
        # 距離区分は現代の鑑定方式である旨が明記される
        self.assertIn("原典の確定規則ではない", sec1)

    def test_conversion_section(self):
        sec2 = _section(self.report, "## 2. ", "## 3. ")
        self.assertIn("1986年9月16日", sec2)
        self.assertIn("閏月: 該当しない", sec2)
        self.assertIn("その月の朔日", sec2)
        self.assertIn("その月の長さ", sec2)

    def test_honmyo_section(self):
        sec3 = _section(self.report, "## 3. ", "## 4. ")
        # 月初宿 (9月 = 氐 index 13) と計算過程が転記される
        self.assertIn("氐宿（index 13", sec3)
        self.assertIn("(月初宿 index 13 + 旧暦日 16 − 1) mod 27 = 1", sec3)
        self.assertIn("本命宿: 畢宿（index 1）", sec3)

    def test_sanku_table_covers_all_27(self):
        sec4 = _section(self.report, "## 4. ", "## 5. ")
        rows = [ln for ln in sec4.splitlines() if ln.startswith("| ")
                and not ln.startswith("| 距離") and not ln.startswith("|-")]
        self.assertEqual(len(rows), 27)
        # 畢を起点とする提示例: 觜=栄・参=衰・井=安
        self.assertIn("| 1 | 觜宿 | 栄 |", sec4)
        self.assertIn("| 2 | 参宿 | 衰 |", sec4)
        self.assertIn("| 3 | 井宿 | 安 |", sec4)
        # 特殊位置: d=0 は命、d=9 は業、d=18 は胎で距離区分なし
        self.assertIn("| 0 | 畢宿 | 命 | −（区分なし） |", sec4)
        self.assertIn("| 9 | 軫宿 | 業 | −（区分なし） |", sec4)
        self.assertIn("| 18 | 女宿 | 胎 | −（区分なし） |", sec4)

    def test_rokuhai_section(self):
        sec5 = _section(self.report, "## 5. ", "## 6. ")
        # 畢 (index 1) からの 6 位置
        for name, offset, mansion in (
            ("命宿", 0, "畢"), ("意宿", 3, "井"), ("事宿", 9, "軫"),
            ("克宿", 12, "氐"), ("聚宿", 15, "尾"), ("同宿", 19, "虚"),
        ):
            self.assertIn(f"| {name} | {offset} | {mansion}宿 |", sec5)
        # 古典の六害判定は行わない旨
        self.assertIn("七曜が犯す", sec5)

    def test_daily_sections_unknown_without_as_of(self):
        for start, end in (("## 6. ", "## 7. "), ("## 7. ", "## 8. "),
                           ("## 8. ", "## 9. ")):
            sec = _section(self.report, start, end)
            self.assertIn("判定不能", sec)
            self.assertIn("--as-of", sec)
        # 今日で代用しない旨が §6 に明記される
        self.assertIn("今日で代用しない", _section(self.report, "## 6. ", "## 7. "))

    def test_ryohan_provenance_always_shown(self):
        sec8 = _section(self.report, "## 8. ", "## 9. ")
        self.assertIn("出典区分", sec8)
        self.assertIn("現代方式", sec8)
        self.assertIn("宿曜経", sec8)

    def test_moon_position_not_included_without_birth_time(self):
        sec9 = _section(self.report, "## 9. ", "## 10. ")
        self.assertIn("併記しない", sec9)
        sec10 = _section(self.report, "## 10. ")
        self.assertIn("月位置方式による本命宿の併記", sec10)

    def test_unknown_section_lists_unimplemented(self):
        sec10 = _section(self.report, "## 10. ")
        self.assertIn("28 宿方式", sec10)
        self.assertIn("歴史的宿曜道の完全再現", sec10)
        self.assertIn("古典の六害判定", sec10)
        self.assertIn("占断の文章", sec10)

    def test_no_fortune_telling_prose(self):
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


@requires_swe
class TestSukuyoReportWithAsOf(unittest.TestCase):
    """対象日 2026-06-23 (旧暦 5月9日・日宿は角宿) を指定したレポート。"""

    AS_OF = date(2026, 6, 23)

    def test_daily_fortune_for_bi(self):
        report = build_sukuyo_report(G01, as_of=self.AS_OF)
        sec6 = _section(report, "## 6. ", "## 7. ")
        self.assertIn("2026-06-23", sec6)
        self.assertIn("日宿: 角宿（index 11）", sec6)
        # 畢 -> 角 は距離 10 で分類は栄
        self.assertIn("栄（距離 d = 10", sec6)
        # 畢の六害宿とは重ならない
        self.assertIn("六害宿との重なり: 該当しない", sec6)

    def test_day_types_for_as_of(self):
        report = build_sukuyo_report(G01, as_of=self.AS_OF)
        sec7 = _section(report, "## 7. ", "## 8. ")
        # 2026-06-23 は火曜日。火曜の組み合わせは 甘露=尾・金剛峯=壁・
        # 羅刹=翼 で、日宿の角はいずれにも一致しない
        self.assertIn("火曜日", sec7)
        self.assertIn("甘露日 = 尾宿", sec7)
        self.assertIn("いずれにも該当しない", sec7)

    def test_ryohan_in_period_not_caution_for_bi(self):
        report = build_sukuyo_report(G01, as_of=self.AS_OF)
        sec8 = _section(report, "## 8. ", "## 9. ")
        self.assertIn("旧暦 9 日 〜 30 日", sec8)
        self.assertIn("期間内である", sec8)
        self.assertIn("注意日", sec8)
        self.assertIn("該当しない", sec8)
        # 出典区分 (現代方式) が判定と併せて明示される
        self.assertIn("現代方式", sec8)

    def test_caution_day_for_migiwa(self):
        # 2026-02-24 は旧暦 1月8日で本命宿は觜宿。角宿は觜の事宿
        # (オフセット 9) に重なり、期間内でもあるため注意日になる
        report = build_sukuyo_report(date(2026, 2, 24), as_of=self.AS_OF)
        sec3 = _section(report, "## 3. ", "## 4. ")
        self.assertIn("本命宿: 觜宿（index 2）", sec3)
        sec6 = _section(report, "## 6. ", "## 7. ")
        self.assertIn("日宿が事宿＝角宿と重なる", sec6)
        sec8 = _section(report, "## 8. ", "## 9. ")
        self.assertIn(
            "注意日（期間内 かつ 六害宿と重なる、現代運用の組み合わせ）: 該当する",
            sec8,
        )


@requires_swe
class TestSukuyoReportMoonPosition(unittest.TestCase):
    """月位置方式の併記 (1990-03-24 10:30 東京)。"""

    def setUp(self):
        self.report = build_sukuyo_report(
            date(1990, 3, 24),
            birth_datetime=datetime(1990, 3, 24, 10, 30),
        )

    def test_divergence_recorded(self):
        sec9 = _section(self.report, "## 9. ", "## 10. ")
        # 旧暦方式は奎宿、月位置方式は虚宿で食い違う
        self.assertIn("月位置方式の本命宿: 虚宿（index 20）", sec9)
        self.assertIn("旧暦方式は 奎宿", sec9)
        self.assertIn("結果が食い違う", sec9)
        self.assertIn("どちらか一方を誤りとはしない", sec9)

    def test_moon_longitude_shown(self):
        sec9 = _section(self.report, "## 9. ", "## 10. ")
        self.assertIn("月のサイデリアル黄経", sec9)
        self.assertIn("J = (N − 2) mod 27", sec9)


@requires_swe
class TestSukuyoReportLeapMonth(unittest.TestCase):
    """G03 (2017-06-24・閏5月1日・参宿) のレポート。"""

    def setUp(self):
        self.report = build_sukuyo_report(date(2017, 6, 24))

    def test_leap_month_shown(self):
        sec2 = _section(self.report, "## 2. ", "## 3. ")
        self.assertIn("2017年5月1日（閏月）", sec2)
        self.assertIn("閏月: 該当する", sec2)

    def test_leap_honmyo_and_convention_note(self):
        sec3 = _section(self.report, "## 3. ", "## 4. ")
        self.assertIn("本命宿: 参宿（index 3）", sec3)
        # 閏月の月初宿の扱いは現代の慣行である旨が注記される
        self.assertIn("現代の慣行であり、原典の規則ではない", sec3)


@requires_swe
class TestSukuyoReportReconstructed(unittest.TestCase):
    """1873 年より前の日付では再構成方式である旨が明示される。"""

    def test_pre_1873_marked(self):
        report = build_sukuyo_report(date(1800, 6, 15))
        sec2 = _section(report, "## 2. ", "## 3. ")
        self.assertIn("再構成方式の明示", sec2)
        self.assertIn("歴史上の旧暦そのものではなく", sec2)


@requires_swe
class TestSukuyoTimeUnknownReport(unittest.TestCase):
    """時刻不明モード (1990-03-24)。"""

    def setUp(self):
        self.report = build_sukuyo_time_unknown_report(date(1990, 3, 24))

    def test_required_sections_present(self):
        self.assertIn("# 宿曜占星術 構造化レポート（出生時刻不明）", self.report)
        for i in range(1, 11):
            self.assertIn(f"## {i}. ", self.report)
        self.assertIn("確定（計算）", self.report)
        self.assertIn("候補（流派依存）", self.report)
        self.assertIn("判定不能", self.report)

    def test_honmyo_determined_by_lunar_method(self):
        # 旧暦方式は時刻を使わないため、時刻不明でも本命宿は奎宿で確定する
        sec1 = _section(self.report, "## 1. ", "## 2. ")
        self.assertIn("出生時刻: 不明", sec1)
        sec3 = _section(self.report, "## 3. ", "## 4. ")
        self.assertIn("本命宿: 奎宿（index 24） [確定（計算）]", sec3)

    def test_moon_position_candidates_listed(self):
        sec9 = _section(self.report, "## 9. ", "## 10. ")
        # 1990-03-24 は日中に月が虚宿から危宿へ移るため候補は 2 件
        self.assertIn("月位置方式の本命宿候補: 虚宿・危宿", sec9)
        self.assertIn("単一の宿に確定させない", sec9)
        sec10 = _section(self.report, "## 10. ")
        self.assertIn("月位置方式による本命宿の単一確定", sec10)

    def test_sanku_and_rokuhai_still_computed(self):
        # 本命宿 (奎) が確定するため三九・六害宿も転記される
        sec4 = _section(self.report, "## 4. ", "## 5. ")
        self.assertIn("| 0 | 奎宿 | 命 |", sec4)
        sec5 = _section(self.report, "## 5. ", "## 6. ")
        self.assertIn("| 命宿 | 0 | 奎宿 |", sec5)

    def test_no_fortune_telling_prose(self):
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


@requires_swe
class TestSukuyoAmbiguousReport(unittest.TestCase):
    """暦種別不明モード (1986-10-19)。"""

    def setUp(self):
        self.report = build_sukuyo_ambiguous_date_report(1986, 10, 19)

    def test_required_sections_present(self):
        self.assertIn("# 宿曜占星術 構造化レポート（暦種別不明）", self.report)
        for i in range(1, 5):
            self.assertIn(f"## {i}. ", self.report)

    def test_both_candidates_listed(self):
        sec2 = _section(self.report, "## 2. ", "## 3. ")
        self.assertIn("本命宿（候補）: 畢宿（index 1）", sec2)
        self.assertIn("1986年9月16日", sec2)
        sec3 = _section(self.report, "## 3. ", "## 4. ")
        self.assertIn("本命宿（候補）: 柳宿（index 6）", sec3)
        # 旧暦直接入力では朔日・月の長さが未検証である旨
        self.assertIn("未検証", sec3)

    def test_honmyo_not_determined(self):
        self.assertIn("食い違う。本命宿は確定しない", self.report)
        sec4 = _section(self.report, "## 4. ")
        self.assertIn("本命宿の確定", sec4)
        self.assertIn("三九の分類・六害宿・日運・凌犯期間の注意日判定", sec4)
        # 自動判別しない旨
        self.assertIn("自動判別はせず", self.report)

    def test_no_fortune_telling_prose(self):
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


class TestSukuyoReportCli(unittest.TestCase):
    def _run_cli(self, *args):
        env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run(
            [sys.executable, "-m", "meijutsu_engine.sukuyo.report", *args],
            capture_output=True, text=True, env=env, cwd=str(ROOT),
        )

    @requires_swe
    def test_cli_natal(self):
        proc = self._run_cli("1986-10-19")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# 宿曜占星術 構造化レポート", proc.stdout)
        self.assertIn("本命宿: 畢宿", proc.stdout)

    @requires_swe
    def test_cli_natal_with_as_of(self):
        proc = self._run_cli("1986-10-19", "--as-of", "2026-06-23")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("日宿: 角宿", proc.stdout)
        self.assertIn("期間内である", proc.stdout)

    @requires_swe
    def test_cli_with_birth_time(self):
        proc = self._run_cli("1990-03-24", "--birth-time", "10:30")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("月位置方式の本命宿: 虚宿", proc.stdout)

    @requires_swe
    def test_cli_time_unknown(self):
        proc = self._run_cli("1990-03-24", "--time-unknown")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("（出生時刻不明）", proc.stdout)
        self.assertIn("虚宿・危宿", proc.stdout)

    @requires_swe
    def test_cli_ambiguous(self):
        proc = self._run_cli("1986-10-19", "--ambiguous")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("（暦種別不明）", proc.stdout)
        self.assertIn("本命宿（候補）: 畢宿", proc.stdout)
        self.assertIn("本命宿（候補）: 柳宿", proc.stdout)

    def test_cli_bad_date_returns_error(self):
        proc = self._run_cli("1990-13-40")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_bad_as_of_returns_error(self):
        proc = self._run_cli("1986-10-19", "--as-of", "2026-13-06")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_bad_birth_time_returns_error(self):
        proc = self._run_cli("1990-03-24", "--birth-time", "25:99")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_time_unknown_with_birth_time_returns_error(self):
        proc = self._run_cli("1990-03-24", "--time-unknown", "--birth-time", "10:30")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_ambiguous_with_as_of_returns_error(self):
        proc = self._run_cli("1986-10-19", "--ambiguous", "--as-of", "2026-06-23")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)

    def test_cli_lunar_leap_without_ambiguous_returns_error(self):
        proc = self._run_cli("1986-10-19", "--lunar-leap")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)


if __name__ == "__main__":
    unittest.main()
