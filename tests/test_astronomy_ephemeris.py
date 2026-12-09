"""自前天文暦プロバイダ (astronomy.ephemeris) のテスト。

ゴールデン値は DE440 から独立に計算した地心黄経 (J2000 平均黄道、
IAU 2006 の ε_A で回転、幾何学的位置)。許容差は 600 年検証
(lab/nbody/v4/validation_v4.json) の実測最大誤差に基づく。
"""
import unittest
from pathlib import Path

from meijutsu_engine.astronomy.ephemeris import NBodyEphemerisProvider
from meijutsu_engine.astronomy.models import CalculationStatus

DATA = (Path(__file__).resolve().parents[1] / "src" / "meijutsu_engine"
        / "astronomy" / "ephemeris" / "data" / "planets_v6.zip")
DATA_V4 = DATA.with_name("planets_v4.zip")
DATA_V3 = DATA.with_name("planets_v3.zip")

PLANETS = ["sun", "mercury", "venus", "mars", "jupiter", "saturn",
           "uranus", "neptune", "pluto"]

# DE440 由来のゴールデン黄経 (度)
GOLDEN_LON = {
    2451545.0: {"sun": 280.377823, "mercury": 271.904723,
                "venus": 241.576707, "mars": 327.974883,
                "jupiter": 25.258014, "pluto": 251.464915},
    2460000.5: {"sun": 335.791069, "mercury": 319.859098,
                "venus": 5.426206, "mars": 77.236588,
                "jupiter": 10.667628, "pluto": 299.071830},
    2378497.0: {"sun": 283.739563, "mercury": 270.733120,
                "venus": 236.950113, "mars": 247.486720,
                "jupiter": 87.256172, "pluto": 334.225684},
}

# 月のゴールデン黄経 (DE440 由来)。許容差は惑星の 10 秒角ではなく
# 月の 600 年ゲート (60 秒角) を使う (v4 の実測最大は
# lab/nbody/v4/validation_product_v4.json 参照)。
GOLDEN_LON_MOON = {
    2451545.0: 223.318925,
    2460000.5: 38.316615,
    2378497.0: 357.493871,
}


def wrap_deg(d):
    return (d + 180.0) % 360.0 - 180.0


