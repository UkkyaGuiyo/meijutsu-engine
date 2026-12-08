"""補助レイヤー (Phase 41) のテスト: Birthday Catalog /
Birthday Composite / Blood Type Catalog / Historical Reference。

検証範囲:
- カタログ: 登録済みエントリの検索、未登録の日付・未登録の
  カタログが「未登録」として返ること (推測で埋めない)、
  閏日ポリシー、366 件の一意性・欠損の検証
- 集約: 数秘術ライフパスが既存モジュール (numerology) の
  計算と一致すること (調査 #18 の検証例: 1990-05-14 は
  月 5・日 5・年 1 で最終値 11、2000-05-14 は月 5・日 5・
  年 2 で最終値 3)、太陽サインの確定と境界日の候補併記
- 血液型: ABO 分類の参照、不明時の判定不能、RhD が分類に
  影響しないこと、科学的評価が必ず保持されること
- 歴史的再現: 古川竹二の団体気質指数 (検証例で 1.0)、
  分母 0 の計算不能

サンプルカタログのエントリは、特定の書籍の対応表から転記
したものではなく、テスト用に合成したラベルである。
pyswisseph が無い環境では、太陽サインを要するテストは
skip する (western モジュールと同じ作法)。
"""
from __future__ import annotations

import unittest
from datetime import date

from meijutsu_engine.auxiliary import (
    ALL_MONTH_DAYS,
    SCIENTIFIC_EVALUATION_NOTE,
    BirthdayCatalog,
    BloodTypeRecord,
    CatalogRegistry,
    CatalogSource,
    build_birthday_composite,
    classify_blood_type,
    furukawa_group_index,
    lookup_in_catalog,
    normalize_month_day,
    validate_catalog,
    validate_entries,
)
from meijutsu_engine.numerology import life_path

try:
    from meijutsu_engine.western import SwissEphemerisAdapter

    SwissEphemerisAdapter()
    SWE_AVAILABLE = True
except Exception:
    SWE_AVAILABLE = False


def _sample_catalog(**overrides) -> BirthdayCatalog:
    kwargs = dict(
        catalog_id="sample-birth-flower",
        name="サンプル誕生花カタログ",
        source=CatalogSource(
            author="テスト選定者", title="テスト資料", edition="2026 年版"
        ),
        entries={
            "01-01": "サンプル花01-01",
            "02-28": "サンプル花02-28",
            "03-01": "サンプル花03-01",
            "12-31": "サンプル花12-31",
        },
    )
    kwargs.update(overrides)
    return BirthdayCatalog(**kwargs)


class TestAllMonthDays(unittest.TestCase):
    def test_366_days(self):
        self.assertEqual(len(ALL_MONTH_DAYS), 366)
        self.assertEqual(len(set(ALL_MONTH_DAYS)), 366)
        self.assertEqual(ALL_MONTH_DAYS[0], "01-01")
        self.assertEqual(ALL_MONTH_DAYS[-1], "12-31")
        self.assertIn("02-29", ALL_MONTH_DAYS)

    def test_normalize(self):
        self.assertEqual(normalize_month_day(2, 29), "02-29")
        self.assertEqual(normalize_month_day(12, 5), "12-05")
        with self.assertRaises(ValueError):
            normalize_month_day(2, 30)
        with self.assertRaises(ValueError):
            normalize_month_day(13, 1)
        with self.assertRaises(ValueError):
            normalize_month_day(4, 31)


class TestCatalogLookup(unittest.TestCase):
    def test_registered_entry(self):
        result = lookup_in_catalog(_sample_catalog(), 1, 1)
        self.assertEqual(result.status, "登録済み")
        self.assertEqual(result.value, "サンプル花01-01")
        self.assertEqual(result.resolved_month_day, "01-01")

    def test_unregistered_day_is_not_filled(self):
        result = lookup_in_catalog(_sample_catalog(), 5, 5)
        self.assertEqual(result.status, "未登録")
        self.assertIsNone(result.value)
        self.assertIsNone(result.resolved_month_day)

    def test_registry_lookup(self):
        registry = CatalogRegistry()
        registry.register(_sample_catalog())
        result = registry.lookup("sample-birth-flower", 12, 31)
        self.assertEqual(result.status, "登録済み")
        self.assertEqual(result.value, "サンプル花12-31")

    def test_registry_unregistered_catalog(self):
        registry = CatalogRegistry()
        registry.register(_sample_catalog())
        result = registry.lookup("unknown-catalog", 1, 1)
        self.assertEqual(result.status, "未登録")
        self.assertIsNone(result.value)
        self.assertEqual(result.catalog_id, "unknown-catalog")

    def test_duplicate_registration_rejected(self):
        registry = CatalogRegistry()
        registry.register(_sample_catalog())
        with self.assertRaises(ValueError):
            registry.register(_sample_catalog())

    def test_invalid_entry_key_rejected(self):
        with self.assertRaises(ValueError):
            _sample_catalog(entries={"02-30": "x"})
        with self.assertRaises(ValueError):
            _sample_catalog(entries={"2-9": "x"})
        with self.assertRaises(ValueError):
            _sample_catalog(entries={"13-01": "x"})

    def test_invalid_leap_policy_rejected(self):
        with self.assertRaises(ValueError):
            _sample_catalog(leap_day_policy="guess")


