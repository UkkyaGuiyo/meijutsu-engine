"""紫微斗数 時間軸 (Phase 8) のゴールデンケース。

大限の順逆・開始年齢・斗君は純粋計算で検証し、命盤を伴う統合ケースは
sxtwl がある環境でのみ実行する (test_ziwei と同じ方針)。
"""
import unittest
from datetime import date, time

from meijutsu_engine import (
    MeijutsuConfig,
    annual_sihua_events,
    build_annual_layer,
    build_da_xian,
    build_monthly_layer,
    build_ziwei_chart,
    da_xian_direction,
    da_xian_periods,
    da_xian_sihua_events,
    dou_jun_branch,
    natal_sihua_events,
)
from meijutsu_engine.constants import BRANCHES
from meijutsu_engine.ziwei import lunar as ziwei_lunar


def bname(idx):
    return BRANCHES[idx]


class TestDaXianDirection(unittest.TestCase):
    """順逆の4組合せ: forward = (男 AND 陽干) OR (女 AND 陰干)。"""

    def test_four_combinations(self):
        self.assertEqual(da_xian_direction("甲", "male"), "forward")    # 陽年・男
        self.assertEqual(da_xian_direction("乙", "female"), "forward")  # 陰年・女
        self.assertEqual(da_xian_direction("乙", "male"), "reverse")    # 陰年・男
        self.assertEqual(da_xian_direction("甲", "female"), "reverse")  # 陽年・女

    def test_all_stems(self):
        yang = ["甲", "丙", "戊", "庚", "壬"]
        yin = ["乙", "丁", "己", "辛", "癸"]
        for s in yang:
            self.assertEqual(da_xian_direction(s, "male"), "forward")
            self.assertEqual(da_xian_direction(s, "female"), "reverse")
        for s in yin:
            self.assertEqual(da_xian_direction(s, "male"), "reverse")
            self.assertEqual(da_xian_direction(s, "female"), "forward")

    def test_invalid_sex_rejected(self):
        with self.assertRaises(ValueError):
            da_xian_direction("甲", "unknown")


class TestDaXianPeriods(unittest.TestCase):
    """開始年齢 = 五行局数 (虚歳)、12大限の一巡、進行方向。"""

    def test_start_age_per_bureau(self):
        # 命宮=寅 (2)、年干=甲 (index 0) で固定し、局数だけ変える
        for bureau, first_range in [(2, (2, 11)), (3, (3, 12)), (4, (4, 13)),
                                    (5, (5, 14)), (6, (6, 15))]:
            with self.subTest(bureau=bureau):
                periods = da_xian_periods(2, bureau, True, 0)
                self.assertEqual((periods[0].start_age, periods[0].end_age), first_range)
                self.assertEqual((periods[1].start_age, periods[1].end_age),
                                 (first_range[0] + 10, first_range[1] + 10))
                self.assertEqual((periods[2].start_age, periods[2].end_age),
                                 (first_range[0] + 20, first_range[1] + 20))

    def test_twelve_periods_cover_each_palace_once(self):
        for forward in (True, False):
            periods = da_xian_periods(10, 5, forward, 6)
            self.assertEqual(len(periods), 12)
            self.assertEqual({p.branch_index for p in periods}, set(range(12)))
            # 年齢区間が重複・欠落なく連続する
            for k, p in enumerate(periods):
                self.assertEqual((p.start_age, p.end_age), (5 + 10 * k, 14 + 10 * k))

    def test_direction_moves_along_branches(self):
        # 順行: 地支 index の順方向 (命宮 戌=10 -> 亥=11 -> 子=0)。
        # 宮名は逆行配置なので 命宮 -> 父母宮 -> 福徳宮 と付く (別軸であることの確認)
        fwd = da_xian_periods(10, 5, True, 6)
        self.assertEqual([p.branch_index for p in fwd[:3]], [10, 11, 0])
        self.assertEqual([p.palace_name for p in fwd[:3]], ["命宮", "父母宮", "福徳宮"])
        # 逆行: 戌 -> 酉 -> 申、宮名は 命宮 -> 兄弟宮 -> 夫妻宮
        rev = da_xian_periods(10, 5, False, 6)
        self.assertEqual([p.branch_index for p in rev[:3]], [10, 9, 8])
        self.assertEqual([p.palace_name for p in rev[:3]], ["命宮", "兄弟宮", "夫妻宮"])

    def test_period_palace_stems_follow_five_tiger(self):
        # 年干 庚 (index 6): 寅宮の宮干は戊。以後の宮干は地支順に進む
        periods = da_xian_periods(10, 5, True, 6)
        by_branch = {p.branch_index: p.stem for p in periods}
        self.assertEqual(by_branch[2], "戊")   # 寅
        self.assertEqual(by_branch[10], "丙")  # 戌 (命宮干支 丙戌 と一致)