@unittest.skipUnless(DATA.exists(), "暦データファイルが無いため skip")
class TestNBodyProvider(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.provider = NBodyEphemerisProvider()

    def test_planets_calculated(self):
        for jd in (2378497.0, 2451545.0, 2500000.0, 2597649.0):
            for body in PLANETS:
                r = self.provider.body_position(jd, body)
                self.assertIs(r.status, CalculationStatus.CALCULATED,
                              f"{body} @ {jd}")
                self.assertTrue(0.0 <= r.longitude < 360.0)
                self.assertTrue(-90.0 <= r.latitude <= 90.0)
                self.assertGreater(r.distance, 0.0)
                self.assertEqual(r.origin, "geocenter")
                self.assertFalse(r.apparent)
                self.assertEqual(r.model_id, "nbody-cheb/6.0")

    def test_golden_longitudes(self):
        for jd, expected in GOLDEN_LON.items():
            for body, lon in expected.items():
                r = self.provider.body_position(jd, body)
                diff_arcsec = abs(wrap_deg(r.longitude - lon)) * 3600.0
                self.assertLess(diff_arcsec, 10.0,
                                f"{body} @ {jd}: {diff_arcsec} arcsec")

    def test_moon_calculated(self):
        # v4 から月も製品データに収録する (600 年ゲート合格)。
        for jd in (2378497.0, 2451545.0, 2500000.0, 2597649.0):
            r = self.provider.body_position(jd, "moon")
            self.assertIs(r.status, CalculationStatus.CALCULATED,
                          f"moon @ {jd}")
            self.assertTrue(0.0 <= r.longitude < 360.0)
            self.assertTrue(-90.0 <= r.latitude <= 90.0)
            # 地心距離は約 0.0024〜0.0027 AU (356,000〜407,000 km)
            self.assertTrue(0.002 < r.distance < 0.003)
            self.assertEqual(r.origin, "geocenter")
            self.assertFalse(r.apparent)
            self.assertEqual(r.model_id, "nbody-cheb/6.0")

    def test_moon_golden_longitude(self):
        for jd, lon in GOLDEN_LON_MOON.items():
            r = self.provider.body_position(jd, "moon")
            diff_arcsec = abs(wrap_deg(r.longitude - lon)) * 3600.0
            self.assertLess(diff_arcsec, 60.0,
                            f"moon @ {jd}: {diff_arcsec} arcsec")

    def test_moon_error_budget(self):
        r = self.provider.body_position(2451545.0, "moon")
        self.assertIsNotNone(r.error_budget)
        self.assertIn("chebyshev_interpolation",
                      r.error_budget.components)
        self.assertIn("model_vs_de440_600y_max",
                      r.error_budget.components)
        self.assertEqual(r.error_budget.kind,
                         "empirical_upper_estimate")

    def test_earth_undefined(self):
        r = self.provider.body_position(2451545.0, "earth")
        self.assertIs(r.status, CalculationStatus.UNDEFINED)

    def test_out_of_range(self):
        for jd in (2300000.0, 2600000.0):
            r = self.provider.body_position(jd, "sun")
            self.assertIs(r.status, CalculationStatus.OUT_OF_RANGE)

    def test_unknown_body(self):
        r = self.provider.body_position(2451545.0, "ceres")
        self.assertIs(r.status, CalculationStatus.CALCULATION_UNAVAILABLE)

    def test_barycenter_note(self):
        r = self.provider.body_position(2451545.0, "jupiter")
        self.assertTrue(any("系重心" in n for n in r.notes))
        r = self.provider.body_position(2451545.0, "venus")
        self.assertFalse(any("系重心" in n for n in r.notes))

    def test_sun_speed(self):
        r = self.provider.body_position(2451545.0, "sun")
        self.assertTrue(0.9 < r.speed_longitude < 1.1)

    def test_error_budget_present(self):
        r = self.provider.body_position(2451545.0, "mars")
        self.assertIsNotNone(r.error_budget)
        self.assertIn("chebyshev_interpolation",
                      r.error_budget.components)

    def test_error_budget_is_empirical_upper_estimate(self):
        # 監査 #23: 実測最大値は数学的保証値ではないため
        # deterministic_bound と呼ばず、成分最大値の合算を
        # 経験的な上限推定値として返す。
        r = self.provider.body_position(2451545.0, "mars")
        b = r.error_budget
        self.assertIsNotNone(b)
        self.assertEqual(b.kind, "empirical_upper_estimate")
        self.assertIn("model_vs_de440_600y_max", b.components)
        self.assertAlmostEqual(b.total_arcsec,
                               sum(b.components.values()), places=12)
        # 合算値は最大成分以上 (max ではない) であること
        self.assertGreaterEqual(b.total_arcsec,
                                max(b.components.values()))
        # 対象が黄経誤差のみであることが note に明示されること
        self.assertIn("黄経", b.note)
        self.assertIn("黄緯", b.note)

    def test_segment_boundary_continuity(self):
        data = self.provider._load()
        starts = data.bodies["mercury"].starts
        boundary = starts[len(starts) // 2]
        eps = 1e-5
        p1, _ = self.provider.state_ssb("mercury", boundary - eps)
        p2, _ = self.provider.state_ssb("mercury", boundary + eps)
        dist = sum((a - b) ** 2 for a, b in zip(p1, p2)) ** 0.5
        self.assertLess(dist, 2e-6)  # 速度×2e-5日 分の移動 + 連続性


@unittest.skipUnless(DATA_V4.exists() and DATA_V3.exists(),
                     "暦データファイルが無いため skip")
class TestErrorBudgetFromDatasetOnly(unittest.TestCase):
    """監査 #24 フォローアップ (C-3 FAIL) の回帰テスト。

    配布条件 (ZIP 単体のみを配置し、外部 validation JSON が無い
    環境) でも、誤差予算に DE440 差成分が含まれ、total_arcsec が
    従来の JSON あり相当の値になること。検証サマリはデータセット
    の meta.json 埋め込み (validation_max_abs_dlon_arcsec) を正と
    する (v0.45.1 是正、方式3)。期待値は埋め込み元の検証記録
    (data/planets_vX.validation.json と meta の実測) から取る。
    """

    def _provider_with_only_zip(self, src_zip):
        import shutil
        import tempfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        dst = Path(tmp.name) / src_zip.name
        shutil.copy(src_zip, dst)
        return NBodyEphemerisProvider(data_path=dst)

    def test_meta_embeds_validation_summary(self):
        from meijutsu_engine.astronomy.ephemeris.datafile import (
            EphemerisData)
        for zip_path, body, expected in (
                (DATA_V4, "moon", 15.020045068081345),
                (DATA_V4, "venus", 0.04890299196631531),
                (DATA_V3, "venus", 0.06374768340720038)):
            data = EphemerisData(zip_path)
            embedded = data.meta.get("validation_max_abs_dlon_arcsec", {})
            self.assertIn(body, embedded, f"{zip_path.name}:{body}")
            self.assertAlmostEqual(embedded[body], expected, delta=1e-12)

    def test_v4_moon_budget_complete_from_zip_only(self):
        provider = self._provider_with_only_zip(DATA_V4)
        r = provider.body_position(2451545.0, "moon")
        b = r.error_budget
        self.assertIsNotNone(b)
        self.assertAlmostEqual(
            b.components["model_vs_de440_600y_max"],
            15.020045068081345, delta=1e-9)
        self.assertAlmostEqual(
            b.components["chebyshev_interpolation"],
            0.7807625649742364, delta=1e-9)
        # JSON あり時の実測 15.800808 秒角と一致すること
        self.assertAlmostEqual(b.total_arcsec, 15.80080763305558,
                               delta=1e-9)

    def test_v4_venus_budget_complete_from_zip_only(self):
        provider = self._provider_with_only_zip(DATA_V4)
        r = provider.body_position(2451545.0, "venus")
        b = r.error_budget
        self.assertIsNotNone(b)
        self.assertIn("model_vs_de440_600y_max", b.components)
        self.assertAlmostEqual(b.total_arcsec, 0.05521424089480745,
                               delta=1e-9)

    def test_v3_budget_uses_own_dataset_values(self):
        # v3 データセットでは v3 自身の検証値 (金星 0.063748 秒角)
        # が使われること。旧実装は v4 の外部 JSON を誤って読んでいた。
        provider = self._provider_with_only_zip(DATA_V3)
        r = provider.body_position(2451545.0, "venus")
        b = r.error_budget
        self.assertIsNotNone(b)
        self.assertAlmostEqual(
            b.components["model_vs_de440_600y_max"],
            0.06374768340720038, delta=1e-9)
        self.assertAlmostEqual(b.total_arcsec, 0.07005893217752089,
                               delta=1e-9)
        r = provider.body_position(2451545.0, "mars")
        self.assertAlmostEqual(r.error_budget.total_arcsec,
                               0.07034351631555908, delta=1e-9)


@unittest.skipUnless(DATA_V4.exists() and DATA_V3.exists(),
                     "暦データファイルが無いため skip")
class TestDatasetCompatibilityV3(unittest.TestCase):
    """監査 #24 是正再監査の条件 (v3 データセット互換性) の回帰テスト。

    彼女の独立実行で確認された2件への対応 (v0.45.2、方式B):
    (1) model_id が MODEL_ID 固定で、v3 使用時にも
    nbody-cheb/4.0 と誤表示されていた → データセットの meta
    から返す。(2) 未収録天体の確認が無く、v3 で月を問い合わせ
    ると KeyError になっていた → CALCULATION_UNAVAILABLE を
    状態付き結果で返す。
    """

    @classmethod
    def setUpClass(cls):
        cls.provider = NBodyEphemerisProvider(data_path=DATA_V3)

    def test_v3_model_id_comes_from_dataset(self):
        for body in ("sun", "venus", "mars", "pluto"):
            r = self.provider.body_position(2451545.0, body)
            self.assertIs(r.status, CalculationStatus.CALCULATED,
                          body)
            self.assertEqual(r.model_id, "nbody-cheb/3.0", body)

    def test_v3_moon_is_calculation_unavailable(self):
        # 例外 (KeyError) ではなく状態付き結果で返ること。
        for jd in (2378497.0, 2451545.0, 2597649.0):
            r = self.provider.body_position(jd, "moon")
            self.assertIs(r.status,
                          CalculationStatus.CALCULATION_UNAVAILABLE,
                          f"moon @ {jd}")
            self.assertEqual(r.model_id, "nbody-cheb/3.0")
            self.assertIsNone(r.longitude)

    def test_v3_positions_and_budgets_unchanged(self):
        # 収録天体の位置 (ゴールデン黄経) と誤差予算が従来どおり
        # 正しいこと。予算の期待値は v3 自身の検証記録の値。
        r = self.provider.body_position(2451545.0, "venus")
        diff = abs(wrap_deg(r.longitude - GOLDEN_LON[2451545.0]["venus"]))
        self.assertLess(diff * 3600.0, 10.0)
        self.assertAlmostEqual(r.error_budget.total_arcsec,
                               0.07005893217752089, delta=1e-9)
        self.assertAlmostEqual(
            r.error_budget.components["model_vs_de440_600y_max"],
            0.06374768340720038, delta=1e-9)
        r = self.provider.body_position(2451545.0, "mars")
        diff = abs(wrap_deg(r.longitude - GOLDEN_LON[2451545.0]["mars"]))
        self.assertLess(diff * 3600.0, 10.0)
        self.assertAlmostEqual(r.error_budget.total_arcsec,
                               0.07034351631555908, delta=1e-9)

    def test_v3_out_of_range_unchanged(self):
        r = self.provider.body_position(2300000.0, "venus")
        self.assertIs(r.status, CalculationStatus.OUT_OF_RANGE)
        self.assertEqual(r.model_id, "nbody-cheb/3.0")


@unittest.skipUnless(DATA.exists(), "暦データファイルが無いため skip")
class TestChebyshevAgainstNumpy(unittest.TestCase):
    """純 Python の係数評価が numpy の評価と一致することの照合。"""

    def test_eval_matches_numpy(self):
        try:
            import numpy as np
            from numpy.polynomial import chebyshev as C
        except ImportError:
            self.skipTest("numpy が無いため skip")
        import io
        import json
        import zipfile
        with zipfile.ZipFile(DATA) as zf:
            meta = json.loads(zf.read("meta.json").decode("utf-8"))
            starts = np.load(io.BytesIO(zf.read("mercury_starts.npy")))
            coeffs = np.load(io.BytesIO(zf.read("mercury_coeffs.npy")))
        provider = NBodyEphemerisProvider()
        end = float(meta["range_end_jd_tdb"])
        for jd in (2378497.0, 2451545.0, 2500000.25, end - 0.5, end):
            idx = int(np.searchsorted(starts, jd, side="right") - 1)
            seg_len = (starts[idx + 1] - starts[idx]) if idx + 1 < len(starts) \
                else end - starts[idx]
            tau = 2.0 * (jd - starts[idx]) / seg_len - 1.0
            expected = C.chebval(tau, coeffs[idx].T)  # (deg+1, 3) 方向
            pos, _vel = provider.state_ssb("mercury", jd)
            for a, b in zip(pos, expected):
                self.assertAlmostEqual(a, float(b), places=9)


if __name__ == "__main__":
    unittest.main()
