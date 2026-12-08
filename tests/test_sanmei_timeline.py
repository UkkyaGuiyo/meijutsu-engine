"""算命学 (Phase 12) の時間軸 (大運・後天運・運天中殺) のテスト。

期待値は E.L.I.S. 調査 #03 §5 の規則 (順逆は四柱推命と同じ、
起運年齢は日数÷3 の丸め + 0歳→1歳運・11歳→10歳運の補正、
高尾方式=四捨五入 / 朱学院方式=切り上げ、大運は月柱から順逆へ進行、
運天中殺は地支の一致で判定) を独立に転記・手計算したもの。
"""
import unittest
from datetime import date

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.sanmei import (
    annual_flow_pillar,
    build_flow_luck,
    build_sanmei_chart,
    build_sanmei_da_yun,
    daily_flow_pillar,
    luck_start_age,
    luck_tenchusatsu_hit,
    monthly_flow_pillar,
)


class TestLuckStartAge(unittest.TestCase):
    def test_round_half_up_takao(self):
        # 高尾方式 (四捨五入): 22日 → 7.33 → 7歳 (E.L.I.S. 提示の具体例)
        self.assertEqual(luck_start_age(22, "round_half_up"), 7)
        self.assertEqual(luck_start_age(21, "round_half_up"), 7)
        self.assertEqual(luck_start_age(20, "round_half_up"), 7)
        self.assertEqual(luck_start_age(19, "round_half_up"), 6)
        self.assertEqual(luck_start_age(31, "round_half_up"), 10)

    def test_ceil_shugakuin(self):
        # 朱学院方式 (切り上げ): 7.1 → 8歳、7.5 → 8歳、7.9 → 8歳
        self.assertEqual(luck_start_age(22, "ceil"), 8)
        self.assertEqual(luck_start_age(19, "ceil"), 7)
        self.assertEqual(luck_start_age(21, "ceil"), 7)

    def test_rounding_modes_differ(self):
        # 同じ日数でも丸め方式で起運年齢が 1 年変わるケース
        self.assertEqual(luck_start_age(22, "round_half_up"), 7)
        self.assertEqual(luck_start_age(22, "ceil"), 8)
        self.assertEqual(luck_start_age(19, "round_half_up"), 6)
        self.assertEqual(luck_start_age(19, "ceil"), 7)

    def test_correction_zero_to_one(self):
        # 補正: 結果が 0 歳なら 1 歳運 (両方式とも)
        self.assertEqual(luck_start_age(0, "round_half_up"), 1)
        self.assertEqual(luck_start_age(1, "round_half_up"), 1)  # 0.33 → 0 → 補正で 1
        self.assertEqual(luck_start_age(0, "ceil"), 1)

    def test_correction_eleven_to_ten(self):
        # 補正: 結果が 11 歳なら 10 歳運 (両方式とも)
        self.assertEqual(luck_start_age(32, "round_half_up"), 10)  # 10.67 → 11 → 補正で 10
        self.assertEqual(luck_start_age(31, "ceil"), 10)           # 10.33 → 11 → 補正で 10
        self.assertEqual(luck_start_age(32, "ceil"), 10)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            luck_start_age(10, "floor")
        with self.assertRaises(ValueError):
            luck_start_age(-1, "round_half_up")
        with self.assertRaises(ValueError):
            MeijutsuConfig(sanmei_luck_rounding="floor")


class TestDaYunDirection(unittest.TestCase):
    """順逆の 4 組合せ (陽年男・陰年女 = 順行、陰年男・陽年女 = 逆行)。"""

    def test_yang_year(self):
        chart = build_sanmei_chart(date(1990, 3, 24))  # 年干 庚 (陽)
        self.assertEqual(chart.year_pillar.stem, "庚")
        self.assertEqual(build_sanmei_da_yun(chart, "male").direction, "forward")
        self.assertEqual(build_sanmei_da_yun(chart, "female").direction, "backward")

    def test_yin_year(self):
        chart = build_sanmei_chart(date(1991, 3, 24))  # 年干 辛 (陰)
        self.assertEqual(chart.year_pillar.stem, "辛")
        self.assertEqual(build_sanmei_da_yun(chart, "male").direction, "backward")
        self.assertEqual(build_sanmei_da_yun(chart, "female").direction, "forward")

    def test_sex_unknown_is_undetermined(self):
        # 性別不明なら順逆は判定不能として明示する (推測で埋めない)
        chart = build_sanmei_chart(date(1990, 3, 24))
        dy = build_sanmei_da_yun(chart, None)
        self.assertFalse(dy.determined)
        self.assertIsNone(dy.direction)
        self.assertIsNone(dy.start_age_years)
        self.assertEqual(dy.pillars, [])


