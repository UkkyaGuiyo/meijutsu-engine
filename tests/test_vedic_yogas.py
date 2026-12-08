"""インド占星術 (Phase 18) ヨーガ条件判定・チャラカラカのテスト。

検証方針:
- ヨーガは条件式としての成立・不成立を検証する (E.L.I.S. 調査 #05
  §6-11)。強度評価は仕様外のため対象にしない。
- ラージャ・ヨーガ / ダナ・ヨーガは支配星ペアの関係 (合・相互
  アスペクト・星座交換) の記録を検証する。
- チャラカラカは純粋関数で順位付け・ラーフの逆算 (30 度 − 度数)・
  タイの記録 (勝手に順位を付けない) を検証する。
"""
import unittest
from datetime import datetime, timezone

from meijutsu_engine.vedic import (
    EphemerisUnavailableError,
    GrahaPosition,
    LagnaPosition,
    SiderealEphemerisAdapter,
    VedicChart,
    build_vedic_chart,
    chara_karakas,
    chara_karakas_from_degrees,
    check_chandra_mangala,
    check_dhana_yoga,
    check_gaja_kesari,
    check_pancha_mahapurush,
    check_raja_yoga,
    detect_yogas,
    house_lord,
    house_of_sign,
    nakshatra_of,
)
from meijutsu_engine.vedic.constants import GRAHAS, SIGNS

try:
    SiderealEphemerisAdapter()
    SWE_AVAILABLE = True
except EphemerisUnavailableError:
    SWE_AVAILABLE = False

requires_swe = unittest.skipUnless(SWE_AVAILABLE, "pyswisseph not installed")

TOKYO = (35.6762, 139.6503)


def make_chart(signs: dict, lagna_sign: int = 0, with_lagna: bool = True) -> VedicChart:
    grahas = {}
    for body in GRAHAS:
        sign = signs.get(body, 0)
        lon = sign * 30.0 + 10.0
        grahas[body] = GrahaPosition(
            body=body, longitude=lon, latitude=0.0, distance=1.0,
            speed_longitude=1.0, retrograde=False,
            sign=SIGNS[sign], sign_index=sign, degree_in_sign=10.0,
            house=(sign - lagna_sign) % 12 + 1,
            nakshatra=nakshatra_of(lon), ephemeris="test",
        )
    lagna = None
    if with_lagna:
        lagna = LagnaPosition(
            longitude=lagna_sign * 30.0 + 10.0, sign=SIGNS[lagna_sign],
            sign_index=lagna_sign, degree_in_sign=10.0,
            nakshatra=nakshatra_of(lagna_sign * 30.0 + 10.0),
        )
    return VedicChart(
        local_datetime=datetime(2000, 1, 1, 12, 0),
        tz_name="UTC",
        utc_datetime=datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc),
        julian_day=2451545.0,
        latitude=0.0, longitude=0.0,
        grahas=grahas, lagna=lagna, midheaven=0.0, ayanamsha=24.0,
        ayanamsha_mode="lahiri", node_type="mean",
        reference="lagna" if with_lagna else "chandra_lagna",
        vargottama={},
    )


class TestHouseHelpers(unittest.TestCase):
    def test_house_of_sign(self):
        self.assertEqual(house_of_sign(0, 0), 1)
        self.assertEqual(house_of_sign(0, 3), 4)
        self.assertEqual(house_of_sign(5, 4), 12)

    def test_house_lord(self):
        chart = make_chart({}, lagna_sign=0)  # ラグナ牡羊座
        self.assertEqual(house_lord(chart, 1), "mars")
        self.assertEqual(house_lord(chart, 5), "sun")
        self.assertEqual(house_lord(chart, 10), "saturn")


class TestGajaKesari(unittest.TestCase):
    def test_forms_when_jupiter_in_kendra_from_moon(self):
        for jupiter_sign in (0, 3, 6, 9):  # 月 (牡羊座) から 1・4・7・10 番目
            with self.subTest(jupiter_sign=jupiter_sign):
                chart = make_chart({"moon": 0, "jupiter": jupiter_sign})
                match = check_gaja_kesari(chart)
                self.assertIsNotNone(match)
                self.assertEqual(match.yoga, "gaja_kesari")
                self.assertEqual(match.planets, ("moon", "jupiter"))

    def test_does_not_form_outside_kendra(self):
        chart = make_chart({"moon": 0, "jupiter": 1})
        self.assertIsNone(check_gaja_kesari(chart))
        chart = make_chart({"moon": 0, "jupiter": 4})
        self.assertIsNone(check_gaja_kesari(chart))


