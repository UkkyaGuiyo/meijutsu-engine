"""インド占星術 (Phase 17) のテスト。

ゴールデン値の出典:
- 1990-03-24 10:30 JST・東京のサイデリアル太陽: 西洋占星術で検証済みの
  トロピカル太陽 (牡羊座 3.15 度) から Lahiri アヤナムシャ
  (約 23.72 度) を引いた魚座約 9.43 度になることは独立に確認できる。
- アヤナムシャ値は Swiss Ephemeris の get_ayanamsa_ex_ut と直接照合する
  (サイデリアル位置に実際に適用される値と整合する取得方法)。
- 分割図・ナクシャトラの境界は、E.L.I.S. 調査 #05 の規則表からの
  手計算で検証する。
pyswisseph が無い環境では、天体計算を要するテストは skip する
(モジュール自体が明示エラーを返す仕様のため)。
"""
import unittest
from datetime import date, datetime, timezone

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.vedic import (
    EphemerisUnavailableError,
    SiderealEphemerisAdapter,
    UnsupportedVargaError,
    build_chandra_lagna_chart,
    build_varga_chart,
    build_vedic_chart,
    build_vedic_day_range,
    is_vargottama,
    nakshatra_of,
    normalize_division,
    varga_sign,
)

try:
    SiderealEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

TOKYO = (35.6762, 139.6503)
BIRTH = datetime(1990, 3, 24, 10, 30)


def dms(deg: int, minutes: int = 0, seconds: float = 0.0) -> float:
    return deg + minutes / 60.0 + seconds / 3600.0


class TestNakshatra(unittest.TestCase):
    def test_start_of_zodiac(self):
        p = nakshatra_of(0.0)
        self.assertEqual((p.index, p.name, p.lord, p.pada), (0, "ashwini", "ketu", 1))

    def test_boundary_is_left_closed(self):
        # 13°20′ ちょうどは Bharani (左閉右開)
        p = nakshatra_of(dms(13, 20))
        self.assertEqual((p.name, p.lord, p.pada), ("bharani", "venus", 1))
        # 13°19′59″ は Ashwini の第 4 パダ
        p = nakshatra_of(dms(13, 19, 59))
        self.assertEqual((p.name, p.pada), ("ashwini", 4))

    def test_pada_boundary(self):
        self.assertEqual(nakshatra_of(dms(3, 19, 59)).pada, 1)
        self.assertEqual(nakshatra_of(dms(3, 20)).pada, 2)
        self.assertEqual(nakshatra_of(dms(6, 40)).pada, 3)
        self.assertEqual(nakshatra_of(dms(10, 0)).pada, 4)

    def test_lord_cycle(self):
        # 支配惑星は Ketu→Venus→Sun→Moon→Mars→Rahu→Jupiter→Saturn→Mercury
        # の 9 周期が 3 回繰り返す (ヴィムショッタリの順序)
        cycle = ["ketu", "venus", "sun", "moon", "mars", "rahu", "jupiter", "saturn", "mercury"]
        for i in range(27):
            p = nakshatra_of(i * (40.0 / 3.0) + 0.01)
            self.assertEqual(p.index, i)
            self.assertEqual(p.lord, cycle[i % 9], f"nakshatra {i}")

    def test_spot_values(self):
        # 開始黄経が整数度になるナクシャトラの確認
        self.assertEqual(nakshatra_of(40.0).name, "rohini")
        self.assertEqual(nakshatra_of(120.0).name, "magha")
        self.assertEqual(nakshatra_of(160.0).name, "hasta")
        self.assertEqual(nakshatra_of(240.0).name, "mula")
        self.assertEqual(nakshatra_of(280.0).name, "shravana")
        self.assertEqual(nakshatra_of(dms(346, 40)).name, "revati")
        self.assertEqual(nakshatra_of(dms(346, 39, 59)).name, "uttara_bhadrapada")

    def test_degrees_within(self):
        p = nakshatra_of(dms(15, 0))  # Bharani の 1°40′ 地点
        self.assertAlmostEqual(p.degree_in_nakshatra, 1.0 + 40.0 / 60.0, places=6)
        self.assertEqual(p.pada, 1)
        self.assertAlmostEqual(p.degree_in_pada, 1.0 + 40.0 / 60.0, places=6)