class TestLeapDayPolicies(unittest.TestCase):
    def test_dedicated_with_entry(self):
        catalog = _sample_catalog(
            leap_day_policy="dedicated",
            entries={"02-29": "サンプル花02-29"},
        )
        result = lookup_in_catalog(catalog, 2, 29)
        self.assertEqual(result.status, "登録済み")
        self.assertEqual(result.value, "サンプル花02-29")
        self.assertEqual(result.resolved_month_day, "02-29")

    def test_dedicated_without_entry(self):
        catalog = _sample_catalog(leap_day_policy="dedicated")
        result = lookup_in_catalog(catalog, 2, 29)
        self.assertEqual(result.status, "未登録")
        self.assertIsNone(result.value)

    def test_same_as_feb28(self):
        catalog = _sample_catalog(leap_day_policy="same_as_feb28")
        result = lookup_in_catalog(catalog, 2, 29)
        self.assertEqual(result.status, "登録済み")
        self.assertEqual(result.value, "サンプル花02-28")
        self.assertEqual(result.resolved_month_day, "02-28")

    def test_same_as_mar1(self):
        catalog = _sample_catalog(leap_day_policy="same_as_mar1")
        result = lookup_in_catalog(catalog, 2, 29)
        self.assertEqual(result.status, "登録済み")
        self.assertEqual(result.value, "サンプル花03-01")
        self.assertEqual(result.resolved_month_day, "03-01")

    def test_same_as_feb28_without_entry(self):
        catalog = _sample_catalog(
            leap_day_policy="same_as_feb28", entries={"01-01": "x"}
        )
        result = lookup_in_catalog(catalog, 2, 29)
        self.assertEqual(result.status, "未登録")
        self.assertIsNone(result.value)

    def test_unsupported(self):
        catalog = _sample_catalog(
            leap_day_policy="unsupported",
            entries={"02-28": "サンプル花02-28"},
        )
        result = lookup_in_catalog(catalog, 2, 29)
        self.assertEqual(result.status, "未登録")
        self.assertIsNone(result.value)


class TestValidateEntries(unittest.TestCase):
    def test_complete_catalog(self):
        pairs = [(key, f"サンプル{key}") for key in ALL_MONTH_DAYS]
        validation = validate_entries(pairs)
        self.assertTrue(validation.is_complete)
        self.assertEqual(validation.entry_count, 366)
        self.assertEqual(validation.expected_count, 366)
        self.assertEqual(validation.missing, ())
        self.assertEqual(validation.duplicates, ())
        self.assertEqual(validation.invalid_keys, ())

    def test_missing_day(self):
        pairs = [
            (key, "x") for key in ALL_MONTH_DAYS if key != "07-15"
        ]
        validation = validate_entries(pairs)
        self.assertFalse(validation.is_complete)
        self.assertEqual(validation.entry_count, 365)
        self.assertEqual(validation.missing, ("07-15",))

    def test_duplicate_key(self):
        pairs = [(key, "x") for key in ALL_MONTH_DAYS]
        pairs.append(("01-01", "y"))
        validation = validate_entries(pairs)
        self.assertFalse(validation.is_complete)
        self.assertEqual(validation.duplicates, ("01-01",))
        self.assertEqual(validation.missing, ())

    def test_invalid_key(self):
        validation = validate_entries([("02-30", "x"), ("bad", "y")])
        self.assertFalse(validation.is_complete)
        self.assertEqual(validation.invalid_keys, ("02-30", "bad"))
        self.assertEqual(validation.entry_count, 0)

    def test_validate_partial_catalog(self):
        validation = validate_catalog(_sample_catalog())
        self.assertEqual(validation.entry_count, 4)
        self.assertFalse(validation.is_complete)
        self.assertIn("05-05", validation.missing)
        self.assertNotIn("01-01", validation.missing)


class TestCompositeNumerology(unittest.TestCase):
    def test_golden_1990_05_14(self):
        # 調査 #18 の検証例: 月 5・日 5・年 1 で最終値 11
        composite = build_birthday_composite(date(1990, 5, 14))
        lp = composite.life_path
        self.assertEqual(lp.method, "component")
        self.assertEqual(lp.month.value, 5)
        self.assertEqual(lp.day.value, 5)
        self.assertEqual(lp.year.value, 1)
        self.assertEqual(lp.result.value, 11)
        self.assertTrue(lp.result.is_master)

    def test_golden_2000_05_14(self):
        # 調査 #18 の検証例: 月 5・日 5・年 2 で最終値 3
        composite = build_birthday_composite(date(2000, 5, 14))
        lp = composite.life_path
        self.assertEqual(lp.month.value, 5)
        self.assertEqual(lp.day.value, 5)
        self.assertEqual(lp.year.value, 2)
        self.assertEqual(lp.result.value, 3)

    def test_matches_numerology_module(self):
        # 集約は既存モジュールの計算と一致しなければならない
        for d in (date(1990, 5, 14), date(2000, 5, 14), date(1985, 9, 23)):
            composite = build_birthday_composite(d)
            self.assertEqual(composite.life_path, life_path(d))

    def test_composite_is_aggregation(self):
        composite = build_birthday_composite(date(1990, 5, 14))
        self.assertEqual(composite.source_modules, ("numerology", "western"))
        self.assertTrue(
            any("集約" in note for note in composite.notes),
            composite.notes,
        )


