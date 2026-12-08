"""九星気学の構造化レポート (kyusei/report.py、Phase 24) のテスト。

ゴールデン値は E.L.I.S. 調査 #07 の検証例と Phase 22・23 の実装で
確定した値を使う:
- 1928-01-20 12:00 → 節年 1927・本命星 一白・月命星 六白・
  日命星 二黒 (園田 1934 の実例)。傾斜宮は離宮。
- 2026-12-04 → 日盤の中央星 三碧・陰遁・日干支 壬子。
- 2026-02-04 (立春当日・時刻不明) → 本命星は 二黒/一白 の候補、
  月命星は 九紫/八白 の候補、時命星は判定不能。
- 2022-08-10 → 本命星 五黄・月命星 五黄 (同星特例の検証用)。
- 2020-06-15 → 日盤は置閏期間 (2019-11-23 開始・間隔 240 日)。
"""
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.kyusei import report as report_module
from meijutsu_engine.kyusei.report import (
    build_kyusei_report,
    build_kyusei_time_unknown_report,
    main,
)


def _section(text: str, start: str, end: str | None = None) -> str:
    part = text.split(start, 1)[1]
    if end is not None:
        part = part.split(end, 1)[0]
    return part


class TestKyuseiReportBasic(unittest.TestCase):
    """出生時刻が分かる場合のレポート (1928-01-20 12:00)。"""

    @classmethod
    def setUpClass(cls):
        cls.text = build_kyusei_report(datetime(1928, 1, 20, 12, 0))

    def test_title_and_sections(self):
        self.assertTrue(self.text.startswith("# 九星気学 構造化レポート"))
        for i in range(1, 10):
            self.assertIn(f"## {i}. ", self.text)
        # 節の並び順
        positions = [self.text.index(f"## {i}. ") for i in range(1, 10)]
        self.assertEqual(positions, sorted(positions))

    def test_profile_states_sonoda_basis(self):
        sec = _section(self.text, "## 1. ", "## 2. ")
        self.assertIn("園田真次郎", sec)
        self.assertIn("1930", sec)
        self.assertIn("1934", sec)
        self.assertIn("kyusei_keisha_profile", sec)
        self.assertIn("kyusei_getsumei_satsu_mode", sec)

    def test_stars_golden(self):
        sec = _section(self.text, "## 2. ", "## 3. ")
        self.assertIn("| 本命星（年家九星） | 一白水星 | 確定（計算） |", sec)
        self.assertIn("| 月命星（月家九星） | 六白金星 | 確定（計算） |", sec)
        self.assertIn("| 日命星（日家九星） | 二黒土星 | 確定（計算） |", sec)
        self.assertIn("| 時命星（時家九星） | 一白水星 | 確定（計算） |", sec)

    def test_natal_charts_present(self):
        sec = _section(self.text, "## 3. ", "## 4. ")
        self.assertIn("### 年盤（中宮: 一白水星＝本命星）", sec)
        self.assertIn("### 月盤（中宮: 六白金星＝月命星）", sec)
        self.assertIn("日干支 己未", sec)
        self.assertIn("### 時盤", sec)
        # 月盤では一白が離宮に入る (飛泊の検算)
        self.assertIn("離宮 一白水星", sec)

    def test_birth_day_resolution(self):
        sec = _section(self.text, "## 4. ", "## 5. ")
        self.assertIn("遁: 陽遁", sec)
        self.assertIn("三元: 上元", sec)
        self.assertIn("1927-11-26", sec)

    def test_keisha_golden(self):
        sec = _section(self.text, "## 5. ", "## 6. ")
        self.assertIn("- 傾斜宮: 離宮（南） [確定（計算）]", sec)
        self.assertIn("centered", sec)

    def test_directions_not_judged_without_as_of(self):
        sec = _section(self.text, "## 6. ", "## 7. ")
        self.assertIn("方位判定: 判定不能", sec)
        self.assertIn("今日で代用しない", sec)

    def test_happo_section(self):
        sec = _section(self.text, "## 7. ", "## 8. ")
        self.assertIn("| 年盤 | 中宮（中央） | 該当する |", sec)
        self.assertIn("| 月盤 | 離宮（南） | 該当しない |", sec)
        # 方位判定とは分離する旨が明記される
        self.assertIn("方位判定とは分離して", sec)

    def test_no_uncertainty_items(self):
        # 対象日未指定のため方位判定だけが未実施として一覧に載る
        sec = _section(self.text, "## 8. ", "## 9. ")
        self.assertIn("方位判定", sec)
        self.assertIn("判定不能", sec)
        self.assertIn("今日で代用しない", sec)
        self.assertNotIn("本命星", sec)

    def test_out_of_scope_section(self):
        sec = _section(self.text, "## 9. ")
        self.assertIn("置閏の別方式", sec)
        self.assertIn("北の基準（真北・磁北）", sec)
        self.assertIn("占断の文章", sec)
        self.assertIn("プロファイル枠も作らず未実装", sec)


