"""河洛命理 (Phase 30) のテスト。

ゴールデンは原典巻 1 の計算例: 四柱が 甲子・丁卯・庚申・庚辰、
陽年生まれの男性、辰時 -> 天数 31・地数 34、還元で 6 = 乾・4 = 巽、
先天卦は天風姤 (44 番)、元堂は上爻 (上九)、後天卦は風沢中孚 (61 番)
で元堂は第 3 爻。この四柱になる実在の日時として 1984-03-27 08:00
(辰時) を使う (当テストで四柱そのものも検証する)。
"""
from __future__ import annotations

import unittest
from datetime import date

from meijutsu_engine import build_chart
from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.karaku import (
    KarakuChartInput,
    compute_karaku_chart,
    derive_kouten,
    enumerate_karaku_candidates,
    find_gendo,
    five_life,
    make_hexagram,
    reduce_number,
    resolve_trigram,
    sangen_for_year,
)
from meijutsu_engine.karaku.constants import (
    BRANCH_HETU_NUMBERS,
    HEXAGRAM_NAMES,
    HEXAGRAM_NUMBER,
    STEM_LUOSHU_NUMBER,
)


class TestConversionTables(unittest.TestCase):
    def test_stem_luoshu_numbers(self):
        self.assertEqual(
            STEM_LUOSHU_NUMBER,
            {"甲": 6, "乙": 2, "丙": 8, "丁": 7, "戊": 1,
             "己": 9, "庚": 3, "辛": 4, "壬": 6, "癸": 2},
        )

    def test_branch_hetu_numbers(self):
        self.assertEqual(BRANCH_HETU_NUMBERS["子"], (1, 6))
        self.assertEqual(BRANCH_HETU_NUMBERS["亥"], (1, 6))
        self.assertEqual(BRANCH_HETU_NUMBERS["寅"], (3, 8))
        self.assertEqual(BRANCH_HETU_NUMBERS["卯"], (3, 8))
        self.assertEqual(BRANCH_HETU_NUMBERS["巳"], (2, 7))
        self.assertEqual(BRANCH_HETU_NUMBERS["午"], (2, 7))
        self.assertEqual(BRANCH_HETU_NUMBERS["申"], (4, 9))
        self.assertEqual(BRANCH_HETU_NUMBERS["酉"], (4, 9))
        for b in "辰戌丑未":
            self.assertEqual(BRANCH_HETU_NUMBERS[b], (5, 10))
        self.assertEqual(len(BRANCH_HETU_NUMBERS), 12)

    def test_hexagram_table_is_complete(self):
        self.assertEqual(len(HEXAGRAM_NUMBER), 64)
        self.assertEqual(sorted(HEXAGRAM_NUMBER.values()), list(range(1, 65)))
        self.assertEqual(len(HEXAGRAM_NAMES), 64)
        for (upper, lower), number in HEXAGRAM_NUMBER.items():
            hexa = make_hexagram(upper, lower)
            self.assertEqual(hexa.number, number)
            self.assertEqual(hexa.name, HEXAGRAM_NAMES[number])


class TestReduction(unittest.TestCase):
    def test_examples_from_spec(self):
        r = reduce_number(31, 25)
        self.assertEqual((r.remainder, r.digit), (6, 6))
        r = reduce_number(35, 25)
        self.assertEqual((r.remainder, r.digit), (10, 1))
        r = reduce_number(34, 30)
        self.assertEqual((r.remainder, r.digit), (4, 4))
        r = reduce_number(40, 30)
        self.assertEqual((r.remainder, r.digit), (10, 1))
        r = reduce_number(60, 30)
        self.assertEqual((r.remainder, r.digit), (30, 3))

    def test_trace_is_kept(self):
        r = reduce_number(60, 30)
        self.assertEqual(r.trace, (60, 30))
        r = reduce_number(35, 25)
        self.assertEqual(r.trace, (35, 10))

    def test_digit_always_1_to_9(self):
        for base in (25, 30):
            for value in range(0, 200):
                if value == 0:
                    continue
                self.assertIn(reduce_number(value, base).digit, range(1, 10))