class TestDaYunGolden(unittest.TestCase):
    """既知例 1990-03-24 (庚午・己卯・戊子、日干支の天中殺は午未) の手計算検証。

    直前の節は驚蟄 (1990-03-06)、次の節は清明 (1990-04-05)。
    順行 (男性): 次節まで 12 日 → 12÷3 = 4 → 4歳運。
    逆行 (女性): 前節から 18 日 → 18÷3 = 6 → 6歳運。
    大運は月柱 己卯 (干支番号15) から進む: 順行の初運は 庚辰、逆行は 戊寅。
    """

    def setUp(self):
        self.chart = build_sanmei_chart(date(1990, 3, 24))

    def test_forward_start_age_and_progression(self):
        dy = build_sanmei_da_yun(self.chart, "male")
        self.assertTrue(dy.determined)
        self.assertEqual(dy.days_counted, 12)
        self.assertEqual(dy.start_age_years, 4)
        # 月柱の次から始まる (月柱そのものは大運に含まれない)
        self.assertEqual(dy.pillars[0].name, "庚辰")
        self.assertEqual(dy.pillars[1].name, "辛巳")
        self.assertEqual((dy.pillars[0].start_age, dy.pillars[0].end_age), (4, 13))
        self.assertEqual((dy.pillars[1].start_age, dy.pillars[1].end_age), (14, 23))

    def test_backward_start_age_and_progression(self):
        dy = build_sanmei_da_yun(self.chart, "female")
        self.assertEqual(dy.days_counted, 18)
        self.assertEqual(dy.start_age_years, 6)
        self.assertEqual(dy.pillars[0].name, "戊寅")
        self.assertEqual(dy.pillars[1].name, "丁丑")

    def test_luck_pillar_stars(self):
        # 初運 庚辰: 日干 戊 × 庚 = 食神 → 鳳閣星、戊 × 辰 = 冠帯 → 天南星 (10点)
        dy = build_sanmei_da_yun(self.chart, "male")
        first = dy.pillars[0]
        self.assertEqual(first.main_star, "鳳閣星")
        self.assertEqual(first.ten_god, "食神")
        self.assertEqual(first.follower.star, "天南星")
        self.assertEqual(first.follower.energy_points, 10)

    def test_luck_tenchusatsu(self):
        # 天中殺は午未: 順行では 壬午 (3運目)・癸未 (4運目) が大運天中殺
        dy = build_sanmei_da_yun(self.chart, "male")
        self.assertFalse(dy.pillars[0].tenchusatsu)
        self.assertEqual(dy.pillars[2].name, "壬午")
        self.assertTrue(dy.pillars[2].tenchusatsu)
        self.assertEqual(dy.pillars[3].name, "癸未")
        self.assertTrue(dy.pillars[3].tenchusatsu)
        # 逆行では 辛未 (8運目) が該当
        dy_b = build_sanmei_da_yun(self.chart, "female")
        self.assertEqual(dy_b.pillars[7].name, "辛未")
        self.assertTrue(dy_b.pillars[7].tenchusatsu)

    def test_luck_phases_against_natal(self):
        # 3運目 壬午 と宿命: 年柱 午 とは自刑、日柱 子 とは冲動、月柱 卯 とは破
        dy = build_sanmei_da_yun(self.chart, "male")
        phases = dy.pillars[2].phases
        pairs = {(tuple(r.pillars), r.type) for r in phases}
        self.assertIn((("luck", "day"), "冲動"), pairs)
        self.assertIn((("luck", "month"), "破"), pairs)
        self.assertIn((("luck", "year"), "刑"), pairs)
        # 宿命同士の位相は大運の位相に混ぜない
        for r in phases:
            self.assertIn("luck", r.pillars)

    def test_ceil_config(self):
        # 朱学院方式 (切り上げ) を設定で切り替えられる。
        # この例では 12日→4歳・18日→6歳 で両方式とも同じ結果になる
        cfg = MeijutsuConfig(sanmei_luck_rounding="ceil")
        dy = build_sanmei_da_yun(self.chart, "male", config=cfg)
        self.assertEqual(dy.rounding, "ceil")
        self.assertEqual(dy.start_age_years, 4)


class TestFlowLuck(unittest.TestCase):
    def setUp(self):
        self.chart = build_sanmei_chart(date(1990, 3, 24))  # 天中殺は午未

    def test_flow_pillars(self):
        self.assertEqual(annual_flow_pillar(2026).name, "丙午")  # 2026年 (立春切替)
        self.assertEqual(daily_flow_pillar(date(2000, 1, 1)).name, "戊午")  # 既知の日柱
        # 1990-03-24 を含む節月は、その日生まれの月柱と同じ 己卯
        self.assertEqual(monthly_flow_pillar(date(1990, 3, 24)).name, "己卯")

    def test_luck_tenchusatsu_hit(self):
        self.assertTrue(luck_tenchusatsu_hit(self.chart, "午"))
        self.assertTrue(luck_tenchusatsu_hit(self.chart, "未"))
        self.assertFalse(luck_tenchusatsu_hit(self.chart, "辰"))

    def test_build_flow_luck(self):
        fl = build_flow_luck(self.chart, date(2026, 12, 6))
        # 年運 丙午: 地支 午 が天中殺に一致 → 年運天中殺
        self.assertEqual(fl["annual"].pillar.name, "丙午")
        self.assertTrue(fl["annual"].tenchusatsu)
        self.assertIn("2年間", fl["annual"].period_note)
        # 年運と宿命日柱 (子) の間には冲動がある
        pairs = {(tuple(r.pillars), r.type) for r in fl["annual"].phases}
        self.assertIn((("annual", "day"), "冲動"), pairs)
        # 日運は 2026-12-06 の日柱
        self.assertEqual(fl["daily"].pillar.name, daily_flow_pillar(date(2026, 12, 6)).name)
        self.assertIn("2日間", fl["daily"].period_note)


if __name__ == "__main__":
    unittest.main()