class TestKyuseiReportDirections(unittest.TestCase):
    """対象日を指定した方位判定 (対象日 2026-12-04)。"""

    @classmethod
    def setUpClass(cls):
        cls.text = build_kyusei_report(
            datetime(1928, 1, 20, 12, 0), as_of=date(2026, 12, 4)
        )
        # 方位判定の節 (§6) に範囲を絞る (§3 にも同名の見出しがある)
        cls.dir = _section(cls.text, "## 6. ", "## 7. ")

    def test_target_day_resolution(self):
        sec = self.dir
        self.assertIn("対象日: 2026-12-04", sec)
        self.assertIn("日干支 壬子", sec)
        self.assertIn("中宮 三碧木星", sec)
        self.assertIn("遁: 陰遁", sec)
        self.assertIn("三元: 下元", sec)

    def test_year_chart_judgements(self):
        sec = _section(self.dir, "### 年盤", "### 月盤")
        self.assertIn("| 五黄殺 | 離宮（南） |", sec)
        self.assertIn("| 暗剣殺 | 坎宮（北） |", sec)
        self.assertIn("| 歳破 | 坎宮（北）", sec)
        # 対象日の年盤の中宮は一白 = 本命星のため本命殺は成立しない
        self.assertIn("| 本命殺 | 成立しない（本命星が中宮のため） |", sec)

    def test_reference_items_are_marked(self):
        sec = _section(self.dir, "### 年盤", "### 月盤")
        # 月命殺は初期設定 reference のため参考表示と明記される
        self.assertIn("【参考表示：凶方位には含めない】", sec)
        self.assertIn("参考表示の方位（凶方位には含めない）", sec)

    def test_month_and_day_charts(self):
        month_sec = _section(self.dir, "### 月盤", "### 日盤")
        self.assertIn("| 月破 |", month_sec)
        self.assertIn("| 本命殺 | 兌宮（西） |", month_sec)
        day_sec = _section(self.dir, "### 日盤", "### 時盤")
        self.assertIn("| 日破 | 離宮（南）", day_sec)
        # 同会吉方は日盤には適用しない
        self.assertIn("同会吉方: 対象外", day_sec)

    def test_kippou_present(self):
        sec = _section(self.dir, "### 年盤", "### 月盤")
        self.assertIn("最大吉方", sec)
        self.assertIn("小吉方", sec)
        self.assertIn("坤宮（南西）", sec)  # 年盤の最大吉方

    def test_hour_chart_not_judged_without_time(self):
        sec = _section(self.dir, "### 時盤")
        self.assertIn("時盤の方位判定: 判定不能", sec)
        self.assertIn("--as-of-time", sec)
        unknown = _section(self.text, "## 8. ", "## 9. ")
        self.assertIn("時盤の方位判定", unknown)

    def test_hour_chart_judged_with_time(self):
        text = build_kyusei_report(
            datetime(1928, 1, 20, 12, 0),
            target_datetime=datetime(2026, 12, 4, 12, 0),
        )
        directory = _section(text, "## 6. ", "## 7. ")
        sec = _section(directory, "### 時盤")
        self.assertIn("| 時破 | 坎宮（北）", sec)
        self.assertIn("同会吉方: 対象外", sec)