class TestVargaSign(unittest.TestCase):
    def test_d9_boundary(self):
        # 牡羊座 (可動) の D9: 3°20′ ちょうどで次の区画 (牡牛座) へ
        self.assertEqual(varga_sign(dms(3, 19, 59), 9), 0)   # 牡羊
        self.assertEqual(varga_sign(dms(3, 20), 9), 1)       # 牡牛
        self.assertEqual(varga_sign(0.0, "D9"), 0)

    def test_d9_start_by_modality(self):
        # 可動サインは自サインから、固定は 9 番目から、柔軟は 5 番目から
        self.assertEqual(varga_sign(0.0, 9), 0)     # 牡羊 (可動) -> 牡羊
        self.assertEqual(varga_sign(30.0, 9), 9)    # 牡牛 (固定) -> 9 番目 = 山羊
        self.assertEqual(varga_sign(60.0, 9), 6)    # 双子 (柔軟) -> 5 番目 = 天秤
        self.assertEqual(varga_sign(90.0, 9), 3)    # 蟹 (可動) -> 蟹
        self.assertEqual(varga_sign(120.0, 9), 0)   # 獅子 (固定) -> 9 番目 = 牡羊
        self.assertEqual(varga_sign(150.0, 9), 9)   # 乙女 (柔軟) -> 5 番目 = 山羊

    def test_d10_odd_even(self):
        self.assertEqual(varga_sign(0.0, 10), 0)    # 牡羊 (奇数) -> 自サイン
        self.assertEqual(varga_sign(30.0, 10), 9)   # 牡牛 (偶数) -> 9 番目 = 山羊
        self.assertEqual(varga_sign(33.0, 10), 10)  # 牡牛 3 度 (第 2 区画) -> 水瓶
        self.assertEqual(varga_sign(3.0, 10), 1)    # 牡羊 3 度 -> 牡牛

    def test_d3_d4(self):
        self.assertEqual(varga_sign(0.0, 3), 0)
        self.assertEqual(varga_sign(10.0, 3), 4)    # 5 番目 = 獅子
        self.assertEqual(varga_sign(20.0, 3), 8)    # 9 番目 = 射手
        self.assertEqual(varga_sign(0.0, 4), 0)
        self.assertEqual(varga_sign(7.5, 4), 3)     # 4 番目 = 蟹
        self.assertEqual(varga_sign(15.0, 4), 6)    # 7 番目 = 天秤
        self.assertEqual(varga_sign(22.5, 4), 9)    # 10 番目 = 山羊

    def test_d7_d12(self):
        self.assertEqual(varga_sign(0.0, 7), 0)     # 奇数サインは自サインから
        self.assertEqual(varga_sign(30.0, 7), 7)    # 偶数は 7 番目 (牡牛 -> 蠍) から
        self.assertEqual(varga_sign(0.0, 12), 0)
        self.assertEqual(varga_sign(2.5, 12), 1)    # 2 度 30 分で次の区画
        self.assertEqual(varga_sign(dms(2, 29, 59), 12), 0)

    def test_d2_hora(self):
        self.assertEqual(varga_sign(0.0, 2), 4)     # 奇数・前半 = 獅子 (太陽 Hora)
        self.assertEqual(varga_sign(15.0, 2), 3)    # 奇数・後半 = 蟹 (月 Hora)
        self.assertEqual(varga_sign(30.0, 2), 3)    # 偶数・前半 = 蟹
        self.assertEqual(varga_sign(45.0, 2), 4)    # 偶数・後半 = 獅子

    def test_d16_d24_d27_starts(self):
        # D16: 可動 = 牡羊から / 固定 = 獅子から / 柔軟 = 射手から
        self.assertEqual(varga_sign(0.0, 16), 0)
        self.assertEqual(varga_sign(30.0, 16), 4)
        self.assertEqual(varga_sign(60.0, 16), 8)
        # D24: 奇数 = 獅子から / 偶数 = 蟹から
        self.assertEqual(varga_sign(0.0, 24), 4)
        self.assertEqual(varga_sign(30.0, 24), 3)
        # D27: 火 = 牡羊 / 地 = 蟹 / 風 = 天秤 / 水 = 山羊から
        self.assertEqual(varga_sign(0.0, 27), 0)
        self.assertEqual(varga_sign(30.0, 27), 3)
        self.assertEqual(varga_sign(60.0, 27), 6)
        self.assertEqual(varga_sign(90.0, 27), 9)

    def test_d30_uneven_odd_sign(self):
        # 牡羊 (奇数): 0-5 火星=牡羊 / 5-10 土星=水瓶 / 10-18 木星=射手 /
        # 18-25 水星=双子 / 25-30 金星=牡牛
        self.assertEqual(varga_sign(2.0, 30), 0)
        self.assertEqual(varga_sign(5.0, 30), 10)
        self.assertEqual(varga_sign(15.0, 30), 8)
        self.assertEqual(varga_sign(20.0, 30), 2)
        self.assertEqual(varga_sign(27.0, 30), 1)
        self.assertEqual(varga_sign(dms(4, 59, 59), 30), 0)
        self.assertEqual(varga_sign(dms(17, 59, 59), 30), 8)
        self.assertEqual(varga_sign(18.0, 30), 2)

    def test_d30_uneven_even_sign(self):
        # 牡牛 (偶数): 0-5 金星=天秤 / 5-12 水星=乙女 / 12-20 木星=魚 /
        # 20-25 土星=山羊 / 25-30 火星=蠍
        self.assertEqual(varga_sign(32.0, 30), 6)
        self.assertEqual(varga_sign(38.0, 30), 5)
        self.assertEqual(varga_sign(45.0, 30), 11)
        self.assertEqual(varga_sign(52.0, 30), 9)
        self.assertEqual(varga_sign(57.0, 30), 7)
        self.assertEqual(varga_sign(35.0, 30), 5)   # 5 度ちょうどは次の区画

    def test_unsupported_divisions_rejected(self):
        for n in (20, 40, 45, 60):
            with self.assertRaises(UnsupportedVargaError, msg=f"D{n}"):
                varga_sign(0.0, n)
        with self.assertRaises(ValueError):
            varga_sign(0.0, 5)  # 存在しない分割数

    def test_normalize_division(self):
        self.assertEqual(normalize_division(9), 9)
        self.assertEqual(normalize_division("D9"), 9)
        self.assertEqual(normalize_division("d30"), 30)
        with self.assertRaises(ValueError):
            normalize_division("X9")

    def test_pada_matches_d9(self):
        # パダ (3°20′ 区画) の通し番号と D9 サインの対応:
        # 黄経全体を通した区画番号 g について、D9 サインは g mod 12 に一致し、
        # ナクシャトラのパダ通し番号 (index*4 + pada-1) も g に一致する
        lon = 0.0
        while lon < 360.0:
            total = int(round(lon * 3600.0)) % 1296000
            g = total // 12000
            self.assertEqual(varga_sign(lon, 9), g % 12, f"lon={lon}")
            p = nakshatra_of(lon)
            self.assertEqual(p.index * 4 + (p.pada - 1), g, f"lon={lon}")
            lon += 0.37
        # 区画境界ちょうどでも一致する
        for k in range(0, 108, 7):
            lon = k * (10.0 / 3.0)
            total = int(round(lon * 3600.0)) % 1296000
            g = total // 12000
            self.assertEqual(varga_sign(lon, 9), g % 12, f"boundary lon={lon}")

    def test_vargottama(self):
        self.assertTrue(is_vargottama(0.0))          # 牡羊 0 度 -> D9 も牡羊
        self.assertFalse(is_vargottama(10.0))        # 牡羊 10 度 -> D9 は蟹
        # 山羊 0 度台 (可動サインの第 1 区画は自サイン)
        self.assertTrue(is_vargottama(270.2))


