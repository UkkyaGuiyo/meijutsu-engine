"""インド占星術 (Phase 18) 惑星の基礎状態・ドリシュティのテスト。

検証方針:
- ディグニティ・自然的友好関係の表は、E.L.I.S. 調査 #05 §6-6 / §6-7 の
  表をテスト側に独立転記して全件照合する。
- 友好合成は §6-8 の合成表の 6 パターン全件、一時的友好は相対位置の
  全件と対称性を検証する。
- 燃焼は惑星別閾値の境界 (閾値ちょうどは燃焼しない = 未満判定) を検証する。
- ドリシュティは特殊アスペクト (火星 4・7・8、木星 5・7・9、
  土星 3・7・10) と、関係判定 (合・相互アスペクト・星座交換) を検証する。
純粋関数のテストが中心のため、pyswisseph の無い環境でも動作する。
"""
import unittest
from datetime import datetime, timezone

from meijutsu_engine.vedic import (
    GrahaPosition,
    LagnaPosition,
    VedicChart,
    aspected_signs,
    aspect_offsets,
    aspecting_grahas,
    chart_aspects,
    chart_combustions,
    chart_dignities,
    chart_placement_relations,
    combustion_of,
    compound_relation,
    dignity_of,
    does_aspect,
    is_exchange,
    mutual_aspect,
    nakshatra_of,
    natural_relation,
    placement_relation,
    planetary_wars,
    sambandha,
    temporary_relation,
)
from meijutsu_engine.vedic.constants import GRAHAS, SIGNS

# E.L.I.S. 調査 #05 §6-7 の自然的友好関係表 (テスト側に独立転記)
EXPECTED_NATURAL = {
    "sun": {"moon": "friend", "mars": "friend", "mercury": "neutral",
            "jupiter": "friend", "venus": "enemy", "saturn": "enemy"},
    "moon": {"sun": "friend", "mars": "neutral", "mercury": "friend",
             "jupiter": "neutral", "venus": "neutral", "saturn": "neutral"},
    "mars": {"sun": "friend", "moon": "friend", "mercury": "enemy",
             "jupiter": "friend", "venus": "neutral", "saturn": "neutral"},
    "mercury": {"sun": "friend", "moon": "enemy", "mars": "neutral",
                "jupiter": "neutral", "venus": "friend", "saturn": "neutral"},
    "jupiter": {"sun": "friend", "moon": "friend", "mars": "friend",
                "mercury": "enemy", "venus": "enemy", "saturn": "neutral"},
    "venus": {"sun": "enemy", "moon": "enemy", "mars": "neutral",
              "mercury": "friend", "jupiter": "neutral", "saturn": "friend"},
    "saturn": {"sun": "enemy", "moon": "enemy", "mars": "enemy",
               "mercury": "friend", "jupiter": "neutral", "venus": "friend"},
}

# §6-6 の高揚・減衰・自宮表 (テスト側に独立転記)
EXPECTED_EXALTATION = {
    "sun": 0, "moon": 1, "mars": 9, "mercury": 5,
    "jupiter": 3, "venus": 11, "saturn": 6,
}
EXPECTED_OWN = {
    "sun": (4,), "moon": (3,), "mars": (0, 7), "mercury": (2, 5),
    "jupiter": (8, 11), "venus": (1, 6), "saturn": (9, 10),
}


def make_chart(signs: dict, degrees: dict | None = None, lagna_sign: int = 0) -> VedicChart:
    """サイン配置だけを指定したフェイクチャートを作る。"""
    degrees = degrees or {}
    grahas = {}
    for body in GRAHAS:
        sign = signs.get(body, 0)
        deg = degrees.get(body, 10.0)
        lon = sign * 30.0 + deg
        grahas[body] = GrahaPosition(
            body=body, longitude=lon, latitude=0.0, distance=1.0,
            speed_longitude=1.0, retrograde=False,
            sign=SIGNS[sign], sign_index=sign, degree_in_sign=deg,
            house=(sign - lagna_sign) % 12 + 1,
            nakshatra=nakshatra_of(lon), ephemeris="test",
        )
    return VedicChart(
        local_datetime=datetime(2000, 1, 1, 12, 0),
        tz_name="UTC",
        utc_datetime=datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc),
        julian_day=2451545.0,
        latitude=0.0, longitude=0.0,
        grahas=grahas,
        lagna=LagnaPosition(
            longitude=lagna_sign * 30.0 + 10.0, sign=SIGNS[lagna_sign],
            sign_index=lagna_sign, degree_in_sign=10.0,
            nakshatra=nakshatra_of(lagna_sign * 30.0 + 10.0),
        ),
        midheaven=0.0, ayanamsha=24.0, ayanamsha_mode="lahiri",
        node_type="mean", reference="lagna", vargottama={},
    )


