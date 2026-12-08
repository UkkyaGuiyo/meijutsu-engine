"""九星気学 (Phase 22) のテスト。

ゴールデン値の出典: E.L.I.S. 調査 #07 (notes/elis_research_07_kyusei.md)。
- 年星の例 (2025=二黒 〜 2035=一白、9 年周期で逆行) は同調査 §1-1。
- 1928-01-20 生まれ -> 節年 1927・本命星 一白・月命星 六白・日命星 二黒・
  日干支 己未 は園田 1934『改正方位明鑑』p.8 の実例 (同調査 §7-1)。
- 中宮=六白の飛泊表 (離宮=一白 等) も同調査 §7-1 の配置表。
- 2026-12-04 -> 日盤中央星 三碧・陰遁・日干支 壬子 は同調査 §7-3。
- 2026-11-15 23:30 -> 時盤は 11 月 16 日扱い・子刻・日干支 甲午・
  中央星 九紫 は同調査 §7-4。
- 2026 年立春は 2 月 4 日 05:02 JST (同調査 §5-2)。時刻不明なら
  本命星は 二黒/一白、月命星は 九紫/八白 の候補になる。
- 1900〜2100 年の園田方式の置閏は 18 回という実装例 (同調査 §2-5)
  と、切り替え間隔が 180 日 / 240 日のみになることを長期検証する。
"""
import unittest
from datetime import date, datetime, timedelta

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.kyusei import (
    build_day_chart,
    build_hour_chart,
    build_kyusei_chart,
    flying_chart,
    month_star,
    nearest_jiazi_switch,
    resolve_day,
    star_palace,
    switch_points_around,
    year_star,
)
from meijutsu_engine.kyusei.constants import (
    GEN_START_STARS,
    HOME_STAR_BY_PALACE,
    STARS,
)


class TestYearStar(unittest.TestCase):
    def test_golden_table_2025_2035(self):
        expected = {
            2025: 2, 2026: 1, 2027: 9, 2028: 8, 2029: 7, 2030: 6,
            2031: 5, 2032: 4, 2033: 3, 2034: 2, 2035: 1,
        }
        for y, star in expected.items():
            self.assertEqual(year_star(y), star, f"year {y}")

    def test_nine_year_cycle(self):
        for y in range(1900, 2100):
            self.assertEqual(year_star(y + 9), year_star(y))
            self.assertEqual(year_star(y + 1), ((year_star(y) - 2) % 9) + 1)

    def test_sonoda_year_board_1927_1928(self):
        # 園田の年盤表: 1927 年が一白中宮、1928 年が九紫中宮 (調査 #07 §1-1)
        self.assertEqual(year_star(1927), 1)
        self.assertEqual(year_star(1928), 9)


class TestMonthStar(unittest.TestCase):
    def test_group_table(self):
        # 寅月 (index 0) の中宮星はグループで決まる
        for star, base in ((1, 8), (4, 8), (7, 8), (2, 2), (5, 2), (8, 2),
                           (3, 5), (6, 5), (9, 5)):
            self.assertEqual(month_star(star, 0), base)

    def test_retrograde_by_month(self):
        # 本命星 一白: 寅月 八白 -> 卯月 七赤 -> ... と逆行する
        seq = [month_star(1, i) for i in range(12)]
        self.assertEqual(seq, [8, 7, 6, 5, 4, 3, 2, 1, 9, 8, 7, 6])
        seq = [month_star(2, i) for i in range(12)]
        self.assertEqual(seq, [2, 1, 9, 8, 7, 6, 5, 4, 3, 2, 1, 9])
        seq = [month_star(3, i) for i in range(12)]
        self.assertEqual(seq, [5, 4, 3, 2, 1, 9, 8, 7, 6, 5, 4, 3])