class TestConfig(unittest.TestCase):
    def test_defaults(self):
        config = MeijutsuConfig()
        self.assertEqual(config.vedic_ayanamsha, "lahiri")
        self.assertEqual(config.vedic_node_type, "mean")

    def test_invalid_values_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(vedic_ayanamsha="true_citra")
        with self.assertRaises(ValueError):
            MeijutsuConfig(vedic_node_type="osculating")


@requires_swe
class TestAdapter(unittest.TestCase):
    def test_ayanamsha_matches_swiss_ephemeris(self):
        import swisseph as swe

        adapter = SiderealEphemerisAdapter()
        jd = adapter.julian_day_ut(datetime(1990, 3, 24, 1, 30, tzinfo=timezone.utc))
        # ライブラリの返す値 (サイデリアル位置と整合する ex 版) と一致する
        swe.set_sid_mode(swe.SIDM_LAHIRI)
        _rf, expected = swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH)
        self.assertAlmostEqual(adapter.ayanamsha(jd), expected, places=9)

    def test_ayanamsha_value_1990(self):
        # 1990 年の Lahiri は約 23.72 度 (公知のおおよその値)
        adapter = SiderealEphemerisAdapter()
        jd = adapter.julian_day_ut(datetime(1990, 3, 24, 1, 30, tzinfo=timezone.utc))
        self.assertAlmostEqual(adapter.ayanamsha(jd), 23.724, places=2)

    def test_sidereal_position_consistent_with_ayanamsha(self):
        # サイデリアル黄経 = トロピカル黄経 - アヤナムシャ (ex 版) が
        # ライブラリのサイデリアル計算と一致すること (差し引きは
        # エンジン側では行わず、整合性の検証としてのみ使う)
        import swisseph as swe

        adapter = SiderealEphemerisAdapter()
        jd = adapter.julian_day_ut(datetime(1990, 3, 24, 1, 30, tzinfo=timezone.utc))
        sidereal = adapter.body_position(jd, "sun")
        tropical, _rf = swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH | swe.FLG_SPEED)
        expected = (tropical[0] - adapter.ayanamsha(jd)) % 360.0
        self.assertAlmostEqual(sidereal.longitude, expected, places=7)