class TestPanchaMahapurush(unittest.TestCase):
    def test_ruchaka_own_sign_in_kendra(self):
        # ラグナ牡羊座、火星が牡羊座 (自宮・1 室ケンドラ) → ルチャカ
        chart = make_chart({"mars": 0}, lagna_sign=0)
        matches = {m.variant: m for m in check_pancha_mahapurush(chart)}
        self.assertIn("ruchaka", matches)

    def test_ruchaka_exalted_in_kendra(self):
        # 火星が山羊座 (高揚) でラグナ牡羊座から 10 室 (ケンドラ) → ルチャカ
        chart = make_chart({"mars": 9}, lagna_sign=0)
        variants = [m.variant for m in check_pancha_mahapurush(chart)]
        self.assertIn("ruchaka", variants)

    def test_hamsa_exalted_in_kendra(self):
        # 木星が蟹座 (高揚) でラグナ牡羊座から 4 室 (ケンドラ) → ハンサ
        chart = make_chart({"jupiter": 3}, lagna_sign=0)
        variants = [m.variant for m in check_pancha_mahapurush(chart)]
        self.assertIn("hamsa", variants)

    def test_own_sign_outside_kendra_does_not_form(self):
        # 金星が牡牛座 (自宮) だがラグナ牡羊座から 2 室 (ケンドラ外) → 不成立
        chart = make_chart({"venus": 1}, lagna_sign=0)
        variants = [m.variant for m in check_pancha_mahapurush(chart)]
        self.assertNotIn("malavya", variants)

    def test_neutral_sign_in_kendra_does_not_form(self):
        # 土星が牡羊座 (自宮でも高揚でもない) でケンドラにいても不成立
        chart = make_chart({"saturn": 0}, lagna_sign=0)
        variants = [m.variant for m in check_pancha_mahapurush(chart)]
        self.assertNotIn("shasha", variants)


class TestChandraMangala(unittest.TestCase):
    def test_same_sign_forms(self):
        chart = make_chart({"moon": 5, "mars": 5})
        match = check_chandra_mangala(chart)
        self.assertIsNotNone(match)
        self.assertEqual(match.relations, ("conjunction",))

    def test_different_sign_does_not_form(self):
        chart = make_chart({"moon": 5, "mars": 6})
        self.assertIsNone(check_chandra_mangala(chart))


class TestRajaAndDhanaYoga(unittest.TestCase):
    def test_raja_yoga_by_conjunction(self):
        # ラグナ牡羊座: ケンドラ支配星に月 (4 室)、トリコーナ支配星に太陽 (5 室)。
        # 太陽と月を同じサインに置く → 合でラージャ・ヨーガのペアが記録される
        chart = make_chart({"sun": 7, "moon": 7}, lagna_sign=0)
        matches = check_raja_yoga(chart)
        pairs = {frozenset(m.planets) for m in matches}
        self.assertIn(frozenset({"sun", "moon"}), pairs)
        for match in matches:
            self.assertIn("conjunction", match.relations)

    @requires_swe
    def test_raja_yoga_by_exchange_real_chart(self):
        # 1990-03-24 の既知例: ラグナ双子座で水星 (魚座) と木星 (双子座) が
        # 星座交換し、両者はケンドラ支配星であり水星はトリコーナ (1 室) 支配星
        chart = build_vedic_chart(
            datetime(1990, 3, 24, 10, 30), "Asia/Tokyo", *TOKYO
        )
        matches = check_raja_yoga(chart)
        by_pair = {frozenset(m.planets): m for m in matches}
        key = frozenset({"jupiter", "mercury"})
        self.assertIn(key, by_pair)
        self.assertIn("exchange", by_pair[key].relations)

    def test_dhana_yoga_by_conjunction(self):
        # ラグナ牡羊座: 2 室支配星=金星、5 室支配星=太陽。両者を合にする
        chart = make_chart({"venus": 8, "sun": 8}, lagna_sign=0)
        matches = check_dhana_yoga(chart)
        pairs = {frozenset(m.planets) for m in matches}
        self.assertIn(frozenset({"venus", "sun"}), pairs)

    def test_no_relation_no_match(self):
        # 支配星同士に関係が無ければ記録されない
        chart = make_chart(
            {"sun": 0, "moon": 2, "mars": 1, "venus": 4, "saturn": 5,
             "jupiter": 8, "mercury": 3},
            lagna_sign=0,
        )
        matches = check_raja_yoga(chart)
        pairs = {frozenset(m.planets) for m in matches}
        self.assertNotIn(frozenset({"sun", "moon"}), pairs)

    def test_detect_yogas_requires_lagna(self):
        chart = make_chart({"moon": 0, "jupiter": 3}, with_lagna=False)
        with self.assertRaises(ValueError):
            detect_yogas(chart)


