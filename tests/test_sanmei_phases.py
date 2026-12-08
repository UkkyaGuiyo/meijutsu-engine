"""算命学 (Phase 12) の位相法のテスト。

期待値は E.L.I.S. 調査 #03 §4-4〜§4-6 の組み合わせ表
(基本8分類: 干合・支合・方三位・三合会局・冲動・刑・害・破、
拡張: 半会、特殊: 律音・納音・大半会・大三合会局) を独立に転記したもの。
複合関係では基本条件が消去されないことも検証する。
"""
import unittest
from datetime import date

from meijutsu_engine.constants import pillar_name
from meijutsu_engine.sanmei import (
    SanmeiPillar,
    abnormal_category,
    build_sanmei_chart,
    detect_phases,
    detect_sanmei_phases,
    select_hidden_stem,
)


def _pillar(position: str, cycle_index: int) -> SanmeiPillar:
    name = pillar_name(cycle_index)
    return SanmeiPillar(
        position=position,
        name=name,
        stem=name[0],
        branch=name[1],
        cycle_index=cycle_index % 60,
        hidden_stem=select_hidden_stem(name[1], 0),
        abnormal=abnormal_category(name),
    )


def _types(relations):
    return [r.type for r in relations]


def _find(relations, type_, detail_part=None):
    return [
        r for r in relations
        if r.type == type_ and (detail_part is None or detail_part in r.detail)
    ]


class TestPairPhases(unittest.TestCase):
    def test_stem_combine_and_branch_combine(self):
        # 甲子(0) × 己丑(25): 干合 (甲己) と支合 (子丑) が同時に立つ
        rels = detect_phases([_pillar("year", 0), _pillar("month", 25)])
        gou = _find(rels, "干合")
        self.assertEqual(len(gou), 1)
        self.assertEqual(gou[0].category, "合法")
        self.assertEqual(gou[0].members, "甲己")
        self.assertEqual(gou[0].pillars, ["year", "month"])
        self.assertEqual(len(_find(rels, "支合")), 1)

    def test_branch_combine_only(self):
        # 丙子(12) × 丁丑(13): 支合 (子丑) のみ
        rels = detect_phases([_pillar("year", 12), _pillar("month", 13)])
        self.assertEqual(_types(rels), ["支合"])

    def test_clash_only(self):
        # 丙子(12) × 戊午(54): 冲動 (子午) のみ
        rels = detect_phases([_pillar("year", 12), _pillar("month", 54)])
        self.assertEqual(_types(rels), ["冲動"])
        self.assertEqual(rels[0].category, "散法")

    def test_harm_only(self):
        # 丙子(12) × 丁未(43): 害 (子未) のみ
        rels = detect_phases([_pillar("year", 12), _pillar("month", 43)])
        self.assertEqual(_types(rels), ["害"])

    def test_break_only(self):
        # 丙子(12) × 丁酉(33): 破 (子酉) のみ。算命学の破は 4 組
        rels = detect_phases([_pillar("year", 12), _pillar("month", 33)])
        self.assertEqual(_types(rels), ["破"])
        self.assertEqual(rels[0].members, "子酉")

    def test_wangqi_punish(self):
        # 丙子(12) × 丁卯(3): 子卯の旺気刑
        rels = detect_phases([_pillar("year", 12), _pillar("month", 3)])
        kei = _find(rels, "刑", "旺気刑")
        self.assertEqual(len(kei), 1)
        self.assertEqual(kei[0].category, "散法")

    def test_self_punish(self):
        # 戊辰(4) × 甲辰(40): 辰の同支重複は自刑
        rels = detect_phases([_pillar("year", 4), _pillar("month", 40)])
        kei = _find(rels, "刑", "自刑")
        self.assertEqual(len(kei), 1)
        self.assertEqual(kei[0].members, "辰辰")

    def test_ritsuon(self):
        # 甲子(0) × 甲子(0): 干支が完全一致 → 律音のみ
        rels = detect_phases([_pillar("year", 0), _pillar("month", 0)])
        self.assertEqual(_types(rels), ["律音"])
        self.assertEqual(rels[0].category, "特殊")

    def test_noon_composite_keeps_clash(self):
        # 甲子(0) × 甲午(30): 60干支番号の差が30 → 納音。
        # 地支は子午で冲でもあり、基本条件 (冲動) は消去されない
        rels = detect_phases([_pillar("year", 0), _pillar("month", 30)])
        self.assertEqual(sorted(_types(rels)), ["冲動", "納音"])
        noon = _find(rels, "納音")[0]
        self.assertEqual(noon.category, "特殊")
        self.assertIn("納音五行とは別物", noon.detail)

    def test_half_meeting_is_extension(self):
        # 甲申(20) × 丙子(12): 申子は水局の半会 (基本8分類には含まれない拡張)
        rels = detect_phases([_pillar("year", 20), _pillar("month", 12)])
        self.assertEqual(_types(rels), ["半会"])
        self.assertEqual(rels[0].category, "拡張")

    def test_large_half_meeting_keeps_half_meeting(self):
        # 甲申(20) × 甲子(0): 同じ天干で地支が半会 → 大半会。
        # 基本の半会も消去されず両方記録される
        rels = detect_phases([_pillar("year", 20), _pillar("month", 0)])
        self.assertEqual(sorted(_types(rels)), ["半会", "大半会"])
        self.assertEqual(_find(rels, "大半会")[0].category, "特殊")

    def test_requires_two_pillars(self):
        with self.assertRaises(ValueError):
            detect_phases([_pillar("year", 0)])


