"""0学占い (Phase 39) のテスト。

検証範囲:
- ゴールデンケース (公開資料の計算例): 1985-09-23 は交叉数 39
  から運命数 2・土王星・陰・天王星、1980-06-27 は交叉数 41 から
  運命数 8・土王星・陽・土星。JDN 仮説でも同じ運命数になること
- 運命数の境界値 (1・10・11・…・60・61→1・120→60) と六王星
- 12 支配星の対応表 (六王星 x 陰陽) の全件
- 0学星座 (出生年の十二支との対応)
- 12 運命期の順序・季節・0地帯
- 年運: 公式の 2026 年版ガイドの掲載例 5 星と一致すること、
  基準年の無い 7 星では判定不能が返ること
- 性別が支配星の計算に影響しないこと
- 未確定項目が理由付きで返ること

出典: notes/elis_research_16_zerogaku.md (E.L.I.S. 調査 #16)
"""
from __future__ import annotations

import unittest
from datetime import date

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.zerogaku.chart import (
    annual_fortune,
    birth_branch_of_year,
    build_zerogaku_chart,
    fate_number_from_cross,
    fate_number_from_jdn,
    reduce_fate_number,
    unresolved_items,
)
from meijutsu_engine.zerogaku.constants import (
    ANNUAL_ANCHOR_YEARS,
    ANNUAL_EXAMPLES_2026,
    BRANCH_TO_SIGN,
    DOMINANT_STAR_NAMES,
    DOMINANT_STAR_TABLE,
    FATE_NUMBER_METHOD_CROSS_TABLE,
    FATE_NUMBER_METHOD_JDN_HYPOTHESIS,
    FORTUNE_PHASES,
    KING_STAR_NAMES,
    PHASE_SEASONS,
    ZERO_ZONE_PHASES,
    dominant_star_of,
    is_zero_zone,
    king_star_of_fate_number,
    phase_at,
    season_of_phase,
    sign_of_branch,
    yin_yang_of_year,
)


class TestGoldenCases(unittest.TestCase):
    def test_case_a_official(self):
        # 御射山令元『0学占い 海王星』(2016) の算出例: 交叉数 39
        chart = build_zerogaku_chart(date(1985, 9, 23), cross_number=39)
        self.assertEqual(chart.fate_number, 2)
        self.assertEqual(chart.fate_number_method, FATE_NUMBER_METHOD_CROSS_TABLE)
        self.assertEqual(chart.cross_number, 39)
        self.assertEqual(chart.king_star, "土王星")
        self.assertEqual(chart.yin_yang, "陰")  # 1985 は奇数年
        self.assertEqual(chart.dominant_star, "天王星")
        self.assertEqual(chart.birth_branch, "丑")
        self.assertEqual(chart.birth_sign, "牡牛座")

    def test_case_a_jdn_hypothesis_agrees(self):
        # JDN 仮説でも運命数 2 になる (仮説であることは明示される)
        self.assertEqual(fate_number_from_jdn(date(1985, 9, 23)), 2)
        chart = build_zerogaku_chart(date(1985, 9, 23))
        self.assertEqual(chart.fate_number, 2)
        self.assertEqual(
            chart.fate_number_method, FATE_NUMBER_METHOD_JDN_HYPOTHESIS
        )
        self.assertIn("仮説", chart.fate_number_basis)
        self.assertEqual(chart.dominant_star, "天王星")

    def test_case_b_official(self):
        # 第三者資料 (占ist) の計算例: 交叉数 41
        chart = build_zerogaku_chart(date(1980, 6, 27), cross_number=41)
        self.assertEqual(chart.fate_number, 8)
        self.assertEqual(chart.fate_number_method, FATE_NUMBER_METHOD_CROSS_TABLE)
        self.assertEqual(chart.king_star, "土王星")
        self.assertEqual(chart.yin_yang, "陽")  # 1980 は偶数年
        self.assertEqual(chart.dominant_star, "土星")
        self.assertEqual(chart.birth_branch, "申")
        self.assertEqual(chart.birth_sign, "ヘラクレス座")

    def test_case_b_jdn_hypothesis_agrees(self):
        self.assertEqual(fate_number_from_jdn(date(1980, 6, 27)), 8)
        chart = build_zerogaku_chart(date(1980, 6, 27))
        self.assertEqual(chart.fate_number, 8)
        self.assertEqual(chart.dominant_star, "土星")