class TestFlyingChart(unittest.TestCase):
    def test_center_six_full_board(self):
        # 調査 #07 §7-1 の配置表 (中宮=六白)
        chart = flying_chart(6)
        self.assertEqual(
            chart,
            {
                "center": 6, "northwest": 7, "west": 8, "northeast": 9,
                "south": 1, "north": 2, "southwest": 3, "east": 4,
                "southeast": 5,
            },
        )

    def test_center_five_is_home_board(self):
        # 中宮=五黄で定位盤そのものになる
        chart = flying_chart(5)
        for palace, star in HOME_STAR_BY_PALACE.items():
            self.assertEqual(chart[palace], star)

    def test_all_centers_are_permutations(self):
        for center in range(1, 10):
            chart = flying_chart(center)
            self.assertEqual(sorted(chart.values()), list(range(1, 10)))
            self.assertEqual(chart["center"], center)
            self.assertEqual(star_palace(chart, center), "center")

    def test_invalid_center(self):
        with self.assertRaises(ValueError):
            flying_chart(0)
        with self.assertRaises(ValueError):
            flying_chart(10)


class TestNatalGolden1928(unittest.TestCase):
    """園田 1934 の実例: 1928 年 1 月 20 日生まれ。"""

    def test_honmei_getsumei_nichimei(self):
        chart = build_kyusei_chart(datetime(1928, 1, 20, 12, 0))
        self.assertEqual(chart.solar_year, 1927)
        self.assertEqual(chart.honmei.status, "confirmed")
        self.assertEqual(chart.honmei.value, 1)   # 一白水星
        self.assertEqual(chart.getsumei.value, 6)  # 六白金星
        self.assertEqual(chart.nichimei.value, 2)  # 二黒土星
        self.assertEqual(chart.day_chart.day_pillar, "己未")

    def test_year_and_month_charts(self):
        chart = build_kyusei_chart(datetime(1928, 1, 20, 12, 0))
        self.assertEqual(chart.year_chart["center"], 1)
        self.assertEqual(chart.month_chart["center"], 6)
        # 月盤 (中宮=六白) で本命星 一白は離宮に入る (傾斜計算の前提確認)
        self.assertEqual(star_palace(chart.month_chart, 1), "south")


class TestDayChart(unittest.TestCase):
    def test_golden_2026_12_04(self):
        chart = build_day_chart(date(2026, 12, 4))
        self.assertEqual(chart.center_star, 3)  # 三碧木星
        self.assertEqual(chart.resolution.dun, "yin")
        self.assertEqual(chart.day_pillar, "壬子")

    def test_switch_days_start_stars(self):
        config = MeijutsuConfig()
        points = switch_points_around(date(2026, 6, 1), config)
        for p in points:
            r = resolve_day(p.date, config)
            self.assertEqual(r.days_from_switch, 0)
            self.assertEqual(r.gen, "上元")
            if p.dun == "yang":
                self.assertEqual(r.center_star, 1)  # 陽遁は一白から
            else:
                self.assertEqual(r.center_star, 9)  # 陰遁は九紫から

    def test_gen_start_stars(self):
        config = MeijutsuConfig()
        points = switch_points_around(date(2026, 6, 1), config)
        # 間隔 180 日の遁について、三元の開始星が仕様どおりか
        checked = 0
        for i, p in enumerate(points[:-1]):
            gap = (points[i + 1].date - p.date).days
            if gap != 180:
                continue
            for gen_idx in range(3):
                r = resolve_day(p.date + timedelta(days=60 * gen_idx), config)
                self.assertEqual(r.center_star, GEN_START_STARS[p.dun][gen_idx])
                checked += 1
        self.assertGreater(checked, 0)

    def test_nearest_jiazi_cutoff_variants(self):
        # 干支番号 K=29 (癸巳) の日: cutoff 29 では前の甲子、28 では次の甲子
        # 2026-12-16 は甲子日 (切り替え日) なので、その 29 日後が癸巳
        jiazi = date(2026, 12, 16)
        keshi = jiazi + timedelta(days=29)
        self.assertEqual(nearest_jiazi_switch(keshi, 29), jiazi)
        self.assertEqual(
            nearest_jiazi_switch(keshi, 28), jiazi + timedelta(days=60)
        )
        # 甲子日そのものはどちらの境界でも当日
        self.assertEqual(nearest_jiazi_switch(jiazi, 29), jiazi)
        self.assertEqual(nearest_jiazi_switch(jiazi, 28), jiazi)


