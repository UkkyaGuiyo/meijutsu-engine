"""算命学 (Phase 13) の構造化レポートのテスト。

既知命式 1990-03-24 (三柱 庚午・己卯・戊子、選択蔵干 己・乙・癸、
人体図 8 星、生年天中殺の成立、大運は男性で順行・4歳運) については
test_sanmei / test_sanmei_timeline で手計算照合済みの値を期待値とする。
検証の観点 (四柱推命側 test_report・紫微斗数側 test_ziwei_report と共通):
- 必須セクション (1〜8) と確度表示 (確定／候補／判定不能) がある
- 主要項目 (三柱・選択蔵干・8星・天中殺・異常干支・位相・大運表) が転記される
- 性別未指定時に大運が判定不能と明示される
- 占断の文章を創作していない (吉凶断定の語がレポートに出ない)
"""
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.sanmei import build_sanmei_report

ROOT = Path(__file__).resolve().parent.parent


class TestSanmeiReportGolden(unittest.TestCase):
    """1990-03-24・男性・基準日 2026-12-06 のレポート。"""

    def setUp(self):
        self.report = build_sanmei_report(
            date(1990, 3, 24), sex="male", as_of=date(2026, 12, 6)
        )

    def test_required_sections_present(self):
        for i in range(1, 9):
            self.assertIn(f"## {i}. ", self.report)
        self.assertIn("# 算命学 構造化レポート", self.report)

    def test_certainty_tags_present(self):
        self.assertIn("確定（計算）", self.report)
        self.assertIn("候補（流派依存）", self.report)
        self.assertIn("判定不能", self.report)

    def test_input_section(self):
        sec1 = self.report.split("## 2. ", 1)[0]
        # 出生時刻を使わない体系であることの明示
        self.assertIn("出生時刻: 使用しない", sec1)
        self.assertIn("三柱方式", sec1)
        # 使用した設定 (境界ポリシー・二十八元・丸め方式・伴星)
        self.assertIn("境界ポリシー: whole_civil_date", sec1)
        self.assertIn("二十八元プロファイル: takao", sec1)
        self.assertIn("丸め方式: round_half_up", sec1)
        self.assertIn("伴星（右肩）: 無効", sec1)
        self.assertIn("性別: male", sec1)
        self.assertIn("判定基準日", sec1)
        self.assertIn("2026-12-06", sec1)

    def test_in_on_pillars_and_hidden_stems(self):
        sec2 = self.report.split("## 2. ", 1)[1].split("## 3. ", 1)[0]
        self.assertIn("1990-03-06", sec2)  # 直前の節入り日 (驚蟄)
        self.assertIn("18 日", sec2)       # 節入りからの経過日数
        for pillar in ("庚午", "己卯", "戊子"):
            self.assertIn(pillar, sec2)
        # 選択蔵干 (二十八元): 年柱 己・月柱 乙・日柱 癸
        self.assertIn("| 年柱 | 庚午 | 庚 | 午 | 己 |", sec2)
        self.assertIn("| 月柱 | 己卯 | 己 | 卯 | 乙 |", sec2)
        self.assertIn("| 日柱 | 戊子 | 戊 | 子 | 癸 |", sec2)

    def test_body_chart_eight_stars(self):
        sec3 = self.report.split("## 3. ", 1)[1].split("## 4. ", 1)[0]
        # 主星 5: 頭=鳳閣星、右手=司禄星、胸=牽牛星、左手=石門星、腹=石門星
        for star in ("鳳閣星", "司禄星", "牽牛星", "石門星"):
            self.assertIn(star, sec3)
        # 従星 3 (エネルギー点つき): 左肩=天将星12、右足=天恍星7、左足=天報星3
        self.assertIn("| 左肩 | 従星 | 天将星 | 12 |", sec3)
        self.assertIn("| 右足 | 従星 | 天恍星 | 7 |", sec3)
        self.assertIn("| 左足 | 従星 | 天報星 | 3 |", sec3)
        # 導出に使った組み合わせの表示
        self.assertIn("日干×年干", sec3)
        self.assertIn("日干×月支蔵干", sec3)
        self.assertIn("日干×日支", sec3)
        # 伴星は初期値で無効 → 右肩は配置していない旨
        self.assertIn("右肩（伴星）", sec3)
        self.assertIn("配置していない", sec3)

    def test_companion_star_enabled(self):
        cfg = MeijutsuConfig(sanmei_companion_star=True)
        report = build_sanmei_report(date(1990, 3, 24), sex="male", config=cfg)
        sec3 = report.split("## 3. ", 1)[1].split("## 4. ", 1)[0]
        # 伴星 (年干 庚 の干合相手 乙 × 日干 戊 → 牽牛星) が右肩に出る
        self.assertIn("| 右肩 | 主星（伴星） | 牽牛星 |", sec3)
        self.assertIn("伴星（右肩）: 有効", report.split("## 2. ", 1)[0])

    def test_tenchusatsu_section(self):
        sec4 = self.report.split("## 4. ", 1)[1].split("## 5. ", 1)[0]
        self.assertIn("午・未", sec4)  # 日干支の天中殺 2 支
        # core: 生年は成立、生月は不成立 ― 両方を区別して転記する
        self.assertIn("| 生年天中殺 |", sec4)
        self.assertIn("成立（計算）", sec4)
        self.assertIn("| 生月天中殺 |", sec4)
        self.assertIn("不成立（計算）", sec4)
        # extended の類型もすべて載る (この命式では全て不成立)
        for name in ("生日天中殺", "日座天中殺", "日居天中殺", "互換天中殺",
                     "同中殺", "宿命二中殺", "全中殺"):
            self.assertIn(f"| {name} |", sec4)

    def test_abnormal_section(self):
        sec5 = self.report.split("## 5. ", 1)[1].split("## 6. ", 1)[0]
        self.assertIn("| 日柱 | 戊子 | 暗合異常干支 |", sec5)
        self.assertIn("| 年柱 | 庚午 | 該当なし |", sec5)
        self.assertIn("| 月柱 | 己卯 | 該当なし |", sec5)

    def test_abnormal_none_chart(self):
        # 1990-01-01 (己巳・丙子・丙寅) は異常干支の該当が無い命式
        report = build_sanmei_report(date(1990, 1, 1), sex="male")
        sec5 = report.split("## 5. ", 1)[1].split("## 6. ", 1)[0]
        self.assertIn("該当なし: 高尾系13種の固定表に一致する干支は命式内に無い", sec5)
        # 暗合異常干支が無い命式では、従星再計算の未確定項目は §8 に載らない
        sec8 = report.split("## 8. ", 1)[1]
        self.assertNotIn("暗合異常干支に伴う十二大従星の再計算", sec8)

    def test_phases_section(self):
        sec6 = self.report.split("## 6. ", 1)[1].split("## 7. ", 1)[0]
        # 既知例の宿命内位相: 破 (年月)・冲動 (年日)・旺気刑 (月日)
        self.assertIn("| 散法 | 破 | 午卯 | 年柱・月柱 |", sec6)
        self.assertIn("| 散法 | 冲動 | 午子 | 年柱・日柱 |", sec6)
        self.assertIn("| 散法 | 刑 |", sec6)
        self.assertIn("旺気刑", sec6)

    def test_da_yun_table(self):
        sec7 = self.report.split("## 7. ", 1)[1].split("## 8. ", 1)[0]
        self.assertIn("順逆: 順行", sec7)
        self.assertIn("起運年齢: 4 歳運", sec7)
        # 初運は月柱の次 庚辰 (4〜13歳)、主星 鳳閣星・従星 天南星
        self.assertIn("| 1 | 4〜13 歳 | 庚辰 | 鳳閣星 | 天南星 | 10 |", sec7)
        # 3運目 壬午・4運目 癸未 は大運天中殺に該当
        self.assertIn("| 3 | 24〜33 歳 | 壬午 |", sec7)
        self.assertIn("| 4 | 34〜43 歳 | 癸未 |", sec7)
        rows = [ln for ln in sec7.splitlines() if "該当" in ln and ln.startswith("|")]
        self.assertEqual(len(rows), 2)
        # 基準日 2026-12-06 の満年齢 36 歳 → 現在の大運は 4 運目 癸未
        # (データ行のみを対象にし、ヘッダ行の「現在」列名は数えない)
        data_rows = [ln for ln in sec7.splitlines()
                     if ln.startswith("| ") and ln.split("|")[1].strip().isdigit()]
        current_rows = [ln for ln in data_rows if ln.rstrip().endswith("現在 |")]
        self.assertEqual(len(current_rows), 1)
        self.assertIn("癸未", current_rows[0])

    def test_unknown_section(self):
        sec8 = self.report.split("## 8. ", 1)[1]
        self.assertIn("二十八元の朱学院方式プロファイル", sec8)
        self.assertIn("異常干支の朱学院7種", sec8)
        self.assertIn("天剋地冲・暗合", sec8)
        # この命式には暗合異常干支 (日柱 戊子) があるため従星再計算も載る
        self.assertIn("暗合異常干支に伴う十二大従星の再計算", sec8)
        # 性別・基準日を指定したレポートでは大運は判定不能に載らない
        self.assertNotIn("大運（順逆・干支列・起運年齢）", sec8)
        self.assertNotIn("現在の大運", sec8)

    def test_no_fortune_telling_prose(self):
        """占断の文章を創作していない: 吉凶断定の語がレポートに出ない"""
        for word in ("吉です", "凶です", "大吉", "運が良い", "運が悪い", "幸運"):
            self.assertNotIn(word, self.report)