class TestDignity(unittest.TestCase):
    def test_exaltation_and_debilitation_all_planets(self):
        for planet, sign in EXPECTED_EXALTATION.items():
            with self.subTest(planet=planet):
                self.assertTrue(dignity_of(planet, sign, 10.0).exalted)
                self.assertFalse(dignity_of(planet, sign, 10.0).debilitated)
                opposite = (sign + 6) % 12
                self.assertTrue(dignity_of(planet, opposite, 10.0).debilitated)
                self.assertFalse(dignity_of(planet, opposite, 10.0).exalted)

    def test_own_signs_all_planets(self):
        for planet, signs in EXPECTED_OWN.items():
            for sign in signs:
                with self.subTest(planet=planet, sign=sign):
                    self.assertTrue(dignity_of(planet, sign, 10.0).own_sign)
            other = next(s for s in range(12) if s not in signs)
            self.assertFalse(dignity_of(planet, other, 10.0).own_sign)

    def test_sign_lord(self):
        self.assertEqual(dignity_of("sun", 0, 10.0).sign_lord, "mars")
        self.assertEqual(dignity_of("sun", 4, 10.0).sign_lord, "sun")

    def test_moolatrikona_ranges(self):
        cases = [
            # (惑星, サイン, 度数, 期待値) — §6-6 の範囲表の境界
            ("sun", 4, 0.0, True), ("sun", 4, 19.9, True), ("sun", 4, 20.0, False),
            ("moon", 1, 3.9, False), ("moon", 1, 4.0, True), ("moon", 1, 29.9, True),
            ("mars", 0, 11.9, True), ("mars", 0, 12.0, False),
            ("mercury", 5, 15.9, False), ("mercury", 5, 16.0, True),
            ("mercury", 5, 20.0, False),
            ("jupiter", 8, 9.9, True), ("jupiter", 8, 10.0, False),
            ("venus", 6, 14.9, True), ("venus", 6, 15.0, False),
            ("saturn", 10, 19.9, True), ("saturn", 10, 20.0, False),
            ("sun", 5, 10.0, False),  # サインが違えば範囲内でも不成立
        ]
        for planet, sign, degree, expected in cases:
            with self.subTest(planet=planet, sign=sign, degree=degree):
                self.assertEqual(
                    dignity_of(planet, sign, degree).moolatrikona, expected
                )

    def test_nodes_have_no_dignity(self):
        with self.assertRaises(ValueError):
            dignity_of("rahu", 0, 10.0)
        with self.assertRaises(ValueError):
            dignity_of("ketu", 0, 10.0)

    def test_chart_dignities_covers_classical_only(self):
        chart = make_chart({"mars": 9, "mercury": 11})
        dignities = chart_dignities(chart)
        self.assertEqual(set(dignities), set(EXPECTED_EXALTATION))
        self.assertTrue(dignities["mars"].exalted)       # 火星は山羊座で高揚
        self.assertTrue(dignities["mercury"].debilitated)  # 水星は魚座で減衰