@requires_swe
class TestVedicChart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = build_vedic_chart(BIRTH, "Asia/Tokyo", *TOKYO)

    def test_sidereal_sun_in_pisces(self):
        # トロピカル牡羊座 3.15 度 - アヤナムシャ 23.72 度 = 魚座 9.43 度
        sun = self.chart.grahas["sun"]
        self.assertEqual(sun.sign, "pisces")
        self.assertAlmostEqual(sun.degree_in_sign, 9.43, places=1)
        self.assertAlmostEqual(self.chart.ayanamsha, 23.72, places=1)

    def test_lagna(self):
        # トロピカル ASC は蟹座 1.43 度 (western で検証済み)。
        # サイデリアルでは双子座 7.70 度になる
        lagna = self.chart.lagna
        self.assertIsNotNone(lagna)
        self.assertEqual(lagna.sign, "gemini")
        self.assertAlmostEqual(lagna.degree_in_sign, 7.70, places=1)
        self.assertEqual(lagna.nakshatra.name, "ardra")

    def test_whole_sign_houses(self):
        # ラグナ = 双子。第 1 ハウスは双子全体
        self.assertEqual(self.chart.grahas["jupiter"].house, 1)   # 双子
        self.assertEqual(self.chart.grahas["sun"].house, 10)      # 魚
        self.assertEqual(self.chart.grahas["moon"].house, 9)      # 水瓶
        self.assertEqual(self.chart.grahas["ketu"].house, 2)      # 蟹

    def test_rahu_ketu_opposite(self):
        rahu = self.chart.grahas["rahu"]
        ketu = self.chart.grahas["ketu"]
        self.assertAlmostEqual((ketu.longitude - rahu.longitude) % 360.0, 180.0, places=7)
        self.assertEqual(rahu.sign, "capricorn")
        self.assertEqual(ketu.sign, "cancer")

    def test_moon_nakshatra(self):
        moon = self.chart.grahas["moon"]
        self.assertEqual(moon.nakshatra.name, "dhanishta")
        self.assertEqual(moon.nakshatra.lord, "mars")
        self.assertEqual(moon.nakshatra.pada, 3)

    def test_all_grahas_have_nakshatra(self):
        self.assertEqual(tuple(self.chart.grahas), (
            "sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu",
        ))
        for graha in self.chart.grahas.values():
            self.assertTrue(0 <= graha.nakshatra.index <= 26)
            self.assertTrue(1 <= graha.nakshatra.pada <= 4)

    def test_vargottama_flags(self):
        # 土星は山羊 0.21 度: D9 でも山羊 (可動サインの第 1 区画) -> 成立
        self.assertTrue(self.chart.vargottama["saturn"])
        # 太陽は魚 9.43 度: D9 では乙女 -> 不成立
        self.assertFalse(self.chart.vargottama["sun"])
        self.assertIn("lagna", self.chart.vargottama)

    def test_node_type_switch(self):
        chart_true = build_vedic_chart(
            BIRTH, "Asia/Tokyo", *TOKYO, MeijutsuConfig(vedic_node_type="true")
        )
        self.assertNotAlmostEqual(
            chart_true.grahas["rahu"].longitude,
            self.chart.grahas["rahu"].longitude,
            places=3,
        )
        self.assertEqual(chart_true.node_type, "true")

    def test_ayanamsha_switch(self):
        chart_raman = build_vedic_chart(
            BIRTH, "Asia/Tokyo", *TOKYO, MeijutsuConfig(vedic_ayanamsha="raman")
        )
        self.assertAlmostEqual(chart_raman.ayanamsha, 22.28, places=1)
        self.assertGreater(
            chart_raman.grahas["sun"].longitude, self.chart.grahas["sun"].longitude
        )

    def test_as_dict(self):
        d = self.chart.as_dict()
        self.assertEqual(d["chart_kind"], "natal")
        self.assertEqual(d["lagna"]["sign"], "gemini")
        self.assertEqual(d["grahas"]["sun"]["nakshatra"]["name"], "uttara_bhadrapada")
        self.assertEqual(d["metadata"]["zodiac"], "sidereal")


