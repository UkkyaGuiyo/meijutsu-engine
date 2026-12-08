"""astronomy 基盤 (Phase 0): models / provider のテスト。"""
import unittest

from meijutsu_engine.astronomy import (
    CalculationStatus,
    ErrorBudget,
    PositionResult,
    UnavailableProvider,
)
from meijutsu_engine.astronomy.provider import EphemerisProvider


class _BareProvider(EphemerisProvider):
    model_id = "bare-test"


class TestModels(unittest.TestCase):
    def test_status_values(self):
        self.assertEqual(CalculationStatus.CALCULATED.value, "calculated")
        self.assertEqual(
            CalculationStatus.CALCULATION_UNAVAILABLE.value,
            "calculation_unavailable",
        )
        self.assertEqual(CalculationStatus.OUT_OF_RANGE.value, "out_of_range")
        self.assertEqual(
            CalculationStatus.TIME_SCALE_UNCERTAIN.value, "time_scale_uncertain"
        )

    def test_unavailable_result(self):
        result = PositionResult.unavailable("some-model", "理由テスト")
        self.assertIsNone(result.longitude)
        self.assertIsNone(result.latitude)
        self.assertIsNone(result.distance)
        self.assertIsNone(result.speed_longitude)
        self.assertIsNone(result.speed_latitude)
        self.assertEqual(result.model_id, "some-model")
        self.assertEqual(
            result.status, CalculationStatus.CALCULATION_UNAVAILABLE
        )
        self.assertEqual(result.notes, ("理由テスト",))

    def test_error_budget(self):
        budget = ErrorBudget(
            total_arcsec=1.5,
            components={"theory": 1.0, "time_scale": 0.5},
            kind="mixed",
        )
        self.assertEqual(budget.total_arcsec, 1.5)
        self.assertEqual(budget.components["theory"], 1.0)
        self.assertEqual(budget.kind, "mixed")


class TestProvider(unittest.TestCase):
    def test_unavailable_provider(self):
        provider = UnavailableProvider()
        for result in (
            provider.body_position(2451545.0, "sun"),
            provider.node_position(2451545.0, "mean"),
            provider.apogee_position(2451545.0, "mean"),
            provider.fixed_star_position(2451545.0, "some-star"),
        ):
            self.assertEqual(
                result.status, CalculationStatus.CALCULATION_UNAVAILABLE
            )
            self.assertIsNone(result.longitude)

    def test_bare_provider_defaults_to_unavailable(self):
        provider = _BareProvider()
        result = provider.body_position(2451545.0, "mars")
        self.assertEqual(
            result.status, CalculationStatus.CALCULATION_UNAVAILABLE
        )
        self.assertEqual(result.model_id, "bare-test")


if __name__ == "__main__":
    unittest.main()
