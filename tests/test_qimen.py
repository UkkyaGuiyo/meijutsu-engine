"""奇門遁甲 (時家転盤) (Phase 32) のテスト。

ゴールデンは E.L.I.S. 調査 #12 で提示された検証値:
- 立春で 己卯日は上元・陽遁八局、甲申日は中元・陽遁五局、
  丙子日は下元・陽遁二局
- 陽遁一局の地盤: 坎1=戊・坤2=己・震3=庚・巽4=辛・中5=壬・乾6=癸・
  兌7=丁・艮8=丙・離9=乙
- 甲子時 (陽遁一局): 値符は天蓬で坎一宮、値使は休門で坎一宮
- 乙丑時: 値符の天蓬が離九宮へ、値使の休門が坤二宮へ移る
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, time

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.qimen import (
    JuInfo,
    QimenTimeUnknownError,
    analyze_mingli,
    build_qimen_chart,
    build_qimen_plate,
    determine_ju,
    dun_for_term,
    earth_plate,
    enumerate_qimen_candidates,
    ju_number,
    yuan_for_day,
)


def _ju_info(term="立春", dun="陽遁", yuan="上元", ju=1) -> JuInfo:
    return JuInfo(
        term=term,
        term_instant=datetime(2024, 2, 4, 17, 27),
        dun=dun,
        yuan=yuan,
        ju=ju,
        futou_pillar="己卯",
        days_since_futou=0,
        ju_method="chaibu",
        solar_term_backend="approx",
    )


class TestYuanAndJu(unittest.TestCase):
    def test_futou_yuan_classification(self):
        # 上元: 甲子・己卯・甲午・己酉
        for idx in (0, 15, 30, 45):
            self.assertEqual(yuan_for_day(idx).yuan, "上元")
        # 中元: 甲申・己亥・甲寅・己巳
        for idx in (20, 35, 50, 5):
            self.assertEqual(yuan_for_day(idx).yuan, "中元")
        # 下元: 甲戌・己丑・甲辰・己未
        for idx in (10, 25, 40, 55):
            self.assertEqual(yuan_for_day(idx).yuan, "下元")

    def test_yuan_block_follows_futou(self):
        info = yuan_for_day(15)  # 己卯日そのもの
        self.assertEqual(info.futou_pillar, "己卯")
        self.assertEqual(info.days_since_futou, 0)
        # 符頭の翌日・翌々日も同じブロック (同じ元)
        self.assertEqual(yuan_for_day(16).yuan, "上元")
        self.assertEqual(yuan_for_day(16).days_since_futou, 1)
        self.assertEqual(yuan_for_day(19).yuan, "上元")
        self.assertEqual(yuan_for_day(19).days_since_futou, 4)
        # 5 日後は次の符頭 (甲申) のブロック = 中元
        self.assertEqual(yuan_for_day(20).yuan, "中元")

    def test_golden_lichun_ju(self):
        # 彼女提示のゴールデン: 立春で
        # 己卯日 (15) は上元・陽遁八局
        self.assertEqual(yuan_for_day(15).yuan, "上元")
        self.assertEqual(ju_number("立春", "上元"), 8)
        # 甲申日 (20) は中元・陽遁五局
        self.assertEqual(yuan_for_day(20).yuan, "中元")
        self.assertEqual(ju_number("立春", "中元"), 5)
        # 丙子日 (12) は下元 (符頭は甲戌)・陽遁二局
        info = yuan_for_day(12)
        self.assertEqual(info.yuan, "下元")
        self.assertEqual(info.futou_pillar, "甲戌")
        self.assertEqual(ju_number("立春", "下元"), 2)

    def test_ju_table_spot_checks(self):
        # 冬至: 陽遁 1・7・4 / 夏至: 陰遁 9・3・6 (彼女提示)
        self.assertEqual(
            [ju_number("冬至", y) for y in ("上元", "中元", "下元")], [1, 7, 4]
        )
        self.assertEqual(
            [ju_number("夏至", y) for y in ("上元", "中元", "下元")], [9, 3, 6]
        )
        # 小寒: 2・8・5 / 大雪 (陰遁): 4・7・1
        self.assertEqual(
            [ju_number("小寒", y) for y in ("上元", "中元", "下元")], [2, 8, 5]
        )
        self.assertEqual(
            [ju_number("大雪", y) for y in ("上元", "中元", "下元")], [4, 7, 1]
        )

    def test_ju_table_all_terms_in_range(self):
        terms = (
            "冬至", "小寒", "大寒", "立春", "雨水", "驚蟄", "春分", "清明",
            "穀雨", "立夏", "小満", "芒種", "夏至", "小暑", "大暑", "立秋",
            "処暑", "白露", "秋分", "寒露", "霜降", "立冬", "小雪", "大雪",
        )
        for term in terms:
            for yuan in ("上元", "中元", "下元"):
                self.assertIn(ju_number(term, yuan), range(1, 10))

    def test_dun_for_term(self):
        self.assertEqual(dun_for_term("冬至"), "陽遁")
        self.assertEqual(dun_for_term("芒種"), "陽遁")
        self.assertEqual(dun_for_term("夏至"), "陰遁")
        self.assertEqual(dun_for_term("大雪"), "陰遁")


class TestEarthPlate(unittest.TestCase):
    def test_yang_dun_ju1_golden(self):
        self.assertEqual(
            earth_plate(1, "陽遁"),
            {1: "戊", 2: "己", 3: "庚", 4: "辛", 5: "壬",
             6: "癸", 7: "丁", 8: "丙", 9: "乙"},
        )

    def test_yin_dun_ju9_descending(self):
        self.assertEqual(
            earth_plate(9, "陰遁"),
            {9: "戊", 8: "己", 7: "庚", 6: "辛", 5: "壬",
             4: "癸", 3: "丁", 2: "丙", 1: "乙"},
        )

    def test_all_ju_are_permutations(self):
        for ju in range(1, 10):
            for dun in ("陽遁", "陰遁"):
                plate = earth_plate(ju, dun)
                self.assertEqual(sorted(plate.values()),
                                 sorted("戊己庚辛壬癸丁丙乙"))


class TestZhifuZhishiGolden(unittest.TestCase):
    def test_jiazi_hour_yang_ju1(self):
        chart = build_qimen_plate(_ju_info(), 0, "庚")  # 甲子時
        self.assertEqual(chart.xun_name, "甲子旬")
        self.assertEqual(chart.xun_rigi, "戊")
        self.assertEqual(chart.zhifu_star, "天蓬")
        self.assertEqual(chart.zhifu_origin_palace, 1)
        self.assertEqual(chart.zhifu_palace, 1)
        self.assertEqual(chart.star_positions["天蓬"], 1)
        self.assertEqual(chart.zhishi_door, "休門")
        self.assertEqual(chart.zhishi_palace, 1)
        self.assertEqual(chart.door_positions["休門"], 1)

    def test_yichou_hour_yang_ju1(self):
        chart = build_qimen_plate(_ju_info(), 1, "庚")  # 乙丑時
        # 値符の天蓬が離九宮へ
        self.assertEqual(chart.zhifu_star, "天蓬")
        self.assertEqual(chart.zhifu_palace, 9)
        self.assertEqual(chart.star_positions["天蓬"], 9)
        # 他の星は洛書の外周順序を保って回転する
        self.assertEqual(chart.star_positions["天芮"], 1)
        self.assertEqual(chart.star_positions["天冲"], 2)
        self.assertEqual(chart.star_positions["天輔"], 3)
        self.assertEqual(chart.star_positions["天心"], 4)
        self.assertEqual(chart.star_positions["天柱"], 6)
        self.assertEqual(chart.star_positions["天任"], 7)
        self.assertEqual(chart.star_positions["天英"], 8)
        # 天禽は天芮と同宮
        self.assertEqual(chart.star_positions["天禽"],
                         chart.star_positions["天芮"])
        # 天盤干は回転した星が元の宮の地盤干を伴う
        self.assertEqual(chart.heaven_plate[9], "戊")
        self.assertEqual(chart.heaven_plate[1], "己")
        # 値使の休門が坤二宮へ
        self.assertEqual(chart.zhishi_door, "休門")
        self.assertEqual(chart.zhishi_steps, 1)
        self.assertEqual(chart.zhishi_palace, 2)
        self.assertEqual(chart.door_positions["休門"], 2)

    def test_gods_yang_ascending(self):
        chart = build_qimen_plate(_ju_info(), 0, "庚")  # 甲子時・値符は坎 1
        self.assertEqual(
            chart.god_positions,
            {"値符": 1, "螣蛇": 2, "太陰": 3, "六合": 4,
             "白虎": 6, "玄武": 7, "九地": 8, "九天": 9},
        )

    def test_gods_yin_descending(self):
        info = _ju_info(term="夏至", dun="陰遁", yuan="上元", ju=9)
        chart = build_qimen_plate(info, 0, "庚")  # 甲子時: 旬首の戊は離 9
        self.assertEqual(chart.zhifu_star, "天英")
        self.assertEqual(chart.zhifu_palace, 9)
        self.assertEqual(
            chart.god_positions,
            {"値符": 9, "螣蛇": 8, "太陰": 7, "六合": 6,
             "白虎": 4, "玄武": 3, "九地": 2, "九天": 1},
        )

    def test_zhifu_tianqin_parasitic(self):
        # 甲辰時 (40): 旬首の六儀は壬で、陽遁一局では中 5 宮にある
        chart = build_qimen_plate(_ju_info(), 40, "庚")
        self.assertEqual(chart.xun_rigi, "壬")
        self.assertEqual(chart.zhifu_star, "天禽")
        self.assertEqual(chart.zhifu_origin_palace, 5)
        self.assertTrue(chart.zhifu_parasitic)
        # 時干が甲のため値符は寄宮先の坤 2 に留まる
        self.assertEqual(chart.zhifu_palace, 2)
        self.assertEqual(chart.star_positions["天禽"], 2)
        # 値使は中 5 に門が無いため坤 2 の死門が起点
        self.assertEqual(chart.zhishi_door, "死門")
        self.assertEqual(chart.zhishi_origin_palace, 2)


class TestMingli(unittest.TestCase):
    def test_life_palace_and_relations(self):
        plate = earth_plate(1, "陽遁")
        result = analyze_mingli("庚", plate)  # 年干 庚 = 金
        self.assertEqual(result.life_element, "金")
        self.assertEqual(result.life_palace, 3)  # 庚は震 3 宮
        self.assertEqual(result.life_palace_status, "確定")
        by_palace = {r.palace: r for r in result.relations}
        self.assertEqual(by_palace[1].relation, "父母")        # 戊 (土) 生金
        self.assertEqual(by_palace[6].relation, "子孫")        # 癸 (水) は金生
        self.assertEqual(by_palace[4].relation, "兄弟")        # 辛 (金) 同じ
        self.assertEqual(by_palace[7].relation, "官禄・疾病")  # 丁 (火) 克金
        self.assertEqual(by_palace[9].relation, "妻妾・財禄")  # 乙 (木) は金克

    def test_jia_year_life_palace_undetermined(self):
        result = analyze_mingli("甲", earth_plate(1, "陽遁"))
        self.assertIsNone(result.life_palace)
        self.assertEqual(result.life_palace_status, "判定不能")
        # 六親の抽出自体は年干の五行で行える
        self.assertEqual(len(result.relations), 9)


class TestBuildChart(unittest.TestCase):
    def test_time_unknown_raises(self):
        with self.assertRaises(QimenTimeUnknownError):
            build_qimen_chart(date(1990, 3, 24), None)

    def test_candidates_are_separated(self):
        charts = enumerate_qimen_candidates(date(1990, 3, 24))
        self.assertEqual(len(charts), 12)
        self.assertTrue(all(c.is_candidate for c in charts))
        self.assertEqual(
            [c.candidate_hour_branch for c in charts],
            list("子丑寅卯辰巳午未申酉戌亥"),
        )

    def test_full_chart_consistency(self):
        chart = build_qimen_chart(date(1990, 3, 24), time(10, 30))
        self.assertFalse(chart.is_candidate)
        self.assertIn(chart.ju_info.ju, range(1, 10))
        self.assertIn(chart.ju_info.dun, ("陽遁", "陰遁"))
        # 星は外周 8 宮への配置 (天禽は天芮と同宮)
        ring = {1, 2, 3, 4, 6, 7, 8, 9}
        self.assertTrue(set(chart.star_positions.values()) <= ring)
        self.assertEqual(
            chart.star_positions["天禽"], chart.star_positions["天芮"]
        )
        # 門は 8 つすべて異なる宮、神は外周 8 宮を覆う
        self.assertEqual(len(set(chart.door_positions.values())), 8)
        self.assertEqual(set(chart.god_positions.values()), ring)
        # 値符の宮に八神の値符がいる
        self.assertEqual(chart.god_positions["値符"], chart.zhifu_palace)
        # 命理レイヤーが付く
        self.assertEqual(chart.mingli.life_stem, chart.year_stem)
        self.assertEqual(len(chart.mingli.relations), 9)

    def test_determine_ju_terms(self):
        # 冬至の期間 (2024-12-22 正午) は陽遁、夏至の期間は陰遁
        ju_w = determine_ju(datetime(2024, 12, 22, 12, 0), 0)
        self.assertEqual(ju_w.term, "冬至")
        self.assertEqual(ju_w.dun, "陽遁")
        ju_s = determine_ju(datetime(2024, 6, 22, 12, 0), 0)
        self.assertEqual(ju_s.term, "夏至")
        self.assertEqual(ju_s.dun, "陰遁")


class TestConfig(unittest.TestCase):
    def test_zhiyun_rejected_as_unimplemented(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(qimen_ju_method="zhiyun")

    def test_unknown_method_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(qimen_ju_method="unknown_method")

    def test_defaults(self):
        cfg = MeijutsuConfig()
        self.assertEqual(cfg.qimen_ju_method, "chaibu")
        self.assertEqual(cfg.qimen_mingli_profile, "qimen_zhigui")


if __name__ == "__main__":
    unittest.main()