class TestLeapInsertion(unittest.TestCase):
    """置閏 (園田 1930 方式) の長期検証。"""

    def test_gap_distribution_and_leap_count_1900_2100(self):
        config = MeijutsuConfig()
        points = switch_points_around(date(2000, 1, 1), config)
        # 前後 2 年分では足りないため、年ごとに集めて重複を除く
        all_points = {}
        for y in range(1900, 2101):
            for p in switch_points_around(date(y, 7, 1), config):
                all_points[p.date] = p
        pts = [all_points[k] for k in sorted(all_points)]
        pts = [p for p in pts if date(1900, 1, 1) <= p.date <= date(2100, 12, 31)]
        gaps = [
            (pts[i + 1].date - pts[i].date).days for i in range(len(pts) - 1)
        ]
        self.assertTrue(set(gaps) <= {180, 240}, f"gaps: {sorted(set(gaps))}")
        # 調査 #07 §2-5: 1900〜2100 年の園田方式の置閏は 18 回とする実装例
        self.assertEqual(gaps.count(240), 18)

    def test_leap_segment_structure(self):
        config = MeijutsuConfig()
        # 2019-11-23 開始の陽遁は間隔 240 日 (置閏あり)
        start = date(2019, 11, 23)
        r0 = resolve_day(start, config)
        self.assertEqual(r0.gap_days, 240)
        self.assertEqual(r0.dun, "yang")
        # 180 日目 (閏の初日) は甲子日で旧遁の開始星 (一白) に戻る
        seg_start = start + timedelta(days=180)
        r_seg = resolve_day(seg_start, config)
        self.assertEqual(r_seg.dun, "leap")
        self.assertEqual(r_seg.leap_phase, "first")
        self.assertEqual(r_seg.center_star, 1)
        # 30 日間は陽遁のまま順行: 癸巳日 = 三碧
        r29 = resolve_day(seg_start + timedelta(days=29), config)
        self.assertEqual(r29.center_star, 3)
        self.assertEqual(r29.leap_phase, "first")
        # 甲午日: 同じ星 (三碧) を重複させる
        r30 = resolve_day(seg_start + timedelta(days=30), config)
        self.assertEqual(r30.center_star, 3)
        self.assertEqual(r30.leap_phase, "duplicate")
        # 以後は陰遁方向 (逆行): 二黒 -> 一白 -> 九紫 ...
        self.assertEqual(resolve_day(seg_start + timedelta(days=31), config).center_star, 2)
        self.assertEqual(resolve_day(seg_start + timedelta(days=32), config).center_star, 1)
        self.assertEqual(resolve_day(seg_start + timedelta(days=33), config).center_star, 9)
        # 閏の最終日は一白、翌日 (次の甲子) から九紫で陰遁上元
        r59 = resolve_day(seg_start + timedelta(days=59), config)
        self.assertEqual(r59.center_star, 1)
        self.assertEqual(r59.leap_phase, "second")
        r_next = resolve_day(seg_start + timedelta(days=60), config)
        self.assertEqual(r_next.dun, "yin")
        self.assertEqual(r_next.center_star, 9)
        self.assertEqual(r_next.gen, "上元")
        self.assertEqual(r_next.days_from_switch, 0)

    def test_continuity_2019_2029(self):
        """隣接日の星は ±1 で進む。同値になるのは切り替え日と
        置閏の甲午重複日だけ。"""
        config = MeijutsuConfig()
        points = switch_points_around(date(2024, 1, 1), config)
        switch_dates = set()
        for y in range(2018, 2031):
            for p in switch_points_around(date(y, 7, 1), config):
                switch_dates.add(p.date)
        prev = None
        d = date(2019, 1, 1)
        while d <= date(2029, 12, 31):
            r = resolve_day(d, config)
            if prev is not None:
                diff = (r.center_star - prev.center_star) % 9
                if diff == 0:
                    is_switch = d in switch_dates
                    is_dup = r.dun == "leap" and r.leap_phase == "duplicate"
                    self.assertTrue(
                        is_switch or is_dup,
                        f"unexpected duplicate star at {d}",
                    )
                else:
                    self.assertIn(
                        diff, (1, 8), f"star jump at {d}: "
                        f"{prev.center_star} -> {r.center_star}"
                    )
            prev = r
            d += timedelta(days=1)

    def test_cutoff_28_profile_runs(self):
        config = MeijutsuConfig(kyusei_jiazi_cutoff=28)
        chart = build_day_chart(date(2026, 12, 4), config)
        self.assertIn(chart.center_star, range(1, 10))


