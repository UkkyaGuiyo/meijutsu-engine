"""数秘術 (Phase 25) のテスト。

ゴールデン値の出典: E.L.I.S. 調査 #08 (notes/elis_research_08_numerology.md)。
- 1872-01-17 -> ライフパス 9 は Balliett『The Philosophy of Numbers』
  (1917 年版) pp.18-19 の原著計算例 (同調査 §7-1 Test 01)。
- 1976-01-05 -> 11/2、1975-02-09 -> 33/6 は同調査 §7-1 Test 02・03。
- 1990-09-05 (全桁 33 / 個別 6) と 2007-11-02 (全桁 4 / 個別 22) は
  還元方式の差を検証するケース (同調査 §7-2)。
- HENRY ELDER -> Expression 6 は Balliett の原著例 (同調査 §7-3)。
- JOHN SMITH (カルデア式) -> 8 で複合数 17 を保持するのは Cheiro の
  著作の実例 (同調査 §7-4)。
- SATO=1 / SATOU=4 / SATOH=9 は日本語名のローマ字表記の検証
  (同調査 §7-5 Test 06)。
- LYNN の Y 判定 (同調査 §7-5 Test 07)。
- ピナクル・チャレンジの例 (1990-03-14 -> P1=8, P2=6, P3=14/5,
  P4=4 / C1=2, C2=4, C3=2, C4=2) は同調査 §4-1・§4-2 の計算例。
- パーソナルイヤーの例 (1990-03-14 生まれの 2026 年 -> 9) は
  同調査 §4-3 の計算例。
- 旧暦の照合 (1986-10-19 = 旧暦 1986 年 9 月 16 日) は宿曜調査 #06 の
  ゴールデンケース G01。
"""
import unittest
from datetime import date

from meijutsu_engine import MeijutsuConfig
from meijutsu_engine.numerology import (
    KARMIC_DEBT_NUMBERS,
    LunarBirthConversionError,
    LunarBirthDate,
    NameInput,
    birthday_number,
    build_challenges,
    build_numerology_chart,
    build_numerology_chart_from_lunar,
    build_pinnacles,
    classify_y,
    compute_name_numbers,
    convert_lunar_birth_date,
    digital_root,
    life_path,
    personal_day,
    personal_month,
    personal_year,
    reduce_number,
)


class TestDigitalRoot(unittest.TestCase):
    def test_zero_is_zero(self):
        # 0 を 9 に置き換えない (調査 #08 §1-1)
        self.assertEqual(digital_root(0), 0)

    def test_values(self):
        cases = {15: 6, 29: 2, 38: 2, 47: 2, 99: 9, 123: 6, 9: 9, 10: 1}
        for n, expected in cases.items():
            self.assertEqual(digital_root(n), expected, f"n={n}")

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            digital_root(-1)


class TestReduceNumber(unittest.TestCase):
    def test_keeps_raw_and_trace(self):
        r = reduce_number(29)
        self.assertEqual((r.raw, r.value, r.root), (29, 2, 2))
        self.assertEqual(r.trace, (29, 11, 2))
        self.assertFalse(r.is_master)
        self.assertIsNone(r.karmic_debt)

    def test_master_stops_reduction(self):
        r = reduce_number(29, master_numbers=(11, 22, 33))
        self.assertEqual((r.value, r.root), (11, 2))
        self.assertTrue(r.is_master)
        self.assertEqual(r.notation, "11/2")

    def test_karmic_debt_does_not_stop_reduction(self):
        # カルミックデットは還元を止めず、複合数を保存するだけ
        r = reduce_number(16, master_numbers=(11, 22, 33))
        self.assertEqual((r.value, r.root), (7, 7))
        self.assertEqual(r.karmic_debt, 16)
        self.assertEqual(r.notation, "16/7")

    def test_karmic_numbers_constant(self):
        self.assertEqual(KARMIC_DEBT_NUMBERS, (13, 14, 16, 19))