@requires_swe
class TestVargaChart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = build_vedic_chart(BIRTH, "Asia/Tokyo", *TOKYO)

    def test_d9_chart(self):
        v9 = build_varga_chart(self.chart, 9)
        # 双子 (柔軟) のラグナ 7.70 度: 開始は 5 番目 = 天秤、第 3 区画 -> 射手
        self.assertEqual(v9.lagna_sign, "sagittarius")
        self.assertEqual(v9.placements["lagna"].house, 1)
        self.assertEqual(v9.placements["sun"].sign, "virgo")
        self.assertEqual(v9.placements["jupiter"].sign, "sagittarius")
        self.assertEqual(v9.placements["jupiter"].house, 1)
        # ハウスは分割図ラグナからの数え直し
        for body, p in v9.placements.items():
            self.assertEqual(p.house, (p.sign_index - v9.lagna_sign_index) % 12 + 1, body)
        self.assertEqual(v9.vargottama, self.chart.vargottama)

    def test_d10_chart(self):
        v10 = build_varga_chart(self.chart, "D10")
        self.assertEqual(v10.division, 10)
        self.assertEqual(v10.vargottama, {})  # D9 以外では持たない

    def test_unsupported_division(self):
        with self.assertRaises(UnsupportedVargaError):
            build_varga_chart(self.chart, 60)

    def test_chandra_chart_has_no_varga(self):
        chandra = build_chandra_lagna_chart(BIRTH, "Asia/Tokyo", *TOKYO)
        with self.assertRaises(ValueError):
            build_varga_chart(chandra, 9)


@requires_swe
class TestChandraLagna(unittest.TestCase):
    def test_chandra_lagna_chart(self):
        chart = build_chandra_lagna_chart(BIRTH, "Asia/Tokyo", *TOKYO)
        self.assertEqual(chart.chart_kind, "chandra_lagna_reference")
        self.assertEqual(chart.reference, "moon")
        # 出生ラグナは含まれない (代替ラグナであり復元ではない)
        self.assertIsNone(chart.lagna)
        self.assertNotIn("lagna", chart.vargottama)
        # 月が第 1 ハウス、太陽 (魚) は月 (水瓶) から 2 番目
        self.assertEqual(chart.grahas["moon"].house, 1)
        self.assertEqual(chart.grahas["sun"].house, 2)
        # 代替ラグナであることが notes に明示される
        self.assertTrue(any("復元ではない" in n for n in chart.notes))


@requires_swe
class TestDayRange(unittest.TestCase):
    def test_time_unknown(self):
        dr = build_vedic_day_range(date(1990, 3, 24), "Asia/Tokyo", *TOKYO)
        # ラグナ・ハウスは返らない
        self.assertIsNone(dr.lagna)
        self.assertIsNone(dr.houses)
        # この日は月が山羊 -> 水瓶へサインを跨ぐ
        moon = dr.grahas["moon"]
        self.assertEqual(moon.possible_signs, ("capricorn", "aquarius"))
        self.assertFalse(moon.sign_certain)
        # ナクシャトラも Dhanishta -> Shatabhisha へ跨ぐ
        self.assertEqual(dr.moon_possible_nakshatras, ("dhanishta", "shatabhisha"))
        self.assertFalse(dr.moon_nakshatra_certain)
        # 月のサインが確定しないためチャンドラ・ラグナも確定しない
        self.assertIsNone(dr.chandra_lagna_sign)

    def test_certain_day(self):
        # 1990-03-25 は月が水瓶を通して確定する日 (範囲が 1 サイン内。
        # 前日 03-24 の範囲 296.4〜310.3 度から月が約 13 度/日で進む)
        dr = build_vedic_day_range(date(1990, 3, 25), "Asia/Tokyo", *TOKYO)
        moon = dr.grahas["moon"]
        self.assertTrue(moon.sign_certain)
        self.assertEqual(dr.chandra_lagna_sign, moon.possible_signs[0])
        self.assertIsNone(dr.lagna)


if __name__ == "__main__":
    unittest.main()
