"""西洋占星術のディグニティ拡張 (Phase 15) のテスト。

表の出典は E.L.I.S. 調査 #04 §6-2 (トリプリシティ・ドロテウス方式)、
§6-3 (ターム・エジプト式)、§6-4 (フェイス・カイデアン順序)、
§6-6 (太陽との関係の閾値の一例)。
純粋関数のテストのため pyswisseph は不要。
"""
import unittest

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.western import (
    dignity_detail,
    face_ruler,
    solar_relation,
    term_bounds,
    term_ruler,
    triplicity_rulers,
)
from meijutsu_engine.western.constants import (
    FACES_CHALDEAN,
    SIGN_ELEMENTS,
    TERMS_EGYPTIAN,
)


class TestTriplicity(unittest.TestCase):
    def test_fire_day_night(self):
        # 火: 昼=太陽、夜=木星、参加=土星 (ドロテウス方式)
        day = triplicity_rulers("aries", "day")
        self.assertEqual(day.element, "fire")
        self.assertEqual(day.day_ruler, "sun")
        self.assertEqual(day.night_ruler, "jupiter")
        self.assertEqual(day.participating_ruler, "saturn")
        self.assertEqual(day.primary_ruler, "sun")
        night = triplicity_rulers("leo", "night")
        self.assertEqual(night.primary_ruler, "jupiter")
        self.assertEqual(night.participating_ruler, "saturn")

    def test_all_elements(self):
        # 地: 昼=金星、夜=月、参加=火星
        self.assertEqual(triplicity_rulers("taurus", "day").primary_ruler, "venus")
        self.assertEqual(triplicity_rulers("virgo", "night").primary_ruler, "moon")
        self.assertEqual(
            triplicity_rulers("capricorn", "day").participating_ruler, "mars"
        )
        # 風: 昼=土星、夜=水星、参加=木星
        self.assertEqual(triplicity_rulers("gemini", "day").primary_ruler, "saturn")
        self.assertEqual(triplicity_rulers("libra", "night").primary_ruler, "mercury")
        self.assertEqual(
            triplicity_rulers("aquarius", "night").participating_ruler, "jupiter"
        )
        # 水: 昼=金星、夜=火星、参加=月
        self.assertEqual(triplicity_rulers("cancer", "day").primary_ruler, "venus")
        self.assertEqual(triplicity_rulers("scorpio", "night").primary_ruler, "mars")
        self.assertEqual(
            triplicity_rulers("pisces", "day").participating_ruler, "moon"
        )

    def test_ptolemaic_is_rejected_as_unimplemented(self):
        # プトレマイオス方式はプロファイル枠のみで未実装 (明示的に拒否される)
        with self.assertRaises(ValueError):
            MeijutsuConfig(western_triplicity_system="ptolemaic")

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            triplicity_rulers("aries", "evening")
        with self.assertRaises(ValueError):
            triplicity_rulers("ophiuchus", "day")


class TestTerms(unittest.TestCase):
    def test_aries_boundary(self):
        # 牡羊座 5°59′ (=5.9833..°) は木星、6°00′ は金星 (区間は [開始, 終了))
        self.assertEqual(term_ruler("aries", 5.9833333), "jupiter")
        self.assertEqual(term_ruler("aries", 6.0), "venus")
        self.assertEqual(term_ruler("aries", 0.0), "jupiter")
        self.assertEqual(term_ruler("aries", 29.9999999), "saturn")

    def test_all_signs_table_shape(self):
        # 全 12 サイン × 5 区間が [0, 30) を隙間・重なりなく覆うこと
        for sign, bounds in TERMS_EGYPTIAN.items():
            self.assertEqual(len(bounds), 5, sign)
            self.assertEqual(bounds[0][1], 0.0, sign)
            self.assertEqual(bounds[-1][2], 30.0, sign)
            for (_, _, end), (_, next_start, _) in zip(bounds, bounds[1:]):
                self.assertEqual(end, next_start, sign)
            self.assertEqual(term_bounds(sign), bounds)

    def test_spot_checks(self):
        # 表の転記スポットチェック (E.L.I.S. 調査 #04 §6-3)
        self.assertEqual(term_ruler("taurus", 7.9999), "venus")
        self.assertEqual(term_ruler("taurus", 8.0), "mercury")
        self.assertEqual(term_ruler("sagittarius", 11.9999), "jupiter")
        self.assertEqual(term_ruler("sagittarius", 12.0), "venus")
        self.assertEqual(term_ruler("pisces", 18.9999), "mercury")
        self.assertEqual(term_ruler("pisces", 19.0), "mars")
        self.assertEqual(term_ruler("leo", 17.9999), "saturn")
        self.assertEqual(term_ruler("leo", 18.0), "mercury")

    def test_degree_range_validated(self):
        with self.assertRaises(ValueError):
            term_ruler("aries", 30.0)
        with self.assertRaises(ValueError):
            term_ruler("aries", -0.1)


