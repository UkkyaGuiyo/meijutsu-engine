"""河洛命理 (Phase 31) の時間軸 (大運) と構造化レポートのテスト。

ゴールデンは原典巻 1 の計算例になる実在の日時 1984-03-27 08:00
(四柱は 甲子・丁卯・庚申・庚辰、男性): 先天卦は天風姤で元堂は上爻
(陽爻) のため第 1 大運は 9 年、続く爻の極性に応じた年数で期間が
並ぶ (Phase 30 の test_karaku.py と同じ盤を使う)。
"""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from meijutsu_engine.karaku import (
    KarakuChartInput,
    build_karaku_timeline,
    compute_karaku_chart,
    line_order_from,
)
from meijutsu_engine.karaku.report import build_karaku_report, main

GOLDEN = KarakuChartInput(1984, 3, 27, hour=8, gender="male")


class TestLineOrder(unittest.TestCase):
    def test_wraps_from_top_line(self):
        self.assertEqual(line_order_from(6), (6, 1, 2, 3, 4, 5))
        self.assertEqual(line_order_from(1), (1, 2, 3, 4, 5, 6))
        self.assertEqual(line_order_from(3), (3, 4, 5, 6, 1, 2))

    def test_invalid_start(self):
        with self.assertRaises(ValueError):
            line_order_from(0)
        with self.assertRaises(ValueError):
            line_order_from(7)


class TestGoldenTimeline(unittest.TestCase):
    """原典例: 天風姤の元堂は上爻 (陽爻) -> 第 1 大運は 9 年。"""

    @classmethod
    def setUpClass(cls):
        cls.chart = compute_karaku_chart(GOLDEN)
        cls.timeline = build_karaku_timeline(cls.chart)

    def test_status_and_age_system(self):
        tl = self.timeline
        self.assertEqual(tl.status, "確定")
        self.assertEqual(tl.age_system, "虚歳")
        self.assertEqual(len(tl.periods), 12)
        self.assertIsNone(tl.reason)

    def test_sequences_start_at_gendo(self):
        tl = self.timeline
        # 先天卦の元堂は第 6 爻、後天卦 (風澤中孚) の元堂は第 3 爻
        self.assertEqual(tl.senten_sequence, (6, 1, 2, 3, 4, 5))
        self.assertEqual(tl.kouten_sequence, (3, 4, 5, 6, 1, 2))

    def test_first_period_is_nine_years(self):
        p = self.timeline.periods[0]
        self.assertEqual(p.source, "先天卦")
        self.assertEqual(p.hexagram_name, "天風姤")
        self.assertEqual(p.line_position, 6)
        self.assertEqual(p.line_name, "上九")
        self.assertTrue(p.is_yang)
        self.assertEqual(p.years, 9)
        self.assertEqual((p.start_age, p.end_age), (1, 9))
        self.assertEqual((p.start_year, p.end_year), (1984, 1992))

    def test_periods_follow_line_polarity(self):
        # 天風姤の爻 (初爻->上爻) は 陰・陽・陽・陽・陽・陽。
        # 元堂 (第 6 爻) から進む順序 6,1,2,3,4,5 の極性は
        # 陽・陰・陽・陽・陽・陽 -> 年数は 9,6,9,9,9,9
        senten = self.timeline.periods[:6]
        self.assertEqual(
            [p.line_position for p in senten], [6, 1, 2, 3, 4, 5]
        )
        self.assertEqual([p.years for p in senten], [9, 6, 9, 9, 9, 9])
        self.assertEqual(
            [(p.start_age, p.end_age) for p in senten],
            [(1, 9), (10, 15), (16, 24), (25, 33), (34, 42), (43, 51)],
        )

    def test_kouten_periods_continue(self):
        # 風澤中孚の爻 (初爻->上爻) は 陽・陽・陰・陰・陽・陽。
        # 元堂は第 3 爻、順序 3,4,5,6,1,2 の極性は 陰・陰・陽・陽・陽・陽
        kouten = self.timeline.periods[6:]
        self.assertTrue(all(p.source == "後天卦" for p in kouten))
        self.assertTrue(all(p.hexagram_name == "風澤中孚" for p in kouten))
        self.assertEqual(
            [p.line_position for p in kouten], [3, 4, 5, 6, 1, 2]
        )
        self.assertEqual([p.years for p in kouten], [6, 6, 9, 9, 9, 9])
        self.assertEqual(
            [(p.start_age, p.end_age) for p in kouten],
            [(52, 57), (58, 63), (64, 72), (73, 81), (82, 90), (91, 99)],
        )

    def test_ages_and_years_are_contiguous(self):
        tl = self.timeline
        self.assertEqual(tl.total_years, 99)
        for prev, cur in zip(tl.periods, tl.periods[1:]):
            self.assertEqual(cur.start_age, prev.end_age + 1)
            self.assertEqual(cur.start_year, prev.end_year + 1)
        for p in tl.periods:
            self.assertEqual(p.end_age - p.start_age + 1, p.years)
            self.assertEqual(p.start_year, 1984 + p.start_age - 1)
            self.assertEqual(p.end_year, 1984 + p.end_age - 1)
        self.assertEqual(tl.periods[-1].end_age, 99)

    def test_basis_note_is_kept(self):
        # 配列順は 1988 年の実務書系の説明に基づき、原典との全例照合は
        # 未了である旨が保持される
        self.assertIn("1988", self.timeline.note)
        self.assertIn("照合は未了", self.timeline.note)


