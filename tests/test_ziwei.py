"""紫微斗数 (Phase 7) のゴールデンケースと不変条件。

純粋計算 (紫微配置・命身宮・五虎遁・四化表・禄羊陀) は sxtwl なしで検証し、
農暦変換を伴う統合ケースは sxtwl がある環境でのみ実行する
(無い環境では skip。変換自体は近似で誤魔化さず明示エラーになる)。
"""
import unittest
from datetime import date, time
from unittest import mock

from meijutsu_engine import (
    MeijutsuConfig,
    ZiweiTimeUnknownError,
    build_ziwei_chart,
    build_ziwei_partial,
    enumerate_ziwei_candidates,
)
from meijutsu_engine.constants import BRANCHES, STEMS
from meijutsu_engine.ziwei import (
    LunarConversionUnavailable,
    bureau_of_pillar,
    main_star_placements,
    ming_shen_gong,
    palace_stem_index,
    sihua_for_year_stem,
    ziwei_branch_index,
)
from meijutsu_engine.ziwei import chart as ziwei_chart
from meijutsu_engine.ziwei import constants as Z
from meijutsu_engine.ziwei import lunar as ziwei_lunar


def branch_name(idx):
    return BRANCHES[idx]


class TestZiweiPlacement(unittest.TestCase):
    """紫微星の配置: 仕様の検算6例。"""

    def test_ziwei_examples(self):
        cases = [
            (2, 1, "丑"),  # 水二局 初一
            (2, 2, "寅"),  # 水二局 初二
            (3, 1, "辰"),  # 木三局 初一
            (4, 1, "亥"),  # 金四局 初一
            (5, 1, "午"),  # 土五局 初一
            (6, 1, "酉"),  # 火六局 初一
        ]
        for bureau, day, expected in cases:
            with self.subTest(bureau=bureau, day=day):
                self.assertEqual(branch_name(ziwei_branch_index(bureau, day)), expected)


class TestMingShenGong(unittest.TestCase):
    """命宮・身宮: ZW-001〜003 (正月 = 農暦1月)。"""

    def test_zw001_zi_hour_same_palace(self):
        ming, shen = ming_shen_gong(1, 0)  # 正月・子時
        self.assertEqual((branch_name(ming), branch_name(shen)), ("寅", "寅"))

    def test_zw002_chou_hour(self):
        ming, shen = ming_shen_gong(1, 1)  # 正月・丑時
        self.assertEqual((branch_name(ming), branch_name(shen)), ("丑", "卯"))

    def test_zw003_yin_hour(self):
        ming, shen = ming_shen_gong(1, 2)  # 正月・寅時
        self.assertEqual((branch_name(ming), branch_name(shen)), ("子", "辰"))

    def test_wu_hour_same_palace(self):
        # 午時 (h=6) も命身同宮になる
        ming, shen = ming_shen_gong(5, 6)
        self.assertEqual(ming, shen)


class TestPalaceStems(unittest.TestCase):
    """五虎遁: 10年干それぞれの寅宮の宮干。"""

    def test_five_tiger_escape(self):
        # 甲己->丙、乙庚->戊、丙辛->庚、丁壬->壬、戊癸->甲 (寅宮)
        expected = {
            "甲": "丙", "乙": "戊", "丙": "庚", "丁": "壬", "戊": "甲",
            "己": "丙", "庚": "戊", "辛": "庚", "壬": "壬", "癸": "甲",
        }
        for stem, exp in expected.items():
            with self.subTest(stem=stem):
                got = STEMS[palace_stem_index(STEMS.index(stem), BRANCHES.index("寅"))]
                self.assertEqual(got, exp)


class TestMainStars(unittest.TestCase):
    def test_tianfu_symmetry(self):
        # 天府 = (4 - 紫微) mod 12 (寅申軸対称) が全位置で成り立つ
        for z in range(12):
            with self.subTest(ziwei=z):
                placements = main_star_placements(z)
                self.assertEqual((placements["紫微"] + placements["天府"]) % 12, 4)

    def test_fourteen_stars_each_once(self):
        for z in range(12):
            placements = main_star_placements(z)
            self.assertEqual(sorted(placements.keys()), sorted(Z.MAIN_STARS))
            self.assertEqual(len(placements), 14)


