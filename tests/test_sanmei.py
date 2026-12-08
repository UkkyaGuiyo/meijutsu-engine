"""算命学 (Phase 11) のゴールデンケーステスト。

期待値は E.L.I.S. 調査 #03 の提示表 (十大主星の対応、十二大従星の
名称・点数、二十八元の高尾方式表、天中殺の旬分類、異常干支の高尾系
13 種) と、古典的な十二運表・十神表を独立に転記したもの。
人体図の既知例 (1990-03-24) は三柱→選択蔵干→8星を手計算で構成した。
"""
import unittest
from datetime import date, time

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.constants import BRANCHES, STEMS, kongwang, pillar_name
from meijutsu_engine.sanmei import (
    SanmeiPillar,
    abnormal_category,
    build_sanmei_chart,
    detect_tenchusatsu,
    follower_star,
    main_star,
    select_hidden_stem,
    tenchusatsu_branches,
)

# ---------------------------------------------------------------------------
# 十大主星の期待表 (行=日干 甲乙丙丁戊己庚辛壬癸、列=対象干 同順)。
# 標準の十神表を算命学名称へ変換したもの。
# ---------------------------------------------------------------------------
EXPECTED_MAIN_STARS = {
    "甲": ["貫索星", "石門星", "鳳閣星", "調舒星", "禄存星", "司禄星", "車騎星", "牽牛星", "龍高星", "玉堂星"],
    "乙": ["石門星", "貫索星", "調舒星", "鳳閣星", "司禄星", "禄存星", "牽牛星", "車騎星", "玉堂星", "龍高星"],
    "丙": ["龍高星", "玉堂星", "貫索星", "石門星", "鳳閣星", "調舒星", "禄存星", "司禄星", "車騎星", "牽牛星"],
    "丁": ["玉堂星", "龍高星", "石門星", "貫索星", "調舒星", "鳳閣星", "司禄星", "禄存星", "牽牛星", "車騎星"],
    "戊": ["車騎星", "牽牛星", "龍高星", "玉堂星", "貫索星", "石門星", "鳳閣星", "調舒星", "禄存星", "司禄星"],
    "己": ["牽牛星", "車騎星", "玉堂星", "龍高星", "石門星", "貫索星", "調舒星", "鳳閣星", "司禄星", "禄存星"],
    "庚": ["禄存星", "司禄星", "車騎星", "牽牛星", "龍高星", "玉堂星", "貫索星", "石門星", "鳳閣星", "調舒星"],
    "辛": ["司禄星", "禄存星", "牽牛星", "車騎星", "玉堂星", "龍高星", "石門星", "貫索星", "調舒星", "鳳閣星"],
    "壬": ["鳳閣星", "調舒星", "禄存星", "司禄星", "車騎星", "牽牛星", "龍高星", "玉堂星", "貫索星", "石門星"],
    "癸": ["調舒星", "鳳閣星", "司禄星", "禄存星", "牽牛星", "車騎星", "玉堂星", "龍高星", "石門星", "貫索星"],
}

# ---------------------------------------------------------------------------
# 十二運の期待表 (行=日干、列=地支 子丑寅卯辰巳午未申酉戌亥)。
# 古典的な十二運表の転記。
# ---------------------------------------------------------------------------
EXPECTED_STAGES = {
    "甲": ["沐浴", "冠帯", "臨官", "帝旺", "衰", "病", "死", "墓", "絶", "胎", "養", "長生"],
    "乙": ["病", "衰", "帝旺", "臨官", "冠帯", "沐浴", "長生", "養", "胎", "絶", "墓", "死"],
    "丙": ["胎", "養", "長生", "沐浴", "冠帯", "臨官", "帝旺", "衰", "病", "死", "墓", "絶"],
    "丁": ["絶", "墓", "死", "病", "衰", "帝旺", "臨官", "冠帯", "沐浴", "長生", "養", "胎"],
    "戊": ["胎", "養", "長生", "沐浴", "冠帯", "臨官", "帝旺", "衰", "病", "死", "墓", "絶"],
    "己": ["絶", "墓", "死", "病", "衰", "帝旺", "臨官", "冠帯", "沐浴", "長生", "養", "胎"],
    "庚": ["死", "墓", "絶", "胎", "養", "長生", "沐浴", "冠帯", "臨官", "帝旺", "衰", "病"],
    "辛": ["長生", "養", "胎", "絶", "墓", "死", "病", "衰", "帝旺", "臨官", "冠帯", "沐浴"],
    "壬": ["帝旺", "衰", "病", "死", "墓", "絶", "胎", "養", "長生", "沐浴", "冠帯", "臨官"],
    "癸": ["臨官", "冠帯", "沐浴", "長生", "養", "胎", "絶", "墓", "死", "病", "衰", "帝旺"],
}