class TestSanmeiReportUnknownSex(unittest.TestCase):
    def setUp(self):
        self.report = build_sanmei_report(date(1990, 3, 24))

    def test_da_yun_unknown_without_sex(self):
        sec7 = self.report.split("## 7. ", 1)[1].split("## 8. ", 1)[0]
        self.assertIn("判定不能", sec7)
        self.assertIn("性別が未指定のため順逆を確定できず", sec7)
        # 大運表そのものは出ない
        self.assertNotIn("庚辰", sec7)
        sec8 = self.report.split("## 8. ", 1)[1]
        self.assertIn("大運（順逆・干支列・起運年齢）", sec8)

    def test_other_sections_still_present(self):
        # 性別が無くても陰占・陽占・天中殺は通常どおり出る (時刻・性別に依存しない)
        self.assertIn("庚午", self.report)
        self.assertIn("鳳閣星", self.report)
        self.assertIn("生年天中殺", self.report)


class TestSanmeiReportCurrentUnknown(unittest.TestCase):
    def test_current_da_yun_unknown_without_as_of(self):
        # 性別あり・基準日なし: 大運表は出るが現在の大運は判定不能に載る
        report = build_sanmei_report(date(1990, 3, 24), sex="male")
        sec7 = report.split("## 7. ", 1)[1].split("## 8. ", 1)[0]
        self.assertIn("庚辰", sec7)
        # データ行 (ヘッダ行を除く) のどこにも「現在」の印は付かない
        data_rows = [ln for ln in sec7.splitlines()
                     if ln.startswith("| ") and ln.split("|")[1].strip().isdigit()]
        self.assertEqual(len(data_rows), 10)
        for ln in data_rows:
            self.assertFalse(ln.rstrip().endswith("現在 |"))
        sec8 = report.split("## 8. ", 1)[1]
        self.assertIn("現在の大運", sec8)


class TestSanmeiReportCli(unittest.TestCase):
    def _run_cli(self, *args):
        env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"}
        return subprocess.run(
            [sys.executable, "-m", "meijutsu_engine.sanmei.report", *args],
            capture_output=True, text=True, env=env, cwd=str(ROOT),
        )

    def test_cli_with_sex_and_as_of(self):
        proc = self._run_cli(
            "1990-03-24", "--sex", "male", "--as-of", "2026-12-06"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("# 算命学 構造化レポート", proc.stdout)
        self.assertIn("## 2. 陰占", proc.stdout)
        self.assertIn("庚午", proc.stdout)
        self.assertIn("## 7. 大運", proc.stdout)

    def test_cli_without_sex(self):
        proc = self._run_cli("1990-03-24")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("判定不能", proc.stdout)

    def test_cli_bad_date_returns_error(self):
        proc = self._run_cli("1990-13-40")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("入力形式エラー", proc.stderr)


if __name__ == "__main__":
    unittest.main()