class TestLuYangTuo(unittest.TestCase):
    """禄存・擎羊・陀羅: 10年干の対応表。"""

    def test_lu_cun_table(self):
        expected = {
            "甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
            "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子",
        }
        for stem, exp in expected.items():
            with self.subTest(stem=stem):
                got = branch_name(Z.LU_CUN_BY_YEAR_STEM[STEMS.index(stem)])
                self.assertEqual(got, exp)

    def test_yang_tuo_adjacent(self):
        stars = ziwei_chart._year_stem_stars(STEMS.index("甲"))
        self.assertEqual(branch_name(stars["禄存"]), "寅")
        self.assertEqual(branch_name(stars["擎羊"]), "卯")  # 禄存+1
        self.assertEqual(branch_name(stars["陀羅"]), "丑")  # 禄存-1


class TestSihua(unittest.TestCase):
    """生年四化: 基本表10年干とプロファイル上書き。"""

    def test_basic_table(self):
        expected = {
            "甲": {"化禄": "廉貞", "化権": "破軍", "化科": "武曲", "化忌": "太陽"},
            "乙": {"化禄": "天機", "化権": "天梁", "化科": "紫微", "化忌": "太陰"},
            "丙": {"化禄": "天同", "化権": "天機", "化科": "文昌", "化忌": "廉貞"},
            "丁": {"化禄": "太陰", "化権": "天同", "化科": "天機", "化忌": "巨門"},
            "戊": {"化禄": "貪狼", "化権": "太陰", "化科": "右弼", "化忌": "天機"},
            "己": {"化禄": "武曲", "化権": "貪狼", "化科": "天梁", "化忌": "文曲"},
            "庚": {"化禄": "太陽", "化権": "武曲", "化科": "太陰", "化忌": "天同"},
            "辛": {"化禄": "巨門", "化権": "太陽", "化科": "文曲", "化忌": "文昌"},
            "壬": {"化禄": "天梁", "化権": "紫微", "化科": "天府", "化忌": "武曲"},
            "癸": {"化禄": "破軍", "化権": "巨門", "化科": "太陰", "化忌": "貪狼"},
        }
        for stem, exp in expected.items():
            with self.subTest(stem=stem):
                self.assertEqual(sihua_for_year_stem(stem, "basic"), exp)

    def test_modern_override_geng(self):
        # 現代通行形: 庚の化科=天同、化忌=太陰 (基本表と入れ替わる)
        got = sihua_for_year_stem("庚", "modern")
        self.assertEqual(got, {"化禄": "太陽", "化権": "武曲", "化科": "天同", "化忌": "太陰"})

    def test_zhongzhou_overrides(self):
        self.assertEqual(sihua_for_year_stem("戊", "zhongzhou")["化科"], "太陽")
        self.assertEqual(sihua_for_year_stem("庚", "zhongzhou")["化科"], "天府")
        # 上書き対象外の干は基本表のまま
        self.assertEqual(sihua_for_year_stem("甲", "zhongzhou"), sihua_for_year_stem("甲", "basic"))

    def test_jielan_override(self):
        self.assertEqual(sihua_for_year_stem("壬", "jielan")["化科"], "左輔")
        self.assertEqual(sihua_for_year_stem("壬", "basic")["化科"], "天府")


class TestBureau(unittest.TestCase):
    def test_bureau_from_nayin(self):
        # 命宮干支の納音五行 -> 局数 (四柱側の納音表を再利用していることの確認)
        self.assertEqual(bureau_of_pillar(STEMS.index("丙"), BRANCHES.index("戌")), 5)  # 丙戌=屋上土 -> 土五局
        self.assertEqual(bureau_of_pillar(STEMS.index("甲"), BRANCHES.index("子")), 4)  # 甲子=海中金 -> 金四局


class TestConfigValidation(unittest.TestCase):
    def test_invalid_ziwei_settings_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(ziwei_leap_month_mode="GUESS")
        with self.assertRaises(ValueError):
            MeijutsuConfig(ziwei_sihua_profile="unknown_school")
        with self.assertRaises(ValueError):
            # 天魁天鉞の異本は未実装のため明示的に拒否される
            MeijutsuConfig(ziwei_kuai_yue_profile="other")


class TestLunarUnavailable(unittest.TestCase):
    def test_explicit_error_without_sxtwl(self):
        with mock.patch.object(ziwei_lunar, "_load_sxtwl", return_value=None):
            with self.assertRaises(LunarConversionUnavailable):
                ziwei_lunar.to_lunar(2024, 2, 10)