EXPECTED_FOLLOWER_BY_STAGE = {
    "長生": ("天貴星", 9), "沐浴": ("天恍星", 7), "冠帯": ("天南星", 10),
    "臨官": ("天禄星", 11), "帝旺": ("天将星", 12), "衰": ("天堂星", 8),
    "病": ("天胡星", 4), "死": ("天極星", 2), "墓": ("天庫星", 5),
    "絶": ("天馳星", 1), "胎": ("天報星", 3), "養": ("天印星", 6),
}

# 二十八元 (高尾方式) の期待表: 地支 -> [(開始日, 終了日 (None=上限なし), 蔵干)]
EXPECTED_NIJUHACHIGEN = {
    "子": [(0, None, "癸")],
    "丑": [(0, 9, "癸"), (10, 12, "辛"), (13, None, "己")],
    "寅": [(0, 7, "戊"), (8, 14, "丙"), (15, None, "甲")],
    "卯": [(0, None, "乙")],
    "辰": [(0, 9, "乙"), (10, 12, "癸"), (13, None, "戊")],
    "巳": [(0, 5, "戊"), (6, 14, "庚"), (15, None, "丙")],
    "午": [(0, 19, "己"), (20, None, "丁")],
    "未": [(0, 9, "丁"), (10, 12, "乙"), (13, None, "己")],
    "申": [(0, 10, "戊"), (11, 13, "壬"), (14, None, "庚")],
    "酉": [(0, None, "辛")],
    "戌": [(0, 9, "辛"), (10, 12, "丁"), (13, None, "戊")],
    "亥": [(0, 12, "甲"), (13, None, "壬")],
}


class TestMainStarTable(unittest.TestCase):
    def test_all_100_combinations(self):
        for day_stem in STEMS:
            for j, target_stem in enumerate(STEMS):
                with self.subTest(day=day_stem, target=target_stem):
                    self.assertEqual(
                        main_star(day_stem, target_stem),
                        EXPECTED_MAIN_STARS[day_stem][j],
                    )


class TestFollowerStarTable(unittest.TestCase):
    def test_all_120_combinations(self):
        for day_stem in STEMS:
            for j, branch in enumerate(BRANCHES):
                with self.subTest(day=day_stem, branch=branch):
                    f = follower_star(day_stem, branch)
                    stage = EXPECTED_STAGES[day_stem][j]
                    self.assertEqual(f.twelve_stage, stage)
                    self.assertEqual(
                        (f.star, f.energy_points), EXPECTED_FOLLOWER_BY_STAGE[stage]
                    )


