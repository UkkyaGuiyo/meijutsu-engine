"""紫微斗数 構造化レポート (ziwei/report.py・Phase 10) のテスト。

検証の主眼:
- 既知命盤のレポートに必須セクション (1〜8) がすべて含まれる
- 全項目の確度表示 (確定（計算）／候補（流派依存）／判定不能) が含まれる
- 命盤表・五行局・大限表・流年・格局・飛化要約の主要項目が転記される
- 性別未指定では大限が、基準日未指定では流年が判定不能として明示される
- 時刻不明時は部分結果レポートになり、判定不能一覧に命宮等が載る
- 占断の文章を創作していない (吉凶断定の語がレポートに出ない)
- CLI (python -m meijutsu_engine.ziwei.report) が標準出力にレポートを出す

農暦変換を伴うため sxtwl が無い環境では skip する。
実行: PYTHONPATH=src python3 -m unittest discover -s tests -v
"""
import subprocess
import sys
import unittest
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from meijutsu_engine import build_ziwei_report  # noqa: E402
from meijutsu_engine.ziwei import lunar as ziwei_lunar  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

requires_sxtwl = unittest.skipUnless(
    ziwei_lunar.sxtwl_available(), "sxtwl が無い環境では農暦変換を伴うケースを skip"
)

REQUIRED_SECTIONS = [
    "## 1. 入力情報と精度",
    "## 2. 命盤（十二宮）",
    "## 3. 五行局と14主星の配置要約",
    "## 4. 大限",
    "## 5. 現在の流年",
    "## 6. 格局判定結果",
    "## 7. 飛化の要約",
    "## 8. 判定不能・未確定の一覧",
]