class TestFaces(unittest.TestCase):
    def test_aries(self):
        # 牡羊座 0〜10 度は火星、10〜20 度は太陽、20〜30 度は金星
        self.assertEqual(face_ruler("aries", 0.0), "mars")
        self.assertEqual(face_ruler("aries", 9.9999), "mars")
        self.assertEqual(face_ruler("aries", 10.0), "sun")
        self.assertEqual(face_ruler("aries", 20.0), "venus")
        self.assertEqual(face_ruler("aries", 29.9999), "venus")

    def test_chaldean_order_continuity(self):
        # 全 36 フェイスがカイデアン順序 (土星→木星→火星→太陽→金星→
        # 水星→月) の繰り返しになっていること
        chaldean = ["saturn", "jupiter", "mars", "sun", "venus", "mercury", "moon"]
        sequence = []
        for sign in (
            "aries", "taurus", "gemini", "cancer", "leo", "virgo",
            "libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces",
        ):
            sequence.extend(FACES_CHALDEAN[sign])
        self.assertEqual(len(sequence), 36)
        start = chaldean.index(sequence[0])
        for i, body in enumerate(sequence):
            self.assertEqual(body, chaldean[(start + i) % 7])

    def test_degree_range_validated(self):
        with self.assertRaises(ValueError):
            face_ruler("aries", 30.0)


class TestSolarRelation(unittest.TestCase):
    SUN = 100.0

    def test_boundaries(self):
        # traditional_lilly: カジミ 17 分以内、コンバスト 8°30′ 以内、
        # アンダー・ザ・ビームス 17 度以内 (境界は「以内」= 以下)
        self.assertEqual(solar_relation("mercury", self.SUN + 17.0 / 60.0, self.SUN), "cazimi")
        self.assertEqual(solar_relation("mercury", self.SUN + 0.29, self.SUN), "combust")
        self.assertEqual(solar_relation("mercury", self.SUN + 8.5, self.SUN), "combust")
        self.assertEqual(
            solar_relation("mercury", self.SUN + 8.5001, self.SUN), "under_the_beams"
        )
        self.assertEqual(
            solar_relation("mercury", self.SUN + 17.0, self.SUN), "under_the_beams"
        )
        self.assertIsNone(solar_relation("mercury", self.SUN + 17.001, self.SUN))
        self.assertIsNone(solar_relation("mercury", self.SUN + 90.0, self.SUN))

    def test_wraparound(self):
        # 0 度境界を跨いでも最短角距離で判定する
        self.assertEqual(solar_relation("venus", 359.9, 0.1), "cazimi")

    def test_sun_itself_is_none(self):
        self.assertIsNone(solar_relation("sun", self.SUN, self.SUN))

    def test_non_classical_bodies_rejected(self):
        # 古典 7 天体以外への適用は明示エラー (推測で広げない)
        for body in ("uranus", "neptune", "pluto", "north_node"):
            with self.assertRaises(ValueError):
                solar_relation(body, self.SUN + 1.0, self.SUN)


class TestDignityDetail(unittest.TestCase):
    def test_mars_in_aries(self):
        # 火星が牡羊座 5 度 (昼): ターム=木星、フェイス=火星 (自分のフェイス)
        detail = dignity_detail("mars", 5.0, "day", 200.0)
        self.assertEqual(detail.sign, "aries")
        self.assertEqual(detail.term_ruler, "jupiter")
        self.assertFalse(detail.in_own_term)
        self.assertEqual(detail.face_ruler, "mars")
        self.assertTrue(detail.in_own_face)
        # 火のトリプリシティ (昼=太陽・夜=木星・参加=土星) に火星は含まれない
        self.assertFalse(detail.is_triplicity_ruler)
        self.assertIsNone(detail.triplicity_role)
        # 太陽 (200 度) から遠いので太陽との関係は該当なし
        self.assertIsNone(detail.solar_relation)

    def test_sun_as_triplicity_ruler_and_combust_partner(self):
        # 月が獅子座 15 度・昼: 火のトリプリシティ主支配は太陽で月ではない。
        # 太陽が 20 度にあれば月はコンバスト圏 (5 度差)
        detail = dignity_detail("moon", 135.0, "day", 140.0)
        self.assertEqual(detail.sign, "leo")
        self.assertEqual(detail.solar_relation, "combust")
        # 土星が水瓶座 (風) の昼の主支配であること
        detail2 = dignity_detail("saturn", 305.0, "day", 100.0)
        self.assertEqual(detail2.sign, "aquarius")
        self.assertTrue(detail2.is_triplicity_ruler)
        self.assertEqual(detail2.triplicity_role, "day")
        self.assertEqual(SIGN_ELEMENTS[detail2.sign], "air")

    def test_non_classical_rejected(self):
        with self.assertRaises(ValueError):
            dignity_detail("uranus", 5.0, "day", 200.0)


if __name__ == "__main__":
    unittest.main()