@unittest.skipUnless(SWE_AVAILABLE, "pyswisseph が無い環境では skip")
class TestCompositeSunSign(unittest.TestCase):
    def test_determined_sign(self):
        composite = build_birthday_composite(date(1990, 5, 14))
        sun = composite.sun
        self.assertIsNotNone(sun)
        self.assertTrue(sun.determined)
        self.assertEqual(sun.sign, "taurus")
        self.assertEqual(sun.sign_name_ja, "牡牛座")
        self.assertEqual(sun.possible_signs, ("taurus",))

    def test_boundary_day_not_determined(self):
        # 1990-03-21 (Asia/Tokyo): その日のうちに太陽が
        # 魚座から牡羊座へ移動する境界日。一方に決めない
        composite = build_birthday_composite(date(1990, 3, 21))
        sun = composite.sun
        self.assertIsNotNone(sun)
        self.assertFalse(sun.determined)
        self.assertIsNone(sun.sign)
        self.assertEqual(sun.possible_signs, ("pisces", "aries"))


class TestBloodType(unittest.TestCase):
    def test_each_phenotype(self):
        for abo in ("A", "B", "AB", "O"):
            result = classify_blood_type(BloodTypeRecord(abo=abo))
            self.assertEqual(result.status, "確定")
            self.assertEqual(result.category, abo)

    def test_unknown_is_undetermined(self):
        result = classify_blood_type(BloodTypeRecord(abo="unknown"))
        self.assertEqual(result.status, "判定不能")
        self.assertIsNone(result.category)

    def test_default_record_is_undetermined(self):
        result = classify_blood_type(BloodTypeRecord())
        self.assertEqual(result.status, "判定不能")
        self.assertIsNone(result.category)

    def test_rh_d_does_not_affect_classification(self):
        positive = classify_blood_type(
            BloodTypeRecord(abo="A", rh_d="positive")
        )
        negative = classify_blood_type(
            BloodTypeRecord(abo="A", rh_d="negative")
        )
        self.assertEqual(positive.category, "A")
        self.assertEqual(negative.category, "A")
        self.assertEqual(positive.record.rh_d, "positive")
        self.assertEqual(negative.record.rh_d, "negative")

    def test_unknown_not_completed_from_rh_d(self):
        # RhD が分かっていても ABO 不明は自動補完しない
        result = classify_blood_type(
            BloodTypeRecord(abo="unknown", rh_d="positive")
        )
        self.assertEqual(result.status, "判定不能")
        self.assertIsNone(result.category)

    def test_normalization_and_validation(self):
        self.assertEqual(BloodTypeRecord(abo="a").abo, "A")
        self.assertEqual(BloodTypeRecord(abo="ab").abo, "AB")
        with self.assertRaises(ValueError):
            BloodTypeRecord(abo="X")
        with self.assertRaises(ValueError):
            BloodTypeRecord(abo="A", rh_d="plus")

    def test_scientific_note_always_present(self):
        for abo in ("A", "unknown"):
            result = classify_blood_type(BloodTypeRecord(abo=abo))
            self.assertEqual(result.scientific_note, SCIENTIFIC_EVALUATION_NOTE)
            self.assertIn("支持されていない", result.scientific_note)
            self.assertIn("縄田健悟", result.scientific_note)
            self.assertIn("0.3%", result.scientific_note)


class TestFurukawaIndex(unittest.TestCase):
    def test_golden_example(self):
        # 調査 #18 の検証例: A 40%・B 20%・AB 10%・O 30% で I = 1.0
        result = furukawa_group_index(a=40, b=20, ab=10, o=30)
        self.assertEqual(result.status, "確定")
        self.assertAlmostEqual(result.value, 1.0)

    def test_scale_invariance(self):
        result = furukawa_group_index(a=0.4, b=0.2, ab=0.1, o=0.3)
        self.assertAlmostEqual(result.value, 1.0)

    def test_zero_denominator_not_calculable(self):
        result = furukawa_group_index(a=0, b=50, ab=0, o=50)
        self.assertEqual(result.status, "計算不能")
        self.assertIsNone(result.value)

    def test_all_zero_not_calculable(self):
        result = furukawa_group_index(a=0, b=0, ab=0, o=0)
        self.assertEqual(result.status, "計算不能")
        self.assertIsNone(result.value)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            furukawa_group_index(a=-1, b=20, ab=10, o=30)

    def test_historical_note(self):
        result = furukawa_group_index(a=40, b=20, ab=10, o=30)
        self.assertIn("個人の判定には使わない", result.note)


if __name__ == "__main__":
    unittest.main()