class TestFriendship(unittest.TestCase):
    def test_natural_relation_table_all(self):
        for planet, others in EXPECTED_NATURAL.items():
            for other, expected in others.items():
                with self.subTest(planet=planet, other=other):
                    self.assertEqual(natural_relation(planet, other), expected)

    def test_moon_has_no_natural_enemies(self):
        for other in EXPECTED_NATURAL["moon"]:
            self.assertNotEqual(natural_relation("moon", other), "enemy")

    def test_natural_relation_self_rejected(self):
        with self.assertRaises(ValueError):
            natural_relation("sun", "sun")

    def test_temporary_relation_positions(self):
        # 牡羊座 (0) から見た相対位置: 2・3・4・10・11・12 番目が友好
        expected = {
            0: "enemy", 1: "friend", 2: "friend", 3: "friend",
            4: "enemy", 5: "enemy", 6: "enemy", 7: "enemy",
            8: "enemy", 9: "friend", 10: "friend", 11: "friend",
        }
        for to_sign, relation in expected.items():
            with self.subTest(to_sign=to_sign):
                self.assertEqual(temporary_relation(0, to_sign), relation)

    def test_temporary_relation_is_symmetric(self):
        for a in range(12):
            for b in range(12):
                self.assertEqual(
                    temporary_relation(a, b), temporary_relation(b, a)
                )

    def test_compound_relation_six_patterns(self):
        cases = [
            ("friend", "friend", "great_friend"),
            ("enemy", "enemy", "great_enemy"),
            ("friend", "enemy", "neutral"),
            ("enemy", "friend", "neutral"),
            ("neutral", "friend", "friend"),
            ("neutral", "enemy", "enemy"),
        ]
        for natural, temporary, expected in cases:
            with self.subTest(natural=natural, temporary=temporary):
                self.assertEqual(compound_relation(natural, temporary), expected)

    def test_placement_relation_own_sign(self):
        result = placement_relation(0, "mars", 0)
        self.assertEqual(result.compound, "own_sign")
        self.assertEqual(result.dispositor, "mars")
        self.assertIsNone(result.natural)

    def test_placement_relation_compound(self):
        # 月が牡羊座 (支配星=火星)、火星が蟹座にいる場合:
        # 自然的関係は中立、蟹座は牡羊座から 4 番目 → 一時的友好 → 合成は友好
        result = placement_relation(0, "moon", 3)
        self.assertEqual(result.dispositor, "mars")
        self.assertEqual(result.natural, "neutral")
        self.assertEqual(result.temporary, "friend")
        self.assertEqual(result.compound, "friend")

    def test_chart_placement_relations(self):
        chart = make_chart({"moon": 0, "mars": 3, "sun": 4})
        relations = chart_placement_relations(chart)
        self.assertEqual(relations["moon"].compound, "friend")
        self.assertEqual(relations["sun"].compound, "own_sign")  # 太陽は獅子座


class TestCombustion(unittest.TestCase):
    def test_thresholds_and_boundary(self):
        # 閾値ちょうどは燃焼しない (未満判定)。閾値の直前は燃焼する
        thresholds = {"moon": 12.0, "mars": 17.0, "mercury": 14.0,
                      "jupiter": 11.0, "venus": 10.0, "saturn": 15.0}
        for planet, threshold in thresholds.items():
            with self.subTest(planet=planet):
                self.assertTrue(combustion_of(planet, threshold - 0.01).is_combust)
                self.assertFalse(combustion_of(planet, threshold).is_combust)
                self.assertFalse(combustion_of(planet, threshold + 5.0).is_combust)

    def test_sun_and_nodes_rejected(self):
        for planet in ("sun", "rahu", "ketu"):
            with self.assertRaises(ValueError):
                combustion_of(planet, 1.0)

    def test_chart_combustions(self):
        # 太陽を牡羊座 10 度に置き、水星を 5 度離す → 燃焼。金星は 30 度離す → 非燃焼
        chart = make_chart(
            {"sun": 0, "mercury": 0, "venus": 1},
            degrees={"sun": 10.0, "mercury": 15.0, "venus": 10.0},
        )
        combustions = chart_combustions(chart)
        self.assertTrue(combustions["mercury"].is_combust)
        self.assertAlmostEqual(combustions["mercury"].separation_degrees, 5.0)
        self.assertFalse(combustions["venus"].is_combust)  # 離角 30 度