class TestHourChart(unittest.TestCase):
    def test_golden_2026_11_15_2330(self):
        # 調査 #07 §7-4: 23:30 は翌日 (11/16) の子刻として扱う
        chart = build_hour_chart(datetime(2026, 11, 15, 23, 30))
        self.assertEqual(chart.clock_date, date(2026, 11, 15))
        self.assertEqual(chart.chart_date, date(2026, 11, 16))
        self.assertEqual(chart.hour_branch, "子")
        self.assertEqual(chart.day_pillar, "甲午")
        self.assertEqual(chart.center_star, 9)  # 九紫火星
        self.assertEqual(chart.dun, "yin")

    def test_same_day_attribution(self):
        config = MeijutsuConfig(kyusei_hour_day_attribution="same_day")
        chart = build_hour_chart(datetime(2026, 11, 15, 23, 30), config)
        self.assertEqual(chart.chart_date, date(2026, 11, 15))
        self.assertEqual(chart.hour_branch, "子")

    def test_hour_progression_yang(self):
        # 陽遁期間 (2027 年 1 月) の子・卯・午・酉日: 子刻は一白、
        # 以後の刻は +1 ずつ進む
        found = 0
        d = date(2027, 1, 1)
        while d <= date(2027, 1, 31) and found < 2:
            day = build_day_chart(d)
            if day.resolution.dun == "yang" and day.day_pillar[1] in "子卯午酉":
                zi = build_hour_chart(datetime(d.year, d.month, d.day, 0, 30))
                self.assertEqual(zi.center_star, 1)
                self.assertEqual(zi.hour_branch, "子")
                mao = build_hour_chart(datetime(d.year, d.month, d.day, 6, 30))
                self.assertEqual(mao.hour_branch, "卯")
                self.assertEqual(mao.center_star, 4)  # 子から 3 刻進む
                found += 1
            d += timedelta(days=1)
        self.assertGreater(found, 0)