class TestSangenAndKigu(unittest.TestCase):
    def test_sangen_cycle(self):
        self.assertEqual(sangen_for_year(1624), "下元")
        self.assertEqual(sangen_for_year(1684), "上元")
        self.assertEqual(sangen_for_year(1744), "中元")
        self.assertEqual(sangen_for_year(1804), "下元")
        self.assertEqual(sangen_for_year(1864), "上元")
        self.assertEqual(sangen_for_year(1924), "中元")
        self.assertEqual(sangen_for_year(1984), "下元")

    def test_kigu_table(self):
        # 上元: 陽男=艮・陰男=艮・陽女=坤・陰女=坤
        self.assertEqual(resolve_trigram(5, "上元", True, "male").trigram, "艮")
        self.assertEqual(resolve_trigram(5, "上元", False, "male").trigram, "艮")
        self.assertEqual(resolve_trigram(5, "上元", True, "female").trigram, "坤")
        self.assertEqual(resolve_trigram(5, "上元", False, "female").trigram, "坤")
        # 中元: 陽男=艮・陰男=坤・陽女=坤・陰女=艮
        self.assertEqual(resolve_trigram(5, "中元", True, "male").trigram, "艮")
        self.assertEqual(resolve_trigram(5, "中元", False, "male").trigram, "坤")
        self.assertEqual(resolve_trigram(5, "中元", True, "female").trigram, "坤")
        self.assertEqual(resolve_trigram(5, "中元", False, "female").trigram, "艮")
        # 下元: 陽男=離・陰男=離・陽女=兌・陰女=兌
        self.assertEqual(resolve_trigram(5, "下元", True, "male").trigram, "離")
        self.assertEqual(resolve_trigram(5, "下元", False, "male").trigram, "離")
        self.assertEqual(resolve_trigram(5, "下元", True, "female").trigram, "兌")
        self.assertEqual(resolve_trigram(5, "下元", False, "female").trigram, "兌")

    def test_kigu_gender_unknown_gives_candidates(self):
        res = resolve_trigram(5, "下元", True, None)
        self.assertIsNone(res.trigram)
        self.assertEqual(set(res.candidates), {"離", "兌"})
        self.assertTrue(res.via_kigu)

    def test_non_center_numbers(self):
        self.assertEqual(resolve_trigram(6, "下元", True, "male").trigram, "乾")
        self.assertEqual(resolve_trigram(1, "下元", True, "male").trigram, "坎")


class TestGendo(unittest.TestCase):
    def test_shi_hexagram_table(self):
        # 地水師 (陽爻 1 本) の陽時: 子・丑=二爻、寅=初爻、卯=三爻、
        # 辰=四爻、巳=五爻
        shi = make_hexagram("坤", "坎")
        self.assertEqual(shi.name, "地水師")
        expected = {0: 2, 1: 2, 2: 1, 3: 3, 4: 4, 5: 5}
        for hour_branch, position in expected.items():
            g = find_gendo(shi, hour_branch)
            self.assertEqual(g.status, "確定")
            self.assertEqual(g.position, position, f"hour_branch={hour_branch}")

    def test_pure_hexagrams_undetermined(self):
        for name in ("乾", "坤"):
            hexa = make_hexagram(name, name)
            for hour_branch in (0, 3, 6, 9):
                g = find_gendo(hexa, hour_branch)
                self.assertEqual(g.status, "未確定")
                self.assertIsNone(g.position)

    def test_yin_hour_counts_yin_lines_from_wu(self):
        # 姤 (陰爻 1 本 = 初爻) の陰時: 午・未=初爻、申=二爻、酉=三爻、
        # 戌=四爻、亥=五爻 (対象 1 本を 2 回数えた後に陽爻を初爻側から)
        gou = make_hexagram("乾", "巽")
        expected = {6: 1, 7: 1, 8: 2, 9: 3, 10: 4, 11: 5}
        for hour_branch, position in expected.items():
            g = find_gendo(gou, hour_branch)
            self.assertEqual(g.position, position, f"hour_branch={hour_branch}")


class TestGoldenChart(unittest.TestCase):
    """原典巻 1 の例: 甲子・丁卯・庚申・庚辰、陽男、辰時。"""

    @classmethod
    def setUpClass(cls):
        cls.chart = compute_karaku_chart(
            KarakuChartInput(1984, 3, 27, hour=8, gender="male")
        )

    def test_pillars_match_golden(self):
        b = self.chart.bazi_chart
        self.assertEqual(
            (b.year_pillar.name, b.month_pillar.name,
             b.day_pillar.name, b.hour_pillar.name),
            ("甲子", "丁卯", "庚申", "庚辰"),
        )

    def test_numbers(self):
        bd = self.chart.breakdown
        self.assertEqual([e.number for e in bd.stem_entries], [6, 7, 3, 3])
        self.assertEqual(
            [e.numbers for e in bd.branch_entries],
            [(1, 6), (3, 8), (4, 9), (5, 10)],
        )
        self.assertEqual(bd.tian_shu, 31)
        self.assertEqual(bd.di_shu, 34)
        self.assertFalse(bd.partial)

    def test_reduction_and_trigrams(self):
        self.assertEqual(self.chart.tian_reduction.digit, 6)
        self.assertEqual(self.chart.di_reduction.digit, 4)
        self.assertEqual(self.chart.tian_resolution.trigram, "乾")
        self.assertEqual(self.chart.di_resolution.trigram, "巽")

    def test_senten(self):
        senten = self.chart.senten
        self.assertIsNotNone(senten)
        self.assertEqual(senten.name, "天風姤")
        self.assertEqual(senten.number, 44)
        self.assertEqual(self.chart.senten_status, "確定")

    def test_gendo(self):
        g = self.chart.gendo
        self.assertEqual(g.status, "確定")
        self.assertEqual(g.position, 6)
        self.assertEqual(g.name, "上九")

    def test_kouten(self):
        k = self.chart.kouten
        self.assertEqual(k.status, "確定")
        self.assertEqual(k.hexagram.name, "風澤中孚")
        self.assertEqual(k.hexagram.number, 61)
        self.assertEqual(k.gendo_position, 3)

    def test_sangen_is_xiayuan(self):
        self.assertEqual(self.chart.sangen, "下元")

    def test_genki(self):
        tian, di = self.chart.genki
        self.assertEqual((tian.char, tian.trigram), ("甲", "乾"))
        self.assertIn("先天卦の上卦", tian.present_in)
        self.assertEqual((di.char, di.trigram), ("子", "坎"))
        self.assertEqual(di.present_in, ())

    def test_kako(self):
        # 1984-03-27 は春分の後・夏至の前 -> 震
        self.assertEqual(self.chart.kako.status, "確定")
        self.assertEqual(self.chart.kako.trigram, "震")

    def test_five_life_split(self):
        # 甲子年: 年干 (甲) は木、年支 (子) は水で異なるため一意に決めない
        fl = self.chart.five_life_result
        self.assertEqual(fl.by_stem, "木")
        self.assertEqual(fl.by_branch, "水")
        self.assertIsNone(fl.element)
        for rel in self.chart.relations:
            self.assertIsNone(rel.relation)
            self.assertEqual(rel.status, "判定不能")