class TestKyuseiReportLeapPeriod(unittest.TestCase):
    """置閏期間中の出生 (2020-06-15) でもレポートが生成できること。"""

    def test_leap_resolution_in_report(self):
        text = build_kyusei_report(datetime(2020, 6, 15, 12, 0))
        sec = _section(text, "## 4. ", "## 5. ")
        self.assertIn("遁: 置閏期間", sec)
        self.assertIn("切り替え間隔: 240 日（置閏あり）", sec)
        self.assertIn("閏の局面: 前半", sec)


class TestKyuseiReportKeishaProfiles(unittest.TestCase):
    """同星 (五黄・五黄) の特例プロファイルの表示 (2022-08-10)。"""

    def test_centered_default(self):
        text = build_kyusei_report(datetime(2022, 8, 10, 12, 0))
        sec = _section(text, "## 5. ", "## 6. ")
        self.assertIn("- 傾斜宮: 中宮（中央） [確定（計算）]", sec)
        self.assertIn("同星特例を適用した", sec)

    def test_opposite_home_palace_goou_none(self):
        config = MeijutsuConfig(kyusei_keisha_profile="opposite_home_palace")
        text = build_kyusei_report(datetime(2022, 8, 10, 12, 0), config)
        sec = _section(text, "## 5. ", "## 6. ")
        self.assertIn("- 傾斜宮: なし [確定（計算）]", sec)

    def test_gender_specific_candidates_without_gender(self):
        config = MeijutsuConfig(kyusei_keisha_profile="gender_specific")
        text = build_kyusei_report(datetime(2022, 8, 10, 12, 0), config)
        sec = _section(text, "## 5. ", "## 6. ")
        self.assertIn("傾斜宮の候補: 兌宮（西）・乾宮（北西） [候補（併記）]", sec)

    def test_gender_specific_with_gender(self):
        config = MeijutsuConfig(kyusei_keisha_profile="gender_specific")
        text = build_kyusei_report(
            datetime(2022, 8, 10, 12, 0), config, gender="female"
        )
        sec = _section(text, "## 5. ", "## 6. ")
        self.assertIn("- 傾斜宮: 乾宮（北西） [確定（計算）]", sec)


class TestKyuseiTimeUnknownReport(unittest.TestCase):
    """出生時刻不明モード。"""

    def test_risshun_day_candidates(self):
        text = build_kyusei_time_unknown_report(date(2026, 2, 4))
        self.assertTrue(
            text.startswith("# 九星気学 構造化レポート（出生時刻不明）")
        )
        sec = _section(text, "## 2. ", "## 3. ")
        self.assertIn(
            "| 本命星（年家九星） | 二黒土星・一白水星 | 候補（併記） |", sec
        )
        self.assertIn(
            "| 月命星（月家九星） | 九紫火星・八白土星 | 候補（併記） |", sec
        )
        self.assertIn("| 日命星（日家九星） | 一白水星 | 確定（計算） |", sec)
        self.assertIn("| 時命星（時家九星） | − | 判定不能 |", sec)
        self.assertIn("出生時刻が無いため判定できない", sec)

    def test_charts_not_generated_for_candidates(self):
        text = build_kyusei_time_unknown_report(date(2026, 2, 4))
        sec = _section(text, "## 3. ", "## 4. ")
        self.assertIn("年盤: 判定不能", sec)
        self.assertIn("月盤: 判定不能", sec)
        self.assertIn("時盤: 判定不能", sec)
        # 日盤は日界 0 時方式のため生成される
        self.assertIn("### 日盤", sec)

    def test_keisha_candidates(self):
        text = build_kyusei_time_unknown_report(date(2026, 2, 4))
        sec = _section(text, "## 5. ", "## 6. ")
        self.assertIn("傾斜宮の候補:", sec)
        self.assertIn("[候補（併記）]", sec)

    def test_directions_blocked_by_honmei_candidates(self):
        text = build_kyusei_time_unknown_report(
            date(2026, 2, 4), as_of=date(2026, 12, 4)
        )
        sec = _section(text, "## 6. ", "## 7. ")
        self.assertIn("方位判定: 判定不能", sec)
        self.assertIn("本命星が候補併記", sec)

    def test_ordinary_date_confirms_stars_except_jimei(self):
        text = build_kyusei_time_unknown_report(date(1990, 3, 24))
        sec = _section(text, "## 2. ", "## 3. ")
        self.assertIn("| 本命星（年家九星） | 一白水星 | 確定（計算） |", sec)
        self.assertIn("| 月命星（月家九星） | 七赤金星 | 確定（計算） |", sec)
        self.assertIn("| 時命星（時家九星） | − | 判定不能 |", sec)
        # 本命星が確定していれば方位判定は実行できる
        text2 = build_kyusei_time_unknown_report(
            date(1990, 3, 24), as_of=date(2026, 12, 4)
        )
        sec2 = _section(text2, "## 6. ", "## 7. ")
        self.assertIn("対象日: 2026-12-04", sec2)
        self.assertIn("| 五黄殺 |", sec2)

    def test_uncertainty_section_lists_items(self):
        text = build_kyusei_time_unknown_report(date(2026, 2, 4))
        sec = _section(text, "## 8. ", "## 9. ")
        self.assertIn("本命星（年家九星）", sec)
        self.assertIn("時命星（時家九星）", sec)
        self.assertIn("年盤の生成", sec)