class TestTriplePhases(unittest.TestCase):
    def test_direction_triad(self):
        # 甲寅(50)・乙卯(51)・丙辰(52): 方三位 (寅卯辰・木)
        rels = detect_phases(
            [_pillar("year", 50), _pillar("month", 51), _pillar("day", 52)]
        )
        hou = _find(rels, "方三位")
        self.assertEqual(len(hou), 1)
        self.assertEqual(hou[0].category, "合法")
        self.assertEqual(hou[0].members, "寅卯辰")
        self.assertEqual(hou[0].pillars, ["year", "month", "day"])

    def test_triad_complete_keeps_half_meetings(self):
        # 甲申(20)・丙子(12)・戊辰(4): 三合会局 (申子辰・水) が完成。
        # 各ペアの半会も消去されず記録される
        rels = detect_phases(
            [_pillar("year", 20), _pillar("month", 12), _pillar("day", 4)]
        )
        self.assertEqual(len(_find(rels, "三合会局")), 1)
        self.assertEqual(len(_find(rels, "半会")), 3)

    def test_large_triad_keeps_triad(self):
        # 甲申(20)・甲子(0)・甲辰(40): 天干がすべて甲で地支が三合会局
        # → 大三合会局。三合会局そのものも消去されない
        rels = detect_phases(
            [_pillar("year", 20), _pillar("month", 0), _pillar("day", 40)]
        )
        self.assertEqual(len(_find(rels, "大三合会局")), 1)
        self.assertEqual(len(_find(rels, "三合会局")), 1)
        self.assertEqual(_find(rels, "大三合会局")[0].category, "特殊")

    def test_seiki_punish_partial(self):
        # 甲寅(50) × 乙巳(41): 生貴刑 (寅巳申) の部分成立 (2支のみ)
        rels = detect_phases([_pillar("year", 50), _pillar("month", 41)])
        kei = _find(rels, "刑", "生貴刑")
        self.assertEqual(len(kei), 1)
        self.assertFalse(kei[0].complete)

    def test_seiki_punish_complete(self):
        # 甲寅(50)・乙巳(41)・丙申(32): 生貴刑が三支完成
        rels = detect_phases(
            [_pillar("year", 50), _pillar("month", 41), _pillar("day", 32)]
        )
        complete = [r for r in _find(rels, "刑", "生貴刑") if r.complete]
        self.assertEqual(len(complete), 1)
        self.assertEqual(complete[0].members, "寅巳申")

    def test_koki_punish_partial(self):
        # 乙丑(1) × 丙戌(22): 庫気刑 (丑戌未) の部分成立
        rels = detect_phases([_pillar("year", 1), _pillar("month", 22)])
        kei = _find(rels, "刑", "庫気刑")
        self.assertEqual(len(kei), 1)
        self.assertFalse(kei[0].complete)

    def test_koki_punish_complete(self):
        # 乙丑(1)・丙戌(22)・丁未(43): 庫気刑が三支完成
        rels = detect_phases(
            [_pillar("year", 1), _pillar("month", 22), _pillar("day", 43)]
        )
        complete = [r for r in _find(rels, "刑", "庫気刑") if r.complete]
        self.assertEqual(len(complete), 1)
        self.assertEqual(complete[0].members, "丑戌未")


class TestNatalChartPhases(unittest.TestCase):
    def test_golden_chart_1990_03_24(self):
        # 庚午 (年)・己卯 (月)・戊子 (日):
        # 年月 = 破 (午卯)、年日 = 冲動 (午子)、月日 = 旺気刑 (子卯)
        chart = build_sanmei_chart(date(1990, 3, 24))
        rels = detect_sanmei_phases(chart)
        by_pair = {(tuple(r.pillars), r.type) for r in rels}
        self.assertIn((("year", "month"), "破"), by_pair)
        self.assertIn((("year", "day"), "冲動"), by_pair)
        self.assertIn((("month", "day"), "刑"), by_pair)
        # 吉凶の評価フィールドは持たない (分類ラベルのみ)
        for r in rels:
            self.assertIn(r.category, ("合法", "散法", "特殊", "拡張"))


if __name__ == "__main__":
    unittest.main()