class TestFateNumber(unittest.TestCase):
    def test_boundaries(self):
        # 加算結果 -> 運命数 -> 六王星 (調査 #16 の境界値テスト)
        cases = [
            (1, 1, "土王星"), (10, 10, "土王星"),
            (11, 11, "金王星"), (20, 20, "金王星"),
            (21, 21, "火王星"), (30, 30, "火王星"),
            (31, 31, "月王星"), (40, 40, "月王星"),
            (41, 41, "木王星"), (50, 50, "木王星"),
            (51, 51, "水王星"), (59, 59, "水王星"),
            (60, 60, "水王星"),      # 60 は 60 のまま
            (61, 1, "土王星"),       # 61 以上は 60 を引く
            (120, 60, "水王星"),
        ]
        for total, expected_n, expected_king in cases:
            with self.subTest(total=total):
                n = reduce_fate_number(total)
                self.assertEqual(n, expected_n)
                self.assertEqual(king_star_of_fate_number(n), expected_king)

    def test_king_star_full_sweep(self):
        expected = (
            ["土王星"] * 10 + ["金王星"] * 10 + ["火王星"] * 10
            + ["月王星"] * 10 + ["木王星"] * 10 + ["水王星"] * 10
        )
        for n in range(1, 61):
            self.assertEqual(king_star_of_fate_number(n), expected[n - 1])
        self.assertEqual(
            KING_STAR_NAMES,
            ("土王星", "金王星", "火王星", "月王星", "木王星", "水王星"),
        )

    def test_king_star_out_of_range(self):
        for bad in (0, 61, -1):
            with self.assertRaises(ValueError):
                king_star_of_fate_number(bad)

    def test_from_cross_validation(self):
        with self.assertRaises(ValueError):
            fate_number_from_cross(0, 15)
        with self.assertRaises(ValueError):
            fate_number_from_cross(61, 15)
        with self.assertRaises(ValueError):
            fate_number_from_cross(39, 0)
        with self.assertRaises(ValueError):
            fate_number_from_cross(39, 32)

    def test_jdn_zero_maps_to_60(self):
        # (JDN - 10) mod 60 == 0 となる日は運命数 60 (0 は使わない)
        self.assertEqual(fate_number_from_jdn(date(1985, 9, 21)), 60)
        chart = build_zerogaku_chart(date(1985, 9, 21))
        self.assertEqual(chart.fate_number, 60)
        self.assertEqual(chart.king_star, "水王星")
        self.assertEqual(chart.dominant_star, "氷王星")  # 1985 は陰


class TestDominantStar(unittest.TestCase):
    def test_table_all_12(self):
        expected = {
            ("土王星", "陽"): "土星", ("土王星", "陰"): "天王星",
            ("金王星", "陽"): "金星", ("金王星", "陰"): "小王星",
            ("火王星", "陽"): "火星", ("火王星", "陰"): "冥王星",
            ("月王星", "陽"): "月星", ("月王星", "陰"): "魚王星",
            ("木王星", "陽"): "木星", ("木王星", "陰"): "海王星",
            ("水王星", "陽"): "水星", ("水王星", "陰"): "氷王星",
        }
        self.assertEqual(len(DOMINANT_STAR_NAMES), 12)
        self.assertEqual(set(DOMINANT_STAR_NAMES), set(expected.values()))
        for (king, yy), star in expected.items():
            self.assertEqual(DOMINANT_STAR_TABLE[king][yy], star)
            self.assertEqual(dominant_star_of(king, yy), star)

    def test_yin_yang_parity(self):
        self.assertEqual(yin_yang_of_year(1980), "陽")
        self.assertEqual(yin_yang_of_year(2026), "陽")
        self.assertEqual(yin_yang_of_year(1985), "陰")
        self.assertEqual(yin_yang_of_year(2027), "陰")

    def test_sex_does_not_affect_dominant_star(self):
        # 性別は記録するだけで、支配星の計算には接続しない
        base = build_zerogaku_chart(date(1985, 9, 23), cross_number=39)
        with_sex = build_zerogaku_chart(
            date(1985, 9, 23), cross_number=39, sex="女性"
        )
        self.assertEqual(with_sex.sex, "女性")
        self.assertEqual(with_sex.dominant_star, base.dominant_star)
        self.assertEqual(with_sex.fate_number, base.fate_number)


class TestBirthSign(unittest.TestCase):
    def test_sign_table(self):
        expected = {
            "子": "小熊座", "丑": "牡牛座", "寅": "山猫座",
            "卯": "兎座", "辰": "龍座", "巳": "蛇座",
            "午": "小馬座", "未": "山羊座", "申": "ヘラクレス座",
            "酉": "鷲座", "戌": "大犬座", "亥": "大熊座",
        }
        self.assertEqual(BRANCH_TO_SIGN, expected)
        for branch, sign in expected.items():
            self.assertEqual(sign_of_branch(branch), sign)

    def test_official_year_examples(self):
        # 公式出版物の扱い: 2025=巳・蛇座、2026=午・小馬座、2027=未・山羊座
        for year, branch, sign in (
            (2025, "巳", "蛇座"),
            (2026, "午", "小馬座"),
            (2027, "未", "山羊座"),
        ):
            with self.subTest(year=year):
                self.assertEqual(birth_branch_of_year(year), branch)
                chart = build_zerogaku_chart(date(year, 6, 15))
                self.assertEqual(chart.birth_branch, branch)
                self.assertEqual(chart.birth_sign, sign)

    def test_year_boundary_is_gregorian_default_and_flagged(self):
        chart = build_zerogaku_chart(date(1985, 9, 23))
        self.assertEqual(chart.year_boundary, "gregorian")
        self.assertIn("未確定", chart.year_boundary_basis)


