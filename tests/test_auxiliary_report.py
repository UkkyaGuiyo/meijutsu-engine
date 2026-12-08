"""補助レイヤーの構造化レポート (Phase 41) のテスト。

検証範囲:
- 調査 #18 の結論 (18 番目の命術として追加せず補助レイヤー
  とした理由) が必ず表示されること
- 血液型と性格の関連についての科学的評価が必ず表示されること
- 採用データセット未選定の明示、未確定・対象外の一覧
- Birthday Composite / Blood Type / 団体気質指数の節
- CLI (正常系・入力エラー)

出典: notes/elis_research_18_birthday_blood.md (E.L.I.S. 調査 #18)
"""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date

from meijutsu_engine.auxiliary import (
    BirthdayCatalog,
    BloodTypeRecord,
    CatalogRegistry,
    CatalogSource,
)
from meijutsu_engine.auxiliary.report import build_auxiliary_report, main

try:
    from meijutsu_engine.western import SwissEphemerisAdapter

    SwissEphemerisAdapter()
    SWE_AVAILABLE = True
except Exception:
    SWE_AVAILABLE = False


class TestReportPosition(unittest.TestCase):
    def test_conclusion_disclosed(self):
        report = build_auxiliary_report()
        self.assertIn("# 補助レイヤーレポート", report)
        self.assertIn("補助レイヤーの位置づけ", report)
        self.assertIn("同格の", report)
        self.assertIn("追加しない", report)
        self.assertIn("Birthday Catalog", report)
        self.assertIn("Birthday Composite", report)
        self.assertIn("Blood Type Catalog", report)
        self.assertIn("Historical Reference", report)

    def test_scientific_evaluation_disclosed(self):
        report = build_auxiliary_report()
        self.assertIn("科学的評価", report)
        self.assertIn("支持されていない", report)
        self.assertIn("縄田健悟", report)
        self.assertIn("0.3%", report)

    def test_unresolved_section(self):
        report = build_auxiliary_report()
        self.assertIn("未確定・対象外の一覧", report)
        for name in (
            "採用する誕生日カタログのデータセット",
            "血液型占いの性格解釈",
            "ABO 以外の血液型システム (Rh 式など) による占い",
            "誕生日占いの単一の原典・統一体系",
        ):
            self.assertIn(name, report)

    def test_catalog_section_no_dataset(self):
        report = build_auxiliary_report()
        self.assertIn("登録済みカタログ: なし", report)
        self.assertIn("未選定", report)

    def test_catalog_section_with_registry(self):
        registry = CatalogRegistry()
        registry.register(
            BirthdayCatalog(
                catalog_id="sample-x",
                name="サンプルカタログ",
                source=CatalogSource(
                    author="選定者", title="資料名", edition="1 版"
                ),
                entries={"01-01": "サンプル値"},
            )
        )
        report = build_auxiliary_report(registry=registry)
        self.assertIn("sample-x", report)
        self.assertIn("エントリ 1/366 件", report)


class TestReportComposite(unittest.TestCase):
    def test_numerology_section(self):
        report = build_auxiliary_report(birth_date=date(1990, 5, 14))
        self.assertIn("Birthday Composite", report)
        self.assertIn("1990-05-14", report)
        self.assertIn("ライフパス: 11/2", report)
        self.assertIn("構成要素: 月 5", report)

    def test_numerology_section_2000(self):
        report = build_auxiliary_report(birth_date=date(2000, 5, 14))
        self.assertIn("ライフパス: 3", report)

    @unittest.skipUnless(SWE_AVAILABLE, "pyswisseph が無い環境では skip")
    def test_sun_sign_section(self):
        report = build_auxiliary_report(birth_date=date(1990, 5, 14))
        self.assertIn("太陽サイン: 牡牛座", report)

    @unittest.skipUnless(SWE_AVAILABLE, "pyswisseph が無い環境では skip")
    def test_sun_sign_boundary_section(self):
        report = build_auxiliary_report(birth_date=date(1990, 3, 21))
        self.assertIn("境界日のため確定しない", report)


class TestReportBloodAndHistory(unittest.TestCase):
    def test_blood_section(self):
        report = build_auxiliary_report(
            blood_record=BloodTypeRecord(abo="A", rh_d="positive")
        )
        self.assertIn("ABO: A", report)
        self.assertIn("RhD: positive", report)
        self.assertIn("分類", report)

    def test_blood_section_unknown(self):
        report = build_auxiliary_report(blood_record=BloodTypeRecord())
        self.assertIn("判定不能", report)

    def test_history_section(self):
        report = build_auxiliary_report(
            group_proportions={"a": 40.0, "b": 20.0, "ab": 10.0, "o": 30.0}
        )
        self.assertIn("団体気質指数 I: 1", report)
        self.assertIn("個人の血液型から個人の結果を計算するものではない", report)

    def test_history_section_not_calculable(self):
        report = build_auxiliary_report(
            group_proportions={"a": 0.0, "b": 50.0, "ab": 0.0, "o": 50.0}
        )
        self.assertIn("計算不能", report)


class TestReportCli(unittest.TestCase):
    def test_cli_default(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main([])
        self.assertEqual(rc, 0)
        self.assertIn("補助レイヤーの位置づけ", out.getvalue())

    def test_cli_birth_date(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["--birth-date", "1990-05-14"])
        self.assertEqual(rc, 0)
        self.assertIn("ライフパス: 11/2", out.getvalue())

    def test_cli_blood_type(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["--blood-type", "AB", "--rh-d", "negative"])
        self.assertEqual(rc, 0)
        self.assertIn("ABO: AB", out.getvalue())

    def test_cli_group_index(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = main(["--group-index", "40,20,10,30"])
        self.assertEqual(rc, 0)
        self.assertIn("団体気質指数 I: 1", out.getvalue())

    def test_cli_bad_date(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["--birth-date", "1990/05/14"])
        self.assertEqual(rc, 2)

    def test_cli_bad_blood_type(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["--blood-type", "X"])
        self.assertEqual(rc, 2)

    def test_cli_bad_group_index(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = main(["--group-index", "40,20,10"])
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
