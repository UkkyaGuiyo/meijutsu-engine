"""大六壬 (盤計算エンジン) (Phase 33) のテスト。

ゴールデンは E.L.I.S. 調査 #12 で提示された検証値:
- 甲子日・丑将・子時で天地盤は HeavenPlate(d) = d+1
- 四課は 一課=卯/甲、二課=辰/卯、三課=丑/子、四課=寅/丑
- 三伝は初伝=辰、中伝=巳、末伝=午 (二課の下賊上による)
各法の実例は古典の規則で手計算検証したものを使う (各テストに根拠を記す)。
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, time

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.liuren import (
    LiurenTimeUnknownError,
    build_liuren_chart,
    build_liuren_plate,
    enumerate_liuren_candidates,
    heaven_plate,
    yuejiang_for_datetime,
)
from meijutsu_engine.liuren.constants import STEM_LODGING


class TestGolden(unittest.TestCase):
    """彼女提示のゴールデン: 甲子日・丑将 (大吉)・子時。"""

    def setUp(self):
        self.chart = build_liuren_plate("甲", "子", "子", "丑")

    def test_heaven_plate_formula(self):
        # HeavenPlate(d) = (J + d - S) mod 12 = d + 1 (J=丑=1, S=子=0)
        self.assertEqual(heaven_plate(1, 0), {d: (d + 1) % 12 for d in range(12)})
        self.assertEqual(self.chart.heaven_plate, heaven_plate(1, 0))

    def test_lessons(self):
        lessons = self.chart.lessons
        # 一課=卯/甲、二課=辰/卯、三課=丑/子、四課=寅/丑
        self.assertEqual(
            [(l.lower_label, l.upper) for l in lessons],
            [("甲", "卯"), ("卯", "辰"), ("子", "丑"), ("丑", "寅")],
        )
        # 二課は下賊上 (卯木が辰土を克す)、三課・四課は上克下
        self.assertIsNone(lessons[0].relation)
        self.assertEqual(lessons[1].relation, "下賊上")
        self.assertEqual(lessons[2].relation, "上克下")
        self.assertEqual(lessons[3].relation, "上克下")

    def test_transmissions(self):
        t = self.chart.transmissions
        # 下賊上は二課のみのため賊克法で辰が初伝、連鎖で巳・午
        self.assertEqual(t.method, "賊克法")
        self.assertEqual((t.initial, t.middle, t.final), ("辰", "巳", "午"))
        self.assertFalse(t.partial)

    def test_generals_night_reverse(self):
        # 甲日・子時は夜課: 夜貴は未。未は逆行側のため逆行配置
        g = self.chart.generals
        self.assertFalse(g.is_day)
        self.assertEqual(g.guiren_branch_index, 7)  # 未
        self.assertEqual(g.direction, "逆行")
        self.assertEqual(g.by_position[7], "貴人")
        self.assertEqual(g.by_position[6], "螣蛇")   # 逆行で次は午
        self.assertEqual(g.by_position[8], "天后")   # 逆行で最後は申
        self.assertEqual(len(g.by_position), 12)


class TestYuejiang(unittest.TestCase):
    def test_zhongqi_table(self):
        # 中気 -> 月将の対応 (調査 #12 の表)
        from meijutsu_engine.liuren.constants import ZHONGQI_TO_YUEJIANG

        self.assertEqual(
            ZHONGQI_TO_YUEJIANG,
            {"雨水": 11, "春分": 10, "穀雨": 9, "小満": 8, "夏至": 7,
             "大暑": 6, "処暑": 5, "秋分": 4, "霜降": 3, "小雪": 2,
             "冬至": 1, "大寒": 0},
        )

    def test_yuejiang_for_datetime(self):
        # 2024-03-01 は雨水 (2/19) の後・春分の前 -> 登明 (亥)
        info = yuejiang_for_datetime(datetime(2024, 3, 1, 12, 0))
        self.assertEqual((info.name, info.branch), ("登明", "亥"))
        self.assertEqual(info.zhongqi, "雨水")
        # 2024-07-01 は夏至 (6/21) の後・大暑の前 -> 小吉 (未)
        info = yuejiang_for_datetime(datetime(2024, 7, 1, 12, 0))
        self.assertEqual((info.name, info.branch), ("小吉", "未"))
        self.assertEqual(info.zhongqi, "夏至")
        # 2024-12-25 は冬至の後 -> 大吉 (丑)
        info = yuejiang_for_datetime(datetime(2024, 12, 25, 12, 0))
        self.assertEqual((info.name, info.branch), ("大吉", "丑"))
        self.assertEqual(info.zhongqi, "冬至")
        # 2024-01-10 は前年の冬至の後・大寒の前 -> 大吉 (丑)
        info = yuejiang_for_datetime(datetime(2024, 1, 10, 12, 0))
        self.assertEqual((info.name, info.branch), ("大吉", "丑"))


class TestLessons(unittest.TestCase):
    def test_lodging_table(self):
        self.assertEqual(
            STEM_LODGING,
            {"甲": 2, "乙": 4, "丙": 5, "丁": 7, "戊": 5,
             "己": 7, "庚": 8, "辛": 10, "壬": 11, "癸": 1},
        )

    def test_lesson_chain_consistency(self):
        # 二課の下神は一課の上神、四課の下神は三課の上神 (構造の不変条件)
        chart = build_liuren_plate("戊", "子", "巳", "戌")
        lessons = chart.lessons
        self.assertEqual(lessons[1].lower_branch_index,
                         lessons[0].upper_branch_index)
        self.assertEqual(lessons[3].lower_branch_index,
                         lessons[2].upper_branch_index)
        # 上神は天地盤と一致する
        for l in lessons:
            self.assertEqual(
                chart.heaven_plate[l.lower_branch_index], l.upper_branch_index
            )


class TestTransmissionMethods(unittest.TestCase):
    def test_hiyo(self):
        # 甲子日・子時・巳将: 天地盤は d+5。
        # 一課 (甲->未・下賊上)、二課 (未->子・下賊上)、三課 (子->巳・下賊上)
        # と賊が 3 件。日干 (甲・陽) と陰陽が同じ上神は子 (二課) のみ
        # -> 比用法で子が初伝、連鎖で巳・戌
        chart = build_liuren_plate("甲", "子", "子", "巳")
        t = chart.transmissions
        self.assertEqual(t.method, "比用法")
        self.assertEqual((t.initial, t.middle, t.final), ("子", "巳", "戌"))

    def test_shogai_simplified(self):
        # 甲子日・子時・寅将: 天地盤は d+2。
        # 一課 (甲->辰・下賊上) と四課 (寅->辰・下賊上) の 2 件が候補で、
        # 上神はどちらも辰 (陽) で日干と陰陽が一致し比用では決まらない
        # -> 涉害法の簡易規則 (辰は季、同順位では課の順序で一課) で辰
        chart = build_liuren_plate("甲", "子", "子", "寅")
        t = chart.transmissions
        self.assertEqual(t.method, "涉害法")
        self.assertTrue(t.shehai_simplified)
        self.assertEqual((t.initial, t.middle, t.final), ("辰", "午", "申"))

    def test_yoke_haoshi(self):
        # 甲丑日・子時・酉将: 天地盤は d+9。四課に克は無く、
        # 二課の上神 申 (金) が日干 甲 (木) を遙克する (蒿矢) -> 遥克法
        chart = build_liuren_plate("甲", "丑", "子", "酉")
        t = chart.transmissions
        self.assertEqual(t.method, "遥克法")
        self.assertEqual((t.initial, t.middle, t.final), ("申", "巳", "寅"))

    def test_bosei_yin_day(self):
        # 乙未日・子時・戌将: 天地盤は d+10。四課に克・遥克が無い。
        # 乙は陰日のため、酉が天盤で乗る地盤の支 (亥) が初伝、
        # 中伝は支上神 (巳)、末伝は干上神 (寅) -> 昴星法
        chart = build_liuren_plate("乙", "未", "子", "戌")
        t = chart.transmissions
        self.assertEqual(t.method, "昴星法")
        self.assertEqual((t.initial, t.middle, t.final), ("亥", "巳", "寅"))

    def test_besseki_yang_day(self):
        # 丙辰日・子時・丑将: 天地盤は d+1。四課は一課と四課が重なり
        # 三課のみ (四課不全)、克・遥克は無い。丙は剛日のため、五合の
        # 辛の寄宮 (戌) の上神 亥 が初伝、中末伝は干上神 午 -> 別責法
        # (丙辰は『六壬大全』が別責の九課に挙げる日の一つ)
        chart = build_liuren_plate("丙", "辰", "子", "丑")
        t = chart.transmissions
        self.assertEqual(t.method, "別責法")
        self.assertEqual((t.initial, t.middle, t.final), ("亥", "午", "午"))

    def test_hassen_yang_day(self):
        # 甲寅日・子時・辰将: 日干寄宮 (寅) と日支が同位で四課は二課に
        # 縮退 (八専)。克が無いため、陽日は干上神 午 から本位を含めて
        # 順に三位 = 申 が初伝、中末伝は干上神 午 -> 八専法
        chart = build_liuren_plate("甲", "寅", "子", "辰")
        t = chart.transmissions
        self.assertEqual(t.method, "八専法")
        self.assertEqual((t.initial, t.middle, t.final), ("申", "午", "午"))

    def test_fuyin_with_control_uses_normal_chain(self):
        # 乙日・午将・午時: 月将 = 時支で伏吟 (天地盤は不動)。
        # 一課は乙 (木) が寄宮 辰 (土) の上神 辰 を克す下賊上があるため、
        # 通常の賊克法で解決し partial にはならない
        chart = build_liuren_plate("乙", "子", "午", "午")
        t = chart.transmissions
        self.assertEqual(t.method, "賊克法")
        self.assertFalse(t.partial)
        self.assertEqual((t.initial, t.middle, t.final), ("辰", "辰", "辰"))

    def test_fuyin_without_control_is_partial(self):
        # 甲子日・子将・子時: 伏吟で四課に克が無い。初伝は剛日の入口
        # 規則で干上神 寅、中末伝は刑による進め方が確定範囲外のため
        # 未確定 (partial)
        chart = build_liuren_plate("甲", "子", "子", "子")
        t = chart.transmissions
        self.assertEqual(t.method, "伏吟法")
        self.assertTrue(t.partial)
        self.assertEqual(t.initial, "寅")
        self.assertIsNone(t.middle)
        self.assertIsNone(t.final)

    def test_fanyin_without_control_is_partial(self):
        # 丁丑日・子時・午将: 月将と時支が冲で返吟。四課に克が無い。
        # 初伝は井欄射の入口規則で亥位の上神 巳、中末伝は未確定
        # (丁丑は井欄射の六日の一つ)
        chart = build_liuren_plate("丁", "丑", "子", "午")
        t = chart.transmissions
        self.assertEqual(t.method, "返吟法")
        self.assertTrue(t.partial)
        self.assertEqual(t.initial, "巳")
        self.assertIsNone(t.middle)
        self.assertIsNone(t.final)


class TestGenerals(unittest.TestCase):
    def test_day_forward(self):
        # 甲日・午時は昼課: 昼貴は丑。丑は順行側のため順行配置
        chart = build_liuren_plate("甲", "子", "午", "丑")
        g = chart.generals
        self.assertTrue(g.is_day)
        self.assertEqual(g.guiren_branch_index, 1)  # 丑
        self.assertEqual(g.direction, "順行")
        self.assertEqual(g.by_position[1], "貴人")
        self.assertEqual(g.by_position[2], "螣蛇")   # 順行で次は寅
        self.assertEqual(g.by_position[0], "天后")   # 順行で最後は子

    def test_guiren_tables(self):
        from meijutsu_engine.liuren.constants import GUIREN_DAY, GUIREN_NIGHT

        self.assertEqual(
            GUIREN_DAY,
            {"甲": 1, "戊": 1, "庚": 1, "乙": 0, "己": 0, "丙": 11,
             "丁": 11, "壬": 3, "癸": 3, "辛": 6},
        )
        self.assertEqual(
            GUIREN_NIGHT,
            {"甲": 7, "戊": 7, "庚": 7, "乙": 8, "己": 8, "丙": 9,
             "丁": 9, "壬": 5, "癸": 5, "辛": 2},
        )

    def test_all_positions_covered(self):
        chart = build_liuren_plate("壬", "申", "酉", "卯")
        self.assertEqual(set(chart.generals.by_position), set(range(12)))
        self.assertEqual(
            set(chart.generals.by_position.values()),
            {"貴人", "螣蛇", "朱雀", "六合", "勾陳", "青龍",
             "天空", "白虎", "太常", "玄武", "太陰", "天后"},
        )


class TestBuildChart(unittest.TestCase):
    def test_time_unknown_raises(self):
        with self.assertRaises(LiurenTimeUnknownError):
            build_liuren_chart(date(1990, 3, 24), None)

    def test_candidates_are_separated(self):
        charts = enumerate_liuren_candidates(date(1990, 3, 24))
        self.assertEqual(len(charts), 12)
        self.assertTrue(all(c.is_candidate for c in charts))
        self.assertEqual(
            [c.candidate_hour_branch for c in charts],
            list("子丑寅卯辰巳午未申酉戌亥"),
        )

    def test_full_chart_consistency(self):
        # 1990-03-24 は四柱で 戊子日 (算命学のゴールデンと同日)。
        # 10:30 は巳時。3/24 は春分の後のため月将は河魁 (戌)
        chart = build_liuren_chart(date(1990, 3, 24), time(10, 30))
        self.assertFalse(chart.is_candidate)
        self.assertEqual(chart.day_pillar, "戊子")
        self.assertEqual(chart.hour_branch, "巳")
        self.assertEqual((chart.yuejiang_name, chart.yuejiang_branch),
                         ("河魁", "戌"))
        self.assertIsNotNone(chart.yuejiang)
        self.assertEqual(chart.yuejiang.zhongqi, "春分")
        # 四課・天将の構造
        self.assertEqual(len(chart.lessons), 4)
        self.assertEqual(set(chart.generals.by_position), set(range(12)))
        self.assertIn(chart.transmissions.initial,
                      list("子丑寅卯辰巳午未申酉戌亥") + [None])
        # 推命レイヤーは未実装として注記される
        self.assertTrue(any("推命" in n for n in chart.notes))
        # as_dict が JSON 化できる形で返る
        d = chart.as_dict()
        self.assertEqual(d["day_pillar"], "戊子")
        self.assertEqual(d["transmissions"]["method"],
                         chart.transmissions.method)


class TestConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = MeijutsuConfig()
        self.assertEqual(cfg.liuren_guiren_profile, "common")
        self.assertEqual(cfg.liuren_day_night_boundary, "mao_you")

    def test_kaoyuan_rejected_as_unimplemented(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(liuren_guiren_profile="kaoyuan")

    def test_sunrise_sunset_rejected_as_unimplemented(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(liuren_day_night_boundary="sunrise_sunset")

    def test_unknown_values_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(liuren_guiren_profile="unknown_profile")
        with self.assertRaises(ValueError):
            MeijutsuConfig(liuren_day_night_boundary="unknown_boundary")


if __name__ == "__main__":
    unittest.main()