class TestLifePath(unittest.TestCase):
    def test_balliett_1872(self):
        # Balliett 原著例: 月 1 + 日 8 + 年 9 = 18 -> 9
        lp = life_path(date(1872, 1, 17))
        self.assertEqual(lp.result.value, 9)
        self.assertEqual(lp.month.value, 1)
        self.assertEqual(lp.day.value, 8)
        self.assertEqual(lp.year.value, 9)

    def test_master_11(self):
        lp = life_path(date(1976, 1, 5))
        self.assertEqual(lp.result.value, 11)
        self.assertEqual(lp.result.root, 2)
        self.assertTrue(lp.result.is_master)
        self.assertEqual(lp.result.notation, "11/2")

    def test_master_33_kept(self):
        lp = life_path(date(1975, 2, 9))
        self.assertEqual(lp.year.value, 22)  # 年の段階でも 22 を保持
        self.assertEqual(lp.result.value, 33)
        self.assertEqual(lp.result.root, 6)
        self.assertEqual(lp.result.notation, "33/6")

    def test_master_33_not_in_set(self):
        cfg = MeijutsuConfig(numerology_master_numbers=(11, 22))
        lp = life_path(date(1975, 2, 9), cfg)
        self.assertEqual(lp.year.value, 22)
        self.assertEqual(lp.result.value, 6)

    def test_master_empty_set(self):
        cfg = MeijutsuConfig(numerology_master_numbers=())
        lp = life_path(date(1975, 2, 9), cfg)
        self.assertEqual(lp.year.value, 4)
        self.assertEqual(lp.result.value, 6)

    def test_method_difference_1990(self):
        component = life_path(date(1990, 9, 5))
        self.assertEqual(component.result.value, 6)
        cfg = MeijutsuConfig(numerology_life_path_method="full_digits")
        full = life_path(date(1990, 9, 5), cfg)
        self.assertEqual(full.result.value, 33)
        self.assertIsNone(full.month)

    def test_method_difference_2007(self):
        component = life_path(date(2007, 11, 2))
        self.assertEqual(component.month.value, 11)  # 11 月を保持
        self.assertEqual(component.result.value, 22)
        cfg = MeijutsuConfig(numerology_life_path_method="full_digits")
        full = life_path(date(2007, 11, 2), cfg)
        self.assertEqual(full.result.value, 4)
        self.assertEqual(full.result.karmic_debt, 13)  # 全桁合計が 13

    def test_final_only_scope(self):
        # final_only では構成要素の 11 月・22 年を保持しない
        cfg = MeijutsuConfig(numerology_master_retention_scope="final_only")
        lp = life_path(date(2007, 11, 2), cfg)
        self.assertEqual(lp.month.value, 2)
        self.assertEqual(lp.result.value, 4)