class TestTenchusatsuBranches(unittest.TestCase):
    # 旬ごとの天中殺 (甲子旬=戌亥、甲戌旬=申酉、甲申旬=午未、
    # 甲午旬=辰巳、甲辰旬=寅卯、甲寅旬=子丑)
    EXPECTED_BY_DECADE = [
        ("戌", "亥"), ("申", "酉"), ("午", "未"),
        ("辰", "巳"), ("寅", "卯"), ("子", "丑"),
    ]

    def test_all_60_pillars(self):
        for idx in range(60):
            with self.subTest(index=idx, pillar=pillar_name(idx)):
                self.assertEqual(
                    tenchusatsu_branches(idx), self.EXPECTED_BY_DECADE[idx // 10]
                )

    def test_matches_shichu_kongwang(self):
        # 四柱推命の空亡と同値であること (既存実装の再利用の検証)
        for idx in range(60):
            self.assertEqual(tenchusatsu_branches(idx), kongwang(idx))


class TestNijuhachigen(unittest.TestCase):
    def test_range_boundaries(self):
        # 各範囲について 開始日・終了日・終了日の翌日 (次範囲の開始) を検証
        for branch, ranges in EXPECTED_NIJUHACHIGEN.items():
            for k, (start, end, stem) in enumerate(ranges):
                with self.subTest(branch=branch, day=start):
                    self.assertEqual(select_hidden_stem(branch, start), stem)
                if end is not None:
                    with self.subTest(branch=branch, day=end):
                        self.assertEqual(select_hidden_stem(branch, end), stem)
                    with self.subTest(branch=branch, day=end + 1):
                        self.assertEqual(
                            select_hidden_stem(branch, end + 1), ranges[k + 1][2]
                        )

    def test_single_stem_branches_for_large_days(self):
        for branch, stem in (("子", "癸"), ("卯", "乙"), ("酉", "辛")):
            self.assertEqual(select_hidden_stem(branch, 0), stem)
            self.assertEqual(select_hidden_stem(branch, 40), stem)

    def test_shugakuin_profile_rejected(self):
        # 朱学院方式は表データ未確定のため未実装として明示的に拒否する
        with self.assertRaises(ValueError):
            select_hidden_stem("子", 0, "shugakuin")
        with self.assertRaises(ValueError):
            MeijutsuConfig(sanmei_hidden_stem_profile="shugakuin")

    def test_unknown_profile_rejected(self):
        with self.assertRaises(ValueError):
            select_hidden_stem("子", 0, "no-such-profile")
        with self.assertRaises(ValueError):
            MeijutsuConfig(sanmei_hidden_stem_profile="no-such-profile")


class TestAbnormalPillars(unittest.TestCase):
    NORMAL = {"甲戌", "乙亥", "戊戌", "庚子", "辛亥", "丁巳"}
    ANGO = {"辛巳", "壬午", "丙戌", "丁亥", "戊子", "癸巳", "己亥"}

    def test_all_60_pillars(self):
        counts = {"通常異常干支": 0, "暗合異常干支": 0, None: 0}
        for idx in range(60):
            name = pillar_name(idx)
            expected = (
                "通常異常干支" if name in self.NORMAL
                else "暗合異常干支" if name in self.ANGO
                else None
            )
            with self.subTest(pillar=name):
                self.assertEqual(abnormal_category(name), expected)
            counts[expected] += 1
        self.assertEqual(counts["通常異常干支"], 6)
        self.assertEqual(counts["暗合異常干支"], 7)
        self.assertEqual(counts[None], 47)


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


class TestTenchusatsuDetection(unittest.TestCase):
    def test_birth_year_only(self):
        # 年=甲戌(10)・月=甲子(0)・日=甲子(0): 日の天中殺は戌亥 → 生年のみ成立
        r = detect_tenchusatsu(_pillar("year", 10), _pillar("month", 0), _pillar("day", 0))
        self.assertEqual(r.day_pair, ("戌", "亥"))
        self.assertEqual(r.year_pair, ("申", "酉"))
        self.assertTrue(r.birth_year)
        self.assertFalse(r.birth_month)
        self.assertFalse(r.birth_day)   # 年の天中殺 (申酉) に日支・子は含まれない
        self.assertFalse(r.gokan)
        self.assertFalse(r.double)
        self.assertFalse(r.full)

    def test_gokan_and_day_seat(self):
        # 年=壬申(8)・日=甲戌(10): 日の天中殺 (申酉) に年支・申、
        # 年の天中殺 (戌亥) に日支・戌 → 互換成立。日干支 甲戌 は日座でもある
        r = detect_tenchusatsu(_pillar("year", 8), _pillar("month", 0), _pillar("day", 10))
        self.assertTrue(r.birth_year)
        self.assertTrue(r.birth_day)
        self.assertTrue(r.gokan)
        self.assertTrue(r.day_seat)
        self.assertFalse(r.day_residence)

    def test_same_tenchusatsu(self):
        # 年・日とも甲子旬 (天中殺は戌亥で同じ) → 同中殺
        r = detect_tenchusatsu(_pillar("year", 0), _pillar("month", 20), _pillar("day", 5))
        self.assertTrue(r.same)

    def test_full_tenchusatsu(self):
        # 年=壬申(8)・月=甲申(20)・日=甲戌(10): 生年・生月・日座が揃う → 全中殺
        r = detect_tenchusatsu(_pillar("year", 8), _pillar("month", 20), _pillar("day", 10))
        self.assertTrue(r.birth_year)
        self.assertTrue(r.birth_month)
        self.assertTrue(r.day_seat)
        self.assertTrue(r.double)
        self.assertTrue(r.full)

    def test_day_residence(self):
        # 日=甲辰(40) → 日居成立
        r = detect_tenchusatsu(_pillar("year", 0), _pillar("month", 0), _pillar("day", 40))
        self.assertTrue(r.day_residence)
        self.assertFalse(r.day_seat)


class TestGoldenBodyChart(unittest.TestCase):
    """既知例 1990-03-24 の手計算検証。

    手計算: 立春 (1990-02-04) 後 → 年柱は (1990-4) mod 60 = 庚午。
    直前の節は驚蟄 (1990-03-06) → 月は卯月、年干 庚 の五虎遁で月干は己 → 己卯。
    日柱は既知の 戊子。節入りからの経過日数は 24 - 6 = 18 日。
    二十八元 (18日目): 午→己 (0-19)、卯→乙、子→癸。
    日干 戊 に対して: 頭=×庚 (食神→鳳閣星)、右手=×癸 (正財→司禄星)、
    胸=×乙 (正官→牽牛星)、左手=×己 (劫財→石門星)、腹=×己 (石門星)、
    左肩=×午 (帝旺→天将星12)、右足=×卯 (沐浴→天恍星7)、左足=×子 (胎→天報星3)。
    天中殺: 日柱 戊子 は甲申旬 → 午未。年支 午 が含まれるため生年天中殺が成立。
    異常干支: 日柱 戊子 は暗合異常干支。
    """

    def setUp(self):
        self.chart = build_sanmei_chart(date(1990, 3, 24))

    def test_pillars(self):
        self.assertEqual(self.chart.year_pillar.name, "庚午")
        self.assertEqual(self.chart.month_pillar.name, "己卯")
        self.assertEqual(self.chart.day_pillar.name, "戊子")
        self.assertEqual(self.chart.jie_date, date(1990, 3, 6))
        self.assertEqual(self.chart.days_since_jie, 18)

    def test_hidden_stems(self):
        self.assertEqual(self.chart.year_pillar.hidden_stem, "己")
        self.assertEqual(self.chart.month_pillar.hidden_stem, "乙")
        self.assertEqual(self.chart.day_pillar.hidden_stem, "癸")

    def test_body_chart_main_stars(self):
        body = self.chart.body_chart
        self.assertEqual(body.head.star, "鳳閣星")
        self.assertEqual(body.right_hand.star, "司禄星")
        self.assertEqual(body.chest.star, "牽牛星")
        self.assertEqual(body.left_hand.star, "石門星")
        self.assertEqual(body.belly.star, "石門星")
        self.assertIsNone(body.companion)  # 伴星は初期値で無効

    def test_body_chart_follower_stars(self):
        body = self.chart.body_chart
        self.assertEqual(
            (body.left_shoulder.star, body.left_shoulder.energy_points), ("天将星", 12)
        )
        self.assertEqual(
            (body.right_foot.star, body.right_foot.energy_points), ("天恍星", 7)
        )
        self.assertEqual(
            (body.left_foot.star, body.left_foot.energy_points), ("天報星", 3)
        )

    def test_tenchusatsu(self):
        t = self.chart.tenchusatsu
        self.assertEqual(t.day_pair, ("午", "未"))
        self.assertTrue(t.birth_year)
        self.assertFalse(t.birth_month)
        self.assertFalse(any(t.as_dict()["extended"].values()))

    def test_abnormal(self):
        self.assertIsNone(self.chart.year_pillar.abnormal)
        self.assertIsNone(self.chart.month_pillar.abnormal)
        self.assertEqual(self.chart.day_pillar.abnormal, "暗合異常干支")

    def test_companion_star_enabled(self):
        # 年干 庚 の干合相手は 乙。日干 戊 × 乙 は正官 → 牽牛星 (右肩)
        cfg = MeijutsuConfig(sanmei_companion_star=True)
        chart = build_sanmei_chart(date(1990, 3, 24), config=cfg)
        companion = chart.body_chart.companion
        self.assertIsNotNone(companion)
        self.assertEqual(companion.position, "right_shoulder")
        self.assertEqual(companion.target_stem, "乙")
        self.assertEqual(companion.star, "牽牛星")
        # 伴星の有効化で基本 8 星は変わらない
        self.assertEqual(chart.body_chart.head.star, "鳳閣星")


class TestBoundaryPolicies(unittest.TestCase):
    def test_whole_civil_date_lichun_day(self):
        # 日付方式: 立春当日 (2024-02-04) は新しい年・寅月に入る
        chart = build_sanmei_chart(date(2024, 2, 4))
        self.assertEqual(chart.year_pillar.name, "甲辰")
        self.assertEqual(chart.month_pillar.branch, "寅")
        self.assertEqual(chart.days_since_jie, 0)
        # 前日は前年・丑月
        chart = build_sanmei_chart(date(2024, 2, 3))
        self.assertEqual(chart.year_pillar.name, "癸卯")
        self.assertEqual(chart.month_pillar.branch, "丑")

    def test_whole_civil_date_ignores_birth_time(self):
        # 日付方式では出生時刻で結果が変わらない (算命学は時刻を使わない)
        early = build_sanmei_chart(date(2024, 2, 4), time(0, 30))
        late = build_sanmei_chart(date(2024, 2, 4), time(23, 30))
        for c in (early, late):
            self.assertEqual(c.year_pillar.name, "甲辰")
            self.assertEqual(c.month_pillar.branch, "寅")

    def test_astronomical_instant_uses_birth_time(self):
        # 2024年の立春は 2月4日 17時台 (両バックエンドとも 17:10〜17:27)。
        # 瞬間方式では節入り前後で年柱・月柱が変わる
        cfg = MeijutsuConfig(sanmei_boundary_policy="astronomical_instant")
        before = build_sanmei_chart(date(2024, 2, 4), time(10, 0), cfg)
        self.assertEqual(before.year_pillar.name, "癸卯")
        self.assertEqual(before.month_pillar.branch, "丑")
        after = build_sanmei_chart(date(2024, 2, 4), time(20, 0), cfg)
        self.assertEqual(after.year_pillar.name, "甲辰")
        self.assertEqual(after.month_pillar.branch, "寅")

    def test_astronomical_instant_boundary_day_without_time_raises(self):
        # 境界日に時刻が無いと一意に決まらない → 代表時刻で代用せず明示エラー
        cfg = MeijutsuConfig(sanmei_boundary_policy="astronomical_instant")
        with self.assertRaises(ValueError):
            build_sanmei_chart(date(2024, 2, 4), config=cfg)

    def test_astronomical_instant_non_boundary_day_without_time(self):
        # 境界日でなければ時刻が無くても一意に決まる
        cfg = MeijutsuConfig(sanmei_boundary_policy="astronomical_instant")
        chart = build_sanmei_chart(date(2024, 2, 10), config=cfg)
        self.assertEqual(chart.year_pillar.name, "甲辰")
        self.assertEqual(chart.month_pillar.branch, "寅")

    def test_config_defaults_and_validation(self):
        cfg = MeijutsuConfig()
        self.assertEqual(cfg.sanmei_boundary_policy, "whole_civil_date")
        self.assertEqual(cfg.sanmei_hidden_stem_profile, "takao")
        self.assertFalse(cfg.sanmei_companion_star)
        with self.assertRaises(ValueError):
            MeijutsuConfig(sanmei_boundary_policy="no-such-policy")


if __name__ == "__main__":
    unittest.main()