class TestFortunePhases(unittest.TestCase):
    def test_order(self):
        self.assertEqual(
            FORTUNE_PHASES,
            (
                "0地点", "精算", "開拓", "生長", "決定", "健康",
                "人気", "浮気", "再開", "経済", "充実", "背信",
            ),
        )
        self.assertEqual(phase_at(0), "0地点")
        self.assertEqual(phase_at(11), "背信")
        self.assertEqual(phase_at(12), "0地点")  # 背信の次は 0地点

    def test_seasons(self):
        self.assertEqual(PHASE_SEASONS["春"], ("開拓", "生長", "決定"))
        self.assertEqual(PHASE_SEASONS["夏"], ("健康", "人気", "浮気"))
        self.assertEqual(PHASE_SEASONS["秋"], ("再開", "経済", "充実"))
        self.assertEqual(PHASE_SEASONS["冬"], ("背信", "0地点", "精算"))
        self.assertEqual(season_of_phase("人気"), "夏")
        self.assertEqual(season_of_phase("0地点"), "冬")

    def test_zero_zone(self):
        self.assertEqual(ZERO_ZONE_PHASES, ("背信", "0地点", "精算"))
        for phase in ZERO_ZONE_PHASES:
            self.assertTrue(is_zero_zone(phase))
        self.assertFalse(is_zero_zone("人気"))


class TestAnnualFortune(unittest.TestCase):
    def test_2026_official_examples(self):
        # 公式の 2026 年版ガイドの掲載例 (ゴールデン)
        for star, expected_phase in ANNUAL_EXAMPLES_2026.items():
            with self.subTest(star=star):
                fortune = annual_fortune(star, 2026)
                self.assertEqual(fortune.status, "推定")
                self.assertEqual(fortune.phase, expected_phase)
                self.assertEqual(
                    fortune.zero_point_year, ANNUAL_ANCHOR_YEARS[star]
                )
                self.assertIn("推定", fortune.basis)

    def test_anchor_cycle(self):
        # 水星: 0地点は 2020 年。以後 12 年周期で循環する
        self.assertEqual(annual_fortune("水星", 2020).phase, "0地点")
        self.assertEqual(annual_fortune("水星", 2021).phase, "精算")
        self.assertEqual(annual_fortune("水星", 2026).phase, "人気")
        self.assertEqual(annual_fortune("水星", 2027).phase, "浮気")
        self.assertEqual(annual_fortune("水星", 2032).phase, "0地点")
        self.assertEqual(annual_fortune("水星", 2026).season, "夏")
        self.assertFalse(annual_fortune("水星", 2026).zero_zone)
        self.assertTrue(annual_fortune("火星", 2026).zero_zone)

    def test_undetermined_stars(self):
        # 基準年が未確定の 7 星は判定不能 (推測で埋めない)
        for star in ("土星", "天王星", "月星", "魚王星", "木星", "海王星", "氷王星"):
            with self.subTest(star=star):
                fortune = annual_fortune(star, 2026)
                self.assertEqual(fortune.status, "判定不能")
                self.assertIsNone(fortune.phase)
                self.assertIsNone(fortune.phase_index)
                self.assertIsNone(fortune.zero_point_year)
        anchored = set(ANNUAL_ANCHOR_YEARS)
        self.assertEqual(
            anchored, {"水星", "小王星", "金星", "冥王星", "火星"}
        )
        self.assertEqual(
            set(DOMINANT_STAR_NAMES) - anchored,
            {"土星", "天王星", "月星", "魚王星", "木星", "海王星", "氷王星"},
        )


class TestConfig(unittest.TestCase):
    def test_default(self):
        cfg = MeijutsuConfig()
        self.assertEqual(cfg.zerogaku_year_boundary, "gregorian")

    def test_unimplemented_boundaries_rejected(self):
        for value in ("lichun", "lunar_new_year"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    MeijutsuConfig(zerogaku_year_boundary=value)

    def test_unknown_boundary_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(zerogaku_year_boundary="bogus")


class TestUnresolvedItems(unittest.TestCase):
    def test_items_cover_out_of_scope(self):
        items = {e.item: e for e in unresolved_items()}
        for name in (
            "生年月交叉数表の全データ",
            "0学星座の出生年の切り替え日 (年界)",
            "年運の基準年 (残り 7 星)",
            "月運・日運の基準データ",
            "生まれの性 (6 分類)",
            "0王星の成立条件",
            "運命相性",
            "大運 (0学星座に基づく社会周期)",
        ):
            self.assertIn(name, items)
            self.assertEqual(items[name].status, "未確定")
            self.assertTrue(items[name].reason)
        self.assertEqual(
            items["解釈文 (性格説明・運勢解説など)"].status, "対象外"
        )


if __name__ == "__main__":
    unittest.main()