class TestFiveLife(unittest.TestCase):
    def test_agreeing_year(self):
        fl = five_life("庚", "申")
        self.assertEqual(fl.element, "金")
        self.assertEqual(fl.status, "確定")


class TestGenderUnknown(unittest.TestCase):
    def test_candidates_returned(self):
        chart = compute_karaku_chart(
            KarakuChartInput(1984, 3, 27, hour=8, gender=None)
        )
        self.assertEqual(chart.senten_status, "候補")
        self.assertIsNone(chart.senten)
        names = {h.name for h in chart.senten_candidates}
        # 陽年: 男性なら天風姤、女性なら上下が逆の風天小畜
        self.assertEqual(names, {"天風姤", "風天小畜"})
        self.assertIsNone(chart.gendo)
        self.assertIsNone(chart.kouten)


class TestTimeUnknown(unittest.TestCase):
    def test_partial_only(self):
        chart = compute_karaku_chart(
            KarakuChartInput(1984, 3, 27, hour=None, gender="male")
        )
        self.assertFalse(chart.time_known)
        bd = chart.breakdown
        self.assertTrue(bd.partial)
        # 三柱分: 天干 6・7・3、地支ペア (1,6)・(3,8)・(4,9)
        self.assertEqual(len(bd.stem_entries), 3)
        self.assertEqual(len(bd.branch_entries), 3)
        self.assertEqual(bd.tian_shu, 23)  # 奇数: 7・3・1・3・9
        self.assertEqual(bd.di_shu, 24)  # 偶数: 6・6・8・4
        self.assertIsNone(chart.tian_reduction)
        self.assertIsNone(chart.di_reduction)
        self.assertIsNone(chart.senten)
        self.assertEqual(chart.senten_status, "判定不能")
        self.assertIsNone(chart.gendo)
        self.assertIsNone(chart.kouten)
        # 時刻に依存しない項目は返る
        self.assertEqual(chart.kako.trigram, "震")
        self.assertEqual(chart.genki[0].trigram, "乾")
        self.assertTrue(chart.unresolved)

    def test_candidates_enumeration_is_separate(self):
        cands = enumerate_karaku_candidates(date(1984, 3, 27), gender="male")
        self.assertEqual(len(cands), 12)
        self.assertEqual([b for b, _ in cands], list("子丑寅卯辰巳午未申酉戌亥"))
        for _, chart in cands:
            self.assertTrue(chart.time_known)


class TestSanzhizun(unittest.TestCase):
    def test_kouten_undetermined_for_high_gendo(self):
        kan = make_hexagram("坎", "坎")  # 坎為水 (29)
        self.assertEqual(kan.number, 29)
        # 元堂が第 5 爻にあるケースを直接作る
        from meijutsu_engine.karaku import GendoResult

        gendo = GendoResult(
            status="確定", position=5, name="九五", hour_branch="辰",
            hour_is_yang=True, target_is_yang=True,
            target_positions=(2, 5), sequence=(2, 5, 2, 5, 1, 3),
        )
        result = derive_kouten(kan, gendo)
        self.assertEqual(result.status, "未確定")
        self.assertIsNone(result.hexagram)

    def test_kouten_normal_for_low_gendo(self):
        kan = make_hexagram("坎", "坎")
        from meijutsu_engine.karaku import GendoResult

        gendo = GendoResult(
            status="確定", position=2, name="九二", hour_branch="子",
            hour_is_yang=True, target_is_yang=True,
            target_positions=(2, 5), sequence=(2, 5, 2, 5, 1, 3),
        )
        result = derive_kouten(kan, gendo)
        self.assertEqual(result.status, "確定")
        self.assertEqual(result.gendo_position, 5)


class TestConfig(unittest.TestCase):
    def test_profile_default(self):
        self.assertEqual(MeijutsuConfig().karaku_profile, "shiyingxuan_1632")

    def test_unknown_profile_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(karaku_profile="modern")


if __name__ == "__main__":
    unittest.main()