class TestCharaKaraka(unittest.TestCase):
    DEGREES = {
        "sun": 10.0, "moon": 20.0, "mars": 15.0, "mercury": 5.0,
        "jupiter": 25.0, "venus": 28.0, "saturn": 2.0,
    }

    def test_seven_karaka_order(self):
        result = chara_karakas_from_degrees(self.DEGREES, scheme=7)
        self.assertEqual(
            result.assignments,
            {
                "atmakaraka": "venus",      # 28 度
                "amatyakaraka": "jupiter",  # 25 度
                "bhratrikaraka": "moon",    # 20 度
                "matrikaraka": "mars",      # 15 度
                "putrakaraka": "sun",       # 10 度
                "gnatakaraka": "mercury",   # 5 度
                "darakaraka": "saturn",     # 2 度
            },
        )
        self.assertEqual(result.ties, ())

    def test_eight_karaka_rahu_reversed_degree(self):
        degrees = dict(self.DEGREES, rahu=1.0)
        result = chara_karakas_from_degrees(degrees, scheme=8)
        # ラーフは 30 − 1 = 29 度で評価され最大 → アートマカラカ
        self.assertEqual(result.assignments["atmakaraka"], "rahu")
        self.assertEqual(result.assignments["amatyakaraka"], "venus")
        self.assertIn("pitrikaraka", result.assignments)
        self.assertEqual(len(result.assignments), 8)

    def test_rahu_low_effective_degree(self):
        degrees = dict(self.DEGREES, rahu=29.0)
        result = chara_karakas_from_degrees(degrees, scheme=8)
        # ラーフは 30 − 29 = 1 度で最小 → ダラカラカ
        self.assertEqual(result.assignments["darakaraka"], "rahu")

    def test_tie_is_recorded_not_broken(self):
        degrees = dict(self.DEGREES, mercury=15.0)  # 火星と完全同値
        result = chara_karakas_from_degrees(degrees, scheme=7)
        self.assertEqual(result.ties, (("mars", "mercury"),))
        # タイのグループは 2 順位分 (matrikaraka・putrakaraka) を占有し、
        # どちらにも割り当てない
        self.assertNotIn("matrikaraka", result.assignments)
        self.assertNotIn("putrakaraka", result.assignments)
        # 後続の順位はタイの人数分繰り下がる
        self.assertEqual(result.assignments["gnatakaraka"], "sun")
        self.assertEqual(result.assignments["darakaraka"], "saturn")

    def test_scheme8_requires_rahu(self):
        with self.assertRaises(ValueError):
            chara_karakas_from_degrees(self.DEGREES, scheme=8)

    def test_invalid_scheme_rejected(self):
        with self.assertRaises(ValueError):
            chara_karakas_from_degrees(self.DEGREES, scheme=9)

    def test_missing_planet_rejected(self):
        degrees = dict(self.DEGREES)
        del degrees["venus"]
        with self.assertRaises(ValueError):
            chara_karakas_from_degrees(degrees, scheme=7)


@requires_swe
class TestCharaKarakaRealChart(unittest.TestCase):
    def test_known_chart(self):
        chart = build_vedic_chart(
            datetime(1990, 3, 24, 10, 30), "Asia/Tokyo", *TOKYO
        )
        result7 = chara_karakas(chart, scheme=7)
        self.assertEqual(result7.assignments["atmakaraka"], "venus")
        self.assertEqual(result7.assignments["darakaraka"], "saturn")
        result8 = chara_karakas(chart, scheme=8)
        self.assertEqual(result8.assignments["matrikaraka"], "rahu")
        self.assertIn("pitrikaraka", result8.assignments)


if __name__ == "__main__":
    unittest.main()