class TestPlanetaryWar(unittest.TestCase):
    def test_war_detected_within_one_degree(self):
        chart = make_chart(
            {"mars": 3, "mercury": 3, "jupiter": 3, "venus": 6, "saturn": 9},
            degrees={"mars": 10.0, "mercury": 10.5, "jupiter": 12.0},
        )
        wars = planetary_wars(chart)
        self.assertEqual(len(wars), 1)
        self.assertEqual((wars[0].planet_a, wars[0].planet_b), ("mars", "mercury"))
        self.assertAlmostEqual(wars[0].separation_degrees, 0.5)

    def test_exactly_one_degree_is_not_war(self):
        chart = make_chart(
            {"mars": 3, "venus": 3, "mercury": 0, "jupiter": 6, "saturn": 9},
            degrees={"mars": 10.0, "venus": 11.0},
        )
        self.assertEqual(planetary_wars(chart), ())

    def test_sun_moon_nodes_excluded(self):
        # 太陽・月・ノードが近くても戦争の対象にならない
        chart = make_chart(
            {"sun": 3, "moon": 3, "rahu": 3, "mars": 3,
             "mercury": 0, "jupiter": 6, "venus": 9, "saturn": 11},
            degrees={"sun": 10.0, "moon": 10.2, "rahu": 10.3, "mars": 10.4},
        )
        self.assertEqual(planetary_wars(chart), ())


class TestDrishti(unittest.TestCase):
    def test_aspect_offsets(self):
        self.assertEqual(aspect_offsets("mars"), (4, 7, 8))
        self.assertEqual(aspect_offsets("jupiter"), (5, 7, 9))
        self.assertEqual(aspect_offsets("saturn"), (3, 7, 10))
        for planet in ("sun", "moon", "mercury", "venus"):
            self.assertEqual(aspect_offsets(planet), (7,))

    def test_nodes_do_not_aspect_by_default(self):
        self.assertEqual(aspect_offsets("rahu"), ())
        self.assertEqual(aspect_offsets("ketu"), ())
        self.assertEqual(aspected_signs("rahu", 0), ())

    def test_aspected_signs_from_aries(self):
        self.assertEqual(aspected_signs("mars", 0), (3, 6, 7))
        self.assertEqual(aspected_signs("jupiter", 0), (4, 6, 8))
        self.assertEqual(aspected_signs("saturn", 0), (2, 6, 9))
        self.assertEqual(aspected_signs("sun", 0), (6,))

    def test_does_aspect(self):
        self.assertTrue(does_aspect("mars", 0, 7))    # 8 番目
        self.assertTrue(does_aspect("mars", 0, 3))    # 4 番目
        self.assertFalse(does_aspect("mars", 0, 4))   # 5 番目は見ない
        self.assertTrue(does_aspect("jupiter", 0, 8))  # 9 番目
        self.assertTrue(does_aspect("saturn", 0, 9))   # 10 番目

    def test_chart_aspects_and_aspecting_grahas(self):
        chart = make_chart({"mars": 0, "sun": 6})
        aspects = chart_aspects(chart)
        self.assertEqual(aspects["mars"], (3, 6, 7))
        # 天秤座 (6) を見るのは牡羊座 (0) にいる火星など (7 番目のアスペクト)
        aspecting = aspecting_grahas(chart, 6)
        self.assertIn("mars", aspecting)
        # 太陽は天秤座 (6) にいて 7 番目の牡羊座 (0) を見る側
        self.assertNotIn("sun", aspecting)
        self.assertIn("sun", aspecting_grahas(chart, 0))

    def test_mutual_aspect(self):
        # 火星 (牡羊座) と太陽 (天秤座) は互いに 7 番目を見る
        chart = make_chart({"mars": 0, "sun": 6})
        self.assertTrue(mutual_aspect(chart, "mars", "sun"))
        # 火星 (牡羊座) と月 (双子座): 月は牡羊座を見ない
        chart2 = make_chart({"mars": 0, "moon": 2})
        self.assertFalse(mutual_aspect(chart2, "mars", "moon"))

    def test_exchange_pure(self):
        # 太陽が牡羊座 (火星の宮)、火星が獅子座 (太陽の宮) → 星座交換
        self.assertTrue(is_exchange("sun", 0, "mars", 4))
        self.assertFalse(is_exchange("sun", 0, "mars", 5))

    def test_sambandha_kinds(self):
        # 合: 同一サイン
        chart = make_chart({"moon": 2, "mars": 2})
        self.assertEqual(sambandha(chart, "moon", "mars"), ("conjunction",))
        # 星座交換のみ (アスペクトは成立しない配置)
        chart = make_chart({"sun": 0, "mars": 4})
        self.assertEqual(sambandha(chart, "sun", "mars"), ("exchange",))
        # 関係なし
        chart = make_chart({"sun": 0, "moon": 2})
        self.assertEqual(sambandha(chart, "sun", "moon"), ())


if __name__ == "__main__":
    unittest.main()