class TestBirthChartTimeUnknown(unittest.TestCase):
    def test_risshun_day_candidates(self):
        # 2026 年立春は 2 月 4 日 05:02 JST (調査 #07 §5-2)
        chart = build_kyusei_chart(date(2026, 2, 4))
        self.assertEqual(chart.honmei.status, "candidates")
        self.assertEqual(chart.honmei.candidates, (2, 1))  # 二黒 / 一白
        self.assertEqual(chart.getsumei.status, "candidates")
        self.assertEqual(chart.getsumei.candidates, (9, 8))  # 九紫 / 八白
        self.assertIsNone(chart.solar_year)
        self.assertIsNone(chart.year_chart)
        # 日命星は日界 0 時方式では確定する
        self.assertEqual(chart.nichimei.status, "confirmed")
        # 時命星は判定不能
        self.assertEqual(chart.jimei.status, "undetermined")
        self.assertEqual(chart.jimei.reason, "birth_time_missing")
        self.assertIsNone(chart.hour_chart)

    def test_risshun_day_with_time(self):
        before = build_kyusei_chart(datetime(2026, 2, 4, 4, 0))
        self.assertEqual(before.honmei.value, 2)   # 立春前: 二黒
        self.assertEqual(before.getsumei.value, 9)  # 九紫
        after = build_kyusei_chart(datetime(2026, 2, 4, 6, 0))
        self.assertEqual(after.honmei.value, 1)   # 立春後: 一白
        self.assertEqual(after.getsumei.value, 8)  # 八白

    def test_ordinary_date_time_unknown(self):
        chart = build_kyusei_chart(date(1990, 3, 24))
        self.assertEqual(chart.honmei.status, "confirmed")
        self.assertEqual(chart.getsumei.status, "confirmed")
        self.assertEqual(chart.nichimei.status, "confirmed")
        self.assertEqual(chart.jimei.status, "undetermined")
        self.assertIsNotNone(chart.year_chart)
        self.assertIsNotNone(chart.day_chart)

    def test_setsuiri_day_candidates(self):
        # 節入り当日 (2026 年の啓蟄は 3 月 5 日) は月命星が候補になる
        chart = build_kyusei_chart(date(2026, 3, 5))
        self.assertEqual(chart.getsumei.status, "candidates")
        self.assertEqual(len(chart.getsumei.candidates), 2)
        self.assertEqual(chart.honmei.status, "confirmed")

    def test_hour23_day_boundary_candidates(self):
        config = MeijutsuConfig(kyusei_day_boundary="hour_23")
        chart = build_kyusei_chart(date(1990, 3, 24), config)
        self.assertEqual(chart.nichimei.status, "candidates")
        self.assertEqual(len(chart.nichimei.candidates), 2)
        self.assertIsNone(chart.day_chart)

    def test_hour23_boundary_with_time(self):
        config = MeijutsuConfig(kyusei_day_boundary="hour_23")
        late = build_kyusei_chart(datetime(2026, 12, 3, 23, 30), config)
        # 23 時台は翌日 (12/4) の日盤 = 三碧
        self.assertEqual(late.nichimei.value, 3)
        self.assertEqual(late.day_chart.date, date(2026, 12, 4))
        # 0 時日界では当日 (12/3) の日盤
        plain = build_kyusei_chart(datetime(2026, 12, 3, 23, 30))
        self.assertEqual(plain.day_chart.date, date(2026, 12, 3))

    def test_hour_chart_disabled(self):
        config = MeijutsuConfig(kyusei_hour_chart_enabled=False)
        chart = build_kyusei_chart(datetime(1990, 3, 24, 10, 30), config)
        self.assertEqual(chart.jimei.status, "not_applicable")
        self.assertIsNone(chart.hour_chart)
        self.assertEqual(chart.honmei.status, "confirmed")

    def test_as_dict_roundtrip_shape(self):
        chart = build_kyusei_chart(datetime(1928, 1, 20, 12, 0))
        d = chart.as_dict()
        self.assertEqual(d["honmei"]["value"], 1)
        self.assertEqual(d["getsumei"]["value"], 6)
        self.assertEqual(d["nichimei"]["value"], 2)
        self.assertEqual(d["day_chart"]["day_pillar"], "己未")
        self.assertEqual(d["month_name"], "丑月")


class TestStarData(unittest.TestCase):
    def test_basic_attributes(self):
        # 調査 #07 §3-1 の基本属性表
        expected = {
            1: ("一白水星", "水", "north", "坎"),
            2: ("二黒土星", "土", "southwest", "坤"),
            3: ("三碧木星", "木", "east", "震"),
            4: ("四緑木星", "木", "southeast", "巽"),
            5: ("五黄土星", "土", "center", ""),
            6: ("六白金星", "金", "northwest", "乾"),
            7: ("七赤金星", "金", "west", "兌"),
            8: ("八白土星", "土", "northeast", "艮"),
            9: ("九紫火星", "火", "south", "離"),
        }
        for n, (name, element, palace, trigram) in expected.items():
            info = STARS[n]
            self.assertEqual(info.name, name)
            self.assertEqual(info.element, element)
            self.assertEqual(info.home_palace, palace)
            self.assertEqual(info.trigram, trigram)
            self.assertTrue(info.classical_symbols)


class TestConfigValidation(unittest.TestCase):
    def test_invalid_values(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_jiazi_cutoff=27)
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_day_boundary="hour_24")
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_leap_profile="aoyagi_1913")
        with self.assertRaises(ValueError):
            MeijutsuConfig(kyusei_hour_day_attribution="previous_day")


if __name__ == "__main__":
    unittest.main()