class TestBirthdayNumber(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(birthday_number(date(1990, 3, 8)).value, 8)

    def test_karmic_days(self):
        for day, root in ((13, 4), (14, 5), (16, 7), (19, 1)):
            r = birthday_number(date(1990, 3, day))
            self.assertEqual(r.value, root, f"day={day}")
            self.assertEqual(r.karmic_debt, day, f"day={day}")

    def test_master_days(self):
        self.assertEqual(birthday_number(date(1990, 3, 22)).notation, "22/4")
        self.assertEqual(birthday_number(date(1990, 3, 29)).notation, "11/2")


class TestNameNumbers(unittest.TestCase):
    def test_henry_elder_balliett(self):
        result = compute_name_numbers(NameInput(role="birth", romanized="HENRY ELDER"))
        self.assertEqual(
            [(p.text, p.total, p.reduced.value) for p in result.parts],
            [("HENRY", 34, 7), ("ELDER", 26, 8)],
        )
        self.assertEqual(result.expression.value, 6)
        self.assertEqual(result.expression.raw, 15)

    def test_john_smith_chaldean(self):
        cfg = MeijutsuConfig(numerology_name_chart="chaldean")
        result = compute_name_numbers(
            NameInput(role="birth", romanized="JOHN SMITH"), cfg
        )
        self.assertEqual(result.expression.value, 8)
        # Cheiro の例: 全体の複合数 17 を保持する
        self.assertEqual(result.expression.raw, 17)
        self.assertEqual(
            [(p.text, p.total) for p in result.parts],
            [("JOHN", 18), ("SMITH", 17)],
        )

    def test_sato_variants(self):
        # ローマ字表記が違えば結果が変わる (調査 #08 §2-6)
        for spelling, expected in (("SATO", 1), ("SATOU", 4), ("SATOH", 9)):
            result = compute_name_numbers(
                NameInput(
                    role="birth",
                    romanized=spelling,
                    original="佐藤",
                    reading="さとう",
                    romanization_system="user_supplied",
                )
            )
            self.assertEqual(result.expression.value, expected, spelling)

    def test_soul_personality_consistency(self):
        # 母音と子音の振り分けが正しければ、Soul Urge と Personality の
        # 数字根の合計の数字根は Expression の数字根と一致する
        for spelling in ("HENRY ELDER", "JOHN SMITH", "SATO", "LYNN"):
            result = compute_name_numbers(
                NameInput(role="birth", romanized=spelling)
            )
            self.assertIsNotNone(result.soul_urge, spelling)
            self.assertIsNotNone(result.personality, spelling)
            combined = digital_root(
                result.soul_urge.root + result.personality.root
            )
            self.assertEqual(combined, result.expression.root, spelling)

    def test_no_vowels_is_undetermined_not_zero(self):
        cfg = MeijutsuConfig(numerology_y_vowel_policy="strict")
        result = compute_name_numbers(
            NameInput(role="birth", romanized="LYNN"), cfg
        )
        self.assertIsNone(result.soul_urge)
        self.assertTrue(
            any("soul_urge" in r for r in result.undetermined_reasons)
        )

    def test_whole_reduction_method_same_root(self):
        cfg = MeijutsuConfig(numerology_name_reduction_method="whole")
        result = compute_name_numbers(
            NameInput(role="birth", romanized="HENRY ELDER"), cfg
        )
        self.assertEqual(result.expression.raw, 60)
        self.assertEqual(result.expression.value, 6)


class TestYClassification(unittest.TestCase):
    def test_phonetic_golden(self):
        self.assertIs(classify_y("LYNN", 1, "phonetic"), True)
        self.assertIs(classify_y("KYLE", 1, "phonetic"), False)
        self.assertIs(classify_y("YOLANDA", 0, "phonetic"), False)
        self.assertIs(classify_y("MAYA", 2, "phonetic"), False)

    def test_phonetic_ambiguous(self):
        # SYDNEY の最初の Y は音節境界を機械判定できないため保留
        self.assertIsNone(classify_y("SYDNEY", 1, "phonetic"))
        self.assertIs(classify_y("SYDNEY", 5, "phonetic"), True)

    def test_strict_and_always(self):
        self.assertIs(classify_y("LYNN", 1, "strict"), False)
        self.assertIs(classify_y("LYNN", 1, "always_vowel"), True)

    def test_lynn_soul_personality_differ_by_policy(self):
        phonetic = compute_name_numbers(NameInput(role="birth", romanized="LYNN"))
        self.assertEqual(phonetic.soul_urge.value, 7)    # Y=7 が母音
        self.assertEqual(phonetic.personality.value, 4)  # 子音 L3+N5+N5=13 -> 4
        strict = compute_name_numbers(
            NameInput(role="birth", romanized="LYNN"),
            MeijutsuConfig(numerology_y_vowel_policy="strict"),
        )
        self.assertIsNone(strict.soul_urge)
        self.assertNotEqual(
            phonetic.personality.value,
            strict.personality.value if strict.personality else None,
        )

    def test_ambiguous_y_candidates(self):
        result = compute_name_numbers(NameInput(role="birth", romanized="SYDNEY"))
        self.assertEqual(result.ambiguous_y, ((0, 1),))
        self.assertEqual(len(result.soul_urge_candidates), 1)
        self.assertEqual(len(result.personality_candidates), 1)
        # 主結果 (保留は子音扱い) と候補 (母音扱い) で値が変わる
        self.assertNotEqual(
            result.soul_urge.value, result.soul_urge_candidates[0].value
        )


class TestPinnaclesChallenges(unittest.TestCase):
    def test_golden_1990_03_14(self):
        birth = date(1990, 3, 14)
        root = life_path(birth).result.root
        result = build_pinnacles(birth, root)
        self.assertEqual(
            (result.month_base, result.day_base, result.year_base), (3, 5, 1)
        )
        values = [(p.number.value, p.number.karmic_debt) for p in result.pinnacles]
        self.assertEqual(values, [(8, None), (6, None), (5, 14), (4, None)])
        self.assertEqual(result.pinnacles[2].number.raw, 14)  # カルミックピナクル
        self.assertEqual(result.first_end_age, 36 - root)

    def test_challenges_golden(self):
        result = build_challenges(date(1990, 3, 14))
        self.assertEqual(result.challenges, (2, 4, 2, 2))

    def test_zero_challenge_kept(self):
        # M = D なら C1 = 0。0 を 9 に置き換えず、そのまま保持する
        result = build_challenges(date(1990, 5, 14))  # M=5, D=5
        self.assertEqual(result.challenges[0], 0)

    def test_pinnacle_periods(self):
        birth = date(1990, 3, 14)
        root = life_path(birth).result.root
        result = build_pinnacles(birth, root)
        spans = [(p.start_age, p.end_age) for p in result.pinnacles]
        end = 36 - root
        self.assertEqual(
            spans,
            [(0, end), (end + 1, end + 9), (end + 10, end + 18), (end + 19, None)],
        )

    def test_pinnacle_karmic_scope_final(self):
        cfg = MeijutsuConfig(numerology_karmic_debt_scope="final")
        result = build_pinnacles(date(1990, 3, 14), 9, cfg)
        self.assertIsNone(result.pinnacles[2].number.karmic_debt)


class TestPersonalCycles(unittest.TestCase):
    def test_golden_2026(self):
        birth = date(1990, 3, 14)
        self.assertEqual(personal_year(birth, date(2026, 6, 1)).value, 9)
        self.assertEqual(personal_month(birth, date(2026, 1, 15)).value, 1)
        self.assertEqual(personal_day(birth, date(2026, 1, 1)).value, 2)

    def test_birthday_boundary(self):
        cfg = MeijutsuConfig(numerology_personal_year_boundary="birthday")
        birth = date(1990, 3, 14)
        # 誕生日前は前年のパーソナルイヤーを使う
        before = personal_year(birth, date(2026, 3, 13), cfg)
        after = personal_year(birth, date(2026, 3, 14), cfg)
        self.assertEqual(before.value, personal_year(birth, date(2025, 6, 1)).value)
        self.assertEqual(after.value, 9)

    def test_cycle_master_not_retained_by_default(self):
        # 周期数は初期値ではマスターを保持せず 1〜9 に還元する
        # (合計 2018 -> 11 -> 2 のケースで、初期値は 2、保持設定では 11)
        birth = date(1975, 9, 19)
        target = date(1990, 6, 1)
        self.assertEqual(personal_year(birth, target).value, 2)
        cfg = MeijutsuConfig(numerology_cycle_master_retention=True)
        self.assertEqual(personal_year(birth, target, cfg).value, 11)


class TestChart(unittest.TestCase):
    def test_no_name_undetermined(self):
        chart = build_numerology_chart(date(1990, 3, 14))
        self.assertEqual(chart.life_path.result.value, 9)
        self.assertEqual(chart.names, ())
        self.assertIsNone(chart.canonical_name)
        self.assertTrue(any("expression" in u for u in chart.undetermined))

    def test_birth_name_canonical_and_roles_separated(self):
        chart = build_numerology_chart(
            date(1990, 3, 14),
            names=[
                NameInput(role="birth", romanized="HENRY ELDER"),
                NameInput(role="nickname", romanized="SATO"),
            ],
        )
        self.assertIsNotNone(chart.canonical_name)
        self.assertEqual(chart.canonical_name.expression.value, 6)
        self.assertEqual(len(chart.names), 2)
        self.assertEqual(chart.names[1].name.role, "nickname")

    def test_nickname_only_birth_undetermined(self):
        chart = build_numerology_chart(
            date(1990, 3, 14),
            names=[NameInput(role="nickname", romanized="SATO")],
        )
        self.assertIsNone(chart.canonical_name)
        self.assertTrue(any("出生名" in u for u in chart.undetermined))
        # 通称の数は出生名の数と区別して保持される
        self.assertEqual(chart.names[0].expression.value, 1)


class TestLunarInput(unittest.TestCase):
    def test_conversion_golden(self):
        # 1986-10-19 (新暦) = 旧暦 1986 年 9 月 16 日 (宿曜調査 #06 G01)
        conversion = convert_lunar_birth_date(LunarBirthDate(1986, 9, 16))
        if conversion.status != "confirmed":
            self.skipTest(f"旧暦変換バックエンドが使えない環境: {conversion.reason}")
        self.assertEqual(conversion.gregorian, date(1986, 10, 19))

    def test_chart_from_lunar_matches_gregorian(self):
        try:
            chart = build_numerology_chart_from_lunar(LunarBirthDate(1986, 9, 16))
        except LunarBirthConversionError as exc:
            self.skipTest(f"旧暦変換バックエンドが使えない環境: {exc.conversion.reason}")
        direct = build_numerology_chart(date(1986, 10, 19))
        self.assertEqual(chart.birth_date, date(1986, 10, 19))
        self.assertEqual(chart.source_calendar, "japanese_lunisolar")
        self.assertEqual(chart.source_lunar_date, LunarBirthDate(1986, 9, 16))
        self.assertEqual(
            chart.life_path.result.value, direct.life_path.result.value
        )

    def test_nonexistent_lunar_day(self):
        conversion = convert_lunar_birth_date(LunarBirthDate(1986, 9, 31))
        self.assertEqual(conversion.status, "undetermined")
        self.assertIsNone(conversion.gregorian)


class TestConfigValidation(unittest.TestCase):
    def test_invalid_master_numbers(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(numerology_master_numbers=(11, 11))
        with self.assertRaises(ValueError):
            MeijutsuConfig(numerology_master_numbers=(5,))

    def test_invalid_enums(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(numerology_life_path_method="unknown")
        with self.assertRaises(ValueError):
            MeijutsuConfig(numerology_name_chart="kabbalah")
        with self.assertRaises(ValueError):
            MeijutsuConfig(numerology_y_vowel_policy="unknown")

    def test_name_input_validation(self):
        with self.assertRaises(ValueError):
            NameInput(role="unknown", romanized="SATO")
        with self.assertRaises(ValueError):
            NameInput(
                role="birth", romanized="SATO", romanization_system="unknown"
            )


if __name__ == "__main__":
    unittest.main()