class TestDouJun(unittest.TestCase):
    """斗君 = (流年支 - (出生月 - 1) + 出生時辰) mod 12 の手計算例。"""

    def test_hand_computed_cases(self):
        cases = [
            # (流年支, 出生月, 時辰, 期待する斗君)
            (2, 1, 0, "寅"),    # 寅年・正月・子時: (2 - 0 + 0) = 2
            (0, 2, 5, "辰"),    # 子年・2月・巳時: (0 - 1 + 5) = 4
            (6, 12, 11, "午"),  # 午年・12月・亥時: (6 - 11 + 11) = 6
            (3, 6, 1, "亥"),    # 卯年・6月・丑時: (3 - 5 + 1) = -1 -> 11
        ]
        for annual_b, month, hour_b, expected in cases:
            with self.subTest(annual=annual_b, month=month, hour=hour_b):
                self.assertEqual(bname(dou_jun_branch(annual_b, month, hour_b)), expected)


@unittest.skipUnless(ziwei_lunar.sxtwl_available(), "sxtwl が無い環境では農暦変換を伴うケースを skip")
class TestTimelineIntegration(unittest.TestCase):
    """既知命盤 1990-03-24 10:30 (農暦2月28日・巳時、庚午年、命宮 丙戌・土五局)。"""

    def setUp(self):
        self.chart = build_ziwei_chart(date(1990, 3, 24), time(10, 30))

    def test_da_xian_yang_year_male_forward(self):
        dx = build_da_xian(self.chart, "male")  # 庚 = 陽干
        self.assertTrue(dx.determined)
        self.assertEqual(dx.direction, "forward")
        self.assertEqual(dx.start_age, 5)
        self.assertEqual([p.branch for p in dx.periods[:3]], ["戌", "亥", "子"])
        self.assertEqual(dx.periods[0].palace_name, "命宮")
        self.assertEqual((dx.periods[0].start_age, dx.periods[0].end_age), (5, 14))
        # 年齢は虚歳であることが結果に明示される
        self.assertIn("虚歳", dx.as_dict()["age_system"])
        self.assertTrue(any("虚歳" in n and "満年齢ではない" in n for n in dx.notes))

    def test_da_xian_yang_year_female_reverse(self):
        dx = build_da_xian(self.chart, "female")
        self.assertEqual(dx.direction, "reverse")
        self.assertEqual([p.branch for p in dx.periods[:3]], ["戌", "酉", "申"])

    def test_da_xian_sex_unspecified_undetermined(self):
        dx = build_da_xian(self.chart, None)
        self.assertFalse(dx.determined)
        self.assertEqual(dx.periods, [])
        self.assertIsNone(dx.direction)
        self.assertIsNotNone(dx.undetermined_reason)
        # 判定不能の大限からは四化イベントも作らない
        self.assertEqual(da_xian_sihua_events(self.chart, dx), [])

    def test_period_at_age(self):
        dx = build_da_xian(self.chart, "male")
        self.assertIsNone(dx.period_at_age(4))   # 第一大限開始前は作らない
        self.assertEqual(dx.period_at_age(5).index, 0)
        self.assertEqual(dx.period_at_age(14).index, 0)
        self.assertEqual(dx.period_at_age(15).index, 1)
        self.assertIsNone(dx.period_at_age(125))  # 12大限 (5〜124歳) の範囲外

    def test_annual_layer_ming_is_taisui_branch(self):
        al = build_annual_layer(self.chart, 2024)  # 甲辰年
        self.assertEqual((al.year_stem, al.year_branch), ("甲", "辰"))
        self.assertEqual(al.ming_branch_index, BRANCHES.index("辰"))
        self.assertEqual(al.palace_name_at(BRANCHES.index("辰")), "命宮")
        # 本命盤で辰の宮は遷移宮だが、流年レイヤーでは命宮になる (レイヤーの独立性)
        self.assertEqual(self.chart.palace_at(BRANCHES.index("辰")).name, "遷移宮")

    def test_layers_do_not_mutate_natal_chart(self):
        before = self.chart.as_dict()
        al = build_annual_layer(self.chart, 2024)
        ml = build_monthly_layer(self.chart, al, 3)
        dx = build_da_xian(self.chart, "male")
        natal_sihua_events(self.chart)
        da_xian_sihua_events(self.chart, dx)
        annual_sihua_events(self.chart, al)
        self.assertEqual(self.chart.as_dict(), before)
        self.assertIsNotNone(ml)

    def test_monthly_layer_from_dou_jun(self):
        al = build_annual_layer(self.chart, 2024)  # 流年支 = 辰 (4)
        # 斗君 = (4 - (2-1) + 5) mod 12 = 8 = 申 (出生月は閏月調整後の有効月=2、時辰=巳=5)
        ml1 = build_monthly_layer(self.chart, al, 1)
        self.assertEqual(bname(ml1.dou_jun_branch_index), "申")
        self.assertEqual(ml1.ming_branch_index, ml1.dou_jun_branch_index)  # 正月は斗君そのもの
        ml2 = build_monthly_layer(self.chart, al, 2)
        self.assertEqual(bname(ml2.ming_branch_index), "酉")  # 一月一宮、順行
        ml12 = build_monthly_layer(self.chart, al, 12)
        self.assertEqual(bname(ml12.ming_branch_index), "未")  # (8 + 11) mod 12 = 7
        self.assertEqual(ml1.palace_name_at(ml1.ming_branch_index), "命宮")
        with self.assertRaises(ValueError):
            build_monthly_layer(self.chart, al, 13)

    def test_layered_sihua_not_merged(self):
        natal = natal_sihua_events(self.chart)
        self.assertEqual(len(natal), 4)
        self.assertTrue(all(e.layer == "natal" and e.basis == "birth_year_stem"
                            and e.basis_stem == "庚" for e in natal))
        # 出生年そのものの流年 (1990 = 庚午) は基準干が同じため、
        # 化・星・落宮が全て生年四化と重なる。それでも統合されず別イベントになる
        annual = annual_sihua_events(self.chart, build_annual_layer(self.chart, 1990))
        key = lambda e: (e.kind, e.star, e.palace_branch_index)
        self.assertEqual(sorted(key(e) for e in annual), sorted(key(e) for e in natal))
        combined = natal + annual
        self.assertEqual(len(combined), 8)
        self.assertEqual({e.layer for e in combined}, {"natal", "annual"})
        # 大限四化 (12大限 × 4化 = 48件) の中にも生年四化と重なるものがあるが保持される
        dx = build_da_xian(self.chart, "male")
        dx_events = da_xian_sihua_events(self.chart, dx)
        self.assertEqual(len(dx_events), 48)
        self.assertTrue(all(e.basis == "da_xian_palace_stem" for e in dx_events))
        natal_keys = {key(e) for e in natal}
        overlapped = [e for e in dx_events if key(e) in natal_keys]
        self.assertTrue(overlapped)  # 宮干が庚になる大限で生年四化と重なる
        self.assertTrue(all(e.layer == "da_xian" for e in overlapped))

    def test_da_xian_sihua_uses_palace_stem(self):
        dx = build_da_xian(self.chart, "male")
        events = da_xian_sihua_events(self.chart, dx)
        first = [e for e in events if e.context["da_xian_index"] == 0]
        # 第一大限の命宮は本命の命宮で宮干は丙 -> 丙の四化表
        self.assertEqual({e.basis_stem for e in first}, {"丙"})
        by_kind = {e.kind: e.star for e in first}
        self.assertEqual(by_kind, {"化禄": "天同", "化権": "天機", "化科": "文昌", "化忌": "廉貞"})

    def test_annual_sihua_basis_switch(self):
        al = build_annual_layer(self.chart, 2024)  # 甲辰年、流年命宮は辰 (本命盤での宮干は庚)
        by_year = annual_sihua_events(self.chart, al)
        self.assertTrue(all(e.basis == "annual_year_stem" and e.basis_stem == "甲"
                            for e in by_year))
        cfg = MeijutsuConfig(ziwei_annual_sihua_basis="ming_palace_stem")
        chart2 = build_ziwei_chart(date(1990, 3, 24), time(10, 30), cfg)
        by_palace = annual_sihua_events(chart2, build_annual_layer(chart2, 2024))
        self.assertTrue(all(e.basis == "annual_ming_palace_stem" and e.basis_stem == "庚"
                            for e in by_palace))
        # 基準が変われば対象星も変わる (甲: 禄=廉貞 / 庚: 禄=太陽)
        self.assertEqual({e.kind: e.star for e in by_year}["化禄"], "廉貞")
        self.assertEqual({e.kind: e.star for e in by_palace}["化禄"], "太陽")
        with self.assertRaises(ValueError):
            MeijutsuConfig(ziwei_annual_sihua_basis="guess")


if __name__ == "__main__":
    unittest.main()