@requires_sxtwl
class TestZiweiReportKnownChart(unittest.TestCase):
    """既知命盤: 1990-03-24 10:30 = 農暦1990年2月28日・巳時。

    手照合済み: 命宮 = 丙戌、身宮は夫妻宮 (甲申)、土五局、
    生年四化は 禄太陽・権武曲・科太陰・忌天同。
    """

    @classmethod
    def setUpClass(cls):
        cls.report = build_ziwei_report(
            date(1990, 3, 24), time(10, 30), sex="male", as_of=date(2026, 12, 6)
        )

    def test_required_sections_present(self):
        for section in REQUIRED_SECTIONS:
            self.assertIn(section, self.report)

    def test_certainty_tags_present(self):
        self.assertIn("確定（計算）", self.report)
        self.assertIn("候補（流派依存）", self.report)
        self.assertIn("判定不能", self.report)

    def test_input_section_shows_lunar_and_settings(self):
        sec1 = self.report.split("## 1. 入力情報と精度", 1)[1].split("## 2.", 1)[0]
        self.assertIn("農暦 1990年2月28日", sec1)
        self.assertIn("庚午", sec1)  # 生年干支
        self.assertIn("巳時", sec1)
        for label in ("年界", "閏月の扱い", "火星・鈴星の方式",
                      "生年四化プロファイル", "流年四化の基準"):
            self.assertIn(label, sec1)

    def test_chart_table_shows_palaces_and_sihua(self):
        sec2 = self.report.split("## 2. 命盤（十二宮）", 1)[1].split("## 3.", 1)[0]
        self.assertIn("命宮: 命宮（丙戌）", sec2)
        self.assertIn("身宮: 夫妻宮（甲申）", sec2)
        # 命盤表の列: 宮・干支・主星・輔星・生年四化の付着
        for col in ("宮", "干支", "主星", "輔星", "生年四化の付着"):
            self.assertIn(col, sec2)
        self.assertIn("巨門", sec2)            # 命宮の主星
        self.assertIn("太陰（化科）", sec2)    # 夫妻宮への四化付着
        self.assertIn("太陽（化禄）", sec2)    # 財帛宮への四化付着

    def test_bureau_and_main_stars_summary(self):
        sec3 = self.report.split("## 3. 五行局と14主星の配置要約", 1)[1].split("## 4.", 1)[0]
        self.assertIn("土五局", sec3)
        self.assertIn("紫微星の配置: 兄弟宮（酉）", sec3)
        # 14主星がすべて要約表に載る
        for star in ("紫微", "天機", "太陽", "武曲", "天同", "廉貞", "天府",
                     "太陰", "貪狼", "巨門", "天相", "天梁", "七殺", "破軍"):
            self.assertIn(star, sec3)
        # 生年四化の落宮
        self.assertIn("財帛宮（午）", sec3)  # 太陽=化禄 の落宮

    def test_da_xian_table(self):
        sec4 = self.report.split("## 4. 大限", 1)[1].split("## 5.", 1)[0]
        self.assertIn("順行", sec4)  # 庚=陽年・男 -> 順行
        self.assertIn("開始年齢: 5歳（虚歳）", sec4)  # 土五局 -> 5歳
        self.assertIn("虚歳", sec4)
        # 12大限の行がある (年齢範囲で確認)
        self.assertIn("5〜14歳", sec4)
        self.assertIn("115〜124歳", sec4)
        # 基準日 2026-12-06 の虚歳 (近似) は 37歳 -> 第4大限 (田宅宮) が現在
        self.assertIn("現在", sec4)
        row4 = [ln for ln in sec4.splitlines() if "35〜44歳" in ln][0]
        self.assertIn("現在", row4)
        self.assertIn("田宅宮", row4)

    def test_annual_layer_shown(self):
        sec5 = self.report.split("## 5. 現在の流年", 1)[1].split("## 6.", 1)[0]
        self.assertIn("2026年（丙午）", sec5)
        self.assertIn("流年命宮: 午の宮", sec5)
        self.assertIn("流年四化", sec5)
        self.assertIn("天同", sec5)  # 丙の化禄

    def test_patterns_section(self):
        sec6 = self.report.split("## 6. 格局判定結果", 1)[1].split("## 7.", 1)[0]
        for name in ("紫府同宮格", "殺破狼格", "君臣慶會格"):
            self.assertIn(name, sec6)
        # この命盤では全格局が不成立 (計算) として区別される
        self.assertIn("不成立（計算）", sec6)
        self.assertNotIn("成立（計算） |", sec6.replace("不成立（計算）", ""))
        # 君臣慶會格の行は形式A・B・D の3行だけ (形式C は判定対象外で
        # 行として現れない)。古典形式 (D) と現代形式 (A・B) の区別が付く
        junchen_rows = [
            ln for ln in sec6.splitlines() if ln.startswith("| 君臣慶會格 |")
        ]
        self.assertEqual(len(junchen_rows), 3)
        self.assertTrue(any("A（現代資料由来）" in ln for ln in junchen_rows))
        self.assertTrue(any("B（現代資料由来）" in ln for ln in junchen_rows))
        self.assertTrue(any("D（古典準拠）" in ln for ln in junchen_rows))
        # 形式C の脚注: 判定対象外である旨 (E.L.I.S. 裁定) と、
        # 当初定義では幾何的にも成立し得なかった経緯
        self.assertIn("形式Cは判定対象外である", sec6)
        self.assertIn("E.L.I.S.", sec6)
        self.assertIn("幾何的にも成立し得ない", sec6)

    def test_feihua_summary(self):
        sec7 = self.report.split("## 7. 飛化の要約", 1)[1].split("## 8.", 1)[0]
        self.assertIn("全 48 件", sec7)
        # 手照合: この命盤では自身の宮への飛化 3件・対宮への飛化 6件
        self.assertIn("is_same_palace）: 3 件", sec7)
        self.assertIn("is_opposite_palace）: 6 件", sec7)
        self.assertIn("兄弟宮（酉）", sec7)  # 乙の化科=紫微 が自身の宮へ

    def test_unknown_section_lists_unimplemented(self):
        sec8 = self.report.split("## 8. 判定不能・未確定の一覧", 1)[1]
        self.assertIn("廟旺利陥", sec8)
        # 形式C は「定義未確定」ではなく、裁定による判定対象外として載る
        self.assertIn("君臣慶會格 形式C", sec8)
        self.assertIn("判定対象外", sec8)
        self.assertIn("雑曜", sec8)

    def test_no_fortune_telling_prose(self):
        """占断の文章を創作していない: 吉凶断定の語がレポートに出ない"""
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


@requires_sxtwl
class TestZiweiReportPatternEstablished(unittest.TestCase):
    """1988-01-02 20:00: 命宮 = 壬寅で紫府同宮格が成立する既知命盤。"""

    def test_zi_fu_tong_gong_established(self):
        report = build_ziwei_report(date(1988, 1, 2), time(20, 0), sex="female")
        sec6 = report.split("## 6. 格局判定結果", 1)[1].split("## 7.", 1)[0]
        row = [ln for ln in sec6.splitlines() if "紫府同宮格" in ln][0]
        self.assertIn("成立（計算）", row)
        self.assertNotIn("不成立（計算）", row)
        self.assertIn("紫微、天府", row)

    def test_jun_chen_variant_d_established_as_classical(self):
        """1988-05-23 20:00: 命宮 = 己未で君臣慶會格 形式D が成立する既知命盤。

        レポートでは D が古典準拠として区別され「成立（計算）」と転記
        されること、形式C が行として現れないことを検証する。
        """
        report = build_ziwei_report(date(1988, 5, 23), time(20, 0), sex="male")
        sec6 = report.split("## 6. 格局判定結果", 1)[1].split("## 7.", 1)[0]
        junchen_rows = [
            ln for ln in sec6.splitlines() if ln.startswith("| 君臣慶會格 |")
        ]
        self.assertEqual(len(junchen_rows), 3)
        row_d = [ln for ln in junchen_rows if "D（古典準拠）" in ln][0]
        self.assertIn("成立（計算）", row_d)
        self.assertNotIn("不成立（計算）", row_d)
        self.assertIn("紫微、左輔、右弼", row_d)