class TestKyuseiReportApiGuards(unittest.TestCase):
    def test_build_report_requires_datetime(self):
        with self.assertRaises(TypeError):
            build_kyusei_report(date(1928, 1, 20))  # type: ignore[arg-type]

    def test_time_unknown_requires_date(self):
        with self.assertRaises(TypeError):
            build_kyusei_time_unknown_report(
                datetime(1928, 1, 20, 12, 0)  # type: ignore[arg-type]
            )

    def test_conflicting_as_of_and_target_datetime(self):
        with self.assertRaises(ValueError):
            build_kyusei_report(
                datetime(1928, 1, 20, 12, 0),
                as_of=date(2026, 12, 4),
                target_datetime=datetime(2026, 12, 5, 12, 0),
            )

    def test_invalid_gender(self):
        with self.assertRaises(ValueError):
            build_kyusei_report(
                datetime(1928, 1, 20, 12, 0), gender="unknown"
            )

    def test_lazy_package_exports(self):
        import meijutsu_engine.kyusei as kyusei

        self.assertIs(
            kyusei.build_kyusei_report, report_module.build_kyusei_report
        )
        self.assertIs(
            kyusei.build_kyusei_time_unknown_report,
            report_module.build_kyusei_time_unknown_report,
        )


class TestKyuseiReportCli(unittest.TestCase):
    def _run(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_time_known(self):
        code, out, _ = self._run(["1928-01-20", "--birth-time", "12:00"])
        self.assertEqual(code, 0)
        self.assertIn("# 九星気学 構造化レポート", out)
        self.assertIn("一白水星", out)

    def test_cli_time_unknown(self):
        code, out, _ = self._run(["2026-02-04", "--time-unknown"])
        self.assertEqual(code, 0)
        self.assertIn("（出生時刻不明）", out)
        self.assertIn("二黒土星・一白水星", out)

    def test_cli_with_as_of_and_time(self):
        code, out, _ = self._run([
            "1928-01-20", "--birth-time", "12:00",
            "--as-of", "2026-12-04", "--as-of-time", "12:00",
        ])
        self.assertEqual(code, 0)
        self.assertIn("| 時破 | 坎宮（北）", out)

    def test_cli_invalid_date(self):
        code, _, err = self._run(["1928-13-20"])
        self.assertEqual(code, 2)
        self.assertIn("入力形式エラー", err)

    def test_cli_conflicting_flags(self):
        code, _, err = self._run([
            "1928-01-20", "--birth-time", "12:00", "--time-unknown",
        ])
        self.assertEqual(code, 2)
        self.assertIn("同時に指定できません", err)

    def test_cli_as_of_time_without_as_of(self):
        code, _, err = self._run([
            "1928-01-20", "--birth-time", "12:00", "--as-of-time", "12:00",
        ])
        self.assertEqual(code, 2)
        self.assertIn("--as-of と組み合わせて使います", err)


if __name__ == "__main__":
    unittest.main()