@unittest.skipUnless(ziwei_lunar.sxtwl_available(), "sxtwl が無い環境では農暦変換を伴うケースを skip")
class TestZiweiChartIntegration(unittest.TestCase):
    """農暦変換を伴う統合ケース (2024-02-10 = 農暦2024年正月初一)。"""

    def test_zw001_chart(self):
        c = build_ziwei_chart(date(2024, 2, 10), time(0, 0))
        self.assertEqual((c.lunar.year, c.lunar.month, c.lunar.day), (2024, 1, 1))
        self.assertEqual(c.palaces[0].branch, "寅")  # 命宮
        self.assertEqual([p.branch for p in c.palaces if p.is_shen], ["寅"])  # 身宮も寅

    def test_zw002_chart(self):
        c = build_ziwei_chart(date(2024, 2, 10), time(2, 0))
        self.assertEqual(c.palaces[0].branch, "丑")
        self.assertEqual([p.branch for p in c.palaces if p.is_shen], ["卯"])

    def test_zw003_chart(self):
        c = build_ziwei_chart(date(2024, 2, 10), time(4, 0))
        self.assertEqual(c.palaces[0].branch, "子")
        self.assertEqual([p.branch for p in c.palaces if p.is_shen], ["辰"])

    def test_palace_branches_unique(self):
        c = build_ziwei_chart(date(1990, 3, 24), time(10, 30))
        branches = [p.branch_index for p in c.palaces]
        self.assertEqual(len(set(branches)), 12)
        self.assertEqual([p.name for p in c.palaces], Z.PALACE_NAMES)

    def test_main_stars_placed_once_each(self):
        c = build_ziwei_chart(date(1990, 3, 24), time(10, 30))
        placed = [s for p in c.palaces for s in p.main_stars]
        self.assertEqual(sorted(placed), sorted(Z.MAIN_STARS))

    def test_known_chart_1990(self):
        # 1990-03-24 = 農暦1990年2月28日、巳時。手計算照合済み:
        # 命宮 = (2 + 1 - 5) mod 12 = 戌、命宮干支 丙戌 (納音 屋上土) -> 土五局
        c = build_ziwei_chart(date(1990, 3, 24), time(10, 30))
        self.assertEqual((c.lunar.month, c.lunar.day), (2, 28))
        self.assertEqual(c.palaces[0].branch, "戌")
        self.assertEqual(c.palaces[0].pillar_name, "丙戌")
        self.assertEqual(c.bureau, 5)
        self.assertEqual(c.year_stem + c.year_branch, "庚午")
        self.assertEqual(c.sihua, {"化禄": "太陽", "化権": "武曲", "化科": "太陰", "化忌": "天同"})

    def test_leap_month_modes(self):
        # 2023-03-23 = 農暦2023年閏二月2日
        base = date(2023, 3, 23)
        same = build_ziwei_chart(base, time(0, 0), MeijutsuConfig(ziwei_leap_month_mode="WHOLE_SAME_MONTH"))
        nxt = build_ziwei_chart(base, time(0, 0), MeijutsuConfig(ziwei_leap_month_mode="WHOLE_NEXT_MONTH"))
        split = build_ziwei_chart(base, time(0, 0), MeijutsuConfig(ziwei_leap_month_mode="SPLIT_15"))
        self.assertTrue(same.lunar.is_leap)
        self.assertEqual(same.effective_lunar_month, 2)
        self.assertEqual(nxt.effective_lunar_month, 3)
        self.assertEqual(split.effective_lunar_month, 2)  # 2日 (十五日以前) は本月扱い
        # 紫微配置の日は実際の農暦日 (2日) を維持する: 有効月が変わっても日は同じ
        self.assertEqual(same.lunar.day, nxt.lunar.day)

    def test_time_unknown_raises(self):
        with self.assertRaises(ZiweiTimeUnknownError):
            build_ziwei_chart(date(1990, 3, 24), None)

    def test_partial_has_no_main_stars(self):
        p = build_ziwei_partial(date(1990, 3, 24))
        self.assertFalse(hasattr(p, "palaces"))
        self.assertFalse(hasattr(p, "ming_gong_branch"))
        self.assertFalse(hasattr(p, "bureau"))
        # 時刻なしで決まる要素だけが返る
        self.assertEqual(p.year_stem + p.year_branch, "庚午")
        self.assertEqual(p.determined_stars["禄存"], "申")
        self.assertEqual(p.determined_stars["左輔"], "巳")  # 農暦2月 -> 辰+(2-1)=巳
        self.assertIn("命宮", p.undetermined)
        self.assertIn("14主星", p.undetermined)
        d = p.as_dict()
        self.assertNotIn("palaces", d)

    def test_enumerate_candidates(self):
        charts = enumerate_ziwei_candidates(date(1990, 3, 24))
        self.assertEqual(len(charts), 12)
        self.assertEqual({c.hour_branch_index for c in charts}, set(range(12)))
        for c in charts:
            placed = [s for p in c.palaces for s in p.main_stars]
            self.assertEqual(sorted(placed), sorted(Z.MAIN_STARS))


if __name__ == "__main__":
    unittest.main()