@requires_sxtwl
class TestZiweiReportUndetermined(unittest.TestCase):
    def test_da_xian_unknown_without_sex(self):
        """性別未指定では大限が判定不能として §4 と §8 に明示される"""
        report = build_ziwei_report(
            date(1990, 3, 24), time(10, 30), as_of=date(2026, 12, 6)
        )
        sec4 = report.split("## 4. 大限", 1)[1].split("## 5.", 1)[0]
        self.assertIn("判定不能", sec4)
        sec8 = report.split("## 8. 判定不能・未確定の一覧", 1)[1]
        self.assertIn("大限（順逆・開始年齢・12大限の配分）", sec8)
        # 流年は性別なしでも計算できる
        self.assertIn("流年命宮", report)

    def test_annual_unknown_without_as_of(self):
        """基準日未指定では流年が判定不能として §5 と §8 に明示される"""
        report = build_ziwei_report(date(1990, 3, 24), time(10, 30), sex="male")
        sec5 = report.split("## 5. 現在の流年", 1)[1].split("## 6.", 1)[0]
        self.assertIn("判定不能", sec5)
        self.assertIn("未指定のため計算していない", sec5)
        sec8 = report.split("## 8. 判定不能・未確定の一覧", 1)[1]
        self.assertIn("流年（流年命宮・流年四化）", sec8)


@requires_sxtwl
class TestZiweiReportTimeUnknown(unittest.TestCase):
    """時刻不明: 1990-03-24 (時刻なし) -> 部分結果レポート"""

    @classmethod
    def setUpClass(cls):
        cls.report = build_ziwei_report(date(1990, 3, 24), None)

    def test_partial_title_and_input(self):
        self.assertIn("部分結果：出生時刻不明", self.report)
        self.assertIn("出生時刻: 不明", self.report)
        # 命盤のセクションは出ない (部分結果の節立てになる)
        self.assertNotIn("## 2. 命盤（十二宮）", self.report)
        self.assertIn("## 2. 時刻不明でも決まる要素（部分結果）", self.report)

    def test_determined_elements_shown(self):
        sec2 = self.report.split("## 2. 時刻不明でも決まる要素", 1)[1].split("## 3.", 1)[0]
        # 生年四化の対象星 (庚: 禄太陽・権武曲・科太陰・忌天同)。落宮は判定不能
        self.assertIn("太陽", sec2)
        self.assertIn("判定不能", sec2)
        # 時刻なしで決まる星の配置: 禄存は申 (手照合済み)
        row = [ln for ln in sec2.splitlines() if ln.startswith("| 禄存 |")][0]
        self.assertIn("申", row)
        # 左輔は農暦2月 -> 巳 (手照合済み)
        row = [ln for ln in sec2.splitlines() if ln.startswith("| 左輔 |")][0]
        self.assertIn("巳", row)

    def test_unknown_section_lists_core_items(self):
        sec3 = self.report.split("## 3. 判定不能・未確定の一覧", 1)[1]
        for item in ("命宮", "身宮", "五行局", "14主星", "大限", "格局判定・飛化"):
            self.assertIn(item, sec3)
        self.assertIn("判定不能", sec3)

    def test_no_chart_content_leaks(self):
        """部分結果に命盤由来の内容 (五行局名・大限表) が混ざらない"""
        self.assertNotIn("土五局", self.report)
        self.assertNotIn("## 4. 大限", self.report)
        self.assertNotIn("飛化の発生記録: 全 48 件", self.report)


@requires_sxtwl
class TestZiweiReportCli(unittest.TestCase):
    def _run_cli(self, *args):
        env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run(
            [sys.executable, "-m", "meijutsu_engine.ziwei.report", *args],
            capture_output=True, text=True, env=env, cwd=str(ROOT),
        )

    def test_cli_with_time_sex_and_as_of(self):
        proc = self._run_cli(
            "1990-03-24", "10:30", "--sex", "male", "--as-of", "2026-12-06"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# 紫微斗数 構造化レポート", proc.stdout)
        self.assertIn("## 2. 命盤（十二宮）", proc.stdout)
        self.assertIn("土五局", proc.stdout)

    def test_cli_without_time_is_partial(self):
        proc = self._run_cli("1990-03-24")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("部分結果：出生時刻不明", proc.stdout)
        self.assertIn("判定不能", proc.stdout)

    def test_cli_bad_date_returns_error(self):
        proc = self._run_cli("1990-13-40")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)


if __name__ == "__main__":
    unittest.main()