class TestTimelineUndetermined(unittest.TestCase):
    def test_time_unknown(self):
        chart = compute_karaku_chart(
            KarakuChartInput(1984, 3, 27, hour=None, gender="male")
        )
        tl = build_karaku_timeline(chart)
        self.assertEqual(tl.status, "判定不能")
        self.assertEqual(tl.periods, ())
        self.assertEqual(tl.total_years, 0)
        self.assertIn("出生時刻が不明", tl.reason)

    def test_gender_unknown_candidates(self):
        chart = compute_karaku_chart(
            KarakuChartInput(1984, 3, 27, hour=8, gender=None)
        )
        self.assertEqual(chart.senten_status, "候補")
        tl = build_karaku_timeline(chart)
        self.assertEqual(tl.status, "判定不能")
        self.assertEqual(tl.periods, ())

    def test_pure_hexagram_gendo_undetermined(self):
        # 純乾・純坤になる盤では元堂が判定不能のため大運も判定不能。
        # 元堂が未確定の盤を直接構成して確認する代わりに、元堂の
        # status が確定でない盤はすべて判定不能になることを、
        # 時刻不明・候補ケースと純卦ケースで確認する。
        from meijutsu_engine.karaku import find_gendo, make_hexagram

        hexa = make_hexagram("乾", "乾")
        gendo = find_gendo(hexa, 0)
        self.assertNotEqual(gendo.status, "確定")

    def test_sanzhizun_kouten_undetermined(self):
        # 三至尊卦で元堂が高位の盤は後天卦が判定不能 -> 大運も判定不能。
        # その経路 (後天卦なしでの代用をしない) を直接確認する。
        from meijutsu_engine.karaku import (
            GendoResult,
            derive_kouten,
            make_hexagram,
        )

        kan = make_hexagram("坎", "坎")
        gendo = GendoResult(
            status="確定", position=5, name="九五", hour_branch="辰",
            hour_is_yang=True, target_is_yang=True,
            target_positions=(2, 5), sequence=(2, 5, 2, 5, 1, 3),
        )
        kouten = derive_kouten(kan, gendo)
        self.assertIsNone(kouten.hexagram)


class TestGoldenReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_karaku_report(GOLDEN)

    def test_sections_present(self):
        for heading in (
            "## 1. 入力と使用プロファイル",
            "## 2. 四柱と数の内訳",
            "## 3. 先天卦",
            "## 4. 元堂",
            "## 5. 後天卦",
            "## 6. 判断材料",
            "## 7. 大運",
            "## 8. 入力の不確実性と判定不能の一覧",
            "## 9. 未確定・対象外の一覧",
        ):
            self.assertIn(heading, self.report)

    def test_numbers_and_reduction_trace(self):
        self.assertIn("天数 (奇数の合計)", self.report)
        self.assertIn("**31**", self.report)
        self.assertIn("**34**", self.report)
        self.assertIn("31 → 6", self.report)
        self.assertIn("34 → 4", self.report)

    def test_senten_gendo_kouten(self):
        self.assertIn("天風姤", self.report)
        self.assertIn("第6爻 (上九)", self.report)
        self.assertIn("風澤中孚", self.report)
        self.assertIn("元堂の位置は 3 つ移動する", self.report)

    def test_timeline_table(self):
        self.assertIn("| 1 | 先天卦 | 天風姤 | 第6爻 (上九) | 陽 | 9 年 "
                      "| 1〜9 歳 | 1984〜1992 年 |", self.report)
        self.assertIn("合計: 99 年", self.report)
        # 大運の出典注記 (1988 年実務書系・原典照合未了) が明記される
        self.assertIn("1988 年の実務書", self.report)
        self.assertIn("照合は未了", self.report)
        # 巻 7 の四柱式大運を混ぜない旨
        self.assertIn("三日一歳法", self.report)

    def test_out_of_scope_items(self):
        for keyword in ("純乾・純坤", "三至尊", "辛", "季月 18 日",
                        "流年卦・流月卦", "卦辞・爻辞"):
            self.assertIn(keyword, self.report)

    def test_no_interpretation_prose(self):
        # 卦辞・爻辞の本文 (例: 姤の卦辞) は収録しない
        self.assertNotIn("女壮", self.report)
        self.assertNotIn("勿用取女", self.report)


class TestReportKigu(unittest.TestCase):
    """五数寄宮が起きる盤 (1980-04-03 16:00、男性) のレポート。

    天数が還元で 5 になり、三元 (中元)・年干の陰陽 (陽)・性別
    (男性) から寄宮先は艮になる (先天卦は山風蠱)。
    """

    @classmethod
    def setUpClass(cls):
        cls.chart = compute_karaku_chart(
            KarakuChartInput(1980, 4, 3, hour=16, gender="male")
        )
        cls.report = build_karaku_report(
            KarakuChartInput(1980, 4, 3, hour=16, gender="male")
        )

    def test_kigu_materials_shown(self):
        self.assertEqual(self.chart.tian_reduction.digit, 5)
        self.assertEqual(self.chart.tian_resolution.trigram, "艮")
        self.assertTrue(self.chart.tian_resolution.via_kigu)
        self.assertIn("五数寄宮で処理する", self.report)
        self.assertIn("三元 = 中元", self.report)
        self.assertIn("寄宮先: **艮**", self.report)
        self.assertIn("山風蠱", self.report)


class TestReportGenderUnknown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_karaku_report(
            KarakuChartInput(1984, 3, 27, hour=8, gender=None)
        )

    def test_candidates_listed(self):
        self.assertIn("候補を併記する", self.report)
        self.assertIn("天風姤", self.report)
        self.assertIn("風天小畜", self.report)

    def test_timeline_undetermined(self):
        self.assertIn("大運: 判定不能", self.report)


class TestReportTimeUnknown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_karaku_report(
            KarakuChartInput(1984, 3, 27, hour=None, gender="male")
        )

    def test_partial_breakdown_only(self):
        self.assertIn("部分集計", self.report)
        self.assertIn("先天卦: 出生時刻が不明なため判定不能", self.report)
        self.assertIn("大運: 判定不能", self.report)

    def test_time_independent_materials_present(self):
        # 時刻に依存しない判断材料 (五命・元気・化工) は報告される
        self.assertIn("### 元気", self.report)
        self.assertIn("### 化工", self.report)


class TestReportCli(unittest.TestCase):
    def test_cli_golden(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["1984-03-27", "--hour", "8", "--gender", "male"])
        self.assertEqual(rc, 0)
        text = out.getvalue()
        self.assertIn("# 河洛命理レポート 1984-03-27 08:00 (男性)", text)
        self.assertIn("天風姤", text)

    def test_cli_time_unknown(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["1984-03-27", "--gender", "female"])
        self.assertEqual(rc, 0)
        self.assertIn("時刻不明", out.getvalue())

    def test_cli_invalid_date(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["1984-13-27", "--hour", "8"])
        self.assertEqual(rc, 2)
        self.assertIn("入力形式エラー", err.getvalue())

    def test_cli_invalid_hour(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["1984-03-27", "--hour", "24"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
